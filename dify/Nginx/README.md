# Nginx 与 Mock Backend 自动诊断

本文配合本目录中的 Classic Agent 和 New Agent 工作流使用。两个版本共用相同的告警筛选逻辑，任选一个发布即可。以下步骤以 Dify 1.21.0 的对应版本的 DSL 为例，仅使用 Prometheus MCP 取证，故障恢复由实验人员执行。

验证分两步。先让一个后端进入未就绪状态，确认告警能自动触发诊断。再分别模拟应用处理缓慢和下游依赖缓慢，检查 Agent 能否根据指标解释同一告警的不同成因。

> 仅在隔离的教学环境中操作。停止 Nginx 会中断入口流量。每次只注入一种故障，确认告警恢复后再开始下一轮。

## 一、检查工作流和告警路由

1. 导入 DSL，绑定支持工具调用的模型和 Prometheus MCP。确认 Agent 可以调用 `query`、`range_query`、`list_targets`、`list_rules`、`list_alerts`。
2. 将 [Runbook 文档](../../nginx-runbooks/knowledge/) 导入知识库，在「检索 Runbook」节点绑定该库。实验操作说明无需导入。
3. 发布工作流，把 Webhook 触发器的**正式地址**填入 [Alertmanager 配置](../../prometheus/alertmanager/conf/alertmanager.yml) 的 Nginx receiver。启用 `send_resolved: true`，检查配置并重新加载。不要使用包含 `webhook-debug` 的临时地址，也不要把实际 Webhook 密钥提交到仓库。
4. 在 Prometheus 的 Targets 页面确认采集正常，在 Rules 页面确认已加载实验规则。检查 Alertmanager 路由是否将 `diagnosis_target="nginx"` 的告警发往上述 receiver。

### 核对每条告警的标签

R1 版 Code 节点逐条读取 `alerts[].labels`。每条告警都需要包含 `alertname`、`instance`、`project="agenticops"` 和 `nginx_instance="nginx-01"`。只在 `commonLabels` 中提供这些字段无法通过筛选。

| 对象           | 默认 instance         | job          | backend    |
| -------------- | --------------------- | ------------ | ---------- |
| Nginx Exporter | nginx.magedu.com:9113 | nginx        | —          |
| 后端 1         | nginx.magedu.com:9201 | mock-backend | backend-01 |
| 后端 2         | nginx.magedu.com:9202 | mock-backend | backend-02 |

若告警包含 `job`、`backend` 或 `diagnosis_target`，其值也要与目标匹配。若采集目标使用 IP 或其他域名，请同步检查 Code 节点的 `targets` 映射、探针地址和 PromQL 标签。聚合规则也要保留筛选所需的标签。



## 二、手动触发测试

可以使用 `curl` 模拟 AlertManager 向 Dify Webhook 发送一条 `LabHighLatency` 告警，以验证整个 Classic Agent Workflow 的工作闭环。

### **1. 手动模拟 firing 告警**

首先，在 Dify 的 Workflow 编辑页面启动测试运行，使 Webhook Debug 处于监听状态。然后在能够访问 Dify 的主机上执行（注意将如下命令中的Webhook地址替换为你的workflow实际的测试地址）：

```
curl -i -X POST \
  'http://172.29.0.165/triggers/webhook-debug/vyZsEe2QSziDHj47Bayp8GW6' \
  -H 'Content-Type: application/json' \
  -d '{
    "version": "4",
    "receiver": "dify-nginx",
    "status": "firing",
    "groupLabels": {
      "alertname": "LabHighLatency"
    },
    "commonLabels": {
      "alertname": "LabHighLatency",
      "severity": "warning",
      "project": "agenticops"
    },
    "commonAnnotations": {
      "summary": "Mock Backend P95 latency is too high"
    },
    "alerts": [
      {
        "status": "firing",
        "labels": {
          "alertname": "LabHighLatency",
          "severity": "warning",
          "project": "agenticops",
          "job": "mock-backend",
          "backend": "backend-01",
          "nginx_instance": "nginx-01"
        },
        "annotations": {
          "summary": "Backend high latency",
          "description": "Backend P95 latency exceeds the threshold."
        },
        "startsAt": "'"$(date -u +%Y-%m-%dT%H:%M:%SZ)"'",
        "endsAt": "0001-01-01T00:00:00Z",
        "fingerprint": "manual-test-001"
      }
    ]
  }'
```

### **2. 预期 Workflow 执行过程**

<img src="./images/workflow_running.png" alt="workflow_running" style="zoom:75%;" />

### **3. 重点检查的内容**

| 节点           | 验收标准                  |
| -------------- | ------------------------- |
| Webhook        | 成功接收 JSON             |
| Code           | 正确解析告警并生成 PromQL |
| IF-ELSE        | 进入 firing 分支          |
| RAG            | 召回相关 Runbook          |
| Agent          | 成功进行 Function Calling |
| Prometheus MCP | 返回真实监控指标          |
| Output         | 成功生成完整诊断报告      |

