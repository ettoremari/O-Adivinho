@echo off
chcp 65001 >nul
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Ambiente virtual nao encontrado.
  echo Crie com: python -m venv .venv
  echo Instale com: .venv\Scripts\python.exe -m pip install -r requirements_agente.txt
  pause
  exit /b 1
)
.venv\Scripts\python.exe agentes_duplos.py
pause
