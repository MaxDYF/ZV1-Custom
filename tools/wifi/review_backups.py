"""Compare both complete raw reads and explain any live settings differences."""
from pathlib import Path
import sys,json,hashlib,io
ROOT=Path(__file__).resolve().parents[2]/'build_out/wifi';REPO=ROOT.parents[1]
sys.path.insert(0,str(REPO/'tools/fwtool'))
from fwtool.archive.fat import readFat
P=ROOT/'preflight-second';state=json.loads((P/'state.json').read_text())
from backup_integrity import verify_copies
if state.get('state')!='closed' or not state.get('terminal_disabled') or not state.get('service_returned'):
    raise ValueError('Backup session must be closed before review')
for device,size in [('/dev/nflashaB0',4194304),('/dev/nflashaB1',4194304),('/dev/nflasha5',62914560)]:
    verify_copies(P,state['backups'][device],size)
verify_copies(P,state['backups']['/dev/nflasha'],1954545664,identical=False)
records=state['backups']['/dev/nflasha']['copies'];size=1954545664
paths=[P/r['file'] for r in records]
for path,r in zip(paths,records):
    with path.open('rb') as f:assert hashlib.file_digest(f,'sha256').hexdigest()==r['sha256']
    assert path.stat().st_size==size
settings_start=8388608;settings_end=settings_start+20971520
changed_blocks=[];changed_bytes=0;outside=0
with paths[0].open('rb') as a,paths[1].open('rb') as b:
    for start in range(0,size,1048576):
        x,y=a.read(1048576),b.read(1048576)
        if x==y:continue
        different=[i for i,(c,d) in enumerate(zip(x,y)) if c!=d]
        changed_bytes+=len(different)
        outside+=sum(not settings_start<=start+i<settings_end for i in different)
        changed_blocks.append({'block_start':start,'first_difference':start+different[0],'last_difference':start+different[-1],'changed_bytes':len(different)})
assert outside==0,'Unexplained differences outside settings partition'
snapshots=[]
for i,path in enumerate(paths,1):
    with path.open('rb') as f:f.seek(settings_start);data=f.read(settings_end-settings_start)
    values={}
    for entry in readFat(io.BytesIO(data)):
        if entry.contents is None:continue
        b=entry.contents.read();assert len(b)==entry.size
        values[entry.path]={'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
    snapshots.append(values)
changed_files=[name for name in sorted(snapshots[0].keys()|snapshots[1].keys()) if snapshots[0].get(name)!=snapshots[1].get(name)]
assert changed_files==(['/.etools'] if changed_bytes else [])
if changed_files:assert all(v['/.etools']['bytes']==4096 for v in snapshots)
review={'sha256_copies':[r['sha256'] for r in records],'only_changed_file':'/setting/.etools' if changed_files else None,
        'all_other_partitions_byte_identical':True,'changed_bytes':changed_bytes,'changed_blocks':changed_blocks,
        'changed_files':[{'path':n,'copy1':snapshots[0].get(n),'copy2':snapshots[1].get(n)} for n in changed_files],
        'live_snapshots_not_atomic':True,'no_unexplained_differences':True}
(P/'backup-differences-reviewed.json').write_text(json.dumps(review,indent=2))
print(json.dumps(review,indent=2))
