"""Find compact playable chord voicings in any pitch-class tuning."""

from __future__ import annotations

from dataclasses import dataclass
from itertools import product
from typing import Sequence

from chord_tool import ChordTemplate, load_chord_templates
from scale_tool import ROOTS, parse_note, parse_tuning


@dataclass(frozen=True)
class Voicing:
    frets: tuple[int | None, ...]  # low string to high string
    covered_intervals: frozenset[int]
    score: int


def required_intervals(template: ChordTemplate) -> frozenset[int]:
    """Keep the tones that define quality; fifths and some color tones may be omitted."""
    intervals = set(template.intervals)
    required = {0}
    for candidates in ((4, 3, 5, 2), (10, 11)):
        for interval in candidates:
            if interval in intervals:
                required.add(interval)
                break
    symbol = template.symbol
    if "b9" in symbol:
        required.add(1)
    elif "#9" in symbol:
        required.add(3)
    elif "9" in symbol:
        required.add(2)
    if "11" in symbol:
        required.add(5)
    if "13" in symbol or "6" in symbol:
        required.add(9)
    if "b5" in symbol or "dim" in symbol:
        required.add(6)
    if "#5" in symbol or "aug" in symbol:
        required.add(8)
    if symbol == "dim7":
        required.add(9)
    if symbol == "5":
        required.add(7)
    if len(template.intervals) <= 3 and 7 in intervals:
        required.add(7)
    return frozenset(required)


def find_voicings(tuning: Sequence[str], root: str, symbol: str,
                  max_fret: int = 15, max_results: int = 6, span: int = 4) -> tuple[Voicing, ...]:
    strings = parse_tuning(tuning)
    if root not in ROOTS:
        raise ValueError("Choose a chord root.")
    if not 1 <= max_fret <= 24 or not 1 <= span <= 5:
        raise ValueError("Choose 1–24 frets and a span of 1–5 frets.")
    template = next((item for item in load_chord_templates() if item.symbol == symbol), None)
    if template is None:
        raise ValueError("Choose a chord type from the catalog.")
    if len(strings) < 2 or max_results < 1:
        return ()

    root_pitch = parse_note(root).pitch_class
    target_intervals = set(template.intervals)
    required = required_intervals(template)
    minimum_sounding = 2 if symbol == "5" else min(3, len(strings))
    maximum_sounding = min(6, len(strings))
    best_by_region: dict[tuple[int, int, int], Voicing] = {}

    for first_string in range(len(strings)):
        for sounding in range(minimum_sounding, min(maximum_sounding, len(strings) - first_string) + 1):
            group = strings[first_string:first_string + sounding]
            for window_start in range(1, max_fret + 1):
                window_end = min(max_fret, window_start + span - 1)
                options: list[tuple[int, ...]] = []
                for string in group:
                    possible_frets = (0, *range(window_start, window_end + 1)) if window_start <= 5 else range(window_start, window_end + 1)
                    candidates = tuple(
                        fret for fret in possible_frets
                        if (string.pitch_class + fret - root_pitch) % 12 in target_intervals
                    )
                    if not candidates:
                        break
                    options.append(candidates)
                if len(options) != sounding:
                    continue
                for frets in product(*options):
                    covered = frozenset((string.pitch_class + fret - root_pitch) % 12
                                        for string, fret in zip(group, frets))
                    if not required.issubset(covered):
                        continue
                    fretted = [fret for fret in frets if fret > 0]
                    min_fret = min(fretted) if fretted else 0
                    max_used_fret = max(fretted) if fretted else 0
                    position_bucket = (min_fret - 1) // 3 if fretted else -1
                    region = (first_string, sounding, position_bucket)
                    score = (
                        len(covered) * 100 + sounding * 8
                        - (max_used_fret - min_fret) * 10 - max_used_fret * 2
                        + (12 if (group[0].pitch_class + frets[0] - root_pitch) % 12 == 0 else 0)
                        - (8 if min_fret > 5 and 0 in frets else 0)
                    )
                    shape = (None,) * first_string + frets + (None,) * (len(strings) - first_string - sounding)
                    voicing = Voicing(shape, covered, score)
                    previous = best_by_region.get(region)
                    if previous is None or voicing.score > previous.score:
                        best_by_region[region] = voicing

    ordered = sorted(best_by_region.values(),
                     key=lambda item: (-item.score, tuple(-1 if fret is None else fret for fret in item.frets)))
    selected: list[Voicing] = []
    seen_shapes: set[tuple[int | None, ...]] = set()
    seen_positions: set[int] = set()
    for diversify in (True, False):
        for voicing in ordered:
            fretted = [fret for fret in voicing.frets if fret is not None and fret > 0]
            position = (min(fretted) - 1) // 3 if fretted else -1
            if voicing.frets in seen_shapes or (diversify and position in seen_positions):
                continue
            selected.append(voicing)
            seen_shapes.add(voicing.frets)
            seen_positions.add(position)
            if len(selected) >= max_results:
                return tuple(selected)
    return tuple(selected)
