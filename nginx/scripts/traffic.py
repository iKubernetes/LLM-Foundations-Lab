import time, urllib.request, urllib.error, itertools, concurrent.futures
def run(i):
    for path in itertools.cycle(["users","orders","products"]):
        start=time.monotonic()
        try:
            with urllib.request.urlopen("http://nginx/api/"+path,timeout=7) as r:
                code=r.status
                r.read()
        except OSError as exc:
            code=getattr(exc,"code",str(exc))
        elapsed=time.monotonic()-start
        print(i,path,code,round(elapsed,3))
        time.sleep(max(.05,1-elapsed))
with concurrent.futures.ThreadPoolExecutor(4) as pool:
    list(pool.map(run,range(4)))
