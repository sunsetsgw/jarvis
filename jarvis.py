"""JARVIS: персональний помічник для Windows."""

import heapq
import json
import os
import queue
import re
import stat
import shutil
import subprocess
import sys
import threading
import urllib.request
import webbrowser
import time
import tkinter as tk
from collections import deque
from pathlib import Path
from tkinter import font as tkfont
from tkinter import messagebox, ttk
from urllib.parse import quote_plus

import customtkinter as ctk
import psutil
from send2trash import send2trash

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")

BG = "#08111F"
PANEL = "#0F1B2E"
CARD = "#16253D"
LINE = "#263A59"
BLUE = "#38BDF8"
VIOLET = "#A78BFA"
GREEN = "#34D399"
RED = "#FB7185"
TEXT = "#EEF4FF"
MUTED = "#8FA3C2"
ACCENT = "#0369A1"

SETTINGS = Path.home() / ".jarvis.json"
STARTUP = (Path(os.environ.get("APPDATA", str(Path.home())))
           / "Microsoft/Windows/Start Menu/Programs/Startup/jarvis.cmd")
AI_URL = "http://127.0.0.1:1234/v1"   # локальний сервер LM Studio
THEMES = {
    "Синя": (BG, PANEL, CARD, LINE, BLUE, ACCENT),
    "Смарагдова": ("#06140F", "#0C2018", "#122C21", "#1F4A37",
                   "#34D399", "#047857"),
    "Фіолетова": ("#100B1F", "#191230", "#231A42", "#3B2D66",
                  "#C084FC", "#7C3AED"),
    "Червона": ("#170A0D", "#241014", "#32171D", "#572832",
                "#FB7185", "#BE123C"),
}
try:
    THEME = json.loads(SETTINGS.read_text(encoding="utf-8"))["theme"]
    BG, PANEL, CARD, LINE, BLUE, ACCENT = THEMES[THEME]
except (OSError, ValueError, KeyError, TypeError):
    THEME = "Синя"

VERSION = "3.5"
# Встав сюди Raw-посилання на свій jarvis.py на GitHub
UPDATE_URL = "https://raw.githubusercontent.com/sunsetsgw/jarvis/main/jarvis.py"

GB = 1024 ** 3
MAX_RESULTS = 100
REPARSE_POINT = 0x400
ALL_DRIVES = "Усі диски"
SIZE_OPTIONS = {
    "100 МБ": 100 * 1024 ** 2,
    "500 МБ": 500 * 1024 ** 2,
    "1 ГБ": GB,
    "5 ГБ": 5 * GB,
}

SYSTEM_DRIVE = os.environ.get("SystemDrive", "C:").upper()
USER_FOLDERS = ("Downloads", "Documents", "Pictures",
                "Videos", "Music", "Desktop")
BLOCKED_FOLDERS = {
    "appdata", "windows", "program files", "program files (x86)",
    "programdata", "node_modules", ".git", ".venv", "onedrive",
    "$recycle.bin", "system volume information", "recovery",
    "windowsapps", "steamapps", "xboxgames", "epic games",
}
# Поза особистими папками ці файли не чіпаємо
BLOCKED_EXTENSIONS = {".sys", ".dll", ".exe"}
SKIP_IN_SEARCH = {"$recycle.bin", "system volume information"}


SITES = {
    "ютуб": "https://www.youtube.com",
    "гугл": "https://www.google.com",
    "тікток": "https://www.tiktok.com",
    "саундклауд": "https://soundcloud.com",
    "гітхаб": "https://github.com",
}
PROGRAMS = {
    "блокнот": "notepad.exe",
    "калькулятор": "calc.exe",
    "диспетчер": "taskmgr.exe",
    "кошик": "shell:RecycleBinFolder",
    "сховище": "ms-settings:storagesense",
}


def version_tuple(text):
    return tuple(int(part) for part in text.split("."))


def find_drives():
    """Усі локальні диски (без флешок, CD та мережевих)."""
    drives = []
    for part in psutil.disk_partitions(all=False):
        if os.name == "nt" and "fixed" not in part.opts.lower():
            continue
        drives.append(part.mountpoint)
    return drives


def disk_name(root):
    return "Диск " + (root.rstrip("\\") or root)


def block_reason(path, drives):
    """Чому файл не можна прибрати в кошик. None означає, що можна."""
    try:
        info = os.lstat(path)
        attrs = getattr(info, "st_file_attributes", 0)
        if not stat.S_ISREG(info.st_mode) or attrs & REPARSE_POINT:
            return "це не звичайний файл"

        resolved = Path(path).resolve(strict=True)
        drive = resolved.drive.upper()

        if drive not in {d.rstrip("\\").upper() for d in drives}:
            return "диск не є локальним"

        if any(p.lower() in BLOCKED_FOLDERS for p in resolved.parts[:-1]):
            return "системна або програмна папка"

        for name in USER_FOLDERS:
            folder = Path.home() / name
            if folder.exists() and resolved.is_relative_to(folder.resolve()):
                return None

        if drive == SYSTEM_DRIVE:
            return "на системному диску дозволені лише особисті папки"

        if resolved.suffix.lower() in BLOCKED_EXTENSIONS:
            return "програмний або системний файл"

        return None

    except (OSError, RuntimeError):
        return "файл недоступний"


