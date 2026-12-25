"""Host-only ZV-1 storage tests. --full streams both layouts to temporary files."""
import hashlib
import io
import json
from pathlib import Path
import struct
import sys
import tempfile
import unittest
from unittest.mock import patch

import preflight
from read_only_state import FACTORY, FACTORY_SHA
from review_backups import REPORT, review
from backup_integrity import verify_copies
from zv1_lut_transport import read_file, HEADER
from zv1_storage import (USER, RAW, VERSION, SERIAL_PROPERTY, MIB, Profile, identify,
                         observe, partition_table, settings_body, body_digest)
from install_actions import Installer

FULL = '--full' in sys.argv
if FULL:
    sys.argv.remove('--full')
SERIAL = b'test'


def settings():
    # Synthetic FAT12 image containing only a minimal, checksummed PMCA Backup.bin.
    data = bytearray(2048)
    struct.pack_into('<4sIIII', data, 12, b'BK4\0', 232, 4, 2044, 4)
    struct.pack_into('<HI', data, 256 + 231*6, 4, 0)
    struct.pack_into('<HI', data, 256 + 232*6 + 3*6, 1, (4 << 24) | 2044)
    data[2044:] = SERIAL
    struct.pack_into('<I', data, 32, sum(data))
    image = bytearray(20*MIB)
    struct.pack_into('<HBHBHHBH', image, 11, 512, 32, 1, 1, 512, 40960, 0xf8, 4)
    image[38] = 0x29
    image[54:62] = b'FAT12   '
    image[510:517] = b'\x55\xaa\xf8\xff\xff\xff\x0f'
    struct.pack_into('<11sB12xHHI', image, 2560, b'BACKUP  BIN', 32, 0x5021, 2, len(data))
    image[18944:18944+len(data)] = data
    return image, data


