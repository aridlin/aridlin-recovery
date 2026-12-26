# Designing with Dither Press

[Kit and runnable examples](README.md) · [Screen Lab](studio.py) · [Web starter](web/index.html)

Think of the surface as a two-color print. The dark green is the stock, cream carries the information and a brighter green responds to input. A narrow strip of broken ink along an edge can describe a whole panel. Leave the space where people read, type and compare values quiet.

## Do this first

1. **Write the task as a short title.** “Compare files” gives you two sources, one action and a result. Lay those out before choosing a pattern.
2. **Choose the reading order.** Put the object first, its state beside it and its actions within reach. Make Tab follow that order.
3. **Draw the boundaries.** Place one fine outline around each related group. Align the heading, first field and last action. Add one stronger registration mark where the group starts.
4. **Give the ink a job.** A pattern can identify a medium, show progress, mark the edge of a field or tie a list together. For a decorative print, pick one uninterrupted area.
5. **Leave the keyboard somewhere sensible.** Start on the first editable field or the safe action. Walk the screen with the pointer parked over a different control.

## Read a finished screen

![Screen Lab with six screen choices, one enlarged cell, a tiled proof and export buttons](studio.png)

- **Top edge** — The three strokes and title identify the application. The uninterrupted masthead doubles as a drag handle. The three window controls sit outside it.
- **Page** — One Archivo Black heading names the task. Reset sits across from it because it affects the entire page.
- **Left panel** — The six samples share the same density ramp. The square and left rule identify the selected family even when the slider has keyboard focus.
- **Right panel** — There are two ways to inspect the same data. The grid exposes the 64 cells. The repeat shows what the pattern looks like at scale. Ink coverage stays next to the slider.
- **Bottom edge** — A short status line echoes the selection and acknowledges a copy. Nothing shifts when the message changes.

For a new screen, replace the panels with your own content and keep these relationships. The two-column split suits a choice and its consequence. A report that reads from top to bottom can use a single full-width sheet.

## Buttons and focus

![The same Copy key at rest, as primary, under the pointer, focused, pressed and disabled](states.png)

The six examples come from [the actual Key widget](states.py). Run `python states.py` to regenerate the strip. A **primary** key keeps a dark face with brighter lettering. **Hover** lifts the surface. **Focus** reverses the ink. **Press** flashes cream. A **disabled** key loses the printed band. Selection belongs to the underlying data and can survive all six states.

| Situation | Don’t | Do instead |
| --- | --- | --- |
| First action | Paint the first key solid green on every page. | Use `primary=True` for emphasis. Let the focused key own the bright fill. |
| Pointer parked over a key | Move focus back to the pointer on every repaint. | Change hover locally. Leave Enter bound to the keyboard target. |
| Selected row | Make the row lose its identity when Tab reaches a toolbar. | Keep a check, square or left rule on the selected object. Draw a separate focus edge. |
| Two-state preference | Use an ambiguous “Toggle” action. | Label the property, such as “Reverse ink”. Move the switch and expose the checked state. |
| Shortcut | Put the only path to a common action inside a right-click menu. | Give it a visible key and reuse the same callback for the menu and shortcut. |
| Unavailable action | Leave a dead button at full strength. | Disable it. If the reason is unclear, name the prerequisite near the control. |

## Shape, type and density

| Situation | Don’t | Do instead |
| --- | --- | --- |
| Framing | Put every row inside a separate heavy box. | Use one 1 px outline, two short corner marks and inset separators. Clip the top right and bottom left of the group. |
| Cutting corners | Cut through the first and last characters of a field. | Start with an 8–10 px cut, 13 px horizontal inset and a taller line box. Check a string with descenders and accents. |
| Hierarchy | Set headings, paths and instructions all in heavy capitals. | Use Archivo Black for the page title. Set paths and values in IBM Plex Mono with the original case. |
| Tight space | Shrink the text until every column fits. | Drop secondary decoration, stack controls, then wrap. Elide a path in the middle only if the full value remains available to copy. |
| Work surfaces | Use the thin rule color for essential text. | Use cream for values, mint for metadata and leaf for interaction. Check the same values against the reversed face. |
| Icons | Stamp the same disk on every volume. | Match the medium with `Platter`. Pair a device glyph with its name. Give a lone icon a tooltip and accessible name. |

