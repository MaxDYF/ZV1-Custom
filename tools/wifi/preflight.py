"""Read-only ZV-1 persistent preflight and two-pass raw backups."""
import sys,json,time,functools,hashlib,struct,os
from pathlib import Path
OUT=Path(__file__).resolve().parents[2]/'build_out/wifi';OUT.mkdir(parents=True,exist_ok=True);REPO=OUT.parents[1];RESEARCH=REPO
TOOLKIT=REPO/'vendor/toolkit'
sys.path[:0]=[str(RESEARCH),str(RESEARCH/'tools/Sony-PMCA-RE'),str(TOOLKIT),str(REPO/'tools/flash')]
import usb.core,usb.backend.libusb1
import libusb_package
backend=usb.backend.libusb1.get_backend(find_library=libusb_package.find_library)
if backend is None:raise RuntimeError('USB backend unavailable')
usb.core.find=functools.partial(usb.core.find,backend=backend)
from pmca.commands.usb import senserShellCommand
from zvcolor.devprobe import set_terminal
from zvcolor.ramhello import exchange
from zv1_lut_transport import read_file,BLOCK_SIZES
import zve10_backup_properties as backup_properties
manifest=json.loads((OUT/'candidate.json').read_text())
from read_only_state import verify_state
if sys.argv[1:]==['--self-test']:
    assert manifest['helper_emulation_passed']
    print('Preflight imports and candidate fingerprints verified; no device access');sys.exit(0)
if sys.argv[2:] not in ([], ['--installed-wifi-read-only']):
    raise ValueError('Unknown preflight options')
installed_wifi = sys.argv[2:] == ['--installed-wifi-read-only']
output=OUT/sys.argv[1];output.mkdir(exist_ok=False);requests=output/'requests';requests.mkdir()
state={'state':'not_connected','write_mode':False,'firmware_write_requested':False,'backup_write_requested':False}
state['wifi_backup_profile']='known_installed' if installed_wifi else 'factory'
raw=bytearray();ordinal=0
def save():
    temporary=output/'state.tmp';temporary.write_text(json.dumps(state,indent=2));temporary.replace(output/'state.json')
    (output/'terminal.bin').write_bytes(raw)
def progress(**values):
    temporary=output/'progress.tmp';temporary.write_text(json.dumps(values,indent=2));temporary.replace(output/'progress.json')
