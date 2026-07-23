from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Any

from ..theme import (
    ACCENT, BG, BORDER, FG, FONT, FONT_BOLD,
    FONT_SMALL, MUTED, PANEL, PANEL_ALT,
)
from .components import _button


def build_toolbar(
    parent: tk.Frame,
    app: Any,
) -> None:
    toolbar = tk.Frame(parent, bg=PANEL, highlightthickness=1, highlightbackground=BORDER)
    toolbar.grid(row=0, column=0, sticky="ew", padx=8, pady=8)
    toolbar.grid_columnconfigure(1, weight=1)
    toolbar.grid_columnconfigure(3, weight=2)

    tk.Label(toolbar, text="PROVEEDOR", bg=PANEL, fg=MUTED, font=FONT_SMALL).grid(
        row=0, column=0, sticky="w", padx=(9, 5), pady=(8, 4)
    )
    provider_combo = ttk.Combobox(
        toolbar,
        textvariable=app.provider_var,
        state="readonly",
        style="DOS.TCombobox",
        values=list(app.providers.keys()),
        width=16,
    )
    provider_combo.grid(row=0, column=1, sticky="ew", padx=(0, 10), pady=(8, 4))
    provider_combo.bind("<<ComboboxSelected>>", app._on_provider_changed)

    tk.Label(toolbar, text="MODELO", bg=PANEL, fg=MUTED, font=FONT_SMALL).grid(
        row=0, column=2, sticky="w", padx=(0, 5), pady=(8, 4)
    )
    model_combo = ttk.Combobox(
        toolbar,
        textvariable=app.model_var,
        state="readonly",
        style="DOS.TCombobox",
        width=24,
    )
    model_combo.grid(row=0, column=3, sticky="ew", padx=(0, 9), pady=(8, 4))
    model_combo.bind("<<ComboboxSelected>>", app._on_model_changed)

    actions = tk.Frame(toolbar, bg=PANEL)
    actions.grid(row=1, column=0, columnspan=4, sticky="ew", padx=9, pady=(3, 8))
    actions.grid_columnconfigure(2, weight=1)
    system_button = _button(
        actions, "[ INSTRUCCI\u00d3N DE SISTEMA ]", app.edit_system_prompt
    )
    system_button.grid(row=0, column=0, sticky="w", padx=(0, 7))
    copy_button = _button(
        actions, "[ COPIAR \u00daLTIMA IA ]", app.copy_last_response
    )
    copy_button.grid(row=0, column=1, sticky="w")
    token_panel = tk.Frame(actions, bg=PANEL)
    token_panel.grid(row=1, column=0, columnspan=4, sticky="e", pady=(6, 0))
    tk.Label(
        token_panel,
        text="TECHO DE SALIDA",
        bg=PANEL,
        fg=MUTED,
        font=FONT_SMALL,
    ).grid(row=0, column=0, sticky="e", padx=(0, 5))
    token_limit_combo = ttk.Combobox(
        token_panel,
        textvariable=app.token_limit_var,
        state="readonly",
        style="DOS.TCombobox",
        values=list(app.token_presets.keys()),
        width=18,
    )
    token_limit_combo.grid(row=0, column=1, sticky="e")

    usage_strip = tk.Frame(toolbar, bg=PANEL_ALT, highlightthickness=1, highlightbackground=BORDER)
    usage_strip.grid(row=2, column=0, columnspan=4, sticky="ew", padx=9, pady=(0, 9))
    usage_strip.grid_columnconfigure(0, weight=1)

    usage_label = tk.Label(
        usage_strip,
        textvariable=app.usage_summary_var,
        bg=PANEL_ALT,
        fg=MUTED,
        font=FONT_SMALL,
        anchor="w",
        padx=7,
        pady=4,
        cursor="hand2",
    )
    usage_label.grid(row=0, column=0, sticky="ew")
    usage_label.bind("<Button-1>", lambda _e: app.show_usage_panel())

    usage_detail_button = _button(
        usage_strip, "[ DETALLE ]", app.show_usage_panel
    )
    usage_detail_button.grid(row=0, column=1, sticky="e", padx=(0, 7), pady=2)

    app.provider_combo = provider_combo
    app.model_combo = model_combo
    app.system_button = system_button
    app.copy_button = copy_button
    app.token_limit_combo = token_limit_combo
    app.usage_detail_button = usage_detail_button
