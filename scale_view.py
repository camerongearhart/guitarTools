"""Responsive, dark fretboard interface for the scale tool."""

from __future__ import annotations

from dataclasses import dataclass
import tkinter as tk
from tkinter import ttk
from typing import Callable, Sequence

from PIL import ImageTk

from scale_tool import (
    BACKGROUND, CHROMATIC_DEGREES, FLAT_NAMES, MUTED, ROOTS, SHARP_NAMES, TEXT, TUNINGS,
    Diagram, load_scale_library, make_diagram, make_marker_bitmap, parse_note,
    positions, save_custom_scale, spell_scale_note,
)


@dataclass(frozen=True)
class BoardLayout:
    width: int
    height: int
    nut_x: float
    board_end: float
    top: float
    gap: float
    fret_width: float
    marker_size: int
    legend_y: float
    legend_columns: int


def fit_board(diagram: Diagram, width: int, height: int) -> BoardLayout:
    """Fit every string and fret inside the visible canvas, with no scrolling."""
    width = max(width, 320)
    height = max(height, 220)
    nut_x = 106.0
    board_end = width - 18.0
    top = 70.0
    legend_rows = 2 if len(diagram.notes) > 8 else 1
    legend_columns = (len(diagram.notes) + legend_rows - 1) // legend_rows
    bottom = height - 82.0 - (legend_rows - 1) * 32
    gap = (bottom - top) / max(1, len(diagram.tuning) - 1)
    fret_width = (board_end - nut_x) / diagram.frets
    marker_size = max(12, min(42, int(min(fret_width * 0.78, gap * 0.72))))
    return BoardLayout(width, height, nut_x, board_end, top, gap, fret_width,
                       marker_size, height - 37.0 - (legend_rows - 1) * 32, legend_columns)


def display_degree(degree: str) -> str:
    return "R" if degree == "1" else degree


