# MageEdu · TalkOps Loki MCP 0.2.1

独立部署到 LLM-Foundations-Lab/loki-mcp/。使用上游 [TalkOps 发布包](https://pypi.org/project/talkops-loki-mcp-server/0.2.1/)，启动入口 loki-mcp-server。Python 3.12 + 固定依赖，无自研服务端。直接查询 Loki，不需要 Grafana Token。保留原 Prometheus MCP 9100。此包不含 Dify DSL。

## 1　迁移与配置

先解压到临时目录，保留旧 loki-mcp/ 和隐藏 .env 的备份。若旧版正在使用 9101，在旧目录运行 docker compose stop loki-mcp，或把新版 .env 的 MCP_PORT 改为 9102。不要混用两个版本的 .env。回退时在新版目录 docker compose down，再到旧目录 docker compose start loki-mcp。

| .env | 用途 |
|---|---|
| MCP_BIND_IP、MCP_PORT | 本机实际内网地址和发布端口。容器固定 8770，Dify 访问发布端口 |
| LOKI_URL | 原 LOKI_BASE 对应的地址，容器必须能访问，勿加 push、/mcp 或 API 路径。容器内 localhost 指向容器本身 |
| LAB_ENV、LAB_HOST、NGINX_INSTANCE | smoke.py 示例选择器，按 Alloy 标签调整。LAB_HOST 是 Nginx 所在主机 |

**网络边界**　仅限隔离教学网。端口发布前限制来源为 Dify 实际出口及管理机。该配置没有 MCP 入站认证，旧版 MCP_TOKEN 不生效。跨网络需另配 TLS 和认证代理。只读限制写操作，不能限制读取的服务。工具可提交任意 LogQL，标签示例不构成访问控制。请只接入合成实验日志，敏感数据须在上游隔离。勿将真实日志直接粘贴到外部系统。

## 2　启动与验收

在 loki-mcp/ 执行。Linux、Docker Compose v2，首次构建需要拉取 python:3.12-slim 并访问 PyPI。无需宿主机 Python。若 Loki 地址改变，请同步替换下方示例。

```bash
curl -fsS http://172.29.0.165:3100/ready
docker compose config -q
docker compose up -d --build
docker compose ps
docker compose logs --tail 40 loki-mcp
docker compose exec -T loki-mcp python smoke.py --list
```

健康检查只测 TCP。--list 会执行 MCP 初始化，并列出工具及输入 schema。不要用浏览器直接打开 /mcp 来判断握手成功。先在 Nginx 主机仓库的 nginx/ 运行 sh scripts/traffic.sh start，等待约 20 秒，再从 MCP 目录执行：

```bash
docker compose exec -T loki-mcp python smoke.py
```

检查近 5 分钟网关、backend-01 和 backend-02 三组日志各有样本，最后一项网关 stdout 计数为正。脚本仅显示部分响应，RPC 成功不等于日志非空。若 total_lines 为 0，先在 Grafana Explore 检查标签、流量与时钟。自己的演示流量用完后在 nginx/ 执行 sh scripts/traffic.sh stop。

## 3　连接 Dify 1.21.0

在工具页新增 HTTP MCP 服务，命名 talkops-loki，标识 talkops_loki，URL 填 http://172.29.0.165:9101/mcp 。端口改动后相应更新。确保 Dify 的实际请求出口可达该地址。刷新工具，复制原 Workflow，在 Agent 保留 Prometheus 工具，先只绑定 loki_query_range 与 loki_query_instant。配置示例见 [Dify.md](Dify.md)。原自定义工具 query_logs、query_log_metrics、get_request_logs 不能原样复用。不要同时绑定两套日志工具。

服务端只开 discovery,query，关闭写入和 Kubernetes。本地 0.2.1 实测注册 9 个工具，完整列表见 smoke.py。Compose 设置 30 行、1 小时时窗、100 MB 预估扫描量。范围查询的索引预估失败时上游可能继续执行，不能把这些参数当成所有工具的强制资源配额。建议 Agent 单次 5 至 10 行。

## 4　复测与排障

- 修改 .env 后运行 docker compose up -d。端口冲突检查旧服务，地址绑定失败检查主机 IP。Loki 无响应时检查容器到 3100 的网络。
- 可选离线逻辑测试。在 Python 3.12 虚拟环境安装 pip install -r requirements.txt 后执行 python test_local.py。启动真实 TalkOps 和本地模拟 Loki，占用回环 18770 和一个随机端口。不会查询真实业务。模拟端只验证请求链路，不解析 LogQL。
- 本次测试中，客户端 DELETE /mcp 返回 200 后，SDK 偶见 standalone SSE writer 的 ClosedResourceError。若仅出现在会话关闭后且下次握手和查询成功，可与请求期间的故障区分。若调用期间出现或反复断线，保留日志并检查长连接代理与 SDK 兼容性。
