"""Independent FFmpeg filter helpers for ClipForge 1.3."""
import math

def clamp(value,lo,hi):
    v=float(value)
    if not math.isfinite(v): raise ValueError('Giá trị phải là số hữu hạn')
    return max(lo,min(hi,v))

def color_filters(c):
    parts=[]
    for key in ('master','red','green','blue'):
        raw=c.get('curve_'+key,'').strip()
        if not raw: continue
        points=[tuple(map(float,p.split('/'))) for p in raw.split()]
        if len(points)<2 or any(len(p)!=2 or not all(math.isfinite(x) and 0<=x<=1 for x in p) for p in points) or any(b[0]<=a[0] for a,b in zip(points,points[1:])): raise ValueError('Đường cong cần điểm x/y từ 0–1, x tăng dần')
        if points[0][0]!=0 or points[-1][0]!=1: raise ValueError('Đường cong cần bắt đầu x=0 và kết thúc x=1')
        parts.append(key+"='"+' '.join(f'{x:.5f}/{y:.5f}' for x,y in points)+"'")
    result=[]
    if parts: result.append('curves='+':'.join(parts))
    balances=[]
    for zone,suffix in [('shadow','s'),('mid','m'),('highlight','h')]:
        for channel,letter in [('red','r'),('green','g'),('blue','b')]:
            v=clamp(c.get(zone+'_'+channel,0),-1,1)
            if v: balances.append(f'{letter}{suffix}={v:.4f}')
    if balances: result.append('colorbalance='+':'.join(balances))
    gamma=clamp(c.get('gamma',1),.1,3)
    if gamma!=1:result.append(f'eq=gamma={gamma:.4f}')
    return result

def mask_filter(c):
    if not c.get('mask_enabled'): return ''
    x=clamp(c.get('mask_x',50),0,100)/100;y=clamp(c.get('mask_y',50),0,100)/100
    w=clamp(c.get('mask_w',75),1,100)/200;h=clamp(c.get('mask_h',75),1,100)/200
    f=clamp(c.get('mask_feather',5),0,50)/100
    if c.get('mask_shape')=='ellipse': dist=f'(1-sqrt(pow((X/W-{x})/{w},2)+pow((Y/H-{y})/{h},2)))*{min(w,h)}'
    else: dist=f'min({w}-abs(X/W-{x}),{h}-abs(Y/H-{y}))'
    m=f'clip(({dist})/{f},0,1)' if f else f'gte({dist},0)'
    if c.get('mask_invert'):m=f'1-({m})'
    return "format=yuva444p,geq=lum='lum(X,Y)':cb='cb(X,Y)':cr='cr(X,Y)':a='alpha(X,Y)*("+m+")',format=yuva420p"

def parse_keyframes(raw,duration):
    points=[]
    for line in raw.strip().splitlines():
        if not line.strip():continue
        t,x,y=map(float,line.split(','))
        if not all(math.isfinite(v) for v in (t,x,y)) or not 0<=t<=duration or abs(x)>200 or abs(y)>200:raise ValueError('Keyframe: thời gian 0–thời lượng, X/Y trong -200 đến 200')
        if points and t<=points[-1][0]:raise ValueError('Thời gian keyframe phải tăng dần')
        points.append([t,x,y])
    if len(points)>100:raise ValueError('Tối đa 100 điểm keyframe')
    return points

def keyframe_expression(points,axis,start,ease):
    if not points:return None
    t=f'(t-{start:.6f})'; expr=f'{points[-1][axis]:.6f}'
    for a,b in reversed(list(zip(points,points[1:]))):
        u=f'clip(({t}-{a[0]:.6f})/{b[0]-a[0]:.6f},0,1)'
        if ease:u=f'(({u})*({u})*(3-2*({u})))'
        seg=f'({a[axis]:.6f}+({b[axis]-a[axis]:.6f})*{u})'
        expr=f'if(lt({t},{b[0]:.6f}),{seg},{expr})'
    return expr

def audio_filters(c):
    result=[]
    for k,freq in [('eq_low',100),('eq_mid',1000),('eq_high',8000)]:
        gain=clamp(c.get(k,0),-12,12)
        if gain: result.append(f'equalizer=f={freq}:t=o:w=1:g={gain:.3f}')
    if c.get('deesser'): result.append('deesser=i=0.5:m=0.5:f=0.5')
    if c.get('hum_removal') in (50,60):
        f=c['hum_removal']; result.extend([f'equalizer=f={f}:t=q:w=12:g=-18',f'equalizer=f={2*f}:t=q:w=12:g=-12'])
    if c.get('echo'):result.append('aecho=0.8:0.8:70:0.22')
    pan=clamp(c.get('pan',0),-1,1)
    result.append(f'aformat=channel_layouts=stereo,pan=stereo|c0={1-max(0,pan):.4f}*c0|c1={1+min(0,pan):.4f}*c1')
    return result

def film_filters(c,fps):
    result=[]
    if c.get('stabilize'):result.append('deshake=rx=16:ry=16:edge=mirror')
    grain=clamp(c.get('grain',0),0,40)
    if grain:result.append(f'noise=alls={grain:.0f}:allf=t+u')
    return result

def slice_keys(points,a,b,ease=False):
    """Rebase positions when splitting. Endpoints sampled from original interpolation."""
    if not points:return []
    def value(t):
        if t<=points[0][0]:return points[0][1:]
        for l,r in zip(points,points[1:]):
            if t<=r[0]:
                u=(t-l[0])/(r[0]-l[0]);u=u*u*(3-2*u) if ease else u
                return [l[i]+(r[i]-l[i])*u for i in (1,2)]
        return points[-1][1:]
    return [[0,*value(a)]]+[[t-a,x,y] for t,x,y in points if a<t<b]+[[b-a,*value(b)]]
