"""An interactive screen designer. Copy the Qt drawing snippet or a CSS rule."""
import os
from pathlib import Path
import sys
from urllib.parse import quote

from PyQt6.QtCore import Qt, QSize
from PyQt6.QtGui import QColor, QPainter, QRegion
from PyQt6.QtWidgets import (QApplication, QButtonGroup, QGridLayout, QHBoxLayout,
                             QRadioButton, QSizePolicy, QWidget)

import dumbass as screens
from components import PressWindow, PressPanel, PressToggle, StepSlider, application, label, run
from fields import PressCombo
from instruments import Key, bg, cream, font, leaf, line, mint, poly

FAMILIES = ('CHECKS', 'HORIZONTAL', 'VERTICAL', 'RISING', 'FALLING', 'DOTS')
NAMES = ('Checks', 'Bars', 'Broken bars', 'Rising', 'Falling', 'Dots')
INKS = {'Leaf': leaf, 'Cream': cream, 'Mint': mint, 'Line': line}


def css_rule(family, level, ink, paper):
    """Emit the exact 8 × 8 mask as a self-contained background."""
    path = ''.join(f'M{i%8} {i//8}h1v1h-1z' for i in screens.mask(family, level))
    svg = ('<svg xmlns="http://www.w3.org/2000/svg" width="8" height="8" '
           f'shape-rendering="crispEdges"><path fill="{ink}" d="{path}"/></svg>')
    return f'.press {{ background: {paper} url("data:image/svg+xml,{quote(svg, safe="")}") repeat; }}'


def qt_code(family, level, ink, paper):
    return f"""# Inside paintEvent(self, event)
from PyQt6.QtGui import QColor, QPainter
import dumbass

p = QPainter(self)
p.fillRect(self.rect(), QColor('{paper}'))
p.drawTiledPixmap(self.rect(), dumbass.tile(dumbass.{FAMILIES[family]}, {level}, '{ink}'))
p.end()"""


class ScreenChoice(QRadioButton):
    """A native radio choice with a screened sample and persistent selection."""
    def __init__(self, family):
        super().__init__(NAMES[family])
        self.family = family
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

    def sizeHint(self):
        return QSize(136, 88)

    def hitButton(self, pos):
        return self.rect().contains(pos)

    def paintEvent(self, event):
        p = QPainter(self)
        w, h = self.width()-1, self.height()-1
        face = cream if self.isDown() else leaf if self.hasFocus() else bg
        ink = bg if face != bg else leaf if self.isChecked() else mint
        edge = leaf if self.isChecked() or self.hasFocus() else mint if self.underMouse() else line
        p.setPen(QColor(edge))
        p.setBrush(QColor(face))
        p.drawPolygon(poly([(0, 0), (w-10, 0), (w, 10), (w, h), (0, h)]))
        p.setPen(QColor(ink))
        p.setFont(font(13, True))
        p.drawText(11, h-33, w-22, 30, Qt.AlignmentFlag.AlignVCenter, self.text())
        # Keep coverage fixed here so different screens remain identifiable at 0 and 8.
        for i in range(6):
            x = 10 + (w-20)*i//6
            end = 10 + (w-20)*(i+1)//6
            p.drawTiledPixmap(x, 10, end-x, h-45, screens.tile(self.family, i+1, ink), x, 0)
        if self.isChecked():
            p.fillRect(w-19, h-21, 8, 8, QColor(ink))
            p.fillRect(0, 0, 4, h, QColor(ink))
        p.end()


