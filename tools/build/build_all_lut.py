from pathlib import Path
import subprocess,sys
r=Path(__file__).resolve().parents[2]
py=sys.executable
def run(*args):subprocess.run([py,*map(str,args)],cwd=r,check=True)
dev=r/'firmware/zv1-2.01/firmware.tar_unpacked/0700_part_image/dev'
up=r/'vendor/custom-lut'
run('tools/build/prepare_zv1_lut.py','--upstream',up,'--firmware-dev',dev)
run('tools/build/build_zv1_lut.py')
run('tools/build/build_zv1_lut_probe.py')
run('tools/build/test_zv1_lut.py','--upstream',up,'--av-cam',dev/'nflasha3_unpacked/av-cam.bin')
run('tools/build/prepare_lcd_templates.py')
run('tools/build/test_enhancements.py')
run('tools/build/test_lcd_profile.py')
run('tools/build/test_lcd_probe.py')
run('tools/build/prepare_zv1_lut_ui.py','--upstream',up,'--zv1-lib',dev/'nflasha15_unpacked/lib','--out',r/'build_out/zv1-lut-ui-real')
run('tools/build/prepare_zv1_lut_upstream.py')
run('tools/build/test_zv1_lut_upstream.py')
