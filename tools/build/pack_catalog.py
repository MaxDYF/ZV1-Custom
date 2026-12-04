"""Pack selected audited recipes; never writes a camera or executable package."""
import sys,json,argparse,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'vendor/custom-lut/tools'))
from zve10_look_schema import pack_bundle,pack_recipe_entry,validate_recipe
p=argparse.ArgumentParser();selection=p.add_mutually_exclusive_group();selection.add_argument('--ids',nargs='+');selection.add_argument('--pack',choices=['original18','sigma4','fuji12']);p.add_argument('--output',type=Path,default=ROOT/'private/looks.bin');p.add_argument('--include-limited',action='store_true');a=p.parse_args()
if not a.ids:
 a.pack=a.pack or 'original18'
 from pack_builtin import load_packs
 pack,raw=load_packs()[a.pack]
 a.output.parent.mkdir(parents=True,exist_ok=True);a.output.write_bytes(raw)
 print(json.dumps({'pack':a.pack,'count':len(pack['files']),'sha256':pack['sha256'],'output':str(a.output)},indent=2))
 raise SystemExit(0)
c=json.loads((ROOT/'looks/catalog.json').read_text());rows={v['id']:v for v in c['recipes']};ids=a.ids or c['default_selection'];ids=[c['aliases'].get(i,i) for i in ids]
if not 1<=len(ids)<=18 or len(set(ids))!=len(ids):raise SystemExit('Select 1..18 distinct recipes')
recipes=[]
for ident in ids:
 row=rows[ident]
 if row['quality_status']=='limited_not_default' and not a.include_limited:raise SystemExit(ident+': known limitations; read catalog first, then explicitly use --include-limited')
 recipe=json.loads((ROOT/'looks'/row['file']).read_text());validate_recipe(recipe)
 if hashlib.sha256(pack_recipe_entry(recipe)).hexdigest()!=row['entry_sha256']:raise SystemExit('Recipe changed: '+ident)
 recipes.append(recipe)
raw=pack_bundle(recipes);a.output.parent.mkdir(parents=True,exist_ok=True);a.output.write_bytes(raw)
print(json.dumps({'count':len(recipes),'ids':ids,'sha256':hashlib.sha256(raw).hexdigest(),'output':str(a.output)},indent=2))
