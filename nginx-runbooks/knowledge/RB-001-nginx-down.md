# RB-001 ｜ Nginx 服务不可用

**检索入口**　LabNginxScrapeFailed · project=agenticops · nginx_instance=nginx-01

用户连接失败或首页探测失败。此告警仅说明 Exporter 读不到状态页，须独立证明业务受影响。

## 先判断影响范围

1. 首页、/healthz 和业务路径同时失败，且容器退出，检查启动日志的 emerg、bind() 或配置报错。容器已退出时 exec 不可用。
2. 本机正常而远端失败，检查入口地址、端口发布和探测端 DNS。仅首页失败时检查 html/index.html。
3. 仅 nginx_up=0 且业务正常，转 RB-002。仅业务返回 502/504，转 RB-005/006。

## 指标取证

在 Prometheus 或 Prometheus MCP 中查告警时间前后各 5 分钟，按 15 秒步长对齐两个实例。恢复通知需回看发生时刻。空结果先核对目标、标签与样本量，不能当作正常。

### 对应仓库告警表达式

该表达式只返回满足条件的序列，排查时还要看下方原始值。

```promql
nginx_up{job="nginx",project="agenticops"} == 0
```

### 首页黑盒探测，仅代表静态入口

```promql
probe_success{job="blackbox-http",instance="http://nginx.magedu.com"}
```

### 采集端能否抓到 Exporter

```promql
up{job="nginx",project="agenticops",nginx_instance="nginx-01"}
```

### Exporter 能否解析状态页

```promql
nginx_up{job="nginx",project="agenticops",nginx_instance="nginx-01"}
```

### 两个指标端点是否可达

```promql
up{job="mock-backend",project="agenticops",nginx_instance="nginx-01"}
```

## 现场复核

在 Web 主机的仓库 nginx/ 目录执行只读检查。默认 HTTP 端口为 80。需要现场日志但只有指标权限时，报告中列出缺失证据，请值班人员补采。

```sh
docker compose ps -a
curl -i --max-time 3 http://127.0.0.1/healthz
docker compose logs --tail 50 nginx
docker compose exec -T nginx nginx -t
for i in 1 2 3 4; do
  curl -sS -i --max-time 10 -w '\nHTTP=%{http_code} time=%{time_total}\n' http://127.0.0.1/api/users
done
```

## 处置与升级

确认停服原因。若只是误停，经批准执行 docker compose start nginx。配置异常先恢复已知可用版本，用 docker compose run --rm --no-deps nginx nginx -t 验证，再启动。外部链路故障交网络负责人。

## 恢复验收

首页探测、/healthz、/api/users 恢复成功，nginx_up=1。 在相同负载下复测并记录两次连续评估结果。仍异常时保留时间、目标、原始日志和最近变更，交值班负责人。报告区分已证实事实、候选原因和下一项检查，未经批准不执行变更。
