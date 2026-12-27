"""Run with the extracted runtime, passing a new scratch output folder."""
from pathlib import Path
import sys
import traceback

out=Path(sys.argv[1]).absolute()
out.mkdir(parents=True,exist_ok=True)
sys.path.insert(0,str(Path.cwd()/'explorer'))
try:
    from app import application, FILE_STYLE, fields, Explorer, operations, local_files
    from PyQt6.QtCore import QTimer
    app=application()
    app.setStyleSheet(app.styleSheet()+FILE_STYLE)
    fields.install(app)
    a,b=out/'From',out/'To'
    a.mkdir()
    b.mkdir()
    item=a/'Grüße Łódź.txt'
    item.write_text('verification')
    operations.transfer([item],b)
    operations.rename(b/item.name,b/'Reference.txt')
    assert operations.digest(item)==operations.digest(b/'Reference.txt')
    win=Explorer([a,b])
    win.resize(1280,720)
    win.show()
    def check():
        try:
            assert win.active.cwd==a
            win.grab().save(str(out/'desktop.png'))
            win.missing()
            assert win.active.selected()==[item]
            win.active.tree.setCurrentIndex(win.active.model.index(str(item)))
            win.toggle_mixed()
            app.processEvents()
            assert win.active.rail.isVisible()
            assert [r.name for r in win.active.model.rows]==[item.name]
            win.grab().save(str(out/'mixed.png'))
            win.close_tab()
            app.processEvents()
            assert not win.mixed and win.isVisible()
            win.close_tab()
            assert win.isVisible() and win.active.selected()==[item]
            previews=[]
            def preview():
                dialog=app.activeModalWidget()
                if dialog:
                    previews.append(dialog.text.toPlainText())
                    dialog.reject()
            QTimer.singleShot(500,preview)
            win.preview()
            assert previews==['verification']
            win.float_selection()
            assert win.shelf and not win.isVisible()
            win.shelf.grab().save(str(out/'shelf.png'))
            win.shelf.copy()
            assert local_files(app.clipboard().mimeData())==[item]
            win.detach()
            assert win.partner.active.cwd==a
            if len(app.screens())>1:
                assert win.partner.screen()!=win.screen()
                print('Detached across two displays', flush=True)
            win.join()
            assert len(win.panes)==2
            win.close()
            assert not win.isVisible()
            (out/'success.txt').write_text('Copy, rename, compare, missing names, mixed, preview, float, copy URL, detach, rejoin')
        except Exception:
            (out/'error.txt').write_text(traceback.format_exc())
        app.exit(1 if (out/"error.txt").exists() else 0)
    QTimer.singleShot(1400,check)
    # Match the launcher's explicit Qt teardown before SIP finalization.
    from PyQt6 import sip
    code=app.exec()
    sip.delete(app)
    sys.exit(code)
except Exception:
    (out/'error.txt').write_text(traceback.format_exc())
    raise
