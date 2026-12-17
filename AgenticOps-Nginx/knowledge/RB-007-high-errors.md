# RB-007 ｜ Backend 5xx 错误率升高

**检索入口**　LabHighErrors · project=agenticops · nginx_instance=nginx-01

按实例计算最近 2 分钟应用 5xx 占比，超过 10% 持续 30 秒。网关生成的 502、504 不计入该分子。

## 先判断影响范围

1. 先核对完成量和流量分布。仅一台异常时按 backend、route、status 对比另一台，取失败请求的 request_id 复核。
2. 503 且 mock_dependency_up=0，优先 RB-009。503 且依赖为 1，考虑应用主动拒绝。500 与 200 交替时统计失败比例及波动，不从单次请求推断故障范围。
3. 从未有 5xx 时分子可能不存在。只有确认业务量大于零且原始记录均成功，才可判断当前未观察到错误。

## 指标取证

在 Prometheus 或 Prometheus MCP 中查告警时间前后各 5 分钟，按 15 秒步长对齐两个实例。恢复通知需回看发生时刻。空结果先核对目标、标签与样本量，不能当作正常。

### 对应仓库告警表达式

该表达式只返回满足条件的序列，排查时还要看下方原始值。

```promql
sum by (instance, backend, nginx_instance) (rate(mock_http_requests_total{project="agenticops",status=~"5.."}[2m])) / sum by (instance, backend, nginx_instance) (rate(mock_http_requests_total{project="agenticops"}[2m])) > 0.1
```

### 两个指标端点是否可达

```promql
up{job="mock-backend",project="agenticops",nginx_instance="nginx-01"}
```

### 按实例、接口和响应码查看每秒完成量

```promql
sum by (backend,route,status) (rate(mock_http_requests_total{job="mock-backend",project="agenticops",nginx_instance="nginx-01"}[2m]))
```

### 两分钟内完成的业务请求量估计

```promql
sum by (backend) (increase(mock_http_requests_total{job="mock-backend",project="agenticops",nginx_instance="nginx-01"}[2m]))
```

### 模拟依赖可用性

```promql
mock_dependency_up{job="mock-backend",project="agenticops",nginx_instance="nginx-01"}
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

按影响范围回退已确认的错误变更；单实例异常先评估剩余容量。实验中由教师清除异常状态。全实例同时异常时检查共同依赖，避免同步重启。

## 恢复验收

保持业务流量至少 2 分钟，确认错误占比不超过 10% 且回到正常基线，抽样三个 API 均成功。 在相同负载下复测并记录两次连续评估结果。仍异常时保留时间、目标、原始日志和最近变更，交值班负责人。报告区分已证实事实、候选原因和下一项检查，未经批准不执行变更。
