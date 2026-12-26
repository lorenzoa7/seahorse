"""Drawing for the film of the year: eased motion, kinetic type, the living logo and the water. Skia, on the CPU.

Everything is drawn on a canvas of 1080x1920, whatever the size of the file. Colors: only the blues and the cream of Seahorse.
"""
import functools
import json
import math
from pathlib import Path

import numpy as np
import skia
import uharfbuzz as hb

ASSETS = Path(__file__).parent / "assets"
W,H=1080,1920
def C(h,a=1.0): h=h.lstrip('#'); return skia.Color(int(h[:2],16),int(h[2:4],16),int(h[4:],16),max(0,min(255,int(round(a*255)))))
BLUE,NAVY,DEEP,SKY,PALE,CREAM='#1A6CF6','#061640','#0D3FA6','#86B5FF','#D6E4FF','#FDFAF2'
def mix(a,b,k): 
    k=max(0,min(1,k)); p=lambda h:[int(h[i:i+2],16) for i in(1,3,5)]; return '#%02X%02X%02X'%tuple(round(x+(y-x)*k) for x,y in zip(p(a),p(b)))
cl=lambda x,a=0.,b=1.:max(a,min(b,x))
lin=lambda t,a,b:cl((t-a)/(b-a)) if b>a else float(t>=a)
def outx(x): x=cl(x); return 1 if x>=1 else 1-2**(-10*x)
def inx(x): x=cl(x); return 0 if x<=0 else 2**(10*x-10)
def io(x): x=cl(x); return 4*x**3 if x<.5 else 1-(-2*x+2)**3/2
def ioq(x): x=cl(x); return 16*x**5 if x<.5 else 1-(-2*x+2)**5/2
def outc(x): x=cl(x); return 1-(1-x)**3
def spring(t,f=2.2,d=.55):
    if t<=0: return 0.
    w=2*math.pi*f; wd=w*math.sqrt(1-d*d); return 1-math.exp(-d*w*t)*(math.cos(wd*t)+d*w/wd*math.sin(wd*t))
lerp=lambda a,b,k:a+(b-a)*k
def paint(col,a=1.,stroke=0,cap=True,blur=0,shader=None):
    p=skia.Paint(AntiAlias=True)
    p.setColor(C(col,a))
    if shader: p.setShader(shader); p.setAlphaf(a)
    if stroke:
        p.setStyle(skia.Paint.kStroke_Style); p.setStrokeWidth(stroke)
        if cap: p.setStrokeCap(skia.Paint.kRound_Cap); p.setStrokeJoin(skia.Paint.kRound_Join)
    if blur: p.setMaskFilter(skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle,blur))
    return p
# ---------- type ----------
class Face:
    def __init__(s,fn):
        s.tf=skia.Typeface.MakeFromFile(fn); s.font=skia.Font(s.tf,1000); s.font.setSubpixel(True); s.font.setHinting(skia.FontHinting.kNone)
        fc=hb.Face(hb.Blob.from_file_path(fn)); s.hb=hb.Font(fc); s.upem=fc.upem; s.g={}
    def glyph(s,i):
        if i not in s.g: s.g[i]=s.font.getPath(i)
        return s.g[i]
FACES={'B600':Face(str(ASSETS/'BricolageGrotesque-SemiBold.ttf')),'B800':Face(str(ASSETS/'BricolageGrotesque-ExtraBold.ttf'))}
@functools.lru_cache(4000)
def shape(txt,size,face='B800',track=-.025):
    if not txt.strip(): return [],0.
    F=FACES[face]; b=hb.Buffer(); b.add_str(txt); b.guess_segment_properties(); hb.shape(F.hb,b,{'kern':True,'liga':False})
    x=0; out=[]; wi=0; k=size/F.upem
    for inf,pos in zip(b.glyph_infos,b.glyph_positions):
        ch=txt[inf.cluster]; 
        adv=pos.x_advance*k+track*size
        if ch==' ': wi+=1
        else: out.append((F.glyph(inf.codepoint),x+pos.x_offset*k,adv,wi))
        x+=adv
    return out,x-track*size
