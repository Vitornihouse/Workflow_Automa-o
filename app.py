import io
import json
import re
import unicodedata
import urllib.error
import urllib.request
from datetime import datetime
from urllib.parse import parse_qs, urlparse

import pandas as pd
import streamlit as st

REQUIRED_COLUMNS = ["nome", "link", "status", "foto"]
COLUMN_ALIASES = {
    "nome": {"nome", "nome do produto", "produto", "titulo", "title"},
    "link": {"link", "link produto", "url", "url produto", "produto url"},
    "status": {"status", "situacao", "situação", "estado"},
    "foto": {
        "foto",
        "fotos",
        "imagem",
        "image",
        "url da foto",
        "urls da foto",
        # Não mapear "url da imagem" para foto: o n8n pode enviar foto + URL da imagem;
        # ambos virariam "foto" e gerariam colunas duplicadas.
    },
}


def normalize_columns(df: pd.DataFrame) -> pd.DataFrame:
    renamed = {}
    for original in df.columns:
        canonical = normalize_column_name(str(original))
        mapped = map_to_required_column(canonical)
        renamed[original] = mapped or canonical
    return df.rename(columns=renamed)


def normalize_column_name(name: str) -> str:
    normalized = unicodedata.normalize("NFKD", name or "")
    no_accents = "".join(ch for ch in normalized if not unicodedata.combining(ch))
    lowered = no_accents.strip().lower()
    lowered = re.sub(r"[_\-]+", " ", lowered)
    lowered = re.sub(r"\s+", " ", lowered)
    return lowered


def map_to_required_column(column_name: str) -> str | None:
    for target, aliases in COLUMN_ALIASES.items():
        if column_name in aliases:
            return target
    return None


