"""Bind an actual closed inspection and exact target package to upgrade policy."""
import argparse
import json
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tools/flash'))
from zv1_upgrade import KNOWN_EXECUTABLES,PROTECTED,WIFI,WIFI_SHA,validate,sha,PRELOAD,verify_offline_tests

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--inspection',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args()
    verify_offline_tests(ROOT)
    inspection=json.loads(a.inspection.read_text())
    if inspection.get('state')!='inspected' or not inspection.get('terminal_disabled') or not inspection.get('service_returned'):
        raise ValueError('A completed closed read-only inspection is required')
    if inspection.get('version')!='29114_04.2021031701' or inspection.get('properties')!=WIFI:
        raise ValueError('Unsupported installed camera state')
    if inspection['usr_hashes'].split()[0]!=WIFI_SHA or bytes.fromhex(inspection['wbi_header'])!=bytes(512):
        raise ValueError('Known installed Wi-Fi and already-invalid WBI required')
    review=json.loads((ROOT/'build_out/zv1-lut-upstream/install-review.json').read_text())
    if review.get('status')!='upstream_chain_reviewed':raise ValueError('Target not reviewed')
    target=review['files_sha256']
    for name,digest in target.items():
        if sha((ROOT/'build_out/zv1-lut-upstream/prebuilt'/name).read_bytes())!=digest:
            raise ValueError('Target changed')
    paths=set(PROTECTED)|{'/setting/zvc/'+n for n in KNOWN_EXECUTABLES}
    previous={name:inspection['files'][name] for name in sorted(paths)}
    for name,item in previous.items():
        if item is None:continue
        data=(a.inspection.parent/name.rsplit('/',1)[1]).read_bytes()
        if len(data)!=item['bytes'] or sha(data)!=item['sha256']:raise ValueError('Saved inspection file changed')
        if name=='/etc/ld.so.preload' and data.splitlines()!=[PRELOAD]:raise ValueError('Unknown startup entries')
    result=validate(dict(schema='zv1-full-upgrade/1',version=inspection['version'],target_sha256=target,
        wifi_properties=WIFI,wifi_library_sha256=WIFI_SHA,previous_files=previous),target)
    result.update(inspection_sha256=sha(a.inspection.read_bytes()),preserve_user_bundle=True,preserve_user_config=True,
                  requires_disabled_cold_start=True,wbi_write_allowed=False)
    with a.output.open('x',encoding='utf-8') as f:json.dump(result,f,indent=2);f.write('\n')
    print('Prepared exact-generation upgrade review; no camera access:',a.output)

if __name__=='__main__':main()
