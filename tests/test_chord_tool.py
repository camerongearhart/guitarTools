import unittest

from chord_tool import analyze_chord, load_chord_templates
from scale_tool import SHARP_NAMES


TUNING = ["E", "A", "D", "G", "B", "E"]


class ChordToolTests(unittest.TestCase):
    def test_library_loads(self):
        self.assertGreaterEqual(len(load_chord_templates()), 25)

    def test_same_name_across_inversions(self):
        chord = analyze_chord(TUNING, [None, 3, 2, 0, 1, 0])
        self.assertEqual(chord.names[:2], ("C", "Cmaj"))
        inverted = analyze_chord(TUNING, [0, 3, 2, 0, 1, 0])
        self.assertEqual(inverted.names, chord.names)

    def test_multiple_interpretations_and_forced_root(self):
        frets = [None, 3, 2, 0, 1, 5]  # C E G C A
        automatic = analyze_chord(TUNING, frets)
        self.assertIn("C6", automatic.names)
        self.assertIn("Am7", automatic.names)
        forced = analyze_chord(TUNING, frets, "A")
        self.assertEqual(forced.names[0], "Am7")
        self.assertNotIn("C6", forced.names)

    def test_forced_root_can_name_rootless_voicing(self):
        chord = analyze_chord(TUNING, [0, None, 0, 0, 0, 10], "C")
        self.assertEqual(chord.names[0], "Cmaj9(no root)")

    def test_fret_selection_matches_string_count(self):
        with self.assertRaises(ValueError):
            analyze_chord(TUNING, [0, 1])

    def test_chord_notes_and_bass_use_chord_spelling(self):
        e_major = analyze_chord(TUNING, [0, 2, 2, 1, 0, 0])
        self.assertEqual(e_major.names[0], "E")
        self.assertIn("G#", e_major.notes)
        self.assertNotIn("Ab", e_major.notes)
        e_over_g_sharp = analyze_chord(TUNING, [4, 2, 2, 1, 0, 0])
        self.assertEqual(e_over_g_sharp.names, e_major.names)

    def test_unusual_set_gets_constructed_chord_symbol(self):
        unusual = analyze_chord(["C", "Db", "E", "Gb"], [0, 0, 0, 0], "C")
        self.assertEqual(unusual.names[0], "C(b5,addb9)")
        single = analyze_chord(["C"], [0])
        self.assertEqual(single.names[0], "C(no3,no5)")

    def test_every_nonempty_pitch_class_set_receives_a_name(self):
        for mask in range(1, 1 << 12):
            tuning = [SHARP_NAMES[index] for index in range(12) if mask & (1 << index)]
            frets = [0] * len(tuning)
            self.assertTrue(analyze_chord(tuning, frets).names)
            self.assertTrue(analyze_chord(tuning, frets, "C").names)


if __name__ == "__main__":
    unittest.main()
