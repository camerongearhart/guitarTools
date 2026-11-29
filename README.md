# Guitar Studio

A dark-mode Python desktop app with tabbed guitar tools. The scale diagram supports note-by-note tuning changes, extended-range guitars, built-in and custom scales, and 1–24 frets. The chord analyzer names selected notes, while the chord finder searches for playable shapes. All diagrams fit the window without scrollbars.

## Run

```powershell
python -m pip install -r requirements.txt
python main.py
```

Python 3 with Tkinter is required. Pillow renders the scale circles with smooth edges.

Choose a tuning preset, or click any string's note label on the fretboard to choose its pitch. Set **Strings** to change the string count; new strings are added at the low end in fourths. Tuning notes use pitch classes only, so the chart displays `E` rather than `E2` or `E3`. Open **Scale** to browse families and their scales, then choose a root and fret count. The root is marked `R`. Click a colored dot to focus all occurrences of its scale degree; click it again to clear the focus.

To add a scale in the app, open **Scale → Create custom scale…**, give it a name, and select its notes relative to the current root. The root is always included. Saved scales appear under **Custom scales** and persist in `custom_scales.json`.

In **Chord analyzer**, click a fret or open-string position to select one note per string. Click that position again to clear it, or click another position on the same string to replace it. **Chord root** defaults to Auto; choose a note to force a root interpretation. The analyzer lists conventional names and common aliases without inversion suffixes. Every nonempty selection receives a name; for an unusual note set, it constructs a chord symbol with added, altered, or omitted tones.

In **Chord finder**, choose the root and chord type to see up to six playable voicings. Numbered buttons switch between shapes. The finder uses the selected tuning and string count, searches through the chosen fret limit, and keeps fretted notes within four frets of one another.

## Project structure

- `main.py` launches the app.
- `gui.py` owns the main window and tab registration. Add a future tool with `self.add_tool("Tool name", ToolFrame)`.
- `scale_tool.py` contains note mapping, scale loading, and smooth marker rendering.
- `scale_view.py` contains the responsive fretboard interface.
- `scales.json` stores scale families and formulas. Modes are generated from their parent scale's intervals.
- `custom_scales.json` stores scales added through the app. It is created locally and excluded from Git so personal scale collections are not published.
- `tests/test_scale_tool.py` checks the scale catalog, note mapping, and smooth marker rendering.
- `chord_tool.py` recognizes chord shapes from pitch classes.
- `chord_view.py` contains the clickable chord fretboard and results panel.
- `chords.json` stores chord interval formulas and aliases.
- `tests/test_chord_tool.py` checks inversions, alternate names, and forced-root analysis.
- `chord_finder.py` searches for compact voicings.
- `chord_finder_view.py` displays the finder and its shape selections.
- `tests/test_chord_finder.py` and `tests/test_custom_scale_ui.py` check the new tools.

To add a scale, edit `scales.json`. A `modes` family defines one seven-note parent interval list and seven mode names; the app rotates that list to create each mode. A `scales` family lists individual `name`, `intervals`, and `degrees` entries. Intervals are ascending semitone offsets from the root, beginning at `0`.
