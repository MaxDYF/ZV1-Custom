"""Restore the previously empty Sony startup preload without a shell or new executable."""
import argparse,json,sys
from pathlib import Path
from io import BytesIO
from zv1_lut_transport import read_file
p=argparse.ArgumentParser();p.add_argument('--pmca-root',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--previous',type=Path,required=True);a=p.parse_args()
r=json.loads((a.previous/'installation.json').read_text())
if r.get('preload_originally_missing') is not True or (a.previous/'preload-before.bin').read_bytes()!=b'':raise ValueError('Original preload was not empty/missing')
a.output.mkdir(parents=True,exist_ok=False);sys.path.insert(0,str(a.pmca_root.resolve()))
from pmca.commands.usb import senserShellCommand
result={'status':'not_connected','terminal_used':False,'executables_run':False,'rollback_path':'/etc/ld.so.preload'}
def connected(camera):
 try:
  camera.writeFile('/etc/ld.so.preload',b'')
  sink=BytesIO();read_file(camera.dev,'/etc/ld.so.preload',sink,0)
  if sink.getvalue()!=b'':raise ValueError('Preload not empty')
  result.update(status='startup_preload_cleared',empty_readback_verified=True)
 except Exception as e:result.update(status='failed',error=str(e))
try:senserShellCommand(driverName='libusb',complete=connected)
except Exception as e:result.update(status='failed',error=str(e))
(a.output/'recovery.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result,indent=2));raise SystemExit(0 if result['status']=='startup_preload_cleared' else 2 if result['status']=='not_connected' else 1)
