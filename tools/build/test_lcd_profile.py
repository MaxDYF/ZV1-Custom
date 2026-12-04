"""Execute original ZV-1 LCD getters/writers in ARM emulation. No device I/O."""
from pathlib import Path
import hashlib,json,re,struct
from unicorn import Uc,UC_ARCH_ARM,UC_MODE_THUMB,UC_HOOK_MEM_WRITE
from unicorn.arm_const import UC_ARM_REG_R0,UC_ARM_REG_SP,UC_ARM_REG_LR,UC_ARM_REG_PC

ROOT=Path(__file__).resolve().parents[2]
def main():
    raw=(ROOT/'firmware/zv1-2.01/firmware.tar_unpacked/0700_part_image/dev/nflasha3_unpacked/av-cam.bin').read_bytes()
    sha=hashlib.sha256(raw).hexdigest()
    assert sha=='48db9510ba1ae2e21b68b2db932755de1e6b83c47f6be084e18eddacd85912aa'
    base=0x635c6000
    expected={
      'LCD_ACTIVE':(0x63aa4ab4,0x63aa4aae,0),
      'LCD_ENABLE':(0x63a8e3a8,0x63a8e332,0),
      'LCD_SUB_ENABLE':(0x63a8e3ac,0x63a8e33c,0),
      'LCD_OVERRIDE':(0x63a8e3b0,0x63a8e346,0),
      'LCD_MATRIX':(0x63a8e3bc,0x63a8e360,0x2a),
      'LCD_LUT':(0x63a8e80c,0x63a8e7a6,0),
      'LCD_DIRTY':(0x63a78550,0x63a782b8,0xc28),
      'LCD_DIRTY_SLOT':(0x63a78550,0x63a782b8,0xc2c)}
    header=(ROOT/'src/enhancements/zv1_lcd_profile.h').read_text()
    p={k:int(v,16) for k,v in re.findall(r'#define (LCD_\w+) (0x[0-9a-f]+)u',header)}
    for name,(literal,addpc,offset) in expected.items():
        derived=(struct.unpack_from('<I',raw,literal-base)[0]+addpc+4+offset)&0xffffffff
        assert derived-0x60000000==p[name],name
    u=Uc(UC_ARCH_ARM,UC_MODE_THUMB);u.mem_map(base,(len(raw)+4095)&~4095);u.mem_write(base,raw)
    u.mem_map(0x20000000,0x10000);u.mem_map(0x30000000,4096);u.mem_map(0xf3445000,4096)
    def call(addr,arg):
        u.reg_write(UC_ARM_REG_R0,arg);u.reg_write(UC_ARM_REG_SP,0x2000f000);u.reg_write(UC_ARM_REG_LR,0x30000001)
        u.emu_start(addr|1,0x30000000,count=10000)
        assert u.reg_read(UC_ARM_REG_PC)==0x30000000
    u.mem_write(p['LCD_ENABLE']+0x60000000,b'\1');u.mem_write(p['LCD_SUB_ENABLE']+0x60000000,b'\1')
    matrix=struct.pack('<9H',512,1,2,3,512,5,6,7,512)
    u.mem_write(p['LCD_MATRIX']+0x60000000,matrix)
    call(0x63a8e330,0x20001000);assert bytes(u.mem_read(0x20001000,18))==matrix
    channels=[struct.pack('<33H',*[i*60+c for i in range(33)]) for c in range(3)]
    for ch,data in enumerate(channels):u.mem_write(p['LCD_LUT']+0x60000000+ch*80,data)
    call(0x63a8e790,0x20002000);assert bytes(u.mem_read(0x20002000,198))==b''.join(channels)
    writes=[]
    u.hook_add(UC_HOOK_MEM_WRITE,lambda uc,access,address,size,value,data:writes.append((address,size,value)))
    call(0x63dda200,0x20001000)
    assert len(writes)==11 # two stack saves plus nine matrix writes
    regs=[a for a,n,v in writes if a>=0xf0000000];assert len(regs)==9 and all(0xf3445300<=a<=0xf3445310 for a in regs)
    writes.clear();call(0x63dda298,0x20002000)
    regs=[a for a,n,v in writes if a>=0xf0000000];assert len(regs)==99 and all(0xf3445400<=a<=0xf34454e0 for a in regs)
    out=ROOT/'build_out/enhancements';out.mkdir(exist_ok=True,parents=True)
    report={'status':'native_lcd_profile_arm_verified','av_cam_sha256':sha,
       'profile_sha256':hashlib.sha256((ROOT/'src/enhancements/zv1_lcd_profile.h').read_bytes()).hexdigest(),'physical_ram':{k:hex(v) for k,v in p.items()},
       'checks':['eight PIC address derivations','native MatrixA getter','native 80-to-66 byte channel stride conversion','nine MatrixA register writes','99 channel LUT writes'],
       'hardware_verified':False,'lcd_output_target_slot':0,'source_template_evidence':'lcd-template-profile.json'}
    (out/'lcd-profile.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
if __name__=='__main__':main()
