import tempfile, subprocess
from pathlib import Path
from main import ExportThread, binary
with tempfile.TemporaryDirectory() as tmp:
 t=Path(tmp);v=t/'video.mp4'; green=t/'green.mp4'; cube=t/'identity.cube';out=t/'out.mp4'
 def ff(*args):subprocess.run([binary('ffmpeg'),'-hide_banner','-loglevel','error','-y',*map(str,args)],check=True)
 ff('-f','lavfi','-i','testsrc2=size=320x180:rate=24:duration=2','-f','lavfi','-i','sine=frequency=440:duration=2','-c:v','libx264','-c:a','aac','-shortest',v)
 ff('-f','lavfi','-i','color=lime:size=320x180:rate=24:duration=2','-vf','drawbox=x=80:y=30:w=140:h=100:color=red:t=fill','-c:v','libx264',green)
 cube.write_text('LUT_3D_SIZE 2\n0 0 0\n1 0 0\n0 1 0\n1 1 0\n0 0 1\n1 0 1\n0 1 1\n1 1 1\n')
 clips=[dict(type='video',path=str(v),track=0,start=0,duration=2,reverse=True,noise_reduction=True,voice_eq=True,compressor=True,lut=str(cube),sharpen=.5,blur=.3,vignette=True,volume=.8),dict(type='video',path=str(green),track=1,start=0,duration=2,chroma=True,key_color='#00ff00',key_similarity=.25,key_blend=.1,animate_position=True,end_x=15,end_y=10,ease_position=True,scale=75),dict(type='text',track=3,start=.2,duration=1,text='Tiếng Việt')]
 worker=ExportThread(clips,str(out),dict(size=(320,180),fps=24,normalize_audio=True));worker.text_dir=t;worker.export();print(subprocess.check_output([binary('ffprobe'),'-v','error','-show_entries','stream=codec_name,width,height:format=duration','-of','json',str(out)]).decode())
 # check a corner inside green foreground becomes transparent, while red center remains red; use simpler unfiltered test for numeric verification
 clips=[dict(type='video',path=str(v),track=0,start=0,duration=2),dict(type='video',path=str(green),track=1,start=0,duration=2,chroma=True,key_color='#00ff00',key_similarity=.25,key_blend=.1)]
 worker=ExportThread(clips,str(out),dict(size=(320,180),fps=24));worker.text_dir=t;worker.export()
 def pixel(file,x,y):
  b=subprocess.check_output([binary('ffmpeg'),'-v','error','-i',str(file),'-frames:v','1','-vf',f'format=rgb24,crop=1:1:{x}:{y}','-f','rawvideo','-']);return tuple(b[:3])
 a=pixel(v,20,20);b=pixel(out,20,20);c=pixel(out,130,80);print('chroma pixels',a,b,c);assert sum(abs(x-y) for x,y in zip(a,b))<70 and c[0]>170 and c[1]<80
