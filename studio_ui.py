"""Interactive workspace panels for ClipForge Studio Pro 1.5."""
import math
from PySide6.QtCore import Qt, Signal, QThread, QPointF, QRectF, QMimeData, QSize
from PySide6.QtGui import QColor, QPainter, QPen, QBrush, QPixmap, QIcon, QDrag, QConicalGradient, QRadialGradient, QPainterPath
from PySide6.QtWidgets import QWidget,QVBoxLayout,QHBoxLayout,QLabel,QPushButton,QListWidget,QListWidgetItem,QAbstractItemView,QComboBox,QSlider,QDoubleSpinBox,QCheckBox,QFormLayout,QMessageBox,QStyle,QScrollArea,QFrame
from ui_media import analyze_media
from advanced import color_filters

EFFECTS=[('None','Không','#87949e','#414c59'),('Cinematic','Điện ảnh','#cfaa7a','#355d67'),('Vivid','Rực rỡ','#f0bd39','#3187b1'),('Black & white','Đen trắng','#d0d0d0','#444444'),('Warm','Tông ấm','#f2bc79','#975b43'),('Cool','Tông lạnh','#8fbee8','#344f82'),('Vintage','Hoài cổ','#c7b68a','#6d685a')]
MIME='application/x-clipforge-effect'

def effect_icon(a,b):
    p=QPixmap(124,66);p.fill(QColor(a));q=QPainter(p);q.setRenderHint(QPainter.RenderHint.Antialiasing)
    q.setPen(Qt.PenStyle.NoPen);q.setBrush(QColor('#f6dfb8'));q.drawEllipse(QPointF(96,17),9,9)
    path=QPainterPath(QPointF(0,59));path.lineTo(37,20);path.lineTo(59,44);path.lineTo(84,13);path.lineTo(124,52);path.lineTo(124,66);path.lineTo(0,66);path.closeSubpath();q.setBrush(QColor(b));q.drawPath(path);q.end();return QIcon(p)

class EffectLibrary(QListWidget):
    def __init__(self,apply):
        super().__init__();self.setViewMode(self.ViewMode.IconMode);self.setResizeMode(self.ResizeMode.Adjust);self.setMovement(self.Movement.Static);self.setIconSize(QSize(104,56));self.setGridSize(QSize(116,83));self.setDragEnabled(True);self.setDragDropMode(QAbstractItemView.DragDropMode.DragOnly)
        for code,label,a,b in EFFECTS:
            item=QListWidgetItem(effect_icon(a,b),label);item.setData(Qt.ItemDataRole.UserRole,code);self.addItem(item)
        self.itemDoubleClicked.connect(lambda item:apply(item.data(Qt.ItemDataRole.UserRole)))
    def startDrag(self,actions):
        item=self.currentItem()
        if item is None:return
        mime=QMimeData();mime.setData(MIME,item.data(Qt.ItemDataRole.UserRole).encode());drag=QDrag(self);drag.setMimeData(mime);drag.setPixmap(item.icon().pixmap(104,56));drag.exec(Qt.DropAction.CopyAction)

class MediaAnalysis(QThread):
    ready=Signal(str,object)
    def __init__(self,path,ffmpeg,ffprobe,parent=None):super().__init__(parent);self.path=path;self.ffmpeg=ffmpeg;self.ffprobe=ffprobe
    def run(self):
        try:self.ready.emit(self.path,analyze_media(self.path,self.ffmpeg,self.ffprobe))
        except Exception:self.ready.emit(self.path,{'frames':[],'peaks':[],'duration':0,'step':.1})

