import http.server,threading,json,os,time,subprocess,sys,socket
from pathlib import Path
class Mock(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        path=self.path.split('?')[0]
        seen.add(path)
        body={'bytes':123,'streams':1,'chunks':1,'entries':1}
        if path.endswith('/query_range'):
            body={'status':'success','data':{'resultType':'streams','result':[{'stream':{'service_name':'nginx'},'values':[[str(time.time_ns()-1000000000),'sample-log-42']]}]}}
        elif path.endswith('/query'):
            body={'status':'success','data':{'resultType':'vector','result':[{'metric':{},'value':[time.time(),'42']}]}}
        self.send_response(200)
        self.send_header('Content-Type','application/json')
        self.end_headers()
        self.wfile.write(json.dumps(body).encode())
seen=set()
mock=http.server.HTTPServer(('127.0.0.1',0),Mock)
threading.Thread(target=mock.serve_forever,daemon=True).start()
env=dict(os.environ,LOKI_URL=f'http://127.0.0.1:{mock.server_port}',MCP_HOST='127.0.0.1',MCP_PORT='18770',MCP_TRANSPORT='http',MCP_PATH='/mcp',MCP_URL='http://127.0.0.1:18770/mcp',MCP_TOOLSETS='discovery,query',MCP_ALLOW_WRITE='false',K8S_ENABLED='false',LOKI_MAX_LOG_LIMIT='30',LOKI_MAX_TIME_WINDOW_HOURS='1',LOKI_MAX_QUERY_BYTES='100000000')
env={k:v for k,v in env.items() if not k.lower().endswith("_proxy")}
p=subprocess.Popen([sys.executable,'-m','loki_mcp_server.main'],env=env)
try:
    for i in range(120):
        if p.poll() is not None: raise RuntimeError('startup failed')
        try: socket.create_connection(('127.0.0.1',18770),.2).close(); break
        except OSError: time.sleep(.15)
    result=subprocess.run([sys.executable,str(Path(__file__).with_name('smoke.py'))],env=env,stdout=subprocess.PIPE,text=True,timeout=40)
    print(result.stdout)
    result.check_returncode()
    assert {'/loki/api/v1/query','/loki/api/v1/query_range'}<=seen and 'sample-log-42' in result.stdout
    print('PASS')
finally:
    p.terminate();p.wait(timeout=10);mock.shutdown()
