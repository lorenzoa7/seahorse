"""The music and the effects of the film of the year, made here from sines and noise: no file and no license.

120 BPM, two seconds a bar. The arrangement follows the scenes: it wakes up with the logo, holds its breath for what did
not happen, and comes back for the next year.
"""
import wave

import numpy as np
from scipy.signal import butter,sosfilt,oaconvolve

SR=44100; BAR=2.0; B=.5; S16=.125; R=np.random.default_rng(7)
f=lambda m:440*2**((m-69)/12)
def filt(x,k,fc,o=2): return sosfilt(butter(o,fc,k,fs=SR,output='sos'),x,axis=0)
def track(a,k,fc):  # `filt` for a whole track, one side at a time and in place: a small server has little memory
    for c in(0,1): a[:,c]=filt(a[:,c],k,fc)
    return a
def echo(a,ir):
    for c in(0,1): a[:,c]=oaconvolve(a[:,c],ir[:,c])[:len(a)]
    return a
class Bus:
    def __init__(s,n): s.n=n; s.a=np.zeros((n,2),np.float32)
    def add(s,x,t,g=1,pan=0):
        i=int(t*SR)
        if i<0 or i>=s.n: return
        if x.ndim==1: x=np.stack([x*np.cos((pan+1)*np.pi/4),x*np.sin((pan+1)*np.pi/4)],1)*1.2
        n=min(len(x),s.n-i); s.a[i:i+n]+=g*x[:n]
tt=lambda d:np.arange(int(d*SR))/SR
def env(t,a,d): return np.minimum(t/a,1)*np.exp(-t/d)
def kick():
    t=tt(.38); ph=2*np.pi*(48*t+ (165/34)*(1-np.exp(-34*t))); x=np.sin(ph)*np.exp(-t/.15)*np.minimum(t/.001,1)
    return np.tanh(1.7*x)+.25*filt(R.normal(size=len(t)),'high',3000)*np.exp(-t/.004)
def clap():
    t=tt(.3); n=filt(filt(R.normal(size=len(t)),'high',900),'low',7500); e=sum(np.where(t>=d,np.exp(-(t-d)/.006),0) for d in(0,.011,.022))+np.where(t>=.03,np.exp(-(t-.03)/.075),0)*.8
    return n*e*.55
def hat(d): t=tt(d*5); return filt(R.normal(size=len(t)),'high',8200,4)*np.exp(-t/d)*np.minimum(t/.001,1)
def pluck(m,d=.5,br=9.,K=22):
    t=tt(d+.25); F=f(m); x=0
    for k in range(1,K+1):
        if F*k>15000: break
        x=x+np.sin(2*np.pi*F*k*t+k*.7)/k*np.exp(-t*(2.2+k*br/ (1+F/600)))
    return x*np.minimum(t/.002,1)*np.minimum((t[-1]-t)/.05,1)
def bass(m,d):
    t=tt(d); F=f(m); x=np.sin(2*np.pi*F*t)*.9
    for k in range(2,14): x+=np.sin(2*np.pi*F*k*t)/k*.75*np.exp(-t*(3+k*2.6))
    return np.tanh(1.25*x)*np.minimum(t/.004,1)*np.minimum((d-t)/.02,1).clip(0)
def bell(m,d=1.2):
    t=tt(d); F=f(m); return (np.sin(2*np.pi*F*t+1.6*np.exp(-t/.12)*np.sin(2*np.pi*F*3.0*t))+.3*np.sin(2*np.pi*F*2*t)*np.exp(-t/.2))*env(t,.002,.33)*np.minimum((d-t)/.1,1)
def pad(notes,d,cut):
    t=tt(d+.5); o=np.zeros((len(t),2))
    for m in notes:
        for c,p in((-.09,-.8),(-.03,.5),(.04,-.5),(.1,.8)):
            F=f(m+c); ph=R.random(); x=2*((F*t+ph)%1)-1; o[:,0]+=x*(1-p)/2; o[:,1]+=x*(1+p)/2
    o=filt(o,'low',cut,4); e=np.minimum(t/.12,1)*np.clip((d+.5-t)/.5,0,1); return o*e[:,None]/len(notes)
