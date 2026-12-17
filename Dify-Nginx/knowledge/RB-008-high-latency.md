# RB-008 ｜ Backend P95 延迟升高

**检索入口**　LabHighLatency · project=agenticops · nginx_instance=nginx-01

业务处理 P95 超过 1 秒持续 30 秒。该规则以 backend 聚合已完成请求，窗口为 2 分钟。

## 先判断影响范围

1. 确认两台都有完成样本，再按 route 判断是单路径还是整实例变慢。Histogram 的 P95 是桶内估计，单次精确耗时看 processing_time_ms。
2. 应用 P95 升高，依赖 P95 稳定在毫秒量级，优先定位应用自身等待或资源排队。仅凭这些指标无法证实 CPU 饱和。
3. 依赖 P95 同步上升转 RB-010。若网关已有 504，联查 RB-006。固定并发流量下响应变慢也会使 QPS 下降。

## 指标取证

在 Prometheus 或 Prometheus MCP 中查告警时间前后各 5 分钟，按 15 秒步长对齐两个实例。恢复通知需回看发生时刻。空结果先核对目标、标签与样本量，不能当作正常。

### 对应仓库告警表达式

该表达式只返回满足条件的序列，排查时还要看下方原始值。

```promql
histogram_quantile(0.95, sum by (le, instance, backend, nginx_instance) (rate(mock_http_request_duration_seconds_bucket{project="agenticops"}[2m]))) > 1
```

### 两分钟内完成的业务请求量估计

```promql
sum by (backend) (increase(mock_http_requests_total{job="mock-backend",project="agenticops",nginx_instance="nginx-01"}[2m]))
```

### 按接口查看业务 P95，单位秒

```promql
histogram_quantile(0.95, sum by (le,backend,route) (rate(mock_http_request_duration_seconds_bucket{job="mock-backend",project="agenticops",nginx_instance="nginx-01"}[2m])))
```

### 业务 P95，单位秒

```promql
histogram_quantile(0.95, sum by (le,backend) (rate(mock_http_request_duration_seconds_bucket{job="mock-backend",project="agenticops",nginx_instance="nginx-01"}[2m])))
```

### 依赖 P95，单位秒

```promql
histogram_quantile(0.95, sum by (le,backend) (rate(mock_dependency_duration_seconds_bucket{job="mock-backend",project="agenticops",nginx_instance="nginx-01"}[2m])))
```

### 采集时刻的在途请求

```promql
mock_http_inprogress_requests{job="mock-backend",project="agenticops",nginx_instance="nginx-01"}
```

## 现场复核

在 Web 主机的仓库 nginx/ 目录执行只读检查。默认 HTTP 端口为 80。需要现场日志但只有指标权限时，报告中列出缺失证据，请值班人员补采。

```sh
for b in backend-01 backend-02; do
  docker compose exec -T nginx wget -S -O- -T 10 "http://$b:8080/api/users"
done
docker compose logs --since 10m --timestamps nginx backend-01 backend-02 | tail -n 100
```

## 处置与升级

对照最近版本和配置。只回退已确认的变化。无法区分排队与处理时，补采进程负载和请求日志。实验状态由教师恢复。

## 恢复验收

两个实例持续有请求且 P95 回落至 1 秒以下，依赖和在途数恢复基线，无新超时。 在相同负载下复测并记录两次连续评估结果。仍异常时保留时间、目标、原始日志和最近变更，交值班负责人。报告区分已证实事实、候选原因和下一项检查，未经批准不执行变更。
