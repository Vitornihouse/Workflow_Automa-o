import json
from copy import deepcopy
from pathlib import Path


SOURCE = Path(r"C:\Users\adm\Downloads\My workflow.json")
TARGET = Path(r"C:\Users\adm\Desktop\aulapy\novo_projeto\workflow-n8n\My workflow.v2.json")


def find_node(nodes, name):
    for node in nodes:
        if node.get("name") == name:
            return node
    raise ValueError(f"Node '{name}' not found")


def main():
    data = json.loads(SOURCE.read_text(encoding="utf-8"))
    out = deepcopy(data)

    nodes = out["nodes"]
    connections = out["connections"]

    # 1) Telegram reply to the same chat dynamically.
    send_photo = find_node(nodes, "Send a photo message")
    send_photo["parameters"]["chatId"] = "={{ $('Telegram Trigger').item.json.message.chat.id }}"

    # 2) Process only pending rows before loop.
    if_pending = {
        "parameters": {
            "conditions": {
                "options": {
                    "caseSensitive": True,
                    "leftValue": "",
                    "typeValidation": "strict",
                    "version": 2,
                },
                "conditions": [
                    {
                        "id": "pending-or-empty-status",
                        "leftValue": "={{ ($json['Status'] || '').toString().trim().toLowerCase() }}",
                        "rightValue": "processado",
                        "operator": {"type": "string", "operation": "notEquals"},
                    }
                ],
                "combinator": "and",
            },
            "options": {},
        },
        "type": "n8n-nodes-base.if",
        "typeVersion": 2.2,
        "position": [-1680, 320],
        "id": "f2ff3c8e-a15f-4c8f-af08-v2pendingcheck",
        "name": "Somente pendentes",
    }
    nodes.append(if_pending)

    # Wire: Get rows -> Somente pendentes -> Loop
    connections["Get row(s) in sheet"]["main"] = [[{"node": "Somente pendentes", "type": "main", "index": 0}]]
    connections["Somente pendentes"] = {
        "main": [
            [{"node": "Loop Over Items1", "type": "main", "index": 0}],
            [],
        ]
    }

    # 3) Better image extraction fallback (og:image).
    html = find_node(nodes, "HTML")
    html["parameters"]["extractionValues"]["values"] = [
        {
            "key": "url_da_foto",
            "cssSelector": "img.ui-pdp-image.ui-pdp-gallery__figure__image",
            "returnValue": "attribute",
            "attribute": "src",
        },
        {
            "key": "url_da_foto_og",
            "cssSelector": "meta[property='og:image']",
            "returnValue": "attribute",
            "attribute": "content",
        },
    ]

    normalize_photo = {
        "parameters": {
            "jsCode": (
                "const items = $input.all();\n"
                "for (const item of items) {\n"
                "  const direct = item.json.url_da_foto;\n"
                "  const og = item.json.url_da_foto_og;\n"
                "  let url = '';\n"
                "  if (Array.isArray(direct) && direct.length) url = String(direct[0] || '');\n"
                "  else if (typeof direct === 'string') url = direct;\n"
                "  if (!url && Array.isArray(og) && og.length) url = String(og[0] || '');\n"
                "  else if (!url && typeof og === 'string') url = og;\n"
                "  item.json.url_da_foto = (url || '').trim();\n"
                "}\n"
                "return items;"
            )
        },
        "type": "n8n-nodes-base.code",
        "typeVersion": 2,
        "position": [-980, 368],
        "id": "6a80313b-901e-4ec5-aa7a-v2normalizephoto",
        "name": "Normaliza URL da foto",
    }
    nodes.append(normalize_photo)

    # Wire: HTML -> normalize -> append/update.
    connections["HTML"]["main"] = [[{"node": "Normaliza URL da foto", "type": "main", "index": 0}]]
    connections["Normaliza URL da foto"] = {
        "main": [[{"node": "Append or update row in sheet", "type": "main", "index": 0}]]
    }

    # 4) Use generated prompt from AI Agent instead of hardcoded prompt.
    see_dream = find_node(nodes, "See Dream2")
    see_dream["parameters"]["jsonBody"] = (
        "={{\n"
        "  JSON.stringify({\n"
        "    \"prompt\": $('AI Agent1').item.json.image_prompt\n"
        "      || $('AI Agent1').item.json['image prompt']\n"
        "      || $('AI Agent1').item.json.output\n"
        "      || \"Uma mulher segurando um produto, sorrindo para a câmera, estilo UGC vertical.\",\n"
        "    \"image_urls\": [\n"
        "      \"data:\" + $('Code in JavaScript').item.json.mime + \";base64,\" + $('Code in JavaScript').item.json.base64_real\n"
        "    ]\n"
        "  })\n"
        "}}"
    )

    # 5) Distinguish version.
    out["name"] = f"{out.get('name', 'Workflow')} v2"
    out["active"] = False

    TARGET.parent.mkdir(parents=True, exist_ok=True)
    TARGET.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Saved: {TARGET}")


if __name__ == "__main__":
    main()
