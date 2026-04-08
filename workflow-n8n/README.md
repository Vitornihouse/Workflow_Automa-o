# Workflow do n8n

## Identificacao

- Nome: `My workflow`
- ID: `Ok6c03vOcI6k6EiU`
- Trigger: `Telegram Trigger`
- Status: `active: false`

## O que o fluxo faz hoje

1. Recebe mensagem no Telegram com a URL da planilha.
2. Lê linhas da `Sheet1` no Google Sheets.
3. Loop por item (`Loop Over Items1`).
4. Para cada produto:
   - faz HTTP no `Link Produto` (Mercado Livre),
   - extrai imagem da pagina via HTML parser,
   - grava/atualiza `Status` e `URL da foto` na planilha,
   - analisa a imagem com OpenAI (`Analyze image1`),
   - gera prompt com `AI Agent1`,
   - baixa a foto original, converte para base64 (`Code in JavaScript`),
   - envia para Fal AI (`See Dream2`),
   - faz polling de status (`Wait3` + `Fal AI - Check Status4` + `If`),
   - busca imagem final (`Fal AI - Get Image1`),
   - envia foto no Telegram (`Send a photo message`).

## Mapeamento dos nos

- Entrada:
  - `Telegram Trigger`
  - `Get row(s) in sheet`
  - `Loop Over Items1`
- Coleta e atualizacao da foto:
  - `Pega fotos`
  - `HTML`
  - `Append or update row in sheet`
- IA:
  - `Analyze image1`
  - `AI Agent1`
  - `OpenAI Chat Model1`
  - `HTTP Request1`
  - `Code in JavaScript`
  - `See Dream2`
- Polling/retorno:
  - `Wait3`
  - `Fal AI - Check Status4`
  - `If`
  - `Fal AI - Get Image1`
  - `Send a photo message`

## Riscos e ajustes recomendados

1. `chatId` fixo no Telegram:
   - o no `Send a photo message` usa `6215331280`.
   - melhor usar o chat dinamico do trigger: `={{ $('Telegram Trigger').item.json.message.chat.id }}`.

2. Prompt gerado nao esta sendo usado no `See Dream2`:
   - `See Dream2` usa prompt fixo em `jsonBody`.
   - se o objetivo e personalizar por produto, usar saida do `AI Agent1`.

3. Possivel quebra no scraping de foto:
   - seletor CSS do Mercado Livre pode mudar.
   - incluir fallback (ex: `meta[property='og:image']`).

4. Controle de itens ja processados:
   - hoje processa todas as linhas lidas.
   - ideal filtrar `Status != Processado` antes do loop.

5. Tratamento de erro:
   - faltam caminhos de erro explicitos para HTTP/IA/Fal AI.
   - adicionar `Continue On Fail` + envio de mensagem de erro no Telegram.

## Fluxo alvo (recomendado)

1. Telegram Trigger (recebe URL)
2. Google Sheets Get rows
3. IF: processa so `Status` vazio ou `Pendente`
4. Loop
5. Extrai foto (com fallback)
6. Atualiza planilha (`Status = Processando`)
7. Gera imagem avatar
8. Atualiza planilha (`Status = Processado`, `URL da foto`)
9. Envia no Telegram para o chat do usuario

## Observacoes

- O JSON original analisado foi o arquivo local exportado: `My workflow.json`.
- Credenciais presentes no export sao apenas referencias de IDs do n8n, sem segredos em texto puro.
