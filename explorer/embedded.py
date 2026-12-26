"""Neovim remote UI, drawn directly in the active Files window."""
import os
from pathlib import Path
import msgpack
from PyQt6.QtCore import Qt, QEvent, QProcess, QProcessEnvironment, pyqtSignal
from PyQt6.QtGui import QPainter, QColor
from PyQt6.QtWidgets import QApplication, QWidget, QVBoxLayout, QHBoxLayout, QSizePolicy
from components import label
from instruments import font, leaf, cream, bg

HERE = Path(__file__).resolve().parent
K, M = Qt.Key, Qt.KeyboardModifier
KEYS = {K.Key_Escape:'Esc', K.Key_Return:'CR', K.Key_Enter:'CR', K.Key_Tab:'Tab',
        K.Key_Backtab:'S-Tab', K.Key_Backspace:'BS', K.Key_Delete:'Del', K.Key_Insert:'Insert',
        K.Key_Home:'Home', K.Key_End:'End', K.Key_PageUp:'PageUp', K.Key_PageDown:'PageDown',
        K.Key_Left:'Left', K.Key_Right:'Right', K.Key_Up:'Up', K.Key_Down:'Down'}
KEYS.update({K.Key_F1+i:'F'+str(i+1) for i in range(12)})


class Grid(QWidget):
    closed = pyqtSignal(str)

    def __init__(self, path, executable):
        super().__init__()
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_InputMethodEnabled)
        self.setFont(font(16))
        metrics = self.fontMetrics()
        self.cw, self.ch = metrics.horizontalAdvance('M'), metrics.height()+1
        self.cells, self.styles = [], {}
        self.fg, self.bg = QColor(cream), QColor(bg)
        self.cursor, self.mode = (0,0), 'normal'
        self.unpack = msgpack.Unpacker(raw=False,strict_map_key=False,unicode_errors='replace')
        self.proc = QProcess(self)
        self.proc.setWorkingDirectory(str(path.parent))
        env = QProcessEnvironment.systemEnvironment()
        env.insert('ARID_FILES_ROOT',HERE.parent.as_posix())
        plugins = HERE/'plugins'
        if not plugins.exists() and (HERE.parent/'editor/plugins.lock').exists():
            plugins = Path(os.getenv('ARID_EDITOR_PLUGINS',Path.home()/'.local/share/nvim/lazy'))
        env.insert('ARID_FILES_PLUGINS',plugins.as_posix())
        self.proc.setProcessEnvironment(env)
        self.proc.setProgram(executable)
        self.proc.setArguments(['--embed','--clean','-n','-i','NONE','-u',str(HERE/'embedded.lua'),'--',str(path)])
        self.proc.started.connect(self.attach)
        self.proc.readyReadStandardOutput.connect(self.receive)
        self.proc.finished.connect(self.finished)
        self.proc.errorOccurred.connect(self.error)
        self.failure = ''
        self.ready = False

    def dimensions(self):
        return max(20,self.width()//self.cw), max(4,self.height()//self.ch)

    def attach(self):
        self.proc.write(msgpack.packb([0,1,'nvim_ui_attach',
            [*self.dimensions(),{'rgb':True,'ext_linegrid':True}]]))

    def error(self, code):
        if code == QProcess.ProcessError.FailedToStart:
            self.closed.emit(self.proc.errorString())

    def finished(self, code, status):
        error = bytes(self.proc.readAllStandardError()).decode(errors='replace').strip()
        self.closed.emit(self.failure or ((error or 'Neovim stopped unexpectedly') if code else ''))

    def rpc(self, method, *args):
        if self.ready:
            self.proc.write(msgpack.packb([2,method,args],use_bin_type=True))

    def receive(self):
        self.unpack.feed(bytes(self.proc.readAllStandardOutput()))
        for packet in self.unpack:
            if packet[:2]==[1,1]:
                if packet[2]:
                    self.failure = str(packet[2])
                    self.proc.terminate()
                    return
                self.ready = True
                self.rpc('nvim_ui_try_resize', *self.dimensions())
            elif packet[:2]==[2,'redraw']:
                for name,*batch in packet[2]:
                    for args in batch:
                        self.redraw(name,args)

    def redraw(self, name, args):
        if name=='grid_resize':
            _,w,h = args[:3]
            old = self.cells
            self.cells = [((old[r][:w] if r<len(old) else [])+[(' ',0)]*w)[:w] for r in range(h)]
        elif name=='grid_clear':
            for row in self.cells:
                row[:] = [(' ',0)]*len(row)
        elif name=='default_colors_set':
            self.fg,self.bg = QColor(args[0]),QColor(args[1])
        elif name=='hl_attr_define':
            self.styles[args[0]] = args[1]
        elif name=='grid_line':
            _,r,c,items = args[:4]
            hl = 0
            for item in items:
                if len(item)>1:
                    hl = item[1]
                count = item[2] if len(item)>2 else 1
                self.cells[r][c:c+count] = [(item[0],hl)]*count
                c += count
        elif name=='grid_scroll':
            _,top,bot,left,right,dy,dx = args[:7]
            old = [row[left:right] for row in self.cells[top:bot]]
            for r in range(top,bot):
                if top<=r+dy<bot:
                    self.cells[r][left:right] = old[r+dy-top]
        elif name=='grid_cursor_goto':
            self.cursor = tuple(args[1:3])
        elif name=='mode_change':
            self.mode = args[0]
        elif name=='flush':
            self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.fillRect(self.rect(),self.bg)
        base = self.fontMetrics().ascent()
        for r,row in enumerate(self.cells):
            y = r*self.ch
            for c,(char,hl) in enumerate(row):
                if not char:
                    continue
                x = c*self.cw
                width = self.cw*(2 if c+1<len(row) and not row[c+1][0] else 1)
                style = self.styles.get(hl,{})
                fg = QColor(style.get('foreground',self.fg))
                paper = QColor(style.get('background',self.bg))
                if style.get('reverse'):
                    paper,fg = fg,paper
                cursor = (r,c)==self.cursor
                bar = self.mode.startswith('insert')
                if cursor and not bar:
                    fg,paper = self.bg,QColor(leaf)
                if paper!=self.bg:
                    p.fillRect(x,y,width,self.ch,paper)
                if char!=' ' or style.get('underline'):
                    f = self.font()
                    f.setBold(bool(style.get('bold')))
                    f.setItalic(bool(style.get('italic')))
                    f.setUnderline(bool(style.get('underline') or style.get('undercurl')))
                    p.setFont(f)
                    p.setPen(fg)
                    p.drawText(x,y+base,char)
                if cursor and bar:
                    p.fillRect(x,y,2,self.ch,QColor(leaf))
        p.end()

    def resizeEvent(self, event):
        self.rpc('nvim_ui_try_resize',*self.dimensions())

    def event(self, event):
        if event.type()==QEvent.Type.ShortcutOverride:
            event.accept()
            return True
        if event.type()==QEvent.Type.KeyPress:
            self.keyPressEvent(event)
            return True
        return super().event(event)

    def inputMethodEvent(self, e):
        self.rpc('nvim_input',e.commitString().replace('<','<lt>'))

    def keyPressEvent(self, e):
        mods,key = e.modifiers(),e.key()
        if key==K.Key_V and (mods==M.ControlModifier|M.ShiftModifier or
                             (mods==M.ControlModifier and self.mode.startswith('insert'))):
            self.rpc('nvim_paste',QApplication.clipboard().text(),True,-1)
            return
        special = KEYS.get(key)
        if special or (mods & (M.ControlModifier|M.AltModifier) and 32<=key<127 and
                       not (mods & M.ControlModifier and mods & M.AltModifier and e.text().isprintable())):
            prefix = ('C-' if mods & M.ControlModifier else '')+('A-' if mods & M.AltModifier else '')
            if mods & M.ShiftModifier and key!=K.Key_Backtab:
                prefix += 'S-'
            token = special or chr(key).lower()
            text = '<'+prefix+('Space' if token==' ' else token)+'>'
        else:
            text = e.text().replace('<','<lt>')
        if text:
            self.rpc('nvim_input',text)

    def mouse(self,e,button,action):
        row,col = int(e.position().y())//self.ch,int(e.position().x())//self.cw
        if 0<=row<len(self.cells) and 0<=col<len(self.cells[row]):
            self.rpc('nvim_input_mouse',button,action,'',0,row,col)

    def mousePressEvent(self,e):
        if e.button()==Qt.MouseButton.LeftButton:
            self.mouse(e,'left','press')

    def mouseMoveEvent(self,e):
        if e.buttons() & Qt.MouseButton.LeftButton:
            self.mouse(e,'left','drag')

    def mouseReleaseEvent(self,e):
        if e.button()==Qt.MouseButton.LeftButton:
            self.mouse(e,'left','release')

    def wheelEvent(self,e):
        self.mouse(e,'wheel','up' if e.angleDelta().y()>0 else 'down')


class Editor(QWidget):
    def __init__(self,path,executable,button):
        super().__init__()
        self.grid = Grid(path,executable)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0,0,0,0)
        bar = QHBoxLayout()
        title = label('NVIM   /   '+path.name,14,leaf)
        title.setToolTip(str(path))
        title.setSizePolicy(QSizePolicy.Policy.Ignored,QSizePolicy.Policy.Preferred)
        bar.addWidget(title,1)
        for name,kind,command,shortcut in [
                ('Undo','back','<Esc>u','u'),('Find','search','<Esc>/','/'),
                ('Save','edit','<Esc>:write<CR>','Ctrl+S'),('Close','close','<Esc>:confirm qall<CR>','Ctrl+Q')]:
            key = button(name,kind,lambda checked=False,c=command:self.send(c),shortcut,name=='Save')
            key.setSizePolicy(QSizePolicy.Policy.Fixed,QSizePolicy.Policy.Fixed)
            key.setFixedWidth(92)
            key.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            bar.addWidget(key)
        layout.addLayout(bar)
        layout.addWidget(self.grid,1)

    def send(self, keys):
        self.grid.setFocus()
        self.grid.rpc('nvim_input',keys)
