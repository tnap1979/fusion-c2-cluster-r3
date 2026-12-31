import re,sys
def num(s): return int(s,0)
def sci8(v):
    v&=0xffffffff
    return any((v&~(0xff<<s)&0xffffffff)==0 or (v|(0xff<<s))&0xffffffff==0xffffffff for s in(0,8,16,24))
BC={'beq','bne','blt','bgt','ble','bge'}
SAME={'mtcrf','mfcr','mulhwu','divwu','divw','or','and','add','subf','xor','cmpw','cmplw','lbzx','stbx','lhzx','sthx','lwzx','stwx','cntlzw','subfe','slw','srw','sraw','srawi','neg','nor','andc','mullw','extsb','extsh','addze','addc','mtctr','not'}
def conv(op,a):
    x=[t.strip() for t in a.split(',')] if a else []
    if x and x[0]=='%cr0': x=x[1:];a=','.join(x)
    op0=op.rstrip('+-') if op[0]=='b' else op
    if op=='mr': return ['or %s,%s,%s'%(x[0],x[1],x[1])]
    if op in SAME: return ['%s %s'%(op,a)]
    if op=='li': return ['e_li '+a]
    if op=='lis': v=num(x[1]);return ['e_lis %s,%d'%(x[0],v&0xffff)]
    if op=='addi': return ['e_add16i '+a]
    if op=='addis':
        v=num(x[2])&0xffff
        if x[0]==x[1]: return ['e_add2is %s,%d'%(x[0],v-65536 if v>32767 else v)]
        if x[0]!=x[1]: return ['or %s,%s,%s'%(x[0],x[1],x[1]),'e_add2is %s,%d'%(x[0],v-65536 if v>32767 else v)]
    if op in('lwz','stw','lbz','stb','lhz','sth','lha'): return ['e_%s %s'%(op,a)]
    if op in('lwzu','stwu','lbzu','stbu','lhzu','sthu'): return ['e_%s %s'%(op,a)]
    if op in('cmpwi','cmplwi'):
        assert len(x)==2,(op,a);v=num(x[1])
        return ['e_cmp%s16i %s,%d'%('l' if op=='cmplwi' else '',x[0],v)]
    if op in('ori','oris','xoris'):
        r=[] if x[0]==x[1] else ['or %s,%s,%s'%(x[0],x[1],x[1])];v=num(x[2])&0xffff
        if op=='xoris': return r+['e_xori %s,%s,0x%x'%(x[0],x[0],p<<16) for p in (v&0xff00,v&0xff) if p]
        return r+['e_or2i%s %s,%d'%('s' if op=='oris' else '',x[0],v)]
    if op=='xori': v=num(x[2]);assert sci8(v);return ['e_xori '+a]
    if op=='andi.':
        r=[] if x[0]==x[1] else ['or %s,%s,%s'%(x[0],x[1],x[1])]
        return r+['e_and2i. %s,%s'%(x[0],x[2])]
    if op in('rlwinm','rlwinm.','rlwimi'):
        a,b,s=x[:3]
        if len(x)==4:
            m=num(x[3])&0xffffffff;bits=format(m,'032b')
            if bits[0]=='1' and bits[31]=='1' and '0' in bits: me=bits.index('0')-1;mb=bits.rindex('0')+1
            else: mb=bits.index('1');me=bits.rindex('1')
            assert sum(1<<(31-i) for i in range(32) if (mb<=i<=me if mb<=me else (i>=mb or i<=me)))==m
        else: mb,me=num(x[3]),num(x[4])
        r=['e_%s %s,%s,%s,%d,%d'%(op.rstrip('.'),a,b,s,mb,me)]
        return r+(['e_cmp16i %s,0'%a] if op[-1]=='.' else [])
    if op=='slwi': n=num(x[2]);return ['e_rlwinm %s,%s,%d,0,%d'%(x[0],x[1],n,31-n)]
    if op=='srwi': n=num(x[2]);return ['e_rlwinm %s,%s,%d,%d,31'%(x[0],x[1],(32-n)&31,n)]
    if op=='mulli': 
        v=num(x[2]);assert sci8(v);return ['e_mulli '+a]
    if op=='subfic': assert sci8(num(x[2]));return ['e_subfic '+a]
    if op in('addic','addic.'): assert sci8(num(x[2]));return ['e_%s %s'%(op,a)]
    if op=='mflr': return ['se_mflr '+a] 
    if op=='mtlr': return ['se_mtlr '+a]
    if op=='blr': return ['se_blr']
    if op=='b': return ['e_b '+a]
    if op=='bl': return ['e_bl '+a]
    if op=='bdnz': return ['e_bdnz '+a]
    if op0 in BC: return ['e_%s %s'%(op0,a)]
    if op0[:-2] in BC and op0.endswith('lr'):
        inv={'beq':'bne','bne':'beq','blt':'bge','bge':'blt','bgt':'ble','ble':'bgt'}[op0[:-2]]
        conv.n+=1;return ['e_%s .Lx%d'%(inv,conv.n),'se_blr','.Lx%d:'%conv.n]
    raise SystemExit('no VLE form: %s %s'%(op,a))
conv.n=0
print('\t.section .text_vle,"axv"\n\t.vle' if False else '\t.text')
for l in open(sys.argv[1]):
    l=l.rstrip('\n');s=l.strip()
    if not s or s[0]=='#': continue
    if s.endswith(':'): print(s);continue
    if s[0]=='.':
        if s.split()[0] in('.globl',): print('\t'+s)
        continue
    m=re.match(r'(\S+)\s*(.*)$',s)
    for r in conv(m[1],m[2]): print('\t'+r)