def width(txt,size,face='B800',track=-.025): return shape(txt,size,face,track)[1]
def text(c,txt,x,y,size,col,t=9e9,t0=0,t1=None,face='B800',track=-.025,align='l',by='c',st=.014,dur=.52,a=1.,exit='up',tilt=6,wave=None):
    """Kinetic line: each letter (or word) rises from behind the baseline; leaves upward."""
    if t<t0 or (t1 is not None and t>t1+.6): return 0
    gs,w=shape(txt,size,face,track)
    if SEEN is not None: SEEN.add((txt,round(size)))
    if align=='c': x-=w/2
    if align=='r': x-=w
    k=size/1000; p=paint(col,a); settled=t>t0+dur+st*len(gs) and (t1 is None or t<t1) and not wave
    c.save()
    if not settled: c.clipRect(skia.Rect(x-size*.3,y-size*1.02,x+w+size*.3,y+size*.29),skia.ClipOp.kIntersect,True)
    for i,(pa,gx,adv,wi) in enumerate(gs):
        n=i if by=='c' else wi*2.6; dy=0; r=0
        q=outx((t-t0-n*st)/dur)
        if q<=0: continue
        dy=(1-q)*size*1.15; r=(1-q)*tilt
        if t1 is not None and t>t1:
            z=inx((t-t1-n*st*.45)/.34); dy-=z*size*1.35
            if z>=1: continue
        if wave: dy+=wave(i,t)
        c.save(); c.translate(x+gx,y+dy); c.scale(k,k)
        if abs(r)>.05: c.rotate(r)
        c.drawPath(pa,p); c.restore()
    c.restore(); return w
def fit(txt,maxw,face='B800',track=-.025,cap=400): return min(cap,maxw/(width(txt,1000,face,track) or 1)*1000)
SEEN=None  # a set while a script is tried out: each (text, size) drawn
def missing(txt): return {ch for ch in txt if not ch.isspace() and not FACES['B800'].hb.get_nominal_glyph(ord(ch))}
# ---------- logo ----------
def _flat():
    out=[]
    for segs in json.loads((ASSETS/'logo.json').read_text())[1:]:
        P=[]
        for k,v in segs:
            if k=='M': cur=np.array(v); P.append(cur)
            elif k=='L':
                for q in(np.array(v[:2]),np.array(v[2:])):
                    n=max(1,int(np.hypot(*(q-cur))/6)); P+= [cur+(q-cur)*j/n for j in range(1,n+1)]; cur=q
            else:
                a,b,e=(np.array(v[i:i+2]) for i in(0,2,4)); n=max(3,int(np.hypot(*(e-cur))/2.5)+3)
                for j in range(1,n+1):
                    s=j/n; P.append((1-s)**3*cur+3*(1-s)**2*s*a+3*(1-s)*s*s*b+s**3*e)
                cur=e
        out.append(np.array(P)-np.array([257,258.]))   # centred, 397 units tall
    return out
LOGO=_flat()   # body, fin, head, eye
def horse_pts(t,sway=1.,flut=1.):
    R=[]
    for i,P in enumerate(LOGO):
        Q=P.copy()
        if i==1 and flut:
            a=.16*math.sin(t*13)*flut; hx,hy=60,10; d=Q-np.array([hx,hy]); s=1+.10*math.sin(t*13+1)*flut
            Q=np.stack([hx+(d[:,0]*math.cos(a)-d[:,1]*math.sin(a))*s,hy+d[:,0]*math.sin(a)+d[:,1]*math.cos(a)],1)
        if sway:
            y=Q[:,1]; w=.25+.75*np.clip((y+120)/320,0,1); Q[:,0]+=sway*11*w*np.sin(y*.012-t*3.6); Q[:,1]+=sway*3*math.sin(t*3.6)
        R.append(Q)
    return R
def poly(P,closed=True):
    pa=skia.Path(); pa.addPoly([skia.Point(float(a),float(b)) for a,b in P],closed); return pa
