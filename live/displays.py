"""Live-only display controls. Nothing executable is loaded from the USB."""
from copy import deepcopy
import os
from pathlib import Path
import subprocess as sp
from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import QApplication,QComboBox,QHBoxLayout
from instruments import Key,reduced_motion,set_reduced_motion
from ntfs_ui import Sheet,toggle
from workspace import row,note
from healthview import Cards
from diagnosis import Finding
import displayprefs as prefs

HELPER='/usr/local/bin/arid-helper'
WAYLAND=bool(os.environ.get('HYPRLAND_INSTANCE_SIGNATURE'))
ERRORS=(ValueError,TypeError,KeyError,OSError,sp.SubprocessError,RecursionError)


def focus(config):
    if WAYLAND:
        prefs.validate(config)
        prefs.run('hyprctl','eval','hl.dispatch(hl.dsp.focus({monitor="%s"}))'%config['main'])


def restore():
    if not Path('/run/arid/device').is_file():return
    try:
        data=sp.check_output(['pkexec',HELPER,'display-read'],timeout=8,stderr=sp.DEVNULL)
        config=prefs.decode(data)
        set_reduced_motion(config['still'])
        if prefs.compatible(config,prefs.detect(WAYLAND)):
            prefs.apply(config,WAYLAND)
            focus(config)
            return config
    except ERRORS:
        pass


def move_console(c,config):
    prefs.validate(config)
    if WAYLAND:
        # Address this process explicitly, even if a different tool gained focus.
        prefs.run('hyprctl','eval','hl.dispatch(hl.dsp.window.move({window="pid:%d",monitor="%s"}))'
                  %(os.getpid(),config['main']))
    else:
        for screen in QApplication.screens():
            if screen.name()==config['main']:
                c.showNormal()
                c.move(screen.availableGeometry().topLeft())
                c.showMaximized()
                break


def confirm(c):
    sheet=Sheet(c,'Keep this layout?')
    status=sheet.text('')
    sheet.actions('KEEP','check')
    sheet.rejectButton=sheet.findChildren(Key)[0]
    sheet.rejectButton.setText('REVERT')
    timer=QTimer(sheet)
    remaining=16
    def tick():
        nonlocal remaining
        remaining-=1
        status.setText(f'Reverting in {remaining} seconds.')
        if remaining<=0:sheet.reject()
    timer.timeout.connect(tick)
    tick()
    timer.start(1000)
    result=sheet.exec()
    timer.stop()
    sheet.deleteLater()
    return bool(result)


