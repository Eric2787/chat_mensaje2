"""Interfaz gráfica de escritorio (Tkinter) para el sistema de Chat Distribuido."""
from __future__ import annotations

from datetime import datetime
import queue
import threading
import tkinter as tk
from tkinter import messagebox, simpledialog, ttk
from typing import Any

from gui_client.api_client import (
    ApiError,
    ChatApiClient,
    GENERAL_CONVERSATION_ID,
    ServiceEndpoints,
    compute_conversation_id,
)

# Paleta moderna oscura
BG_DARK = "#0f172a"
BG_PANEL = "#1e293b"
BG_INPUT = "#334155"
BG_HOVER = "#475569"
FG_TEXT = "#f8fafc"
FG_MUTED = "#94a3b8"
ACCENT = "#3b82f6"
ACCENT_HOVER = "#2563eb"
GREEN = "#22c55e"
RED = "#ef4444"
YELLOW = "#f59e0b"


def _fmt_time(iso_str: str | None) -> str:
    if not iso_str:
        return ""
    try:
        dt = datetime.fromisoformat(iso_str.replace("Z", "+00:00"))
        return dt.astimezone().strftime("%H:%M")
    except Exception:
        return iso_str[:16]


class ChatGuiApp:
    """Aplicación principal de escritorio."""

    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("Chat Distribuido — Cliente GUI")
        self.root.geometry("1080x700")
        self.root.minsize(880, 560)
        self.root.configure(bg=BG_DARK)

        self.endpoints = ServiceEndpoints()
        self.client = ChatApiClient(self.endpoints)

        self.user_id: str | None = None
        self.username: str | None = None
        self.access_token: str | None = None

        self.active_recipient_id: str | None = None
        self.active_recipient_name: str = "Sala General"
        self.active_conversation_id: str = GENERAL_CONVERSATION_ID

        self.users_by_id: dict[str, dict[str, Any]] = {}
        self.online_ids: set[str] = set()
        self.messages: list[dict[str, Any]] = []
        self.selected_msg_idx: int | None = None

        self._configure_styles()
        self.container = tk.Frame(self.root, bg=BG_DARK)
        self.container.pack(fill=tk.BOTH, expand=True)

        self._build_auth_view()
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        self.root.after(100, self._poll_ws_events)

    def _configure_styles(self) -> None:
        style = ttk.Style()
        try:
            style.theme_use("clam")
        except Exception:
            pass
        style.configure("TNotebook", background=BG_DARK, borderwidth=0)
        style.configure(
            "TNotebook.Tab",
            background=BG_PANEL,
            foreground=FG_MUTED,
            padding=(14, 7),
            font=("Segoe UI", 10, "bold"),
        )
        style.map(
            "TNotebook.Tab",
            background=[("selected", ACCENT)],
            foreground=[("selected", FG_TEXT)],
        )
        style.configure(
            "Treeview",
            background=BG_PANEL,
            foreground=FG_TEXT,
            fieldbackground=BG_PANEL,
            rowheight=26,
            borderwidth=0,
            font=("Segoe UI", 9),
        )
        style.configure(
            "Treeview.Heading",
            background=BG_INPUT,
            foreground=FG_TEXT,
            font=("Segoe UI", 9, "bold"),
        )

    def _clear_container(self) -> None:
        for child in self.container.winfo_children():
            child.destroy()

    # ═══════════════════════════════════════════════════════════════════
    # VISTA DE AUTENTICACIÓN (LOGIN / REGISTRO)
    # ═══════════════════════════════════════════════════════════════════
    def _build_auth_view(self) -> None:
        self._clear_container()

        wrapper = tk.Frame(self.container, bg=BG_DARK)
        wrapper.place(relx=0.5, rely=0.5, anchor=tk.CENTER)

        card = tk.Frame(wrapper, bg=BG_PANEL, padx=32, pady=26, width=440)
        card.pack()

        tk.Label(
            card,
            text="Chat Seguro Distribuido",
            font=("Segoe UI", 18, "bold"),
            bg=BG_PANEL,
            fg=FG_TEXT,
        ).pack(pady=(0, 4))
        tk.Label(
            card,
            text="Microservicios + Cifrado AES-256-GCM + Historial + Auditoría",
            font=("Segoe UI", 9),
            bg=BG_PANEL,
            fg=FG_MUTED,
        ).pack(pady=(0, 16))

        nb = ttk.Notebook(card)
        nb.pack(fill=tk.BOTH, expand=True)

        login_tab = tk.Frame(nb, bg=BG_PANEL, pady=14)
        reg_tab = tk.Frame(nb, bg=BG_PANEL, pady=14)
        cfg_tab = tk.Frame(nb, bg=BG_PANEL, pady=14)
        nb.add(login_tab, text="Iniciar sesión")
        nb.add(reg_tab, text="Crear cuenta")
        nb.add(cfg_tab, text="Servidores")

        # --- Login ---
        tk.Label(
            login_tab, text="Usuario o correo:", bg=BG_PANEL, fg=FG_TEXT, anchor="w"
        ).pack(fill=tk.X)
        self.login_id_var = tk.StringVar()
        login_id_entry = tk.Entry(
            login_tab,
            textvariable=self.login_id_var,
            bg=BG_INPUT,
            fg=FG_TEXT,
            insertbackground=FG_TEXT,
            relief=tk.FLAT,
            font=("Segoe UI", 10),
        )
        login_id_entry.pack(fill=tk.X, ipady=6, pady=(4, 10))
        login_id_entry.focus_set()

        tk.Label(
            login_tab, text="Contraseña:", bg=BG_PANEL, fg=FG_TEXT, anchor="w"
        ).pack(fill=tk.X)
        self.login_pw_var = tk.StringVar()
        login_pw_entry = tk.Entry(
            login_tab,
            textvariable=self.login_pw_var,
            show="*",
            bg=BG_INPUT,
            fg=FG_TEXT,
            insertbackground=FG_TEXT,
            relief=tk.FLAT,
            font=("Segoe UI", 10),
        )
        login_pw_entry.pack(fill=tk.X, ipady=6, pady=(4, 14))
        login_pw_entry.bind("<Return>", lambda _e: self._do_login())

        self.login_btn = tk.Button(
            login_tab,
            text="Entrar al Chat",
            command=self._do_login,
            bg=ACCENT,
            fg=FG_TEXT,
            activebackground=ACCENT_HOVER,
            activeforeground=FG_TEXT,
            relief=tk.FLAT,
            font=("Segoe UI", 10, "bold"),
            cursor="hand2",
            pady=8,
        )
        self.login_btn.pack(fill=tk.X)

        # --- Registro ---
        fields = [
            ("Nombre de usuario:", "reg_user_var", False),
            ("Correo electrónico:", "reg_email_var", False),
            ("Contraseña:", "reg_pw_var", True),
            ("Confirmar contraseña:", "reg_pw2_var", True),
        ]
        for label, attr, is_pw in fields:
            tk.Label(reg_tab, text=label, bg=BG_PANEL, fg=FG_TEXT, anchor="w").pack(
                fill=tk.X
            )
            var = tk.StringVar()
            setattr(self, attr, var)
            tk.Entry(
                reg_tab,
                textvariable=var,
                show="*" if is_pw else "",
                bg=BG_INPUT,
                fg=FG_TEXT,
                insertbackground=FG_TEXT,
                relief=tk.FLAT,
                font=("Segoe UI", 10),
            ).pack(fill=tk.X, ipady=5, pady=(2, 8))

        tk.Label(
            reg_tab,
            text="Requisito: mín. 12 caracteres, mayúscula, minúscula, número y símbolo.",
            bg=BG_PANEL,
            fg=FG_MUTED,
            font=("Segoe UI", 8),
            wraplength=360,
            justify=tk.LEFT,
        ).pack(fill=tk.X, pady=(0, 8))

        self.reg_btn = tk.Button(
            reg_tab,
            text="Registrarme",
            command=self._do_register,
            bg=GREEN,
            fg="#052e16",
            relief=tk.FLAT,
            font=("Segoe UI", 10, "bold"),
            cursor="hand2",
            pady=8,
        )
        self.reg_btn.pack(fill=tk.X)

        # --- Configuración de Servidores ---
        tk.Label(
            cfg_tab,
            text="Host rápido (para conectar a otra máquina o VM):",
            bg=BG_PANEL,
            fg=FG_TEXT,
            anchor="w",
        ).pack(fill=tk.X)
        self.host_var = tk.StringVar(value="127.0.0.1")
        host_row = tk.Frame(cfg_tab, bg=BG_PANEL)
        host_row.pack(fill=tk.X, pady=(4, 10))
        tk.Entry(
            host_row,
            textvariable=self.host_var,
            bg=BG_INPUT,
            fg=FG_TEXT,
            insertbackground=FG_TEXT,
            relief=tk.FLAT,
        ).pack(side=tk.LEFT, fill=tk.X, expand=True, ipady=5)
        tk.Button(
            host_row,
            text="Aplicar IP",
            command=self._apply_host,
            bg=ACCENT,
            fg=FG_TEXT,
            relief=tk.FLAT,
            padx=10,
        ).pack(side=tk.LEFT, padx=(6, 0))

        self.cfg_vars: dict[str, tk.StringVar] = {}
        for label, attr in [
            ("Gateway WS:", "gateway_ws_url"),
            ("Auth URL:", "auth_url"),
            ("Messages URL:", "message_url"),
            ("History URL:", "history_url"),
            ("Users URL:", "user_url"),
            ("Audit URL:", "audit_url"),
            ("Monitoring URL:", "monitoring_url"),
        ]:
            row = tk.Frame(cfg_tab, bg=BG_PANEL)
            row.pack(fill=tk.X, pady=2)
            tk.Label(
                row, text=label, width=14, anchor="w", bg=BG_PANEL, fg=FG_MUTED, font=("Segoe UI", 8)
            ).pack(side=tk.LEFT)
            v = tk.StringVar(value=getattr(self.endpoints, attr))
            self.cfg_vars[attr] = v
            tk.Entry(
                row,
                textvariable=v,
                bg=BG_INPUT,
                fg=FG_TEXT,
                insertbackground=FG_TEXT,
                relief=tk.FLAT,
                font=("Segoe UI", 8),
            ).pack(side=tk.LEFT, fill=tk.X, expand=True, ipady=3)

        self.auth_status_var = tk.StringVar(value="")
        tk.Label(
            card,
            textvariable=self.auth_status_var,
            bg=BG_PANEL,
            fg=YELLOW,
            font=("Segoe UI", 9),
            wraplength=380,
        ).pack(pady=(10, 0))

    def _apply_host(self) -> None:
        ep = ServiceEndpoints.from_host(self.host_var.get())
        self.endpoints = ep
        for attr, var in self.cfg_vars.items():
            var.set(getattr(ep, attr))
        self.auth_status_var.set(f"URLs actualizadas al host {self.host_var.get()}")

    def _sync_endpoints_from_inputs(self) -> None:
        for attr, var in self.cfg_vars.items():
            setattr(self.endpoints, attr, var.get().strip())
        self.client.endpoints = self.endpoints

    def _do_register(self) -> None:
        self._sync_endpoints_from_inputs()
        username = self.reg_user_var.get().strip()
        email = self.reg_email_var.get().strip()
        pw = self.reg_pw_var.get()
        pw2 = self.reg_pw2_var.get()
        if not username or not email or not pw:
            self.auth_status_var.set("Completa todos los campos de registro.")
            return
        self.auth_status_var.set("Registrando cuenta...")
        self.reg_btn.config(state=tk.DISABLED)

        def worker() -> None:
            try:
                self.client.register(username, email, pw, pw2)
                self.root.after(
                    0,
                    lambda: (
                        self.reg_btn.config(state=tk.NORMAL),
                        self.login_id_var.set(username),
                        self.login_pw_var.set(pw),
                        self.auth_status_var.set(
                            "Cuenta creada. Ya puedes iniciar sesión."
                        ),
                    ),
                )
            except Exception as exc:
                msg = str(exc)
                self.root.after(
                    0,
                    lambda: (
                        self.reg_btn.config(state=tk.NORMAL),
                        self.auth_status_var.set(f"Registro fallido: {msg}"),
                    ),
                )

        threading.Thread(target=worker, daemon=True).start()

    def _do_login(self) -> None:
        self._sync_endpoints_from_inputs()
        ident = self.login_id_var.get().strip()
        pw = self.login_pw_var.get()
        if not ident or not pw:
            self.auth_status_var.set("Ingresa tu usuario/correo y contraseña.")
            return
        self.auth_status_var.set("Autenticando...")
        self.login_btn.config(state=tk.DISABLED)

        def worker() -> None:
            try:
                res = self.client.login(ident, pw)
                self.root.after(0, lambda: self._on_login_success(res))
            except Exception as exc:
                msg = str(exc)
                self.root.after(
                    0,
                    lambda: (
                        self.login_btn.config(state=tk.NORMAL),
                        self.auth_status_var.set(f"Error de acceso: {msg}"),
                    ),
                )

        threading.Thread(target=worker, daemon=True).start()

    def _on_login_success(self, data: dict[str, Any]) -> None:
        self.access_token = data["access_token"]
        self.user_id = data["user_id"]
        self.username = data.get("username") or self.login_id_var.get().strip()
        self._build_main_view()
        self.client.connect_ws(self.access_token)
        self._refresh_users()
        self._load_conversation_messages()

    # ═══════════════════════════════════════════════════════════════════
    # VISTA PRINCIPAL (CHAT + MONITOREO Y AUDITORÍA)
    # ═══════════════════════════════════════════════════════════════════
    def _build_main_view(self) -> None:
        self._clear_container()

        # Barra superior
        topbar = tk.Frame(self.container, bg=BG_PANEL, height=48, padx=14)
        topbar.pack(fill=tk.X)
        topbar.pack_propagate(False)

        tk.Label(
            topbar,
            text=f"Chat Distribuido  |  Usuario: {self.username}",
            bg=BG_PANEL,
            fg=FG_TEXT,
            font=("Segoe UI", 11, "bold"),
        ).pack(side=tk.LEFT, pady=10)

        self.ws_badge_var = tk.StringVar(value="● Conectando...")
        self.ws_badge_lbl = tk.Label(
            topbar,
            textvariable=self.ws_badge_var,
            bg=BG_PANEL,
            fg=YELLOW,
            font=("Segoe UI", 9, "bold"),
        )
        self.ws_badge_lbl.pack(side=tk.LEFT, padx=16)

        tk.Button(
            topbar,
            text="Cerrar sesión",
            command=self._do_logout,
            bg=RED,
            fg=FG_TEXT,
            relief=tk.FLAT,
            padx=12,
            pady=4,
            cursor="hand2",
            font=("Segoe UI", 9, "bold"),
        ).pack(side=tk.RIGHT, pady=8)

        # Notebook principal
        self.main_nb = ttk.Notebook(self.container)
        self.main_nb.pack(fill=tk.BOTH, expand=True, padx=6, pady=6)

        chat_tab = tk.Frame(self.main_nb, bg=BG_DARK)
        mon_tab = tk.Frame(self.main_nb, bg=BG_DARK)
        self.main_nb.add(chat_tab, text="💬 Chat")
        self.main_nb.add(mon_tab, text="📊 Monitoreo y Auditoría")

        # --- Pestaña Chat ---
        sidebar = tk.Frame(chat_tab, bg=BG_PANEL, width=250)
        sidebar.pack(side=tk.LEFT, fill=tk.Y, padx=(0, 6))
        sidebar.pack_propagate(False)

        sb_head = tk.Frame(sidebar, bg=BG_PANEL, padx=10, pady=10)
        sb_head.pack(fill=tk.X)
        tk.Label(
            sb_head,
            text="Conversaciones",
            bg=BG_PANEL,
            fg=FG_TEXT,
            font=("Segoe UI", 11, "bold"),
        ).pack(side=tk.LEFT)
        tk.Button(
            sb_head,
            text="↻",
            command=self._refresh_users,
            bg=BG_INPUT,
            fg=FG_TEXT,
            relief=tk.FLAT,
            width=3,
            cursor="hand2",
        ).pack(side=tk.RIGHT)

        self.contacts_list = tk.Listbox(
            sidebar,
            bg=BG_PANEL,
            fg=FG_TEXT,
            selectbackground=ACCENT,
            selectforeground=FG_TEXT,
            borderwidth=0,
            highlightthickness=0,
            font=("Segoe UI", 10),
            activestyle="none",
        )
        self.contacts_list.pack(fill=tk.BOTH, expand=True, padx=8, pady=(0, 8))
        self.contacts_list.bind("<<ListboxSelect>>", self._on_select_conversation)
        self._contact_entries: list[tuple[str | None, str]] = []

        # Panel central de mensajes
        chat_area = tk.Frame(chat_tab, bg=BG_PANEL)
        chat_area.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        conv_head = tk.Frame(chat_area, bg=BG_INPUT, height=44, padx=12)
        conv_head.pack(fill=tk.X)
        conv_head.pack_propagate(False)
        self.conv_title_var = tk.StringVar(value="# Sala General")
        tk.Label(
            conv_head,
            textvariable=self.conv_title_var,
            bg=BG_INPUT,
            fg=FG_TEXT,
            font=("Segoe UI", 11, "bold"),
        ).pack(side=tk.LEFT, pady=8)
        tk.Label(
            conv_head,
            text="🔒 Cifrado AES-256-GCM",
            bg=BG_INPUT,
            fg=GREEN,
            font=("Segoe UI", 9, "bold"),
        ).pack(side=tk.RIGHT, pady=8)

        # Lista de mensajes (con barra de acciones arriba para editar/borrar/historial)
        msg_frame = tk.Frame(chat_area, bg=BG_DARK)
        msg_frame.pack(fill=tk.BOTH, expand=True, padx=8, pady=8)

        self.msg_listbox = tk.Listbox(
            msg_frame,
            bg=BG_DARK,
            fg=FG_TEXT,
            selectbackground=BG_HOVER,
            selectforeground=FG_TEXT,
            borderwidth=0,
            highlightthickness=0,
            font=("Consolas", 10),
        )
        scroll = tk.Scrollbar(msg_frame, command=self.msg_listbox.yview)
        self.msg_listbox.config(yscrollcommand=scroll.set)
        self.msg_listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scroll.pack(side=tk.RIGHT, fill=tk.Y)

        # Barra de acciones sobre mensaje seleccionado
        action_bar = tk.Frame(chat_area, bg=BG_PANEL, padx=8, pady=4)
        action_bar.pack(fill=tk.X)
        tk.Label(
            action_bar,
            text="Mensaje seleccionado:",
            bg=BG_PANEL,
            fg=FG_MUTED,
            font=("Segoe UI", 8),
        ).pack(side=tk.LEFT)
        for text, cmd in [
            ("Editar", self._edit_selected_message),
            ("Eliminar", self._delete_selected_message),
            ("Historial de versiones", self._show_selected_history),
            ("Recargar chat", self._load_conversation_messages),
        ]:
            tk.Button(
                action_bar,
                text=text,
                command=cmd,
                bg=BG_INPUT,
                fg=FG_TEXT,
                relief=tk.FLAT,
                font=("Segoe UI", 8),
                padx=8,
                pady=2,
                cursor="hand2",
            ).pack(side=tk.LEFT, padx=4)

        # Caja de envío
        compose = tk.Frame(chat_area, bg=BG_PANEL, padx=8, pady=8)
        compose.pack(fill=tk.X)
        self.msg_input_var = tk.StringVar()
        self.msg_entry = tk.Entry(
            compose,
            textvariable=self.msg_input_var,
            bg=BG_INPUT,
            fg=FG_TEXT,
            insertbackground=FG_TEXT,
            relief=tk.FLAT,
            font=("Segoe UI", 10),
        )
        self.msg_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, ipady=8, padx=(0, 8))
        self.msg_entry.bind("<Return>", lambda _e: self._send_message())
        self.msg_entry.focus_set()

        tk.Button(
            compose,
            text="Enviar",
            command=self._send_message,
            bg=ACCENT,
            fg=FG_TEXT,
            activebackground=ACCENT_HOVER,
            relief=tk.FLAT,
            font=("Segoe UI", 10, "bold"),
            padx=18,
            pady=6,
            cursor="hand2",
        ).pack(side=tk.RIGHT)

        # --- Pestaña Monitoreo y Auditoría ---
        mon_top = tk.Frame(mon_tab, bg=BG_DARK, pady=6)
        mon_top.pack(fill=tk.X)
        tk.Label(
            mon_top,
            text="Estado de Microservicios (VM8 Monitoring)",
            bg=BG_DARK,
            fg=FG_TEXT,
            font=("Segoe UI", 11, "bold"),
        ).pack(side=tk.LEFT, padx=6)
        tk.Button(
            mon_top,
            text="Refrescar Panel",
            command=self._refresh_monitoring_and_audit,
            bg=ACCENT,
            fg=FG_TEXT,
            relief=tk.FLAT,
            padx=12,
            pady=4,
            cursor="hand2",
        ).pack(side=tk.RIGHT, padx=6)

        self.mon_tree = ttk.Treeview(
            mon_tab,
            columns=("service", "status", "latency", "failures", "detail"),
            show="headings",
            height=8,
        )
        for col, title, width in [
            ("service", "Servicio", 140),
            ("status", "Estado", 100),
            ("latency", "Latencia (ms)", 110),
            ("failures", "Fallos", 80),
            ("detail", "Detalle", 320),
        ]:
            self.mon_tree.heading(col, text=title)
            self.mon_tree.column(col, width=width, anchor="w")
        self.mon_tree.pack(fill=tk.X, padx=6, pady=(0, 12))

        tk.Label(
            mon_tab,
            text="Últimos Eventos de Auditoría (VM7 Audit — Cadena SHA-256)",
            bg=BG_DARK,
            fg=FG_TEXT,
            font=("Segoe UI", 11, "bold"),
        ).pack(anchor="w", padx=6, pady=(4, 6))

        self.audit_tree = ttk.Treeview(
            mon_tab,
            columns=("seq", "source", "action", "outcome", "actor", "hash"),
            show="headings",
        )
        for col, title, width in [
            ("seq", "#", 50),
            ("source", "Servicio", 150),
            ("action", "Acción", 160),
            ("outcome", "Resultado", 90),
            ("actor", "Actor", 220),
            ("hash", "Hash SHA-256", 200),
        ]:
            self.audit_tree.heading(col, text=title)
            self.audit_tree.column(col, width=width, anchor="w")
        self.audit_tree.pack(fill=tk.BOTH, expand=True, padx=6, pady=(0, 6))

        self.main_nb.bind("<<NotebookTabChanged>>", self._on_tab_changed)

    def _on_tab_changed(self, _event: Any) -> None:
        if self.main_nb.index(self.main_nb.select()) == 1:
            self._refresh_monitoring_and_audit()

    # ── Contactos / Conversaciones ──────────────────────────────────────
    def _refresh_users(self) -> None:
        def worker() -> None:
            try:
                items = self.client.list_users()
                self.root.after(0, lambda: self._update_users_list(items))
            except Exception:
                pass

        threading.Thread(target=worker, daemon=True).start()

    def _update_users_list(self, items: list[dict[str, Any]]) -> None:
        self.users_by_id = {u["user_id"]: u for u in items}
        for u in items:
            if u.get("presence") == "ONLINE":
                self.online_ids.add(u["user_id"])
        self._render_contacts_sidebar()

    def _render_contacts_sidebar(self) -> None:
        if not hasattr(self, "contacts_list") or not self.contacts_list.winfo_exists():
            return
        self.contacts_list.delete(0, tk.END)
        self._contact_entries = [(None, "Sala General")]
        self.contacts_list.insert(tk.END, "# Sala General (Todos)")

        for uid, u in sorted(
            self.users_by_id.items(), key=lambda kv: kv[1].get("username", "")
        ):
            if uid == self.user_id:
                continue
            is_on = uid in self.online_ids or u.get("presence") == "ONLINE"
            dot = "●" if is_on else "○"
            uname = u.get("username", uid)
            self._contact_entries.append((uid, uname))
            self.contacts_list.insert(tk.END, f" {dot} {uname}")

        # Reseleccionar conversación activa
        for idx, (cid, _) in enumerate(self._contact_entries):
            if cid == self.active_recipient_id:
                self.contacts_list.selection_set(idx)
                break

    def _on_select_conversation(self, _event: Any) -> None:
        sel = self.contacts_list.curselection()
        if not sel:
            return
        idx = sel[0]
        if idx >= len(self._contact_entries):
            return
        target_id, target_name = self._contact_entries[idx]
        if target_id == self.active_recipient_id:
            return
        self.active_recipient_id = target_id
        self.active_recipient_name = target_name
        self.active_conversation_id = compute_conversation_id(
            self.user_id or "", target_id
        )
        prefix = "# " if target_id is None else "@ "
        self.conv_title_var.set(f"{prefix}{target_name}")
        self._load_conversation_messages()

    # ── Carga y renderizado de mensajes ─────────────────────────────────
    def _load_conversation_messages(self) -> None:
        if not self.user_id:
            return
        conv_id = self.active_conversation_id
        uid = self.user_id

        def worker() -> None:
            try:
                items = self.client.get_messages(conv_id, uid, limit=80)
                self.root.after(0, lambda: self._set_messages(conv_id, items))
            except Exception:
                pass

        threading.Thread(target=worker, daemon=True).start()

    def _set_messages(self, conv_id: str, items: list[dict[str, Any]]) -> None:
        if conv_id != self.active_conversation_id:
            return
        self.messages = items
        self._render_messages()

    def _sender_name(self, sender_id: str) -> str:
        if sender_id == self.user_id:
            return f"{self.username} (Tú)"
        if sender_id in self.users_by_id:
            return self.users_by_id[sender_id].get("username", sender_id)
        return sender_id[:8]

    def _render_messages(self) -> None:
        if not hasattr(self, "msg_listbox") or not self.msg_listbox.winfo_exists():
            return
        self.msg_listbox.delete(0, tk.END)
        for m in self.messages:
            ts = _fmt_time(m.get("created_at"))
            sender = m.get("sender_username") or self._sender_name(
                str(m.get("sender_id", ""))
            )
            content = m.get("content", "")
            status = m.get("status", "SENT")
            suffix = ""
            if status == "EDITED":
                suffix = f" [editado v{m.get('version', 1)}]"
            elif status == "DELETED":
                suffix = " [eliminado]"
            line = f"[{ts}] {sender}: {content}{suffix}"
            self.msg_listbox.insert(tk.END, line)
        if self.messages:
            self.msg_listbox.yview_moveto(1.0)

    def _send_message(self) -> None:
        text = self.msg_input_var.get().strip()
        if not text:
            return
        try:
            self.client.send_ws_message(text, to=self.active_recipient_id)
            self.msg_input_var.set("")
        except ApiError as exc:
            messagebox.showerror("Error al enviar", str(exc))

    def _get_selected_message(self) -> dict[str, Any] | None:
        sel = self.msg_listbox.curselection()
        if not sel:
            messagebox.showinfo("Selección", "Selecciona primero un mensaje de la lista.")
            return None
        idx = sel[0]
        if idx >= len(self.messages):
            return None
        return self.messages[idx]

    def _edit_selected_message(self) -> None:
        msg = self._get_selected_message()
        if not msg or not self.user_id:
            return
        if str(msg.get("sender_id")) != self.user_id:
            messagebox.showwarning("Permiso", "Solo puedes editar tus propios mensajes.")
            return
        if not msg.get("id"):
            return
        new_text = simpledialog.askstring(
            "Editar mensaje",
            "Nuevo contenido:",
            initialvalue=msg.get("content", ""),
            parent=self.root,
        )
        if not new_text or not new_text.strip():
            return
        try:
            updated = self.client.edit_message(
                str(msg["id"]),
                new_text.strip(),
                int(msg.get("version", 1)),
                self.user_id,
            )
            msg["content"] = new_text.strip()
            msg["version"] = updated.get("version", int(msg.get("version", 1)) + 1)
            msg["status"] = "EDITED"
            self._render_messages()
        except Exception as exc:
            messagebox.showerror("Error al editar", str(exc))

    def _delete_selected_message(self) -> None:
        msg = self._get_selected_message()
        if not msg or not self.user_id:
            return
        if str(msg.get("sender_id")) != self.user_id:
            messagebox.showwarning("Permiso", "Solo puedes eliminar tus propios mensajes.")
            return
        if not msg.get("id"):
            return
        if not messagebox.askyesno("Confirmar", "¿Eliminar este mensaje?"):
            return
        try:
            self.client.delete_message(
                str(msg["id"]), int(msg.get("version", 1)), self.user_id
            )
            msg["content"] = "[Mensaje eliminado]"
            msg["status"] = "DELETED"
            msg["version"] = int(msg.get("version", 1)) + 1
            self._render_messages()
        except Exception as exc:
            messagebox.showerror("Error al eliminar", str(exc))

    def _show_selected_history(self) -> None:
        msg = self._get_selected_message()
        if not msg or not self.access_token or not msg.get("id"):
            return
        try:
            data = self.client.get_message_versions(str(msg["id"]), self.access_token)
        except Exception as exc:
            messagebox.showerror("Historial no disponible", str(exc))
            return

        win = tk.Toplevel(self.root)
        win.title(f"Historial de versiones — {str(msg['id'])[:8]}")
        win.geometry("620x360")
        win.configure(bg=BG_DARK)

        tree = ttk.Treeview(
            win,
            columns=("ver", "action", "prev", "new", "time"),
            show="headings",
        )
        for col, title, w in [
            ("ver", "Ver.", 45),
            ("action", "Acción", 85),
            ("prev", "Contenido previo", 170),
            ("new", "Contenido nuevo", 180),
            ("time", "Fecha", 120),
        ]:
            tree.heading(col, text=title)
            tree.column(col, width=w, anchor="w")
        tree.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        for v in data.get("versions", []):
            tree.insert(
                "",
                tk.END,
                values=(
                    v.get("version_number"),
                    v.get("action"),
                    v.get("previous_content") or "-",
                    v.get("new_content"),
                    _fmt_time(v.get("occurred_at")),
                ),
            )

    # ── Eventos WebSocket en tiempo real ────────────────────────────────
    def _poll_ws_events(self) -> None:
        while True:
            try:
                ev = self.client.event_queue.get_nowait()
            except queue.Empty:
                break
            self._handle_ws_event(ev)
        self.root.after(100, self._poll_ws_events)

    def _handle_ws_event(self, ev: dict[str, Any]) -> None:
        etype = ev.get("type")
        if etype == "authenticated":
            if hasattr(self, "ws_badge_var"):
                self.ws_badge_var.set("● En línea (WebSocket)")
                self.ws_badge_lbl.config(fg=GREEN)
            self._sync_presence_list(ev.get("online_users", []))
        elif etype == "presence":
            self._sync_presence_list(ev.get("online_users", []))
        elif etype == "ws_disconnected":
            if hasattr(self, "ws_badge_var"):
                self.ws_badge_var.set("○ Desconectado")
                self.ws_badge_lbl.config(fg=RED)
        elif etype == "ws_error":
            if hasattr(self, "ws_badge_var"):
                self.ws_badge_var.set("● Error de conexión")
                self.ws_badge_lbl.config(fg=RED)
        elif etype == "message_sent":
            conv_id = ev.get("conversation_id") or self.active_conversation_id
            if conv_id == self.active_conversation_id:
                self.messages.append(
                    {
                        "id": ev.get("message_id"),
                        "conversation_id": conv_id,
                        "sender_id": self.user_id,
                        "sender_username": f"{self.username} (Tú)",
                        "content": ev.get("content", ""),
                        "status": "SENT",
                        "created_at": ev.get("created_at"),
                        "version": ev.get("version", 1),
                    }
                )
                self._render_messages()
        elif etype == "message":
            conv_id = ev.get("conversation_id")
            if conv_id == self.active_conversation_id:
                self.messages.append(
                    {
                        "id": ev.get("message_id"),
                        "conversation_id": conv_id,
                        "sender_id": ev.get("from"),
                        "sender_username": ev.get("from_username"),
                        "content": ev.get("content", ""),
                        "status": "SENT",
                        "created_at": ev.get("created_at"),
                        "version": ev.get("version", 1),
                    }
                )
                self._render_messages()
        elif etype in {"message.updated", "message.deleted"}:
            if ev.get("conversation_id") == self.active_conversation_id:
                self._load_conversation_messages()
        elif etype == "error":
            messagebox.showwarning("Gateway", ev.get("detail", "Error en mensaje"))

    def _sync_presence_list(self, online: list[dict[str, str]]) -> None:
        self.online_ids = {item["user_id"] for item in online if "user_id" in item}
        for item in online:
            uid = item.get("user_id")
            if uid and uid not in self.users_by_id:
                self.users_by_id[uid] = {
                    "user_id": uid,
                    "username": item.get("username", uid),
                    "presence": "ONLINE",
                }
        self._render_contacts_sidebar()

    # ── Monitoreo y Auditoría ───────────────────────────────────────────
    def _refresh_monitoring_and_audit(self) -> None:
        def worker() -> None:
            mon_data = None
            audit_data = None
            try:
                mon_data = self.client.get_monitoring_status()
            except Exception:
                pass
            try:
                audit_data = self.client.get_audit_events(limit=40)
            except Exception:
                pass
            self.root.after(
                0, lambda: self._render_monitoring_and_audit(mon_data, audit_data)
            )

        threading.Thread(target=worker, daemon=True).start()

    def _render_monitoring_and_audit(
        self, mon_data: dict[str, Any] | None, audit_data: dict[str, Any] | None
    ) -> None:
        if hasattr(self, "mon_tree") and self.mon_tree.winfo_exists():
            for row in self.mon_tree.get_children():
                self.mon_tree.delete(row)
            if mon_data:
                for s in mon_data.get("services", []):
                    self.mon_tree.insert(
                        "",
                        tk.END,
                        values=(
                            s.get("service_name"),
                            s.get("status"),
                            s.get("response_time_ms")
                            if s.get("response_time_ms") is not None
                            else "-",
                            s.get("consecutive_failures", 0),
                            s.get("detail") or "OK",
                        ),
                    )
        if hasattr(self, "audit_tree") and self.audit_tree.winfo_exists():
            for row in self.audit_tree.get_children():
                self.audit_tree.delete(row)
            if audit_data:
                for ev in audit_data.get("items", []):
                    actor = ev.get("actor") or {}
                    self.audit_tree.insert(
                        "",
                        tk.END,
                        values=(
                            ev.get("sequence_no"),
                            ev.get("source_service"),
                            ev.get("action"),
                            ev.get("outcome"),
                            actor.get("id") or actor.get("type"),
                            str(ev.get("event_hash", ""))[:18] + "...",
                        ),
                    )

    # ── Cierre ──────────────────────────────────────────────────────────
    def _do_logout(self) -> None:
        self.client.disconnect_ws()
        if self.access_token:
            self.client.logout(self.access_token)
        self.user_id = None
        self.username = None
        self.access_token = None
        self.messages = []
        self._build_auth_view()

    def _on_close(self) -> None:
        self.client.close()
        self.root.destroy()


def main() -> None:
    root = tk.Tk()
    ChatGuiApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
