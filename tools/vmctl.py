import os,sys,socket,time,subprocess
from pathlib import Path
d=Path(sys.argv[1]).resolve()
mode=sys.argv[2]
s=socket.socket(socket.AF_UNIX)
s.connect(str(d/(mode+'.sock')))
for command in sys.argv[3:]:
    if command.startswith('sleep '): time.sleep(float(command[6:]));continue
    if command=='snap':command='screendump '+str(d/(mode+'.ppm'))
    s.sendall((command+'\n').encode())
    time.sleep(.15)
    data=s.recv(16384)
    if command.startswith('screendump'):
        subprocess.run(['magick',d/(mode+'.ppm'),d/(mode+'.png')],check=True)
