import sys, json, os, subprocess, shutil, uuid, math, urllib.request, tempfile
from pathlib import Path
from studio_ui import EffectLibrary, MediaAnalysis, ColorPanel, MixerPanel, EFFECTS, MIME
from shortcuts_ui import ShortcutManager
from resolve_ui import SourceViewer, TimelineOverview, RESOLVE_STYLE, PAGE_PROFILES
from PySide6.QtWidgets import QButtonGroup
from advanced import color_filters, mask_filter, parse_keyframes, keyframe_expression, audio_filters, clamp, film_filters, slice_keys
from PySide6.QtCore import Qt, QUrl, QRectF, Signal, QThread, QTimer, QSize, QMimeData, QLocale
from PySide6.QtGui import QAction, QColor, QBrush, QPen, QPainter, QFont, QKeySequence, QIcon, QShortcut, QPixmap, QDrag
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QPushButton,
    QListWidget, QListWidgetItem, QFileDialog, QSplitter, QGraphicsView, QGraphicsScene,
    QGraphicsRectItem, QGraphicsTextItem, QLabel, QSlider, QSpinBox, QDoubleSpinBox,
    QLineEdit, QComboBox, QMessageBox, QDockWidget, QFormLayout, QTextEdit,
    QDialog, QDialogButtonBox, QProgressBar, QInputDialog, QCheckBox, QTabWidget, QScrollArea, QAbstractItemView, QGraphicsPixmapItem, QFrame, QStyle, QStackedWidget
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
TRACK_H=64
SCALE=42.0  # px per second
COLORS=['#385d81','#426f9a','#397054','#956e43']
GUTTER=104
TRANSITIONS=['None','Fade','Slide left','Slide right','Slide up','Slide down']
TRANSITION_LABELS=['Không','Hòa tan','Trượt trái','Trượt phải','Trượt lên','Trượt xuống']
IMAGES={'.png','.jpg','.jpeg','.bmp','.webp'}
AUDIO={'.mp3','.wav','.m4a','.aac','.flac','.ogg'}

def probe(path):
    if not shutil.which('ffprobe') and not Path(binary('ffprobe')).is_file(): return 10.0
    try:
        p=subprocess.run([binary('ffprobe'),'-v','error','-show_entries','format=duration','-of','default=noprint_wrappers=1:nokey=1',path],capture_output=True,text=True,timeout=12)
        return max(.1,float(p.stdout.strip()))
    except Exception: return 10.0

class MediaList(QListWidget):
    def startDrag(self, actions):
        row=self.currentRow()
        if row<0:return
        mime=QMimeData();mime.setData('application/x-clipforge-media',str(row).encode())
        drag=QDrag(self);drag.setMimeData(mime);drag.exec(Qt.DropAction.CopyAction)

class ClipItem(QGraphicsRectItem):
    def __init__(self,editor,clip):
        super().__init__(0,0,max(8,clip['duration']*SCALE),TRACK_H-8)
        self.editor=editor;self.clip=clip;self.edge=None;self.setBrush(QBrush(QColor(COLORS[clip['track']%len(COLORS)])))
        self.setPen(QPen(QColor('#e15a52' if editor.selected is clip else '#53616c'),2 if editor.selected is clip else 1))
        self.setFlags(self.GraphicsItemFlag.ItemIsSelectable | self.GraphicsItemFlag.ItemIsMovable)
        self.setFlag(self.GraphicsItemFlag.ItemClipsChildrenToShape,True)
        self.setPos(GUTTER+clip['start']*SCALE,clip['track']*TRACK_H+4)
        path=clip.get('path','');pix=editor.thumbs.get(path)
        self.path=path;self.pix=pix

        self.label=QGraphicsTextItem((clip.get('text') or Path(path).name)[:40],self)
        self.label.setDefaultTextColor(QColor('white'));self.label.setPos(2,-1);self.label.setAcceptedMouseButtons(Qt.MouseButton.NoButton)
    def paint(self,painter,option,widget=None):
        super().paint(painter,option,widget);r=self.rect();painter.save();painter.setClipRect(r);width=r.width();c=self.clip;info=self.editor.media_analysis.get(self.path,{})
        frames=info.get('frames',[]);peaks=info.get('peaks',[]);step=info.get('step',.1);speed=float(c.get('speed',1));source=float(c.get('in',0));duration=float(c['duration'])
        def time_at(x):
            offset=max(0,min(duration,x/max(width,1)*duration));return source+(duration-offset if c.get('reverse') else offset)*speed
        if c['type'] in ('video','image'):
            for x in range(3,min(int(width),100000),66):
                pix=min(frames,key=lambda pair:abs(pair[0]-time_at(x)))[1] if frames else self.pix
                if pix is not None and not pix.isNull():painter.drawPixmap(QRectF(x,22,64,35 if not peaks else 23),pix,QRectF(pix.rect()))
        if peaks and c['type'] in ('video','audio'):
            center=47 if c['type']=='audio' else 53;height=16 if c['type']=='audio' else 7;painter.setPen(QPen(QColor('#8be8c5'),1))
            for x in range(3,min(int(width),100000),3):
                idx=int(time_at(x)/step)
                if 0<=idx<len(peaks):
                    v=max(1,peaks[idx]*height);painter.drawLine(QRectF(x,center-v,0,v*2).topLeft(),QRectF(x,center-v,0,v*2).bottomLeft())
        if c.get('effect','None')!='None':painter.setPen(QColor('#e7fffd'));painter.drawText(QRectF(max(0,width-26),2,24,17),Qt.AlignmentFlag.AlignCenter,'FX')
        painter.restore()
    def mousePressEvent(self,event):
        self.editor.snapshot();self.editor.select_clip(self.clip)
        self.origin=(self.clip['start'],self.clip['duration'],self.clip.get('in',0.0))
        self.press_x=event.scenePos().x();w=self.rect().width();x=event.pos().x()
        self.edge='left' if w>20 and x<7 else 'right' if w>20 and x>w-7 else None
        if self.edge and self.clip.get('reverse'):self.edge=None
        if self.edge:event.accept()
        else:super().mousePressEvent(event)
    def mouseMoveEvent(self,event):
        if not self.edge:super().mouseMoveEvent(event);return
        start,duration,source=self.origin;delta=(event.scenePos().x()-self.press_x)/SCALE
        speed=self.clip.get('speed',1.0)
        if self.edge=='left':
            low=max(-start,-source/speed) if self.clip['type'] in ('video','audio') else -start
            delta=max(low,min(duration-.1,delta));self.clip.update(start=start+delta,duration=duration-delta,**{'in':source+delta*speed if self.clip['type'] in ('video','audio') else 0.0})
            self.setX(GUTTER+self.clip['start']*SCALE)
        else:
            limit=self.clip.get('source_duration',source+duration*speed)
            length=max(.1,duration+delta)
            if self.clip['type'] in ('video','audio'):length=min(length,max(.1,(limit-source)/speed))
            self.clip['duration']=length
        self.setRect(0,0,max(8,self.clip['duration']*SCALE),TRACK_H-8);event.accept()
    def mouseReleaseEvent(self,event):
        if not self.edge:
            super().mouseReleaseEvent(event)
            start=max(0,(self.pos().x()-GUTTER)/SCALE)
            self.clip['start']=self.editor.snap(start,self.clip)
            self.clip['track']=max(0,min(3,round((self.pos().y()-4)/TRACK_H)))
        self.edge=None;QTimer.singleShot(0,self.editor.refresh)

class Timeline(QGraphicsView):
    def __init__(self,editor):
        super().__init__();self.editor=editor;self.setScene(QGraphicsScene(self));self.setMinimumHeight(218)
        self.setAlignment(Qt.AlignmentFlag.AlignLeft|Qt.AlignmentFlag.AlignTop);self.setAcceptDrops(True);self.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.marker=None
    def redraw(self):
        scene=self.scene();self.marker=None;scene.clear();length=max([20]+[c['start']+c['duration'] for c in self.editor.clips])+5
        width=max(900,length*SCALE);scene.setSceneRect(0,-27,GUTTER+width,4*TRACK_H+27)
        for t,title in enumerate(['Video chính','Video phủ','Âm thanh','Văn bản']):
            scene.addRect(0,t*TRACK_H,GUTTER,TRACK_H,QPen(QColor('#35383e')),QBrush(QColor('#202328')))
            scene.addRect(GUTTER,t*TRACK_H,width,TRACK_H,QPen(QColor('#303338')),QBrush(QColor('#17191d' if t%2==0 else '#1b1e23')))
            txt=scene.addText(title);txt.setDefaultTextColor(QColor('#c2c6cc'));txt.setPos(5,t*TRACK_H+20)
        step=1 if SCALE>=35 else 5 if SCALE>=10 else 10
        for sec in range(0,int(length)+1,step):
            x=GUTTER+sec*SCALE;scene.addLine(x,-4,x,4*TRACK_H,QPen(QColor('#292d32')))
            txt=scene.addText(f'{sec//60:02}:{sec%60:02}');txt.setDefaultTextColor(QColor('#a0a7ae'));txt.setPos(x,-27)
        for clip in self.editor.clips:
            item=ClipItem(self.editor,clip);scene.addItem(item)
            if self.editor.selected is clip:item.setSelected(True)
        self.marker=scene.addLine(0,-25,0,4*TRACK_H,QPen(QColor('#e15a52'),2));self.marker.setZValue(100);self.marker.setAcceptedMouseButtons(Qt.MouseButton.NoButton);self.update_marker()
    def update_marker(self):
        if self.marker is not None:self.marker.setX(GUTTER+self.editor.playhead*SCALE)
    def mousePressEvent(self,event):
        pos=self.mapToScene(event.pos());item=self.itemAt(event.pos())
        while item and not isinstance(item,ClipItem):item=item.parentItem()
        if event.button()==Qt.MouseButton.LeftButton and not item and pos.x()>=GUTTER:
            self.editor.seek_timeline(max(0,(pos.x()-GUTTER)/SCALE));event.accept();return
        super().mousePressEvent(event)
    def dragEnterEvent(self,event):
        if event.mimeData().hasFormat('application/x-clipforge-media') or event.mimeData().hasFormat(MIME):event.acceptProposedAction()
        else:super().dragEnterEvent(event)
    def dragMoveEvent(self,event):
        if event.mimeData().hasFormat('application/x-clipforge-media') or event.mimeData().hasFormat(MIME):event.acceptProposedAction()
        else:super().dragMoveEvent(event)
    def dropEvent(self,event):
        if event.mimeData().hasFormat(MIME):
            item=self.itemAt(event.position().toPoint())
            while item and not isinstance(item,ClipItem):item=item.parentItem()
            if item is not None:
                self.editor.apply_effect(bytes(event.mimeData().data(MIME)).decode(),item.clip);event.acceptProposedAction()
            else:event.ignore()
            return
        if event.mimeData().hasFormat('application/x-clipforge-media'):
            pos=self.mapToScene(event.position().toPoint());row=int(bytes(event.mimeData().data('application/x-clipforge-media')).decode())
            self.editor.add_media_at(row,max(0,(pos.x()-GUTTER)/SCALE),max(0,min(3,int(pos.y()/TRACK_H))));event.acceptProposedAction()
        else:super().dropEvent(event)

