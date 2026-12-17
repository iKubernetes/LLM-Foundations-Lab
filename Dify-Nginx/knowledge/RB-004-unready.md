# RB-004 ｜ Backend 未就绪

**检索入口**　LabBackendUnready · project=agenticops · nginx_instance=nginx-01

mock_backend_ready=0 持续 30 秒。当前实现允许未就绪节点继续处理业务。

## 先判断影响范围

1. 对同一实例比较 /healthz 与 /readyz。200 和 503 并存表示存活但未就绪。若两者都不可达转 RB-003。
2. Nginx 自身 /readyz 只检查首页，/backend-health 只轮询一个后端的存活接口。两者都不能代替逐实例检查。
3. 仓库未按 readiness 摘除上游。业务仍返回 200 与就绪告警可以同时成立。

## 指标取证

在 Prometheus 或 Prometheus MCP 中查告警时间前后各 5 分钟，按 15 秒步长对齐两个实例。恢复通知需回看发生时刻。空结果先核对目标、标签与样本量，不能当作正常。

### 对应仓库告警表达式

该表达式只返回满足条件的序列，排查时还要看下方原始值。

```promql
mock_backend_ready{project="agenticops"} == 0
```

### 两个指标端点是否可达

```promql
up{job="mock-backend",project="agenticops",nginx_instance="nginx-01"}
```

### 后端就绪状态

```promql
mock_backend_ready{job="mock-backend",project="agenticops",nginx_instance="nginx-01"}
```

### 模拟依赖可用性

```promql
mock_dependency_up{job="mock-backend",project="agenticops",nginx_instance="nginx-01"}
```

### 按实例、接口和响应码查看每秒完成量

```promql
sum by (backend,route,status) (rate(mock_http_requests_total{job="mock-backend",project="agenticops",nginx_instance="nginx-01"}[2m]))
```

## 现场复核

在 Web 主机的仓库 nginx/ 目录执行只读检查。默认 HTTP 端口为 80。需要现场日志但只有指标权限时，报告中列出缺失证据，请值班人员补采。

```sh
for b in backend-01 backend-02; do
  for path in healthz readyz; do
    docker compose exec -T nginx wget -S -O- -T 3 "http://$b:8080/$path"
  done
done
for i in 1 2 3 4; do
  curl -sS -i --max-time 10 -w '\nHTTP=%{http_code} time=%{time_total}\n' http://127.0.0.1/api/users
done
```

## 处置与升级

核实是否计划内维护。确认实验状态后由教师恢复对应实例。真实流量受损时先验证另一台容量，再审批临时摘除，保留原 upstream 以便恢复。

## 恢复验收

两个后端的 /readyz 均为 200，ready 指标均为 1，轮询正常。 在相同负载下复测并记录两次连续评估结果。仍异常时保留时间、目标、原始日志和最近变更，交值班负责人。报告区分已证实事实、候选原因和下一项检查，未经批准不执行变更。
