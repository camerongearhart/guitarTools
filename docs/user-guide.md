# User guide

## Shared fretboard controls

Each tab starts with standard six-string tuning and 15 visible frets. Choose a **Tuning** preset, or click a note label at the left of any string to choose that string's pitch. Changing an individual string marks the tuning as **Custom**. The preset list includes standard, Drop D, DADGAD, Open G, and seven- and eight-string standard tunings.

Enter a number in **Strings** to show 1–16 strings. New strings are added below the existing strings, tuned a fourth below the previous lowest string; reducing the count removes strings from the low end. Enter 1–24 in **Frets**. An invalid number is reset when you press Enter or move focus away.

Each tab has its own tuning and string count. Changing one tab does not change the others. The highest string appears at the top of each diagram, although tuning presets are defined from lowest to highest string.

The app uses pitch classes, not octaves. For example, E2 and E3 both appear as `E`. Sharps and flats are available in the string-note menus.

## Scale diagram

1. Open **Scale** and choose a family, then a scale or mode from its submenu.
2. Choose **Root** and the number of **Frets** to display.
3. Read the colored circles across the fretboard. `R` marks the root; the remaining circles show scale degrees. The legend along the bottom pairs each degree with its note name.
4. Click any circle or its legend entry to highlight all positions of that degree. Click it again to clear the highlight.

### Create a custom scale

Open **Scale → Create custom scale…**. Enter a unique name, then select the notes relative to the currently chosen root. The root is always included; select at least one other note. Saving adds the scale under **Custom scales**, selects it, and writes it to the local `custom_scales.json` file. Names can be up to 40 characters. The saved intervals are relative to the root, so you can use the scale with another root later.

The custom scale file is ignored by Git. To move your scales to another computer, copy `custom_scales.json` yourself. To add scales to the shared built-in catalog instead, see the [developer guide](development.md#scale-catalog).

## Chord analyzer

Click an open-string position or a fret position to select one note on a string. Click the same position again to clear that string, or click a different position on it to replace the note. Unselected strings are left out of the analysis.

The primary chord name appears beneath the fretboard, followed by other names when available. **Chord root** defaults to **Auto**. Choose a note there to interpret the selected pitch set against that root, including a root that is not among the played notes.

The analyzer compares pitch classes with the chord catalog, includes common symbol aliases, and omits inversion suffixes. If the set does not match a catalog chord, it builds a descriptive symbol with additions, alterations, or omitted tones. Repeated notes in different octaves do not create a different chord name.

## Chord finder

Choose **Root** and **Chord**, then use the numbered **Voicings** buttons to switch between the returned shapes. A colored marker shows each sounding note; `×` marks a muted string. The finder shows up to six shapes for the selected tuning and fret range.

The search uses adjacent sounding strings, between two and six at a time, and keeps fretted notes within a four-fret window. It may omit some fifths or color tones where the chord quality remains clear. If it says **No playable shape in this fret range**, try more frets or another tuning. That message describes this search, not every possible guitar fingering.