def merge_duplicate_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Após renomear, evita nomes repetidos mesclando valores (prioriza não vazio)."""
    if not df.columns.duplicated().any():
        return df
    merged: dict[str, pd.Series] = {}
    for col in dict.fromkeys(df.columns):
        idxs = [i for i, c in enumerate(df.columns) if c == col]
        s = df.iloc[:, idxs[0]].astype(str).replace("nan", "")
        for j in idxs[1:]:
            other = df.iloc[:, j].astype(str).replace("nan", "")
            s = s.where(s.str.strip() != "", other)
        merged[col] = s
    return pd.DataFrame(merged)


def parse_google_sheet_url(url: str) -> str:
    """
    Converts common Google Sheets URLs into a CSV export URL.
    """
    url = (url or "").strip()
    parsed = urlparse(url)
    query = parse_qs(parsed.query)

    if "output=csv" in url:
        return url

    if "docs.google.com" not in parsed.netloc:
        raise ValueError("O link não parece ser do Google Sheets.")

    path_parts = [part for part in parsed.path.split("/") if part]

    if "spreadsheets" in path_parts and "d" in path_parts:
        try:
            sheet_id = path_parts[path_parts.index("d") + 1]
        except (ValueError, IndexError) as exc:
            raise ValueError("Não foi possível identificar o ID da planilha.") from exc
    else:
        raise ValueError("Formato de URL do Google Sheets não suportado.")

    gid = query.get("gid", ["0"])[0]
    return f"https://docs.google.com/spreadsheets/d/{sheet_id}/export?format=csv&gid={gid}"


def load_sheet_from_link(url: str) -> pd.DataFrame:
    csv_url = parse_google_sheet_url(url)
    return pd.read_csv(csv_url)


def load_sheet_from_upload(uploaded_file) -> pd.DataFrame:
    file_name = uploaded_file.name.lower()
    file_bytes = uploaded_file.getvalue()

    if file_name.endswith(".csv"):
        return pd.read_csv(io.BytesIO(file_bytes))
    if file_name.endswith(".xlsx") or file_name.endswith(".xls"):
        return pd.read_excel(io.BytesIO(file_bytes))

    raise ValueError("Formato não suportado. Envie CSV, XLSX ou XLS.")


def validate_sheet(df: pd.DataFrame) -> pd.DataFrame:
    df = normalize_columns(df)
    df = df.loc[:, ~df.columns.duplicated()]

    missing = [col for col in REQUIRED_COLUMNS if col not in df.columns]
    if missing:
        raise ValueError(
            f"Colunas obrigatórias ausentes: {', '.join(missing)}. "
            "A planilha precisa conter: nome, link, status e foto."
        )

    return df[REQUIRED_COLUMNS].fillna("")


def render_cards(df: pd.DataFrame) -> None:
    st.subheader(f"Cards gerados: {len(df)}")

    for _, row in df.iterrows():
        with st.container(border=True):
            cols = st.columns([1, 3])
            with cols[0]:
                photo_url = str(row.get("avatar_url") or row.get("foto") or "").strip()
                if photo_url:
                    st.image(photo_url, use_container_width=True)
                else:
                    st.caption("Sem foto")

            with cols[1]:
                nome = str(row.get("nome", "")).strip()
                status = str(row.get("status", "")).strip()
                link = str(row.get("link", "")).strip()

                st.markdown(f"### {nome or 'Sem nome'}")
                if status:
                    st.write(f"**Status:** {status}")
                if link:
                    st.link_button("Abrir link", link)
                else:
                    st.caption("Sem link")


def df_to_n8n_records(df: pd.DataFrame) -> list[dict]:
    records = []
    for _, row in df.iterrows():
        records.append(
            {
                "Nome do Produto": str(row.get("nome", "")),
                "Link Produto": str(row.get("link", "")),
                "Status": str(row.get("status", "")),
                "URL da foto": str(row.get("foto", "")),
            }
        )
    return records


def build_n8n_payload(df: pd.DataFrame) -> dict:
    return {"records": df_to_n8n_records(df)}


def process_sheet_with_n8n(df: pd.DataFrame, webhook_url: str) -> pd.DataFrame:
    payload = build_n8n_payload(df)
    request = urllib.request.Request(
        webhook_url.strip(),
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=600) as response:
            body = response.read().decode("utf-8")
            parsed = json.loads(body) if body else {}
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="ignore")
        raise ValueError(f"HTTP {exc.code} no webhook do n8n: {detail}") from exc
    except urllib.error.URLError as exc:
        raise ValueError(f"Não foi possível conectar no n8n: {exc}") from exc

    if isinstance(parsed, dict) and isinstance(parsed.get("records"), list):
        out_df = pd.DataFrame(parsed["records"])
    elif isinstance(parsed, dict) and not parsed:
        out_df = pd.DataFrame([])
    elif isinstance(parsed, list):
        out_df = pd.DataFrame(parsed)
    elif isinstance(parsed, dict):
        out_df = pd.DataFrame([parsed])
    else:
        raise ValueError("Resposta do n8n em formato inesperado.")

    out_df = normalize_columns(out_df)
    out_df = merge_duplicate_columns(out_df)
    if "avatar url" in out_df.columns and "avatar_url" not in out_df.columns:
        out_df = out_df.rename(columns={"avatar url": "avatar_url"})
    if out_df.empty:
        return pd.DataFrame(columns=REQUIRED_COLUMNS + ["avatar_url"])

    # URL gerada pelo n8n (nome canônico após normalize_column_name)
    if "url da imagem" in out_df.columns:
        img = out_df["url da imagem"].astype(str).replace("nan", "")
        if "foto" in out_df.columns:
            foto_series = out_df["foto"].astype(str).replace("nan", "")
            mask = foto_series.str.strip() == ""
            out_df["foto"] = foto_series.where(~mask, img)
        else:
            out_df["foto"] = img
        out_df = out_df.drop(columns=["url da imagem"], errors="ignore")

    for col in REQUIRED_COLUMNS:
        if col not in out_df.columns:
            out_df[col] = ""
    if "avatar_url" not in out_df.columns:
        out_df["avatar_url"] = ""

    ordered = REQUIRED_COLUMNS + ["avatar_url"]
    return out_df[ordered].fillna("")


def main() -> None:
    st.set_page_config(page_title="Gerador de Cards por Planilha", layout="wide")
    st.title("Gerador de Cards por Planilha")
    st.write(
        "Envie uma planilha (CSV/XLSX) ou cole um link de Google Sheets para criar cards "
        "a partir das colunas: **nome, link, status e foto**."
    )

    source = st.radio("Origem dos dados", ["Upload de planilha", "Link do Google Sheets"])
    df = None

    try:
        if source == "Upload de planilha":
            uploaded = st.file_uploader("Selecione o arquivo", type=["csv", "xlsx", "xls"])
            if uploaded is not None:
                df = load_sheet_from_upload(uploaded)
        else:
            sheet_url = st.text_input("Cole a URL da planilha do Google Sheets")
            if sheet_url.strip():
                df = load_sheet_from_link(sheet_url)

        if df is not None:
            valid_df = validate_sheet(df)
            st.success("Planilha carregada com sucesso.")

            st.divider()
            st.subheader("Processamento")
            webhook_url = st.text_input(
                "Webhook do n8n (produção ou teste)",
                value="http://localhost:5678/webhook/process-produtos",
            )
            process_in_n8n = st.button("Processar no n8n")

            if process_in_n8n:
                payload = build_n8n_payload(valid_df)
                payload_json = json.dumps(payload, ensure_ascii=False, indent=2)
                timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")

                st.caption("JSON que será enviado ao webhook do n8n")
                st.code(payload_json, language="json")
                st.download_button(
                    "Baixar JSON do webhook",
                    data=payload_json,
                    file_name=f"payload-n8n-{timestamp}.json",
                    mime="application/json",
                )

                with st.spinner("Enviando para o n8n e aguardando finalização..."):
                    processed_df = process_sheet_with_n8n(valid_df, webhook_url)
                st.success("Processamento finalizado no n8n.")
                if processed_df.empty:
                    st.warning(
                        "O n8n respondeu sem registros processados. "
                        "Verifique se o workflow está ativo e se os itens atendem ao filtro de status."
                    )
                    return
                render_cards(processed_df)
                st.divider()
                st.caption("Retorno processado pelo n8n")
                st.dataframe(processed_df, use_container_width=True)
                return

            render_cards(valid_df)

            st.divider()
            st.caption("Prévia dos dados lidos")
            st.dataframe(valid_df, use_container_width=True)
    except Exception as exc:
        st.error(f"Erro ao processar planilha: {exc}")


if __name__ == "__main__":
    main()