class ScaleTool(ttk.Frame):
    def __init__(self, parent: tk.Misc) -> None:
        super().__init__(parent, padding=10)
        self.library = load_scale_library()
        self.tuning = list(TUNINGS["Standard"])
        self.preset_name = "Standard"
        self.scale_name = "Ionian (major)"
        self.root_name = "C"
        self.strings_var = tk.StringVar(value="6")
        self.frets_var = tk.StringVar(value="15")
        self.diagram: Diagram | None = None
        self.selected_degree: int | None = None
        self.marker_images: dict[tuple[str, int, str], ImageTk.PhotoImage] = {}
        self._pending_count_job: str | None = None
        self._syncing_count = False

        controls = ttk.Frame(self)
        controls.pack(fill="x", pady=(0, 7))
        controls.columnconfigure(2, weight=1)
        tuning_group = self._group(controls, 0, "Tuning")
        strings_group = self._group(controls, 1, "Strings")
        scale_group = self._group(controls, 2, "Scale")
        root_group = self._group(controls, 3, "Root")
        frets_group = self._group(controls, 4, "Frets")

        self.preset_button = self._select_button(tuning_group, "Standard", 18)
        self.preset_button.configure(command=lambda: self._popup(
            self.preset_button, tuple(TUNINGS), self._choose_preset, self.preset_name))
        self.strings_entry = self._number_entry(strings_group, self.strings_var, 3)
        self.scale_button = self._select_button(scale_group, "Ionian (major)", 25)
        self.scale_button.configure(command=self._popup_scales)
        self.root_button = self._select_button(root_group, "C", 5)
        self.root_button.configure(command=lambda: self._popup(
            self.root_button, ROOTS, self._choose_root, self.root_name))
        self.frets_entry = self._number_entry(frets_group, self.frets_var, 3)

        self.strings_var.trace_add("write", self._count_edited)
        self.strings_entry.bind("<Return>", self._validate_string_count)
        self.strings_entry.bind("<FocusOut>", self._validate_string_count)
        self.frets_var.trace_add("write", lambda *_args: self.draw())
        self.frets_entry.bind("<Return>", self._validate_frets)
        self.frets_entry.bind("<FocusOut>", self._validate_frets)

        self.canvas = tk.Canvas(self, background=BACKGROUND, highlightthickness=0, borderwidth=0)
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<Configure>", lambda _event: self._draw_board())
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

    def _scale_menu(self) -> tk.Menu:
        menu = self._menu()
        for family, definitions in self.library.items():
            submenu = tk.Menu(menu, tearoff=False, background="#23364b", foreground=TEXT,
                              activebackground="#36577a", activeforeground="#ffffff",
                              borderwidth=0, font=("Segoe UI", 10))
            for definition in definitions:
                name = definition.name
                submenu.add_command(label=("✓  " if name == self.scale_name else "     ") + name,
                                    command=lambda choice=name: self._choose_scale(choice))
            menu.add_cascade(label=family, menu=submenu)
        menu.add_separator()
        menu.add_command(label="+ Create custom scale…", command=self._open_custom_scale_dialog)
        return menu

    def _open_custom_scale_dialog(self) -> None:
        dialog = tk.Toplevel(self)
        dialog.title("Create custom scale")
        dialog.configure(background="#101824")
        dialog.resizable(False, False)
        dialog.transient(self.winfo_toplevel())
        dialog.grab_set()

        body = ttk.Frame(dialog, padding=20)
        body.pack(fill="both", expand=True)
        ttk.Label(body, text="Scale name").pack(anchor="w")
        name_entry = tk.Entry(body, width=38, background="#23364b", foreground=TEXT,
                              insertbackground=TEXT, relief="flat", borderwidth=0,
                              highlightthickness=0, font=("Segoe UI", 11))
        name_entry.pack(fill="x", ipady=7, pady=(5, 16))
        ttk.Label(body, text=f"Notes from {self.root_name}").pack(anchor="w", pady=(0, 8))

        choices = ttk.Frame(body)
        choices.pack(fill="x")
        selected = {0}
        buttons: dict[int, tk.Button] = {}
        root_pitch = parse_note(self.root_name).pitch_class

        def toggle(interval: int) -> None:
            if interval == 0:
                return
            if interval in selected:
                selected.remove(interval)
            else:
                selected.add(interval)
            buttons[interval].configure(background="#36577a" if interval in selected else "#23364b")

        for interval, degree in enumerate(CHROMATIC_DEGREES):
            note_name = spell_scale_note(self.root_name, (root_pitch + interval) % 12, degree)
            button = tk.Button(
                choices, text=f"{('R' if interval == 0 else degree)}  {note_name}",
                width=9, background="#36577a" if interval == 0 else "#23364b",
                foreground=TEXT, activebackground="#4b7097", activeforeground="#ffffff",
                relief="flat", borderwidth=0, highlightthickness=0,
                padx=5, pady=9, font=("Segoe UI", 9),
                command=lambda value=interval: toggle(value),
            )
            button.grid(row=interval // 6, column=interval % 6, padx=(0, 6), pady=(0, 6), sticky="ew")
            choices.columnconfigure(interval % 6, weight=1)
            buttons[interval] = button

        error = ttk.Label(body, text="", foreground="#f17381")
        error.pack(anchor="w", pady=(5, 0))
        actions = ttk.Frame(body)
        actions.pack(fill="x", pady=(12, 0))

        def save() -> None:
            try:
                definition = save_custom_scale(name_entry.get(), tuple(sorted(selected)))
            except (ValueError, OSError) as exc:
                error.configure(text=str(exc))
                return
            self.library = load_scale_library()
            self._choose_scale(definition.name)
            dialog.destroy()

        ttk.Button(actions, text="Cancel", command=dialog.destroy).pack(side="right")
        ttk.Button(actions, text="Save scale", command=save).pack(side="right", padx=(0, 8))
        name_entry.bind("<Return>", lambda _event: save())
        name_entry.focus_set()

    def _popup_scales(self) -> None:
        menu = self._scale_menu()
        self._post(menu, self.scale_button.winfo_rootx(),
                   self.scale_button.winfo_rooty() + self.scale_button.winfo_height())

    def _choose_preset(self, name: str) -> None:
        self.preset_name = name
        self.tuning = list(TUNINGS[name])
        self.preset_button.configure(text=name)
        self._sync_string_count()
        self.draw()

    def _choose_scale(self, name: str) -> None:
        self.scale_name = name
        self.scale_button.configure(text=name)
        self.selected_degree = None
        self.draw()

    def _choose_root(self, name: str) -> None:
        self.root_name = name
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
        while len(self.tuning) > target:
            self.tuning.pop(0)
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
            self.frets_var.set(str(self.diagram.frets if self.diagram else 15))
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

    def _marker(self, color: str, size: int, variant: str) -> ImageTk.PhotoImage:
        key = (color, size, variant)
        if key not in self.marker_images:
            self.marker_images[key] = ImageTk.PhotoImage(make_marker_bitmap(color, size, variant), master=self.canvas)
        return self.marker_images[key]

    def _select_degree(self, index: int) -> None:
        self.selected_degree = None if self.selected_degree == index else index
        self._draw_board()

    def draw(self) -> None:
        try:
            diagram = make_diagram(self.tuning, self.root_name, self.scale_name, int(self.frets_var.get()))
        except ValueError:
            return  # The fret entry may be temporarily empty while editing.
        self.diagram = diagram
        self._draw_board()

    def _draw_board(self) -> None:
        if self.diagram is None:
            return
        diagram = self.diagram
        canvas = self.canvas
        canvas.delete("all")
        layout = fit_board(diagram, canvas.winfo_width(), canvas.winfo_height())
        last_y = layout.top + (len(diagram.tuning) - 1) * layout.gap
        degree_index = {note.pitch_class: index for index, note in enumerate(diagram.notes)}

        canvas.create_text(83, layout.top - 27, text="OPEN", fill=MUTED, font=("Segoe UI", 9))
        for fret in range(diagram.frets + 1):
            x = layout.nut_x + fret * layout.fret_width
            canvas.create_line(x, layout.top, x, last_y,
                               fill="#e1e9f3" if fret == 0 else "#718499",
                               width=4 if fret == 0 else 1.5)
            if fret:
                canvas.create_text(x - layout.fret_width / 2, layout.top - 27,
                                   text=str(fret), fill=MUTED, font=("Segoe UI", 9))

        for row, string in enumerate(reversed(diagram.tuning)):
            y = layout.top + row * layout.gap
            canvas.create_line(65, y, layout.board_end, y, fill="#9aabba",
                               width=1.2 + (len(diagram.tuning) - 1 - row) * 0.2)
            tag = f"string_{row}"
            canvas.create_rectangle(10, y - 15, 56, y + 15, fill="#263a50", outline="", tags=(tag,))
            canvas.create_text(33, y, text=string.label, fill=TEXT,
                               font=("Segoe UI Semibold", 10), tags=(tag,))
            canvas.tag_bind(tag, "<Button-1>", lambda event, selected_row=row: self._open_string_menu(selected_row, event))
            canvas.tag_bind(tag, "<Enter>", lambda _event: canvas.configure(cursor="hand2"))
            canvas.tag_bind(tag, "<Leave>", lambda _event: canvas.configure(cursor=""))

        open_x = layout.nut_x - 23
        for row, fret, note in positions(diagram):
            index = degree_index[note.pitch_class]
            variant = "normal" if self.selected_degree is None else "selected" if self.selected_degree == index else "dimmed"
            x = open_x if fret == 0 else layout.nut_x + (fret - 0.5) * layout.fret_width
            y = layout.top + row * layout.gap
            tag = f"degree_{index}"
            canvas.create_image(x, y, image=self._marker(note.color, layout.marker_size, variant), tags=("scale_dot", tag))
            label = display_degree(note.degree)
            font_size = max(7, min(11, layout.marker_size // (4 if len(label) > 2 else 3)))
            canvas.create_text(x, y, text=label,
                               fill="#758394" if variant == "dimmed" else "#182232",
                               font=("Segoe UI Semibold", font_size), tags=("scale_dot", tag))

        for index, note in enumerate(diagram.notes):
            column = index % layout.legend_columns
            row = index // layout.legend_columns
            x = 27 + column * (layout.width - 40) / layout.legend_columns
            y = layout.legend_y + row * 32
            legend_size = min(27, max(18, layout.marker_size))
            variant = "normal" if self.selected_degree is None else "selected" if self.selected_degree == index else "dimmed"
            tag = f"degree_{index}"
            canvas.create_image(x, y, image=self._marker(note.color, legend_size, variant), tags=("scale_dot", tag))
            label = display_degree(note.degree)
            canvas.create_text(x, y, text=label,
                               fill="#758394" if variant == "dimmed" else "#182232",
                               font=("Segoe UI Semibold", 8), tags=("scale_dot", tag))
            canvas.create_text(x + 20, y, text=note.label,
                               fill="#738398" if variant == "dimmed" else TEXT,
                               anchor="w", font=("Segoe UI", 10), tags=("scale_dot", tag))
        for index in range(len(diagram.notes)):
            canvas.tag_bind(f"degree_{index}", "<Button-1>", lambda _event, degree=index: self._select_degree(degree))
        canvas.tag_bind("scale_dot", "<Enter>", lambda _event: canvas.configure(cursor="hand2"))
        canvas.tag_bind("scale_dot", "<Leave>", lambda _event: canvas.configure(cursor=""))


