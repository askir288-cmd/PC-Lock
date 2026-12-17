import os
import tkinter as tk

SECRET_CODE = "7391"             # Твой основной цифровой код
EMERGENCY_CODE = "0000"          # Аварийный код на случай проблем
EMERGENCY_FILE = r"C:\UNLOCK_ME.txt" # Если создать этот файл на диске C:, прога сразу закроется
AUTO_UNLOCK_SECONDS = 45         # Автоматическое снятие блокировки через 45 сек (для безопасных тестов)

class ScreenLockApp:
    def __init__(self, root):
        self.root = root
        self.root.title("PC Lock")

        # Разворачиваем на весь экран поверх всех окон без рамок и крестика
        self.root.attributes("-fullscreen", True)
        self.root.attributes("-topmost", True)
        self.root.overrideredirect(True)
        self.root.configure(bg="#121212")

        # Блокируем Alt+F4, Escape и закрытие окна
        self.root.protocol("WM_DELETE_WINDOW", self.disable_event)
        self.root.bind("<Alt-F4>", self.disable_event)
        self.root.bind("<Escape>", self.disable_event)

        self.remaining = AUTO_UNLOCK_SECONDS
        self.keep_focus()
        self.tick_timer()

        self.frame = tk.Frame(root, bg="#121212")
        self.frame.place(relx=0.5, rely=0.5, anchor="center")

        self.title_label = tk.Label(
            self.frame,
            text="ДОСТУП ЗАБЛОКИРОВАН",
            font=("Consolas", 32, "bold"),
            fg="#ff4444",
            bg="#121212"
        )
        self.title
