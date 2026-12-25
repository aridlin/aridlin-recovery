import os,runpy,sys
from pathlib import Path
os.environ['QT_QPA_PLATFORM']='offscreen'
sys.path.insert(0,'live')
from PyQt6.QtWidgets import QApplication
from PyQt6.QtTest import QTest
QApplication.exec=lambda *a: 0
items=runpy.run_path('live/console.py')
w=items['window'];d=Path(sys.argv[1])
w.showNormal()
for x,y in [(1280,800),(800,600),(1920,1080)]:
    w.resize(x,y);QTest.qWait(260);w.grab().save(str(d/f'look{x}.png'))
w.resize(1280,800);w.windows();QTest.qWait(280);w.grab().save(str(d/'lookwin.png'))