class CurveEditor(QWidget):
    changed=Signal()
    def __init__(self):
        super().__init__();self.setMinimumHeight(160);self.setMouseTracking(True);self.points=[(0.,0.),(1.,1.)];self.active=None;self.color=QColor('#66e1d7')
    def area(self):return QRectF(15,12,max(1,self.width()-30),max(1,self.height()-25))
    def pos(self,x,y):
        r=self.area();return QPointF(r.left()+x*r.width(),r.bottom()-y*r.height())
    def value(self,p):
        r=self.area();return (max(0,min(1,(p.x()-r.left())/r.width())),max(0,min(1,(r.bottom()-p.y())/r.height())))
    def load(self,raw,color):
        try:self.points=[tuple(map(float,p.split('/'))) for p in raw.split()] if raw else [(0.,0.),(1.,1.)];color_filters({'curve_master':raw})
        except Exception:self.points=[(0.,0.),(1.,1.)]
        self.color=QColor(color);self.active=None;self.update()
    def raw(self):return ' '.join(f'{x:.5f}/{y:.5f}' for x,y in self.points)
    def paintEvent(self,event):
        p=QPainter(self);p.setRenderHint(QPainter.RenderHint.Antialiasing);r=self.area();p.fillRect(self.rect(),QColor('#11151c'));p.setPen(QPen(QColor('#303945'),1))
        for i in range(5):
            x=r.left()+r.width()*i/4;y=r.top()+r.height()*i/4;p.drawLine(QPointF(x,r.top()),QPointF(x,r.bottom()));p.drawLine(QPointF(r.left(),y),QPointF(r.right(),y))
        p.setPen(QPen(QColor('#66717c'),1,Qt.PenStyle.DashLine));p.drawLine(self.pos(0,0),self.pos(1,1));p.setPen(QPen(self.color,2))
        for a,b in zip(self.points,self.points[1:]):p.drawLine(self.pos(*a),self.pos(*b))
        p.setBrush(self.color)
        for a in self.points:p.drawEllipse(self.pos(*a),4,4)
        p.end()
    def mousePressEvent(self,event):
        x,y=self.value(event.position());dist=lambda i:(self.pos(*self.points[i])-event.position()).manhattanLength();i=min(range(len(self.points)),key=dist)
        if event.button()==Qt.MouseButton.RightButton:
            if dist(i)<15 and 0<i<len(self.points)-1:self.points.pop(i);self.changed.emit();self.update()
            return
        if event.button()!=Qt.MouseButton.LeftButton:return
        if dist(i)<16:self.active=i
        elif .01<x<.99 and len(self.points)<16 and all(abs(x-a[0])>.01 for a in self.points):
            self.points.append((x,y));self.points.sort();self.active=self.points.index((x,y));self.changed.emit()
        self.update()
    def mouseMoveEvent(self,event):
        if self.active is None:return
        i=self.active;x,y=self.value(event.position());lo=self.points[i-1][0]+.002 if i else 0;hi=self.points[i+1][0]-.002 if i<len(self.points)-1 else 1
        x=0 if i==0 else 1 if i==len(self.points)-1 else max(lo,min(hi,x));self.points[i]=(x,y);self.changed.emit();self.update()
    def mouseReleaseEvent(self,event):self.active=None

class ColorWheel(QWidget):
    changed=Signal(float,float)
    def __init__(self):super().__init__();self.setMinimumSize(100,100);self.xy=(0.,0.)
    def geom(self):return QPointF(self.width()/2,self.height()/2),max(1,min(self.width(),self.height())/2-8)
    def paintEvent(self,event):
        p=QPainter(self);p.setRenderHint(QPainter.RenderHint.Antialiasing);c,r=self.geom();g=QConicalGradient(c,0)
        for i in range(7):g.setColorAt(i/6,QColor.fromHsv((i*60)%360,210,240))
        p.setPen(Qt.PenStyle.NoPen);p.setBrush(QBrush(g));p.drawEllipse(c,r,r);g2=QRadialGradient(c,r);g2.setColorAt(0,QColor(90,90,90,255));g2.setColorAt(1,QColor(90,90,90,0));p.setBrush(QBrush(g2));p.drawEllipse(c,r,r);p.setPen(QPen(QColor('white'),2));p.setBrush(Qt.BrushStyle.NoBrush);p.drawEllipse(QPointF(c.x()+r*self.xy[0],c.y()-r*self.xy[1]),5,5);p.end()
    def update_pos(self,event):
        c,r=self.geom();x=(event.position().x()-c.x())/r;y=(c.y()-event.position().y())/r;n=max(1,math.hypot(x,y));self.xy=(x/n,y/n);self.changed.emit(*self.xy);self.update()
    def mousePressEvent(self,e):
        if e.button()==Qt.MouseButton.LeftButton:self.update_pos(e)
    def mouseMoveEvent(self,e):
        if e.buttons() & Qt.MouseButton.LeftButton:self.update_pos(e)

