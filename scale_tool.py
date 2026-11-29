"""Fretboard scale tool: data loading, note mapping, and interactive diagram."""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
import json
from pathlib import Path
import re
from typing import Sequence

from PIL import Image, ImageColor, ImageDraw


BACKGROUND = "#151f2c"
TEXT = "#e7edf6"
MUTED = "#aabbd0"
NATURAL_PITCHES = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
SHARP_NAMES = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")
FLAT_NAMES = ("C", "Db", "D", "Eb", "E", "F", "Gb", "G", "Ab", "A", "Bb", "B")
ROOTS = ("C", "C#", "Db", "D", "D#", "Eb", "E", "F", "F#", "Gb", "G", "G#", "Ab", "A", "A#", "Bb", "B")
COLORS = (
    "#f17381", "#ffb357", "#f4d66f", "#73d5a8", "#51c9d7", "#7caaff",
    "#b29aff", "#ea91c4", "#d2b976", "#8bd070", "#da91ed", "#a2c2e8",
)
CHROMATIC_DEGREES = ("1", "♭2", "2", "♭3", "3", "4", "♭5", "5", "♭6", "6", "♭7", "7")
CUSTOM_SCALE_PATH = Path(__file__).with_name("custom_scales.json")
TUNINGS: dict[str, tuple[str, ...]] = {
    "Standard": ("E", "A", "D", "G", "B", "E"),
    "Drop D": ("D", "A", "D", "G", "B", "E"),
    "DADGAD": ("D", "A", "D", "G", "A", "D"),
    "Open G": ("D", "G", "D", "G", "B", "D"),
    "7-string standard": ("B", "E", "A", "D", "G", "B", "E"),
    "8-string standard": ("F#", "B", "E", "A", "D", "G", "B", "E"),
}
NOTE_RE = re.compile(r"^([A-Ga-g])([#b♯♭]?)$")
MAJOR_STEPS = (0, 2, 4, 5, 7, 9, 11)


@dataclass(frozen=True)
class StringNote:
    label: str
    pitch_class: int


@dataclass(frozen=True)
class ScaleDefinition:
    name: str
    family: str
    intervals: tuple[int, ...]
    degrees: tuple[str, ...]


@dataclass(frozen=True)
class ScaleNote:
    label: str
    pitch_class: int
    degree: str
    color: str


@dataclass(frozen=True)
class Diagram:
    tuning: tuple[StringNote, ...]  # lowest to highest string
    root: str
    scale_name: str
    notes: tuple[ScaleNote, ...]
    frets: int


def parse_note(value: str) -> StringNote:
    match = NOTE_RE.fullmatch(value.strip())
    if not match:
        raise ValueError(f"Invalid pitch class {value!r}; choose a note such as E, Bb, or F#.")
    letter, accidental = match.groups()
    letter = letter.upper()
    accidental = accidental.replace("♯", "#").replace("♭", "b")
    pitch = (NATURAL_PITCHES[letter] + (1 if accidental == "#" else -1 if accidental == "b" else 0)) % 12
    return StringNote(letter + accidental, pitch)


def parse_tuning(value: Sequence[str] | str) -> tuple[StringNote, ...]:
    names = re.split(r"[\s,;]+", value.strip()) if isinstance(value, str) else value
    notes = tuple(parse_note(name) for name in names if name)
    if not notes:
        raise ValueError("A tuning needs at least one string.")
    return notes


def mode_intervals(parent: Sequence[int], mode: int) -> tuple[int, ...]:
    anchor = parent[mode]
    return tuple((parent[(mode + i) % len(parent)] - anchor) % 12 for i in range(len(parent)))


def mode_degrees(intervals: Sequence[int]) -> tuple[str, ...]:
    if len(intervals) != 7:
        raise ValueError("Mode degree generation requires seven notes.")
    prefixes = {-2: "♭♭", -1: "♭", 0: "", 1: "♯", 2: "♯♯"}
    return tuple(prefixes[interval - MAJOR_STEPS[index]] + str(index + 1) for index, interval in enumerate(intervals))


def _validate_scale(definition: ScaleDefinition) -> None:
    intervals = definition.intervals
    if not intervals or intervals[0] != 0 or any(not 0 <= value < 12 for value in intervals):
        raise ValueError(f"Invalid intervals for {definition.name}.")
    if tuple(sorted(set(intervals))) != intervals:
        raise ValueError(f"Intervals must be unique and ascending for {definition.name}.")
    if len(intervals) != len(definition.degrees) or len(intervals) > len(COLORS):
        raise ValueError(f"Degree/color count does not match {definition.name}.")
    if any(not re.fullmatch(r"[♭♯]*[1-7]", degree) for degree in definition.degrees):
        raise ValueError(f"Invalid degree in {definition.name}.")


