"""Keyboard-first command picker shared by the standalone window layouts."""
from PyQt6.QtCore import QEvent, Qt
from PyQt6.QtWidgets import QListWidget, QListWidgetItem, QVBoxLayout
from components import label
from fields import PressLine, frame
from fileview import icon
from instruments import cream, font
from pressdialog import PressDialog


class Commands(PressDialog):
    def __init__(self, owner, actions):
        super().__init__(owner)
        self.setWindowTitle('Commands')
        self.resize(min(625,owner.width()-30),min(508,owner.height()-28))
        box = QVBoxLayout(self)
        box.setContentsMargins(23,24,24,22)
        box.setSpacing(12)
        box.addWidget(label('COMMANDS',23,cream,True))
        self.search = PressLine()
        self.search.setAccessibleName('Find a command')
        self.search.setPlaceholderText('Type an action or shortcut')
        self.search.installEventFilter(self)
        box.addWidget(self.search)
        self.results = frame(QListWidget())
        self.results.setAccessibleName('Matches')
        self.results.setFont(font(14,True))
        self.results.setStyleSheet("""
            QListWidget { background:#062416; border:0; padding:7px; }
            QListWidget::item { padding:9px; border-bottom:1px solid #13422b; }
            QListWidget::item:selected { background:#155835; color:#86ee76; }
        """)
        box.addWidget(self.results)
        self.hint = label('↑ ↓  SELECT     ENTER  RUN     ESC  CANCEL',12)
        box.addWidget(self.hint)
        self.actions = actions
        self.search.textChanged.connect(self.update_list)
        self.search.returnPressed.connect(self.accept)
        self.results.itemClicked.connect(self.accept)
        self.results.itemActivated.connect(self.accept)
        self.search.setFocus()
        self.update_list('')

    def update_list(self, query):
        self.results.clear()
        for index,(name,symbol,key,fn) in enumerate(self.actions):
            if all(word in (name+' '+key).lower() for word in query.lower().split()):
                item = QListWidgetItem(icon(symbol), f'  {name:<30} {key}')
                item.setData(Qt.ItemDataRole.UserRole,index)
                self.results.addItem(item)
        self.results.setCurrentRow(0)
        self.hint.setText('↑ ↓  SELECT     ENTER  RUN     ESC  CANCEL' if self.results.count() else 'No matching command')

    def eventFilter(self, obj, event):
        if event.type()==QEvent.Type.KeyPress and event.key() in (Qt.Key.Key_Down,Qt.Key.Key_Up):
            delta = 1 if event.key()==Qt.Key.Key_Down else -1
            self.results.setCurrentRow(max(0,min(self.results.count()-1,self.results.currentRow()+delta)))
            return True
        return super().eventFilter(obj,event)

    def accept(self):
        if self.results.currentItem():
            super().accept()

    def choose(self):
        accepted = self.exec()
        self.parentWidget().activateWindow()
        if accepted and self.results.currentItem():
            index = self.results.currentItem().data(Qt.ItemDataRole.UserRole)
            self.actions[index][-1]()
        self.deleteLater()
