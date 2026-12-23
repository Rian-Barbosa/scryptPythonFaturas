import hashlib
import importlib.util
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
MANIFEST_ASSET_NAME = "manifest.json"

RELEASE_API_URL = (
    f"https://api.github.com/repos/{GITHUB_OWNER}/{GITHUB_REPO}/releases/latest"
)
COMMITS_API_URL = (
    f"https://api.github.com/repos/{GITHUB_OWNER}/{GITHUB_REPO}/commits/main"
)
RAW_BASE_URL = (
    f"https://raw.githubusercontent.com/{GITHUB_OWNER}/{GITHUB_REPO}"
)
RELEASES_PAGE_URL = (
    f"https://github.com/{GITHUB_OWNER}/{GITHUB_REPO}/releases/latest"
)
USER_AGENT = "ProcessadorDeFaturas-Updater/1.1"

MANAGED_SRC_FILES = [
    "src/app_faturas.py",
    "src/processar_faturas.py",
    "src/updater.py",
    "src/assets/app_icon.ico",
]


def is_frozen_exe():
    """Return True when running as a compiled PyInstaller .exe."""
    return bool(getattr(sys, "frozen", False))


def get_project_root():
    """Return project/install root directory containing src/."""
    if is_frozen_exe():
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def compute_file_sha256(file_path):
    """Compute lowercase SHA-256 hex digest of a local file."""
    sha = hashlib.sha256()
    with open(file_path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            sha.update(chunk)
    return sha.hexdigest().lower()


def format_size(size_bytes):
    """Format byte size nicely (KB or MB)."""
    if size_bytes < 1024:
        return f"{size_bytes} B"
    if size_bytes < 1024 * 1024:
        return f"{size_bytes / 1024:.1f} KB"
    return f"{size_bytes / (1024 * 1024):.1f} MB"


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


def _http_get_bytes(url, timeout=30):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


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


def _check_lightweight_src_updates(current_version, release=None):
    """Check per-file SHA-256 differences for installed/portable mode (downloads only changed files)."""
    root_dir = get_project_root()
    manifest = None
    tag_name = "main"
    release_name = "Última versão"
    updated_at_fmt = "desconhecida"
    remote_commit = None

    # 1. Prefer manifest.json from latest GitHub Release if available
    if release:
        tag_name = release.get("tag_name") or "latest"
        release_name = release.get("name") or tag_name
        updated_at_fmt = _format_iso_date(release.get("published_at"))
        assets = release.get("assets", [])
        manifest_asset = next(
            (a for a in assets if a.get("name", "").lower() == MANIFEST_ASSET_NAME.lower()),
            None,
        )
        if manifest_asset and manifest_asset.get("browser_download_url"):
            try:
                manifest = _http_get_json(manifest_asset["browser_download_url"], timeout=12)
                remote_commit = manifest.get("commit")
                if manifest.get("built_at"):
                    updated_at_fmt = _format_iso_date(manifest["built_at"])
            except Exception:
                manifest = None

    changed_files = []

    if manifest and isinstance(manifest.get("files"), list):
        commit_ref = manifest.get("commit") or "main"
        for entry in manifest["files"]:
            rel_path = entry["path"].replace("\\", "/")
            remote_sha = str(entry["sha256"]).lower()
            remote_size = int(entry.get("size") or 0)
            local_path = os.path.join(root_dir, *rel_path.split("/"))
            local_sha = compute_file_sha256(local_path) if os.path.exists(local_path) else None
            if local_sha != remote_sha:
                changed_files.append(
                    {
                        "path": rel_path,
                        "sha256": remote_sha,
                        "size": remote_size,
                        "url": f"{RAW_BASE_URL}/{commit_ref}/{rel_path}",
                    }
                )
    else:
        # Fallback: inspect latest commit on main directly and compare managed files
        try:
            commit_info = _http_get_json(COMMITS_API_URL, timeout=15)
            remote_commit = commit_info.get("sha")
            commit_date = commit_info.get("commit", {}).get("committer", {}).get("date")
            if commit_date:
                updated_at_fmt = _format_iso_date(commit_date)
        except Exception as exc:
            raise RuntimeError(
                "Sem conexão com a internet ou erro ao consultar o GitHub."
            ) from exc

        ref = remote_commit or "main"
        for rel_path in MANAGED_SRC_FILES:
            url = f"{RAW_BASE_URL}/{ref}/{rel_path}"
            try:
                data = _http_get_bytes(url, timeout=15)
            except Exception:
                continue
            remote_sha = hashlib.sha256(data).hexdigest().lower()
            local_path = os.path.join(root_dir, *rel_path.split("/"))
            local_sha = compute_file_sha256(local_path) if os.path.exists(local_path) else None
            if local_sha != remote_sha:
                changed_files.append(
                    {
                        "path": rel_path,
                        "sha256": remote_sha,
                        "size": len(data),
                        "url": url,
                    }
                )

    required_packages = []
    if manifest and isinstance(manifest.get("packages"), list):
        required_packages = [str(p).strip() for p in manifest["packages"] if str(p).strip()]
    else:
        required_packages = ["tkinterdnd2"]

    missing_packages = [
        pkg for pkg in required_packages if importlib.util.find_spec(pkg) is None
    ]

    total_delta_bytes = sum(f["size"] for f in changed_files)
    if missing_packages:
        total_delta_bytes += len(missing_packages) * 820 * 1024
    update_available = len(changed_files) > 0 or len(missing_packages) > 0

    if update_available:
        n = len(changed_files)
        plural = "arquivo modificado" if n == 1 else "arquivos modificados"
        reason = f"{n} {plural} ({format_size(total_delta_bytes)})."
    else:
        reason = "Você já está usando a versão mais recente."

    return {
        "mode": "files",
        "update_available": update_available,
        "can_self_update": True,
        "current_version": current_version,
        "tag_name": tag_name,
        "release_name": release_name,
        "updated_at": updated_at_fmt,
        "size_bytes": total_delta_bytes,
        "changed_files": changed_files,
        "missing_packages": missing_packages,
        "remote_commit": remote_commit,
        "reason": reason,
        "releases_page": RELEASES_PAGE_URL,
    }


def _check_exe_updates(current_version, release):
    """Check full .exe replacement for standalone PyInstaller --onefile mode."""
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

    local_exe = sys.executable
    local_sha256 = None
    if remote_sha256:
        local_sha256 = compute_file_sha256(local_exe)
        update_available = local_sha256 != remote_sha256
    else:
        update_available = bool(size_bytes and os.path.getsize(local_exe) != size_bytes)

    reason = (
        f"Nova versão disponível ({format_size(size_bytes)})."
        if update_available
        else "Você já está usando a versão mais recente."
    )

    return {
        "mode": "exe",
        "update_available": update_available,
        "can_self_update": True,
        "current_version": current_version,
        "tag_name": tag_name,
        "release_name": release_name,
        "updated_at": updated_at_fmt,
        "size_bytes": size_bytes,
        "download_url": download_url,
        "remote_sha256": remote_sha256,
        "local_sha256": local_sha256,
        "remote_commit": remote_commit,
        "changed_files": [],
        "reason": reason,
        "releases_page": RELEASES_PAGE_URL,
    }


def check_for_updates(current_version):
    """Query GitHub and detect updates (lightweight per-file in installed/portable mode, or full .exe in frozen mode)."""
    release = None
    try:
        release = _http_get_json(RELEASE_API_URL)
    except urllib.error.HTTPError as exc:
        if is_frozen_exe():
            if exc.code == 404:
                raise RuntimeError("Nenhuma atualização disponível no momento.") from exc
            raise RuntimeError(f"Erro ao verificar atualizações (HTTP {exc.code}).") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(
            "Sem conexão com a internet ou bloqueio de rede ao acessar o GitHub."
        ) from exc

    if is_frozen_exe():
        return _check_exe_updates(current_version, release)
    return _check_lightweight_src_updates(current_version, release)


def apply_lightweight_files_update(changed_files, missing_packages=None, progress_callback=None):
    """Download only changed files (KB-sized), install any missing packages, and apply atomically."""
    missing_packages = list(missing_packages or [])
    if not changed_files and not missing_packages:
        return False

    root_dir = get_project_root()
    total_bytes = sum(max(int(f.get("size") or 0), 1) for f in changed_files)
    downloaded_total = 0
    staged = []

    try:
        for entry in changed_files:
            rel_path = entry["path"]
            expected_sha = entry.get("sha256")
            data = _http_get_bytes(entry["url"], timeout=30)

            if expected_sha:
                actual_sha = hashlib.sha256(data).hexdigest().lower()
                if actual_sha != expected_sha.lower():
                    raise RuntimeError(
                        "O arquivo baixado parece corrompido. Tente atualizar novamente."
                    )

            target_path = os.path.join(root_dir, *rel_path.split("/"))
            os.makedirs(os.path.dirname(target_path), exist_ok=True)
            tmp_path = target_path + ".update_tmp"
            with open(tmp_path, "wb") as f:
                f.write(data)
            staged.append((tmp_path, target_path))

            downloaded_total += len(data)
            if progress_callback:
                progress_callback(downloaded_total, max(total_bytes, downloaded_total))

        for tmp_path, target_path in staged:
            os.replace(tmp_path, target_path)

        if missing_packages:
            py_exe = sys.executable
            if py_exe.lower().endswith("pythonw.exe"):
                candidate = py_exe[:-11] + "python.exe"
                if os.path.exists(candidate):
                    py_exe = candidate
            create_no_window = 0x08000000
            proc = subprocess.run(
                [py_exe, "-m", "pip", "install", "--no-warn-script-location", *missing_packages],
                capture_output=True,
                text=True,
                creationflags=create_no_window,
                timeout=120,
            )
            if proc.returncode != 0:
                raise RuntimeError("Não foi possível instalar os recursos extras da atualização.")
    except Exception:
        for tmp_path, _ in staged:
            if os.path.exists(tmp_path):
                try:
                    os.remove(tmp_path)
                except OSError:
                    pass
        raise

    return True


def restart_script_app():
    """Relaunch the current Python desktop app cleanly."""
    root_dir = get_project_root()
    app_script = os.path.join(root_dir, "src", "app_faturas.py")
    python_exe = sys.executable
    # Prefer pythonw.exe so no console window flashes on restart
    if python_exe.lower().endswith("python.exe"):
        candidate = python_exe[:-10] + "pythonw.exe"
        if os.path.exists(candidate):
            python_exe = candidate

    subprocess.Popen(
        [python_exe, app_script],
        cwd=root_dir,
        close_fds=True,
    )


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
                "O arquivo baixado parece corrompido. Tente atualizar novamente."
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
        'set "_MEIPASS="\r\n'
        'set "_MEIPASS2="\r\n'
        'set "TCL_LIBRARY="\r\n'
        'set "TK_LIBRARY="\r\n'
        'set "PYINSTALLER_RESET_ENVIRONMENT=1"\r\n'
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
