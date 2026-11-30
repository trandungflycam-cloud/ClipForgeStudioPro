"""Offline timeline media analysis. No Qt dependency; safe to run in a worker."""
import array, math, subprocess, sys
from pathlib import Path

MAX_WAVE_SECONDS=1800

def run_bytes(args, timeout=20):
    try:
        p=subprocess.run(args,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=timeout,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        return p.stdout if p.returncode==0 else b''
    except (OSError,subprocess.TimeoutExpired):return b''

def peak_bins(raw,chunk=100):
    values=array.array('h');values.frombytes(raw[:len(raw)//2*2])
    if sys.byteorder!='little':values.byteswap()
    return [max(abs(v) for v in values[i:i+chunk])/32768 for i in range(0,len(values),chunk)]

def analyze_media(path,ffmpeg,ffprobe):
    duration=run_bytes([ffprobe,'-v','error','-show_entries','format=duration','-of','default=noprint_wrappers=1:nokey=1',path],6)
    try:d=float(duration.strip());d=d if math.isfinite(d) and d>0 else 0
    except ValueError:d=0
    ext=Path(path).suffix.lower();frames=[];peaks=[]
    if ext not in {'.mp3','.wav','.m4a','.aac','.flac','.ogg','.png','.jpg','.jpeg','.bmp','.webp'}:
        for fraction in (0,.2,.4,.6,.8):
            t=min(max(0,d-.1),d*fraction)
            raw=run_bytes([ffmpeg,'-v','error','-ss',str(t),'-i',path,'-frames:v','1','-vf','scale=128:72:force_original_aspect_ratio=decrease,pad=128:72:(ow-iw)/2:(oh-ih)/2','-c:v','png','-threads','1','-f','image2pipe','-'],8)
            if raw:frames.append((t,raw))
    if ext not in {'.png','.jpg','.jpeg','.bmp','.webp'}:
        raw=run_bytes([ffmpeg,'-v','error','-i',path,'-t',str(MAX_WAVE_SECONDS),'-vn','-map','0:a:0','-ac','1','-ar','1000','-f','s16le','-'],45)
        peaks=peak_bins(raw)
    return {'duration':d,'frames':frames,'peaks':peaks,'step':.1}
