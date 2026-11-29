"""Launch the guitar tools application with native Windows DPI rendering."""

import sys


def enable_high_dpi() -> None:
    if sys.platform != "win32":
        return
    import ctypes

    try:
        # Per-monitor DPI awareness prevents Windows from enlarging a blurry
        # bitmap of the entire Tk window on high-density displays.
        ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
    except (AttributeError, OSError):
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(2)
        except (AttributeError, OSError):
            pass


enable_high_dpi()

from gui import GuitarApp


if __name__ == "__main__":
    GuitarApp().mainloop()
