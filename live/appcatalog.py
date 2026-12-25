"""Fixed x64 package catalog shared by the picker, builder and offline helper."""
from dataclasses import dataclass


@dataclass(frozen=True)
class App:
    name: str
    version: str
    note: str
    url: str = ''
    sha256: str = ''
    exe: str = ''
    size: int = 0
    prefix: str = ''

    @property
    def archive(self):
        return self.url.rsplit('/',1)[-1]


APPS = (
    App('7-Zip','26.06','Windows setup • shell integration'),
    App('Firefox','162.0.2','Windows setup • browser registration'),
    App('VLC','3.0.24','Portable • media player',
        'https://ftp.fau.de/videolan/vlc/3.0.24/win64/vlc-3.0.24-win64.zip',
        'fcf30850371ad10c9373cc4f0f4501e7dee49e3e9ae9f20c72fb2661a1ca6323',
        'vlc.exe',197063123,'vlc-3.0.24/'),
    App('Notepad++','8.9.9.1','Portable • text editor',
        'https://github.com/notepad-plus-plus/notepad-plus-plus/releases/download/v8.9.9.1/npp.8.9.9.1.portable.x64.zip',
        'cbcefa34677e10fe6dd19802f7d6b3b9860cd6de62afeaae7680e09c51b47779',
        'notepad++.exe',27709729),
    App('SumatraPDF','3.6.1','Portable • PDF reader',
        'https://www.sumatrapdfreader.org/dl/rel/3.6.1/SumatraPDF-3.6.1-64.zip',
        '98b33a518d42986856d225064b0cd2d3643ecf78cbf84ab873d26cc51877a544',
        'SumatraPDF-3.6.1-64.exe',20292984),
    App('Everything','1.4.1.1032','Portable • indexing may need elevation',
        'https://www.voidtools.com/Everything-1.4.1.1032.x64.zip',
        '698df475ec44e638f66f1b6a32d28fea613cec78d3b6310e6abe53431eeb940c',
        'everything.exe',3305531),
)
