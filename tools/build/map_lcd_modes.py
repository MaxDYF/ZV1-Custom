"""Map ZV-1 LCD mode getters and template copies, without enabling any writes."""
from pathlib import Path
import hashlib,json,struct
from capstone import Cs,CS_ARCH_ARM,CS_MODE_THUMB
from unicorn import Uc,UC_ARCH_ARM,UC_MODE_THUMB,UC_HOOK_MEM_READ,UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_R0,UC_ARM_REG_R1,UC_ARM_REG_R2,UC_ARM_REG_SP,UC_ARM_REG_LR,UC_ARM_REG_PC
ROOT=Path(__file__).resolve().parents[2]
BASE=0x635c6000
FW_SHA='48db9510ba1ae2e21b68b2db932755de1e6b83c47f6be084e18eddacd85912aa'

def main():
    raw=(ROOT/'firmware/zv1-2.01/firmware.tar_unpacked/0700_part_image/dev/nflasha3_unpacked/av-cam.bin').read_bytes()
    if hashlib.sha256(raw).hexdigest()!=FW_SHA:raise ValueError('Unsupported firmware')
    u=Uc(UC_ARCH_ARM,UC_MODE_THUMB);u.mem_map(BASE,(len(raw)+4095)&~4095);u.mem_write(BASE,raw)
    u.mem_map(0x20000000,0x10000);u.mem_map(0x30000000,4096)
    u.mem_write(0x6455fd67,b'\1');u.mem_write(0x6455f663,b'\1')
    reads=[];copies=[]
    u.hook_add(UC_HOOK_MEM_READ,lambda uc,access,address,size,value,data:reads.append((address,size)) if address>=0x64000000 else None)
    def call(address):
        u.reg_write(UC_ARM_REG_R0,0x20001000);u.reg_write(UC_ARM_REG_SP,0x2000f000);u.reg_write(UC_ARM_REG_LR,0x30000001)
        u.emu_start(address|1,0x30000000,count=10000)
    slots=[]
    for kind,entries in [('matrix',[0x63a8e330,0x63a8e3c4,0x63a8e418,0x63a8e46c,0x63a8e4c0]),('lut',[0x63a8e790,0x63a8e810,0x63a8e87c,0x63a8e8e8,0x63a8e954])]:
        for index,address in enumerate(entries):
            reads.clear();call(address);assert u.reg_read(UC_ARM_REG_PC)==0x30000000
            values=sorted(set(a for a,size in reads if size==2));assert len(values)==(9 if kind=='matrix' else 99)
            slots.append({'kind':kind,'slot':index,'getter':address,'address':min(values),'size':18 if kind=='matrix' else 226,
                          'original':raw[address-BASE:address-BASE+8].hex()})
    targets={s['address']-(42 if s['kind']=='matrix' else 0):s['kind'] for s in slots}
    md=Cs(CS_ARCH_ARM,CS_MODE_THUMB)
    def memcpy_stop(uc,pc,size,data):
        copies.append(tuple(uc.reg_read(r) for r in (UC_ARM_REG_R0,UC_ARM_REG_R1,UC_ARM_REG_R2)));uc.emu_stop()
    u.hook_add(UC_HOOK_CODE,memcpy_stop,begin=0x63aff4a8,end=0x63aff4a8)
    records=[]
    # This range contains the original VPH template selection/copy routine.
    # Every accepted record must execute to its actual native memcpy call.
    for address in range(0x63a89bfc,0x63a8d300,2):
        off=address-BASE;a,c=struct.unpack_from('<HH',raw,off)
        if a==0xf8df and c>>12==0:literal=((address+4)&~3)+(c&4095);width=4
        elif a&0xff00==0x4800:literal=((address+4)&~3)+(a&255)*4;width=2
        else:continue
        add=next((i for i in md.disasm(raw[off+width:off+20],address+width) if i.mnemonic=='add' and i.op_str=='r0, pc'),None)
        if not add:continue
        target=(struct.unpack_from('<I',raw,literal-BASE)[0]+add.address+4)&0xffffffff
        if target not in targets:continue
        copies.clear()
        # A few panel branches load flag pointers before the destination.
        # Include that straight-line prelude, rather than inheriting stale r2/r3.
        start=address
        for prior in range(address-16,address,2):
            ins=list(md.disasm(raw[prior-BASE:off+width],prior))
            if ins and ins[-1].address==address and any(i.mnemonic=='blx' and i.op_str=='#0x63aff4a8' for i in ins[:-1]):
                start=max(i.address+i.size for i in ins[:-1] if i.mnemonic=='blx' and i.op_str=='#0x63aff4a8')
                break
        try: call(start)
        except Exception as error:
            raise ValueError('Native copy candidate failed at '+hex(address)+' PC='+hex(u.reg_read(UC_ARM_REG_PC))) from error
        if len(copies)!=1:raise ValueError('Unresolved native copy at '+hex(address))
        dest,source,size=copies[0];kind=targets[target]
        if dest!=target or size!=(112 if kind=='matrix' else 256) or not BASE<=source<=BASE+len(raw)-size:
            raise ValueError('Unexpected copy ABI at '+hex(address))
        records.append({'instruction':address,'destination':dest,'source':source,'bytes':size,'kind':kind})
    unique={(r['kind'],r['source']) for r in records}
    regions=[{'kind':s['kind'],'address':s['address'],'size':s['size'],'slot':s['slot']} for s in slots]
    regions += [{'kind':k,'address':a+(42 if k=='matrix' else 0),'size':18 if k=='matrix' else 226,'slot':None} for k,a in sorted(unique)]
    gates=[{'address':s['getter'],'original':s['original']} for s in slots]
    selectors=[]
    for name,address in [('panel_selector',0x63a83908),('template_selector',0x63aa02e4),('panel_variant',0x63a83a18)]:
        reads.clear();call(address)
        if u.reg_read(UC_ARM_REG_PC)!=0x30000000:raise ValueError('Selector did not return')
        for index,(source,size) in enumerate(sorted(set(reads))):
            selectors.append({'kind':'selector','name':name+'_'+str(index),'address':source,'size':size,'slot':None})
        gates.append({'address':address,'original':raw[address-BASE:address-BASE+8].hex()})
    regions+=selectors
    report={'status':'native_getters_and_copy_abi_verified_read_only','firmware_sha256':FW_SHA,'slots':slots,'copies':records,
      'regions':regions,'gates':gates,'runtime_writes_enabled':False,
      'unresolved':['live panel selector and active template set','LCD versus external-output routing','mode-transition capture and owner acceptance']}
    out=ROOT/'build_out/enhancements';out.mkdir(parents=True,exist_ok=True)
    (out/'lcd-modes.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({'status':report['status'],'getters':len(slots),'copy_paths':len(records),'unique_template_regions':len(unique),'probe_regions':len(regions),'writes_enabled':False},indent=2))
if __name__=='__main__':main()
