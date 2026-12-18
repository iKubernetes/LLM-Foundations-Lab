# Nginx 与 Mock Backend 运维手册

下表是目录中的十个示例知识库。基于Dify创建RAG的文档在[这里](./RAG.md)。

|入口|排查主题|告警或症状|
|---|---|---|
| [RB-001](knowledge/RB-001-nginx-down.md) | Nginx 服务不可用 | LabNginxScrapeFailed |
| [RB-002](knowledge/RB-002-exporter.md) | Nginx Exporter 采集异常 | LabTargetDown |
| [RB-003](knowledge/RB-003-backend-down.md) | Backend 实例不可用或指标失联 | LabTargetDown |
| [RB-004](knowledge/RB-004-unready.md) | Backend 未就绪 | LabBackendUnready |
| [RB-005](knowledge/RB-005-http-502.md) | HTTP 502 Bad Gateway | HTTP 502（日志入口） |
| [RB-006](knowledge/RB-006-http-504.md) | HTTP 504 Gateway Timeout | HTTP 504（日志入口） |
| [RB-007](knowledge/RB-007-high-errors.md) | Backend 5xx 错误率升高 | LabHighErrors |
| [RB-008](knowledge/RB-008-high-latency.md) | Backend P95 延迟升高 | LabHighLatency |
| [RB-009](knowledge/RB-009-dependency-down.md) | 下游依赖不可用 | LabDependencyDown |
| [RB-010](knowledge/RB-010-dependency-slow.md) | 下游依赖响应缓慢 | LabHighLatency（依赖分支） |

## Dify 选路

- 逐条读取 Alertmanager 的 alerts 数组。用 alertname、job、instance、backend、nginx_instance 和时间检索。聚合告警可能缺少 job、env、host，请从同一 instance 的 up 序列补齐。不要把告警正文直接拼入命令。
- LabTargetDown 按 job 分流。LabNginxScrapeFailed 先并查 RB-001 与 RB-002。LabHighLatency 同时取 RB-008、RB-010；若有网关超时再加 RB-006。LabHighErrors 与 LabDependencyDown 同实例并发时联查 RB-007、RB-009。
- 尽量保留整篇为父文档，按二级标题划分子段。验收检索词可用“nginx_up=0 首页正常”“业务 P95 和依赖 P95 同升”“503 依赖仍为 1”。检查是否分别命中 RB-002、RB-010、RB-007。
- MCP 只查指标；未接入日志工具时由人提供脱敏日志。分开记录触发和恢复事件，使用 fingerprint 和 startsAt 关联。禁止把恢复通知当作新故障再次处置。

## 建议的诊断报告

|字段|填写内容|
|---|---|
|事件|时间窗、告警、受影响实例和路径|
|证据|实际查询值、同组对照、关联 request_id|
|判断|最可能原因、支持证据、反证、未知项|
|建议|最小变更、审批人、回退方法|
|复核|业务响应、指标、告警状态、剩余风险|



## 演练 ｜ 仅限隔离实验主机



### 一次只运行一行

每轮记录时间与现象，恢复并等待正常基线后再进行下一轮。手动停止和改配置没有 TTL。切勿在共享生产主机执行。表内注入脚本仅修改指定后端内存，300 秒自动过期；同一实例的下一次注入将覆盖前一次。

| 手册 | 在 nginx/ 执行                                         | 预期证据                               |
| ---- | ------------------------------------------------------ | -------------------------------------- |
| 001  | docker compose stop nginx                              | 入口失败，Exporter 仍可达时 nginx_up=0 |
| 002  | docker compose stop nginx-exporter                     | 9113 失联，业务正常                    |
| 003  | docker compose stop backend-01                         | 9201 失联，DNS 更新后可能只有 02 服务  |
| 004  | sh scripts/inject-fault.sh backend-01 unready 300      | 就绪为 0，但业务可成功                 |
| 005  | 按下节修改单个上游端口                                 | 502 与连接拒绝，指标可正常             |
| 006  | sh scripts/inject-fault.sh backend-01 timeout 300      | 约 5 秒返回 504，应用约 8 秒完成       |
| 007  | sh scripts/inject-fault.sh backend-01 intermittent 300 | 01 约 40% 返回 500，短窗口会波动       |
| 008  | sh scripts/inject-fault.sh backend-01 slow 300         | 增加 1.5 秒，依赖稳定                  |
| 009  | sh scripts/inject-fault.sh backend-01 db-down 300      | 依赖为 0，应用 503                     |
| 010  | sh scripts/inject-fault.sh backend-01 db-slow 300      | 依赖约 7 秒，应用也变慢                |

对照题：用 sh scripts/inject-fault.sh backend-01 503 300 与 009 比较；用 006 与 010 比较。要求学员提供至少一项可以排除相邻原因的证据。管理端口 9000 仅容器本地访问，教师可用 sh scripts/status.sh 核实注入；不要给 Agent 提供注入状态。

### 502 专项与回退

先确认 8001 未被占用，且 backend-02 正常。备份 conf.d/10-upstream.conf 到配置目录外并记录路径。人工只将 backend-01:8080 改成 backend-01:8001。变更及还原后均运行下列验证。若检查失败，先还原备份，停止注入。

```sh
docker compose exec -T nginx nginx -t && docker compose exec -T nginx nginx -s reload
docker compose logs --since 1m nginx | tail -n 30
```

取证后立即还原原文件并再次执行上面的检查与重载。不要把故障配置提交到 Git。关闭重试、max_fails=0 时可观察部分请求失败，比例不保证固定。

### 每轮恢复

停止容器的轮次执行 docker compose start 加上刚停止的服务名。内存注入轮次可以等待过期，或仅对注入实例执行下列命令。

```sh
sh scripts/control.sh backend-01 reset '{}'
```

若确需恢复两台模拟状态，执行 sh scripts/reset-fault.sh。它会启动核心服务并清除两台状态，不还原手改配置。保持流量至少一个完整 2 分钟窗口，确认新请求成功和告警解除。结束课程后执行以下命令。

```sh
sh scripts/traffic.sh stop
sh scripts/check.sh
```