def noise_sweep(d,f0,f1,up=True):
    t=tt(d); n=R.normal(size=(len(t),2)); out=np.zeros_like(n); M=14; ed=np.geomspace(f0,f1,M)
    for i,fc in enumerate(ed):
        c=i/(M-1)*d; w=np.exp(-((t-c)/(d/M*1.3))**2); out+=filt(n,'band',[fc*.75,min(fc*1.35,20000)])*w[:,None]
    e=(t/d)**2 if up else (1-t/d)**1.5; return out*e[:,None]
CH=[(53,[57,60,64,67]),(55,[59,62,64,67]),(52,[55,59,62,66-2]),(57,[60,64,67,71])]
KICK,CLAP=kick(),clap()
HOOK=[(0,76),(1.5,79),(2,76),(3,74),(4.5,72),(6,74),(7,76), (8,71),(9.5,74),(10,71),(11,67),(12,69),(13.5,72),(14,76),(15,79)]  # in beats over 4 bars
def build(moods):
    """The track, one mood for each bar: intro, full, drive (busier), break (no drums), finale, out."""
    BARS=len(moods); N=int((BARS*BAR+1.)*SR); dr,ba,mu,wet=Bus(N),Bus(N),Bus(N),Bus(N); kicks=[]; at=lambda *k:[b for b in range(BARS) if moods[b] in k]
    fin=at('finale')[0]; end=at('out')[0]; ORD=lambda b:b%4 if b<fin else (b-fin)%4 if b<end else 0; brks=at('break'); last=brks[-2:] if len(brks)>4 else []
    change=[b for b in range(3,BARS) if moods[b]!=moods[b-1]]; fills={b-1 for b in change if moods[b-1] in('full','drive')}|{b for b in range(9,fin,8) if moods[b] in('full','drive')}
    for b in range(BARS):
        t0=b*BAR; root,ch=CH[ORD(b)]; md=moods[b]; full=md in('full','drive','finale'); brk=md=='break'; busy=md=='drive'; intro=md=='intro'; out=md=='out'
        cut=500+b*500 if intro else 900 if brk else 2600 if not out else 1500
        if b>end: pass
        elif b not in fills: mu.add(pad([root-12]+ch,BAR,cut),t0,.16 if not brk else .22)
        else: mu.add(pad([root-12]+ch,BAR*.75,cut),t0,.16)
        fill=b in fills
        if full or b==end:
            for q in range(4):
                if fill and q==3: continue
                dr.add(KICK,t0+q*B,.92); kicks.append(t0+q*B)
                if q%2 and b>=3: dr.add(CLAP,t0+q*B,.62); wet.add(CLAP,t0+q*B,.16)
            if b>=4:
                for s in range(16):
                    if fill and s>=12: continue
                    dr.add(hat(.016 if s%4 else .024),t0+s*S16+(.012 if s%2 else 0),(.17 if s%4==0 else .1+.05*(s%2==0)),.25*(-1)**s)
                    if s%4==2: dr.add(hat(.075),t0+s*S16,.24)
            pat=[(0,0,.22),(3,0,.12),(6,12,.12),(8,0,.2),(10,0,.12),(11,12,.1),(14,7,.12)] if not busy else [(s,(0,0,12,0)[s%4],.1) for s in range(16)]
            for s,iv,d in pat:
                if fill and s>=12: continue
                ba.add(bass(root-12-12*(root>54)+iv,d),t0+s*S16,.52)
        # chord stabs: off-beat, funky
        if full and b>=3:
            for s in ((3,6,10,13) if not busy else (0,3,6,8,11,14)):
                if fill and s>=12: continue
                for i,m in enumerate(ch): x=pluck(m+12*(i<1),.3,7); mu.add(x,t0+s*S16,.085,(-.5,.5,-.2,.3)[i]); wet.add(x,t0+s*S16,.03,(-.5,.5,-.2,.3)[i])
        if brk or intro:
            for q in range(8):
                m=(ch+[ch[1]+12])[[0,2,1,3,4,3,2,1][q]]+12; x=bell(m,1.4); g=.11*(1 if brk else .4+.6*(b*8+q)/16); mu.add(x,t0+q*.25,g,.5*np.sin(q*2+b)); wet.add(x,t0+q*.25,g*.9)
            if brk: ba.add(bass(root-12-12*(root>54),1.7),t0,.34)
        if b in last:
            dr.add(KICK,t0,.6); kicks.append(t0); dr.add(KICK,t0+1.25,.45)
            for s in range(0,16,2): dr.add(hat(.014),t0+s*S16,.09,.2*(-1)**s)
        if busy:
            for s in range(16):
                m=(ch+[ch[0]+12,ch[1]+12])[[0,2,4,3,5,3,4,2][s%8]]+12; x=pluck(m,.22,5); mu.add(x,t0+s*S16,.075,.6*(-1)**s); wet.add(x,t0+s*S16,.05)
    def hook(b0,g,n=4):
        for bt,m in HOOK:
            if bt>=n*4: break
            for v,o in((1,0),(.35,12)): x=bell(m+o,1.); mu.add(x,b0*BAR+bt*B,g*v,.15*(1 if bt%2 else -1)); wet.add(x,b0*BAR+bt*B,g*v*.7)
    b=4
    while b<fin:   # the tune, only where its four chords fit inside one part
        run=[k for k in range(b,min(b+4,fin)) if moods[k] in('full','drive')]
        if len(run)==4: hook(b,.17)
        elif len(run)>=2 and run[:2]==[b,b+1]: hook(b,.17,2)
        b+=4
    hook(fin,.21,min(4,end-fin)); e=end*BAR
    for i,m in enumerate([65,69,72,76,79,84]): x=bell(m,3.2); mu.add(x,e+2+i*.125,.15,(i-2.5)/4); wet.add(x,e+2+i*.125,.17)
    mu.add(pad([41,53,57,60,64,67],3.0,1500),e+2,.2); ba.add(bass(41,2.6),e+2,.42); dr.add(KICK,e+2,.9)
    for b0,L,g in((0,4,.5),(fin-2,4,.42)): wet.add(noise_sweep(L,300,9000),b0*BAR,g*.55); mu.add(noise_sweep(L,300,9000),b0*BAR,g*.4)
    for s in range(8): dr.add(CLAP,fin*BAR-1+s*.125,.12+.05*s)
    for b in [2,*change]:
        if moods[b]!='break': x=hat(.5); dr.add(x,b*BAR,.26,-.2); wet.add(x,b*BAR,.12)
    # sidechain
    sc=np.ones(N); r=tt(.32); duck=1-.62*np.exp(-r/.09)
    for k in kicks: i=int(k*SR); n=min(len(r),N-i); sc[i:i+n]=np.minimum(sc[i:i+n],duck[:n])
    ir_t=tt(1.9); ir=R.normal(size=(len(ir_t),2))*np.exp(-ir_t/.42)[:,None]; ir=filt(filt(ir,'high',350),'low',6500); ir/=np.sqrt((ir**2).sum(0))
    ir=ir.astype(np.float32); sc=sc.astype(np.float32)[:,None]
    mu.a+=echo(wet.a,ir)*np.float32(1.1); del wet
    track(mu.a,'high',140); mu.a*=sc; mu.a*=np.float32(1.7)
    ba.a*=sc; ba.a*=np.float32(.85); m=dr.a; m*=np.float32(.8); m+=ba.a; del ba; track(m,'high',38); m+=mu.a
    return m,ir

