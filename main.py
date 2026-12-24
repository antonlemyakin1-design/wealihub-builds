from __future__ import annotations

import json
import tkinter as tk
from tkinter import ttk, messagebox
from pathlib import Path
from datetime import datetime

from core.module_manager import ModuleManager
from developer_console import DeveloperConsole
from control_center.key_service import start_background_server

ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data"
DATA_DIR.mkdir(exist_ok=True)

DEFAULT_SETTINGS = {
    "theme": "dark",
    "accent": "#8b5cf6",
    "window_width": 1180,
    "window_height": 760
}


def read_json(path: Path, default):
    try:
        if path.exists():
            return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        pass
    return default


def write_json(path: Path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")


class WealiHubApp:
    BG = "#0b1020"
    PANEL = "#121a2b"
    PANEL_2 = "#182338"
    TEXT = "#edf2ff"
    MUTED = "#91a0ba"
    ACCENT = "#8b5cf6"
    GREEN = "#35c98a"
    RED = "#ef6474"
    BORDER = "#26344d"

    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("wealihub")
        self.root.geometry("1180x760")
        self.root.minsize(980, 640)
        self.root.configure(bg=self.BG)

        self.settings_path = DATA_DIR / "settings.json"
        self.log_path = DATA_DIR / "activity.log"
        self.settings = read_json(self.settings_path, DEFAULT_SETTINGS.copy())

        self.module_manager = ModuleManager(ROOT / "modules", DATA_DIR / "module_state.json")
        self.module_manager.discover()

        self.active_page = "Dashboard"
        self.sidebar_buttons = {}
        self.content = None
        self.status_var = tk.StringVar(value="Ready")

        self._setup_style()
        self._build_shell()
        self.show_page("Dashboard")
        self.log("wealihub запущен")

    def _setup_style(self):
        style = ttk.Style()
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure(
            "Treeview",
            background=self.PANEL_2,
            foreground=self.TEXT,
            fieldbackground=self.PANEL_2,
            rowheight=30,
            borderwidth=0
        )
        style.configure(
            "Treeview.Heading",
            background=self.PANEL,
            foreground=self.MUTED,
            relief="flat",
            font=("Segoe UI", 9, "bold")
        )
        style.map("Treeview", background=[("selected", "#33436a")])

    def _build_shell(self):
        shell = tk.Frame(self.root, bg=self.BG)
        shell.pack(fill="both", expand=True)

        sidebar = tk.Frame(shell, bg=self.PANEL, width=220)
        sidebar.pack(side="left", fill="y")
        sidebar.pack_propagate(False)

        brand = tk.Frame(sidebar, bg=self.PANEL)
        brand.pack(fill="x", padx=20, pady=(24, 28))
        tk.Label(
            brand, text="wealihub", bg=self.PANEL, fg=self.TEXT,
            font=("Segoe UI", 21, "bold")
        ).pack(anchor="w")
        tk.Label(
            brand, text="DESKTOP MANAGER", bg=self.PANEL, fg=self.MUTED,
            font=("Segoe UI", 8, "bold")
        ).pack(anchor="w", pady=(3, 0))

        nav_label = tk.Label(
            sidebar, text="WORKSPACE", bg=self.PANEL, fg="#667590",
            font=("Segoe UI", 8, "bold")
        )
        nav_label.pack(anchor="w", padx=20, pady=(0, 9))

        for page in ("Dashboard", "Modules", "Game Systems", "Assets", "Profiles", "Developer", "Settings", "Logs", "About"):
            btn = tk.Button(
                sidebar, text=f"  {page}", anchor="w", relief="flat",
                bd=0, padx=15, pady=11, cursor="hand2",
                bg=self.PANEL, fg=self.MUTED,
                activebackground=self.PANEL_2, activeforeground=self.TEXT,
                font=("Segoe UI", 10),
                command=lambda p=page: self.show_page(p)
            )
            btn.pack(fill="x", padx=10, pady=2)
            self.sidebar_buttons[page] = btn

        bottom = tk.Frame(sidebar, bg=self.PANEL)
        bottom.pack(side="bottom", fill="x", padx=18, pady=18)
        tk.Label(
            bottom, text="LOCAL BUILD  •  v1.1.0", bg=self.PANEL,
            fg="#667590", font=("Segoe UI", 8)
        ).pack(anchor="w")

        main = tk.Frame(shell, bg=self.BG)
        main.pack(side="left", fill="both", expand=True)

        topbar = tk.Frame(main, bg=self.BG, height=66)
        topbar.pack(fill="x", padx=28, pady=(18, 8))
        topbar.pack_propagate(False)

        self.page_title = tk.Label(
            topbar, text="Dashboard", bg=self.BG, fg=self.TEXT,
            font=("Segoe UI", 19, "bold")
        )
        self.page_title.pack(side="left", anchor="center")

        tk.Label(
            topbar, text="●  LOCAL MODE", bg=self.BG, fg=self.GREEN,
            font=("Segoe UI", 9, "bold")
        ).pack(side="right", anchor="center")

        self.content = tk.Frame(main, bg=self.BG)
        self.content.pack(fill="both", expand=True, padx=28, pady=(4, 12))

        status = tk.Frame(main, bg=self.PANEL, height=30)
        status.pack(fill="x", side="bottom")
        status.pack_propagate(False)
        tk.Label(
            status, textvariable=self.status_var, bg=self.PANEL,
            fg=self.MUTED, font=("Segoe UI", 8)
        ).pack(side="left", padx=14)

    def _clear_content(self):
        for child in self.content.winfo_children():
            child.destroy()

    def _heading(self, title, subtitle=None):
        tk.Label(
            self.content, text=title, bg=self.BG, fg=self.TEXT,
            font=("Segoe UI", 15, "bold")
        ).pack(anchor="w", pady=(4, 2))
        if subtitle:
            tk.Label(
                self.content, text=subtitle, bg=self.BG, fg=self.MUTED,
                font=("Segoe UI", 9)
            ).pack(anchor="w", pady=(0, 16))

    def _card(self, parent, title, value, note, accent=None):
        card = tk.Frame(parent, bg=self.PANEL, highlightthickness=1,
                        highlightbackground=self.BORDER)
        tk.Label(
            card, text=title.upper(), bg=self.PANEL, fg=self.MUTED,
            font=("Segoe UI", 8, "bold")
        ).pack(anchor="w", padx=16, pady=(14, 7))
        tk.Label(
            card, text=value, bg=self.PANEL, fg=accent or self.TEXT,
            font=("Segoe UI", 23, "bold")
        ).pack(anchor="w", padx=16)
        tk.Label(
            card, text=note, bg=self.PANEL, fg=self.MUTED,
            font=("Segoe UI", 8)
        ).pack(anchor="w", padx=16, pady=(4, 14))
        return card

    def show_page(self, page):
        self.active_page = page
        self.page_title.config(text=page)
        for name, button in self.sidebar_buttons.items():
            selected = name == page
            button.config(
                bg=self.PANEL_2 if selected else self.PANEL,
                fg=self.TEXT if selected else self.MUTED
            )
        self._clear_content()
        handler = {
            "Dashboard": self.page_dashboard,
            "Modules": self.page_modules,
            "Game Systems": self.page_game_systems,
            "Assets": self.page_assets,
            "Profiles": self.page_profiles,
            "Developer": self.page_developer,
            "Settings": self.page_settings,
            "Logs": self.page_logs,
            "About": self.page_about
        }.get(page, self.page_dashboard)
        handler()

    def page_dashboard(self):
        self._heading("Обзор системы", "Состояние локальной установки wealihub.")
        modules = self.module_manager.get_modules()
        enabled = sum(1 for m in modules if self.module_manager.is_enabled(m["id"]))

        stats = tk.Frame(self.content, bg=self.BG)
        stats.pack(fill="x", pady=(0, 18))
        cards = [
            ("Всего модулей", str(len(modules)), "Найдено в папке modules"),
            ("Активно", str(enabled), "Включено в настройках"),
            ("Состояние", "OK", "Локальное приложение"),
        ]
        for title, value, note in cards:
            card = self._card(stats, title, value, note, self.GREEN if title == "Состояние" else None)
            card.pack(side="left", fill="both", expand=True, padx=(0, 12))

        lower = tk.Frame(self.content, bg=self.BG)
        lower.pack(fill="both", expand=True)

        left = tk.Frame(lower, bg=self.PANEL, highlightthickness=1, highlightbackground=self.BORDER)
        left.pack(side="left", fill="both", expand=True, padx=(0, 12))
        tk.Label(left, text="БЫСТРЫЙ ДОСТУП", bg=self.PANEL, fg=self.MUTED,
                 font=("Segoe UI", 8, "bold")).pack(anchor="w", padx=16, pady=(15, 10))
        for label, target in (("Управление модулями", "Modules"), ("Каталог ресурсов", "Assets"),
                              ("Профили", "Profiles"), ("Журнал событий", "Logs")):
            tk.Button(
                left, text=f"  {label}  →", anchor="w", relief="flat", bd=0,
                bg=self.PANEL_2, fg=self.TEXT, activebackground="#263653",
                cursor="hand2", padx=12, pady=10,
                command=lambda p=target: self.show_page(p)
            ).pack(fill="x", padx=14, pady=4)

        right = tk.Frame(lower, bg=self.PANEL, highlightthickness=1, highlightbackground=self.BORDER)
        right.pack(side="left", fill="both", expand=True)
        tk.Label(right, text="ПОСЛЕДНИЕ СОБЫТИЯ", bg=self.PANEL, fg=self.MUTED,
                 font=("Segoe UI", 8, "bold")).pack(anchor="w", padx=16, pady=(15, 10))
        recent = self._read_recent_logs(6)
        for line in recent or ["Пока нет событий."]:
            tk.Label(right, text=line[-100:], bg=self.PANEL, fg=self.TEXT,
                     font=("Consolas", 8), anchor="w").pack(fill="x", padx=16, pady=5)

    def page_modules(self):
        self._heading("Модули", "Манифесты обнаруживаются автоматически из папки modules/.")
        modules = self.module_manager.get_modules()
        if not modules:
            tk.Label(self.content, text="Модули не найдены. Добавьте папку с module.json.",
                     bg=self.BG, fg=self.MUTED).pack(anchor="w", pady=12)
            return
        for module in modules:
            row = tk.Frame(self.content, bg=self.PANEL, highlightthickness=1,
                           highlightbackground=self.BORDER)
            row.pack(fill="x", pady=5)
            info = tk.Frame(row, bg=self.PANEL)
            info.pack(side="left", fill="both", expand=True, padx=16, pady=12)
            tk.Label(info, text=module["name"], bg=self.PANEL, fg=self.TEXT,
                     font=("Segoe UI", 11, "bold")).pack(anchor="w")
            tk.Label(
                info,
                text=f'{module.get("description", "Без описания")}  •  {module.get("category", "General")}  •  v{module.get("version", "1.0")}',
                bg=self.PANEL, fg=self.MUTED, font=("Segoe UI", 8)
            ).pack(anchor="w", pady=(4, 0))
            var = tk.BooleanVar(value=self.module_manager.is_enabled(module["id"]))
            switch = tk.Checkbutton(
                row, text="Включен", variable=var, command=lambda mid=module["id"], v=var: self.toggle_module(mid, v),
                bg=self.PANEL, fg=self.GREEN, selectcolor=self.PANEL_2,
                activebackground=self.PANEL, activeforeground=self.TEXT,
                font=("Segoe UI", 9), padx=16
            )
            switch.pack(side="right")

    def toggle_module(self, module_id, variable):
        self.module_manager.toggle(module_id, variable.get())
        self.log(f"Модуль {module_id}: {'включён' if variable.get() else 'выключен'}")
        self.status_var.set(f"Изменено состояние: {module_id}")


    def page_game_systems(self):
        self._heading("Игровые системы", "Профиль для собственной Roblox Studio-игры. Это локальная конфигурация, не управление сторонней игрой.")
        config = self.settings.setdefault("game_systems", {})
        panel = tk.Frame(self.content, bg=self.PANEL, highlightthickness=1,
                         highlightbackground=self.BORDER)
        panel.pack(fill="x", pady=5)
        tk.Label(panel, text="Модули игрового профиля", bg=self.PANEL, fg=self.TEXT,
                 font=("Segoe UI", 12, "bold")).pack(anchor="w", padx=16, pady=(14, 4))
        tk.Label(panel, text="Переключатели сохраняют параметры. Реальная логика должна работать на сервере вашей собственной игры Roblox Studio.",
                 bg=self.PANEL, fg=self.MUTED, font=("Segoe UI", 8),
                 wraplength=760, justify="left").pack(anchor="w", padx=16, pady=(0, 10))
        options = [
            ("auto_farm", "Auto Farm", "Сбор ресурсов и наград в собственной игре"),
            ("pvp_training", "PvP Training", "Тренировочная арена и тестовые NPC"),
            ("sbr_mode", "SBR Mode", "Очередь и запуск режима Steel Ball Run"),
            ("auto_sell", "Auto Sell", "Правила сортировки и продажи предметов"),
        ]
        variables = {}
        for key, title, description in options:
            row = tk.Frame(panel, bg=self.PANEL_2)
            row.pack(fill="x", padx=14, pady=4)
            var = tk.BooleanVar(value=bool(config.get(key, False)))
            variables[key] = var
            tk.Checkbutton(row, text=title, variable=var, bg=self.PANEL_2, fg=self.TEXT,
                           selectcolor=self.PANEL, activebackground=self.PANEL_2,
                           activeforeground=self.TEXT, font=("Segoe UI", 9, "bold"),
                           padx=10, pady=7).pack(anchor="w")
            tk.Label(row, text=description, bg=self.PANEL_2, fg=self.MUTED,
                     font=("Segoe UI", 8)).pack(anchor="w", padx=34, pady=(0, 7))
        controls = tk.Frame(panel, bg=self.PANEL)
        controls.pack(fill="x", padx=16, pady=12)
        tk.Label(controls, text="Цель Auto Farm:", bg=self.PANEL, fg=self.MUTED).pack(side="left")
        farm_target = tk.StringVar(value=str(config.get("farm_target", "Resources")))
        ttk.Combobox(controls, textvariable=farm_target,
                     values=["Resources", "Quest Rewards", "Training NPCs"],
                     state="readonly", width=20).pack(side="left", padx=8)
        tk.Label(controls, text="Лимит Auto Sell:", bg=self.PANEL, fg=self.MUTED).pack(side="left", padx=(18, 0))
        sell_limit = tk.StringVar(value=str(config.get("sell_limit", "Common")))
        ttk.Combobox(controls, textvariable=sell_limit,
                     values=["Common", "Uncommon", "Rare", "Epic"],
                     state="readonly", width=12).pack(side="left", padx=8)
        def save_game_systems():
            for key, var in variables.items():
                config[key] = bool(var.get())
            config["farm_target"] = farm_target.get()
            config["sell_limit"] = sell_limit.get()
            self.settings["game_systems"] = config
            write_json(self.settings_path, self.settings)
            self.log("Сохранена конфигурация игровых систем")
            self.status_var.set("Конфигурация игровых систем сохранена")
            messagebox.showinfo("wealihub", "Настройки игровых систем сохранены.")
        tk.Button(panel, text="Сохранить конфигурацию", command=save_game_systems,
                  bg=self.ACCENT, fg="white", activebackground="#7650d8",
                  relief="flat", padx=14, pady=8, cursor="hand2").pack(
                      anchor="w", padx=16, pady=(0, 16))

    def page_assets(self):
        self._heading("Каталог ресурсов", "Раздел подготовлен для подключения локального индекса ресурсов.")
        panel = tk.Frame(self.content, bg=self.PANEL, highlightthickness=1, highlightbackground=self.BORDER)
        panel.pack(fill="x", pady=6)
        tk.Label(panel, text="Asset Catalog", bg=self.PANEL, fg=self.TEXT,
                 font=("Segoe UI", 12, "bold")).pack(anchor="w", padx=16, pady=(16, 5))
        tk.Label(panel, text="Здесь будет поиск, фильтры, карточки ресурсов и просмотр метаданных.",
                 bg=self.PANEL, fg=self.MUTED, font=("Segoe UI", 9)).pack(anchor="w", padx=16, pady=(0, 16))

    def page_profiles(self):
        self._heading("Профили", "Настройки приложения, сгруппированные в отдельные профили.")
        panel = tk.Frame(self.content, bg=self.PANEL, highlightthickness=1, highlightbackground=self.BORDER)
        panel.pack(fill="x")
        tk.Label(panel, text="Default profile", bg=self.PANEL, fg=self.TEXT,
                 font=("Segoe UI", 11, "bold")).pack(anchor="w", padx=16, pady=(14, 4))
        tk.Label(panel, text="Базовый локальный профиль. Система импорта и переключения будет добавлена следующим этапом.",
                 bg=self.PANEL, fg=self.MUTED, font=("Segoe UI", 9)).pack(anchor="w", padx=16, pady=(0, 14))

    def page_settings(self):
        self._heading("Настройки", "Изменения сохраняются локально в data/settings.json.")
        panel = tk.Frame(self.content, bg=self.PANEL, highlightthickness=1, highlightbackground=self.BORDER)
        panel.pack(fill="x")
        tk.Label(panel, text="Внешний вид", bg=self.PANEL, fg=self.TEXT,
                 font=("Segoe UI", 11, "bold")).pack(anchor="w", padx=16, pady=(15, 8))
        theme_var = tk.StringVar(value=self.settings.get("theme", "dark"))
        theme_row = tk.Frame(panel, bg=self.PANEL)
        theme_row.pack(fill="x", padx=16, pady=(0, 12))
        tk.Label(theme_row, text="Тема:", bg=self.PANEL, fg=self.MUTED).pack(side="left")
        ttk.Combobox(theme_row, textvariable=theme_var, values=["dark"], state="readonly", width=14).pack(side="left", padx=10)

        def save():
            self.settings["theme"] = theme_var.get()
            write_json(self.settings_path, self.settings)
            self.log("Настройки сохранены")
            self.status_var.set("Настройки сохранены")
            messagebox.showinfo("wealihub", "Настройки сохранены.")

        tk.Button(panel, text="Сохранить настройки", command=save, bg=self.ACCENT,
                  fg="white", activebackground="#7650d8", relief="flat",
                  padx=14, pady=8, cursor="hand2").pack(anchor="w", padx=16, pady=(0, 16))

    def page_logs(self):
        self._heading("Журнал событий", "Локальная история действий приложения.")
        frame = tk.Frame(self.content, bg=self.PANEL)
        frame.pack(fill="both", expand=True)
        text = tk.Text(frame, bg="#0e1626", fg="#cbd5e1", insertbackground=self.TEXT,
                       relief="flat", font=("Consolas", 9), wrap="word")
        scroll = ttk.Scrollbar(frame, orient="vertical", command=text.yview)
        text.configure(yscrollcommand=scroll.set)
        text.pack(side="left", fill="both", expand=True, padx=(10, 0), pady=10)
        scroll.pack(side="right", fill="y", padx=8, pady=10)
        if self.log_path.exists():
            text.insert("1.0", self.log_path.read_text(encoding="utf-8", errors="replace"))
        else:
            text.insert("1.0", "Журнал пока пуст.")
        text.configure(state="disabled")


    def page_developer(self):
        self._heading("Developer Console", "Управление лицензиями и ключами wealihub.")
        panel = tk.Frame(self.content, bg=self.PANEL, highlightthickness=1,
                         highlightbackground=self.BORDER)
        panel.pack(fill="x", pady=6)
        tk.Label(panel, text="Панель разработчика", bg=self.PANEL, fg=self.TEXT,
                 font=("Segoe UI", 13, "bold")).pack(anchor="w", padx=18, pady=(16, 5))
        tk.Label(
            panel,
            text="Создавай ключи на 1, 7, 15, 30 дней или бессрочно, проверяй статусы и отзы́вай лицензии.",
            bg=self.PANEL, fg=self.MUTED, font=("Segoe UI", 9), wraplength=700, justify="left"
        ).pack(anchor="w", padx=18, pady=(0, 14))
        tk.Button(
            panel, text="Открыть управление ключами", command=self.open_developer_console,
            bg=self.ACCENT, fg="white", relief="flat", padx=16, pady=10,
            activebackground="#7650d8", cursor="hand2"
        ).pack(anchor="w", padx=18, pady=(0, 16))
        tk.Label(
            self.content,
            text="Для автоматического запуска локального API задай WEALIHUB_ADMIN_PASSWORD перед запуском приложения.",
            bg=self.BG, fg=self.MUTED, font=("Segoe UI", 8), wraplength=760, justify="left"
        ).pack(anchor="w", pady=10)

    def open_developer_console(self):
        window = tk.Toplevel(self.root)
        try:
            DeveloperConsole(window)
        except Exception as exc:
            window.destroy()
            messagebox.showerror("Developer Console", str(exc))

    def page_about(self):
        self._heading("О приложении", "wealihub — самостоятельный локальный Desktop Manager.")
        panel = tk.Frame(self.content, bg=self.PANEL, highlightthickness=1, highlightbackground=self.BORDER)
        panel.pack(fill="x")
        for line, color, size in [
            ("wealihub", self.TEXT, 18),
            ("Version 1.1.0", self.ACCENT, 10),
            ("Модульная оболочка, локальные настройки и журнал событий.", self.MUTED, 9),
            ("Интеграции с Roblox здесь не активированы.", self.MUTED, 9),
        ]:
            tk.Label(panel, text=line, bg=self.PANEL, fg=color,
                     font=("Segoe UI", size, "bold" if size > 10 else "normal")).pack(anchor="w", padx=18, pady=5)
        tk.Label(panel, text="© wealihub project", bg=self.PANEL, fg="#667590",
                 font=("Segoe UI", 8)).pack(anchor="w", padx=18, pady=(8, 16))

    def log(self, message):
        stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with self.log_path.open("a", encoding="utf-8") as file:
            file.write(f"[{stamp}] {message}\n")

    def _read_recent_logs(self, count):
        if not self.log_path.exists():
            return []
        return self.log_path.read_text(encoding="utf-8", errors="replace").splitlines()[-count:]


def main():
    try:
        start_background_server()
    except OSError as exc:
        print(f"wealihub key API could not start: {exc}")
    root = tk.Tk()
    WealiHubApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
