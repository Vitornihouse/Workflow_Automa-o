import json
from copy import deepcopy
from pathlib import Path


SOURCE = Path(r"C:\Users\adm\Desktop\aulapy\novo_projeto\workflow-n8n\My workflow.v2.json")
TARGET = Path(r"C:\Users\adm\Desktop\aulapy\novo_projeto\workflow-n8n\My workflow.v3.frontend.json")


def find_node(nodes, name):
    for node in nodes:
        if node.get("name") == name:
            return node
    raise ValueError(f"Node '{name}' not found")


def remove_nodes(nodes, names_to_remove):
    return [n for n in nodes if n.get("name") not in names_to_remove]


def main():
    data = json.loads(SOURCE.read_text(encoding="utf-8"))
    out = deepcopy(data)

    nodes = out["nodes"]
    connections = out["connections"]

    # Remove Telegram and Sheets dependency nodes from the entry path.
    nodes = remove_nodes(
        nodes,
        {
            "Telegram Trigger",
            "Get row(s) in sheet",
            "Send a photo message",
            "Append or update row in sheet",
            "Loop Over Items1",
        },
    )

    # Entry by webhook from frontend.
    frontend_webhook = {
        "parameters": {
            "httpMethod": "POST",
            "path": "process-produtos",
            "responseMode": "lastNode",
            "responseData": "firstEntryJson",
            "options": {},
        },
        "type": "n8n-nodes-base.webhook",
        "typeVersion": 2,
        "position": [-2080, 320],
        "id": "d7f22130-21fd-4b8a-9b1b-v3webhook",
        "name": "Frontend Webhook",
        "webhookId": "process-produtos",
    }

    rows_from_frontend = {
        "parameters": {
            "jsCode": (
                "const src = $json.records || ($json.body && $json.body.records);\n"
                "if (!Array.isArray(src)) {\n"
                "  throw new Error('Payload inválido: esperado { records: [] } em root ou body.records.');\n"
                "}\n"
                "return src.map((row, idx) => ({\n"
                "  json: {\n"
                "    row_number: idx + 1,\n"
                "    'Nome do Produto': String(row['Nome do Produto'] ?? row.nome ?? ''),\n"
                "    'Link Produto': String(row['Link Produto'] ?? row.link ?? ''),\n"
                "    'Status': String(row['Status'] ?? row.status ?? ''),\n"
                "    'URL da foto': String(row['URL da foto'] ?? row.foto ?? ''),\n"
                "  }\n"
                "}));"
            )
        },
        "type": "n8n-nodes-base.code",
        "typeVersion": 2,
        "position": [-1840, 320],
        "id": "9a8c2ab5-7b57-4f62-93f5-v3rows",
        "name": "Rows from Frontend",
    }

    build_response = {
        "parameters": {
            "jsCode": (
                "const records = $input.all().map((i) => i.json);\n"
                "return [{ json: { records } }];"
            )
        },
        "type": "n8n-nodes-base.code",
        "typeVersion": 2,
        "position": [420, 336],
        "id": "f5c8be7f-7251-49de-a9f2-v3responsebuild",
        "name": "Build Frontend Response",
    }


    set_result_row = {
        "parameters": {
            "jsCode": (
                "const nome = String($('Rows from Frontend').item.json['Nome do Produto'] ?? $json['Nome do Produto'] ?? '').trim();\n"
                "const link = String($('Rows from Frontend').item.json['Link Produto'] ?? $json['Link Produto'] ?? '').trim();\n"
                "const foto = String($json['URL da foto'] ?? '').trim();\n"
                "return [{\n"
                "  json: {\n"
                "    nome,\n"
                "    link,\n"
                "    status: 'Processado',\n"
                "    foto,\n"
                "    avatar_url: foto,\n"
                "    'URL da imagem': foto,\n"
                "  }\n"
                "}];"
            )
        },
        "type": "n8n-nodes-base.code",
        "typeVersion": 2,
        "position": [256, 704],
        "id": "a2888f9c-5cc6-4982-8c50-v3setrow",
        "name": "Resultado da Linha",
    }

    nodes.extend([frontend_webhook, rows_from_frontend, set_result_row, build_response])

    # Update expressions that referenced removed nodes.
    http_request1 = find_node(nodes, "HTTP Request1")
    http_request1["parameters"]["url"] = (
        "={{ $('Normaliza URL da foto').item.json['URL da foto'].replace('.webp', '.jpg') }}"
    )

    normalize_photo = find_node(nodes, "Normaliza URL da foto")
    normalize_photo["parameters"]["jsCode"] = (
        "const items = $input.all();\n"
        "for (const item of items) {\n"
        "  const direct = item.json.url_da_foto;\n"
        "  const og = item.json.url_da_foto_og;\n"
        "  let url = '';\n"
        "  if (Array.isArray(direct) && direct.length) url = String(direct[0] || '');\n"
        "  else if (typeof direct === 'string') url = direct;\n"
        "  if (!url && Array.isArray(og) && og.length) url = String(og[0] || '');\n"
        "  else if (!url && typeof og === 'string') url = og;\n"
        "  item.json['URL da foto'] = (url || '').trim();\n"
        "}\n"
        "return items;"
    )

    # Rewrite connections.
    connections.clear()
    connections["Frontend Webhook"] = {
        "main": [[{"node": "Rows from Frontend", "type": "main", "index": 0}]]
    }
    connections["Rows from Frontend"] = {
        "main": [[{"node": "Somente pendentes", "type": "main", "index": 0}]]
    }
    connections["Somente pendentes"] = {
        "main": [
            [{"node": "Pega fotos", "type": "main", "index": 0}],
            [],
        ]
    }
    connections["Pega fotos"] = {"main": [[{"node": "HTML", "type": "main", "index": 0}]]}
    connections["HTML"] = {"main": [[{"node": "Normaliza URL da foto", "type": "main", "index": 0}]]}
    connections["Normaliza URL da foto"] = {
        "main": [[{"node": "Resultado da Linha", "type": "main", "index": 0}]]
    }
    connections["Resultado da Linha"] = {
        "main": [[{"node": "Build Frontend Response", "type": "main", "index": 0}]]
    }
    connections["Build Frontend Response"] = {"main": [[]]}

    out["nodes"] = nodes
    out["connections"] = connections
    out["name"] = "My workflow v3 frontend"
    out["active"] = False

    TARGET.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Saved: {TARGET}")


if __name__ == "__main__":
    main()
