"""ZV-1-specific guards around the upstream byte writer and Backup action."""
import io,json,hashlib,secrets,os
from pathlib import Path
import zve10_backup_properties as properties

ROOT=Path(__file__).resolve().parents[2]/'build_out/wifi'
FACTORY='5b0152c3c936a26b2638023916bc739e2ec54804240296fe8f16af36d22cd11a'
PATCHED='34ff075845b6b897ed6b0af7e310d209ea7d4eb8ac9afbcedcddabd45823367f'
SIZE=16453532;OFFSET=0xcafb00;TARGET='/usr/lib/CautionConfig.so'
SCOPE='ZV-1 2.01: CautionConfig 0xCAFB00 15->0B; Backup 01071C54=01 A5000B=02 A5000C=16; mainland China; no WBI write'
KEYS={0x01071c54:(b'\x00',b'\x01'),0x00a5000b:(b'\x09',b'\x02'),0x00a5000c:(b'\x09',b'\x16')}
def sha(data):return hashlib.sha256(data).hexdigest()
class Installer:
    def __init__(self,camera,run,output,confirmation,write_mode):
        self.camera=camera;self.run=run;self.output=Path(output);self.sequence=0
        if write_mode is not True:raise ValueError('Explicit write-mode session required')
        approval=json.loads(Path(confirmation).read_text(encoding='utf-8-sig'))
        if approval.get('approved') is not True or approval.get('confirmed_scope')!=SCOPE or not approval.get('owner_confirmation'):
            raise ValueError('Exact owner-confirmed scope required')
        self.journal={'state':'preflight','scope':SCOPE,'owner_confirmation':approval['owner_confirmation'],'events':[],'wbi_write_requested':False}
        self.save()
    def save(self):
        p=self.output/'transaction.tmp';p.write_text(json.dumps(self.journal,indent=2));p.replace(self.output/'transaction.json')
    def event(self,kind,**data):self.journal['events'].append({'kind':kind,**data});self.save()
    def capture(self,path,label,expected_size=None):
        info=self.run('/bin/busybox ls -ln '+path).split()
        if not info[0].startswith('-'):raise ValueError('Expected regular file')
        size=int(info[4])
        if not 0<=size<=32*1024*1024 or (expected_size is not None and size!=expected_size):raise ValueError('Unexpected regular file size')
        digest=self.run('/bin/busybox sha256sum '+path).split()[0]
        result=bytearray()
        class Sink:
            def write(self,b):
                if len(result)+len(b)>size:raise ValueError('Read overflow')
                result.extend(b);return len(b)
        self.camera.readFile(path,Sink());data=bytes(result)
        if len(data)!=size or sha(data)!=digest:raise ValueError('Snapshot digest/length mismatch')
        self.sequence+=1;local=self.output/f'{self.sequence:03d}-{label}'
        with local.open('xb') as stream:stream.write(data);stream.flush();os.fsync(stream.fileno())
        self.event('snapshot',remote=path,file=local.name,bytes=size,sha256=digest)
        return data
    def usr_ro(self):
        rows=[r.split() for r in self.run('cat /proc/mounts').splitlines() if len(r.split())==6 and r.split()[1]=='/usr']
        if len(rows)!=1 or rows[0][0]!='/dev/nflasha15' or rows[0][2]!='ext2' or 'ro' not in rows[0][3].split(','):
            raise ValueError('Expected read-only /usr on nflasha15')
    def require_backups(self):
        p=ROOT/'preflight-second';state=json.loads((p/'state.json').read_text())
        if state.get('state')!='closed' or not state.get('terminal_disabled') or not state.get('service_returned'):
            raise ValueError('Completed read-only preflight required')
        expected={'/dev/nflasha':1954545664,'/dev/nflashaB0':4194304,'/dev/nflashaB1':4194304,'/dev/nflasha5':62914560}
        for device,size in expected.items():
            r=state['backups'][device]
            if len(r['copies'])!=2:raise ValueError('Two backups required')
            for record in r['copies']:
                file=p/record['file']
                with file.open('rb') as stream:digest=hashlib.file_digest(stream,'sha256').hexdigest()
                if record['bytes']!=size or file.stat().st_size!=size or digest!=record['sha256']:
                    raise ValueError('Saved backup verification failed')
            if not r['identical']:
                if device!='/dev/nflasha':raise ValueError('B0/B1/WBI copies differ')
                review=json.loads((p/'backup-differences-reviewed.json').read_text())
                if review.get('only_changed_file')!='/setting/.etools' or review.get('all_other_partitions_byte_identical') is not True or review.get('sha256_copies')!=[x['sha256'] for x in r['copies']]:
                    raise ValueError('Unexplained live backup differences')
        self.event('two-pass-backups-verified')
    def patch_file(self,action,before):
        before_hash,after_hash=(FACTORY,PATCHED) if action=='patch' else (PATCHED,FACTORY)
        if len(before)!=SIZE or sha(before)!=before_hash:raise ValueError('Unknown complete library; no patch')
        helper=(ROOT/(action+'.arm')).read_bytes()
        candidate=json.loads((ROOT/'candidate.json').read_text())
        if candidate.get('helper_emulation_passed') is not True or sha(helper)!=candidate['helpers'][action]['sha256']:raise ValueError('Helper lacks matching ARM tests')
        mounts=[r.split() for r in self.run('cat /proc/mounts').splitlines()]
        ram=[r for r in mounts if len(r)==6 and r[1]=='/tmp_network']
        if len(ram)!=1 or ram[0][2]!='tmpfs' or 'rw' not in ram[0][3].split(','):raise ValueError('Verified RAM workspace required')
        directory='/tmp_network/zv1wifi_'+secrets.token_hex(8);remote=directory+'/'+action+'.arm'
        inode=self.run('/bin/busybox ls -i '+TARGET).split()[0]
        created=False;uploaded=False;remount_attempted=False
        self.usr_ro()
        try:
            self.run('/bin/busybox mkdir -m 700 '+directory);created=True
            uploaded=True;self.camera.writeFile(remote,helper)
            back=io.BytesIO();self.camera.readFile(remote,back)
            if back.getvalue()!=helper:raise ValueError('Helper upload readback mismatch')
            self.run('/bin/busybox chmod 700 '+remote)
            self.event('helper-verified-in-RAM',sha256=sha(helper),remote=remote)
            remount_attempted=True
            self.run('/bin/busybox mount -o remount,rw /usr')
            try:
                self.event('byte-write-requested',action=action,offset=hex(OFFSET))
                self.run(remote)
                after=self.capture(TARGET,'CautionConfig.after-'+action+'.so',SIZE)
                if sha(after)!=after_hash or [i for i,(a,b) in enumerate(zip(before,after)) if a!=b]!=[OFFSET]:
                    raise ValueError('Full-file one-byte verification failed')
                if self.run('/bin/busybox ls -i '+TARGET).split()[0]!=inode:raise ValueError('Library inode changed')
                self.event('byte-write-verified',action=action,sha256=after_hash,inode=inode)
            finally:
                self.run('/bin/busybox mount -o remount,ro /usr');self.usr_ro()
        finally:
            if remount_attempted:self.usr_ro()
            if uploaded:self.run('/bin/busybox rm -f '+remote)
            if created:self.run('/bin/busybox rmdir '+directory)
            self.event('RAM-helper-cleaned',action=action)
    def apply(self):
        try:
            self.require_backups()
            if [self.run('cat /version.txt') for _ in range(2)]!=['29114_04.2021031701']*2:raise ValueError('Unknown camera version')
            self.usr_ro()
            if bytes(self.camera.readBackup(0x01070316))!=b'\x54':raise ValueError('Model selector changed')
            for key,(old,new) in KEYS.items():
                if bytes(self.camera.readBackup(key))!=old:raise ValueError('Original Backup value changed')
            header=bytes.fromhex(self.run('/bin/busybox dd if=/dev/nflasha5 bs=512 count=1 2>/dev/null | /bin/busybox xxd -p'))
            if header!=bytes(512):raise ValueError('WBI now requires separate review; no writes')
            before=self.capture(TARGET,'CautionConfig.original.so',SIZE)
            if sha(before)!=FACTORY:raise ValueError('Unknown factory library')
            self.capture('/setting/Backup.bin','Backup.original.bin');self.capture('/setting/Backup.bak','Backup.original.bak')
            self.patch_file('patch',before)
            for key,(old,new) in KEYS.items():
                self.capture('/setting/Backup.bin',f'Backup.before-{key:x}.bin')
                self.capture('/setting/Backup.bak',f'Backup.before-{key:x}.bak')
                self.event('property-write-requested',id=hex(key),expected=old.hex(),value=new.hex())
                response=properties.dispatch(self.camera,{'action':'backup-write','id':hex(key),'expected':old.hex(),'value':new.hex()},self.output,True)
                self.event('property-write-verified',**response)
            final={hex(k):bytes(self.camera.readBackup(k)).hex() for k in KEYS}
            if final!={hex(k):v[1].hex() for k,v in KEYS.items()}:raise ValueError('Final Backup verification failed')
            self.usr_ro()
            self.journal.update(state='verified_waiting_for_restart',final_properties=final,full_library_sha256=PATCHED,
                                WBI_already_invalid=True,WBI_written=False,owner_cold_boot_confirmed=False,menu_on_hardware_verified=False)
            self.save();return self.journal
        except Exception as e:
            self.journal.update(state='stopped_for_review',error=repr(e));self.save();raise
