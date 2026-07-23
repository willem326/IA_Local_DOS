from __future__ import annotations

import os, queue, subprocess, threading, tkinter as tk
from datetime import datetime, timedelta, timezone
from tkinter import messagebox, simpledialog, ttk
from typing import Any, Dict, List, Optional

from ..config import (
    BASE_DIR,
    DB_PATH,
    PREFERENCES_PATH,
    SECRETS_PATH,
    load_preferences,
    now_iso,
    save_preferences,
    save_secret,
)
from ..theme import ACCENT, BG, BORDER, FG, FONT, FONT_SMALL, MUTED, PANEL, PANEL_ALT, SELECT, WHITE
from ..database import Database
from ..providers import ProviderError, UsageError, fetch_openai_org_usage, stream_chat

from .components import _button as _comp_button, _attach_context_menu as _comp_attach_context_menu, _format_integer as _comp_format_integer, _format_percentage as _comp_format_percentage, _select_all as _comp_select_all
from .sidebar import build_sidebar
from .toolbar import build_toolbar
from .transcript import build_transcript, _clear_transcript as _mod_clear_transcript, _display_time as _mod_display_time, _insert_message as _mod_insert_message, _begin_stream_display as _mod_begin_stream_display, _append_stream_text as _mod_append_stream_text
from .composer import build_composer
from .system_prompt import show_system_prompt_dialog
from .usage_panel import show_usage_panel as _mod_show_usage_panel, _refresh_usage_detail_text as _mod_refresh_usage_detail_text



