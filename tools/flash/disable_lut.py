"""Disable this plugin for next cold start via direct Sony file protocol; no shell."""
from pathlib import Path
from io import BytesIO
import sys,argparse,json
r=Path(__file__).resolve().parents[2];sys.path.insert(0,str(r/'tools/Sony-PMCA-RE'))
p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);p.add_argument('--write',action='store_true',required=True);a=p.parse_args();a.output.mkdir(parents=True,exist_ok=False)
from pmca.commands.usb import senserShellCommand
result={'status':'not_connected'}
def connected(camera):
 try:
  def read(path):
   sink=BytesIO();camera.readFile(path,sink);return sink.getvalue()
  if read('/version.txt').strip()!=b'29114_04.2021031701':raise ValueError('Wrong firmware')
  preload=read('/etc/ld.so.preload')
  if b'/setting/zvc/libzvc_preload.so' not in preload.splitlines():raise ValueError('Expected plugin line absent; inspect manually')
  (a.output/'preload-before.bin').write_bytes(preload)
  camera.writeFile('/setting/zvc/zvc.disable',b'')
  if read('/setting/zvc/zvc.disable')!=b'':raise ValueError('Disable readback failed')
  result['status']='disabled_waiting_for_cold_start'
 except Exception as error:result.update(status='failed',error=str(error))
senserShellCommand(driverName='libusb',complete=connected)
(a.output/'result.json').write_text(json.dumps(result,indent=2));print(result)
if result['status']!='disabled_waiting_for_cold_start':raise SystemExit(1)
