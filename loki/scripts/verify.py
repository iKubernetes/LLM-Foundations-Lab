"""只读抽样验证，使用 Loki query_range API。"""
import os,sys,json,re,math
from pathlib import Path
from urllib.request import urlopen
from urllib.parse import urlencode
cfg=dict(line.split('=',1) for line in Path(os.getenv('LAB_CONFIG','../agent/nginx.env')).read_text().splitlines() if '=' in line and not line.startswith('#'))
def setting(k): return os.getenv(k,cfg[k])
base=setting('LOKI_BASE').rstrip('/')
scope=dict(project='agenticops',env=setting('LAB_ENV'))
web=dict(nginx_instance=setting('NGINX_INSTANCE'),host=setting('LAB_HOST'))
def fetch(path):
    with urlopen(base+path,timeout=15) as r: return r.read()
def logs(service,limit=500,**labels):
    sel={**scope,'service_name':service,**labels}
    q='{'+','.join(k+'='+json.dumps(v) for k,v in sel.items())+'}'
    args=urlencode(dict(query=q,since=os.getenv('SINCE','5m'),limit=limit,direction='backward'))
    data=json.loads(fetch('/loki/api/v1/query_range?'+args))
    if data.get('status')!='success': raise ValueError('Loki query failed')
    return [line for stream in data['data']['result'] for ts,line in stream['values']]
def require(ok,msg):
    if not ok: sys.exit('FAIL '+msg)
def records(service,field,**labels):
    result={}
    for line in logs(service,**web,stream='stdout',**labels):
        try:
            r=json.loads(line)
            rid=r['request_id']
            val=float(r[field])
            if not (math.isfinite(val) and val>=0 and re.fullmatch('[0-9a-fA-F]{32}',rid)): continue
            if service=='nginx' and not r['uri'].startswith('/api/'): continue
            if labels and r['instance']!=labels['backend']: continue
            result[rid]=int(r['status'])
        except (KeyError,ValueError,TypeError,AttributeError): continue
    return result
def main(mode):
    fetch('/ready')
    print('Loki ready')
    if mode=='basic':
        missing=[]
        for s in sys.argv[2:] or ['nginx','backend-01','backend-02']:
            if s in ('backend-01','backend-02'): rows=logs('mock-backend',1,**web,backend=s)
            else: rows=logs(s,1,**(web if s.startswith('nginx') else {}))
            print(s,'OK' if rows else 'NO LOG')
            if not rows: missing.append(s)
        require(not missing,','.join(missing))
        return
    require(mode in ('normal','502','504','recovered'),'normal | 502 | 504 | recovered')
    gateway=records('nginx','request_time')
    require(gateway,'无有效 Nginx API JSON 样本')
    if mode in ('502','504'):
        require(int(mode) in gateway.values(),'未见 HTTP '+mode)
        print('PASS HTTP',mode,'仅证明入口现象')
        return
    if mode=='recovered':
        require(all(200<=v<300 for v in gateway.values()),'抽样窗口仍有非 2xx')
    for backend in ('backend-01','backend-02'):
        app=records('mock-backend','processing_time_ms',backend=backend)
        ids=[i for i in app if app[i]==gateway.get(i)==200]
        require(ids,backend+' 未找到双端 HTTP 200 且 ID 一致的记录')
        print(backend,len(ids),'matched',ids[0])
    print('PASS',mode)
if __name__=='__main__':
    try: main(sys.argv[1])
    except (OSError,ValueError,KeyError) as e: sys.exit('查询失败 '+str(e))
