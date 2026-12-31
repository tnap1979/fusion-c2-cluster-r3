from drv import *
import collections,random
H=bytes.fromhex
def fresh(): 
    e=setup('r3.bin');e.time=0x20000000;return e
RAW=0x4000A7D0
def feed(e,ms,gear='848C000000000000',ign='4040001261050100',map_=0x7B,grant=0x91,extra=None,answer=True,step=20):
    q=0
    for k in range(ms//step):
        e.time=(e.time+step*1000)&M;t=k*step
        if ign and k%5==0: rx(e,0x3B3,H(ign))
        if gear and k%5==1: rx(e,0x171,H(gear))
        if k%50==2: rx(e,0x59E,bytes([0x9E,0,0,0,grant,255,255,255]))
        if k%3==0: rx(e,0x43E,bytes(8))
        rx(e,0x415,bytes(8))
        if extra: extra(e,t)
        n=len(e.out);flush(e,t)
        for x in e.out[n:]:
            if x[1] in(0x7E0,0x7DF):
                q+=1
                if answer: rx(e,0x7E8,bytes([3,0x41,x[2][2],map_ if x[2][2]==0x0B else 0x62,0,0,0,0]))
    return q
def psi(e): return round((e.rd(RAW,2)-3081)*.1*.145038,1)
def ok(n,c): print('PASS' if c else 'FAIL',n)
e=fresh();q=feed(e,6000);v=psi(e);ok('Sport, 123 kPa with 98 outside: %.1f psi, %d questions in 6 s'%(v,q),abs(v-3.6)<.1 and 50<q<62)
age=lambda e:(e.time-e.rd(RAW+4,4))&M
feed(e,3000,gear='646C000000000000');ok('out of Sport: value goes stale, needle returns to temperature',age(e)>2_000_000)
feed(e,1000);ok('back in Sport: boost within a second',age(e)<100000)
q=feed(e,5000,ign='1040001261050100');ok('key off: no questions (%d)'%q,q==0);
e=fresh();feed(e,3000);q=feed(e,5000,grant=0xFF);ok('gateway not serving: at most the last 2.5 s (%d)'%q,q<=1)
e=fresh();feed(e,3000);rx(e,0x7DF,H('0201010000000000'));q=feed(e,14000);ok('scan tool active: silent for 15 s (%d)'%q,q==0);q=feed(e,4000);ok('then resumes (%d)'%q,q>20)
e=fresh();feed(e,2000);rx(e,0x7E8,H('1014490201334641'));q=feed(e,14000);ok('someone reading codes from the engine: silent (%d)'%q,q==0)
e=fresh();q=feed(e,6000,answer=False);ok('engine never answers: no value shown',e.rd(RAW,2)==0)
# slot busy
e=fresh();feed(e,2000);e.wt(0x40004198,2,43);n0=len(e.out);
for k in range(50): e.time+=20000;rx(e,0x415,bytes(8))
ok('send slot in use by the cluster: left alone',e.rd(0x40004198,2)==43 and e.rd(CAN+128+16*39+4,2)>>2==0x7E0)
e=fresh();feed(e,2000)
for k in range(8): e.wt(e.rd(0xae6a0+4*43,4)+k,1,0x11*k)
r=e.call(0x1560e,43);flush(e,0);ok('cluster can still send its own 087 through that slot',e.out[-1][1]==0x087 and e.rd(0x40004198,2)==0xFFFF)
# 591 rules
def send591(e):
    b=e.rd(0xae6a0+4*21,4)
    for k,x in enumerate(H('9100FFFFFFFFFFFF')): e.wt(b+k,1,x)
    e.call(0x1560e,21);flush(e,0);return [x for x in e.out if x[1]==0x591][-1][2][4]
e=fresh();ok('key off: no ticket asked',send591(e)==0xFF);feed(e,1000);ok('key on: ticket asked',send591(e)==0x91)
rx(e,0x590,H('9000FFFF90FFFFFF'));ok('SYNC wants its turn: given back at once',send591(e)==0xFF)
# held button
e=fresh();feed(e,1000);got=[]
def held(ms,idv,on,rep=None):
    r=[];
    for k in range(ms//10):
        e.time+=10000
        if k==0: rx(e,idv,on)
        elif rep and k%rep==0: rx(e,idv,on)
        else: rx(e,0x415,bytes(8))
        if k%10==0: rx(e,0x3B3,H('4040001261050100'))
        r.append(e.rd(e.rd(0xaee0c+4*170,4),1))
    return r
r=held(120,0x81,H('1000000000000000'));rx(e,0x81,bytes(8));ok('tap OK: seen pressed, then released',all(x==0x10 for x in r) and e.rd(e.rd(0xaee0c+4*170,4),1)==0)
r=held(3400,0x81,H('0800000000000000'));ok('button stuck on: let go after 3 s',r[100]==8 and r[-1]==0)
# clock wrap + noise
e=fresh();e.time=0xFFFFFFFF-3_000_000;feed(e,8000);ok('clock roll-over (every 71 min): boost keeps going',age(e)<100000 and abs(psi(e)-3.6)<.1)
random.seed(5);e=fresh();S0=0x4000A8E0-0x40000000;before=bytes(e.ram[S0:0xB000]);sp=e.r[1];bad=0
for k in range(12000):
    e.time+=random.choice((200,900,20000));i=random.choice((0x81,0x2A1,0x171,0x3B3,0x43E,0x7E8,0x2B7,0x2C2,0x59E,0x590,0x415,0x7DF,0x720,random.randrange(1,0x7ff)))
    try: rx(e,i,bytes(random.randrange(256) for _ in range(8)),mb=random.choice((37,38)))
    except Exception as x: bad+=1;print('%03X'%i,x) if bad<4 else 0
    flush(e,0)
ok('12,000 random messages: no crash, no runaway, stack balanced',bad==0 and e.r[1]==sp);ok('nothing written past its own memory',bytes(e.ram[S0:0xB000])==before)
