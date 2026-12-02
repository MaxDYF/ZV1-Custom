"""Fetch pinned open-source tools only; never downloads Sony firmware."""
from pathlib import Path
import subprocess
ROOT=Path(__file__).resolve().parents[1]
SOURCES={
 'tools/Sony-PMCA-RE':('https://github.com/ma1co/Sony-PMCA-RE.git','a82f5baaa8e9c3d9f28f94699e860fb2e48cc8e0'),
 'tools/fwtool':('https://github.com/ma1co/fwtool.py.git','cdba742b73eed5981480c326aeb30033aabf0223'),
}
for relative,(url,commit) in SOURCES.items():
 path=ROOT/relative
 if not path.exists():subprocess.run(['git','clone',url,str(path)],check=True)
 current=subprocess.check_output(['git','-C',str(path),'status','--porcelain'],text=True)
 if current.strip():raise SystemExit('Dependency contains local changes: '+relative)
 subprocess.run(['git','-C',str(path),'checkout','--detach',commit],check=True)
 if subprocess.check_output(['git','-C',str(path),'rev-parse','HEAD'],text=True).strip()!=commit:raise SystemExit('Revision mismatch')
print('Pinned source dependencies ready')
