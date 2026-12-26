# Dither Press

A desktop interface kit from Aridlin Recovery. The gallery runs on local sample values. It does not open a disk, start a service, or change any accounts.

![Dither Press component gallery](preview.png)

## Run the gallery

Copy this entire directory, including `art/`, into a working directory of your choice. Run these commands from the copy. The Qt components use sibling imports, so keep the modules together.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install PyQt6
python gallery.py
```

With a working Python 3.11+ and PyQt6 installation, only the last command is needed. The gallery uses Qt's Fusion style and loads the bundled fonts at runtime. To regenerate the screenshot without a display, run `python gallery.py --preview`. It writes `preview.png` next to the script.

- **Controls** lets you type a label, switch the animated disk to Windows, USB or SD media, open a menu or dialog, and toggle between finite and indeterminate progress. A right-click on the volume strip also opens the menu.
- **Dither** lets you change the masthead pattern using any of the six screens.
- **Color & type** shows both typefaces and selectable color values.
- **Data views** switches between an inventory, identity tiles and two result states.

## Build a first panel

Place this example beside `gallery.py`. Qt needs an application before any widget or cached pixmap is created.

```python
import sys
from PyQt6.QtGui import QFontDatabase
from PyQt6.QtWidgets import QApplication, QVBoxLayout
from fields import PressLine, PressOutput
from instruments import Frame, Key, Meter, art, font

app = QApplication(sys.argv)
app.setStyle("Fusion")
for path in art.glob("*.ttf"):
    if QFontDatabase.addApplicationFont(str(path)) < 0:
        raise RuntimeError(f"Unable to load {path}")
app.setFont(font(14))

window = Frame()
window.resize(680, 440)
layout = QVBoxLayout(window)
layout.setContentsMargins(40, 88, 40, 84)
name = PressLine("Studio")
name.setAccessibleName("Label")
result = PressOutput()
result.setReadOnly(True)
result.setAccessibleName("Preview")
meter = Meter()

def preview():
    result.setPlainText(name.text())
    meter.set(1)

for widget in (name, Key("PREVIEW", preview, "play", primary=True), meter, result):
    layout.addWidget(widget)
name.returnPressed.connect(preview)
window.show()
sys.exit(app.exec())
```

For a larger project, place the folder on the Python module search path before importing its modules. Avoid importing a second module named `fields`, `results` or `instruments` from the same search path. To distribute it as a Python package, change the sibling imports consistently to relative imports and include the font and artwork files as package data.

## Visual language

The design uses solid ink, clipped contours, oversize type and halftone fields. The content should stay readable even if all the artwork is covered.

| Token | Color | Role |
| --- | --- | --- |
| `bg` | `#031c10` | Canvas and type on bright controls |
| `dark` | `#092c1a` | Resting keys and raised areas |
| `line` | `#216c41` | Fine rules and low-contrast boundaries |
| `mint` | `#abcbab` | Secondary labels, units and paths |
| `leaf` | `#86ee76` | Focus, active volume, motion and primary actions |
| `cream` | `#f4f1d9` | Headings, essential data and pressed states |

Reserve the red dialog variant for work with consequences. Use `PressDialog(parent, warning=True)` and explain the consequence in plain language. Always pair status color with an icon and a visible result. Keep the safe choice focused when a dialog opens.

### Type and space

Use `font(40, True, True)` for a short page title. Archivo Black uses tracking of −0.045 times its pixel size. IBM Plex Mono is the working face. Try `font(14)` for values and `font(12, True)` for small labels. Use title case for names and retain the original case of paths. Use capitals sparingly for short actions and section names.

A `Frame` paints its own registration marks, rails and corner artwork. Leave the first 72 pixels and last 64 pixels for the header and footer. Start the header label at x = 85 to clear the three strokes. The example uses an extra 16–20 pixels of breathing room. Group controls with 8–14 pixels of space and separate larger sections with 24–32 pixels. Align a cut corner to a shared edge. Stop any illustration before it crosses text.

### Print and motion

`dumbass.py` ports Aridlin’s **Dumb-ass Dither** screen generator. Each 8 × 8 tile uses one of nine coverage steps. A density of 0 is transparent, 4 lights 32 samples and 8 fills the tile. The six families are `CHECKS`, `HORIZONTAL`, `VERTICAL` (broken bars), `RISING`, `FALLING` and `DOTS`. Reuse the cached pixmaps without painting onto them.

```python
# Inside paintEvent, with a QPainter named painter.
import dumbass
from instruments import leaf

ink = dumbass.tile(dumbass.VERTICAL, 4, leaf)
painter.drawTiledPixmap(0, 0, 160, 24, ink)
painter.drawPixmap(0, 32, dumbass.gradient(320, 48, leaf, dumbass.RISING))
```

Generate each pattern at the final drawing size. Keep its origin stable across frames. Draw `press_mast.png` at a header's trailing edge, `press_fold.png` in a clipped corner and `press_rule.png` along a dividing line. Use sparse coverage under secondary information and leave dense text on solid paper.

Keys sweep once on hover. The field edges respond to focus while the native Qt editor handles text, selection and input methods. For a page change, call `PressReveal(stack)` immediately before `stack.setCurrentIndex(index)`. The overlay briefly carries the outgoing page as the new one appears. Avoid re-triggering it while streaming updates. Use `meter.set(0.64)` for measured progress and `meter.set(-1)` when the duration is unknown. Stop the repeating animation with a nonnegative value when the operation ends.

## Component map