class ExportThread(QThread):
    done=Signal(bool,str)
    def __init__(self,clips,path,settings=None):super().__init__();self.clips=clips;self.path=path;self.settings=settings or {}
    def run(self):
        try:
            with tempfile.TemporaryDirectory() as temp:self.text_dir=Path(temp);self.export()
            self.done.emit(True,self.path)
        except Exception as e:self.done.emit(False,str(e))
    def export(self):
        if not shutil.which('ffmpeg') and not Path(binary('ffmpeg')).is_file():raise RuntimeError('Không tìm thấy FFmpeg. Cần đóng gói ffmpeg.exe hoặc cài vào PATH.')
        clips=sorted(self.clips,key=lambda c:(c['track'],c['start']))
        if not clips:raise RuntimeError('Dòng thời gian đang trống')
        if any(float(c['duration'])<=0 for c in clips):raise RuntimeError('Thời lượng đoạn phải lớn hơn 0')
        if not any(c['type'] in ('video','image') for c in clips):raise RuntimeError('Cần ít nhất một video hoặc ảnh để xuất')
        length=max(c['start']+c['duration'] for c in clips)
        width,height=self.settings.get('size',(1280,720));fps=int(self.settings.get('fps',FPS));quality=int(self.settings.get('crf',20));encoder=self.settings.get('encoder','CPU (H.264)')
        args=[binary('ffmpeg'),'-y','-filter_complex_threads','1','-f','lavfi','-i',f'color=c=black:s={width}x{height}:r={fps}:d={length:.3f}']
        video=[];audio=[];inputidx=1
        for c in clips:
            if c['type']!='text':
                if not Path(c['path']).exists():raise RuntimeError('Thiếu tệp nguồn: '+c['path'])
                args+=((['-loop','1','-framerate',str(fps),'-t',str(c['duration'])] if c['type']=='image' else [])+['-i',c['path']]); video.append((inputidx,c));audio.append((inputidx,c));inputidx+=1
            elif c['type']=='text': video.append((None,c))
        filters=[];last='0:v';j=0;audios=[];voices=[];music=[]
        for idx,c in video:
            d=max(.1,float(c['duration']));start=float(c['start']);speed=float(c.get('speed',1)) if c['type']=='video' else 1.;fade=min(float(c.get('fade',0)),d/2)
            if c['type']=='audio': continue
            if c['type']=='text':
                # drawtext requires a local font path to be predictable across Windows installs
                txt=self.text_dir/f'caption_{j}.txt';txt.write_text(c.get('text',''),encoding='utf-8')
                escaped=str(txt).replace('\\','/').replace(':',r'\:').replace("'",r"\'")
                font=Path(os.environ.get('WINDIR','C:/Windows'))/'Fonts'/'arial.ttf'
                if not font.exists():font=Path('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf')
                fontarg=":fontfile='"+str(font).replace('\\','/').replace(':',r'\:')+"'" if font.exists() else ''
                color=c.get('text_color','#ffffff');size=max(12,int(c.get('font_size',54)*height/1080));x=float(c.get('x',0));y=float(c.get('y',0))
                out=f'v{j}'; filters.append(f"[{last}]drawtext=textfile='{escaped}'{fontarg}:expansion=none:fontcolor={color}:fontsize={size}:x=(w-text_w)/2+w*{x/100}:y=(h-text_h)/2+h*{y/100}:enable='between(t,{start:.3f},{start+d:.3f})'[{out}]");last=out;j+=1
                continue
            out=f'src{j}'
            chain=f'[{idx}:v]trim=start={c.get("in",0):.3f}:duration={d*speed:.3f},{("reverse," if c.get("reverse") and c["type"]=="video" else "")}setpts=(PTS-STARTPTS)/{speed:.4f},{("tpad=stop_mode=clone:stop_duration=0.2,minterpolate=fps="+str(fps)+":mi_mode=mci:mc_mode=aobmc:me_mode=bidir" if c.get("optical_flow") and c["type"]=="video" else "fps="+str(fps))},scale={width}:{height}:force_original_aspect_ratio=decrease,pad={width}:{height}:(ow-iw)/2:(oh-ih)/2,format=yuva420p'
            for extra in film_filters(c,fps):chain+=','+extra
            effects={'Cinematic':'eq=contrast=1.12:saturation=0.83:brightness=-0.02','Vivid':'eq=contrast=1.10:saturation=1.28','Black & white':'hue=s=0','Warm':'colorbalance=rs=.12:bs=-.08','Cool':'colorbalance=rs=-.08:bs=.12','Vintage':'eq=saturation=.72:contrast=.92,colorbalance=rs=.08:bs=-.06'}
            effect=effects.get(c.get('effect',''))
            if effect:chain+=','+effect
            chain+=f',eq=brightness={float(c.get("brightness",0)):.3f}:contrast={float(c.get("contrast",1)):.3f}:saturation={float(c.get("saturation",1)):.3f}'
            for extra in color_filters(c):chain+=','+extra
            if c.get('lut'):
                source=Path(c['lut'])
                if not source.is_file():raise RuntimeError('Thiếu LUT: '+str(source))
                lut=self.text_dir/f'lut_{j}.cube';shutil.copyfile(source,lut)
                escaped=str(lut).replace('\\','/').replace(':',r'\:').replace("'",r"\'")
                chain+=f",lut3d=file='{escaped}'"
            if c.get('sharpen'):chain+=f',unsharp=5:5:{min(2,max(0,float(c["sharpen"]))):.2f}'
            if c.get('blur'):chain+=f',gblur=sigma={min(20,max(0,float(c["blur"]))):.2f}'
            if c.get('vignette'):chain+=',vignette=PI/5'
            if c.get('flip'):chain+=',hflip' 
            rotation=float(c.get('rotation',0))
            if rotation:chain+=f',rotate={rotation}*PI/180:c=black@0' 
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
            td=min(float(c.get('transition_duration',.8)),d/2)
            zoom=float(c.get('scale',100))/100
            if abs(zoom-1)>.001:chain+=f',scale={max(2,round(width*zoom/2)*2)}:{max(2,round(height*zoom/2)*2)}'
            chain+=',format=yuva420p'
            if c.get('chroma'):
                color=str(c.get('key_color','#00ff00'))
                if len(color)!=7 or not color.startswith('#') or any(x not in '0123456789abcdefABCDEF' for x in color[1:]):raise RuntimeError('Màu phông không hợp lệ')
                chain+=f',colorkey=0x{color[1:]}:{max(.01,min(1,float(c.get("key_similarity",.2)))):.3f}:{max(0,min(1,float(c.get("key_blend",.1)))):.3f},format=yuva420p'
            mask=mask_filter(c)
            if mask:chain+=','+mask
            fade_in=max(fade,td if transition!='None' else 0)
            if fade_in>0:chain+=f',fade=t=in:st=0:d={fade_in:.3f}:alpha=1'
            if fade>0:chain+=f',fade=t=out:st={d-fade:.3f}:d={fade:.3f}:alpha=1'
            chain+=f',colorchannelmixer=aa={float(c.get("opacity",100))/100:.3f},setpts=PTS+{start:.3f}/TB'
            filters.append(chain+f'[{out}]')
            nxt=f'v{j}'
            # Fade is the default safe compositing transition; positional variants animate in.
            x=f'(W-w)/2+{float(c.get("x",0))*width/100:.3f}';y=f'(H-h)/2+{float(c.get("y",0))*height/100:.3f}'
            points=c.get('position_keys',[])
            if points:
                x=f'(W-w)/2+W/100*({keyframe_expression(points,1,start,c.get("key_ease",True))})'
                y=f'(H-h)/2+H/100*({keyframe_expression(points,2,start,c.get("key_ease",True))})'
            elif c.get('animate_position'):
                progress=f'min(1,max(0,(t-{start:.4f})/{d:.4f}))'
                if c.get('ease_position'):progress=f'({progress})*({progress})*(3-2*({progress}))'
                x+=f'+({float(c.get("end_x",0))-float(c.get("x",0)):.4f})*W/100*({progress})'
                y+=f'+({float(c.get("end_y",0))-float(c.get("y",0)):.4f})*H/100*({progress})'
            if td>0 and transition=='Slide left':x+=f'+W*max(0,1-(t-{start:.3f})/{td:.3f})'
            elif td>0 and transition=='Slide right':x+=f'-W*max(0,1-(t-{start:.3f})/{td:.3f})'
            elif td>0 and transition=='Slide up':y+=f'+H*max(0,1-(t-{start:.3f})/{td:.3f})'
            elif td>0 and transition=='Slide down':y+=f'-H*max(0,1-(t-{start:.3f})/{td:.3f})'
            filters.append(f"[{last}][{out}]overlay=x='{x}':y='{y}':eof_action=pass:enable='between(t,{start:.3f},{start+d:.3f})'[{nxt}]")
            last=nxt;j+=1
        # Audio streams are optional: use anullsrc for files without an audio stream via ffprobe detection.
        for idx,c in audio:
            if c['type']=='image' or c.get('mute'):continue
            try:
                p=subprocess.run([binary('ffprobe'),'-v','error','-select_streams','a','-show_entries','stream=index','-of','csv=p=0',c['path']],capture_output=True,text=True,timeout=10)
                if not p.stdout.strip():continue
            except Exception:continue
            d=float(c['duration']);speed=float(c.get('speed',1));delay=max(0,int(float(c['start'])*1000));name=f'a{idx}'
            af=min(float(c.get('fade',0)),d/2);afilter=f',afade=t=in:d={af:.3f},afade=t=out:st={d-af:.3f}:d={af:.3f}' if af>0 else ''
            if c.get('noise_reduction'):afilter+=',afftdn=nf=-25'
            if c.get('voice_eq'):afilter+=',highpass=f=80,equalizer=f=3000:t=q:w=1:g=3'
            if c.get('compressor'):afilter+=',acompressor=threshold=0.125:ratio=3:attack=10:release=150'
            for extra in audio_filters(c):afilter+=','+extra
            if c.get('reverse'):afilter=',areverse'+afilter
            filters.append(f'[{idx}:a]atrim=start={c.get("in",0):.3f}:duration={d*speed:.3f},asetpts=PTS-STARTPTS,atempo={speed:.4f}{afilter},adelay={delay}|{delay},volume={float(c.get("volume",1))*float(self.settings.get("track_gains",[1,1,1,1])[c["track"]]):.3f}[{name}]');audios.append(f'[{name}]')
            if c.get('audio_role')=='voice':voices.append(f'[{name}]')
            elif c.get('audio_role')=='music':music.append(f'[{name}]')
        master=',loudnorm=I=-16:TP=-1.5:LRA=11' if self.settings.get('normalize_audio') else ''
        if self.settings.get('duck_music') and voices and music:
            for group,label in [(voices,'voicebus'),(music,'musicbus')]:
                filters.append(''.join(group)+f'amix=inputs={len(group)}:normalize=0,apad=whole_dur={length:.4f}[{label}]')
            filters.append('[voicebus]asplit=2[voicekeep][voiceside]')
            filters.append('[musicbus][voiceside]sidechaincompress=threshold=0.025:ratio=8:attack=20:release=350[ducked]')
            audios=[a for a in audios if a not in voices+music]+['[voicekeep]','[ducked]']
        if audios:filters.append(''.join(audios)+f'amix=inputs={len(audios)}:duration=longest:dropout_transition=0:normalize=0,alimiter=limit=0.95{master}[aout]')
        if not filters:filters.append('[0:v]null[baseout]');last='baseout'
        graphfile=self.text_dir/'render.ffgraph';graphfile.write_text(';'.join(filters),encoding='utf-8')
        args+=['-/filter_complex',str(graphfile),'-map',f'[{last}]']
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
        super().__init__(parent);self.setWindowTitle('Trợ lý AI — kết nối trực tuyến tùy chọn');self.resize(540,420)
        l=QVBoxLayout(self);self.endpoint=QLineEdit('https://api.openai.com/v1/chat/completions');self.key=QLineEdit();self.key.setEchoMode(QLineEdit.EchoMode.Password)
        self.model=QLineEdit('gpt-4o-mini');self.prompt=QTextEdit('Gợi ý 5 tiêu đề video ngắn, hấp dẫn bằng tiếng Việt.');self.result=QTextEdit();self.result.setReadOnly(True)
        for title,w in [('Địa chỉ API tương thích OpenAI',self.endpoint),('Khóa API (không lưu)',self.key),('Mô hình AI',self.model),('Yêu cầu AI',self.prompt),('Kết quả',self.result)]:l.addWidget(QLabel(title));l.addWidget(w)
        btn=QPushButton('Gửi yêu cầu (trực tuyến)');btn.clicked.connect(self.ask);l.addWidget(btn)
        offline=QPushButton('Gợi ý tiêu đề ngoại tuyến');offline.clicked.connect(lambda:self.result.setPlainText('1. Khoảnh khắc đáng nhớ\n2. Hành trình cảm xúc\n3. Câu chuyện hôm nay\n4. Những khung hình đẹp\n5. Nhịp sống mới'))
        l.addWidget(offline)
    def ask(self):
        if not self.key.text().strip():QMessageBox.warning(self,'Thiếu khóa API','Hãy nhập khóa API hoặc sử dụng gợi ý ngoại tuyến.');return
        try:
            payload=json.dumps({'model':self.model.text(),'messages':[{'role':'user','content':self.prompt.toPlainText()}]}).encode()
            req=urllib.request.Request(self.endpoint.text(),data=payload,headers={'Authorization':'Bearer '+self.key.text(),'Content-Type':'application/json'})
            with urllib.request.urlopen(req,timeout=25) as r: data=json.load(r)
            self.result.setPlainText(data['choices'][0]['message']['content'])
        except Exception as e:QMessageBox.warning(self,'Yêu cầu AI thất bại',str(e))

