@echo off
chcp 65001 >nul
cd /d "%~dp0"

set "PY_EXE=%~dp0..\versao_app\runtime\python.exe"
if not exist "%PY_EXE%" (
    echo [AVISO] Runtime em versao_app\runtime nao encontrado. Tentando Python do sistema...
    set "PY_EXE=python"
)

echo ====================================================
echo   Gerando Executavel Unico (ProcessadorDeFaturas.exe)
echo ====================================================
echo.

"%PY_EXE%" -m pip show pyinstaller >nul 2>&1
if errorlevel 1 (
    echo Instalando PyInstaller...
    "%PY_EXE%" -m pip install --no-warn-script-location pyinstaller
    if errorlevel 1 (
        echo [ERRO] Falha ao instalar PyInstaller.
        pause
        exit /b 1
    )
)

echo Compilando em modo --onefile (arquivo unico)...
echo.

"%PY_EXE%" -m PyInstaller ^
    --noconfirm ^
    --clean ^
    --windowed ^
    --onefile ^
    --name "ProcessadorDeFaturas" ^
    --icon "%~dp0..\src\assets\app_icon.ico" ^
    --add-data "%~dp0..\src\assets\app_icon.ico;assets" ^
    --paths "%~dp0..\src" ^
    --collect-all customtkinter ^
    --collect-all tkinterdnd2 ^
    --distpath "%~dp0dist" ^
    --workpath "%~dp0build" ^
    --specpath "%~dp0build" ^
    "%~dp0..\src\app_faturas.py"

if errorlevel 1 (
    echo.
    echo [ERRO] Falha ao gerar o executavel.
    pause
    exit /b 1
)

echo.
echo ====================================================
echo   Build concluido com sucesso!
echo   Executavel unico pronto em:
echo   versao_exe\dist\ProcessadorDeFaturas.exe
echo ====================================================
echo.
pause
exit /b 0
