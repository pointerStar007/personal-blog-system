if (-not (Test-Path ".env")) {
  Copy-Item ".env.example" ".env"
  Write-Host "Copied .env.example to .env. Please review APP_SECRET_KEY before production."
}

python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

