from __future__ import annotations

import json
import os
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List

BASE_DIR = Path(
    os.environ.get("IA_LOCAL_DOS_APP_DIR")
    or (
        Path(sys.executable).resolve().parent
        if getattr(sys, "frozen", False)
        else Path(__file__).resolve().parent.parent
    )
).resolve()
CONFIG_PATH = BASE_DIR / "config.json"
DATA_DIR = Path(
    os.environ.get("IA_LOCAL_DOS_DATA_DIR") or (BASE_DIR / "data")
).resolve()
SECRETS_PATH = DATA_DIR / "secrets.env"
PREFERENCES_PATH = DATA_DIR / "preferences.json"
DB_PATH = DATA_DIR / "chats.db"
LOG_PATH = DATA_DIR / "ia_local_dos.log"
MAX_LOG_LINES = 10_000


def now_iso() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def write_log(message: str) -> None:
    line = f"{now_iso()} {message}".replace("\n", " ").strip()
    try:
        existing: List[str] = []
        if LOG_PATH.exists():
            existing = LOG_PATH.read_text(encoding="utf-8", errors="replace").splitlines()
        existing.append(line)
        if len(existing) > MAX_LOG_LINES:
            existing = existing[-MAX_LOG_LINES:]
        LOG_PATH.write_text("\n".join(existing) + "\n", encoding="utf-8")
    except OSError:
        return


def load_secrets(path: Path) -> None:
    if not path.exists():
        return
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key:
            os.environ[key] = value


def save_secret(path: Path, key: str, value: str) -> None:
    """Guarda un secreto sin sobrescribir otras claves del archivo."""
    path.parent.mkdir(parents=True, exist_ok=True)
    values: Dict[str, str] = {}
    if path.exists():
        for raw_line in path.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if line and not line.startswith("#") and "=" in line:
                old_key, old_value = line.split("=", 1)
                values[old_key.strip()] = old_value.strip().strip('"').strip("'")
    values[key] = value
    body = "# Datos privados de IA Local DOS. No compartir.\n"
    body += "\n".join(
        f'{name}="{item.replace(chr(34), "")}"' for name, item in values.items()
    )
    path.write_text(body + "\n", encoding="utf-8")


def load_preferences(path: Path = PREFERENCES_PATH) -> Dict[str, Any]:
    if not path.exists():
        return {}
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return payload if isinstance(payload, dict) else {}


def save_preferences(
    preferences: Dict[str, Any], path: Path = PREFERENCES_PATH
) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(
        json.dumps(preferences, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    temporary.replace(path)


def migrate_legacy_user_data() -> None:
    """Copia datos antiguos a la carpeta persistente cuando corresponda."""
    import shutil

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    legacy_data = BASE_DIR / "data" / "chats.db"
    legacy_secrets = BASE_DIR / "secrets.env"
    if legacy_data != DB_PATH and legacy_data.exists() and not DB_PATH.exists():
        shutil.copy2(legacy_data, DB_PATH)
    if legacy_secrets != SECRETS_PATH and legacy_secrets.exists() and not SECRETS_PATH.exists():
        shutil.copy2(legacy_secrets, SECRETS_PATH)


def load_config() -> Dict[str, Any]:
    with CONFIG_PATH.open("r", encoding="utf-8") as file:
        config = json.load(file)
    if not config.get("providers"):
        raise ValueError("config.json no contiene proveedores.")
    return config
