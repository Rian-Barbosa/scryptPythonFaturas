@echo off
chcp 65001 >nul
set "PYTHONUTF8=1"
cd /d "%~dp0.."

call :DETECT_PYTHON
if not defined PYTHON_CMD (
    echo [ERRO] Python 3 nao foi encontrado neste computador.
    echo Execute primeiro o arquivo "instalar_requisitos.bat" e tente novamente.
    echo.
    pause
    exit /b 1
)

echo Executando a automacao de faturas...
%PYTHON_CMD% "src\processar_faturas.py"
if errorlevel 1 (
    echo.
    echo [ERRO] A automacao encontrou um problema durante a execucao.
    echo Se faltar alguma biblioteca, execute "instalar_requisitos.bat" novamente.
    echo.
    pause
    exit /b 1
)

echo.
echo Processo concluido! Pressione qualquer tecla para fechar.
pause >nul
exit /b 0

:DETECT_PYTHON
set "PYTHON_CMD="

python -c "import sys; raise SystemExit(0 if sys.version_info[0] >= 3 else 1)" >nul 2>&1
if not errorlevel 1 (
    set "PYTHON_CMD=python"
    exit /b 0
)

py -3 -c "import sys; raise SystemExit(0 if sys.version_info[0] >= 3 else 1)" >nul 2>&1
if not errorlevel 1 (
    set "PYTHON_CMD=py -3"
    exit /b 0
)

for /d %%D in ("%LOCALAPPDATA%\Programs\Python\Python3*") do (
    if exist "%%D\python.exe" (
        "%%D\python.exe" -c "import sys; raise SystemExit(0 if sys.version_info[0] >= 3 else 1)" >nul 2>&1
        if not errorlevel 1 (
            set "PYTHON_CMD="%%D\python.exe""
            exit /b 0
        )
    )
)

for /d %%D in ("%ProgramFiles%\Python3*") do (
    if exist "%%D\python.exe" (
        "%%D\python.exe" -c "import sys; raise SystemExit(0 if sys.version_info[0] >= 3 else 1)" >nul 2>&1
        if not errorlevel 1 (
            set "PYTHON_CMD="%%D\python.exe""
            exit /b 0
        )
    )
)

exit /b 1
