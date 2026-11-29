import tkinter as tk
from tkinter import ttk
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from gui import GuitarApp
from scale_tool import load_scale_library


WORKSPACE = Path(__file__).resolve().parents[1]


def descendants(widget):
    for child in widget.winfo_children():
        yield child
        yield from descendants(child)


class CustomScaleUiTests(unittest.TestCase):
    def test_dialog_saves_and_selects_new_scale(self):
        with TemporaryDirectory(dir=WORKSPACE) as directory:
            self.assertTrue(Path(directory).resolve().is_relative_to(WORKSPACE.resolve()))
            path = Path(directory) / "custom_scales.json"
            with patch("scale_tool.CUSTOM_SCALE_PATH", path):
                load_scale_library.cache_clear()
                app = GuitarApp()
                try:
                    app.update()
                    tool = app.tabs.nametowidget(app.tabs.tabs()[0])
                    tool._open_custom_scale_dialog()
                    app.update()
                    dialog = next(child for child in tool.winfo_children() if isinstance(child, tk.Toplevel))
                    name = next(child for child in descendants(dialog) if isinstance(child, tk.Entry))
                    name.insert(0, "UI custom")
                    degree = next(child for child in descendants(dialog)
                                  if isinstance(child, tk.Button) and child.cget("text").startswith("2  "))
                    degree.invoke()
                    save = next(child for child in descendants(dialog)
                                if isinstance(child, ttk.Button) and child.cget("text") == "Save scale")
                    save.invoke()
                    app.update()
                    self.assertEqual(tool.scale_name, "UI custom")
                    self.assertEqual(load_scale_library()["Custom scales"][0].intervals, (0, 2))
                finally:
                    app.destroy()
                    load_scale_library.cache_clear()


if __name__ == "__main__":
    unittest.main()
