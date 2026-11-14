@echo off
TITLE RT-MSSU College RAG Chatbot Platform Launcher
COLOR 0A

echo =====================================================================
echo   RATAN TATA MAHARASHTRA STATE SKILLS UNIVERSITY (RT-MSSU)
echo   Production-Ready, Self-Hosted RAG Chatbot Platform
echo =====================================================================
echo.

:: 1. Check if Ollama is running, start if needed
echo [*] Checking Ollama AI model runtime...
curl -s http://127.0.0.1:11434/api/tags >nul 2>&1
if %ERRORLEVEL% NEQ 0 (
    echo [!] Starting local Ollama server in a background window...
    start "Ollama Runtime" cmd /k "ollama serve"
    timeout /t 3 /nobreak >nul
) else (
    echo [OK] Ollama is already active on http://127.0.0.1:11434
)

:: 2. Start FastAPI Backend
echo [*] Starting FastAPI Backend on port 8000...
start "FastAPI Backend (Port 8000)" cmd /k "python -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000 --reload"

:: 3. Start Next.js Admin Dashboard Frontend
echo [*] Starting Next.js Admin Dashboard on port 3000...
start "Admin Frontend (Port 3000)" cmd /k "cd frontend && npm run dev"

echo.
echo =====================================================================
echo   PLATFORM SERVICES LAUNCHED SUCCESSFULLY!
echo =====================================================================
echo.
echo   - RT-MSSU College Portal + Chatbot Widget:
echo     http://127.0.0.1:8000/demo
echo.
echo   - Admin SaaS Dashboard (Reference Aesthetic):
echo     http://localhost:3000/login
echo.
echo   - Super Admin Login Credentials:
echo     Email:    admin@college.edu
echo     Password: AdminPassword2026!   (or AdminSecure2026!)
echo.
echo   Press any key to close this launcher (services will keep running).
echo =====================================================================
pause >nul
