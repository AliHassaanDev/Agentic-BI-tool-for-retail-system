# Launch HoloViz Lumen AI Explorer on the Retail Star Schema dummy warehouse
$ErrorActionPreference = "Stop"

if (-not (Test-Path ".venv\Scripts\python.exe")) {
    Write-Error "Virtual environment not found. Create it and install requirements.txt first."
}

if (-not (Test-Path "data\retail_dw.duckdb")) {
    Write-Host "Generating dummy retail star schema data..."
    & .\.venv\Scripts\python.exe scripts\generate_dummy_data.py
}

if (-not (Test-Path ".env") -and -not $env:GEMINI_API_KEY -and -not $env:GOOGLE_API_KEY) {
    Write-Warning "No .env file or GEMINI_API_KEY detected. Copy .env.example to .env and add your Gemini API key."
}

& .\.venv\Scripts\panel.exe serve app.py --show --port 5006
