import ctypes
import os
import shutil
import subprocess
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
    """Возвращает имя .exe активного окна в Windows (или None)."""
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

        # PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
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
        ctypes.windll.user32.PostMessageW(hwnd, 0x0010, 0, 0)  # WM_CLOSE


class ScreenLockApp:
    def __init__(self, root):
        self.root = root
        self.root.title("PC Lock")
        self.my_pid = os.getpid()

        self.compact_bar = False

        self.root.attributes("-topmost", True)
        self.root.overrideredirect(True)
        self.root.configure(bg="#121212")

        self.root.protocol("WM_DELETE_WINDOW", self.disable_event)
        self.root.bind("<Alt-F4>", self.disable_event)
        self.root.bind("<Escape>", self.disable_event)

        vcmd = (self.root.register(self.only_digits), "%P")

        # --- Полноэкранный контейнер ---
        self.full_frame = tk.Frame(root, bg="#121212")
        self.full_frame.place(relx=0.5, rely=0.5, anchor="center")

        self.title_label = tk.Label(
            self.full_frame,
            text="ДОСТУП ЗАБЛОКИРОВАН" if MODE == "LOCKDOWN" else "РАЗРЕШЕНЫ ТОЛЬКО БРАУЗЕР И WORD",
            font=("Consolas", 26, "bold"),
            fg="#ff4444" if MODE == "LOCKDOWN" else "#4da6ff",
            bg="#121212"
        )
        self.title_label.pack(pady=12)

        self.sub_label = tk.Label(
            self.full_frame,
            text="Введите цифровой код:" if MODE == "LOCKDOWN" else "Другие окна и программы закрываются автоматически. Введите код для полного доступа:",
            font=("Consolas", 13),
            fg="#cccccc",
            bg="#121212"
        )
        self.sub_label.pack(pady=8)

        if MODE == "WORK_SAFE":
            work_bar = tk.Frame(self.full_frame, bg="#121212")
            work_bar.pack(pady=10)

            tk.Button(
                work_bar,
                text="БРАУЗЕР",
                font=("Consolas", 12, "bold"),
                bg="#2b6cb0",
                fg="#ffffff",
                relief="flat",
                padx=18,
                pady=10,
                command=self.launch_browser
            ).pack(side="left", padx=8)

            tk.Button(
                work_bar,
                text="WORD / ТЕКСТЫ",
                font=("Consolas", 12, "bold"),
                bg="#2f855a",
                fg="#ffffff",
                relief="flat",
                padx=18,
                pady=10,
                command=self.launch_word
            ).pack(side="left", padx=8)

        self.entry = tk.Entry(
            self.full_frame,
            font=("Consolas", 26, "bold"),
            justify="center",
            bg="#222222",
            fg="#00ff88",
            insertbackground="#00ff88",
            relief="flat",
            width=12,
            validate="key",
            validatecommand=vcmd
        )
        self.entry.pack(pady=14, ipady=8)
        self.entry.focus_set()
        self.entry.bind("<Return>", self.check_code)

        self.btn = tk.Button(
            self.full_frame,
            text="РАЗБЛОКИРОВАТЬ",
            font=("Consolas", 14, "bold"),
            bg="#00ff88",
            fg="#121212",
            activebackground="#00cc6a",
            relief="flat",
            padx=25,
            pady=10,
            command=self.check_code
        )
        self.btn.pack(pady=10)

        self.status_label = tk.Label(
            self.full_frame,
            text="",
            font=("Consolas", 13),
            fg="#ff4444",
            bg="#121212"
        )
        self.status_label.pack(pady=5)

        # --- Компактная верхняя плашка при работе в браузере / Word ---
        self.bar_frame = tk.Frame(root, bg="#181818", highlightbackground="#333333", highlightthickness=1)

        tk.Label(
            self.bar_frame,
            text="PC LOCK",
            font=("Consolas", 11, "bold"),
            fg="#4da6ff",
            bg="#181818"
        ).pack(side="left", padx=(12, 8))

        tk.Button(
            self.bar_frame,
            text="Браузер",
            font=("Consolas", 10, "bold"),
            bg="#2b6cb0",
            fg="#ffffff",
            relief="flat",
            padx=10,
            pady=4,
            command=self.launch_browser
        ).pack(side="left", padx=4)

        tk.Button(
            self.bar_frame,
            text="Word",
            font=("Consolas", 10, "bold"),
            bg="#2f855a",
            fg="#ffffff",
            relief="flat",
            padx=10,
            pady=4,
            command=self.launch_word
        ).pack(side="left", padx=4)

        self.bar_entry = tk.Entry(
            self.bar_frame,
            font=("Consolas", 12, "bold"),
            justify="center",
            bg="#262626",
            fg="#00ff88",
            insertbackground="#00ff88",
            relief="flat",
            width=8,
            validate="key",
            validatecommand=vcmd
        )
        self.bar_entry.pack(side="left", padx=(10, 6), ipady=2)
        self.bar_entry.bind("<Return>", self.check_code)

        tk.Button(
            self.bar_frame,
            text="Код",
            font=("Consolas", 10, "bold"),
            bg="#00ff88",
            fg="#121212",
            relief="flat",
            padx=10,
            pady=4,
            command=self.check_code
        ).pack(side="left", padx=4)

        tk.Button(
            self.bar_frame,
            text="Заблокировать",
            font=("Consolas", 10),
            bg="#333333",
            fg="#ffffff",
            relief="flat",
            padx=10,
            pady=4,
            command=self.expand_to_fullscreen
        ).pack(side="left", padx=(4, 12))

        self.expand_to_fullscreen()
        self.enforce_policy()

    def only_digits(self, value):
        return value == "" or value.isdigit()

    def expand_to_fullscreen(self):
        self.compact_bar = False
        self.bar_frame.pack_forget()
        self.root.attributes("-fullscreen", True)
        self.root.attributes("-topmost", True)
        self.full_frame.place(relx=0.5, rely=0.5, anchor="center")
        self.entry.focus_set()

    def switch_to_top_bar(self):
        self.compact_bar = True
        self.full_frame.place_forget()
        self.root.attributes("-fullscreen", False)
        screen_w = self.root.winfo_screenwidth()
        bar_w = min(700, screen_w - 40)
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

    def enforce_policy(self):
        self.root.lift()
        self.root.attributes("-topmost", True)

        if MODE == "LOCKDOWN":
            if not self.compact_bar:
                self.entry.focus_force()
        elif MODE == "WORK_SAFE":
            # Проверяем активное окно: разрешены только сам PC Lock и процессы из ALLOWED_PROCESSES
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
                self.entry.focus_force()

        self.root.after(400, self.enforce_policy)

    def check_code(self, event=None):
        typed = (self.bar_entry.get() if self.compact_bar else self.entry.get()).strip()
        if typed == SECRET_CODE or typed == EMERGENCY_CODE:
            self.root.destroy()
        else:
            self.expand_to_fullscreen()
            self.status_label.config(text="Неверный код! Попробуйте снова.")
            self.entry.delete(0, tk.END)
            self.bar_entry.delete(0, tk.END)


if __name__ == "__main__":
    root = tk.Tk()
    app = ScreenLockApp(root)
    root.mainloop()
