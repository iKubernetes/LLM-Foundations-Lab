# TalkOps Loki MCP 0.2.1

本目录负责把现有 Loki 的查询能力接入 Dify。调用路径为 Dify → TalkOps MCP → Loki。Grafana 可用于核对结果，查询过程不经过 Grafana。

## 1　迁移与配置

用到的环境变量介绍：

| .env | 用途 |
|---|---|
| MCP_BIND_IP、MCP_PORT | 本机实际内网地址和发布端口。容器固定 8770，Dify 访问发布端口 |
| LOKI_URL | 原 LOKI_BASE 对应的地址，容器必须能访问，勿加 push、/mcp 或 API 路径。容器内 localhost 指向容器本身 |
| LAB_ENV、LAB_HOST、NGINX_INSTANCE | smoke.py 示例选择器，按 Alloy 标签调整。LAB_HOST 是 Nginx 所在主机 |

该配置没有 MCP 入站认证，跨网络需另配 TLS 和认证代理。只读限制写操作，不能限制读取的服务。工具可提交任意 LogQL，标签示例不构成访问控制。请只接入合成实验日志，敏感数据须在上游隔离。勿将真实日志直接粘贴到外部系统。

## 2　启动与验收

在 loki-mcp/ 执行。Linux、Docker Compose v2，首次构建需要拉取 python:3.12-slim 并访问 PyPI。无需宿主机 Python。若 Loki 地址改变，请同步替换下方示例。

```bash
curl -fsS http://172.29.0.133:3100/ready
docker compose config -q
docker compose up -d
```

健康检查只测 TCP。--list 会执行 MCP 初始化，并列出工具及输入 schema。不要用浏览器直接打开 /mcp 来判断握手成功。先在 Nginx 主机仓库的 nginx/ 运行 sh scripts/traffic.sh start，等待约 20 秒，再从 MCP 目录执行：

```bash
docker compose exec -T loki-mcp python smoke.py
```

检查近 5 分钟网关、backend-01 和 backend-02 三组日志各有样本，最后一项网关 stdout 计数为正。脚本仅显示部分响应，RPC 成功不等于日志非空。若 total_lines 为 0，先在 Grafana Explore 检查标签、流量与时钟。自己的演示流量用完后在 nginx/ 执行 sh scripts/traffic.sh stop。

## 3　连接 Dify 1.21.0

在工具页新增 HTTP MCP 服务，命名 talkops-loki，标识 talkops_loki，URL 填 http://172.29.0.165:8770/mcp 。端口改动后相应更新。确保 Dify 的实际请求出口可达该地址。刷新工具，复制原 Workflow，在 Agent 保留 Prometheus 工具，先只绑定 loki_query_range 与 loki_query_instant。配置示例见 [Dify.md](Dify.md)。原自定义工具 query_logs、query_log_metrics、get_request_logs 不能原样复用。不要同时绑定两套日志工具。

服务端只开 discovery,query，关闭写入和 Kubernetes。本地 0.2.1 实测注册 9 个工具，完整列表见 smoke.py。Compose 设置 30 行、1 小时时窗、100 MB 预估扫描量。范围查询的索引预估失败时上游可能继续执行，不能把这些参数当成所有工具的强制资源配额。建议 Agent 单次 5 至 10 行。
