"""Submit one atomic request; a timeout is unknown outcome, never automatic retry."""
import argparse,json,time,uuid
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('session',type=Path);p.add_argument('action',choices=['rollback','inspect','snapshots','backup','review','apply','restore-ro','close','menu','radio','properties','network']);p.add_argument('--query');p.add_argument('--timeout',type=int,default=60);a=p.parse_args()
state=json.loads((a.session/'state.json').read_text())
if state['state']!='ready':raise SystemExit('Session is not ready: '+state['state'])
request={'action':a.action}
if a.query:request['query']=a.query
if a.action=='apply':
 from install_actions import SCOPE
 request['confirmed_scope']=SCOPE
folder=a.session/'requests';name=str(time.time_ns())+'-'+uuid.uuid4().hex[:8]
temp=folder/(name+'.tmp');target=folder/(name+'.json');reply=target.with_suffix('.reply')
temp.write_text(json.dumps(request));temp.replace(target)
deadline=time.monotonic()+a.timeout
while not reply.exists():
 if time.monotonic()>deadline:raise SystemExit('Outcome unknown. Inspect state/progress; do not resubmit. Request: '+str(target))
 time.sleep(.25)
result=json.loads(reply.read_text());print(json.dumps(result,indent=2))
if any(k in result for k in ['error','refused_or_command_failed']):raise SystemExit(1)
