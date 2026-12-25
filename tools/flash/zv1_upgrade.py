"""Bounded full-plugin upgrade policy for the verified earlier ZV-1 release."""
import hashlib
import json
from pathlib import Path

KNOWN_EXECUTABLES = {
    'zvc_boot.elf': '59acf4559dd9348ad9ab20d3c73b9cdaa37224189ad697a0ffbb4081a5b52f83',
    'libzvc_preload.so': 'b31612369c76cafffcbf6e1cc8bdf32069ca81afd76b6e9385e6a071e7b1f34a',
    'zvc_fl4.ko': '6b111b11f998fb1dd1158bd78c9cdd985ab34ebf07d4f5b31136de12e8c0f44a',
    'style_menu.bin': '215802504e12f7c4b007554aaf76b06e7114fa82377acd7141ab66ca43c47b5b',
    'lut_view.bin': 'ea585c3633372171fb563d135dd211dd8181dac7bb8c48f7f14988c3b8503cb4',
}
MENU_V1_EXECUTABLES = {
    'zvc_boot.elf': 'f84ecadfda95b222dbec3237d749e429d99d5fe859b28d56722b67b9871ff479',
    'libzvc_preload.so': 'ecfa94e47cb56fd4d804a1d62a3938d37f8054c80b7277e6f35b2a1946bc5115',
    'zvc_fl4.ko': '6b111b11f998fb1dd1158bd78c9cdd985ab34ebf07d4f5b31136de12e8c0f44a',
    'style_menu.bin': '1abcc5823154aa16406a4dc3da76b1ccb6b92f9e2840eab425fd5f733f292c72',
    'lut_view.bin': '28a9993aa1018f8e235c4a1faa9959920892b400160b28119d8b6c71072e76ee',
}
# Exact performance generation read back before the instability investigation.
# Accept it only as a complete source generation for a controlled repair.
MENU_PERFORMANCE_EXECUTABLES = {
    'zvc_boot.elf': '2e631aceb87dc790af7750c7186d5cc4c501d72bc5f2f950845fb7538eeceeeb',
    'libzvc_preload.so': 'f176470312a54b4b90b0ac66ce35ed1bd6a824515d704c365ad0e1e3d295b5aa',
    'zvc_fl4.ko': '6b111b11f998fb1dd1158bd78c9cdd985ab34ebf07d4f5b31136de12e8c0f44a',
    'style_menu.bin': 'fb7a347ef93ada5833ec5f1bf78cad7d1137be8fd2fba845a41c08b32855f471',
    'lut_view.bin': '0453705a4d57aa839942c3e1a52f85aa67d56029064bd401b14136ac723d2bf1',
}
# Exact lifecycle generation read back on the disabled camera on 2026-12-05.
MENU_LIFECYCLE_EXECUTABLES = {
    'zvc_boot.elf': '105761d5c21b3d936b0a31f7c1c6f911fd88779dbe6b0039a92cd860bb4b1ff2',
    'libzvc_preload.so': 'e8888fe25f7965881ad9a1b3effdf9873e32cfe5c2a2c8e2348ae2b543ecb6eb',
    'zvc_fl4.ko': '6b111b11f998fb1dd1158bd78c9cdd985ab34ebf07d4f5b31136de12e8c0f44a',
    'style_menu.bin': 'fb7a347ef93ada5833ec5f1bf78cad7d1137be8fd2fba845a41c08b32855f471',
    'lut_view.bin': 'deafbe7e34eab2b823ac1fd06d06c987377ffa59ee1cc4b1336c61d72aae0dd0',
}
# Exact network-suspend repair generation read back on the camera on 2026-12-05.
MENU_NETWORK_FIX_EXECUTABLES = {
    'zvc_boot.elf': 'b47dca39c743feb6359bb22704312deac81bd69878acf3c6ef170595a5f94216',
    'libzvc_preload.so': 'cc8e1532dbc4421dc3d25ce31cda291772a9e1c08c01ac100d754915901830cc',
    'zvc_fl4.ko': '6b111b11f998fb1dd1158bd78c9cdd985ab34ebf07d4f5b31136de12e8c0f44a',
    'style_menu.bin': 'fb7a347ef93ada5833ec5f1bf78cad7d1137be8fd2fba845a41c08b32855f471',
    'lut_view.bin': 'deafbe7e34eab2b823ac1fd06d06c987377ffa59ee1cc4b1336c61d72aae0dd0',
}
KNOWN_GENERATIONS = (
    KNOWN_EXECUTABLES,
    MENU_V1_EXECUTABLES,
    MENU_PERFORMANCE_EXECUTABLES,
    MENU_LIFECYCLE_EXECUTABLES,
    MENU_NETWORK_FIX_EXECUTABLES,
)
PROTECTED = ('/etc/ld.so.preload', '/setting/zvc/zvc.cfg', '/setting/zvc/zve10_looks.bin', '/setting/zvc/lcd.cfg')
PRELOAD = b'/setting/zvc/libzvc_preload.so'
WIFI = {'0x1070316': '54', '0x1071c54': '01', '0xa5000b': '02', '0xa5000c': '16'}
WIFI_SHA = '34ff075845b6b897ed6b0af7e310d209ea7d4eb8ac9afbcedcddabd45823367f'
TESTED_SOURCES = (
    'tools/flash/zv1_upgrade.py', 'tools/flash/install_zv1_lut_upstream.py',
    'tools/flash/zv1_storage.py', 'tools/flash/zv1_lut_transport.py',
    'tools/wifi/preflight.py', 'tools/wifi/read_only_state.py',
    'tools/wifi/backup_integrity.py', 'tools/wifi/review_backups.py',
    'tools/build/test_upgrade.py', 'tools/build/prepare_zv1_upgrade.py',
    'vendor/custom-lut/tools/install.py', 'vendor/custom-lut/tools/camera_install.py',
)

