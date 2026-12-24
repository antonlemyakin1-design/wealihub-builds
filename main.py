from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog
from pathlib import Path
from datetime import datetime, timezone

from control_center.paths import data_dir, resource_dir

RESOURCE_DIR = resource_dir()
DATA_DIR = data_dir()

from core.module_manager import ModuleManager
from developer_console import DeveloperConsole
from control_center.config_store import ConfigStore, DEFAULT_CONFIG

class WealiHubApp:
    BG = "#0b1020"
    PANEL = "#121a2b"
    PANEL2 = "#182338"
    TEXT = "#edf2ff"
    MUTED = "#91a0ba"
    ACCENT = "#8b5cf6"
    GREEN = "#35c98a"
    BORDER = "#26344d"

    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("wealihub 2.0.0")
        self.root.geometry("1240x820")
        self.root.minsize(1000, 680)
        self.root.configure(bg=self.BG)
        self.store = ConfigStore(DATA_DIR)
        self.config = self.store.load()
        self.modules = ModuleManager(RESOURCE_DIR / "modules", DATA_DIR / "module_state.json")
        self.modules.discover()
        self.vars: dict[str, tk.Variable] = {}
        self.runtime_admin_token: str | None = None
        self.runtime_tree: ttk.Treeview | None = None
        self.active_page = "Dashboard"
        self.log_path = DATA_DIR / "activity.log"
        self.status = tk.StringVar(value="Локальная конфигурация готова")
        self._style()
        self._shell()
        snapshot = self.store.restore_session()
        if snapshot:
            if messagebox.askyesno("Восстановление", "Найден временный снимок настроек. Восстановить состояние до предыдущего закрытия?"):
                self.config = snapshot
                self.store.save(self.config)
                self.log("Восстановлен временный снимок конфигурации")
            self.store.clear_session()
        self.show_page("Dashboard")
        self.log("wealihub 2.0.0 запущен")

    def _style(self):
        style = ttk.Style()
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure("Treeview", background=self.PANEL2, foreground=self.TEXT,
                        fieldbackground=self.PANEL2, rowheight=29, borderwidth=0)
        style.configure("Treeview.Heading", background=self.PANEL, foreground=self.MUTED,
                        relief="flat", font=("Segoe UI", 9, "bold"))
        style.map("Treeview", background=[("selected", "#33436a")])
        style.configure("TCombobox", fieldbackground=self.PANEL2, background=self.PANEL2,
                        foreground=self.TEXT, arrowcolor=self.TEXT)
        style.configure("TScale", background=self.PANEL)

    def _shell(self):
        outer = tk.Frame(self.root, bg=self.BG)
        outer.pack(fill="both", expand=True)
        side = tk.Frame(outer, bg=self.PANEL, width=225)
        side.pack(side="left", fill="y")
        side.pack_propagate(False)
        tk.Label(side, text="wealihub", bg=self.PANEL, fg=self.TEXT,
                 font=("Segoe UI", 23, "bold")).pack(anchor="w", padx=22, pady=(24, 0))
        tk.Label(side, text="CONTROL CENTER  •  2.0.0", bg=self.PANEL, fg=self.MUTED,
                 font=("Segoe UI", 8, "bold")).pack(anchor="w", padx=23, pady=(2, 24))
        tk.Label(side, text="WORKSPACE", bg=self.PANEL, fg="#667590",
                 font=("Segoe UI", 8, "bold")).pack(anchor="w", padx=20, pady=(0, 8))
        self.nav = {}
        for page in ("Dashboard", "Farming", "Stands", "Player", "Assets", "Profiles", "Modules", "Runtime", "Developer", "Settings", "Logs", "About"):
            b = tk.Button(side, text="  " + page, anchor="w", relief="flat", bd=0,
                          padx=16, pady=10, cursor="hand2", bg=self.PANEL, fg=self.MUTED,
                          activebackground=self.PANEL2, activeforeground=self.TEXT,
                          font=("Segoe UI", 10), command=lambda p=page: self.show_page(p))
            b.pack(fill="x", padx=9, pady=2)
            self.nav[page] = b
        tk.Label(side, text="LOCAL DESKTOP BUILD", bg=self.PANEL, fg="#667590",
                 font=("Segoe UI", 8)).pack(side="bottom", anchor="w", padx=20, pady=18)

        main = tk.Frame(outer, bg=self.BG)
        main.pack(side="left", fill="both", expand=True)
        top = tk.Frame(main, bg=self.BG, height=72)
        top.pack(fill="x", padx=28, pady=(14, 4))
        top.pack_propagate(False)
        self.title = tk.Label(top, text="Dashboard", bg=self.BG, fg=self.TEXT,
                              font=("Segoe UI", 20, "bold"))
        self.title.pack(side="left", anchor="center")
        tk.Label(top, text="●  CONFIGURATION MODE", bg=self.BG, fg=self.GREEN,
                 font=("Segoe UI", 9, "bold")).pack(side="right", anchor="center")
        self.body = tk.Frame(main, bg=self.BG)
        self.body.pack(fill="both", expand=True, padx=28, pady=8)
        footer = tk.Frame(main, bg=self.PANEL, height=30)
        footer.pack(fill="x", side="bottom")
        footer.pack_propagate(False)
        tk.Label(footer, textvariable=self.status, bg=self.PANEL, fg=self.MUTED,
                 font=("Segoe UI", 8)).pack(side="left", padx=14)

    def _clear(self):
        for child in self.body.winfo_children():
            child.destroy()
        self.vars = {}

    def _collect_vars(self):
        for path, variable in self.vars.items():
            section, key = path.split(".", 1)
            value = variable.get()
            if isinstance(variable, tk.DoubleVar):
                value = int(value) if float(value).is_integer() else float(value)
            self.config.setdefault(section, {})[key] = value

    def show_page(self, page: str):
        if self.vars:
            self._collect_vars()
            self.store.save(self.config)
            self.store.save_session(self.config)
        self.active_page = page
        self.title.config(text=page)
        for name, button in self.nav.items():
            button.config(bg=self.PANEL2 if name == page else self.PANEL,
                          fg=self.TEXT if name == page else self.MUTED)
        self._clear()
        handler = {
            "Dashboard": self.page_dashboard, "Farming": self.page_farming,
            "Stands": self.page_stands, "Player": self.page_player,
            "Assets": self.page_assets, "Profiles": self.page_profiles, "Modules": self.page_modules,
            "Runtime": self.page_runtime, "Developer": self.page_developer, "Settings": self.page_settings,
            "Logs": self.page_logs, "About": self.page_about,
        }[page]
        handler()

    def heading(self, title: str, subtitle: str):
        tk.Label(self.body, text=title, bg=self.BG, fg=self.TEXT,
                 font=("Segoe UI", 15, "bold")).pack(anchor="w", pady=(2, 3))
        tk.Label(self.body, text=subtitle, bg=self.BG, fg=self.MUTED,
                 font=("Segoe UI", 9), wraplength=900, justify="left").pack(anchor="w", pady=(0, 14))

    def panel(self, parent=None, title=None):
        host = parent or self.body
        frame = tk.Frame(host, bg=self.PANEL, highlightthickness=1, highlightbackground=self.BORDER)
        frame.pack(fill="x", pady=6)
        if title:
            tk.Label(frame, text=title.upper(), bg=self.PANEL, fg=self.MUTED,
                     font=("Segoe UI", 8, "bold")).pack(anchor="w", padx=16, pady=(13, 7))
        return frame

    def check(self, parent, section, key, label):
        var = tk.BooleanVar(value=bool(self.config[section].get(key, False)))
        self.vars[f"{section}.{key}"] = var
        tk.Checkbutton(parent, text=label, variable=var, bg=self.PANEL2, fg=self.TEXT,
                       selectcolor=self.PANEL, activebackground=self.PANEL2,
                       activeforeground=self.TEXT, font=("Segoe UI", 9),
                       padx=10, pady=7).pack(fill="x", padx=14, pady=3)
        return var

    def choice(self, parent, section, key, label, values, width=22):
        row = tk.Frame(parent, bg=self.PANEL)
        row.pack(fill="x", padx=16, pady=6)
        tk.Label(row, text=label, bg=self.PANEL, fg=self.TEXT,
                 font=("Segoe UI", 9)).pack(side="left")
        var = tk.StringVar(value=str(self.config[section].get(key, values[0])))
        self.vars[f"{section}.{key}"] = var
        ttk.Combobox(row, textvariable=var, values=values, state="readonly",
                     width=width).pack(side="right")
        return var

    def slider(self, parent, section, key, label, low, high, resolution=1):
        row = tk.Frame(parent, bg=self.PANEL)
        row.pack(fill="x", padx=16, pady=7)
        current = self.config[section].get(key, low)
        var = tk.DoubleVar(value=float(current))
        self.vars[f"{section}.{key}"] = var
        top = tk.Frame(row, bg=self.PANEL)
        top.pack(fill="x")
        tk.Label(top, text=label, bg=self.PANEL, fg=self.TEXT,
                 font=("Segoe UI", 9)).pack(side="left")
        value_label = tk.Label(top, text=str(current), bg=self.PANEL, fg=self.ACCENT,
                               font=("Segoe UI", 9, "bold"))
        value_label.pack(side="right")
        def changed(value):
            number = float(value)
            shown = int(number) if resolution >= 1 else round(number, 1)
            value_label.config(text=str(shown))
        scale = tk.Scale(row, from_=low, to=high, orient="horizontal", resolution=resolution,
                         variable=var, showvalue=False, bg=self.PANEL, fg=self.TEXT,
                         troughcolor=self.PANEL2, highlightthickness=0, activebackground=self.ACCENT,
                         command=changed)
        scale.pack(fill="x")
        return var

    def save_config(self, quiet=False):
        self._collect_vars()
        self.store.save(self.config)
        self.store.save_session(self.config)
        self.status.set("Настройки сохранены")
        self.log(f"Сохранены настройки раздела {self.active_page}")
        if not quiet:
            messagebox.showinfo("wealihub", "Настройки сохранены.")

    def save_button(self):
        tk.Button(self.body, text="Сохранить настройки", command=self.save_config,
                  bg=self.ACCENT, fg="white", activebackground="#7650d8",
                  relief="flat", padx=18, pady=10, cursor="hand2",
                  font=("Segoe UI", 9, "bold")).pack(anchor="w", pady=12)

    def page_dashboard(self):
        self.heading("Обзор системы", "Настольный центр управления конфигурациями wealihub 2.0.0.")
        cards = tk.Frame(self.body, bg=self.BG)
        cards.pack(fill="x", pady=(0, 14))
        for title, value, note in [
            ("Версия", "2.0.0", "Целевая версия проекта"),
            ("Профили", str(len(self.store.list_profiles())), "Сохранённые конфигурации"),
            ("Модули", str(len(self.modules.get_modules())), "Найдено манифестов"),
        ]:
            c = tk.Frame(cards, bg=self.PANEL, highlightthickness=1, highlightbackground=self.BORDER)
            c.pack(side="left", fill="both", expand=True, padx=(0, 10))
            tk.Label(c, text=title.upper(), bg=self.PANEL, fg=self.MUTED,
                     font=("Segoe UI", 8, "bold")).pack(anchor="w", padx=15, pady=(13, 5))
            tk.Label(c, text=value, bg=self.PANEL, fg=self.TEXT,
                     font=("Segoe UI", 22, "bold")).pack(anchor="w", padx=15)
            tk.Label(c, text=note, bg=self.PANEL, fg=self.MUTED,
                     font=("Segoe UI", 8)).pack(anchor="w", padx=15, pady=(3, 13))
        p = self.panel(title="Быстрый доступ")
        for label, target in [("Открыть Farming", "Farming"), ("Открыть Stands", "Stands"),
                              ("Открыть Player", "Player"), ("Управление профилями", "Profiles")]:
            tk.Button(p, text=label + "  →", command=lambda x=target: self.show_page(x),
                      bg=self.PANEL2, fg=self.TEXT, relief="flat", anchor="w",
                      padx=12, pady=9, cursor="hand2").pack(fill="x", padx=14, pady=3)
        note = self.panel(title="Режим работы")
        tk.Label(note, text="Сейчас приложение управляет и сохраняет настройки. Подключение игровой логики предназначено для собственной игры через Roblox Studio и официальные API.",
                 bg=self.PANEL, fg=self.MUTED, wraplength=850, justify="left",
                 font=("Segoe UI", 9)).pack(anchor="w", padx=16, pady=(0, 14))

    def page_farming(self):
        self.heading("Farming", "Параметры фарма и продажи. Изменения сохраняются в локальную конфигурацию.")
        p = self.panel(title="Сбор предметов")
        self.check(p, "farming", "enabled", "Включить профиль Farming")
        self.choice(p, "farming", "travel_method", "Travel Method", ["Teleport", "Mixed", "Tween"])
        self.slider(p, "farming", "mixed_threshold", "Mixed: порог количества предметов", 1, 20)
        self.check(p, "farming", "item_esp", "Item ESP")
        self.slider(p, "farming", "item_esp_size", "Item ESP Size", 1, 40)
        p = self.panel(title="Продажа и ресурсы")
        self.check(p, "farming", "auto_sell", "Auto Sell")
        self.choice(p, "farming", "sell_mode", "Auto Sell Mode", ["Stack Limit", "After Pickup"])
        self.choice(p, "farming", "stack_limit_mode", "Stack Limit", ["Automatic", "Configured"])
        self.slider(p, "farming", "stack_limit", "Значение лимита (для Configured)", 1, 100)
        self.check(p, "farming", "auto_buy_lucky", "Auto Buy Lucky Arrow")
        self.slider(p, "farming", "lucky_target", "Целевое количество Lucky Arrow", 1, 9)
        self.check(p, "farming", "server_hop", "Server Hop после окончания предметов")
        p = self.panel(title="Задания и прогресс")
        self.check(p, "farming", "quest_farm", "Quest Farm")
        self.choice(p, "farming", "quest", "Задание", ["", "Story Quest", "Daily Quest", "Other"])
        self.check(p, "farming", "npc_farm", "Direct NPC Farm")
        self.choice(p, "farming", "npc", "NPC", ["", "NPC 1", "NPC 2", "NPC 3"])
        self.check(p, "farming", "auto_prestige", "Auto Prestige")
        self.check(p, "farming", "auto_leave_p3_l50", "Auto Leave on Max P3 L50")
        self.save_button()

    def page_stands(self):
        self.heading("Stands", "Настройки выбора стендов, сохранения скинов и развития.")
        p = self.panel(title="Stand Farm")
        self.check(p, "stands", "enabled", "Включить Stand Farm")
        self.choice(p, "stands", "target_stand", "Target Stand", ["", "Stand A", "Stand B", "Stand C", "Random"])
        self.check(p, "stands", "keep_shinies", "Keep Shinies")
        self.check(p, "stands", "keep_any_shiny", "Keep Any Shiny")
        self.check(p, "stands", "skip_current_shiny", "Skip Current Shiny (ручной флаг)")
        self.choice(p, "stands", "resource_method", "Получение ресурсов", ["Shop", "Farm and use"])
        self.check(p, "stands", "server_hop_if_empty", "Server Hop If No Items")
        p = self.panel(title="Evolution")
        self.check(p, "stands", "auto_requiem", "Auto Requiem")
        self.check(p, "stands", "stand_evolution", "Stand Evolution")
        self.choice(p, "stands", "evolution_target", "Evolution Target", ["", "Requiem", "Other"])
        self.save_button()

    def page_player(self):
        self.heading("Player", "Числовые параметры персонажа. Здесь настраивается профиль, не выполняется управление сторонней игрой.")
        p = self.panel(title="Movement")
        self.slider(p, "player", "walk_speed", "Walk Speed", 1, 100)
        self.check(p, "player", "fly_enabled", "Fly")
        self.slider(p, "player", "fly_speed", "Fly Speed", 1, 200)
        self.slider(p, "player", "jump_height", "Jump Height", 1, 50, 0.1)
        p = self.panel(title="Pickup")
        self.check(p, "player", "money_pickup", "Money Pickup")
        self.save_button()

    def page_assets(self):
        self.heading("Assets", "Каталог ресурсов и метаданных. Подключение индекса ресурсов будет отдельным этапом.")
        p = self.panel(title="Asset Catalog")
        tk.Label(p, text="Раздел сохранён в навигации. Поиск и индекс ресурсов пока не подключены.",
                 bg=self.PANEL, fg=self.MUTED, font=("Segoe UI", 9)).pack(anchor="w", padx=16, pady=(0, 14))

    def page_profiles(self):
        self.heading("Профили аккаунтов", "Сохраняй конфигурации отдельно и применяй их к нужному аккаунту.")
        p = self.panel(title="Сохранить текущую конфигурацию")
        name = tk.StringVar()
        row = tk.Frame(p, bg=self.PANEL)
        row.pack(fill="x", padx=16, pady=(0, 12))
        tk.Entry(row, textvariable=name, bg=self.PANEL2, fg=self.TEXT, insertbackground=self.TEXT,
                 relief="flat", font=("Segoe UI", 10)).pack(side="left", fill="x", expand=True, ipady=8)
        def save_profile():
            self.save_config(quiet=True)
            try:
                path = self.store.save_profile(name.get(), self.config)
            except ValueError as exc:
                messagebox.showerror("Профили", str(exc)); return
            self.log(f"Создан профиль {path.stem}")
            self.status.set(f"Профиль {path.stem} сохранён")
            self.show_page("Profiles")
        tk.Button(row, text="Сохранить", command=save_profile, bg=self.ACCENT, fg="white",
                  relief="flat", padx=15, pady=8).pack(side="left", padx=(8, 0))
        p = self.panel(title="Сохранённые профили")
        names = self.store.list_profiles()
        if not names:
            tk.Label(p, text="Пока нет сохранённых профилей.", bg=self.PANEL, fg=self.MUTED).pack(anchor="w", padx=16, pady=12)
        for profile in names:
            line = tk.Frame(p, bg=self.PANEL2)
            line.pack(fill="x", padx=14, pady=4)
            tk.Label(line, text=profile, bg=self.PANEL2, fg=self.TEXT,
                     font=("Segoe UI", 9, "bold")).pack(side="left", padx=12, pady=10)
            def apply(n=profile):
                try:
                    self.config = self.store.load_profile(n)
                    self.store.save(self.config)
                    self.store.save_session(self.config)
                    self.log(f"Применён профиль {n}")
                    self.status.set(f"Применён профиль {n}")
                    messagebox.showinfo("Профили", f"Профиль «{n}» применён.")
                except (OSError, ValueError, json.JSONDecodeError) as exc:
                    messagebox.showerror("Профили", str(exc))
            tk.Button(line, text="Применить", command=apply, bg=self.PANEL, fg=self.TEXT,
                      relief="flat", padx=10).pack(side="right", padx=5, pady=5)
            tk.Button(line, text="Удалить", command=lambda n=profile: self.delete_profile(n),
                      bg=self.PANEL, fg="#ef6474", relief="flat", padx=10).pack(side="right", padx=5, pady=5)

    def delete_profile(self, name):
        if messagebox.askyesno("Удалить профиль", f"Удалить «{name}»?"):
            self.store.delete_profile(name)
            self.log(f"Удалён профиль {name}")
            self.show_page("Profiles")

    def page_modules(self):
        self.heading("Модули", "Обнаружение манифестов и сохранение состояния переключателей.")
        for item in self.modules.get_modules():
            p = self.panel()
            tk.Label(p, text=item.get("name", item["id"]), bg=self.PANEL, fg=self.TEXT,
                     font=("Segoe UI", 10, "bold")).pack(anchor="w", padx=15, pady=(10, 2))
            tk.Label(p, text=item.get("description", "Без описания"), bg=self.PANEL,
                     fg=self.MUTED).pack(anchor="w", padx=15, pady=(0, 8))
            var = tk.BooleanVar(value=self.modules.is_enabled(item["id"]))
            tk.Checkbutton(p, text="Включён в конфигурации", variable=var,
                           command=lambda mid=item["id"], v=var: self.toggle_module(mid, v),
                           bg=self.PANEL, fg=self.GREEN, selectcolor=self.PANEL2,
                           activebackground=self.PANEL).pack(anchor="w", padx=12, pady=(0, 8))

    def toggle_module(self, module_id, variable):
        self.modules.toggle(module_id, variable.get())
        self.log(f"Состояние манифеста {module_id}: {variable.get()}")
        self.status.set("Состояние модуля сохранено")

    def page_settings(self):
        self.heading("Settings", "Общие параметры приложения и сохранения состояния.")
        p = self.panel(title="Recovery")
        self.check(p, "settings", "anti_afk", "Anti AFK (параметр профиля)")
        self.check(p, "settings", "auto_rejoin", "Auto Rejoin (параметр профиля)")
        self.check(p, "settings", "auto_execute", "Auto Execute (параметр профиля)")
        p = self.panel(title="Rendering profile")
        self.check(p, "settings", "remove_map", "Remove Map")
        self.check(p, "settings", "disable_3d", "Disable 3D Rendering")
        self.check(p, "settings", "fps_limit", "Limit FPS")
        self.slider(p, "settings", "fps", "FPS Limit", 10, 240)
        self.check(p, "settings", "fps_booster", "FPS Booster")
        self.save_button()

    def _runtime_api_request(self, path: str, method: str = "GET", payload: dict | None = None):
        host = os.environ.get("WEALIHUB_API_HOST", "127.0.0.1")
        if host in {"0.0.0.0", "::"}:
            host = "127.0.0.1"
        port = os.environ.get("WEALIHUB_API_PORT", "8765")
        base = f"http://{host}:{port}"
        if not self.runtime_admin_token:
            password = os.environ.get("WEALIHUB_ADMIN_PASSWORD", "")
            if not password:
                raise RuntimeError("Пароль разработчика не задан. Перезапустите приложение и задайте пароль.")
            login_data = json.dumps({"password": password}).encode("utf-8")
            login_req = urllib.request.Request(
                base + "/admin/login", data=login_data,
                headers={"Content-Type": "application/json"}, method="POST"
            )
            try:
                with urllib.request.urlopen(login_req, timeout=4) as response:
                    self.runtime_admin_token = json.loads(response.read().decode("utf-8"))["token"]
            except (urllib.error.URLError, urllib.error.HTTPError, KeyError, json.JSONDecodeError) as exc:
                raise RuntimeError(f"Не удалось войти в Runtime API: {exc}") from exc

        body = None if payload is None else json.dumps(payload, ensure_ascii=False).encode("utf-8")
        request = urllib.request.Request(
            base + path, data=body, method=method,
            headers={
                "Content-Type": "application/json",
                "Authorization": "Bearer " + self.runtime_admin_token,
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=4) as response:
                raw = response.read().decode("utf-8")
                return json.loads(raw) if raw else {}
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            if exc.code == 401:
                self.runtime_admin_token = None
            raise RuntimeError(f"Runtime API ({exc.code}): {detail}") from exc
        except urllib.error.URLError as exc:
            raise RuntimeError(f"Runtime API недоступен: {exc}") from exc

    def page_runtime(self):
        self.heading(
            "Runtime Instances",
            "Управление экземплярами Runtime, heartbeat и синхронизацией конфигураций. "
            "Секрет Runtime показывается только один раз при создании."
        )
        controls = self.panel(title="Управление")
        row = tk.Frame(controls, bg=self.PANEL)
        row.pack(fill="x", padx=14, pady=(0, 12))
        tk.Button(row, text="Обновить", command=self.refresh_runtimes,
                  bg=self.PANEL2, fg=self.TEXT, relief="flat", padx=12, pady=8).pack(side="left", padx=3)
        tk.Button(row, text="Создать Runtime", command=self.create_runtime,
                  bg=self.ACCENT, fg="white", relief="flat", padx=12, pady=8).pack(side="left", padx=3)
        tk.Button(row, text="Опубликовать конфигурацию", command=self.publish_runtime_config,
                  bg=self.PANEL2, fg=self.TEXT, relief="flat", padx=12, pady=8).pack(side="left", padx=3)
        tk.Button(row, text="Отключить выбранный", command=self.disable_runtime,
                  bg=self.PANEL2, fg=self.TEXT, relief="flat", padx=12, pady=8).pack(side="left", padx=3)

        table_panel = self.panel(title="Зарегистрированные экземпляры")
        self.runtime_tree = ttk.Treeview(
            table_panel, columns=("label", "status", "last_seen", "version"),
            show="headings", height=12
        )
        for column, heading, width in (
            ("label", "Runtime", 240), ("status", "Статус", 150),
            ("last_seen", "Последний heartbeat (UTC)", 220), ("version", "Версия конфига", 130)
        ):
            self.runtime_tree.heading(column, text=heading)
            self.runtime_tree.column(column, width=width, anchor="w")
        self.runtime_tree.pack(fill="both", expand=True, padx=12, pady=(0, 12))
        self.refresh_runtimes()

    def refresh_runtimes(self):
        if self.runtime_tree is None:
            return
        try:
            result = self._runtime_api_request("/admin/runtimes")
            for item in self.runtime_tree.get_children():
                self.runtime_tree.delete(item)
            for runtime in result.get("runtimes", []):
                last_seen = runtime.get("last_seen_at")
                stamp = datetime.fromtimestamp(last_seen, tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC") if last_seen else "—"
                self.runtime_tree.insert(
                    "", "end", iid=runtime["runtime_id"],
                    values=(runtime["label"], runtime["status"], stamp, runtime["config_version"])
                )
            self.status.set(f"Runtime: {len(result.get('runtimes', []))} зарегистрировано")
        except Exception as exc:
            self.status.set("Runtime API недоступен")
            messagebox.showerror("Runtime API", str(exc))

    def create_runtime(self):
        label = simpledialog.askstring("Новый Runtime", "Название экземпляра:", parent=self.root)
        if not label:
            return
        try:
            result = self._runtime_api_request("/admin/runtimes", "POST", {"label": label})
            messagebox.showinfo(
                "Секрет Runtime — сохраните его",
                f"Runtime ID:\n{result['runtime_id']}\n\nТокен (показывается только один раз):\n{result['token']}"
            )
            self.log(f"Создан Runtime {label}")
            self.refresh_runtimes()
        except Exception as exc:
            messagebox.showerror("Runtime API", str(exc))

    def publish_runtime_config(self):
        if self.runtime_tree is None:
            return
        selected = self.runtime_tree.selection()
        if not selected:
            messagebox.showinfo("Runtime", "Сначала выберите экземпляр Runtime.")
            return
        self._collect_vars()
        self.store.save(self.config)
        try:
            result = self._runtime_api_request(
                f"/admin/runtimes/{selected[0]}/config", "POST", {"config": self.config}
            )
            self.log(f"Опубликована конфигурация Runtime {selected[0]} v{result['version']}")
            messagebox.showinfo("Runtime", f"Конфигурация опубликована. Версия: {result['version']}")
            self.refresh_runtimes()
        except Exception as exc:
            messagebox.showerror("Runtime API", str(exc))

    def disable_runtime(self):
        if self.runtime_tree is None:
            return
        selected = self.runtime_tree.selection()
        if not selected:
            messagebox.showinfo("Runtime", "Сначала выберите экземпляр Runtime.")
            return
        if not messagebox.askyesno("Отключить Runtime", "Отключить выбранный Runtime? Его токен перестанет работать."):
            return
        try:
            self._runtime_api_request(f"/admin/runtimes/{selected[0]}/disable", "POST", {})
            self.log(f"Отключён Runtime {selected[0]}")
            self.refresh_runtimes()
        except Exception as exc:
            messagebox.showerror("Runtime API", str(exc))

    def page_developer(self):
        self.heading("Developer", "Управление лицензиями и ключами.")
        p = self.panel(title="Developer Console")
        tk.Label(p, text="Генерация ключей на 1, 7, 15, 30 дней или бессрочно; просмотр и отзыв.",
                 bg=self.PANEL, fg=self.MUTED).pack(anchor="w", padx=16, pady=(0, 12))
        tk.Button(p, text="Открыть Developer Console", command=self.open_developer,
                  bg=self.ACCENT, fg="white", relief="flat", padx=14, pady=9).pack(anchor="w", padx=16, pady=(0, 15))

    def open_developer(self):
        window = tk.Toplevel(self.root)
        try:
            DeveloperConsole(window)
        except Exception as exc:
            window.destroy()
            messagebox.showerror("Developer Console", str(exc))

    def page_logs(self):
        self.heading("Logs", "Локальная история действий приложения.")
        p = self.panel(title="Последние события")
        try:
            lines = self.log_path.read_text(encoding="utf-8").splitlines()[-100:]
        except OSError:
            lines = []
        text = tk.Text(p, bg=self.PANEL2, fg=self.TEXT, insertbackground=self.TEXT,
                       relief="flat", height=22, wrap="word")
        text.pack(fill="both", expand=True, padx=12, pady=(0, 12))
        text.insert("1.0", "\n".join(lines) if lines else "Пока нет событий.")
        text.configure(state="disabled")

    def page_about(self):
        self.heading("О приложении", "wealihub 2.0.0 — Desktop Control Center.")
        p = self.panel()
        tk.Label(p, text="wealihub 2.0.0", bg=self.PANEL, fg=self.TEXT,
                 font=("Segoe UI", 20, "bold")).pack(anchor="w", padx=18, pady=(16, 5))
        tk.Label(p, text="Настройки и профили работают локально. Игровая интеграция не активируется из этого приложения.",
                 bg=self.PANEL, fg=self.MUTED, wraplength=850, justify="left").pack(anchor="w", padx=18, pady=(0, 16))

    def log(self, message):
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with self.log_path.open("a", encoding="utf-8") as stream:
            stream.write(f"[{stamp}] {message}\n")

    def close(self):
        try:
            self._collect_vars()
            self.store.save(self.config)
            self.store.save_session(self.config)
            try:
                from control_center.key_service import stop_background_server
                stop_background_server()
            except Exception as exc:
                self.log(f"Не удалось корректно остановить локальный API: {exc}")
        finally:
            self.root.destroy()


def main():
    root = tk.Tk()
    admin_password = os.environ.get("WEALIHUB_ADMIN_PASSWORD", "")
    if not admin_password:
        admin_password = simpledialog.askstring(
            "wealihub · Developer setup",
            "Задайте пароль разработчика для управления лицензиями.\n"
            "Пароль действует только до закрытия приложения.",
            parent=root,
            show="*",
        ) or ""
        if admin_password:
            os.environ["WEALIHUB_ADMIN_PASSWORD"] = admin_password

    if admin_password:
        try:
            from control_center import key_service
            key_service.ADMIN_PASSWORD = admin_password
            key_service.start_background_server()
        except OSError as exc:
            messagebox.showerror("License API", f"Не удалось запустить локальный API: {exc}", parent=root)
    else:
        messagebox.showwarning(
            "Developer Console",
            "Пароль не задан. Основные настройки доступны, но управление лицензиями отключено до следующего запуска.",
            parent=root,
        )

    app = WealiHubApp(root)
    root.protocol("WM_DELETE_WINDOW", app.close)
    root.mainloop()


if __name__ == "__main__":
    main()
