"""Application shell. Register future tools as additional notebook tabs."""

import tkinter as tk
from tkinter import ttk

from scale_view import ScaleTool
from chord_view import ChordTool
from chord_finder_view import ChordFinderTool


class GuitarApp(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("Guitar Studio")
        screen_width = self.winfo_screenwidth()
        screen_height = self.winfo_screenheight()
        width = min(1280, max(820, int(screen_width * 0.90)))
        height = min(800, max(580, int(screen_height * 0.86)))
        self.geometry(f"{width}x{height}+{max(0, (screen_width - width) // 2)}+{max(0, (screen_height - height) // 2)}")
        self.minsize(820, 620)

        style = ttk.Style(self)
        if "clam" in style.theme_names():
            style.theme_use("clam")
        style.configure("TFrame", background="#101824")
        style.configure("TLabel", background="#101824", foreground="#e7edf6", font=("Segoe UI", 10))
        style.configure("TLabelframe", background="#101824", foreground="#e7edf6")
        style.configure("TLabelframe.Label", background="#101824", foreground="#e7edf6")
        style.configure("TButton", background="#27384c", foreground="#f1f5fa", padding=(10, 7), borderwidth=0)
        style.map("TButton", background=[("active", "#354b64")], foreground=[("disabled", "#8291a3")])
        style.configure("TNotebook", background="#101824", borderwidth=0)
        style.configure("TNotebook.Tab", background="#243447", foreground="#d2deec",
                        padding=(20, 10), borderwidth=0, relief="flat", font=("Segoe UI", 10))
        # Clam adds extra padding to selected tabs by default. Keep both
        # states identical in size and indicate selection through color only.
        style.map(
            "TNotebook.Tab",
            padding=[("selected", "20 10 20 10"), ("!selected", "20 10 20 10")],
            background=[("selected", "#36577a"), ("!selected", "#243447")],
            foreground=[("selected", "#ffffff"), ("!selected", "#d2deec")],
            bordercolor=[("selected", "#36577a"), ("!selected", "#243447")],
            lightcolor=[("selected", "#36577a"), ("!selected", "#243447")],
            darkcolor=[("selected", "#36577a"), ("!selected", "#243447")],
        )

        self.configure(background="#101824")
        self.tabs = ttk.Notebook(self)
        self.tabs.pack(fill="both", expand=True, padx=10, pady=10)
        self.add_tool("Scale diagram", ScaleTool)
        self.add_tool("Chord analyzer", ChordTool)
        self.add_tool("Chord finder", ChordFinderTool)

    def add_tool(self, title: str, tool_class: type[ttk.Frame]) -> ttk.Frame:
        """Give each new tool its own tab and module."""
        tool = tool_class(self.tabs)
        self.tabs.add(tool, text=title)
        return tool