def sha(data):
    return hashlib.sha256(data).hexdigest()

def verify_offline_tests(root):
    evidence=json.loads((root/'build_out/upgrade/tests.json').read_text())
    if evidence.get('status')!='upgrade_offline_tests_passed' or set(evidence['sources_sha256'])!=set(TESTED_SOURCES):
        raise ValueError('Complete matching offline upgrade tests required')
    for name,digest in evidence['sources_sha256'].items():
        if sha((root/name).read_bytes())!=digest:
            raise ValueError('Stale upgrade test evidence: '+name)

def validate(review, target):
    if review.get('schema') != 'zv1-full-upgrade/1' or review.get('version') != '29114_04.2021031701':
        raise ValueError('Unknown upgrade profile')
    if review.get('target_sha256') != target or review.get('wifi_properties') != WIFI or review.get('wifi_library_sha256') != WIFI_SHA:
        raise ValueError('Upgrade target or existing Wi-Fi state differs')
    files = review['previous_files']
    expected = set(PROTECTED) | {'/setting/zvc/' + n for n in KNOWN_EXECUTABLES}
    if set(files) != expected:
        raise ValueError('Incomplete or out-of-scope previous generation')
    previous={name:files['/setting/zvc/'+name]['sha256'] for name in KNOWN_EXECUTABLES}
    if previous not in KNOWN_GENERATIONS:
        raise ValueError('Unknown or mixed previous executable generation')
    for path, value in files.items():
        if value is None:
            if path != '/setting/zvc/lcd.cfg':
                raise ValueError('Missing previous installation file')
        elif not 0 < value['bytes'] <= 1048576 or len(value['sha256']) != 64:
            raise ValueError('Invalid previous file record')
    return review

def verify_files(camera, review, protected_only=False):
    for path, expected in review['previous_files'].items():
        if protected_only and path not in PROTECTED:
            continue
        digest = camera.digest(path)
        if expected is None:
            if digest is not None:
                raise ValueError('Previously absent file appeared: ' + path)
            continue
        if digest is None:
            raise ValueError('Previous file disappeared: ' + path)
        data = camera.read(path, digest)
        if len(data) != expected['bytes'] or sha(data) != expected['sha256']:
            raise ValueError('Previous file changed: ' + path)
        if path == '/etc/ld.so.preload' and data.splitlines() != [PRELOAD]:
            raise ValueError('Unexpected preload entries')

def verify_wifi(device, adapter):
    props={hex(k):bytes(device.readBackup(k)).hex() for k in (0x01070316,0x01071C54,0xA5000B,0xA5000C)}
    digest=adapter.shell('busybox sha256sum /usr/lib/CautionConfig.so').split()[0]
    if props!=WIFI or digest!=WIFI_SHA:
        raise ValueError('Existing Wi-Fi changed; upgrade will not alter it')

def verify_installed_files(camera, payloads, review):
    installed={}
    for name,data in payloads.items():
        path='/setting/zvc/'+name
        actual=sha(camera.read(path,camera.digest(path)))
        expected=review['previous_files'][path]['sha256'] if name=='zve10_looks.bin' else sha(data)
        if actual!=expected:
            raise ValueError('Upgrade installed SHA-256 mismatch: '+name)
        installed[name]=actual
    return installed

def create_disable_marker(camera):
    path='/setting/zvc/zvc.disable'
    if camera.digest(path) is not None:
        raise ValueError('A disable marker already exists; do not overwrite or assume ownership')
    camera.shell('(set -C; : > /setting/zvc/zvc.disable)')
    camera.verify(path,hashlib.md5(b'').hexdigest())
    camera.shell('sync')

def verify_disable_receipt(path, review):
    path = Path(path)
    receipt = json.loads(path.read_text())
    if receipt.get('status') != 'disabled_waiting_for_cold_start':
        raise ValueError('Verified disable receipt required')
    before = (path.parent / 'preload-before.bin').read_bytes()
    if sha(before) != review['previous_files']['/etc/ld.so.preload']['sha256']:
        raise ValueError('Disable receipt belongs to another installation')

