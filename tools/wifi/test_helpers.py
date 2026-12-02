"""Execute the adapted upstream ARM byte writers with simulated Linux syscalls."""
import io,json,struct,hashlib
from pathlib import Path
from elftools.elf.elffile import ELFFile
from unicorn import Uc,UC_ARCH_ARM,UC_MODE_ARM,UC_HOOK_INTR
from unicorn.arm_const import UC_ARM_REG_R0,UC_ARM_REG_R1,UC_ARM_REG_R2,UC_ARM_REG_R7
P=Path(__file__).resolve().parents[2]/'build_out/wifi'
manifest=json.loads((P/'candidate.json').read_text())
offset=int(manifest['offset'],0);results=[]
for name,old,new in [('patch',0x15,0x0b),('restore',0x0b,0x15)]:
 for scenario,expected_exit in [('normal',0),('open_error',10),('seek_error',11),('short_read',12),('wrong_byte',13),('short_write',14),('sync_error',15),('verify_error',16)]:
  blob=(P/(name+'.arm')).read_bytes();e=ELFFile(io.BytesIO(blob));u=Uc(UC_ARCH_ARM,UC_MODE_ARM)
  segments=[s for s in e.iter_segments() if s['p_type']=='PT_LOAD'];lo=min(s['p_vaddr'] for s in segments)&~4095;hi=(max(s['p_vaddr']+s['p_memsz'] for s in segments)+4095)&~4095
  u.mem_map(lo,hi-lo)
  for s in segments:u.mem_write(s['p_vaddr'],s.data())
  f={'position':0,'byte':0xff if scenario=='wrong_byte' else old,'writes':0,'exit':None,'reads':0}
  def syscall(uc,number,user_data):
   n=uc.reg_read(UC_ARM_REG_R7);a,b,c=[uc.reg_read(r) for r in (UC_ARM_REG_R0,UC_ARM_REG_R1,UC_ARM_REG_R2)]
   if n==1:f['exit']=a;uc.emu_stop();return
   if n==5:
    assert bytes(uc.mem_read(a,26)).split(b'\0')[0]==b'/usr/lib/CautionConfig.so' and b==2 and c==0
    result=0xffffffff if scenario=='open_error' else 3
   elif n==19:
    assert a==3 and c==0 and b==offset
    f['position']=b;result=0xffffffff if scenario=='seek_error' else b
   elif n==3:
    assert a==3 and c==1 and f['position']==offset
    f['reads']+=1
    value=old if scenario=='verify_error' and f['writes'] else f['byte']
    uc.mem_write(b,bytes([value]));result=0 if scenario=='short_read' else 1;f['position']+=result
   elif n==4:
    assert a==3 and c==1 and f['position']==offset
    value=uc.mem_read(b,1)[0];assert value==new
    result=0 if scenario=='short_write' else 1
    if result:f['byte']=value;f['writes']+=1;f['position']+=1
   elif n==118:assert a==3;result=0xffffffff if scenario=='sync_error' else 0
   elif n==6:assert a==3;result=0
   else:raise AssertionError(n)
   uc.reg_write(UC_ARM_REG_R0,result)
  u.hook_add(UC_HOOK_INTR,syscall)
  u.emu_start(e.header['e_entry'],0,count=1000)
  assert f['exit']==expected_exit
  assert f['writes']==(1 if scenario in ['normal','sync_error','verify_error'] else 0)
  if scenario=='normal':assert f['byte']==new
  results.append({'helper':name,'scenario':scenario,'exit_code':f['exit'],'writes':f['writes'],'passed':True})
manifest['helpers']={n:{'sha256':hashlib.sha256((P/(n+'.arm')).read_bytes()).hexdigest(),'bytes':(P/(n+'.arm')).stat().st_size} for n in ['patch','restore']}
manifest['helper_emulation_passed']=True
(P/'candidate.json').write_text(json.dumps(manifest,indent=2))
(P/'helper-tests.json').write_text(json.dumps(results,indent=2))
print('16 actual ARM writer success/refusal/failure cases passed')
