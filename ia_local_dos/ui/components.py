from __future__ import annotations

import tkinter as tk
from typing import Any, Optional

from ..theme import (
    ACCENT, AMBER, BG, BORDER, CYAN, FG, FONT, FONT_BOLD,
    FONT_SMALL, FONT_TITLE, MUTED, PANEL, PANEL_ALT, RED,
    SELECT, WHITE,
)


def _button(
    parent: tk.Misc,
    text: str,
    command: Any,
    *,
    width: Optional[int] = None,
    accent: bool = False,
) -> tk.Button:
    return tk.Button(
        parent,
        text=text,
        command=command,
        width=width,
        bg=PANEL_ALT,
        fg=ACCENT if accent else FG,
        activebackground=SELECT,
        activeforeground=WHITE,
        disabledforeground="#365B36",
        relief="flat",
        bd=0,
        highlightthickness=1,
        highlightbackground=ACCENT if accent else BORDER,
        highlightcolor=ACCENT,
        font=FONT_BOLD if accent else FONT_SMALL,
        cursor="hand2",
        padx=8,
        pady=6,
        takefocus=True,
    )


def _attach_context_menu(widget: tk.Text, editable: bool) -> None:
    menu = tk.Menu(
        widget,
        tearoff=False,
        bg=PANEL_ALT,
        fg=FG,
        activebackground=SELECT,
        activeforeground=WHITE,
        font=FONT_SMALL,
        bd=1,
    )

    def copy_selection() -> None:
        try:
            text = widget.get("sel.first", "sel.last")
        except tk.TclError:
            return
        widget.clipboard_clear()
        widget.clipboard_append(text)

    menu.add_command(label="Copiar", command=copy_selection)
    if editable:
        menu.add_command(label="Cortar", command=lambda: widget.event_generate("<<Cut>>"))
        menu.add_command(label="Pegar", command=lambda: widget.event_generate("<<Paste>>"))
        menu.add_separator()
        menu.add_command(label="Seleccionar todo", command=lambda: _select_all(widget))

    def popup(event: tk.Event) -> str:
        widget.focus_set()
        menu.tk_popup(event.x_root, event.y_root)
        return "break"

    widget.bind("<Button-3>", popup)


def _select_all(widget: tk.Text) -> str:
    widget.tag_add("sel", "1.0", "end-1c")
    return "break"


def _build_usage_bar(
    parent: tk.Misc,
    row: int,
    key: str,
    label: str,
    value_var: tk.StringVar,
    usage_bar_canvases: dict,
    usage_bar_colors: dict,
    usage_bar_values: dict,
    show_usage_callback: Any,
    redraw_callback: Any,
) -> None:
    tk.Label(
        parent,
        text=label,
        bg=PANEL_ALT,
        fg=usage_bar_colors.get(key, FG),
        font=FONT_SMALL,
        anchor="w",
        width=15,
    ).grid(row=row, column=0, sticky="w", padx=(7, 6), pady=3)

    canvas = tk.Canvas(
        parent,
        height=17,
        bg=PANEL,
        bd=0,
        relief="flat",
        highlightthickness=1,
        highlightbackground=BORDER,
        cursor="hand2",
        takefocus=True,
    )
    canvas.grid(row=row, column=1, sticky="ew", pady=3)
    canvas.bind("<Configure>", lambda _event, group=key: redraw_callback(group))
    canvas.bind("<Button-1>", lambda _event: show_usage_callback())
    canvas.bind("<Return>", lambda _event: show_usage_callback())
    usage_bar_canvases[key] = canvas

    value_label = tk.Label(
        parent,
        textvariable=value_var,
        bg=PANEL_ALT,
        fg=WHITE,
        font=FONT_SMALL,
        anchor="e",
        width=27,
    )
    value_label.grid(row=row, column=2, sticky="e", padx=(7, 7), pady=3)
    value_label.bind("<Button-1>", lambda _event: show_usage_callback())


def _draw_usage_bar(
    key: str,
    usage_bar_canvases: dict,
    usage_bar_values: dict,
    usage_bar_colors: dict,
) -> None:
    canvas = usage_bar_canvases.get(key)
    if canvas is None:
        return
    canvas.update_idletasks()
    width = max(2, canvas.winfo_width())
    height = max(2, canvas.winfo_height())
    percentage = max(0.0, float(usage_bar_values.get(key, 0.0)))
    fraction = min(percentage, 100.0) / 100.0
    fill_width = int((width - 2) * fraction)
    color = usage_bar_colors.get(key, ACCENT)

    canvas.delete("all")
    canvas.create_rectangle(0, 0, width, height, fill=PANEL, outline=BORDER)
    if fill_width > 0:
        canvas.create_rectangle(
            1, 1, 1 + fill_width, height - 1, fill=color, outline=""
        )
    for x in range(14, width, 14):
        canvas.create_line(x, 1, x, height - 1, fill=PANEL_ALT)


def _format_integer(value: Any) -> str:
    try:
        return f"{int(value):,}".replace(",", ".")
    except (TypeError, ValueError):
        return "0"


def _format_percentage(value: Any) -> str:
    try:
        return f"{float(value):.1f}".replace(".", ",")
    except (TypeError, ValueError):
        return "0,0"
