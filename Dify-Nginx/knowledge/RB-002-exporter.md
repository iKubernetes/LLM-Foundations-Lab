# RB-002 ｜ Nginx Exporter 采集异常

**检索入口**　LabTargetDown · project=agenticops · nginx_instance=nginx-01

适用于 job=nginx、instance=nginx.magedu.com:9113。若 up=1 且 nginx_up=0，关联 LabNginxScrapeFailed。job=mock-backend 转 RB-003。

## 先判断影响范围

1. up=0 时查 Prometheus Targets 的 Last Error。宿主机指标可读、采集端不通，核对 Prometheus 容器 extra_hosts、来源限制与 9113 绑定。目标消失时检查 nginx-hosts.yml。
2. up=1、nginx_up=0 时检查 nginx:8080/stub_status。容器内有 Active connections 但 Exporter 报错，核对 monitoring 网络、服务名和 URI。业务端口 80 的 /stub_status 按设计返回 404。
3. 业务也失败时先按 RB-001 判断影响。

## 指标取证

在 Prometheus 或 Prometheus MCP 中查告警时间前后各 5 分钟，按 15 秒步长对齐两个实例。恢复通知需回看发生时刻。空结果先核对目标、标签与样本量，不能当作正常。

### 对应仓库告警表达式

该表达式只返回满足条件的序列，排查时还要看下方原始值。

```promql
up{job=~"nginx|mock-backend",project="agenticops"} == 0
```

### 采集端能否抓到 Exporter

```promql
up{job="nginx",project="agenticops",nginx_instance="nginx-01"}
```

### Exporter 能否解析状态页

```promql
nginx_up{job="nginx",project="agenticops",nginx_instance="nginx-01"}
```

### 首页黑盒探测，仅代表静态入口

```promql
probe_success{job="blackbox-http",instance="http://nginx.magedu.com"}
```

## 现场复核

在 Web 主机的仓库 nginx/ 目录执行只读检查。默认 HTTP 端口为 80。需要现场日志但只有指标权限时，报告中列出缺失证据，请值班人员补采。

```sh
docker compose ps -a
docker compose logs --tail 40 nginx-exporter
curl -fsS --max-time 6 http://172.29.0.133:9113/metrics | grep '^nginx_up'
docker compose exec -T nginx wget -qO- http://127.0.0.1:8080/stub_status
curl -i --max-time 3 http://127.0.0.1/healthz
```

## 处置与升级

若 Exporter 误停，经批准单独启动 nginx-exporter。若状态页配置损坏，恢复 conf.d/stub_status.conf，先 nginx -t 再 reload。保持状态页仅在项目网络可达。

## 恢复验收

9113 的 up 和 nginx_up 均为 1，业务请求仍成功。 在相同负载下复测并记录两次连续评估结果。仍异常时保留时间、目标、原始日志和最近变更，交值班负责人。报告区分已证实事实、候选原因和下一项检查，未经批准不执行变更。