class Editor(QMainWindow):
    def __init__(self):
        super().__init__();self.setWindowTitle('ClipForge Studio Pro 1.5.1 — Trình chỉnh sửa video');self.setWindowIcon(QIcon(str(Path(getattr(sys,'_MEIPASS',Path(__file__).resolve().parent))/'assets'/'clipforge.ico')));self.resize(1450,850)
        self.clips=[];self.media=[];self.selected=None;self.playhead=0;self.project_path=None;self.preview_file=None;self.undo_stack=[];self.preview_active=False
        self.player=QMediaPlayer(self);self.audio=QAudioOutput(self);self.player.setAudioOutput(self.audio)
        self.build();self.refresh()
    def build(self):
        self.thumbs={};self.media_analysis={};self.analysis_queue=[];self.analysis_job=None;self.redo_stack=[];self._preview_signature=None;self.normalize_audio=False;self.export_queue=[];self.track_gains=[1.,1.,1.,1.];self.duck_music=False
        root=QWidget();self.setCentralWidget(root);layout=QVBoxLayout(root);layout.setContentsMargins(8,8,8,8);layout.setSpacing(7)
        def button(text,fn,row,accent=False):
            b=QPushButton(text);b.clicked.connect(fn);row.addWidget(b)
            if accent:b.setObjectName('accent')
            return b
        def spin(lo,hi,val,step=1):
            w=QDoubleSpinBox();w.setRange(lo,hi);w.setDecimals(2);w.setSingleStep(step);w.setValue(val);return w
        self.setWindowTitle('ClipForge Studio Pro 1.5.1 | Không gian hậu kỳ')
        menu=self.menuBar();file=menu.addMenu('Tệp');edit=menu.addMenu('Chỉnh sửa');tools=menu.addMenu('Công cụ')
        for m,entries in [(file,[('Dự án mới',self.new_project),('Mở dự án',self.open_project),('Lưu dự án',self.save),('Xuất video',self.export),('Xuất SRT',self.export_srt)]),(edit,[('Hoàn tác',self.undo),('Làm lại',self.redo),('Nhân bản',self.duplicate),('Cắt',self.split),('Xóa',self.delete_clip),('Xóa và dồn khoảng trống',self.ripple_delete),('Đảo ngược đoạn',self.reverse_clip),('Tách âm thanh',self.detach_audio),('Tìm cảnh và cắt tự động',self.detect_scenes),('Liên kết lại tệp nguồn',self.relink_media)]),(tools,[('Trợ lý AI',self.ai),('Phụ đề tự động',self.subtitles),('Nhập phụ đề SRT',self.import_srt),('Chỉnh màu / LUT',self.advanced_video),('Tách phông xanh / hiệu ứng',self.advanced_video),('Xử lý âm thanh',self.advanced_audio),('Chuẩn hóa âm lượng xuất',self.master_audio),('Xuất nhiều cấu hình',self.batch_export)])]:
            for label,fn in entries:m.addAction(label,fn)
        for title,entries in [('Color',[('Đường cong RGB / cân bằng màu',self.color_studio),('Scopes: Histogram / Waveform / Vectorscope',self.scopes)]),('Fusion',[('Mask hình chữ nhật / ellipse',self.mask_studio),('Chống rung / hạt phim / nội suy',self.film_studio),('Keyframe nhiều điểm X/Y',self.motion_studio),('Theo dõi mẫu hình ảnh (local tùy chọn)',self.track_motion),('AI xóa nền (local tùy chọn)',self.ai_background)]),('Fairlight',[('EQ / Pan / De-esser / vai trò âm thanh',self.audio_studio),('Mixer 4 rãnh / tự động giảm nhạc',self.mixer_studio)]),('Deliver',[('Hàng đợi xuất video',self.batch_export),('Xuất đoạn đang chọn',self.export_selection),('Tạo proxy cho tệp nguồn',self.make_proxy)])]:
            m=menu.addMenu(title)
            for label,fn in entries:m.addAction(label,fn)
        bar=QHBoxLayout();layout.addLayout(bar);brand=QLabel('CLIPFORGE  /  STUDIO PRO');brand.setObjectName('brand');bar.addWidget(brand);bar.addStretch();self.project_label=QLabel('Dự án chưa đặt tên');bar.addWidget(self.project_label);bar.addStretch();button('Lưu',self.save,bar);button('Xuất video ↗',self.export,bar,True)
        # Global panel toggles; page navigation lives at the bottom.
        panelbar=QHBoxLayout();layout.addLayout(panelbar)
        self.pool_toggle=button('Thư viện',self.toggle_pool,panelbar);self.pool_toggle.setCheckable(True)
        self.source_toggle=button('Hai màn hình',self.toggle_source,panelbar);self.source_toggle.setCheckable(True)
        self.inspector_toggle=button('Thuộc tính',self.toggle_inspector,panelbar);self.inspector_toggle.setCheckable(True)
        panelbar.addStretch();self.page_title=QLabel('EDIT');self.page_title.setObjectName('pageTitle');panelbar.addWidget(self.page_title)
        vertical=QSplitter(Qt.Orientation.Vertical);layout.addWidget(vertical,1);self.vertical_split=vertical
        vertical.setChildrenCollapsible(False)
        top=QSplitter(Qt.Orientation.Horizontal);vertical.addWidget(top);self.top_split=top
        left=QWidget();ll=QVBoxLayout(left);ll.setContentsMargins(4,4,4,4);library=QTabWidget();self.library=library;library.setUsesScrollButtons(True);ll.addWidget(library)
        media=QWidget();mlib=QVBoxLayout(media);button('+ Nhập phương tiện',self.import_media,mlib,True)
        self.bin=MediaList();self.bin.setViewMode(QListWidget.ViewMode.IconMode);self.bin.setResizeMode(QListWidget.ResizeMode.Adjust);self.bin.setMovement(QListWidget.Movement.Static);self.bin.setIconSize(QSize(104,60));self.bin.setGridSize(QSize(123,95));self.bin.setDragEnabled(True);self.bin.setDragDropMode(QAbstractItemView.DragDropMode.DragOnly);self.bin.itemDoubleClicked.connect(lambda _:self.load_source(self.bin.currentRow(),True));mlib.addWidget(self.bin);button('+ Thêm vào timeline',self.add_media,mlib);library.addTab(media,'Phương tiện')
        for title,entries in [('Âm thanh',[('Nhập nhạc / âm thanh',self.import_media),('Thêm tệp đã chọn',self.add_media)]),('Văn bản',[('+ Thêm văn bản',self.add_text),('Phụ đề tự động (AI)',self.subtitles),('Xuất phụ đề SRT',self.export_srt)]),('Hiệu ứng',[('Bộ lọc màu',self.effects),('Mẫu chuyển động',self.keyframes)]),('AI',[('Trợ lý AI',self.ai),('Nhận dạng giọng nói',self.subtitles)])]:
            page=QWidget();v=QVBoxLayout(page)
            for name,fn in entries:button(name,fn,v)
            if title=='Hiệu ứng':
                self.effect_library=EffectLibrary(self.apply_effect);v.addWidget(self.effect_library,1);hint=QLabel('Kéo mẫu vào clip hoặc nhấp đúp để áp dụng. Hình minh họa màu.');hint.setWordWrap(True);v.addWidget(hint)
            else:v.addStretch()
            library.addTab(page,title)
        top.addWidget(left);self.pool_panel=left
        mid=QWidget();ml=QVBoxLayout(mid);ml.setContentsMargins(4,4,4,4);hdr=QHBoxLayout();ml.addLayout(hdr);self.preview_label=QLabel('TIMELINE • Xem trước');hdr.addWidget(self.preview_label);hdr.addStretch();button('Dựng bản xem trước',self.preview_timeline,hdr)
        self.video=QVideoWidget();self.video.setMinimumSize(200,130);self.player.setVideoOutput(self.video);self.preview_stack=QStackedWidget();self.preview_stack.addWidget(self.video);self.still=QLabel();self.still.setAlignment(Qt.AlignmentFlag.AlignCenter);self.preview_stack.addWidget(self.still);ml.addWidget(self.preview_stack,1)
        controls=QHBoxLayout();ml.addLayout(controls);button('⏮',lambda:self.seek_timeline(0),controls);button('▶ / ❚❚',self.toggle,controls);self.time_label=QLabel('00:00.00');controls.addWidget(self.time_label);self.seek=QSlider(Qt.Orientation.Horizontal);self.seek.setRange(0,0);self.seek.sliderMoved.connect(self.player.setPosition);controls.addWidget(self.seek,1);self.player.durationChanged.connect(lambda v:self.seek.setMaximum(max(0,v)));self.player.positionChanged.connect(self.seek.setValue);self.player.positionChanged.connect(self.preview_position)
        # Independent source player, not a second output of the timeline player.
        viewers=QSplitter(Qt.Orientation.Horizontal);self.viewer_split=viewers;viewers.setChildrenCollapsible(False)
        self.source_view=SourceViewer();self.source_view.player.playbackStateChanged.connect(lambda state:self.player.pause() if state==QMediaPlayer.PlaybackState.PlayingState else None);viewers.addWidget(self.source_view);viewers.addWidget(mid);viewers.setSizes([400,500]);top.addWidget(viewers)
        self.bin.currentRowChanged.connect(self.load_source)
        right=QTabWidget();self.inspector=right;right.setUsesScrollButtons(True);right.setMinimumWidth(275);top.addWidget(right);top.setSizes([325,745,365])
        def formtab(title):
            page=QWidget();f=QFormLayout(page);scroll=QScrollArea();scroll.setWidgetResizable(True);scroll.setWidget(page);right.addTab(scroll,title);return f
        rl=formtab('Video');self.start=spin(0,99999,0,.1);self.dur=spin(.1,99999,4,.1);self.ins=spin(0,99999,0,.1);self.fade=spin(0,30,0,.1);self.volume=spin(0,4,1,.1);self.speed=spin(.5,2,1,.1)
        self.scale_box=spin(10,300,100,5);self.x_box=spin(-100,100,0,2);self.y_box=spin(-100,100,0,2);self.rotation=spin(-360,360,0,5);self.opacity=spin(0,100,100,5);self.flip=QCheckBox('Lật ngang')
        self.track=QComboBox();self.track.addItems(['Video chính','Video phủ','Âm thanh','Văn bản']);self.transition=QComboBox();self.transition.addItems(TRANSITION_LABELS);self.transition_duration=spin(.1,3,.8,.1)
        self.properties=[('start',self.start,0),('duration',self.dur,4),('in',self.ins,0),('fade',self.fade,0),('volume',self.volume,1),('speed',self.speed,1),('scale',self.scale_box,100),('x',self.x_box,0),('y',self.y_box,0),('rotation',self.rotation,0),('opacity',self.opacity,100),('transition_duration',self.transition_duration,.8)]
        for title,w in [('Rãnh',self.track),('Bắt đầu (s)',self.start),('Thời lượng (s)',self.dur),('Điểm vào (s)',self.ins),('Tỷ lệ (%)',self.scale_box),('Vị trí X (%)',self.x_box),('Vị trí Y (%)',self.y_box),('Xoay (°)',self.rotation),('Độ mờ (%)',self.opacity),('',self.flip),('Tốc độ (x)',self.speed)]:rl.addRow(title,w)
        audio=formtab('Âm thanh');audio.addRow('Âm lượng (x)',self.volume);audio.addRow('Mờ đầu/cuối (s)',self.fade)
        col=formtab('Màu sắc');self.brightness=spin(-.8,.8,0,.05);self.contrast=spin(.2,2,1,.05);self.saturation=spin(0,3,1,.05)
        for key,w,d,title in [('brightness',self.brightness,0,'Độ sáng'),('contrast',self.contrast,1,'Tương phản'),('saturation',self.saturation,1,'Bão hòa')]:self.properties.append((key,w,d));col.addRow(title,w)
        b=QPushButton('Bộ lọc màu');b.clicked.connect(self.effects);col.addRow(b);b=QPushButton('LUT / phông xanh / nâng cao');b.clicked.connect(self.advanced_video);col.addRow(b)
        tr=formtab('Chuyển cảnh');tr.addRow('Kiểu',self.transition);tr.addRow('Thời gian (s)',self.transition_duration);overlap=QPushButton('Chồng clip với đoạn trước');overlap.clicked.connect(self.overlap_transition);tr.addRow(overlap);b=QPushButton('Mẫu chuyển động');b.clicked.connect(self.keyframes);tr.addRow(b)
        txt=formtab('Văn bản');self.caption=QLineEdit();self.font_size=spin(12,200,54,2);self.text_color=QLineEdit('#ffffff');txt.addRow('Nội dung',self.caption);txt.addRow('Cỡ chữ',self.font_size);txt.addRow('Màu (#RRGGBB)',self.text_color)
        b=QPushButton('Giảm nhiễu / EQ / nén');b.clicked.connect(self.advanced_audio);audio.addRow(b)
        for f in [rl,audio,col,tr,txt]:b=QPushButton('Áp dụng');b.setObjectName('accent');b.clicked.connect(self.apply);f.addRow(b)
        self.color_panel=ColorPanel(self);scroll=QScrollArea();scroll.setWidgetResizable(True);scroll.setWidget(self.color_panel);right.addTab(scroll,'RGB')
        self.mixer_panel=MixerPanel(self);scroll=QScrollArea();scroll.setWidgetResizable(True);scroll.setWidget(self.mixer_panel);right.addTab(scroll,'Mixer')
        for title,entries in [('Kỹ xảo',[('Mặt nạ',self.mask_studio),('Keyframe vị trí',self.motion_studio),('Chroma key / LUT',self.advanced_video),('Chống rung / hạt phim',self.film_studio),('Theo dõi chuyển động',self.track_motion)]),('AI',[('Tạo phụ đề offline',self.subtitles),('Xóa nền local',self.ai_background),('Trợ lý AI online',self.ai)]),('Xuất',[('Xuất MP4',self.export),('Xuất nhiều tỷ lệ',self.batch_export),('Xuất đoạn đã chọn',self.export_selection),('Tạo proxy 540p',self.make_proxy)])]:
            page=QWidget();v=QVBoxLayout(page)
            for name,fn in entries:button(name,fn,v)
            v.addStretch();right.addTab(page,title)
            if title=='Xuất':self.deliver_layout=v
        lower=QWidget();bottom=QVBoxLayout(lower);bottom.setContentsMargins(0,0,0,0);self.lower_split=QSplitter(Qt.Orientation.Horizontal);self.lower_split.setChildrenCollapsible(False);self.lower_split.addWidget(lower);vertical.addWidget(self.lower_split);vertical.setSizes([490,315]);self.timeline_panel=lower
        tb=QHBoxLayout();bottom.addLayout(tb);button('↶ Hoàn tác',self.undo,tb);button('↷ Làm lại',self.redo,tb);button('✂ Cắt',self.split,tb);button('Nhân bản',self.duplicate,tb);button('Xóa',self.delete_clip,tb);self.snapbox=QCheckBox('Bắt dính');self.snapbox.setChecked(True);tb.addWidget(self.snapbox);tb.addStretch();tb.addWidget(QLabel('−'));self.zoom=QSlider(Qt.Orientation.Horizontal);self.zoom.setRange(8,180);self.zoom.setValue(42);self.zoom.setMaximumWidth(140);self.zoom.valueChanged.connect(self.set_zoom);tb.addWidget(self.zoom);tb.addWidget(QLabel('+'))
        self.overview=TimelineOverview(self);bottom.addWidget(self.overview);self.timeline=Timeline(self);bottom.addWidget(self.timeline,1)
        for text,slot,icon in [('Dồn khoảng trống',self.ripple_delete,QStyle.StandardPixmap.SP_TrashIcon),('Tách âm',self.detach_audio,QStyle.StandardPixmap.SP_MediaVolume)]:
            b=QPushButton(text);b.setIcon(self.style().standardIcon(icon));b.clicked.connect(slot);tb.insertWidget(5,b)
        for b,icon in zip([tb.itemAt(i).widget() for i in range(5)],[QStyle.StandardPixmap.SP_ArrowBack,QStyle.StandardPixmap.SP_ArrowForward,QStyle.StandardPixmap.SP_FileDialogDetailedView,QStyle.StandardPixmap.SP_FileDialogNewFolder,QStyle.StandardPixmap.SP_TrashIcon]):b.setIcon(self.style().standardIcon(icon))

        self.export_panel=QWidget();self.export_panel.setObjectName('exportSettings');ex=QFormLayout(self.export_panel);ex.setContentsMargins(6,6,6,6)
        self.preset=QComboBox();self.preset.addItems(['720p 16:9','1080p 16:9','4K 16:9','1080p 9:16','1080p 1:1']);self.preset.setCurrentIndex(1);ex.addRow('Độ phân giải',self.preset)
        self.fpsbox=QComboBox();self.fpsbox.addItems(['24','30','60']);self.fpsbox.setCurrentText('30');ex.addRow('FPS',self.fpsbox)
        self.quality=QComboBox();self.quality.addItems(['Cao','Cân bằng','Tệp nhỏ']);ex.addRow('Chất lượng',self.quality)
        self.encoder=QComboBox();self.encoder.addItems(['CPU (H.264)','NVIDIA NVENC','Intel QSV','AMD AMF']);ex.addRow('Mã hóa',self.encoder)
        self.deliver_layout.insertWidget(0,self.export_panel)
        button('Thiết lập xuất phim',lambda:self.switch_workspace(6),panelbar)
        # Bottom page navigation: Media, Cut, Edit, Fusion, Color, Fairlight, Deliver + AI.
        nav=QHBoxLayout();nav.setSpacing(1);layout.addLayout(nav);self.workspaces=QButtonGroup(self);self.workspaces.setExclusive(True)
        icons=[QStyle.StandardPixmap.SP_DirIcon,QStyle.StandardPixmap.SP_ArrowForward,QStyle.StandardPixmap.SP_FileDialogDetailedView,QStyle.StandardPixmap.SP_DesktopIcon,QStyle.StandardPixmap.SP_DialogApplyButton,QStyle.StandardPixmap.SP_MediaVolume,QStyle.StandardPixmap.SP_DialogSaveButton,QStyle.StandardPixmap.SP_ComputerIcon]
        for i,((title,_,_,_,_,_,_),icon) in enumerate(zip(PAGE_PROFILES,icons)):
            b=QPushButton(title);b.setIcon(self.style().standardIcon(icon));b.setCheckable(True);b.setObjectName('workspace');self.workspaces.addButton(b,i);b.clicked.connect(lambda checked=False,i=i:self.switch_workspace(i));nav.addWidget(b,1)
        self.setStyleSheet(RESOLVE_STYLE)
        self.workspaces.button(2).setChecked(True);self.switch_workspace(2)
        self.shortcut_manager=ShortcutManager(self)
        settings_menu=menu.addMenu('Cài đặt');settings_menu.addAction('Tùy chỉnh phím tắt (Ctrl+Alt+K)',self.shortcut_manager.open)
    def load_source(self,row,play=False):
        if not hasattr(self,'source_view'):return
        if 0<=row<len(self.media):
            if play:self.source_toggle.setChecked(True);self.toggle_source(True)
            self.source_view.load(self.media[row],play)
        else:self.source_view.clear()
    def toggle_pool(self,checked):self.pool_panel.setVisible(checked)
    def toggle_source(self,checked):
        self.source_view.setVisible(checked)
        if not checked:self.source_view.player.pause()
    def toggle_inspector(self,checked):self.inspector.setVisible(checked)
    def switch_workspace(self,i):
        if hasattr(self,"shortcut_manager"):self.shortcut_manager.stop_reverse()
        title,lib,tab,pool,source,where,timeline=PAGE_PROFILES[i]
        self.workspaces.button(i).setChecked(True);self.page_title.setText(title.upper())
        # Reparent only the shared inspector, preserving all controls and clip state.
        self.inspector.setVisible(False)
        target=self.lower_split if where=='lower' else self.top_split
        if self.inspector.parentWidget() is not target:target.addWidget(self.inspector)
        if where!='lower':self.top_split.insertWidget(0 if i==6 else 2,self.inspector)
        self.pool_panel.setVisible(pool);self.pool_toggle.setChecked(pool)
        self.source_view.setVisible(source);self.source_toggle.setChecked(source)
        if not source:self.source_view.player.pause()
        self.library.setCurrentIndex(lib);self.inspector.setCurrentIndex(tab)
        show_inspector=where!='hidden';self.inspector.setVisible(show_inspector);self.inspector_toggle.setChecked(show_inspector)
        # Media deliberately has no timeline; all other pages retain it.
        self.lower_split.setVisible(timeline or where=='lower')
        self.timeline_panel.setVisible(timeline)
        self.overview.setVisible(i==1)
        if where=='lower':
            self.top_split.setSizes([280,900]);self.lower_split.setSizes([730,590]);self.vertical_split.setSizes([400,440])
        else:
            self.top_split.setSizes([330,0,1000] if i==6 else [290,900,330]);self.vertical_split.setSizes([500,300] if i!=1 else [370,430]);self.lower_split.setSizes([1000])
        if source:self.viewer_split.setSizes([450,550])
        if i==4:self.color_panel.load(self.selected)
        if i==5:self.mixer_panel.load()
        self.statusBar().showMessage('Không gian làm việc: '+title)
    def apply_effect(self,code,clip=None):
        c=clip if clip is not None else self.selected
        if code not in {e[0] for e in EFFECTS}:return
        if not c or c.get('type') not in ('video','image'):
            QMessageBox.information(self,'Hiệu ứng','Chọn clip video hoặc ảnh.');return
        self.snapshot();c['effect']=code;self.refresh();self.statusBar().showMessage('Đã áp dụng bộ lọc — dựng lại bản xem trước để kiểm tra')
    def queue_analysis(self,path):
        if path in self.media_analysis or path in self.analysis_queue or (self.analysis_job and self.analysis_job.path==path):return
        self.analysis_queue.append(path);self.start_analysis()
    def start_analysis(self):
        if self.analysis_job is not None or not self.analysis_queue:return
        path=self.analysis_queue.pop(0);self.analysis_job=MediaAnalysis(path,binary('ffmpeg'),binary('ffprobe'),self);self.analysis_job.ready.connect(self.analysis_ready);self.analysis_job.finished.connect(self.analysis_finished);self.analysis_job.start()
    def analysis_ready(self,path,data):
        data['frames']=[(t,pix) for t,raw in data.get('frames',[]) if (pix:=QPixmap()).loadFromData(raw)]
        self.media_analysis[path]=data
        if path in self.media:
            if data['frames']:
                pix=data['frames'][0][1];self.thumbs[path]=pix;self.bin.item(self.media.index(path)).setIcon(QIcon(pix))
            
            if not QApplication.mouseButtons():QTimer.singleShot(0,self.timeline.redraw)
    def analysis_finished(self):
        job=self.analysis_job;self.analysis_job=None
        if job:job.deleteLater()
        self.start_analysis()
    def new_project(self):
        if hasattr(self,"shortcut_manager"):self.shortcut_manager.stop_reverse()
        if self.clips and QMessageBox.question(self,'Dự án mới','Bỏ dự án đang mở? Hãy lưu trước nếu cần.')!=QMessageBox.StandardButton.Yes:return
        self.player.stop();self.preview_active=False;self.normalize_audio=False;self.track_gains=[1.,1.,1.,1.];self.duck_music=False;self.clips=[];self.media=[];self.selected=None;self.playhead=0;self.project_path=None;self.undo_stack=[];self.redo_stack=[];self.bin.clear();self.project_label.setText('Dự án chưa đặt tên');self.refresh()
    def snap(self,start,clip):
        if not self.snapbox.isChecked():return round(start,3)
        ends=[0,self.playhead]+[v for c in self.clips if c is not clip and c.get('track')==clip.get('track') for v in (c['start'],c['start']+c['duration'])]
        near=min(ends,key=lambda v:abs(v-start));return round(near if abs(near-start)<8/SCALE else start,3)
    def seek_timeline(self,sec):
        if hasattr(self,"shortcut_manager"):self.shortcut_manager.stop_reverse()
        self.playhead=max(0,sec);self.timeline.update_marker();self.overview.update();self.time_label.setText(f'{int(sec)//60:02}:{sec%60:05.2f}')
        if self.preview_active:self.player.setPosition(int(sec*1000))
        else:
            matches=[c for c in self.clips if c['type'] in ('video','image') and c['start']<=sec<c['start']+c['duration']]
            if matches:
                c=max(matches,key=lambda c:(c['track'],c['start']))
                if c['type']=='image':self.player.stop();self.show_still(c['path']);return
                self.preview_stack.setCurrentWidget(self.video);url=QUrl.fromLocalFile(c['path']);self.player.pause()
                if self.player.source()!=url:self.player.setSource(url)
                offset=sec-c['start'];offset=max(0,c['duration']-offset-1/FPS) if c.get('reverse') else offset
                self.player.setPosition(int((c.get('in',0)+offset*c.get('speed',1))*1000))
    def overlap_transition(self):
        c=self.selected
        if not c or c['type'] not in ('video','image'):return
        prior=[a for a in self.clips if a is not c and a['type'] in ('video','image') and a['track']==c['track'] and a['start']<c['start']]
        if not prior:QMessageBox.information(self,'Chuyển cảnh','Chọn đoạn đứng sau một đoạn video hoặc ảnh trên cùng rãnh.');return
        prev=max(prior,key=lambda a:a['start']);d=min(self.transition_duration.value(),prev['duration']/2,c['duration']/2)
        self.snapshot();c['start']=prev['start']+prev['duration']-d;c['transition_duration']=d;c['transition']=TRANSITIONS[self.transition.currentIndex()] if self.transition.currentIndex() else 'Fade';self.select_clip(c);self.refresh()
    def duplicate(self):
        if not self.selected:return
        self.snapshot();c=dict(self.selected);c['id']=uuid.uuid4().hex;c['start']+=c['duration'];self.clips.append(c);self.selected=c;self.refresh()
    def redo(self):
        if self.redo_stack:self.undo_stack.append(json.loads(json.dumps(self.clips)));self.clips=self.redo_stack.pop();self.selected=None;self.refresh()
    def add_library_item(self,p):
        pix=QPixmap()
        cached=self.media_analysis.get(p,{}).get('frames',[])
        if cached:pix=cached[0][1]
        elif Path(p).suffix.lower() in IMAGES:pix.load(p)
        self.thumbs[p]=pix
        item=QListWidgetItem(Path(p).name);item.setToolTip(p);item.setIcon(QIcon(pix) if not pix.isNull() else self.style().standardIcon(QStyle.StandardPixmap.SP_FileIcon));self.bin.addItem(item);self.queue_analysis(p)
    def import_media(self):
        paths,_=QFileDialog.getOpenFileNames(self,'Nhập video/âm thanh','','Phương tiện (*.mp4 *.mov *.mkv *.avi *.webm *.mp3 *.wav *.m4a *.aac *.flac *.ogg *.png *.jpg *.jpeg *.bmp *.webp)')
        for p in paths:
            if p not in self.media:self.media.append(p);self.add_library_item(p)
    def snapshot(self):
        self.undo_stack.append(json.loads(json.dumps(self.clips)));self.redo_stack.clear()
        if len(self.undo_stack)>50:self.undo_stack.pop(0)
    def snapshot_move_commit(self):
        pass  # undo snapshot captured at drag start
    def preview_position(self,ms):
        if self.preview_active:
            self.playhead=ms/1000.0
            self.timeline.update_marker();self.overview.update();self.time_label.setText(f'{int(self.playhead)//60:02}:{self.playhead%60:05.2f}')
    def undo(self):
        if self.undo_stack:
            self.redo_stack.append(json.loads(json.dumps(self.clips)));self.clips=self.undo_stack.pop();self.selected=None;self.refresh()
    def add_media(self):
        self.add_media_at(self.bin.currentRow(),None,None)
    def add_media_at(self,n,start,track):
        if not 0<=n<len(self.media):return
        p=self.media[n];ext=Path(p).suffix.lower();typ='audio' if ext in AUDIO else 'image' if ext in IMAGES else 'video';d=4.0 if typ=='image' else probe(p)
        if track is None:track=2 if typ=='audio' else 0
        if start is None:start=max([self.playhead]+[c['start']+c['duration'] for c in self.clips if c['track']==track])
        self.snapshot();c={'id':uuid.uuid4().hex,'type':typ,'path':p,'start':start,'in':0.0,'duration':d,'source_duration':d,'track':track,'fade':0.0,'volume':1.0};self.clips.append(c);self.select_clip(c);self.refresh()
    def add_text(self):
        value,ok=QInputDialog.getText(self,'Thêm văn bản','Nội dung văn bản:')
        if ok and value:self.snapshot();c={'id':uuid.uuid4().hex,'type':'text','text':value,'start':self.playhead,'in':0.,'duration':4.,'track':3,'fade':0.,'volume':0.};self.clips.append(c);self.select_clip(c);self.refresh()
    def select_clip(self,c):
        if hasattr(self,"shortcut_manager"):self.shortcut_manager.stop_reverse()
        self.selected=c
        if hasattr(self,'color_panel'):self.color_panel.load(c)
        for key,w,default in self.properties:w.setValue(float(c.get(key,default)))
        self.flip.setChecked(bool(c.get('flip',False)));self.caption.setText(c.get('text',''));self.font_size.setValue(c.get('font_size',54));self.text_color.setText(c.get('text_color','#ffffff'))
        self.track.setCurrentIndex(c['track']);self.transition.setCurrentIndex(TRANSITIONS.index(c.get('transition','None')) if c.get('transition','None') in TRANSITIONS else 0)
        if c['type'] in ('video','audio'):
            self.preview_active=False;self.player.setSource(QUrl.fromLocalFile(c['path']));self.player.setPosition(int(c.get('in',0)*1000));self.preview_label.setText('Xem trước nguồn');self.preview_stack.setCurrentWidget(self.video)
        elif c['type']=='image':
            self.player.stop();self.preview_active=False;self.show_still(c['path'])
    def show_still(self,path):
        pix=QPixmap(path);self.still.setPixmap(pix.scaled(max(100,self.preview_stack.width()),max(100,self.preview_stack.height()),Qt.AspectRatioMode.KeepAspectRatio,Qt.TransformationMode.SmoothTransformation));self.preview_stack.setCurrentWidget(self.still);self.preview_label.setText('Xem trước ảnh nguồn')
    def apply(self):
        if not self.selected:return
        self.snapshot();c=self.selected;old_speed=float(c.get('speed',1))
        for key,w,_ in self.properties:c[key]=w.value()
        if c['type'] in ('video','audio'):
            if old_speed!=c['speed']:c['duration']*=old_speed/c['speed']
            limit=c.get('source_duration') or probe(c['path']);c['source_duration']=limit;c['in']=min(c['in'],max(0,limit-.1));c['duration']=max(.1,min(c['duration'],(limit-c['in'])/c['speed']))
        c['track']=self.track.currentIndex();c['transition']=TRANSITIONS[self.transition.currentIndex()];c['flip']=self.flip.isChecked()
        if c['type']=='text':
            c['text']=self.caption.text();c['font_size']=int(self.font_size.value());c['text_color']=self.text_color.text() if QColor(self.text_color.text()).isValid() else '#ffffff'
        self.select_clip(c);self.refresh()
    def split(self):
        c=self.selected
        if not c:return
        offset=self.playhead-c['start']
        if not .05<offset<c['duration']-.05:QMessageBox.information(self,'Cắt đoạn','Hãy đặt đầu phát trong đoạn đã chọn (nhấp vào thước thời gian).');return
        self.snapshot();other=dict(c);other['id']=uuid.uuid4().hex;other['start']=self.playhead;other['in']=c.get('in',0)+offset*c.get('speed',1) if c['type'] in ('video','audio') else 0.;other['duration']=c['duration']-offset
        if c.get('reverse') and c['type'] in ('video','audio'):
            other['in']=c.get('in',0);c['in']=c.get('in',0)+other['duration']*c.get('speed',1)
        if c.get('position_keys'):
            original=c['position_keys'];c['position_keys']=slice_keys(original,0,offset,c.get('key_ease',True));other['position_keys']=slice_keys(original,offset,c['duration'],c.get('key_ease',True))
        c['duration']=offset;self.clips.append(other);self.refresh()
    def delete_clip(self):
        if self.selected:self.snapshot();self.clips=[c for c in self.clips if c['id']!=self.selected['id']];self.selected=None;self.refresh()
    def toggle(self):
        if hasattr(self,'shortcut_manager'):self.shortcut_manager.stop_reverse()
        if hasattr(self,'source_view'):self.source_view.player.pause()
        if self.player.playbackState()==QMediaPlayer.PlaybackState.PlayingState:self.player.pause()
        else:self.player.play()
    def refresh(self):
        if self.preview_active and self._preview_signature!=json.dumps(self.clips,sort_keys=True):self.player.pause();self.preview_active=False;self.preview_label.setText('Timeline đã thay đổi — dựng lại bản xem trước')
        if hasattr(self,'color_panel') and self.color_panel.clip is not self.selected:self.color_panel.load(self.selected)
        self.timeline.redraw();self.overview.update();self.statusBar().showMessage(f'{len(self.clips)} đoạn | {len(self.media)} tệp đã nhập | đầu phát {self.playhead:.2f} giây')
    def save(self):
        path=self.project_path or QFileDialog.getSaveFileName(self,'Lưu dự án','','ClipForge Project (*.json)')[0]
        if not path:return
        Path(path).write_text(json.dumps({'media':self.media,'clips':self.clips,'normalize_audio':self.normalize_audio,'track_gains':self.track_gains,'duck_music':self.duck_music},ensure_ascii=False,indent=2),encoding='utf-8');self.project_path=path;self.project_label.setText(Path(path).stem);self.statusBar().showMessage('Đã lưu '+path)
    def open_project(self):
        path=QFileDialog.getOpenFileName(self,'Mở dự án','','ClipForge Project (*.json)')[0]
        if not path:return
        try:
            data=json.loads(Path(path).read_text(encoding='utf-8'));self.media=data['media'];self.clips=data['clips'];self.normalize_audio=bool(data.get('normalize_audio',False));self.track_gains=data.get('track_gains',[1.,1.,1.,1.]);self.duck_music=bool(data.get('duck_music',False));self.selected=None;self.project_path=path
            self.bin.clear();self.undo_stack=[];self.redo_stack=[];self.project_label.setText(Path(path).stem)
            for p in self.media:self.add_library_item(p)
            self.refresh()
        except Exception as e:QMessageBox.warning(self,'Mở dự án thất bại',str(e))
    def export(self):
        if not self.clips:return
        if getattr(self,'worker',None) is not None and self.worker.isRunning():return
        path=QFileDialog.getSaveFileName(self,'Xuất video','','MP4 Video (*.mp4)')[0]
        if not path:return
        self.worker=ExportThread([dict(c) for c in self.clips],path,self.export_settings());self.worker.done.connect(self.export_done);self.worker.start();self.statusBar().showMessage('Đang kết xuất MP4...')
    def export_done(self,ok,msg):
        self.worker.wait()
        self.statusBar().showMessage('Xuất video hoàn tất' if ok else 'Xuất video thất bại')
        if self.export_queue:
            if not ok:
                self.export_queue.clear();QMessageBox.critical(self,'Hàng đợi đã dừng',msg);return
            QTimer.singleShot(0,self.start_next_export);return
        (QMessageBox.information if ok else QMessageBox.critical)(self,'Xuất video',msg)
    def export_settings(self):
        sizes=[(1280,720),(1920,1080),(3840,2160),(1080,1920),(1080,1080)]
        return {'size':sizes[self.preset.currentIndex()],'fps':int(self.fpsbox.currentText()),'crf':[18,22,27][self.quality.currentIndex()],'encoder':self.encoder.currentText(),'normalize_audio':self.normalize_audio,'track_gains':list(self.track_gains),'duck_music':self.duck_music}
    def set_zoom(self,value):
        global SCALE
        SCALE=float(value);self.refresh()
    def preview_timeline(self):
        if hasattr(self,"shortcut_manager"):self.shortcut_manager.stop_reverse()
        if not self.clips:return
        if getattr(self,'preview_worker',None) is not None and self.preview_worker.isRunning():return
        if not shutil.which('ffmpeg') and not Path(binary('ffmpeg')).is_file():
            QMessageBox.warning(self,'Thiếu FFmpeg','Cần cài FFmpeg và ffprobe để tạo bản xem trước dòng thời gian.');return
        import tempfile
        self.preview_file=str(Path(tempfile.gettempdir())/('clipforge_preview_'+uuid.uuid4().hex+'.mp4'))
        w,h=self.export_settings()['size'];factor=min(640/w,640/h);size=(max(2,round(w*factor/2)*2),max(2,round(h*factor/2)*2))
        self._render_signature=json.dumps(self.clips,sort_keys=True)
        self.preview_worker=ExportThread([dict(c) for c in self.clips],self.preview_file,{'size':size,'fps':24,'crf':28,'normalize_audio':self.normalize_audio,'track_gains':list(self.track_gains),'duck_music':self.duck_music})
        self.preview_worker.done.connect(self.preview_ready)
        self.preview_worker.start();self.statusBar().showMessage('Đang tạo bản xem trước trong nền...')
    def preview_ready(self,ok,message):
        if ok:
            self._preview_signature=self._render_signature
            self.preview_active=True;self.preview_stack.setCurrentWidget(self.video);self.preview_label.setText('Xem trước timeline đã dựng');self.player.setSource(QUrl.fromLocalFile(self.preview_file))
            self.player.setPosition(int(self.playhead*1000));self.source_view.player.pause();self.player.play()
            self.statusBar().showMessage('Đã sẵn sàng xem trước dòng thời gian')
        else:QMessageBox.warning(self,'Xem trước thất bại',message)
    def subtitles(self):
        if not self.selected or self.selected['type'] not in ('video','audio'):
            QMessageBox.information(self,'Phụ đề','Hãy chọn một đoạn video hoặc âm thanh trước.');return
        try:import faster_whisper
        except ImportError:
            QMessageBox.information(self,'Chưa cài AI ngoại tuyến','Cài công cụ nhận dạng giọng nói ngoại tuyến:\npip install faster-whisper\n\nLần đầu tải mô hình cần Internet. Những lần sau có thể dùng ngoại tuyến.');return
        QMessageBox.information(self,'Phụ đề AI','Đang nhận dạng giọng nói ở chế độ nền. Video dài có thể mất nhiều thời gian.')
        self.stt_worker=SubtitleThread(self.selected['path'],self.selected['start'],self.selected.get('in',0),self.selected['duration'])
        self.stt_worker.done.connect(self.subtitles_ready);self.stt_worker.start()
    def subtitles_ready(self,segments,error):
        if error:QMessageBox.warning(self,'Nhận dạng giọng nói thất bại',error);return
        self.snapshot()
        for start,duration,text in segments:
            self.clips.append({'id':uuid.uuid4().hex,'type':'text','text':text,'start':start,'in':0.,'duration':duration,'track':3,'fade':0.,'volume':0.})
        self.refresh();QMessageBox.information(self,'Phụ đề AI',f'Đã thêm {len(segments)} đoạn phụ đề.')
    def effects(self):
        if not self.selected or self.selected['type'] not in ('video','image'):
            QMessageBox.information(self,'Hiệu ứng','Hãy chọn một đoạn video trước.');return
        options=['None','Cinematic','Vivid','Black & white','Warm','Cool','Vintage']
        labels=['Không','Điện ảnh','Rực rỡ','Đen trắng','Tông ấm','Tông lạnh','Hoài cổ']
        chosen,ok=QInputDialog.getItem(self,'Chỉnh màu','Mẫu hiệu ứng:',labels,options.index(self.selected.get('effect','None')) if self.selected.get('effect','None') in options else 0,False)
        val=options[labels.index(chosen)] if ok else None
        if ok:self.snapshot();self.selected['effect']=val;self.refresh()
    def keyframes(self):
        if not self.selected or self.selected['type'] not in ('video','image'):
            QMessageBox.information(self,'Chuyển động','Hãy chọn một đoạn video trước.');return
        opts=['None','Slow zoom in','Slow zoom out','Pan left','Pan right']
        labels=['Không','Phóng to chậm','Thu nhỏ chậm','Di chuyển trái','Di chuyển phải']
        chosen,ok=QInputDialog.getItem(self,'Mẫu chuyển động khung hình chính','Chuyển động:',labels,opts.index(self.selected.get('motion','None')) if self.selected.get('motion','None') in opts else 0,False)
        val=opts[labels.index(chosen)] if ok else None
        if ok:self.snapshot();self.selected['motion']=val;self.refresh()
    def export_srt(self):
        captions=sorted((c for c in self.clips if c['type']=='text'),key=lambda c:c['start'])
        if not captions:return
        path=QFileDialog.getSaveFileName(self,'Xuất phụ đề','','SubRip (*.srt)')[0]
        if not path:return
        def ts(sec):
            ms=round(sec*1000);h,ms=divmod(ms,3600000);m,ms=divmod(ms,60000);s,ms=divmod(ms,1000)
            return f'{h:02}:{m:02}:{s:02},{ms:03}'
        Path(path).write_text('\n\n'.join(f'{i}\n{ts(c["start"])} --> {ts(c["start"]+c["duration"])}\n{c.get("text","")}' for i,c in enumerate(captions,1)),encoding='utf-8-sig')
        self.statusBar().showMessage('Đã xuất SRT: '+path)
    def closeEvent(self,event):
        if hasattr(self,'shortcut_manager'):self.shortcut_manager.stop_reverse()
        active=[getattr(self,n,None) for n in ('worker','preview_worker','stt_worker','media_worker','analysis_job')]
        if any(w is not None and w.isRunning() for w in active):
            QMessageBox.information(self,'Đang xử lý video','Vui lòng chờ xuất video, xem trước hoặc nhận dạng giọng nói hoàn tất trước khi đóng.')
            event.ignore();return
        self.analysis_queue.clear();self.source_view.player.stop();self.player.stop();event.accept()
    def ripple_delete(self):
        c=self.selected
        if not c:return
        end=c['start']+c['duration'];track=c['track']
        if any(x is not c and x['track']==track and x['start']<end-1e-6 and x['start']+x['duration']>c['start']+1e-6 for x in self.clips):
            QMessageBox.information(self,'Xóa dồn','Không thực hiện trên rãnh có đoạn chồng lấn tại vị trí xóa.');return
        self.snapshot();self.clips.remove(c)
        for x in self.clips:
            if x['track']==track and x['start']>=end-1e-6:x['start']=max(0,x['start']-c['duration'])
        self.selected=None;self.refresh()
    def reverse_clip(self):
        c=self.selected
        if not c or c['type'] not in ('video','audio'):return
        self.snapshot();c['reverse']=not c.get('reverse',False);self.refresh();self.statusBar().showMessage('Đã '+('bật' if c['reverse'] else 'tắt')+' đảo ngược (xem trong bản dựng timeline; tắt đảo ngược trước khi kéo mép clip)')
    def detach_audio(self):
        c=self.selected
        if not c or c['type']!='video' or c.get('mute'):return
        try:
            result=subprocess.run([binary('ffprobe'),'-v','error','-select_streams','a','-show_entries','stream=index','-of','csv=p=0',c['path']],capture_output=True,text=True,timeout=10)
            if result.returncode or not result.stdout.strip():raise ValueError('Không tìm thấy rãnh âm thanh')
        except Exception as e:QMessageBox.warning(self,'Tách âm thanh',str(e));return
        self.snapshot();audio=dict(c);audio.update(id=uuid.uuid4().hex,type='audio',track=2,mute=False);c['mute']=True;self.clips.append(audio);self.select_clip(audio);self.refresh()
    def advanced_video(self):
        c=self.selected
        if not c or c['type'] not in ('video','image'):
            QMessageBox.information(self,'Hiệu ứng nâng cao','Chọn video hoặc ảnh trên timeline.');return
        dlg=QDialog(self);dlg.setWindowTitle('Chỉnh màu, phông xanh và chuyển động');layout=QFormLayout(dlg)
        fields={}
        def check(k,label):
            w=QCheckBox();w.setChecked(bool(c.get(k)));layout.addRow(label,w);fields[k]=w
        def number(k,label,lo,hi,default,step):
            w=QDoubleSpinBox();w.setRange(lo,hi);w.setDecimals(3);w.setSingleStep(step);w.setValue(float(c.get(k,default)));layout.addRow(label,w);fields[k]=w
        path=QLineEdit(c.get('lut',''));layout.addRow('LUT (.cube)',path)
        browse=QPushButton('Chọn tệp LUT');browse.clicked.connect(lambda:path.setText(QFileDialog.getOpenFileName(dlg,'Chọn LUT','','Cube LUT (*.cube)')[0] or path.text()));layout.addRow(browse)
        number('sharpen','Độ sắc nét',0,2,0,.1);number('blur','Làm mờ Gaussian',0,20,0,.5);check('vignette','Tối góc ảnh');check('chroma','Tách phông theo màu')
        color=QLineEdit(c.get('key_color','#00ff00'));layout.addRow('Màu phông (#RRGGBB)',color)
        number('key_similarity','Ngưỡng màu',.01,1,.2,.01);number('key_blend','Mềm biên',0,1,.1,.01)
        check('animate_position','Chuyển động từ X/Y hiện tại đến điểm cuối');number('end_x','X cuối (%)',-200,200,c.get('x',0),1);number('end_y','Y cuối (%)',-200,200,c.get('y',0),1);check('ease_position','Ease in / out')
        buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Ok|QDialogButtonBox.StandardButton.Cancel);buttons.button(QDialogButtonBox.StandardButton.Ok).setText('Áp dụng');buttons.button(QDialogButtonBox.StandardButton.Cancel).setText('Hủy');buttons.accepted.connect(dlg.accept);buttons.rejected.connect(dlg.reject);layout.addRow(buttons)
        if dlg.exec()!=QDialog.DialogCode.Accepted:return
        col=color.text().strip()
        if len(col)!=7 or not col.startswith('#') or any(x not in '0123456789abcdefABCDEF' for x in col[1:]):QMessageBox.warning(self,'Màu không hợp lệ','Nhập màu dạng #00ff00.');return
        if path.text() and not Path(path.text()).is_file():QMessageBox.warning(self,'LUT','Tệp LUT không tồn tại.');return
        self.snapshot();c.update(lut=path.text(),key_color=col)
        for k,w in fields.items():c[k]=w.isChecked() if isinstance(w,QCheckBox) else w.value()
        self.refresh()
    def advanced_audio(self):
        c=self.selected
        if not c or c['type'] not in ('video','audio'):return
        dlg=QDialog(self);dlg.setWindowTitle('Xử lý âm thanh');layout=QVBoxLayout(dlg);fields={}
        for k,label in [('mute','Tắt tiếng'),('noise_reduction','Giảm nhiễu nền'),('voice_eq','EQ làm rõ giọng nói'),('compressor','Nén dải động')]:
            w=QCheckBox(label);w.setChecked(bool(c.get(k)));layout.addWidget(w);fields[k]=w
        buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Ok|QDialogButtonBox.StandardButton.Cancel);buttons.accepted.connect(dlg.accept);buttons.rejected.connect(dlg.reject);layout.addWidget(buttons)
        if dlg.exec()==QDialog.DialogCode.Accepted:
            self.snapshot();c.update({k:w.isChecked() for k,w in fields.items()});self.refresh()
    def master_audio(self):
        self.normalize_audio=not self.normalize_audio;self._preview_signature=None;self.refresh();QMessageBox.information(self,'Chuẩn hóa âm lượng','Đã bật chuẩn hóa mục tiêu -16 LUFS khi xuất.' if self.normalize_audio else 'Đã tắt chuẩn hóa âm lượng.')
    def import_srt(self):
        import re
        path=QFileDialog.getOpenFileName(self,'Nhập phụ đề SRT','','SubRip (*.srt)')[0]
        if not path:return
        try:
            text=Path(path).read_text(encoding='utf-8-sig');result=[]
            def seconds(v):
                h,m,sec=v.replace(',','.').split(':');return int(h)*3600+int(m)*60+float(sec)
            for block in re.split(r'\n\s*\n',text.strip()):
                lines=block.splitlines();index=next((i for i,line in enumerate(lines) if '-->' in line),None)
                if index is None:continue
                a,b=lines[index].split('-->',1);start=seconds(a.strip());end=seconds(b.strip().split()[0]);caption='\n'.join(lines[index+1:])
                if end>start and caption:result.append(dict(id=uuid.uuid4().hex,type='text',text=caption,start=start,duration=end-start,track=3,fade=0.,volume=0.,**{'in':0.}))
            if not result:raise ValueError('Không tìm thấy phụ đề hợp lệ')
            self.snapshot();self.clips.extend(result);self.refresh()
        except Exception as e:QMessageBox.warning(self,'Nhập SRT thất bại',str(e))
    def batch_export(self):
        if not self.clips or (getattr(self,'worker',None) is not None and self.worker.isRunning()) or self.export_queue:return
        directory=QFileDialog.getExistingDirectory(self,'Chọn thư mục xuất nhiều cấu hình')
        if not directory:return
        dlg=QDialog(self);dlg.setWindowTitle('Hàng đợi xuất video');layout=QVBoxLayout(dlg);choices=[]
        for label,size in [('Full HD ngang',(1920,1080)),('Full HD dọc',(1080,1920)),('Full HD vuông',(1080,1080)),('4K ngang',(3840,2160))]:
            w=QCheckBox(label);w.setChecked(size==(1920,1080));layout.addWidget(w);choices.append((w,size))
        buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Ok|QDialogButtonBox.StandardButton.Cancel);buttons.accepted.connect(dlg.accept);buttons.rejected.connect(dlg.reject);layout.addWidget(buttons)
        if dlg.exec()!=QDialog.DialogCode.Accepted:return
        token=uuid.uuid4().hex[:8];base=self.export_settings();clips=json.loads(json.dumps(self.clips))
        self.export_queue=[(clips,str(Path(directory)/f'ClipForge_{token}_{size[0]}x{size[1]}.mp4'),dict(base,size=size)) for w,size in choices if w.isChecked()]
        self.start_next_export()
    def start_next_export(self):
        if not self.export_queue:return
        clips,path,settings=self.export_queue.pop(0);self.worker=ExportThread(clips,path,settings);self.worker.done.connect(self.export_done);self.worker.start();self.statusBar().showMessage(f'Đang xuất {Path(path).name} — còn {len(self.export_queue)} tệp')
    def vision_command(self):
        root=Path(getattr(sys,'_MEIPASS',Path(__file__).resolve().parent));script=root/'local_tools.py'
        python=sys.executable if not getattr(sys,'frozen',False) else shutil.which('python') or ''
        text,ok=QInputDialog.getText(self,'Python cho AI local','Đường dẫn python.exe của môi trường đã cài requirements-vision.txt:',text=python)
        if not ok:return None
        if not Path(text).is_file() or not script.is_file():QMessageBox.warning(self,'Thiếu công cụ','Chọn đúng python.exe và cài thư viện vision. Xem README.');return None
        return [text,str(script)]
    def ai_background(self):
        c=self.visual_selected()
        if c is None or c['type']!='video' or self.media_busy():return
        if QMessageBox.question(self,'AI xóa nền local','Tạo bản MOV alpha của toàn bộ tệp nguồn, cạnh dài tối đa 720px. Cần Python vision; lần đầu tải mô hình u2netp. Xử lý CPU có thể rất chậm; không upload video lên dịch vụ AI. Tiếp tục?')!=QMessageBox.StandardButton.Yes:return
        cmd=self.vision_command()
        if not cmd:return
        path=QFileDialog.getSaveFileName(self,'Lưu video đã xóa nền','','MOV alpha (*.mov)')[0]
        if not path:return
        if Path(path).resolve()==Path(c['path']).resolve():return
        self.ai_output=path;self.media_worker=MediaJob(cmd+['background',c['path'],path,'--ffmpeg',binary('ffmpeg')]);self.media_worker.done.connect(self.ai_background_ready);self.media_worker.start();self.statusBar().showMessage('AI local đang tách nền...')
    def ai_background_ready(self,ok,result):
        if not ok:QMessageBox.warning(self,'AI xóa nền thất bại',result[-2000:]);return
        if self.ai_output not in self.media:self.media.append(self.ai_output);self.add_library_item(self.ai_output)
        self.refresh();QMessageBox.information(self,'AI xóa nền','Đã thêm MOV alpha vào thư viện. Kéo vào rãnh video phủ; đặt cùng tỷ lệ khung để tránh viền đen. Kiểm tra bản xem trước.')
    def track_motion(self):
        c=self.visual_selected()
        if c is None or c['type']!='video' or self.media_busy():return
        if c.get('reverse') or c.get('speed',1)!=1:QMessageBox.warning(self,'Tracking','Video tham chiếu cần tốc độ 1x và không đảo ngược.');return
        targets=[v for v in self.clips if v is not c and v['type'] in ('image','video') and abs(v['start']-c['start'])<.05]
        if not targets:QMessageBox.information(self,'Tracking','Tạo một clip phủ (ảnh hoặc video) cùng thời điểm bắt đầu với video tham chiếu; chọn video tham chiếu.');return
        names=[f'{i+1}: {Path(v["path"]).name}' for i,v in enumerate(targets)];name,ok=QInputDialog.getItem(self,'Tracking','Clip sẽ bám theo:',names,0,False)
        if not ok:return
        target=targets[names.index(name)]
        roi,ok=QInputDialog.getText(self,'Vùng mẫu','X,Y,Rộng,Cao (%) trên khung đầu của clip nguồn, tính từ góc trái:',text='35,35,30,30')
        if not ok:return
        try:
            x,y,w,h=map(float,roi.split(','));assert 0<=x<100 and 0<=y<100 and w>0 and h>0 and x+w<=100 and y+h<=100
        except Exception:QMessageBox.warning(self,'ROI','Nhập đúng bốn số phần trăm.');return
        cmd=self.vision_command()
        if not cmd:return
        self.track_result=str(Path(tempfile.gettempdir())/('clipforge_track_'+uuid.uuid4().hex+'.json'));self.track_target=target;self.track_signature=json.dumps(target,sort_keys=True);self.track_reference=c;self.track_source_signature=json.dumps(c,sort_keys=True)
        self.media_worker=MediaJob(cmd+['track',c['path'],self.track_result,'--roi',roi,'--source-in',str(c.get('in',0)),'--duration',str(min(c['duration'],target['duration']))]);self.media_worker.done.connect(self.tracking_ready);self.media_worker.start();self.statusBar().showMessage('Đang theo dõi mẫu hình ảnh...')
    def tracking_ready(self,ok,result):
        if not ok:QMessageBox.warning(self,'Tracking thất bại',result[-2000:]);return
        try:
            data=json.loads(Path(self.track_result).read_text(encoding='utf-8'));c=self.track_target;ref=self.track_reference
            if not any(v is c for v in self.clips) or not any(v is ref for v in self.clips) or json.dumps(c,sort_keys=True)!=self.track_signature or json.dumps(ref,sort_keys=True)!=self.track_source_signature:return
            w,h=self.export_settings()['size'];sw,sh=data['width'],data['height'];factor=min(w/sw,h/sh);fx=sw*factor/w;fy=sh*factor/h
            self.snapshot();c['position_keys']=[[min(t,c['duration']),clamp(c.get('x',0)+x*fx,-200,200),clamp(c.get('y',0)+y*fy,-200,200)] for t,x,y in data['points'] if t<=c['duration']];c['key_ease']=False;self.refresh()
            QMessageBox.information(self,'Tracking',f"Đã tạo {len(c['position_keys'])} keyframe bám mẫu đến {data['tracked_seconds']:.2f} giây. Kiểm tra thủ công. Mẫu bị che hoặc thay kích thước có thể mất dấu.")
        except Exception as e:QMessageBox.warning(self,'Tracking thất bại',str(e))
        finally:Path(self.track_result).unlink(missing_ok=True)
    def film_studio(self):
        c=self.visual_selected()
        if c is None:return
        v=self.studio_dialog('Hiệu ứng điện ảnh — xử lý CPU', [('stabilize','Giảm rung nhẹ (deshake)',('bool',False)),('optical_flow','Nội suy chuyển động (chậm, dùng cho video FPS thấp)',('bool',False)),('grain','Hạt phim',('num',0,40,1,0))],c)
        if v is not None:self.snapshot();c.update(v);self.refresh()
    def media_busy(self):
        if getattr(self,'media_worker',None) is not None and self.media_worker.isRunning():
            QMessageBox.information(self,'Đang xử lý','Một tác vụ media đang chạy.');return True
        return False
    def detect_scenes(self):
        c=self.visual_selected()
        if c is None or c['type']!='video' or self.media_busy():return
        if c.get('reverse') or c.get('position_keys'):
            QMessageBox.information(self,'Tìm cảnh','Hãy tìm cảnh trước khi đảo ngược hoặc thêm keyframe.');return
        threshold,ok=QInputDialog.getDouble(self,'Tìm cảnh','Ngưỡng phát hiện thay đổi cảnh (0.1–0.8):',.35,.1,.8,2)
        if not ok:return
        self.scene_target=c;self.scene_signature=json.dumps(c,sort_keys=True)
        cmd=[binary('ffmpeg'),'-hide_banner','-ss',str(c.get('in',0)),'-i',c['path'],'-t',str(c['duration']*c.get('speed',1)),'-an','-vf',f"setpts=PTS-STARTPTS,select='gt(scene,{threshold})',showinfo",'-f','null','-']
        self.media_worker=MediaJob(cmd);self.media_worker.done.connect(self.scenes_ready);self.media_worker.start();self.statusBar().showMessage('Đang phân tích cảnh...')
    def scenes_ready(self,ok,result):
        import re
        if not ok:QMessageBox.warning(self,'Tìm cảnh thất bại',result[-1600:]);return
        c=self.scene_target
        if not any(x is c for x in self.clips) or self.scene_signature!=json.dumps(c,sort_keys=True):return
        cuts=[];speed=c.get('speed',1)
        for v in re.findall(r'pts_time:([0-9.]+)',result):
            sec=float(v)/speed
            if .12<sec<c['duration']-.12 and (not cuts or sec-cuts[-1]>.12):cuts.append(sec)
        if not cuts:QMessageBox.information(self,'Tìm cảnh','Không phát hiện điểm cắt.');return
        if QMessageBox.question(self,'Tìm cảnh',f'Phát hiện {len(cuts)} điểm cắt. Chia đoạn thành {len(cuts)+1} clip?')!=QMessageBox.StandardButton.Yes:return
        self.snapshot();original=dict(c);self.clips.remove(c);self.selected=None
        bounds=[0]+cuts+[original['duration']]
        for a,b in zip(bounds,bounds[1:]):
            n=dict(original,id=uuid.uuid4().hex,start=original['start']+a,duration=b-a);n['in']=original.get('in',0)+a*speed;self.clips.append(n)
        self.refresh()
    def relink_media(self):
        c=self.selected
        if c is None or c['type']=='text':return
        old=c['path'];path=QFileDialog.getOpenFileName(self,'Chọn tệp nguồn thay thế','','Media (*.*)')[0]
        if not path or path==old:return
        self.snapshot();self.player.stop();self.preview_active=False
        for clip in self.clips:
            if clip.get('path')==old:clip['path']=path;clip.pop('source_duration',None)
        self.media=list(dict.fromkeys(path if p==old else p for p in self.media));self.thumbs.pop(old,None);self.bin.clear()
        for p in self.media:self.add_library_item(p)
        self.refresh()
    def make_proxy(self):
        c=self.visual_selected()
        if c is None or c['type']!='video' or self.media_busy():return
        path=QFileDialog.getSaveFileName(self,'Lưu proxy 540p (tệp phụ độc lập)','','MP4 (*.mp4)')[0]
        if not path:return
        if Path(path).resolve()==Path(c['path']).resolve():QMessageBox.warning(self,'Proxy','Không ghi đè tệp nguồn.');return
        cmd=[binary('ffmpeg'),'-y','-hide_banner','-i',c['path'],'-map','0:v:0','-map','0:a?','-vf','scale=-2:540','-c:v','libx264','-preset','veryfast','-crf','24','-pix_fmt','yuv420p','-c:a','aac','-movflags','+faststart',path]
        self.proxy_output=path;self.media_worker=MediaJob(cmd);self.media_worker.done.connect(self.proxy_ready);self.media_worker.start();self.statusBar().showMessage('Đang tạo proxy 540p...')
    def proxy_ready(self,ok,result):
        if not ok:QMessageBox.warning(self,'Proxy thất bại',result[-1500:]);return
        QMessageBox.information(self,'Proxy hoàn tất',self.proxy_output+'\nTệp proxy độc lập. Có thể nhập để dựng nhẹ hơn; liên kết lại bản gốc trước khi xuất chất lượng cao. Không tự chuyển nguồn.')
    def studio_dialog(self,title,fields,initial):
        dlg=QDialog(self);dlg.setWindowTitle(title);dlg.resize(530,450)
        outer=QVBoxLayout(dlg);scroll=QScrollArea();scroll.setWidgetResizable(True);page=QWidget();form=QFormLayout(page);scroll.setWidget(page);outer.addWidget(scroll)
        widgets={}
        for key,label,spec in fields:
            kind=spec[0];value=initial.get(key,spec[-1]);w=None
            if kind=='num':
                w=QDoubleSpinBox();w.setRange(spec[1],spec[2]);w.setDecimals(3);w.setSingleStep(spec[3]);w.setValue(float(value))
            elif kind=='bool':w=QCheckBox();w.setChecked(bool(value))
            elif kind=='choice':
                w=QComboBox()
                for display,data in spec[1]:w.addItem(display,data)
                w.setCurrentIndex(max(0,w.findData(value)))
            elif kind=='multi':w=QTextEdit(str(value));w.setMinimumHeight(120)
            else:w=QLineEdit(str(value))
            widgets[key]=(kind,w);form.addRow(label,w)
        buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Ok|QDialogButtonBox.StandardButton.Cancel);buttons.button(QDialogButtonBox.StandardButton.Ok).setText('Áp dụng');buttons.button(QDialogButtonBox.StandardButton.Cancel).setText('Hủy');buttons.accepted.connect(dlg.accept);buttons.rejected.connect(dlg.reject);outer.addWidget(buttons)
        if dlg.exec()!=QDialog.DialogCode.Accepted:return None
        return {k:(w.value() if kind=='num' else w.isChecked() if kind=='bool' else w.currentData() if kind=='choice' else w.toPlainText() if kind=='multi' else w.text()) for k,(kind,w) in widgets.items()}
    def visual_selected(self):
        c=self.selected
        if not c or c['type'] not in ('video','image'):
            QMessageBox.information(self,'Chọn đoạn','Chọn một đoạn video hoặc ảnh trên timeline trước.');return None
        return c
    def color_studio(self):
        c=self.visual_selected()
        if c is None:return
        fields=[('gamma','Gamma',('num',.1,3,.05,1))]
        for key,label in [('master','Tổng'),('red','Đỏ'),('green','Lục'),('blue','Lam')]:fields.append(('curve_'+key,'Curve '+label+' (x/y, cách nhau bằng dấu cách)',('text','')))
        for zone,label in [('shadow','Vùng tối'),('mid','Trung gian'),('highlight','Vùng sáng')]:
            for chan,lab in [('red','Đỏ'),('green','Lục'),('blue','Lam')]:fields.append((zone+'_'+chan,label+' / '+lab,('num',-1,1,.025,0)))
        v=self.studio_dialog('Color Studio — ví dụ curve: 0/0 0.5/0.65 1/1',fields,c)
        if v is None:return
        try:color_filters(v)
        except Exception as e:QMessageBox.warning(self,'Đường cong không hợp lệ',str(e));return
        self.snapshot();c.update(v);self.color_panel.load(c);self.refresh()
    def mask_studio(self):
        c=self.visual_selected()
        if c is None:return
        fields=[('mask_enabled','Bật mặt nạ',('bool',True)),('mask_shape','Hình dạng',('choice',[('Chữ nhật','rect'),('Ellipse','ellipse')],'rect')),('mask_invert','Đảo mặt nạ',('bool',False))]
        for k,l,lo,default in [('mask_x','Tâm X (%)',0,50),('mask_y','Tâm Y (%)',0,50),('mask_w','Rộng (%)',1,75),('mask_h','Cao (%)',1,75),('mask_feather','Mềm biên (%)',0,5)]:fields.append((k,l,('num',lo,50 if k=='mask_feather' else 100,1,default)))
        v=self.studio_dialog('Fusion — mặt nạ lớp video',fields,c)
        if v is not None:self.snapshot();c.update(v);self.refresh()
    def motion_studio(self):
        c=self.visual_selected()
        if c is None:return
        raw='\n'.join(','.join(str(v) for v in p) for p in c.get('position_keys',[]))
        if not raw:raw=f"0,{c.get('x',0)},{c.get('y',0)}\n{c['duration']/2:.3f},10,0\n{c['duration']},0,0"
        v=self.studio_dialog('Keyframe vị trí — mỗi dòng: giây,X%,Y%', [('raw','Các điểm keyframe (xóa hết để tắt)',('multi',raw)),('key_ease','Làm mượt từng đoạn',('bool',True))],c)
        if v is None:return
        try:points=parse_keyframes(v['raw'],c['duration'])
        except Exception as e:QMessageBox.warning(self,'Keyframe không hợp lệ',str(e));return
        self.snapshot();c.update(position_keys=points,key_ease=v['key_ease']);self.refresh()
    def audio_studio(self):
        c=self.selected
        if not c or c['type'] not in ('video','audio'):
            QMessageBox.information(self,'Chọn đoạn','Chọn video hoặc âm thanh trên timeline.');return
        fields=[('audio_role','Vai trò',('choice',[('Khác','other'),('Giọng nói','voice'),('Nhạc nền','music')],'other')),('pan','Cân bằng trái/phải',('num',-1,1,.05,0)),('eq_low','Bass (dB)',('num',-12,12,.5,0)),('eq_mid','Mid (dB)',('num',-12,12,.5,0)),('eq_high','Treble (dB)',('num',-12,12,.5,0)),('deesser','Giảm âm xì',('bool',False)),('hum_removal','Giảm tiếng ù',('choice',[('Tắt',0),('50 Hz',50),('60 Hz',60)],0)),('echo','Echo nhẹ',('bool',False))]
        v=self.studio_dialog('Fairlight — âm thanh từng clip',fields,c)
        if v is not None:self.snapshot();c.update(v);self.refresh()
    def mixer_studio(self):
        fields=[('gain'+str(i),name,('num',0,3,.05,1)) for i,name in enumerate(['Video chính','Video phủ','Âm thanh','Văn bản'])]+[('duck_music','Tự động giảm nhạc khi có giọng (đặt vai trò từng clip)',('bool',False)),('normalize_audio','Chuẩn hóa -16 LUFS',('bool',False))]
        initial={**{'gain'+str(i):g for i,g in enumerate(self.track_gains)},'duck_music':self.duck_music,'normalize_audio':self.normalize_audio}
        v=self.studio_dialog('Fairlight — mixer 4 rãnh',fields,initial)
        if v is not None:
            self.track_gains=[v['gain'+str(i)] for i in range(4)];self.duck_music=v['duck_music'];self.normalize_audio=v['normalize_audio'];self._preview_signature=None;self.mixer_panel.load();self.refresh()
    def scopes(self):
        c=self.visual_selected()
        if c is None:return
        options={'Histogram':'histogram=display_mode=stack:levels_mode=linear','Waveform':'waveform=mode=column:display=overlay','RGB Parade':'waveform=mode=column:display=parade:components=7','Vectorscope':'vectorscope=mode=color2'}
        name,ok=QInputDialog.getItem(self,'Color scopes','Chọn phép đo khung hình nguồn:',list(options),0,False)
        if not ok:return
        try:
            source=float(c.get('in',0))+max(0,min(c['duration']-.01,self.playhead-c['start']))*float(c.get('speed',1)) if c['type']=='video' else 0
            # Scope is a single source frame; primary grading is included, not compositing/masks/LUT.
            graph=','.join(['scale=640:-2',f'eq=brightness={float(c.get("brightness",0))}:contrast={float(c.get("contrast",1))}:saturation={float(c.get("saturation",1))}',*color_filters(c),options[name],'scale=720:400:force_original_aspect_ratio=decrease'])
            cmd=[binary('ffmpeg'),'-v','error','-filter_threads','1','-ss',str(source),'-i',c['path'],'-vf',graph,'-frames:v','1','-f','image2pipe','-c:v','png','-threads','1','-']
            proc=subprocess.run(cmd,capture_output=True,timeout=15,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
            pix=QPixmap()
            if proc.returncode or not pix.loadFromData(proc.stdout):raise RuntimeError(proc.stderr.decode(errors='replace')[-1000:] or 'Không đọc được khung hình')
            dlg=QDialog(self);dlg.setWindowTitle(name+' — khung hình nguồn');layout=QVBoxLayout(dlg);label=QLabel();label.setPixmap(pix);layout.addWidget(label);layout.addWidget(QLabel('Ảnh đo tĩnh sau chỉnh màu cơ bản và RGB; không phải scope realtime của timeline.'));dlg.exec()
        except Exception as e:QMessageBox.warning(self,'Không thể đo màu',str(e))
    def export_selection(self):
        c=self.selected
        if not c or c['type'] not in ('video','image'):
            QMessageBox.information(self,'Chọn đoạn','Chọn video hoặc ảnh để xuất riêng.');return
        if getattr(self,'worker',None) is not None and self.worker.isRunning():return
        path=QFileDialog.getSaveFileName(self,'Xuất riêng đoạn','','MP4 (*.mp4)')[0]
        if not path:return
        clip=dict(c,start=0);self.worker=ExportThread([clip],path,self.export_settings());self.worker.done.connect(self.export_done);self.worker.start()
    def ai(self):AIWindow(self).exec()

class MediaJob(QThread):
    done=Signal(bool,str)
    def __init__(self,cmd):super().__init__();self.cmd=cmd
    def run(self):
        try:
            p=subprocess.run(self.cmd,capture_output=True,text=True,errors='replace',creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0));self.done.emit(p.returncode==0,p.stderr)
        except Exception as e:self.done.emit(False,str(e))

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
    app=QApplication(sys.argv);QLocale.setDefault(QLocale(QLocale.Language.Vietnamese));w=Editor();w.show()
    if '--smoke-test' in sys.argv:QTimer.singleShot(1200,app.quit)
    sys.exit(app.exec())
