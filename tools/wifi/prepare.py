"""Derive and emulate the ZV-1 menu change; never accesses a camera."""
from pathlib import Path
import hashlib,json,struct,io
from elftools.elf.elffile import ELFFile
from unicorn import Uc,UC_ARCH_ARM,UC_MODE_THUMB,UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_R0,UC_ARM_REG_R1,UC_ARM_REG_SP,UC_ARM_REG_LR,UC_ARM_REG_PC

OUT=Path(__file__).resolve().parents[2]/'build_out/wifi';OUT.mkdir(parents=True,exist_ok=True)
REPO=OUT.parents[1]
FW=REPO/'firmware/zv1-2.01/firmware.tar_unpacked/0700_part_image/dev/nflasha15_unpacked'
FACTORY='5b0152c3c936a26b2638023916bc739e2ec54804240296fe8f16af36d22cd11a'
raw=(FW/'lib/CautionConfig.so').read_bytes()
assert len(raw)==16453532 and hashlib.sha256(raw).hexdigest()==FACTORY
e=ELFFile(io.BytesIO(raw));symbols=list(e.get_section_by_name('.dynsym').iter_symbols())
names={s.name:s for s in symbols}
function=names['_ZN34CmnViewSettingNodeWiFiSettingPage111_getSubNodeEv']
def offset(v):
    for seg in e.iter_segments():
        if seg['p_type']=='PT_LOAD' and seg['p_vaddr']<=v<seg['p_vaddr']+seg['p_filesz']:
            return v-seg['p_vaddr']+seg['p_offset']
    raise ValueError(hex(v))
v=function['st_value']&~1
assert v==0xcafacc
table_vma=0xcafaf8
assert raw[offset(table_vma)-4:offset(table_vma)]==bytes.fromhex('dfe803f0')
selector=0x54
patch_offset=offset(table_vma)+selector-0x4c
original=raw[patch_offset]
target=(0xcafb0e-table_vma)//2
assert (patch_offset,original,target)==(0xcafb00,0x15,0x0b)
patched=bytearray(raw);patched[patch_offset]=target;patched=bytes(patched)
assert [i for i,(a,b) in enumerate(zip(raw,patched)) if a!=b]==[patch_offset]

BASE=0x10000000;SCRATCH=0x30000000;OBJECT=SCRATCH+0x1000;STOP=SCRATCH
def emulator(image):
    u=Uc(UC_ARCH_ARM,UC_MODE_THUMB)
    end=max(s['p_vaddr']+s['p_memsz'] for s in e.iter_segments() if s['p_type']=='PT_LOAD')
    u.mem_map(BASE,(end+4095)&~4095)
    for seg in e.iter_segments():
        if seg['p_type']=='PT_LOAD':u.mem_write(BASE+seg['p_vaddr'],image[seg['p_offset']:seg['p_offset']+seg['p_filesz']])
    for rel in e.get_section_by_name('.rel.dyn').iter_relocations():
        addr=BASE+rel['r_offset'];kind=rel['r_info_type'];index=rel['r_info_sym']
        current=struct.unpack('<I',u.mem_read(addr,4))[0]
        if kind==23:value=BASE+current
        elif kind in (2,21) and index and symbols[index]['st_shndx']!='SHN_UNDEF':
            value=BASE+symbols[index]['st_value']+(current if kind==2 else 0)
        else:continue
        u.mem_write(addr,struct.pack('<I',value))
    u.mem_map(SCRATCH,0x20000)
    context={'selector':0,'error':0,'calls':0}
    def hook(uc,address,size,data):
        if address==BASE+0xaa4c08:
            assert uc.reg_read(UC_ARM_REG_R0)==0x01070316
            uc.mem_write(uc.reg_read(UC_ARM_REG_R1),bytes([context['selector']]))
            uc.reg_write(UC_ARM_REG_R0,context['error']);context['calls']+=1
            uc.reg_write(UC_ARM_REG_PC,uc.reg_read(UC_ARM_REG_LR))
    u.hook_add(UC_HOOK_CODE,hook)
    def run(selector,error=0):
        context.update(selector=selector,error=error,calls=0)
        u.mem_write(OBJECT,b'\xaa'*40)
        u.reg_write(UC_ARM_REG_SP,SCRATCH+0x1f000);u.reg_write(UC_ARM_REG_LR,STOP|1);u.reg_write(UC_ARM_REG_R0,OBJECT)
        u.emu_start(BASE+function['st_value'],STOP,count=200)
        assert context['calls']==1 and u.reg_read(UC_ARM_REG_PC)==STOP
        ptr,count=struct.unpack('<II',u.mem_read(OBJECT+4,8))
        return ptr,count
    return run
