# Dither Press

Dither Press is the interface language of Aridlin Recovery. Heavy display type sets the hierarchy. Thin clipped frames hold the working controls together. Small repeating patterns carry the texture from the window edges into fields, keys and meters.

**[Read the visual guide and paired do’s and don’ts](GUIDE.md)** · [Qt components](components.py) · [Browser example](web/index.html) · [Colors and type](#visual-language) · [All modules](#component-map)

| I want to… | Start here |
| --- | --- |
| Explore the suite’s controls | Run `python gallery.py`. The data stays local to the example. |
| Build a desktop window | Copy the [first panel](#build-a-first-panel), then add controls to `window.body`. |
| Make a repeating pattern | Run `python studio.py` or choose **Screen Lab** in the gallery. |
| Style a website | Open [Type Proof](web/index.html) from a local copy. It works without a build step. |
| Match the shell or editor | See [Ghostty](#terminals), [Hyprland](#printed-window-backdrops) and [Neovim](press.lua). |
| Build a Windows Forms tool | See the [C# example](#windows-forms). |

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

Save this as `example.py` beside `gallery.py` and run `python example.py`. The panel updates a sample label in memory. The shell supplies the title bar, move and resize handles, print, margins and status line.

```python
from components import PressWindow, PressPanel, PressToggle, application, run
from fields import PressLine
from instruments import Key

app = application()
window = PressWindow("WORKSHOP", "LABELS")
window.resize(660, 464)
panel = PressPanel("VOLUME LABEL")
name = PressLine("Studio")
name.setAccessibleName("Volume label")
name.setMaxLength(32)
upper = PressToggle("Uppercase")

def apply_label():
    value = name.text().strip() or "Untitled"
    window.status.setText(value.upper() if upper.isChecked() else value)

panel.body.addWidget(name)
panel.body.addWidget(upper)
panel.body.addStretch()
panel.body.addWidget(Key("APPLY", apply_label, "verify", primary=True))
window.body.addWidget(panel)
name.returnPressed.connect(apply_label)
name.setFocus()
apply_label()
raise SystemExit(run(app, window))
```

Use `application()` once at startup. It loads the three bundled fonts and configures Fusion, menus and scrollbars. An existing Qt application can reuse the controls directly after loading the fonts. Keep its existing event loop. The standalone `run()` helper owns the application and releases it on exit.

### Add a control or a confirmation

| Component | How to use it |
| --- | --- |
| `PressWindow(title, section)` | Put pages in `.body`, change `.status` with `setText()` and append right-aligned details to `.footer`. Keep interactive controls below the masthead’s drag area. |
| `PressPanel(title)` | Add a short value to `.heading` and widgets or nested layouts to `.body`. A group shares one continuous outline. |
| `PressToggle(text, checked=False)` | Read `.isChecked()` or connect `.toggled` to a function taking a Boolean. Space changes the value. |
| `StepSlider(name, minimum=0, maximum=8, value=4)` | Use `.valueChanged` to keep a visible number in sync. The name is exposed to assistive technology. Arrow keys move one step. |
| `Confirm(parent, title, detail, action, icon, warning)` | Cancel starts focused. Escape rejects. Perform the action only after acceptance. |
| `label(text, size=13, tint=mint, display=False)` | Use for plain text including user input. Set `.setWordWrap(True)` for multi-line content. |

For a settings panel, insert this before `panel.body.addStretch()` in the first example.

```python
from components import StepSlider, label
from instruments import font

size = StepSlider("Type size", 12, 32, 16)
reading = label("16 px")
def resize_type(value):
    name.setFont(font(value))
    reading.setText(f"{value} px")

size.valueChanged.connect(resize_type)
resize_type(size.value())
panel.heading.addWidget(reading)
panel.body.addWidget(size)
```

For a consequential operation, call a confirmation from the triggering button’s slot. The caller decides what acceptance does.

```python
from components import Confirm

def remove_proof(window, remove):
    sheet = Confirm(window, "REMOVE PROOF?",
                    "Remove “Booklet” from this queue? The original file stays in place.",
                    "REMOVE", "delete", warning=True)
    accepted = sheet.exec() == sheet.DialogCode.Accepted
    sheet.deleteLater()
    if accepted:
        remove()
```

## Screen Lab

![Pattern choices, step slider, switch and two views of a screen](studio.png)

Use the arrow keys inside the six choices. Adjust coverage, change the ink or reverse paper and ink. The left grid magnifies one cell. The right area repeats it. Zoom affects only the proof.

- **Copy Qt** provides the body of a PyQt6 `paintEvent`. Keep [dumbass.py](dumbass.py) on the import path.
- **Copy CSS** provides a `.press` rule with an embedded 8 × 8 SVG. It can stand alone in a stylesheet. Sites with a restrictive image policy may need to serve the SVG as a local asset.
- **Reset** returns to broken bars at 50% coverage with leaf ink and a 2× preview. For a fresh screenshot use `python studio.py --preview`.

## Browser starter

![Type Proof in a browser with editable text, face, size and reverse ink](web/preview.png)

Open [web/index.html](web/index.html) locally to try the type controls and copy the resulting CSS declarations. The text area selects the output if browser clipboard access is unavailable. The example stacks its two panels below 761 px.

Copy [web/press.css](web/press.css) and the [art directory](art/) with their relative paths intact. Adjust the font URLs if you move them. The stylesheet scopes the controls to a `.dp` ancestor. The working example includes a masthead, a labeled input, select, range, toggle, icon buttons and status feedback. The styles work with ordinary HTML controls.

```html
<link rel="stylesheet" href="web/press.css">
<div class="dp">
  <form class="panel">
    <h2>LABEL</h2>
    <label class="field">
      <span class="caption">NAME</span>
      <input class="input" name="label" value="Studio">
    </label>
    <label class="toggle"><input type="checkbox" name="upper">Uppercase</label>
    <button class="key" type="reset">RESET</button>
  </form>
</div>
```

## Integrating the Qt files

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
| [components.py](components.py), [titlebar.py](titlebar.py) | Application setup, window chrome, framed groups, check boxes, sliders, text and confirmations. |
| [studio.py](studio.py) | `ScreenChoice` radio tiles, `Proof` preview, `css_rule` and `qt_code` exporters. |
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


## Maintaining the kit

`python3 tools/export-style.py` in the repository root refreshes the shared controls, title bar, artwork and terminal preset from the suite. Edit their originals in `live/`, `desktop/`, `art/` or the Ghostty overlay first. The kit’s own compositions, gallery and web starter live here. Run `python3 tools/export-style.py --check` and `python3 -B tests/test_dither_press.py` from the repository root. Regenerate the desktop images inside this directory with `python gallery.py --preview`, `python studio.py --preview` and `python states.py`.

## Rights and dependencies

The Archivo Black and IBM Plex Mono fonts include their SIL Open Font License 1.1 notices in [archivoblack-OFL.txt](art/archivoblack-OFL.txt) and [ibmplexmono-OFL.txt](art/ibmplexmono-OFL.txt). Preserve the applicable notices when redistributing fonts. Those licenses apply to the fonts. This guide grants no additional rights to the code, artwork, name or other assets. Check the original project's permissions and the terms for your chosen PyQt6, Qt and optional Neovim installations before distributing a derivative.
