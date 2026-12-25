"""Replace only the verified 18-look data bundle using upstream install().

The five executable/menu files, preload and user configuration must match and
remain untouched. Back up the current bundle on host and camera. If needed,
invalidate WBI using the same original Sony utility as the successful install.
"""
import argparse
import hashlib
from io import BytesIO
import json
from pathlib import Path
import struct
import sys
import zlib

from zv1_lut_transport import read_file
from zv1_storage import observe

ROOT = Path(__file__).resolve().parents[2]

# These exact historical outputs failed the subsequent highlight audit.
# Keep backups readable for recovery, but never reinstall them as upgrades.
REJECTED_COLOUR_BUNDLES = {
    '07dc4584ec7bfb3967cca0473b87f18cd84ae2e3778eb96dc31ca57b5894acf6',
    '59276de4a643ea5f982da09d4c6c8cd5fa24c5aebf0ac9bdfdfaebcaccbb1fb3',
}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def reject_known_bad_colour_bundle(data):
    if sha(data) in REJECTED_COLOUR_BUNDLES:
        raise ValueError('This historical bundle failed the highlight audit; see build_out/zv1-lut-redo-v2/REPORT.md')


def bundle_entries(data):
    if len(data)<24:
        raise ValueError('Short bundle')
    magic,version,count,size=struct.unpack_from('<8sIII',data)
    if magic!=b'ZVLOOK01' or version!=1 or not 1<=count<=18 or size!=2156 or len(data)!=24+count*size:
        raise ValueError('Bundle exceeds the native 18-slot contract')
    if zlib.crc32(data[:-4])!=struct.unpack_from('<I',data,len(data)-4)[0]:
        raise ValueError('Bundle CRC mismatch')
    result={}
    for i in range(count):
        entry=data[20+i*size:20+(i+1)*size]
        if zlib.crc32(entry[:-4])!=struct.unpack_from('<I',entry,size-4)[0]:
            raise ValueError('Entry CRC mismatch')
        ident=entry[:32].split(b'\0')[0].decode('utf-8')
        if not ident or ident in result:
            raise ValueError('Duplicate/empty recipe ID')
        result[ident]=entry
    return result


def validate_selection_review(package,files):
    review=json.loads((package/'bundle-update-review.json').read_text(encoding='utf-8'))
    if review.get('schema') not in ('zv1-bundle-selection/1','zv1-bundle-selection/2') or review.get('operation')!='selection_merge':
        raise ValueError('Unknown selection review schema')
    sources={}
    for key,record in review['source_bundles'].items():
        raw=Path(record['path']).read_bytes()
        if sha(raw)!=record['sha256']:
            raise ValueError('Source bundle changed: '+key)
        sources[key]=bundle_entries(raw)
    actual=bundle_entries(files['zve10_looks.bin'])
    selected=review['selections']
    if len(selected)!=18 or list(actual)!=[r['id'] for r in selected]:
        raise ValueError('Selection order/count mismatch')
    for row in selected:
        expected=sources[row['source']][row['id']]
        if actual[row['id']]!=expected or sha(expected)!=row['entry_sha256']:
            raise ValueError('Selected recipe bytes changed')
    gate=review.get('structural_install_gate_passed') if review['schema']=='zv1-bundle-selection/2' else review['bundle_install_gate_passed']
    if sha(files['zve10_looks.bin'])!=review['output_bundle_sha256'] or not gate:
        raise ValueError('Selection output gate mismatch')
    return review


def validate_colour_acceptance(package,review,accept_known_limitations=False):
    if review.get('schema')!='zv1-bundle-selection/2':
        if not review['bundle_install_gate_passed']:
            raise ValueError('Matching offline fitting gate required')
        return
    raw=(package/'colour-validation.json').read_bytes()
    if sha(raw)!=review['colour_validation_sha256']:
        raise ValueError('Colour validation changed')
    validation=json.loads(raw)
    failed=[r['id'] for r in validation['recipes'] if not r['passed']]
    if validation['passed']!=review['colour_gate_passed'] or failed!=review['known_colour_limitations']:
        raise ValueError('Colour limitation disclosure mismatch')
    if not validation['passed'] and not (accept_known_limitations and review.get('user_authorization')):
        raise ValueError('Known colour limitations require explicit user acceptance; structural tests cannot override them')