before=emulator(raw);after=emulator(patched)
cases=[]
for value in range(256):
    a,b=before(value),after(value)
    if value==selector:
        assert a==(BASE+names['cmnViewSettingNodesWiFiSettingPage1TypeYF']['st_value'],4)
        assert b==(BASE+names['cmnViewSettingNodesWiFiSettingPage1Type01']['st_value'],5)
    else:assert a==b
    cases.append({'selector':value,'before':[hex(a[0]-BASE),a[1]],'after':[hex(b[0]-BASE),b[1]]})
for value in (0,selector,255):assert before(value,1)==after(value,1)==(0xaaaaaaaa,0xaaaaaaaa)

# The actual gate is a zero-test: 00 sets the blocking flag, 01 clears it.
view=(FW/'lib/viewUnified2.so').read_bytes()
assert view[0x6fe008:0x6fe00c]==struct.pack('<I',0x01071c54)
assert hashlib.sha256(view).hexdigest()=='6df626f5ea17970ddd48aeca52eeb924d119b22b8ed491ee643c907b033a840e'
assert view[0x6fdfe4:0x6fdfea]==bytes.fromhex('084801f8014d')
gate=Uc(UC_ARCH_ARM,UC_MODE_THUMB);gate.mem_map(BASE,0x800000);gate.mem_write(BASE,view[:0x800000]);gate.mem_map(SCRATCH,0x20000)
gate_context={'value':0,'error':0}
def gate_hook(uc,address,size,data):
    if address==BASE+0x181a90:
        assert uc.reg_read(UC_ARM_REG_R0)==0x01071c54
        uc.mem_write(uc.reg_read(UC_ARM_REG_R1),bytes([gate_context['value']]))
        uc.reg_write(UC_ARM_REG_R0,gate_context['error']);uc.reg_write(UC_ARM_REG_PC,uc.reg_read(UC_ARM_REG_LR))
gate.hook_add(UC_HOOK_CODE,gate_hook)
gate_cases=[]
for value,error,expected in [(0,0,1),(1,0,0),(2,0,0),(1,1,0)]:
    gate_context.update(value=value,error=error)
    gate.reg_write(UC_ARM_REG_SP,SCRATCH+0x1f000);gate.reg_write(UC_ARM_REG_LR,STOP|1)
    gate.emu_start(BASE+0x6fdfd9,STOP,count=100)
    result=gate.reg_read(UC_ARM_REG_R0);assert result==expected
    gate_cases.append({'value':value,'read_error':error,'result':result})

manifest={'model':'ZV-1','firmware':'2.01','version':'29114_04.2021031701','target':'/usr/lib/CautionConfig.so',
          'size':len(raw),'factory_sha256':FACTORY,'patched_sha256':hashlib.sha256(patched).hexdigest(),
          'offset':hex(patch_offset),'original_byte':f'{original:02x}','patched_byte':f'{target:02x}',
          'menu_before':'TypeYF / 4 items','menu_after':'Type01 / 5 items',
          'selector_property_unchanged':'0x01070316=54','property_changes':{'0x01071C54':{'expected':'00','value':'01'},'0x00A5000B':{'expected':'09','value':'02'},'0x00A5000C':{'expected':'09','value':'16'}},
          'country_of_use':'China mainland','menu_emulation_cases':len(cases)+3,'frequency_gate_cases':gate_cases,
          'hardware_patch_applied':False}
(OUT/'CautionConfig.patched.so').write_bytes(patched)
(OUT/'candidate.json').write_text(json.dumps(manifest,indent=2))
(OUT/'menu-emulation.json').write_text(json.dumps(cases,indent=2))
print(json.dumps(manifest,indent=2))
