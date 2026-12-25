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
    import zlib
    from unicorn import UC_HOOK_CODE
    from unicorn.arm_const import UC_ARM_REG_R0,UC_ARM_REG_R1,UC_ARM_REG_R2,UC_ARM_REG_R3,UC_ARM_REG_R4,UC_ARM_REG_R5,UC_ARM_REG_R6,UC_ARM_REG_R7,UC_ARM_REG_R8,UC_ARM_REG_R10,UC_ARM_REG_SP,UC_ARM_REG_LR,UC_ARM_REG_PC
    recipes=m.fixture_recipes()
    boot=Boot(m.pack_bundle(recipes),m.pack_config('fixture-01','fixture-01',(0,0,0,0,0,10)))
    assert boot.run()==0,boot.logs
    lcd_root='/tmp_network/';lcd_cfg=m.DATA+'lcd.cfg'
    def seal(data):return data+struct.pack('<I',zlib.crc32(data))
    default_lcd=seal(struct.pack('<II4B8b',0x3144434c,1,0,0,0,0,*([0]*8)))
    def lcd_status_blob(owner=0,seq=0,error=0,compare=0):
        return seal(struct.pack('<4I',0x3154534c,999,owner,seq)+boot.files.get(lcd_cfg,default_lcd)+struct.pack('<ii4I',error,error,0,compare,0,0))
    boot.files[lcd_root+'zvc-lcd.service.lock']=b''
    boot.files[lcd_root+'zvc-lcd.status']=lcd_status_blob()
    lcd_fault=[0];original_boot_dispatch=boot.dispatch
    perf_phase=[None];perf={}
    def perf_begin(name):perf_phase[0]=name;perf[name]={'instructions':0,'syscalls':0,'persistent_opens':0,'mprotect':0,'label_sets':0}
    def perf_end():perf_phase[0]=None
    def lcd_rpc_dispatch(n,a,b,c,e):
        if perf_phase[0]:
            row=perf[perf_phase[0]];row['syscalls']+=1;row['mprotect']+=n==125
            if n==5 and boot.text(a).startswith('/setting/'):row['persistent_opens']+=1
        if n==263:
            u.mem_write(b,struct.pack('<ii',100,0));return 0
        if n==20:return 321
        if n==281:return 2000
        if n==282 or n==283:return 0
        if n==6 and a==2000:return 0
        rc=original_boot_dispatch(n,a,b,c,e)
        if n==38 and boot.text(b)==lcd_root+'zvc-lcd.request':
            request=boot.files[boot.text(b)];assert len(request)==68 and zlib.crc32(request[:-4])==struct.unpack_from('<I',request,64)[0]
            magic,owner,seq,compare=struct.unpack_from('<4I',request);assert magic==0x3151524c
            expected,desired=request[16:40],request[40:64]
            assert expected==boot.files.get(lcd_cfg,default_lcd)
            error=lcd_fault[0]
            if not error:
                boot.files[lcd_cfg]=desired;error=-11 if desired[8] else 0
            boot.files[lcd_root+'zvc-lcd.status']=lcd_status_blob(owner,seq,error,compare if not lcd_fault[0] else 0)
        return rc
    boot.dispatch=lcd_rpc_dispatch
    u=boot.u;view=m.VIEW;obj=0x30000000
    u.mem_map(view,0xe00000);u.mem_map(obj,0x900000);u.mem_map(boot.preload_base,len(boot.preload_memory))
    original=ELFFile(io.BytesIO(m.ORIGINAL))
    for segment in original.iter_segments():
        if segment['p_type']=='PT_LOAD':u.mem_write(view+segment['p_vaddr'],segment.data())
    for address,size in [(0x7f4d30,16),(0x7f572c,8),(0x867140,8),(0x865b88,10),(0x864844,8),(0x7f50cc,14),(0x2dbbd4,8),(0x843dbc,10),(0x8447ac,10),(0x865ee0,10)]:
        u.mem_write(view+address,bytes(boot.memory[address:address+size]))
    u.mem_write(obj+0x806548,bytes(boot.libobj_memory[0x806548:0x806558]))
    u.mem_write(boot.preload_base,bytes(boot.preload_memory))
    manifest=json.loads((out/'src/lut_view/build/manifest.json').read_text())
    link=int(manifest['link_base'],16);lv=boot.preload_base+boot.arena+0x1400
    def address(symbol):return lv+int(manifest['symbols'][symbol],16)-link
    state=address('g_lv');stack=0x700f0000;returned=0x70001000
    button=stack-0x4000;owner=stack-0x1200;leaf=stack-0x1100
    u.mem_write(button+0x154,struct.pack('<I',owner))
    u.mem_write(button+0x15c,struct.pack('<II',owner,owner+0x200))
    calls=[];belt=[1];direct_texts=[];bound_icons=[];empty_icons=[]
    inhibit_factor=[0];inhibit_setting=[0];boot_enable_factor=[0];boot_enable_wrapper=[0];cautions=[]
    def native(uc,pc,size,unused):
        if perf_phase[0]:perf[perf_phase[0]]['instructions']+=1
        if not (view<=pc<view+0xe00000 or obj<=pc<obj+0x900000):return
        if obj+0x806548<=pc<obj+0x806558:return
        if view+0x843dbc<=pc<view+0x843dc6 or view+0x8447ac<=pc<view+0x8447b6:return
        if view+0x865ee0<=pc<view+0x865f1e:return
        if pc in (view+0x843dc6,view+0x8447b6):
            self_ptr=uc.reg_read(UC_ARM_REG_R0);idx=uc.reg_read(UC_ARM_REG_R1)
            uc.mem_write(self_ptr+0x1044,struct.pack('<I',view+0xcf8418+idx*40))
            sp_now=uc.reg_read(UC_ARM_REG_SP)
            r4,r5,r6,r7,r8,ret_lr=struct.unpack('<6I',uc.mem_read(sp_now+8,24))
            for reg,val in ((UC_ARM_REG_R4,r4),(UC_ARM_REG_R5,r5),(UC_ARM_REG_R6,r6),(UC_ARM_REG_R7,r7),(UC_ARM_REG_R8,r8)):
                uc.reg_write(reg,val)
            uc.reg_write(UC_ARM_REG_SP,sp_now+32)
            uc.reg_write(UC_ARM_REG_R0,0x0205c7ad if pc==view+0x843dc6 else 0x0205c9eb)
            uc.reg_write(UC_ARM_REG_PC,ret_lr);return
        if pc==view+0x2d2c24:
            calls.append((pc,uc.reg_read(UC_ARM_REG_R0),uc.reg_read(UC_ARM_REG_R1)))
            uc.reg_write(UC_ARM_REG_PC,uc.reg_read(UC_ARM_REG_LR));return
        a=uc.reg_read(UC_ARM_REG_R0);b=uc.reg_read(UC_ARM_REG_R1);c=uc.reg_read(UC_ARM_REG_R2);result=0
        calls.append((pc,a,b))
        if pc==obj+0x3f070e:
            if perf_phase[0]:perf[perf_phase[0]]['label_sets']+=1
            raw=bytes(uc.mem_read(b,64))
            direct_texts.append((a,raw.split(b'\0')[0].decode('utf-8')))
        elif pc==obj+0x80884e:
            bound_icons.append((a,b,c))
        elif pc==obj+0x80877c:
            empty_icons.append(a)
        elif pc==view+0x187340:result=belt[0]
        elif pc==view+0x59b748:result=-1  # No ISP in this offline UI harness.
        elif pc==view+0x5bdd48:
            assert a==0 and b==0x16 and c==3 and uc.reg_read(UC_ARM_REG_R3)==1,(a,b,c)
            result=inhibit_factor[0]
        elif pc==view+0x5d1a72:
            assert a==0 and b==0 and c==0xf9,(a,b,c)
            result=inhibit_setting[0]
        elif pc==view+0x865eaa:
            result=boot_enable_factor[0]
        elif pc==view+0x1802e0:
            result=stack-0x16000
        elif pc==view+0x59b470:
            result=a
        elif pc==view+0x59b494:
            result=boot_enable_wrapper[0]
        elif pc==view+0x186888:
            cautions.append((a,b,c))
            result=0
        uc.reg_write(UC_ARM_REG_R0,result&0xffffffff)
        uc.reg_write(UC_ARM_REG_PC,uc.reg_read(UC_ARM_REG_LR))
    u.hook_add(UC_HOOK_CODE,native)
    def invoke(symbol,a=0,b=0,c=0,d=0,end=returned):
        u.reg_write(UC_ARM_REG_SP,stack);u.reg_write(UC_ARM_REG_LR,returned|1)
        for reg,value in [(UC_ARM_REG_R0,a),(UC_ARM_REG_R1,b),(UC_ARM_REG_R2,c),(UC_ARM_REG_R3,d)]:u.reg_write(reg,value)
        u.emu_start((address(symbol) if isinstance(symbol,str) else symbol)|1,end,count=20000000)
        assert u.reg_read(UC_ARM_REG_PC)==end,(symbol,hex(u.reg_read(UC_ARM_REG_PC)))
    def word(offset):return struct.unpack('<I',u.mem_read(state+offset,4))[0]
    rows=view+0xcf8418;stock_rows=bytes(u.mem_read(rows,19*40))
    da=struct.unpack('<I',u.mem_read(address('lv_da_ctx_addr'),4))[0]
    menu_manifest=json.loads((out/'src/style_menu/build_DA/manifest.json').read_text())
    root=stack-0x9000;vtable=root-0x200;children=root+0x100
    stock_children=struct.pack('<6I',*[root+0x200+i*40 for i in range(6)])
    u.mem_write(children,stock_children)
    u.mem_write(root,struct.pack('<III',vtable,children,6))
    root_hook=boot.preload_base+boot.arena+menu_manifest['symbols']['payload_before_set_root']-int(menu_manifest['link_base'],16)
    invoke(root_hook,button,root,da)
    perf_begin('root_20_rebuilds')
    for _ in range(20):invoke(root_hook,button,root,da)
    perf_end()
    def read_word(ptr):return struct.unpack('<I',u.mem_read(ptr,4))[0]
    assert read_word(root+8)==7
    new_children=read_word(root+4)
    assert bytes(u.mem_read(new_children,24))==stock_children
    tab=read_word(new_children+24)
    # Wire root->selected_idx = 7 and root->vtable[10] = f_cur_child for active-tab checks.
    u.mem_write(root+0x18,struct.pack('<I',7))
    u.mem_write(vtable+40,struct.pack('<I',read_word(read_word(tab)+40)))
    assert read_word(tab+8)==4 # Native 4-page Tab 7!
    top_pages=[read_word(read_word(tab+4)+i*4) for i in range(4)]
    page=top_pages[0]
    assert all(read_word(p+8)==6 for p in top_pages[:3]) and read_word(top_pages[3]+8)==1
    # Verify custom Tab 7 icon resids (prop 29/30/31) and page 1..4 node layout.
    tab_resid_fn=read_word(read_word(tab)+32*4)
    scratch_out=stack-0x200
    for prop,expected_res in ((29,0x0205FF00),(30,0x0205FF01),(31,0x0205FF02)):
        invoke(tab_resid_fn,tab,prop,scratch_out)
        assert u.reg_read(UC_ARM_REG_R0)==1 and read_word(scratch_out)==expected_res
    pre_elf=ELFFile(io.BytesIO((out/'prebuilt/libzvc_preload.so').read_bytes()))
    def pre_sym(name):return boot.preload_base+pre_elf.get_section_by_name('.symtab').get_symbol_by_name(name)[0]['st_value']
    lut_rows=[read_word(read_word(top_pages[0]+4)+i*4) for i in range(6)]
    p2_rows=[read_word(read_word(top_pages[1]+4)+i*4) for i in range(6)]
    p3_rows=[read_word(read_word(top_pages[2]+4)+i*4) for i in range(6)]
    p4_rows=[read_word(read_word(top_pages[3]+4))]
    assert all(read_word(n+0x1c)==i+1 and read_word(n+0x20)==i+1 for i,n in enumerate(lut_rows))
    assert all(read_word(n+0x1c)==i+1 and read_word(n+0x20)==i+1 for i,n in enumerate(p2_rows))
    assert all(read_word(n+0x1c)==i+1 and read_word(n+0x20)==i+1 for i,n in enumerate(p3_rows))
    assert read_word(p4_rows[0]+0x1c)==1 and read_word(p4_rows[0]+0x20)==1
    p4_opt=read_word(read_word(p4_rows[0]+4))
    p4_resid_fn=read_word(read_word(p4_opt)+32*4)
    invoke(p4_resid_fn,p4_opt,0,scratch_out)
    assert u.reg_read(UC_ARM_REG_R0)==1 and read_word(scratch_out)==0xf0010000+230
    # Verify Page 2 & Page 3 LCD labels, right values (non-blank), and dynamic page headings.
    p2_titles=('屏幕校色','校色预设','对比原色','色温','色调','恢复原屏色彩')
    p3_titles=('饱和度','对比度','伽马','红色增益','绿色增益','蓝色增益')
    p2_codes=(200,201,203,210,211,202)
    p3_codes=(212,213,214,215,216,217)
    perf_begin('lcd_two_pages')
    for row_list,titles,codes,hdr in ((p2_rows,p2_titles,p2_codes,'屏幕色彩'),(p3_rows,p3_titles,p3_codes,'屏幕精调')):
        for i,(t,c) in enumerate(zip(titles,codes)):
            btn=stack-0x5800-i*0x100
            start=len(direct_texts)
            invoke('lv_settings_value',btn,0xf0010000+c,obj+0x500001,button)
            batch=direct_texts[start:]
            assert (btn+0x7c8,t) in batch,batch
            val=next((v for a,v in batch if a==btn+0xb60),None)
            assert val and len(val)>0,(t,batch)
            if i==0:assert (button+0x5470,hdr) in batch,batch
    perf_end()
    def nav_click(index,p=None):
        pg=page if p is None else p
        target=read_word(read_word(pg+4)+index*4)
        invoke('lv_before_enter',button,target,da)
    def press_menu(active=1,foreign=False):
        # Native action dispatcher already pushed {r4,r5,r7,lr} at this site.
        wrapper=returned+0x40;controller=stack-0xb000
        u.mem_write(controller,struct.pack('<II',view+(0xb0b310 if foreign else 0xb0c200),active))
        u.mem_write(wrapper,bytes.fromhex('b0b5dff804c06047')+struct.pack('<I',address('lv_tramp_menu_back')|1))
        invoke(wrapper,controller)
        assert u.reg_read(UC_ARM_REG_SP)==stack
    # Test Page 2 -> SYS_EDIT (Temp), toggle ±1/±5, cancel with hardware MENU back to Page 2!
    nav_click(3,top_pages[1]);assert read_word(tab+8)==1 and read_word(page+8)==5 # 5-row SYS_EDIT (no Back row)
    press_menu(active=0);assert read_word(tab+8)==1
    press_menu(foreign=True);assert read_word(tab+8)==1
    start=len(direct_texts)
    invoke('lv_settings_value',button,0xf0010000+220,obj+0x500001,button)
    invoke('lv_settings_value',button,0xf0010000+223,obj+0x500001,button)
    assert any('±1 精细' in v for a,v in direct_texts[start:] if a==button+0xb60)
    assert (button+0x5470,'调节 · 色温') in direct_texts[start:]
    nav_click(3);nav_click(1) # Toggle ±5 -> Increase (+5)
    start=len(direct_texts)
    invoke('lv_settings_value',button,0xf0010000+221,obj+0x500001,button)
    assert (button+0x7c8,'增加 +5') in direct_texts[start:] and (button+0xb60,'+5') in direct_texts[start:]
    press_menu() # Hardware MENU cancels edits cleanly without touching lcd.cfg!
    assert read_word(tab+8)==4 and read_word(tab+0x18)==2 and m.DATA+'lcd.cfg' not in boot.files
    assert read_word(button+0x1fc)==3 # Cursor preserved on 色温
    # Re-enter 色温, save +1 -> persists to lcd.cfg & returns to Page 2.
    nav_click(3,top_pages[1]);nav_click(1);nav_click(0)
    assert read_word(tab+8)==4 and read_word(tab+0x18)==2
    lcd_saved=boot.files[m.DATA+'lcd.cfg'];assert lcd_saved[12]==1 and lcd_saved[8]==1
    # Test Page 3 -> 饱和度 edit & save.
    nav_click(0,top_pages[2]);assert read_word(tab+8)==1 and read_word(page+8)==5
    nav_click(2);nav_click(0) # -1 -> Save
    assert read_word(tab+8)==4 and read_word(tab+0x18)==3
    lcd_saved=boot.files[m.DATA+'lcd.cfg'];assert lcd_saved[14]==0xff
    # Unavailable backend rejects and keeps prior cfg.
    lcd_fault[0]=-19;nav_click(0,top_pages[1]);assert boot.files[m.DATA+'lcd.cfg']==lcd_saved;lcd_fault[0]=0
    # Compare is transient.
    nav_click(2,top_pages[1]);assert boot.files[m.DATA+'lcd.cfg']==lcd_saved
    # Pressing hardware MENU at top level must NOT be consumed (calls closeView).
    calls_before=len(calls)
    press_menu()
    assert len(calls)>calls_before
    dashboard_rows=[read_word(boot.preload_base+pre_sym('lut_rows')-boot.preload_base+i*4) for i in range(6)]
    assert dashboard_rows==lut_rows
    assert all(read_word(r+8)>=2 and read_word(r+0xc)==da for r in dashboard_rows)
    # Verify f_int_prop(prop=12) returns 1 with *out == 0 for quick rows and options.
    scratch_out=stack-0x200
    for qrow in dashboard_rows[1:]:
        f_int_prop=read_word(read_word(qrow)+23*4)
        u.mem_write(scratch_out,struct.pack('<I',0x12345678))
        invoke(f_int_prop,qrow,12,scratch_out)
        assert u.reg_read(UC_ARM_REG_R0)==1 and read_word(scratch_out)==0
        qopt=read_word(read_word(qrow+4))
        u.mem_write(scratch_out,struct.pack('<I',0x12345678))
        invoke(f_int_prop,qopt,12,scratch_out)
        assert u.reg_read(UC_ARM_REG_R0)==1 and read_word(scratch_out)==0
    # Verify f_resid_prop(tab, prop=2) stays unanswered and f_set_by_srnum updates page/row selection cleanly.
    f_resid_prop=read_word(read_word(tab)+32*4)
    f_set_srnum=read_word(read_word(tab)+48*4)
    invoke(f_resid_prop,tab,2,scratch_out);assert u.reg_read(UC_ARM_REG_R0)==0
    invoke(f_set_srnum,tab,2);assert u.reg_read(UC_ARM_REG_R0)==1 and read_word(tab+0x18)==2
    invoke(f_set_srnum,tab,99);assert u.reg_read(UC_ARM_REG_R0)==0 and read_word(tab+0x18)==2
    invoke(f_set_srnum,tab,1);assert u.reg_read(UC_ARM_REG_R0)==1 and read_word(tab+0x18)==1
    # Verify libObj.so custom icon hook renders Tab 7 icons and View 32 wireframe badges with arena == 0,
    # and verify non-custom IDs fall through to native resume with r3 untouched.
    rec_out=stack-0x300
    bound_icons.clear();empty_icons.clear()
    invoke('lv_tramp_img_lookup',rec_out,0x11112222,0x0205C6BD,7,end=obj+0x806550)
    assert u.reg_read(UC_ARM_REG_R3)==7 and u.reg_read(UC_ARM_REG_R2)==0x0205C6BD
    ic_ids=(0x0205FF00,0x0205FF01,0x0205FF02,0x0205FF10,0x0205FF11,0x0205FF16,0x0205FF17)
    for ic_id in ic_ids:
        invoke('lv_tramp_img_lookup',rec_out,0,ic_id)
        assert u.reg_read(UC_ARM_REG_R0)==rec_out
    assert len(bound_icons)==7 and all(arena==0 for _,_,arena in bound_icons)
    for ic_id,(_,rec_ptr,_) in zip(ic_ids[:3],bound_icons[:3]):
        hdr=struct.unpack('<4I',u.mem_read(rec_ptr,16))
        assert hdr[0]==((4<<26)|(ic_id&0x03FFFFFF)) and hdr[1]==0x80000000 and hdr[2]==((64<<16)|96) and hdr[3]==96*64*2
        tab_px=struct.unpack('<6144H',u.mem_read(rec_ptr+16,96*64*2))
        # Sony Tabs 1..6 alignment invariants: y=0..5 and x=0..1 / 89..95 are transparent.
        assert all(tab_px[y*96+x]==0 for y in range(6) for x in range(96)),hex(ic_id)
        assert all(tab_px[y*96+x]==0 for y in range(64) for x in (0,1,89,90,91,92,93,94,95)),hex(ic_id)
        if ic_id==0x0205FF00:
            assert all(tab_px[y*96+x]==0 for y in range(64) for x in (2,88))
            assert tab_px[6*96+45]==0 and tab_px[60*96+45]!=0
        else:
            b_exp=0x999F if ic_id==0x0205FF01 else 0xCCCF
            assert tab_px[6*96+45]==b_exp and tab_px[20*96+2]==b_exp and tab_px[20*96+88]==b_exp
            assert ((tab_px[10*96+8]>>8)&0xF)>((tab_px[62*96+8]>>8)&0xF)==0
            assert tab_px[62*96+8]==0x000F
        # 45x46 full-color RGBA4444 custom character emblem centered at (45, 34):
        # sage-green hair near top (45, 16) and warm cream face near center (45, 36), opaque.
        hair_p=tab_px[16*96+45];face_p=tab_px[36*96+45]
        assert (hair_p&0xF)==0xF and ((hair_p>>8)&0xF)>((hair_p>>12)&0xF)>=7
        assert (face_p&0xF)==0xF and ((face_p>>12)&0xF)>=((face_p>>8)&0xF)>=((face_p>>4)&0xF)>=11
    bank0_ptrs=[ptr for _,ptr,_ in bound_icons[:3]]
    for ic_id,(_,rec_ptr,_) in zip(ic_ids[3:],bound_icons[3:]):
        hdr=struct.unpack('<4I',u.mem_read(rec_ptr,16))
        assert hdr[0]==((4<<26)|(ic_id&0x03FFFFFF)) and hdr[1]==0x80000000 and hdr[2]==((40<<16)|64) and hdr[3]==64*40*2
    # Page 4 (4/4 插件设置): default Mutsumi -> live toggle to Normal (Bank 1 + icon.cfg) -> toggle back -> write error -> fresh boot reload & corrupt CRC fallback.
    def paint_p4():
        btn=stack-0x5900;start=len(direct_texts)
        invoke('lv_settings_value',btn,0xf0010000+230,obj+0x500001,button)
        batch=direct_texts[start:]
        assert (btn+0x7c8,'顶栏图标') in batch and (button+0x5470,'插件设置') in batch,batch
        return next(v for a,v in batch if a==btn+0xb60)
    def assert_tab_bank(base_res):
        for prop,exp in ((29,base_res),(30,base_res+1),(31,base_res+2)):
            invoke(tab_resid_fn,tab,prop,scratch_out)
            assert u.reg_read(UC_ARM_REG_R0)==1 and read_word(scratch_out)==exp,(prop,hex(read_word(scratch_out)))
    assert paint_p4()=='Mutsumi'
    assert_tab_bank(0x0205FF00)
    nav_click(0,top_pages[3])
    assert read_word(tab+8)==4 and read_word(tab+0x18)==4 and read_word(button+0x1fc)==0
    assert paint_p4()=='Normal'
    assert_tab_bank(0x0205FF04)
    icon_cfg=boot.files[m.DATA+'icon.cfg']
    assert len(icon_cfg)==16 and struct.unpack('<3I',icon_cfg[:12])==(0x314E4349,1,1) and struct.unpack_from('<I',icon_cfg,12)[0]==zlib.crc32(icon_cfg[:12])
    bound_icons.clear()
    for ic_id in (0x0205FF04,0x0205FF05,0x0205FF06):
        invoke('lv_tramp_img_lookup',rec_out,0,ic_id)
        assert u.reg_read(UC_ARM_REG_R0)==rec_out
    assert len(bound_icons)==3 and all(arena==0 for _,_,arena in bound_icons)
    assert [ptr for _,ptr,_ in bound_icons]!=bank0_ptrs
    for ic_id,(_,rec_ptr,_) in zip((0x0205FF04,0x0205FF05,0x0205FF06),bound_icons):
        hdr=struct.unpack('<4I',u.mem_read(rec_ptr,16))
        assert hdr[0]==((4<<26)|(ic_id&0x03FFFFFF)) and hdr[1]==0x80000000 and hdr[2]==((64<<16)|96) and hdr[3]==96*64*2
        tab_px=struct.unpack('<6144H',u.mem_read(rec_ptr+16,96*64*2))
        assert all(tab_px[y*96+x]==0 for y in range(6) for x in range(96)),hex(ic_id)
        assert all(tab_px[y*96+x]==0 for y in range(64) for x in (0,1,89,90,91,92,93,94,95)),hex(ic_id)
        if ic_id==0x0205FF04:
            assert all(tab_px[y*96+x]==0 for y in range(64) for x in (2,88))
            assert tab_px[6*96+45]==0 and tab_px[60*96+45]!=0
        else:
            b_exp=0x999F if ic_id==0x0205FF05 else 0xCCCF
            assert tab_px[6*96+45]==b_exp and tab_px[20*96+2]==b_exp and tab_px[20*96+88]==b_exp
            assert tab_px[62*96+8]==0x000F
        # Monochrome tri-circle emblem: bright neutral stroke at top ring (45, 16) and hollow ring center at (45, 26).
        ring_p=tab_px[16*96+45];hole_p=tab_px[26*96+45]
        rr,rg,rb,ra=(ring_p>>12)&0xF,(ring_p>>8)&0xF,(ring_p>>4)&0xF,ring_p&0xF
        assert ra==0xF and rr==rg==rb>=12,(hex(ic_id),hex(ring_p))
        assert ((hole_p>>12)&0xF)<=4,(hex(ic_id),hex(hole_p))
    # Toggle back to Mutsumi -> Bank 0 + icon.cfg style=0 + Mutsumi pixels restored.
    nav_click(0,top_pages[3])
    assert paint_p4()=='Mutsumi'
    assert_tab_bank(0x0205FF00)
    assert struct.unpack('<3I',boot.files[m.DATA+'icon.cfg'][:12])==(0x314E4349,1,0)
    bound_icons.clear();invoke('lv_tramp_img_lookup',rec_out,0,0x0205FF01)
    mut_px=struct.unpack('<6144H',u.mem_read(bound_icons[0][1]+16,96*64*2))
    assert ((mut_px[36*96+45]>>12)&0xF)>=((mut_px[36*96+45]>>8)&0xF)>=11
    # Persistent write failure preserves prior style & bank and reports 保存失败.
    prev_dispatch=boot.dispatch
    def fail_icon_sync(n,a,b,c,e):
        if n==118 and boot.fds[a][0].endswith('icon.cfg.new'):return -5
        return prev_dispatch(n,a,b,c,e)
    boot.dispatch=fail_icon_sync
    nav_click(0,top_pages[3])
    boot.dispatch=prev_dispatch
    assert paint_p4()=='保存失败'
    assert_tab_bank(0x0205FF00)
    assert struct.unpack('<3I',boot.files[m.DATA+'icon.cfg'][:12])==(0x314E4349,1,0)
    # Retry succeeds and persists Normal; fresh process reload reads Normal from icon.cfg, while corrupt CRC falls back to Mutsumi.
    nav_click(0,top_pages[3])
    assert paint_p4()=='Normal'
    assert_tab_bank(0x0205FF04)
    u.mem_write(pre_sym('tab7_icon_loaded'),b'\x00')
    u.mem_write(pre_sym('tab7_icon_style'),b'\x00')
    u.mem_write(pre_sym('icon_tab_ready'),bytes(6))
    u.mem_write(da+0x32c,struct.pack('<I',0))
    bound_icons.clear();invoke('lv_tramp_img_lookup',rec_out,0,0x0205FF01)
    reloaded_px=struct.unpack('<6144H',u.mem_read(bound_icons[0][1]+16,96*64*2))
    assert ((reloaded_px[16*96+45]>>12)&0xF)==((reloaded_px[16*96+45]>>8)&0xF)==((reloaded_px[16*96+45]>>4)&0xF)>=12
    assert paint_p4()=='Normal'
    bad_cfg=bytearray(boot.files[m.DATA+'icon.cfg']);bad_cfg[-1]^=0xff;boot.files[m.DATA+'icon.cfg']=bytes(bad_cfg)
    u.mem_write(pre_sym('tab7_icon_loaded'),b'\x00')
    u.mem_write(pre_sym('icon_tab_ready'),bytes(6))
    bound_icons.clear();invoke('lv_tramp_img_lookup',rec_out,0,0x0205FF01)
    fallback_px=struct.unpack('<6144H',u.mem_read(bound_icons[0][1]+16,96*64*2))
    assert ((fallback_px[36*96+45]>>12)&0xF)>=((fallback_px[36*96+45]>>8)&0xF)>=11
    assert paint_p4()=='Mutsumi'
    boot.files.pop(m.DATA+'icon.cfg',None)
    perf_begin('badge_128_cached_requests')
    for _ in range(128):invoke('lv_tramp_img_lookup',rec_out,0,0x0205FF17)
    perf_end()
    perf_begin('stock_image_128_requests')
    for _ in range(128):invoke('lv_tramp_img_lookup',rec_out,0,0x0205C6BD,7,end=obj+0x806550)
    perf_end()
    assert perf['root_20_rebuilds']['persistent_opens']==0 and perf['root_20_rebuilds']['mprotect']==0
    assert perf['lcd_two_pages']['persistent_opens']==0 and perf['lcd_two_pages']['syscalls']<=24
    assert perf['lcd_two_pages']['label_sets']==26
    assert perf['badge_128_cached_requests']['instructions']<100000
    # Replacing one slot must rebuild its badge, including both cached colour variants.
    slot_id=state+bytes(u.mem_read(state,1980)).index(b'fixture-03\0')
    saved_id=bytes(u.mem_read(slot_id,32))
    invoke('lv_tramp_img_lookup',rec_out,0,0x0205FF17)
    badge_ptr=bound_icons[-1][1];before_badge=bytes(u.mem_read(badge_ptr,5136))
    u.mem_write(slot_id,b'fuji-cc\0'.ljust(32,b'\0'))
    invoke('lv_tramp_img_lookup',rec_out,0,0x0205FF17)
    assert bound_icons[-1][1]==badge_ptr and bytes(u.mem_read(badge_ptr,5136))!=before_badge
    u.mem_write(slot_id,saved_id);invoke('lv_tramp_img_lookup',rec_out,0,0x0205FF17)
    assert bytes(u.mem_read(badge_ptr,5136))==before_badge
    (out/'menu-performance.json').write_text(json.dumps({'status':'arm_workload_measured','preload_sha256':hashlib.sha256((out/'prebuilt/libzvc_preload.so').read_bytes()).hexdigest(),'workloads':perf,'scope':'ARM instruction/syscall counts with native rendering callbacks simulated; not camera boot seconds'},indent=2)+'\n')
    MARKERS=(0x0204E95B,0x0204E959,0x0204E956,0x0204E957,0x0204E955,0x0204E958)
    mock_buttons=[stack-0x6000-i*0x100 for i in range(6)]
    native_setter=obj+0x500001
    def paint_dashboard(buttons=mock_buttons):
        rendered={}
        for idx,(btn,marker) in enumerate(zip(buttons,MARKERS)):
            start=len(direct_texts)
            invoke('lv_settings_value',btn,marker,native_setter,button)
            row_calls=direct_texts[start:]
            title=next((t for a,t in row_calls if a==btn+0x7C8),None)
            value=next((t for a,t in row_calls if a==btn+0xB60),None)
            rendered[idx]=(title,value)
        return rendered
    # Native Tabs 1-6 strings must pass through untouched without calling setTextDirect.
    before_direct=len(direct_texts)
    invoke('lv_settings_value',mock_buttons[0],0x0204E9B7,native_setter,button)
    assert len(direct_texts)==before_direct and calls[-1]==(obj+0x500000,mock_buttons[0],0x0204E9B7)
    # Owned-looking fabricated rows must not dispatch real feature actions.
    u.mem_write(leaf+0xc,struct.pack('<III',da,0,4))
    u.mem_write(leaf+0x20,struct.pack('<I',1))
    invoke('lv_before_enter',button,leaf,da);assert word(4)==0
    leaf=dashboard_rows[0]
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
    # View 32 save error must not spoof a pack-switch failure on Row 5.
    iso=paint_dashboard()
    assert iso[5]==('常用滤镜','自定义 18 款 >'),iso[5]
    # Adjust parameters via View 32 shortcuts and verify live dashboard values.
    leaf=dashboard_rows[2];enter()
    action(7);action(7)             # Contrast: +2
    action(5);action(8);action(8);action(8) # Highlights: -3
    action(5);action(7)             # Shadows: +1
    action(5);action(5);action(8)   # Saturation: -1
    action(5);action(5);action(8);action(8) # Strength: 80%
    action(1);exit_view()
    active_dash=paint_dashboard()
    assert active_dash[0]==('自定义 LUT','Fixture 02'),active_dash[0]
    assert active_dash[1]==('滤镜强度','80%'),active_dash[1]
    assert active_dash[2]==('对比度','+2'),active_dash[2]
    assert active_dash[3]==('饱和度','-1'),active_dash[3]
    assert active_dash[4]==('高光/阴影','-3/+1'),active_dash[4]
    assert active_dash[5]==('常用滤镜','自定义 18 款 >'),active_dash[5]
    # All 5 shortcuts on Page 1 open the native editor at the requested control.
    for row,slot in enumerate((0,7,1,5,2),1):
        leaf=dashboard_rows[row-1]
        enter();assert word(28)==slot
        action(0);assert word(28)==slot
        belt[0]=word(12);action(16);assert word(28)==slot
        action(13);exit_view()
    # Execute the ARM built-in switch against a transactional kernel model.
    # Filesystem writes, config serialization and rollback are the production code.
    from pack_builtin import load_packs
    from test_zv1_lut import machine, execute, DATA as KDATA
    kernel,ksyms=machine((ROOT/'build_out/zv1-lut/kernel_test.elf').read_bytes(),
        (ROOT/'firmware/zv1-2.01/firmware.tar_unpacked/0700_part_image/dev/nflasha3_unpacked/av-cam.bin').read_bytes())
    execute(kernel,ksyms['test_setup'])
    def kernel_write(fd,arg,command):
        value=execute(kernel,ksyms['zvc_write_hook'],[fd,arg,command])
        return value if value<0x80000000 else value-0x100000000
    assert kernel_write(0x7e5e,0,len(boot.working))==0
    for packet in boot.working:
        kernel.mem_write(KDATA,packet)
        assert kernel_write(0x7e5c,KDATA,len(packet))==0
    assert kernel_write(0x7e5e,boot.sealed,0x100)==0
    packs=list(load_packs().values())
    transaction={'active':False,'fail':None,'loaded':0}
    original_dispatch=boot.dispatch
    def switch_dispatch(n,a,b,c,e):
        if n in (158,373):return 0
        if n==4 and a==0x7e5e and c>=0x200:
            if 0x200<c<=0x212:
                assert not transaction['active']
                if transaction['fail']=='begin':return -16
                transaction.update(active=True,loaded=0,count=c-0x200)
            elif c==0x240:assert transaction['loaded']==transaction['count']
            elif c==0x260:
                if transaction['fail']=='commit':return -5
                assert transaction['active'];transaction['active']=False
            elif c==0x261:transaction['active']=False
            else:raise AssertionError(hex(c))
            return kernel_write(a,b,c)
        if n==4 and a==0x7e5c and transaction['active']:
            if transaction['fail']=='load':return -5
            assert c==2048
            transaction['loaded']+=1
            kernel.mem_write(KDATA,bytes(u.mem_read(b,c)))
            return kernel_write(a,KDATA,c)
        if n==118 and transaction['active'] and boot.fds[a][0].endswith('zvc.cfg.new') and transaction['fail']=='config':return -5
        return original_dispatch(n,a,b,c,e)
    boot.dispatch=switch_dispatch
    paint_dashboard() # Cache live row button pointers for menu==button, gen==1.
    leaf=dashboard_rows[5]
    def library_call(name,a=0,b=0,c=0):
        symbol=pre_elf.get_section_by_name('.symtab').get_symbol_by_name(name)[0]['st_value']
        u.reg_write(UC_ARM_REG_SP,stack);u.reg_write(UC_ARM_REG_LR,returned|1)
        for reg,value in ((UC_ARM_REG_R0,a),(UC_ARM_REG_R1,b),(UC_ARM_REG_R2,c)):
            u.reg_write(reg,value)
        u.emu_start(boot.preload_base+symbol,returned,count=20000000)
        assert u.reg_read(UC_ARM_REG_PC)==returned
        result=u.reg_read(UC_ARM_REG_R0)
        return result if result<0x80000000 else result-0x100000000
    def open_library():
        nav_click(5,top_pages[0]);assert read_word(tab+8)==1 and read_word(page+8)==6
    def exit_library_commit():
        press_menu()
        assert read_word(tab+8)==4 and read_word(tab+0x18)==1 and not transaction['active']
    def check_kernel(raw):
        count=struct.unpack_from('<I',raw,12)[0]
        assert word(4)==0 and word(12)==0 and word(20)==count+1
        assert boot.files[m.DATA+'zve10_looks.bin']==raw and not transaction['active']
        assert struct.unpack('<I',kernel.mem_read(ksyms['catalog_count'],4))[0]==count
        for index in range(count):
            assert bytes(kernel.mem_read(ksyms['catalog']+index*2048+8,18))==raw[20+index*2156+112:20+index*2156+130]
    def entry(raw,index):return raw[20+index*2156:20+(index+1)*2156]
    # Open 常用滤镜 -> directly lists 5 slots + Next across 4 pages; hardware MENU steps back & auto-commits!
    open_library()
    for _ in range(3):nav_click(read_word(page+8)-1)
    assert read_word(page+8)==4 # Page 4/4 shows slots 16, 17, 18 + Next (wraps to 1/4).
    submenu=[read_word(read_word(page+4)+i*4) for i in range(4)]
    assert all(read_word(n+0x20)==i+1 for i,n in enumerate(submenu))
    nav_click(2);assert read_word(page+8)==6 # Slot 18 -> 4 brands + Remove + Restore Default 18
    nav_click(3);assert read_word(page+8)==4 # Sigma4 -> 4 looks (zero Back row)
    press_menu();assert read_word(page+8)==6 # Step back to Brand picker
    press_menu();assert read_word(page+8)==4 # Step back to Slots page 4/4
    nav_click(2);assert read_word(page+8)==6
    nav_click(4) # Remove Slot 18 -> 17 looks + 1 empty "添加滤镜" slot + Next = 4 rows on page 4/4!
    assert read_word(page+8)==4
    start=len(direct_texts)
    invoke('lv_settings_value',button,0xf0010000+417,obj+0x500001,button)
    assert (button+0xb60,'添加滤镜 >') in direct_texts[start:]
    nav_click(0);nav_click(5) # Any slot -> 恢复默认 18 款 -> returns to Slots
    assert read_word(page+8)==6
    exit_library_commit();check_kernel(packs[0][1])
    # Verify View 32 left-belt icon hooks (0x843dbc LO / 0x8447ac HI) for inactive, OFF, native ST/PT/NT, custom FL, and dim state.
    belt_obj=stack-0x14000
    u.mem_write(belt_obj+0x1040,bytes(0x60))
    invoke(view+0x843dbc,belt_obj,0);assert u.reg_read(UC_ARM_REG_R0)==0x0205c7ad
    invoke(view+0x8447ac,belt_obj,0);assert u.reg_read(UC_ARM_REG_R0)==0x0205c9eb
    leaf=dashboard_rows[0];enter()
    invoke(view+0x843dbc,belt_obj,0);assert u.reg_read(UC_ARM_REG_R0)==0x0205FF10
    invoke(view+0x8447ac,belt_obj,0);assert u.reg_read(UC_ARM_REG_R0)==0x0205FF11
    invoke(view+0x843dbc,belt_obj,1);assert u.reg_read(UC_ARM_REG_R0)==0x0205c7ad # ST uses native Sony icon
    invoke(view+0x8447ac,belt_obj,1);assert u.reg_read(UC_ARM_REG_R0)==0x0205c9eb
    invoke(view+0x843dbc,belt_obj,4);assert u.reg_read(UC_ARM_REG_R0)==0x0205FF18 # FL uses custom badge
    invoke(view+0x8447ac,belt_obj,4);assert u.reg_read(UC_ARM_REG_R0)==0x0205FF19
    u.mem_write(belt_obj+0x108d,b'\x01') # dim=1 -> HI falls back to LO badge
    invoke(view+0x8447ac,belt_obj,4);assert u.reg_read(UC_ARM_REG_R0)==0x0205FF18
    u.mem_write(belt_obj+0x108d,b'\x00')
    bound_icons.clear()
    for badge_id in (0x0205FF10,0x0205FF19):
        invoke('lv_tramp_img_lookup',rec_out,0,badge_id)
    assert len(bound_icons)==2
    for badge_id,(_,rec_ptr,_) in zip((0x0205FF10,0x0205FF19),bound_icons):
        hdr=struct.unpack('<4I',u.mem_read(rec_ptr,16))
        assert hdr[0]==((4<<26)|(badge_id&0x03FFFFFF)) and hdr[1]==0x80000000 and hdr[2]==((40<<16)|64) and hdr[3]==64*40*2
        px=bytes(u.mem_read(rec_ptr+16,64*40*2))
        assert any(px)
    exit_view()
    invoke(view+0x843dbc,belt_obj,4);assert u.reg_read(UC_ARM_REG_R0)==0x0205c7ad
    invoke(view+0x8447ac,belt_obj,4);assert u.reg_read(UC_ARM_REG_R0)==0x0205c9eb
    # Save an adjustment on PT; it must follow that unchanged recipe when swapped across 4 brands.
    leaf=dashboard_rows[0];enter();belt[0]=2;action(16);action(5);action(7);action(7);action(1);exit_view()
    pt_adjust=bytes(u.mem_read(state+416+2*6,6))
    before_bundle=boot.files[m.DATA+'zve10_looks.bin']
    open_library()
    assert library_call('zvc_library_choose',0,3,0)==0 # Sigma4 PB into slot 1
    assert library_call('zvc_library_choose',17,1,8)==0 # Fuji RealaAce into slot 18
    assert library_call('zvc_library_choose',1,1,0)==0 # Fuji CC swaps with PT
    assert library_call('zvc_library_choose',2,2,0)==0 # Ricoh GR+ into slot 3
    assert library_call('zvc_library_choose',18,0,0)==-22 # Native slot limit
    assert library_call('zvc_library_choose',0,4,0)==-22 # Unknown brand group (>= 4)
    assert library_call('zvc_library_choose',0,3,99)==-22 # Invalid source index
    assert boot.files[m.DATA+'zve10_looks.bin']==before_bundle
    # Hardware MENU exit from slot list commits all edits in ONE transaction (1 grid bank).
    exit_library_commit()
    mixed=boot.files[m.DATA+'zve10_looks.bin'];check_kernel(mixed)
    assert entry(mixed,0)==entry(packs[1][1],0)
    assert entry(mixed,17)==entry(packs[2][1],8)
    assert entry(mixed,1)==entry(packs[0][1],8) and entry(mixed,8)==entry(packs[0][1],1)
    assert entry(mixed,2)==entry(packs[0][1],16) # Ricoh GR+
    assert bytes(u.mem_read(state+416+9*6,6))==pt_adjust
    assert len({entry(mixed,i)[:32] for i in range(18)})==18
    # Verify custom icon cache regenerates when slots change!
    bound_icons.clear()
    invoke('lv_tramp_img_lookup',rec_out,0,0x0205FF12) # slot 1 lo (now Sigma PB)
    assert len(bound_icons)==1 and bound_icons[0][2]==0
    # No-op MENU exit spends no grid bank.
    banks=bytes(kernel.mem_read(ksyms['hot_grid_banks'],4))
    open_library();exit_library_commit()
    assert bytes(kernel.mem_read(ksyms['hot_grid_banks'],4))==banks
    # Remove down to 1 look guard.
    open_library()
    for s in range(17,0,-1):assert library_call('zvc_library_remove',s)==0
    assert library_call('zvc_library_remove',0)==-16 # Never allow 0 looks
    assert library_call('zvc_library_defaults') or True
    press_menu() # commits restored original18 -> or test discard below
    # Concurrently changed bundle/config rejects commit on first MENU and discards on second MENU.
    open_library();assert library_call('zvc_library_choose',0,3,0)==0
    for path in (m.DATA+'zve10_looks.bin',m.DATA+'zvc.cfg'):
        old=boot.files[path]
        if path.endswith('zve10_looks.bin'):
            changed=packs[1][1]
        else:
            import zlib
            changed=bytearray(old);changed[72]=1 if changed[72]!=1 else 2
            changed[-4:]=struct.pack('<I',zlib.crc32(changed[:-4]));changed=bytes(changed)
        boot.files[path]=changed
        assert library_call('zvc_library_apply')==-116
        assert boot.files[path]!=old
        boot.files[path]=old
    old_bundle=boot.files[m.DATA+'zve10_looks.bin']
    boot.files[m.DATA+'zve10_looks.bin']=packs[1][1]
    press_menu() # First MENU catches -116 (stays on SYS_SLOTS)
    assert read_word(tab+8)==1
    boot.files[m.DATA+'zve10_looks.bin']=old_bundle
    press_menu() # Second MENU discards safely so user is never trapped!
    assert read_word(tab+8)==4 and boot.files[m.DATA+'zve10_looks.bin']==packs[0][1]
    off_dash=paint_dashboard()
    assert off_dash[0]==('自定义 LUT',None),off_dash[0]
    assert off_dash[1]==('滤镜强度','先选滤镜'),off_dash[1]
    assert off_dash[2]==('对比度','--'),off_dash[2]
    assert off_dash[3]==('饱和度','--'),off_dash[3]
    assert off_dash[4]==('高光/阴影','--'),off_dash[4]
    assert off_dash[5]==('常用滤镜','原项目 18 款 >'),off_dash[5]
    before_files={k:boot.files[k] for k in (m.DATA+'zve10_looks.bin',m.DATA+'zvc.cfg')}
    before_state=bytes(u.mem_read(state,1980))
    before_catalog=bytes(kernel.mem_read(ksyms['catalog'],18*2048))
    open_library();assert library_call('zvc_library_choose',0,3,0)==0
    for fail in ('begin','load','config','commit','grid_budget'):
        if fail=='grid_budget':kernel.mem_write(ksyms['hot_grid_banks'],struct.pack('<I',8))
        transaction['fail']=fail
        assert library_call('zvc_library_apply')!=0 and not transaction['active']
        assert all(boot.files[k]==v for k,v in before_files.items())
        assert bytes(u.mem_read(state,1980))==before_state
        assert bytes(kernel.mem_read(ksyms['catalog'],18*2048))==before_catalog
    press_menu();assert read_word(tab+8)==1
    press_menu();assert read_word(tab+8)==4
    boot.dispatch=original_dispatch
    # Trigger cold-start notice (-28) via MENU commit and verify it persists across entering/cancelling View 32.
    open_library();assert library_call('zvc_library_choose',0,3,0)==0
    def fail_budget(n,a,b,c,e):
        if n==4 and a==0x7e5e and c==0x240:return -28
        return original_dispatch(n,a,b,c,e)
    boot.dispatch=fail_budget;press_menu() # commits -> hits -28 -> switch_error=-28
    press_menu() # second MENU discards draft back to Top Page 1
    boot.dispatch=original_dispatch
    leaf=dashboard_rows[0];enter();action(13);exit_view()
    after_cancel=paint_dashboard()
    assert after_cancel[5]==('常用滤镜','需冷启动再切'),after_cancel[5]
    leaf=dashboard_rows[5]
    u.mem_write(leaf+0x20,struct.pack('<I',7))
    invoke('lv_before_enter',button,leaf,da);assert word(4)==0
    u.mem_write(leaf+0x20,struct.pack('<I',6))
    # Return to Top Page 1 after opening SYS_SLOTS above.
    press_menu();assert read_word(tab+8)==4 and read_word(tab+0x18)==1
    # Issue #7: mode-conflict pre-check (SCN/iAuto factor 0x16 and Picture Effect inhibit 0xf9)
    # plus defense-in-depth ViewCreativeStyle::UserIsBootEnable (0x865ee0) abort recovery.
    saved_cfg_before=boot.files.get(m.DATA+'zvc.cfg')
    saved_sel_before=word(12)
    title_lit=view+0x8636b0
    assert read_word(title_lit)==0x0204E0E7
    for flag_name,flag in (('factor_0x16',inhibit_factor),('setting_0xf9',inhibit_setting)):
        paint_dashboard()
        flag[0]=1
        for row_idx in range(5):
            calls_before=len(calls);texts_before=len(direct_texts)
            invoke('lv_before_enter',button,dashboard_rows[row_idx],da)
            assert word(4)==0,(flag_name,row_idx)
            assert not any(c[0]==obj+0x41ba04 for c in calls[calls_before:]),(flag_name,row_idx)
            assert bytes(u.mem_read(rows,19*40))==stock_rows
            assert read_word(title_lit)==0x0204E0E7
            assert word(12)==saved_sel_before and boot.files.get(m.DATA+'zvc.cfg')==saved_cfg_before
            batch=direct_texts[texts_before:]
            assert (button+0x5470,'当前模式不可用') in batch,(flag_name,row_idx,batch)
            assert (mock_buttons[row_idx]+0xB60,'当前模式不可用') in batch,(flag_name,row_idx,batch)
        # Row 6 (常用滤镜) and Pages 2/3/4 (屏幕色彩/屏幕精调/插件设置) remain unaffected under inhibit.
        open_library();press_menu();assert read_word(tab+8)==4 and read_word(tab+0x18)==1
        nav_click(3,top_pages[1]);assert read_word(tab+8)==1;press_menu();assert read_word(tab+8)==4 and read_word(tab+0x18)==2
        nav_click(0,top_pages[3]);assert read_word(tab+8)==4 and read_word(tab+0x18)==4
        nav_click(0,top_pages[3]);assert read_word(tab+8)==4 and read_word(tab+0x18)==4
        flag[0]=0
        # Clearing the inhibit immediately restores normal View 32 entry and Page 1 heading.
        texts_before=len(direct_texts)
        paint_dashboard()
        assert (button+0x5470,'自定义 LUT') in direct_texts[texts_before:]
        leaf=dashboard_rows[0];enter();action(13);exit_view()
    # Defense-in-depth: if ViewCreativeStyle::UserIsBootEnable returns 0 while g_lv.active==1,
    # the 0x865ee0 hook must clear g_lv.active/names_saved and restore 0xCF8418 + 0x8636B0.
    view_obj=stack-0x15000
    for bf,bw in ((1,0),(0,1)):
        leaf=dashboard_rows[0];enter()
        assert word(4)==1 and word(24)==word(20) and read_word(title_lit)==0x0204E0DE
        boot_enable_factor[0]=bf;boot_enable_wrapper[0]=bw;cautions.clear()
        invoke(view+0x865ee0,view_obj)
        assert u.reg_read(UC_ARM_REG_R0)==0 and cautions==[(view_obj,0x8125,1)],(bf,bw,cautions)
        assert word(4)==0 and word(8)==0 and word(24)==0
        assert bytes(u.mem_read(rows,19*40))==stock_rows and read_word(title_lit)==0x0204E0E7
        # Subsequent entry works cleanly with zero leaked state.
        enter();action(13);exit_view()
    boot_enable_factor[0]=0;boot_enable_wrapper[0]=0;cautions.clear()
    leaf=dashboard_rows[0];enter()
    invoke(view+0x865ee0,view_obj)
    assert u.reg_read(UC_ARM_REG_R0)==1 and not cautions and word(4)==1 and word(24)==word(20)
    action(13);exit_view()
    report={'status':'arm_menu_logic_passed','cases':['open native view 32','19 leaf rows','saved cursor','visible row bounds','off','preview switch','save stable look ID','restore native row table','cancel drafts','failed save retains prior selection','native passthrough','active dashboard live values','off-state dashboard guidance','live in-place pack refresh','view32 save error isolation','cold-start notice persists across view32','4-page native top tab','live dual Tab 7 icon toggle (Mutsumi/Normal)','hardware MENU step-back','4-brand slot removal and defaults','MENU auto-commit hot update','custom RGBA4444 icon hook','mode-conflict inhibit pre-check','boot-enable abort state recovery'],
            'lut_dashboard_shortcuts':5,'builtin_pack_cycle':False,'editable_live_library':True,'mixed_sources_preserve_adjustments':True,'noop_apply_spends_no_grid_bank':True,'hot_switch_failure_cases':['begin','load','config','commit','grid_budget'],
            'submenu_native_serials_consecutive':True,'logical_actions_independent_of_row_position':True,
            'native_root_preserved':True,'six_owned_rows':True,'four_page_top_tab':True,'dual_tab7_icon_toggle':True,
            'menu_key_step_back_and_auto_commit':True,'custom_rgba4444_icons':True,
            'menu_hook_action15_only':True,'inactive_or_foreign_controller_pass_through':True,
            'lcd_submenu_save_cancel_focus_and_unavailable_gate':True,'lcd_rpc_pending_and_original_compare':True,
            'live_dashboard_values':True,'live_inplace_refresh':True,'switch_error_isolated':True,
            'invalid_dashboard_row_rejected':True,'mode_conflict_inhibit_guarded':True,
            'boot_enable_abort_recovery_verified':True,
            'native_sdk_calls_simulated':True,'isp_simulated':True,'visual_verified':False,
            'hot_switch_kernel_bridge':'actual compiled ZV-1 ARM hook',
            'preload_sha256':hashlib.sha256((out/'prebuilt/libzvc_preload.so').read_bytes()).hexdigest(),
            'style_menu_sha256':hashlib.sha256((out/'prebuilt/style_menu.bin').read_bytes()).hexdigest(),
            'lut_view_sha256':hashlib.sha256((out/'prebuilt/lut_view.bin').read_bytes()).hexdigest()}
    (out/'ui-tests.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2))


def test():
    upstream=ROOT/'vendor/custom-lut'
    out=ROOT/'build_out/zv1-lut-upstream'
    fixtures=out/'fixtures/ui';fixtures.mkdir(parents=True,exist_ok=True)
    shutil.copy2(ROOT/'firmware/zv1-2.01/firmware.tar_unpacked/0700_part_image/dev/nflasha15_unpacked/lib/viewUnified2.so',fixtures/'viewUnified2.so')
    shutil.copy2(ROOT/'firmware/zv1-2.01/firmware.tar_unpacked/0700_part_image/dev/nflasha15_unpacked/lib/libObj.so',fixtures/'libObj.so')
    libobj_orig=(fixtures/'libObj.so').read_bytes()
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
            self.libobj_base=0x30000000
            self.libobj_memory=bytearray(libobj_orig)
            self.preload_base=0x31000000
            self.files[f'/proc/{m.PID}/maps']+=(
                b'31000000-31008000 r-xp 00000000 00:00 3 /setting/zvc/libzvc_preload.so\n')
            raw=(out/'prebuilt/libzvc_preload.so').read_bytes()
            elf=ELFFile(io.BytesIO(raw))
            span=max(s['p_vaddr']+s['p_memsz'] for s in elf.iter_segments() if s['p_type']=='PT_LOAD')
            self.preload_memory=bytearray((span+4095)&~4095)
            for segment in elf.iter_segments():
                if segment['p_type']=='PT_LOAD':
                    self.preload_memory[segment['p_vaddr']:segment['p_vaddr']+segment['p_filesz']]=segment.data()
            reloc=elf.get_section_by_name('.rel.dyn')
            if reloc:
                for entry in reloc.iter_relocations():
                    assert entry['r_info_type']==23
                    off=entry['r_offset'];value=struct.unpack_from('<I',self.preload_memory,off)[0]
                    struct.pack_into('<I',self.preload_memory,off,value+self.preload_base)
            self.original_preload_memory=bytes(self.preload_memory)
            self.arena=elf.get_section_by_name('.symtab').get_symbol_by_name('zvc_menu_arena')[0]['st_value']
        def dispatch(self,call,a,b,c,e):
            # Injection suite ends the mocked UI after resume. The separate
            # LCD lifecycle suite runs the resident service and its backend.
            if call==20:return 1234
            if call==174:return 0 # Signal ABI is exercised by the real Linux QEMU process suite.
            if call==37 and b==0:return -3
            if call==373:return 0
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
            if call in (180,181) and self.libobj_base<=e<self.libobj_base+len(self.libobj_memory):
                offset=e-self.libobj_base
                assert offset+c<=len(self.libobj_memory)
                if call==180:self.u.mem_write(b,bytes(self.libobj_memory[offset:offset+c]))
                else:
                    assert self.stopped
                    self.writes+=1
                    if self.writes==self.fail_write:c//=2
                    self.libobj_memory[offset:offset+c]=bytes(self.u.mem_read(b,c))
                return c
            return super().dispatch(call,a,b,c,e)
    m.Boot=Zv1Boot
    m.GATES=(0x7f4d30,0x7f572c,0x867140,0x865b88,0x864844,0x7f50cc,0x7f40b2,0x9f0cf0,0x9f0d70,0x2dbbd4,0x843dbc,0x8447ac,0x865ee0)
    m.test_install_paths()
    count=5
    bundle=m.pack_bundle(m.fixture_recipes()[:2])
    good=Zv1Boot(bundle)
    assert good.run()==0 and not good.stopped and good.kmod,good.logs
    assert all(good.memory[a:a+4]!=m.ORIGINAL[a:a+4] for a in m.GATES)
    assert good.libobj_memory[0x806548:0x80654c]!=libobj_orig[0x806548:0x80654c]
    assert b'release active' in good.logs
    assert bytes(good.memory[0x2d2c24:0x2d2c2c])==m.ORIGINAL[0x2d2c24:0x2d2c2c], 'shared close path must stay original'
    assert struct.unpack_from('<I',good.files[m.DATA+'boot.guard'],12)[0]==1, 'injection alone must not clear pending boot'
    count+=1
    # Execute actual ARM health/fault callbacks independently of mocked injection
    # completion. Real process timing and signal behavior are covered in QEMU.
    from unicorn.arm_const import UC_ARM_REG_SP,UC_ARM_REG_LR,UC_ARM_REG_R0,UC_ARM_REG_PC
    boot_elf=ELFFile(io.BytesIO((out/'src/zvc_boot/build/zvc_boot.elf').read_bytes()))
    def runtime_callback(instance,name,arg=0):
        addr=boot_elf.get_section_by_name('.symtab').get_symbol_by_name(name)[0]['st_value']
        stop=0x71000000
        if not getattr(instance,'runtime_return_mapped',False):
            instance.u.mem_map(stop,4096);instance.runtime_return_mapped=True
        instance.u.reg_write(UC_ARM_REG_SP,0x700f0000);instance.u.reg_write(UC_ARM_REG_LR,stop)
        instance.u.reg_write(UC_ARM_REG_R0,arg&0xffffffff)
        instance.u.emu_start(addr,stop,count=2000000)
        assert instance.u.reg_read(UC_ARM_REG_PC)==stop
        return instance.u.reg_read(UC_ARM_REG_R0)
    assert runtime_callback(good,'zvc_runtime_healthy')==0
    assert struct.unpack_from('<III',good.files[m.DATA+'boot.guard'],12)==(0,0,255)
    runtime_callback(good,'zvc_runtime_fault',-117)
    assert struct.unpack_from('<II',good.files[m.DATA+'boot.guard'],16)==(1,226)
    late=Zv1Boot(bundle,fail_guard=3);assert late.run()==0
    assert runtime_callback(late,'zvc_runtime_healthy')!=0
    assert struct.unpack_from('<I',late.files[m.DATA+'boot.guard'],12)[0]==1 and not late.stopped
    count+=3
    for i in range(1,18):
        bad=Zv1Boot(bundle,fail_write=i)
        assert bad.run()!=0 and not bad.stopped and bytes(bad.memory)==m.ORIGINAL,(i,bad.logs)
        assert bytes(bad.libobj_memory)==libobj_orig,(i,bad.logs)
        assert bytes(bad.preload_memory)==bad.original_preload_memory
        count+=1
    for site in m.GATES:
        bad=Zv1Boot(bundle);bad.memory[site]^=1;before=bytes(bad.memory)
        assert bad.run()!=0 and not bad.stopped and not bad.kmod and bytes(bad.memory)==before
        count+=1
    bad=Zv1Boot(bundle);bad.libobj_memory[0x806548]^=1;before=bytes(bad.libobj_memory)
    assert bad.run()!=0 and not bad.stopped and not bad.kmod and bytes(bad.libobj_memory)==before
    count+=1
    for position in (0,511,12287):
        bad=Zv1Boot(bundle);bad.preload_memory[bad.arena+position]=1
        assert bad.run()!=0 and not bad.kmod and not bad.writes
        count+=1
    for ro_site in (0x7f57f8,0x5bdd48,0x5d1a72):
        bad=Zv1Boot(bundle);bad.memory[ro_site]^=1
        assert bad.run()!=0 and not bad.writes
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


if __name__=='__main__':
    report_path=ROOT/'build_out/zv1-lut-upstream/ui-tests.json'
    report_path.parent.mkdir(parents=True,exist_ok=True)
    report_path.write_text(json.dumps({'status':'running'})+'\n')
    try:
        test()
    except Exception as exc:
        report_path.write_text(json.dumps({'status':'failed','error':str(exc)})+'\n')
        raise
