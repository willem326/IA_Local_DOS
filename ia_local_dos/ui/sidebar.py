from __future__ import annotations

import tkinter as tk
from typing import Any, Callable

from ..config import DB_PATH
from ..theme import (
    ACCENT, BORDER, FG, FONT, FONT_SMALL, FONT_TITLE,
    MUTED, PANEL, PANEL_ALT, SELECT, WHITE,
)
from .components import _button


def build_sidebar(
    parent: tk.Frame,
    app: Any,
) -> tuple:
    sidebar = tk.Frame(parent, bg=PANEL, bd=0)
    sidebar.grid_rowconfigure(2, weight=1)
    sidebar.grid_columnconfigure(0, weight=1)

    tk.Label(
        sidebar,
        text="\u2554\u2550 CONVERSACIONES \u2550\u2557",
        bg=PANEL,
        fg=ACCENT,
        font=FONT_TITLE,
        anchor="w",
        padx=10,
        pady=10,
    ).grid(row=0, column=0, sticky="ew")

    tk.Label(
        sidebar,
        text="ENTER abrir  |  F2 renombrar",
        bg=PANEL,
        fg=MUTED,
        font=FONT_SMALL,
        anchor="w",
        padx=10,
    ).grid(row=1, column=0, sticky="ew")

    list_frame = tk.Frame(sidebar, bg=PANEL)
    list_frame.grid(row=2, column=0, sticky="nsew", padx=8, pady=8)
    list_frame.grid_rowconfigure(0, weight=1)
    list_frame.grid_columnconfigure(0, weight=1)

    conversation_list = tk.Listbox(
        list_frame,
        bg=PANEL_ALT,
        fg=FG,
        selectbackground=SELECT,
        selectforeground=WHITE,
        activestyle="none",
        highlightthickness=1,
        highlightbackground=BORDER,
        highlightcolor=ACCENT,
        relief="flat",
        bd=0,
        font=FONT,
        exportselection=False,
        takefocus=True,
    )
    conversation_list.grid(row=0, column=0, sticky="nsew")
    side_scroll = tk.Scrollbar(
        list_frame,
        orient=tk.VERTICAL,
        command=conversation_list.yview,
        bg=PANEL_ALT,
        troughcolor=PANEL,
        activebackground=SELECT,
        relief="flat",
        bd=0,
    )
    side_scroll.grid(row=0, column=1, sticky="ns")
    conversation_list.configure(yscrollcommand=side_scroll.set)
    conversation_list.bind("<<ListboxSelect>>", app._on_conversation_select)
    conversation_list.bind("<Double-Button-1>", lambda _e: app.rename_conversation())
    conversation_list.bind("<Return>", lambda _e: app._open_selected_conversation())

    sidebar_buttons = tk.Frame(sidebar, bg=PANEL)
    sidebar_buttons.grid(row=3, column=0, sticky="ew", padx=8, pady=(0, 8))
    sidebar_buttons.grid_columnconfigure(0, weight=1)
    sidebar_buttons.grid_columnconfigure(1, weight=1)

    new_button = _button(
        sidebar_buttons, "[ + NUEVA CONVERSACI\u00d3N ]", app.new_conversation, accent=True
    )
    new_button.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 6))
    rename_button = _button(
        sidebar_buttons, "[ RENOMBRAR ]", app.rename_conversation
    )
    rename_button.grid(row=1, column=0, sticky="ew", padx=(0, 3))
    delete_button = _button(
        sidebar_buttons, "[ BORRAR ]", app.delete_conversation
    )
    delete_button.grid(row=1, column=1, sticky="ew", padx=(3, 0))

    tk.Label(
        sidebar,
        text=f"DATOS LOCALES: {DB_PATH.parent.name}/chats.db",
        bg=PANEL,
        fg=MUTED,
        font=FONT_SMALL,
        anchor="w",
        padx=10,
        pady=7,
    ).grid(row=4, column=0, sticky="ew")

    return sidebar, conversation_list, new_button, rename_button, delete_button
