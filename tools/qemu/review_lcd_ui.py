"""Review native UI replay checkpoints against the explicit simulated VPH fixture."""
import argparse,hashlib,json,struct
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('run',type=Path);p.add_argument('--profile',type=Path,required=True);a=p.parse_args()
    profile=json.loads(a.profile.read_text());assert profile['qemu_only'] and profile['lcd_ram_fixture'] and profile['lcd_boot_enabled']
    preload=ROOT/'build_out/zv1-lut-upstream/prebuilt/libzvc_preload.so';assert profile['preload_sha256']==digest(preload)
    inputs=json.loads((a.run/'input-verification.json').read_text());assert inputs['all_inputs_delivered'] and inputs['qemu_exit_code']==0
    serial=(a.run/'serial.log').read_bytes();assert b'LCD: boot service ready' in serial
    for failed in (b'UNSUPPORTED',b'Illegal instruction',b'Segmentation fault',b'LCD: status publish failed'):
        assert failed not in serial,failed
    factory=struct.pack('<9H',512,0,0,0,512,0,0,0,512)
    curve=struct.pack('<33H',*[i*50 for i in range(33)])
    original_lut=curve+bytes(14)+curve+bytes(14)+curve
    def read(i,name):return (a.run/f'lcd-{i:03d}-{name}.bin').read_bytes()
    boot=read(2,'matrix');assert boot==struct.pack('<9H',579,0,0,0,491,0,0,0,445)
    for i in (15,24,32):
        assert read(i,'matrix')==boot and read(i,'source-matrix')==boot,(i,'calibrated')
    for i in (21,29,54,62):
        assert read(i,'matrix')==factory and read(i,'source-matrix')==factory,(i,'restored matrix')
        assert read(i,'lut')==original_lut,(i,'restored curves')
    assert read(70,'matrix')!=factory or read(70,'lut')!=original_lut
    assert read(70,'matrix')==read(70,'source-matrix')
    report={'status':'native_lcd_ui_fixture_passed','camera_access':False,'hardware_verified':False,
      'vph_ram_simulated':True,'native_ui_and_file_rpc':True,'run_directory':str(a.run.resolve()),
      'profile_sha256':digest(a.profile),'preload_sha256':digest(preload),'input_verification':inputs,
      'checks':['saved calibration before custom menu','native tmpfs remount recovery','compare original','compare calibrated',
                'disable restores original','re-enable restores calibration','reset restores original','preset enables calibration'],
      'checkpoints_sha256':{f.name:digest(f) for f in a.run.glob('lcd-*.bin')}}
    out=ROOT/'build_out/ui-preview/lcd-validation.json';out.parent.mkdir(parents=True,exist_ok=True)
    out.write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
if __name__=='__main__':main()
