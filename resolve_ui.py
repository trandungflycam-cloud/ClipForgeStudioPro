"""ClipForge's own Resolve-inspired workspace layout. No proprietary assets."""
from pathlib import Path
from PySide6.QtCore import Qt,QUrl,QRectF
from PySide6.QtGui import QPixmap,QPainter,QColor,QPen
from PySide6.QtWidgets import QWidget,QVBoxLayout,QHBoxLayout,QLabel,QPushButton,QSlider,QStackedWidget,QSizePolicy
from PySide6.QtMultimedia import QMediaPlayer,QAudioOutput
from PySide6.QtMultimediaWidgets import QVideoWidget

# label, library tab, inspector tab, show pool, show source, inspector position, show timeline
PAGE_PROFILES=[('Media',0,0,True,True,'hidden',False),('Cut',0,3,True,False,'hidden',True),('Edit',0,0,True,True,'right',True),('Fusion',3,7,False,False,'lower',True),('Color',3,5,False,False,'lower',True),('Fairlight',1,6,False,False,'lower',True),('Deliver',0,9,False,False,'right',True),('AI Studio',4,8,True,False,'right',True)]

class SourceViewer(QWidget):
    def __init__(self):
        super().__init__();self.path=None;self.pix=None
        self.player=QMediaPlayer(self);self.audio=QAudioOutput(self);self.player.setAudioOutput(self.audio)
        l=QVBoxLayout(self);l.setContentsMargins(3,3,3,3);l.setSpacing(4)
        self.title=QLabel('SOURCE • Nguồn');self.title.setObjectName('viewerTitle');l.addWidget(self.title)
        self.stack=QStackedWidget();self.video=QVideoWidget();self.video.setMinimumSize(150,100);self.player.setVideoOutput(self.video);self.stack.addWidget(self.video)
        self.still=QLabel('Chọn tệp trong thư viện');self.still.setAlignment(Qt.AlignmentFlag.AlignCenter);self.still.setSizePolicy(QSizePolicy.Policy.Ignored,QSizePolicy.Policy.Ignored);self.still.setStyleSheet('background:#0a0a0a;color:#858585');self.stack.addWidget(self.still);self.stack.setCurrentWidget(self.still);l.addWidget(self.stack,1)
        self.seek=QSlider(Qt.Orientation.Horizontal);self.seek.setRange(0,0);self.seek.sliderMoved.connect(self.player.setPosition);l.addWidget(self.seek)
        row=QHBoxLayout();l.addLayout(row);self.time=QLabel('00:00:00.000');row.addWidget(self.time);row.addStretch()
        for label,callback in [('⏮',lambda:self.player.setPosition(0)),('▶ / ❚❚',self.toggle),('⏹',self.player.stop)]:
            b=QPushButton(label);b.clicked.connect(callback);row.addWidget(b)
        self.player.durationChanged.connect(lambda v:self.seek.setMaximum(max(0,v)));self.player.positionChanged.connect(self.position)
    def position(self,ms):
        self.seek.setValue(ms);s,ms=divmod(ms,1000);h,s=divmod(s,3600);m,s=divmod(s,60);self.time.setText(f'{h:02}:{m:02}:{s:02}.{ms:03}')
    def clear(self):
        self.path=None;self.pix=None;self.player.stop();self.player.setSource(QUrl());self.still.clear();self.still.setText('Chọn tệp trong thư viện');self.title.setText('SOURCE • Nguồn');self.stack.setCurrentWidget(self.still)
    def load(self,path,play=False):
        if self.path==path:
            if play and self.stack.currentWidget() is self.video:self.player.play()
            return
        self.player.stop();self.path=path;self.pix=None;self.title.setText('SOURCE • '+Path(path).name);self.title.setToolTip(path)
        if Path(path).suffix.lower() in {'.png','.jpg','.jpeg','.bmp','.webp'}:
            self.player.setSource(QUrl());self.pix=QPixmap(path);self.stack.setCurrentWidget(self.still);self.fit_image()
        else:
            self.stack.setCurrentWidget(self.video);self.player.setSource(QUrl.fromLocalFile(path))
            if play:self.player.play()
    def fit_image(self):
        if self.pix is None:return
        if self.pix.isNull():self.still.setText('Không đọc được ảnh');return
        self.still.setPixmap(self.pix.scaled(max(1,self.stack.width()),max(1,self.stack.height()),Qt.AspectRatioMode.KeepAspectRatio,Qt.TransformationMode.SmoothTransformation))
    def resizeEvent(self,event):
        super().resizeEvent(event);self.fit_image()
    def toggle(self):
        if not self.path or self.stack.currentWidget() is self.still:return
        if self.player.playbackState()==QMediaPlayer.PlaybackState.PlayingState:self.player.pause()
        else:self.player.play()

