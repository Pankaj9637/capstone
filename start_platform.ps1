# RT-MSSU College RAG Chatbot Platform Launcher for PowerShell
Write-Host "=====================================================================" -ForegroundColor Cyan
Write-Host "  RATAN TATA MAHARASHTRA STATE SKILLS UNIVERSITY (RT-MSSU)" -ForegroundColor Yellow
Write-Host "  Production-Ready, Self-Hosted RAG Chatbot Platform" -ForegroundColor Cyan
Write-Host "=====================================================================" -ForegroundColor Cyan
Write-Host ""

# 1. Check Ollama
Write-Host "[*] Checking Ollama AI model runtime..." -ForegroundColor Gray
try {
    $ollamaCheck = Invoke-RestMethod -Uri "http://127.0.0.1:11434/api/tags" -Method Get -TimeoutSec 2 -ErrorAction Stop
    Write-Host "[OK] Ollama is active on http://127.0.0.1:11434" -ForegroundColor Green
} catch {
    Write-Host "[!] Launching Ollama in a separate window..." -ForegroundColor Yellow
    Start-Process powershell -ArgumentList "-NoExit", "-Command", "ollama serve"
    Start-Sleep -Seconds 3
}

# 2. Start FastAPI Backend
Write-Host "[*] Starting FastAPI Backend on port 8000..." -ForegroundColor Gray
Start-Process powershell -ArgumentList "-NoExit", "-Command", "Set-Location '$PSScriptRoot'; python -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000 --reload"

# 3. Start Next.js Admin Frontend
Write-Host "[*] Starting Next.js Admin Dashboard on port 3000..." -ForegroundColor Gray
Start-Process powershell -ArgumentList "-NoExit", "-Command", "Set-Location '$PSScriptRoot/frontend'; npm run dev"

Start-Sleep -Seconds 2

Write-Host ""
Write-Host "=====================================================================" -ForegroundColor Green
Write-Host "  PLATFORM SERVICES LAUNCHED SUCCESSFULLY!" -ForegroundColor Green
Write-Host "=====================================================================" -ForegroundColor Green
Write-Host ""
Write-Host "  - RT-MSSU College Portal + Chatbot Widget:" -ForegroundColor White
Write-Host "    http://127.0.0.1:8000/demo" -ForegroundColor Cyan
Write-Host ""
Write-Host "  - Admin SaaS Dashboard (Reference Aesthetic):" -ForegroundColor White
Write-Host "    http://localhost:3000/login" -ForegroundColor Cyan
Write-Host ""
Write-Host "  - Super Admin Login Credentials:" -ForegroundColor White
Write-Host "    Email:    admin@college.edu" -ForegroundColor Yellow
Write-Host "    Password: AdminPassword2026!  (or AdminSecure2026!)" -ForegroundColor Yellow
Write-Host ""
Write-Host "=====================================================================" -ForegroundColor Green
