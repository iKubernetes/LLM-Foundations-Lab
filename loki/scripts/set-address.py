"""在分发到不同机器前，从完整目录统一生成实验地址。"""
from pathlib import Path
import ipaddress,sys,re
root=Path(__file__).resolve().parents[1]
ip=ipaddress.IPv4Address(sys.argv[1])
if ip.is_unspecified or ip.is_multicast or ip.is_loopback or not ip.is_private:
    sys.exit("请提供实验内网 IPv4")
host=sys.argv[2] if len(sys.argv)>2 else str(ip)
if not re.fullmatch(r'[a-zA-Z0-9.-]+',host):
    sys.exit("主机名格式错误")
base=f"http://{host}:3100"
changes={}
for path,key,value in [('server/.env','LOKI_BIND_IP=',str(ip)),
                       ('agent/nginx.env','LOKI_BASE=',base),
                       ('agent/gpu.env','LOKI_BASE=',base),
                       ('integrations/loki.yaml','    url: ',base)]:
    p=root/path
    content,n=re.subn('^'+re.escape(key)+'.*$',key+value,p.read_text(),flags=re.M)
    if n!=1: sys.exit('检查 '+path)
    changes[p]=content
for p,content in changes.items(): p.write_text(content)
print(base)