def horse(c,x,y,h,t,col,eye=None,sway=1.,flip=False,rot=0,a=1.,blink=0,flut=1.,pop=(1,1,1)):
    k=h/397; c.save(); c.translate(x,y); c.rotate(rot); c.scale(-k if flip else k,k); p=paint(col,a)
    pts=horse_pts(t,sway,flut)
    for i in(0,1,2):
        if pop[i]<=0: continue
        pa=poly(pts[i])
        if i==2 and eye is None: pa.addPath(poly(pts[3][::-1])); pa.setFillType(skia.PathFillType.kEvenOdd)
        if pop[i]!=1: c.save(); m=pts[i].mean(0); c.translate(*m); c.scale(pop[i],pop[i]); c.translate(*-m)
        c.drawPath(pa,p)
        if pop[i]!=1: c.restore()
    if eye is not None:
        m=pts[3].mean(0); c.save(); c.translate(*map(float,m)); c.scale(1,max(.08,1-blink)); c.drawCircle(0,0,8.6,paint(eye,a)); c.restore()
    c.restore(); return pts
def trim(P,a,b):
    Q=np.vstack([P,P[:1]]); d=np.r_[0,np.cumsum(np.hypot(*np.diff(Q,axis=0).T))]; L=d[-1]; a,b=a*L,b*L
    if b<=a: return None
    s=np.r_[a,d[(d>a)&(d<b)],b]; return np.stack([np.interp(s,d,Q[:,0]),np.interp(s,d,Q[:,1])],1)
# ---------- water ----------
SK=skia.RuntimeEffect.MakeForShader("""
uniform float t; uniform float2 r; uniform float3 a; uniform float3 b; uniform float3 d; uniform float ray;
half4 main(float2 p){
 float2 u=p/r.x; float2 q=u;
 q.x+=.22*sin(u.y*2.6+t*.55)+.10*sin(u.y*5.1-t*.8); q.y+=.20*sin(u.x*3.1-t*.42)+.09*sin(u.x*6.3+t*.7);
 float n=.5+.5*sin(q.x*3.2+q.y*2.1+t*.3); float m=.5+.5*sin(q.y*4.0-q.x*2.4-t*.5);
 float3 c=mix(a,b,n*.8*(1.0-.35*u.y)); c=mix(c,d,m*m*.45);
 float k=(u.x-.75+u.y*.42); float g=.5+.5*sin(k*13.0+t*.5+sin(k*5.0-t*.3)*2.0); c+=ray*g*g*float3(.16,.24,.34)*max(0.0,1.0-u.y*.75);
 float z=fract(52.9829189*fract(dot(p,float2(.06711056,.00583715))))-.5; c+=z/160.0;
 return half4(half3(c),1);}""")
rgb=lambda h:[int(h[i:i+2],16)/255 for i in(1,3,5)]
WATER={'blue':(BLUE,'#2A78FF','#0F55D6',.28),'navy':(NAVY,'#0C2E80','#040E2C',.30),'mid':('#0D43B4',BLUE,'#08256B',.5)}
_ws=skia.Surface(W//4,H//4)
def water(c,t,kind='blue',a=1.):
    A,B_,D,ray=WATER[kind]; u=np.array([t,W/4,H/4,*rgb(A),*rgb(B_),*rgb(D),ray],np.float32)
    k=_ws.getCanvas(); p=skia.Paint(); p.setShader(SK.makeShader(skia.Data.MakeWithCopy(u.tobytes()))); k.drawPaint(p)
    im=_ws.makeImageSnapshot(); q=skia.Paint(); q.setAlphaf(a)
    c.drawImageRect(im,skia.Rect(0,0,W//4,H//4),skia.Rect(0,0,W,H),skia.SamplingOptions(skia.CubicResampler.Mitchell()),q)
_rb=np.random.default_rng(5); BUB=[(_rb.random(),_rb.random(),_rb.uniform(4,20),_rb.uniform(.05,.16),_rb.uniform(0,6)) for _ in range(34)]
def bubbles(c,t,col=SKY,a=.5,n=34,burst=0):
    for x,y,r,v,ph in BUB[:n]:
        yy=((y-t*v*(1+burst))%1.15-.07)*H; xx=x*W+18*math.sin(t*1.4+ph); c.drawCircle(xx,yy,r,paint(col,a*.75,2.4)); c.drawCircle(xx-r*.35,yy-r*.35,r*.17,paint(col,a))
def rr(c,x,y,w,h,r,p): c.drawRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(x,y,w,h),r,r),p)
