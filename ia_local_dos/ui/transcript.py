from __future__ import annotations

import tkinter as tk
from datetime import datetime
from typing import Any, Optional

from ..theme import (
    ACCENT, AMBER, BG, BORDER, CYAN, FG, FONT, FONT_BOLD,
    FONT_SMALL, MUTED, PANEL_ALT, RED, SELECT, WHITE,
)
from .components import _attach_context_menu


def build_transcript(
    parent: tk.Frame,
    app: Any,
) -> tk.Text:
    transcript_frame = tk.Frame(parent, bg=BG)
    transcript_frame.grid(row=1, column=0, sticky="nsew", padx=8, pady=(0, 8))
    transcript_frame.grid_rowconfigure(0, weight=1)
    transcript_frame.grid_columnconfigure(0, weight=1)

    transcript = tk.Text(
        transcript_frame,
        bg=BG,
        fg=FG,
        insertbackground=ACCENT,
        selectbackground=SELECT,
        selectforeground=WHITE,
        wrap=tk.WORD,
        undo=False,
        relief="flat",
        bd=0,
        highlightthickness=1,
        highlightbackground=BORDER,
        highlightcolor=ACCENT,
        font=FONT,
        padx=14,
        pady=12,
        state="disabled",
        cursor="xterm",
        takefocus=True,
    )
    transcript.grid(row=0, column=0, sticky="nsew")
    transcript_scroll = tk.Scrollbar(
        transcript_frame,
        orient=tk.VERTICAL,
        command=transcript.yview,
        bg=PANEL_ALT,
        troughcolor=PANEL_ALT,
        activebackground=SELECT,
        relief="flat",
        bd=0,
    )
    transcript_scroll.grid(row=0, column=1, sticky="ns")
    transcript.configure(yscrollcommand=transcript_scroll.set)
    transcript.tag_configure("user_header", foreground=ACCENT, font=FONT_BOLD)
    transcript.tag_configure("assistant_header", foreground=CYAN, font=FONT_BOLD)
    transcript.tag_configure("system_header", foreground=AMBER, font=FONT_BOLD)
    transcript.tag_configure("body", foreground=FG, font=FONT, spacing1=4, spacing3=8)
    transcript.tag_configure("assistant_body", foreground=WHITE, font=FONT, spacing1=4)
    transcript.tag_configure("meta", foreground=MUTED, font=FONT_SMALL)
    transcript.tag_configure("error", foreground=RED, font=FONT_BOLD)
    transcript.tag_configure("cancelled", foreground=AMBER, font=FONT_SMALL)
    transcript.tag_configure("incomplete", foreground=AMBER, font=FONT_BOLD)
    _attach_context_menu(transcript, editable=False)

    return transcript


def _clear_transcript(transcript: tk.Text) -> None:
    transcript.configure(state="normal")
    transcript.delete("1.0", tk.END)
    transcript.configure(state="disabled")


def _display_time(timestamp: str) -> str:
    try:
        return datetime.fromisoformat(timestamp).strftime("%H:%M")
    except ValueError:
        return "--:--"


def _insert_message(
    transcript: tk.Text,
    role: str,
    content: str,
    provider: Optional[str],
    model: Optional[str],
    created_at: str,
    status: str,
) -> None:
    transcript.configure(state="normal")
    time_text = _display_time(created_at)
    if role == "user":
        header = f">> USUARIO [{time_text}]\n"
        transcript.insert(tk.END, header, "user_header")
        transcript.insert(tk.END, content + "\n\n", "body")
    elif role == "system":
        transcript.insert(tk.END, f":: SISTEMA [{time_text}]\n", "system_header")
        transcript.insert(tk.END, content + "\n\n", "body")
    else:
        provider_text = str(provider or "IA").upper()
        model_text = str(model or "modelo")
        transcript.insert(
            tk.END,
            f"<< {provider_text} // {model_text} [{time_text}]\n",
            "assistant_header",
        )
        if content:
            transcript.insert(tk.END, content, "assistant_body")
        if status == "cancelled":
            transcript.insert(tk.END, "\n[GENERACI\u00d3N CANCELADA]", "cancelled")
        elif status == "incomplete":
            transcript.insert(
                tk.END,
                "\n[RESPUESTA INCOMPLETA // L\u00cdMITE DE SALIDA ALCANZADO]",
                "incomplete",
            )
        elif status == "error":
            transcript.insert(tk.END, "\n[RESPUESTA INCOMPLETA POR ERROR]", "error")
        elif status == "streaming":
            transcript.insert(tk.END, "\n[RESPUESTA INTERRUMPIDA AL CERRAR]", "cancelled")
        transcript.insert(tk.END, "\n\n")
    transcript.configure(state="disabled")
    transcript.see(tk.END)


def _begin_stream_display(transcript: tk.Text, provider: str, model: str) -> None:
    transcript.configure(state="normal")
    time_text = datetime.now().strftime("%H:%M")
    transcript.insert(
        tk.END,
        f"<< {provider.upper()} // {model} [{time_text}]\n",
        "assistant_header",
    )
    transcript.configure(state="disabled")
    transcript.see(tk.END)


def _append_stream_text(transcript: tk.Text, text: str) -> None:
    transcript.configure(state="normal")
    transcript.insert(tk.END, text, "assistant_body")
    transcript.configure(state="disabled")
    transcript.see(tk.END)
