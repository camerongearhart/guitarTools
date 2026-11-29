import unittest

from chord_finder import find_voicings, required_intervals
from chord_tool import load_chord_templates
from scale_tool import parse_note


class ChordFinderTests(unittest.TestCase):
    def test_standard_c_major_shape_is_found(self):
        shapes = find_voicings(["E", "A", "D", "G", "B", "E"], "C", "")
        self.assertTrue(shapes)
        self.assertEqual(shapes[0].frets, (None, 3, 2, 0, 1, 0))

    def test_shapes_fit_chord_and_hand_span(self):
        tuning = ["F#", "B", "E", "A", "D", "G", "B", "E"]
        chord = next(item for item in load_chord_templates() if item.symbol == "m7")
        required = required_intervals(chord)
        root_pitch = parse_note("A").pitch_class
        target = set(chord.intervals)
        for shape in find_voicings(tuning, "A", "m7", max_fret=15):
            self.assertEqual(len(shape.frets), 8)
            sounded = [
                (parse_note(note).pitch_class + fret - root_pitch) % 12
                for note, fret in zip(tuning, shape.frets) if fret is not None
            ]
            self.assertTrue(set(sounded).issubset(target))
            self.assertTrue(required.issubset(set(sounded)))
            fretted = [fret for fret in shape.frets if fret is not None and fret > 0]
            self.assertLessEqual(max(fretted) - min(fretted), 3)

    def test_catalog_finds_shapes_in_standard_tuning(self):
        tuning = ["E", "A", "D", "G", "B", "E"]
        for template in load_chord_templates():
            with self.subTest(chord=template.symbol):
                self.assertTrue(find_voicings(tuning, "C", template.symbol))


if __name__ == "__main__":
    unittest.main()
