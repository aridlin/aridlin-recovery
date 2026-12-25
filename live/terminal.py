"""One launch path for console, file panes, editor and desktop shortcuts."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time


def commands(editor=None):
    title = 'Aridlin Editor' if editor else 'Aridlin Shell'
    args = (['nvim','-u',str(Path(__file__).with_name('press.lua')),
             '-i','NONE','-n','--',str(editor)] if editor else ['zsh','-i'])
    if shutil.which('ghostty'):
        yield ['ghostty','--gtk-single-instance=false','--title='+title,
               *(['--window-width=102','--window-height=29'] if editor else []),'-e',*args]
    if os.getenv('WAYLAND_DISPLAY') and shutil.which('foot'):
        yield ['foot','-f','JetBrainsMono Nerd Font:size=12','-T',title,
               '--override=colors-dark.background=031c10','--override=colors-dark.foreground=f4f1d9',
               '--override=colors-dark.cursor=031c10 86ee76',*args]
    yield ['xterm','-fa','JetBrainsMono Nerd Font','-fs','12','-geometry','96x30+75+45',
           '-bg','#031c10','-fg','#f4f1d9','-T',title,'-e',*args]


def launch(editor=None):
    # A basic display may lack EGL. Fall back only on immediate startup errors.
    for cmd in commands(editor):
        start = time.monotonic()
        try:
            proc = subprocess.run(cmd,env=dict(os.environ,SHELL=shutil.which('zsh') or '/usr/bin/zsh'))
        except OSError:
            continue
        if not proc.returncode or time.monotonic()-start > 4:
            return 0
    print('No compatible terminal could start on this display.',file=sys.stderr)
    return 1


if __name__ == '__main__':
    sys.exit(launch(sys.argv[1] if len(sys.argv)>1 else None))


def open_shell(owner,directory):
    """Hyprland owns placement. Basic graphics uses a temporary two-way split."""
    from PyQt6.QtCore import QTimer
    from PyQt6.QtWidgets import QApplication, QMessageBox
    try:
        job = subprocess.Popen([sys.executable,'-I',str(Path(__file__).resolve())],cwd=directory)
    except OSError as exc:
        QMessageBox.warning(owner,'Shell',str(exc))
        return
    split = QApplication.platformName() == 'xcb' and owner.isMaximized()
    if split:
        area = owner.screen().availableGeometry()
        owner.showNormal()
        owner.setGeometry(area.x(),area.y(),area.width()//2,area.height())
    timer = QTimer(owner)
    def finish():
        if job.poll() is None:
            return
        timer.stop()
        timer.deleteLater()
        if split and owner.isVisible():
            owner.showMaximized()
        if job.returncode:
            QMessageBox.warning(owner,'Shell','No compatible terminal could start on this display.')
    timer.timeout.connect(finish)
    timer.start(200)