def wheel_rgb(x,y):
    # Opponent chroma control mapped to existing signed RGB balance parameters.
    return tuple(max(-1,min(1,x*math.cos(a)+y*math.sin(a))) for a in (0,2*math.pi/3,4*math.pi/3))

class ColorPanel(QWidget):
    def __init__(self,editor):
        super().__init__();self.editor=editor;self.clip=None;self.curves={};self.zone='shadow';self.balances={}
        l=QVBoxLayout(self);l.setContentsMargins(6,6,6,6);l.setSpacing(4)
        l.addWidget(QLabel('PRIMARIES • CÂN BẰNG MÀU'))
        wheels=QHBoxLayout();l.addLayout(wheels);self.wheels={};self.wheel_labels={}
        for zone,title in [('shadow','Lift • Vùng tối'),('mid','Gamma • Trung gian'),('highlight','Gain • Vùng sáng')]:
            col=QVBoxLayout();wheels.addLayout(col,1);col.addWidget(QLabel(title),alignment=Qt.AlignmentFlag.AlignHCenter)
            wheel=ColorWheel();wheel.setMinimumSize(80,80);wheel.setMaximumHeight(124);self.wheels[zone]=wheel;col.addWidget(wheel)
            label=QLabel('0 / 0 / 0');label.setAlignment(Qt.AlignmentFlag.AlignCenter);self.wheel_labels[zone]=label;col.addWidget(label)
            wheel.changed.connect(lambda x,y,z=zone:self.set_zone_balance(z,x,y))
            b=QPushButton('Đặt lại');b.clicked.connect(lambda checked=False,z=zone:self.set_zone_balance(z,0,0));col.addWidget(b)
        self.gamma=QDoubleSpinBox();self.gamma.setRange(.1,3);self.gamma.setDecimals(2);self.gamma.setSingleStep(.05)
        line=QHBoxLayout();l.addLayout(line);line.addWidget(QLabel('Gamma tổng'));line.addWidget(self.gamma);line.addStretch();b=QPushButton('Scopes');b.clicked.connect(editor.scopes);line.addWidget(b)
        header=QHBoxLayout();l.addLayout(header);header.addWidget(QLabel('CURVES • RGB'));self.channel=QComboBox();self.channel.addItems(['Tổng','Đỏ','Lục','Lam']);header.addWidget(self.channel);header.addStretch();b=QPushButton('Đặt lại');b.clicked.connect(self.reset_curve);header.addWidget(b)
        self.graph=CurveEditor();self.graph.setMinimumHeight(120);l.addWidget(self.graph,1);self.graph.changed.connect(self.graph_change);self.channel.currentIndexChanged.connect(self.load_curve)
        hint=QLabel('Nhấp để thêm điểm, kéo để chỉnh, chuột phải để xóa điểm.');hint.setWordWrap(True);l.addWidget(hint)
        b=QPushButton('Áp dụng chỉnh màu');b.setObjectName('accent');b.clicked.connect(self.apply);l.addWidget(b);self.load(None)
    def key(self):return ('master','red','green','blue')[max(0,self.channel.currentIndex())]
    def load_curve(self,*_):self.graph.load(self.curves.get(self.key(),''),('#65e1d5','#f47c80','#76d9a0','#81a6ff')[max(0,self.channel.currentIndex())])
    def graph_change(self):self.curves[self.key()]=self.graph.raw()
    def reset_curve(self):self.curves[self.key()]='';self.load_curve()
    def load_zone(self,*_):
        for zone,wheel in self.wheels.items():
            v=self.balances.get(zone,(0,0,0));x=(2*v[0]-v[1]-v[2])/3;y=(v[1]-v[2])/math.sqrt(3);n=max(1,math.hypot(x,y));wheel.xy=(x/n,y/n);wheel.update();self.wheel_labels[zone].setText('%+.2f / %+.2f / %+.2f'%tuple(v))
    def set_zone_balance(self,zone,x,y):
        self.zone=zone;self.balances[zone]=wheel_rgb(x,y);self.load_zone()
    def balance_change(self,x,y):self.set_zone_balance(self.zone,x,y)
    def load(self,clip):
        self.clip=clip;active=bool(clip and clip.get('type') in ('video','image'));c=clip if active else {};self.setEnabled(active);self.curves={k:c.get('curve_'+k,'') for k in ('master','red','green','blue')};self.balances={z:tuple(c.get(z+'_'+k,0) for k in ('red','green','blue')) for z in ('shadow','mid','highlight')};self.gamma.setValue(c.get('gamma',1));self.load_curve();self.load_zone()
    def apply(self):
        if not self.clip or self.clip is not self.editor.selected:return
        data={'curve_'+k:v for k,v in self.curves.items()};data.update({z+'_'+k:v[i] for z,v in self.balances.items() for i,k in enumerate(('red','green','blue'))});data['gamma']=self.gamma.value()
        try:color_filters(data)
        except Exception as e:QMessageBox.warning(self,'Chỉnh màu',str(e));return
        self.editor.snapshot();self.clip.update(data);self.editor.refresh();self.editor.statusBar().showMessage('Đã áp dụng màu — dựng lại xem trước để xem kết quả')

