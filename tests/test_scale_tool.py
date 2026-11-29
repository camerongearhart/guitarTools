import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from scale_tool import (
    load_scale_library,
    make_diagram,
    make_marker_bitmap,
    parse_tuning,
    positions,
    save_custom_scale,
)
from scale_view import display_degree, fit_board


WORKSPACE = Path(__file__).resolve().parents[1]


class ScaleToolTests(unittest.TestCase):
    def test_pitch_class_tuning_and_extended_range(self):
        tuning = parse_tuning(["F#", "B", "E", "A", "D", "G", "B", "E"])
        self.assertEqual(len(tuning), 8)
        self.assertEqual([note.pitch_class for note in tuning], [6, 11, 4, 9, 2, 7, 11, 4])
        with self.assertRaises(ValueError):
            parse_tuning(["E2", "A"])

    def test_family_modes_are_derived_correctly(self):
        library = load_scale_library()
        self.assertGreaterEqual(sum(map(len, library.values())), 30)
        major = {item.name: item for item in library["Major modes"]}
        self.assertEqual(major["Dorian"].intervals, (0, 2, 3, 5, 7, 9, 10))
        self.assertEqual(major["Dorian"].degrees, ("1", "2", "♭3", "4", "5", "6", "♭7"))
        harmonic = {item.name: item for item in library["Harmonic minor modes"]}
        self.assertEqual(harmonic["Phrygian dominant"].intervals, (0, 1, 4, 5, 7, 8, 10))

    def test_every_catalog_scale_has_distinct_degree_colors(self):
        for group in load_scale_library().values():
            for scale in group:
                with self.subTest(scale=scale.name):
                    diagram = make_diagram(["E", "A", "D", "G", "B", "E"], "C", scale.name, 12)
                    self.assertEqual(len({note.color for note in diagram.notes}), len(diagram.notes))

    def test_note_mapping_and_spelling(self):
        major = make_diagram(["E", "A", "D", "G", "B", "E"], "C", "Ionian (major)", 1)
        found = {(row, fret): note.degree for row, fret, note in positions(major)}
        self.assertEqual(found[(0, 0)], "3")
        self.assertEqual(found[(0, 1)], "4")
        minor = make_diagram(["E", "A", "D", "G", "B", "E"], "C", "Aeolian (natural minor)", 12)
        self.assertEqual([note.label for note in minor.notes], ["C", "D", "Eb", "F", "G", "Ab", "Bb"])

    def test_circle_bitmap_has_smooth_alpha_edge(self):
        bitmap = make_marker_bitmap("#f17381", 42)
        alpha = bitmap.getchannel("A")
        self.assertEqual(alpha.getpixel((0, 0)), 0)
        self.assertEqual(alpha.getpixel((21, 21)), 255)
        self.assertTrue(any(0 < value < 255 for value in alpha.getdata()))

    def test_degree_focus_reduces_other_markers_opacity(self):
        normal = make_marker_bitmap("#f17381", 42, "normal")
        dimmed = make_marker_bitmap("#f17381", 42, "dimmed")
        selected = make_marker_bitmap("#f17381", 42, "selected")
        self.assertLess(dimmed.getpixel((21, 21))[3], normal.getpixel((21, 21))[3])
        self.assertNotEqual(selected.getpixel((21, 2)), normal.getpixel((21, 2)))

    def test_extended_board_fits_without_scrolling(self):
        diagram = make_diagram(["F#", "B", "E", "A", "D", "G", "B", "E"], "C", "Ionian (major)", 24)
        layout = fit_board(diagram, 776, 312)
        self.assertLess(layout.board_end, layout.width)
        self.assertLess(layout.top + 7 * layout.gap + layout.marker_size / 2, layout.legend_y)
        self.assertEqual(display_degree(diagram.notes[0].degree), "R")

    def test_custom_scale_is_saved_and_loaded(self):
        with TemporaryDirectory(dir=WORKSPACE) as directory:
            self.assertTrue(Path(directory).resolve().is_relative_to(WORKSPACE.resolve()))
            path = Path(directory) / "custom_scales.json"
            with patch("scale_tool.CUSTOM_SCALE_PATH", path):
                load_scale_library.cache_clear()
                try:
                    save_custom_scale("My scale", (0, 2, 3, 5, 7, 9, 10))
                    library = load_scale_library()
                    self.assertEqual(library["Custom scales"][0].intervals, (0, 2, 3, 5, 7, 9, 10))
                    diagram = make_diagram(["E", "A", "D", "G", "B", "E"], "C", "My scale", 12)
                    self.assertEqual(len(diagram.notes), 7)
                    with self.assertRaises(ValueError):
                        save_custom_scale("My scale", (0, 2, 4))
                finally:
                    load_scale_library.cache_clear()

    def test_custom_scale_can_use_all_twelve_pitches(self):
        with TemporaryDirectory(dir=WORKSPACE) as directory:
            self.assertTrue(Path(directory).resolve().is_relative_to(WORKSPACE.resolve()))
            path = Path(directory) / "custom_scales.json"
            with patch("scale_tool.CUSTOM_SCALE_PATH", path):
                load_scale_library.cache_clear()
                try:
                    save_custom_scale("Chromatic custom", tuple(range(12)))
                    diagram = make_diagram(["E", "A", "D", "G", "B", "E"], "C", "Chromatic custom", 12)
                    self.assertEqual(len({note.color for note in diagram.notes}), 12)
                    layout = fit_board(diagram, 820, 620)
                    self.assertEqual(layout.legend_columns, 6)
                finally:
                    load_scale_library.cache_clear()


if __name__ == "__main__":
    unittest.main()
