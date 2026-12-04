"""Bind LCD template banks to the pinned native ZV-1 copy dispatcher."""
import json, struct, hashlib
from pathlib import Path
from unicorn import Uc,UC_ARCH_ARM,UC_MODE_THUMB,UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_R0,UC_ARM_REG_R1,UC_ARM_REG_R2,UC_ARM_REG_SP,UC_ARM_REG_LR,UC_ARM_REG_PC
from map_lcd_modes import ROOT,BASE,FW_SHA,main as map_modes

def main():
    map_modes()
    raw=(ROOT/'firmware/zv1-2.01/firmware.tar_unpacked/0700_part_image/dev/nflasha3_unpacked/av-cam.bin').read_bytes()
    assert hashlib.sha256(raw).hexdigest()==FW_SHA
    report=json.loads((ROOT/'build_out/enhancements/lcd-modes.json').read_text())
    rows=report['copies'];pairs=[]
    for i,row in enumerate(rows):
        if row['kind']=='matrix' and row['destination']==0x6450042e:
            lut=rows[i+1]
            assert lut['kind']=='lut' and lut['destination']==0x64502be8
            pairs.append((row['source'],lut['source']))
    assert len(pairs)==65 and len(set(pairs))==65
    def payload_ranges(m,l):return [(m+42,m+60)]+[(l+c*80,l+c*80+66) for c in range(3)]
    slot_m=[s['address']-42 for s in report['slots'] if s['kind']=='matrix']
    slot_l=[s['address'] for s in report['slots'] if s['kind']=='lut']
    destinations=[region for m,l in zip(slot_m,slot_l) for region in payload_ranges(m,l)]
    occupied=[]
    for m,l in pairs:
        for lo,hi in payload_ranges(m,l):
            assert all(hi<=a or lo>=b for a,b in destinations+occupied),'Template aliases an output slot/another template'
            occupied.append((lo,hi))
    # Execute the original dispatcher: only the three selector functions and
    # memcpy are supplied by the harness. Branches and address arithmetic are native.
    u=Uc(UC_ARCH_ARM,UC_MODE_THUMB);u.mem_map(BASE,(len(raw)+4095)&~4095);u.mem_write(BASE,raw)
    u.mem_map(0x20000000,0x10000);u.mem_map(0x30000000,4096)
    selectors={};selected=[]
    def hook(uc,pc,size,unused):
        if pc in selectors:
            uc.reg_write(UC_ARM_REG_R0,selectors[pc]);uc.reg_write(UC_ARM_REG_PC,uc.reg_read(UC_ARM_REG_LR))
        elif pc==0x63aff4a8:
            dest,src,n=[uc.reg_read(r) for r in (UC_ARM_REG_R0,UC_ARM_REG_R1,UC_ARM_REG_R2)]
            if dest==0x6450042e and n==112:selected.append(src)
            if dest==0x64502be8 and n==256:selected.append(src);uc.emu_stop();return
            uc.reg_write(UC_ARM_REG_PC,uc.reg_read(UC_ARM_REG_LR))
    u.hook_add(UC_HOOK_CODE,hook)
    observed=[]
    for panel,variant,bank in [(0,0,0),(0,1,1),(1,0,2),(3,0,3),(2,0,4)]:
        seen=set()
        for mode in range(32):
            selectors.update({0x63a83908:panel,0x63aa02e4:mode,0x63a83a18:variant});selected.clear()
            u.reg_write(UC_ARM_REG_SP,0x2000f000);u.reg_write(UC_ARM_REG_LR,0x30000001)
            u.emu_start(0x63a89bfd,0x30000000,count=30000)
            if selected:
                assert len(selected)==2
                index=pairs.index(tuple(selected));assert index//16==bank,(panel,variant,mode,index)
                seen.add(index)
        assert len(seen)==(1 if bank==4 else 16),(bank,seen)
        observed.append({'panel':panel,'variant':variant,'bank':bank,'pairs':sorted(seen)})
    def pic(literal,add,extra=0):return (struct.unpack_from('<I',raw,literal-BASE)[0]+add+4+extra-0x60000000)&0xffffffff
    addresses={'LCD_PANEL':pic(0x63a83910,0x63a8390a),
      'LCD_VARIANT_FLAG':pic(0x63a9286c,0x63a9285e),
      'LCD_VARIANT_VALUE':pic(0x63a92870,0x63a92866,3),
      'LCD_VARIANT_FALLBACK':pic(0x63a83a34,0x63a83a2c)}
    h='/* Generated from pinned ZV-1 native dispatcher; no E10 addresses. */\n#pragma once\n'
    h+=''.join(f'#define {k} 0x{v:08x}u\n' for k,v in addresses.items())
    h+='static const struct {uint32_t matrix,lut;} lcd_sources[65]={\n'
    h+=''.join('{0x%08xu,0x%08xu},\n'%(m-0x60000000+42,l-0x60000000) for m,l in pairs)+'};\n'
    gates=[0x63a89bfc,0x63a83908,0x63a83a18,0x63a9285c,0x63aa4aac,0x63a8e330,0x63a8e790,0x63a782b6,0x63dda200,0x63dda298]
    h+='static const struct {uint32_t address;uint8_t bytes[16];} lcd_code_gates[]={\n'
    for a in gates:h+='{0x%08xu,{'%(a-0x60000000)+','.join(str(b) for b in raw[a-BASE:a-BASE+16])+'}},\n'
    h+='};\n'
    target=ROOT/'src/enhancements/zv1_lcd_templates.h';target.write_text(h)
    result={'status':'native_lcd_template_dispatch_verified','firmware_sha256':FW_SHA,'banks':observed,
            'generator_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            'template_payloads_disjoint_from_all_five_output_slots':True,
            'header_sha256':hashlib.sha256(target.read_bytes()).hexdigest(),'physical_hardware_verified':False}
    (ROOT/'build_out/enhancements/lcd-template-profile.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))
if __name__=='__main__':main()
