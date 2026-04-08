# Gerador de Cards por Planilha

Ferramenta web em Streamlit que:

- recebe upload de planilha (`.csv`, `.xlsx`, `.xls`) **ou**
- recebe link do Google Sheets
- lê as colunas `nome`, `link`, `status`, `foto`
- gera cards individualizados para cada registro

## Requisitos

- Python 3.10+

## Instalação

```bash
pip install -r requirements.txt
```

## Execução

```bash
streamlit run app.py
```

## Observações sobre Google Sheets

- A planilha precisa estar com permissão de visualização pública (ou acessível sem autenticação local).
- O app converte automaticamente links comuns de Google Sheets para formato CSV.