class MixerPanel(QWidget):
    def __init__(self,editor):
        super().__init__();self.editor=editor;l=QVBoxLayout(self);l.addWidget(QLabel('MIXER • 4 RÃNH'));row=QHBoxLayout();l.addLayout(row);self.sliders=[];self.labels=[]
        for name in ('V1','V2','A1','T1'):
            col=QVBoxLayout();row.addLayout(col);col.addWidget(QLabel(name),alignment=Qt.AlignmentFlag.AlignHCenter);s=QSlider(Qt.Orientation.Vertical);s.setRange(0,300);s.setValue(100);s.setMinimumHeight(110);col.addWidget(s,alignment=Qt.AlignmentFlag.AlignHCenter);label=QLabel('100%');col.addWidget(label,alignment=Qt.AlignmentFlag.AlignHCenter);s.valueChanged.connect(lambda v,label=label:label.setText(f'{v}%'));self.sliders.append(s);self.labels.append(label)
        self.duck=QCheckBox('Tự giảm nhạc khi có giọng');self.norm=QCheckBox('Chuẩn hóa -16 LUFS');l.addWidget(self.duck);l.addWidget(self.norm);b=QPushButton('Áp dụng mixer');b.setObjectName('accent');b.clicked.connect(self.apply);l.addWidget(b);b=QPushButton('EQ / vai trò âm thanh clip');b.clicked.connect(editor.audio_studio);l.addWidget(b);l.addStretch()
    def load(self):
        for s,v in zip(self.sliders,self.editor.track_gains):s.setValue(round(v*100))
        self.duck.setChecked(self.editor.duck_music);self.norm.setChecked(self.editor.normalize_audio)
    def apply(self):
        e=self.editor;e.track_gains=[s.value()/100 for s in self.sliders];e.duck_music=self.duck.isChecked();e.normalize_audio=self.norm.isChecked();e._preview_signature=None;e.refresh();e.statusBar().showMessage('Đã áp dụng mixer cho lần dựng tiếp theo')
