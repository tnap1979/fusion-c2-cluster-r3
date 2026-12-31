from emu import Emu,M
CAN=0xFFFC0000
def mk(img):
    e=Emu(img);noop=lambda:None
    def one(): e.r[3]=1
    for a in(0xac5a6,0xac5ba,0xac676,0xac70a): e.native[a]=noop
    e.native[0xac6c4]=one
    e.ram[0x4000A538-26552-0x40000000]=0x0f
    e.out=[]
    e.ram[0x2b70]=5                       # driver online
    for i in range(25): e.ram[0x4198+2*i:0x419a+2*i]=b'\xff\xff'
    for mb in range(39,64): e.wt(CAN+128+16*mb,4,0x08000000)
    e.io_wt=e.wt
    return e
def rx(e,cid,data,mb=37):
    """a frame lands in a catch-all or dedicated slot, then Ford's interrupt code runs"""
    F=e.full
    if cid in F:
        m=F.index(cid);fn=0x15a32
    else: m=mb;fn=0x15876
    b=CAN+128+16*m
    e.wt(b,4,0x02080000|0x00080000);e.wt(b+4,4,cid<<18)
    for i in range(8): e.wt(b+8+i,1,data[i] if i<len(data) else 0)
    e.call(fn,m)
def flush(e,t):
    """anything released for sending goes out on the wire and is confirmed"""
    for m in range(39,64):
        b=CAN+128+16*m
        if (e.rd(b,2)&0x0f00)==0x0c00:
            cid=e.rd(b+4,2)>>2&0x7ff;e.out.append((t,cid,bytes(e.rd(b+8+i,1) for i in range(8)),m))
            e.wt(b,2,0x0800);e.call(0x15c5a,m)
def setup(img):
    e=mk(img);e.full=[e.rd(0xaeaa0+2*i,2)>>2 for i in range(37)];return e
if __name__=='__main__':
    import sys
    for img in('stock.bin','r3.bin'):
        e=setup(img)
        e.time=5_000_000
        for cid,d in((0x3B3,'4040001261050100'),(0x171,'140C000000000000'),(0x202,'0000000000000000'),(0x82,'1000000000000000'),(0x81,'1000000000000000'),(0x81,'0000000000000000')):
            e.time+=5000
            try: rx(e,cid,bytes.fromhex(d));print(img[-12:],'%03X'%cid,'instr',e.ucount,'082 buf',e.ram[0x3b00:0x3b00].hex())
            except Exception as x: print(img[-12:],'%03X'%cid,'ERR',x)
