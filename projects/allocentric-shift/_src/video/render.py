"""Render The Allocentric Shift from project footage, fonts and benchmark data."""
from __future__ import annotations

import argparse
import csv
import io
import json
import math
import re
import subprocess
from contextlib import contextmanager
from functools import lru_cache
from pathlib import Path

from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont
import imageio_ffmpeg
import skia as sk
import segno
from PIL import Image

from story import BEATS, CAPTIONS, CHAPTERS, END, FPS, OUTRO

ROOT = Path(__file__).resolve().parent
SRC = ROOT.parent
MEDIA = SRC.parent / 'media'
DATA = SRC / 'src' / 'data'
OUT = ROOT / 'exports'
WORK = SRC / '.astro' / 'film'
FF = imageio_ffmpeg.get_ffmpeg_exe()
WORK.mkdir(exist_ok=True, parents=True)
OUT.mkdir(exist_ok=True)
INK, PALE, GREY, LINE = 0x0b1953, 0xf5f9fb, 0x4b6279, 0xa8becd
BLUE, MINT, SEA = 0x0066bc, 0x69caff, 0x008dec
RUST, AMBER = 0xcb214e, 0xf33661
GREEN, WHITE = 0x008744, 0xffffff
# Fixed rectangles from the 1280 x 720 CECL input mask (paper Fig. 9).
MASK = [(0,0,214,221),(0,671,130,42),(410,0,477,122),(0,514,361,141),
        (1085,495,195,225),(370,655,434,65),(536,531,207,44),(1010,40,270,151),
        (538,498,205,29),(802,668,108,37),(607,626,67,44),(623,501,33,169)]
PI = math.pi
NAMES = ['CLIP','DINOv2','SigLIP2','V-JEPA2']
TIMES = (0,5,10,20)
ROWS = list(csv.DictReader((DATA/'location_probe_cells.csv').read_text().splitlines()))
assert len(ROWS) == 32 and all(float(r['cecl_auroc']) > float(r['baseline_auroc']) for r in ROWS)
PAPER = (DATA/'paper.ts').read_text(encoding='utf8')
CONFIG = (SRC/'src'/'config.ts').read_text(encoding='utf8')
LINKS = [
    ('Project page',re.search(r'PAGE_URL = "([^"]+)"',CONFIG)[1],INK),
    ('GitHub',re.search(r'code: "([^"]+)"',CONFIG)[1],0x005899),
    ('Dataset',re.search(r'dataset: "([^"]+)"',CONFIG)[1],0x064e67),
]
MIRAGE = json.loads((ROOT/'mirage.json').read_text())
SPEED = [json.loads(v) for v in re.findall(r'r2: (\[[0-9., ]+\])', PAPER)]
DOOM = [float(v) for v in re.findall(r'iqm: (0\.\d+)', PAPER)]
SIM = json.loads((ROOT/'similarity.json').read_text())
RANKS = json.loads((ROOT/'rank_changes.json').read_text())
GROUP_MEANS = {k:round(sum(sum(row) for row in v.values())/sum(map(len,v.values())),1)
               for k,v in RANKS.items()}
assert GROUP_MEANS == {'egocentric':-20.7,'teammate':15.6}
assert len(SPEED) == len(DOOM) == 4
LOCATION = [[float(next(r for r in ROWS if r['model']=='siglip2' and
                    r['task']==f'teammate_location_{n}s')[m+'_auroc']) for n in TIMES]
                    for m in ['baseline','cecl']]


def clamp(x):
    return max(0.,min(1.,x))


def ease(x):
    x = clamp(x)
    return x*x*(3-2*x)


def at(t, start, length=.72):
    return ease((t-start)/length)


def lerp(x,y,p):
    return x+(y-x)*p


def blend(a,b,p):
    return tuple(lerp(x,y,p) for x,y in zip(a,b))


def ink(color, opacity=1):
    return color | (round(255*clamp(opacity)) << 24)


def paint(color, width=0, alpha=1):
    p = sk.Paint(Color=ink(color,alpha),AntiAlias=True)
    if width:
        p.setStyle(sk.Paint.kStroke_Style)
        p.setStrokeWidth(width)
        p.setStrokeCap(sk.Paint.kRound_Cap)
        p.setStrokeJoin(sk.Paint.kRound_Join)
    return p


@lru_cache(None)
def face(style):
    folder,family,weight = {'title':('@fontsource-variable','space-grotesk',700),
                            'bold':('@fontsource-variable','inter',705),
                            'body':('@fontsource-variable','inter',545),
                            'mono':('@fontsource','ibm-plex-mono',500)}[style]
    base=SRC/'node_modules'/folder/family/'files'
    file = base/f"{family}-latin-{weight if style=='mono' else 'wght'}-normal.woff2"
    tt = TTFont(file)
    if 'fvar' in tt:
        instantiateVariableFont(tt, {'wght':weight}, inplace=True)
    tt.flavor = None
    b = io.BytesIO()
    tt.save(b)
    return sk.Typeface.MakeFromData(sk.Data.MakeWithCopy(b.getvalue()))


@lru_cache(1024)
def font(style,size):
    f=sk.Font(face(style),size)
    f.setSubpixel(True)
    f.setHinting(sk.FontHinting.kNone)
    f.setEdging(sk.Font.Edging.kAntiAlias)
    return f


class Footage:
    """Keep one source frame in memory. Seek only when the requested shot changes."""
    def __init__(self, filename, w, h, fps, count):
        self.path,self.w,self.h,self.fps,self.count=MEDIA/filename,w,h,fps,count
        self.frame=None
        self.stream=None
        self.idx=-1

    def close(self):
        if self.stream:
            self.stream.stdout.close()
            self.stream.wait()
            self.stream=None

    def get(self,sec):
        idx=min(self.count-1,max(0,int(sec*self.fps)))
        if idx==self.idx and self.frame is not None:
            return self.frame
        if not self.stream or self.idx>idx or idx-self.idx>32:
            self.close()
            self.stream=subprocess.Popen([FF,'-loglevel','quiet','-ss',f'{idx/self.fps:.6f}',
                '-i',str(self.path),'-an','-threads','2','-pix_fmt','bgra','-f','rawvideo','pipe:1'],
                stdout=subprocess.PIPE)
            self.idx=idx-1
        while self.idx<idx:
            raw=self.stream.stdout.read(4*self.w*self.h)
            self.idx+=1
        assert len(raw)==4*self.w*self.h, (self.path,idx)
        self.frame=sk.Image.frombytes(raw,(self.w,self.h),sk.ColorType.kBGRA_8888_ColorType,sk.AlphaType.kOpaque_AlphaType)
        return self.frame


CS=Footage('ten-views.mp4',3200,720,24,336)
VD=Footage('vizdoom.mp4',1184,320,10,115)


