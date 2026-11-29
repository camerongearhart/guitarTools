"""Chord recognition from one selected fret per string."""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
import json
from pathlib import Path
from typing import Sequence

from scale_tool import ROOTS, StringNote, parse_note, parse_tuning, spell_scale_note


PREFERRED_NAMES = ("C", "Db", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B")


@dataclass(frozen=True)
class ChordTemplate:
    symbol: str
    intervals: tuple[int, ...]
    aliases: tuple[str, ...] = ()


@dataclass(frozen=True)
class ChordAnalysis:
    names: tuple[str, ...]
    notes: tuple[str, ...]
    primary_root_pitch: int | None
    spellings: tuple[tuple[int, str], ...] = ()


@lru_cache(maxsize=1)
def load_chord_templates() -> tuple[ChordTemplate, ...]:
    data = json.loads(Path(__file__).with_name("chords.json").read_text(encoding="utf-8"))
    templates: list[ChordTemplate] = []
    for item in data["chords"]:
        intervals = tuple(item["intervals"])
        if not intervals or intervals[0] != 0 or tuple(sorted(set(intervals))) != intervals:
            raise ValueError(f"Invalid chord intervals: {item['symbol']}")
        if any(not 0 <= interval < 12 for interval in intervals):
            raise ValueError(f"Chord interval out of range: {item['symbol']}")
        templates.append(ChordTemplate(item["symbol"], intervals, tuple(item.get("aliases", ()))))
    return tuple(templates)


def selected_pitches(tuning: Sequence[str], frets: Sequence[int | None]) -> tuple[tuple[int, int, StringNote], ...]:
    """Return selected (string index, pitch class, open-string note), low to high."""
    strings = parse_tuning(tuning)
    if len(strings) != len(frets):
        raise ValueError("The fret selection must contain one position per string.")
    selected: list[tuple[int, int, StringNote]] = []
    for index, (string, fret) in enumerate(zip(strings, frets)):
        if fret is None:
            continue
        if not isinstance(fret, int) or not 0 <= fret <= 24:
            raise ValueError("Selected frets must be between 0 and 24.")
        selected.append((index, (string.pitch_class + fret) % 12, string))
    return tuple(selected)


def spell_chord_pitch(root_name: str, root_pitch: int, pitch: int, symbol: str) -> str:
    interval = (pitch - root_pitch) % 12
    degrees = {
        0: "1", 1: "♭2", 2: "2", 3: "♭3", 4: "3", 5: "4",
        6: "♭5", 7: "5", 8: "♯5", 9: "6", 10: "♭7", 11: "7",
    }
    if interval == 3 and "#9" in symbol:
        degree = "♯2"
    elif interval == 9 and symbol in {"dim7", "°7"}:
        degree = "♭♭7"
    else:
        degree = degrees[interval]
    return spell_scale_note(root_name, pitch, degree)


def construct_chord_symbol(intervals: set[int]) -> tuple[str, int]:
    """Name an arbitrary root-relative pitch set without inventing a catalog match.

    The qualifiers account for every observed interval and for missing core
    tones, so the result remains descriptive even for unusual clusters.
    """
    used: set[int] = set()
    modifiers: list[str] = []
    if 0 in intervals:
        used.add(0)
    else:
        modifiers.append("no root")

    if 4 in intervals and 8 in intervals and 7 not in intervals:
        quality = "aug"
        used.update((4, 8))
    elif 3 in intervals and 6 in intervals and 7 not in intervals and 4 not in intervals:
        quality = "dim"
        used.update((3, 6))
    elif 4 in intervals:
        quality = ""
        used.add(4)
    elif 3 in intervals:
        quality = "m"
        used.add(3)
    elif 5 in intervals:
        quality = "sus4"
        used.add(5)
    elif 2 in intervals:
        quality = "sus2"
        used.add(2)
    elif 7 in intervals:
        quality = "5"
        used.add(7)
    else:
        quality = ""
        modifiers.append("no3")

    if 7 in intervals and quality != "5":
        used.add(7)
    elif not any(interval in used for interval in (6, 8)) and 6 in intervals:
        used.add(6)
        modifiers.append("b5")
    elif not any(interval in used for interval in (6, 8)) and 8 in intervals:
        used.add(8)
        modifiers.append("#5")
    elif quality not in {"aug", "dim", "5"} and not any(interval in used for interval in (6, 7, 8)):
        modifiers.append("no5")

    if 10 in intervals:
        used.add(10)
        if quality in {"sus2", "sus4"}:
            symbol = "7" + quality
        elif quality == "5":
            symbol = "7"
            modifiers.append("no3")
        elif quality == "dim":
            symbol = "m7b5"
        else:
            symbol = quality + "7"
    elif 11 in intervals:
        used.add(11)
        if quality == "m":
            symbol = "m(maj7)"
        elif quality == "":
            symbol = "maj7"
        elif quality == "5":
            symbol = "maj7"
            modifiers.append("no3")
        else:
            symbol = quality + "(maj7)"
    elif 9 in intervals and quality in {"", "m"}:
        used.add(9)
        symbol = quality + "6"
    else:
        symbol = quality

    extra_names = {
        1: "addb9", 2: "add9", 3: "add#9" if 4 in intervals else "addb3",
        4: "add3", 5: "add11", 6: "add#11" if 7 in intervals else "addb5",
        7: "add5", 8: "addb13" if 7 in intervals else "add#5",
        9: "add13" if 10 in intervals or 11 in intervals else "add6",
        10: "addb7", 11: "addmaj7",
    }
    modifiers.extend(extra_names[interval] for interval in sorted(intervals - used) if interval != 0)
    if modifiers:
        symbol += "(" + ",".join(modifiers) + ")"
    return symbol, len(modifiers)


def analyze_chord(tuning: Sequence[str], frets: Sequence[int | None],
                  forced_root: str | None = None) -> ChordAnalysis:
    if forced_root is not None and forced_root not in ROOTS:
        raise ValueError("Choose a valid forced root or Auto.")
    selected = selected_pitches(tuning, frets)
    if not selected:
        return ChordAnalysis((), (), None)
    unique_pcs = tuple(dict.fromkeys(pitch for _, pitch, _ in selected))
    forced_pitch = parse_note(forced_root).pitch_class if forced_root else None
    note_names = tuple(forced_root if pitch == forced_pitch else PREFERRED_NAMES[pitch] for pitch in unique_pcs)
    roots = (parse_note(forced_root).pitch_class,) if forced_root else tuple(sorted(unique_pcs))
    candidates: list[tuple[int, int, str, int, str, str]] = []  # tier, score, name, root pitch, root name, symbol
    pitch_set = set(unique_pcs)
    if len(unique_pcs) >= 2:
        for root_pc in roots:
            root_name = forced_root if forced_root else PREFERRED_NAMES[root_pc]
            observed = {(pitch - root_pc) % 12 for pitch in pitch_set}
            for template in load_chord_templates():
                expected = set(template.intervals)
                if not observed.issubset(expected):
                    continue
                missing = expected - observed
                if not missing:
                    tier, omission = 3, ""
                elif missing == {7}:
                    tier, omission = 2, "(no5)"
                elif forced_root and 0 in missing and missing.issubset({0, 7}) and len(observed) >= 3:
                    tier = 1
                    omission = "(no root, no5)" if 7 in missing else "(no root)"
                else:
                    continue
                score = tier * 100 + (5 if root_pc in pitch_set else 0)
                for alias_index, symbol in enumerate((template.symbol, *template.aliases)):
                    name = f"{root_name}{symbol}{omission}"
                    candidates.append((tier, score - alias_index, name, root_pc, root_name, template.symbol))

    if candidates:
        best_tier = max(item[0] for item in candidates)
        ranked = sorted((item for item in candidates if item[0] == best_tier),
                        key=lambda item: (-item[1], len(item[2]), item[2]))
    else:
        constructed: list[tuple[int, int, str, int, str, str]] = []
        for root_pc in roots:
            root_name = forced_root if forced_root else PREFERRED_NAMES[root_pc]
            observed = {(pitch - root_pc) % 12 for pitch in pitch_set}
            symbol, complexity = construct_chord_symbol(observed)
            third_and_fifth = sum(interval in observed for interval in (3, 4, 6, 7, 8))
            constructed.append((0, -complexity * 10 + third_and_fifth, root_name + symbol,
                                root_pc, root_name, symbol))
        ranked = sorted(constructed, key=lambda item: (-item[1], len(item[2]), item[2]))[:4]

    names: list[str] = []
    seen: set[str] = set()
    for _, _, name, _, _, _ in ranked:
        if name not in seen:
            names.append(name)
            seen.add(name)
        if len(names) == 12:
            break
    _, _, _, primary_root, primary_name, primary_symbol = ranked[0]
    spellings = tuple((pitch, spell_chord_pitch(primary_name, primary_root, pitch, primary_symbol)) for pitch in unique_pcs)
    return ChordAnalysis(tuple(names), tuple(name for _, name in spellings), primary_root, spellings)
