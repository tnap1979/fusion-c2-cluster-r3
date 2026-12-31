import struct,re,subprocess,sys,os
M=0xffffffff
def sx(v,b): v&=(1<<b)-1; return v-(1<<b) if v>>(b-1) else v
def disasm(img,out):
    subprocess.check_call(['python3','elf.py',img,'0x10000','x.elf']);open(out,'w').write(subprocess.check_output(['powerpc-linux-gnu-objdump','-d','-M','vle','x.elf'],text=True))
class Emu:
    def __init__(s,img):
        s.flash=open(img,'rb').read();s.ram=bytearray(0x10000);s.io={};s.r=[0]*32;s.cr=[0,0,0,0];s.lr=0;s.ctr=0;s.ca=0
        s.code={};s.native={};s.time=0;s.ucount=0;s.unk=set();s.src={};s.wr=set()
        lst=img+'.s'
        if not os.path.exists(lst) or os.path.getmtime(lst)<os.path.getmtime(img): disasm(img,lst)
        for l in open(lst):
            p=l.rstrip('\n').split('\t')
            if len(p)>=3 and p[0].endswith(':'):
                try:a=int(p[0][:-1],16)
                except: continue
                n=len(p[1].split());z=' '.join(p[2:]).split('<')[0].split();s.src[a]=(n,z[0] if z else '',z[1] if len(z)>1 else '')
        W=lambda a:struct.unpack_from('>I',s.flash,a-0x10000)[0]
        s.fill=lambda:None
        a=0xb0000-8492
        while W(a)|W(a+4)|W(a+8):
            sr,d,n=W(a),W(a+4),W(a+8);a+=12
            if d>=0x40000000: s.ram[d-0x40000000:d-0x40000000+n]=s.flash[sr-0x10000:sr-0x10000+n]
        a=0xb0000-7820
        while W(a)|W(a+4):
            d,n=W(a),W(a+4);a+=8
            if 0x40000000<=d<0x40010000: s.ram[d-0x40000000:d-0x40000000+n]=bytes(n)
        s.r[13]=0x4000A538;s.r[2]=0xD0000-11936;s.r[1]=0x4000FF00
    def rd(s,a,n):
        a&=M
        if 0x40000000<=a<0x40010000: i=a-0x40000000;return int.from_bytes(s.ram[i:i+n],'big')
        if 0x10000<=a<0x200000: i=a-0x10000;return int.from_bytes(s.flash[i:i+n],'big')
        if a==0xFFF3C004: return s.time&M
        v=0
        for k in range(n): v=v<<8|s.io.get(a+k,0)
        if a<0xFFFC0000: s.unk.add(a)
        return v
    def wt(s,a,n,v):
        a&=M;v&=(1<<(8*n))-1
        if 0x40000000<=a<0x40010000: i=a-0x40000000;s.ram[i:i+n]=v.to_bytes(n,'big');s.wr.add((s.pc,a,n)) if s.trace else None;return
        if a in(0xFFFC002C,0xFFFC0030): 
            c=s.rd(a,4)&~v;[s.io.__setitem__(a+k,c>>(24-8*k)&255) for k in range(4)];return
        for k in range(n): s.io[a+k]=v>>(8*(n-1-k))&255
        if a>=0xFFFC0880 and a<0xFFFC0000: pass
    trace=False
    def cmp(s,f,x,y): s.cr[f]=8 if x<y else 4 if x>y else 2
    def comp(s,a):
        n,op,ar=s.src[a];x=ar.split(',') if ar else [];nx=a+n;R=s.r
        def g(i): return int(x[i][1:])
        def im(i): return int(x[i],0)
        def tgt(i=-1): return int(x[i],16)
        o=op[3:] if op.startswith('se_') else op[2:] if op.startswith('e_') else op
        se=op.startswith('se_')
        def mem(t):
            m=re.match(r'(-?\d+)\((r?\d+)\)',t);b=int(m[2].lstrip('r'));
            return int(m[1]),b,(m[2][0]!='r')
        L={'lbz':1,'lhz':2,'lwz':4,'lha':-2};St={'stb':1,'sth':2,'stw':4}
        if o in L:
            d=g(0);of,b,z=mem(x[1]);k=L[o]
            def f():
                ad=(0 if (z or b==0 and not se) else R[b])+of
                R[d]=s.rd(ad,k) if k>0 else sx(s.rd(ad,2),16)&M;return nx
            return f
        if o in St:
            d=g(0);of,b,z=mem(x[1]);k=St[o]
            def f(): s.wt((0 if (z or b==0 and not se) else R[b])+of,k,R[d]);return nx
            return f
        if o[:-1] in L or o[:-1] in St:
            q,u=o[:-1],o[-1]
            if u=='u':
                d=g(0);of,b,z=mem(x[1])
                def f():
                    ad=(R[b]+of)&M
                    if q in L: R[d]=s.rd(ad,L[q])
                    else: s.wt(ad,St[q],R[d])
                    R[b]=ad;return nx
                return f
            if u=='x':
                d,p,b=g(0),(None if x[1] in('0','r0') else g(1)),g(2)
                def f():
                    ad=((R[p] if p is not None else 0)+R[b])&M
                    if q in L: R[d]=s.rd(ad,abs(L[q]));R[d]=sx(R[d],16)&M if L[q]<0 else R[d]
                    else: s.wt(ad,St[q],R[d])
                    return nx
                return f
        if o in('stmw','lmw'):
            d=g(0);of,b,z=mem(x[1])
            def f():
                base=R[b]
                for i in range(d,32):
                    ad=base+of+4*(i-d)
                    if o=='lmw': R[i]=s.rd(ad,4)
                    else: s.wt(ad,4,R[i])
                return nx
            return f
        if o in('li',): d,v=g(0),im(1)&M; return lambda:(R.__setitem__(d,v),nx)[1]
        if o=='lis': d,v=g(0),(im(1)<<16)&M; return lambda:(R.__setitem__(d,v),nx)[1]
        if o=='bgeni': d,v=g(0),1<<(31-im(1)); return lambda:(R.__setitem__(d,v),nx)[1]
        if o=='bmaski': d,v=g(0),(M if im(1)==0 else (1<<im(1))-1); return lambda:(R.__setitem__(d,v),nx)[1]
        if o in('bseti','bclri'): 
            d,v=g(0),1<<(31-im(1))
            return (lambda:(R.__setitem__(d,R[d]|v),nx)[1]) if o=='bseti' else (lambda:(R.__setitem__(d,R[d]&~v&M),nx)[1])
        if o in('mr','mtar','mfar'): d,b=g(0),g(1); return lambda:(R.__setitem__(d,R[b]),nx)[1]
        def set2(fn,rec=False):
            if se and len(x)==2: d,p,b=g(0),g(0),g(1)
            else: d,p,b=g(0),g(1),(g(2) if len(x)>2 else 0)
            def f():
                R[d]=fn(R[p],R[b])&M
                if rec: s.cmp(0,sx(R[d],32),0)
                return nx
            return f
        T={'add':lambda p,b:p+b,'subf':(lambda p,b:b-p),'sub':(lambda p,b:p-b),'and':lambda p,b:p&b,'or':lambda p,b:p|b,'xor':lambda p,b:p^b,'andc':lambda p,b:p&~b,'nor':lambda p,b:~(p|b),'mullw':lambda p,b:p*b,
           'slw':lambda p,b:p<<(b&31) if (b&63)<32 else 0,'srw':lambda p,b:p>>(b&31) if (b&63)<32 else 0,'mulhwu':lambda p,b:(p*b)>>32,
           'divw':lambda p,b:(0 if b==0 else int(sx(p,32)/sx(b,32))),'divwu':lambda p,b:0 if b==0 else p//b,'sraw':lambda p,b:sx(p,32)>>min(b&63,31),'nand':lambda p,b:~(p&b)}
        if o.rstrip('.') in T: return set2(T[o.rstrip('.')],o.endswith('.'))
        U={'neg':lambda v:-v,'not':lambda v:~v,'extsb':lambda v:sx(v,8),'extsh':lambda v:sx(v,16),'extzb':lambda v:v&255,'extzh':lambda v:v&65535,'cntlzw':lambda v:32-v.bit_length()}
        if o in U:
            fn=U[o];d=g(0);b=g(1) if len(x)>1 else d
            return lambda:(R.__setitem__(d,fn(R[b])&M),nx)[1]
        if o in('add16i','add2i.','addi','subi','add2is','mulli','mull2i','ori','xori','andi','andi.','and2i.','or2i','or2is','slwi','srwi','srawi','subfic','addic','addic.','subi.','and2is.','xori.','ori.'):
            d=g(0);b=g(1) if len(x)>2 else d;v=im(-1);
            if o=='add2is' or o=='or2is' or o=='and2is.': v=v<<16
            fn={'add16i':lambda p:p+v,'add2i.':lambda p:p+v,'addi':lambda p:p+v,'subi':lambda p:p-v,'subi.':lambda p:p-v,'add2is':lambda p:p+v,'mulli':lambda p:p*v,'mull2i':lambda p:p*v,'ori':lambda p:p|v,'ori.':lambda p:p|v,'xori':lambda p:p^v,'xori.':lambda p:p^v,
                'andi':lambda p:p&v,'andi.':lambda p:p&v,'and2i.':lambda p:p&v,'and2is.':lambda p:p&v,'or2i':lambda p:p|v,'or2is':lambda p:p|v,'slwi':lambda p:p<<v,'srwi':lambda p:p>>v,'srawi':lambda p:sx(p,32)>>v}.get(o)
            if o in('subfic','addic','addic.'):
                def f():
                    p=R[b]
                    t=(v&M)+((~p&M)+1 if o=='subfic' else p)
                    s.ca=t>>32&1;R[d]=t&M
                    if o[-1]=='.': s.cmp(0,sx(R[d],32),0)
                    return nx
                return f
            def f():
                R[d]=fn(R[b])&M
                if o[-1]=='.': s.cmp(0,sx(R[d],32),0)
                return nx
            return f
        if o in('subfe','adde','addze'):
            d,p=g(0),g(1);b=g(2) if len(x)>2 else 0
            def f():
                t=((~R[p]&M) if o=='subfe' else R[p])+(R[b] if o!='addze' else 0)+s.ca
                s.ca=t>>32&1;R[d]=t&M;return nx
            return f
        if o in('rlwinm','rlwimi','clrlwi','clrrwi','rlwinm.','rlwimi.'):
            d,b=g(0),g(1)
            if o=='clrlwi': sh,mb,me=0,im(2),31
            elif o=='clrrwi': sh,mb,me=0,0,31-im(2)
            else: sh,mb,me=im(2),im(3),im(4)
            m=sum(1<<(31-i) for i in range(32) if (mb<=i<=me if mb<=me else (i>=mb or i<=me)))
            if o.startswith('rlwimi'): return lambda:(R.__setitem__(d,(((R[b]<<sh|R[b]>>(32-sh))&m)|(R[d]&~m))&M),nx)[1]
            return lambda:(R.__setitem__(d,(R[b]<<sh|R[b]>>(32-sh))&m),nx)[1]
        if o.startswith('cmp') or o.startswith('btst'):
            cf=0
            if x[0].startswith('cr'): cf=int(x[0][2:]);x.pop(0)
            p=g(0)
            if o=='btsti': v=im(1);return lambda:(s.cr.__setitem__(0,4 if R[p]>>(31-v)&1 else 2),nx)[1]
            lo='l' in o[3:]
            if x[1].startswith('r'):
                b=g(1);h='h' in o
                if h: return lambda:(s.cmp(cf,R[p]&65535,R[b]&65535) if lo else s.cmp(cf,sx(R[p],16),sx(R[b],16)),nx)[1]
                return lambda:(s.cmp(cf,R[p],R[b]) if lo else s.cmp(cf,sx(R[p],32),sx(R[b],32)),nx)[1]
            v=im(1)
            if lo: return lambda:(s.cmp(cf,R[p],v&M),nx)[1]
            return lambda:(s.cmp(cf,sx(R[p],32),sx(v,32)),nx)[1]
        if o in('b','bl'):
            t=tgt()
            def f():
                if o=='bl': s.lr=nx
                return t
            return f
        C={'beq':(2,1),'bne':(2,0),'blt':(8,1),'bge':(8,0),'bgt':(4,1),'ble':(4,0)}
        if o in C:
            cf=int(x[0][2:]) if x[0].startswith('cr') else 0;t=tgt();bit,w=C[o]
            return (lambda:t if s.cr[cf]&bit else nx) if w else (lambda:nx if s.cr[cf]&bit else t)
        if o=='bdnz':
            t=tgt()
            def f(): s.ctr=(s.ctr-1)&M;return t if s.ctr else nx
            return f
        if o=='blr': return lambda:s.lr
        if o=='blrl':
            def f(): t=s.lr;s.lr=nx;return t
            return f
        if o=='bctr': return lambda:s.ctr
        if o=='bctrl':
            def f(): s.lr=nx;return s.ctr&~1
            return f
        if o in('mflr','mfctr'): d=g(0);return lambda:(R.__setitem__(d,s.lr if o=='mflr' else s.ctr),nx)[1]
        if o=='mtlr': d=g(0);return lambda:(setattr(s,'lr',R[d]),nx)[1]
        if o=='mtctr': d=g(0);return lambda:(setattr(s,'ctr',R[d]),nx)[1]
        if o=='mfcr': d=g(0);return lambda:(R.__setitem__(d,sum(s.cr[i]<<(28-4*i) for i in range(4))),nx)[1]
        if o in('mtcrf','mtcr'):
            k=im(0) if o=='mtcrf' else 255;d=g(-1)
            def f():
                for i in range(4):
                    if k>>(7-i)&1: s.cr[i]=R[d]>>(28-4*i)&15
                return nx
            return f
        if o in('isync','msync','mbar','nop','wrteei','wrtee','sync'): return lambda:nx
        raise Exception('op %x %s %s'%(a,op,ar))
    def call(s,a,*args,limit=200000):
        for i,v in enumerate(args): s.r[3+i]=v&M
        s.lr=0xDEAD0000;pc=a;c=0;code=s.code
        while pc!=0xDEAD0000:
            if pc in s.native: s.native[pc]();pc=s.lr;continue
            f=code.get(pc)
            if f is None: f=code[pc]=s.comp(pc)
            s.pc=pc;pc=f();c+=1
            if c>limit: raise Exception('runaway at %x'%pc)
        s.ucount=c;return s.r[3]
