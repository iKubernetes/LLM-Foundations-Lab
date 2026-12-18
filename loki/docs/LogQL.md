# Grafana Explore · Loki-Lab

时间范围选最近 15 分钟，告警复盘改为事件前后各 5 分钟。先看原文，再过滤。下列每个代码块单独运行。

## RB-001 / 002 · 入口和采集器

```logql
{project="agenticops",env="lab",nginx_instance="nginx-01",service_name="nginx",stream="stderr"}
```

```logql
{project="agenticops",env="lab",nginx_instance="nginx-01",service_name="nginx-exporter"} |~ "(?i)error|failed|timeout"
```

## RB-003 / 004 · 对照两个后端

```logql
{project="agenticops",env="lab",nginx_instance="nginx-01",service_name="mock-backend"} | json | __error__="" | route="users"
```

容器停止时日志也会停止。健康检查、就绪请求并不一定写入日志，请联查 up 和 mock_backend_ready。

## RB-005 / 006 · 502 和 504

```logql
{project="agenticops",env="lab",nginx_instance="nginx-01",service_name="nginx",stream="stdout"} | json | __error__="" | status=~"502|504" | line_format "{{.request_id}} {{.uri}} {{.upstream_addr}} {{.upstream_status}} {{.request_time}}s"
```

```logql
{project="agenticops",env="lab",nginx_instance="nginx-01",service_name="nginx",stream="stderr"} |~ "connect\\(\\) failed|upstream timed out|no live upstream"
```

复制上一条访问日志的 request_id，替换下面的 REPLACE_ID。网关先返回 504、后端稍后记 200 是可能的。连接被拒时通常没有对应的业务日志。错误日志按时间、URI 和上游地址关联。

```logql
{project="agenticops",env="lab",nginx_instance="nginx-01",service_name=~"nginx|mock-backend"} |= "REPLACE_ID" | json | __error__="" | request_id="REPLACE_ID"
```

## RB-007 / 009 · 对照网关和应用的错误

```logql
sum by (nginx_instance,status) (count_over_time({project="agenticops",env="lab",nginx_instance="nginx-01",service_name="nginx",stream="stdout"} | json status="status", uri="uri" | __error__="" | uri=~"/api/(users|products|orders)" | status=~"5.." [2m]))
```

```logql
{project="agenticops",env="lab",nginx_instance="nginx-01",service_name="mock-backend",backend="backend-01"} | json | __error__="" | status=~"500|503"
```

## RB-008 / 010 · 应用处理时间和依赖

```logql
{project="agenticops",env="lab",nginx_instance="nginx-01",service_name="mock-backend"} | json | processing_time_ms > 1000 | __error__=""
```

```logql
quantile_over_time(0.95, {project="agenticops",env="lab",nginx_instance="nginx-01",service_name="nginx",stream="stdout"} | json uri="uri", request_time="request_time" | uri=~"/api/(users|products|orders)" | unwrap request_time | __error__="" [2m]) by (nginx_instance)
```

上式单位为秒。依赖耗时只在 Prometheus 的 mock_dependency_duration_seconds_bucket 中，日志不能单独证明下游变慢。

## GPU 主机

```logql
{project="agenticops",env="lab",host="vllm.magedu.com",service_name="vllm"} |~ "(?i)out of memory|CUDA error|Traceback|EngineDeadError|ERROR"
```

```logql
{project="agenticops",env="lab",host="vllm.magedu.com",service_name="vllm",filename="/logs/llm.log"} |~ "(?i)throughput|KV cache|running:|waiting:"
```

原始多行堆栈逐行保留。在 Explore 使用上下文查看相邻行。无匹配时先去掉过滤条件。
