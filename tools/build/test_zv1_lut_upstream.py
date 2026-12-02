#!/usr/bin/env python3
"""Execute the adapted upstream static boot injector using its ARM test harness."""
import importlib.util
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import sys
import struct
from elftools.elf.elffile import ELFFile

from build_zv1_lut import ROOT


def test_ui(m,Boot,out):
    from unicorn import UC_HOOK_CODE
    from unicorn.arm_const import UC_ARM_REG_R0,UC_ARM_REG_R1,UC_ARM_REG_R2,UC_ARM_REG_R3,UC_ARM_REG_R4,UC_ARM_REG_R7,UC_ARM_REG_R10,UC_ARM_REG_SP,UC_ARM_REG_LR,UC_ARM_REG_PC
    recipes=m.fixture_recipes()
    boot=Boot(m.pack_bundle(recipes),m.pack_config('fixture-01','fixture-01',(0,0,0,0,0,10)))
    assert boot.run()==0,boot.logs
    u=boot.u;view=m.VIEW;obj=0x30000000
    u.mem_map(view,0xe00000);u.mem_map(obj,0x900000);u.mem_map(boot.preload_base,len(boot.preload_memory))
    original=ELFFile(io.BytesIO(m.ORIGINAL))
    for segment in original.iter_segments():
        if segment['p_type']=='PT_LOAD':u.mem_write(view+segment['p_vaddr'],segment.data())
    for address,size in [(0x7f4d30,16),(0x7f572c,8),(0x867140,8),(0x865b88,10),(0x864844,8),(0x7f50cc,14)]:
        u.mem_write(view+address,bytes(boot.memory[address:address+size]))
    u.mem_write(boot.preload_base,bytes(boot.preload_memory))
    manifest=json.loads((out/'src/lut_view/build/manifest.json').read_text())
    link=int(manifest['link_base'],16);lv=boot.preload_base+boot.arena+0x1400
    def address(symbol):return lv+int(manifest['symbols'][symbol],16)-link
    state=address('g_lv');stack=0x700f0000;returned=0x70001000
    button=stack-0x4000;owner=stack-0x1200;leaf=stack-0x1100
    u.mem_write(button+0x154,struct.pack('<I',owner))
    u.mem_write(button+0x15c,struct.pack('<II',owner,owner+0x200))
    calls=[];belt=[1]
    def native(uc,pc,size,unused):
        if not (view<=pc<view+0xe00000 or obj<=pc<obj+0x900000):return
        a=uc.reg_read(UC_ARM_REG_R0);b=uc.reg_read(UC_ARM_REG_R1);result=0
        calls.append((pc,a,b))
        if pc==view+0x187340:result=belt[0]
        elif pc==view+0x59b748:result=-1  # No ISP in this offline UI harness.
        uc.reg_write(UC_ARM_REG_R0,result&0xffffffff)
        uc.reg_write(UC_ARM_REG_PC,uc.reg_read(UC_ARM_REG_LR))
    u.hook_add(UC_HOOK_CODE,native)
    def invoke(symbol,a=0,b=0,c=0,d=0,end=returned):
        u.reg_write(UC_ARM_REG_SP,stack);u.reg_write(UC_ARM_REG_LR,returned|1)
        for reg,value in [(UC_ARM_REG_R0,a),(UC_ARM_REG_R1,b),(UC_ARM_REG_R2,c),(UC_ARM_REG_R3,d)]:u.reg_write(reg,value)
        u.emu_start(address(symbol)|1,end,count=1000000)
        assert u.reg_read(UC_ARM_REG_PC)==end,(symbol,hex(u.reg_read(UC_ARM_REG_PC)))
    def word(offset):return struct.unpack('<I',u.mem_read(state+offset,4))[0]
    rows=view+0xcf8418;stock_rows=bytes(u.mem_read(rows,19*40))
    da=struct.unpack('<I',u.mem_read(address('lv_da_ctx_addr'),4))[0]
    u.mem_write(leaf+0xc,struct.pack('<III',da,0,4))
    def enter():
        invoke('lv_before_enter',button,leaf,da)
        assert word(4)==1 and calls[-1]==(obj+0x41ba04,32,0)
        assert all(bytes(u.mem_read(rows+i*40,5))==bytes(5) for i in range(word(20)))
    def action(n):invoke('lv_on_action',button,n)
    def exit_view():
        invoke('lv_on_exit',button)
        assert word(4)==0 and bytes(u.mem_read(rows,19*40))==stock_rows
    enter();assert word(12)==1
    invoke('lv_on_cursor',button,0,0);assert u.reg_read(UC_ARM_REG_R0)==1
    action(0)
    visibility=[x for x in calls if x[0]==view+0x865f28]
    assert len(visibility)==19
    belt[0]=0;action(16);assert word(16)==0 and boot.applied[-1][0]==0
    belt[0]=2;action(16);assert word(16)==2 and boot.applied[-1][0]==2
    action(1);assert word(12)==2 and calls[-1]==(view+0x182308,button,32)
    saved=boot.files[m.DATA+'zvc.cfg'];assert saved[8:40].split(b'\0')[0]==b'fixture-02'
    exit_view()
    enter();belt[0]=1;action(16);action(5);action(7)
    action(13);assert word(12)==word(16)==2 and boot.files[m.DATA+'zvc.cfg']==saved
    exit_view()
    enter();belt[0]=1;action(16)
    normal_dispatch=boot.dispatch
    def fail_sync(n,a,b,c,e):
        if n==118 and boot.fds[a][0].endswith('zvc.cfg.new'):return -5
        return normal_dispatch(n,a,b,c,e)
    boot.dispatch=fail_sync;action(1)
    assert word(12)==2 and word(8)==0 and boot.files[m.DATA+'zvc.cfg']==saved
    boot.dispatch=normal_dispatch;action(13);exit_view()
    report={'status':'arm_menu_logic_passed','cases':['open native view 32','19 leaf rows','saved cursor','visible row bounds','off','preview switch','save stable look ID','restore native row table','cancel drafts','failed save retains prior selection'],
            'native_sdk_calls_simulated':True,'isp_simulated':True,'visual_verified':False,
            'lut_view_sha256':hashlib.sha256((out/'prebuilt/lut_view.bin').read_bytes()).hexdigest()}
    (out/'ui-tests.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2))


def test():
    upstream=ROOT/'vendor/custom-lut'
    out=ROOT/'build_out/zv1-lut-upstream'
    fixtures=out/'fixtures/ui';fixtures.mkdir(parents=True,exist_ok=True)
    shutil.copy2(ROOT/'firmware/zv1-2.01/firmware.tar_unpacked/0700_part_image/dev/nflasha15_unpacked/lib/viewUnified2.so',fixtures/'viewUnified2.so')
    os.environ['ZVC_ARM_FIXTURES']=str(fixtures.parent)
    os.environ['ZVC_ARM_BUILD']=str(out/'src')
    sys.path[:0]=[str(upstream/'src/zvc_boot'),str(upstream/'tools')]
    spec=importlib.util.spec_from_file_location('upstream_boot_tests',upstream/'src/zvc_boot/test_boot_arm.py')
    m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
    m.PUBLISHED=out
    original_class=m.Boot
    class Zv1Boot(original_class):
        def __init__(self,*args,**kwargs):
            super().__init__(*args,**kwargs)
            self.files['/version.txt']=b'29114_04.2021031701'
            self.preload_base=0x31000000
            self.files[f'/proc/{m.PID}/maps']+=(
                b'31000000-31008000 r-xp 00000000 00:00 3 /setting/zvc/libzvc_preload.so\n')
            raw=(out/'prebuilt/libzvc_preload.so').read_bytes()
            elf=ELFFile(io.BytesIO(raw))
            self.preload_memory=bytearray(0x20000)
            for segment in elf.iter_segments():
                if segment['p_type']=='PT_LOAD':
                    self.preload_memory[segment['p_vaddr']:segment['p_vaddr']+segment['p_filesz']]=segment.data()
            self.original_preload_memory=bytes(self.preload_memory)
            self.arena=elf.get_section_by_name('.symtab').get_symbol_by_name('zvc_menu_arena')[0]['st_value']
        def dispatch(self,call,a,b,c,e):
            if call in (180,181) and self.preload_base<=e<self.preload_base+len(self.preload_memory):
                offset=e-self.preload_base
                assert offset+c<=len(self.preload_memory)
                if call==180:self.u.mem_write(b,bytes(self.preload_memory[offset:offset+c]))
                else:
                    assert self.stopped
                    self.writes+=1
                    if self.writes==self.fail_write:c//=2
                    self.preload_memory[offset:offset+c]=bytes(self.u.mem_read(b,c))
                return c
            return super().dispatch(call,a,b,c,e)
    m.Boot=Zv1Boot
    m.GATES=(0x7f4d30,0x7f572c,0x867140,0x865b88,0x864844,0x7f50cc,0x7f40b2,0x9f0cf0,0x9f0d70)
    m.test_install_paths()
    count=5
    bundle=m.pack_bundle(m.fixture_recipes()[:2])
    good=Zv1Boot(bundle)
    assert good.run()==0 and not good.stopped and good.kmod,good.logs
    assert all(good.memory[a:a+4]!=m.ORIGINAL[a:a+4] for a in m.GATES)
    assert b'release active' in good.logs
    count+=1
    for i in range(1,12):
        bad=Zv1Boot(bundle,fail_write=i)
        assert bad.run()!=0 and not bad.stopped and bytes(bad.memory)==m.ORIGINAL,(i,bad.logs)
        assert bytes(bad.preload_memory)==bad.original_preload_memory
        count+=1
    for site in m.GATES:
        bad=Zv1Boot(bundle);bad.memory[site]^=1;before=bytes(bad.memory)
        assert bad.run()!=0 and not bad.stopped and not bad.kmod and bytes(bad.memory)==before
        count+=1
    for position in (0,511,11999):
        bad=Zv1Boot(bundle);bad.preload_memory[bad.arena+position]=1
        assert bad.run()!=0 and not bad.kmod and not bad.writes
        count+=1
    for ordinal in (1,2):
        bad=Zv1Boot(bundle,fail_guard=ordinal)
        assert bad.run()!=0 and not bad.stopped and bytes(bad.memory)==m.ORIGINAL
        count+=1
    bad=Zv1Boot(bundle);bad.files['/version.txt']=b'30110_05.2025031501'
    assert bad.run()!=0 and not bad.kmod and not bad.writes
    count+=1
    native=Zv1Boot(bundle);native.memory[0x9d7564]=0xa5
    assert native.run()==0 and native.memory[0x9d7564]==0xa5
    count+=1
    report={'status':'upstream_arm_boot_cases_passed','scenarios':count,
            'scope':'static loader, journal rollback, version and original-byte gates; kernel syscalls simulated',
            'menu_interaction_verified':False,'preload_on_device_verified':False,'installable':False,
            'plugin_arena_rollback_verified':True,'native_zero_region_untouched':True,
            'files_sha256':{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in (out/'prebuilt').iterdir() if p.name!='manifest.json'}}
    (out/'arm-tests.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2))
    test_ui(m,Zv1Boot,out)


if __name__=='__main__':test()
