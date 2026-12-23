@echo off
chcp 65001 >nul
cd /d "%~dp0"

echo Preparando o ambiente portatil do Processador de Faturas...
echo.

powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0montar_runtime_embeddable.ps1"
if errorlevel 1 (
    echo.
    echo [ERRO] Nao foi possivel montar o runtime portatil.
    echo Verifique as mensagens acima e tente novamente.
    echo.
    pause
    exit /b 1
)

echo.
pause
exit /b 0
