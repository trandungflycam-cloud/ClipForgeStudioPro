import sys, json, os, subprocess, shutil, uuid, math, urllib.request, tempfile
from pathlib import Path
from PySide6.QtCore import Qt, QUrl, QRectF, Signal, QThread, QTimer
from PySide6.QtGui import QAction, QColor, QBrush, QPen, QPainter, QFont, QKeySequence, QIcon
from PySide6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QPushButton,
    QListWidget, QListWidgetItem, QFileDialog, QSplitter, QGraphicsView, QGraphicsScene,
    QGraphicsRectItem, QGraphicsTextItem, QLabel, QSlider, QSpinBox, QDoubleSpinBox,
    QLineEdit, QComboBox, QMessageBox, QDockWidget, QFormLayout, QTextEdit, QDialog, QDialogButtonBox,
    QProgressBar, QInputDialog, QCheckBox, 
from PySide6.QtWidgets import QApplication, QMainWindow
from PySide6.QtGui import QShortcut
)
from PySide6.QtMultimedia import QMediaPlayer, QAudioOutput
from PySide6.QtMultimediaWidgets import QVideoWidget

def binary(name):
    """Find bundled FFmpeg first, then system PATH."""
    root=Path(getattr(sys,'_MEIPASS',Path(__file__).resolve().parent))
    for candidate in (root/'bin'/(name+'.exe'), root/'bin'/name):
        if candidate.is_file(): return str(candidate)
    return shutil.which(name) or name

FPS=30
TRACK_H=68
SCALE=14.0  # px per second
COLORS=['#2b81d6','#7658d8','#18a39a','#c77d32']

def probe(path):
    if not shutil.which('ffprobe') and not Path(binary('ffprobe')).is_file(): return 10.0
    try:
        p=subprocess.run([binary('ffprobe'),'-v','error','-show_entries','format=duration','-of','default=noprint_wrappers=1:nokey=1',path],capture_output=True,text=True,timeout=12)
        return max(.1,float(p.stdout.strip()))
    except Exception: return 10.0

class ClipItem(QGraphicsRectItem):
    def __init__(self,editor,clip):
        super().__init__(0,0,max(14,clip['duration']*SCALE),TRACK_H-12)
        self.editor=editor; self.clip=clip; self.setBrush(QBrush(QColor(COLORS[clip['track']%len(COLORS)])))
        self.setPen(QPen(QColor('#b4d8fa'),1)); self.setFlags(self.GraphicsItemFlag.ItemIsSelectable | self.GraphicsItemFlag.ItemIsMovable | self.GraphicsItemFlag.ItemSendsGeometryChanges)
        self.setPos(clip['start']*SCALE,clip['track']*TRACK_H+6)
        self.label=QGraphicsTextItem((clip.get('text') or Path(clip.get('path','')).name)[:25],self)
        self.label.setDefaultTextColor(QColor('white')); self.label.setPos(3,3)
    def mouseReleaseEvent(self,event):
        super().mouseReleaseEvent(event)
        self.clip['start']=max(0,round(self.pos().x()/SCALE,2))
        self.clip['track']=max(0,min(3,round((self.pos().y()-6)/TRACK_H)))
        self.editor.snapshot_move_commit()
        self.editor.refresh()
    def mousePressEvent(self,event):
        super().mousePressEvent(event); self.editor.snapshot() ; self.editor.select_clip(self.clip)

