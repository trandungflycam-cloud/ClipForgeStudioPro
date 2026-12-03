"""Editable single-stroke keyboard profiles; no changes to project JSON."""
import json
from pathlib import Path
from PySide6.QtCore import Qt, QSettings, QTimer
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (QApplication, QDialog, QVBoxLayout, QHBoxLayout, QLabel,
    QLineEdit, QTextEdit, QPlainTextEdit, QAbstractSpinBox, QComboBox, QPushButton,
    QTableWidget, QTableWidgetItem, QHeaderView, QKeySequenceEdit, QMessageBox, QFileDialog)
from PySide6.QtMultimedia import QMediaPlayer

# id, category, label, Resolve-inspired default; blank = optional unassigned.
COMMANDS = (
 ('new','Dự án','Dự án mới','Ctrl+N'), ('open','Dự án','Mở dự án','Ctrl+O'),
 ('save','Dự án','Lưu dự án','Ctrl+S'), ('import','Dự án','Nhập phương tiện','Ctrl+I'),
 ('undo','Chỉnh sửa','Hoàn tác','Ctrl+Z'), ('redo','Chỉnh sửa','Làm lại','Ctrl+Shift+Z'),
 ('split','Chỉnh sửa','Cắt clip đã chọn tại đầu phát','Ctrl+B'),
 ('delete','Chỉnh sửa','Xóa clip, giữ khoảng trống','Backspace'),
 ('ripple','Chỉnh sửa','Xóa dồn clip trên cùng rãnh','Shift+Backspace'),
 ('duplicate','Chỉnh sửa','Nhân bản clip','Ctrl+D'), ('detach','Chỉnh sửa','Tách âm thanh',''),
 ('snap','Chỉnh sửa','Bật/tắt bắt dính','N'), ('add','Chỉnh sửa','Thêm phương tiện đã chọn',''),
 ('text','Chỉnh sửa','Thêm văn bản',''), ('reverse_clip','Chỉnh sửa','Đảo ngược clip khi xuất',''),
 ('toggle','Phát và điều hướng','Phát / tạm dừng','Space'),
 ('back','Phát và điều hướng','Phát lùi mô phỏng (trình timeline)','J'),
 ('pause','Phát và điều hướng','Tạm dừng','K'), ('play','Phát và điều hướng','Phát tiến','L'),
 ('prevframe','Phát và điều hướng','Lùi một khung hình timeline','Left'),
 ('nextframe','Phát và điều hướng','Tiến một khung hình timeline','Right'),
 ('prevedit','Phát và điều hướng','Đến điểm cắt trước','Up'),
 ('nextedit','Phát và điều hướng','Đến điểm cắt sau','Down'),
 ('home','Phát và điều hướng','Về đầu timeline','Home'), ('end','Phát và điều hướng','Đến cuối timeline','End'),
 ('zoom_in','Phát và điều hướng','Phóng to timeline','Ctrl+='),
 ('zoom_out','Phát và điều hướng','Thu nhỏ timeline','Ctrl+-'),
 ('preview','Công cụ','Dựng bản xem trước timeline',''), ('export','Công cụ','Xuất MP4',''),
 ('color','Công cụ','Chỉnh màu nâng cao',''), ('mask','Công cụ','Mặt nạ',''),
 ('motion','Công cụ','Keyframe vị trí',''), ('mixer','Công cụ','Bộ trộn âm thanh',''),
 ('subtitles','Công cụ','Tạo phụ đề AI',''), ('ai','Công cụ','Trợ lý AI',''),
) + tuple((f'page{i}','Không gian làm việc',name,f'Shift+{i+2}' if i<7 else '')
          for i,name in enumerate(('Media','Cut','Edit','Fusion','Color','Fairlight','Deliver','AI Studio')))
