"""Entry point de IA Local DOS, tanto en fuente como en edición portable."""

from __future__ import annotations

import os
import sys
from pathlib import Path

_here = Path(__file__).resolve().parent
if str(_here) not in sys.path:
    sys.path.insert(0, str(_here))

try:
    import certifi

    os.environ.setdefault("SSL_CERT_FILE", certifi.where())
except Exception:
    pass

import tkinter as tk
from tkinter import messagebox, simpledialog

from ia_local_dos.config import (
    PREFERENCES_PATH,
    SECRETS_PATH,
    load_config,
    load_preferences,
    load_secrets,
    migrate_legacy_user_data,
    save_preferences,
    save_secret,
)
from ia_local_dos.ui.app import LocalAIApp


def main() -> None:
    migrate_legacy_user_data()
    load_secrets(SECRETS_PATH)
    root = tk.Tk()
    root.withdraw()
    try:
        config = load_config()
    except Exception as exc:
        messagebox.showerror(
            "Error de configuración",
            f"No se pudo abrir config.json:\n\n{exc}",
        )
        root.destroy()
        return

    if not os.environ.get("OPENAI_API_KEY", "").strip():
        api_key = simpledialog.askstring(
            "Configurar OpenAI",
            "Pega tu OPENAI_API_KEY. Se guardará solamente en esta carpeta portable:",
            parent=root,
            show="*",
        )
        if api_key and api_key.strip():
            api_key = api_key.strip()
            save_secret(SECRETS_PATH, "OPENAI_API_KEY", api_key)
            os.environ["OPENAI_API_KEY"] = api_key

    preferences = load_preferences(PREFERENCES_PATH)
    if (
        os.environ.get("OPENAI_API_KEY", "").strip()
        and not os.environ.get("OPENAI_ADMIN_KEY", "").strip()
        and not preferences.get("usage_onboarding_dismissed", False)
    ):
        configure_usage = messagebox.askyesno(
            "Panel de uso OpenAI (opcional)",
            "¿Quieres configurar ahora tu propia OPENAI_ADMIN_KEY?\n\n"
            "Permite consultar el uso completo de tu organización. "
            "El chat funciona normalmente si eliges No.",
            parent=root,
        )
        if configure_usage:
            admin_key = simpledialog.askstring(
                "Configurar Usage",
                "Pega tu OPENAI_ADMIN_KEY de solo lectura:",
                parent=root,
                show="*",
            )
            if admin_key and admin_key.strip():
                admin_key = admin_key.strip()
                save_secret(SECRETS_PATH, "OPENAI_ADMIN_KEY", admin_key)
                os.environ["OPENAI_ADMIN_KEY"] = admin_key
        else:
            preferences["usage_onboarding_dismissed"] = True
            save_preferences(preferences, PREFERENCES_PATH)

    root.deiconify()
    LocalAIApp(root, config)
    root.mainloop()


if __name__ == "__main__":
    main()