def chirp(f0,f1,d,dec): t=tt(d); f_=f0*(f1/f0)**(t/d); return np.sin(2*np.pi*np.cumsum(f_)/SR)*np.exp(-t/dec)*np.minimum(t/.002,1)*np.minimum((d-t)/.01,1)
def nz(d,lo,hi,dec): t=tt(d); return filt(filt(R.normal(size=len(t)),'high',lo),'low',hi)*np.exp(-t/dec)*np.minimum(t/.002,1)
def bubl(d,n,lo=350,hi=1400):
    o=np.zeros(int(d*SR)+SR//4)
    for i in range(n): x=chirp((f0:=R.uniform(lo,hi)),f0*1.9,.07,.03); k=int(R.random()*d*SR); o[k:k+len(x)]+=x*R.uniform(.3,1)
    return o
pent=[72,74,76,79,81,84,86,88]
def effects(events,N):
    b=Bus(N); w=Bus(N)
    for t,k,g in events:
        add=lambda x,a=1.,p=0,rv=0,dt=0:(b.add(x,t+dt,g*a,p),w.add(x,t+dt,g*a*rv,p))
        if k=='tick': add(chirp(2600,1900,.03,.009),.16); add(nz(.03,5000,12000,.006),.12)
        elif k=='pop': add(chirp(420,1150,.09,.035),.30,0,.25)
        elif k=='whoosh': add(noise_sweep(.42,500,5200)*1.,.30,0,.1); add(noise_sweep(.4,5200,700,False),.22,0,.2,.42)
        elif k=='slide': add(noise_sweep(.35,900,3500),.22); add(nz(.08,300,2500,.02),.35,0,.1,.35)
        elif k=='swim': add(noise_sweep(.6,250,1500),.22); add(bubl(.7,14),.10,0,.4)
        elif k=='draw': 
            for i in range(24): x=bell(pent[i%8]+12,.7); b.add(x,t+i*.075,.035*g,.6*np.sin(i)); w.add(x,t+i*.075,.05*g)
        elif k=='fill': add(bubl(1.,46,200,1100),.16,0,.4); add(noise_sweep(.95,200,1600),.22)
        elif k in('boom','hit'): add(chirp(150,42,.7,.24),.55 if k=='boom' else .38); add(nz(.35,500,7000,.05),.35,0,.45)
        elif k=='ding':
            for i,m in enumerate((79,84)): add(bell(m+12,1.1),.13,0,.7,i*.09)
        elif k=='stamp': add(chirp(210,70,.18,.05),.7); add(nz(.12,200,3500,.022),.8,0,.3)
        elif k=='flip': add(nz(.11,1200,9000,.03),.42,0,.12); add(chirp(300,180,.05,.02),.25)
        elif k=='rise': add(chirp(180,720,1.1,2.),.09,0,.3)
        elif k=='fall': add(chirp(620,120,1.2,.8),.12,0,.3)
        elif k=='win':
            for i,m in enumerate((72,76,79,84,88)): add(bell(m,1.2),.15,(i-2)/3,.6,i*.0625)
            add(noise_sweep(1.1,9000,3000,False),.14,0,.4)
        elif k=='crowd':
            n=filt(filt(R.normal(size=(int(2.6*SR),2)),'band',[500,2400]),'low',3200); q=tt(2.6); n=n[:len(q)]*(np.minimum(q/.25,1)*np.exp(-q/1.1)*(1+.35*np.sin(2*np.pi*5.3*q)))[:,None]; add(n,.20,0,.3)
    return b.a,w.a


def write(film, path):
    """The sound of the film, as a WAV file."""
    moods=[s.mood for s in film.scenes for _ in range(s.bars)]; m,ir=build(moods); b,w=effects(film.events,len(m))
    b+=echo(w,ir)*np.float32(.9); del w
    m/=np.abs(m).max(); b*=np.float32(.42); m+=b; del b; m*=np.float32(1.15); np.tanh(m,out=m); n=int(film.total*SR); mix=m[:n]
    mix*=np.clip((film.total-np.arange(n)/SR)/1.2,0,1).astype(np.float32)[:,None]; mix*=np.float32(.95*32767/np.abs(mix).max()); data=mix.astype('<i2')
    with wave.open(str(path),'wb') as f: f.setnchannels(2); f.setsampwidth(2); f.setframerate(SR); f.writeframes(data.tobytes())