class Jarvis(ctk.CTk):

    def __init__(self):
        super().__init__()

        self.title(f"JARVIS {VERSION} | Personal Assistant")
        self.geometry("1120x740")
        self.minsize(900, 620)
        self.configure(fg_color=BG)

        self.drives = find_drives()
        self.events = queue.Queue()
        self.cancel = threading.Event()
        self.searching = False
        self.ai_busy = False
        self.listening = False
        self.chat_history = []
        self.results = []          # [(розмір, шлях), ...]
        self.stats = {}
        self.meters = {}
        self.warned = set()
        self.current_page = "home"

        self.setup_style()
        self.create_layout()
        self.show_page("home")

        self.log("JARVIS", f"Версія {VERSION} готова до роботи.")
        self.log("JARVIS", "Привіт, бос! Напиши 'допомога'.")

        psutil.cpu_percent(None)   # перший замір завжди 0
        self.after(100, self.process_events)
        self.after(1000, self.refresh_stats)
        self.after(3000, self.check_update)
        self.after(5000, self.auto_refresh_processes)

    # ==============================
    # ІНТЕРФЕЙС
    # ==============================

    def setup_style(self):
        style = ttk.Style(self)
        style.theme_use("clam")
        # Без світлої рамки навколо таблиць
        style.layout("Treeview", [("Treeview.treearea", {"sticky": "nswe"})])
        row = tkfont.Font(font=("Segoe UI", 10)).metrics("linespace") + 10
        style.configure(
            "Treeview", background=PANEL, fieldbackground=PANEL,
            foreground=TEXT, rowheight=row, borderwidth=0,
            font=("Segoe UI", 10))
        style.configure(
            "Treeview.Heading", background=CARD, foreground=TEXT,
            relief="flat", font=("Segoe UI", 10, "bold"))
        style.map(
            "Treeview",
            background=[("selected", ACCENT)],
            foreground=[("selected", "white")])

    def create_layout(self):
        sidebar = ctk.CTkFrame(self, width=220, corner_radius=0,
                               fg_color=PANEL)
        sidebar.pack(side="left", fill="y")
        sidebar.pack_propagate(False)

        self.build_ring(sidebar)
        ctk.CTkLabel(sidebar, text="JARVIS", text_color=TEXT,
                     font=("Segoe UI", 26, "bold")).pack(pady=(4, 18))

        main = ctk.CTkFrame(self, fg_color=BG, corner_radius=0)
        main.pack(side="right", fill="both", expand=True)

        self.nav_buttons = {}
        self.pages = {}

        for key, label in [
            ("home", "⌂  Головна"),
            ("chat", "▣  Чат"),
            ("clean", "◈  Очищення"),
            ("monitor", "▥  Моніторинг"),
            ("commands", "⚙  Налаштування"),
        ]:
            button = ctk.CTkButton(
                sidebar, text=label, height=46, anchor="w",
                fg_color="transparent", hover_color=CARD, text_color=TEXT,
                font=("Segoe UI", 14),
                command=lambda k=key: self.show_page(k))
            button.pack(fill="x", padx=12, pady=4)
            self.nav_buttons[key] = button
            self.pages[key] = ctk.CTkFrame(main, fg_color=BG, corner_radius=0)

        self.status_label = ctk.CTkLabel(
            sidebar, text="● ONLINE", text_color=GREEN,
            font=("Segoe UI", 12, "bold"))
        self.status_label.pack(side="bottom", pady=25)

        self.build_home()
        self.build_chat()
        self.build_clean()
        self.build_monitor()
        self.build_commands()

    def build_ring(self, parent):
        """Кільце стану: що більше навантажений CPU, то швидше крутиться."""
        s = max(1.0, parent.winfo_fpixels("1i") / 96)
        size = int(110 * s)
        self.ring = tk.Canvas(parent, width=size, height=size, bg=PANEL,
                              highlightthickness=0)
        self.ring.pack(pady=(22, 0))
        self.ring_arcs = []
        for pad, width, color, extent, speed in (
                (8, 3, BLUE, 100, 1.0),
                (22, 5, VIOLET, 70, -1.6),
                (37, 3, GREEN, 210, 2.2)):
            box = (pad * s, pad * s, size - pad * s, size - pad * s)
            self.ring.create_oval(*box, outline=LINE, width=width * s)
            arc = self.ring.create_arc(*box, start=0, extent=extent,
                                       style="arc", outline=color,
                                       width=width * s)
            self.ring_arcs.append([arc, 0.0, speed])
        self.spin()

    def spin(self):
        load = self.stats.get("CPU", (0, ""))[0]
        for item in self.ring_arcs:
            item[1] = (item[1] + item[2] * (2 + load / 10)) % 360
            self.ring.itemconfigure(item[0], start=item[1])
        self.after(40, self.spin)

    def title_label(self, parent, title, subtitle):
        ctk.CTkLabel(parent, text=title, text_color=TEXT,
                     font=("Segoe UI", 28, "bold")
                     ).pack(anchor="w", padx=28, pady=(25, 4))
        ctk.CTkLabel(parent, text=subtitle, text_color=MUTED,
                     font=("Segoe UI", 13)
                     ).pack(anchor="w", padx=28, pady=(0, 16))

    def button(self, parent, text, command, width=140):
        return ctk.CTkButton(
            parent, text=text, command=command, height=40, width=width,
            fg_color=ACCENT, hover_color=LINE, corner_radius=12,
            font=("Segoe UI", 13, "bold"))

    def table(self, parent, columns, **options):
        """Таблиця зі смугою прокрутки. columns: (ключ, назва, ширина)."""
        frame = ctk.CTkFrame(parent, fg_color=PANEL)
        tree = ttk.Treeview(
            frame, columns=[c[0] for c in columns], show="headings", **options)
        for key, title, width in columns:
            tree.heading(key, text=title, anchor="w")
            tree.column(key, width=width, stretch=key == columns[-1][0])
        scrollbar = ctk.CTkScrollbar(frame, command=tree.yview)
        tree.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y", padx=(0, 4), pady=8)
        tree.pack(side="left", fill="both", expand=True, padx=8, pady=8)
        return frame, tree

    def show_page(self, name):
        for page in self.pages.values():
            page.pack_forget()
        self.pages[name].pack(fill="both", expand=True)
        self.current_page = name

        for key, button in self.nav_buttons.items():
            button.configure(
                fg_color=ACCENT if key == name else "transparent",
                text_color="white" if key == name else TEXT)

        if name == "monitor":
            self.refresh_processes()

    # ==============================
    # ГОЛОВНА
    # ==============================

    def build_home(self):
        page = self.pages["home"]
        header = ctk.CTkFrame(page, fg_color="transparent")
        header.pack(fill="x", padx=28, pady=(24, 10))
        self.greeting = ctk.CTkLabel(header, text="", text_color=TEXT,
                                     font=("Segoe UI", 30, "bold"))
        self.greeting.pack(side="left")
        self.clock = ctk.CTkLabel(header, text="", text_color=BLUE,
                                  font=("Segoe UI Light", 30))
        self.clock.pack(side="right")

        actions = ctk.CTkFrame(page, fg_color="transparent")
        actions.pack(fill="x", padx=28, pady=(0, 8))
        self.button(actions, "🔍 Знайти великі файли",
                    lambda: (self.show_page("clean"), self.start_search()),
                    210).pack(side="left", padx=(0, 8))
        self.button(actions, "📊 Програми",
                    lambda: self.show_page("monitor")).pack(side="left")

        container = ctk.CTkScrollableFrame(page, fg_color="transparent")
        container.pack(fill="both", expand=True, padx=20, pady=(0, 10))
        container.grid_columnconfigure((0, 1), weight=1, uniform="cards")

        names = ["CPU", "RAM"] + [disk_name(d) for d in self.drives]

        for i, name in enumerate(names):
            color = {"CPU": BLUE, "RAM": VIOLET}.get(name, GREEN)
            card = ctk.CTkFrame(container, fg_color=CARD, corner_radius=18,
                                border_width=1, border_color=LINE)
            card.grid(row=i // 2, column=i % 2, padx=8, pady=8,
                      sticky="nsew")
            ctk.CTkLabel(card, text="●  " + name, text_color=color,
                         font=("Segoe UI", 15, "bold")
                         ).pack(anchor="w", padx=20, pady=(14, 0))
            value = ctk.CTkLabel(card, text="-- %", text_color=TEXT,
                                 font=("Segoe UI", 42, "bold"))
            value.pack(anchor="w", padx=20)
            detail = ctk.CTkLabel(card, text="", text_color=MUTED,
                                  font=("Segoe UI", 12))
            detail.pack(anchor="w", padx=20)
            bar = ctk.CTkProgressBar(card, height=10, progress_color=color,
                                     fg_color=LINE)
            bar.pack(fill="x", padx=20, pady=(8, 16))
            bar.set(0)
            graph = None
            if name in ("CPU", "RAM"):
                # Історія навантаження приблизно за 2 хвилини
                graph = tk.Canvas(card, height=56, width=100, bg=CARD,
                                  highlightthickness=0)
                graph.pack(fill="x", padx=20, pady=(0, 16))
            self.meters[name] = (value, bar, detail, graph,
                                 deque(maxlen=60), color)
        self.tick()

    def tick(self):
        hour = time.localtime().tm_hour
        if hour < 5:
            hello = "Доброї ночі, бос"
        elif hour < 12:
            hello = "Доброго ранку, бос"
        elif hour < 18:
            hello = "Добрий день, бос"
        else:
            hello = "Добрий вечір, бос"
        self.greeting.configure(text=hello)
        self.clock.configure(text=time.strftime("%H:%M"))
        self.after(1000, self.tick)

    @staticmethod
    def draw_graph(canvas, history, color):
        canvas.delete("all")
        width, height = canvas.winfo_width(), canvas.winfo_height()
        if width < 10:
            return
        for part in (0.02, 0.5, 0.98):
            canvas.create_line(0, height * part, width, height * part,
                               fill=LINE)
        if len(history) < 2:
            return
        step = width / (history.maxlen - 1)
        start = width - step * (len(history) - 1)
        points = []
        for i, percent in enumerate(history):
            points += [start + i * step,
                       height - 3 - percent / 100 * (height - 6)]
        canvas.create_line(*points, fill=color, width=2)

    def update_meter(self, name, percent, detail):
        value, bar, info, graph, history, color = self.meters[name]
        if percent >= 90:
            color = RED
        value.configure(text=f"{percent:.0f}%",
                        text_color=RED if percent >= 90 else TEXT)
        bar.configure(progress_color=color)
        bar.set(max(0, min(1, percent / 100)))
        info.configure(text=detail)
        history.append(percent)
        if graph:
            self.draw_graph(graph, history, color)
        self.stats[name] = (percent, detail)

    def refresh_stats(self):
        try:
            memory = psutil.virtual_memory()
            self.update_meter(
                "CPU", psutil.cpu_percent(None),
                f"{psutil.cpu_count()} потоків")
            self.update_meter(
                "RAM", memory.percent,
                f"вільно {memory.available / GB:.1f} "
                f"з {memory.total / GB:.1f} ГБ")

            for root in self.drives:
                name = disk_name(root)
                try:
                    usage = psutil.disk_usage(root)
                except OSError:
                    self.meters[name][2].configure(text="диск недоступний")
                    continue

                self.update_meter(
                    name, usage.percent,
                    f"вільно {usage.free / GB:.1f} "
                    f"з {usage.total / GB:.1f} ГБ")

                if usage.percent >= 90 and name not in self.warned:
                    self.warned.add(name)
                    self.log("JARVIS", f"Увага! {name} майже заповнений.")
        finally:
            self.after(2000, self.refresh_stats)

    def report_status(self):
        if not self.stats:
            self.log("JARVIS", "Ще збираю дані, спробуй за секунду.")
            return
        lines = [f"{name}: {percent:.0f}% ({detail})"
                 for name, (percent, detail) in self.stats.items()]
        self.log("JARVIS", "Стан системи:\n" + "\n".join(lines))

    # ==============================
    # ЧАТ
    # ==============================

    def build_chat(self):
        page = self.pages["chat"]
        self.title_label(page, "Чат із JARVIS",
                         "Керуй помічником українською мовою")

        bottom = ctk.CTkFrame(page, fg_color="transparent")
        bottom.pack(side="bottom", fill="x", padx=28, pady=20)

        chips = ctk.CTkFrame(page, fg_color="transparent")
        chips.pack(side="bottom", fill="x", padx=28)
        for title, command in (
                ("Стан ПК", "проскануй пк"),
                ("Великі файли", "знайди великі файли"),
                ("YouTube", "відкрий ютуб"),
                ("Таймер 5 хв", "таймер 5 хв"),
                ("Сховище", "відкрий сховище")):
            ctk.CTkButton(
                chips, text=title, width=100, height=32, corner_radius=16,
                fg_color=CARD, hover_color=ACCENT, border_width=1,
                border_color=LINE, text_color=TEXT,
                command=lambda c=command: self.run_command(c)
            ).pack(side="left", padx=(0, 8))

        self.chat_box = ctk.CTkTextbox(
            page, fg_color=PANEL, text_color=TEXT, font=("Segoe UI", 14),
            corner_radius=16, border_width=1, border_color=LINE, wrap="word", state="disabled")
        self.chat_box.pack(fill="both", expand=True, padx=28, pady=10)
        self.chat_box.tag_config("JARVIS", foreground=BLUE)
        self.chat_box.tag_config("ТИ", foreground=GREEN)

        self.chat_entry = ctk.CTkEntry(
            bottom, placeholder_text="Напиши команду...", height=45,
            font=("Segoe UI", 13), fg_color=PANEL, border_color=LINE,
            text_color=TEXT, corner_radius=14)
        self.chat_entry.pack(side="left", fill="x", expand=True, padx=(0, 10))
        self.chat_entry.bind("<Return>", lambda e: self.handle_command())

        self.button(bottom, "Надіслати",
                    self.handle_command).pack(side="right")
        self.button(bottom, "🎤", self.listen, 50).pack(
            side="right", padx=(0, 8))

    def run_command(self, command):
        self.chat_entry.delete(0, "end")
        self.chat_entry.insert(0, command)
        self.handle_command()

    def log(self, author, text):
        self.chat_box.configure(state="normal")
        stamp = time.strftime("%H:%M")
        self.chat_box.insert("end", f"\n{author}   {stamp}\n", author)
        self.chat_box.insert("end", f"{text}\n")
        self.chat_box.see("end")
        self.chat_box.configure(state="disabled")

    # ==============================
    # ОЧИЩЕННЯ
    # ==============================

    def build_clean(self):
        page = self.pages["clean"]
        self.title_label(page, "Пошук великих файлів",
                         "Шукає на всіх локальних дисках або на вибраному")

        row1 = ctk.CTkFrame(page, fg_color="transparent")
        row1.pack(fill="x", padx=28, pady=4)

        self.drive_menu = ctk.CTkOptionMenu(
            row1, width=130, height=40, fg_color=ACCENT, button_color=ACCENT,
            values=[ALL_DRIVES] + [disk_name(d) for d in self.drives])
        self.drive_menu.pack(side="left", padx=(0, 8))

        self.size_menu = ctk.CTkOptionMenu(
            row1, width=110, height=40, fg_color=ACCENT, button_color=ACCENT, values=list(SIZE_OPTIONS))
        self.size_menu.set("500 МБ")
        self.size_menu.pack(side="left", padx=(0, 8))

        self.search_button = self.button(row1, "🔍 Знайти", self.start_search)
        self.search_button.pack(side="left", padx=(0, 8))

        self.stop_button = self.button(row1, "Стоп", self.stop_search, 90)
        self.stop_button.pack(side="left")
        self.stop_button.configure(state="disabled")

        row2 = ctk.CTkFrame(page, fg_color="transparent")
        row2.pack(fill="x", padx=28, pady=4)

        self.button(row2, "📂 Показати в папці",
                    self.open_folder, 180).pack(side="left", padx=(0, 8))
        self.trash_button = self.button(row2, "🗑️ У кошик",
                                        self.delete_selected)
        self.trash_button.pack(side="left")
        self.trash_button.configure(fg_color="#9F1239",
                                    hover_color="#881337")

        self.file_status = ctk.CTkLabel(
            page, text="Пошук ще не запускався.", text_color=MUTED)
        self.file_status.pack(anchor="w", padx=28, pady=4)

        self.file_details = ctk.CTkLabel(
            page, text="Вибери файл, щоб побачити його шлях.",
            text_color=MUTED, fg_color=PANEL, corner_radius=8,
            height=80, anchor="w", justify="left", wraplength=620)
        self.file_details.pack(side="bottom", fill="x", padx=28, pady=(0, 16))

        frame, self.file_tree = self.table(page, [
            ("size", "Розмір", 90),
            ("status", "Кошик", 100),
            ("path", "Файл", 400),
        ], selectmode="browse")
        frame.pack(fill="both", expand=True, padx=28, pady=8)
        self.file_tree.bind("<<TreeviewSelect>>", self.on_file_select)
        self.file_tree.tag_configure("odd", background=CARD)
        self.file_tree.tag_configure("locked", foreground=MUTED)

    def show_results(self):
        self.file_tree.delete(*self.file_tree.get_children())
        for index, (size, path) in enumerate(self.results):
            locked = block_reason(path, self.drives)
            status = "🔒 захищено" if locked else "✓ можна"
            tags = (("locked",) if locked else ()) + (
                ("odd",) if index % 2 else ())
            self.file_tree.insert(
                "", "end", iid=str(index),
                tags=tags, values=(f"{size / GB:.2f} ГБ", status, path))
        self.file_details.configure(
            text="Вибери файл, щоб побачити його шлях.")

    def selected_file(self):
        selection = self.file_tree.selection()
        return self.results[int(selection[0])] if selection else None

    def on_file_select(self, event=None):
        item = self.selected_file()
        if not item:
            return
        size, path = item
        reason = block_reason(path, self.drives)
        state = f"заблоковано ({reason})" if reason else "дозволено"
        self.file_details.configure(
            text=f"  {path}\n  Розмір: {size / GB:.2f} ГБ\n"
                 f"  Переміщення в кошик: {state}")

    def open_folder(self):
        item = self.selected_file()
        if not item:
            messagebox.showinfo("JARVIS", "Спочатку вибери файл.")
            return
        if not os.path.exists(item[1]):
            messagebox.showerror("JARVIS", "Файл більше недоступний.")
            return
        subprocess.Popen(f'explorer /select,"{os.path.normpath(item[1])}"')

    # ==============================
    # ПОШУК
    # ==============================

    def set_searching(self, searching):
        self.searching = searching
        self.status_label.configure(
            text="● SEARCHING" if searching else "● ONLINE",
            text_color=BLUE if searching else GREEN)
        state = "disabled" if searching else "normal"
        self.search_button.configure(state=state)
        self.trash_button.configure(state=state)
        self.stop_button.configure(
            state="normal" if searching else "disabled")

    def start_search(self):
        if self.searching:
            return

        choice = self.drive_menu.get()
        roots = [d for d in self.drives
                 if choice in (ALL_DRIVES, disk_name(d))]
        min_size = SIZE_OPTIONS[self.size_menu.get()]

        self.results = []
        self.show_results()
        self.cancel.clear()
        self.set_searching(True)
        self.file_status.configure(text="Починаю пошук...")

        threading.Thread(target=self.search_worker,
                         args=(roots, min_size), daemon=True).start()

    def stop_search(self):
        if self.searching:
            self.cancel.set()
            self.file_status.configure(text="Зупиняю пошук...")

    @staticmethod
    def can_enter(path, name):
        if name.lower() in SKIP_IN_SEARCH:
            return False
        try:
            info = os.lstat(path)
        except OSError:
            return False
        return not (stat.S_ISLNK(info.st_mode)
                    or getattr(info, "st_file_attributes", 0) & REPARSE_POINT)

    def search_worker(self, roots, min_size):
        # Фоновий потік: інтерфейс напряму не чіпаємо, лише черга подій
        top = []
        checked = 0
        last_report = time.monotonic()

        try:
            for root in roots:
                for folder, dirs, names in os.walk(root):
                    if self.cancel.is_set():
                        break

                    dirs[:] = [d for d in dirs if self.can_enter(
                        os.path.join(folder, d), d)]

                    for name in names:
                        path = os.path.join(folder, name)
                        try:
                            info = os.lstat(path)
                        except OSError:
                            continue

                        checked += 1
                        if (stat.S_ISREG(info.st_mode)
                                and info.st_size >= min_size):
                            item = (info.st_size, path)
                            if len(top) < MAX_RESULTS:
                                heapq.heappush(top, item)
                            else:
                                heapq.heappushpop(top, item)

                    if time.monotonic() - last_report > 0.5:
                        last_report = time.monotonic()
                        self.events.put((
                            "progress",
                            f"{disk_name(root)}: перевірено {checked} "
                            f"файлів, великих: {len(top)}"))

            self.events.put(("search_done", sorted(top, reverse=True)))

        except Exception as error:
            self.events.put(("error", str(error)))

    def process_events(self):
        try:
            while True:
                event, data = self.events.get_nowait()

                if event == "progress":
                    self.file_status.configure(text=data)
                elif event == "search_done":
                    self.finish_search(data)
                elif event == "ai":
                    answer, messages = data
                    self.ai_busy = False
                    if messages:
                        self.chat_history = (messages + [
                            {"role": "assistant", "content": answer}])[-6:]
                    self.log("JARVIS", answer)
                elif event == "voice":
                    ok, text = data
                    self.listening = False
                    self.status_label.configure(
                        text="● ONLINE", text_color=GREEN)
                    if ok:
                        self.run_command(re.sub(
                            r"^(джарвіс|jarvis)[,\s]*", "", text,
                            flags=re.IGNORECASE))
                    else:
                        self.log("JARVIS", text)
                elif event == "update":
                    self.offer_update(*data)
                elif event == "update_error":
                    self.log("JARVIS", f"Не вдалося перевірити "
                                       f"оновлення: {data}")
                elif event == "error":
                    self.set_searching(False)
                    self.log("JARVIS", f"Помилка: {data}")
        except queue.Empty:
            pass
        finally:
            self.after(100, self.process_events)

    def finish_search(self, results):
        self.results = results
        self.show_results()
        self.set_searching(False)

        word = "зупинено" if self.cancel.is_set() else "завершено"
        text = f"Пошук {word}. Файлів у списку: {len(results)}."
        self.file_status.configure(text=text)
        self.log("JARVIS", text)

    # ==============================
    # ВИДАЛЕННЯ
    # ==============================

    def delete_selected(self):
        if self.searching:
            return

        item = self.selected_file()
        if not item:
            messagebox.showinfo("JARVIS", "Спочатку вибери файл зі списку.")
            return

        size, path = item
        reason = block_reason(path, self.drives)
        if reason:
            messagebox.showwarning(
                "Захист JARVIS", f"Файл не можна прибрати: {reason}.")
            return

        confirm = messagebox.askyesno(
            "Підтвердження",
            f"Перемістити файл у кошик?\n\n{path}\n\n"
            f"Розмір: {size / GB:.2f} ГБ\n\n"
            "УВАГА: якщо файл більший за ліміт кошика або кошик "
            "вимкнено, Windows може видалити його НАЗАВЖДИ.",
            icon="warning", default="no")
        if not confirm:
            return

        # Повторна перевірка безпосередньо перед дією
        try:
            changed = os.path.getsize(path) != size
        except OSError:
            changed = True

        if changed or block_reason(path, self.drives):
            messagebox.showwarning(
                "JARVIS", "Файл змінився або зник. Повтори пошук.")
            return

        try:
            send2trash(os.path.normpath(path))
        except Exception as error:
            messagebox.showerror("Помилка", str(error))
            return

        self.results.remove(item)
        self.show_results()
        self.file_status.configure(
            text="Файл прибрано. Місце звільниться після очищення кошика.")
        self.log("JARVIS", f"Переміщено в кошик: {path}")

    # ==============================
    # ОНОВЛЕННЯ
    # ==============================

    def check_update(self, manual=False):
        if not UPDATE_URL.startswith("https://"):
            if manual:
                self.log("JARVIS", "Спочатку впиши посилання в UPDATE_URL.")
            return
        threading.Thread(target=self.update_worker,
                         args=(manual,), daemon=True).start()

    def update_worker(self, manual):
        try:
            with urllib.request.urlopen(UPDATE_URL, timeout=10) as response:
                code = response.read()
            text = code.decode("utf-8-sig")
            match = re.search(r'^VERSION = "(\d+(?:\.\d+)*)"', text, re.M)
            if not match:
                raise ValueError("у завантаженому файлі немає VERSION")
            compile(text, "jarvis.py", "exec")  # відсіює зламаний файл
            self.events.put(("update", (match[1], code, manual)))
        except Exception as error:
            if manual:
                self.events.put(("update_error", str(error)))

    def offer_update(self, new, code, manual):
        if version_tuple(new) <= version_tuple(VERSION):
            if manual:
                self.log("JARVIS", f"У тебе найновіша версія: {VERSION}.")
            return

        if not messagebox.askyesno(
                "Оновлення",
                f"Є версія {new} (зараз {VERSION}).\n"
                "Встановити й перезапустити?"):
            return

        script = Path(__file__).resolve()
        try:
            # Стара версія лишається у jarvis.py.bak
            shutil.copy2(script, script.with_name(script.name + ".bak"))
            temp = script.with_name(script.name + ".tmp")
            temp.write_bytes(code)
            os.replace(temp, script)
            subprocess.Popen([sys.executable, str(script)])
        except OSError as error:
            messagebox.showerror("Помилка оновлення", str(error))
            return

        self.after(200, self.destroy)

    # ==============================
    # МОНІТОРИНГ
    # ==============================

    def build_monitor(self):
        page = self.pages["monitor"]
        self.title_label(page, "Моніторинг",
                         "Які програми займають найбільше пам'яті")
        frame, self.process_tree = self.table(page, [
            ("memory", "Пам'ять (приблизно)", 180),
            ("name", "Програма", 300),
        ])
        frame.pack(fill="both", expand=True, padx=28, pady=(0, 20))

    def refresh_processes(self):
        usage = {}
        for process in psutil.process_iter(["name", "memory_info"]):
            memory = process.info["memory_info"]
            if memory:
                name = process.info["name"] or "?"
                usage[name] = usage.get(name, 0) + memory.rss

        self.process_tree.delete(*self.process_tree.get_children())
        for name, size in heapq.nlargest(
                15, usage.items(), key=lambda item: item[1]):
            self.process_tree.insert(
                "", "end", values=(f"{size / 1024 ** 2:.0f} МБ", name))

    def auto_refresh_processes(self):
        try:
            if self.current_page == "monitor":
                self.refresh_processes()
        finally:
            self.after(5000, self.auto_refresh_processes)

    # ==============================
    # КОМАНДИ
    # ==============================

    def build_commands(self):
        page = self.pages["commands"]
        self.title_label(page, "Довідник команд",
                         "Двічі клацни команду, щоб вставити її в чат")

        options = ctk.CTkFrame(page, fg_color="transparent")
        options.pack(side="bottom", fill="x", padx=28, pady=(0, 20))
        ctk.CTkLabel(options, text="Тема", text_color=MUTED
                     ).pack(side="left", padx=(0, 8))
        menu = ctk.CTkOptionMenu(
            options, values=list(THEMES), command=self.set_theme,
            fg_color=ACCENT, button_color=ACCENT)
        menu.set(THEME)
        menu.pack(side="left", padx=(0, 24))
        self.autostart = ctk.CTkSwitch(
            options, text="Запускати разом з Windows", text_color=TEXT,
            progress_color=ACCENT, command=self.toggle_autostart)
        if STARTUP.exists():
            self.autostart.select()
        self.autostart.pack(side="left")

        frame, self.commands_table = self.table(page, [
            ("action", "Функція", 200),
            ("command", "Команда", 350),
        ])
        frame.pack(fill="both", expand=True, padx=28, pady=(0, 20))

        for row in [
            ("Стан ПК і дисків", "проскануй пк"),
            ("Пошук на всіх дисках", "знайди великі файли"),
            ("Пошук на диску C", "знайди великі файли на диску C"),
            ("Пошук на диску D", "знайди великі файли на диску D"),
            ("Зупинити пошук", "стоп"),
            ("Очищення", "очисти пк"),
            ("Привітання", "привіт"),
            ("Сайт", "відкрий ютуб"),
            ("Програма", "відкрий калькулятор"),
            ("Місце на диску", "відкрий сховище"),
            ("Пошук в інтернеті", "загугли погода"),
            ("Таймер", "таймер 5 хв"),
            ("Нагадування", "нагадай через 10 хв випити води"),
            ("Час", "котра година"),
            ("Питання до ШІ", "? що таке чорна діра"),
            ("Оновити програму", "онови"),
            ("Довідка", "допомога"),
        ]:
            self.commands_table.insert("", "end", values=row)

        self.commands_table.bind("<Double-1>", lambda e: self.use_command())

    def use_command(self):
        selection = self.commands_table.selection()
        if not selection:
            return
        command = self.commands_table.item(selection[0], "values")[1]
        self.show_page("chat")
        self.chat_entry.delete(0, "end")
        self.chat_entry.insert(0, command)
        self.chat_entry.focus_set()

    def choose_drive(self, command):
        """Розпізнає 'диск D' у команді. False, якщо такого диска нема."""
        match = re.search(r"\bдиск\w*\s+([a-zа-яіїє])\b", command)
        if not match:
            self.drive_menu.set(ALL_DRIVES)
            return True

        letter = {"с": "c", "д": "d", "е": "e"}.get(match[1], match[1])
        name = f"Диск {letter.upper()}:"
        if name not in [disk_name(d) for d in self.drives]:
            self.log("JARVIS", f"Не бачу локального диска {letter.upper()}.")
            return False

        self.drive_menu.set(name)
        return True

    def set_theme(self, name):
        try:
            SETTINGS.write_text(json.dumps({"theme": name}),
                                encoding="utf-8")
            subprocess.Popen([sys.executable,
                              str(Path(__file__).resolve())])
        except OSError as error:
            self.log("JARVIS", f"Не вдалося змінити тему: {error}")
            return
        self.after(200, self.destroy)

    def toggle_autostart(self):
        try:
            if self.autostart.get():
                windowless = Path(sys.executable).with_name("pythonw.exe")
                python = windowless if windowless.exists() else sys.executable
                STARTUP.write_text(
                    "@chcp 65001 >nul\n"
                    f'@start "" "{python}" "{Path(__file__).resolve()}"\n',
                    encoding="utf-8")
            else:
                STARTUP.unlink(missing_ok=True)
        except OSError as error:
            self.log("JARVIS", f"Не вдалося змінити автозапуск: {error}")

    def ask_ai(self, question):
        if self.ai_busy:
            self.log("JARVIS", "Ще думаю над попереднім питанням.")
            return
        self.ai_busy = True
        self.log("JARVIS", "Думаю...")
        messages = self.chat_history + [
            {"role": "user", "content": question}]
        threading.Thread(target=self.ai_worker, args=(messages,),
                         daemon=True).start()

    def ai_worker(self, messages):
        try:
            with urllib.request.urlopen(AI_URL + "/models", timeout=5) as r:
                models = [m["id"] for m in json.load(r)["data"]
                          if "embed" not in m["id"]]
            system = {"role": "system", "content":
                      "Ти JARVIS, помічник. Відповідай українською, коротко."}
            body = {"model": models[0], "messages": [system] + messages}
            request = urllib.request.Request(
                AI_URL + "/chat/completions", json.dumps(body).encode(),
                {"Content-Type": "application/json"})
            with urllib.request.urlopen(request, timeout=300) as r:
                answer = json.load(r)["choices"][0]["message"]["content"]
            answer = re.sub(r"<think>.*?</think>", "", answer,
                            flags=re.DOTALL).strip()
            self.events.put(("ai", (answer or "Порожня відповідь.",
                                    messages)))
        except Exception as error:
            self.events.put(("ai", (
                f"Модель не відповідає ({error}). У LM Studio відкрий "
                "Developer, увімкни сервер і завантаж модель.", None)))

    def listen(self):
        if self.listening:
            return
        self.listening = True
        self.status_label.configure(text="● СЛУХАЮ", text_color=BLUE)
        self.log("JARVIS", "Кажи, слухаю 5 секунд...")
        threading.Thread(target=self.voice_worker, daemon=True).start()

    def voice_worker(self):
        try:
            import sounddevice
            import speech_recognition

            with sounddevice.RawInputStream(
                    samplerate=16000, channels=1, dtype="int16") as stream:
                data, _ = stream.read(16000 * 5)
            audio = speech_recognition.AudioData(bytes(data), 16000, 2)
            text = speech_recognition.Recognizer().recognize_google(
                audio, language="uk-UA")
            self.events.put(("voice", (True, text)))
        except ImportError:
            self.events.put(("voice", (
                False, "Для голосу встанови: py -m pip install "
                       "SpeechRecognition sounddevice")))
        except Exception as error:
            self.events.put(("voice", (
                False, f"Не вдалося розпізнати голос. {error}")))

    def extra_command(self, text, command):
        """Команди 3.3. True, якщо команду вже виконано."""
        if text.startswith("?"):
            self.ask_ai(text[1:].strip())
            return True
        for latin, local in (("youtube", "ютуб"), ("tiktok", "тікток"),
                             ("google", "гугл")):
            command = command.replace(latin, local)

        search = re.match(r"(?:загугли|гугл)\s+(.+)", command)
        if search:
            webbrowser.open("https://www.google.com/search?q="
                            + quote_plus(search[1]))
            self.log("JARVIS", f"Шукаю в Google: {search[1]}")
            return True

        if command.startswith("відкрий"):
            for name, url in SITES.items():
                if name in command:
                    webbrowser.open(url)
                    self.log("JARVIS", f"Відкриваю {name}.")
                    return True
            for name, target in PROGRAMS.items():
                if name in command:
                    try:
                        os.startfile(target)
                        self.log("JARVIS", f"Відкриваю {name}.")
                    except OSError as error:
                        self.log("JARVIS", f"Не вдалося відкрити: {error}")
                    return True
            self.log("JARVIS", "Я такого ще не вмію відкривати.")
            return True

        timer = re.search(
            r"(?:таймер(?:\s+на)?|нагадай через)\s+(\d{1,4})\s*"
            r"(сек\w*|хв\w*|год\w*)?\s*(.*)", text, re.IGNORECASE)
        if timer:
            unit = (timer[2] or "хв").lower()
            factor = {"с": 1, "х": 60, "г": 3600}[unit[0]]
            seconds = int(timer[1]) * factor
            if not 0 < seconds <= 86400:
                self.log("JARVIS", "Таймер можна ставити до 24 годин.")
                return True
            note = timer[3].strip() or "Час вийшов!"
            self.after(seconds * 1000, lambda: self.remind(note))
            self.log("JARVIS", f"Добре, нагадаю через {timer[1]} {unit}.")
            return True

        if any(w in command for w in ("котра година", "дата", "яке число")):
            self.log("JARVIS", time.strftime("Зараз %H:%M, %d.%m.%Y."))
            return True

        return False

    def remind(self, note):
        self.log("JARVIS", f"Нагадування: {note}")
        self.bell()
        self.deiconify()
        self.lift()
        messagebox.showinfo("JARVIS", note)

    def handle_command(self):
        text = self.chat_entry.get().strip()
        if not text:
            return

        self.chat_entry.delete(0, "end")
        self.log("ТИ", text)
        command = text.lower()
        if self.extra_command(text, command):
            return

        def has(*words):
            return any(word in command for word in words)

        if has("онови", "оновл", "оновит"):
            self.check_update(True)
        elif has("стоп"):
            self.stop_search()
        elif has("скануй", "перевір", "стан"):
            self.report_status()
        elif has("знайди", "великі", "пошук"):
            if not self.searching and self.choose_drive(command):
                self.show_page("clean")
                self.start_search()
        elif has("видали", "очисти", "кошик"):
            self.show_page("clean")
            self.log("JARVIS", "Знайди файли, вибери потрібний "
                               "та натисни 'У кошик'.")
        elif has("допомога"):
            self.show_page("commands")
        elif has("привіт"):
            self.log("JARVIS", "Привіт, бос! Готовий допомагати.")
        else:
            self.ask_ai(text)


if __name__ == "__main__":
    app = Jarvis()
    app.mainloop()
