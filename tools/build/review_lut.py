"""Validate matching offline evidence and prepare a review record, never device authorization."""
from pathlib import Path
import hashlib,json
r=Path(__file__).resolve().parents[2];p=r/'build_out/zv1-lut-upstream'
hashes={f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in (p/'prebuilt').iterdir() if f.name!='manifest.json'}
arm=json.loads((p/'arm-tests.json').read_text());ui=json.loads((p/'ui-tests.json').read_text());loader=json.loads((p/'loader-qemu/result.json').read_text())
if arm['status']!='upstream_arm_boot_cases_passed' or arm['files_sha256']!=hashes:raise SystemExit('ARM evidence mismatch')
if ui['status']!='arm_menu_logic_passed' or ui['lut_view_sha256']!=hashes['lut_view.bin']:raise SystemExit('UI evidence mismatch')
if loader['status']!='native_loader_qemu_passed' or loader['preload_sha256']!=hashes['libzvc_preload.so']:raise SystemExit('Native loader evidence mismatch')
(p/'install-review.json').write_text(json.dumps({'status':'upstream_chain_reviewed','files_sha256':hashes,'device_authorization':False},indent=2)+'\n')
print('Matching offline evidence verified. Camera operations remain a separate stage.')