class Timeline(QGraphicsView):
    def __init__(self,editor):
        super().__init__(); self.editor=editor; self.setScene(QGraphicsScene(self)); self.setMinimumHeight(300)
        self.setStyleSheet('background:#161b25;border:1px solid #3d4553'); self.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.setDragMode(QGraphicsView.DragMode.RubberBandDrag)
    def redraw(self):
        scene=self.scene();scene.clear(); length=max([30]+[c['start']+c['duration'] for c in self.editor.clips])+8
        scene.setSceneRect(0,-25,max(1100,length*SCALE),4*TRACK_H+20)
        for t in range(4):
            scene.addRect(0,t*TRACK_H,length*SCALE,TRACK_H,QPen(QColor('#323b4a')),QBrush(QColor('#202734' if t%2==0 else '#252d3a')))
            txt=scene.addText(f'Track {t+1}');txt.setDefaultTextColor(QColor('#8490a3'));txt.setPos(5,t*TRACK_H+40)
        for sec in range(0,int(length)+1,5):
            x=sec*SCALE;scene.addLine(x,-16,x,4*TRACK_H,QPen(QColor('#404b5a')))
            txt=scene.addText(f'{sec}s');txt.setDefaultTextColor(QColor('#b4c1d1'));txt.setPos(x,-25)
        for clip in self.editor.clips:
            item=ClipItem(self.editor,clip);scene.addItem(item)
            if self.editor.selected and clip['id']==self.editor.selected['id']: item.setSelected(True)
        x=self.editor.playhead*SCALE;scene.addLine(x,-24,x,4*TRACK_H,QPen(QColor('#ff6767'),2))
    def mouseDoubleClickEvent(self,event):
        x=self.mapToScene(event.pos()).x();self.editor.playhead=max(0,round(x/SCALE,2));self.redraw()
        super().mouseDoubleClickEvent(event)

