$ErrorActionPreference = "Stop"

$ProjectDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$RuntimeDir = Join-Path $ProjectDir "runtime"
$TempWork = Join-Path $env:TEMP ("faturas_embed_build_" + [guid]::NewGuid().ToString("N"))

$PythonEmbedUrl = "https://www.python.org/ftp/python/3.11.9/python-3.11.9-embed-amd64.zip"
$TclTkMsiUrl    = "https://www.python.org/ftp/python/3.11.9/amd64/tcltk.msi"
$GetPipUrl      = "https://bootstrap.pypa.io/get-pip.py"

function Download-File {
    param([string]$Url, [string]$OutFile)
    Write-Host "  Baixando: $Url"
    & curl.exe --ssl-no-revoke -fSL -o $OutFile $Url
    if ($LASTEXITCODE -ne 0 -or -not (Test-Path $OutFile)) {
        Write-Host "  curl falhou, tentando via PowerShell..."
        [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
        Invoke-WebRequest -Uri $Url -OutFile $OutFile -UseBasicParsing
    }
}

try {
    New-Item -ItemType Directory -Path $TempWork -Force | Out-Null

    Write-Host "=========================================================="
    Write-Host "  Montando Runtime Portatil (Python 3.11.9 Embeddable)"
    Write-Host "=========================================================="
    Write-Host ""

    if (Test-Path $RuntimeDir) {
        Write-Host "[1/5] Limpando pasta runtime antiga..."
        Remove-Item -Path $RuntimeDir -Recurse -Force
    } else {
        Write-Host "[1/5] Preparando pasta runtime..."
    }
    New-Item -ItemType Directory -Path $RuntimeDir -Force | Out-Null

    Write-Host "[2/5] Baixando e extraindo Python 3.11.9 Embeddable oficial..."
    $EmbedZip = Join-Path $TempWork "python-embed.zip"
    Download-File -Url $PythonEmbedUrl -OutFile $EmbedZip
    Expand-Archive -Path $EmbedZip -DestinationPath $RuntimeDir -Force

    Write-Host "[3/5] Baixando e integrando Tcl/Tk oficial (para janela desktop)..."
    $TclMsi = Join-Path $TempWork "tcltk.msi"
    $TclExtract = Join-Path $TempWork "tcltk_extracted"
    New-Item -ItemType Directory -Path $TclExtract -Force | Out-Null
    Download-File -Url $TclTkMsiUrl -OutFile $TclMsi

    $msiProc = Start-Process -FilePath "msiexec.exe" -ArgumentList "/a `"$TclMsi`" /qn TARGETDIR=`"$TclExtract`"" -Wait -PassThru
    if ($msiProc.ExitCode -ne 0) {
        throw "Falha ao extrair tcltk.msi (codigo $($msiProc.ExitCode))."
    }

    # Copy DLLs (_tkinter.pyd, tcl86t.dll, tk86t.dll, etc.) into runtime root
    $DllsSrc = Join-Path $TclExtract "DLLs"
    if (Test-Path $DllsSrc) {
        Copy-Item -Path (Join-Path $DllsSrc "*") -Destination $RuntimeDir -Recurse -Force
    }

    # Copy Lib\tkinter into runtime\Lib\tkinter
    $TkLibSrc = Join-Path $TclExtract "Lib\tkinter"
    $RuntimeLib = Join-Path $RuntimeDir "Lib"
    New-Item -ItemType Directory -Path $RuntimeLib -Force | Out-Null
    if (Test-Path $TkLibSrc) {
        Copy-Item -Path $TkLibSrc -Destination $RuntimeLib -Recurse -Force
    }

    # Copy tcl folder into runtime\tcl
    $TclFolderSrc = Join-Path $TclExtract "tcl"
    if (Test-Path $TclFolderSrc) {
        Copy-Item -Path $TclFolderSrc -Destination $RuntimeDir -Recurse -Force
    }

    # Configure python311._pth to enable site-packages, Lib, and src/ (works both in repo and installed folder)
    $PthFile = Join-Path $RuntimeDir "python311._pth"
    $PthContent = @(
        "python311.zip",
        ".",
        "..\src",
        "..\..\src",
        "Lib",
        "Lib\site-packages",
        "import site"
    ) -join "`r`n"
    [System.IO.File]::WriteAllText($PthFile, $PthContent + "`r`n", [System.Text.Encoding]::ASCII)

    Write-Host "[4/5] Instalando pip no runtime portatil..."
    $GetPip = Join-Path $TempWork "get-pip.py"
    Download-File -Url $GetPipUrl -OutFile $GetPip
    $PythonExe = Join-Path $RuntimeDir "python.exe"
    & $PythonExe $GetPip --no-warn-script-location
    if ($LASTEXITCODE -ne 0) {
        throw "Falha ao instalar o pip no runtime portatil."
    }

    Write-Host "[5/5] Instalando bibliotecas (pymupdf, openpyxl, customtkinter, tkinterdnd2)..."
    & $PythonExe -m pip install --no-warn-script-location pymupdf openpyxl customtkinter tkinterdnd2
    if ($LASTEXITCODE -ne 0) {
        throw "Falha ao instalar as bibliotecas no runtime portatil."
    }

    Write-Host ""
    Write-Host "Verificando imports no runtime portatil..."
    & $PythonExe -c "import tkinter, customtkinter, tkinterdnd2, fitz, openpyxl; print('OK: tkinter, customtkinter, tkinterdnd2, pymupdf, openpyxl prontos!')"
    if ($LASTEXITCODE -ne 0) {
        throw "Falha na verificacao final dos modulos."
    }

    Write-Host ""
    Write-Host "=========================================================="
    Write-Host "  Runtime portatil pronto em: $RuntimeDir"
    Write-Host "  Agora voce pode abrir o app com 'abrir_app.bat'"
    Write-Host "  ou criar um atalho na Area de Trabalho com"
    Write-Host "  'criar_atalho_desktop.bat'."
    Write-Host "=========================================================="
}
finally {
    if (Test-Path $TempWork) {
        Remove-Item -Path $TempWork -Recurse -Force -ErrorAction SilentlyContinue
    }
}
