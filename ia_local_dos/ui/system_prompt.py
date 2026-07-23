from __future__ import annotations

import tkinter as tk
from typing import Any

from ..theme import (
    ACCENT, AMBER, BG, BORDER, FONT, FONT_BOLD, PANEL, PANEL_ALT, WHITE,
)
from .components import _button


def show_system_prompt_dialog(parent: tk.Toplevel, app: Any, current_prompt: str) -> None:
    dialog = tk.Toplevel(parent)
    dialog.title("Instrucci\u00f3n de sistema")
    dialog.configure(bg=BG)
    dialog.geometry("680x420")
    dialog.minsize(480, 300)
    dialog.transient(parent)
    dialog.grab_set()
    dialog.grid_rowconfigure(1, weight=1)
    dialog.grid_columnconfigure(0, weight=1)

    tk.Label(
        dialog,
        text="INSTRUCCI\u00d3N PERSISTENTE PARA ESTA CONVERSACI\u00d3N",
        bg=PANEL,
        fg=AMBER,
        font=FONT_BOLD,
        anchor="w",
        padx=12,
        pady=10,
    ).grid(row=0, column=0, sticky="ew")

    editor = tk.Text(
        dialog,
        bg=PANEL_ALT,
        fg=WHITE,
        insertbackground=ACCENT,
        selectbackground=ACCENT,
        wrap=tk.WORD,
        font=FONT,
        relief="flat",
        highlightthickness=1,
        highlightbackground=BORDER,
        padx=10,
        pady=10,
        undo=True,
    )
    editor.grid(row=1, column=0, sticky="nsew", padx=10, pady=10)
    editor.insert("1.0", current_prompt)
    editor.focus_set()

    footer = tk.Frame(dialog, bg=BG)
    footer.grid(row=2, column=0, sticky="ew", padx=10, pady=(0, 10))
    footer.grid_columnconfigure(0, weight=1)

    def save() -> None:
        prompt = editor.get("1.0", "end-1c").strip()
        app.db.update_conversation(
            app.current_conversation_id, system_prompt=prompt
        )
        dialog.destroy()
        app.load_conversation(app.current_conversation_id)
        app.reload_conversations(select_id=app.current_conversation_id)
        app.status_var.set("INSTRUCCI\u00d3N DE SISTEMA GUARDADA")

    _button(footer, "[ CANCELAR ]", dialog.destroy).grid(
        row=0, column=1, padx=(0, 7)
    )
    _button(footer, "[ GUARDAR ]", save, accent=True).grid(row=0, column=2)
    dialog.bind("<Control-Return>", lambda _e: save())
    dialog.bind("<Escape>", lambda _e: dialog.destroy())
