# RB-009 ｜ 下游依赖不可用

**检索入口**　LabDependencyDown · project=agenticops · nginx_instance=nginx-01

mock_dependency_up=0 持续 30 秒。仓库模拟后端依赖状态，未实际连接 MySQL。可同时触发 LabHighErrors。

## 先判断影响范围

1. 若实例 up=0 先查 RB-003。依赖为 0 但 ready 为 1 是允许的，两个状态在代码中独立计算。
2. 查同一 backend 是否产生 503，对照另一实例及相同 route。依赖快速失败时耗时可能仍很短。若没有完成样本，先补充业务请求。
3. 只有 503、依赖指标一直为 1 时不能判定下游宕机，转 RB-007。多个告警按实例和发生时间合并研判。

## 指标取证

在 Prometheus 或 Prometheus MCP 中查告警时间前后各 5 分钟，按 15 秒步长对齐两个实例。恢复通知需回看发生时刻。空结果先核对目标、标签与样本量，不能当作正常。

### 对应仓库告警表达式

该表达式只返回满足条件的序列，排查时还要看下方原始值。

```promql
mock_dependency_up{project="agenticops"} == 0
```

### 两个指标端点是否可达

```promql
up{job="mock-backend",project="agenticops",nginx_instance="nginx-01"}
```

### 模拟依赖可用性

```promql
mock_dependency_up{job="mock-backend",project="agenticops",nginx_instance="nginx-01"}
```

### 按实例、接口和响应码查看每秒完成量

```promql
sum by (backend,route,status) (rate(mock_http_requests_total{job="mock-backend",project="agenticops",nginx_instance="nginx-01"}[2m]))
```

### 依赖 P95，单位秒

```promql
histogram_quantile(0.95, sum by (le,backend) (rate(mock_dependency_duration_seconds_bucket{job="mock-backend",project="agenticops",nginx_instance="nginx-01"}[2m])))
```

### 后端就绪状态

```promql
mock_backend_ready{job="mock-backend",project="agenticops",nginx_instance="nginx-01"}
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

实验由教师恢复对应模拟依赖。仅报告模拟依赖信号，不能据此执行数据库重启。真实环境需由依赖负责人补充连接和服务端证据。

## 恢复验收

依赖指标回到 1，业务 503 消失，保持流量并等待关联错误率告警解除。 在相同负载下复测并记录两次连续评估结果。仍异常时保留时间、目标、原始日志和最近变更，交值班负责人。报告区分已证实事实、候选原因和下一项检查，未经批准不执行变更。