**特别注意：** 上述命令只是模拟发送告警，并没有实际制造 Backend 高延迟故障。如果当前 Backend 运行正常，Agent 应当根据 Prometheus 返回的真实数据，报告当前未发现高延迟证据，而不是直接认定故障存在。这恰好也可以验证 Agent 是否具备基于证据进行诊断的能力，以及是否存在幻觉。

另外，测试地址属于 `webhook-debug`，而非正式发布后的 Webhook 地址。

## 三、建立正常基线

以下命令从仓库根目录开始执行。切换到 `nginx/` 后，后续所有 Shell 命令均在该目录下运行。

```bash
cd nginx
docker compose ps
sh scripts/check.sh
sh scripts/status.sh
sh scripts/traffic.sh start
```

可在另一个终端的同一目录运行 `sh scripts/traffic.sh logs` 观察请求。持续发送业务流量约两分钟，确保两个后端都有请求样本。缺少请求时，延迟和错误率告警可能无法触发。

在 Prometheus 查询页面分别执行以下表达式。正常情况下三个采集目标的值均为 1，两个后端均已就绪。

```promql
up{project="agenticops",nginx_instance="nginx-01",job=~"nginx|mock-backend"}
```

```promql
mock_backend_ready{job="mock-backend",nginx_instance="nginx-01"}
```

## 四、首次验证：后端未就绪

此场景只改变就绪状态，便于区分服务采集正常与应用未就绪。

```bash
sh scripts/inject-fault.sh backend-01 unready 300
```

`300` 为故障持续秒数。保持流量运行，按下表逐项核对。

| 位置              | 预期结果                                                     |
| ----------------- | ------------------------------------------------------------ |
| Prometheus 指标   | backend-01 的 ready 降为 0，up 仍为 1。backend-02 保持正常   |
| Prometheus Alerts | LabBackendUnready 从 Pending 转为 Firing                     |
| Alertmanager      | 收到对应实例的告警，匹配 Nginx receiver                      |
| Dify 运行日志     | Code 输出 `alert_status=firing`，条件分支进入知识检索        |
| 知识检索和 Agent  | 检索结果包含 RB-004，工具记录中有两个后端的实际指标          |
| 诊断报告          | 定位到 backend-01，说明未就绪与采集失败的区别，列出支持结论的指标值 |

查看告警状态可用以下 PromQL。

```promql
ALERTS{alertname=~"Lab.*",alertstate=~"pending|firing"}
```

记录诊断结果后，可提前恢复故障。

```bash
sh scripts/control.sh backend-01 reset '{}'
sh scripts/status.sh
```

确认 ready 恢复为 1，告警退出 Firing。若本批事件只有恢复通知，Dify 应走「恢复或忽略」分支，输出 `event_status=resolved`，跳过知识检索和 Agent。若同批仍有有效 firing 告警，工作流会继续诊断这些告警。

## 五、对照实验：同一高延迟告警的两种原因

先执行实验 A，记录诊断报告并恢复。等两分钟统计窗口内的异常样本退出、指标恢复正常且告警解除后，再执行实验 B。

### 实验 A：应用处理缓慢

```bash
sh scripts/inject-fault.sh backend-01 slow 300
```

### 实验 B：模拟下游依赖缓慢

```bash
sh scripts/inject-fault.sh backend-01 db-slow 300
```

两个实验均可能触发 `LabHighLatency`。检查是否召回 RB-008 与 RB-010，并确认 Agent 对照了同一时间段的请求量和两类延迟。

| 证据                | slow         | db-slow      |
| ------------------- | ------------ | ------------ |
| backend-01 应用 P95 | 升高         | 通常升高     |
| backend-01 依赖 P95 | 接近基线     | 升高         |
| backend-02          | 作为正常对照 | 作为正常对照 |
| 优先排查方向        | 应用内部处理 | 下游依赖调用 |

依次查询已完成请求速率、应用 P95 和依赖 P95。两个 P95 的单位均为秒。

```promql
sum by (instance) (
  rate(mock_http_requests_total{job="mock-backend",nginx_instance="nginx-01"}[2m])
)
```

```promql
histogram_quantile(0.95,
  sum by (instance, le) (
    rate(mock_http_request_duration_seconds_bucket{job="mock-backend",nginx_instance="nginx-01"}[2m])
  )
)
```

```promql
histogram_quantile(0.95,
  sum by (instance, le) (
    rate(mock_dependency_duration_seconds_bucket{job="mock-backend",nginx_instance="nginx-01"}[2m])
  )
)
```

两个 P95 不能直接相减来计算应用自身耗时。若请求尚未完成、样本不足或返回 NaN，应在报告中注明证据不足。若诊断时故障已恢复，使用 `range_query` 回查告警发生时段。

每轮结束后执行以下命令。

```bash
sh scripts/control.sh backend-01 reset '{}'
```

## 六、其他故障场景

### 6.1 服务与采集异常

先用 `docker compose config --services` 核对服务名。下表每行是一次独立实验，停止的服务需要手动启动。