**Starting dimensions** in logical pixels give the desktop a consistent rhythm. Try a 40–42 px title, a 13 px bold label and a 14–16 px value. Use 8–14 px between related controls and 24–32 px between sections. A compact key is about 38 px high. The standard action is about 49 px. At narrower widths check the actual font metrics before reducing any inset.

## How to place dither

A screen is an ordered set of points in an 8 × 8 tile. Density 1 prints the first 8 points. Density 4 prints 32. Density 8 prints all 64 and hides the family. To compare shapes, start in the middle. To see the full repeat, view it at 1×.

| Family | Try it on | What to watch |
| --- | --- | --- |
| Checks | Broad, still planes | High coverage can compete with small type. |
| Bars | Long horizontal rules | Keep a common origin across adjacent segments. |
| Broken bars | A narrow vertical rail or key edge | Leave room for several repeats. |
| Rising | A forward action or cut corner | Follow the slope of the cut. |
| Falling | The opposite edge or a returning movement | Intersecting diagonals create a much louder patch. |
| Dots | A fade, meter or quiet backing | Reduce coverage before it reaches type. |

| Situation | Don’t | Do instead |
| --- | --- | --- |
| Multi-row list | Paste the same cropped artwork on the right of each row. | Generate one field in panel coordinates. Reveal a slice on hover, with the origin fixed. See `RowSheet` in [results.py](results.py). |
| Printed illustration | Run a high-density screen behind body copy. | End the field in a gutter. Use a solid underlay for the text. |
| High DPI | Stretch a saved screenshot to fill a larger display. | Recompute geometry for the output and repeat a small tile at integer scale. Inspect both 1× and 2×. |
| Motion | Randomize the tile phase on every frame. | Derive the phase once from the subject. Animate a clip, a short sweep or measured progress. |
| Texture everywhere | Stack stripes, dots and a fold on every control. | Give the page one large print. Echo it on controls with a 4–12 px strip. |

## Feedback and safety

| Situation | Don’t | Do instead |
| --- | --- | --- |
| Reading data | Interrupt each refresh with a red confirmation. | Refresh in place. Reserve the warning sheet for an action with consequences. |
| Confirmation | Ask “Are you sure?” with Yes focused. | Name the object, consequence and recovery option. Use a verb like “Remove” and focus Cancel. |
| Progress | Invent a percentage or leave a meter running after failure. | Use `meter.set(-1)` for unknown duration, a fraction for measured work and a final state on every exit. |
| Result | Show a raw log as the only answer or rely on red versus green. | Put the outcome and target first. Show relevant values, an actionable next step and optional copyable details. |
| Empty result | Render a blank frame or a generic failure. | Distinguish “No files here” from “No matches” and “Couldn’t open folder”. Offer the relevant action. |
| Reduced motion | Remove the indicator when disabling its animation. | Keep the static mark, label and focus edge. Run the same task with motion off. |

## Quick acceptance pass

- Park the pointer over one key. Tab to another, press Enter, then return with Shift+Tab. Check which action ran.
- Scroll a long list, select an item and open its menu. Escape should return to a visible, identifiable selection.
- Try `Łódź`, `gjpqy`, a long file name, an empty value and a value containing angle brackets. Check the smallest window and a scaled display.
- Compare a busy operation, a completed one and a failure. Close a warning with Escape and verify that the underlying data is unchanged.
- Launch with `ARID_REDUCED_MOTION=1`. On the web, enable the system reduced-motion preference. Check that the selected object and keyboard target remain easy to find.
