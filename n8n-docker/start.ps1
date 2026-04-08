param(
    [switch]$Pull
)

$ErrorActionPreference = "Stop"

if (!(Test-Path ".env")) {
    Write-Host "Arquivo .env nao encontrado. Criando a partir de .env.example..."
    Copy-Item ".env.example" ".env"
    Write-Host "Edite o arquivo .env e rode novamente este script."
    exit 1
}

if ($Pull) {
    docker compose pull
}

docker compose up -d
docker compose ps

Write-Host ""
Write-Host "Stack iniciada. Logs em tempo real:"
Write-Host "  docker compose logs -f n8n"
Write-Host "  docker compose logs -f cloudflared"
