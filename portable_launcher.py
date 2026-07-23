"""Lanzador estable y autoactualizable para la distribución portable de Windows."""

from __future__ import annotations

import json
import os
import runpy
import shutil
import ssl
import sys
import tempfile
import traceback
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

import certifi
import tkinter as tk
from tkinter import messagebox


RUNTIME_DIR = (
    Path(sys.executable).resolve().parent
    if getattr(sys, "frozen", False)
    else Path(__file__).resolve().parent
)
APP_DIR = RUNTIME_DIR / "app"
USERDATA_DIR = RUNTIME_DIR / "userdata"
LAUNCHER_CONFIG = RUNTIME_DIR / "launcher.json"
VERSION_FILE = APP_DIR / ".portable-version.json"
UPDATE_LOG = USERDATA_DIR / "actualizaciones.log"


def _log(message: str) -> None:
    USERDATA_DIR.mkdir(parents=True, exist_ok=True)
    with UPDATE_LOG.open("a", encoding="utf-8") as file:
        file.write(message.replace("\n", " ").strip() + "\n")


def _read_env_file(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    if not path.exists():
        return values
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            values[key.strip()] = value.strip().strip('"').strip("'")
    return values


def _request(url: str, token: str) -> urllib.request.Request:
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "IA-Local-DOS-Portable",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return urllib.request.Request(url, headers=headers)


def _safe_extract(archive: zipfile.ZipFile, destination: Path) -> None:
    root = destination.resolve()
    for item in archive.infolist():
        target = (destination / item.filename).resolve()
        if root != target and root not in target.parents:
            raise ValueError("El ZIP de actualización contiene una ruta insegura.")
    archive.extractall(destination)


def _installed_sha() -> str:
    try:
        return str(json.loads(VERSION_FILE.read_text(encoding="utf-8")).get("commit", ""))
    except (OSError, ValueError, TypeError):
        return ""


def _update_application() -> None:
    settings = json.loads(LAUNCHER_CONFIG.read_text(encoding="utf-8-sig"))
    repository = str(settings["repository"])
    branch = str(settings.get("branch", "master"))
    timeout = max(5, int(settings.get("timeout_seconds", 20)))
    secrets = _read_env_file(USERDATA_DIR / "secrets.env")
    token = (
        os.environ.get("IA_LOCAL_DOS_GITHUB_TOKEN", "").strip()
        or secrets.get("IA_LOCAL_DOS_GITHUB_TOKEN", "").strip()
    )
    context = ssl.create_default_context(cafile=certifi.where())
    api_root = f"https://api.github.com/repos/{repository}"
    with urllib.request.urlopen(
        _request(f"{api_root}/commits/{branch}", token),
        timeout=timeout,
        context=context,
    ) as response:
        latest_sha = str(json.load(response)["sha"])
    if latest_sha == _installed_sha():
        return

    with tempfile.TemporaryDirectory(prefix="ia-local-dos-") as temp_name:
        temp_dir = Path(temp_name)
        zip_path = temp_dir / "update.zip"
        with urllib.request.urlopen(
            _request(f"{api_root}/zipball/{latest_sha}", token),
            timeout=timeout,
            context=context,
        ) as response, zip_path.open("wb") as output:
            shutil.copyfileobj(response, output)
        extracted = temp_dir / "extracted"
        extracted.mkdir()
        with zipfile.ZipFile(zip_path) as archive:
            _safe_extract(archive, extracted)
        roots = [path for path in extracted.iterdir() if path.is_dir()]
        if len(roots) != 1 or not (roots[0] / "_run_modular.py").exists():
            raise ValueError("La actualización no tiene la estructura esperada.")
        staged = RUNTIME_DIR / "app.new"
        backup = RUNTIME_DIR / "app.previous"
        shutil.rmtree(staged, ignore_errors=True)
        shutil.rmtree(backup, ignore_errors=True)
        shutil.copytree(roots[0], staged)
        (staged / ".portable-version.json").write_text(
            json.dumps({"commit": latest_sha}, indent=2) + "\n", encoding="utf-8"
        )
        if APP_DIR.exists():
            APP_DIR.replace(backup)
        try:
            staged.replace(APP_DIR)
        except Exception:
            if backup.exists() and not APP_DIR.exists():
                backup.replace(APP_DIR)
            raise
        shutil.rmtree(backup, ignore_errors=True)
        _log(f"Actualizado a {latest_sha}")


def _show_error(title: str, text: str) -> None:
    root = tk.Tk()
    root.withdraw()
    messagebox.showerror(title, text, parent=root)
    root.destroy()


def main() -> None:
    USERDATA_DIR.mkdir(parents=True, exist_ok=True)
    backup = RUNTIME_DIR / "app.previous"
    if not APP_DIR.exists() and backup.exists():
        backup.replace(APP_DIR)
        _log("Se recuperó la versión anterior después de una actualización interrumpida.")
    try:
        _update_application()
    except (OSError, ValueError, KeyError, urllib.error.URLError) as exc:
        _log(f"Actualización omitida: {exc.__class__.__name__}: {exc}")
    entrypoint = APP_DIR / "_run_modular.py"
    if not entrypoint.exists():
        _show_error(
            "IA Local DOS",
            "No se encontró la aplicación instalada. Vuelve a descomprimir el paquete portable.",
        )
        return
    os.environ["IA_LOCAL_DOS_APP_DIR"] = str(APP_DIR)
    os.environ["IA_LOCAL_DOS_DATA_DIR"] = str(USERDATA_DIR)
    os.environ["IA_LOCAL_DOS_PORTABLE"] = "1"
    sys.path.insert(0, str(APP_DIR))
    try:
        runpy.run_path(str(entrypoint), run_name="__main__")
    except Exception as exc:
        _log("Error de arranque:\n" + traceback.format_exc())
        _show_error(
            "IA Local DOS",
            f"No se pudo iniciar la aplicación:\n\n{exc}\n\nRevisa userdata\\actualizaciones.log.",
        )


if __name__ == "__main__":
    main()
