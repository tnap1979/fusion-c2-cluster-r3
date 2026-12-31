from drv import *
import sys
P=sys.argv
def run(img,A,Z,f):
    e=setup(img);TX={e.rd(0xae618+2*i,2)>>2:i for i in range(44)};snap=[];h=0
    for l in open(f,errors='ignore'):
        p=l.rstrip().split(',')
        if len(p)<5 or p[1] not in 'GC': continue
        try:t=int(p[0]);i=int(p[2],16);d=bytes.fromhex(p[4])
        except: continue
        if t<A: continue
        if t>Z: break
        e.time=(t*1000+0x10000000)&M
        if p[1]=='G':
            rx(e,i,d);flush(e,t);h+=1
            if h%200==0:
                for k in range(188):
                    if k in(36,21,170,171,182): continue
                    a=e.rd(0xaee0c+4*k,4);n=e.flash[0xaed50-0x10000+k]
                    if a: snap.append((t,k,bytes(e.ram[a-0x40000000:a-0x40000000+n]),bool(e.ram[0x41cc+e.flash[0xaf3e4-0x10000+k]]&e.flash[0xaf4a0-0x10000+k])))
        elif i in TX:
            b=e.rd(0xae6a0+4*TX[i],4)
            for k in range(8): e.wt(b+k,1,d[k])
            e.call(0x1560e,TX[i]);flush(e,t)
    return snap,e
f='drive.csv'
a,ea=run('stock.bin',44000,60000,f);b,eb=run('r3.bin',44000,60000,f)
print('snapshots',len(a),len(b),'different',sum(x!=y for x,y in zip(a,b)),sorted({x[1] for x,y in zip(a,b) if x!=y}))
F=lambda e:[(t,c,d) for t,c,d,m in e.out if c not in(0x591,0x30A,0x7E0,0x7DF)]
print('sent messages identical apart from 591/30A/7E0:',F(ea)==F(eb),len(F(ea)))
# memory outside my block
ra=bytearray(ea.ram);rb=bytearray(eb.ram);d=[i for i in range(0xA7D0) if ra[i]!=rb[i]];print('RAM bytes differing below my block:',len(d),[hex(0x40000000+x) for x in d][:40])
