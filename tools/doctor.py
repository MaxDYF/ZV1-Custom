import importlib,sys,shutil,json
from pathlib import Path
r=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(r),str(r/'tools/Sony-PMCA-RE'),str(r/'tools/fwtool'),str(r/'vendor/toolkit')]
for name in ['elftools','capstone','unicorn','usb','libusb_package','pmca.commands.usb','fwtool.archive.fat','zvcolor.ramhello','zvcolor.acquisition','zve10_backup_properties']:
 importlib.import_module(name)
print(json.dumps({'imports':'passed','git':shutil.which('git'),'wsl':shutil.which('wsl'),'camera_access':False},indent=2))
