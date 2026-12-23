import hashlib
import json
import os
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
from datetime import datetime

GITHUB_OWNER = "Rian-Barbosa"
GITHUB_REPO = "scryptPythonFaturas"
EXE_ASSET_NAME = "ProcessadorDeFaturas.exe"
VERSION_ASSET_NAME = "version.json"

RELEASE_API_URL = (
    f"https://api.github.com/repos/{GITHUB_OWNER}/{GITHUB_REPO}/releases/latest"
)
RELEASES_PAGE_URL = (
    f"https://github.com/{GITHUB_OWNER}/{GITHUB_REPO}/releases/latest"
)
USER_AGENT = "ProcessadorDeFaturas-Updater/1.0"


def is_frozen_exe():
    """Return True when running as a compiled PyInstaller .exe."""
    return bool(getattr(sys, "frozen", False))


def compute_file_sha256(file_path):
    """Compute lowercase SHA-256 hex digest of a local file."""
    sha = hashlib.sha256()
    with open(file_path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            sha.update(chunk)
    return sha.hexdigest().lower()


def _http_get_json(url, timeout=15):
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "application/vnd.github+json",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _format_iso_date(iso_str):
    if not iso_str:
        return "desconhecida"
    try:
        dt = datetime.fromisoformat(iso_str.replace("Z", "+00:00"))
        return dt.astimezone().strftime("%d/%m/%Y %H:%M")
    except Exception:
        return iso_str


def _extract_sha256_from_digest(digest_str):
    if not digest_str or not isinstance(digest_str, str):
        return None
    if digest_str.lower().startswith("sha256:"):
        return digest_str.split(":", 1)[1].strip().lower()
    return None


def check_for_updates(current_version):
    """Query GitHub latest release and compare against the running executable."""
    try:
        release = _http_get_json(RELEASE_API_URL)
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            raise RuntimeError(
                "Nenhuma release foi publicada ainda no GitHub."
            ) from exc
        raise RuntimeError(
            f"Erro ao consultar o GitHub (HTTP {exc.code})."
        ) from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(
            "Sem conexão com a internet ou bloqueio de rede ao acessar o GitHub."
        ) from exc

    assets = release.get("assets", [])
    exe_asset = next(
        (a for a in assets if a.get("name", "").lower() == EXE_ASSET_NAME.lower()),
        None,
    )
    if not exe_asset:
        raise RuntimeError(
            f"A última release não contém o arquivo '{EXE_ASSET_NAME}'."
        )

    remote_sha256 = _extract_sha256_from_digest(exe_asset.get("digest"))
    remote_commit = None

    # Optional version.json asset for extra metadata / guaranteed SHA-256
    version_asset = next(
        (a for a in assets if a.get("name", "").lower() == VERSION_ASSET_NAME.lower()),
        None,
    )
    if version_asset and version_asset.get("browser_download_url"):
        try:
            vmeta = _http_get_json(version_asset["browser_download_url"], timeout=10)
            if not remote_sha256 and vmeta.get("sha256"):
                remote_sha256 = str(vmeta["sha256"]).strip().lower()
            remote_commit = vmeta.get("commit")
        except Exception:
            pass

    tag_name = release.get("tag_name") or "latest"
    release_name = release.get("name") or tag_name
    updated_at = exe_asset.get("updated_at") or release.get("published_at")
    updated_at_fmt = _format_iso_date(updated_at)
    size_bytes = int(exe_asset.get("size") or 0)
    download_url = exe_asset.get("browser_download_url")

    local_sha256 = None
    update_available = False
    reason = ""

    if is_frozen_exe():
        local_exe = sys.executable
        if remote_sha256:
            local_sha256 = compute_file_sha256(local_exe)
            if local_sha256 == remote_sha256:
                update_available = False
                reason = "Você já está usando a versão mais recente."
            else:
                update_available = True
                reason = "Há uma nova versão disponível para download."
        else:
            # Fallback if neither GitHub digest nor version.json is present
            local_size = os.path.getsize(local_exe)
            if size_bytes and local_size != size_bytes:
                update_available = True
                reason = "Há uma nova versão disponível para download."
            else:
                update_available = False
                reason = "Você já está usando a versão mais recente."
    else:
        update_available = False
        reason = (
            "A atualização automática do .exe só funciona ao executar o "
            "arquivo ProcessadorDeFaturas.exe."
        )

    return {
        "update_available": update_available,
        "can_self_update": is_frozen_exe(),
        "current_version": current_version,
        "tag_name": tag_name,
        "release_name": release_name,
        "updated_at": updated_at_fmt,
        "size_bytes": size_bytes,
        "download_url": download_url,
        "remote_sha256": remote_sha256,
        "local_sha256": local_sha256,
        "remote_commit": remote_commit,
        "reason": reason,
        "releases_page": RELEASES_PAGE_URL,
    }


def download_update(download_url, expected_sha256=None, progress_callback=None):
    """Download the updated .exe to a temporary file and validate its integrity."""
    if not download_url:
        raise ValueError("URL de download da atualização inválida.")

    temp_exe = os.path.join(
        tempfile.gettempdir(),
        f"ProcessadorDeFaturas_update_{os.getpid()}.exe",
    )

    req = urllib.request.Request(download_url, headers={"User-Agent": USER_AGENT})
    downloaded = 0

    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            total_size = int(resp.headers.get("Content-Length") or 0)
            with open(temp_exe, "wb") as out:
                while True:
                    chunk = resp.read(65536)
                    if not chunk:
                        break
                    out.write(chunk)
                    downloaded += len(chunk)
                    if progress_callback:
                        progress_callback(downloaded, total_size)
    except Exception as exc:
        if os.path.exists(temp_exe):
            try:
                os.remove(temp_exe)
            except OSError:
                pass
        raise RuntimeError(f"Falha ao baixar a atualização: {exc}") from exc

    if downloaded < 1024 * 1024:
        try:
            os.remove(temp_exe)
        except OSError:
            pass
        raise RuntimeError("O arquivo baixado parece incompleto ou corrompido.")

    if expected_sha256:
        actual_sha256 = compute_file_sha256(temp_exe)
        if actual_sha256 != expected_sha256.lower():
            try:
                os.remove(temp_exe)
            except OSError:
                pass
            raise RuntimeError(
                "Falha na verificação de integridade (SHA-256) do arquivo baixado."
            )

    return temp_exe


def apply_exe_update_and_restart(new_exe_path):
    """Spawn a detached helper script that swaps the .exe after exit and relaunches it."""
    if not is_frozen_exe():
        raise RuntimeError("Este recurso só pode ser executado na versão .exe.")

    target_exe = os.path.abspath(sys.executable)
    target_dir = os.path.dirname(target_exe)
    pid = os.getpid()
    bat_path = os.path.join(
        tempfile.gettempdir(),
        f"atualizar_processador_faturas_{pid}.bat",
    )

    bat_content = (
        "@echo off\r\n"
        "chcp 65001 >nul\r\n"
        "setlocal enabledelayedexpansion\r\n"
        "set \"_MEIPASS=\"\r\n"
        "set \"_MEIPASS2=\"\r\n"
        "set \"TCL_LIBRARY=\"\r\n"
        "set \"TK_LIBRARY=\"\r\n"
        "set \"PYINSTALLER_RESET_ENVIRONMENT=1\"\r\n"
        f'set "TARGET={target_exe}"\r\n'
        f'set "TARGET_DIR={target_dir}"\r\n'
        f'set "NEW_EXE={os.path.abspath(new_exe_path)}"\r\n'
        f'set "OLD_PID={pid}"\r\n'
        "set /a TRIES=0\r\n"
        ":WAIT_EXIT\r\n"
        'tasklist /FI "PID eq %OLD_PID%" 2>NUL | find /I "%OLD_PID%" >NUL\r\n'
        "if not errorlevel 1 (\r\n"
        "    set /a TRIES+=1\r\n"
        "    if !TRIES! lss 30 (\r\n"
        "        timeout /t 1 /nobreak >NUL\r\n"
        "        goto :WAIT_EXIT\r\n"
        "    )\r\n"
        ")\r\n"
        "timeout /t 2 /nobreak >NUL\r\n"
        'move /y "%NEW_EXE%" "%TARGET%" >NUL 2>&1\r\n'
        "if errorlevel 1 (\r\n"
        '    copy /y "%NEW_EXE%" "%TARGET%" >NUL 2>&1\r\n'
        '    del /f /q "%NEW_EXE%" >NUL 2>&1\r\n'
        ")\r\n"
        'start "" /D "%TARGET_DIR%" "%TARGET%"\r\n'
        'del /f /q "%~f0" >NUL 2>&1\r\n'
    )

    with open(bat_path, "w", encoding="utf-8") as f:
        f.write(bat_content)

    # Clean PyInstaller temporary environment variables so the relaunched .exe unpacks cleanly
    clean_env = os.environ.copy()
    for var in ("_MEIPASS", "_MEIPASS2", "TCL_LIBRARY", "TK_LIBRARY"):
        clean_env.pop(var, None)
    clean_env["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
    if "PATH" in clean_env:
        clean_env["PATH"] = os.pathsep.join(
            p for p in clean_env["PATH"].split(os.pathsep) if "_MEI" not in p
        )

    create_no_window = 0x08000000
    subprocess.Popen(
        ["cmd.exe", "/c", bat_path],
        env=clean_env,
        creationflags=create_no_window,
        close_fds=True,
    )
