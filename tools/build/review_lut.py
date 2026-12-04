"""Validate matching offline evidence and prepare a review record, never device authorization."""
from pathlib import Path
import hashlib,json
r=Path(__file__).resolve().parents[2];p=r/'build_out/zv1-lut-upstream'
hashes={f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in (p/'prebuilt').iterdir() if f.name!='manifest.json'}
arm=json.loads((p/'arm-tests.json').read_text());ui=json.loads((p/'ui-tests.json').read_text());loader=json.loads((p/'loader-qemu/result.json').read_text())
if arm['status']!='upstream_arm_boot_cases_passed' or arm['files_sha256']!=hashes:raise SystemExit('ARM evidence mismatch')
if ui['status']!='arm_menu_logic_passed' or ui['lut_view_sha256']!=hashes['lut_view.bin']:raise SystemExit('UI evidence mismatch')
if ui.get('style_menu_sha256')!=hashes['style_menu.bin']:raise SystemExit('Menu tree evidence mismatch')
if ui.get('preload_sha256')!=hashes['libzvc_preload.so']:raise SystemExit('Menu runtime evidence mismatch')
if loader['status']!='native_loader_qemu_passed' or loader['preload_sha256']!=hashes['libzvc_preload.so']:raise SystemExit('Native loader evidence mismatch')
build=json.loads((p/'profile.json').read_text())
lcd=json.loads((r/'build_out/enhancements/lcd-runtime-tests.json').read_text())
profile=json.loads((r/'build_out/enhancements/lcd-profile.json').read_text())
if build.get('files_sha256')!=hashes:raise SystemExit('Build provenance mismatch')
if lcd['status']!='lcd_runtime_tests_passed' or profile['status']!='native_lcd_profile_arm_verified':raise SystemExit('LCD gates not passed')
for evidence in (build['extension_sources_sha256'],lcd['sources_sha256']):
 for name,digest in evidence.items():
  if hashlib.sha256((r/name).read_bytes()).hexdigest()!=digest:raise SystemExit('Stale extension evidence: '+name)
if profile['profile_sha256']!=hashlib.sha256((r/'src/enhancements/zv1_lcd_profile.h').read_bytes()).hexdigest():raise SystemExit('LCD profile evidence mismatch')
if build.get('lcd_boot_activation'):
 network=json.loads((r/'build_out/lcd-network-regression/review.json').read_text())
 if network['status']!='lcd_native_network_suspend_passed' or network['boot_sha256']!=hashes['zvc_boot.elf'] or network['preload_sha256']!=hashes['libzvc_preload.so']:raise SystemExit('Native network suspend evidence mismatch')
 if network['cycles']!={'off':20,'on':20}:raise SystemExit('Incomplete network suspend regression')
 for name,digest in network['sha256'].items():
  if hashlib.sha256(Path(name).read_bytes()).hexdigest()!=digest:raise SystemExit('Stale network suspend evidence: '+name)
 process=json.loads((r/'build_out/lcd-process-regression/investigation.json').read_text())
 if process['status']!='lcd_process_lifecycle_passed' or process['boot_sha256']!=hashes['zvc_boot.elf']:raise SystemExit('LCD real-process lifecycle evidence mismatch')
 for name,digest in process['sha256'].items():
  if hashlib.sha256(Path(name).read_bytes()).hexdigest()!=digest:raise SystemExit('Stale LCD process lifecycle evidence: '+name)
 templates=json.loads((r/'build_out/enhancements/lcd-template-profile.json').read_text())
 if templates['status']!='native_lcd_template_dispatch_verified' or templates['header_sha256']!=hashlib.sha256((r/'src/enhancements/zv1_lcd_templates.h').read_bytes()).hexdigest():raise SystemExit('LCD template dispatch mismatch')
 if templates['generator_sha256']!=hashlib.sha256((r/'tools/build/prepare_lcd_templates.py').read_bytes()).hexdigest():raise SystemExit('Stale LCD mapping generator')
 lcd_qemu=json.loads((r/'build_out/lcd-service-qemu/result.json').read_text())
 if lcd_qemu['status']!='lcd_service_arm_qemu_passed' or lcd_qemu['boot_sha256']!=hashes['zvc_boot.elf']:raise SystemExit('LCD service QEMU evidence mismatch')
 for name,digest in lcd_qemu['sources_sha256'].items():
  if hashlib.sha256((r/name).read_bytes()).hexdigest()!=digest:raise SystemExit('Stale LCD service evidence: '+name)
if ui.get('editable_live_library'):
 library=json.loads((r/'build_out/lut-library-qemu/result.json').read_text())
 if library['status']!='qemu_arm_mixed_catalog_passed' or library['module_sha256']!=hashes['zvc_fl4.ko']:raise SystemExit('Library QEMU evidence mismatch')
 if library['test_sha256']!=hashlib.sha256((r/'tools/qemu/test_lut_library_qemu.py').read_bytes()).hexdigest():raise SystemExit('Library QEMU test changed')
 for name,digest in library['source_sha256'].items():
  if hashlib.sha256((r/name).read_bytes()).hexdigest()!=digest:raise SystemExit('Stale library QEMU source: '+name)
(p/'install-review.json').write_text(json.dumps({'status':'upstream_chain_reviewed','files_sha256':hashes,'device_authorization':False},indent=2)+'\n')
print('Matching offline evidence verified. Camera operations remain a separate stage.')
