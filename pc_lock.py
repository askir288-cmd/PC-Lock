import ctypes
import os
import shutil
import subprocess
import sys
import tkinter as tk

SECRET_CODE = "7391"                  # Основной цифровой код
EMERGENCY_CODE = "0000"               # Аварийный цифровой код

# "LOCKDOWN"  - полный замок до ввода кода
# "WORK_SAFE" - разрешены только браузер и Word / текстовые редакторы + ввод кода
MODE = "WORK_SAFE"

# Имена процессов (в нижнем регистре, без .exe), которые разрешено запускать и держать открытыми
ALLOWED_PROCESSES = {
    "chrome",
    "msedge",
    "firefox",
    "opera",
    "brave",
    "winword",
    "soffice.bin",
    "swriter",
    "notepad",
}


def find_browser():
    candidates = [
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Mozilla Firefox\firefox.exe",
    ]
    for path in candidates:
        if os.path.exists(path):
            return path
    return shutil.which("chrome") or shutil.which("msedge") or shutil.which("firefox")


def find_word():
    candidates = [
        r"C:\Program Files\Microsoft Office\root\Office16\WINWORD.EXE",
        r"C:\Program Files (x86)\Microsoft Office\root\Office16\WINWORD.EXE",
        r"C:\Program Files\Microsoft Office\Office16\WINWORD.EXE",
        r"C:\Program Files (x86)\Microsoft Office\Office15\WINWORD.EXE",
        r"C:\Program Files\LibreOffice\program\swriter.exe",
    ]
    for path in candidates:
        if os.path.exists(path):
            return path
    return shutil.which("winword") or shutil.which("soffice") or shutil.which("notepad")


def get_foreground_process_name():
    try:
        user32 = ctypes.windll.user32
        kernel32 = ctypes.windll.kernel32
        hwnd = user32.GetForegroundWindow()
        if not hwnd:
            return None

        pid = ctypes.c_ulong(0)
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if pid.value == 0:
            return None

        h_proc = kernel32.OpenProcess(0x1000, False, pid.value)
        if not h_proc:
            return None

        try:
            buf_len = ctypes.c_ulong(260)
            buf = ctypes.create_unicode_buffer(260)
            if kernel32.QueryFullProcessImageNameW(h_proc, 0, buf, ctypes.byref(buf_len)):
                exe_name = os.path.basename(buf.value).lower()
                return exe_name[:-4] if exe_name.endswith(".exe") else exe_name
        finally:
            kernel32.CloseHandle(h_proc)
    except Exception:
        return None
    return None


def close_window_gracefully(hwnd):
    if hwnd:
        ctypes.windll.user32.PostMessageW(hwnd, 0x0010, 0, 0)


