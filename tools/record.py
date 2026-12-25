"""Record real QEMU guest frames, delivering keyboard input at fixed points."""
import socket, sys, time, subprocess as sp
from pathlib import Path
d=Path(sys.argv[1]).resolve(); title=sys.argv[2]; seconds=float(sys.argv[3])
actions=[x.split('=',1) for x in sys.argv[4:]]
s=socket.socket(socket.AF_UNIX)
s.connect(str(d/'uefi.sock'))
s.settimeout(4)
def ack():
    buf=b''
    while not buf.endswith(b'(qemu) '):
        x=s.recv(65536)
        if not x:raise RuntimeError('Monitor gone')
        buf+=x
def cmd(c):
    s.sendall((c+'\n').encode());ack()
ack()
fr=d/'frame.ppm'; fps=20
cap=sp.Popen(['ffmpeg','-hide_banner','-loglevel','error','-y','-f','image2pipe','-vcodec','ppm','-framerate',str(fps),'-i','-','-an','-vcodec','libx264','-preset','veryfast','-threads','4','-pix_fmt','yuv420p','-crf','15','-movflags','+faststart',str(d/(title+'.mp4'))],stdin=sp.PIPE)
start=time.monotonic()
for n in range(round(fps*seconds)):
    t=n/fps
    time.sleep(max(0,start+t-time.monotonic()))
    while actions and t>=float(actions[0][0]):
        when,key=actions.pop(0)
        cmd('sendkey '+key+' 55')
    cmd('screendump '+str(fr))
    cap.stdin.write(fr.read_bytes())
cap.stdin.close()
if cap.wait():raise RuntimeError('ffmpeg failed')
print(title,seconds,time.monotonic()-start)
