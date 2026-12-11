import functools
"""Japanese XD name-screen and Lv.10 gift Eevee. Seeds are unsigned 32-bit."""
from bisect import bisect_left, bisect_right
from functools import lru_cache
import struct

MASK = 0xffffffff
A, B = 214013, 2531011
FPS = 60000 / 1001
PLAYER = [(322,340),(310,290),(210,620),(320,230),(310,310)]
ENEMY = [(290,310),(290,270),(290,250),(320,270),(270,230)]

def step(s):
    return (s*A+B) & MASK

def affine(n):
    m, b, a, c = 1, 0, A, B
    n &= MASK
    while n:
        if n & 1:
            m, b = m*a & MASK, (b*a+c) & MASK
        a, c = a*a & MASK, c*(a+1) & MASK
        n >>= 1
    return m,b

def jump(s,n):
    m,b=affine(n)
    return (s*m+b) & MASK

def distance(s,target):
    d, a, c = 0,A,B
    for i in range(32):
        if (s ^ target) & (1<<i):
            d |= 1<<i
            s=(s*a+c)&MASK
        a,c=a*a&MASK,c*(1+a)&MASK
    return d

def name_tick(s):
    s=step(s)
    return (s*N4[0]+N4[1])&MASK if s>>16 < 6554 else s

N4=affine(4)
BACK=affine(-1001)
POST=affine(1001)

def starter(s):
    """s is the state immediately before the 1000 forced advances."""
    n=(s*POST[0]+POST[1]) & MASK
    tid=n>>16
    n=step(n)
    sid=n>>16
    n=step(step(step(n)))
    hab=n>>16
    n=step(n)
    scd=n>>16
    n=step(step(n))
    pid=(n & 0xffff0000) | (step(n)>>16)
    ivs=[hab&31,hab>>5&31,hab>>10&31,scd>>5&31,scd>>10&31,scd&31]
    values=[(2*base+iv)//10+extra for base,iv,extra in zip([55,55,50,45,65,55],ivs,[20,5,5,5,5,5])]
    # Standard nature order is A,B,S,C,D.
    order=[1,2,5,3,4]
    up,down=divmod(pid%25,5)
    if up!=down:
        values[order[up]]=values[order[up]]*11//10
        values[order[down]]=values[order[down]]*9//10
    return dict(seed=s,tid=tid,sid=sid,pid=pid,ivs=ivs,stats=values,
                shiny=(tid^sid^(pid>>16)^(pid&65535))<8)

@lru_cache()
def reachable(target, lead=3000):
    # A name tick advances several LCG steps; some entry seeds are never landed on.
    s=jump(target,-lead)
    for _ in range(lead):
        if s==target:return True
        s=name_tick(s)
    return s==target

@functools.lru_cache(maxsize=None)
def targets(tid=0):
    # TID 00000; choose a useful Modest Eevee and avoid the Moltres PID's
    # shiny-rejection class.  No shiny starter is required for this run.
    out=[]
    for lo in range(65536):
        s=(((tid<<16|lo)*BACK[0])+BACK[1]) & MASK
        e=starter(s)
        if e['pid'] % 25 == 15 and (e['sid'] & 0xfff8) != 21456 and reachable(e['seed']):
            out.append(e)
    return out

def name_plan(seed, limit, minimum=1200):
    """Unreachable seeds skipped by a name tick never count as hits."""
    near=[(distance(seed,e['seed']),e) for e in targets()]
    near=[(d,e) for d,e in near if d <= limit*5]
    if not near:return None
    wanted={e['seed']:e for _,e in near}
    for f in range(min(limit,max(d for d,_ in near))+1):
        if f>=minimum and seed in wanted:return f,wanted[seed]
        seed=name_tick(seed)
    return None

def locate_result(seed, frame, tid, stats, radius=180):
    lo=max(0,frame-radius)
    for _ in range(lo):seed=name_tick(seed)
    hits=[]
    for f in range(lo,frame+radius+1):
        if tid is None or ((seed*POST[0]+POST[1])&MASK)>>16==tid:  # tid None: stats only
            e=starter(seed)
            if e['stats']==list(stats):hits.append((f,e))
        seed=name_tick(seed)
    return hits

def battle(s,tsv=65536):
    def rand():
        nonlocal s
        s=step(s)
        return s>>16
    def mon():
        rand();rand()
        h=rand()&31
        rand();rand()
        while True:
            psv=rand()^rand()
            if (psv^tsv)>=8:break
        ev=[0]*6
        for i in range(101):
            ev=[(v+rand())&255 for v in ev]
            total=sum(ev)
            if 490<total<530:break
            if total>=530 and i!=100:ev=[0]*6
        total=sum(ev)
        i=0
        while total!=510:
            change=1 if total<510 else -1
            if 0<=ev[i]+change<=255:
                ev[i]+=change
                total+=change
            i=(i+1)%6
        return h+ev[0]//4,psv
    def team(table,index):
        trainer=rand()^rand()
        pair=[mon(),mon()]
        for _,psv in pair:
            while (trainer^psv)<8:trainer=rand()^rand()
        return [x[0]+base for x,base in zip(pair,table[index])]
    rand()
    p,e=rand()%5,rand()%5
    rand()
    eh=team(ENEMY,e)
    rand()
    ph=team(PLAYER,p)
    return (p,e,*ph,*eh),s

class SeedDB:
    def __init__(self,path):
        pairs=list(struct.iter_unpack('<II',path.read_bytes()))
        self.keys=[k for k,_ in pairs]
        self.seeds=[s for _,s in pairs]
    def solve(self,first,second):
        p,e,p1,p2,e1,e2=first
        vals=[e1-ENEMY[e][0],e2-ENEMY[e][1],p1-PLAYER[p][0],p2-PLAYER[p][1]]
        if any(x<0 or x>94 for x in vals):return set()
        k=int.from_bytes(bytes(vals),'big')
        result=set()
        for low in self.seeds[bisect_left(self.keys,k):bisect_right(self.keys,k)]:
            for high in range(256):
                seed=high<<24|low
                if (step(step(seed))>>16)%5!=p or (step(step(step(seed)))>>16)%5!=e:continue
                obs,n=battle(seed)
                if obs!=first:continue
                obs,n=battle(n)
                if obs==second:result.add(n)
        return result

if __name__=='__main__':
    import json
    print(json.dumps(targets(),indent=2))
