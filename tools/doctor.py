import importlib,sys,shutil,json,os
from pathlib import Path
r=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(r),str(r/'tools/Sony-PMCA-RE'),str(r/'tools/fwtool'),str(r/'vendor/toolkit')]
for name in ['elftools','capstone','unicorn','usb','libusb_package','pmca.commands.usb','fwtool.archive.fat','zvcolor.ramhello','zvcolor.acquisition','zve10_backup_properties']:
 importlib.import_module(name)
arm_env=os.environ.get('ZVC_ARM_TOOLCHAIN')
arm_dir=str(Path(arm_env).expanduser()) if arm_env else None
arm_gcc=shutil.which('arm-none-eabi-gcc',path=arm_dir) if arm_dir else shutil.which('arm-none-eabi-gcc')
gcc_env=os.environ.get('ZVC_HOST_GCC')
host_gcc=(shutil.which(gcc_env) or (gcc_env if gcc_env and Path(gcc_env).is_file() else None)) if gcc_env else shutil.which('gcc')
wsl=shutil.which('wsl')
qemu_candidates=['work/qemu-bin/qemu-system-arm.exe','work/qemu-bin/qemu-system-arm','work/qemu/build/arm-softmmu/qemu-system-arm.exe','work/qemu/build/arm-softmmu/qemu-system-arm']
print(json.dumps({
 'imports':'passed',
 'git':shutil.which('git'),
 'wsl':wsl,
 'arm_gcc':arm_gcc,
 'host_gcc':host_gcc,
 'build_mode':'native' if arm_gcc else ('wsl' if os.name=='nt' and wsl else 'missing_arm_toolchain'),
 'wdi_tool_present':(r/'tools/wdi/x64/wdi-simple.exe').is_file(),
 'local_qemu':[p for p in qemu_candidates if (r/p).is_file()],
 'camera_access':False,
},indent=2))
