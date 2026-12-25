"""Offline upgrade refusal, preservation and transaction rollback regressions."""
import copy
import contextlib
import hashlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT/'tools/flash'), str(ROOT/'tools/wifi'), str(ROOT/'vendor/custom-lut/tools')]
from zv1_upgrade import KNOWN_EXECUTABLES, PROTECTED, PRELOAD as LINE, WIFI, WIFI_SHA, TESTED_SOURCES, validate, verify_files, verify_disable_receipt,verify_offline_tests,verify_wifi,verify_installed_files,create_disable_marker
from read_only_state import FACTORY, INSTALLED, FACTORY_SHA, INSTALLED_SHA, verify_state
from backup_integrity import verify_copies
from camera_install import FILES, DISABLED, PRELOAD, DEVICE_DIR, CameraError, UnknownResult
from install import install
from zv1_upgrade import (
    MENU_V1_EXECUTABLES,
    MENU_PERFORMANCE_EXECUTABLES,
    MENU_LIFECYCLE_EXECUTABLES,
    MENU_NETWORK_FIX_EXECUTABLES,
)
import importlib.util
spec=importlib.util.spec_from_file_location('upstream_upgrade_fixture',ROOT/'vendor/custom-lut/tools/test_install.py')
fixture=importlib.util.module_from_spec(spec);spec.loader.exec_module(fixture)
MemoryCamera=fixture.MemoryCamera

def sha(b):return hashlib.sha256(b).hexdigest()
TARGET = {n:sha(('new:'+n).encode()) for n in FILES}
def policy():
    files={p:{'bytes':5,'sha256':sha(b'prior')} for p in PROTECTED}
    files['/setting/zvc/lcd.cfg']=None
    files.update({'/setting/zvc/'+n:{'bytes':5,'sha256':v} for n,v in KNOWN_EXECUTABLES.items()})
    return dict(schema='zv1-full-upgrade/1',version='29114_04.2021031701',target_sha256=TARGET,
                wifi_properties=WIFI,wifi_library_sha256=WIFI_SHA,previous_files=files)

