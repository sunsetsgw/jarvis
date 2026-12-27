"""JARVIS: локальний помічник Windows. Python 3.10+.
Залежності: pip install customtkinter psutil send2trash
"""
import heapq
import json
import os
import queue
import re
import threading
import time
import tkinter as tk
from datetime import datetime
from pathlib import Path
from tkinter import messagebox, ttk
import urllib.request

import customtkinter as ctk
import psutil
from send2trash import send2trash

ctk.set_appearance_mode('dark')

DATA = Path(os.getenv('APPDATA', str(Path.home()))) / 'JARVIS'
DATA.mkdir(parents=True, exist_ok=True)
NOTES = DATA / 'notes.txt'
LOG = DATA / 'actions.log'
LANG_FILE = DATA / 'language.json'

LANGS = ['Українська', 'English', 'Polski', 'Русский']
TRANSLATIONS = {
    'English': {
        'Головна': 'Home', 'Чат': 'Chat', 'Файли': 'Files', 'Моніторинг': 'Monitoring',
        'Інструменти': 'Tools', 'Команди': 'Commands', 'Стан комп’ютера': 'PC status',
        'Поточні показники Windows': 'Current Windows metrics', 'Показники системи': 'System metrics',
        'Навантаження процесора': 'Processor usage', 'Використання пам’яті': 'Memory usage',
        'Системний накопичувач': 'System drive', 'Додатковий накопичувач': 'Secondary drive',
        'Рекомендації JARVIS': 'JARVIS recommendations', 'Швидкий доступ': 'Quick access',
        'Відкрити чат': 'Open chat', 'Знайти великі файли': 'Find large files',
        'Оновити показники': 'Refresh metrics',
        'Автоматичне оновлення кожні 5 секунд': 'Auto refresh every 5 seconds',
        'Чат JARVIS': 'JARVIS chat',
        'Локальні команди та необов’язковий ШІ через LM Studio': 'Local commands and optional LM Studio AI',
        'Надіслати': 'Send', 'Великі файли': 'Large files', 'Моніторинг процесів': 'Process monitor',
        'Інструменти': 'Tools', 'Нотатки': 'Notes', 'Зберегти нотатки': 'Save notes',
        'Довідник команд': 'Command reference', 'Вставити в чат': 'Insert in chat',
        'Функція': 'Function', 'Команда': 'Command', 'Розмір': 'Size', 'Шлях': 'Path', 'Дія': 'Action',
        'Пошук ще не запускався': 'Search not started', 'Зупинити': 'Stop', 'У кошик': 'Move to bin',
        'Знайти понад 500 МБ': 'Find files over 500 MB', 'Оновити список': 'Refresh list',
        'Процес': 'Process', 'Старт': 'Start', 'Стоп': 'Stop', 'Таймер (хвилини):': 'Timer (minutes):',
        'Вибери файл, щоб побачити його шлях.': 'Select a file to see its path.',
        'СИСТЕМА  /  ОГЛЯД': 'SYSTEM / OVERVIEW',
        'Показники оновлюються автоматично.': 'Metrics refresh automatically.',
        'Перевір систему, щоб отримати рекомендації.': 'Scan your PC for recommendations.',
        'JARVIS стежить за станом твого комп’ютера.': 'JARVIS monitors your PC.',
        'Вітаю, бос! 👋': 'Welcome, boss! 👋', 'КОМАНДИ': 'COMMANDS', 'ГОТОВИЙ': 'READY',
    },
    'Polski': {
        'Головна': 'Główna', 'Чат': 'Czat', 'Файли': 'Pliki', 'Моніторинг': 'Monitoring',
        'Інструменти': 'Narzędzia', 'Команди': 'Polecenia', 'Стан комп’ютера': 'Stan komputera',
        'Поточні показники Windows': 'Bieżące dane Windows', 'Показники системи': 'Parametry systemu',
        'Навантаження процесора': 'Użycie procesora', 'Використання пам’яті': 'Użycie pamięci',
        'Системний накопичувач': 'Dysk systemowy', 'Додатковий накопичувач': 'Dysk dodatkowy',
        'Рекомендації JARVIS': 'Zalecenia JARVIS', 'Швидкий доступ': 'Szybki dostęp',
        'Відкрити чат': 'Otwórz czat', 'Знайти великі файли': 'Znajdź duże pliki',
        'Оновити показники': 'Odśwież dane',
        'Автоматичне оновлення кожні 5 секунд': 'Odświeżanie co 5 sekund',
        'Чат JARVIS': 'Czat JARVIS', 'Надіслати': 'Wyślij', 'Великі файли': 'Duże pliki',
        'Моніторинг процесів': 'Monitor procesów', 'Нотатки': 'Notatki',
        'Зберегти нотатки': 'Zapisz notatki', 'Довідник команд': 'Lista poleceń',
        'Вставити в чат': 'Wstaw do czatu', 'Функція': 'Funkcja', 'Команда': 'Polecenie',
        'Розмір': 'Rozmiar', 'Шлях': 'Ścieżka', 'Дія': 'Akcja', 'Зупинити': 'Zatrzymaj',
        'У кошик': 'Do kosza', 'Старт': 'Start', 'Стоп': 'Stop',
        'СИСТЕМА  /  ОГЛЯД': 'SYSTEM / PRZEGLĄD', 'Вітаю, бос! 👋': 'Witaj, szefie! 👋',
    },
    'Русский': {
        'Головна': 'Главная', 'Чат': 'Чат', 'Файли': 'Файлы', 'Моніторинг': 'Мониторинг',
        'Інструменти': 'Инструменты', 'Команди': 'Команды', 'Стан комп’ютера': 'Состояние компьютера',
        'Поточні показники Windows': 'Текущие показатели Windows', 'Показники системи': 'Показатели системы',
        'Навантаження процесора': 'Нагрузка процессора', 'Використання пам’яті': 'Использование памяти',
        'Системний накопичувач': 'Системный диск', 'Додатковий накопичувач': 'Дополнительный диск',
        'Рекомендації JARVIS': 'Рекомендации JARVIS', 'Швидкий доступ': 'Быстрый доступ',
        'Відкрити чат': 'Открыть чат', 'Знайти великі файли': 'Найти большие файлы',
        'Оновити показники': 'Обновить показатели',
        'Автоматичне оновлення кожні 5 секунд': 'Автообновление каждые 5 секунд',
        'Чат JARVIS': 'Чат JARVIS', 'Надіслати': 'Отправить', 'Великі файли': 'Большие файлы',
        'Моніторинг процесів': 'Мониторинг процессов', 'Нотатки': 'Заметки',
        'Зберегти нотатки': 'Сохранить заметки', 'Довідник команд': 'Список команд',
        'Вставити в чат': 'Вставить в чат', 'Функція': 'Функция', 'Команда': 'Команда',
        'Розмір': 'Размер', 'Шлях': 'Путь', 'Дія': 'Действие', 'Зупинити': 'Остановить',
        'У кошик': 'В корзину', 'Старт': 'Старт', 'Стоп': 'Стоп',
        'СИСТЕМА  /  ОГЛЯД': 'СИСТЕМА / ОБЗОР', 'Вітаю, бос! 👋': 'Привет, босс! 👋',
    },
}