| Module | Use |
| --- | --- |
| `instruments.py` | `Frame`, `PrintedPanel`, `Key`, `Meter`, `PressReveal`, palette, typography and vector icons |
| `fields.py` | `PressLine`, `PressCombo` and `PressOutput` retain the corresponding native Qt APIs. Call `install(app)` once before creating widgets to add edge treatments to ordinary Qt inputs as well. |
| `pressmenu.py` | `PressMenu(parent, title, symbol)` uses regular QAction objects. Add icons and callbacks with `addAction`, then open the menu at a global point with `exec`. |
| `pressdialog.py` | `PressDialog` provides the frameless sheet. Supply a layout, title, content and explicit accept and cancel controls. |
| `platters.py`, `volumes.py` | `Platter` paints the current medium. The gallery supplies a minimal pane and explicit sample kinds. For a live Linux volume, call `setVolume(QStorageInfo(path))` on navigation. Classification inspects the mounted filesystem and Linux sysfs. |
| `statusviews.py` | `Snapshot.display` renders grouped records. `HardwareView` and `NetworkView` consume data supplied by a caller. |
| `results.py` | `AccountTiles` and report renderers organize structured state, roles and comparison results. |
| `checkview.py` | `Result(title, passed, rows)` displays arbitrary pairs of labels and values. The dedicated check and verification views parse the Recovery output formats. |
| `press.lua` | Standalone Neovim theme and status line with Ctrl+S to write and Ctrl+Q to quit. Preview with `nvim -u ./press.lua -i NONE -n -- example.txt`. |

For icons, call `drawicon(painter, "folder", x, y, 20, leaf)`. The artwork is normalized to a 24-unit square. Other examples include `disk`, `usb`, `sd`, `net`, `verify`, `user`, `copy`, `history` and `reload`. Give icon-only buttons accessible names and tooltips.

### Selectable account cards

Pass `AccountTiles` a list of tuples containing a hexadecimal RID string, display name, account state and administrator flag. The selected card keeps its checkmark when focus moves. `selected_user()` returns the tuple or `None` until the user selects a card. Supplying `on_action` adds an **Actions** button to every card and enables Enter on the selected card.

```python
from results import AccountTiles

cards = AccountTiles(
    [('000003E9', 'Morgan', 'enabled', False),
     ('000003EA', 'Workshop', 'disabled', True)],
    on_action=lambda account: print(account[1]),
)
layout.addWidget(cards)
```

## Rights and dependencies

The Archivo Black and IBM Plex Mono fonts include their SIL Open Font License 1.1 notices in [archivoblack-OFL.txt](art/archivoblack-OFL.txt) and [ibmplexmono-OFL.txt](art/ibmplexmono-OFL.txt). Preserve the applicable notices when redistributing fonts. Those licenses apply to the fonts. This guide grants no additional rights to the code, artwork, name or other assets. Check the original project's permissions and the terms for your chosen PyQt6, Qt and optional Neovim installations before distributing a derivative.

## Panels and reports

Give each related set of rows one clipped frame. Call `fields.frame(scroll)` on the scroll area so the frame stays put. Reserve the high contrast accent for the active pane. The panel outline uses a 1 px rule with small 2 px corner marks. A 14 px cut at the top right and bottom left echoes the field shapes. Short separators end inside the frame. Use a single pattern in panel coordinates so the linework crosses row boundaries.

```python
from instruments import leaf, mint
from results import report

sheet = report([
    ('SOURCE', 'Working folder', leaf),
    ('ARCHIVE', 'External drive', mint),
    ('CHECK', 'Files match', leaf),
])
layout.addWidget(sheet)
```

`RowSheet` derives a phase from the heading and samples a curved field using four of the six screens. The gutter takes up to a fifth of the width and stops at 235 px. Text wraps inside the remaining area. Hover reveals a stronger slice of the same field. Large sheets repeat after 2048 px to bound the raster cache. For a new component, paint the cached pixmap with `contours(width, height, ink, phase)` from `dumbass.py`. Use a stable phase for a subject, for example a disk or account. Reserve animated work for changes in focus, movement or progress.

## Terminals

The [Ghostty preset](ghostty/config.ghostty) and [shader](ghostty/press-warp.glsl) belong in the same directory. To try the effect in an existing configuration, copy the shader and merge the padding, custom shader and animation settings. Install JetBrainsMono Nerd Font for the prompt symbols. The frame uses the empty space outside the terminal grid. A right-edge pointer follows the cursor row, and a moving density peak on the bottom rule marks its column. The header loses contrast on blur. The warp samples the current and previous cursor positions, attenuates the trail over foreground ink and settles in at most 330 ms. Disable the custom shader to keep the palette on a slower renderer.

## Windows Forms

Compile [Press.cs](Press.cs) with references to System.Drawing and System.Windows.Forms. The Windows controls share the green ink, corner cuts, stencil icons, staggered dots, tab order and keyboard activation. A small form can reuse the same drawing functions.

```csharp
BackColor = Press.Ink;
Paint += (sender, args) => Press.Frame(args.Graphics, ClientSize);
var open = new PressButton("open") {
    Text = "OPEN", Left = 24, Top = 36, Width = 150, Height = 42,
    ForeColor = Press.Paper, BackColor = Press.Ink
};
Controls.Add(open);
```

## Printed window backdrops

The [Hyprland shaders](hyprland/README.md) print an eight-pixel rising
screen behind translucent windows and add screened corner details to
borders. The [Ghostty shader](ghostty/press-warp.glsl) runs independently.
It uses packed 8 × 8 thresholds from `dumbass.py` for the printed frame,
cursor trail and a subtle dotted field at `background-opacity = 0.85`.
For a quieter idle terminal, set `custom-shader-animation = false`.
This keeps the frame but limits animation to terminal redraws.

### Reduced motion

Set `ARID_REDUCED_MOTION=1` before launch or use `instruments.set_reduced_motion(True)` before creating widgets. This skips new reveal sweeps, hover pulses, focus accents and platter rotation while preserving static focus and selection indicators.
