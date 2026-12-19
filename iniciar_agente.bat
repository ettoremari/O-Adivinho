@echo off
chcp 65001 >nul
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Ambiente virtual nao encontrado.
  echo Execute primeiro: python -m venv .venv
  echo Depois: .venv\Scripts\activate
  echo E: pip install -r requirements_agente.txt
  pause
  exit /b 1
)
.venv\Scripts\python.exe agente_autonomo.py
pause
