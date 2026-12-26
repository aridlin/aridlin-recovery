"""A virtual rescue job updates the same Archive tree as Files."""
from PyQt6.QtCore import QTimer
from rescuemap import surface
from session import ROOT
from rescueview import finish


def start(c,request):
    name=request['source']['name']
    total=request['source']['size']
    folder=ROOT/'Archive'/('Aridlin-Rescue-'+name)
    path=folder/'rescue.map'
    nodes=c.session.nodes
    if request['resume']:
        if path not in nodes or folder/'image.raw' not in nodes or folder/'image.sha256' in nodes:
            return finish(c,'No unfinished image for this disk.')
        try:
            offset=surface(nodes[path],total)['counts'].get('+',0)
        except (ValueError,TypeError):
            return finish(c,'Invalid rescue map.')
    else:
        if folder in nodes:return finish(c,'Job exists. Resume the saved map.')
        c.session.put(folder/'image.raw','Disk image   /   '+name)
        offset=0
    timer=QTimer(c.rescuePanel)
    def advance(stop=False):
        nonlocal offset
        if not stop:
            offset=min(total,offset+total//100+1)
        text='0 ? 1\n'
        if offset:text+=f'0 {offset} +\n'
        if offset<total:text+=f'{offset} {total-offset} ?\n'
        c.session.put(path,text)
        phase='PAUSED' if stop else 'COMPLETE' if offset==total else 'IMAGING'
        c.rescuePanel.render(dict(folder=str(folder),phase=phase,**surface(text,total)))
        c.readout.setPlainText(text)
        c.bar.set(offset/total)
        if phase!='IMAGING':
            timer.stop()
            if offset==total:
                import hashlib
                c.session.put(folder/'image.sha256',hashlib.sha256(nodes[folder/'image.raw'].encode()).hexdigest()+'  image.raw')
            c.session.record('Imaging '+phase,name)
            finish(c)
    c.stopImage=lambda:advance(True)
    timer.timeout.connect(advance)
    timer.start(50)