COMMAND_BOOK = [
    ('Діагностика', 'проскануй пк'),
    ('Статус системи', 'статус пк'),
    ('Диски та пам’ять', 'вільне місце'),
    ('Файли', 'знайди великі файли'),
    ('Зупинити пошук', 'стоп пошук'),
    ('Процеси', 'покажи процеси'),
    ('Очищення', 'очисти пк'),
    ('Таймер', 'таймер 5 хв'),
    ('Стоп таймера', 'стоп таймер'),
    ('Нотатки', 'відкрий нотатки'),
    ('Зберегти нотатки', 'збережи нотатки'),
    ('Головна', 'відкрий головну'),
    ('Чат', 'відкрий чат'),
    ('Інструменти', 'відкрий інструменти'),
    ('Очистити чат', 'очисти чат'),
    ('Час і дата', 'котра година'),
    ('Журнал дій', 'відкрий лог'),
    ('Підказка', 'допомога'),
    ('ШІ (LM Studio)', '? Привіт, хто ти?'),
]

BG, PANEL, CARD, ACCENT, FG = '#0a1020', '#111e32', '#1a2a43', '#28baf4', '#edf6ff'
LIMIT = 500 * 1024**2
REPARSE = 0x400
BLOCKED = {
    'windows', 'program files', 'program files (x86)', 'programdata', 'appdata',
    '$recycle.bin', 'system volume information', 'windowsapps', '.git', '.venv', 'node_modules',
}
SYSTEM_DRIVE = os.getenv('SystemDrive', 'C:').upper()


def gb(n: int) -> str:
    return f'{n / 1024**3:.2f} ГБ'


def allowed_file(path: str) -> bool:
    """Лише звичайні файли в особистих папках, без symlink/reparse."""
    try:
        p = Path(path)
        st = p.lstat()
        if not p.is_file() or p.is_symlink() or (getattr(st, 'st_file_attributes', 0) & REPARSE):
            return False
        resolved = p.resolve(strict=True)
        if any(part.casefold() in BLOCKED for part in resolved.parts[:-1]):
            return False
        if resolved.suffix.lower() in {'.exe', '.dll', '.sys', '.msi', '.bat', '.cmd', '.ps1'}:
            return False
        home = Path.home()
        roots = [home / x for x in ('Downloads', 'Desktop', 'Documents', 'Pictures', 'Videos', 'Music')]
        return any(root.exists() and resolved.is_relative_to(root.resolve()) for root in roots)
    except (OSError, ValueError, RuntimeError):
        return False


