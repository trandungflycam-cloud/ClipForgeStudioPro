"""Optional local vision helpers; separate Python environment from packaged GUI.
Tracking is template matching, not neural object identification. Background removal
uses rembg's locally cached model; no cloud media upload.
"""
import argparse, json, subprocess, tempfile, os, math
from pathlib import Path

def track(args):
    import cv2
    cap=cv2.VideoCapture(args.input)
    if not cap.isOpened():raise RuntimeError('Không mở được video')
    fps=cap.get(cv2.CAP_PROP_FPS)
    if not math.isfinite(fps) or fps<=0:raise RuntimeError('Không đọc được FPS')
    cap.set(cv2.CAP_PROP_POS_MSEC,args.source_in*1000)
    ok,frame=cap.read()
    if not ok:raise RuntimeError('Không đọc được khung hình đầu')
    h,w=frame.shape[:2];scale=min(1,640/w,640/h);w,h=max(2,round(w*scale)),max(2,round(h*scale))
    def gray(frame):return cv2.cvtColor(cv2.resize(frame,(w,h)),cv2.COLOR_BGR2GRAY)
    g=gray(frame);x,y,bw,bh=[float(v) for v in args.roi.split(',')];x=round(x*w/100);y=round(y*h/100);bw=round(bw*w/100);bh=round(bh*h/100)
    if min(x,y)<0 or min(bw,bh)<8 or x+bw>w or y+bh>h:raise ValueError('ROI không hợp lệ hoặc quá nhỏ')
    template=g[y:y+bh,x:x+bw].copy()
    if template.std()<3:raise ValueError('Vùng theo dõi ít chi tiết; hãy chọn vùng có họa tiết rõ')
    x0,y0=x,y;points=[[0,0,0]];step=max(1,round(fps*max(.15,args.duration/90)));index=0;radius=max(20,round(min(w,h)*.18));lost=0
    while index/fps<args.duration:
        ok,frame=cap.read();index+=1
        if not ok:break
        if index%step:continue
        g=gray(frame);left=max(0,x-radius);right=min(w,x+bw+radius);top=max(0,y-radius);bottom=min(h,y+bh+radius)
        result=cv2.matchTemplate(g[top:bottom,left:right],template,cv2.TM_CCOEFF_NORMED);_,score,_,pos=cv2.minMaxLoc(result)
        if score<.50:
            lost+=1
            if lost>=3:break
            continue
        lost=0;x=left+pos[0];y=top+pos[1];points.append([round(index/fps,4),round((x-x0)*100/w,4),round((y-y0)*100/h,4)])
    cap.release()
    if len(points)<2:raise RuntimeError('Không theo dõi được mẫu. Hãy chọn vùng rõ nét hơn.')
    Path(args.output).write_text(json.dumps({'points':points,'width':w,'height':h,'tracked_seconds':points[-1][0]},ensure_ascii=False),encoding='utf-8')

def background(args):
    import cv2,numpy as np
    from rembg import remove,new_session
    cap=cv2.VideoCapture(args.input)
    if not cap.isOpened():raise RuntimeError('Không mở được video')
    fps=cap.get(cv2.CAP_PROP_FPS)
    if not math.isfinite(fps) or fps<=0:raise RuntimeError('FPS không hợp lệ')
    ok,frame=cap.read()
    if not ok:raise RuntimeError('Không đọc được video')
    h,w=frame.shape[:2];factor=min(1,args.max_size/max(w,h));w=max(2,round(w*factor/2)*2);h=max(2,round(h*factor/2)*2)
    session=new_session('u2netp',providers=['CPUExecutionProvider'])
    out=Path(args.output).resolve()
    if out==Path(args.input).resolve():raise ValueError('Không được ghi đè video gốc')
    with tempfile.TemporaryDirectory(dir=str(out.parent)) as d:
        video=Path(d)/'alpha.mov';final=Path(d)/'final.mov'
        with tempfile.TemporaryFile() as log:
            proc=subprocess.Popen([args.ffmpeg,'-y','-v','error','-f','rawvideo','-pix_fmt','rgba','-s',f'{w}x{h}','-r',str(fps),'-i','-','-c:v','qtrle','-pix_fmt','argb',str(video)],stdin=subprocess.PIPE,stderr=log)
            try:
                while ok:
                    rgb=cv2.cvtColor(cv2.resize(frame,(w,h)),cv2.COLOR_BGR2RGB);rgba=np.asarray(remove(rgb,session=session))
                    if rgba.shape!=(h,w,4):raise RuntimeError('Model không trả về ảnh RGBA hợp lệ')
                    proc.stdin.write(np.ascontiguousarray(rgba).tobytes());ok,frame=cap.read()
                proc.stdin.close();rc=proc.wait()
                if rc:log.seek(0);raise RuntimeError(log.read().decode(errors='replace')[-2000:])
            finally:
                if proc.poll() is None:proc.kill();proc.wait()
                cap.release()
        subprocess.run([args.ffmpeg,'-y','-v','error','-i',str(video),'-i',args.input,'-map','0:v','-map','1:a:0?','-c:v','copy','-c:a','aac','-shortest',str(final)],check=True)
        os.replace(final,out)

if __name__=='__main__':
    p=argparse.ArgumentParser();sub=p.add_subparsers(dest='mode',required=True)
    t=sub.add_parser('track');t.add_argument('input');t.add_argument('output');t.add_argument('--roi',required=True);t.add_argument('--source-in',type=float,default=0);t.add_argument('--duration',type=float,required=True)
    b=sub.add_parser('background');b.add_argument('input');b.add_argument('output');b.add_argument('--ffmpeg',required=True);b.add_argument('--max-size',type=int,default=720)
    a=p.parse_args();track(a) if a.mode=='track' else background(a)