class Film:
    def __init__(self,square):
        self.sq=square
        self.w=1080 if square else 1920
        self.h=1080
        self.mid=self.w/2
        self.surface=sk.Surface(self.w,self.h)
        self.c=self.surface.getCanvas()
        self.c.translate(self.mid,0)
        self.background=self.make_background()

    def make_background(self):
        self.c.clear(ink(PALE))
        p=sk.Paint()
        p.setShader(sk.GradientShader.MakeRadial((0,450),self.w*.74,[ink(0xffffff),ink(0xeff6ff)]))
        self.c.drawPaint(p)
        for i in range(-960,961,48):
            for j in range(0,1081,48):
                strength=clamp((abs(i)/self.mid-.18)*1.1)
                self.dot(i,j,1.6,0x7da2b0,alpha=.26*strength)
        return self.surface.makeImageSnapshot()

    @contextmanager
    def layer(self,a=1,dx=0,dy=0,scale=1):
        c=self.c
        if a<.999:
            c.saveLayerAlpha(None,round(255*clamp(a)))
        else:
            c.save()
        c.translate(dx,dy)
        c.scale(scale,scale)
        try:
            yield
        finally:
            c.restore()

    def txt(self,s,x,y,size,color=INK,style='body',a=1,anchor=.5,limit=None):
        if a<=0:
            return
        f=font(style,size)
        w=f.measureText(s)
        if limit and w>limit:
            f=font(style,size*limit/w)
            w=f.measureText(s)
        self.c.drawString(s,x-w*anchor,y+f.getMetrics().fCapHeight/2,f,paint(color,alpha=a))

    def path(self,pts,color,width=0,a=1,dash=None,closed=False):
        if a<=0:
            return
        p=sk.Path()
        p.moveTo(*pts[0])
        for pt in pts[1:]:
            p.lineTo(*pt)
        if closed:
            p.close()
        q=paint(color,width,a)
        if dash:
            q.setPathEffect(sk.DashPathEffect.Make([9,10],dash))
        self.c.drawPath(p,q)

    def dot(self,x,y,r,color,width=0,alpha=1):
        if r>0:
            self.c.drawCircle(x,y,r,paint(color,width,alpha))

    def box(self,x,y,w,h,color,r=0,width=0,a=1):
        if w>0 and h>0:
            self.c.drawRoundRect(sk.Rect.MakeXYWH(x-w/2,y-h/2,w,h),r,r,paint(color,width,a))

    def arrow(self,x1,y1,x2,y2,color,a=1,width=4,head=15):
        if math.hypot(x1-x2,y1-y2)<head:
            return
        self.path([(x1,y1),(x2,y2)],color,width,a)
        theta=math.atan2(y1-y2,x1-x2)
        for d in [-.62,.62]:
            self.path([(x2+head*math.cos(theta+d),y2+head*math.sin(theta+d)),(x2,y2)],color,width,a)

    def rich(self,s,y,size,maxw,style='body',accent=BLUE,a=1):
        parts=s.split('*')
        def styles(i):
            return 'bold' if i%2 and style=='body' else style
        def width():
            return sum(font(styles(i),size).measureText(v) for i,v in enumerate(parts))
        size=min(size,size*maxw/max(1,width()))
        x=-width()/2
        for i,v in enumerate(parts):
            self.txt(v,x,y,size,accent if i%2 else INK,styles(i),a,0)
            x+=font(styles(i),size).measureText(v)

    def caption(self,t):
        for (start,s),end in zip(CAPTIONS,BEATS[1:]):
            if start <= t < end:
                a=at(t,start,.31)*(1-at(t,end-.21,.21) if end!=END else 1)
                lines=s.split(' / ') if self.sq else [s.replace(' / ',' ')]
                for i,line in enumerate(lines):
                    self.rich(line,890+60*(i-(len(lines)-1)/2)+15*(1-a),
                              48 if self.sq else 53,self.w*.891,a=a)
                return

    def tile(self,img,i,rect,accent=BLUE,a=1,film=0,uncrop=0,mask=0):
        x,y,w,h=rect
        if w<3 or a<=0:
            return
        ix,iy=i%5*640,i//5*360
        # Crop HUD elements for the conceptual close-ups.
        l,b,r,d=blend((110,63,633,317),(0,0,640,360),uncrop)
        sw=min(r-l,(d-b)*w/h)
        sh=sw*h/w
        region=sk.Rect.MakeXYWH(ix+(l+r-sw)/2,iy+(b+d-sh)/2,sw,sh)
        dst=sk.Rect.MakeXYWH(x-w/2,y-h/2,w,h)
        self.c.drawImageRect(img,region,dst,sk.SamplingOptions(sk.FilterMode.kLinear),
                             sk.Paint(Alphaf=a))
        if mask:
            for j,(u,v,p,q) in enumerate(MASK):
                mx=x-w/2+w*(u+p/2)/1280
                my=y-h/2+h*(v+q/2)/720
                k=at(mask,j*.033,.59)
                self.box(mx,my,w*p/1280,h*q*k/720,0x000000,a=k)
                self.box(mx,my,w*p/1280,h*q/720,SEA,width=4,a=math.sin(PI*k))
        if film:
            film*=a
            for k in [-1,1]:
                yy=y+k*(h/2-9)
                self.box(x,yy,w,18,0x071022,a=film)
                for j in range(14):
                    self.box(x+w*((j+.5)/14-.5),yy,8,9,WHITE,1,a=film)
        self.box(x,y,w,h,accent,width=5,a=a)

    def marker(self,x,y,angle,color,t,pulse=1):
        with self.layer(dx=x,dy=y):
            self.c.save()
            self.c.scale(1,.66)
            self.c.rotate(angle)
            grad=sk.GradientShader.MakeLinear([(0,0),(140,0)],[ink(color,.85),ink(color,0)])
            p=sk.Path()
            p.moveTo(0,0)
            p.lineTo(146,-76)
            p.lineTo(146,76)
            p.close()
            self.c.drawPath(p,sk.Paint(Shader=grad,AntiAlias=True))
            self.c.restore()
            self.dot(0,0,22,WHITE)
            self.dot(0,0,20,INK,3)
            self.dot(0,0,14,color)
            k=(t*.72)%1
            self.dot(0,0,24+26*k,color,3,pulse*(1-k))

    def world(self,t,x,y,scale,opacity=1,unknown=0,glow=0):
        """Orthographic cutaway. Coordinates are illustrative, never predicted tracks."""
        if opacity<=0:
            return
        with self.layer(opacity,x,y,scale):
            # Project the floor, walls, parapets and stairs from common world coordinates.
            yaw=.4*(at(t,77.25,4.9)-.5) if t>=77 else 0
            co,si=math.cos(yaw),math.sin(yaw)
            def project(u,v,z=0):
                dx,dy=u-v,u+v-10
                return (dx*co-dy*si)*35,(dy*co+dx*si)*19-z*31

            def slab(u,v,w,h,z,base=0,top=0xfafcfd,edge=0x6e879a):
                roof=[project(i,j,z) for i,j in [(u,v),(u+w,v),(u+w,v+h),(u,v+h)]]
                for k,col in [(1,0x9fb5c6),(2,0xc3d4de)]:
                    p,q=roof[k:k+2]
                    height=(z-base)*31
                    pts=[p,q,(q[0],q[1]+height),(p[0],p[1]+height)]
                    self.path(pts,col,closed=True)
                    self.path(pts,edge,1.8,closed=True)
                self.path(roof,top,closed=True)
                self.path(roof,edge,2,closed=True)

            slab(0,0,10,10,0,-.46,0xe1ebf1)
            for j in range(1,10):
                self.path([project(j,0),project(j,10)],LINE,1,.75)
                self.path([project(0,j),project(10,j)],LINE,1,.75)
            if glow>0:
                for u,v,col,delay in [(6.85,1.35,SEA,0),(7.4,6,AMBER,.35)]:
                    a=glow*(.56+.28*math.sin(t*3+delay*7))
                    pts=[project(i,j) for i,j in [(u,v),(u+2.35,v),(u+2.35,v+2.5),(u,v+2.5)]]
                    self.path(pts,col,a=a,closed=True)
                    self.path(pts,INK,2,a,closed=True)
            for block in [(0,0,3,.5,1.42), (0,.5,.5,3.5,1.42),(4.2,0,3.8,.55,1.42),
                          (9.5,0,.5,3,1.42), (1.7,1.9,1.35,1.5,.9),(3.05,1.9,1,1,.58),
                          (5.4,1.8,.6,3.2,1.53),(.1,5,2.4,.6,1.04),(3.3,4.4,2.1,.6,1.53),
                          (3.3,5,.6,2.4,1.53),(7.5,4.7,2.5,.6,1.12)]:
                slab(*block)
            for i in range(5):
                slab(5.7,6+i*.37,1.35,.37,.13*(5-i))
            for u,v in [(6.7,8.1),(7.45,8.1),(6.7,8.85)]:
                slab(u,v,.75,.75,.72,top=0xffebd1,edge=0x997455)
            slab(6.7,8.1,.75,.75,1.44,.72,0xffebd1,0x997455)
            for pos in [(0,8.2,.45,1.8,.5),(0,9.6,2,.4,.5),(4.3,9.6,1.7,.4,.5),
                        (9.55,7.7,.45,2.3,.5),(8.75,9.6,.8,.4,.5)]:
                slab(*pos)
            self.path([project(.5,9),project(1.75,9),project(1.75,7.15)],BLUE,3,1,t*18)
            # The viewer rounds a corner as the last map comes back into view.
            travel=at(t,77.67,3.8)
            self.marker(*project(1.75,7.15-1.08*travel),-50+18*math.sin(t*1.65),SEA,t)
            px,py=project(7.85,2.55)
            if unknown<1:
                with self.layer(1-unknown):
                    self.marker(px,py,151+15*math.sin(t*1.45),SEA,t+.46)
                    self.marker(*project(8.5,7),-122+21*math.sin(t),AMBER,t+.95,.45)
            if unknown:
                self.dot(px,py,35,WHITE,alpha=unknown)
                self.dot(px,py,35,BLUE,4,unknown)
                self.txt('?',px,py,47,BLUE,'title',unknown)

    def opening(self,t,poster=False):
        intro=1-at(t,3.26,.42)
        single=at(t,3.46,.97)-at(t,8.64,.94)
        twin=at(t,8.64,.94)
        grid=at(t,13.53,1.02)
        freeze=at(t,18.45,.76)
        sq=self.sq
        if intro:
            self.txt('ICLR 2027',0,102,31,BLUE,'mono',intro)
            self.rich('The Allocentric *Shift*',215-(1-intro)*40,96 if sq else 124,self.w*.87,'title',a=intro)
            if sq:
                self.txt('Multi-Ego Contrastive Perceptual Alignment',0,318,39,GREY,'body',intro)
                self.txt('from Coordinated Behavior',0,370,39,GREY,'body',intro)
            else:
                self.txt('Multi-Ego Contrastive Perceptual Alignment from Coordinated Behavior',
                         0,347,44,GREY,'body',intro,limit=self.w*.86)
        img=CS.get(1.05+t*.475)
        if sq:
            base=(0,625,.82)
            mx,my,scale=blend(blend(base,(0,330,.855),single),(0,330,.855),twin)
            a0=(-288,752,378,194)
            b0=(288,752,378,194)
            one=(0,654,542,254)
            both=(-234,627,426,205)
            other=(234,627,426,205)
        else:
            base=(0,705,1.08)
            mx,my,scale=blend(blend(base,(405,460,1.15),single),(0,462,1.07),twin)
            a0=(-605,652,468,249)
            b0=(605,652,468,249)
            one=(-426,434,774,408)
            both=(-610,425,494,267)
            other=(610,425,494,267)
        a=blend(blend(a0,one,single),both,twin)
        b=blend(blend(b0,(b0[0]+112,b0[1],b0[2]*.75,b0[3]*.75),single),other,twin)
        if poster:
            self.c.save()
            self.c.translate(0,110)
        if grid<1:
            self.world(t,mx,my+grid*35,scale*(1-grid*.22),1-grid,single)
            for j,(xx,yy,ww,hh) in enumerate([a,b]):
                end=(mx+(-189 if j==0 else 185.5)*scale,my+(-20.9 if not j else 7.6)*scale)
                start=(xx,yy-hh/2) if sq else (xx+ww/2*(1 if j==0 else -1), yy)
                self.path([start,end],BLUE,2.6,(1-grid)*(1-single),t*-25-.01)
                self.dot(*blend(start,end,(t*.7)%1),6,BLUE,alpha=(1-grid)*(1-single))
        if grid>0 and freeze<1:
            op=at(grid,.6,.4)*(1-at(freeze,0,.35))
            if not sq:
                self.rich('*X-EGO-CS Dataset*     /     273 hours     /     101 matches     /     8 maps',757,39,1500,'title',a=op)
            else:
                self.rich('*X-EGO-CS Dataset*   /   273 hours   /   101 matches   /   8 maps',770,36,973,'title',a=op)
            for j,(name,col) in enumerate([('Team A',BLUE),('Team B',RUST)]):
                if sq:
                    self.txt(name,(-1 if not j else 1)*192,161,33,col,'bold',op)
                else:
                    self.txt(name,-795,306+j*255,33,col,'bold',op)
        for i in [2,3,4,5,6,8,9,7,1,0]:
            if i>1 and grid==0:
                continue
            g=self.grid_tile(i)
            if i<2:
                rect=blend([a,b][i],g,grid)
                show=(1-single if i==1 else 1)
            else:
                rect=blend((g[0]*.82,g[1],g[2]*.74,g[3]*.74),g,grid)
                show=at(grid,.49,.51)
            if i in (0,1,7):
                rect=blend(rect,self.method_tile([0,1,7].index(i)),freeze)
            else:
                show*=1-at(freeze,0,.5)
            self.tile(img,i,rect,BLUE if i<5 else RUST,show,film=freeze if i in (0,1,7) else 0)
            if i<2:
                lab='Self' if not i else 'Teammate'
                self.txt(lab,rect[0],rect[1]+rect[3]/2+43,34,BLUE,'bold',show*clamp(1-4*grid)*(max(intro,at(twin,.5,.5)) if sq else 1))
        if poster:
            self.c.restore()
            self.rich('What can *one egocentric observation* reveal about a team?',175,65,1660,'title')

    def grid_tile(self,i):
        if self.sq:
            return (192*(-1 if i<5 else 1),247+107*(i%5),339,95)
        return (-564+313*(i%5),306+(i//5)*255,295,172)

    def method_tile(self,i):
        return (-321,245+i*204,266,142) if self.sq else (-618,232+i*215,351,152)

    def method(self,t):
        sq=self.sq
        show=at(t,19.16,.57)
        align=at(t,23.85,1.56)
        repel=at(t,28.85,1.15)
        test=at(t,33.58,1.13)
        expand=at(t,38.59,1.06)
        if t>=19.21:
            img=CS.get(10.175+(t-19.21)*.24 if t<34.15 else 2.2+min(4.958,(t-34.15)*.88))
        if show>0 and test<1:
            self.rich('Cross-Ego Contrastive Learning  *(CECL)*',81,39 if sq else 44,
                      self.w*.84,'title',a=show*(1-at(test,0,.4)))
        xx=184 if sq else 341
        ex=-85 if sq else -182
        top,bot=194,716
        span=57 if sq else 102
        if test<1 and show>0:
            fac=show*(1-at(test,0,.4))
            self.txt('Encoder',ex,151,27 if sq else 33,INK,'bold',fac)
            self.txt('Embeddings',xx+(99 if sq else 132),151,27 if sq else 33,INK,'bold',fac)
            for radius in [116,202,285]:
                self.dot(xx+(88 if sq else 127),450,radius*(.74 if sq else 1),LINE,1.7,.38*fac)
            for j in range(3):
                x,y,w,h=self.method_tile(j)
                self.arrow(x+w/2+9,y,ex-span-10,y,GREY,fac,3,10)
            pts=[(ex-span,top),(ex+span,top+52),(ex+span,bot-52),(ex-span,bot)]
            self.path(pts,0xd9eff2,a=fac,closed=True)
            self.path(pts,INK,4,fac,closed=True)
            for i in range(3):
                for j in range(5-i):
                    x,y=ex+(i-1)*span*.63,450+(j-(4-i)/2)*78
                    if i<2:
                        for k in range(2):
                            if (j==0 and k==0) or (j==4-i and k==1):
                                continue
                            self.path([(x,y),(x+span*.63,y+(k-.5)*78)],BLUE,2,.61*fac)
                    pulse=(.5+.5*math.sin(6*t-i*1.62-j*.42))**4
                    self.dot(x,y,7+pulse*6,BLUE,alpha=fac*(.55+.45*pulse))
        for i,idx in enumerate([0,1,7]):
            x,y,w,h=self.method_tile(i)
            color=BLUE if i<2 else RUST
            if i==0:
                final=(0,283,528,297) if sq else (-440,431,736,414)
                st=(0,427,848,477) if sq else (0,427,1008,567)
                x,y,w,h=blend((x,y,w,h),blend(st,final,expand),test)
            a=1 if not i else 1-at(t,33.38,.55)
            if t>=19.21:
                self.tile(img,idx,(x,y,w,h),color,a,film=1-test,uncrop=test,mask=at(t,35.16,1.22))
            if show*a>0:
                label=['Player A','Teammate B','Opponent C'][i]
                self.txt(label,x,y+h/2+(29 if sq else 26),27 if sq else 29,color,'bold',show*a*(1-at(test,0,.3)))
                if i==0:
                    self.txt('5-second egocentric clip',x,y+h/2+44,33,BLUE,'bold',at(test,.8,.2)*(1-at(expand,0,.25) if sq else 1))
            if test==1:
                continue
            a=at(t,19.62+i*.29,.42)*(1-at(test,0,.35))
            sx=xx+[0,170,35][i]*(.83 if sq else 1.45)
            sy=[277,448,616][i]
            tx=xx+([44,115,166][i] if sq else [73,159,300][i])
            ty=[359,389,590][i]
            k=align if i<2 else repel
            px,py=blend((sx,sy),(tx,ty),k)
            px+=6*math.sin(t*1.91+i*1.89)
            py+=7*math.cos(t*1.59+i*.97)
            if a>0:
                # Each moving signal terminates in the representation diagram.
                p0=(ex+span+10,[296,450,605][i])
                self.path([p0,(px,py)],color,2.6,a*(1-align*.66)*.68,-t*48)
                # Feature clouds split and contract with the colored training examples.
                for j in range(72):
                    theta=j*2.39996+t*(.25+.17*math.sin(j))
                    r=(38+48*((j*11)%72)/72)*(1+.12*math.cos(j+t*3))
                    u=px+math.cos(theta)*r*(.94 if sq else 1.29)
                    v=py+math.sin(theta)*r*.72
                    self.dot(u,v,2+j%3*.63,color,alpha=a*(.22+.17*math.sin(j+t*2)))
                for j in range(3):
                    u=(t*.61+j/3)%1
                    self.dot(*blend(p0,(px,py),u),6,color,alpha=a*math.sin(PI*u))
                if k:
                    self.path([(sx,sy),(px,py)],color,3.2,a*.55*(1-at(k,.5,.5)),t*14)
                    self.dot(sx,sy,7,color,alpha=a*.75*(1-k))
                if i==1 and align:
                    self.path([(px,py),(xx+(44 if sq else 73),359)],GREEN,10,align*a)
                    self.feature(*first,BLUE,'A',a)
                if i==0:
                    first=(px,py)
                self.feature(*blend(p0,(px,py),a),color,['A','B','C'][i],a)
        if test<1 and align>0:
            a=at(align,.65,.35)*(1-at(test,0,.35))
            self.txt('Same instant',xx+(76 if sq else 114),276,30,GREEN,'bold',a)
            self.txt('Other team',xx+lerp(35*(.83 if sq else 1.45),166 if sq else 300,repel),
                     lerp(616,590,repel)+64,28,RUST,'bold',a)
            if repel>0:
                x,y=blend((xx+(115 if sq else 159),389),(xx-40,486),repel)
                self.path([blend((xx+(115 if sq else 159),389),(x,y),.22),(x,y)],RUST,3,repel*a,-t*34)
                self.feature(x,y,GREY,'B',repel*a)
                self.txt('Earlier',x,y+64,27,GREY,'bold',repel*a)
        if expand>.55:
            expand=at(expand,.55,.45)
            if sq:
                self.arrow(0,448,0,490,INK,expand,4,16)
            else:
                self.arrow(-27,450,61,450,INK,expand,4,17)
            self.world(t,0 if sq else 460,659 if sq else 450,(.675 if sq else 1.07)*(.84+.16*expand),
                       expand,glow=at(t,39.53,.72))
            if expand>.96:
                q=(t-39.6)%.92/.92
                x,y=blend((0,448),(0,487),q) if sq else blend((-27,450),(60,450),q)
                self.dot(x,y,8,BLUE,alpha=math.sin(q*PI))
            if not sq:
                self.txt('Example regions',460,711,33,BLUE,'bold',expand)

    def feature(self,x,y,col,tag,a):
        self.dot(x,y,36,col,alpha=.13*a)
        self.dot(x,y,27,col,alpha=a)
        self.txt(tag,x,y,29,WHITE,'bold',a)

    def lines(self,t):
        sq=self.sq
        x0,x1=(-353,158) if sq else (-618,333)
        x=lambda h:lerp(x0,x1,h/20)
        y=lambda v:708-(v-.6)*2190
        self.txt('SigLIP2  ·  Teammate location  ·  Macro-AUROC',0,152,38 if sq else 43,INK,'title',limit=self.w*.87)
        self.path([(x0,219),(x0,708),(x1+13,708)],GREY,3)
        for n in (.6,.65,.7,.75,.8):
            self.txt(f'{n:.2f}',x0-24,y(n),31,GREY,'mono',anchor=1)
            self.path([(x0-9,y(n)),(x0,y(n))],GREY,3)
        for h in TIMES:
            self.txt('Now' if h==0 else f'+{h} s',x(h),755,31,GREY,'mono')
            self.path([(x(h),708),(x(h),718)],GREY,3)
        for j,(series,col,name) in enumerate(zip(LOCATION,[GREY,BLUE],['Baseline','CECL'])):
            p=clamp((t-44.68+(1-j)*.18)/2.74)*20
            pts=list(zip(map(x,TIMES),map(y,series)))
            for k,(u,v) in enumerate(pts):
                if p<TIMES[k]:
                    continue
                if k<3:
                    f=clamp((p-TIMES[k])/(TIMES[k+1]-TIMES[k]))
                    new=blend((u,v),pts[k+1],f)
                    self.path([(u,v),new],col,8 if j else 6)
                    if f<1:
                        self.dot(*new,12,col)
                self.dot(u,v,14,WHITE)
                self.dot(u,v,10,col,0 if j else 5)
            a=at(t,47.28,.37)
            self.txt(name,x1+42,y(series[-1])+(-22 if j else 31),38 if sq else 45,
                     col,'title',a,0)
            self.txt(f'{series[-1]:.3f}',x1+(42 if sq else 258),y(series[-1])+
                     ((17 if j else 72) if sq else (-22 if j else 31)),33 if sq else 42,col,'mono',a,0)
            if p==20:
                wave=(t-47.4)%1.55/1.55
                self.dot(x1,y(series[-1]),15+22*wave,col,3,.7*math.sin(wave*PI))

    def matrix(self,t):
        sq=self.sq
        sw=at(t,56.16,.8)
        mat=1-at(t,56.15,.48)
        lab=-449 if sq else -741
        top=334
        ys=[top+i*108 for i in range(4)]
        if mat>0:
            self.txt('Other   /   Location gain  ·  AUROC × 100',0,159,42 if sq else 47,INK,'title',mat,limit=self.w*.88)
            for j,title in enumerate(['Teammates','Opponents']):
                x=(-93+374*j) if sq else (-214+674*j)
                self.txt(title,x,231,34 if sq else 39,INK,'bold',mat)
                for k,h in enumerate(TIMES):
                    u=x+(k-1.5)*(82 if sq else 138)
                    self.txt('Now' if not h else f'{h}s',u,281,27 if sq else 31,GREY,'mono',mat)
                    for i,v in enumerate(ys):
                        a=at(t,50.48+(4*j+k)*.27+i*.075,.28)
                        task=('teammate' if not j else 'enemy')+f'_location_{h}s'
                        model=['clip','dinov2','siglip2','vjepa2'][i]
                        delta=100*float(next(r['delta_auroc'] for r in ROWS
                                           if r['task']==task and r['model']==model))
                        fill=at(t,52.95+k*.11+j*.44+i*.08,.67)
                        width=77 if sq else 133
                        self.dot(u,v+12,23,LINE,2,mat*(1-a))
                        self.dot(u,v+12,25*a,GREEN,alpha=mat*(1-fill))
                        self.path([(u-11*a,v+12),(u-3*a,v+20*a),(u+12*a,v+3*a)],WHITE,5,a*mat*(1-fill))
                        col=sk.ColorSetRGB(*[round(z) for z in blend((231,244,252),(6,89,146),delta/12.1)])
                        self.box(u,v+12,width*fill,98*fill,col & 0xffffff,a=mat)
                        self.txt(f'{delta:.1f}',u,v+12,29 if sq else 38,WHITE if delta>=8 else INK,
                                 'title',mat*at(fill,.54,.46))
            self.rich('*32 / 32*    scores improved',762,42,990,'title',a=mat*at(t,52.8,.45))
        for i,v in enumerate(ys):
            self.txt(NAMES[i],lab,v+12,34 if sq else 40,INK,'bold',anchor=0)
        if sw>0:
            self.txt('Self   /   Speed prediction  ·  R²',0,161,44 if sq else 51,INK,'title',sw)
            x0,x1=(-227,410) if sq else (-403,650)
            def pos(z):
                return lerp(x0,x1,(z-.3)/.4)
            self.dot(-191,236,12,GREY,5,sw)
            self.txt('Baseline',-160,236,33,GREY,'bold',sw,0)
            self.dot(85,236,13,BLUE,alpha=sw)
            self.txt('CECL',114,236,33,BLUE,'bold',sw,0)
            self.path([(x0,719),(x1,719)],GREY,3,sw)
            for n in [.3,.4,.5,.6,.7]:
                self.path([(pos(n),719),(pos(n),731)],GREY,3,sw)
                self.txt(f'{n:.1f}',pos(n),764,30,GREY,'mono',sw)
            for i,(v,(before,after)) in enumerate(zip(ys,SPEED)):
                a=at(t,56.94+i*.45,1.09)
                v+=12
                px=pos(lerp(before,after,a))
                self.arrow(pos(before)-18,v,px+23,v,BLUE,a,5,12)
                self.dot(pos(before),v,14,GREY,5,sw)
                self.txt(f'{before:.3f}',pos(before)+25,v,28 if sq else 36,GREY,'mono',sw,0)
                self.dot(px,v,14,BLUE,alpha=a)
                wave=clamp((t-58.2-i*.57)/1.14)
                self.dot(px,v,16+24*wave,BLUE,3,a*math.sin(wave*PI))
                self.txt(f'{after:.3f}',px-26,v,28 if sq else 36,BLUE,'mono',a,1)

    def doom(self,t):
        sq=self.sq
        shift=at(t,67.34,.91)
        img=VD.get(max(0,t-62.46)*.74)
        if sq:
            first=[(-218,353,431,324),(218,353,431,324),(0,664,262,262)]
            second=[(-311,268,309,233),(10,268,309,233),(294,268,233,233)]
        else:
            first=[(-544,419,566,426),(52,419,566,426),(585,419,426,426)]
            second=[(-618,317,395,298),(-208,317,395,298),(-412,631,297,297)]
        for j,(label,region) in enumerate(zip(['Agent 1','Agent 2','Paths for reference'],
                  [(0,0,426,320),(427,0,426,320),(858,0,320,320)])):
            x,y,w,h=blend(first[j],second[j],shift)
            self.c.drawImageRect(img,sk.Rect.MakeXYWH(*region),sk.Rect.MakeXYWH(x-w/2,y-h/2,w,h),
                                 sk.SamplingOptions(sk.FilterMode.kLinear))
            self.box(x,y,w,h,INK,width=3)
            if not sq or j!=2:
                self.txt(label,x,y+h/2+46,33,INK,'bold',1-at(shift,0,.22))
        if shift>.82:
            shift=at(shift,.82,.18)
            lift=at(t,72.36,.95)
            mid=0 if sq else 441
            base=738 if sq else 696
            span=243 if sq else 438
            self.txt('ViZDoom  ·  Normalized return',mid,451 if sq else 188,38 if sq else 44,INK,'title',shift)
            x=mid-161*lift
            self.txt('5M training frames',x,base+46,33,INK,'bold',shift)
            self.path([(x-226,base),(x+226,base)],GREY,3,shift)
            for k,(lab,col) in enumerate(zip(['MAPPO','+ CECL'],[GREY,BLUE])):
                val=DOOM[k]
                p=at(t,67.81+k*.36,.76)
                xx=x+(-101 if k==0 else 101)
                height=val*span*p
                self.box(xx,base-height/2,179,height,col,a=shift)
                self.txt(f'{val:.3f}',xx,base-height-34,39,col,'title',p)
                self.txt(lab,xx,base-44,30,WHITE,'bold',p*at(height,62,30))
            if lift:
                center=mid+209
                y=base-span*.55
                self.txt(f'+{DOOM[1]-DOOM[0]:.3f}',center,y-28+20*(1-lift),
                         60 if sq else 70,GREEN,'title',lift)
                self.txt('at the same budget',center,y+43,30 if sq else 34,INK,'body',lift)
                self.arrow(x+220,base-span*DOOM[0],x+220,base-span*DOOM[1],GREEN,lift,5,16)

    def close(self,t):
        sq=self.sq
        self.rich('The Allocentric *Shift*',145,64 if sq else 74,self.w*.83,'title')
        exit_map=at(t,OUTRO-.64,.7)
        if exit_map<1:
            with self.layer(1-exit_map,0,-60*exit_map):
                self.conclusion(t)
        if t>OUTRO-.32:
            self.credits(t)

    def conclusion(self,t):
        sq=self.sq
        zoom=at(t,200,4.3)
        self.txt('Self vs. other',0,224,39,BLUE,'bold')
        self.world(t-122.5,0,475 if sq else 528,(.869 if sq else 1.10)+.065*zoom,glow=at(t,200.5,.87))
        for i, (word,sub,col) in enumerate([('Other','Location AUROC',GREEN),('Self','Speed R²',RUST)]):
            s=i*2-1
            x=-(245 if sq else 655)*s
            y=720 if sq else 436
            a=at(t,200.62+.53*i,.66)
            with self.layer(a,x,y+23*(1-a)):
                self.txt(word,0,-48,41 if sq else 50,INK,'title')
                self.txt(sub,-24,15,32 if sq else 36,col,'bold')
                self.txt('32 of 32 tests' if i==0 else '4 of 4 encoders',0,65,30 if sq else 34,GREY,'body')
                dx=146 if i==0 else 81
                phase=math.sin((t-200.6)*3.5)*4
                self.arrow(dx,15-s*17+phase,dx,15+s*17+phase,col,width=6,head=17)

    @staticmethod
    @lru_cache(6)
    def qr_image(link,color,unit):
        # Four clear modules on all sides, intact timing marks and high-contrast eyes.
        matrix=segno.make(link,error='m',version=4,micro=False,boost_error=False).matrix
        n=len(matrix)
        size=(n+8)*unit
        sheet=sk.Surface(size,size)
        c=sheet.getCanvas()
        c.clear(ink(WHITE))
        c.translate(unit*4,unit*4)
        eyes=[(0,0),(n-7,0),(0,n-7)]
        dark=paint(0x081839)
        for y,row in enumerate(matrix):
            for x,bit in enumerate(row):
                if bit and not any(i<=x<i+7 and j<=y<j+7 for i,j in eyes):
                    rect=sk.Rect.MakeXYWH(x*unit,y*unit,unit,unit)
                    c.drawRoundRect(rect,.24*unit,.24*unit,dark)
        for x,y in eyes:
            for d,tint,r in [(0,color,1.45),(1,WHITE,.72),(2,color,.58)]:
                w=(7-2*d)*unit
                rect=sk.Rect.MakeXYWH((x+d)*unit,(y+d)*unit,w,w)
                c.drawRoundRect(rect,r*unit,r*unit,paint(tint))
        return sheet.makeImageSnapshot()

    def credits(self,t):
        sq=self.sq
        a=at(t,OUTRO-.32,.58)
        self.txt('Yunzhe Wang    ·    Soham Hans    ·    Volkan Ustun',0,252+18*(1-a),
                 39 if sq else 45,INK,'bold',a,limit=self.w*.864)
        self.txt('University of Southern California',0,338,37 if sq else 40,GREY,'body',a)
        spacing=313 if sq else 536
        for i,(name,link,color) in enumerate(LINKS):
            p=at(t,OUTRO-.03+i*.155,.47)
            if p<=0:
                continue
            x=spacing*(i-1)
            y=round((620 if sq else 608)+43*(1-p))
            img=self.qr_image(link,color,7 if sq else 10)
            side=img.width()
            self.c.drawImage(img,x-side//2,y-side//2,sk.SamplingOptions(),sk.Paint(Alphaf=p))
            self.box(x,y,side+1,side+1,color,2,2,p*.26)
            self.txt(name,x,y+side/2+54,37 if sq else 43,color,'title',p)
        self.txt('ICLR 2027',0,939,31,BLUE,'mono',at(t,OUTRO+.8,.53))

    def motivation(self,t):
        # A drill rendered from the same moving world coordinates in three cameras.
        sq=self.sq
        k=at(t,3.8,1.45)
        sync=at(t,4.75,1.14)
        clock=20+t
        p=16*math.sin(t*.26)
        z=math.sin(t*.61)
        ball=(p,9*z)
        team=[(-31+7*math.sin(t*.45),-14+6*z),
              (-9+9*math.sin(t*.43),18-4*z),(28-6*math.cos(t*.64),-12-6*z)]
        opp=[(10+8*math.cos(t*.68),7*z+1),(-2+p*.55,-9+4*math.cos(t)),
             (27+5*math.cos(t*.53),10+6*math.sin(t*.51))]
        mid=lerp(425,313 if sq else 300,k)
        scale=lerp(9 if sq else 12.3,6.8 if sq else 7.25,k)
        with self.layer(1,0,mid,scale):
            self.box(0,0,100,56,0xe1f3ed,2)
            for j in range(6):
                self.box(-45+j*16.65,0,8.33,55,0xd1ebe4)
            self.box(0,0,100,56,0x5b8c91,2,.32)
            self.path([(0,-28),(0,28)],0x5b8c91,.29)
            self.dot(0,0,8,0x5b8c91,.29)
            for s in [-1,1]:
                self.box(s*43,0,14,29,0x5b8c91,width=.3)
                self.box(s*51.6,0,3.2,12,INK,width=.47)
                self.box(s*47,0,6,14,0x5b8c91,width=.27)
            for i,(x,y) in enumerate(team):
                theta=math.atan2(ball[1]-y,ball[0]-x)
                f=at(t,.1+.82*i,.62)
                with self.layer(dx=x,dy=y):
                    self.c.rotate(math.degrees(theta))
                    self.path([(0,0),(17,-10),(17,10)],SEA,a=.21*f,closed=True)
                    self.path([(17,-10),(0,0),(17,10)],BLUE,.26,f)
                self.dot(x,y,2.45,WHITE)
                self.dot(x,y,2.12,BLUE)
                self.txt('ABC'[i],x,y,2.6,WHITE,'bold')
                phase=(t*.75-i*.13)%1
                self.dot(x,y,2.4+2.6*phase,BLUE,.24,(1-phase)*f)
            for x,y in opp:
                self.dot(x,y,1.8,WHITE)
                self.dot(x,y,1.53,RUST)
            self.dot(*ball,1.18,INK)
            self.dot(*ball,.8,WHITE)
        if k>0:
            # Pinhole projection of pitch, players and ball from each player's position.
            for i,(cx,cy) in enumerate(team):
                x=(i-1)*(311 if sq else 493)
                y=lerp(759,641 if sq else 651,k)
                w=290 if sq else 460
                h=w*.53
                a=at(k,i*.1,.75)
                self.path([(cx*scale,mid+cy*scale),(x,y-h/2)],BLUE,2.6,a*.63,-t*35)
                self.dot(*blend((cx*scale,mid+cy*scale),(x,y-h/2),(t*.72)%1),6,BLUE,alpha=a)
                with self.layer(a,x,y,w/400):
                    self.c.save()
                    self.c.clipRect(sk.Rect.MakeXYWH(-200,-106,400,212))
                    self.box(0,0,400,212,0xcbeafb)
                    self.box(0,41,400,134,0x9adbc7)
                    angle=math.atan2(ball[1]-cy,ball[0]-cx)+.32*math.sin(.91*t+i)
                    co,si=math.cos(angle),math.sin(angle)
                    def project(x,y,height=0):
                        depth=(x-cx)*co+(y-cy)*si
                        side=-(x-cx)*si+(y-cy)*co
                        return side*240/max(.1,depth),-26+(3.5-height)*240/max(.1,depth),depth
                    for v in range(-25,30,5):
                        pts=[r[:2] for j in range(-50,51,2) if (r:=project(j,v))[2]>1]
                        if len(pts)>1:
                            self.path(pts,WHITE,1.8,.32)
                    for j in [-50,0,50]:
                        pts=[r[:2] for v in range(-28,29) if (r:=project(j,v))[2]>1]
                        if len(pts)>1:
                            self.path(pts,WHITE,3.5,.94)
                    shapes=[(*project(*v),j) for j,v in enumerate(team+opp+[ball])]
                    for u,v,d,j in sorted(shapes,key=lambda r:-r[2]):
                        if d<2 or abs(u)>280:
                            continue
                        s=240/d
                        if j==6:
                            self.dot(u,v-s*.42,.42*s,WHITE)
                            self.dot(u,v-s*.42,.42*s,INK,1.9)
                            continue
                        with self.layer(dx=u,dy=v,scale=s):
                            col=BLUE if j<3 else RUST
                            swing=.38*math.sin(8*t+j*1.3)
                            for side in [-1,1]:
                                self.path([(side*.18,-1.48),(side*(.42+swing),-.04)],INK,.38)
                                self.path([(side*.46,-2.6),(side*(.8-swing*.5),-1.63)],INK,.27)
                            self.box(0,-2.02,1.16,1.67,col,.24)
                            self.dot(0,-3.52,.49,INK)
                    self.c.restore()
                    self.box(0,0,400,212,INK,width=4)
                    self.box(-159,-73,56,44,INK,6)
                    self.txt('ABC'[i],-159,-73,29,WHITE,'bold')
                    self.dot(166,-74,9,RUST,alpha=.68+.3*math.sin(t*6))
            if sync:
                self.box(0,64,410,56,WHITE,8,a=sync)
                self.txt(f'00:{int(clock):02d}.{int(clock%1*100):02d}   ×   3',0,63,40,BLUE,'mono',sync)
                for i in range(3):
                    x=(i-1)*(311 if sq else 493)
                    self.box(x,787 if not sq else 750,290 if sq else 460,6,LINE,2,a=sync)
                    u=x+((clock/4)%1-.5)*(290 if sq else 460)
                    self.dot(u,787 if not sq else 750,9,BLUE,alpha=sync)

    def street(self,t):
        """A single moving street scene leads into the self-supervised objective."""
        sq=self.sq
        k=at(t,4.33,1.45)
        y0=lerp(439,455,k)
        scale=lerp(.91 if sq else 1.15,.962 if sq else 1.245,k)
        with self.layer(dx=0,dy=y0,scale=scale):
            self.box(0,0,1030,538,0xc9e3e4,32)
            self.box(0,0,1030,208,0x617b91)
            for x in range(-480,489,76):
                self.box(x,0,43,5,0xe9f4f1,2)
            for sign in [-1,1]:
                self.box(0,sign*94,1030,4,0xf6fbff)
                self.box(0,sign*145,1030,72,0xeaf3f6)
                for i in range(-7,8):
                    self.box(i*72,sign*145,2,72,LINE)
                for i in (-416,-245,245,416):
                    self.box(i,sign*226,126,71,0x9ab5c7,6)
                    self.box(i-4,sign*226-6,126,71,0xf4fafe,6)
                    self.box(i-4,sign*226-6,126,71,INK,6,2)
                    for k1 in [-1,0,1]:
                        self.box(i+24*k1,sign*226-6,18,32,0xbed7ea,2)
                for x in (-124,-51,51,124):
                    self.dot(x+5,226*sign+8,25,0x83bcba)
                    self.dot(x,226*sign,25,0x3db285)
                    self.dot(x-5,226*sign-5,15,0x67c89e)
            for j in range(-4,5):
                self.box(0,j*20,74,10,WHITE,2,a=.7)
            agents=[(-415+41*t,145,BLUE),(420-29*t,-145,BLUE),
                    (-455+56*t,49,0x124b79),(422-56*t,-49,0x124b79)]
            for i,(x,y,col) in enumerate(agents):
                s=1 if i%2==0 else -1
                with self.layer(dx=x,dy=y):
                    self.c.scale(s,s)
                    ray=at(t,.15+.37*i,.5)
                    length=lerp(145,104,k)+math.sin(t*2+i)*9
                    self.path([(0,0),(length,-40),(length,40)],SEA,a=ray*.34,closed=True)
                    self.path([(length,-40),(0,0),(length,40)],BLUE,2.8,ray)
                    if i<2:
                        for j in [-1,1]:
                            self.box(0,22*j,40,9,INK,4)
                        self.box(0,0,54,39,WHITE,9)
                        self.box(0,0,54,39,INK,9,3)
                        self.box(-5,0,26,26,0xffc880,4)
                        self.box(19,0,9,24,BLUE,3)
                    else:
                        self.box(0,0,109,56,WHITE,15)
                        self.box(0,0,109,56,INK,15,3)
                        self.box(0,0,75,48,col,9)
                        self.box(-3,0,43,49,0xaddbf3,4)
                        for j in [-1,1]:
                            self.box(47,j*15,6,13,0xfdb451,3)
                            self.box(-49,j*15,6,13,RUST,3)
                        self.dot(0,0,11,INK)
                        self.dot(0,0,7,WHITE)
                        self.dot(0,0,4,BLUE)
                    self.dot(0,0,39+(t*.66+i*.27)%1*42,BLUE,2.5,ray*(1-(t*.66+i*.27)%1))
        if k<1:
            self.txt('Delivery robots',0,117 if sq else 75,42,BLUE,'title',1-k)
            self.txt('Self-driving cars',0,753 if sq else 781,42,INK,'title',1-k)
        if k:
            self.rich('Four cameras, *no action labels*',104 if sq else 65,47,
                      900 if sq else 1380,'title',BLUE,k)

    def reference(self,t):
        # The observation stays visible while the team map expands beyond it.
        a=at(t,4.44,1.27)
        sq=self.sq
        img=CS.get(1.05+(8.75+(t-10)*(.52 if t<9.55 else 1))*.475)
        x,y,w,h=blend((0,483,831 if sq else 1010,453 if sq else 500),
                      (0,241,466,238) if sq else (-443,466,701,387),a)
        self.tile(img,0,(x,y,w,h),BLUE)
        self.txt('Egocentric',x,lerp(145,65 if sq else 159,a),lerp(66,44 if sq else 58,a),BLUE,'title')
        if a:
            mx=0 if sq else 437
            my=635 if sq else 470
            self.world(t,mx,my,(.79 if sq else 1.08)*(.76+.24*a),a,1-at(t,5.82,1.2))
            self.txt('Allocentric',mx,419 if sq else 159,44 if sq else 58,INK,'title',a)
            if not sq:
                self.arrow(-60,456,35,456,INK,a,5,18)
            # A red marker beside the crates illustrates an external landmark.
            s=.79 if sq else 1.08
            p=at(t,5.85,1.1)
            phase=(t*.61)%1
            u,v=mx+52.5*s,my+104.5*s
            self.dot(u,v,(30+26*phase)*s,RUST,4,(1-phase)*p)
            self.path([(u-9*s,v+12*s),(mx-28*s,my+97*s)],RUST,4,p,-t*28)
            if p:
                self.txt('Beside the crates',mx+(-290 if sq else 0),my+(127 if sq else 282),
                         33 if sq else 40,RUST,'bold',p)

    def pairs(self,t):
        sq=self.sq
        step=56 if sq else 63
        ox= -step*4 + (-154 if sq else -265)
        oy=479-step*4
        lx=332 if sq else 461
        self.rich('Which clips form a *positive pair?*',97,55 if sq else 62,self.w*.88,'title')
        # Nine clips, three per group. Clip order is identical on the two axes.
        active=min(8,int(max(0,t-.8)*.96))
        for i in range(9):
            x,y=ox+i*step,oy+i*step
            a=at(t,.04+i*.056,.48)
            c=[BLUE,RUST,BLUE][i//3]
            self.txt(str(i+1),x,oy-step*.96,29,c,'mono',a)
            self.txt(str(i+1),ox-step*.96,y,29,c,'mono',a)
            for j in range(9):
                u=ox+step*j
                b=at(t,.15+i*.037+j*.041,.52)
                diag=i==j
                pos=i//3==j//3
                col=GREY if diag else GREEN if pos else RUST
                hi=i==active
                self.box(u,y,(step-5)*b,(step-5)*b,col,6,a=(.1 if diag else .94 if hi else .22 if pos else .12)*b)
                if diag:
                    self.path([(u-9,y+9),(u+9,y-9)],GREY,3,b)
                else:
                    self.path([(u-10,y),(u+10,y)],WHITE if hi else col,4,b)
                    if pos:
                        self.path([(u,y-10),(u,y+10)],WHITE if hi else col,4,b)
        for j in range(3):
            p=at(t,.48+j*.24,.56)
            self.box(ox+(3*j+1)*step,oy+(3*j+1)*step,3*step,3*step,GREEN,6,3,p)
        # Trace a row from the anchor to its positives and negatives.
        y=oy+step*active
        self.box(ox+step*4,y,9*step+10,step+4,INK,7,3,at(t,.77,.56))
        for j,(num,lab,col) in enumerate([('1–3','Team A, now',BLUE),('4–6','Team B, now',RUST),
                                          ('7–9','Team A, earlier',BLUE)]):
            v=248+j*73
            a=at(t,.44+j*.39,.56)
            self.txt(num,lx-(177 if sq else 241),v,32 if sq else 38,col,'bold',a,0)
            self.txt(lab,lx-(98 if sq else 129),v,31 if sq else 40,INK,'body',a,0)
        for i,(symbol,lab,col) in enumerate([('+1','Positive',GREEN),('-1','Negative',RUST),('/','Skip self-pair',GREY)]):
            v=528+76*i
            b=at(t,1.84+i*.48,.58)
            x=lx-(150 if sq else 207)
            self.box(x,v,67,54,col,8,a=b)
            self.txt(symbol,x,v,31,WHITE,'mono',b)
            self.txt(lab,x+57,v,32 if sq else 40,col,'bold',b,0)

    def adapt(self,t):
        sq=self.sq
        self.rich('From *SigLIP* to CECL',88,60 if sq else 71,990,'title')
        self.txt('Sigmoid Loss for Language Image Pre-Training',0,170,35 if sq else 41,GREY,'body',limit=self.w*.92)
        self.txt('Zhai et al., 2023',0,226,32 if sq else 37,GREY,'body')
        w=277 if sq else 371
        dx=278 if sq else 408
        for i,lab in enumerate(['SigLIP','CECL']):
            y=381+264*i
            a=at(t,.04+1.71*i,.76)
            with self.layer(a,0,35*(1-a)):
                self.txt(lab,0,y-48,39 if sq else 47,BLUE,'title')
                reach=(dx-w/2-18)
                self.path([(-reach,y+17),(reach,y+17)],BLUE,4,a,-t*31)
                for j in range(3):
                    p=(t*.46+j/3)%1
                    self.dot(lerp(-reach,reach,p),y+17,7,BLUE,alpha=math.sin(p*PI))
                if i==0:
                    self.box(-dx,y,w,157,0xcde7f9,8)
                    self.dot(-dx+.25*w,y-33,25,0xfcc65a)
                    self.path([(-dx-.49*w,y+73),(-dx-.16*w,y-50),(-dx+.26*w,y+73)],0x3e83a2,closed=True)
                    self.path([(-dx-.22*w,y+73),(-dx+.16*w,y-16),(-dx+.49*w,y+73)],0x175478,closed=True)
                    self.box(dx,y,w,157,WHITE,8)
                    self.box(dx,y,w,157,LINE,8,3)
                    self.txt('“mountains',dx,y-28,36,INK,'body')
                    self.txt('at sunrise”',dx,y+24,36,INK,'body')
                else:
                    frame=CS.get(4+max(0,t)*.89)
                    for j in range(2):
                        self.tile(frame,j,((j*2-1)*dx,y,w,157),film=1)
                for j in range(2):
                    self.txt([['Image','Text'],['Clip from A','Clip from B']][i][j],(j*2-1)*dx,y+120,34,INK,'bold')

    @staticmethod
    @lru_cache(12)
    def typeset(name,width):
        # Supersample MathJax glyphs before drawing to keep subscripts crisp on phones.
        file=WORK/f'cecl-{name}.png'
        if not file.exists() or (ROOT/'equations.mjs').stat().st_mtime>file.stat().st_mtime:
            subprocess.run(['node',str(ROOT/'equations.mjs')],check=True)
        im=Image.open(file).convert('RGBA')
        im=im.resize((width,round(width*im.height/im.width)),Image.Resampling.LANCZOS)
        data=io.BytesIO()
        im.save(data,format='PNG')
        return sk.Image.MakeFromEncoded(sk.Data.MakeWithCopy(data.getvalue()))

    def equation(self,t):
        sq=self.sq
        self.rich('Our *multi-ego* objective',85,57 if sq else 65,1010,'title')
        def glyph(name,x,y,w,a):
            if a>0:
                im=self.typeset(name,w)
                self.c.drawImage(im,round(x-im.width()/2),round(y-im.height()/2+20*(1-a)),
                                 sk.SamplingOptions(),sk.Paint(Alphaf=a))
        glyph('score',0,220,547 if sq else 650,at(t,-.24,.69))
        self.txt('Learned scale and bias   ·   Unit embeddings',0,320,
                 33 if sq else 38,GREY,'body',at(t,.68,.64))
        a=at(t,1.47,.86)
        glyph('loss',0,490,953 if sq else 1120,a)
        hl=at(t,2.46,1)-at(t,4.83,.73)
        self.box((401 if sq else 472),537,67 if sq else 83,6,BLUE,3,a=hl)
        for j,(name,col,label) in enumerate([('pos',GREEN,'Synchronized teammates'),('neg',RUST,'Other distinct clips')]):
            x=(j*2-1)*(243 if sq else 328)
            p=at(t,4.34+j*1.44,.65)
            glyph(name,x,682,188 if sq else 213,p)
            self.txt(label,x,767,32 if sq else 39,col,'bold',p)
            q=clamp((t-4.74-j*1.44)/1.69)
            self.box(x,725,(165 if sq else 205)*q,5,col,3,a=p)
        if t>7.15:
            p=at(t,7.15,.53)
            self.box(0,319,1012,70,WHITE,10,a=p)
            self.txt('N clips   ·   No diagonal pairs',0,319,36,INK,'body',p)

    def test_clip(self,t):
        sq=self.sq
        self.rich('One *egocentric observation*',88,51 if sq else 61,955,'title')
        w,h=(812,457) if sq else (946,532)
        x,y=0,416
        img=CS.get(2.2+clamp((t+.33)/5)*4.96)
        self.tile(img,0,(x,y,w,h),BLUE,uncrop=1,mask=at(t,.68,.88))
        self.txt('5-second clip   ·   Game interface masked',0,y+h/2+67,
                 36 if sq else 41,GREY,'bold',at(t,.75,.57))
        self.box(0,y+h/2+16,w,7,LINE,3)
        p=clamp((t+.27)/4.79)
        self.box(-w*(1-p)/2,y+h/2+16,w*p,7,BLUE,3)
        self.dot(w*(p-.5),y+h/2+16,10,BLUE)

    def benchmark(self,t):
        sq=self.sq
        self.rich('*33 tasks* from game logs',86,57 if sq else 71,987,'title')
        counts=[12,7,5,9]
        colors=[BLUE,0x00805f,RUST,0x7056ac]
        span=907 if sq else 1334
        left=-span/2
        u=left
        for j,head in enumerate(['Target','Example','Prediction type']):
            self.txt(head,[left,-68 if sq else -107,-left][j],331,
                     30 if sq else 35,GREY,'bold',anchor=j/2)
        for i,(name,n,col,ex,form) in enumerate(zip(
            ['Self','Teammate','Opponent','Global'],counts,colors,
            ['Speed','Regions','Alive count','Round winner'],
            ['Regression','Multi-label','Multiclass','Binary'])):
            a=at(t,.03+i*.46,.55)
            w=span*n/33
            self.box(u+w*a/2,214,w*a-4,77,col,6)
            self.txt(str(n),u+w/2,214,43,WHITE,'title',a)
            u+=w
            y=414+i*106
            size=36 if sq else 43
            self.txt(name,left,y,size,col,'bold',a,0)
            self.txt(ex,-68 if sq else -107,y,size,INK,'body',a)
            self.txt(form,-left,y,size,INK,'bold',a,1)
            for j in range(n):
                p=at(t,.21+i*.5+j*.078,.44)
                self.box(left+11+j*21,y+42,16*p,7,col,3,a=a)

    @staticmethod
    @lru_cache(1)
    def region_shapes():
        paths=[]
        for contours in [*MIRAGE['shapes'],MIRAGE['lanes']]:
            p=sk.Path()
            p.setFillType(sk.PathFillType.kEvenOdd)
            for contour in contours:
                p.moveTo(*contour[0])
                for pt in contour[1:]:
                    p.lineTo(*pt)
                p.close()
            paths.append(p)
        return paths

    def regions(self,t):
        sq=self.sq
        self.rich('*Mirage*   ·   23 regions',82,55 if sq else 65,995,'title')
        x,y=(-155,476) if sq else (-345,452)
        scale=(2.49 if sq else 2.65)*(.952+.048*at(t,-.16,2.51))
        tracks=MIRAGE['tracks']
        obs=tracks[0][-1][2]
        team=sorted({r[-1][2] for r in tracks[1:]})
        assert [MIRAGE['names'][i] for i in [obs]+team]==['Underpass','BombsiteA','BombsiteB']
        palette=[0xbad5ec,0xd4e5f4,0xa4c4df,0xc4e2e7,0xb4ced7,0xc8d5ef]
        def pos(u,v):
            return x+(u-162.5)*scale,y+(v-191)*scale
        with self.layer(dx=x,dy=y,scale=scale):
            self.c.translate(-162.5,-191)
            for j,p in enumerate(self.region_shapes()[:-1]):
                self.c.drawPath(p,paint(palette[j%6]))
                self.c.drawPath(p,paint(0x577693,.72))
            self.c.drawPath(self.region_shapes()[-1],paint(0xffffff,0,.4))
            self.c.drawPath(self.region_shapes()[-1],paint(0x467290,.32,.56))
            for j,k in enumerate([obs]+team):
                c=BLUE if j==0 else 0x00765a
                a=at(t,1.83+j*.37,.49)
                self.c.drawPath(self.region_shapes()[k],paint(c,0,.84*a))
                self.c.drawPath(self.region_shapes()[k],paint(c,1.85,a))
        for i,tr in enumerate(tracks):
            c=0x084fb5 if not i else 0x007558
            f=clamp((t+.26)/2.36)*(len(tr)-1)
            j=min(len(tr)-2,int(f))
            u,v=pos(*blend(tr[j][:2],tr[j+1][:2],f-j))
            path=[pos(*p[:2]) for p in tr[:j+1]]+[(u,v)]
            self.path(path,WHITE,8,.84)
            self.path(path,c,4.3,.95)
            wave=(.78*t+i*.19)%1
            self.dot(u,v,18+32*wave,c,2.8,.78*(1-wave))
            self.dot(u,v,16.5,INK)
            self.dot(u,v,14.6,WHITE)
            self.dot(u,v,9.6,c)
        for i,(letter,u,v) in enumerate([('A',172,257),('B',50,114)]):
            a=at(t,2.23+i*.37,.41)
            self.txt(letter,*pos(u,v),38 if sq else 45,WHITE,'title',a)
        mid=333 if sq else 460
        for i,(label,lines,c,form) in enumerate([
             ('Self',['Underpass'],BLUE,'Multiclass'),
             ('Teammates',['Bombsite A','Bombsite B'],0x007558,'Multi-label')]):
            a=at(t,.11+i*.74,.5)
            top=239+i*277
            self.txt(label,mid,top,40 if sq else 52,INK,'title',a)
            self.txt(form,mid,top+54,31 if sq else 39,GREY,'body',a)
            for j,s in enumerate(lines):
                b=at(t,1.83+(i+j)*.37,.46)
                self.dot(mid-(113 if sq else 149),top+123+j*62,10,c,alpha=b)
                self.txt(s,mid+16,top+123+j*62+15*(1-b),34 if sq else 44,c,'bold',b)
        self.txt('Regions estimated from game logs',x,793,27 if sq else 31,GREY,'body')

    def horizons(self,q):
        sq=self.sq
        self.rich('Prediction *horizons*',126,56 if sq else 66,995,'title')
        left,right=(-394,431) if sq else (-654,692)
        def pos(h):
            return lerp(left,right,(h+5)/25)
        self.path([(left,393),(right,393)],LINE,5)
        p=at(q,.01,2.8)
        self.box(lerp(left,right,p/2),393,(right-left)*p,6,BLUE,3)
        self.dot(lerp(left,right,p),393,13,BLUE)
        self.box(pos(-2.5),393,pos(0)-left,29,BLUE,5,a=.38)
        self.txt('5 s clip',pos(-2.5),455,34,BLUE,'bold')
        for i,(h,label) in enumerate([(-2.5,'Now'),(5,'+5 s'),(10,'+10 s'),(20,'+20 s')]):
            a=at(q,.15+.55*i,.47)
            x=pos(h)
            self.path([(x,316),(x,393)],BLUE,3,a)
            self.dot(x,393,11,BLUE,alpha=a)
            self.txt(label,x,279,37 if sq else 45,BLUE,'title',a)
        for i,(lab,desc) in enumerate([('Locations','Now, +5 s, +10 s, +20 s'),
                                      ('Events','Within 5, 10 or 20 s'),('Outcomes','End of round')]):
            a=at(q,.45+i*.56,.54)
            self.txt(lab,left,558+i*90,35 if sq else 43,INK,'bold',a,0)
            self.txt(desc,right,558+i*90,36 if sq else 41,GREY,'body',a,1)

    def ablation(self,t):
        # SigLIP2, converged probes, held-out Mirage matches (paper Table 4a).
        sq=self.sq
        self.rich('Other players’ locations  ·  *AUROC*',111,50 if sq else 61,self.w*.9,'title')
        self.txt('SigLIP2   /   9 held-out matches',0,183,36 if sq else 40,GREY,'body')
        l,r=(-465,426) if sq else (-744,678)
        def x(v):
            return lerp(l+(346 if sq else 494),r-125,(v-.68)/.06)
        base=.694
        self.path([(x(base),245),(x(base),670)],GREY,2.8,.76,-t*13)
        sets=[('Unadapted',base,-.5,GREY),('Same clip',.700,.97,BLUE),
              ('Different rounds',.723,5.31,BLUE),('Same moment',.735,10.18,GREEN)]
        for j,(lab,val,start,c) in enumerate(sets):
            y=289+j*113
            b=at(t,start,.65)
            if b<=0:
                continue
            a=at(t,start+.3,1.52)
            self.txt(lab,l,y,35 if sq else 43,INK,'bold',b,0,335 if sq else 477)
            u=x(lerp(base,val,a))
            self.box((x(base)+u)/2,y,abs(x(base)-u),14,c,7,a=b*.6)
            self.dot(u,y,14,c,alpha=b)
            pulse=((t-start)*.57)%1
            self.dot(u,y,15+21*pulse,c,3,(1-pulse)*b*(1-at(t,start+4.5,.45)))
            self.txt(f'{val:.3f}',r+32,y,38 if sq else 46,c,'mono',a,1)
        for i,line in enumerate(['Two augmentations of one clip','Two defenders at the same phase in separate rounds',
                                 'Same team, same round, same time']):
            a=at(t,5*i+.21,.58)*(1-at(t,5*i+4.52,.44))
            self.txt(line,0,758,36 if sq else 40,BLUE,'bold',a,limit=self.w*.87)

    def controls(self,t,move=False):
        sq=self.sq
        # Figure 5, +5 second enemy forecast with disjoint target regions.
        if move:
            rows=[('Dust2   /   SigLIP2',.0295),('Inferno   /   SigLIP2',.0138),
                  ('Mirage   /   DINOv3',.0278),('Mirage   /   SigLIP2',.0879),('Mirage   /   V-JEPA2',.0858)]
            self.rich('Opponents in *new regions*',112,57 if sq else 67,self.w*.86,'title')
            self.txt('5-second forecast   /   change in macro-F1',0,202,36 if sq else 44,GREY,'body')
            left=-452 if sq else -710
            width=288 if sq else 609
            x=-56 if sq else -118
            for j,(label,v) in enumerate(rows):
                a=at(t,.31+j*.48,1.18)
                y=305+99*j
                self.txt(label,left,y,34 if sq else 42,INK,'body',anchor=0)
                self.box(x+width*.5,y,width,9,LINE,5,a=.37)
                w=width*a*v/.09
                self.box(x+w*.5,y,w,16,GREEN,7)
                self.dot(x+w,y,14,GREEN,alpha=a)
                self.txt(f'+{v:.4f}',-left,y,37 if sq else 46,GREEN,'mono',a,1)
            return
        self.rich('*Self vs. other*   /   Matched targets',125,52 if sq else 62,self.w*.88,'title')
        self.txt('Same clips   ·   Same 23 regions   ·   AUROC',0,209,37 if sq else 44,GREY,'body')
        u=1 if sq else 1.47
        for x,lab,c in [(-108,'Baseline',GREY),(134,'CECL',BLUE),(360,'Change',INK)]:
            self.txt(lab,x*u,327,34 if sq else 39,c,'bold')
        for j,(name,b,c) in enumerate([('Self',.934,.932),('Teammate',.653,.708),('Opponent',.642,.695)]):
            y=429+125*j
            a=at(t,.41+j*1.28,1.02)
            self.txt(name,-466*u,y,38 if sq else 47,INK,'bold',anchor=0)
            self.txt(f'{b:.3f}',-108*u,y,42 if sq else 52,GREY,'mono')
            self.arrow(-22*u,y,47*u,y,BLUE,a,4,14)
            self.txt(f'{c:.3f}',134*u,y,42 if sq else 52,BLUE,'mono',a)
            tint=GREEN if j else GREY
            self.box(360*u,y,192*u,75,tint,9,a=.1*a)
            self.txt(f'{(c-b)*a:+.3f}',360*u,y,42 if sq else 52,tint,'mono',a)

    def distance(self,t,offset=False):
        sq=self.sq
        self.rich('Teammate *embedding similarity*',102,54 if sq else 66,self.w*.9,'title')
        self.txt('AUROC vs. clips matched on side and round phase',0,179,
                 35 if sq else 41,GREY,'body',limit=self.w*.88)
        l,r=(-355,405) if sq else (-640,675)
        xpos=lambda v:lerp(l,r,v/(42 if offset else 3320))
        ypos=lambda v:646-(v-.30)*532
        edges=SIM['distance_edges']
        xs=SIM['dt'] if offset else [(a+b)/2 for a,b in zip(edges,edges[1:])]
        if not offset:
            x=xpos(1500)
            self.box((x+r)*.5,460,r-x,371,BLUE,a=.07*at(t,1.7,.85))
        self.path([(l,269),(l,646),(r,646)],GREY,2.6)
        for v in [.3,.5,.7,.9]:
            y=ypos(v)
            self.txt(f'{v:.1f}',l-25,y,31,GREY,'mono',anchor=1)
            self.path([(l,y),(r,y)],GREY,2,.64 if v==.5 else .18,dash=10 if v==.5 else None)
        for v in ([0,9,18,27,36,42] if offset else [0,750,1500,2250,3000]):
            self.txt(str(v),xpos(v),686,30,GREY,'mono')
        self.txt('Time offset in seconds   /   distance > 1,500 units' if offset else
                 'Distance between teammates (game units)',0,760,36 if sq else 41,INK,'bold',limit=self.w*.89)
        for j,(key,c,lab) in enumerate([('B',GREY,'Baseline'),('C',BLUE,'CECL')]):
            v,low,high=SIM[key+'_full_'+('dt_far' if offset else 'dist')]
            p=clamp((t-.42-.43*j)/3.74)
            line=[(xpos(x),ypos(y)) for x,y in zip(xs,v)]
            band=[(xpos(x),ypos(y)) for x,y in zip(xs,low)]+[(xpos(x),ypos(y)) for x,y in zip(xs,high)][::-1]
            with self.layer():
                self.c.clipRect(sk.Rect.MakeXYWH(l-16,232,16+(r-l+20)*p,429))
                self.path(band,c,a=.19,closed=True)
                self.path(line,c,7)
                for x,y in line:
                    self.dot(x,y,10,WHITE)
                    self.dot(x,y,7,c)
            x=l+50+j*212
            self.dot(x,241,10,c)
            self.txt(lab,x+22,241,31,c,'bold',anchor=0)
        a=at(t,2.86,.81)
        if offset:
            u=xpos(27)
            self.path([(u,644),(u,ypos(.502))],INK,3,a,-t*12)
            self.dot(u,ypos(.502),19+4*math.sin(5*t),BLUE,4,a)
            self.txt('Chance at ~27 s',xpos(28),352,35,BLUE,'bold',a)
        else:
            x=xpos(2370)
            self.txt('Over 1,500 units',x,314,32 if sq else 38,INK,'bold',a)
            self.txt('0.41 to 0.70',x,361,40 if sq else 50,BLUE,'title',a)


    def timing(self,t):
        sq=self.sq
        self.rich('Does *synchronization* matter?',100,54 if sq else 63,self.w*.9,'title')
        self.txt('Same teammates   /   matched group sizes',0,185,36 if sq else 42,GREY,'body')
        left=-433 if sq else -680
        span=555 if sq else 878
        for j,(lab,val,col) in enumerate([('10–20 seconds apart',.709,GREY),('Same moment',.734,BLUE)]):
            y=289+j*257
            a=at(t,.12+j*1.23,.81)
            self.txt(lab,left,y,36 if sq else 41,col,'bold',a,0)
            for k in [0,1]:
                v=y+78+k*59
                self.txt(['A','B'][k],left+19,v,31,INK,'bold',a)
                l=left+68
                self.box(l+span/2,v,span,36,0xdce9f2,6,a=a)
                for i in range(13):
                    self.box(l+span*(i+.5)/13,v,3,16,LINE,1,a=a)
                q=at(t,.34+j*1.23,1.24)
                x=l+span*(.29+(.39*k if j==0 else .17*(1-q)*k)+.021*max(t,0))
                self.box(x,v,span*.17*q,38,col,5,a=a)
            self.txt(f'{val:.3f}',-left,y+78,53 if sq else 65,col,'title',at(t,.78+j*1.37,.76),1)
            self.txt('AUROC',-left,y+142,31 if sq else 37,GREY,'body',a,1)

    def language(self,t):
        sq=self.sq
        self.rich('Language *concept drift*',93,58 if sq else 71,self.w*.86,'title')
        self.txt('SigLIP2    /    frozen text encoder',0,175,36 if sq else 44,GREY,'body')
        split=at(t,9.27,1.05)
        if split<1:
            self.tile(CS.get(2.2+max(0,t)*.91),0,(0,365-83*split,501,276),a=1-split,uncrop=1,mask=1-split)
            self.txt('Example prompts',0,553,34,INK,'bold',1-split)
        # The prompts are examples from Appendix J, not individual rank estimates.
        # Both data labels refer to whole concept groups, adjusted for their initial rank.
        left=-446 if sq else -723
        for j,(key,c,lab) in enumerate([('egocentric',RUST,'Self'),('teammate',BLUE,'Teammate')]):
            p=at(t,.56+.81*j,.65)
            y=lerp(638+100*j,268+258*j,split)
            self.txt(lab,left,y,35 if sq else 43,c,'bold',p,0)
            x=left+(233 if sq else 318)
            second=at(t,4.73+.22*j,.84)
            for k,text in enumerate([['this video shows “I am running”','this video shows “teammates nearby”'][j],
                                     ['gameplay showing quick movement','gameplay showing teammates regrouping'][j]]):
                a=(1-second if not k else second)*p*(1-split)
                self.txt(text,x,y+(second-k)*35,34 if sq else 43,INK,'body',a,0,limit=-left-x)
            if split:
                self.txt('50 phrases',-left,y,32 if sq else 38,GREY,'body',split,1)
                v=GROUP_MEANS[key]
                # Shared zero and scale, in ranks. Positive is a rise in relative similarity.
                yy=y+111
                edge=437 if sq else 651
                u=at(t,10.18+j*4.9,2.08)
                w=edge*.79*v/25*u
                self.path([(-edge,yy+34),(edge,yy+34)],LINE,2,split)
                self.path([(0,yy-49),(0,yy+49)],INK,3,split)
                self.box(w/2,yy,abs(w),43,c,7,a=split)
                if u:
                    dx=26 if j else -26
                    self.txt(f'{v*u:+.1f}',w+dx,yy,41 if sq else 51,c,'title',u,0 if j else 1)
                    self.dot(w,yy,9,c,alpha=u)
                    wave=((t-j*4.9)*.72)%1
                    self.dot(w,yy,12+17*wave,c,3,(1-wave)*u)
                self.txt('Lower rank',-edge,yy+65,29 if sq else 33,GREY,'body',split,0)
                self.txt('Higher rank',edge,yy+65,29 if sq else 33,GREY,'body',split,1)
        if split:
            self.txt('Mean change per group, adjusted for initial rank',0,766,32 if sq else 37,INK,'body',
                     split,limit=self.w*.88)

    def train(self,t):
        if t<19.21:
            self.opening(t)
        if t>=19.16:
            self.method(t)

    def sweep(self,t,start,prev,nxt):
        # A scanning plane crosses the field between experiments. No intermediate blank frame.
        p=at(t,start-.36,.84)
        x=lerp(-self.mid-135,self.mid+135,p)
        c=self.c
        c.save()
        path=sk.Path()
        path.moveTo(-self.mid,0)
        path.lineTo(x+126,0)
        path.lineTo(x-126,1080)
        path.lineTo(-self.mid,1080)
        path.close()
        c.clipPath(path,sk.ClipOp.kDifference,True)
        prev(t)
        c.restore()
        c.save()
        c.clipPath(path,True)
        nxt(t)
        c.restore()
        self.path([(x+126,0),(x-61,800)],BLUE,7)
        self.path([(x+139,0),(x-48,800)],MINT,9)

    def chapter(self,t):
        for i,(start,lab) in enumerate(CHAPTERS):
            end=CHAPTERS[i+1][0] if i+1<len(CHAPTERS) else END
            if lab and start<=t<end:
                a=at(t,start,.34)*(1-at(t,end-.24,.24))
                x=-self.mid+(.063 if self.sq else .044)*self.w
                size=32 if self.sq else 36
                self.txt(lab,x,55+9*(1-a),size,BLUE,'bold',a,0)
                self.box(x+32*a,87,64*a,5,BLUE,2,a=a)
                return

    def content(self,t):
        scene=self.train
        for start,nxt in [
            (3.75,lambda s:self.motivation(s-3.75)),
            (13.75,lambda s:self.street(s-13.75)),
            (23.75,lambda s:self.reference(s-23.75)),
            (33.75,lambda s:self.train(s-25)),
            (58.75,lambda s:self.pairs(s-58.75)),
            (68.75,lambda s:self.adapt(s-68.75)),
            (73.75,lambda s:self.equation(s-73.75)),
            (83.75,lambda s:self.test_clip(s-83.75)),
            (88.125,lambda s:self.benchmark(s-88.125)),
            (92.5,lambda s:self.regions(s-92.5)),
            (97.5,lambda s:self.horizons(s-97.5)),
            (101.25,lambda s:self.lines(s-57.5)),
            (107.5,lambda s:self.matrix(s-57.5)),
            (120,lambda s:self.ablation(s-120)),
            (135,lambda s:self.timing(s-135)),
            (140,lambda s:self.controls(s-140)),
            (146.25,lambda s:self.controls(s-146.25,True)),
            (151.25,lambda s:self.distance(s-151.25)),
            (157.5,lambda s:self.distance(s-157.5,True)),
            (163.75,lambda s:self.language(s-163.75)),
            (185,lambda s:self.doom(s-122.5)),
            (200,self.close),
        ]:
            if t<start-.36:
                break
            if t<start+.48:
                self.sweep(t,start,scene,nxt)
                return
            scene=nxt
        scene(t)

    def draw(self,t,poster=False):
        self.c.drawImage(self.background,-self.mid,0)
        if poster:
            self.opening(11.1,True)
        else:
            guide=at(t,3.33,.6)*(1-at(t,199.64,.78))
            with self.layer(dy=84*guide,scale=1-.104*guide):
                self.content(t)
            self.chapter(t)
            self.caption(t)
        return self.surface.makeImageSnapshot()

    def still(self,t,poster=False):
        return Image.fromarray(self.draw(t,poster).toarray(colorType=sk.ColorType.kRGBA_8888_ColorType)).convert('RGB')

    def sheet(self,times,name):
        n=4 if self.sq else 3
        w,h=(405,405) if self.sq else (560,315)
        canvas=Image.new('RGB',(n*(w+3),math.ceil(len(times)/n)*(h+3)),(26,44,63))
        for i,t in enumerate(times):
            frame=self.still(t).resize((w,h),Image.Resampling.LANCZOS)
            canvas.paste(frame,(i%n*(w+3),i//n*(h+3)))
        canvas.save(WORK/f'{name}-{"square" if self.sq else "wide"}.png')

    def render(self):
        tag='1x1' if self.sq else '16x9'
        dest=OUT/f'allocentric-shift_{tag}.mp4'
        self.still(0).save(dest.with_suffix('.png'))
        if not self.sq:
            self.still(11,True).save(MEDIA/'explainer-poster.webp',quality=91)
        # Keep extra bitrate for motion in the two upload masters.
        cmd=[FF,'-hide_banner','-loglevel','error','-y','-f','rawvideo','-pix_fmt','bgra',
             '-s',f'{self.w}x1080','-r',str(FPS),'-i','pipe:0','-i',str(WORK/'score.wav'),
             '-vf','scale=out_color_matrix=bt709:out_range=tv,format=yuv420p,setsar=1',
             '-c:v','libx264','-threads','6','-preset','fast','-profile:v','high','-crf','17',
             '-maxrate','5400k','-bufsize','9400k','-g','60',
             '-color_primaries','bt709','-color_trc','bt709','-colorspace','bt709',
             '-c:a','aac','-b:a','192k','-ar','48000','-movflags','+faststart',
             '-metadata','title=The Allocentric Shift','-metadata',
             'artist=Yunzhe Wang, Soham Hans, Volkan Ustun',str(dest)]
        with subprocess.Popen(cmd,stdin=subprocess.PIPE) as encoder:
            for i in range(round(FPS*END)):
                if i%(5*FPS)==0:
                    print(tag,f'{i//FPS}/{END} s',flush=True)
                encoder.stdin.write(self.draw(i/FPS).tobytes())
            encoder.stdin.close()
            if encoder.wait():
                raise RuntimeError('Video encoding failed')
        print(dest,dest.stat().st_size,flush=True)
        if not self.sq:
            web_encode(dest)


def web_encode(dest):
    # Budget the whole film, allowing more bits for active footage than for reading holds.
    target=int(23_850_000*8/END/1000)-144
    tmp=WORK/'web.mp4'
    common=[FF,'-hide_banner','-loglevel','error','-y','-i',str(dest),
            '-c:v','libx264','-threads','6','-preset','medium','-profile:v','high',
            '-b:v',f'{target}k','-maxrate','4300k','-bufsize','6200k','-g','60',
            '-passlogfile',str(WORK/'site-rate')]
    print('Web encode, first pass',flush=True)
    subprocess.run(common+['-pass','1','-an','-f','null','-'],check=True)
    print('Web encode, second pass',flush=True)
    subprocess.run(common+['-pass','2','-c:a','aac','-b:a','128k',
                            '-movflags','+faststart',str(tmp)],check=True)
    if tmp.stat().st_size>25_000_000:
        raise ValueError('Web encode exceeded the page budget')
    tmp.replace(MEDIA/'explainer.mp4')


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--aspect',choices=['both','wide','square'],default='both')
    parser.add_argument('--still',type=float,nargs='+')
    parser.add_argument('--sheet',type=float,nargs='+')
    parser.add_argument('--name',default='preview')
    parser.add_argument('--score',action='store_true',help='Regenerate only the soundtrack')
    args=parser.parse_args()
    score=WORK/'score.wav'
    if args.score or (not args.still and not args.sheet and
                      (not score.exists() or score.stat().st_size!=44+48000*4*END)):
        from sound import master
        master(WORK/'score.wav')
        if args.score:
            return
    for sq in [False,True]:
        tag='square' if sq else 'wide'
        if args.aspect not in ['both',tag]:
            continue
        film=Film(sq)
        if args.sheet:
            film.sheet(args.sheet,args.name)
        elif args.still:
            for t in args.still:
                film.still(t).save(WORK/f'{tag}-{t:.2f}.png')
            if not sq:
                film.still(11,True).save(WORK/'poster.png')
        else:
            film.render()
        CS.close()
        VD.close()


if __name__=='__main__':
    main()