class Jarvis(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title('JARVIS')
        self.geometry('1120x740')
        self.minsize(800, 570)
        self.configure(fg_color=BG)

        self.setup_theme()

        self.events: queue.Queue = queue.Queue()
        self.results: list[tuple[int, str]] = []
        self.busy = False
        self.cancel = threading.Event()
        self.timer_end: float | None = None
        self.pages: dict[str, ctk.CTkFrame] = {}
        self.nav: dict[str, ctk.CTkButton] = {}
        self.original_labels: dict[int, str] = {}

        try:
            saved_lang = json.loads(LANG_FILE.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            saved_lang = 'Українська'
        self.language = saved_lang if saved_lang in LANGS else 'Українська'

        self.make_ui()
        self.show('home')
        self.set_language(self.language)

        self.after(100, self.poll)
        self.after(1000, self.tick)
        self.after(80, self.animate_ring)
        self.after(1500, self.auto_refresh)

        self.say('JARVIS готовий. Напиши «допомога» або відкрий вкладку «Команди».')
        self.protocol('WM_DELETE_WINDOW', self.close)

    def setup_theme(self):
        style = ttk.Style(self)
        style.theme_use('clam')

        style.configure(
            'Treeview',
            background=PANEL,
            fieldbackground=PANEL,
            foreground=FG,
            bordercolor='#23395a',
            lightcolor='#23395a',
            darkcolor='#23395a',
            rowheight=30,
            font=('Segoe UI', 11),
        )
        style.configure(
            'Treeview.Heading',
            background=CARD,
            foreground=FG,
            bordercolor='#23395a',
            relief='flat',
            font=('Segoe UI', 11, 'bold'),
            padding=(8, 6),
        )
        style.map(
            'Treeview',
            background=[('selected', '#087db5')],
            foreground=[('selected', '#ffffff')],
        )
        style.map(
            'Treeview.Heading',
            background=[('active', '#243c60')],
        )

    def make_ui(self):
        side = ctk.CTkFrame(self, width=205, fg_color=PANEL, corner_radius=0)
        side.pack(side='left', fill='y')
        side.pack_propagate(False)

        self.make_ring(side)
        ctk.CTkLabel(side, text='JARVIS', font=('Segoe UI', 27, 'bold'), text_color=ACCENT).pack(pady=(5, 8))
        ctk.CTkLabel(side, text='PERSONAL ASSISTANT', text_color='#8da6c5').pack(pady=(0, 30))

        body = ctk.CTkFrame(self, fg_color=BG, corner_radius=0)
        body.pack(side='left', fill='both', expand=True)

        nav_items = [
            ('home', '⌂ Головна'),
            ('chat', '▣ Чат'),
            ('files', '▤ Файли'),
            ('monitor', '▥ Моніторинг'),
            ('tools', '✧ Інструменти'),
            ('commands', '☷ Команди'),
        ]
        for key, title in nav_items:
            btn = ctk.CTkButton(
                side, text=title, anchor='w', height=46,
                fg_color='transparent', hover_color=CARD,
                command=lambda k=key: self.show(k),
            )
            btn.pack(fill='x', padx=12, pady=4)
            self.nav[key] = btn
            self.pages[key] = ctk.CTkFrame(body, fg_color=BG, corner_radius=0)

        self.status = ctk.CTkLabel(side, text='● ГОТОВИЙ', text_color='#40d7a6')
        self.status.pack(side='bottom', pady=25)

        self.language_menu = ctk.CTkOptionMenu(side, values=LANGS, command=self.set_language, width=178)
        self.language_menu.set(self.language)
        self.language_menu.pack(side='bottom', pady=(0, 12))

        self.language_title = ctk.CTkLabel(side, text='🌐 Мова / Language', text_color='#b9c9dc')
        self.language_title.pack(side='bottom', pady=(0, 4))

        self.home_ui()
        self.chat_ui()
        self.files_ui()
        self.monitor_ui()
        self.tools_ui()
        self.commands_ui()

    def make_ring(self, parent):
        self.ring = tk.Canvas(parent, width=150, height=150, bg=PANEL, highlightthickness=0)
        self.ring.pack(pady=(20, 0))
        self.ring_items = []
        for pad, color, extent, speed in [(10, ACCENT, 130, 2), (25, '#a78bfa', 90, -3), (41, '#40d7a6', 210, 1)]:
            self.ring.create_oval(pad, pad, 150 - pad, 150 - pad, outline='#294563', width=3)
            item = self.ring.create_arc(
                pad, pad, 150 - pad, 150 - pad,
                start=0, extent=extent, style='arc', outline=color, width=4,
            )
            self.ring_items.append([item, 0, speed])
        self.ring.create_text(75, 75, text='J', font=('Segoe UI', 27, 'bold'), fill=FG)

    def animate_ring(self):
        try:
            for item in self.ring_items:
                item[1] = (item[1] + item[2]) % 360
                self.ring.itemconfigure(item[0], start=item[1])
            if self.winfo_exists():
                self.after(80, self.animate_ring)
        except tk.TclError:
            pass

    def heading(self, parent, title: str, subtitle: str):
        ctk.CTkLabel(parent, text=title, font=('Segoe UI', 27, 'bold'), text_color=FG).pack(anchor='w', padx=24, pady=(22, 2))
        ctk.CTkLabel(parent, text=subtitle, text_color='#a0b6cf').pack(anchor='w', padx=24, pady=(0, 16))

    def btn(self, parent, text: str, command):
        return ctk.CTkButton(parent, text=text, command=command, fg_color='#087db5', hover_color='#075b84', height=40)

    def set_language(self, language: str):
        if language not in LANGS:
            return
        self.language = language
        try:
            LANG_FILE.write_text(json.dumps(language, ensure_ascii=False), encoding='utf-8')
        except OSError:
            pass

        mapping = TRANSLATIONS.get(language, {})

        def walk(widget):
            for child in widget.winfo_children():
                if isinstance(child, (ctk.CTkLabel, ctk.CTkButton)):
                    wid = id(child)
                    if wid not in self.original_labels:
                        self.original_labels[wid] = child.cget('text')
                    text = self.original_labels[wid]
                    for uk, target in sorted(mapping.items(), key=lambda x: -len(x[0])):
                        text = text.replace(uk, target)
                    try:
                        child.configure(text=text)
                    except (ValueError, tk.TclError):
                        pass
                walk(child)

        walk(self)
        self.language_title.configure(text={
            'Українська': '🌐 Мова / Language',
            'English': '🌐 Language',
            'Polski': '🌐 Język',
            'Русский': '🌐 Язык',
        }[language])

    def show(self, name: str):
        for page in self.pages.values():
            page.pack_forget()
        self.pages[name].pack(fill='both', expand=True)
        for key, button in self.nav.items():
            button.configure(fg_color=CARD if key == name else 'transparent')

    def home_ui(self):
        p = self.pages['home']
        content = ctk.CTkScrollableFrame(p, fg_color=BG, corner_radius=0)
        content.pack(fill='both', expand=True, padx=12, pady=8)

        hero = ctk.CTkFrame(content, fg_color='#14253d', corner_radius=20, border_width=1, border_color='#294563')
        hero.pack(fill='x', padx=12, pady=(10, 14))
        ctk.CTkLabel(hero, text='СИСТЕМА  /  ОГЛЯД', font=('Segoe UI', 11, 'bold'), text_color='#53d4ff').pack(anchor='w', padx=24, pady=(18, 4))
        ctk.CTkLabel(hero, text='Вітаю, бос! 👋', font=('Segoe UI', 29, 'bold'), text_color=FG).pack(anchor='w', padx=24)
        ctk.CTkLabel(hero, text='JARVIS стежить за станом твого комп’ютера.', font=('Segoe UI', 13), text_color='#a9c2de').pack(anchor='w', padx=24, pady=(3, 16))

        row = ctk.CTkFrame(hero, fg_color='transparent')
        row.pack(fill='x', padx=24, pady=(0, 20))
        self.btn(row, '↻  Оновити показники', self.scan).pack(side='left', padx=(0, 10))
        self.btn(row, '▤  Знайти великі файли', lambda: (self.show('files'), self.search())).pack(side='left')

        section = ctk.CTkFrame(content, fg_color='transparent')
        section.pack(fill='x', padx=12, pady=(3, 3))
        ctk.CTkLabel(section, text='Показники системи', font=('Segoe UI', 20, 'bold'), text_color=FG).pack(side='left')
        ctk.CTkLabel(section, text='Автоматичне оновлення кожні 5 секунд', font=('Segoe UI', 11), text_color='#829bb9').pack(side='right')

        grid = ctk.CTkFrame(content, fg_color='transparent')
        grid.pack(fill='x', padx=5)
        self.meters = {}
        descriptors = [
            ('CPU', '⚙', '#38bdf8', 'Навантаження процесора'),
            ('RAM', '▥', '#b49bff', 'Використання пам’яті'),
            ('Диск C', '▣', '#40d6b2', 'Системний накопичувач'),
            ('Диск D', '▣', '#ffcb77', 'Додатковий накопичувач'),
        ]
        for i, (label, icon, color, detail) in enumerate(descriptors):
            grid.grid_columnconfigure(i % 2, weight=1, uniform='metrics')
            card = ctk.CTkFrame(grid, fg_color=CARD, corner_radius=17, border_width=1, border_color='#2a405e')
            card.grid(row=i // 2, column=i % 2, padx=7, pady=7, sticky='nsew')
            top = ctk.CTkFrame(card, fg_color='transparent')
            top.pack(fill='x', padx=20, pady=(16, 2))
            ctk.CTkLabel(top, text=icon, font=('Segoe UI', 19), text_color=color).pack(side='left', padx=(0, 9))
            ctk.CTkLabel(top, text=label, font=('Segoe UI', 15, 'bold'), text_color=FG).pack(side='left')
            val = ctk.CTkLabel(card, text='—', font=('Segoe UI', 32, 'bold'), text_color=FG)
            val.pack(anchor='w', padx=20, pady=(1, 0))
            ctk.CTkLabel(card, text=detail, font=('Segoe UI', 11), text_color='#9bb1ce').pack(anchor='w', padx=20, pady=(0, 11))
            bar = ctk.CTkProgressBar(card, height=9, corner_radius=5, fg_color='#30415b', progress_color=color)
            bar.pack(fill='x', padx=20, pady=(0, 19))
            bar.set(0)
            self.meters[label] = (val, bar)

        lower = ctk.CTkFrame(content, fg_color='transparent')
        lower.pack(fill='x', padx=12, pady=(12, 12))
        lower.grid_columnconfigure(0, weight=3)
        lower.grid_columnconfigure(1, weight=2)

        advice_card = ctk.CTkFrame(lower, fg_color=CARD, corner_radius=17, border_width=1, border_color='#2a405e')
        advice_card.grid(row=0, column=0, sticky='nsew', padx=(0, 7))
        ctk.CTkLabel(advice_card, text='✦  Рекомендації JARVIS', font=('Segoe UI', 16, 'bold'), text_color=FG).pack(anchor='w', padx=18, pady=(15, 7))
        self.advice = ctk.CTkLabel(advice_card, text='Перевір систему, щоб отримати рекомендації.', font=('Segoe UI', 12), wraplength=440, justify='left', text_color='#b9c9dc')
        self.advice.pack(anchor='w', padx=18, pady=(0, 18))

        actions = ctk.CTkFrame(lower, fg_color=CARD, corner_radius=17, border_width=1, border_color='#2a405e')
        actions.grid(row=0, column=1, sticky='nsew', padx=(7, 0))
        ctk.CTkLabel(actions, text='⚡  Швидкий доступ', font=('Segoe UI', 16, 'bold'), text_color=FG).pack(anchor='w', padx=18, pady=(15, 7))
        self.btn(actions, '▣  Відкрити чат', lambda: self.show('chat')).pack(fill='x', padx=18, pady=(0, 7))
        self.btn(actions, '✧  Інструменти', lambda: self.show('tools')).pack(fill='x', padx=18, pady=(0, 17))

    def chat_ui(self):
        p = self.pages['chat']
        self.heading(p, 'Чат JARVIS', 'Локальні команди та необов’язковий ШІ через LM Studio')
        self.chat = ctk.CTkTextbox(p, fg_color=PANEL, text_color=FG, font=('Segoe UI', 13), wrap='word')
        self.chat.pack(fill='both', expand=True, padx=24, pady=6)
        self.chat.configure(state='disabled')

        row = ctk.CTkFrame(p, fg_color='transparent')
        row.pack(fill='x', padx=24, pady=18)
        self.entry = ctk.CTkEntry(row, placeholder_text='Напиши команду...', height=42)
        self.entry.pack(side='left', fill='x', expand=True, padx=(0, 8))
        self.entry.bind('<Return>', lambda _e: self.command())
        self.btn(row, 'Надіслати', self.command).pack(side='right')

    def files_ui(self):
        p = self.pages['files']
        self.heading(p, 'Великі файли', f'Пошук на {SYSTEM_DRIVE}; видалення лише обраного особистого файлу після підтвердження')
        row = ctk.CTkFrame(p, fg_color='transparent')
        row.pack(fill='x', padx=24, pady=5)
        self.btn(row, '🔍 Знайти понад 500 МБ', self.search).pack(side='left', padx=(0, 8))
        self.btn(row, 'Зупинити', self.cancel.set).pack(side='left', padx=(0, 8))
        self.btn(row, '🗑 У кошик', self.trash).pack(side='left')

        self.file_status = ctk.CTkLabel(p, text='Пошук ще не запускався', text_color='#b9c9dc')
        self.file_status.pack(anchor='w', padx=24, pady=8)

        wrap = ctk.CTkFrame(p, fg_color=PANEL, corner_radius=12, border_width=1, border_color='#23395a')
        wrap.pack(fill='both', expand=True, padx=24, pady=(0, 18))
        self.tree = ttk.Treeview(wrap, columns=('size', 'permission', 'path'), show='headings', selectmode='browse')
        for key, label, width in [('size', 'Розмір', 110), ('permission', 'Дія', 110), ('path', 'Шлях', 540)]:
            self.tree.heading(key, text=label)
            self.tree.column(key, width=width, stretch=(key == 'path'))
        self.tree.pack(side='left', fill='both', expand=True, padx=(4, 0), pady=4)
        sb = ctk.CTkScrollbar(wrap, command=self.tree.yview)
        sb.pack(side='right', fill='y', padx=(0, 4), pady=4)
        self.tree.configure(yscrollcommand=sb.set)

    def monitor_ui(self):
        p = self.pages['monitor']
        self.heading(p, 'Моніторинг процесів', 'Програми, що використовують найбільше оперативної пам’яті')
        self.btn(p, '↻ Оновити список', self.refresh_processes).pack(anchor='w', padx=24, pady=(0, 12))

        wrap = ctk.CTkFrame(p, fg_color=PANEL, corner_radius=12, border_width=1, border_color='#23395a')
        wrap.pack(fill='both', expand=True, padx=24, pady=(0, 18))
        self.process_tree = ttk.Treeview(wrap, columns=('pid', 'memory', 'name'), show='headings')
        for key, label, width in [('pid', 'PID', 95), ('memory', 'RAM', 130), ('name', 'Процес', 420)]:
            self.process_tree.heading(key, text=label)
            self.process_tree.column(key, width=width, stretch=(key == 'name'))
        self.process_tree.pack(side='left', fill='both', expand=True, padx=(4, 0), pady=4)
        sb = ctk.CTkScrollbar(wrap, command=self.process_tree.yview)
        sb.pack(side='right', fill='y', padx=(0, 4), pady=4)
        self.process_tree.configure(yscrollcommand=sb.set)

    def tools_ui(self):
        p = self.pages['tools']
        self.heading(p, 'Інструменти', 'Таймер і нотатки')

        row = ctk.CTkFrame(p, fg_color=CARD)
        row.pack(fill='x', padx=24, pady=8)
        ctk.CTkLabel(row, text='Таймер (хвилини):').pack(side='left', padx=12)
        self.minutes = ctk.CTkEntry(row, width=85)
        self.minutes.insert(0, '5')
        self.minutes.pack(side='left', padx=8, pady=14)
        self.btn(row, 'Старт', self.start_timer).pack(side='left', padx=8)
        self.btn(row, 'Стоп', self.stop_timer).pack(side='left', padx=8)

        self.timer_label = ctk.CTkLabel(p, text='Таймер не запущено', text_color=ACCENT)
        self.timer_label.pack(anchor='w', padx=30, pady=8)

        ctk.CTkLabel(p, text='Нотатки', font=('Segoe UI', 17, 'bold')).pack(anchor='w', padx=24, pady=(20, 5))
        self.notes = ctk.CTkTextbox(p, fg_color=PANEL, height=190)
        self.notes.pack(fill='both', expand=True, padx=24, pady=6)
        if NOTES.exists():
            try:
                self.notes.insert('1.0', NOTES.read_text(encoding='utf-8'))
            except OSError:
                pass
        self.btn(p, 'Зберегти нотатки', self.save_notes).pack(anchor='e', padx=24, pady=14)

    def commands_ui(self):
        p = self.pages['commands']
        self.heading(p, 'Довідник команд', 'Подвійний клік вставляє команду в чат')
        wrap = ctk.CTkFrame(p, fg_color=PANEL, corner_radius=12, border_width=1, border_color='#23395a')
        wrap.pack(fill='both', expand=True, padx=24, pady=12)
        self.command_table = ttk.Treeview(wrap, columns=('action', 'phrase'), show='headings')
        self.command_table.heading('action', text='Функція')
        self.command_table.heading('phrase', text='Команда')
        self.command_table.column('action', width=210)
        self.command_table.column('phrase', width=420)
        for item in COMMAND_BOOK:
            self.command_table.insert('', 'end', values=item)
        self.command_table.pack(side='left', fill='both', expand=True, padx=(4, 0), pady=4)
        sb = ctk.CTkScrollbar(wrap, command=self.command_table.yview)
        sb.pack(side='right', fill='y', padx=(0, 4), pady=4)
        self.command_table.configure(yscrollcommand=sb.set)
        self.command_table.bind('<Double-1>', lambda _e: self.insert_command())
        self.btn(p, 'Вставити в чат', self.insert_command).pack(anchor='w', padx=24, pady=12)

    def insert_command(self):
        selection = self.command_table.selection()
        if not selection:
            return
        phrase = self.command_table.item(selection[0], 'values')[1]
        self.show('chat')
        self.entry.delete(0, 'end')
        self.entry.insert(0, phrase)
        self.entry.focus_set()

    def say(self, text: str):
        self.chat.configure(state='normal')
        self.chat.insert('end', f'JARVIS: {text}\n\n')
        self.chat.see('end')
        self.chat.configure(state='disabled')

    def clear_chat(self):
        self.chat.configure(state='normal')
        self.chat.delete('1.0', 'end')
        self.chat.configure(state='disabled')
        self.say('Чат очищено.')

    def action_log(self, text: str):
        try:
            with LOG.open('a', encoding='utf-8') as f:
                f.write(f'{datetime.now():%Y-%m-%d %H:%M:%S} {text}\n')
        except OSError:
            pass

    def set_busy(self, value: bool):
        self.busy = value
        self.status.configure(text='● ПРАЦЮЮ' if value else '● ГОТОВИЙ')

    def auto_refresh(self):
        try:
            if self.winfo_exists():
                if not self.busy:
                    self.scan()
                self.after(5000, self.auto_refresh)
        except tk.TclError:
            pass

    def scan(self):
        if self.busy:
            return
        self.set_busy(True)
        threading.Thread(target=self.scan_worker, daemon=True).start()

    def scan_worker(self):
        try:
            data = {
                'CPU': psutil.cpu_percent(interval=1),
                'RAM': psutil.virtual_memory().percent,
            }
            for drive in ('C', 'D'):
                try:
                    usage = psutil.disk_usage(drive + ':\\')
                    data['Диск ' + drive] = usage.percent
                    data['free_' + drive] = gb(usage.free)
                except OSError:
                    data['Диск ' + drive] = None
            self.events.put(('scan', data))
        except Exception as e:
            self.events.put(('error', str(e)))

    def refresh_processes(self):
        if self.busy:
            return
        self.set_busy(True)
        threading.Thread(target=self.process_worker, daemon=True).start()

    def process_worker(self):
        items = []
        try:
            for proc in psutil.process_iter(['pid', 'name', 'memory_info']):
                try:
                    info = proc.info
                    if info['memory_info']:
                        items.append((info['memory_info'].rss, info['pid'], info['name'] or 'Невідомо'))
                except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
                    continue
            self.events.put(('processes', sorted(items, reverse=True)[:30]))
        except Exception as e:
            self.events.put(('error', str(e)))

    def search(self):
        if self.busy:
            return
        self.cancel.clear()
        self.results.clear()
        for item in self.tree.get_children():
            self.tree.delete(item)
        self.set_busy(True)
        self.file_status.configure(text=f'Пошук на {SYSTEM_DRIVE}...')
        threading.Thread(target=self.search_worker, daemon=True).start()

    def search_worker(self):
        top: list[tuple[int, str]] = []
        checked = 0
        root_drive = SYSTEM_DRIVE + '\\'
        try:
            for root, dirs, names in os.walk(root_drive, topdown=True, followlinks=False):
                if self.cancel.is_set():
                    break
                filtered = []
                for d in dirs:
                    if d.casefold() in BLOCKED:
                        continue
                    path = os.path.join(root, d)
                    try:
                        st = os.lstat(path)
                        if not os.path.islink(path) and not (getattr(st, 'st_file_attributes', 0) & REPARSE):
                            filtered.append(d)
                    except OSError:
                        pass
                dirs[:] = filtered

                for name in names:
                    if self.cancel.is_set():
                        break
                    path = os.path.join(root, name)
                    try:
                        st = os.lstat(path)
                        checked += 1
                        if (
                            not os.path.islink(path)
                            and not (getattr(st, 'st_file_attributes', 0) & REPARSE)
                            and st.st_size >= LIMIT
                        ):
                            item = (st.st_size, path)
                            if len(top) < 100:
                                heapq.heappush(top, item)
                            elif item[0] > top[0][0]:
                                heapq.heapreplace(top, item)
                    except OSError:
                        pass
            self.events.put(('files', (sorted(top, reverse=True), checked, self.cancel.is_set())))
        except Exception as e:
            self.events.put(('error', str(e)))

    def trash(self):
        if self.busy:
            return
        sel = self.tree.selection()
        if not sel:
            messagebox.showinfo('JARVIS', 'Вибери файл зі списку.')
            return
        values = self.tree.item(sel[0], 'values')
        if len(values) < 3:
            return
        path = values[2]
        match = next(((sz, p) for sz, p in self.results if p == path), None)
        if not match:
            messagebox.showwarning('JARVIS', 'Файл не знайдено в поточному списку. Повтори пошук.')
            return
        size, _ = match
        if not allowed_file(path):
            messagebox.showwarning('Захист', 'Дозволено лише звичайні особисті файли з локальних папок. Системні та OneDrive-файли не чіпаємо.')
            return
        prompt = f'Перемістити в кошик?\n\n{path}\n{gb(size)}\n\nПеревір, чи файл не потрібен.'
        if not messagebox.askyesno('Підтвердження', prompt, default='no'):
            return
        try:
            st = os.lstat(path)
            if st.st_size != size or not allowed_file(path):
                messagebox.showwarning('JARVIS', 'Файл змінився. Повтори пошук.')
                return
            send2trash(path)
            self.action_log('TRASH ' + path)
            self.say('Переміщено в кошик: ' + path)
            self.results = [(sz, p) for sz, p in self.results if p != path]
            self.show_files()
        except Exception as e:
            messagebox.showerror('Помилка', str(e))

    def show_files(self):
        for item in self.tree.get_children():
            self.tree.delete(item)
        for i, (size, path) in enumerate(self.results):
            status = 'Дозволено' if allowed_file(path) else 'Захищено'
            self.tree.insert('', 'end', iid=str(i), values=(gb(size), status, path))

    def command(self):
        text = self.entry.get().strip()
        if not text:
            return
        self.entry.delete(0, 'end')
        self.chat.configure(state='normal')
        self.chat.insert('end', 'ТИ: ' + text + '\n')
        self.chat.configure(state='disabled')

        cmd = text.lower()
        if cmd.startswith('?'):
            self.ask_ai(text[1:].strip())
        elif any(x in cmd for x in ('скануй', 'перевір пк', 'стан пк', 'статус пк', 'scan', 'check pc', 'sprawdź komputer', 'сканируй', 'проверь пк')):
            self.show('home')
            self.scan()
            self.say('Запускаю діагностику системи.')
        elif any(x in cmd for x in ('вільне місце', 'диски', 'пам’ять', 'free space', 'disks')):
            parts = []
            ram = psutil.virtual_memory()
            parts.append(f'RAM вільно: {gb(ram.available)} з {gb(ram.total)}')
            for drive in ('C', 'D'):
                try:
                    u = psutil.disk_usage(drive + ':\\')
                    parts.append(f'Диск {drive}: вільно {gb(u.free)} з {gb(u.total)}')
                except OSError:
                    pass
            self.say(' | '.join(parts))
        elif any(x in cmd for x in ('стоп пошук', 'зупини пошук', 'cancel search')):
            self.cancel.set()
            self.say('Надсилаю сигнал зупинки пошуку файлів.')
        elif any(x in cmd for x in ('знайди', 'великі файли', 'find files', 'large files', 'znajdź', 'duże pliki', 'найди', 'большие файлы')):
            self.show('files')
            self.search()
        elif any(x in cmd for x in ('процеси', 'моніторинг', 'processes', 'process', 'procesy', 'процессы')):
            self.show('monitor')
            self.refresh_processes()
        elif any(x in cmd for x in ('видали', 'очисти пк', 'кошик', 'delete', 'clean', 'trash', 'usuń', 'wyczyść', 'удали', 'очисти')):
            self.show('files')
            self.say('Обери файл і натисни «У кошик». Автоматично нічого не видаляю.')
        elif any(x in cmd for x in ('стоп таймер', 'зупини таймер', 'stop timer')):
            self.stop_timer()
            self.say('Таймер зупинено.')
        elif 'таймер' in cmd:
            m = re.search(r'(\d+(?:[.,]\d+)?)', cmd)
            if m:
                self.minutes.delete(0, 'end')
                self.minutes.insert(0, m.group(1))
                self.start_timer()
            else:
                self.show('tools')
        elif any(x in cmd for x in ('збережи нотат', 'save notes')):
            self.save_notes()
        elif 'нотатк' in cmd:
            self.show('tools')
        elif 'головн' in cmd or 'home' in cmd:
            self.show('home')
        elif 'інструмент' in cmd or 'tools' in cmd:
            self.show('tools')
        elif any(x in cmd for x in ('очисти чат', 'clear chat')):
            self.clear_chat()
        elif 'чат' in cmd or 'chat' in cmd:
            self.show('chat')
        elif any(x in cmd for x in ('година', 'час', 'дата', 'time', 'date')):
            self.say(f'Поточний час: {datetime.now():%d.%m.%Y %H:%M:%S}.')
        elif any(x in cmd for x in ('лог', 'журнал', 'log')):
            if LOG.exists():
                lines = LOG.read_text(encoding='utf-8').splitlines()[-10:]
                self.say('Останні записи журналу:\n' + '\n'.join(lines))
            else:
                self.say('Журнал дій ще порожній.')
        elif any(x in cmd for x in ('допомога', 'команди', 'help', 'commands', 'pomoc', 'polecenia', 'помощь', 'команды')):
            self.show('commands')
        elif any(x in cmd for x in ('привіт', 'hello', 'cześć', 'привет')):
            self.say('Привіт! Я готовий допомагати.')
        else:
            self.say('Цю команду ще не знаю. Для запитання локальній ШІ-моделі почни повідомлення з «?.»')

    def ask_ai(self, question: str):
        if not question:
            return
        self.say('Надсилаю запит локальному LM Studio...')
        threading.Thread(target=self.ai_worker, args=(question,), daemon=True).start()

    def ai_worker(self, question: str):
        try:
            base = 'http://127.0.0.1:1234/v1'
            with urllib.request.urlopen(base + '/models', timeout=5) as r:
                models = json.load(r).get('data', [])
            if not models:
                raise RuntimeError('У LM Studio не завантажено модель.')
            body = json.dumps({
                'model': models[0]['id'],
                'messages': [
                    {'role': 'system', 'content': 'Ти JARVIS, локальний помічник. Відповідай українською. Не стверджуй, що виконав дії на ПК.'},
                    {'role': 'user', 'content': question},
                ],
                'stream': False,
            }, ensure_ascii=False).encode('utf-8')
            req = urllib.request.Request(
                base + '/chat/completions',
                data=body,
                headers={'Content-Type': 'application/json'},
                method='POST',
            )
            with urllib.request.urlopen(req, timeout=120) as r:
                answer = json.load(r)['choices'][0]['message']['content']
            self.events.put(('ai', str(answer)))
        except Exception as e:
            self.events.put(('ai', 'Не вдалося підключити ШІ. Запусти LM Studio, завантаж модель та ввімкни Local Server. Деталі: ' + str(e)))

    def start_timer(self):
        try:
            minutes = float(self.minutes.get().replace(',', '.'))
            if not 0 < minutes <= 1440:
                raise ValueError
        except ValueError:
            messagebox.showwarning('Таймер', 'Введи число хвилин від 0 до 1440.')
            return
        self.timer_end = time.monotonic() + minutes * 60
        self.timer_label.configure(text='Таймер запущено')
        self.action_log(f'TIMER {minutes} min')

    def stop_timer(self):
        self.timer_end = None
        self.timer_label.configure(text='Таймер зупинено')

    def save_notes(self):
        try:
            NOTES.write_text(self.notes.get('1.0', 'end-1c'), encoding='utf-8')
            self.action_log('NOTES SAVED')
            self.say('Нотатки збережено.')
        except OSError as e:
            messagebox.showerror('Нотатки', str(e))

    def tick(self):
        if self.timer_end is not None:
            remain = max(0, int(self.timer_end - time.monotonic()))
            mins, secs = divmod(remain, 60)
            self.timer_label.configure(text=f'Залишилось: {mins:02d}:{secs:02d}')
            if remain == 0:
                self.timer_end = None
                self.say('Час таймера вийшов!')
                messagebox.showinfo('JARVIS', 'Таймер завершено.')
        try:
            if self.winfo_exists():
                self.after(1000, self.tick)
        except tk.TclError:
            pass

    def poll(self):
        try:
            while True:
                kind, payload = self.events.get_nowait()
                if kind == 'scan':
                    for key in ('CPU', 'RAM', 'Диск C', 'Диск D'):
                        val_lbl, bar = self.meters[key]
                        val = payload.get(key)
                        if val is None:
                            val_lbl.configure(text='N/A')
                            bar.set(0)
                        else:
                            val_lbl.configure(text=f'{val:.0f}%')
                            bar.set(min(max(val / 100, 0), 1))
                    cpu = payload.get('CPU', 0)
                    ram = payload.get('RAM', 0)
                    tips = []
                    if cpu > 85:
                        tips.append('Високе навантаження CPU — перевір вкладку «Моніторинг».')
                    if ram > 85:
                        tips.append('Майже вся RAM зайнята — закрий зайві вкладки або програми.')
                    if not tips:
                        tips.append('Система працює стабільно.')
                    self.advice.configure(text=' '.join(tips))
                    self.set_busy(False)
                elif kind == 'files':
                    files, checked, stopped = payload
                    self.results = files
                    self.show_files()
                    state = 'Зупинено' if stopped else 'Готово'
                    self.file_status.configure(text=f'{state}. Перевірено файлів: {checked}, знайдено: {len(files)}')
                    self.set_busy(False)
                elif kind == 'processes':
                    for item in self.process_tree.get_children():
                        self.process_tree.delete(item)
                    for rss, pid, name in payload:
                        self.process_tree.insert('', 'end', values=(pid, gb(rss), name))
                    self.set_busy(False)
                elif kind == 'ai':
                    self.say(payload)
                elif kind == 'error':
                    self.set_busy(False)
                    messagebox.showerror('JARVIS', payload)
        except queue.Empty:
            pass
        try:
            if self.winfo_exists():
                self.after(100, self.poll)
        except tk.TclError:
            pass

    def close(self):
        self.cancel.set()
        self.destroy()


if __name__ == '__main__':
    Jarvis().mainloop()