def connected(camera):
    global ordinal
    state['state']='checking';save()
    try:
        camera.readHasp();set_terminal(camera,False);set_terminal(camera,True)
        for _ in range(20):
            if not camera.dev.readTerminal():break
        def run(command):
            global ordinal
            ordinal+=1
            value=exchange(camera,command,'pf'+str(ordinal),raw,seconds=45,limit=262144)
            (output/'terminal.bin').write_bytes(raw)
            return value
        state['versions']=[run('cat /version.txt') for _ in range(2)]
        if state['versions']!=[manifest['version']]*2:raise ValueError('Unknown camera version')
        state['applets']=run('/bin/busybox --list').splitlines()
        if not {'cat','dd','ls','sha256sum','xxd','grep','pidof'}.issubset(state['applets']):raise ValueError('Missing preflight applets')
        def capture(path,name,expected=None):
            info=run('/bin/busybox ls -ln '+path).split()
            if not info[0].startswith('-'):raise ValueError('Not a regular file: '+path)
            size=int(info[4])
            if not 0<=size<=32*1024*1024 or (expected is not None and size!=expected):raise ValueError('Unexpected regular file size')
            digest=run('/bin/busybox sha256sum '+path).split()[0]
            local=output/name;count=[0];h=hashlib.sha256()
            with local.open('xb') as stream:
                class Sink:
                    def write(self,b):
                        count[0]+=len(b)
                        if count[0]>size:raise ValueError('Read exceeded expected size')
                        h.update(b);return stream.write(b)
                camera.readFile(path,Sink())
                stream.flush();os.fsync(stream.fileno())
            if count[0]!=size or h.hexdigest()!=digest:raise ValueError('Regular file snapshot mismatch: '+path)
            return {'remote':path,'local':local.name,'bytes':size,'sha256':digest}
        def inspect():
            mounts=run('cat /proc/mounts');rows=[r.split() for r in mounts.splitlines() if len(r.split())==6 and r.split()[1]=='/usr']
            if len(rows)!=1 or rows[0][0]!='/dev/nflasha15' or rows[0][2]!='ext2' or 'ro' not in rows[0][3].split(','):raise ValueError('Unexpected /usr mount')
            partitions=run('cat /proc/partitions')
            sizes={x.split()[-1]:int(x.split()[2])*1024 for x in partitions.splitlines() if len(x.split())==4 and x.split()[2].isdigit()}
            for path,size in BLOCK_SIZES.items():
                if sizes.get(path.rsplit('/',1)[1])!=size:raise ValueError('Unexpected block geometry: '+path)
            props={hex(k):bytes(camera.readBackup(k)).hex() for k in [0x01070316,0x01071C54,0x00A5000B,0x00A5000C]}
            hashes=run('/bin/busybox sha256sum /usr/lib/CautionConfig.so /usr/lib/viewUnified2.so /usr/lib/libWlanResource.so /usr/wlan/bcm/bcm4339.bin /usr/kmod/bcmdhd.ko')
            verify_state(props,hashes.split()[0],installed_wifi)
            header=run('/bin/busybox dd if=/dev/nflasha5 bs=512 count=1 2>/dev/null | /bin/busybox xxd -p')
            header_bytes=bytes.fromhex(header)
            if len(header_bytes)!=512:raise ValueError('Unexpected WBI header read')
            wbi='already-invalid' if header_bytes==bytes(512) else 'valid-header' if header_bytes[:4]==b'WBI1' else 'unknown'
            markers=run("dmesg | /bin/busybox grep -i WARMBOOT; true")
            memory=run('cat /proc/meminfo')
            state['inspection']={'mounts':mounts,'partitions':partitions,'properties':props,'hashes':hashes,'wbi_status':wbi,'wbi_header_hex':header_bytes.hex(),'warmboot_markers':markers,'memory':memory}
            save();return state['inspection']
        def snapshots():
            if 'snapshots' in state:raise ValueError('Preserve existing snapshots; do not overwrite')
            inspect();records=[]
            for path,name,size in [('/usr/lib/CautionConfig.so','CautionConfig.before.so',manifest['size']),('/setting/Backup.bin','Backup.before.bin',None),('/setting/Backup.bak','Backup.before.bak',None)]:
                records.append(capture(path,name,size))
            for key in [0x01071C54,0x00A5000B,0x00A5000C]:
                backup_properties.dispatch(camera,{'action':'backup-read','id':hex(key)},output,False)
            state['snapshots']=records;save();return records
        def backup():
            if 'snapshots' not in state:raise ValueError('Snapshot original files first')
            if 'backups' in state:raise ValueError('Do not overwrite existing raw backup evidence')
            state['backups']={};save()
            for path in ['/dev/nflasha','/dev/nflashaB0','/dev/nflashaB1','/dev/nflasha5']:
                size=BLOCK_SIZES[path];records=[]
                for number in (1,2):
                    local=output/(path.rsplit('/',1)[1]+f'-{number}.bin');partial=local.with_suffix('.partial')
                    digest=hashlib.sha256();last=[-16777216]
                    progress(phase='backup',device=path,copy=number,bytes=0,total=size)
                    with partial.open('xb') as stream:
                        class Sink:
                            def write(self,b):digest.update(b);return stream.write(b)
                        def update(count,total):
                            if count-last[0]>=16777216 or count==total:
                                last[0]=count;progress(phase='backup',device=path,copy=number,bytes=count,total=total)
                        read_file(camera.dev,path,Sink(),size,600,update)
                        stream.flush();os.fsync(stream.fileno())
                    partial.replace(local)
                    with local.open('rb') as stream:independent=hashlib.file_digest(stream,'sha256').hexdigest()
                    if local.stat().st_size!=size or independent!=digest.hexdigest():raise ValueError('Saved raw backup verification failed')
                    records.append({'file':local.name,'bytes':size,'sha256':independent})
                state['backups'][path]={'copies':records,'identical':records[0]['sha256']==records[1]['sha256']};save()
            progress(phase='backup-complete');return state['backups']
        state['state']='ready';save();deadline=time.monotonic()+7200;closing=False
        while time.monotonic()<deadline and not closing:
            for path in sorted(requests.glob('*.json')):
                reply=path.with_suffix('.reply')
                if reply.exists():continue
                request=json.loads(path.read_text(encoding='utf-8-sig'));action=request.get('action')
                state['state']='busy';save()
                if action=='inspect':response=inspect()
                elif action=='snapshots':response=snapshots()
                elif action=='backup':response=backup()
                elif action=='close':response={'accepted':True};closing=True
                else:raise ValueError('Only read-only preflight actions are allowed')
                reply.write_text(json.dumps(response,indent=2));state['state']='ready';save()
                if closing:break
            time.sleep(.2)
        state['state']='closing'
    except Exception as e:state.update(state='failed',error=repr(e))
    finally:
        try:set_terminal(camera,False);state['terminal_disabled']=True
        except Exception as e:state.update(state='cleanup_failed',cleanup_error=repr(e))
        save()
try:
    senserShellCommand(driverName='libusb',complete=connected)
    if state['state']=='closing':state.update(state='closed',service_returned=True)
except Exception as e:state.update(state='failed',error=repr(e))
save()
sys.exit(0 if state['state']=='closed' else 2 if state['state']=='not_connected' else 1)
