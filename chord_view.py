"""Interactive chord analyzer tab."""

from __future__ import annotations

from dataclasses import dataclass
import tkinter as tk
from tkinter import ttk
from typing import Callable, Sequence

from PIL import ImageTk

from chord_tool import PREFERRED_NAMES, ChordAnalysis, analyze_chord
from scale_tool import (
    BACKGROUND, FLAT_NAMES, MUTED, ROOTS, SHARP_NAMES, TEXT, TUNINGS,
    make_marker_bitmap, parse_note,
)


@dataclass(frozen=True)
class ChordBoardLayout:
    width: int
    height: int
    nut_x: float
    board_end: float
    top: float
    gap: float
    fret_width: float
    marker_size: int


def fit_chord_board(string_count: int, frets: int, width: int, height: int) -> ChordBoardLayout:
    width = max(width, 320)
    height = max(height, 180)
    nut_x = 106.0
    board_end = width - 18.0
    top = 62.0
    bottom = height - 29.0
    gap = (bottom - top) / max(1, string_count - 1)
    fret_width = (board_end - nut_x) / frets
    marker_size = max(12, min(42, int(min(fret_width * 0.78, gap * 0.72))))
    return ChordBoardLayout(width, height, nut_x, board_end, top, gap, fret_width, marker_size)


