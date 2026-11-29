"""Reverse chord finder tab with selectable playable voicings."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Callable, Sequence

from PIL import ImageTk

from chord_finder import Voicing, find_voicings
from chord_tool import load_chord_templates, spell_chord_pitch
from chord_view import fit_chord_board
from scale_tool import (
    BACKGROUND, FLAT_NAMES, MUTED, ROOTS, SHARP_NAMES, TEXT, TUNINGS,
    make_marker_bitmap, parse_note,
)


QUALITY_NAMES = {"": "Major", "m": "Minor", "5": "Power chord", "dim": "Diminished", "aug": "Augmented"}


class ChordFinderTool(ttk.Frame):
    def __init__(self, parent: tk.Misc) -> None:
        super().__init__(parent, padding=10)
        self.templates = load_chord_templates()
        self.tuning = list(TUNINGS["Standard"])
        self.preset_name = "Standard"
        self.root_name = "C"
        self.symbol = ""
        self.strings_var = tk.StringVar(value="6")
        self.frets_var = tk.StringVar(value="15")
        self.visible_frets = 15
        self.voicings: tuple[Voicing, ...] = ()
        self.selected_index = 0
        self.marker_images: dict[tuple[str, int], ImageTk.PhotoImage] = {}
        self._pending_count_job: str | None = None
        self._syncing_count = False

        controls = ttk.Frame(self)
        controls.pack(fill="x", pady=(0, 8))
        controls.columnconfigure(3, weight=1)
        tuning_group = self._group(controls, 0, "Tuning")
        strings_group = self._group(controls, 1, "Strings")
        root_group = self._group(controls, 2, "Root")
        quality_group = self._group(controls, 3, "Chord")
        frets_group = self._group(controls, 4, "Frets")
        self.preset_button = self._select_button(tuning_group, "Standard", 18)
        self.preset_button.configure(command=lambda: self._popup(
            self.preset_button, tuple(TUNINGS), self._choose_preset, self.preset_name))
        self.strings_entry = self._number_entry(strings_group, self.strings_var, 3)
        self.root_button = self._select_button(root_group, "C", 5)
        self.root_button.configure(command=lambda: self._popup(
            self.root_button, ROOTS, self._choose_root, self.root_name))
        self.quality_button = self._select_button(quality_group, "Major", 20)
        self.quality_button.configure(command=self._popup_qualities)
        self.frets_entry = self._number_entry(frets_group, self.frets_var, 3)

        self.strings_var.trace_add("write", self._count_edited)
        self.strings_entry.bind("<Return>", self._validate_string_count)
        self.strings_entry.bind("<FocusOut>", self._validate_string_count)
        self.frets_var.trace_add("write", lambda *_args: self.refresh())
        self.frets_entry.bind("<Return>", self._validate_frets)
        self.frets_entry.bind("<FocusOut>", self._validate_frets)

        picker = ttk.Frame(self)
        picker.pack(side="bottom", fill="x", pady=(8, 0))
        ttk.Label(picker, text="VOICINGS").pack(side="left", padx=(0, 12))
        self.shape_buttons = ttk.Frame(picker)
        self.shape_buttons.pack(side="left")
        self.no_shapes = ttk.Label(picker, text="")
        self.no_shapes.pack(side="left", padx=(12, 0))

        self.canvas = tk.Canvas(self, background=BACKGROUND, highlightthickness=0, borderwidth=0)
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<Configure>", lambda _event: self._draw_board())
        self.refresh()

    def _group(self, parent: ttk.Frame, column: int, label: str) -> ttk.Frame:
        group = ttk.Frame(parent)
        group.grid(row=0, column=column, sticky="ew", padx=(0, 12))
        ttk.Label(group, text=label).pack(anchor="w", pady=(0, 4))
        return group

    def _select_button(self, parent: ttk.Frame, selected: str, width: int) -> tk.Button:
        button = tk.Button(parent, text=selected, width=width, anchor="w", cursor="hand2",
                           background="#23364b", foreground=TEXT,
                           activebackground="#36577a", activeforeground="#ffffff",
                           relief="flat", borderwidth=0, highlightthickness=0,
                           padx=9, pady=5, font=("Segoe UI", 10))
        button.pack(fill="x")
        return button

    def _number_entry(self, parent: ttk.Frame, variable: tk.StringVar, width: int) -> tk.Entry:
        entry = tk.Entry(parent, textvariable=variable, width=width,
                         background="#23364b", foreground=TEXT, insertbackground=TEXT,
                         relief="flat", borderwidth=0, highlightthickness=0,
                         justify="center", font=("Segoe UI", 10))
        entry.pack(fill="x", ipady=6)
        return entry

    def _menu(self) -> tk.Menu:
        menu = tk.Menu(self, tearoff=False, background="#23364b", foreground=TEXT,
                       activebackground="#36577a", activeforeground="#ffffff",
                       borderwidth=0, font=("Segoe UI", 10))
        menu.bind("<Unmap>", lambda _event: menu.after_idle(menu.destroy))
        return menu

    def _post(self, menu: tk.Menu, x: int, y: int) -> None:
        try:
            menu.tk_popup(x, y)
        finally:
            menu.grab_release()

    def _popup(self, button: tk.Button, options: Sequence[str],
               on_select: Callable[[str], None], current: str) -> None:
        menu = self._menu()
        for option in options:
            menu.add_command(label=("✓  " if option == current else "     ") + option,
                             command=lambda choice=option: on_select(choice))
        self._post(menu, button.winfo_rootx(), button.winfo_rooty() + button.winfo_height())

    def _popup_qualities(self) -> None:
        menu = self._menu()
        groups = (
            ("Basic", self.templates[:7]),
            ("Sixths and added", self.templates[7:12]),
            ("Sevenths", self.templates[12:20]),
            ("Extensions and altered", self.templates[20:]),
        )
        for group_name, templates in groups:
            submenu = tk.Menu(menu, tearoff=False, background="#23364b", foreground=TEXT,
                              activebackground="#36577a", activeforeground="#ffffff",
                              borderwidth=0, font=("Segoe UI", 10))
            for template in templates:
                symbol = template.symbol
                label = QUALITY_NAMES.get(symbol, symbol)
                submenu.add_command(label=("✓  " if symbol == self.symbol else "     ") + label,
                                    command=lambda choice=symbol: self._choose_quality(choice))
            menu.add_cascade(label=group_name, menu=submenu)
        self._post(menu, self.quality_button.winfo_rootx(),
                   self.quality_button.winfo_rooty() + self.quality_button.winfo_height())

    def _choose_preset(self, name: str) -> None:
        self.tuning = list(TUNINGS[name])
        self.preset_name = name
        self.preset_button.configure(text=name)
        self._sync_string_count()
        self.refresh()

    def _choose_root(self, name: str) -> None:
        self.root_name = name
        self.root_button.configure(text=name)
        self.refresh()

    def _choose_quality(self, symbol: str) -> None:
        self.symbol = symbol
        self.quality_button.configure(text=QUALITY_NAMES.get(symbol, symbol))
        self.refresh()

    def _sync_string_count(self) -> None:
        self._syncing_count = True
        self.strings_var.set(str(len(self.tuning)))
        self._syncing_count = False

    def _count_edited(self, *_args: object) -> None:
        if self._syncing_count:
            return
        if self._pending_count_job is not None:
            self.after_cancel(self._pending_count_job)
        self._pending_count_job = self.after(300, self._apply_string_count)

    def _apply_string_count(self) -> None:
        self._pending_count_job = None
        try:
            target = int(self.strings_var.get())
        except ValueError:
            return
        if not 1 <= target <= 16 or target == len(self.tuning):
            return
        while len(self.tuning) < target:
            lowest = self.tuning[0]
            pitch = (parse_note(lowest).pitch_class - 5) % 12
            names = FLAT_NAMES if "b" in lowest else SHARP_NAMES
            self.tuning.insert(0, names[pitch])
        while len(self.tuning) > target:
            self.tuning.pop(0)
        self.preset_name = "Custom"
        self.preset_button.configure(text="Custom")
        self.refresh()

    def _validate_string_count(self, _event: tk.Event) -> None:
        if self._pending_count_job is not None:
            self.after_cancel(self._pending_count_job)
            self._pending_count_job = None
        try:
            count = int(self.strings_var.get())
            if not 1 <= count <= 16:
                raise ValueError
        except ValueError:
            self._sync_string_count()
        else:
            self._apply_string_count()

    def _validate_frets(self, _event: tk.Event) -> None:
        try:
            value = int(self.frets_var.get())
            if not 1 <= value <= 24:
                raise ValueError
        except ValueError:
            self.frets_var.set(str(self.visible_frets))
        self.refresh()

    def _set_string_note(self, row: int, note: str) -> None:
        self.tuning[len(self.tuning) - 1 - row] = note
        self.preset_name = "Custom"
        self.preset_button.configure(text="Custom")
        self.refresh()

    def _open_string_menu(self, row: int, event: tk.Event) -> None:
        menu = self._menu()
        current = self.tuning[len(self.tuning) - 1 - row]
        for note in ROOTS:
            menu.add_command(label=("✓  " if note == current else "     ") + note,
                             command=lambda choice=note: self._set_string_note(row, choice))
        self._post(menu, event.x_root, event.y_root)

    def _marker(self, color: str, size: int) -> ImageTk.PhotoImage:
        key = (color, size)
        if key not in self.marker_images:
            self.marker_images[key] = ImageTk.PhotoImage(make_marker_bitmap(color, size), master=self.canvas)
        return self.marker_images[key]

    def refresh(self) -> None:
        try:
            frets = int(self.frets_var.get())
            if not 1 <= frets <= 24:
                return
        except ValueError:
            return
        self.visible_frets = frets
        self.voicings = find_voicings(self.tuning, self.root_name, self.symbol, frets)
        self.selected_index = 0
        self._update_picker()
        self._draw_board()

    def _update_picker(self) -> None:
        for child in self.shape_buttons.winfo_children():
            child.destroy()
        self.no_shapes.configure(text="" if self.voicings else "No playable shape in this fret range")
        for index, _voicing in enumerate(self.voicings):
            selected = index == self.selected_index
            button = tk.Button(
                self.shape_buttons, text=str(index + 1), width=4, cursor="hand2",
                background="#36577a" if selected else "#23364b", foreground=TEXT,
                activebackground="#4b7097", activeforeground="#ffffff",
                relief="flat", borderwidth=0, highlightthickness=0,
                padx=7, pady=5, font=("Segoe UI", 10),
                command=lambda choice=index: self._select_voicing(choice),
            )
            button.pack(side="left", padx=(0, 5))

    def _select_voicing(self, index: int) -> None:
        self.selected_index = index
        self._update_picker()
        self._draw_board()

    def _draw_board(self) -> None:
        canvas = self.canvas
        canvas.delete("all")
        layout = fit_chord_board(len(self.tuning), self.visible_frets,
                                 canvas.winfo_width(), canvas.winfo_height())
        last_y = layout.top + (len(self.tuning) - 1) * layout.gap
        canvas.create_text(83, layout.top - 27, text="OPEN", fill=MUTED, font=("Segoe UI", 9))
        for fret in range(self.visible_frets + 1):
            x = layout.nut_x + fret * layout.fret_width
            canvas.create_line(x, layout.top, x, last_y,
                               fill="#e1e9f3" if fret == 0 else "#718499",
                               width=4 if fret == 0 else 1.5)
            if fret:
                canvas.create_text(x - layout.fret_width / 2, layout.top - 27,
                                   text=str(fret), fill=MUTED, font=("Segoe UI", 9))
        for row, note_name in enumerate(reversed(self.tuning)):
            y = layout.top + row * layout.gap
            canvas.create_line(65, y, layout.board_end, y, fill="#9aabba",
                               width=1.2 + (len(self.tuning) - 1 - row) * 0.2)
            tag = f"string_{row}"
            canvas.create_rectangle(10, y - 15, 56, y + 15, fill="#263a50", outline="", tags=(tag,))
            canvas.create_text(33, y, text=note_name, fill=TEXT,
                               font=("Segoe UI Semibold", 10), tags=(tag,))
            canvas.tag_bind(tag, "<Button-1>", lambda event, selected_row=row: self._open_string_menu(selected_row, event))

        if not self.voicings:
            return
        frets = self.voicings[self.selected_index].frets
        root_pitch = parse_note(self.root_name).pitch_class
        for index, fret in enumerate(frets):
            row = len(self.tuning) - 1 - index
            y = layout.top + row * layout.gap
            if fret is None:
                canvas.create_text(83, y, text="×", fill="#718499", font=("Segoe UI", 13))
                continue
            pitch = (parse_note(self.tuning[index]).pitch_class + fret) % 12
            x = layout.nut_x - 23 if fret == 0 else layout.nut_x + (fret - 0.5) * layout.fret_width
            color = "#f17381" if pitch == root_pitch else "#51c9d7"
            label = spell_chord_pitch(self.root_name, root_pitch, pitch, self.symbol)
            canvas.create_image(x, y, image=self._marker(color, layout.marker_size))
            canvas.create_text(x, y, text=label, fill="#182232",
                               font=("Segoe UI Semibold", max(7, min(11, layout.marker_size // (4 if len(label) > 2 else 3)))))
