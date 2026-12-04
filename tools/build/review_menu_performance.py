"""Compare matched ARM workloads; never interpret instruction counts as boot time."""
import argparse
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--baseline',type=Path,required=True)
    p.add_argument('--ui-run',type=Path,required=True)
    a=p.parse_args()
    package=ROOT/'build_out/zv1-lut-upstream'
    baseline=json.loads(a.baseline.read_text())
    measured=json.loads((package/'menu-performance.json').read_text())
    review=json.loads((package/'install-review.json').read_text())
    assert review['status']=='upstream_chain_reviewed'
    assert measured['preload_sha256']==sha(package/'prebuilt/libzvc_preload.so')==review['files_sha256']['libzvc_preload.so']
    inputs=json.loads((a.ui_run/'input-verification.json').read_text())
    assert inputs['all_inputs_delivered'] and inputs['qemu_exit_code']==0
    serial=(a.ui_run/'serial.log').read_bytes()
    assert all(x not in serial for x in (b'UNSUPPORTED',b'Illegal instruction',b'Segmentation fault'))
    ui_profile=json.loads((ROOT/'work/ui-preview/profile.json').read_text())
    assert ui_profile['preload_sha256']==measured['preload_sha256']
    assert set(baseline['workloads'])==set(measured['workloads'])
    comparisons={}
    for name,before in baseline['workloads'].items():
        after=measured['workloads'][name]
        assert after['instructions']<before['instructions']
        comparisons[name]={'before':before,'after':after,'instruction_reduction_percent':round(100*(1-after['instructions']/before['instructions']),2)}
    source_names=['src/menu/system_menu.c','src/menu/style_menu.c','src/menu/custom_icons.c',
                  'src/enhancements/zv1_lcd_runtime.c','tools/build/prepare_zv1_lut_ui.py',
                  'tools/build/test_zv1_lut_upstream.py','tools/build/test_lcd_runtime.c']
    result={'status':'menu_performance_candidate_verified','baseline_preload_sha256':baseline['preload_sha256'],
            'candidate_files_sha256':review['files_sha256'],'workloads':comparisons,'native_ui_replay':inputs,
            'ui_run':str(a.ui_run.resolve()),'source_sha256':{n:sha(ROOT/n) for n in source_names},
            'camera_updated':False,'physical_boot_time_measured':False,
            'scope':'Compiled ARM instructions and syscall counts; native rendering and imaging callbacks simulated. Whole-camera startup/power-button latency is not inferred.'}
    out=ROOT/'build_out/menu-performance';out.mkdir(parents=True,exist_ok=True)
    (out/'review.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))
if __name__=='__main__':main()