def page(c):
    box=c.page('Display settings')
    try:
        observed=prefs.detect(WAYLAND)
        original=prefs.current(observed,reduced_motion())
    except ERRORS:
        c.instructions('DISPLAY DETECTION FAILED\nCheck the connection and reopen Display settings.')
        return
    if getattr(c,'layoutConfig',None) and prefs.compatible(c.layoutConfig,observed):
        original['main']=c.layoutConfig['main']
    config=deepcopy(original)
    screens=config['screens']
    picker=QComboBox()
    picker.setAccessibleName('Display')
    scale=QComboBox()
    scale.setAccessibleName('Display scale')
    orient=QComboBox()
    orient.setAccessibleName('Display arrangement')
    orient.addItems(['Side by side','Stacked'])
    orient.setCurrentIndex(int(config['vertical']))
    controls=row()
    controls.addWidget(picker,1)
    controls.addWidget(scale)
    controls.addWidget(orient)
    controls.addWidget(Key('RESCAN',lambda:page(c),'reload',mini=True))
    box.addLayout(controls)
    cards=Cards()
    c.present(cards)
    c.details.hide()
    def render():
        idx=picker.currentIndex()
        if idx<0:return
        screens[idx]['scale']=scale.currentData() or 100
        config['vertical']=bool(orient.currentIndex())
        cards.blockSignals(True)
        cards.populate(Finding('System',f"{i+1:02}   /   {s['name']}"+('   /   CONSOLE' if s['name']==config['main'] else ''),
                      f"{s['width']} × {s['height']}   /   {s['scale']}%   /   X {x}   Y {y}")
                      for i,(s,x,y) in enumerate(prefs.positions(config)))
        cards.setCurrentRow(idx)
        cards.blockSignals(False)
        earlier.setEnabled(idx>0)
        later.setEnabled(idx<len(screens)-1)

    def select(index):
        if index<0:return
        s=screens[index]
        scale.blockSignals(True)
        scale.clear()
        for value in prefs.scales(s) if WAYLAND else [100]:scale.addItem(str(value)+'%',value)
        scale.setCurrentIndex(scale.findData(s['scale']))
        scale.blockSignals(False)
        scale.setEnabled(scale.count()>1)
        render()

    def populate(index):
        picker.blockSignals(True)
        picker.clear()
        picker.addItems([s['name'] for s in screens])
        picker.setCurrentIndex(index)
        picker.blockSignals(False)
        select(index)

    def shift(step):
        i=picker.currentIndex()
        screens.insert(i+step,screens.pop(i))
        populate(i+step)

    def main():
        config['main']=screens[picker.currentIndex()]['name']
        render()

    earlier=Key('EARLIER',lambda:shift(-1),'back',mini=True)
    later=Key('LATER',lambda:shift(1),'play',mini=True)
    move=row()
    move.addWidget(earlier)
    move.addWidget(later)
    move.addWidget(Key('CONSOLE HERE',main,'terminal',mini=True))
    box.addLayout(move)
    still=toggle('Reduced motion',config['still'])
    status=note(box,'Arrange from left to right or top to bottom. Save to USB stores this layout and motion preference on ARIDLOG.')
    def motion(value):
        if value!=reduced_motion():c.toggleMotion()

    def apply(save):
        config['still']=still.isChecked()
        try:
            actual=prefs.detect(WAYLAND)
            if not prefs.compatible(config,actual):
                raise ValueError('Displays changed. Rescan to update the list.')
            changed=not prefs.matches(config,actual) or config['main']!=original['main']
            if changed:
                kept=False
                try:
                    prefs.apply(config,WAYLAND)
                    move_console(c,config)
                    if not confirm(c):
                        status.setText('Layout reverted. Rescan to show current settings.')
                        return
                    if not prefs.matches(config,prefs.detect(WAYLAND)):
                        raise ValueError('Layout was not accepted. Rescan and try a different scale.')
                    kept=True
                finally:
                    if not kept:
                        prefs.apply(original,WAYLAND)
                        move_console(c,original)
            motion(config['still'])
            c.layoutConfig=deepcopy(config)
            original.update(deepcopy(config))
            status.setText('Applied for this session.')
        except ERRORS as exc:
            status.setText(str(exc) if isinstance(exc,ValueError) else 'Could not apply the layout. Rescan the displays.')
            return
        if save:
            try:
                sp.run(['pkexec',HELPER,'display-save'],input=prefs.encode(config),
                       capture_output=True,timeout=20,check=True)
                status.setText('Saved and verified   /   ARIDLOG   /   DISPLAY.JSON')
            except ERRORS:
                status.setText('Session only. Use a raw-flashed writable USB and unmount ARIDLOG before saving.')
    buttons=row()
    buttons.addWidget(still)
    buttons.addWidget(Key('APPLY',lambda:apply(False),'settings',mini=True))
    buttons.addWidget(Key('SAVE TO USB',lambda:apply(True),'disk',mini=True))
    box.addLayout(buttons)
    scale.currentIndexChanged.connect(lambda _:render())
    orient.currentIndexChanged.connect(lambda _:render())
    picker.currentIndexChanged.connect(select)
    cards.currentRowChanged.connect(lambda idx:picker.setCurrentIndex(idx) if idx>=0 else None)
    populate(0)