class ScreenLockApp:
    def __init__(self, root):
        self.root = root
        self.root.title("PC Lock")
        self.my_pid = os.getpid()
        self.compact_bar = False
        self.active_field = "main"  # "main" или "emergency"

        self.root.attributes("-topmost", True)
        self.root.overrideredirect(True)
        self.root.configure(bg="#0b0f17")

        self.root.protocol("WM_DELETE_WINDOW", self.disable_event)
        self.root.bind("<Alt-F4>", self.disable_event)
        self.root.bind("<Escape>", self.disable_event)

        vcmd = (self.root.register(self.only_digits), "%P")

        # --- Красивая карточка меню в центре экрана ---
        self.card = tk.Frame(
            root,
            bg="#121824",
            highlightbackground="#263248",
            highlightthickness=2,
            padx=36,
            pady=28
        )
        self.card.place(relx=0.5, rely=0.5, anchor="center")

        badge_text = "LOCKDOWN // FULL GUARD" if MODE == "LOCKDOWN" else "WORK SAFE // BROWSER & WORD"
        badge_color = "#ff5252" if MODE == "LOCKDOWN" else "#38bdf8"

        tk.Label(
            self.card,
            text=badge_text,
            font=("Consolas", 11, "bold"),
            fg=badge_color,
            bg="#121824"
        ).pack()

        self.title_label = tk.Label(
            self.card,
            text="ДОСТУП ЗАБЛОКИРОВАН" if MODE == "LOCKDOWN" else "ПАНЕЛЬ ЗАЩИТЫ ПК",
            font=("Consolas", 24, "bold"),
            fg="#f8fafc",
            bg="#121824"
        )
        self.title_label.pack(pady=(6, 4))

        self.sub_label = tk.Label(
            self.card,
            text="Введите код доступа или выберите разрешённое приложение"
            if MODE == "WORK_SAFE"
            else "Введите основной или аварийный цифровой код",
            font=("Consolas", 12),
            fg="#94a3b8",
            bg="#121824"
        )
        self.sub_label.pack(pady=(0, 14))

        # Кнопки быстрого запуска в режиме WORK_SAFE
        if MODE == "WORK_SAFE":
            apps_row = tk.Frame(self.card, bg="#121824")
            apps_row.pack(pady=(0, 16))

            tk.Button(
                apps_row,
                text="Открыть браузер",
                font=("Consolas", 11, "bold"),
                bg="#1d4ed8",
                activebackground="#2563eb",
                fg="#ffffff",
                activeforeground="#ffffff",
                relief="flat",
                padx=18,
                pady=9,
                cursor="hand2",
                command=self.launch_browser
            ).pack(side="left", padx=6)

            tk.Button(
                apps_row,
                text="Открыть Word",
                font=("Consolas", 11, "bold"),
                bg="#047857",
                activebackground="#059669",
                fg="#ffffff",
                activeforeground="#ffffff",
                relief="flat",
                padx=18,
                pady=9,
                cursor="hand2",
                command=self.launch_word
            ).pack(side="left", padx=6)

        # Блок двух полей: Основной код и Аварийный код
        codes_row = tk.Frame(self.card, bg="#121824")
        codes_row.pack(pady=6)

        main_box = tk.Frame(
            codes_row,
            bg="#0b0f17",
            highlightbackground="#1e293b",
            highlightthickness=1,
            padx=14,
            pady=10
        )
        main_box.pack(side="left", padx=8)

        tk.Label(
            main_box,
            text="ОСНОВНОЙ КОД",
            font=("Consolas", 10, "bold"),
            fg="#10b981",
            bg="#0b0f17"
        ).pack()

        self.main_entry = tk.Entry(
            main_box,
            font=("Consolas", 20, "bold"),
            justify="center",
            bg="#161f30",
            fg="#34d399",
            insertbackground="#34d399",
            relief="flat",
            width=8,
            validate="key",
            validatecommand=vcmd
        )
        self.main_entry.pack(pady=(6, 0), ipady=5)
        self.main_entry.bind("<Return>", self.check_main_code)
        self.main_entry.bind("<FocusIn>", lambda e: self.set_active("main"))

        emerg_box = tk.Frame(
            codes_row,
            bg="#0b0f17",
            highlightbackground="#1e293b",
            highlightthickness=1,
            padx=14,
            pady=10
        )
        emerg_box.pack(side="left", padx=8)

        tk.Label(
            emerg_box,
            text="АВАРИЙНЫЙ КОД",
            font=("Consolas", 10, "bold"),
            fg="#f59e0b",
            bg="#0b0f17"
        ).pack()

        self.emerg_entry = tk.Entry(
            emerg_box,
            font=("Consolas", 20, "bold"),
            justify="center",
            bg="#161f30",
            fg="#fbbf24",
            insertbackground="#fbbf24",
            relief="flat",
            width=8,
            validate="key",
            validatecommand=vcmd
        )
        self.emerg_entry.pack(pady=(6, 0), ipady=5)
        self.emerg_entry.bind("<Return>", self.check_any_code)
        self.emerg_entry.bind("<FocusIn>", lambda e: self.set_active("emergency"))

        # Ряд кнопок действий: Разблокировать и Перезапустить прогу
        actions_row = tk.Frame(self.card, bg="#121824")
        actions_row.pack(pady=(16, 8))

        tk.Button(
            actions_row,
            text="Разблокировать",
            font=("Consolas", 12, "bold"),
            bg="#10b981",
            activebackground="#059669",
            fg="#06120e",
            activeforeground="#06120e",
            relief="flat",
            padx=22,
            pady=10,
            cursor="hand2",
            command=self.check_any_code
        ).pack(side="left", padx=6)

        tk.Button(
            actions_row,
            text="Перезапустить прогу",
            font=("Consolas", 12, "bold"),
            bg="#334155",
            activebackground="#475569",
            fg="#f8fafc",
            activeforeground="#f8fafc",
            relief="flat",
            padx=18,
            pady=10,
            cursor="hand2",
            command=self.restart_app
        ).pack(side="left", padx=6)

        self.status_label = tk.Label(
            self.card,
            text="",
            font=("Consolas", 12),
            fg="#f87171",
            bg="#121824"
        )
        self.status_label.pack(pady=(6, 0))

        # --- Компактная верхняя плашка при работе в браузере / Word ---
        self.bar_frame = tk.Frame(
            root,
            bg="#121824",
            highlightbackground="#263248",
            highlightthickness=1
        )

        tk.Label(
            self.bar_frame,
            text="PC LOCK",
            font=("Consolas", 11, "bold"),
            fg="#38bdf8",
            bg="#121824"
        ).pack(side="left", padx=(12, 8))

        tk.Button(
            self.bar_frame,
            text="Браузер",
            font=("Consolas", 10, "bold"),
            bg="#1d4ed8",
            fg="#ffffff",
            relief="flat",
            padx=10,
            pady=4,
            command=self.launch_browser
        ).pack(side="left", padx=3)

        tk.Button(
            self.bar_frame,
            text="Word",
            font=("Consolas", 10, "bold"),
            bg="#047857",
            fg="#ffffff",
            relief="flat",
            padx=10,
            pady=4,
            command=self.launch_word
        ).pack(side="left", padx=3)

        self.bar_main_entry = tk.Entry(
            self.bar_frame,
            font=("Consolas", 11, "bold"),
            justify="center",
            bg="#161f30",
            fg="#34d399",
            insertbackground="#34d399",
            relief="flat",
            width=6,
            validate="key",
            validatecommand=vcmd
        )
        self.bar_main_entry.pack(side="left", padx=(8, 3), ipady=2)
        self.bar_main_entry.bind("<Return>", self.check_any_code)

        self.bar_emerg_entry = tk.Entry(
            self.bar_frame,
            font=("Consolas", 11, "bold"),
            justify="center",
            bg="#161f30",
            fg="#fbbf24",
            insertbackground="#fbbf24",
            relief="flat",
            width=6,
            validate="key",
            validatecommand=vcmd
        )
        self.bar_emerg_entry.pack(side="left", padx=3, ipady=2)
        self.bar_emerg_entry.bind("<Return>", self.check_any_code)

        tk.Button(
            self.bar_frame,
            text="Код",
            font=("Consolas", 10, "bold"),
            bg="#10b981",
            fg="#06120e",
            relief="flat",
            padx=10,
            pady=4,
            command=self.check_any_code
        ).pack(side="left", padx=3)

        tk.Button(
            self.bar_frame,
            text="Рестарт",
            font=("Consolas", 10, "bold"),
            bg="#334155",
            fg="#ffffff",
            relief="flat",
            padx=10,
            pady=4,
            command=self.restart_app
        ).pack(side="left", padx=3)

        tk.Button(
            self.bar_frame,
            text="Меню",
            font=("Consolas", 10),
            bg="#1e293b",
            fg="#e2e8f0",
            relief="flat",
            padx=10,
            pady=4,
            command=self.expand_to_fullscreen
        ).pack(side="left", padx=(3, 12))

        self.expand_to_fullscreen()
        self.enforce_policy()

    def set_active(self, field_name):
        self.active_field = field_name

    def only_digits(self, value):
        return value == "" or value.isdigit()

    def expand_to_fullscreen(self):
        self.compact_bar = False
        self.bar_frame.pack_forget()
        self.root.attributes("-fullscreen", True)
        self.root.attributes("-topmost", True)
        self.card.place(relx=0.5, rely=0.5, anchor="center")
        self.active_field = "main"
        self.main_entry.focus_set()

    def switch_to_top_bar(self):
        self.compact_bar = True
        self.card.place_forget()
        self.root.attributes("-fullscreen", False)
        screen_w = self.root.winfo_screenwidth()
        bar_w = min(780, screen_w - 40)
        x = (screen_w - bar_w) // 2
        self.root.geometry(f"{bar_w}x46+{x}+8")
        self.root.attributes("-topmost", True)
        self.bar_frame.pack(fill="both", expand=True)

    def launch_app(self, exe_path, label):
        if exe_path:
            try:
                subprocess.Popen([exe_path])
                if MODE == "WORK_SAFE":
                    self.switch_to_top_bar()
            except Exception as exc:
                self.expand_to_fullscreen()
                self.status_label.config(text=f"Не удалось запустить {label}: {exc}")
        else:
            self.expand_to_fullscreen()
            self.status_label.config(text=f"{label} не найден на этом ПК.")

    def launch_browser(self):
        self.launch_app(find_browser(), "браузер")

    def launch_word(self):
        self.launch_app(find_word(), "Word")

    def disable_event(self, event=None):
        return "break"

    def restart_app(self):
        try:
            if getattr(sys, "frozen", False):
                subprocess.Popen([sys.executable])
            else:
                subprocess.Popen([sys.executable, os.path.abspath(__file__)])
            self.root.destroy()
        except Exception as exc:
            self.expand_to_fullscreen()
            self.status_label.config(text=f"Ошибка перезапуска: {exc}")

    def enforce_policy(self):
        self.root.lift()
        self.root.attributes("-topmost", True)

        if MODE == "WORK_SAFE":
            user32 = ctypes.windll.user32
            hwnd = user32.GetForegroundWindow()
            pid = ctypes.c_ulong(0)
            if hwnd:
                user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))

            proc_name = get_foreground_process_name()
            is_self = (pid.value == self.my_pid)
            is_allowed = (proc_name in ALLOWED_PROCESSES)

            if hwnd and not is_self and not is_allowed:
                close_window_gracefully(hwnd)
                self.expand_to_fullscreen()
                self.status_label.config(text=f"Запрещено: {proc_name or 'окно'} закрыто.")

        if not self.compact_bar:
            target = self.emerg_entry if self.active_field == "emergency" else self.main_entry
            if self.root.focus_get() not in (self.main_entry, self.emerg_entry):
                target.focus_force()

        self.root.after(400, self.enforce_policy)

    def check_main_code(self, event=None):
        self.check_any_code()

    def check_any_code(self, event=None):
        if self.compact_bar:
            main_val = self.bar_main_entry.get().strip()
            emerg_val = self.bar_emerg_entry.get().strip()
        else:
            main_val = self.main_entry.get().strip()
            emerg_val = self.emerg_entry.get().strip()

        if main_val == SECRET_CODE or emerg_val == EMERGENCY_CODE:
            self.root.destroy()
        else:
            self.expand_to_fullscreen()
            self.status_label.config(text="Неверный код! Проверьте основной или аварийный код.")
            self.main_entry.delete(0, tk.END)
            self.emerg_entry.delete(0, tk.END)
            self.bar_main_entry.delete(0, tk.END)
            self.bar_emerg_entry.delete(0, tk.END)


if __name__ == "__main__":
    root = tk.Tk()
    app = ScreenLockApp(root)
    root.mainloop()
