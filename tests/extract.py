"""python3 extract.py file.VBF out.bin  -  pulls the main flash block (0x10000 - 0x1FFFFF) out of a VBF"""
import sys
d=open(sys.argv[1],'rb').read();open(sys.argv[2],'wb').write(d[743:743+0x1F0000])
