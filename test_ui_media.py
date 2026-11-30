import tempfile, subprocess, shutil, array
from pathlib import Path
from ui_media import analyze_media, peak_bins
assert peak_bins(array.array('h',[0,32767,-32768,10]).tobytes(),2)==[32767/32768,1.0]
ff=shutil.which('ffmpeg') or str(Path('bin/ffmpeg.exe').resolve());fp=shutil.which('ffprobe') or str(Path('bin/ffprobe.exe').resolve())
with tempfile.TemporaryDirectory() as tmp:
    p=str(Path(tmp)/'demo.mp4')
    subprocess.run([ff,'-v','error','-y','-f','lavfi','-i','testsrc2=s=160x90:r=24:d=2','-f','lavfi','-i','sine=frequency=440:duration=2','-c:v','libx264','-c:a','aac','-shortest',p],check=True)
    info=analyze_media(p,ff,fp);assert 1.9<=info['duration']<=2.2;assert len(info['frames'])==5;assert all(x[1].startswith(b'\x89PNG') for x in info['frames']);assert len({x[1] for x in info['frames']})>1;assert len(info['peaks'])>=19;assert max(info['peaks'])>.01
    print('PASS: 5 sampled thumbnails and real audio peaks',len(info['peaks']))
