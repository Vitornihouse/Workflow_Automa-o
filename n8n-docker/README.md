# n8n no Docker com URL fixa (sem depender de ngrok)

Este setup sobe:

- `n8n` no Docker
- `cloudflared` (Cloudflare Tunnel) para expor o n8n em URL fixa

Com isso, os webhooks do Telegram continuam validos mesmo apos reiniciar.

## 1) Pre-requisitos

- Docker Desktop instalado e rodando
- Dominio na Cloudflare (ou subdominio gerenciado por voce)

## 2) Criar Tunnel no Cloudflare

No painel Cloudflare Zero Trust:

1. Acesse **Networks > Tunnels**
2. Crie um tunnel
3. Adicione um Public Hostname:
   - Hostname: `n8n.seu-dominio.com`
   - Service: `http://n8n:5678`
4. Copie o `Token` do tunnel

## 3) Configurar ambiente

No PowerShell, dentro da pasta `n8n-docker`:

```powershell
Copy-Item .env.example .env
```

Edite `.env` e ajuste:

- `N8N_HOST`
- `WEBHOOK_URL`
- `N8N_ENCRYPTION_KEY`
- `CLOUDFLARE_TUNNEL_TOKEN`

### Gerar chave forte (PowerShell)

```powershell
[guid]::NewGuid().ToString("N") + [guid]::NewGuid().ToString("N")
```

## 4) Subir stack

```powershell
docker compose up -d
```

Ver logs:

```powershell
docker compose logs -f n8n
docker compose logs -f cloudflared
```

## 5) Validar

- Abra: `https://n8n.seu-dominio.com`
- Em n8n, abra qualquer workflow com trigger e clique em **Listen for test event**
- Teste no Telegram

## 6) Ajuste importante no Telegram do seu workflow

No node `Send a photo message`, prefira chat dinamico:

```txt
={{ $('Telegram Trigger').item.json.message.chat.id }}
```

Assim ele responde para quem enviou a mensagem.

## 7) Comandos uteis

Parar:

```powershell
docker compose down
```

Atualizar imagens:

```powershell
docker compose pull
docker compose up -d
```

## Observacoes

- Nao dependa mais de URL aleatoria do ngrok.
- Com `WEBHOOK_URL` fixa, o n8n registra webhooks sempre no mesmo endereco.
- O volume `./n8n_data` preserva dados e credenciais do n8n.
