@echo off
chcp 65001 >nul
title Servidor BeloBridge - Puerto 8050
echo =====================================================================
echo  INICIANDO BELOBRIDGE - DEMO EN VIVO (HACKATHON 30X & MAKERS)
echo =====================================================================
echo  Equipo: PasoCero (@joseramirez2861, @odramathison, @ricardomatute)
echo  Reto: Plata sin Fronteras (Sponsor: Belo)
echo ---------------------------------------------------------------------

cd /d "%~dp0\backend"
echo 1. Iniciando servidor FastAPI en segundo plano...
start "BeloBridge_Server" /min python -m uvicorn main:app --host 127.0.0.1 --port 8050
timeout /t 2 /nobreak >nul

echo 2. Abriendo navegador en http://127.0.0.1:8050 ...
start "" "http://127.0.0.1:8050"

echo.
echo =====================================================================
echo  BeloBridge activo en http://127.0.0.1:8050
echo  Deja esta ventana abierta mientras utilices la demo.
echo =====================================================================
pause
