"""Render the button reference from the actual controls, without a display."""
import os
from pathlib import Path

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QGridLayout, QWidget

from components import application, label, run
from instruments import Key, bg, leaf, set_reduced_motion


def key_states():
    sheet = QWidget()
    sheet.setStyleSheet('background:' + bg)
    grid = QGridLayout(sheet)
    grid.setSpacing(12)
    grid.setContentsMargins(20, 16, 20, 20)
    buttons = []
    for i, state in enumerate(('REST', 'PRIMARY', 'HOVER', 'FOCUS', 'PRESS', 'DISABLED')):
        grid.addWidget(label(state, 13, leaf), 0, i)
        key = Key('COPY', lambda: None, 'copy', primary=state == 'PRIMARY')
        key.setAttribute(Qt.WidgetAttribute.WA_UnderMouse, state == 'HOVER')
        key.setDown(state == 'PRESS')
        key.setEnabled(state != 'DISABLED')
        grid.addWidget(key, 1, i)
        buttons.append(key)
    buttons[3].setFocus()
    sheet.resize(1020, 120)
    return sheet


if __name__ == '__main__':
    os.environ['QT_QPA_PLATFORM'] = 'offscreen'
    set_reduced_motion(True)
    app = application()
    run(app, key_states(), Path(__file__).with_name('states.png'))
