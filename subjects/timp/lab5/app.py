"""Настольное приложение для демонстрации шифров перестановки."""

import tkinter as tk
from pathlib import Path
from tkinter import filedialog, font, ttk
from typing import Callable, NamedTuple, Union

from ciphers import parse_columns, parse_permutation, transform


class Algorithm(NamedTuple):
    code: str
    key_label: str
    default_key: str
    parse: Callable[[str], Union[int, list[int]]]


ALGORITHMS = {
    "Фиксированная перестановка": Algorithm("fixed", "Ключ перестановки (2–12 позиций)", "3 1 4 2", parse_permutation),
    "Простая табличная перестановка": Algorithm("table", "Число столбцов (2–50)", "5", parse_columns),
}
EXAMPLES = (
    ("Четыре разные буквы", "АБВАБГВААБ"),
    ("Без повторов", "ABCDEFGHIKLMN"),
    ("Фраза на русском", "Съешь ещё этих мягких булок."),
    ("Два языка и эмодзи", "Ёж 🦔 / Fox 15\nСтарт → Go!"),
)
MAX_SYMBOLS = 200_000
MAX_FILE_BYTES = MAX_SYMBOLS * 4
TXT_FILES = (("Текстовые файлы", "*.txt"), ("Все файлы", "*"))


def replace_text(widget, text):
    widget.delete("1.0", "end")
    if "\0" in text:
        # Старые версии Tk обрезают обычный аргумент insert по первому NUL.
        insert_bytes = (("widget", "data"), "$widget insert 1.0 [encoding convertfrom utf-8 $data]")
        widget.tk.call("apply", insert_bytes, str(widget), text.encode("utf-8"))
    else:
        widget.insert("1.0", text)
    widget.edit_modified(False)


