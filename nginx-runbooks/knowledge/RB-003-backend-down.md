# RB-003 ｜ Backend 实例不可用或指标失联

**检索入口**　LabTargetDown · project=agenticops · nginx_instance=nginx-01

job=mock-backend。9201 对应 backend-01，9202 对应 backend-02。缺一个目标可能只表现为容量下降。

## 先判断影响范围

1. 直连 8080 成功、仅 up=0，查对应宿主机指标端口到容器 9101 的映射及采集端网络。不能从指标失联直接推断应用宕机。
2. 若 Compose 显示 unhealthy 而直连正常，核对健康检查是否误连 8000。当前 FastAPI 实际监听 8080。
3. 容器停止且直连失败，另一台仍正常，支持单实例退出。Docker DNS 更新后可能只剩健康实例，用户未必持续遇到 502。

## 指标取证

在 Prometheus 或 Prometheus MCP 中查告警时间前后各 5 分钟，按 15 秒步长对齐两个实例。恢复通知需回看发生时刻。空结果先核对目标、标签与样本量，不能当作正常。

### 对应仓库告警表达式

该表达式只返回满足条件的序列，排查时还要看下方原始值。

```promql
up{job=~"nginx|mock-backend",project="agenticops"} == 0
```

### 两个指标端点是否可达

```promql
up{job="mock-backend",project="agenticops",nginx_instance="nginx-01"}
```

### 后端就绪状态

```promql
mock_backend_ready{job="mock-backend",project="agenticops",nginx_instance="nginx-01"}
```

### 按实例、接口和响应码查看每秒完成量

```promql
sum by (backend,route,status) (rate(mock_http_requests_total{job="mock-backend",project="agenticops",nginx_instance="nginx-01"}[2m]))
```

## 现场复核

在 Web 主机的仓库 nginx/ 目录执行只读检查。默认 HTTP 端口为 80。需要现场日志但只有指标权限时，报告中列出缺失证据，请值班人员补采。

```sh
docker compose ps -a
for b in backend-01 backend-02; do
  docker compose exec -T nginx wget -S -O- -T 10 "http://$b:8080/api/users"
done
docker compose logs --since 10m --timestamps nginx backend-01 backend-02 | tail -n 100
```

## 处置与升级

核对退出码和日志。误停时经批准仅启动对应实例，例如 docker compose start backend-01。若是探针端口错，修正健康检查后逐台重建，先确认另一台可服务。

## 恢复验收

两个 up 都为 1，直连及经过 Nginx 的业务请求均能覆盖两个实例。 在相同负载下复测并记录两次连续评估结果。仍异常时保留时间、目标、原始日志和最近变更，交值班负责人。报告区分已证实事实、候选原因和下一项检查，未经批准不执行变更。
