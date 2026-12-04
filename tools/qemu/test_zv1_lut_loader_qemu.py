#!/usr/bin/env python3
"""Test the original Sony loader and upstream preload in an isolated ARM guest.

No camera, SD card or physical disk is opened. The native application and imaging
hooks are not started. This checks the startup boundary that previously failed.
"""
import hashlib
import io
import json
import math
import os
from pathlib import Path
import re
import socket
import stat
import subprocess
import sys
import threading
import time

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tools/build'))
from build_zv1_lut import Toolchain
from elftools.elf.elffile import ELFFile


def run():
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument('--qemu',type=Path,required=True)
    parser.add_argument('--kernel',type=Path,required=True)
    parser.add_argument('--qemu-bin-dir',type=Path)
    parser.add_argument('--library-probe',type=Path,help='Optional static ARM catalog regression, run inside this isolated guest')
    parser.add_argument('--lcd-probe',type=Path,help='Optional static ARM LCD lifecycle regression')
    parser.add_argument('--output',type=Path,help='Separate evidence directory; defaults to the normal loader gate directory')
    parser.add_argument('--lcd-real-processes',action='store_true',help='QEMU-only /dev/mem fixture and real Linux process lifecycle probe (requires --lcd-probe)')
    parser.add_argument('--lcd-network-fixture',type=Path,help='QEMU-only flattened native network library for the suspend regression')
    options=parser.parse_args()
    if options.lcd_real_processes and not options.lcd_probe:
        parser.error('--lcd-real-processes requires --lcd-probe')
    if options.lcd_network_fixture and not options.lcd_real_processes:
        parser.error('--lcd-network-fixture requires --lcd-real-processes')
    package=ROOT/'build_out/zv1-lut-upstream/prebuilt'
    out=options.output.resolve() if options.output else ROOT/'build_out/zv1-lut-upstream/loader-qemu'
    out.mkdir(parents=True,exist_ok=True)
    preload=package/'libzvc_preload.so'
    with preload.open('rb') as stream:
        elf=ELFFile(stream)
        assert not any(t.entry.d_tag=='DT_NEEDED' for t in elf.get_section_by_name('.dynamic').iter_tags())
        assert not any(s.name and not s['st_value'] for s in elf.get_section_by_name('.dynsym').iter_symbols())
    source=out/'im-probe.c'
    source.write_text('''__attribute__((used)) static const char msg[]="ZV1_IM_PROBE_MAIN_OK\\n";
__attribute__((naked)) void _start(void) {
 __asm__ volatile("mov r0,#1\\nldr r1,=msg\\nmov r2,#21\\nmov r7,#4\\nsvc 0\\nmov r0,#0\\nmov r7,#1\\nsvc 0\\n");
}
''')
    tc=Toolchain();probe=out/'im.elf'
    tc.run('gcc','-march=armv7-a','-marm','-Os','-nostdlib','-fPIC','-pie',
           '-Wl,-e,_start','-Wl,--dynamic-linker=/lib/ld-linux.so.3',
           tc.path(source),'-o',tc.path(probe))
    with probe.open('rb') as stream:
        assert any(s['p_type']=='PT_INTERP' for s in ELFFile(stream).iter_segments()),'Probe must use the Sony dynamic loader'
    research=ROOT
    sys.path.insert(0,str(ROOT/'tools/fwtool'))
    from fwtool.archive import UnixFile,cramfs
    dev=ROOT/'firmware/zv1-2.01/firmware.tar_unpacked/0700_part_image/dev'
    stock=dev/'nflasha7_unpacked'
    entries={}
    for path in ['', '/bin', '/lib', '/dev', '/sbin', '/etc', '/proc', '/sys', '/tmp', '/setting', '/setting/zvc']:
        entries[path]=UnixFile(path,0,0,stat.S_IFDIR|0o755,0,0,None)
    for path in (stock/'lib').rglob('*'):
        if path.is_file():
            rel='/lib/'+path.relative_to(stock/'lib').as_posix();blob=path.read_bytes()
            entries[rel]=UnixFile(rel,len(blob),0,stat.S_IFREG|0o755,0,0,io.BytesIO(blob))
    aliases={'ld-linux.so.3':'ld-2.11.2.so'}
    for prefix in ['c','m','dl','pthread','rt','resolv','util','crypt','nsl','anl']:
        aliases['lib'+prefix+'.so.'+('0' if prefix in ['dl','pthread'] else '1' if prefix in ['rt','util','anl','crypt','nsl'] else '2' if prefix in ['resolv'] else '6')]='lib'+prefix+'-2.11.2.so'
    for alias,target in aliases.items():
        if not (stock/'lib'/target).is_file():continue
        blob=target.encode()
        entries['/lib/'+alias]=UnixFile('/lib/'+alias,len(blob),0,stat.S_IFLNK|0o777,0,0,io.BytesIO(blob))
    for name in ['busybox','sh']:
        blob=(stock/'bin/busybox').read_bytes()
        entries['/bin/'+name]=UnixFile('/bin/'+name,len(blob),0,stat.S_IFREG|0o755,0,0,io.BytesIO(blob))
    for name,major,minor in [('console',5,1),('null',1,3),('ttyAM0',204,64)]:
        entries['/dev/'+name]=UnixFile('/dev/'+name,(major<<8)|minor,0,stat.S_IFCHR|0o600,0,0,None)
    if options.lcd_real_processes:
        entries['/dev/mem']=UnixFile('/dev/mem',257,0,stat.S_IFCHR|0o600,0,0,None)
        entries['/tmp_network']=UnixFile('/tmp_network',0,0,stat.S_IFDIR|0o700,0,0,None)
    def add(path,blob,mode=stat.S_IFREG|0o555):
        entries[path]=UnixFile(path,len(blob),0,mode,0,0,io.BytesIO(blob))
    entries['/test']=UnixFile('/test',0,0,stat.S_IFDIR|0o755,0,0,None)
    add('/test/libzvc_preload.so',preload.read_bytes())
    add('/test/zvc_boot.elf',(package/'zvc_boot.elf').read_bytes())
    add('/test/im.elf',probe.read_bytes())
    add('/version.txt',b'29114_04.2021031701',stat.S_IFREG|0o444)
    add('/etc/ld.so.preload',b'',stat.S_IFREG|0o644)
    import struct,zlib
    body=struct.pack('<IIIIII',0x4743565a,0x31304452,1,2,0,1)
    add('/test/boot.guard',body+struct.pack('<I',zlib.crc32(body)),stat.S_IFREG|0o444)
    init=b'''#!/bin/sh
set -eu
/bin/busybox mount -t proc proc /proc
/bin/busybox mount -t tmpfs tmpfs /tmp
/bin/busybox mount -t tmpfs tmpfs /setting
/bin/busybox mkdir -p /setting/zvc
/bin/busybox cp /test/zvc_boot.elf /setting/zvc/zvc_boot.elf
/bin/busybox chmod 755 /setting/zvc/zvc_boot.elf
LD_PRELOAD=/test/libzvc_preload.so /bin/busybox echo ZV1_LOADER_ENV_OK
LD_PRELOAD=/test/libzvc_preload.so /bin/busybox sh -c 'busybox true; echo ZV1_LOADER_CHILD_OK'
printf '/test/libzvc_preload.so\\n' > /tmp/global-preload
/bin/busybox mount -o bind /tmp/global-preload /etc/ld.so.preload
/bin/busybox echo ZV1_LOADER_GLOBAL_OK
/bin/busybox sh -c 'busybox true; echo ZV1_LOADER_GLOBAL_CHILD_OK'
/bin/busybox touch /setting/zvc/zvc.disable
/setting/zvc/zvc_boot.elf
/bin/busybox grep -q 'disabled by' /tmp/zvc_boot.log
echo ZV1_LOADER_DISABLE_OK
/test/im.elf
/bin/busybox sleep 1
/bin/busybox grep -q 'disabled by' /tmp/zvc_boot.log
echo ZV1_LOADER_IM_FORK_OK
/bin/busybox rm /setting/zvc/zvc.disable
/bin/busybox cp /test/boot.guard /setting/zvc/boot.guard
/setting/zvc/zvc_boot.elf
/bin/busybox grep -q 'boot.guard blocks activation' /tmp/zvc_boot.log
echo ZV1_LOADER_GUARD_OK
: > /tmp/global-preload
/bin/busybox echo ZV1_LOADER_ROLLBACK_OK
echo ZV1_LOADER_CHECK_COMPLETE
while true; do /bin/busybox sleep 3600; done
'''
    if options.library_probe:
        add('/test/library-probe.elf',options.library_probe.read_bytes())
        init=init.replace(b'set -eu\n',b'set -eu\n/test/library-probe.elf\n')
    if options.lcd_probe:
        add('/test/lcd-probe.elf',options.lcd_probe.read_bytes())
        if options.lcd_real_processes:
            init=init.replace(b'/bin/busybox mkdir -p /setting/zvc\n',
                b'/bin/busybox mkdir -p /setting/zvc\n/bin/busybox mount -t tmpfs tmpfs /tmp_network\n/test/lcd-probe.elf\n')
        else:
            init=init.replace(b'set -eu\n',b'set -eu\n/test/lcd-probe.elf\n')
    if options.lcd_network_fixture:
        add('/test/net-flat.bin',options.lcd_network_fixture.read_bytes())
    add('/sbin/init',init)
    guest=out/'loader-check.cramfs'
    with guest.open('w+b') as stream:cramfs.writeCramfs(list(entries.values()),stream)
    with socket.socket() as temp:
        temp.bind(('127.0.0.1',0));port=temp.getsockname()[1]
    handoff=out/'handoff.bin'
    obj=out/'handoff.o';elf=out/'handoff.elf'
    tc.run('as','-march=armv7-a','-o',tc.path(obj),tc.path(ROOT/'src/qemu_handoff.S'))
    tc.run('ld','-Ttext=0x80000','-e','_start','-o',tc.path(elf),tc.path(obj))
    tc.run('objcopy','-O','binary',tc.path(elf),tc.path(handoff))
    append=(ROOT/'manifests/qemu-cmdline.txt').read_text().strip()
    append=re.sub(r'ramdisk_size=\d+',f'ramdisk_size={math.ceil(guest.stat().st_size/1024)+1024}',append)
    append=re.sub(r'initrd=0x4900000,0x[0-9a-f]+',f'initrd=0x4900000,{guest.stat().st_size:#x}',append)
    new=[str(options.qemu.resolve()),'-machine','cxd90045','-display','none','-monitor','none',
         '-chardev','stdio,id=stock,mux=on','-serial','chardev:stock','-nic','none','-no-reboot',
         '-icount','shift=2','-d','guest_errors,unimp','-D',str(out/'peripherals.log'),
         '-device','bionz_hibari,id=hibari,bus=/sio3','-connect-gpio','odev=gpio5,onum=14,idev=hibari,iname=ssi-gpio-cs',
         '-device','bionz_piroshki,id=piroshki,bus=/sio1','-connect-gpio','odev=gpio5,onum=6,idev=piroshki,iname=ssi-gpio-cs',
         '-kernel',str(options.kernel.resolve()),'-append',append,
         '-device',f'loader,file={guest},addr=0x4900000,force-raw=on','-smp','4',
         '-device',f'loader,file={handoff},addr=0x80000,cpu-num=0,force-raw=on',
         '-qmp',f'tcp:127.0.0.1:{port},server=on,wait=off']
    (out/'command.json').write_text(json.dumps(new,indent=2)+'\n')
    flags=getattr(subprocess,'CREATE_NO_WINDOW',0)
    env=os.environ.copy()
    if options.qemu_bin_dir:env['PATH']=str(options.qemu_bin_dir.resolve())+os.pathsep+env['PATH']
    process=subprocess.Popen(new,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,creationflags=flags,env=env)
    transcript=bytearray();completed=threading.Event()
    def collect():
        with (out/'serial.log').open('wb') as log:
            for line in process.stdout:
                transcript.extend(line);log.write(line);log.flush()
                if b'ZV1_LOADER_CHECK_COMPLETE' in line or b'LCD_QEMU_FAIL' in line:completed.set()
    thread=threading.Thread(target=collect,daemon=True);thread.start()
    connection=None;deadline=time.monotonic()+(180 if options.lcd_real_processes else 60)
    while time.monotonic()<deadline and process.poll() is None:
        try:connection=socket.create_connection(('127.0.0.1',port),1);break
        except OSError:time.sleep(.1)
    assert connection is not None,'QMP did not start'
    qmp=connection.makefile('rwb',buffering=0)
    greeting=json.loads(qmp.readline());assert 'QMP' in greeting
    def command(name):
        qmp.write(json.dumps({'execute':name}).encode()+b'\n')
        while True:
            line=qmp.readline()
            if not line:raise RuntimeError('QMP closed')
            result=json.loads(line)
            if 'return' in result:return result
            if 'error' in result:raise RuntimeError(result)
    command('qmp_capabilities')
    try:
        while process.poll() is None and time.monotonic()<deadline and not completed.wait(.2):pass
    finally:
        if process.poll() is None:command('quit')
        process.wait(timeout=10);thread.join(5);qmp.close();connection.close()
    markers=['ENV_OK','CHILD_OK','GLOBAL_OK','GLOBAL_CHILD_OK','DISABLE_OK','IM_FORK_OK','GUARD_OK','ROLLBACK_OK','CHECK_COMPLETE']
    found={m:('ZV1_LOADER_'+m).encode() in transcript for m in markers}
    library_ok=(not options.library_probe or b'QEMU_LIBRARY_HOT_OK' in transcript) and (not options.lcd_probe or b'LCD_QEMU_PASS' in transcript)
    report={'status':'native_loader_qemu_passed' if all(found.values()) and library_ok and process.returncode==0 else 'failed',
            'markers':found,'qemu_exit_code':process.returncode,'preload_sha256':hashlib.sha256(preload.read_bytes()).hexdigest(),
            'scope':'Sony ld-2.11.2 + original BusyBox, unchanged upstream preload, disabled/guarded static boot; no native camera application or kernel module',
            'camera_written':False}
    if options.library_probe:
        report['library_probe']={'passed':library_ok,'sha256':hashlib.sha256(options.library_probe.read_bytes()).hexdigest(),
                                 'kernel_services_mocked':True}
    if options.lcd_probe:report['lcd_probe']={'passed':b'LCD_QEMU_PASS' in transcript,'sha256':hashlib.sha256(options.lcd_probe.read_bytes()).hexdigest(),
        'real_linux_processes':options.lcd_real_processes,'physical_display_hardware_emulated':False}
    (out/'result.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2))
    if report['status']=='failed':print(bytes(transcript[-2500:]).decode(errors='replace'));raise SystemExit(1)


if __name__=='__main__':run()

