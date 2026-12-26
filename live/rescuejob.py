"""Qt transport for the isolated disk imaging process."""
import json
from PyQt6.QtCore import QProcess
import rescueview


def start(console,helper,request):
    p=QProcess(console)
    console.imager=p
    last={}
    errors=[]
    def receive():
        while p.canReadLine():
            text=bytes(p.readLine()).decode(errors='replace').strip()
            try:
                event=json.loads(text)
                if not isinstance(event,dict) or 'grid' not in event:
                    raise ValueError
            except ValueError:
                errors.append(text)
                continue
            last.update(event)
            console.rescuePanel.render(event)
            console.bar.set(event.get('checked',event['counts'].get('+',0))/event['total'])
            console.readout.setPlainText(json.dumps(event,indent=2))
    def finished(code,status):
        receive()
        ok=(not code and status==QProcess.ExitStatus.NormalExit
            and last.get('phase') in ('COMPLETE','PAUSED','INCOMPLETE'))
        problem=' '.join(errors+[bytes(p.readAllStandardError()).decode(errors='replace')]).strip()
        rescueview.finish(console,'' if ok else (problem[-350:] or 'Imaging failed. Preserve the map and image.'))
        console.imager=None
        p.deleteLater()
    p.readyReadStandardOutput.connect(receive)
    p.finished.connect(finished)
    p.errorOccurred.connect(lambda e:finished(-1,None) if e==QProcess.ProcessError.FailedToStart else None)
    p.start('pkexec',[helper,'rescue-image'])
    p.write(json.dumps(request).encode()+b'\n')
    # Leave stdin open. Closing it signals pause, including on desktop shutdown.
