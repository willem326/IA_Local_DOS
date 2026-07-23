from __future__ import annotations

import tkinter as tk
from datetime import datetime
from typing import Any

from ..theme import (
    ACCENT, AMBER, BG, BORDER, CYAN, FG, FONT, FONT_BOLD, FONT_SMALL,
    FONT_TITLE, GREEN, MUTED, PANEL, PANEL_ALT, RED, SELECT, WHITE,
)
from .components import _button, _attach_context_menu, _format_integer, _format_percentage


def _fmt_updated(iso_str: str) -> str:
    try:
        return datetime.fromisoformat(iso_str).astimezone().strftime("%H:%M:%S")
    except (ValueError, TypeError):
        return "--:--:--"


def show_usage_panel(app: Any) -> None:
    if app.usage_dialog and app.usage_dialog.winfo_exists():
        app.usage_dialog.deiconify()
        app.usage_dialog.lift()
        app.usage_dialog.focus_force()
        _refresh_usage_detail_text(app)
        return

    dialog = tk.Toplevel(app.root)
    app.usage_dialog = dialog
    dialog.title("Uso OpenAI")
    dialog.configure(bg=BG)
    dialog.geometry("760x580")
    dialog.minsize(560, 420)
    dialog.transient(app.root)
    dialog.grid_rowconfigure(1, weight=1)
    dialog.grid_columnconfigure(0, weight=1)

    header = tk.Frame(dialog, bg=PANEL, highlightthickness=1, highlightbackground=BORDER)
    header.grid(row=0, column=0, sticky="ew", padx=10, pady=10)
    header.grid_columnconfigure(0, weight=1)
    tk.Label(
        header,
        text="\u2554\u2550 USO // OPENAI \u2550\u2557",
        bg=PANEL,
        fg=ACCENT,
        font=FONT_TITLE,
        anchor="w",
        padx=10,
        pady=9,
    ).grid(row=0, column=0, sticky="ew")
    _button(
        header,
        "[ ACTUALIZAR ]",
        lambda: app.refresh_usage(silent=False),
        accent=True,
    ).grid(row=0, column=1, sticky="e", padx=9, pady=6)

    text_frame = tk.Frame(dialog, bg=BG)
    text_frame.grid(row=1, column=0, sticky="nsew", padx=10, pady=(0, 10))
    text_frame.grid_rowconfigure(0, weight=1)
    text_frame.grid_columnconfigure(0, weight=1)

    detail = tk.Text(
        text_frame,
        bg=PANEL_ALT,
        fg=FG,
        insertbackground=ACCENT,
        selectbackground=SELECT,
        selectforeground=WHITE,
        wrap=tk.NONE,
        relief="flat",
        bd=0,
        highlightthickness=1,
        highlightbackground=BORDER,
        font=FONT,
        padx=14,
        pady=12,
        state="disabled",
        cursor="xterm",
    )
    detail.grid(row=0, column=0, sticky="nsew")
    vertical = tk.Scrollbar(
        text_frame,
        orient=tk.VERTICAL,
        command=detail.yview,
        bg=PANEL_ALT,
        troughcolor=PANEL,
        activebackground=SELECT,
        relief="flat",
        bd=0,
    )
    vertical.grid(row=0, column=1, sticky="ns")
    horizontal = tk.Scrollbar(
        text_frame,
        orient=tk.HORIZONTAL,
        command=detail.xview,
        bg=PANEL_ALT,
        troughcolor=PANEL,
        activebackground=SELECT,
        relief="flat",
        bd=0,
    )
    horizontal.grid(row=1, column=0, sticky="ew")
    detail.configure(
        yscrollcommand=vertical.set, xscrollcommand=horizontal.set
    )
    detail.tag_configure("title", foreground=ACCENT, font=FONT_BOLD)
    detail.tag_configure("subtitle", foreground=ACCENT, font=FONT_BOLD)
    detail.tag_configure("pct_low", foreground=GREEN, font=FONT_BOLD)
    detail.tag_configure("pct_med", foreground=AMBER, font=FONT_BOLD)
    detail.tag_configure("pct_high", foreground=RED, font=FONT_BOLD)
    detail.tag_configure("muted", foreground=MUTED, font=FONT_SMALL)
    detail.tag_configure("error", foreground=RED, font=FONT_BOLD)
    _attach_context_menu(detail, editable=False)
    app.usage_detail_text = detail

    footer = tk.Frame(dialog, bg=BG)
    footer.grid(row=2, column=0, sticky="ew", padx=10, pady=(0, 10))
    footer.grid_columnconfigure(0, weight=1)
    tk.Label(
        footer,
        text="Organización completa desde 00:00 UTC. Cuotas L1/L2 estimadas por la app.",
        bg=BG,
        fg=MUTED,
        font=FONT_SMALL,
        anchor="w",
    ).grid(row=0, column=0, sticky="ew")
    _button(footer, "[ CONFIGURAR CLAVE ]", app.configure_usage_key).grid(
        row=0, column=1, sticky="e", padx=(8, 4)
    )
    _button(footer, "[ CERRAR ]", dialog.destroy).grid(
        row=0, column=2, sticky="e"
    )

    def close_dialog() -> None:
        app.usage_detail_text = None
        app.usage_dialog = None
        dialog.destroy()

    dialog.protocol("WM_DELETE_WINDOW", close_dialog)
    dialog.bind("<Escape>", lambda _e: close_dialog())
    _refresh_usage_detail_text(app)
    if not app.usage_data and not app.usage_loading:
        app.refresh_usage(silent=False)


