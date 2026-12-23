@echo off
chcp 65001 >nul
cd /d "%~dp0"

echo ====================================================
echo   Instalador de Requisitos para Automacao de Faturas
echo ====================================================
echo.

call :DETECT_PYTHON
if defined PYTHON_CMD goto :INSTALL_LIBS

:INSTALL_PYTHON
echo [AVISO] Python 3 nao foi encontrado no sistema.
echo Baixando o instalador oficial do Python 3.11.9...
echo Aguarde um instante...
echo.

set "PYTHON_URL=https://www.python.org/ftp/python/3.11.9/python-3.11.9-amd64.exe"
set "INSTALLER=%TEMP%\python-3.11.9-amd64.exe"

if exist "%INSTALLER%" del /f /q "%INSTALLER%" >nul 2>&1

rem Tenta baixar com curl (evitando falha de revogacao SSL em redes corporativas)
curl --ssl-no-revoke -fSL -o "%INSTALLER%" "%PYTHON_URL%"
if errorlevel 1 goto :TRY_POWERSHELL
if exist "%INSTALLER%" goto :RUN_INSTALLER

:TRY_POWERSHELL
echo.
echo [AVISO] Download via curl falhou. Tentando via PowerShell...
powershell -NoProfile -ExecutionPolicy Bypass -Command "[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12; Invoke-WebRequest -Uri $env:PYTHON_URL -OutFile $env:INSTALLER -UseBasicParsing"
if errorlevel 1 goto :DOWNLOAD_FAILED
if not exist "%INSTALLER%" goto :DOWNLOAD_FAILED

:RUN_INSTALLER
echo.
echo [INFO] Instalador baixado com sucesso!
echo.
echo ==========================================================
echo   ATENCAO: Na janela que vai abrir, confirme que:
echo   [x] A caixinha "Add python.exe to PATH" esteja marcada
echo   [x] Clique em "Install Now"
echo ==========================================================
echo.
pause

echo Iniciando o instalador...
start /wait "" "%INSTALLER%" PrependPath=1

rem Limpa o instalador baixado
if exist "%INSTALLER%" del /f /q "%INSTALLER%" >nul 2>&1

rem Tenta detectar o Python recem-instalado para ja instalar as bibliotecas agora
call :DETECT_PYTHON
if defined PYTHON_CMD goto :INSTALL_LIBS

echo.
echo [INFO] Instalacao do Python concluida!
echo IMPORTANTISSIMO: Como o Python acabou de ser instalado, voce precisa:
echo 1. Fechar esta janela do CMD.
echo 2. Abrir novamente o "instalar_requisitos.bat" para instalar as bibliotecas.
echo.
pause
exit /b 0

:DOWNLOAD_FAILED
echo.
echo [ERRO] Falha ao baixar o instalador do Python.
echo Verifique sua conexao com a internet, proxy ou antivirus.
echo Voce pode baixar manualmente em: https://www.python.org/downloads/
echo ATENCAO: Lembre-se de marcar a opcao "Add python.exe to PATH" na instalacao.
echo.
pause
exit /b 1

:INSTALL_LIBS
echo [INFO] Python detectado com sucesso: %PYTHON_CMD%
echo Instalando as bibliotecas necessarias: pymupdf e openpyxl...
echo.

%PYTHON_CMD% -m pip install --upgrade pip
if errorlevel 1 (
    echo [AVISO] Nao foi possivel atualizar o pip. Tentando instalar as bibliotecas mesmo assim...
    echo.
)

%PYTHON_CMD% -m pip install pymupdf openpyxl
if errorlevel 1 (
    echo.
    echo [ERRO] Falha ao instalar as bibliotecas pymupdf e openpyxl.
    echo Verifique sua conexao com a internet ou permissoes de rede e tente novamente.
    echo.
    pause
    exit /b 1
)

echo.
echo ====================================================
echo   Tudo pronto! As dependencias foram instaladas.
echo   Agora voce ja pode rodar o script clicando em
echo   "rodar_automacao.bat".
echo ====================================================
echo.
pause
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
