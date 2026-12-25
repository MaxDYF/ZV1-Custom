"""Invalidate only a verified ZV-1 WBI header using the owner's original Sony utility."""
import argparse,sys,hashlib,json
from pathlib import Path
from io import BytesIO
r=Path(__file__).resolve().parents[2];sys.path[:0]=[str(r),str(r/'tools/Sony-PMCA-RE')]
from zvcolor.devprobe import set_terminal
from zvcolor.ramhello import exchange
from zv1_lut_transport import read_file
from zv1_storage import observe
from pmca.commands.usb import senserShellCommand
p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);p.add_argument('--write',action='store_true');a=p.parse_args();a.output.mkdir(parents=True,exist_ok=False)
result={'status':'not_connected','write_requested':a.write};log=bytearray();seq=0
utility=r/'firmware/zv1-2.01/updater.img_unpacked/bin/ud_wbi_drop.elf'
config=r/'firmware/zv1-2.01/firmware.tar_unpacked/0300_partconf/partinf.conf'
def connected(camera):
 global seq
 try:
  camera.readHasp();set_terminal(camera,False);set_terminal(camera,True)
  for _ in range(20):
   if not camera.dev.readTerminal():break
  def run(cmd):
   global seq
   seq+=1;return exchange(camera,cmd,'wbi'+str(seq),log,seconds=60,limit=65536)
  if run('cat /version.txt')!='29114_04.2021031701':raise ValueError('Unknown version')
  profile,storage=observe(camera,run)
  result['storage_profile']=profile.name
  if profile.warning:
   result['storage_warning']=profile.warning
   print('WARNING:',profile.warning,file=sys.stderr)
  if a.write:
   profile.require_installable()
   sys.path.insert(0,str(r/'tools/wifi'))
   from review_backups import review,DEFAULT
   review(DEFAULT,live=storage)
  header=bytes.fromhex(run('busybox dd if=/dev/nflasha5 bs=512 count=1 2>/dev/null | busybox xxd -p'))
  if header==bytes(512):result['status']='already_invalid';return
  if len(header)!=512 or header[:4]!=b'WBI1':raise ValueError('Unknown WBI header')
  if not a.write:result['status']='valid_wbi_requires_explicit_write';return
  tool=utility.read_bytes();cfg=config.read_bytes()
  if len(tool)!=6200 or hashlib.sha256(tool).hexdigest()!='f2a5b27a0c11d55a612d61e61e82c55278efb744052ecb8ec2cbbd8851d0ea6e':raise ValueError('Unknown Sony utility')
  rows=[line.split(b'#',1)[0].strip() for line in cfg.splitlines() if line.split(b'#',1)[0].strip()]
  if [int(v,0) for v in rows[4].split(b',')][:3]!=[0x05800000,62914560,2]:raise ValueError('Wrong partition table')
  hashes=[]
  for n in (1,2):
   path=a.output/f'wbi-{n}.bin'
   with path.open('xb') as f:read_file(camera.dev,'/dev/nflasha5',f,62914560,240,profile=profile)
   with path.open('rb') as f:hashes.append(hashlib.file_digest(f,'sha256').hexdigest())
  if hashes[0]!=hashes[1]:raise ValueError('WBI backup copies differ')
  if not any(len(v)==6 and v[1]=='/tmp_network' and v[2]=='tmpfs' and 'rw' in v[3].split(',') for v in [line.split() for line in run('cat /proc/mounts').splitlines()]):raise ValueError('RAM mount mismatch')
  directory='/tmp_network/zv1lut-install';run('busybox mkdir '+directory)
  for name,data in [('ud_wbi_drop.elf',tool),('partinf.conf',cfg)]:
   target=directory+'/'+name;camera.writeFile(target,data);back=BytesIO();camera.readFile(target,back)
   if back.getvalue()!=data:raise ValueError('RAM readback mismatch')
  run('busybox chmod 700 '+directory+'/ud_wbi_drop.elf')
  run('cd '+directory+' && ./ud_wbi_drop.elf partinf.conf')
  after=a.output/'wbi-after.bin'
  with after.open('xb') as f:read_file(camera.dev,'/dev/nflasha5',f,62914560,240,profile=profile)
  with after.open('rb') as f,(a.output/'wbi-1.bin').open('rb') as before:
   if f.read(512)!=bytes(512):raise ValueError('Invalidation failed')
   before.seek(512)
   while True:
    x,y=f.read(1048576),before.read(1048576)
    if x!=y:raise ValueError('WBI changed outside header')
    if not x:break
  for name in ['ud_wbi_drop.elf','partinf.conf']:camera.deleteFile(directory+'/'+name)
  run('busybox rmdir '+directory)
  result.update(status='header_only_verified',backup_sha256=hashes[0])
 except Exception as error:result.update(status='failed',error=str(error))
 finally:
  try:set_terminal(camera,False);result['terminal_disabled']=True
  except Exception as error:result.update(status='cleanup_failed',error=str(error))
senserShellCommand(driverName='libusb',complete=connected)
(a.output/'result.json').write_text(json.dumps(result,indent=2));(a.output/'terminal.bin').write_bytes(log);print(result)
if result['status'] not in ['already_invalid','valid_wbi_requires_explicit_write','header_only_verified']:raise SystemExit(1)
