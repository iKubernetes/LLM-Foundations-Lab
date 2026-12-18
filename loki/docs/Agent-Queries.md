# 只读诊断查询表

固定 project、env 与实例，按实际环境统一更新。只允许 backend-01、backend-02 和 32 位十六进制请求 ID 替换对应值。仅允许预定义模板。日志用 query_range，事件前后各 5 分钟、最多 30 行并脱敏。统计用 query，在指定时间点计算前 2 分钟。无数据或工具失败时保留未知状态。

高延迟联查 03、06、08 与依赖直方图。高错误率联查 04、05、07。恢复时结合 04 验证有流量，再检查 10。错误流为空时核实采集健康，不能直接判定恢复。

## LQ-001 · 入口错误

```logql
{project="agenticops",env="lab",nginx_instance="nginx-01",service_name="nginx",stream="stderr"} |~ "(?i)upstream|connect|timeout"
```

## LQ-002 · 502请求

```logql
{project="agenticops",env="lab",nginx_instance="nginx-01",service_name="nginx",stream="stdout"} | json status="status", uri="uri", upstream_addr="upstream_addr" | __error__="" | uri=~"/api/(users|products|orders)" | status="502"
```

## LQ-003 · 504请求

```logql
{project="agenticops",env="lab",nginx_instance="nginx-01",service_name="nginx",stream="stdout"} | json status="status", uri="uri", upstream_addr="upstream_addr" | __error__="" | uri=~"/api/(users|products|orders)" | status="504"
```

## LQ-004 · 状态码计数

```logql
sum by (status) (count_over_time({project="agenticops",env="lab",nginx_instance="nginx-01",service_name="nginx",stream="stdout"} | json status="status", uri="uri" | __error__="" | uri=~"/api/(users|products|orders)" [2m]))
```

## LQ-005 · 上游异常数

```logql
sum by (upstream_addr) (count_over_time({project="agenticops",env="lab",nginx_instance="nginx-01",service_name="nginx",stream="stdout"} | json status="status", uri="uri", upstream_addr="upstream_addr" | __error__="" | uri=~"/api/(users|products|orders)" | status=~"5.." [2m]))
```

## LQ-006 · 入口P95秒

```logql
quantile_over_time(0.95, {project="agenticops",env="lab",nginx_instance="nginx-01",service_name="nginx",stream="stdout"} | json uri="uri", request_time="request_time" | uri=~"/api/(users|products|orders)" | unwrap request_time | __error__="" [2m]) by (nginx_instance)
```

## LQ-007 · 后端错误

```logql
{project="agenticops",env="lab",nginx_instance="nginx-01",service_name="mock-backend",backend="backend-01",stream="stdout"} | json status="status" | __error__="" | status=~"5.."
```

## LQ-008 · 慢请求

```logql
{project="agenticops",env="lab",nginx_instance="nginx-01",service_name="mock-backend",backend="backend-01",stream="stdout"} | json processing_time_ms="processing_time_ms" | processing_time_ms > 1000 | __error__=""
```

## LQ-009 · 请求关联

```logql
{project="agenticops",env="lab",nginx_instance="nginx-01",service_name=~"nginx|mock-backend"} |= "REPLACE_ID" | json | __error__="" | request_id="REPLACE_ID"
```

## LQ-010 · 恢复期5xx数

```logql
sum(count_over_time({project="agenticops",env="lab",nginx_instance="nginx-01",service_name="nginx",stream="stdout"} | json status="status", uri="uri" | __error__="" | uri=~"/api/(users|products|orders)" | status=~"5.." [2m]))
```
