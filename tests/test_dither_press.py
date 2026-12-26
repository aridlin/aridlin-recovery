"""Exercise the copied kit in isolation from the suite and its sibling imports."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


KIT = Path(__file__).resolve().parents[1] / 'dither-press'


class StandaloneKit(unittest.TestCase):
    def test_examples(self):
        with tempfile.TemporaryDirectory() as folder:
            copy = shutil.copytree(KIT, Path(folder) / 'kit', ignore=shutil.ignore_patterns('__pycache__'))
            for scale in ('1', '2'):
                with self.subTest(scale=scale):
                    env = dict(os.environ, QT_QPA_PLATFORM='offscreen', QT_SCALE_FACTOR=scale,
                               ARID_REDUCED_MOTION='1' if scale == '2' else '0')
                    subprocess.run([sys.executable, '-I', '-B', str(Path(__file__).resolve()),
                                    str(copy)], env=env, check=True, timeout=30)


def check_kit(folder):
    sys.path.insert(0, folder)
    from urllib.parse import unquote
    from xml.etree import ElementTree
    from PyQt6.QtCore import Qt
    from PyQt6.QtGui import QImage
    from PyQt6.QtTest import QTest
    from PyQt6.QtWidgets import QWidget
    from components import Confirm, application, run
    from gallery import Gallery
    from studio import css_rule, qt_code
    from instruments import bg, leaf
    import dumbass

    app = application()
    gallery = Gallery()
    gallery.show()
    assert QTest.qWaitForWindowExposed(gallery)
    gallery.open_lab()
    studio = gallery.studio
    studio.resize(840, 620)
    assert QTest.qWaitForWindowActive(studio)
    app.processEvents()
    assert studio.isWindow() and studio.width() == 840
    assert studio.bar.geometry().right() < studio.bar.maximize.mapTo(studio, studio.bar.maximize.rect().topLeft()).x()
    studio.group.button(2).setFocus()
    QTest.keyClick(studio.group.button(2), Qt.Key.Key_Right)
    assert studio.proof.spec[0] == 3
    QTest.keyClick(studio.density, Qt.Key.Key_Home)
    assert studio.proof.spec[1] == 0
    QTest.keyClick(studio.density, Qt.Key.Key_End)
    QTest.keyClick(studio.flip, Qt.Key.Key_Space)
    assert studio.proof.spec == (3, 8, bg, leaf)
    studio.zoom.setCurrentIndex(2)
    studio.copyCss.click()
    assert app.clipboard().text() == css_rule(3, 8, bg, leaf)
    studio.copyQt.click()
    assert app.clipboard().text() == qt_code(3, 8, bg, leaf)
    studio.reset.click()
    assert studio.proof.spec == (2, 4, leaf, bg) and studio.proof.zoom == 2

    dialog = Confirm(studio, 'REMOVE PROOF?', 'Remove this item?', 'REMOVE', 'delete', True)
    dialog.show()
    assert QTest.qWaitForWindowActive(dialog)
    app.processEvents()
    assert dialog.focusWidget() is dialog.cancel
    QTest.keyClick(dialog.cancel, Qt.Key.Key_Return)
    assert not dialog.isVisible() and dialog.result() == dialog.DialogCode.Rejected
    dialog.show()
    QTest.keyClick(dialog.confirm, Qt.Key.Key_Return)
    assert dialog.result() == dialog.DialogCode.Accepted

    # Render generated code in a real paintEvent. Compare every pixel of the
    # repeat and every SVG path cell against the same source mask.
    class Sample(QWidget):
        def paintEvent(self, event):
            exec(self.code, {'self': self, 'event': event})

    sample = Sample()
    sample.resize(16, 16)
    for family in range(6):
        for level in range(9):
            spec = family, level, leaf, bg
            mask = dumbass.mask(family, level)
            svg = unquote(css_rule(*spec).split('svg+xml,')[1].split('"')[0])
            path = ElementTree.fromstring(svg)[0]
            assert path.get('fill') == leaf
            assert path.get('d') == ''.join(f'M{i%8} {i//8}h1v1h-1z' for i in mask)
            sample.code = compile(qt_code(*spec), 'copied snippet', 'exec')
            image = QImage(sample.size(), QImage.Format.Format_RGB32)
            sample.render(image)
            for y in range(16):
                for x in range(16):
                    expected = leaf if y%8*8 + x%8 in mask else bg
                    assert image.pixelColor(x, y).name() == expected
    studio.close()
    gallery.open_lab()
    assert studio.isVisible()
    studio.close()
    assert run(app, gallery, Path(folder)/'preview.png') == 0


if __name__ == '__main__':
    if len(sys.argv) == 2 and Path(sys.argv[1]).is_dir():
        # A direct archive check must never overwrite the desktop clipboard.
        os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
        check_kit(sys.argv[1])
    else:
        unittest.main()
