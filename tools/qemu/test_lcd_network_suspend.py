"""Run factory network unmount ARM code with production LCD service/client.

Real Sony Linux umount; synthetic VPH and explicitly adapted trace/message IPC.
No camera access and no claim to emulate complete Sony power cycles.
"""
import argparse,hashlib,json,subprocess,sys
from pathlib import Path
from elftools.elf.elffile import ELFFile
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tools/build'))
from build_zv1_lut import Toolchain
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser(description=__doc__)
 p.add_argument('--qemu',type=Path,required=True);p.add_argument('--kernel',type=Path,required=True)
 p.add_argument('--qemu-bin-dir',type=Path);p.add_argument('--output',type=Path,default=ROOT/'build_out/lcd-network-regression')
 a=p.parse_args();o=a.output.resolve();o.mkdir(parents=True,exist_ok=True)
 report=o/'review.json';report.write_text('{"status":"running","camera_access":false}\n')
 lib=ROOT/'firmware/zv1-2.01/firmware.tar_unpacked/0700_part_image/dev/nflasha15_unpacked/lib/libInfraNetInitializer.so'
 assert sha(lib)=='a65f6fd37a380f85177ec2cf9d370dfdf3f6c586a2be0a60ec3280bc3d8f5cfe'
 flat=bytearray(65536)
 with lib.open('rb') as f:
  for s in ELFFile(f).iter_segments():
   if s['p_type']=='PT_LOAD':
    assert s['p_vaddr']+s['p_memsz']<=len(flat)
    flat[s['p_vaddr']:s['p_vaddr']+s['p_filesz']]=s.data()
 (o/'net-flat.bin').write_bytes(flat)
 prefix=(ROOT/'tools/qemu/test_lcd_process_lifecycle.c').read_text().split('int main(void) {')[0]
 prefix=prefix.replace('if(!child){zvc_lcd_service(im_pid);','if(!child){SC(6,lcd_memfd,0,0);zvc_lcd_service(im_pid);')
 (o/'probe.c').write_text(prefix+(ROOT/'tools/qemu/test_lcd_network_suspend.c').read_text())
 cal=(ROOT/'src/enhancements/zvp_color_cal.c').read_text()
 for h in ['errno.h','stdio.h','string.h']:cal=cal.replace('#include <'+h+'>','')
 (o/'cal.c').write_text('#include "zvp_color_cal.h"\nvoid *memcpy(void *,const void *,size_t);\nvoid *memset(void *,int,size_t);\n'+cal)
 tc=Toolchain();binary=o/'probe.elf'
 tc.run('gcc','-march=armv7-a','-marm','-mfpu=vfpv3-d16','-mfloat-abi=softfp','-Os','-ffreestanding','-fno-builtin','-fno-stack-protector','-nostdlib','-static','-Wl,-e,_start','-I',tc.path(ROOT/'src/enhancements'),'-I',tc.path(ROOT/'tools/build'),tc.path(o/'probe.c'),tc.path(o/'cal.c'),'-lgcc','-o',tc.path(binary))
 command=[sys.executable,str(ROOT/'tools/qemu/test_zv1_lut_loader_qemu.py'),'--qemu',str(a.qemu),'--kernel',str(a.kernel),'--output',str(o/'guest'),'--lcd-probe',str(binary),'--lcd-real-processes','--lcd-network-fixture',str(o/'net-flat.bin')]
 if a.qemu_bin_dir:command+=['--qemu-bin-dir',str(a.qemu_bin_dir)]
 (o/'command.json').write_text(json.dumps(command,indent=2))
 run=subprocess.run(command,capture_output=True,text=True);(o/'run.log').write_text(run.stdout+run.stderr)
 serial=(o/'guest/serial.log').read_text(errors='replace')
 counts={k:serial.count('NATIVE_SOCKET_'+k.upper()+'_RESUME_PASS') for k in ['off','on']}
 client_checks=serial.count('NATIVE_CLIENT_EXCLUSION_WITHOUT_MOUNT_PIN_PASS')
 passed=run.returncode==0 and counts=={'off':20,'on':20} and client_checks==2 and 'LCD_QEMU_PASS' in serial and 'LCD_QEMU_FAIL' not in serial
 paths=[lib,a.kernel.resolve(),binary,ROOT/'tools/qemu/test_lcd_network_suspend.c',Path(__file__),ROOT/'tools/qemu/test_lcd_process_lifecycle.c',ROOT/'tools/qemu/test_zv1_lut_loader_qemu.py']
 paths += list((ROOT/'src/enhancements').glob('zv1_lcd_*'))
 result={'status':'lcd_native_network_suspend_passed' if passed else 'failed','camera_access':False,'full_power_cycle_emulated':False,'native_function_body_unchanged':True,'message_and_trace_ipc_adapted':True,'production_service_and_client':True,'cycles':counts,'runner_exit_code':run.returncode,'boot_sha256':sha(ROOT/'build_out/zv1-lut-upstream/prebuilt/zvc_boot.elf'),'preload_sha256':sha(ROOT/'build_out/zv1-lut-upstream/prebuilt/libzvc_preload.so'),'sha256':{str(x):sha(x) for x in paths}}
 report.write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))
 if not passed:raise SystemExit(1)
if __name__=='__main__':main()
