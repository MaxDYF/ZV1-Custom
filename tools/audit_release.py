"""Fail closed on unexpected staged/tracked artifacts; also validate docs and LUTs."""
from pathlib import Path
import subprocess,sys,json,hashlib,re,ast
r=Path(__file__).resolve().parents[1]
files=subprocess.check_output(['git','-C',str(r),'ls-files','-z']).decode().split('\0');files=[f for f in files if f]
if not files:raise SystemExit('Stage the intended sources first')
allowed={'.py','.c','.h','.s','.S','.md','.txt','.json','.toml','.lock','.ps1','.sh','.patch','.zvelook','.yml','.yaml'}
errors=[]
for rel in files:
 p=r/rel
 if rel.split('/')[0] in ['firmware','build_out','work','private','logs','.venv']:errors.append('Private/generated path: '+rel)
 if p.suffix not in allowed and p.name not in ['LICENSE','.gitignore','.gitattributes','COPYING']:errors.append('Unexpected file type: '+rel)
 raw=p.read_bytes()
 if b'\x00' in raw or raw.startswith((b'\x7fELF',b'MZ',b'PK\x03\x04')):errors.append('Binary content: '+rel)
 if len(raw)>2*1024*1024:errors.append('Oversized source: '+rel)
 if p.suffix=='.py':
  try:ast.parse(raw.decode('utf-8-sig'),filename=rel)
  except Exception as e:errors.append(str(e))
 if p.suffix=='.md':
  for link in re.findall(r'\]\(([^)]+)\)',raw.decode('utf-8-sig')):
   if '://' in link or link.startswith('#'):continue
   target=link.split('#')[0]
   if target and not (p.parent/target).exists():errors.append('Broken doc link: '+rel+' -> '+link)
sys.path.insert(0,str(r/'vendor/custom-lut/tools'))
from zve10_look_schema import validate_recipe,pack_recipe_entry
catalog=json.loads((r/'looks/catalog.json').read_text());ids=set()
for row in catalog['recipes']:
 recipe=json.loads((r/'looks'/row['file']).read_text());validate_recipe(recipe)
 if recipe['id']!=row['id'] or row['id'] in ids:errors.append('Recipe identity mismatch')
 ids.add(row['id'])
 if hashlib.sha256(pack_recipe_entry(recipe)).hexdigest()!=row['entry_sha256']:errors.append('Recipe hash mismatch: '+row['id'])
if len(catalog['default_selection'])!=18 or not set(catalog['default_selection'])<=ids:errors.append('Invalid default selection')
if errors:raise SystemExit('\n'.join(errors))
print(json.dumps({'tracked_files':len(files),'recipes':len(ids),'binary_or_private_files':0,'syntax_links_recipe_hashes':'passed'},indent=2))
