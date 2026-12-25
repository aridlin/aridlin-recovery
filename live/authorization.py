"""Authorization gate shared by offline system-modification operations."""
from PyQt6.QtCore import Qt
from pressdialog import PressDialog
from instruments import font
from PyQt6.QtGui import QKeySequence
from PyQt6.QtWidgets import QVBoxLayout, QLabel, QLineEdit, QPushButton, QHBoxLayout

WARNING = ('You must be the owner of this device or have explicit authorization from its owner or administrator '
           'to perform system-level modifications. Unauthorized modifications may compromise system security '
           'and violate applicable laws.')
PHRASE = 'i have permission'


class TypedConfirmation(QLineEdit):
    def __init__(self):
        super().__init__()
        self.setProperty('warning',True)
        self.setAcceptDrops(False)
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.NoContextMenu)
        self.setAccessibleName('Type i have permission')

    def keyPressEvent(self, event):
        if event.matches(QKeySequence.StandardKey.Paste) or (event.key() == Qt.Key.Key_Insert and event.modifiers() & Qt.KeyboardModifier.ShiftModifier):
            event.accept()
            return
        super().keyPressEvent(event)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.MiddleButton:
            event.accept()
            return
        super().mousePressEvent(event)


class AuthorizationDialog(PressDialog):
    def __init__(self, parent=None, consequences=''):
        super().__init__(parent, warning=True)
        self.setWindowTitle('Administrative Authorization Required')
        self.setModal(True)
        self.setMinimumWidth(560)
        self.setStyleSheet('''
            QDialog { background: #2b0b0b; color: #fff3ef; }
            QLabel { color: #fff3ef; }
            QLineEdit { background: #180707; color: #fff3ef; border: 1px solid #d65a51; padding: 11px; }
            QPushButton { background: #52201d; color: #fff3ef; border: 1px solid #d65a51; padding: 10px 20px; }
            QPushButton#confirm { background: #b52e25; border: 1px solid #f08072; font-weight: bold; }
            QPushButton:disabled { background: #3a1c1b; color: #ad8884; border-color: #70413d; }
            QPushButton:hover:enabled { background: #d44338; }
        ''')
        box = QVBoxLayout(self); box.setContentsMargins(26, 24, 26, 24); box.setSpacing(14)
        title = QLabel('Administrative authorization required')
        title.setFont(font(22,True,True))
        title.setStyleSheet('color: #ffb6a9;')
        title.setWordWrap(True); box.addWidget(title)
        message = QLabel(WARNING); message.setWordWrap(True); message.setTextFormat(Qt.TextFormat.PlainText); box.addWidget(message)
        if consequences:
            detail = QLabel(consequences); detail.setWordWrap(True); detail.setTextFormat(Qt.TextFormat.PlainText); box.addWidget(detail)
        prompt = QLabel('Type i have permission to continue.'); box.addWidget(prompt)
        self.entry = TypedConfirmation(); self.entry.setPlaceholderText(PHRASE); box.addWidget(self.entry)
        buttons = QHBoxLayout(); buttons.addStretch()
        cancel = QPushButton('Cancel'); cancel.clicked.connect(self.reject); buttons.addWidget(cancel)
        self.confirm = QPushButton('Confirm'); self.confirm.setObjectName('confirm'); self.confirm.setEnabled(False)
        self.confirm.clicked.connect(self.accept); buttons.addWidget(self.confirm); box.addLayout(buttons)
        self.entry.textChanged.connect(lambda text: self.confirm.setEnabled(text == PHRASE))
        self.entry.setFocus()