class ChordTool(ttk.Frame):
    def __init__(self, parent: tk.Misc) -> None:
        super().__init__(parent, padding=10)
        self.tuning = list(TUNINGS["Standard"])
        self.selected_frets: list[int | None] = [None] * len(self.tuning)
        self.preset_name = "Standard"
        self.forced_root: str | None = None
        self.strings_var = tk.StringVar(value="6")
        self.frets_var = tk.StringVar(value="15")
        self.analysis = ChordAnalysis((), (), None)
        self.marker_images: dict[tuple[str, int, str], ImageTk.PhotoImage] = {}
        self.hover_position: tuple[int, int] | None = None  # top-to-bottom row, fret
        self._pending_count_job: str | None = None
        self._syncing_count = False

        controls = ttk.Frame(self)
        controls.pack(fill="x", pady=(0, 8))
        controls.columnconfigure(2, weight=1)
        tuning_group = self._group(controls, 0, "Tuning")
        strings_group = self._group(controls, 1, "Strings")
        root_group = self._group(controls, 2, "Chord root")
        root_group.grid_configure(sticky="w")
        frets_group = self._group(controls, 3, "Frets")
        self.preset_button = self._select_button(tuning_group, "Standard", 18)
        self.preset_button.configure(command=lambda: self._popup(
            self.preset_button, tuple(TUNINGS), self._choose_preset, self.preset_name))
        self.strings_entry = self._number_entry(strings_group, self.strings_var, 3)
        self.root_button = self._select_button(root_group, "Auto", 10)
        self.root_button.configure(command=lambda: self._popup(
            self.root_button, ("Auto", *ROOTS), self._choose_root, self.forced_root or "Auto"))
        self.frets_entry = self._number_entry(frets_group, self.frets_var, 3)

        self.strings_var.trace_add("write", self._count_edited)
        self.strings_entry.bind("<Return>", self._validate_string_count)
        self.strings_entry.bind("<FocusOut>", self._validate_string_count)
        self.frets_var.trace_add("write", lambda *_args: self.draw())
        self.frets_entry.bind("<Return>", self._validate_frets)
        self.frets_entry.bind("<FocusOut>", self._validate_frets)

        result = tk.Frame(self, background="#1b2a3b", padx=16, pady=10)
        result.pack(side="bottom", fill="x", pady=(8, 0))
        result.columnconfigure(1, weight=1)
        tk.Label(result, text="CHORD NAMES", background="#1b2a3b", foreground=MUTED,
                 font=("Segoe UI Semibold", 9)).grid(row=0, column=0, sticky="w", padx=(0, 28))
        self.primary_label = tk.Label(result, text="—", background="#1b2a3b", foreground=TEXT,
                                      font=("Segoe UI Semibold", 17), anchor="w")
        self.primary_label.grid(row=1, column=0, sticky="w", padx=(0, 28))
        self.alternates_label = tk.Label(result, text="", background="#1b2a3b", foreground="#c1d1e2",
                                         font=("Segoe UI", 10), anchor="w", justify="left")
        self.alternates_label.grid(row=1, column=1, sticky="w")
        result.bind("<Configure>", lambda event: self.alternates_label.configure(wraplength=max(200, event.width - 360)))

        self.canvas = tk.Canvas(self, background=BACKGROUND, highlightthickness=0, borderwidth=0)
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<Configure>", lambda _event: self._draw_board())
        self.canvas.bind("<Button-1>", self._on_board_click)
        self.canvas.bind("<Motion>", self._on_board_motion)
        self.canvas.bind("<Leave>", self._on_board_leave)
        self.draw()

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

    def _choose_preset(self, name: str) -> None:
        old = self.selected_frets
        self.tuning = list(TUNINGS[name])
        count = len(self.tuning)
        self.selected_frets = ([None] * (count - len(old)) + old) if count >= len(old) else old[-count:]
        self.preset_name = name
        self.preset_button.configure(text=name)
        self._sync_string_count()
        self.draw()

    def _choose_root(self, name: str) -> None:
        self.forced_root = None if name == "Auto" else name
        self.root_button.configure(text=name)
        self.draw()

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
            self.selected_frets.insert(0, None)
        while len(self.tuning) > target:
            self.tuning.pop(0)
            self.selected_frets.pop(0)
        self.preset_name = "Custom"
        self.preset_button.configure(text="Custom")
        self.draw()

    def _validate_string_count(self, _event: tk.Event) -> None:
        if self._pending_count_job is not None:
            self.after_cancel(self._pending_count_job)
            self._pending_count_job = None
        try:
            target = int(self.strings_var.get())
            if not 1 <= target <= 16:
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
            self.frets_var.set(str(getattr(self, "visible_frets", 15)))
        self.draw()

    def _set_string_note(self, row: int, note: str) -> None:
        self.tuning[len(self.tuning) - 1 - row] = note
        self.preset_name = "Custom"
        self.preset_button.configure(text="Custom")
        self.draw()

    def _open_string_menu(self, row: int, event: tk.Event) -> None:
        menu = self._menu()
        current = self.tuning[len(self.tuning) - 1 - row]
        for note in ROOTS:
            menu.add_command(label=("✓  " if note == current else "     ") + note,
                             command=lambda choice=note: self._set_string_note(row, choice))
        self._post(menu, event.x_root, event.y_root)

    def _marker(self, color: str, size: int, variant: str = "normal") -> ImageTk.PhotoImage:
        key = (color, size, variant)
        if key not in self.marker_images:
            self.marker_images[key] = ImageTk.PhotoImage(make_marker_bitmap(color, size, variant), master=self.canvas)
        return self.marker_images[key]

    def _layout(self) -> ChordBoardLayout:
        return fit_chord_board(len(self.tuning), self.visible_frets, self.canvas.winfo_width(), self.canvas.winfo_height())

    def _hit_position(self, x: float, y: float) -> tuple[int, int] | None:
        layout = self._layout()
        if not 65 <= x <= layout.board_end:
            return None
        row = round((y - layout.top) / layout.gap) if len(self.tuning) > 1 else 0
        if not 0 <= row < len(self.tuning):
            return None
        string_y = layout.top + row * layout.gap
        if abs(y - string_y) > max(12, min(23, layout.gap * 0.42)):
            return None
        fret = 0 if x < layout.nut_x else min(self.visible_frets, int((x - layout.nut_x) / layout.fret_width) + 1)
        return row, fret

    def _on_board_click(self, event: tk.Event) -> None:
        hit = self._hit_position(event.x, event.y)
        if hit is None:
            return
        row, fret = hit
        index = len(self.tuning) - 1 - row
        self.selected_frets[index] = None if self.selected_frets[index] == fret else fret
        self.draw()

    def _on_board_motion(self, event: tk.Event) -> None:
        hit = self._hit_position(event.x, event.y)
        self.canvas.configure(cursor="hand2" if hit else "")
        if hit != self.hover_position:
            self.hover_position = hit
            self._draw_board()

    def _on_board_leave(self, _event: tk.Event) -> None:
        self.hover_position = None
        self.canvas.configure(cursor="")
        self._draw_board()

    def draw(self) -> None:
        try:
            frets = int(self.frets_var.get())
            if not 1 <= frets <= 24:
                return
        except ValueError:
            return
        self.visible_frets = frets
        self.selected_frets = [value if value is None or value <= frets else None for value in self.selected_frets]
        self.analysis = analyze_chord(self.tuning, self.selected_frets, self.forced_root)
        self._update_results()
        self._draw_board()

    def _update_results(self) -> None:
        analysis = self.analysis
        if analysis.names:
            self.primary_label.configure(text=analysis.names[0])
            self.alternates_label.configure(text="Other names: " + "  ·  ".join(analysis.names[1:]) if len(analysis.names) > 1 else "")
        else:
            self.primary_label.configure(text="—")
            self.alternates_label.configure(text="")

    def _draw_board(self) -> None:
        if not hasattr(self, "visible_frets"):
            return
        canvas = self.canvas
        canvas.delete("all")
        layout = self._layout()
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

        if self.hover_position is not None:
            row, fret = self.hover_position
            string_index = len(self.tuning) - 1 - row
            if self.selected_frets[string_index] != fret:
                x = layout.nut_x - 23 if fret == 0 else layout.nut_x + (fret - 0.5) * layout.fret_width
                y = layout.top + row * layout.gap
                canvas.create_image(x, y, image=self._marker("#6688aa", layout.marker_size, "dimmed"))

        for index, fret in enumerate(self.selected_frets):
            if fret is None:
                continue
            row = len(self.tuning) - 1 - index
            pitch = (parse_note(self.tuning[index]).pitch_class + fret) % 12
            x = layout.nut_x - 23 if fret == 0 else layout.nut_x + (fret - 0.5) * layout.fret_width
            y = layout.top + row * layout.gap
            color = "#f17381" if pitch == self.analysis.primary_root_pitch else "#51c9d7"
            label = dict(self.analysis.spellings).get(pitch, self.tuning[index] if fret == 0 else PREFERRED_NAMES[pitch])
            canvas.create_image(x, y, image=self._marker(color, layout.marker_size))
            canvas.create_text(x, y, text=label, fill="#182232",
                               font=("Segoe UI Semibold", max(7, min(11, layout.marker_size // (4 if len(label) > 2 else 3)))))