class CipherApp:
    def __init__(self, root):
        self.root = root
        root.title("Шифры перестановки — ТИМП")
        root.geometry("960x642")
        root.minsize(820, 600)
        root.columnconfigure(0, weight=1)
        root.rowconfigure(0, weight=1)

        ttk.Style(root).configure("Treeview", rowheight=23, font="TkFixedFont")
        self.title_font = font.nametofont("TkDefaultFont").copy()
        self.title_font.configure(size=22, weight="bold")

        body = ttk.Frame(root, padding=(22, 16))
        body.grid(sticky="nsew")
        body.columnconfigure(0, weight=1)
        body.rowconfigure(3, weight=1)
        ttk.Label(body, text="Шифры перестановки", font=self.title_font).grid(row=0, sticky="w")
        ttk.Label(body, text="ТИМП · Лабораторная работа № 5 · Вариант 6").grid(
            row=1, sticky="w", pady=(2, 14))

        settings = ttk.Frame(body)
        settings.grid(row=2, sticky="ew", pady=(0, 12))
        settings.columnconfigure(0, weight=1)
        settings.columnconfigure(1, weight=1)
        ttk.Label(settings, text="Алгоритм").grid(row=0, column=0, sticky="w")
        self.algorithm = ttk.Combobox(settings, values=tuple(ALGORITHMS), state="readonly", width=33)
        self.algorithm.grid(row=1, column=0, sticky="ew", padx=(0, 12), pady=(3, 10))
        self.algorithm.current(0)
        self.algorithm.bind("<<ComboboxSelected>>", self.change_algorithm)
        self.key_label = ttk.Label(settings)
        self.key_label.grid(row=0, column=1, sticky="w")
        self.key = tk.StringVar(root)
        self.key_field = ttk.Entry(settings, textvariable=self.key, width=22)
        self.key_field.grid(row=1, column=1, sticky="ew", padx=(0, 12), pady=(3, 10))
        ttk.Label(settings, text="Встроенный пример").grid(row=0, column=2, sticky="w")
        self.example = ttk.Combobox(settings, state="readonly", width=27,
                                    values=tuple(f"{name} · {len(text)}" for name, text in EXAMPLES))
        self.example.grid(row=1, column=2, sticky="ew", pady=(3, 10))
        self.example.bind("<<ComboboxSelected>>", lambda event: self.load_example(self.example.current()))

        modes = ttk.Frame(settings)
        modes.grid(row=2, column=0, columnspan=3, sticky="w")
        self.mode = tk.StringVar(root, "encrypt")
        ttk.Radiobutton(modes, text="Шифрование", variable=self.mode, value="encrypt",
                        command=self.change_mode).pack(side="left", padx=(0, 14))
        ttk.Radiobutton(modes, text="Дешифрование", variable=self.mode, value="decrypt",
                        command=self.change_mode).pack(side="left")

        editors = ttk.Frame(body)
        editors.grid(row=3, sticky="nsew")
        editors.columnconfigure((0, 1), weight=1, uniform="editors")
        editors.rowconfigure(0, weight=1)
        self.source_panel, self.source, self.source_count, self.open_button = self.editor(
            editors, 0, "Открыть TXT…", self.open_file)
        self.output_panel, self.output, self.output_count, self.save_button = self.editor(
            editors, 1, "Сохранить TXT…", self.save_file, readonly=True)
        self.source.bind("<<Modified>>", self.source_changed)

        actions = ttk.Frame(body)
        actions.grid(row=4, sticky="ew", pady=(9, 0))
        self.run_button = ttk.Button(actions, command=self.run, width=15)
        self.run_button.pack(side="left", padx=(0, 8))
        self.reverse_button = ttk.Button(actions, text="Проверить обратный ход", command=self.reverse)
        self.reverse_button.pack(side="left")
        self.status = ttk.Label(body)
        self.status.grid(row=5, sticky="ew", pady=(5, 8))

        self.preview = ttk.LabelFrame(body, text="Схема перестановки", padding=(8, 4))
        self.preview.grid(row=6, sticky="ew")
        self.preview.columnconfigure(0, weight=1)
        self.preview_hint = ttk.Label(self.preview, wraplength=745)
        self.preview_hint.grid(row=0, sticky="w", pady=(0, 5))
        self.preview_grid = ttk.Treeview(self.preview, show="headings", selectmode="none", takefocus=False)
        self.preview_grid.grid(row=1, sticky="ew")
        scroll = ttk.Scrollbar(self.preview, orient="horizontal", command=self.preview_grid.xview)
        scroll.grid(row=2, sticky="ew")
        self.preview_grid.configure(xscrollcommand=scroll.set)

        self.key.trace_add("write", self.key_changed)
        self.update_mode()
        self.change_algorithm()
        self.load_example(0)

    def editor(self, parent, column, button_text, command, readonly=False):
        panel = ttk.LabelFrame(parent, padding=8)
        panel.grid(row=0, column=column, sticky="nsew", padx=((0, 6) if column == 0 else (6, 0)))
        panel.columnconfigure(0, weight=1)
        panel.rowconfigure(0, weight=1)
        text = tk.Text(panel, width=25, height=6, wrap="none", undo=not readonly,
                       font="TkFixedFont", padx=8, pady=6)
        text.grid(row=0, columnspan=2, sticky="nsew")
        vertical = ttk.Scrollbar(panel, orient="vertical", command=text.yview)
        vertical.grid(row=0, column=2, sticky="ns")
        horizontal = ttk.Scrollbar(panel, orient="horizontal", command=text.xview)
        horizontal.grid(row=1, columnspan=2, sticky="ew")
        text.configure(yscrollcommand=vertical.set, xscrollcommand=horizontal.set)
        if readonly:
            text.configure(state="disabled")
        button = ttk.Button(panel, text=button_text, command=command)
        button.grid(row=2, column=0, sticky="w", pady=(6, 0))
        counter = ttk.Label(panel)
        counter.grid(row=2, column=1, sticky="e", pady=(6, 0))
        return panel, text, counter, button

    def show_status(self, message="", error=False):
        self.status.configure(text=f"Ошибка. {message}" if error else message)

    def set_result(self, value):
        self.result = value
        self.output.configure(state="normal")
        replace_text(self.output, value)
        self.output.configure(state="disabled")
        self.output_count.configure(text=f"{len(value)} симв.")
        state = "normal" if value else "disabled"
        self.save_button.configure(state=state)
        self.reverse_button.configure(state=state)

    def clear_result(self):
        self.set_result("")
        self.preview.grid_remove()
        self.show_status()

    def source_changed(self, event):
        if self.source.edit_modified():
            self.source.edit_modified(False)
            self.source_count.configure(text=f"{len(self.source.get('1.0', 'end-1c'))} симв.")
            self.example.set("")
            self.clear_result()

    def key_changed(self, *_):
        self.example.set("")
        self.clear_result()

    def set_source(self, text):
        replace_text(self.source, text)
        self.source.edit_reset()
        self.source_count.configure(text=f"{len(text)} симв.")
        self.example.set("")
        self.clear_result()

    def change_algorithm(self, event=None):
        example = self.example.current()
        algorithm = ALGORITHMS[self.algorithm.get()]
        self.key_label.configure(text=algorithm.key_label)
        if example >= 0:
            self.load_example(example)
        else:
            self.key.set(algorithm.default_key)

    def update_mode(self):
        encrypting = self.mode.get() == "encrypt"
        self.source_panel.configure(text="Исходный текст" if encrypting else "Шифротекст")
        self.output_panel.configure(text="Шифротекст" if encrypting else "Расшифрованный текст")
        self.run_button.configure(text="Зашифровать" if encrypting else "Расшифровать")

    def change_mode(self):
        self.update_mode()
        example = self.example.current()
        if example >= 0:
            self.load_example(example)
        else:
            self.clear_result()

    def load_example(self, index):
        algorithm = ALGORITHMS[self.algorithm.get()]
        self.key.set(algorithm.default_key)
        text = EXAMPLES[index][1]
        if self.mode.get() == "decrypt":
            text = transform(text, algorithm.code, algorithm.parse(algorithm.default_key), "encrypt")
        self.set_source(text)
        self.example.current(index)

    def draw_preview(self, plain, algorithm, key):
        if algorithm == "fixed":
            width = len(key)
            order = " → ".join(str(position + 1) for position in key)
            description = f"Блоки открытого текста. Порядок чтения {order}."
        else:
            width = key
            description = "Открытый текст записан по строкам. Чтение идёт по столбцам слева направо."
        rows = (len(plain) + width - 1) // width
        shown = min(rows, 6)
        if shown < rows:
            description += f" Видно {shown} из {rows} строк."
        self.preview_hint.configure(text=description + " ␣ пробел, ↵ LF, ␍ CR, ⇥ табуляция.")

        grid = self.preview_grid
        grid.delete(*grid.get_children())
        grid.configure(columns=tuple(f"c{number}" for number in range(1, width + 1)), height=shown)
        for number, column in enumerate(grid["columns"], start=1):
            grid.heading(column, text=number, anchor="center")
            grid.column(column, width=35, minwidth=35, stretch=False, anchor="center")
        markers = {" ": "␣", "\n": "↵", "\r": "␍", "\t": "⇥", "\0": "␀"}
        for offset in range(0, shown * width, width):
            grid.insert("", "end", values=tuple(markers.get(char, char) for char in plain[offset:offset + width]))
        grid.xview_moveto(0)
        self.preview.grid()

    def run(self):
        self.clear_result()
        text = self.source.get("1.0", "end-1c")
        if not 1 <= len(text) <= MAX_SYMBOLS:
            self.show_status("Введите от 1 до 200 000 символов.", error=True)
            self.source.focus_set()
            return
        algorithm = ALGORITHMS[self.algorithm.get()]
        try:
            key = algorithm.parse(self.key.get())
        except ValueError as error:
            self.show_status(str(error), error=True)
            self.key_field.focus_set()
            return
        mode = self.mode.get()
        encrypting = mode == "encrypt"
        result = transform(text, algorithm.code, key, mode)
        self.set_result(result)
        self.draw_preview(text if encrypting else result, algorithm.code, key)
        self.show_status("Текст зашифрован." if encrypting else "Текст расшифрован.")

    def reverse(self):
        self.mode.set("decrypt" if self.mode.get() == "encrypt" else "encrypt")
        self.update_mode()
        self.set_source(self.result)
        self.run()

    def open_file(self):
        name = filedialog.askopenfilename(parent=self.root, title="Открыть текст UTF-8", filetypes=TXT_FILES)
        if not name:
            return
        path = Path(name)
        try:
            with path.open("rb") as stream:
                data = stream.read(MAX_FILE_BYTES + 1)
            if len(data) > MAX_FILE_BYTES:
                self.show_status("Размер файла не должен превышать 800 000 байт.", error=True)
                return
            text = data.decode("utf-8")
        except (OSError, UnicodeError):
            self.show_status("Не удалось прочитать файл. Выберите текстовый файл в UTF-8.", error=True)
            return
        if not 1 <= len(text) <= MAX_SYMBOLS:
            self.show_status("В файле должно быть от 1 до 200 000 символов.", error=True)
            return
        self.set_source(text)
        self.show_status(f"Файл «{path.name}» открыт.")

    def save_file(self):
        default = "ciphertext.txt" if self.mode.get() == "encrypt" else "plaintext.txt"
        name = filedialog.asksaveasfilename(parent=self.root, title="Сохранить результат",
                                            filetypes=TXT_FILES, defaultextension=".txt", initialfile=default)
        if not name:
            return
        path = Path(name)
        try:
            path.write_bytes(self.result.encode("utf-8"))
        except OSError:
            self.show_status("Не удалось сохранить файл. Проверьте путь и права записи.", error=True)
            return
        self.show_status(f"Файл «{path.name}» сохранён.")


def main():
    if tk.TkVersion < 8.6:
        raise SystemExit("Для запуска нужен Tkinter с Tcl/Tk 8.6 или новее.")
    root = tk.Tk()
    CipherApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
