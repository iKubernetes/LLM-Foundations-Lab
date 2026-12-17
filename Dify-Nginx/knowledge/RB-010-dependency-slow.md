# RB-010 ｜ 下游依赖响应缓慢

**检索入口**　LabHighLatency（依赖分支） · project=agenticops · nginx_instance=nginx-01

仓库没有独立的依赖慢告警。由业务 P95 告警或 504 进入，以 mock_dependency_duration_seconds_bucket 验证。

## 先判断影响范围

1. 同一 backend 的依赖 P95 与业务 P95 在同一窗口共同升高，同时另一实例正常，支持该实例的依赖调用变慢。依赖可用值仍可为 1。
2. 依赖直方图未带 route 标签。不能据此定位 SQL 或单个接口，也不能用两个 P95 相减推算应用净耗时。
3. 模拟依赖等待约 7 秒，网关约 5 秒超时，关联访问日志 504 与后端稍后的完成记录。若仅业务变慢转 RB-008。

## 指标取证

在 Prometheus 或 Prometheus MCP 中查告警时间前后各 5 分钟，按 15 秒步长对齐两个实例。恢复通知需回看发生时刻。空结果先核对目标、标签与样本量，不能当作正常。

### 两分钟内完成的业务请求量估计

```promql
sum by (backend) (increase(mock_http_requests_total{job="mock-backend",project="agenticops",nginx_instance="nginx-01"}[2m]))
```

### 模拟依赖可用性

```promql
mock_dependency_up{job="mock-backend",project="agenticops",nginx_instance="nginx-01"}
```

### 依赖 P95，单位秒

```promql
histogram_quantile(0.95, sum by (le,backend) (rate(mock_dependency_duration_seconds_bucket{job="mock-backend",project="agenticops",nginx_instance="nginx-01"}[2m])))
```

### 业务 P95，单位秒

```promql
histogram_quantile(0.95, sum by (le,backend) (rate(mock_http_request_duration_seconds_bucket{job="mock-backend",project="agenticops",nginx_instance="nginx-01"}[2m])))
```

### 按接口查看业务 P95，单位秒

```promql
histogram_quantile(0.95, sum by (le,backend,route) (rate(mock_http_request_duration_seconds_bucket{job="mock-backend",project="agenticops",nginx_instance="nginx-01"}[2m])))
```

## 现场复核

在 Web 主机的仓库 nginx/ 目录执行只读检查。默认 HTTP 端口为 80。需要现场日志但只有指标权限时，报告中列出缺失证据，请值班人员补采。

```sh
for i in 1 2 3 4; do
  curl -sS -i --max-time 10 -w '\nHTTP=%{http_code} time=%{time_total}\n' http://127.0.0.1/api/users
done
docker compose logs --since 10m --timestamps nginx backend-01 backend-02 | tail -n 100
```

## 处置与升级

保存同一时间窗的两组曲线及请求 ID。由教师恢复依赖状态。实际系统应进一步检查下游调用追踪、连接池和慢查询证据；未获得证据前不调整网关超时。

## 恢复验收

依赖耗时回到毫秒量级、业务 P95 低于 1 秒，两实例成功响应且无新增 504。 在相同负载下复测并记录两次连续评估结果。仍异常时保留时间、目标、原始日志和最近变更，交值班负责人。报告区分已证实事实、候选原因和下一项检查，未经批准不执行变更。
