import sys,struct
src,base,out=sys.argv[1],int(sys.argv[2],0),sys.argv[3]
d=open(src,'rb').read();names=b'\0.text\0.shstrtab\0'
eh=52;off=eh;so=off+len(d);so2=(so+len(names)+3)&~3
E=b'\x7fELF\x01\x02\x01'+bytes(9)+struct.pack('>HHIIIIIHHHHHH',2,20,1,base,0,so2,0,52,0,0,40,3,2)
S=bytes(40)+struct.pack('>10I',1,1,0x10000006,base,off,len(d),0,0,4,0)+struct.pack('>10I',7,3,0,0,so,len(names),0,0,1,0)
open(out,'wb').write(E+d+names+bytes(so2-so-len(names))+S)
