"""Generate an original synthetic recipe, not a measured camera colour profile."""
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
path=ROOT/'private/example.zvelook';path.parent.mkdir(parents=True,exist_ok=True)
if path.exists():raise SystemExit('Preserve existing recipe: '+str(path))
recipe={'schema':'zve10-look/1','id':'synthetic-neutral','name':'Synthetic Neutral','matrix':[1024,0,0,0,1024,0,0,0,1024],
'coef':[0,0,0,0,128,128,128,128],'gamma96':[i*1023//95 for i in range(96)],'grid_enabled':False}
path.write_text(json.dumps(recipe,indent=2)+'\n')
print(path)
