"""Owner-confirmed persistent ZV-1 install session; no WBI write action exists."""
import sys,json,time,functools
from pathlib import Path
OUT=Path(__file__).resolve().parents[2]/'build_out/wifi';OUT.mkdir(parents=True,exist_ok=True);REPO=OUT.parents[1];RESEARCH=REPO
sys.path[:0]=[str(RESEARCH),str(RESEARCH/'tools/Sony-PMCA-RE'),str(REPO/'vendor/toolkit')]
import usb.core,usb.backend.libusb1
import libusb_package
backend=usb.backend.libusb1.get_backend(find_library=libusb_package.find_library)
if backend is None:raise RuntimeError('USB backend unavailable')
usb.core.find=functools.partial(usb.core.find,backend=backend)
from pmca.commands.usb import senserShellCommand
from zvcolor.devprobe import set_terminal
from zvcolor.ramhello import exchange
from install_actions import Installer,FACTORY,PATCHED,SIZE,SCOPE
if sys.argv[1:]==['--self-test']:
    print('Install dependencies and scope loaded; no camera access');sys.exit(0)
if '--owner-authorized-write' not in sys.argv[2:]:raise ValueError('Owner-authorized write mode required')
confirmation=OUT/'owner-confirmation.json'
approval=json.loads(confirmation.read_text(encoding='utf-8-sig'))
if approval.get('confirmed_scope')!=SCOPE or approval.get('approved') is not True or not approval.get('owner_confirmation'):
    raise ValueError('Exact owner confirmation missing')
output=OUT/sys.argv[1];output.mkdir(exist_ok=False);requests=output/'requests';requests.mkdir()
state={'state':'not_connected','write_mode':True,'apply_attempted':False,'wbi_write_requested':False}
raw=bytearray();ordinal=0
def save():
    p=output/'state.tmp';p.write_text(json.dumps(state,indent=2));p.replace(output/'state.json')
    (output/'terminal.bin').write_bytes(raw)
def connected(camera):
    global ordinal
    try:
        camera.readHasp();set_terminal(camera,False);set_terminal(camera,True)
        for _ in range(20):
            if not camera.dev.readTerminal():break
        def run(command):
            global ordinal
            ordinal+=1
            return exchange(camera,command,'install'+str(ordinal),raw,seconds=60,limit=262144)
        if [run('cat /version.txt') for _ in range(2)]!=['29114_04.2021031701']*2:raise ValueError('Unknown camera version')
        def review():
            mounts=run('cat /proc/mounts')
            rows=[r.split() for r in mounts.splitlines() if len(r.split())==6 and r.split()[1]=='/usr']
            digest=run('/bin/busybox sha256sum /usr/lib/CautionConfig.so').split()[0]
            size=int(run('/bin/busybox ls -ln /usr/lib/CautionConfig.so').split()[4])
            props={hex(k):bytes(camera.readBackup(k)).hex() for k in [0x01070316,0x01071C54,0x00A5000B,0x00A5000C]}
            safe=len(rows)==1 and rows[0][0]=='/dev/nflasha15' and rows[0][2]=='ext2' and 'ro' in rows[0][3].split(',') and size==SIZE and digest in [FACTORY,PATCHED]
            return {'usr_mount':rows,'library_sha256':digest,'library_bytes':size,'properties':props,'safe_to_close':safe}
        state['state']='ready';save();closing=False;deadline=time.monotonic()+7200
        while time.monotonic()<deadline and not closing:
            for path in sorted(requests.glob('*.json')):
                reply=path.with_suffix('.reply')
                if reply.exists():continue
                request=json.loads(path.read_text(encoding='utf-8-sig'));action=request.get('action')
                state['state']='busy';save()
                try:
                    if action=='apply':
                        if state['apply_attempted']:raise ValueError('One attempt only; inspect after any failure')
                        if request.get('confirmed_scope')!=SCOPE:raise ValueError('Request scope differs from approval')
                        state['apply_attempted']=True;save()
                        response=Installer(camera,run,output,confirmation,True).apply()
                        state['installation_verified_before_restart']=True
                    elif action=='rollback':
                        subject=Installer(camera,run,output,confirmation,True)
                        subject.require_backups()
                        before=subject.capture('/usr/lib/CautionConfig.so','CautionConfig.rollback-before.so',SIZE)
                        if subject.camera.readBackup(0x01070316)!=b'\x54':raise ValueError('Model selector differs')
                        from install_actions import KEYS,properties,sha
                        for key,(old,new) in KEYS.items():
                            value=bytes(camera.readBackup(key))
                            if value not in (old,new):raise ValueError('Unknown current property; no rollback')
                        if sha(before)==PATCHED:subject.patch_file('restore',before)
                        elif sha(before)!=FACTORY:raise ValueError('Unknown library; no rollback')
                        for key,(old,new) in KEYS.items():
                            value=bytes(camera.readBackup(key))
                            if value==new:properties.dispatch(camera,{'action':'backup-write','id':hex(key),'expected':new.hex(),'value':old.hex()},output,True)
                        response=review()
                        if response['library_sha256']!=FACTORY:raise ValueError('Rollback library verification failed')
                        subject.event('rollback_verified_waiting_for_restart',properties=response['properties'])
                    elif action=='review':response=review();state['last_review']=response
                    elif action=='restore-ro':
                        run('/bin/busybox mount -o remount,ro /usr');response=review()
                    elif action=='close':
                        response=review()
                        if not response['safe_to_close']:raise ValueError('Refusing close until known complete file and read-only /usr verified')
                        state['last_review']=response;closing=True
                    else:raise ValueError('Unknown action')
                    state['state']='ready'
                except Exception as e:
                    response={'error':repr(e),'automatic_retry_permitted':False};state.update(state='needs_review',error=repr(e))
                reply.write_text(json.dumps(response,indent=2));save()
                if closing:break
            time.sleep(.2)
        if not closing:
            state['last_review']=review()
            if not state['last_review']['safe_to_close']:raise ValueError('Timeout with unsafe close state')
        state['state']='closing';save()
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