class FakeCamera:
    """Only read methods and a framed, bounded FileControl response stream."""
    def __init__(self, profile):
        self.profile = profile
        self.dev = self.driver = self
        self._sequence = 1
        self.serial = SERIAL
        self.image, db = settings()
        self.files = {'/setting/Backup.bin': db, '/setting/Backup.bak': db}
        self.props = {int(k,16): bytes.fromhex(v) for k,v in FACTORY.items()}
        self.reads = []
        user, b0, b1 = profile.value
        records = [('nflasha',0,user*MIB), ('nflashaB0',126,b0*MIB), ('nflashaB1',127,b1*MIB)]
        table = partition_table()
        records += [(f'nflasha{i}',i,size) for i,(_,size) in table.items()]
        self.partitions = '\n'.join(f'252 {i} {size//1024} {name}' for name,i,size in records)
        self.geometry = '\n'.join(f'{name}\n252:{i}\n' +
            (f'{table[i][0]//512}\n' if i in table else '') + str(size//512)
            for name,i,size in records)

    def run(self, command):
        if command == 'cat /version.txt': return VERSION
        if command == 'cat /proc/partitions': return self.partitions
        if command.startswith('(for n in nflasha '): return self.geometry
        if command == 'cat /proc/mounts': return '/dev/nflasha15 /usr ext2 ro 0 0'
        if command == '/bin/busybox --list': return 'cat\ndd\nls\nsha256sum\nxxd\ngrep\npidof'
        if command.startswith('/bin/busybox dd if=/dev/nflasha5 '): return '00'*512
        if command.startswith('/bin/busybox sha256sum /usr/lib/CautionConfig.so '): return FACTORY_SHA
        if command.startswith('/bin/busybox ls -ln '): return '- 1 0 0 %d' % len(self.files[command.split()[-1]])
        if command.startswith('/bin/busybox sha256sum '): return hashlib.sha256(self.files[command.split()[-1]]).hexdigest()
        if command.startswith('dmesg ') or command == 'cat /proc/meminfo': return ''
        raise AssertionError(command)

    def readHasp(self): pass
    def readTerminal(self): return b''
    def readBackup(self, key): return self.serial if key == SERIAL_PROPERTY else self.props[key]
    def readFile(self, path, sink): sink.write(self.files[path])
    def getId(self): return 0x054c,0x0336

    def write(self, request):
        path = request[HEADER.size+4:].rstrip(b'\0').decode()
        if path not in RAW or request[HEADER.size:HEADER.size+2] != b'\2\0':
            raise AssertionError('Unexpected FileControl request')
        self.reads.append(path)
        self.stream = self.responses(path)

    def read(self, length, timeout):
        return next(self.stream)

    def responses(self, path):
        total = self.profile.sizes[path]
        blank = bytes(32768)
        for start in range(0,total,MIB):
            yield HEADER.pack(total-start,0xff01,self._sequence,0,0,0,1)
            for offset in range(start,start+MIB,len(blank)):
                pos = offset-8*MIB
                if path == USER and 0 <= pos < len(self.image):
                    yield bytes(self.image[pos:pos+len(blank)])
                else:
                    yield blank
                yield b''


class StorageTest(unittest.TestCase):
    def test_profiles(self):
        for profile in Profile:
            camera = FakeCamera(profile)
            self.assertIs(observe(camera,camera.run)[0],profile)
            self.assertEqual(settings_body(camera.image),body_digest(SERIAL))
            profile.require_installable()
        self.assertTrue(Profile.ORIGINAL.hardware_verified)
        self.assertIsNone(Profile.ORIGINAL.warning)
        self.assertFalse(Profile.ALT_1888.hardware_verified)
        self.assertIn('1888/2/2 MiB',Profile.ALT_1888.warning)

    def test_reject_maps(self):
        table = partition_table()
        self.assertEqual(len(table),16)
        data = FakeCamera(Profile.ALT_1888).partitions
        for bad in (data.replace('1933312','1908736'), data.replace('2048 nflashaB0','4096 nflashaB0'),
                    data.replace('2048 nflashaB1','4096 nflashaB1'), data.replace('307200','1'),
                    data.replace('61440','61439'), data+'\n252 8 1 nflasha8',
                    data+'\n252 0 1933312 nflasha', data.split('\n',1)[1]):
            with self.assertRaises(ValueError):
                identify(bad,table)

    def test_reject_wrong_start_or_truncation(self):
        camera = FakeCamera(Profile.ALT_1888)
        original = camera.geometry
        for bad in (original.replace('180224','180225'),original.replace('1490944','1490945'),
                    original.replace('252:2\n','252:1\n'),original[:-1],original+'\n1'):
            camera.geometry = bad
            with self.assertRaises(ValueError):
                observe(camera,camera.run)

    def test_identity(self):
        for serial in (b'', bytes(4), b'\xff'*4, b'abc'):
            with self.assertRaises(ValueError):
                body_digest(serial)
        self.assertNotEqual(body_digest(b'body'),settings_body(settings()[0]))

    def test_reject_wrong_version_before_geometry(self):
        camera = FakeCamera(Profile.ALT_1888)
        calls = []
        def wrong_version(cmd):
            calls.append(cmd)
            return '2.02'
        with self.assertRaises(ValueError):
            observe(camera,wrong_version)
        self.assertEqual(calls,['cat /version.txt'])

    def test_review_rejects_legacy_state(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            state = dict(state='closed',terminal_disabled=True,service_returned=True,
                         write_mode=False,versions=[VERSION,VERSION])
            (p/'state.json').write_text(json.dumps(state))
            with self.assertRaisesRegex(ValueError,'Missing geometry'):
                review(p)

    def test_new_boot_and_short_read(self):
        camera = FakeCamera(Profile.ALT_1888)
        path = USER+'B0'
        self.assertEqual(read_file(camera,path,io.BytesIO(),2*MIB,profile=camera.profile),2*MIB)
        for size,profile in ((4*MIB,camera.profile),(2*MIB,None),(2*MIB,Profile.ORIGINAL)):
            with self.assertRaises(ValueError):
                read_file(camera,path,io.BytesIO(),size,profile=profile)
        for size in (2*MIB,2*MIB-1,2*MIB+1):
            response = [HEADER.pack(size,0xff01,camera._sequence,0,0,0,1),b'abc',b'']
            with patch.object(camera,'read',side_effect=response), self.assertRaises(RuntimeError):
                read_file(camera,path,io.BytesIO(),2*MIB,profile=camera.profile)

    def test_reject_same_file_and_hardlink(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            (p/'a').write_bytes(b'test')
            (p/'b').hardlink_to(p/'a')
            copy = dict(file='a',bytes=4,sha256=hashlib.sha256(b'test').hexdigest())
            for name in ('a','b'):
                with self.assertRaises(ValueError):
                    verify_copies(p,dict(copies=[copy,dict(copy,file=name)]),4)

    def test_wifi_and_flash_install_gates_intact(self):
        repo = preflight.REPO
        probe_src = (repo/'tools/flash/probe_zv1_lut.py').read_text(encoding='utf-8')
        self.assertIn('observe(', probe_src)
        for rel in ('tools/flash/install_zv1_lut_upstream.py', 'tools/flash/wbi.py',
                    'tools/flash/update_zv1_lut_bundle.py', 'tools/wifi/install_actions.py'):
            src = (repo/rel).read_text(encoding='utf-8')
            self.assertIn('observe(', src, rel)
            self.assertIn('require_installable()', src, rel)
            self.assertIn('storage_warning', src, rel)

    @unittest.skipUnless(FULL,'use --full for full-size simulated USB sessions')
    def test_sessions(self):
        for profile in (Profile.ALT_1888,Profile.ORIGINAL):
            with self.subTest(profile=profile), tempfile.TemporaryDirectory(dir=preflight.OUT) as tmp:
                p = Path(tmp)/'simulation'
                camera = FakeCamera(profile)
                fw = preflight.REPO/'firmware/zv1-2.01/firmware.tar_unpacked/0700_part_image/dev'
                library = (fw/'nflasha15_unpacked/lib/CautionConfig.so').read_bytes()
                self.assertEqual(hashlib.sha256(library).hexdigest(),FACTORY_SHA)
                camera.files['/usr/lib/CautionConfig.so'] = library
                def connect(driverName,complete):
                    for n,action in enumerate(('inspect','snapshots','backup','close')):
                        (p/'requests'/f'{n}.json').write_text(json.dumps(dict(action=action)))
                    complete(camera)
                with patch.object(preflight,'set_terminal'), patch.object(preflight,'exchange',
                        side_effect=lambda cam,cmd,*args,**kw: cam.run(cmd)):
                    state = preflight.session(p,False,dict(version=VERSION,size=len(library)),connect)
                self.assertEqual(state['state'],'closed',state.get('error'))
                self.assertEqual(camera.reads,[path for path in RAW for _ in range(2)])
                result = review(p)
                self.assertEqual(result['storage_profile'],profile.name)
                self.assertEqual(result['hardware_verified_layout'],profile.hardware_verified)
                self.assertTrue(result['no_unexplained_differences'])
                if profile is Profile.ALT_1888:
                    self.assertIn('storage_warning',result)
                else:
                    self.assertNotIn('storage_warning',result)
                (p/REPORT).write_text(json.dumps(result))
                live = observe(camera,camera.run)[1]
                self.assertEqual(review(p,live=live),result)
                installer = Installer.__new__(Installer)
                installer.camera,installer.run = camera,camera.run
                events = []
                installer.event = lambda kind,**kw: events.append((kind,kw))
                with patch('install_actions.ROOT',p.parent), patch('install_actions.review',wraps=review):
                    backup_dir = p.parent/'preflight-second'
                    p.rename(backup_dir)
                    try:
                        installer.require_backups()
                    finally:
                        backup_dir.rename(p)
                self.assertEqual(events[0][0],'two-pass-backups-verified')
                self.assertEqual(events[0][1]['storage_profile'],profile.name)
                camera.serial = b'body'
                with self.assertRaisesRegex(ValueError,'Different camera'):
                    review(p,live=observe(camera,camera.run)[1])
                with (p/'nflashaB0-2.bin').open('rb+') as stream:
                    stream.truncate(1024)
                with self.assertRaises(ValueError):
                    review(p)
                print(profile.name,'8 simulated raw reads, install gates and refusal checks passed',flush=True)


if __name__ == '__main__':
    unittest.main(verbosity=2)