RESOLVE = {key: shortcut for key,_,_,shortcut in COMMANDS}
CLASSIC = dict.fromkeys(RESOLVE, '')
CLASSIC.update(save='Ctrl+S', undo='Ctrl+Z', redo='Ctrl+Y', open='Ctrl+O', split='Ctrl+B', duplicate='Ctrl+D', delete='Delete', toggle='Space')
RESERVED = 'Ctrl+Alt+K'
FORMAT = QKeySequence.SequenceFormat.PortableText

def canonical(value):
    if not isinstance(value,str): raise ValueError('Phím tắt phải là chuỗi.')
    if not value.strip(): return ''
    seq=QKeySequence.fromString(value,FORMAT)
    if seq.count()!=1 or seq[0].key() in (Qt.Key.Key_unknown,Qt.Key.Key_Control,Qt.Key.Key_Shift,Qt.Key.Key_Alt,Qt.Key.Key_Meta):
        raise ValueError('Chỉ hỗ trợ một tổ hợp phím hợp lệ.')
    result=seq.toString(FORMAT)
    if not result: raise ValueError('Phím tắt không hợp lệ.')
    return result

def validated(mapping):
    if not isinstance(mapping,dict) or set(mapping)!=set(RESOLVE): raise ValueError('Cấu hình không đúng danh sách lệnh ClipForge.')
    result={}; seen={canonical(RESERVED):'Mở cài đặt phím tắt'}; names={k:n for k,_,n,_ in COMMANDS}
    for k,v in mapping.items():
        v=canonical(v)
        if v and v in seen: raise ValueError(f'Trùng phím {v}: {seen[v]} và {names[k]}.')
        if v: seen[v]=names[k]
        result[k]=v
    return result

class ShortcutManager:
    def __init__(self,editor,settings=None):
        self.editor=editor;self.settings=settings if settings is not None else QSettings('ClipForge','StudioPro')
        self.shortcuts=[];self.reverse_timer=QTimer(editor);self.reverse_timer.setInterval(40);self.reverse_timer.timeout.connect(self.reverse_tick)
        self.mapping=dict(RESOLVE);self.profile='DaVinci Style'
        try:
            self.mapping=validated(json.loads(self.settings.value('keyboard/map','{}',type=str)))
            self.profile=self.settings.value('keyboard/profile','Tùy chỉnh',type=str)
        except (ValueError,TypeError): pass
        self.apply(self.mapping,self.profile,persist=False)
        self.settings_shortcut=QShortcut(QKeySequence(RESERVED),editor);self.settings_shortcut.activated.connect(self.open)
        self.settings_shortcut.setAutoRepeat(False)
        QApplication.instance().focusChanged.connect(self.focus_changed)
        self.focus_changed(None,QApplication.focusWidget())
        editor.player.sourceChanged.connect(lambda *_:self.stop_reverse())
        editor.source_view.player.playbackStateChanged.connect(lambda state:self.stop_reverse() if state==QMediaPlayer.PlaybackState.PlayingState else None)
    def focus_changed(self,old,now):
        w=now; editing=False
        while w is not None and w is not self.editor:
            if isinstance(w,(QLineEdit,QTextEdit,QPlainTextEdit,QAbstractSpinBox,QComboBox,QKeySequenceEdit)):
                editing=True;break
            w=w.parentWidget()
        for s in self.shortcuts:s.setEnabled(not editing)
    def apply(self,mapping,profile='Tùy chỉnh',persist=True):
        mapping=validated(mapping)
        for s in self.shortcuts:s.setEnabled(False);s.deleteLater()
        self.shortcuts=[];self.mapping=mapping;self.profile=profile
        for key,value in mapping.items():
            if not value:continue
            shortcut=QShortcut(QKeySequence.fromString(value,FORMAT),self.editor)
            shortcut.setObjectName('shortcut_'+key);shortcut.setAutoRepeat(key in ('prevframe','nextframe','zoom_in','zoom_out'))
            shortcut.activated.connect(lambda k=key:self.execute(k));self.shortcuts.append(shortcut)
        self.focus_changed(None,QApplication.focusWidget())
        if persist:
            self.settings.setValue('keyboard/map',json.dumps(mapping,ensure_ascii=False));self.settings.setValue('keyboard/profile',profile);self.settings.sync()
    def end(self): return max([0.]+[float(c['start'])+float(c['duration']) for c in self.editor.clips])
    def stop_reverse(self): self.reverse_timer.stop()
    def reverse_tick(self):
        p=self.editor.player
        pos=p.position()
        if pos<=0 or p.duration()<=0 or p.playbackState()==QMediaPlayer.PlaybackState.PlayingState:self.stop_reverse();return
        p.setPosition(max(0,pos-40))
    def seek(self,sec):
        e=self.editor;e.player.pause();e.seek_timeline(max(0,min(self.end(),sec)))
    def execute(self,key):
        e=self.editor;self.stop_reverse()
        methods={'new':'new_project','open':'open_project','save':'save','import':'import_media','undo':'undo','redo':'redo','split':'split','delete':'delete_clip','ripple':'ripple_delete','duplicate':'duplicate','detach':'detach_audio','add':'add_media','text':'add_text','reverse_clip':'reverse_clip','preview':'preview_timeline','export':'export','color':'color_studio','mask':'mask_studio','motion':'motion_studio','mixer':'mixer_studio','subtitles':'subtitles','ai':'ai'}
        if key in methods:getattr(e,methods[key])();return
        if key.startswith('page'):e.switch_workspace(int(key[4:]));return
        if key=='snap':e.snapbox.toggle();return
        if key.startswith('zoom_'):e.zoom.setValue(e.zoom.value()+(5 if key=='zoom_in' else -5));return
        if key in ('prevframe','nextframe'):
            self.seek(e.playhead+(-1 if key=='prevframe' else 1)/int(e.fpsbox.currentText()));return
        if key in ('prevedit','nextedit'):
            points=sorted({0.,self.end(),*(p for c in e.clips for p in (c['start'],c['start']+c['duration']))})
            self.seek(max((p for p in points if p<e.playhead-1e-5),default=0.) if key=='prevedit' else min((p for p in points if p>e.playhead+1e-5),default=self.end()));return
        if key in ('home','end'):self.seek(0. if key=='home' else self.end());return
        e.source_view.player.pause()
        if key=='toggle':e.toggle()
        elif key=='pause':e.player.pause()
        elif key=='play':e.player.play()
        elif key=='back':
            e.player.pause()
            if e.player.duration()>0:self.reverse_timer.start()
    def open(self):
        self.stop_reverse();KeyboardDialog(self).exec()

