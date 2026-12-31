import sys,collections,time
from drv import *
img='r3.bin';f=sys.argv[1];A,Z=float(sys.argv[2])*1000,float(sys.argv[3])*1000
e=setup(img);TX={e.rd(0xae618+2*i,2)>>2:i for i in range(44)}
n=collections.Counter();errs=0;ref={};got=[];cmp=collections.Counter();mx=0;last30=None;out59=collections.Counter();vals=[];t0=time.time();gaps=[];S=0x4000A7E0-0x40000000
b82=[];t82=[]
for l in open(f,errors='ignore'):
    p=l.rstrip().split(',')
    if len(p)<5 or p[1] not in 'GCTB': continue
    try:t=int(p[0]);i=int(p[2],16);d=bytes.fromhex(p[4])
    except: continue
    if t<A: 
        continue
    if t>Z: break
    e.time=(t*1000+0x10000000)&M
    if p[1]=='G':
        e.wt(0x4000A7D0,2,e.rd(0x4000A7D0,2))
        old=e.rd(0x4000A7D4,4);rx(e,i,d);mx=max(mx,e.ucount);n['rx']+=1
        flush(e,t)
        if e.rd(0x4000A7D4,4)!=old: vals.append((t,e.rd(0x4000A7D0,2)))
    elif p[1]=='C' and i in TX:
        h=TX[i];b=e.rd(0xae6a0+4*h,4)
        if i==0x591: d=bytes([d[0],d[1],d[2],d[3],0xFF])+d[5:]
        for k in range(8): e.wt(b+k,1,d[k])
        r=e.call(0x1560e,h);n['tx ok' if r else 'tx refused']+=1;flush(e,t)
    elif p[1]=='T' and i==0x43E: ref[t]=(d[5]<<5)|(d[6]>>3)
print('%s %.0f-%.0f s, %d frames in, %.0f s to run, longest %d instructions'%(f[-10:],A/1000,Z/1000,n['rx'],time.time()-t0,mx),dict(n))
o=collections.Counter(c for _,c,_,_ in e.out);print('sent by cluster:',{'%03X'%k:v for k,v in o.items()})
q=[x for x in e.out if x[1] in(0x7E0,0x7DF)];print('engine questions',len(q),collections.Counter((hex(x[1]),x[2][:3].hex()) for x in q),'slot',{x[3] for x in q}, 'min gap ms',min((b[0]-a[0] for a,b in zip(q,q[1:])),default=None))
print('591',collections.Counter(x[2].hex() for x in e.out if x[1]==0x591));print('30A',collections.Counter(x[2].hex() for x in e.out if x[1]==0x30A))
D=[abs(ref[t]-v) for t,v in vals if t in ref];print('boost: Teensy frames',len(ref),'cluster updates',len(vals),'same moment',len(D),'identical',sum(x==0 for x in D),'max diff (0.1 kPa)',max(D,default=None),'only teensy',len([t for t in ref if t not in dict(vals)]),'only cluster',len([1 for t,_ in vals if t not in ref]))
print('other messages altered:',sum(1 for t,c,d,m in e.out if 0));print('odd io',[hex(x) for x in list(e.unk)[:10]])
print('tries',e.ram[S+0x5f:S+0x68].hex())