@lru_cache(maxsize=1)
def load_scale_library() -> dict[str, tuple[ScaleDefinition, ...]]:
    """Read the editable scale catalog and derive each mode from its parent."""
    data = json.loads(Path(__file__).with_name("scales.json").read_text(encoding="utf-8"))
    library: dict[str, tuple[ScaleDefinition, ...]] = {}
    seen: set[str] = set()
    for family in data["families"]:
        family_name = family["name"]
        definitions: list[ScaleDefinition] = []
        if family["kind"] == "modes":
            parent = tuple(family["intervals"])
            if len(parent) != 7 or tuple(sorted(set(parent))) != parent:
                raise ValueError(f"Invalid parent intervals for {family_name}.")
            if len(family["modes"]) != len(parent):
                raise ValueError(f"Each mode needs a name in {family_name}.")
            for index, name in enumerate(family["modes"]):
                intervals = mode_intervals(parent, index)
                definitions.append(ScaleDefinition(name, family_name, intervals, mode_degrees(intervals)))
        elif family["kind"] == "scales":
            for item in family["scales"]:
                definitions.append(ScaleDefinition(item["name"], family_name, tuple(item["intervals"]), tuple(item["degrees"])))
        else:
            raise ValueError(f"Unknown scale family type: {family['kind']}")
        for definition in definitions:
            _validate_scale(definition)
            if definition.name in seen:
                raise ValueError(f"Duplicate scale name: {definition.name}")
            seen.add(definition.name)
        library[family_name] = tuple(definitions)
    custom = _read_custom_scales(CUSTOM_SCALE_PATH)
    custom_definitions: list[ScaleDefinition] = []
    for item in custom:
        definition = ScaleDefinition(
            item["name"], "Custom scales", tuple(item["intervals"]),
            tuple(CHROMATIC_DEGREES[interval] for interval in item["intervals"]),
        )
        _validate_scale(definition)
        if definition.name.casefold() in {name.casefold() for name in seen}:
            raise ValueError(f"Duplicate scale name: {definition.name}")
        seen.add(definition.name)
        custom_definitions.append(definition)
    if custom_definitions:
        library["Custom scales"] = tuple(custom_definitions)
    return library


def _read_custom_scales(path: Path) -> list[dict]:
    if not path.exists():
        return []
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not isinstance(data.get("scales"), list):
        raise ValueError("custom_scales.json must contain a scales list.")
    return data["scales"]


def save_custom_scale(name: str, intervals: Sequence[int], path: Path | None = None) -> ScaleDefinition:
    """Persist a custom scale and refresh the in-memory library."""
    path = path or CUSTOM_SCALE_PATH
    name = name.strip()
    values = tuple(intervals)
    if not name or len(name) > 40:
        raise ValueError("Give the scale a name of 1–40 characters.")
    if len(values) < 2 or values[0] != 0 or tuple(sorted(set(values))) != values:
        raise ValueError("Choose the root and at least one other note, in semitone order.")
    if any(not isinstance(value, int) or not 0 <= value < 12 for value in values):
        raise ValueError("Scale intervals must be semitones from 0 to 11.")
    existing = _read_custom_scales(path)
    existing_names = {definition.name.casefold() for group in load_scale_library().values() for definition in group}
    existing_names.update(item["name"].casefold() for item in existing)
    if name.casefold() in existing_names:
        raise ValueError("A scale with that name already exists.")
    definition = ScaleDefinition(name, "Custom scales", values,
                                 tuple(CHROMATIC_DEGREES[value] for value in values))
    _validate_scale(definition)
    payload = {"scales": [*existing, {"name": name, "intervals": list(values)}]}
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    temporary.replace(path)
    load_scale_library.cache_clear()
    return definition


def spell_scale_note(root: str, pitch_class: int, degree: str) -> str:
    """Spell notes by degree, so C natural minor displays Eb rather than D#."""
    letters = "CDEFGAB"
    number = int(degree[-1])
    letter = letters[(letters.index(root[0]) + number - 1) % 7]
    difference = (pitch_class - NATURAL_PITCHES[letter]) % 12
    accidentals = {0: "", 1: "#", 2: "##", 10: "bb", 11: "b"}
    return letter + accidentals[difference]


def make_diagram(tuning: Sequence[str] | str, root: str, scale_name: str, frets: int) -> Diagram:
    strings = parse_tuning(tuning)
    if root not in ROOTS:
        raise ValueError("Choose a root note.")
    if not 1 <= frets <= 24:
        raise ValueError("Choose between 1 and 24 frets.")
    definitions = {definition.name: definition for group in load_scale_library().values() for definition in group}
    if scale_name not in definitions:
        raise ValueError("Choose a scale from the library.")
    scale = definitions[scale_name]
    root_pitch = parse_note(root).pitch_class
    notes = tuple(
        ScaleNote(
            spell_scale_note(root, (root_pitch + interval) % 12, degree),
            (root_pitch + interval) % 12,
            degree,
            COLORS[index],
        )
        for index, (interval, degree) in enumerate(zip(scale.intervals, scale.degrees))
    )
    return Diagram(strings, root, scale_name, notes, frets)


def positions(diagram: Diagram) -> list[tuple[int, int, ScaleNote]]:
    """Return (top-to-bottom string row, fret, scale note)."""
    by_pitch = {note.pitch_class: note for note in diagram.notes}
    return [
        (row, fret, by_pitch[(string.pitch_class + fret) % 12])
        for row, string in enumerate(reversed(diagram.tuning))
        for fret in range(diagram.frets + 1)
        if (string.pitch_class + fret) % 12 in by_pitch
    ]


def make_marker_bitmap(color: str, size: int = 42, variant: str = "normal") -> Image.Image:
    """Render smooth normal, focused, or faded scale markers."""
    scale = 4
    large = Image.new("RGBA", (size * scale, size * scale), (0, 0, 0, 0))
    draw = ImageDraw.Draw(large)
    rgb = ImageColor.getrgb(color)
    if variant == "dimmed":
        gray = round(0.2126 * rgb[0] + 0.7152 * rgb[1] + 0.0722 * rgb[2])
        faded = tuple(round(gray * 0.85 + channel * 0.15) for channel in rgb)
        fill = (*faded, 120)
    elif variant in {"normal", "selected"}:
        fill = (*rgb, 255)
    else:
        raise ValueError(f"Unknown marker variant: {variant}")
    if variant == "selected":
        draw.ellipse((0, 0, size * scale - 1, size * scale - 1), fill="#eff6ff")
        margin = 3 * scale
    else:
        margin = scale
    draw.ellipse((margin, margin, size * scale - margin - 1, size * scale - margin - 1), fill=fill)
    return large.resize((size, size), Image.Resampling.LANCZOS)