class KeyboardDialog(QDialog):
    def __init__(self,manager):
        super().__init__(manager.editor);self.manager=manager;self.setWindowTitle('Tùy chỉnh phím tắt — Keyboard Customization');self.resize(850,650)
        self.edits={};layout=QVBoxLayout(self)
        heading=QLabel('PHÍM TẮT BÀN PHÍM');heading.setStyleSheet('font-size:18px;font-weight:bold');layout.addWidget(heading)
        layout.addWidget(QLabel('Chọn một ô phím tắt và bấm tổ hợp mới. Ctrl+Alt+K luôn mở cửa sổ này.'))
        bar=QHBoxLayout();layout.addLayout(bar);bar.addWidget(QLabel('Cấu hình:'));self.profile=QComboBox();self.profile.addItems(['DaVinci Style','ClipForge 1.5','Tùy chỉnh']);self.profile.setCurrentText(manager.profile if manager.profile in ('DaVinci Style','ClipForge 1.5','Tùy chỉnh') else 'Tùy chỉnh');bar.addWidget(self.profile)
        self.search=QLineEdit();self.search.setPlaceholderText('Tìm lệnh hoặc phím tắt…');bar.addWidget(self.search,1)
        self.category=QComboBox();self.category.addItems(['Tất cả']+list(dict.fromkeys(c for _,c,_,_ in COMMANDS)));bar.addWidget(self.category)
        self.table=QTableWidget(len(COMMANDS),3);self.table.setHorizontalHeaderLabels(['Nhóm','Lệnh','Phím tắt']);self.table.verticalHeader().hide();self.table.horizontalHeader().setSectionResizeMode(1,QHeaderView.ResizeMode.Stretch);self.table.setColumnWidth(0,175);self.table.setColumnWidth(2,200);layout.addWidget(self.table,1)
        for row,(key,category,label,_) in enumerate(COMMANDS):
            for col,val in enumerate((category,label)):
                item=QTableWidgetItem(val);item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable);self.table.setItem(row,col,item)
            edit=QKeySequenceEdit(QKeySequence.fromString(manager.mapping[key],FORMAT));edit.setMaximumSequenceLength(1);edit.setClearButtonEnabled(True);self.table.setCellWidget(row,2,edit);self.edits[key]=edit;edit.keySequenceChanged.connect(self.changed)
        self.notice=QLabel('');self.notice.setWordWrap(True);layout.addWidget(self.notice)
        buttons=QHBoxLayout();layout.addLayout(buttons)
        for title,fn in [('Đặt lại DaVinci Style',lambda:self.load_map(RESOLVE,'DaVinci Style')),('Nhập JSON',self.import_file),('Xuất JSON',self.export_file),('Hủy',self.reject),('Lưu phím tắt',self.save)]:
            b=QPushButton(title);b.clicked.connect(fn);buttons.addWidget(b)
        self.search.textChanged.connect(self.filter);self.category.currentTextChanged.connect(self.filter);self.profile.activated.connect(self.choose_profile);self.check()
    def values(self):return {k:e.keySequence().toString(FORMAT) for k,e in self.edits.items()}
    def check(self):
        try:validated(self.values());self.notice.setText('Không có phím trùng. Các phím không gán sẽ không hoạt động.');return True
        except ValueError as exc:self.notice.setText(str(exc));return False
    def changed(self,*_):
        self.profile.setCurrentText('Tùy chỉnh');self.check();self.filter()
    def filter(self,*_):
        query=self.search.text().casefold().strip();group=self.category.currentText()
        for row,(key,category,label,_) in enumerate(COMMANDS):
            text=f'{category} {label} {self.edits[key].keySequence().toString(FORMAT)}'.casefold()
            self.table.setRowHidden(row,(group!='Tất cả' and group!=category) or query not in text)
    def load_map(self,mapping,profile):
        mapping=validated(mapping)
        for key,edit in self.edits.items():
            edit.blockSignals(True);edit.setKeySequence(QKeySequence.fromString(mapping[key],FORMAT));edit.blockSignals(False)
        self.profile.setCurrentText(profile);self.check();self.filter()
    def choose_profile(self,*_):
        name=self.profile.currentText()
        if name=='DaVinci Style':self.load_map(RESOLVE,name)
        elif name=='ClipForge 1.5':self.load_map(CLASSIC,name)
    def save(self):
        if not self.check():return
        self.manager.apply(self.values(),self.profile.currentText());self.accept()
    def export_file(self):
        if not self.check():return
        path,_=QFileDialog.getSaveFileName(self,'Xuất cấu hình phím tắt','ClipForge_shortcuts.json','JSON (*.json)')
        if not path:return
        try:Path(path).write_text(json.dumps({'format':1,'shortcuts':validated(self.values())},ensure_ascii=False,indent=2),encoding='utf-8')
        except (OSError,ValueError) as exc:QMessageBox.warning(self,'Không xuất được',str(exc))
    def import_file(self):
        path,_=QFileDialog.getOpenFileName(self,'Nhập cấu hình phím tắt','','JSON (*.json)')
        if not path:return
        try:
            data=json.loads(Path(path).read_text(encoding='utf-8-sig'))
            if not isinstance(data,dict) or data.get('format')!=1:raise ValueError('Không phải cấu hình ClipForge.')
            self.load_map(data.get('shortcuts'),'Tùy chỉnh')
        except (OSError,ValueError,TypeError) as exc:QMessageBox.warning(self,'Không nhập được',str(exc))
