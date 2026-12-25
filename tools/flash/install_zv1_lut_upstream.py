#!/usr/bin/env python3
"""Use the upstream installer transaction with a model-specific Sony transport.

Requires matching offline checks. Backs up the camera before persistent changes;
tests the exact preload in RAM; keeps the upstream lock/disable/rollback logic.
"""
import argparse
import hashlib
from io import BytesIO
import json
from pathlib import Path
import shutil
import sys
import time

from zv1_lut_transport import read_file
from zv1_storage import observe, Profile, USER, RAW, settings_body, PARTINF_SHA
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'wifi'))
from review_backups import check_etools, review as review_backups


def sha(data):return hashlib.sha256(data).hexdigest()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',type=Path,required=True)
    p.add_argument('--research-root',type=Path,required=True)
    p.add_argument('--pmca-root',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--review',type=Path,required=True)
    p.add_argument('--preflight-only',action='store_true')
    p.add_argument('--backup-evidence',type=Path)
    p.add_argument('--live-snapshots',type=Path)
    p.add_argument('--upgrade-from',type=Path,help='Reviewed known previous generation; requires disabled cold start')
    p.add_argument('--disable-receipt',type=Path,help='Verified disable result for this installation')
    a=p.parse_args();a.output.mkdir(parents=True,exist_ok=False)
    package=a.root/'build_out/zv1-lut-upstream'
    upstream=a.root/'vendor/custom-lut'
    sys.path[:0]=[str(upstream/'tools'),str(a.pmca_root),str(a.research_root)]
    from camera_install import Camera,CameraError,UnknownResult,read_payloads,md5
    from install import install
    from pmca.commands.usb import senserShellCommand
    from zvcolor import devprobe
    from zvcolor.ramhello import exchange
    sys.path.insert(0,str(a.research_root/'tools/fwtool'))
    from fwtool.archive.fat import readFat
    def fat_hashes(path):
        values={}
        with path.open('rb') as stream:
            for entry in readFat(stream):
                if entry.contents is None:continue
                blob=entry.contents.read()
                if len(blob)!=entry.size:raise ValueError('Incomplete FAT file in backup')
                values[entry.path]=(entry.size,sha(blob))
        return values
    files=read_payloads(package/'prebuilt')
    arm=json.loads((package/'arm-tests.json').read_text())
    ui=json.loads((package/'ui-tests.json').read_text())
    loader=json.loads((package/'loader-qemu/result.json').read_text())
    review=json.loads(a.review.read_text())
    hashes={name:sha(data) for name,data in files.items()}
    upgrade=None
    if bool(a.upgrade_from) != bool(a.disable_receipt):
        raise ValueError('Upgrade review and disable receipt must be provided together')
    if a.upgrade_from:
        from zv1_upgrade import validate,verify_files,verify_disable_receipt,verify_offline_tests,verify_wifi,verify_installed_files
        verify_offline_tests(a.root)
        upgrade=validate(json.loads(a.upgrade_from.read_text()),hashes)
        verify_disable_receipt(a.disable_receipt,upgrade)
    if arm.get('status')!='upstream_arm_boot_cases_passed' or arm.get('files_sha256')!=hashes:
        raise ValueError('Matching ARM loader checks required')
    if ui.get('status')!='arm_menu_logic_passed' or ui.get('lut_view_sha256')!=hashes['lut_view.bin']:
        raise ValueError('Matching menu logic checks required')
    if loader.get('status')!='native_loader_qemu_passed' or loader.get('preload_sha256')!=hashes['libzvc_preload.so']:
        raise ValueError('Matching original Sony loader tests required')
    if (not a.preflight_only or upgrade) and (review.get('status')!='upstream_chain_reviewed' or review.get('files_sha256')!=hashes):
        raise ValueError('Matching upstream-chain review required')
    profile=json.loads((package/'profile.json').read_text())
    if not profile.get('uses_owned_menu_arena') or profile.get('native_zero_region_overwritten') is not False:
        raise ValueError('Requires plugin-owned executable storage')
    sony=a.research_root/'firmware/zv1-2.01/updater.img_unpacked/bin/ud_wbi_drop.elf'
    sony_tool=sony.read_bytes()
    if len(sony_tool)!=6200 or sha(sony_tool)!='f2a5b27a0c11d55a612d61e61e82c55278efb744052ecb8ec2cbbd8851d0ea6e':
        raise ValueError('Unknown Sony WBI utility')
    sony_config=(a.research_root/'firmware/zv1-2.01/firmware.tar_unpacked/0300_partconf/partinf.conf').read_bytes()
    if sha(sony_config)!=PARTINF_SHA:raise ValueError('Unknown Sony partition table')
    sony_rows=[line.split(b'#',1)[0].strip() for line in sony_config.splitlines() if line.split(b'#',1)[0].strip()]
    if [int(x.strip(),0) for x in sony_rows[4].split(b',')][:3]!=[0x05800000,60*1024*1024,2]:
        raise ValueError('Sony utility partition table differs')
    if shutil.disk_usage(a.output).free<6*1024**3:raise ValueError('Insufficient backup disk space')
    result={'status':'not_connected','upstream_installer_used':True,'files_sha256':hashes,
            'persistent_install_completed':False,'cold_start_verified':False,'default_look':'Off'}
    if a.preflight_only:
        if not a.live_snapshots or a.backup_evidence:
            raise ValueError('RAM preflight requires reviewed --live-snapshots')
        shared=a.live_snapshots
    else:
        if not a.backup_evidence or a.live_snapshots:
            raise ValueError('Installation requires --backup-evidence from RAM preflight')
        prior=json.loads((a.backup_evidence/'installation.json').read_bytes())
        if (prior.get('status')!='preflight_passed' or prior.get('files_sha256')!=hashes
                or prior.get('terminal_disabled') is not True or prior.get('native_preload_check_passed') is not True):
            raise ValueError('Closed RAM preflight matching this package required')
        if upgrade and prior.get('upgrade_review_sha256')!=sha(a.upgrade_from.read_bytes()):
            raise ValueError('Backup evidence does not match this upgrade')
        shared=Path(prior['shared_backup'])
    transcript=bytearray()
    def progress(phase,**values):
        (a.output/'progress.json').write_text(json.dumps({'phase':phase,**values},indent=2)+'\n')
    class Adapter(Camera):
        def __init__(self,camera):self.camera=camera;self.ordinal=0;self.uncertain=False
        def check(self):
            for _ in range(2):
                if self.shell('cat /version.txt')!='29114_04.2021031701':
                    raise CameraError('ZV-1 2.01 version mismatch')
        def shell(self,command):
            self.ordinal+=1
            if not command.isascii() or len(command)>1000:raise ValueError('Terminal command outside bound')
            try:return exchange(self.camera,command,'up'+str(self.ordinal),transcript,seconds=60,limit=65536)
            except TimeoutError as error:self.uncertain=True;raise UnknownResult(str(error)) from error
            except RuntimeError as error:raise CameraError(str(error)) from error
            except Exception as error:self.uncertain=True;raise UnknownResult(str(error)) from error
        def read(self,path,checksum):
            fields=self.shell('busybox ls -ln '+path).split();size=int(fields[4])
            if size>1024*1024:raise CameraError('Unexpected maintenance file size')
            sink=BytesIO();read_file(self.camera.dev,path,sink,size)
            data=sink.getvalue()
            if md5(data)!=checksum:raise CameraError('FileControl readback mismatch')
            return data
        def write_stage(self,data,path):
            if not (path.startswith('/setting/zvc/') or path.startswith('/etc/.zvc-')):
                raise ValueError('Upload outside original installer paths')
            try:
                self.camera.writeFile(path,data)
                sink=BytesIO();read_file(self.camera.dev,path,sink,len(data))
            except Exception as error:self.uncertain=True;raise UnknownResult(str(error)) from error
            if sink.getvalue()!=data:raise CameraError('Staged bytes differ')
            self.verify(path,md5(data))
    def connected(camera):
        adapter=Adapter(camera)
        try:
            previous=dict(devprobe.SECTIONS)
            try:
                devprobe.SECTIONS.clear();devprobe.SECTIONS.update({
                    'VERSION':'cat /version.txt','UNAME':'uname -a','MOUNTS':'cat /proc/mounts',
                    'PARTITIONS':'cat /proc/partitions','MODULES':'cat /proc/modules',
                    'LIRO':'cat /sys/module/liro/parameters/adr',
                    'WBI_GEOMETRY':'cat /sys/class/block/nflasha5/dev /sys/class/block/nflasha5/start /sys/class/block/nflasha5/size'})
                observation=devprobe.run_session(camera,a.output/'environment')
            finally:devprobe.SECTIONS.clear();devprobe.SECTIONS.update(previous)
            if observation['status']!='success' or not observation['terminal_disabled']:raise ValueError('Environment check failed')
            sections=observation['sections']
            if sections['LIRO']!='1666998272' or '3.0.27_nl-rt106+' not in sections['UNAME']:raise ValueError('Unexpected firmware runtime')
            if 'zvc_fl4 ' in sections['MODULES']:raise ValueError('An imaging plugin is already active')
            for path in ('/etc','/setting'):
                mounts=[m for m in observation['mounts'] if m['path']==path]
                if len(mounts)!=1 or mounts[0]['filesystem']!='vfat' or 'rw' not in mounts[0]['options']:
                    raise ValueError('Unexpected persistent mount')
            ram=[m for m in observation['mounts'] if m['path']=='/tmp_network']
            if len(ram)!=1 or ram[0]['filesystem']!='tmpfs':raise ValueError('RAM test directory unavailable')
            devprobe.set_terminal(camera,True)
            for _ in range(20):
                if not camera.dev.readTerminal():break
            profile,storage=observe(camera,adapter.shell)
            devprobe.set_terminal(camera,False)
            if not a.preflight_only:
                profile.require_installable()
            if sections['WBI_GEOMETRY'].split()!=['252:5','180224','122880']:raise ValueError('Unexpected WBI geometry')
            if a.backup_evidence and prior.get('storage')!=storage:raise ValueError('RAM preflight camera changed')
            result['storage']=storage
            result['storage_profile']=profile.name
            if a.preflight_only and profile is Profile.READ_ONLY:
                result['read_only_preflight_only']=True
                if upgrade:
                    raise ValueError('1888/2/2 MiB is read-only: upgrade is disabled')
            result['shared_backup']=str(shared.resolve())
            differences=review_backups(shared,live=storage,require_installable=not a.preflight_only)
            sizes=profile.sizes
            if upgrade:
                devprobe.set_terminal(camera,True)
                for _ in range(20):
                    if not camera.dev.readTerminal():break
                verify_files(adapter,upgrade)
                if adapter.digest('/setting/zvc/zvc.disable')!=md5(b''):
                    raise ValueError('Upgrade requires the verified empty disable marker and a cold start')
                verify_wifi(camera,adapter)
                result['upgrade_review_sha256']=sha(a.upgrade_from.read_bytes())
                devprobe.set_terminal(camera,False)
            # No shell execution occurs between each pair of raw backups.
            expected=differences['sha256_copies']
            result['backups']={USER:dict(bytes=sizes[USER],sha256_copies=expected,copies=2,
                paths=[str((shared/f'nflasha-{n}.bin').resolve()) for n in (1,2)],
                live_snapshots_not_byte_identical=expected[0]!=expected[1],
                only_changed_file=differences['only_changed_file'],all_other_partitions_byte_identical=True)}
            backup_paths=(*RAW[1:],USER+'10',USER+'2')
            backup_root=a.backup_evidence or a.output
            if a.backup_evidence:
                progress('verifying_host_backups')
                if prior['backups'][USER]!=result['backups'][USER]:raise ValueError('Shared backups changed')
                for path in backup_paths:
                    record=prior['backups'][path]
                    if record['bytes']!=sizes[path] or record['copies']!=2:raise ValueError('Backup geometry differs')
                    locals_=[backup_root/(Path(path).name+f'-{n}.bin') for n in (1,2)]
                    if locals_[0].samefile(locals_[1]):raise ValueError('Duplicate backup file')
                    for number,local in enumerate(locals_):
                        if local.resolve().parent!=backup_root.resolve() or local.stat().st_size!=sizes[path]:
                            raise ValueError('Backup file path or length differs')
                        with local.open('rb') as stream:
                            digest=hashlib.file_digest(stream,'sha256').hexdigest()
                        target=record['sha256_copies'][number] if path==USER+'2' and 'sha256_copies' in record else record['sha256']
                        if digest!=target:raise ValueError('Backup file hash differs')
                    result['backups'][path]=record
                result['backup_evidence']=str(backup_root.resolve())
            for path in (() if a.backup_evidence else backup_paths):
                hashes_seen=[];size=sizes[path]
                for number in (1,2):
                    progress('backup',device=path,copy=number,bytes=0,total=size)
                    digest=hashlib.sha256();local=a.output/(path.rsplit('/',1)[-1]+f'-{number}.bin')
                    with local.open('xb') as stream:
                        class Sink:
                            def write(self,body):digest.update(body);return stream.write(body)
                        last=[-16*1024*1024]
                        def update(count,total):
                            if count-last[0]>=16*1024*1024 or count==total:
                                last[0]=count;progress('backup',device=path,copy=number,bytes=count,total=total)
                        read_file(camera.dev,path,Sink(),size,600,update,profile=profile)
                    hashes_seen.append(digest.hexdigest())
                if hashes_seen[0]!=hashes_seen[1]:
                    if path!='/dev/nflasha2':raise ValueError('Double backups differ: '+path)
                    snapshots=[fat_hashes(a.output/f'nflasha2-{n}.bin') for n in (1,2)]
                    different=[name for name in snapshots[0].keys()|snapshots[1].keys() if snapshots[0].get(name)!=snapshots[1].get(name)]
                    if different!=['/.etools'] or any(values.get('/.etools',(0,))[0]!=4096 for values in snapshots):
                        raise ValueError('Settings backups have unexplained logical differences')
                    result['backups'][path]={'bytes':size,'sha256_copies':hashes_seen,'copies':2,
                        'live_snapshots_not_byte_identical':True,'only_changed_file':'/.etools',
                        'all_other_files_content_equal':True,'project_does_not_modify_excluded_file':True}
                else:result['backups'][path]={'bytes':size,'sha256':hashes_seen[0],'copies':2}
                (a.output/'backups.json').write_text(json.dumps(result['backups'],indent=2)+'\n')
            for path in RAW[1:]:
                if result['backups'][path]['sha256']!=differences['device_hashes'][path][0]:
                    raise ValueError('Boot or WBI backup changed since shared review')
            settings=[(backup_root/f'nflasha2-{n}.bin').read_bytes() for n in (1,2)]
            for image in settings:
                if len(image)!=sizes[USER+'2'] or settings_body(image)!=storage['body_sha256']:
                    raise ValueError('Settings backup belongs to another camera')
            if settings[0]!=settings[1]:check_etools(settings)
            wbi_path=backup_root/'nflasha5-1.bin'
            with wbi_path.open('rb') as stream:wbi_header=stream.read(512)
            if wbi_header!=bytes(512) and wbi_header[:4]!=b'WBI1':raise ValueError('Unknown WBI header')
            if upgrade and wbi_header!=bytes(512):raise ValueError('Upgrade never invalidates a valid WBI')
            progress('ram_loader_check')
            devprobe.set_terminal(camera,True)
            for _ in range(20):
                if not camera.dev.readTerminal():break
            adapter.check()
            old=adapter.digest('/etc/ld.so.preload')
            old_preload=adapter.read('/etc/ld.so.preload',old) if old is not None else b''
            if not upgrade and b'/setting/zvc/libzvc_preload.so' in old_preload:raise ValueError('Existing plugin startup line must be inspected first')
            if upgrade:verify_files(adapter,upgrade)
            (a.output/'preload-before.bin').write_bytes(old_preload)
            result['preload_originally_missing']=old is None
            result['existing_config_preserved']=adapter.digest('/setting/zvc/zvc.cfg') is not None
            if result['existing_config_preserved']:result['default_look']='existing saved configuration'
            ramdir='/tmp_network/zv1lut-install'
            adapter.shell('busybox mkdir '+ramdir)
            camera.writeFile(ramdir+'/libzvc_preload.so',files['libzvc_preload.so'])
            sink=BytesIO();read_file(camera.dev,ramdir+'/libzvc_preload.so',sink,len(files['libzvc_preload.so']))
            if sink.getvalue()!=files['libzvc_preload.so']:raise ValueError('RAM preload differs')
            output=adapter.shell('LD_PRELOAD='+ramdir+"/libzvc_preload.so /bin/busybox sh -c '/bin/busybox true; echo ZV1_PRELOAD_SAFE'")
            if output!='ZV1_PRELOAD_SAFE':raise ValueError('Native preload check failed')
            result['native_preload_check_passed']=True
            camera.deleteFile(ramdir+'/libzvc_preload.so');adapter.shell('busybox rmdir '+ramdir)
            if a.preflight_only:result['status']='preflight_passed';return
            progress('upstream_install')
            install(adapter,files)
            result['persistent_install_completed']=True
            result['installed_preload']=adapter.read('/etc/ld.so.preload',adapter.digest('/etc/ld.so.preload')).decode('ascii')
            for name,blob in files.items():
                if name=='zve10_looks.bin':continue  # Upstream intentionally preserves the existing user bundle.
                adapter.verify('/setting/zvc/'+name,md5(blob))
            result['post_install_busybox']=adapter.shell('busybox true; echo ZV1_GLOBAL_PRELOAD_SAFE')
            if result['post_install_busybox']!='ZV1_GLOBAL_PRELOAD_SAFE':raise ValueError('Global preload startup test failed')
            if upgrade:
                verify_files(adapter,upgrade,protected_only=True)
                verify_wifi(camera,adapter)
                result['installed_files_sha256']=verify_installed_files(adapter,files,upgrade)
                result['preserved_user_files']={path:upgrade['previous_files'][path] for path in ('/etc/ld.so.preload','/setting/zvc/zvc.cfg','/setting/zvc/zve10_looks.bin','/setting/zvc/lcd.cfg')}
                # The earlier explicit disable belongs to this reviewed upgrade.
                # Keep it through staging, rollback and loader verification.
                adapter.verify('/setting/zvc/zvc.disable',md5(b''))
                adapter.remove('/setting/zvc/zvc.disable')
                result['upgrade_disable_removed']=True
            if wbi_header[:4]==b'WBI1':
                progress('invalidate_warm_boot_cache')
                adapter.shell('busybox mkdir '+ramdir)
                for name,blob in [('ud_wbi_drop.elf',sony_tool),('partinf.conf',sony_config)]:
                    remote=ramdir+'/'+name;camera.writeFile(remote,blob)
                    sink=BytesIO();read_file(camera.dev,remote,sink,len(blob))
                    if sink.getvalue()!=blob:raise ValueError('Sony utility RAM readback differs')
                adapter.shell('busybox chmod 700 '+ramdir+'/ud_wbi_drop.elf')
                try:result['sony_wbi_output']=adapter.shell('cd '+ramdir+' && ./ud_wbi_drop.elf partinf.conf')
                except CameraError as error:result['sony_wbi_execution_error']=str(error)
                after_path=a.output/'wbi-after.bin'
                with after_path.open('xb') as stream:read_file(camera.dev,'/dev/nflasha5',stream,60*1024*1024,240)
                with after_path.open('rb') as after,wbi_path.open('rb') as before:
                    if after.read(512)!=bytes(512):raise ValueError('WBI header invalidation was not verified')
                    before.seek(512)
                    while True:
                        left=after.read(1024*1024);right=before.read(1024*1024)
                        if left!=right:raise ValueError('Unexpected WBI change outside its header')
                        if not left:break
                result['wbi_first_512_only_verified']=True
                for name in ('ud_wbi_drop.elf','partinf.conf'):camera.deleteFile(ramdir+'/'+name)
                adapter.shell('busybox rmdir '+ramdir)
            else:result['wbi_already_invalid']=True
            adapter.shell('sync')
            result['status']='installed_waiting_for_activation'
            progress('installed',default_look='Off')
        except Exception as error:
            result.update(status='failed',error=f'{type(error).__name__}: {error}',transport_uncertain=adapter.uncertain)
        finally:
            try:devprobe.set_terminal(camera,False);result['terminal_disabled']=True
            except Exception as error:result.update(status='cleanup_failed',terminal_error=str(error))
    try:senserShellCommand(driverName='libusb',complete=connected)
    except Exception as error:result.update(status='failed',error=f'{type(error).__name__}: {error}')
    (a.output/'terminal.bin').write_bytes(transcript)
    (a.output/'installation.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))
    return 0 if result['status'] in ('installed_waiting_for_activation','preflight_passed') else 2 if result['status']=='not_connected' else 1


if __name__=='__main__':raise SystemExit(main())
