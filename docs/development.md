# Developer guide

## Project layout

The app uses a small model/view split. The `*_tool.py` modules contain music logic and data loading; the `*_view.py` modules build the Tk interfaces.

| File | Responsibility |
| --- | --- |
| `main.py` | Starts the app and enables Windows high-DPI awareness. |
| `gui.py` | Sets the shared dark theme and registers tabs in a `ttk.Notebook`. |
| `scale_tool.py`, `scale_view.py` | Scale catalog, pitch mapping, marker rendering, and scale diagram. |
| `chord_tool.py`, `chord_view.py` | Chord recognition and the interactive analyzer. |
| `chord_finder.py`, `chord_finder_view.py` | Voicing search and the reverse chord finder. |
| `scales.json`, `chords.json` | Versioned built-in music data. |
| `custom_scales.json` | Local scales saved in the UI; created as needed and ignored by Git. |
| `tests/` | Unit tests for music logic, rendering, and selected UI behavior. |

Tuning presets and note-name choices are currently defined in `scale_tool.py` and reused by all three tabs. Each tab keeps its own current tuning. Tuning tuples and `Voicing.frets` are ordered from lowest to highest string; canvas rows are drawn in reverse order so the highest string is at the top.

## Scale catalog

`scales.json` has a top-level `families` array. The **Scale** menu uses each family name as a submenu.

A `modes` family supplies seven ascending semitone offsets for a parent scale and seven mode names in order. The loader rotates the intervals and derives each mode's degree labels:

```json
{
  "name": "Major modes",
  "kind": "modes",
  "intervals": [0, 2, 4, 5, 7, 9, 11],
  "modes": ["Ionian (major)", "Dorian", "Phrygian", "Lydian", "Mixolydian", "Aeolian (natural minor)", "Locrian"]
}
```

A `scales` family lists independent scales with explicit intervals and degree labels:

```json
{
  "name": "Pentatonic and blues",
  "kind": "scales",
  "scales": [
    {"name": "Major pentatonic", "intervals": [0, 2, 4, 7, 9], "degrees": ["1", "2", "3", "5", "6"]}
  ]
}
```

Intervals are semitones above the root. They must begin at `0`, be unique, increase from left to right, and stay below `12`. A scale needs one degree label per interval; labels use a number from `1` to `7` with optional `♭` or `♯` prefixes. Scale names must be unique across built-in families. Each degree gets a color by its position in the interval list, with up to 12 entries.

The UI stores custom scales as a separate `{"scales": [{"name": "...", "intervals": [0, ...]}]}` file. It derives their degree labels from chromatic intervals. `load_scale_library()` caches the combined catalog; restart the app after manually editing a JSON catalog.

## Chord catalog and analysis

`chords.json` has a top-level `chords` array. Each entry has a `symbol`, ascending `intervals`, and optional `aliases`:

```json
{"symbol": "maj7", "aliases": ["Δ7"], "intervals": [0, 4, 7, 11]}
```

The root is interval `0`, and intervals must be unique values from `0` to `11` in ascending order. `symbol` is appended to the root name, so an empty symbol represents a major triad. The analyzer matches selected pitch classes to these templates, allows certain omitted tones, and falls back to a constructed chord symbol for other nonempty sets. It reports names without inversion suffixes. `load_chord_templates()` caches the catalog; restart after manual JSON edits.

The chord finder's menu groups entries by index slices in `chord_finder_view.py`. If you reorder or add catalog entries, review `_popup_qualities()` so the menu groups remain sensible. The finder searches for adjacent sounding strings and scores compact shapes; its results are suggestions rather than exhaustive fingering diagrams.

## Add another tab

Put the new tool's music logic in its own module and its Tk interface in a `ttk.Frame` subclass. Import that frame in `gui.py`, then register it in `GuitarApp.__init__`:

```python
from new_tool_view import NewTool

self.add_tool("New tool", NewTool)
```

`add_tool()` constructs the frame with the notebook as its parent and adds a tab. Keep settings that belong to the new tool on that frame, as the existing tabs do.

## Run tests

From the repository root:

```powershell
python -B -m unittest discover -s tests -q
```

The `-B` flag avoids writing bytecode files while testing. Tests use temporary locations for custom scale writes, so they do not need to modify your local `custom_scales.json`.
