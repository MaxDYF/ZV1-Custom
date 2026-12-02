"""Read-only ZV-1 permanent Wi-Fi postboot verification session."""
import sys,json,functools,time,os,struct
from pathlib import Path
OUT=Path(__file__).resolve().parents[2]/'build_out/wifi';OUT.mkdir(parents=True,exist_ok=True)
REPO=OUT.parents[1];RESEARCH=REPO
sys.path[:0]=[str(RESEARCH),str(RESEARCH/'tools/Sony-PMCA-RE')]
import usb.core,usb.backend.libusb1
import libusb_package
backend=usb.backend.libusb1.get_backend(find_library=libusb_package.find_library)
if backend is None:raise RuntimeError('USB backend unavailable')
usb.core.find=functools.partial(usb.core.find,backend=backend)
from pmca.commands.usb import senserShellCommand
from zvcolor.devprobe import set_terminal
from zvcolor.ramhello import exchange
if sys.argv[1:]==['--self-test']:
    print('Session dependencies loaded; read-only request allowlist ready');sys.exit(0)
output=OUT/sys.argv[1];output.mkdir(exist_ok=False)
requests=output/'requests';requests.mkdir()
state={'state':'not_connected','write_mode':False,'terminal_disabled':False,'service_returned':False}
raw=bytearray();ordinal=0
def save():
    tmp=output/'state.tmp';tmp.write_text(json.dumps(state,indent=2));tmp.replace(output/'state.json')
    (output/'terminal.bin').write_bytes(raw)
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
            return exchange(camera,command,'radio'+str(ordinal),raw,seconds=30,limit=196608)
        state['versions']=[run('cat /version.txt') for _ in range(2)]
        if state['versions']!=['29114_04.2021031701']*2:raise ValueError('Unknown camera version')
        state['original_properties']={hex(k):bytes(camera.readBackup(k)).hex() for k in [0x01070316,0x01071C54,0x00A5000B,0x00A5000C]}
        expected={'0x1070316':'54','0x1071c54':'01','0xa5000b':'02','0xa5000c':'16'}
        digest=run('/bin/busybox sha256sum /usr/lib/CautionConfig.so').split()[0]
        size=int(run('/bin/busybox ls -ln /usr/lib/CautionConfig.so').split()[4])
        mounts=run('cat /proc/mounts')
        rows=[r.split() for r in mounts.splitlines() if len(r.split())==6 and r.split()[1]=='/usr']
        markers=run('dmesg | /bin/busybox grep -i WARMBOOT; true')
        state['persistent_verification']={'library_sha256':digest,'library_bytes':size,'properties':state['original_properties'],
            'usr_mount':rows,'warm_resume':bool(markers.strip()),'warmboot_markers':markers}
        if digest!='34ff075845b6b897ed6b0af7e310d209ea7d4eb8ac9afbcedcddabd45823367f' or size!=16453532 or state['original_properties']!=expected:
            raise ValueError('Postboot file/properties do not match the installed patch')
        if len(rows)!=1 or rows[0][0]!='/dev/nflasha15' or rows[0][2]!='ext2' or 'ro' not in rows[0][3].split(','):
            raise ValueError('Unexpected postboot mount')
        state['state']='ready';save()
        deadline=time.monotonic()+1800
        closing=False
        while time.monotonic()<deadline and not closing:
            for path in sorted(requests.glob('*.json')):
                reply=path.with_suffix('.reply')
                if reply.exists():continue
                request=json.loads(path.read_text(encoding='utf-8-sig'))
                action=request.get('action')
                try:
                    if action=='close':
                        response={'accepted':True};closing=True
                    elif action=='radio':
                        query=request.get('query')
                        if query not in ['ver','country','channels','chanspecs','chanspec','channel','status','band','revinfo']:raise ValueError('Radio query not allowed')
                        response={'output':run('/usr/bin/wl '+query)}
                    elif action=='inventory':
                        response={'output':run("cat /proc/net/dev; cat /proc/modules; ls /sys/class/net; dmesg | /bin/busybox grep -i -E 'bcm|dhd|wlan|nvram|sdio' | /bin/busybox tail -80; true")}
                    elif action=='menu':
                        pid=run('/bin/busybox pidof im.elf').strip()
                        if not pid.isdecimal():raise ValueError('Expected one camera UI process')
                        text=run('cat /proc/'+pid+'/maps');maps=[row.split() for row in text.splitlines()]
                        heads=[r for r in maps if len(r)>=6 and r[1:3]==['r-xp','00000000'] and r[-1]=='/usr/lib/CautionConfig.so']
                        if len(heads)!=1:raise ValueError('Camera menu library base is not unique')
                        base=int(heads[0][0].split('-')[0],16);address=base+0x10c889c
                        covers=[r for r in maps if int(r[0].split('-')[0],16)<=address and address+12<=int(r[0].split('-')[1],16) and r[1].startswith('rw')]
                        if len(covers)!=1:raise ValueError('Menu object outside current writable mappings')
                        data=bytes.fromhex(run('/bin/busybox dd if=/proc/'+pid+'/mem bs=1 skip='+str(address)+' count=12 2>/dev/null | /bin/busybox xxd -p'))
                        if len(data)!=12:raise ValueError('Incomplete runtime menu read')
                        vtable,table,count=struct.unpack('<III',data)
                        kind='Type01' if table==base+0xfb7c88 and count==5 else 'TypeYF' if table==base+0xfb887c and count==4 else 'other'
                        response={'pid':int(pid),'base':hex(base),'menu_object':hex(address),'table':hex(table),'count':count,'type':kind}
                        state['runtime_menu']=response
                    elif action=='properties':
                        response={hex(k):bytes(camera.readBackup(k)).hex() for k in [0x01070316,0x01071C54,0x00A5000B,0x00A5000C]}
                    else:raise ValueError('Unknown action')
                except (RuntimeError,ValueError) as e:response={'refused_or_command_failed':str(e)}
                reply.write_text(json.dumps(response,indent=2));save()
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
