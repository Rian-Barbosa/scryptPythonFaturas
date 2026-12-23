@echo off
chcp 65001 >nul
cd /d "%~dp0"

if not exist "%~dp0runtime\pythonw.exe" (
    echo [AVISO] A pasta "runtime" ainda nao existe.
    echo Execute primeiro o arquivo "preparar_app_portatil.bat".
    echo.
    pause
    exit /b 1
)

powershell -NoProfile -ExecutionPolicy Bypass -Command ^
    "$AppDir = (Resolve-Path '%~dp0').Path; " ^
    "$RootDir = (Resolve-Path (Join-Path $AppDir '..')).Path; " ^
    "$WshShell = New-Object -ComObject WScript.Shell; " ^
    "$Desktop = [Environment]::GetFolderPath('Desktop'); " ^
    "$Shortcut = $WshShell.CreateShortcut((Join-Path $Desktop 'Processador de Faturas.lnk')); " ^
    "$Shortcut.TargetPath = (Join-Path $AppDir 'runtime\pythonw.exe'); " ^
    "$Shortcut.Arguments = '\"' + (Join-Path $RootDir 'src\app_faturas.py') + '\"'; " ^
    "$Shortcut.WorkingDirectory = $RootDir; " ^
    "$Shortcut.Description = 'Processador de Faturas PDF para Excel'; " ^
    "$Shortcut.IconLocation = (Join-Path $RootDir 'src\assets\app_icon.ico') + ',0'; " ^
    "$Shortcut.Save()"

if errorlevel 1 (
    echo [ERRO] Nao foi possivel criar o atalho na Area de Trabalho.
    pause
    exit /b 1
)

echo.
echo [OK] Atalho "Processador de Faturas" criado na Area de Trabalho!
echo Agora basta dar duplo clique nele para abrir o aplicativo sem tela preta.
echo.
pause
exit /b 0
