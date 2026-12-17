# 马哥教育 · Nginx AgenticOps 实验

本示例提供 Nginx 反向代理 + Mock Backend + 可观测性基础环境，其中的MySQL和Redis仅为示例组件，并不真正存在。

```mermaid
flowchart LR
    C["客户端"] --> N["Nginx"] --> U["Upstream"]

    U --> B1["Backend 01"] & B2["Backend 02"] & B3["Backend 03"]

    B1 & B2 --> DB[("MySQL")]
    B3 --> R[("Redis")]

    style N fill:#2563eb,color:#fff
    style U fill:#7c3aed,color:#fff
    style B1 fill:#059669,color:#fff
    style B2 fill:#059669,color:#fff
    style B3 fill:#059669,color:#fff
```

## 环境介绍

真实生产环境中，Nginx 经常承担反向代理、负载均衡、API 网关等职责。用户访问业务系统出现异常时，故障可能发生在整个请求链路的任意一个环节。

例如，Nginx 返回了大量 502，可能的原因包括：
- Backend 进程异常退出。
- Backend 监听端口配置错误。
- Backend 主动关闭连接。
- Nginx Upstream 配置错误。
- Nginx 与 Backend 之间网络异常。

而 Nginx 返回大量 504，可能的原因包括：
- Backend 处理请求过慢。
- Backend 依赖的数据库响应缓慢。
- Backend 依赖的外部 API 超时。
- Nginx 配置的代理超时时间过短。

这些场景中，Nginx 自身完全有可能处于正常运行状态。这恰好是 AgenticOps 最值得训练的能力之一，即从故障现象出发，沿着服务依赖关系收集证据，逐步定位故障根因。下面是部署架构。

```mermaid
flowchart TB
    T["持续流量生成器"]
    U["业务客户端"]

    subgraph HOST["Nginx 主机"]
        N["Nginx · 80"]
        B1["Mock Backend 01"]
        B2["Mock Backend 02"]
        E["Nginx Exporter"]
        N --> B1
        N --> B2
        E -->|"8080"| N
    end

    subgraph MON["独立监控主机"]
        P["Prometheus"]
        G["Grafana"]
        A["Alertmanager"]
        G --> P
        P --> A
    end

    T --> N
    U --> N
    P -->|"9113"| E
    P -->|"9201"| B1
    P -->|"9202"| B2

    style N fill:#2563eb,color:#fff
    style B1 fill:#059669,color:#fff
    style B2 fill:#059669,color:#fff
    style P fill:#ea580c,color:#fff
```

第一阶段，我们会使用两个 Backend 实例。

| 组件           | 数量 | 作用                   |
| -------------- | ---- | ---------------------- |
| Nginx          | 1    | 反向代理、负载均衡     |
| Nginx Exporter | 1    | Nginx 基础指标采集     |
| Mock Backend   | 2    | 模拟业务服务及上游故障 |

两个实例已经能够覆盖很多单实例无法演示的场景。

- 负载均衡。
- 单节点异常。
- 部分请求失败。
- 单节点响应缓慢。
- 全部节点不可用。
- 上游重试。
- 故障节点被动摘除与恢复。
- 不同实例的响应时间差异。



## 快速开始

解压后进入 nginx 目录，保留隐藏文件 .env。默认 80 对所有接口发布，三个指标端口仅绑定回环。跨主机配置见 docs/deployment.md。与旧版并存时，请隔离项目名、目录和宿主端口，避免覆盖已有配置。

```sh
docker compose config -q
docker compose up -d --build --wait
docker compose exec nginx nginx -t
sh scripts/check.sh
sh scripts/traffic.sh start
sh scripts/status.sh
```

等基线稳定约 2 分钟，再运行一次实验。下面将 01 实例延迟增加 8 秒，持续 300 秒。观察多次请求中的 200 和 504，02 仍正常。新建终端可运行 sh scripts/traffic.sh logs。

```sh
sh scripts/inject-fault.sh backend-01 timeout 300
docker compose logs -f --tail 20 nginx
# Ctrl+C 退出跟踪后手动恢复
sh scripts/reset-fault.sh
sh scripts/traffic.sh stop
sh scripts/check.sh
```

故障模拟：

| 故障类型       | 模式参数       | 预期现象        |
| -------------- | -------------- | --------------- |
| 响应缓慢       | `slow`         | 延迟约1.5秒     |
| 上游超时       | `timeout`      | HTTP 504        |
| 应用内部错误   | `500`          | HTTP 500        |
| 服务不可用     | `503`          | HTTP 503        |
| 间歇性错误     | `intermittent` | 实例约40%错误率 |
| 模拟数据库缓慢 | `db-slow`      | HTTP 504        |
| 模拟依赖异常   | `db-down`      | HTTP 503        |
| 实例未就绪     | `unready`      | Readiness 异常  |

在途请求仍可能延迟完成。脚本重启已停止的核心服务并清除两实例内存状态，不回滚手改配置。清理整个实验用 docker compose --profile traffic down。

- [部署与跨机接入](docs/deployment.md)
- [架构与接口](docs/architecture.md)
- [指标与告警](docs/metrics.md)
- [故障实验](docs/fault-scenarios.md)