class TimelineOverview(QWidget):
    """Read-only overview of the entire project with click/drag navigation."""
    def __init__(self,editor):
        super().__init__();self.editor=editor;self.setFixedHeight(66);self.setToolTip('Nhấp hoặc kéo để di chuyển đầu phát và cuộn timeline chi tiết')
    def length(self):return max([1.]+[c['start']+c['duration'] for c in self.editor.clips])
    def paintEvent(self,event):
        p=QPainter(self);p.fillRect(self.rect(),QColor('#121212'));w=max(1,self.width()-16);length=self.length();colors=['#46698e','#5382a7','#4b805c','#9b734a']
        for t in range(4):p.fillRect(QRectF(8,14+t*11,w,9),QColor('#292929'))
        for c in self.editor.clips:
            x=8+c['start']/length*w;width=max(1,c['duration']/length*w);p.fillRect(QRectF(x,14+c['track']*11,width,9),QColor(colors[c['track']%4]))
        p.setPen(QColor('#b0b0b0'));p.drawText(8,11,'TOÀN CẢNH');p.drawText(max(8,self.width()-72),11,f'{length:.1f} s');x=8+min(1,self.editor.playhead/length)*w;p.setPen(QPen(QColor('#e15a52'),2));p.drawLine(int(x),12,int(x),60);p.end()
    def seek_at(self,event):
        fraction=max(0,min(1,(event.position().x()-8)/max(1,self.width()-16)));self.editor.seek_timeline(fraction*self.length());self.editor.timeline.ensureVisible(self.editor.timeline.marker,50,0) if self.editor.timeline.marker is not None else None;self.update()
    def mousePressEvent(self,event):
        if event.button()==Qt.MouseButton.LeftButton:self.seek_at(event)
    def mouseMoveEvent(self,event):
        if event.buttons()&Qt.MouseButton.LeftButton:self.seek_at(event)

RESOLVE_STYLE='''
QWidget{background:#202020;color:#dadada;font-size:12px;font-family:"Segoe UI"}
QMainWindow,QMenuBar,QMenu{background:#242424}
QMenu::item:selected{background:#515151}
QLabel#brand{font-size:15px;font-weight:bold;color:#e2e2e2}
QLabel#pageTitle,QLabel#viewerTitle{color:#b5b5b5;font-weight:bold}
QPushButton{background:#303030;border:1px solid #454545;border-radius:3px;padding:5px 9px;min-height:16px}
QPushButton:hover{background:#424242} QPushButton:pressed{background:#565656}
QPushButton:checked{background:#4a4a4a;border-color:#a0a0a0}
QPushButton#accent{background:#8c3938;color:#fff;border:1px solid #b45a56;font-weight:bold}
QPushButton#workspace{background:#292929;border:0;border-top:1px solid #414141;border-bottom:3px solid transparent;border-radius:0;color:#aaa;min-height:31px;padding:9px 5px;font-size:12px}
QPushButton#workspace:checked{background:#353535;color:#fff;border-bottom:3px solid #e15a52;font-weight:bold}
QListWidget,QGraphicsView,QLineEdit,QTextEdit,QSpinBox,QDoubleSpinBox,QComboBox{background:#151515;border:1px solid #3d3d3d;border-radius:2px;padding:3px}
QListWidget::item:selected{background:#46403d;border:1px solid #e15a52;border-radius:2px}
QTabBar::tab{background:#292929;color:#aaa;padding:7px 8px;border-bottom:2px solid transparent}
QTabBar::tab:selected{color:white;background:#383838;border-bottom:2px solid #e15a52}
QTabWidget::pane{border:1px solid #3d3d3d} QSplitter::handle{background:#383838;width:5px;height:5px}
QScrollArea{border:0} QSlider::groove:horizontal{height:4px;background:#474747} QSlider::handle:horizontal{background:#d8d8d8;width:11px;margin:-4px 0;border-radius:5px}
QSlider::groove:vertical{width:5px;background:#454545} QSlider::handle:vertical{height:15px;margin:0 -5px;background:#ccc;border-radius:3px}
QStatusBar{color:#a8a8a8} QToolTip{background:#383838;color:white;border:1px solid #666}
'''
