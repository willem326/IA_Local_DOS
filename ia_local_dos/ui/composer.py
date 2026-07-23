from __future__ import annotations

import tkinter as tk
from typing import Any

from ..theme import (
    ACCENT, BG, BORDER, FONT, FONT_SMALL, MUTED,
    PANEL, PANEL_ALT, SELECT, WHITE,
)
from .components import _button, _attach_context_menu


def build_composer(
    parent: tk.Frame,
    app: Any,
) -> tuple:
    composer = tk.Frame(parent, bg=PANEL, highlightthickness=1, highlightbackground=BORDER)
    composer.grid(row=2, column=0, sticky="ew", padx=8, pady=(0, 8))
    composer.grid_rowconfigure(1, weight=1)
    composer.grid_columnconfigure(0, weight=1)

    tk.Label(
        composer,
        text="ENTRADA // Ctrl+Enter enviar // Esc cancelar",
        bg=PANEL,
        fg=MUTED,
        font=FONT_SMALL,
        anchor="w",
        padx=10,
        pady=5,
    ).grid(row=0, column=0, columnspan=2, sticky="ew")

    input_frame = tk.Frame(composer, bg=PANEL)
    input_frame.grid(row=1, column=0, sticky="nsew", padx=(8, 4), pady=(0, 8))
    input_frame.grid_rowconfigure(0, weight=1)
    input_frame.grid_columnconfigure(0, weight=1)

    input_text = tk.Text(
        input_frame,
        height=6,
        bg=PANEL_ALT,
        fg=WHITE,
        insertbackground=ACCENT,
        selectbackground=SELECT,
        selectforeground=WHITE,
        wrap=tk.WORD,
        relief="flat",
        bd=0,
        highlightthickness=1,
        highlightbackground=BORDER,
        highlightcolor=ACCENT,
        font=FONT,
        padx=10,
        pady=8,
        undo=True,
        maxundo=100,
        takefocus=True,
    )
    input_text.grid(row=0, column=0, sticky="nsew")
    input_scroll = tk.Scrollbar(
        input_frame,
        orient=tk.VERTICAL,
        command=input_text.yview,
        bg=PANEL_ALT,
        troughcolor=PANEL,
        activebackground=SELECT,
        relief="flat",
        bd=0,
    )
    input_scroll.grid(row=0, column=1, sticky="ns")
    input_text.configure(yscrollcommand=input_scroll.set)
    _attach_context_menu(input_text, editable=True)

    send_panel = tk.Frame(composer, bg=PANEL)
    send_panel.grid(row=1, column=1, sticky="ns", padx=(4, 8), pady=(0, 8))
    send_panel.grid_rowconfigure(0, weight=1)
    send_panel.grid_rowconfigure(1, weight=1)
    send_button = _button(
        send_panel, "[ ENVIAR ]", app.send_message, width=13, accent=True
    )
    send_button.grid(row=0, column=0, sticky="nsew", pady=(0, 3))
    cancel_button = _button(
        send_panel, "[ CANCELAR ]", app.cancel_generation, width=13
    )
    cancel_button.grid(row=1, column=0, sticky="nsew", pady=(3, 0))
    cancel_button.configure(state="disabled")

    return input_text, send_button, cancel_button