def _refresh_usage_detail_text(app: Any) -> None:
    widget = app.usage_detail_text
    if widget is None or not widget.winfo_exists():
        return

    widget.configure(state="normal")
    widget.delete("1.0", tk.END)

    # --- OPENAI SECTION ---
    widget.insert(tk.END, "\u2554\u2550 OPENAI // ORGANIZACI\u00d3N \u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2557\n", "title")
    if app.usage_loading and not app.usage_data:
        widget.insert(tk.END, "CONSULTANDO...\n\n")
    elif not app.usage_data:
        widget.insert(tk.END, "NO HAY DATOS DISPONIBLES\n\n", "error")
        widget.insert(
            tk.END,
            (app.usage_error or "La consulta todav\u00eda no se ha ejecutado.") + "\n\n",
        )
        key_name = str(
            app.usage_config.get("admin_api_key_env", "OPENAI_ADMIN_KEY")
        )
        widget.insert(
            tk.END,
            f"Falta {key_name}. Usa [ CONFIGURAR CLAVE ] para habilitarlo.\n\n"
            "Debe ser tu propia Admin API Key de solo lectura.\n"
            "El chat no necesita esta clave y sigue funcionando sin ella.\n",
            "muted",
        )
    else:
        def _pct_tag(pct: float) -> str:
            return "pct_low" if pct < 41 else "pct_med" if pct < 70 else "pct_high"

        data = app.usage_data
        quotas = data.get("quotas", {})
        l1 = quotas.get("L1", {}) if isinstance(quotas, dict) else {}
        l2 = quotas.get("L2", {}) if isinstance(quotas, dict) else {}
        widget.insert(
            tk.END, f"D\u00cdA UTC {data.get('day_utc', '--')}  (actualizado {_fmt_updated(data.get('updated_at', ''))})\n", "title"
        )
        widget.insert(
            tk.END,
            f"  Tokens entrada : {_format_integer(data.get('input_tokens', 0))}\n"
            f"  Tokens salida  : {_format_integer(data.get('output_tokens', 0))}\n"
            f"  Solicitudes    : {_format_integer(data.get('requests', 0))}\n"
            f"  Costo facturado: US${float(data.get('cost_usd', 0.0)):.4f}\n\n",
        )

        widget.insert(tk.END, "  CUOTAS GRATUITAS ESTIMADAS\n", "title")
        pct1 = float(l1.get('percentage', 0.0))
        widget.insert(tk.END, f"  LIVIANOS // 250 MIL POR D\u00cdA\n", "subtitle")
        widget.insert(tk.END, f"    usado: ")
        widget.insert(tk.END, f"{_format_percentage(pct1)}%", _pct_tag(pct1))
        widget.insert(tk.END, f"\n")
        pct2 = float(l2.get('percentage', 0.0))
        widget.insert(tk.END, f"  PESADOS // 2,5 MILLONES POR D\u00cdA\n", "subtitle")
        widget.insert(tk.END, f"    usado: ")
        widget.insert(tk.END, f"{_format_percentage(pct2)}%", _pct_tag(pct2))
        widget.insert(tk.END, f"\n\n")

        warnings = data.get("warnings", [])
        if isinstance(warnings, list) and warnings:
            for warning in warnings:
                widget.insert(tk.END, f"  [AVISO] {warning}\n", "error")
            widget.insert(tk.END, "\n")

        widget.insert(tk.END, "  DESGLOSE POR MODELO\n", "title")
        widget.insert(
            tk.END,
            f"  {'MODELO':32} {'GRUPO':6} {'ENTRADA':>10} {'SALIDA':>10} "
            f"{'TOTAL':>10} {'REQ':>6}\n",
            "muted",
        )
        widget.insert(tk.END, "  " + "-" * 86 + "\n", "muted")
        models = data.get("models", [])
        if isinstance(models, list) and models:
            for row in models:
                if not isinstance(row, dict):
                    continue
                model = str(row.get("model", ""))[:32]
                group = str(row.get("quota_group") or "--")
                widget.insert(
                    tk.END,
                    f"  {model:32} {group:6} "
                    f"{_format_integer(row.get('input_tokens', 0)):>10} "
                    f"{_format_integer(row.get('output_tokens', 0)):>10} "
                    f"{_format_integer(row.get('total_tokens', 0)):>10} "
                    f"{_format_integer(row.get('requests', 0)):>6}\n",
                )
        else:
            widget.insert(tk.END, "  Sin uso registrado hoy.\n")

        widget.insert(
            tk.END,
            "\n  Los porcentajes livianos/pesados son estimaciones basadas en la suma de\n"
            "  input+output de los modelos en cada grupo. El costo viene del\n"
            "  endpoint Costs oficial de OpenAI. Los datos corresponden a la\n"
            "  organizaci\u00f3n completa, no solamente a este computador.\n",
            "muted",
        )

    widget.configure(state="disabled")
