"""Record actual owner authorization; does not contact a camera."""
import argparse,json
from pathlib import Path
from install_actions import SCOPE,ROOT
p=argparse.ArgumentParser();p.add_argument('--country',choices=['CN'],required=True);p.add_argument('--owner-statement',required=True);a=p.parse_args()
if not a.owner_statement.strip():raise SystemExit('Actual owner statement required')
path=ROOT/'owner-confirmation.json'
if path.exists():raise SystemExit('Preserve previous authorization; use a fresh work directory')
path.parent.mkdir(parents=True,exist_ok=True)
path.write_text(json.dumps({'approved':True,'confirmed_scope':SCOPE,'owner_confirmation':a.owner_statement},ensure_ascii=False,indent=2))
print(SCOPE)
