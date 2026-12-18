"""Run inside the TalkOps container. No requests to the business service."""
import asyncio,os,json,sys
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client
scope=dict(project='agenticops',env=os.getenv('LAB_ENV','lab'),host=os.getenv('LAB_HOST','nginx.magedu.com'),nginx_instance=os.getenv('NGINX_INSTANCE','nginx-01'))
def selector(**more):
    return '{'+','.join(k+'='+json.dumps(v) for k,v in {**scope,**more}.items())+'}'
async def main():
    async with streamable_http_client(os.getenv('MCP_URL','http://127.0.0.1:8770/mcp')) as (r,w,_):
        async with ClientSession(r,w) as s:
            await s.initialize()
            tools=(await s.list_tools()).tools
            names={t.name for t in tools}
            print('tools:',sorted(names))
            expected={'loki_get_detected_fields','loki_get_log_patterns','loki_get_labels','loki_get_label_values','loki_get_series','loki_query_range','loki_query_instant','loki_query_a2ui','loki_get_query_stats'}
            if names-expected or not {'loki_query_range','loki_query_instant'}<=names:
                raise RuntimeError('Unexpected tool set, inspect before binding')
            if '--list' in sys.argv:
                for t in tools: print(t.name,json.dumps(t.inputSchema))
                return
            async def call(name,**args):
                res=await s.call_tool(name,args)
                text=' '.join(getattr(i,'text','') for i in res.content)
                print(name,text[:650])
                if res.isError or not text: raise RuntimeError('MCP call failed')
            g=selector(service_name='nginx',stream='stdout')
            for q in [g+' | json | __error__="" | uri=~"/api/.*"']+[selector(service_name='mock-backend',backend=b,stream='stdout') for b in ('backend-01','backend-02')]:
                await call('loki_query_range',query=q,start='now-5m',end='now',max_log_lines=2)
            await call('loki_query_instant',query='sum(count_over_time('+g+'[5m]))')
            print('RPC finished. Check samples and request count; empty results do not prove ingestion.')
if __name__=='__main__': asyncio.run(main())
