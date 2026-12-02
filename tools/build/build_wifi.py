from pathlib import Path
import sys,subprocess,hashlib,json
from build_zv1_lut import ROOT,Toolchain
out=ROOT/'build_out/wifi';out.mkdir(parents=True,exist_ok=True)
tc=Toolchain()
for name in ['patch','restore']:
 source=ROOT/'tools/wifi'/(name+'.s');obj=out/(name+'.o');elf=out/(name+'.arm')
 tc.run('as','-march=armv7-a','-o',tc.path(obj),tc.path(source))
 tc.run('ld','-Ttext=0x10000','-e','_start','-o',tc.path(elf),tc.path(obj))
subprocess.run([sys.executable,str(ROOT/'tools/wifi/prepare.py')],check=True)
subprocess.run([sys.executable,str(ROOT/'tools/wifi/test_helpers.py')],check=True)
subprocess.run([sys.executable,str(ROOT/'tools/wifi/test_install.py')],check=True)
