@echo off
cd /d "%~dp0.."

if exist "%~dp0runtime\pythonw.exe" (
    start "" "%~dp0runtime\pythonw.exe" "%~dp0..\src\app_faturas.py"
    exit /b 0
)

where pythonw >nul 2>&1
if not errorlevel 1 (
    start "" pythonw "%~dp0..\src\app_faturas.py"
    exit /b 0
)

where pyw >nul 2>&1
if not errorlevel 1 (
    start "" pyw -3 "%~dp0..\src\app_faturas.py"
    exit /b 0
)

echo [AVISO] O ambiente portatil ainda nao foi preparado.
echo Execute primeiro o arquivo "preparar_app_portatil.bat" dentro de "versao_app".
echo.
pause
exit /b 1