class Proof(QWidget):
    """Show the repeat at integer magnification beside a single enlarged cell."""
    def __init__(self):
        super().__init__()
        self.setMinimumSize(300, 116)
        self.setAccessibleName('Screen preview')
        self.spec = None

    def paintEvent(self, event):
        if self.spec is None:
            return
        family, level, ink, paper = self.spec
        p = QPainter(self)
        w, h = self.width(), self.height()
        z = min((h-24)//8, w//23, 24)
        side = z*8
        split = side+30
        p.fillRect(self.rect(), QColor(bg))
        x, y = 12, (h-side)//2
        p.fillRect(x, y, side, side, QColor(paper))
        for index in screens.mask(family, level):
            p.fillRect(x+index%8*z, y+index//8*z, z, z, QColor(ink))
        p.setPen(QColor(line))
        for i in range(9):
            p.drawLine(x+i*z, y, x+i*z, y+side)
            p.drawLine(x, y+i*z, x+side, y+i*z)
        p.setClipRegion(QRegion(poly([(split, 0), (w, 0), (w, h),
                                      (split, h), (split+18, h//2)]).toPolygon()))
        p.fillRect(self.rect(), QColor(paper))
        p.scale(self.zoom, self.zoom)
        p.drawTiledPixmap(self.rect(), screens.tile(family, level, ink))
        p.end()


class Studio(PressWindow):
    def __init__(self):
        super().__init__('DITHER PRESS', 'PATTERN EDITOR')
        self.setMinimumSize(840, 620)
        self.resize(1120, 720)
        title = QHBoxLayout()
        title.addWidget(label('SCREEN LAB', 42, cream, True))
        title.addStretch()
        self.reset = Key('RESET', self.defaults, 'reload', mini=True)
        self.reset.setFixedWidth(116)
        title.addWidget(self.reset)
        self.body.addLayout(title)
        columns = QHBoxLayout()
        columns.setSpacing(22)
        self.body.addLayout(columns, 1)

        choices = PressPanel('01   /   SCREEN')
        columns.addWidget(choices, 4)
        grid = QGridLayout()
        grid.setSpacing(10)
        self.group = QButtonGroup(self)
        for i in range(6):
            choice = ScreenChoice(i)
            self.group.addButton(choice, i)
            grid.addWidget(choice, i//2, i%2)
        choices.body.addLayout(grid)

        controls = PressPanel('02   /   PROOF')
        columns.addWidget(controls, 6)
        controls.heading.addWidget(label('ZOOM'))
        self.zoom = PressCombo()
        self.zoom.setAccessibleName('Preview zoom')
        self.zoom.addItems(['1×', '2×', '4×'])
        self.zoom.setFixedWidth(82)
        controls.heading.addWidget(self.zoom)
        self.proof = Proof()
        controls.body.addWidget(self.proof, 1)
        density = QHBoxLayout()
        self.density = StepSlider('Ink coverage')
        self.reading = label('', 14, cream)
        density.addWidget(label('INK'))
        density.addWidget(self.density, 1)
        density.addWidget(self.reading)
        controls.body.addLayout(density)
        colors = QHBoxLayout()
        self.color = PressCombo()
        self.color.setAccessibleName('Ink color')
        self.color.addItems([f'{name}   {value.upper()}' for name, value in INKS.items()])
        self.flip = PressToggle('Reverse')
        colors.addWidget(self.color, 1)
        colors.addWidget(self.flip)
        controls.body.addLayout(colors)
        actions = QHBoxLayout()
        self.copyQt = Key('COPY QT', lambda: self.copy('Qt'), 'copy', primary=True)
        self.copyCss = Key('COPY CSS', lambda: self.copy('CSS'), 'copy')
        actions.addWidget(self.copyQt)
        actions.addWidget(self.copyCss)
        controls.body.addLayout(actions)
        self.footer.addWidget(label('8 × 8   /   TILE', 13, leaf))
        self.defaults()
        self.group.idClicked.connect(self.refresh)
        self.density.valueChanged.connect(self.refresh)
        self.flip.toggled.connect(self.refresh)
        self.color.currentIndexChanged.connect(self.refresh)
        self.zoom.currentIndexChanged.connect(self.refresh)
        self.density.setFocus()

    def defaults(self):
        self.group.button(screens.VERTICAL).setChecked(True)
        self.density.setValue(4)
        self.color.setCurrentIndex(0)
        self.flip.setChecked(False)
        self.zoom.setCurrentIndex(1)
        self.refresh()

    def refresh(self):
        index = self.group.checkedId()
        level = self.density.value()
        ink, paper = tuple(INKS.values())[self.color.currentIndex()], bg
        if self.flip.isChecked():
            ink, paper = paper, ink
        self.proof.spec = (index, level, ink, paper)
        self.proof.zoom = 1 << self.zoom.currentIndex()
        self.proof.update()
        self.reading.setText(f'{level*12.5:5.1f}%')
        self.status.setText(f'{NAMES[index].upper()}   /   {8*level:02d} OF 64 PIXELS')
        self.proof.setAccessibleDescription(self.status.text())

    def copy(self, target):
        render = qt_code if target == 'Qt' else css_rule
        QApplication.clipboard().setText(render(*self.proof.spec))
        self.status.setText(f'{target} copied   /   {NAMES[self.group.checkedId()]}   /   1×')


if __name__ == '__main__':
    preview = None
    if '--preview' in sys.argv:
        os.environ['QT_QPA_PLATFORM'] = 'offscreen'
        preview = Path(__file__).with_name('studio.png')
    app = application()
    sys.exit(run(app, Studio(), preview))