class LocalAIApp:
    def __init__(self, root: tk.Tk, config: Dict[str, Any]) -> None:
        self.root = root
        self.config = config
        self.providers: Dict[str, Dict[str, Any]] = config["providers"]
        self.generation: Dict[str, Any] = config.get("generation", {})
        self.usage_config: Dict[str, Any] = config.get("usage", {})
        self.db = Database(DB_PATH)

        self.current_conversation_id: Optional[int] = None
        self.conversation_ids: List[int] = []
        self.loading_conversation = False

        self.events: "queue.Queue[tuple[str, Any]]" = queue.Queue()
        self.stop_event = threading.Event()
        self.worker: Optional[threading.Thread] = None
        self.is_generating = False
        self.active_message_id: Optional[int] = None
        self.active_response = ""
        self.active_provider = ""
        self.active_model = ""
        self.active_token_limit = 0
        self.active_token_label = ""
        self.partial_save_job: Optional[str] = None

        self.usage_loading = False
        self.usage_refresh_pending = False
        self.usage_data: Optional[Dict[str, Any]] = None
        self.usage_error = ""
        self.usage_refresh_job: Optional[str] = None
        self.usage_watchdog_job: Optional[str] = None
        self.usage_request_id = 0
        self.usage_dialog: Optional[tk.Toplevel] = None
        self.usage_detail_text: Optional[tk.Text] = None
        self._openai_countdown_job: Optional[str] = None

        app_config = config.get("app", {})
        root.title(app_config.get("title", "IA LOCAL DOS"))
        root.configure(bg=BG)
        root.geometry(
            f"{int(app_config.get('window_width', 1180))}x"
            f"{int(app_config.get('window_height', 760))}"
        )
        root.minsize(
            int(app_config.get("min_width", 820)),
            int(app_config.get("min_height", 560)),
        )
        root.protocol("WM_DELETE_WINDOW", self.on_close)

        self.provider_var = tk.StringVar()
        self.model_var = tk.StringVar()
        self.token_presets = self._resolved_token_presets()
        default_token_preset = str(
            self.generation.get("default_token_preset", next(iter(self.token_presets)))
        )
        if default_token_preset not in self.token_presets:
            default_token_preset = next(iter(self.token_presets))
        self.token_limit_var = tk.StringVar(value=default_token_preset)
        self.status_var = tk.StringVar(value="LISTO // Ctrl+Enter env\u00eda // Ctrl+N crea chat")
        self.usage_status_var = tk.StringVar(value="USO OPENAI // esperando consulta")
        self.usage_summary_var = tk.StringVar(value="USO // esperando consulta...")

        self._configure_ttk()
        self._build_ui()
        self._bind_shortcuts()
        self._set_initial_provider()
        self._load_or_create_first_conversation()
        self.root.after(60, self._drain_events)
        self.root.after(400, lambda: self.refresh_usage(silent=True))
        self.root.after(3000, self._openai_countdown_ticker)
        self.root.after(1200, self.check_for_updates)

    def _configure_ttk(self) -> None:
        style = ttk.Style(self.root)
        style.theme_use("clam")
        style.configure(
            "DOS.TCombobox",
            foreground=FG,
            fieldbackground=PANEL_ALT,
            background=PANEL_ALT,
            bordercolor=BORDER,
            lightcolor=BORDER,
            darkcolor=BORDER,
            arrowcolor=ACCENT,
            padding=5,
            font=FONT,
        )
        style.map(
            "DOS.TCombobox",
            fieldbackground=[("readonly", PANEL_ALT)],
            foreground=[("readonly", FG)],
            selectbackground=[("readonly", SELECT)],
            selectforeground=[("readonly", WHITE)],
        )
        self.root.option_add("*TCombobox*Listbox.background", PANEL_ALT)
        self.root.option_add("*TCombobox*Listbox.foreground", FG)
        self.root.option_add("*TCombobox*Listbox.selectBackground", SELECT)
        self.root.option_add("*TCombobox*Listbox.selectForeground", WHITE)
        self.root.option_add("*TCombobox*Listbox.font", FONT)

    def _button(
        self,
        parent: tk.Misc,
        text: str,
        command: Any,
        *,
        width: Optional[int] = None,
        accent: bool = False,
    ) -> tk.Button:
        return _comp_button(parent, text, command, width=width, accent=accent)

    def _build_ui(self) -> None:
        self.root.grid_rowconfigure(0, weight=1)
        self.root.grid_columnconfigure(0, weight=1)

        pane = tk.PanedWindow(
            self.root,
            orient=tk.HORIZONTAL,
            bg=BORDER,
            bd=0,
            relief="flat",
            sashwidth=6,
            sashrelief="flat",
            showhandle=False,
        )
        pane.grid(row=0, column=0, sticky="nsew")

        sidebar, self.conversation_list, self.new_button, self.rename_button, self.delete_button = build_sidebar(pane, self)
        pane.add(sidebar, minsize=190, width=250, stretch="never")

        main = tk.Frame(pane, bg=BG, bd=0)
        main.grid_rowconfigure(1, weight=1)
        main.grid_columnconfigure(0, weight=1)
        pane.add(main, minsize=520, stretch="always")

        build_toolbar(main, self)
        self.transcript = build_transcript(main, self)
        self._transcript_frame = self.transcript.master
        self.input_text, self.send_button, self.cancel_button = build_composer(main, self)
        self._composer_frame = self.input_text.master.master
        status = tk.Label(
            self.root,
            textvariable=self.status_var,
            bg=PANEL_ALT,
            fg=ACCENT,
            font=FONT_SMALL,
            anchor="w",
            padx=10,
            pady=5,
            bd=0,
        )
        status.grid(row=1, column=0, sticky="ew")

    def _resolved_token_presets(self) -> Dict[str, int]:
        raw = self.generation.get("token_presets", {})
        presets: Dict[str, int] = {}
        if isinstance(raw, dict):
            for label, value in raw.items():
                try:
                    amount = int(value)
                except (TypeError, ValueError):
                    continue
                if amount > 0:
                    presets[str(label)] = amount
        if not presets:
            presets = {
                "CORTA // 2K": 2048,
                "NORMAL // 8K": 8192,
                "LARGA // 16K": 16384,
                "MUY LARGA // 32K": 32768,
            }
        return presets

    def _selected_token_limit(self) -> int:
        selected = self.token_limit_var.get()
        return int(self.token_presets.get(selected, next(iter(self.token_presets.values()))))

    def _format_integer(self, value: Any) -> str:
        return _comp_format_integer(value)

    def _format_percentage(self, value: Any) -> str:
        return _comp_format_percentage(value)

    def _resolved_quota_groups(self) -> Dict[str, Dict[str, Any]]:
        resolved: Dict[str, Dict[str, Any]] = {}
        configured = self.usage_config.get("quota_groups", {})
        if not isinstance(configured, dict):
            configured = {}
        for group_name, raw_group in configured.items():
            if not isinstance(raw_group, dict):
                continue
            provider_name = str(raw_group.get("provider", ""))
            provider = self.providers.get(provider_name, {})
            models = list(provider.get("models", []))
            resolved[str(group_name)] = {
                "label": str(raw_group.get("label", group_name)),
                "limit": int(raw_group.get("limit", 0)),
                "models": models,
            }
        return resolved

    def _schedule_usage_refresh(self) -> None:
        if self.usage_refresh_job:
            try:
                self.root.after_cancel(self.usage_refresh_job)
            except tk.TclError:
                pass
        seconds = max(60, int(self.usage_config.get("refresh_seconds", 300)))
        self.usage_refresh_job = self.root.after(
            seconds * 1000, lambda: self.refresh_usage(silent=True)
        )

    def configure_usage_key(self) -> bool:
        key_name = str(
            self.usage_config.get("admin_api_key_env", "OPENAI_ADMIN_KEY")
        )
        admin_key = simpledialog.askstring(
            "Configurar Usage",
            "Pega tu OPENAI_ADMIN_KEY de solo lectura.\n\n"
            "Consulta el uso completo de tu organización, no solo este equipo:",
            parent=self.usage_dialog or self.root,
            show="*",
        )
        if not admin_key or not admin_key.strip():
            return False
        admin_key = admin_key.strip()
        save_secret(SECRETS_PATH, key_name, admin_key)
        os.environ[key_name] = admin_key
        preferences = load_preferences(PREFERENCES_PATH)
        preferences["usage_onboarding_dismissed"] = False
        save_preferences(preferences, PREFERENCES_PATH)
        self.usage_error = ""
        self.refresh_usage(silent=False)
        return True

    def refresh_usage(self, silent: bool = False) -> None:
        if self.usage_refresh_job:
            try:
                self.root.after_cancel(self.usage_refresh_job)
            except tk.TclError:
                pass
            self.usage_refresh_job = None
        if not self.usage_config.get("enabled", True):
            self.usage_status_var.set("USO OPENAI // desactivado en config.json")
            return
        if self.is_generating:
            self.usage_refresh_pending = True
            self.usage_status_var.set(
                "USO OPENAI // actualizaci\u00f3n pendiente hasta terminar la respuesta"
            )
            return
        if self.usage_loading:
            if not silent:
                self.usage_status_var.set("USO OPENAI // consulta ya en curso")
            return

        key_name = str(
            self.usage_config.get("admin_api_key_env", "OPENAI_ADMIN_KEY")
        )
        admin_key = os.getenv(key_name, "").strip()
        if not admin_key:
            self.usage_error = (
                f"No se encontr\u00f3 {key_name}. Agrega una Admin API Key de OpenAI "
                "a secrets.env y reinicia el programa."
            )
            self.usage_status_var.set(f"USO OPENAI // falta {key_name}")
            self._update_usage_widgets()
            self._schedule_usage_refresh()
            return

        quota_groups = self._resolved_quota_groups()
        if not quota_groups:
            self.usage_error = "No hay grupos de cuota configurados en config.json."
            self.usage_status_var.set("USO OPENAI // configuraci\u00f3n incompleta")
            self._update_usage_widgets()
            return

        self.usage_loading = True
        self.usage_refresh_pending = False
        self.usage_error = ""
        self.usage_request_id += 1
        request_id = self.usage_request_id
        self.usage_status_var.set("USO OPENAI // consultando organizaci\u00f3n...")
        self.usage_detail_button.configure(state="disabled")

        timeout = max(3.0, float(self.usage_config.get("request_timeout_seconds", 12)))
        total_timeout = max(
            timeout + 3.0,
            float(self.usage_config.get("total_timeout_seconds", timeout * 2 + 4)),
        )
        usage_url = str(
            self.usage_config.get(
                "usage_url",
                "https://api.openai.com/v1/organization/usage/completions",
            )
        )
        costs_url = str(
            self.usage_config.get(
                "costs_url", "https://api.openai.com/v1/organization/costs"
            )
        )

        if self.usage_watchdog_job:
            try:
                self.root.after_cancel(self.usage_watchdog_job)
            except tk.TclError:
                pass
        self.usage_watchdog_job = self.root.after(
            int(total_timeout * 1000),
            lambda rid=request_id: self._usage_watchdog_timeout(rid, total_timeout),
        )

        def worker() -> None:
            try:
                result = fetch_openai_org_usage(
                    admin_key,
                    quota_groups,
                    usage_url=usage_url,
                    costs_url=costs_url,
                    timeout=timeout,
                )
                self.events.put(("usage_done", {"request_id": request_id, "data": result}))
            except UsageError as exc:
                self.events.put(("usage_error", {"request_id": request_id, "error": str(exc)}))
            except Exception as exc:
                self.events.put(
                    (
                        "usage_error",
                        {
                            "request_id": request_id,
                            "error": f"{exc.__class__.__name__}: {exc}",
                        },
                    )
                )

        threading.Thread(
            target=worker, daemon=True, name=f"openai-org-usage-{request_id}"
        ).start()

    def _suspend_usage_for_generation(self) -> None:
        if not self.usage_loading:
            return
        self.usage_request_id += 1
        self.usage_loading = False
        self.usage_refresh_pending = True
        if self.usage_watchdog_job:
            try:
                self.root.after_cancel(self.usage_watchdog_job)
            except tk.TclError:
                pass
            self.usage_watchdog_job = None
        try:
            self.usage_detail_button.configure(state="normal")
        except tk.TclError:
            pass
        self.usage_status_var.set(
            "USO OPENAI // consulta pospuesta para priorizar la respuesta"
        )

    def _usage_watchdog_timeout(self, request_id: int, seconds: float) -> None:
        self.usage_watchdog_job = None
        if not self.usage_loading or request_id != self.usage_request_id:
            return
        self._finish_usage_refresh(
            None,
            f"La consulta no respondi\u00f3 en {int(seconds)} segundos. "
            "Revisa la conexi\u00f3n, la Admin API Key y vuelve a intentar.",
        )

    def _finish_usage_refresh(
        self, data: Optional[Dict[str, Any]], error: str = ""
    ) -> None:
        if self.usage_watchdog_job:
            try:
                self.root.after_cancel(self.usage_watchdog_job)
            except tk.TclError:
                pass
            self.usage_watchdog_job = None
        self.usage_loading = False
        try:
            self.usage_detail_button.configure(state="normal")
        except tk.TclError:
            pass
        if data is not None:
            self.usage_data = data
            self.usage_error = ""
        else:
            self.usage_error = error or "No se pudo consultar el uso."
            self.usage_status_var.set(f"USO OPENAI // ERROR // {self.usage_error[:90]}")
        self._update_usage_widgets()
        self._schedule_usage_refresh()

    def _update_usage_widgets(self) -> None:
        parts = []
        if self.usage_data:
            quotas = self.usage_data.get("quotas", {})
            for key, label in (("L1", "livianos"), ("L2", "pesados")):
                quota = quotas.get(key, {}) if isinstance(quotas, dict) else {}
                percentage = float(quota.get("percentage", 0.0))
                parts.append(
                    f"GPT {label} {self._format_percentage(percentage)}%"
                )
            updated = str(self.usage_data.get("updated_at", ""))
            try:
                updated_time = datetime.fromisoformat(updated).astimezone().strftime(
                    "%H:%M:%S"
                )
            except ValueError:
                updated_time = "--:--:--"
            self.usage_status_var.set(
                f"USO OPENAI // D\u00cdA UTC {self.usage_data.get('day_utc', '--')} "
                f"// actualizado {updated_time}"
            )
        elif self.usage_error:
            parts.append(f"GPT error")
        else:
            parts.append("GPT esperando...")

        if self.usage_data:
            now_utc = datetime.now(timezone.utc)
            next_midnight = now_utc.replace(hour=0, minute=0, second=0, microsecond=0)
            if now_utc >= next_midnight:
                next_midnight += timedelta(days=1)
            remaining = next_midnight - now_utc
            total_secs = int(remaining.total_seconds())
            hours = total_secs // 3600
            mins = (total_secs % 3600) // 60
            parts.append(f"reset en {hours}h {mins}m")

        self.usage_summary_var.set(" | ".join(parts))
        self._refresh_usage_detail_text()

    def show_usage_panel(self) -> None:
        _mod_show_usage_panel(self)

    def _refresh_usage_detail_text(self) -> None:
        _mod_refresh_usage_detail_text(self)

    def _attach_context_menu(self, widget: tk.Text, editable: bool) -> None:
        _comp_attach_context_menu(widget, editable)

    def _select_all(self, widget: tk.Text) -> str:
        return _comp_select_all(widget)


    def _openai_countdown_ticker(self) -> None:
        if not hasattr(self, "usage_summary_var"):
            self._openai_countdown_job = self.root.after(5000, self._openai_countdown_ticker)
            return
        self._update_usage_widgets()
        self._openai_countdown_job = self.root.after(5000, self._openai_countdown_ticker)

    def check_for_updates(self) -> None:
        if os.environ.get("IA_LOCAL_DOS_PORTABLE") == "1":
            self.status_var.set("ACTUALIZACIONES // administradas por el lanzador portable")
            return
        update_config = self.config.get("updates", {})
        if not update_config.get("enabled", False):
            return
        repo_dir = BASE_DIR
        if not (repo_dir / ".git").exists():
            self.status_var.set("ACTUALIZACIONES // repo Git no disponible")
            return

        def worker() -> None:
            timeout = max(5, int(update_config.get("timeout_seconds", 20)))
            try:
                subprocess.run(
                    ["git", "fetch", "--quiet"],
                    cwd=repo_dir,
                    check=True,
                    timeout=timeout,
                )
                upstream = subprocess.run(
                    ["git", "rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{u}"],
                    cwd=repo_dir,
                    check=False,
                    capture_output=True,
                    text=True,
                    timeout=timeout,
                )
                if upstream.returncode != 0:
                    self.events.put(("update_status", "ACTUALIZACIONES // rama sin upstream"))
                    return
                local = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repo_dir, text=True, timeout=timeout).strip()
                remote = subprocess.check_output(["git", "rev-parse", "@{u}"], cwd=repo_dir, text=True, timeout=timeout).strip()
                base = subprocess.check_output(["git", "merge-base", "HEAD", "@{u}"], cwd=repo_dir, text=True, timeout=timeout).strip()
                if local == remote:
                    self.events.put(("update_status", "ACTUALIZACIONES // al d\u00eda"))
                    return
                if local != base:
                    self.events.put(("update_status", "ACTUALIZACIONES // cambios remotos no fast-forward"))
                    return
                subprocess.run(
                    ["git", "pull", "--ff-only", "--quiet"],
                    cwd=repo_dir,
                    check=True,
                    timeout=timeout,
                )
                self.events.put(("update_applied", "ACTUALIZACI\u00d3N INSTALADA // cerrando para reiniciar"))
            except Exception as exc:
                self.events.put(("update_status", f"ACTUALIZACIONES // {exc.__class__.__name__}: {exc}"))

        threading.Thread(target=worker, daemon=True, name="auto-update").start()

    def _bind_shortcuts(self) -> None:
        self.root.bind_all("<Control-Return>", self._shortcut_send)
        self.root.bind_all("<Control-n>", self._shortcut_new)
        self.root.bind_all("<Control-l>", self._shortcut_focus_input)
        self.root.bind_all("<Control-Shift-C>", self._shortcut_copy_last)
        self.root.bind_all("<F2>", self._shortcut_rename)
        self.root.bind_all("<Escape>", self._shortcut_cancel)
        self.root.bind_all("<Control-Tab>", self._shortcut_next_conversation)

    def _shortcut_send(self, _event: tk.Event) -> str:
        self.send_message()
        return "break"

    def _shortcut_new(self, _event: tk.Event) -> str:
        self.new_conversation()
        return "break"

    def _shortcut_focus_input(self, _event: tk.Event) -> str:
        self.input_text.focus_set()
        return "break"

    def _shortcut_copy_last(self, _event: tk.Event) -> str:
        self.copy_last_response()
        return "break"

    def _shortcut_rename(self, _event: tk.Event) -> str:
        self.rename_conversation()
        return "break"

    def _shortcut_cancel(self, _event: tk.Event) -> str:
        self.cancel_generation()
        return "break"

    def _shortcut_next_conversation(self, _event: tk.Event) -> str:
        if self.is_generating or not self.conversation_ids:
            return "break"
        selection = self.conversation_list.curselection()
        index = selection[0] if selection else 0
        index = (index + 1) % len(self.conversation_ids)
        self.conversation_list.selection_clear(0, tk.END)
        self.conversation_list.selection_set(index)
        self.conversation_list.activate(index)
        self.conversation_list.see(index)
        self.load_conversation(self.conversation_ids[index])
        return "break"

    def _set_initial_provider(self) -> None:
        requested = self.config.get("app", {}).get("default_provider")
        provider = requested if requested in self.providers else next(iter(self.providers))
        self.provider_var.set(provider)
        self._refresh_models(provider)

    def _refresh_models(self, provider: str, preferred: Optional[str] = None) -> None:
        provider_config = self.providers[provider]
        models = list(provider_config.get("models", []))
        if preferred and preferred not in models:
            models.insert(0, preferred)
        self.model_combo.configure(values=models)
        default_model = preferred or provider_config.get("default_model")
        if default_model not in models and models:
            default_model = models[0]
        self.model_var.set(default_model or "")

    def _load_or_create_first_conversation(self) -> None:
        rows = self.db.list_conversations()
        if not rows:
            conversation_id = self.db.create_conversation(
                "Nueva conversaci\u00f3n", self.provider_var.get(), self.model_var.get()
            )
        else:
            conversation_id = int(rows[0]["id"])
        self.reload_conversations(select_id=conversation_id)
        self.load_conversation(conversation_id)
        self.input_text.focus_set()

    def reload_conversations(self, select_id: Optional[int] = None) -> None:
        rows = self.db.list_conversations()
        self.conversation_ids = [int(row["id"]) for row in rows]
        self.conversation_list.delete(0, tk.END)
        for row in rows:
            title = str(row["title"]).replace("\n", " ").strip() or "Sin t\u00edtulo"
            if len(title) > 28:
                title = title[:28].rstrip() + "\u2026"
            self.conversation_list.insert(tk.END, title)

        target = select_id or self.current_conversation_id
        if target in self.conversation_ids:
            index = self.conversation_ids.index(int(target))
            self.conversation_list.selection_set(index)
            self.conversation_list.activate(index)
            self.conversation_list.see(index)

    def _on_conversation_select(self, _event: tk.Event) -> None:
        if self.loading_conversation or self.is_generating:
            return
        selection = self.conversation_list.curselection()
        if selection:
            self.load_conversation(self.conversation_ids[selection[0]])

    def _open_selected_conversation(self) -> None:
        selection = self.conversation_list.curselection()
        if selection and not self.is_generating:
            self.load_conversation(self.conversation_ids[selection[0]])

    def load_conversation(self, conversation_id: int) -> None:
        row = self.db.get_conversation(conversation_id)
        if not row:
            return
        self.loading_conversation = True
        self.current_conversation_id = conversation_id

        provider = str(row["provider"])
        if provider not in self.providers:
            provider = next(iter(self.providers))
        self.provider_var.set(provider)
        self._refresh_models(provider, str(row["model"]))

        self._clear_transcript()
        system_prompt = str(row["system_prompt"]).strip()
        if system_prompt:
            self._insert_message(
                "system", system_prompt, None, None, str(row["created_at"]), "complete"
            )
        for message in self.db.get_messages(conversation_id):
            self._insert_message(
                str(message["role"]),
                str(message["content"]),
                message["provider"],
                message["model"],
                str(message["created_at"]),
                str(message["status"]),
            )
        self.loading_conversation = False
        self.status_var.set(f"CHAT #{conversation_id} CARGADO // {row['title']}")

    def _clear_transcript(self) -> None:
        _mod_clear_transcript(self.transcript)

    def _display_time(self, timestamp: str) -> str:
        return _mod_display_time(timestamp)

    def _insert_message(
        self,
        role: str,
        content: str,
        provider: Optional[str],
        model: Optional[str],
        created_at: str,
        status: str,
    ) -> None:
        _mod_insert_message(self.transcript, role, content, provider, model, created_at, status)

    def _on_provider_changed(self, _event: Optional[tk.Event] = None) -> None:
        provider = self.provider_var.get()
        if provider not in self.providers:
            return
        self._refresh_models(provider)
        if self.current_conversation_id and not self.loading_conversation:
            self.db.update_conversation(
                self.current_conversation_id,
                provider=provider,
                model=self.model_var.get(),
            )
            self.reload_conversations(select_id=self.current_conversation_id)
        self.status_var.set(f"PROVEEDOR ACTIVO // {provider.upper()}")

    def _on_model_changed(self, _event: Optional[tk.Event] = None) -> None:
        if self.current_conversation_id and not self.loading_conversation:
            self.db.update_conversation(
                self.current_conversation_id,
                provider=self.provider_var.get(),
                model=self.model_var.get(),
            )
        self.status_var.set(f"MODELO ACTIVO // {self.model_var.get()}")

    def new_conversation(self) -> None:
        if self.is_generating:
            return
        conversation_id = self.db.create_conversation(
            "Nueva conversaci\u00f3n", self.provider_var.get(), self.model_var.get()
        )
        self.reload_conversations(select_id=conversation_id)
        self.load_conversation(conversation_id)
        self.input_text.delete("1.0", tk.END)
        self.input_text.focus_set()

    def rename_conversation(self) -> None:
        if self.is_generating or not self.current_conversation_id:
            return
        row = self.db.get_conversation(self.current_conversation_id)
        if not row:
            return
        title = simpledialog.askstring(
            "Renombrar conversaci\u00f3n",
            "Nuevo nombre:",
            initialvalue=str(row["title"]),
            parent=self.root,
        )
        if title and title.strip():
            self.db.update_conversation(self.current_conversation_id, title=title.strip())
            self.reload_conversations(select_id=self.current_conversation_id)
            self.status_var.set("CONVERSACI\u00d3N RENOMBRADA")

    def delete_conversation(self) -> None:
        if self.is_generating or not self.current_conversation_id:
            return
        row = self.db.get_conversation(self.current_conversation_id)
        if not row:
            return
        confirmed = messagebox.askyesno(
            "Borrar conversaci\u00f3n",
            f"\u00bfBorrar permanentemente '{row['title']}' y todos sus mensajes?",
            icon="warning",
            parent=self.root,
        )
        if not confirmed:
            return
        old_id = self.current_conversation_id
        self.db.delete_conversation(old_id)
        rows = self.db.list_conversations()
        if rows:
            next_id = int(rows[0]["id"])
        else:
            next_id = self.db.create_conversation(
                "Nueva conversaci\u00f3n", self.provider_var.get(), self.model_var.get()
            )
        self.reload_conversations(select_id=next_id)
        self.load_conversation(next_id)

    def edit_system_prompt(self) -> None:
        if self.is_generating or not self.current_conversation_id:
            return
        row = self.db.get_conversation(self.current_conversation_id)
        if not row:
            return
        show_system_prompt_dialog(self.root, self, str(row["system_prompt"]))

    def copy_last_response(self) -> None:
        if not self.current_conversation_id:
            return
        content = self.db.last_assistant_message(self.current_conversation_id)
        if not content:
            self.status_var.set("NO HAY RESPUESTA DE IA PARA COPIAR")
            return
        self.root.clipboard_clear()
        self.root.clipboard_append(content)
        self.status_var.set("\u00daLTIMA RESPUESTA COPIADA AL PORTAPAPELES")

    def send_message(self) -> None:
        if self.is_generating:
            self.status_var.set("YA HAY UNA RESPUESTA EN CURSO // Esc para cancelar")
            return
        text = self.input_text.get("1.0", "end-1c").strip()
        if not text:
            self.status_var.set("LA ENTRADA EST\u00c1 VAC\u00cdA")
            self.input_text.focus_set()
            return
        if not self.current_conversation_id:
            self.new_conversation()
        assert self.current_conversation_id is not None

        provider = self.provider_var.get()
        model = self.model_var.get()
        provider_config = self.providers.get(provider)
        if not provider_config:
            messagebox.showerror("Proveedor", "El proveedor seleccionado no existe.")
            return

        key_name = str(provider_config.get("api_key_env", ""))
        api_key = os.getenv(key_name, "").strip()
        if not api_key:
            messagebox.showerror(
                "Falta API key",
                f"No se encontr\u00f3 {key_name}.\n\nEdita secrets.env, pega la clave y reinicia el programa.",
                parent=self.root,
            )
            self.status_var.set(f"FALTA CLAVE // {key_name}")
            return

        conversation = self.db.get_conversation(self.current_conversation_id)
        if not conversation:
            return

        self.db.update_conversation(
            self.current_conversation_id, provider=provider, model=model
        )
        self.db.add_message(self.current_conversation_id, "user", text)

        if str(conversation["title"]) == "Nueva conversaci\u00f3n":
            clean_title = " ".join(text.split())
            if len(clean_title) > 46:
                clean_title = clean_title[:46].rstrip() + "\u2026"
            self.db.update_conversation(self.current_conversation_id, title=clean_title)

        self._insert_message("user", text, None, None, now_iso(), "complete")
        self.input_text.delete("1.0", tk.END)

        system_prompt = str(conversation["system_prompt"]).strip()
        use_openai_state = provider.upper().startswith("OPENAI")
        if use_openai_state:
            messages = [{"role": "user", "content": text}]
            previous_response_id = str(
                conversation["previous_response_id"] or ""
            ).strip()
        else:
            history_limit = int(self.generation.get("history_message_limit", 5))
            messages = self.db.get_context_messages(
                self.current_conversation_id, history_limit
            )
            previous_response_id = ""
        if system_prompt:
            messages.insert(0, {"role": "system", "content": system_prompt})

        token_limit = self._selected_token_limit()
        request_generation = dict(self.generation)
        request_generation["max_output_tokens"] = token_limit
        if use_openai_state and previous_response_id:
            request_generation["previous_response_id"] = previous_response_id
        self._suspend_usage_for_generation()

        self.active_message_id = self.db.add_message(
            self.current_conversation_id,
            "assistant",
            "",
            provider,
            model,
            status="streaming",
        )
        self.active_response = ""
        self.active_provider = provider
        self.active_model = model
        self.active_token_limit = token_limit
        self.active_token_label = self.token_limit_var.get()
        self._begin_stream_display(provider, model)
        self._set_generating(True)
        self.stop_event.clear()

        def worker() -> None:
            outcome: Dict[str, Any] = {}
            try:
                for fragment in stream_chat(
                    provider_config,
                    api_key,
                    model,
                    messages,
                    request_generation,
                    self.stop_event,
                    outcome,
                ):
                    if self.stop_event.is_set():
                        break
                    self.events.put(("chunk", fragment))
                self.events.put(
                    ("cancelled", None)
                    if self.stop_event.is_set()
                    else ("done", outcome)
                )
            except ProviderError as exc:
                if self.stop_event.is_set():
                    self.events.put(("cancelled", None))
                else:
                    self.events.put(("error", str(exc)))
            except Exception as exc:
                self.events.put(("error", f"{exc.__class__.__name__}: {exc}"))

        self.worker = threading.Thread(target=worker, daemon=True, name="ai-stream")
        self.worker.start()
        self.reload_conversations(select_id=self.current_conversation_id)

    def _begin_stream_display(self, provider: str, model: str) -> None:
        _mod_begin_stream_display(self.transcript, provider, model)

    def _append_stream_text(self, text: str) -> None:
        _mod_append_stream_text(self.transcript, text)

    def _set_generating(self, active: bool) -> None:
        self.is_generating = active
        normal = "normal" if not active else "disabled"
        combo_state = "readonly" if not active else "disabled"
        self.send_button.configure(state=normal)
        self.cancel_button.configure(state="normal" if active else "disabled")
        self.new_button.configure(state=normal)
        self.rename_button.configure(state=normal)
        self.delete_button.configure(state=normal)
        self.system_button.configure(state=normal)
        self.provider_combo.configure(state=combo_state)
        self.model_combo.configure(state=combo_state)
        self.token_limit_combo.configure(state=combo_state)
        self.conversation_list.configure(state=normal)
        if active:
            self.status_var.set("GENERANDO... // Esc cancela la solicitud")
        else:
            self.input_text.focus_set()

    def cancel_generation(self) -> None:
        if not self.is_generating:
            return
        self.stop_event.set()
        self.status_var.set("CANCELACI\u00d3N SOLICITADA // esperando cierre del stream")
        self.cancel_button.configure(state="disabled")

    def _schedule_partial_save(self) -> None:
        if self.partial_save_job:
            self.root.after_cancel(self.partial_save_job)
        self.partial_save_job = self.root.after(650, self._persist_partial_response)

    def _persist_partial_response(self) -> None:
        self.partial_save_job = None
        if self.active_message_id is not None:
            self.db.update_message(
                self.active_message_id, self.active_response, "streaming"
            )

    def _drain_events(self) -> None:
        try:
            while True:
                event, payload = self.events.get_nowait()
                if event == "chunk" and payload:
                    self.active_response += payload
                    self._append_stream_text(payload)
                    self._schedule_partial_save()
                elif event in {"done", "cancelled", "error"}:
                    self._finish_generation(event, payload)
                elif event == "usage_done" and isinstance(payload, dict):
                    request_id = int(payload.get("request_id", -1))
                    if request_id == self.usage_request_id and self.usage_loading:
                        data = payload.get("data")
                        if isinstance(data, dict):
                            self._finish_usage_refresh(data)
                elif event == "usage_error" and isinstance(payload, dict):
                    request_id = int(payload.get("request_id", -1))
                    if request_id == self.usage_request_id and self.usage_loading:
                        self._finish_usage_refresh(
                            None, str(payload.get("error") or "Error desconocido")
                        )
                elif event == "update_status" and payload:
                    self.status_var.set(str(payload)[:140])
                elif event == "update_applied" and payload:
                    self.status_var.set(str(payload)[:140])
                    self.root.after(900, self.on_close)
        except queue.Empty:
            pass
        self.root.after(45, self._drain_events)

    def _run_pending_usage_refresh(self) -> None:
        if self.is_generating:
            self.usage_refresh_pending = True
            return
        if not self.usage_refresh_pending:
            return
        self.usage_refresh_pending = False
        self.refresh_usage(silent=True)

    def _finish_generation(self, result: str, detail: Any) -> None:
        if not self.is_generating:
            return
        if self.partial_save_job:
            self.root.after_cancel(self.partial_save_job)
            self.partial_save_job = None

        metadata = detail if isinstance(detail, dict) else {}
        finish_reason = str(metadata.get("finish_reason") or "").lower()
        incomplete_reason = str(metadata.get("incomplete_reason") or "").lower()
        response_status = str(metadata.get("status") or "").lower()
        is_incomplete = (
            response_status == "incomplete"
            or finish_reason in {"length", "content_filter"}
            or bool(incomplete_reason)
        )

        status = "complete"
        self.transcript.configure(state="normal")
        if result == "error":
            error_text = str(detail or "Error desconocido")
            status = "error"
            self.transcript.insert(
                tk.END, f"\n[ERROR DE API] {error_text}", "error"
            )
            self.status_var.set(f"ERROR // {error_text}")
        elif result == "cancelled":
            status = "cancelled"
            self.transcript.insert(tk.END, "\n[GENERACI\u00d3N CANCELADA]", "cancelled")
            self.status_var.set("GENERACI\u00d3N CANCELADA // respuesta parcial guardada")
        else:
            if not self.active_response:
                self.active_response = "(El proveedor devolvi\u00f3 una respuesta vac\u00eda.)"
                self.transcript.insert(tk.END, self.active_response, "assistant_body")
            if is_incomplete:
                status = "incomplete"
                if finish_reason == "content_filter" or incomplete_reason == "content_filter":
                    warning = "[RESPUESTA INCOMPLETA // FILTRO DEL PROVEEDOR]"
                else:
                    limit_text = self._format_integer(self.active_token_limit)
                    warning = (
                        "[RESPUESTA INCOMPLETA // L\u00cdMITE DE SALIDA ALCANZADO "
                        f"({limit_text} TOKENS)]"
                    )
                self.transcript.insert(tk.END, f"\n{warning}", "incomplete")
                self.status_var.set("RESPUESTA INCOMPLETA // aumenta el techo y reintenta")
            else:
                self.status_var.set("RESPUESTA COMPLETA // guardada localmente")
        self.transcript.insert(tk.END, "\n\n")
        self.transcript.configure(state="disabled")
        self.transcript.see(tk.END)

        if self.active_message_id is not None:
            self.db.update_message(self.active_message_id, self.active_response, status)

        response_id = str(metadata.get("response_id") or "").strip()
        if (
            result == "done"
            and status == "complete"
            and response_id
            and self.current_conversation_id is not None
            and self.active_provider.upper().startswith("OPENAI")
        ):
            self.db.update_conversation(
                self.current_conversation_id,
                previous_response_id=response_id,
            )

        completed_provider = self.active_provider
        self.active_message_id = None
        self.active_response = ""
        self.active_provider = ""
        self.active_model = ""
        self.active_token_limit = 0
        self.active_token_label = ""
        self.worker = None
        self._set_generating(False)
        self.reload_conversations(select_id=self.current_conversation_id)

        if completed_provider.upper().startswith("OPENAI"):
            self.usage_refresh_pending = True
        if self.usage_refresh_pending:
            self.root.after(2500, self._run_pending_usage_refresh)

    def on_close(self) -> None:
        if self.usage_watchdog_job:
            try:
                self.root.after_cancel(self.usage_watchdog_job)
            except tk.TclError:
                pass
            self.usage_watchdog_job = None
        if self.usage_refresh_job:
            try:
                self.root.after_cancel(self.usage_refresh_job)
            except tk.TclError:
                pass
            self.usage_refresh_job = None
        if self._openai_countdown_job:
            try:
                self.root.after_cancel(self._openai_countdown_job)
            except tk.TclError:
                pass
            self._openai_countdown_job = None
        if self.is_generating:
            self.stop_event.set()
            if self.partial_save_job:
                self.root.after_cancel(self.partial_save_job)
                self.partial_save_job = None
            if self.active_message_id is not None:
                self.db.update_message(
                    self.active_message_id, self.active_response, "cancelled"
                )
        self.root.destroy()
