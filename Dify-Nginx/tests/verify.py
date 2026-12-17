from pathlib import Path
import yaml,json,copy
root=Path(__file__).resolve().parent.parent
x=yaml.safe_load(next(root.glob('Nginx*.yml')).read_text())
g=x['workflow']['graph']
nodes={n['id']:n['data'] for n in g['nodes']}
assert len(nodes)==7 and len(g['edges'])==6
for edge in g['edges']:
 assert edge['source'] in nodes and edge['target'] in nodes
c=next(n for n in nodes.values() if n['type']=='code')
ctx={}
exec(c['code'],ctx)
queries=set()
for f in sorted((root/'tests').glob('*.json')):
 body=json.loads(f.read_text())
 for payload in [body,{'body':body},{'body':json.dumps(body)}]:
  r=ctx['main'](payload)
  assert set(r)==set(c['outputs'])
  assert r['alert_status']==f.stem.split('-')[0],f
  e=json.loads(r['alert_text'])
  queries.update(e['promql'].values())
  if 'mixed' in f.name:assert len(e['firing'])==len(e['resolved'])==1
  if 'Latency' in f.name:assert {'lat','downstream','qps'}<=set(e['promql'])
  if '9113' in f.name:assert 'RB-002' in r['rag_query']
  if '9201' in f.name:assert 'RB-003' in r['rag_query']
 print(f.name,r['alert_status'])
try:
 import promql_parser
 for q in queries:promql_parser.parse(q)
 print('PromQL parsed:',len(queries))
except ImportError:print('Optional promql-parser missing')
for d in nodes.values():
 if d['type']=='end':
  for o in d['outputs']:
   a,b=o['value_selector'];assert a in nodes and (b in nodes[a].get('outputs',{}) or b=='text')
