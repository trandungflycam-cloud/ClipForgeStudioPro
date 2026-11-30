import tempfile, subprocess, json
from pathlib import Path
from advanced import parse_keyframes, color_filters
from main import ExportThread, binary

def ff(*args):return subprocess.check_output([binary('ffmpeg'),'-hide_banner','-loglevel','error','-y',*map(str,args)])
with tempfile.TemporaryDirectory() as tmp:
 t=Path(tmp);base=t/'base.mp4';top=t/'top.mp4';music=t/'music.wav';out=t/'out.mp4'
 ff('-f','lavfi','-i','color=blue:s=160x120:r=24:d=2','-f','lavfi','-i','sine=frequency=440:duration=2','-c:v','libx264','-c:a','aac','-shortest',base)
 ff('-f','lavfi','-i','color=red:s=160x120:r=24:d=2','-c:v','libx264',top)
 ff('-f','lavfi','-i','sine=frequency=880:duration=2',music)
 clips=[dict(type='video',path=str(base),track=0,start=0,duration=2,audio_role='voice',eq_low=2,eq_mid=1,deesser=True,hum_removal=50,pan=-.3),dict(type='video',path=str(top),track=1,start=0,duration=2,mask_enabled=True,mask_shape='ellipse',mask_w=50,mask_h=50,mask_feather=3,position_keys=parse_keyframes('0,0,0\n1,25,0\n2,0,0',2),key_ease=True,curve_master='0/0 0.5/0.6 1/1',shadow_blue=.1,gamma=1.1),dict(type='audio',path=str(music),track=2,start=0,duration=2,audio_role='music',volume=.5,echo=True)]
 w=ExportThread(clips,str(out),dict(size=(160,120),fps=24,duck_music=True,track_gains=[1,1,.8,1]));w.text_dir=t;w.export()
 def frame(sec):return ff('-ss',sec,'-i',out,'-frames:v','1','-pix_fmt','rgb24','-f','rawvideo','-')
 def px(b,x,y):return tuple(b[(y*160+x)*3:(y*160+x)*3+3])
 first=frame(.08);mid=frame(1);print('mask/keyframe sample:',px(first,10,10),px(first,80,60),px(mid,120,60),px(mid,65,60));assert px(first,10,10)[2]>180 and px(first,80,60)[0]>180 and px(mid,120,60)[0]>180 and px(mid,65,60)[2]>180
 info=json.loads(subprocess.check_output([binary('ffprobe'),'-v','error','-show_entries','stream=codec_type,channels:format=duration','-of','json',str(out)]));assert any(s.get('channels')==2 for s in info['streams']);assert 1.9<float(info['format']['duration'])<2.1
 for scope in ['histogram=display_mode=stack:levels_mode=linear','waveform=mode=column:display=overlay','waveform=mode=column:display=parade:components=7','vectorscope=mode=color2']:
  b=ff('-filter_threads','1','-i',out,'-vf',scope+',scale=720:400:force_original_aspect_ratio=decrease','-frames:v','1','-f','image2pipe','-c:v','png','-threads','1','-');assert b.startswith(b'\x89PNG')
 print('PASS: color, mask, animated position, audio mixing, ducking filter, four scope images')
 clips=[dict(type='video',path=str(base),track=0,start=0,duration=2,stabilize=True,grain=4,optical_flow=True)]
 w=ExportThread(clips,str(out),dict(size=(160,120),fps=30));w.text_dir=t;w.export();assert len(frame(.8))==160*120*3
 print('PASS: deshake, grain, optical-flow filter export')