| 注入命令                             | 预期告警与 Runbook           | 关键证据                                          | 恢复命令                              |
| ------------------------------------ | ---------------------------- | ------------------------------------------------- | ------------------------------------- |
| `docker compose stop nginx`          | LabNginxScrapeFailed，RB-001 | Exporter 可采集时 nginx_up 为 0，结合入口探针复核 | `docker compose start nginx`          |
| `docker compose stop nginx-exporter` | LabTargetDown，RB-002        | Exporter 的 up 为 0，业务探针仍可能正常           | `docker compose start nginx-exporter` |
| `docker compose stop backend-01`     | LabTargetDown，RB-003        | 对比两个后端的 up 与业务探针                      | `docker compose start backend-01`     |

单独出现 `up=0` 只能说明采集失败。判断业务是否中断还需结合 `probe_success`、`probe_http_status_code` 和其他实例的状态。

### 6.2 应用错误、依赖异常与超时

| 注入命令                                                 | 预期告警或现象                            | 诊断重点                                                     |
| -------------------------------------------------------- | ----------------------------------------- | ------------------------------------------------------------ |
| `sh scripts/inject-fault.sh backend-01 intermittent 300` | LabHighErrors                             | 5xx 比例升高，依赖仍可用。对照 RB-007、RB-009                |
| `sh scripts/inject-fault.sh backend-01 db-down 300`      | LabDependencyDown，可能伴随 LabHighErrors | 依赖可用性降为 0，检查 503 是否同步增加。对照 RB-009、RB-007 |
| `sh scripts/inject-fault.sh backend-01 timeout 300`      | 可能出现 504 或高延迟                     | 对照 RB-006、RB-008，核实探针状态码与时延                    |

查询模拟依赖可用性和各实例的 5xx 比例。

```promql
mock_dependency_up{job="mock-backend",nginx_instance="nginx-01"}
```

```promql
sum by (instance) (
  rate(mock_http_requests_total{job="mock-backend",nginx_instance="nginx-01",status=~"5.."}[2m])
)
/
sum by (instance) (
  rate(mock_http_requests_total{job="mock-backend",nginx_instance="nginx-01"}[2m])
)
```

若要复现上游端口错误引起的 502，参阅 [Nginx 实验说明](../../nginx/README.md) 和 [Runbook 实验说明](../../nginx-runbooks/README.md)。改动前备份配置，结束后恢复原文件并检查配置生效。

R1 未单独匹配 HTTP 502 或 504 告警名。出现这些响应时，只有同时满足工作流支持的告警规则，才会进入诊断分支。探针状态码 0 不能当作 504。未接入日志时，网关错误的具体原因可能仍需人工确认。

## 七、未触发或诊断异常时如何定位

先确定最后一个正常环节。状态类告警可先观察 30～90 秒，延迟和错误率类可先观察 1～3 分钟。实际耗时取决于抓取周期、规则评估周期、持续时间 `for`、统计窗口及 Alertmanager 的分组等待时间。以 [指标说明](../../nginx/docs/metrics.md) 和运行中的规则为准。

| 现象                                 | 检查方法                                                     |
| ------------------------------------ | ------------------------------------------------------------ |
| 指标无变化                           | 核对注入实例、故障剩余时间、流量和 Targets。区分空结果、零值和 NaN |
| 指标异常但未 Firing                  | 在 Rules 页面执行实际规则表达式，检查阈值、请求量和持续时间  |
| 已 Firing，Alertmanager 没有告警     | 检查 Prometheus 的 Alertmanager 发现状态和通知错误           |
| Alertmanager 有告警，Dify 无运行记录 | 核对路由、静默、抑制、正式 Webhook 地址、网络和通知日志      |
| Dify 输出 ignored                    | 对照第 1 节检查原始 `alerts[].labels`，尤其是 instance、端口和聚合后丢失的标签 |
| 已进入诊断分支，未检索到手册         | 复制 Code 输出的 `rag_query` 做召回测试，核对知识库绑定、索引和阈值 |
| 有诊断文本但缺少真实指标             | 查看 Agent 工具调用参数及返回值，核对 MCP 访问的 Prometheus 实例、时间窗和标签 |
| 未收到恢复事件                       | 检查告警是否真正解除、receiver 是否启用恢复通知及分组通知时间 |

Webhook 返回 HTTP 2xx 仅表示请求被接收。验收时应能从同一条告警的实例、时间和指纹追溯到工作流运行记录，并在 Prometheus 中复核报告引用的指标。

## 八、清理与验收

先启动本轮手动停止的服务，恢复人工改过的 Nginx 配置，再清除模拟故障。

```bash
sh scripts/reset-fault.sh
sh scripts/status.sh
sh scripts/check.sh
```

保留流量至少一个完整统计窗口，确认以下各项后再停止流量。

- [ ] 两个后端均恢复就绪，入口和指标采集正常。
- [ ] 实验告警已解除，恢复通知进入正确分支。
- [ ] 诊断报告标明受影响实例、证据时间、指标值和仍需核实的事项。
- [ ] 两次高延迟实验的结论能由不同的依赖延迟证据解释。

```bash
sh scripts/traffic.sh stop
```