def fat_free_space(image):
    """Count free clusters from an observed FAT volume, checking its mirrors."""
    if len(image)!=20*1024*1024 or image[510:512]!=b'\x55\xaa':
        raise ValueError('Unexpected settings FAT volume/header')
    sector=struct.unpack_from('<H',image,11)[0]
    spc=image[13];reserved=struct.unpack_from('<H',image,14)[0];fats=image[16]
    roots=struct.unpack_from('<H',image,17)[0]
    total=struct.unpack_from('<H',image,19)[0] or struct.unpack_from('<I',image,32)[0]
    fat_sectors=struct.unpack_from('<H',image,22)[0] or struct.unpack_from('<I',image,36)[0]
    if sector not in (512,1024,2048,4096) or not spc or spc&(spc-1) or not reserved or fats not in (1,2):
        raise ValueError('Invalid settings FAT geometry')
    data_start=reserved+fats*fat_sectors+(roots*32+sector-1)//sector
    clusters=(total-data_start)//spc
    if total*sector>len(image) or data_start>=total or clusters<=0:
        raise ValueError('Settings FAT geometry exceeds partition')
    kind=12 if clusters<4085 else 16 if clusters<65525 else 32
    tables=[image[(reserved+i*fat_sectors)*sector:(reserved+(i+1)*fat_sectors)*sector] for i in range(fats)]
    active=None
    if kind==32:
        flags=struct.unpack_from('<H',image,40)[0]
        if flags&0x80:active=flags&15
    if active is not None:
        if active>=fats:raise ValueError('Invalid active FAT index')
        tables=[tables[active]]
    def entries(table):
        values=[]
        for index in range(2,clusters+2):
            if kind==12:
                value=struct.unpack_from('<H',table,index+index//2)[0]
                value=(value>>4 if index&1 else value)&0xfff
            else:
                value=struct.unpack_from('<H' if kind==16 else '<I',table,index*(kind//8))[0]
                if kind==32:value&=0xfffffff
            values.append(value)
        return values
    observed=[entries(t) for t in tables]
    if any(t!=observed[0] for t in observed[1:]):
        raise ValueError('Settings FAT allocation mirrors differ')
    free=observed[0].count(0)
    return dict(method='read-only FAT allocation-table scan',fat_bits=kind,sector_bytes=sector,
                cluster_bytes=spc*sector,total_clusters=clusters,free_clusters=free,
                free_bytes=free*spc*sector,fat_copies=fats,active_fat=active,mirrors_verified=len(tables)>1)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--package', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--accept-known-colour-limitations', action='store_true')
    p.add_argument('--skip-capacity-check', action='store_true')
    a = p.parse_args()
    a.output.mkdir(parents=True, exist_ok=False)
    research = ROOT
    sys.path[:0] = [str(ROOT/'vendor/custom-lut/tools'), str(research/'tools/Sony-PMCA-RE'), str(research)]
    from camera_install import Camera, CameraError, UnknownResult, md5, read_payloads
    from install import install
    from pmca.commands.usb import senserShellCommand
    from zvcolor.devprobe import set_terminal
    from zvcolor.ramhello import exchange
    files = read_payloads(a.package/'prebuilt')
    reject_known_bad_colour_bundle(files['zve10_looks.bin'])
    fit = (validate_selection_review(a.package,files) if (a.package/'bundle-update-review.json').exists()
           else json.loads((a.package/'refit-report.json').read_text(encoding='utf-8')))
    arm = json.loads((a.package/'bundle-arm-checks.json').read_text())
    activated = json.loads((ROOT/'build_out/zv1-lut-upstream/activation.json').read_text())
    hashes = {n:sha(b) for n,b in files.items()}
    validate_colour_acceptance(a.package,fit,a.accept_known_colour_limitations)
    if hashes['zve10_looks.bin'] != fit['output_bundle_sha256']:
        raise ValueError('Matching offline fitting gate required')
    if arm['status'] != 'passed' or arm['files_sha256'] != hashes:
        raise ValueError('Matching actual-ARM data tests required')
    for name in files:
        if name != 'zve10_looks.bin' and hashes[name] != activated['files_sha256'][name]:
            raise ValueError('This action cannot change executable/menu payloads')
    fw = research/'firmware/zv1-2.01'
    sony = (fw/'updater.img_unpacked/bin/ud_wbi_drop.elf').read_bytes()
    conf = (fw/'firmware.tar_unpacked/0300_partconf/partinf.conf').read_bytes()
    if len(sony) != 6200 or sha(sony) != 'f2a5b27a0c11d55a612d61e61e82c55278efb744052ecb8ec2cbbd8851d0ea6e':
        raise ValueError('Sony cache utility fingerprint mismatch')
    if sha(conf) != 'ef8e3fc0a1fe2ca8d2c5cb2a167e7864066810bc6f120932ff1d60b9995b9810':
        raise ValueError('Sony utility partition configuration fingerprint mismatch')
    transcript = bytearray()
    result = dict(status='not_connected', package_sha256=hashes['zve10_looks.bin'],
                  updated_count=fit['updated_count'], retained_count=fit['retained_count'],
                  physical_color_accuracy_verified=False, persistent_bundle_readback_verified=False,
                  executable_files_unchanged=False, config_unchanged=False,
                  cold_activation_verified=False)
    result.update(colour_gate_passed=fit.get('colour_gate_passed',True),
                  known_colour_limitations=fit.get('known_colour_limitations',[]),
                  user_accepted_colour_limitations=bool(a.accept_known_colour_limitations),
                  capacity_check_skipped_by_user=bool(a.skip_capacity_check))
    if fit.get('operation')=='selection_merge':
        result.update(operation='selection_merge',catalog_count=18,retained_count=fit['retained_count'],
                      added_count=fit.get('added_count',0),
                      selected_ids=[r['id'] for r in fit['selections']])

    def progress(phase):
        (a.output/'progress.json').write_text(json.dumps(dict(phase=phase),indent=2)+'\n')

    class Adapter(Camera):
        def __init__(self, camera):
            self.camera = camera
            self.ordinal = 0
            self.uncertain = False

        def check(self):
            for _ in range(2):
                if self.shell('cat /version.txt') != '29114_04.2021031701':
                    raise CameraError('Expected ZV-1 firmware 2.01')

        def shell(self, command):
            self.ordinal += 1
            if not command.isascii() or len(command) > 1000:
                raise ValueError('Command exceeds bound')
            try:
                return exchange(self.camera,command,'bu'+str(self.ordinal),transcript,seconds=45,limit=65536)
            except TimeoutError as error:
                self.uncertain = True
                raise UnknownResult(str(error)) from error
            except RuntimeError as error:
                raise CameraError(str(error)) from error
            except Exception as error:
                self.uncertain = True
                raise UnknownResult(str(error)) from error

        def read(self, path, checksum):
            size = int(self.shell('busybox ls -ln '+path).split()[4])
            if not 0 <= size <= 131072:
                raise CameraError('Unexpected maintenance file size')
            stream = BytesIO()
            read_file(self.camera.dev,path,stream,size)
            data = stream.getvalue()
            if md5(data) != checksum:
                raise CameraError('FileControl checksum mismatch')
            return data

        def write_stage(self, data, path):
            if not path.startswith('/setting/zvc/stage-'):
                raise ValueError('Bundle update upload outside original staging path')
            try:
                self.camera.writeFile(path,data)
                stream = BytesIO()
                read_file(self.camera.dev,path,stream,len(data))
            except Exception as error:
                self.uncertain = True
                raise UnknownResult(str(error)) from error
            if stream.getvalue() != data:
                raise CameraError('Stage byte readback differs')
            self.verify(path, md5(data))

    def connected(camera):
        adapter = Adapter(camera)
        try:
            progress('reading_current_installation')
            camera.readHasp()
            # Match the established probe's clean terminal transition. A USB
            # driver already present may leave the prior shell mode selected.
            set_terminal(camera,False)
            set_terminal(camera,True)
            for _ in range(20):
                if not camera.dev.readTerminal():
                    break
            adapter.check()
            profile,_=observe(camera,adapter.shell)
            profile.require_installable()
            result['storage_profile']=profile.name
            if profile.warning:
                result['storage_warning']=profile.warning
                print('WARNING:',profile.warning,file=sys.stderr)
            if a.skip_capacity_check:
                result['capacity_check']=dict(status='skipped_at_user_request')
            else:
                if adapter.shell('cat /sys/class/block/nflasha2/dev /sys/class/block/nflasha2/size').split()!=['252:2','40960']:
                    raise CameraError('Settings partition geometry mismatch')
                adapter.shell('busybox sync')
                scans=[]
                for copy in (1,2):
                    stream=BytesIO()
                    read_file(camera.dev,'/dev/nflasha2',stream,20*1024*1024,180)
                    raw=stream.getvalue()
                    (a.output/f'settings-before-{copy}.bin').write_bytes(raw)
                    scans.append(dict(**fat_free_space(raw),sha256=sha(raw)))
                free_bytes=min(s['free_bytes'] for s in scans)
                required_bytes=4*len(files['zve10_looks.bin'])+1024*1024
                if free_bytes<required_bytes:
                    raise CameraError('Insufficient space for bundle staging, backup and reserve')
                result['capacity_check']=dict(bundle_bytes=len(files['zve10_looks.bin']),free_bytes_before=free_bytes,
                                              required_bytes_with_reserve=required_bytes,native_slots=18,settings_fat_scans=scans)
            before = {}
            for name in files:
                path = '/setting/zvc/'+name
                checksum = adapter.digest(path)
                if checksum is None:
                    raise CameraError('Current installation missing '+name)
                data = adapter.read(path,checksum)
                before[name] = data
                expected = fit['source_bundle_sha256'] if name == 'zve10_looks.bin' else hashes[name]
                if sha(data) != expected:
                    raise CameraError('Current camera file differs from reviewed source: '+name)
                (a.output/('before-'+name)).write_bytes(data)
            protected = {}
            for path in ('/etc/ld.so.preload','/setting/zvc/zvc.cfg','/setting/zvc/selected.txt'):
                checksum = adapter.digest(path)
                data = adapter.read(path,checksum) if checksum is not None else None
                protected[path] = checksum
                if data is not None:
                    (a.output/('before-'+path.rsplit('/',1)[-1])).write_bytes(data)
            if adapter.digest('/setting/zvc/zvc.disable') is not None:
                raise CameraError('Existing disable flag requires inspection')
            if adapter.shell('cat /sys/class/block/nflasha5/dev /sys/class/block/nflasha5/start /sys/class/block/nflasha5/size').split() != ['252:5','180224','122880']:
                raise CameraError('WBI geometry mismatch')
            result['current_bundle_sha256'] = sha(before['zve10_looks.bin'])
            # Two read-only WBI snapshots before changing any persistent data.
            progress('backing_up_warm_boot_cache')
            wbi_paths = [a.output/f'wbi-before-{i}.bin' for i in (1,2)]
            for path in wbi_paths:
                with path.open('xb') as stream:
                    read_file(camera.dev,'/dev/nflasha5',stream,60*1024*1024,240)
            with wbi_paths[0].open('rb') as f:
                wbi_sha = hashlib.file_digest(f,'sha256').hexdigest()
            with wbi_paths[1].open('rb') as f:
                if hashlib.file_digest(f,'sha256').hexdigest() != wbi_sha:
                    raise CameraError('Live WBI snapshots differ')
            with wbi_paths[0].open('rb') as f:
                header = f.read(512)
            if header != bytes(512) and header[:4] != b'WBI1':
                raise CameraError('Unknown WBI header')
            result['wbi_double_backup_sha256'] = wbi_sha
            progress('upstream_bundle_transaction')
            # The upstream transaction computes its changed set. All five
            # companion files already match, so only the data file is promoted.
            install(adapter,files,replace_bundle=True,skip_preload=True)
            for name, data in files.items():
                current = adapter.read('/setting/zvc/'+name,adapter.digest('/setting/zvc/'+name))
                if current != data:
                    raise CameraError('Final byte readback differs: '+name)
                if name == 'zve10_looks.bin':
                    (a.output/'installed-zve10_looks.bin').write_bytes(current)
            for path, checksum in protected.items():
                adapter.verify(path,checksum)
            result.update(persistent_bundle_readback_verified=True, executable_files_unchanged=True,
                          config_unchanged=True, preload_unchanged=True)
            if header[:4] == b'WBI1':
                progress('invalidating_only_warm_boot_cache')
                ramdir = '/tmp_network/zv1lut-install'
                adapter.shell('busybox mkdir '+ramdir)
                for name, data in [('ud_wbi_drop.elf',sony),('partinf.conf',conf)]:
                    remote = ramdir+'/'+name
                    camera.writeFile(remote,data)
                    stream = BytesIO()
                    read_file(camera.dev,remote,stream,len(data))
                    if stream.getvalue() != data:
                        raise CameraError('RAM utility readback failed')
                adapter.shell('busybox chmod 700 '+ramdir+'/ud_wbi_drop.elf')
                result['sony_utility_output'] = adapter.shell('cd '+ramdir+' && ./ud_wbi_drop.elf partinf.conf')
                after_path = a.output/'wbi-after.bin'
                with after_path.open('xb') as stream:
                    read_file(camera.dev,'/dev/nflasha5',stream,60*1024*1024,240)
                with after_path.open('rb') as after, wbi_paths[0].open('rb') as before_wbi:
                    if after.read(512) != bytes(512):
                        raise CameraError('WBI header not cleared')
                    before_wbi.seek(512)
                    while True:
                        x,y = after.read(1024*1024),before_wbi.read(1024*1024)
                        if x != y:
                            raise CameraError('Unexpected WBI modification outside header')
                        if not x:
                            break
                result['wbi_only_first_512_changed_verified'] = True
                for name in ('ud_wbi_drop.elf','partinf.conf'):
                    camera.deleteFile(ramdir+'/'+name)
                adapter.shell('busybox rmdir '+ramdir)
            else:
                result['wbi_already_invalid'] = True
            adapter.shell('sync')
            result['status'] = 'bundle_installed_waiting_for_restart'
            progress('bundle_written_and_verified')
        except Exception as error:
            result.update(status='failed', error=f'{type(error).__name__}: {error}',
                          transport_uncertain=adapter.uncertain)
        finally:
            try:
                set_terminal(camera,False)
                result['terminal_disabled'] = True
            except Exception as error:
                result.update(status='cleanup_failed', terminal_error=str(error))
    try:
        senserShellCommand(driverName='libusb',complete=connected)
    except Exception as error:
        result.update(status='failed',error=f'{type(error).__name__}: {error}')
    (a.output/'terminal.bin').write_bytes(transcript)
    (a.output/'installation.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))
    return 0 if result['status'] == 'bundle_installed_waiting_for_restart' else 2 if result['status'] == 'not_connected' else 1


if __name__ == '__main__':
    raise SystemExit(main())
