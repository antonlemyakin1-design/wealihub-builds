from __future__ import annotations

import json
import os
from datetime import datetime, timezone
import tkinter as tk
from tkinter import ttk, messagebox
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

API = os.environ.get("WEALIHUB_API_URL", "http://127.0.0.1:8765").rstrip("/")
DURATIONS = {"1 день": 1, "7 дней": 7, "15 дней": 15, "30 дней": 30, "Бессрочно": None}


class DeveloperConsole:
    BG = "#0b1020"
    PANEL = "#121a2b"
    TEXT = "#edf2ff"
    MUTED = "#91a0ba"
    ACCENT = "#8b5cf6"

    def __init__(self, root):
        self.root = root
        self.root.title("wealihub · Developer Console")
        self.root.geometry("940x640")
        self.root.configure(bg=self.BG)
        self.token = None
        self._login_view()

    def request(self, method, path, payload=None):
        data = json.dumps(payload or {}).encode("utf-8") if method == "POST" else None
        headers = {"Content-Type": "application/json"}
        if self.token:
            headers["Authorization"] = "Bearer " + self.token
        req = Request(API + path, data=data, headers=headers, method=method)
        try:
            with urlopen(req, timeout=8) as response:
                return json.loads(response.read().decode("utf-8"))
        except HTTPError as exc:
            try:
                detail = json.loads(exc.read().decode("utf-8")).get("error", str(exc))
            except Exception:
                detail = str(exc)
            raise RuntimeError(detail) from exc
        except (URLError, TimeoutError) as exc:
            raise RuntimeError(f"API недоступен: {exc}") from exc

    def clear(self):
        for child in self.root.winfo_children():
            child.destroy()

    def _login_view(self):
        self.clear()
        panel = tk.Frame(self.root, bg=self.PANEL, padx=34, pady=30)
        panel.place(relx=.5, rely=.5, anchor="center")
        tk.Label(panel, text="wealihub", bg=self.PANEL, fg=self.TEXT,
                 font=("Segoe UI", 25, "bold")).pack(anchor="w")
        tk.Label(panel, text="DEVELOPER ACCESS", bg=self.PANEL, fg=self.MUTED,
                 font=("Segoe UI", 9, "bold")).pack(anchor="w", pady=(2, 22))
        tk.Label(panel, text="Пароль разработчика", bg=self.PANEL, fg=self.TEXT).pack(anchor="w")
        self.password = tk.Entry(panel, show="•", width=38, bg="#0e1626", fg=self.TEXT,
                                 insertbackground=self.TEXT, relief="flat")
        self.password.pack(pady=(7, 16), ipady=9)
        self.password.bind("<Return>", lambda _event: self.login())
        tk.Button(panel, text="Войти", command=self.login, bg=self.ACCENT, fg="white",
                  relief="flat", padx=22, pady=9).pack(anchor="w")

    def login(self):
        try:
            result = self.request("POST", "/admin/login", {"password": self.password.get()})
            self.token = result["token"]
            self._main_view()
        except Exception as exc:
            messagebox.showerror("Ошибка входа", str(exc))

    def _main_view(self):
        self.clear()
        header = tk.Frame(self.root, bg=self.BG)
        header.pack(fill="x", padx=24, pady=20)
        tk.Label(header, text="Управление ключами", bg=self.BG, fg=self.TEXT,
                 font=("Segoe UI", 20, "bold")).pack(side="left")
        tk.Button(header, text="Обновить", command=self.refresh, bg=self.PANEL,
                  fg=self.TEXT, relief="flat", padx=14, pady=8).pack(side="right")

        create = tk.Frame(self.root, bg=self.PANEL, padx=16, pady=14)
        create.pack(fill="x", padx=24, pady=(0, 14))
        tk.Label(create, text="Метка", bg=self.PANEL, fg=self.MUTED).grid(row=0, column=0, sticky="w")
        self.label = tk.Entry(create, width=28, bg="#0e1626", fg=self.TEXT, insertbackground=self.TEXT, relief="flat")
        self.label.grid(row=1, column=0, padx=(0, 12), ipady=7)
        tk.Label(create, text="Срок действия", bg=self.PANEL, fg=self.MUTED).grid(row=0, column=1, sticky="w")
        self.duration = ttk.Combobox(create, width=18, state="readonly", values=list(DURATIONS))
        self.duration.set("7 дней")
        self.duration.grid(row=1, column=1, padx=(0, 12), ipady=5)
        tk.Button(create, text="Сгенерировать ключ", command=self.create_key, bg=self.ACCENT,
                  fg="white", relief="flat", padx=14, pady=7).grid(row=1, column=2)

        body = tk.Frame(self.root, bg=self.PANEL)
        body.pack(fill="both", expand=True, padx=24, pady=(0, 20))
        columns = ("label", "id", "duration", "status", "expires")
        self.table = ttk.Treeview(body, columns=columns, show="headings", height=13)
        for col, title, width in (
            ("label", "Метка", 190), ("id", "ID", 130),
            ("duration", "Срок", 100), ("status", "Статус", 120),
            ("expires", "Истекает", 190)
        ):
            self.table.heading(col, text=title)
            self.table.column(col, width=width, anchor="w")
        self.table.pack(fill="both", expand=True, padx=12, pady=12)
        footer = tk.Frame(self.root, bg=self.BG)
        footer.pack(fill="x", padx=24, pady=(0, 14))
        tk.Button(footer, text="Отозвать выбранный ключ", command=self.revoke_selected,
                  bg="#7b2639", fg="white", relief="flat", padx=14, pady=8).pack(side="left")
        self.refresh()

    def create_key(self):
        try:
            payload = {"label": self.label.get().strip() or "Unlabelled"}
            days = DURATIONS[self.duration.get()]
            if days is not None:
                payload["days"] = days
            result = self.request("POST", "/admin/keys", payload)
            messagebox.showinfo(
                "Ключ создан",
                "Скопируй ключ сейчас — повторно он не отображается:\n\n" + result["key"]
            )
            self.refresh()
        except Exception as exc:
            messagebox.showerror("Не удалось создать ключ", str(exc))

    def refresh(self):
        try:
            result = self.request("GET", "/admin/keys")
            for item in self.table.get_children():
                self.table.delete(item)
            for key in result["keys"]:
                days = key.get("duration_days")
                duration = "Бессрочно" if key.get("perpetual") else f"{days} дн."
                if key["status"] == "not_activated":
                    expires = "После активации"
                elif key.get("perpetual"):
                    expires = "Нет срока"
                elif key.get("expires_at"):
                    expires = datetime.fromtimestamp(
                        key["expires_at"], tz=timezone.utc
                    ).strftime("%Y-%m-%d %H:%M UTC")
                else:
                    expires = "—"
                self.table.insert(
                    "", "end", iid=key["id"],
                    values=(key["label"], key["id"], duration, key["status"], expires)
                )
        except Exception as exc:
            messagebox.showerror("Ошибка API", str(exc))

    def revoke_selected(self):
        selected = self.table.selection()
        if not selected:
            return messagebox.showinfo("Ключи", "Сначала выбери ключ.")
        key_id = selected[0]
        if not messagebox.askyesno("Отзыв ключа", "Отозвать выбранный ключ?"):
            return
        try:
            result = self.request("POST", f"/admin/keys/{key_id}/revoke")
            messagebox.showinfo("Результат", "Ключ отозван." if result.get("revoked") else "Ключ уже отозван или не найден.")
            self.refresh()
        except Exception as exc:
            messagebox.showerror("Ошибка", str(exc))


def main():
    root = tk.Tk()
    DeveloperConsole(root)
    root.mainloop()


if __name__ == "__main__":
    main()