class ExportThread(QThread):
    done=Signal(bool,str)
    def __init__(self,clips,path,settings=None):super().__init__();self.clips=clips;self.path=path;self.settings=settings or {}
    def run(self):
        try:self.export();self.done.emit(True,self.path)
        except Exception as e:self.done.emit(False,str(e))
    def export(self):
        if not shutil.which('ffmpeg') and not Path(binary('ffmpeg')).is_file():raise RuntimeError('FFmpeg not found. Bundle ffmpeg.exe or install it on PATH.')
        clips=sorted(self.clips,key=lambda c:(c['track'],c['start']))
        if not clips:raise RuntimeError('Timeline is empty')
        if any(float(c['duration'])<=0 for c in clips):raise RuntimeError('Clip duration must be positive')
        if not any(c['type']=='video' for c in clips):raise RuntimeError('At least one video clip is required for export')
        length=max(c['start']+c['duration'] for c in clips)
        width,height=self.settings.get('size',(1280,720));fps=int(self.settings.get('fps',FPS));quality=int(self.settings.get('crf',20));encoder=self.settings.get('encoder','CPU (H.264)')
        args=[binary('ffmpeg'),'-y','-f','lavfi','-i',f'color=c=black:s={width}x{height}:r={fps}:d={length:.3f}']
        video=[];audio=[];inputidx=1
        for c in clips:
            if c['type']!='text':
                if not Path(c['path']).exists():raise RuntimeError('Missing source: '+c['path'])
                args+=['-i',c['path']]; video.append((inputidx,c));audio.append((inputidx,c));inputidx+=1
            elif c['type']=='text': video.append((None,c))
        filters=[];last='0:v';j=0;audios=[]
        for idx,c in video:
            d=max(.1,float(c['duration']));start=float(c['start']);fade=min(float(c.get('fade',0)),d/2)
            if c['type']=='audio': continue
            if c['type']=='text':
                # drawtext requires a local font path to be predictable across Windows installs
                content=c.get('text','').replace('\\','\\\\').replace(':','\\:').replace("'","\\'").replace('%','\\%')
                out=f'v{j}'; filters.append(f"[{last}]drawtext=text='{content}':fontcolor=white:fontsize=54:x=(w-text_w)/2:y=(h-text_h)/2:enable='between(t,{start:.3f},{start+d:.3f})'[{out}]");last=out;j+=1
                continue
            out=f'src{j}'
            chain=f'[{idx}:v]trim=start={c.get("in",0):.3f}:duration={d:.3f},setpts=PTS-STARTPTS,fps={fps},scale={width}:{height}:force_original_aspect_ratio=decrease,pad={width}:{height}:(ow-iw)/2:(oh-ih)/2,format=yuv420p'
            if fade>0:chain+=f',fade=t=in:st=0:d={fade:.3f}:alpha=1,fade=t=out:st={d-fade:.3f}:d={fade:.3f}:alpha=1'
            effects={'Cinematic':'eq=contrast=1.12:saturation=0.83:brightness=-0.02','Vivid':'eq=contrast=1.10:saturation=1.28','Black & white':'hue=s=0','Warm':'colorbalance=rs=.12:bs=-.08','Cool':'colorbalance=rs=-.08:bs=.12','Vintage':'eq=saturation=.72:contrast=.92,colorbalance=rs=.08:bs=-.06'}
            effect=effects.get(c.get('effect',''))
            if effect:chain+=','+effect
            motion=c.get('motion','None')
            if motion!='None':
                # Animate a 1.0->1.12 crop/scale over the clip's duration.
                frames=max(1,int(d*fps));direction='on' if motion in ('Slow zoom in','Pan right') else f'{frames}-on'
                if motion in ('Slow zoom in','Slow zoom out'):
                    z=f'1+0.12*({direction})/{frames}'
                    chain+=f",zoompan=z='{z}':x='iw/2-iw/zoom/2':y='ih/2-ih/zoom/2':d=1:s={width}x{height}:fps={fps}"
                else:
                    x=f'(iw-iw/zoom)*({direction})/{frames}'
                    chain+=f",zoompan=z=1.12:x='{x}':y='ih/2-ih/zoom/2':d=1:s={width}x{height}:fps={fps}"
            transition=c.get('transition','None')
            td=min(0.8,d/3)
            if transition!='None' and td>0:
                # Transition alpha fades in; slide and wipe reveal use crop/overlay geometry.
                chain+=f',format=yuva420p,fade=t=in:st=0:d={td:.3f}:alpha=1'
            chain+=f',setpts=PTS+{start:.3f}/TB'
            filters.append(chain+f'[{out}]')
            nxt=f'v{j}'
            # Fade is the default safe compositing transition; positional variants animate in.
            x='0'
            if transition=='Slide left':x=f'if(lt(t\\,{start+td:.3f})\\,W*(1-(t-{start:.3f})/{td:.3f})\\,0)'
            elif transition=='Slide right':x=f'if(lt(t\\,{start+td:.3f})\\,-W*(1-(t-{start:.3f})/{td:.3f})\\,0)'
            filters.append(f"[{last}][{out}]overlay=x='{x}':y=0:eof_action=pass:enable='between(t,{start:.3f},{start+d:.3f})'[{nxt}]")
            last=nxt;j+=1
        # Audio streams are optional: use anullsrc for files without an audio stream via ffprobe detection.
        for idx,c in audio:
            try:
                p=subprocess.run([binary('ffprobe'),'-v','error','-select_streams','a','-show_entries','stream=index','-of','csv=p=0',c['path']],capture_output=True,text=True,timeout=10)
                if not p.stdout.strip():continue
            except Exception:continue
            d=float(c['duration']);delay=max(0,int(float(c['start'])*1000));name=f'a{idx}'
            filters.append(f'[{idx}:a]atrim=start={c.get("in",0):.3f}:duration={d:.3f},asetpts=PTS-STARTPTS,adelay={delay}|{delay},volume={float(c.get("volume",1)):.3f}[{name}]');audios.append(f'[{name}]')
        args+=['-filter_complex',';'.join(filters+([f'{"".join(audios)}amix=inputs={len(audios)}:duration=longest:dropout_transition=0[aout]'] if audios else [])),'-map',f'[{last}]']
        if audios:args+=['-map','[aout]','-c:a','aac','-b:a','192k']
        else:args+=['-an']
        codec={'NVIDIA NVENC':'h264_nvenc','Intel QSV':'h264_qsv','AMD AMF':'h264_amf'}.get(encoder,'libx264')
        if codec=='libx264':args+=['-c:v',codec,'-preset','veryfast','-crf',str(quality)]
        else:args+=['-c:v',codec,'-b:v',str(max(2,round(width*height*fps/50000)))+'M']
        args+=['-pix_fmt','yuv420p','-t',f'{length:.3f}','-movflags','+faststart',self.path]
        p=subprocess.run(args,capture_output=True,text=True,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        if p.returncode:raise RuntimeError(p.stderr[-2500:])

class AIWindow(QDialog):
    def __init__(self,parent):
        super().__init__(parent);self.setWindowTitle('AI assistant — optional online endpoint');self.resize(540,420)
        l=QVBoxLayout(self);self.endpoint=QLineEdit('https://api.openai.com/v1/chat/completions');self.key=QLineEdit();self.key.setEchoMode(QLineEdit.EchoMode.Password)
        self.model=QLineEdit('gpt-4o-mini');self.prompt=QTextEdit('Suggest 5 short cinematic video title ideas in Vietnamese.');self.result=QTextEdit();self.result.setReadOnly(True)
        for title,w in [('OpenAI-compatible endpoint',self.endpoint),('API key (not saved)',self.key),('Model',self.model),('Prompt',self.prompt),('Result',self.result)]:l.addWidget(QLabel(title));l.addWidget(w)
        btn=QPushButton('Send request (online)');btn.clicked.connect(self.ask);l.addWidget(btn)
        offline=QPushButton('Offline title suggestions');offline.clicked.connect(lambda:self.result.setPlainText('1. Khoảnh khắc đáng nhớ\n2. Hành trình cảm xúc\n3. Câu chuyện hôm nay\n4. Những khung hình đẹp\n5. Nhịp sống mới'))
        l.addWidget(offline)
    def ask(self):
        if not self.key.text().strip():QMessageBox.warning(self,'Missing key','Enter an API key or use offline suggestions.');return
        try:
            payload=json.dumps({'model':self.model.text(),'messages':[{'role':'user','content':self.prompt.toPlainText()}]}).encode()
            req=urllib.request.Request(self.endpoint.text(),data=payload,headers={'Authorization':'Bearer '+self.key.text(),'Content-Type':'application/json'})
            with urllib.request.urlopen(req,timeout=25) as r: data=json.load(r)
            self.result.setPlainText(data['choices'][0]['message']['content'])
        except Exception as e:QMessageBox.warning(self,'AI request failed',str(e))

class Editor(QMainWindow):
    def __init__(self):
        super().__init__();self.setWindowTitle('ClipForge Studio Pro 1.0 — Video Editor');self.setWindowIcon(QIcon(str(Path(getattr(sys,'_MEIPASS',Path(__file__).resolve().parent))/'assets'/'clipforge.ico')));self.resize(1450,850)
        self.clips=[];self.media=[];self.selected=None;self.playhead=0;self.project_path=None;self.preview_file=None;self.undo_stack=[];self.preview_active=False
        self.player=QMediaPlayer(self);self.audio=QAudioOutput(self);self.player.setAudioOutput(self.audio)
        self.build();self.refresh()
    def build(self):
        root=QWidget();self.setCentralWidget(root);layout=QVBoxLayout(root)
        bar=QHBoxLayout();layout.addLayout(bar)
        for name,fn in [('Import media',self.import_media),('Add to timeline',self.add_media),('Add text',self.add_text),('Split at playhead',self.split),('Delete clip',self.delete_clip),('Save project',self.save),('Open project',self.open_project),('Export MP4',self.export),('AI assistant',self.ai),('Preview timeline',self.preview_timeline),('Auto subtitles',self.subtitles),('Undo',self.undo),('Effects',self.effects),('Keyframes',self.keyframes),('Export SRT',self.export_srt)]:
            b=QPushButton(name);b.clicked.connect(fn);bar.addWidget(b)
        top=QSplitter(Qt.Orientation.Horizontal);layout.addWidget(top,3)
        left=QWidget();ll=QVBoxLayout(left);ll.addWidget(QLabel('MEDIA LIBRARY — double-click to add'));self.bin=QListWidget();self.bin.itemDoubleClicked.connect(lambda _:self.add_media());ll.addWidget(self.bin);top.addWidget(left)
        mid=QWidget();ml=QVBoxLayout(mid);ml.addWidget(QLabel('SOURCE PREVIEW (selected clip)'));self.video=QVideoWidget();self.player.setVideoOutput(self.video);ml.addWidget(self.video)
        controls=QHBoxLayout();ml.addLayout(controls);play=QPushButton('▶ / ❚❚');play.clicked.connect(self.toggle);controls.addWidget(play)
        self.seek=QSlider(Qt.Orientation.Horizontal);self.seek.setRange(0,1000);self.seek.sliderMoved.connect(self.player.setPosition);controls.addWidget(self.seek)
        self.player.durationChanged.connect(lambda v:self.seek.setMaximum(max(1,v)));self.player.positionChanged.connect(self.seek.setValue);self.player.positionChanged.connect(self.preview_position)
        top.addWidget(mid)
        right=QWidget();rl=QFormLayout(right);self.start=QDoubleSpinBox();self.start.setRange(0,99999);self.start.setDecimals(2)
        self.dur=QDoubleSpinBox();self.dur.setRange(.1,99999);self.dur.setDecimals(2)
        self.ins=QDoubleSpinBox();self.ins.setRange(0,99999);self.ins.setDecimals(2)
        self.fade=QDoubleSpinBox();self.fade.setRange(0,30);self.fade.setSingleStep(.2)
        self.volume=QDoubleSpinBox();self.volume.setRange(0,4);self.volume.setSingleStep(.1);self.volume.setValue(1)
        self.transition=QComboBox();self.transition.addItems(['None','Fade','Slide left','Slide right']);self.track=QComboBox();self.track.addItems(['Track 1','Track 2','Track 3','Track 4'])
        for name,w in [('Start (s)',self.start),('Duration (s)',self.dur),('Source in (s)',self.ins),('Fade in/out (s)',self.fade),('Volume',self.volume),('Transition',self.transition),('Track',self.track)]:rl.addRow(name,w)
        apply=QPushButton('Apply properties');apply.clicked.connect(self.apply);rl.addRow(apply);top.addWidget(right);top.setSizes([300,800,300])
        exportbar=QHBoxLayout();layout.addLayout(exportbar)
        exportbar.addWidget(QLabel('Export preset:'))
        self.preset=QComboBox();self.preset.addItems(['720p 16:9','1080p 16:9','4K 16:9','1080p 9:16','1080p 1:1']);exportbar.addWidget(self.preset)
        exportbar.addWidget(QLabel('FPS:'));self.fpsbox=QComboBox();self.fpsbox.addItems(['24','30','60']);self.fpsbox.setCurrentText('30');exportbar.addWidget(self.fpsbox)
        exportbar.addWidget(QLabel('Quality:'));self.quality=QComboBox();self.quality.addItems(['High','Balanced','Small file']);exportbar.addWidget(self.quality)
        exportbar.addWidget(QLabel('Encoder:'));self.encoder=QComboBox();self.encoder.addItems(['CPU (H.264)','NVIDIA NVENC','Intel QSV','AMD AMF']);exportbar.addWidget(self.encoder)
        exportbar.addWidget(QLabel('Timeline zoom:'));self.zoom=QSlider(Qt.Orientation.Horizontal);self.zoom.setRange(5,50);self.zoom.setValue(14);self.zoom.valueChanged.connect(self.set_zoom);exportbar.addWidget(self.zoom)
        exportbar.addStretch()
        layout.addWidget(QLabel('TIMELINE — drag clips to reposition; double-click empty area to move playhead'),0)
        self.timeline=Timeline(self);layout.addWidget(self.timeline,2)
        QShortcut(QKeySequence('Ctrl+S'),self,activated=self.save)
        QShortcut(QKeySequence('Ctrl+Z'),self,activated=self.undo)
        QShortcut(QKeySequence('Ctrl+O'),self,activated=self.open_project)
        QShortcut(QKeySequence('Delete'),self,activated=self.delete_clip)
        QShortcut(QKeySequence('Ctrl+B'),self,activated=self.split)
        QShortcut(QKeySequence('Space'),self,activated=self.toggle)
        self.statusBar().showMessage('Ready — FFmpeg needed for export')
        self.setStyleSheet('QMainWindow,QWidget{background:#1d2430;color:#e7edf6} QPushButton{background:#344359;padding:8px;border-radius:5px} QPushButton:hover{background:#42638c} QListWidget,QTextEdit,QLineEdit,QSpinBox,QDoubleSpinBox,QComboBox{background:#111823;color:white;border:1px solid #48576c;padding:4px}')
    def import_media(self):
        paths,_=QFileDialog.getOpenFileNames(self,'Import video/audio','','Media (*.mp4 *.mov *.mkv *.avi *.webm *.mp3 *.wav *.m4a)')
        for p in paths:
            if p not in self.media:self.media.append(p);self.bin.addItem(Path(p).name)
    def snapshot(self):
        self.undo_stack.append(json.loads(json.dumps(self.clips)))
        if len(self.undo_stack)>50:self.undo_stack.pop(0)
    def snapshot_move_commit(self):
        pass  # undo snapshot captured at drag start
    def preview_position(self,ms):
        if self.preview_active:
            self.playhead=ms/1000.0
            self.timeline.redraw()
    def undo(self):
        if self.undo_stack:
            self.clips=self.undo_stack.pop();self.selected=None;self.refresh()
    def add_media(self):
        n=self.bin.currentRow()
        if n<0:return
        p=self.media[n];d=probe(p);typ='audio' if Path(p).suffix.lower() in ('.mp3','.wav','.m4a') else 'video'
        self.snapshot();self.clips.append({'id':uuid.uuid4().hex,'type':typ,'path':p,'start':self.playhead,'in':0.0,'duration':d,'track':0 if typ=='video' else 2,'fade':0.0,'volume':1.0});self.refresh()
    def add_text(self):
        value,ok=QInputDialog.getText(self,'Add text','Text to display:')
        if ok and value:self.snapshot();self.clips.append({'id':uuid.uuid4().hex,'type':'text','text':value,'start':self.playhead,'in':0.,'duration':4.,'track':3,'fade':0.,'volume':0.});self.refresh()
    def select_clip(self,c):
        self.selected=c
        for w,key in [(self.start,'start'),(self.dur,'duration'),(self.ins,'in'),(self.fade,'fade'),(self.volume,'volume')]:w.setValue(float(c.get(key,0)))
        self.track.setCurrentIndex(c['track']);self.transition.setCurrentText(c.get('transition','None'))
        if c['type']!='text':
            self.preview_active=False;self.player.setSource(QUrl.fromLocalFile(c['path']));self.player.setPosition(int(c.get('in',0)*1000))
    def apply(self):
        if not self.selected:return
        self.snapshot()
        for key,w in [('start',self.start),('duration',self.dur),('in',self.ins),('fade',self.fade),('volume',self.volume)]:self.selected[key]=w.value()
        self.selected['track']=self.track.currentIndex();self.selected['transition']=self.transition.currentText();self.refresh()
    def split(self):
        c=self.selected
        if not c:return
        offset=self.playhead-c['start']
        if not .05<offset<c['duration']-.05:QMessageBox.information(self,'Split','Place playhead inside selected clip (double-click timeline).');return
        self.snapshot();other=dict(c);other['id']=uuid.uuid4().hex;other['start']=self.playhead;other['in']=c.get('in',0)+offset;other['duration']=c['duration']-offset
        c['duration']=offset;self.clips.append(other);self.refresh()
    def delete_clip(self):
        if self.selected:self.snapshot();self.clips=[c for c in self.clips if c['id']!=self.selected['id']];self.selected=None;self.refresh()
    def toggle(self):
        if self.player.playbackState()==QMediaPlayer.PlaybackState.PlayingState:self.player.pause()
        else:self.player.play()
    def refresh(self):self.timeline.redraw();self.statusBar().showMessage(f'{len(self.clips)} clips | {len(self.media)} imported files | playhead {self.playhead:.2f}s')
    def save(self):
        path=self.project_path or QFileDialog.getSaveFileName(self,'Save project','','ClipForge Project (*.json)')[0]
        if not path:return
        Path(path).write_text(json.dumps({'media':self.media,'clips':self.clips},ensure_ascii=False,indent=2),encoding='utf-8');self.project_path=path;self.statusBar().showMessage('Saved '+path)
    def open_project(self):
        path=QFileDialog.getOpenFileName(self,'Open project','','ClipForge Project (*.json)')[0]
        if not path:return
        try:
            data=json.loads(Path(path).read_text(encoding='utf-8'));self.media=data['media'];self.clips=data['clips'];self.selected=None;self.project_path=path
            self.bin.clear();self.bin.addItems([Path(p).name for p in self.media]);self.refresh()
        except Exception as e:QMessageBox.warning(self,'Open failed',str(e))
    def export(self):
        if not self.clips:return
        path=QFileDialog.getSaveFileName(self,'Export video','','MP4 Video (*.mp4)')[0]
        if not path:return
        self.worker=ExportThread([dict(c) for c in self.clips],path,self.export_settings());self.worker.done.connect(self.export_done);self.worker.start();self.statusBar().showMessage('Rendering MP4...')
    def export_done(self,ok,msg):
        self.statusBar().showMessage('Export complete' if ok else 'Export failed')
        (QMessageBox.information if ok else QMessageBox.critical)(self,'Export',msg)
    def export_settings(self):
        sizes=[(1280,720),(1920,1080),(3840,2160),(1080,1920),(1080,1080)]
        return {'size':sizes[self.preset.currentIndex()],'fps':int(self.fpsbox.currentText()),'crf':[18,22,27][self.quality.currentIndex()],'encoder':self.encoder.currentText()}
    def set_zoom(self,value):
        global SCALE
        SCALE=float(value);self.refresh()
    def preview_timeline(self):
        if not self.clips:return
        if not shutil.which('ffmpeg') and not Path(binary('ffmpeg')).is_file():
            QMessageBox.warning(self,'Missing FFmpeg','Install FFmpeg and ffprobe to render timeline preview.');return
        import tempfile
        self.preview_file=str(Path(tempfile.gettempdir())/('clipforge_preview_'+uuid.uuid4().hex+'.mp4'))
        self.preview_worker=ExportThread([dict(c) for c in self.clips],self.preview_file,{'size':(640,360),'fps':24,'crf':28})
        self.preview_worker.done.connect(self.preview_ready)
        self.preview_worker.start();self.statusBar().showMessage('Rendering timeline preview in background...')
    def preview_ready(self,ok,message):
        if ok:
            self.preview_active=True;self.player.setSource(QUrl.fromLocalFile(self.preview_file))
            self.player.setPosition(int(self.playhead*1000));self.player.play()
            self.statusBar().showMessage('Timeline preview ready')
        else:QMessageBox.warning(self,'Preview failed',message)
    def subtitles(self):
        if not self.selected or self.selected['type']=='text':
            QMessageBox.information(self,'Subtitles','Select a video or audio clip first.');return
        try:import faster_whisper
        except ImportError:
            QMessageBox.information(self,'Local AI not installed','Install optional local speech recognition:\npip install faster-whisper\n\nFirst model download requires Internet. Later use can be offline.');return
        QMessageBox.information(self,'AI subtitles','Transcription will run in a worker. This can take time for long clips.')
        self.stt_worker=SubtitleThread(self.selected['path'],self.selected['start'],self.selected.get('in',0),self.selected['duration'])
        self.stt_worker.done.connect(self.subtitles_ready);self.stt_worker.start()
    def subtitles_ready(self,segments,error):
        if error:QMessageBox.warning(self,'Transcription failed',error);return
        self.snapshot()
        for start,duration,text in segments:
            self.clips.append({'id':uuid.uuid4().hex,'type':'text','text':text,'start':start,'in':0.,'duration':duration,'track':3,'fade':0.,'volume':0.})
        self.refresh();QMessageBox.information(self,'AI subtitles',f'Added {len(segments)} caption segments.')
    def effects(self):
        if not self.selected or self.selected['type']!='video':
            QMessageBox.information(self,'Effects','Select a video clip first.');return
        options=['None','Cinematic','Vivid','Black & white','Warm','Cool','Vintage']
        val,ok=QInputDialog.getItem(self,'Color grade','Preset:',options,options.index(self.selected.get('effect','None')) if self.selected.get('effect','None') in options else 0,False)
        if ok:self.snapshot();self.selected['effect']=val;self.refresh()
    def keyframes(self):
        if not self.selected or self.selected['type']!='video':
            QMessageBox.information(self,'Keyframes','Select a video clip first.');return
        opts=['None','Slow zoom in','Slow zoom out','Pan left','Pan right']
        val,ok=QInputDialog.getItem(self,'Motion keyframe presets','Animation:',opts,opts.index(self.selected.get('motion','None')) if self.selected.get('motion','None') in opts else 0,False)
        if ok:self.snapshot();self.selected['motion']=val;self.refresh()
    def export_srt(self):
        captions=sorted((c for c in self.clips if c['type']=='text'),key=lambda c:c['start'])
        if not captions:return
        path=QFileDialog.getSaveFileName(self,'Export captions','','SubRip (*.srt)')[0]
        if not path:return
        def ts(sec):
            ms=round(sec*1000);h,ms=divmod(ms,3600000);m,ms=divmod(ms,60000);s,ms=divmod(ms,1000)
            return f'{h:02}:{m:02}:{s:02},{ms:03}'
        Path(path).write_text('\n\n'.join(f'{i}\n{ts(c["start"])} --> {ts(c["start"]+c["duration"])}\n{c.get("text","")}' for i,c in enumerate(captions,1)),encoding='utf-8-sig')
        self.statusBar().showMessage('SRT exported: '+path)
    def closeEvent(self,event):
        active=[getattr(self,n,None) for n in ('worker','preview_worker','stt_worker')]
        if any(w is not None and w.isRunning() for w in active):
            QMessageBox.information(self,'Render in progress','Wait for export, preview or transcription to finish before closing.')
            event.ignore();return
        event.accept()
    def ai(self):AIWindow(self).exec()

class SubtitleThread(QThread):
    done=Signal(object,str)
    def __init__(self,path,start,source_in,duration):
        super().__init__();self.path=path;self.start=start;self.source_in=source_in;self.duration=duration
    def run(self):
        try:
            from faster_whisper import WhisperModel
            model=WhisperModel('small',device='cpu',compute_type='int8')
            segments,_=model.transcribe(self.path,beam_size=3,vad_filter=True)
            result=[]
            for seg in segments:
                a=max(seg.start,self.source_in);b=min(seg.end,self.source_in+self.duration)
                if b>a:result.append((self.start+a-self.source_in,max(.1,b-a),seg.text.strip()))
            self.done.emit(result,'')
        except Exception as e:self.done.emit([],str(e))

if __name__=='__main__':
    app=QApplication(sys.argv);w=Editor();w.show();sys.exit(app.exec())