class UpgradeTest(unittest.TestCase):
    def setUp(self):
        self.silent=contextlib.ExitStack()
        self.silent.enter_context(contextlib.redirect_stdout(io.StringIO()))
        self.silent.enter_context(contextlib.redirect_stderr(io.StringIO()))
        self.addCleanup(self.silent.close)
    def camera(self):
        with patch.object(fixture,'read_payloads',return_value={n:('new:'+n).encode() for n in FILES}):c=MemoryCamera()
        c.files[PRELOAD]=LINE+b'\n';c.files[DISABLED]=b''
        c.files[DEVICE_DIR+'/lcd.cfg']=b'LCD user preferences'
        return c
    def test_profile_accepts_only_pinned_generation(self):
        validate(policy(),TARGET)
        for name in KNOWN_EXECUTABLES:
            p=policy();p['previous_files']['/setting/zvc/'+name]['sha256']='0'*64
            with self.subTest(name=name),self.assertRaises(ValueError):validate(p,TARGET)
    def test_menu_v1_upgrade_requires_whole_known_generation(self):
        p=policy()
        for name,digest in MENU_V1_EXECUTABLES.items():p['previous_files']['/setting/zvc/'+name]['sha256']=digest
        validate(p,TARGET)
        p['previous_files']['/setting/zvc/libzvc_preload.so']['sha256']=KNOWN_EXECUTABLES['libzvc_preload.so']
        with self.assertRaises(ValueError):validate(p,TARGET)
    def test_performance_repair_requires_exact_complete_generation(self):
        p=policy()
        for name,digest in MENU_PERFORMANCE_EXECUTABLES.items():
            p['previous_files']['/setting/zvc/'+name]['sha256']=digest
        validate(p,TARGET)
        for name in ('zvc_boot.elf','libzvc_preload.so','lut_view.bin'):
            mixed=copy.deepcopy(p)
            mixed['previous_files']['/setting/zvc/'+name]['sha256']=MENU_V1_EXECUTABLES[name]
            with self.subTest(name=name),self.assertRaises(ValueError):validate(mixed,TARGET)
    def test_profile_rejects_changed_target_or_missing_files(self):
        for key in ('version','schema','target_sha256','wifi_properties','wifi_library_sha256'):
            p=policy();p[key]=None
            with self.subTest(key=key),self.assertRaises(ValueError):validate(p,TARGET)
        p=policy();del p['previous_files']['/setting/zvc/zvc.cfg']
        with self.assertRaises(ValueError):validate(p,TARGET)
    def test_lifecycle_repair_requires_exact_complete_generation(self):
        p=policy()
        for name,digest in MENU_LIFECYCLE_EXECUTABLES.items():
            p['previous_files']['/setting/zvc/'+name]['sha256']=digest
        validate(p,TARGET)
        for name in ('zvc_boot.elf','libzvc_preload.so','lut_view.bin'):
            mixed=copy.deepcopy(p)
            mixed['previous_files']['/setting/zvc/'+name]['sha256']=MENU_PERFORMANCE_EXECUTABLES[name]
            with self.subTest(name=name),self.assertRaises(ValueError):validate(mixed,TARGET)
    def test_network_fix_upgrade_requires_exact_complete_generation(self):
        p=policy()
        for name,digest in MENU_NETWORK_FIX_EXECUTABLES.items():
            p['previous_files']['/setting/zvc/'+name]['sha256']=digest
        validate(p,TARGET)
        for name in ('zvc_boot.elf','libzvc_preload.so'):
            mixed=copy.deepcopy(p)
            mixed['previous_files']['/setting/zvc/'+name]['sha256']=MENU_LIFECYCLE_EXECUTABLES[name]
            with self.subTest(name=name),self.assertRaises(ValueError):validate(mixed,TARGET)
    def test_readback_detects_every_file_change(self):
        c=self.camera();review={'previous_files':{p:{'bytes':len(b),'sha256':sha(b)} for p,b in c.files.items() if p!=DISABLED}}
        verify_files(c,review)
        for path in review['previous_files']:
            original=c.files[path];c.files[path]+=b'corrupt'
            with self.subTest(path=path),self.assertRaises(ValueError):verify_files(c,review)
            c.files[path]=original
    def test_absent_lcd_and_foreign_preload_are_rejected(self):
        c=self.camera();review={'previous_files':{'/setting/zvc/lcd.cfg':None}}
        with self.assertRaises(ValueError):verify_files(c,review)
        c.files[PRELOAD]+=b'/other.so\n';b=c.files[PRELOAD]
        with self.assertRaises(ValueError):verify_files(c,{'previous_files':{PRELOAD:{'bytes':len(b),'sha256':sha(b)}}})
    def test_upgrade_preserves_all_user_files_and_disable(self):
        c=self.camera();before=c.files.copy();install(c,c.bundled)
        for path in PROTECTED:self.assertEqual(c.files[path],before[path])
        for name in KNOWN_EXECUTABLES:self.assertEqual(c.files[DEVICE_DIR+'/'+name],c.bundled[name])
        self.assertEqual(c.files[DISABLED],b'')
    def test_every_promotion_failure_rolls_back(self):
        for name in KNOWN_EXECUTABLES:
            c=self.camera();before=c.files.copy();c.fail=(DEVICE_DIR+'/'+name,CameraError('readback'))
            with self.subTest(name=name),self.assertRaises(CameraError):install(c,c.bundled)
            self.assertEqual({p:c.files[p] for p in before},before)
    def test_installed_hashes_describe_preserved_bundle_and_new_code(self):
        c=self.camera();bundle=DEVICE_DIR+'/zve10_looks.bin'
        review={'previous_files':{bundle:{'sha256':sha(c.files[bundle])}}}
        install(c,c.bundled);actual=verify_installed_files(c,c.bundled,review)
        self.assertEqual(actual['zve10_looks.bin'],review['previous_files'][bundle]['sha256'])
        self.assertNotEqual(actual['zve10_looks.bin'],sha(c.bundled['zve10_looks.bin']))
        c.files[DEVICE_DIR+'/lut_view.bin']+=b'corrupt'
        with self.assertRaises(ValueError):verify_installed_files(c,c.bundled,review)
    def test_unknown_outcome_keeps_disable_and_lock(self):
        c=self.camera();c.fail=(DEVICE_DIR+'/style_menu.bin',UnknownResult('lost acknowledgement'))
        with self.assertRaises(UnknownResult):install(c,c.bundled)
        self.assertIn(DISABLED,c.files);self.assertTrue(c.locked)
    def test_stage_failure_does_not_change_live_files(self):
        c=self.camera();before=c.files.copy();c.fail='stage'
        with self.assertRaises(CameraError):install(c,c.bundled)
        self.assertEqual({p:c.files[p] for p in before},before)
    def test_disable_receipt_binding(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp);(p/'preload-before.bin').write_bytes(LINE+b'\n')
            review={'previous_files':{PRELOAD:{'sha256':sha(LINE+b'\n')}}}
            (p/'result.json').write_text(json.dumps({'status':'disabled_waiting_for_cold_start'}))
            verify_disable_receipt(p/'result.json',review)
            (p/'preload-before.bin').write_bytes(b'other')
            with self.assertRaises(ValueError):verify_disable_receipt(p/'result.json',review)
    def test_disable_marker_is_verified_once_without_overwriting_existing(self):
        c=self.camera();before=c.files.copy()
        with self.assertRaises(ValueError):create_disable_marker(c)
        self.assertEqual(c.files,before)
        del c.files[DISABLED];create_disable_marker(c)
        self.assertEqual(c.files[DISABLED],b'')
        with self.assertRaises(ValueError):create_disable_marker(c)
    def test_backup_wifi_profiles_are_explicit_and_not_interchangeable(self):
        verify_state(FACTORY,FACTORY_SHA);verify_state(INSTALLED,INSTALLED_SHA,True)
        for props,digest,installed in [(INSTALLED,INSTALLED_SHA,False),(FACTORY,FACTORY_SHA,True),(INSTALLED,FACTORY_SHA,True),(FACTORY,INSTALLED_SHA,False)]:
            with self.assertRaises(ValueError):verify_state(props,digest,installed)
        for key in INSTALLED:
            p=dict(INSTALLED);p[key]='ff'
            with self.assertRaises(ValueError):verify_state(p,INSTALLED_SHA,True)
    def test_offline_evidence_rejects_stale_or_missing_sources(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);report=root/'build_out/upgrade/tests.json';report.parent.mkdir(parents=True)
            digests={}
            for name in TESTED_SOURCES:
                f=root/name;f.parent.mkdir(parents=True,exist_ok=True);f.write_bytes(b'test');digests[name]=sha(b'test')
            report.write_text(json.dumps({'status':'upgrade_offline_tests_passed','sources_sha256':digests}))
            verify_offline_tests(root)
            (root/TESTED_SOURCES[0]).write_bytes(b'changed')
            with self.assertRaises(ValueError):verify_offline_tests(root)
    def test_wifi_readback_gate(self):
        from types import SimpleNamespace
        props=dict(WIFI)
        device=SimpleNamespace(readBackup=lambda k:bytes.fromhex(props[hex(k)]))
        adapter=SimpleNamespace(shell=lambda cmd:WIFI_SHA+'  /usr/lib/CautionConfig.so')
        verify_wifi(device,adapter)
        props['0x1071c54']='00'
        with self.assertRaises(ValueError):verify_wifi(device,adapter)
        props.update(WIFI);adapter.shell=lambda cmd:'0'*64
        with self.assertRaises(ValueError):verify_wifi(device,adapter)
    def test_raw_copies_require_two_matching_saved_hashes(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp);record={'copies':[]}
            for name in ('a','b'):
                (p/name).write_bytes(b'abcd');record['copies'].append({'file':name,'bytes':4,'sha256':sha(b'abcd')})
            verify_copies(p,record,4)
            (p/'b').write_bytes(b'abce')
            with self.assertRaises(ValueError):verify_copies(p,record,4)
            record['copies'][1]['sha256']=sha(b'abce')
            with self.assertRaises(ValueError):verify_copies(p,record,4)
            verify_copies(p,record,4,identical=False)
            record['copies'].pop()
            with self.assertRaises(ValueError):verify_copies(p,record,4)

if __name__=='__main__':
    out=ROOT/'build_out/upgrade';out.mkdir(parents=True,exist_ok=True)
    result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(UpgradeTest))
    paths=TESTED_SOURCES
    (out/'tests.json').write_text(json.dumps({'status':'upgrade_offline_tests_passed' if result.wasSuccessful() else 'failed','cases':result.testsRun,'camera_access':False,'sources_sha256':{p:sha((ROOT/p).read_bytes()) for p in paths}},indent=2)+'\n')
    sys.exit(0 if result.wasSuccessful() else 1)
