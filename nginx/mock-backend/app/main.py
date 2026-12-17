import asyncio, json, os, random, time, uuid
from typing import Literal
import uvicorn
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, ConfigDict
from prometheus_client import Counter, Gauge, Histogram, start_http_server

name = os.getenv("INSTANCE_ID", "backend-01")
base = int(os.getenv("DEFAULT_DELAY_MS", "20"))
api, admin = [FastAPI(openapi_url=None) for _ in range(2)]
count = Counter("mock_http_requests", "Completed business requests", ["route","status"])
duration = Histogram("mock_http_request_duration_seconds", "Business latency", ["route"],
                     buckets=(.01,.025,.05,.1,.25,.5,1,2,3,5,8,10,12))
dep = Histogram("mock_dependency_duration_seconds", "Synthetic dependency time")
busy = Gauge("mock_http_inprogress_requests", "Active business requests")
ready = Gauge("mock_backend_ready", "Readiness")
up = Gauge("mock_dependency_up", "Dependency availability")

class State(BaseModel):
    model_config = ConfigDict(extra="forbid")
    delay_ms: int = Field(0, ge=0, le=10000)
    error_rate: float = Field(0, ge=0, le=1)
    forced_status: Literal[500,503] | None = None
    ready: bool = True
    dependency: Literal["ok","slow","down"] = "ok"
    ttl: int = Field(300, ge=1, le=1800)

state, end = State(), 0
def current():
    return state if time.monotonic() < end else State()

ready.set_function(lambda: int(current().ready))
up.set_function(lambda: int(current().dependency != "down"))

@admin.get("/admin/state")
async def read():
    return dict(instance=name, remaining=round(max(0,end-time.monotonic()),2), **current().model_dump())

@admin.post("/admin/state")
async def change(config: State):
    global state, end
    state, end = config, time.monotonic()+config.ttl
    return await read()

@admin.post("/admin/reset")
async def reset():
    global end
    end = 0
    return await read()

@api.get("/")

@api.get("/api/")
async def api_index(request: Request):
    return {
        "service": "mock-backend",
        "instance": name,
        "version": "1.1.1",
        "status": "ok",
        "request_id": request.headers.get("x-request-id"),
        "endpoints": [
            "/api/users",
            "/api/products",
            "/api/orders"
        ],
        "message": "马哥出品，必属精品。"
    }

@api.get("/healthz")
async def health():
    return {"instance":name,"status":"ok"}

@api.get("/readyz")
async def readiness():
    return JSONResponse({"ready":current().ready},200 if current().ready else 503)

@api.get("/api/{route}")
async def business(route: str, request: Request):
    data = {"users":[{"id":1,"name":"MageEdu"}],"products":[{"id":2,"name":"AI-SRE"}],"orders":[{"id":3,"product":2}]}
    if route not in data:
        raise HTTPException(404)
    s = current()
    start = time.monotonic()
    with busy.track_inprogress():
        await asyncio.sleep((base+s.delay_ms)/1000)
        with dep.time():
            await asyncio.sleep(7 if s.dependency=="slow" else .003)
        code = s.forced_status or (503 if s.dependency=="down" else 500 if random.random()<s.error_rate else 200)
        ms = time.monotonic()-start
        duration.labels(route).observe(ms)
        count.labels(route,str(code)).inc()
        record = dict(instance=name, route=route, status=code, processing_time_ms=round(ms*1000,2),
                      request_id=request.headers.get("x-request-id") or uuid.uuid4().hex)
        print(json.dumps(record),flush=True)
        return JSONResponse({**record,"data":data[route] if code==200 else []},code)

# 仅容器内直连演示，业务网关不转发这些路径
@api.get("/delay/{seconds}")
async def delay(seconds:int):
    if not 0 <= seconds <= 10:
        raise HTTPException(400)
    await asyncio.sleep(seconds)
    return await health()

@api.get("/status/{code}")
async def status(code:int):
    if code not in (500,503):
        raise HTTPException(400)
    raise HTTPException(code)

async def main():
    start_http_server(9101)
    def server(app,host,port):
        return uvicorn.Server(uvicorn.Config(app,host=host,port=port,access_log=False,limit_concurrency=64)).serve()
    tasks = [asyncio.create_task(server(*args)) for args in [(api,"0.0.0.0",8080),(admin,"127.0.0.1",9000)]]
    done,pending = await asyncio.wait(tasks,return_when=asyncio.FIRST_COMPLETED)
    for task in pending:
        task.cancel()
    for task in done:
        task.result()

if __name__=="__main__":
    asyncio.run(main())
