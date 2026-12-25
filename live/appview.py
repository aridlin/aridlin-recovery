"""One offline app picker for the recovery USB and in-memory Linux preview."""
from PyQt6.QtWidgets import QComboBox, QGridLayout, QHBoxLayout
from accountview import caption
from appcatalog import APPS
from instruments import Key, font, leaf
from ntfs_ui import toggle, Sheet


def size(n):
    return f'{n/2**20:.1f} MiB' if n<2**30 else f'{n/2**30:.1f} GiB'


def picker(console):
    box=console.page('Offline apps')
    row=QHBoxLayout()
    console.vol=QComboBox()
    console.vol.setAccessibleName('Windows installation')
    console.vol.setProperty('appsOnly',True)
    console.vol.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
    row.addWidget(console.vol,1)
    row.addWidget(Key('RESCAN',console.rescan,'reload',mini=True))
    box.addLayout(row)
    grid=QGridLayout()
    grid.setVerticalSpacing(5)
    console.appChoices={}
    review=Key('REVIEW CHANGES',lambda:console.reviewApps(selected()),'verify',primary=True,mini=True)
    review.setMinimumWidth(192)
    total=caption('',13,leaf)

    def selected():
        return [app for app,check in console.appChoices.items() if check.isChecked()]

    def update():
        apps=selected()
        total.setText(f'{len(apps)} SELECTED   /   {size(sum(app.size for app in apps))}')
        review.setEnabled(bool(apps and console.vol.currentData()))

    def changed():
        for check in console.appChoices.values():
            check.setChecked(False)
        update()
        console.notify('Choose portable copies for a fully shut down x64 Windows installation. '
                       'Use Install.exe on ARIDTOOLS in Windows for full setup.' if console.vol.currentData()
                       else 'Select an unmounted, unlocked NTFS Windows volume. Rescan after unlocking.')

    for index,app in enumerate(sorted(APPS,key=lambda a:not a.url)):
        check=toggle(f'{app.name}   {size(app.size)}' if app.url else app.name)
        check.setFont(font(14,True))
        check.setEnabled(bool(app.url))
        check.setToolTip(f'{app.name} {app.version}   /   {app.note}')
        check.setAccessibleDescription(app.note)
        check.toggled.connect(update)
        console.appChoices[app]=check
        row,col=divmod(index,2)
        grid.addWidget(check,row*2,col)
        grid.addWidget(caption(app.note,11),row*2+1,col)
    box.addLayout(grid)
    row=QHBoxLayout()
    row.addWidget(total,1)
    row.addWidget(review)
    box.addLayout(row)
    console.vol.currentIndexChanged.connect(changed)
    console.rescan()
    changed()


def confirm(parent,item,chosen,plan,preview=False):
    sheet=Sheet(parent,'Review portable copies')
    sheet.text(('SAMPLE   /   ' if preview else '')+item['path']+'   /   '+(item.get('label') or item['uuid']),leaf)
    for app in chosen:
        sheet.text(f'{app.name} {app.version}   /   {size(plan["sizes"][app.name])}   /   {app.exe}')
    sheet.text(f'{size(plan["required"])} estimated with allocation   /   {size(plan["free"])} free',leaf)
    sheet.text('Creates one new folder per app under Aridlin Apps at the volume root. '
               'Launch the listed EXE in Windows. No setup, associations, services or existing files are changed. '
               'Remove the new folders to undo.')
    if any(app.name=='Everything' for app in chosen):
        sheet.text('Everything may ask for administrator permission to index NTFS.')
    enough=plan['free']>=plan['required']
    if not enough:
        sheet.text('Insufficient free space. Select fewer apps.','#ff9281')
    sheet.actions('SIMULATE COPY' if preview else 'COPY APPS','copy')
    sheet.confirm.setEnabled(enough)
    accepted=sheet.exec()
    sheet.deleteLater()
    return bool(accepted) and enough
