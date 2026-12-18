"""Aggregate Mirage trajectories into a top-down plot of the 23 location labels.
No player identifiers or radar images go into the film or the exported chart.
"""
from pathlib import Path
import json
import sys

import numpy as np

ROOT = Path(__file__).resolve().parent
WORK = ROOT.parent / '.astro' / 'film'
WORK.mkdir(exist_ok=True, parents=True)
NAMES = ('Apartments BackAlley BombsiteA BombsiteB CTSpawn Catwalk Connector House Jungle '
         'Ladder Middle PalaceAlley PalaceInterior Scaffolding Shop SideAlley SnipersNest '
         'Stairs TRamp TSpawn TopofMid Truck Underpass').split()
KEY = {k.encode():i for i,k in enumerate(NAMES)}
CACHE = WORK/'places.npz'
UNIT = 16
N = 380


def collect(folder):
    counts = np.zeros((len(NAMES),N,N),np.int32)
    rounds = sorted(folder.glob('*/*/round_*.csv'))
    if not rounds:
        raise ValueError('Expected the X-EGO-CS Dataset Mirage trajectory directory')
    for n,f in enumerate(rounds):
        if n%1000==0:
            print(n,'/',len(rounds),flush=True)
        rows=f.read_bytes().splitlines()
        assert rows[0].split(b',')[-8:]==[b'X',b'Y',b'Z',b'X_norm',b'Y_norm',b'Z_norm',b'place',b'health']
        for row in rows[1::10]:
            _,x,y,_,_,_,_,place,hp = row.rsplit(b',',8)
            if place not in KEY or hp==b'0':
                continue
            x=int((float(x)+3200)/UNIT)
            y=int((2200-float(y))/UNIT)
            if 0<=x<N and 0<=y<N:
                counts[KEY[place],y,x]+=1
    np.savez_compressed(CACHE,counts=counts,files=len(rounds))
    print('Positions per region',dict(zip(NAMES,counts.sum(axis=(1,2)).tolist())))


def smooth(z,n=3):
    for _ in range(n):
        for ax in (-1,-2):
            z=.5*z+.25*(np.roll(z,1,axis=ax)+np.roll(z,-1,axis=ax))
    return z


def outlines(mask):
    # Trace the edges of occupied cells, then round one-cell steps.
    edges={}
    for d,off,dx,dy in [(0,-1,1,0),(1,1,0,1),(0,1,-1,0),(1,-1,0,-1)]:
        edge=mask & ~np.roll(mask,-off,axis=d)
        for y,x in np.argwhere(edge).tolist():
            a,b=x+(dy>0 or dx<0),y+(dy<0 or dx<0)
            edges.setdefault((a,b),[]).append((a+dx,b+dy))
    result=[]
    while edges:
        start=next(iter(edges))
        line=[]
        v=start
        while True:
            line.append(v)
            group=edges[v]
            p=group.pop()
            if not group:
                del edges[v]
            v=p
            if v==start:
                break
        if len(line)<13:
            continue
        line=np.array(line,dtype=float)
        line=(line*2+np.roll(line,1,axis=0)+np.roll(line,-1,axis=0))*.25
        line=(line*2+np.roll(line,1,axis=0)+np.roll(line,-1,axis=0))*.25
        bends=(np.abs(np.roll(line,1,axis=0)+np.roll(line,-1,axis=0)-2*line).sum(axis=1)>.05)
        result.append(line[bends].round(1).tolist())
    return result


def example(folder,labels):
    # Find a recorded five-player example with clear separation on the 2D projection.
    import itertools, math
    pick=None
    for match in sorted(folder.iterdir())[:5]:
        for rd in range(1,14):
            players=[]
            for f in sorted(match.glob(f'*/round_{rd}.csv')):
                times={}
                for row in f.read_bytes().splitlines()[1:2049:8]:
                    tick=int(row.split(b',',1)[0])
                    _,side,x,y,_,_,_,_,place,hp=row.rsplit(b',',9)
                    if side!=b'ct' or hp==b'0' or place not in KEY:
                        continue
                    x=(float(x)+3200)/UNIT
                    y=(2200-float(y))/UNIT
                    times[tick]=[round(x,1),round(y,1),KEY[place]]
                if times:
                    players.append(times)
            if len(players)!=5:
                continue
            for tick in range(672,2048,32):
                if not all(tick in p for p in players):
                    continue
                pos=[p[tick] for p in players]
                if any(labels[int(y),int(x)]!=i for x,y,i in pos):
                    continue
                names=[NAMES[r[2]] for r in pos]
                if not {'BombsiteA','BombsiteB'}.issubset(names) or len(set(names)) not in (3,4):
                    continue
                # Favor a lone observer in the central lanes and multiple teammates per site.
                other=[i for i,n in enumerate(names) if n not in ('BombsiteA','BombsiteB') and names.count(n)==1]
                if not other:
                    continue
                self_id=other[0]
                tracks=[[p[k] for k in range(tick-256,tick+1,8) if k in p] for p in players]
                if min(map(len,tracks))!=33:
                    continue
                sep=min(math.dist(a[:2],b[:2]) for a,b in itertools.combinations(pos,2))
                score= min(sep,30)+sum(math.dist(tr[0][:2],tr[-1][:2]) for tr in tracks)/12+25*(len(set(names))==3)
                if pick is None or score>pick[0]:
                    tracks.insert(0,tracks.pop(self_id))
                    pick=score,tracks
    assert pick is not None
    print([(NAMES[r[-1][2]],r[-1][:2]) for r in pick[1]])
    return pick[1]


def export(folder):
    data=np.load(CACHE)
    counts=data['counts']
    density=smooth(np.sqrt(counts.astype('f')),4)
    labels=density.argmax(axis=0)
    labels[density.max(axis=0)<.28]=-1
    shapes=[outlines(labels==i) for i in range(len(NAMES))]
    assert all(shapes)
    print('Shape counts',list(map(len,shapes)))
    # More frequently traversed lanes inside the 23 region silhouettes.
    lanes=outlines(smooth(np.log1p(counts.sum(axis=0).astype('f')),2)>1.67)
    tracks=example(folder,labels)
    obj=dict(names=NAMES,shapes=shapes,lanes=lanes,tracks=tracks,files=int(data['files']),samples=int(counts.sum()))
    (ROOT/'mirage.json').write_text(json.dumps(obj,separators=(',',':')),encoding='utf8')


if __name__=='__main__':
    folder=Path(sys.argv[1])
    if '--cached' not in sys.argv:
        collect(folder)
    export(folder)
