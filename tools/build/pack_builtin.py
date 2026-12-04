"""Build the three pinned LUT packs without changing the active/install bundle."""
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'vendor/custom-lut/tools'))
from zve10_look_schema import pack_bundle

def load_packs():
    catalog = json.loads((ROOT / 'looks/builtin/catalog.json').read_text(encoding='utf-8'))
    result = {}
    for pack in catalog['packs']:
        recipes = [json.loads((ROOT / 'looks' / p).read_text(encoding='utf-8')) for p in pack['files']]
        if not 1 <= len(recipes) <= 18 or pack['id'] in result:
            raise ValueError('Invalid pack count or duplicate pack ID')
        raw = pack_bundle(recipes)
        if hashlib.sha256(raw).hexdigest() != pack['sha256']:
            raise ValueError('Pinned pack changed: ' + pack['id'])
        result[pack['id']] = (pack, raw)
    return result

def main():
    out = ROOT / 'build_out/builtin-packs'
    out.mkdir(parents=True, exist_ok=True)
    report = {'status': 'packs_verified_not_installed', 'runtime_evidence': 'See zv1-lut-upstream/ui-tests.json', 'packs': []}
    for ident, (pack, raw) in load_packs().items():
        (out / (ident + '.bin')).write_bytes(raw)
        report['packs'].append({'id': ident, 'count': len(pack['files']), 'sha256': pack['sha256']})
    (out / 'report.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report, indent=2))

if __name__ == '__main__':
    main()
