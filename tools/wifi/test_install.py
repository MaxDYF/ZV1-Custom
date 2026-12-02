"""Host-only transaction tests; no camera or USB APIs are called."""
from pathlib import Path
import sys,json,hashlib,tempfile
P=Path(__file__).resolve().parents[2]/'build_out/wifi';REPO=P.parents[1]
sys.path.insert(0,str(REPO/'vendor/toolkit'))
import install_actions as action
original=(REPO/'firmware/zv1-2.01/firmware.tar_unpacked/0700_part_image/dev/nflasha15_unpacked/lib/CautionConfig.so').read_bytes()
assert action.sha(original)==action.FACTORY
results=[]
class FakeCamera:
    def __init__(self,scenario):
        self.scenario=scenario;self.ro=True;self.writes=[];self.backup_writes=[];self.flushes=[]
        data=bytearray(original)
        if scenario=='unknown_library':data[-1]^=1
        self.files={action.TARGET:bytes(data),'/setting/Backup.bin':b'BK4 snapshot primary','/setting/Backup.bak':b'BK4 snapshot secondary'}
        self.props={0x01070316:b'\x54',**{k:v[0] for k,v in action.KEYS.items()}}
    def readFile(self,path,sink):return sink.write(self.files[path])
    def writeFile(self,path,data):
        assert path.startswith('/tmp_network/zv1wifi_')
        self.files[path]=data+(b'X' if self.scenario=='corrupt_upload' else b'');self.writes.append(('RAM-upload',path))
    def readBackup(self,key):
        if self.scenario=='property_readback_error' and key==0x01071c54 and self.flushes:return b'\x02'
        return self.props[key]
    def writeBackup(self,key,value):self.props[key]=value;self.backup_writes.append((key,value.hex()))
    def saveBackup(self,group):self.flushes.append(group)
    def run(self,command):
        if command=='cat /version.txt':return '29114_04.2021031701'
        if command=='cat /proc/mounts':return f'/dev/nflasha15 /usr ext2 {"ro" if self.ro else "rw"},relatime 0 0\nnone /tmp_network tmpfs rw,size=1024k 0 0'
        if command.startswith('/bin/busybox ls -ln '):
            path=command.split()[-1];return f'-rw-r--r-- 1 0 0 {len(self.files[path])} Jan 1 1980 {path}'
        if command.startswith('/bin/busybox ls -i '):return '10150 '+command.split()[-1]
        if command.startswith('/bin/busybox sha256sum '):
            path=command.split()[-1];return action.sha(self.files[path])+'  '+path
        if command.startswith('/bin/busybox dd if=/dev/nflasha5 '):return bytes(512).hex()
        if command=='/bin/busybox mount -o remount,rw /usr':self.ro=False;return ''
        if command=='/bin/busybox mount -o remount,ro /usr':self.ro=True;return ''
        if command.startswith(('/bin/busybox mkdir ','/bin/busybox chmod ','/bin/busybox rmdir ')):return ''
        if command.startswith('/bin/busybox rm -f '):self.files.pop(command.split()[-1],None);return ''
        if command.startswith('/tmp_network/zv1wifi_'):
            assert not self.ro and self.files[command]==(P/'patch.arm').read_bytes()
            data=bytearray(self.files[action.TARGET]);assert data[action.OFFSET]==0x15
            data[action.OFFSET]=0x0b;self.files[action.TARGET]=bytes(data);self.writes.append(('library-byte',action.OFFSET))
            if self.scenario=='helper_sync_error':raise RuntimeError('helper exit 15 after write')
            return ''
        raise AssertionError(command)
class Subject(action.Installer):
    def require_backups(self):self.event('host-test-backups-mocked')
for scenario in ['normal','unknown_library','corrupt_upload','helper_sync_error','property_readback_error']:
    with tempfile.TemporaryDirectory(dir=P,prefix='hosttest-') as folder:
        folder=Path(folder);assert P.resolve() in folder.resolve().parents
        approval=folder/'test-only-approval.json'
        approval.write_text(json.dumps({'approved':True,'confirmed_scope':action.SCOPE,'owner_confirmation':'HOST TEST ONLY - NOT DEVICE AUTHORIZATION'}))
        camera=FakeCamera(scenario);subject=Subject(camera,camera.run,folder,approval,True)
        try:result=subject.apply();error=None
        except Exception as e:result=subject.journal;error=str(e)
        assert camera.ro and not any(p.startswith('/tmp_network/') for p in camera.files)
        if scenario=='normal':
            assert error is None and result['state']=='verified_waiting_for_restart'
            assert action.sha(camera.files[action.TARGET])==action.PATCHED
            assert camera.backup_writes==[(k,v[1].hex()) for k,v in action.KEYS.items()]
            assert camera.flushes==[k>>16 for k in action.KEYS]
        else:
            assert error and result['state']=='stopped_for_review'
            if scenario in ['unknown_library','corrupt_upload']:
                assert not any(w[0]=='library-byte' for w in camera.writes) and not camera.backup_writes
            if scenario=='helper_sync_error':assert not camera.backup_writes and action.sha(camera.files[action.TARGET])==action.PATCHED
            if scenario=='property_readback_error':assert camera.backup_writes==[(0x01071c54,'01')]
        results.append({'scenario':scenario,'passed':True,'state':result['state'],'backup_writes':camera.backup_writes})
with tempfile.TemporaryDirectory(dir=P,prefix='hosttest-') as folder:
    folder=Path(folder);assert P.resolve() in folder.resolve().parents
    camera=FakeCamera('normal')
    try:Subject(camera,camera.run,folder,folder/'missing-confirmation.json',False)
    except ValueError:pass
    else:raise AssertionError('Write-mode guard failed')
    assert not camera.writes and not camera.backup_writes
results.append({'scenario':'no_write_authorization','passed':True})
(P/'install-tests.json').write_text(json.dumps(results,indent=2))
print('Six host-only transaction tests passed; no USB/device calls')
