# guitarTools

`guitarTools` is a Python desktop app for exploring guitar scales and chords. It has three tabs:

- **Scale diagram** shows scale degrees across a fretboard. Each degree has its own color, and clicking a marker highlights every occurrence of that degree.
- **Chord analyzer** names the notes you select on the fretboard. It shows alternate names and can analyze them against a root you choose.
- **Chord finder** searches for playable shapes for a selected chord.

The app starts in dark mode. Each diagram fits its tab as the window changes size.

## Run from source

You need Python 3 with Tkinter and the dependency in `requirements.txt` (Pillow). From the project directory:

```powershell
python -m pip install -r requirements.txt
python main.py
```

There is no installer or command-line interface; `main.py` opens the desktop window. On Windows, it enables native high-DPI rendering before creating the Tk window.

## Getting started

1. Select a **Tuning** preset, or click a string's note label on the fretboard to change that string.
2. Set **Strings** (1–16) and **Frets** (1–24) as needed. Adding strings extends the low end of the tuning in fourths.
3. Use the tab you need. The tuning and string count are set separately in each tab.

The fretboard shows the highest string at the top. Tuning uses note names without octaves: `E` represents the pitch class regardless of whether the string is E2, E3, or another octave.

See the [user guide](docs/user-guide.md) for each tab's controls and the [developer guide](docs/development.md) for project structure, data files, and adding tools.

## Tests

```powershell
python -B -m unittest discover -s tests -q
```

## Local data

Custom scales are saved in `custom_scales.json` beside the Python files. The file is created when you save a scale and is excluded from Git, so your personal scale collection is not part of the public repository. Built-in scales and chord definitions are in the versioned `scales.json` and `chords.json` files.
