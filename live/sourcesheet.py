"""Local file picker for the live NTFS workflow."""
import hashlib
from pathlib import Path
from PyQt6.QtWidgets import QFileDialog
from instruments import Key, cream, leaf
from ntfs_ui import Sheet
from ntfs_repair import LIMIT, validate_source


class SourceSheet(Sheet):
    def __init__(self,parent,review):
        super().__init__(parent,'Replace boot file')
        self.review=review
        self.text(review['path']+'    /    '+review['name'],leaf)
        self.text('Current SHA-256   '+review['old'])
        self.text('Choose a trusted file from the same x64 Windows build and update level. The format check cannot verify its publisher or version.',cream)
        self.box.addWidget(Key('CHOOSE FILE',self.choose,'folder'))
        self.selected=self.text('No replacement selected.')
        self.actions('REVIEW REPAIR','verify')
        self.confirm.setEnabled(False)

    def choose(self):
        expected=Path(self.review['name']).name
        name,_=QFileDialog.getOpenFileName(self,'Select '+expected,'/run/media/live',expected+' ('+expected+');;All files (*)')
        if not name:return
        self.confirm.setEnabled(False)
        path=Path(name)
        try:
            if path.name.casefold()!=expected.casefold() or not path.is_file():
                raise ValueError('Select a regular file named '+expected)
            with path.open('rb') as stream:
                self.data=stream.read(LIMIT+1)
            validate_source(self.review['name'],self.data)
            self.sha=hashlib.sha256(self.data).hexdigest()
            if self.sha==self.review['old']:
                raise ValueError('The files already match.')
        except (ValueError,OSError) as exc:
            self.selected.setText(str(exc))
            return
        self.selected.setText(name+'\nSHA-256   '+self.sha)
        self.confirm.setEnabled(True)
