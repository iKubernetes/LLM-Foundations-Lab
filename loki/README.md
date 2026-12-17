# MageEdu ｜ Loki 与 Grafana Alloy 采集实验

将 loki/ 放在 LLM-Foundations-Lab 根目录，与 nginx/、prometheus/ 平级。适用于 Linux Docker Compose v2。不同主机只复制所需目录。没有跨主机 Docker 网络要求。

```mermaid
flowchart TB
    subgraph H1["Nginx 宿主机 · 172.29.0.133"]
        N["Nginx"]
        B1["Backend 01"]
        B2["Backend 02"]
        E["Nginx Exporter"]
        A1["Grafana Alloy"]
        N & B1 & B2 & E --> A1
    end

    subgraph H2["GPU / AI 服务宿主机"]
        V["vLLM"]
        EM["Embedding"]
        L["LiteLLM Proxy"]
        A2["Grafana Alloy"]
        V & EM & L --> A2
    end

    subgraph H3["可观测性平台"]
        LK["Loki · 3100"]
        P["Prometheus · 9090"]
        G["Grafana"]
        G --> LK
        G --> P
    end

    A1 -->|"HTTP Push"| LK
    A2 -->|"HTTP Push"| LK

    style LK fill:#0891b2,color:#fff
    style A1 fill:#7c3aed,color:#fff
    style A2 fill:#7c3aed,color:#fff
    style G fill:#ea580c,color:#fff
```



|角色|示例地址|启动项|
|---|---|---|
|Loki 单机服务与现有 Grafana|172.29.0.165|server|
|Nginx 与两个 Mock Backend|172.29.0.133|agent 的 docker profile|
|命令行启动的 vLLM|172.29.0.165 或独立 GPU 主机|agent 的 files profile|

下表是支持的采集对象：

| 服务             | 采集方式      | Loki service_name |
| ---------------- | ------------- | ----------------- |
| Nginx Access Log | Docker        | nginx             |
| Nginx Error Log  | Docker        | nginx             |
| Mock Backend 01  | Docker        | mock-backend      |
| Mock Backend 02  | Docker        | mock-backend      |
| Nginx Exporter   | Docker        | nginx-exporter    |
| vLLM             | 文件或 Docker | vllm              |
| Embedding        | 文件          | vllm              |
| LiteLLM Proxy    | Docker        | litellm-proxy     |
| Open WebUI       | Docker        | open-webui        |
| Prometheus MCP   | Docker        | prometheus-mcp    |
| Prometheus       | Docker        | prometheus        |
| Alertmanager     | Docker        | alertmanager      |
| Grafana          | Docker        | grafana           |



## 1 · 中央服务

假设 Loki 与仓库 vllm.magedu.com 对应主机同址。若换机器，同步修改 server/.env、agent/.env、agent/gpu.env、integrations/loki.yaml 及验收命令里的地址。绑定地址须属于本机。实验使用无认证 HTTP，先限制 TCP 3100 仅供可信采集端、Grafana 与管理员访问，勿开放公网。写入端也可能读取日志。需要多租户时加认证代理及 TLS。

在 loki/server 执行。首次启动可等约一分钟。init 一次性容器退出码 0 属正常情况。

```sh
docker compose config -q
docker compose up -d
docker compose logs --tail 30 loki
curl -fsS http://172.29.0.165:3100/ready
```

使用 TSDB v13、本地命名卷与 7 天保留，清理由 compactor 异步完成。保留天数不限制峰值磁盘用量。不要执行 down -v，删除数据卷会丢失历史日志。



## 2 · Web 主机

在 loki/agent 执行。默认匹配 Compose 服务名 nginx、nginx-exporter、backend-01、backend-02、traffic 等。Docker 套接字即使只读挂载也能调用高权限 API，仅在可信实验机使用。采集器不发布管理端口。

```sh
docker compose --profile docker up -d
docker compose logs --tail 30 docker-logs
```

等待约 20 秒后在仓库 nginx/ 目录运行 sh scripts/traffic.sh start。也可多次 curl http://127.0.0.1/api/users。首页与 /api/ 不会产生正常业务处理记录。结束演示用 sh scripts/traffic.sh stop。



## 3 · GPU 主机

仓库示例在 Conda 环境中直接运行 vllm serve。已输出到终端的历史日志无法回采。已有文件时将 agent/gpu.env 里的 VLLM_LOG_DIR 指向专用日志目录。无文件时在下次计划启动时使用包装脚本，保留原模型路径和参数。不要为采集重复启动同一模型。

以运行 vLLM 的普通用户执行，先在仓库根目录设置脚本绝对路径。若已有日志目录，先核对权限再操作。

```sh
export VLLM_WRAPPER="$PWD/loki/scripts/vllm-log.sh"
sudo install -d -m 0750 -o "$(id -un)" -g "$(id -gn)" /var/log/vllm
```

在 loki/agent 目录启动文件采集器。独立 GPU 主机只启用 files 时无需访问 Docker socket。

```sh
docker compose --env-file gpu.env --profile files up -d
docker compose --env-file gpu.env logs --tail 30 file-logs
```

切回模型所在的工作目录，在已激活的环境中按原命令启动，例如以下最小示例。把原来的显存、上下文长度、工具解析等参数一并保留。

```sh
bash "$VLLM_WRAPPER" llm vllm serve ./Qwen3.5-4B --served-model-name qwen3 --port 8000
```

Embedding 实例用另一文件名如 embedding，端口和 GPU 分配沿用原部署。脚本将 stdout/stderr 同时写终端和 llm.log，返回原进程失败状态。自定义路径时还需在模型进程侧 export VLLM_LOG_DIR。只有目录第一层 *.log 会采集。文件日志使用采集时间，首次读取旧文件可能集中显示在当前时间。可选 integrations/vllm.logrotate 需管理员按本机路径和所有者调整，copytruncate 存在微小丢行窗口。

若 vLLM 已容器化，使用 docker profile，服务名为 vllm 或 vllm-*，不要同时重复收集同一份文件。同一主机兼有容器与文件时设置一个统一的 LAB_HOST，在 agent 运行 docker compose --env-file gpu.env --profile docker --profile files up -d。此模式还能采集匹配白名单的 LiteLLM、Open WebUI、Prometheus MCP 和监控组件。白名单按服务名选择，若同机有同名项目，先在 docker.alloy 增加 Compose 项目筛选。



## 4 · 接入已有 Grafana

从仓库根目录运行。先确认目标文件尚不存在，已有时合并。当前 Compose 已挂载 provisioning 目录。重启期间 Grafana 短暂不可用。

```sh
cp -n loki/integrations/loki.yaml prometheus/grafana/provisioning/datasources/loki.yaml
cd prometheus
docker compose restart grafana
```

在 Explore 选择 Loki-Lab，使用 docs/LogQL.md。保留原 Prometheus 默认数据源。stream 区分 Docker stdout 和 stderr，backend 区分两个实例。JSON 在查询阶段解析，request_id、URI、客户端地址不作为索引标签。使用合成流量，避免在日志写入密钥、真实提示词和个人信息。



## 5 · 验收与排查

在有 curl 和 Python 3 的机器进入 loki/，最近 15 分钟内每个指定来源须至少有一行日志。未启动的服务可从参数列表移除。

```sh
LOKI_BASE=http://172.29.0.165:3100 sh scripts/check.sh nginx backend-01 backend-02 vllm
```

- ready 失败先查 IP、访问控制、init 退出码、Loki 日志与磁盘。
- Docker 无数据时查 docker compose logs docker-logs、容器服务名、Docker API 兼容性、套接字权限及 docker logs 是否有输出。未启用 traffic 时应用可能无新请求。
- 文件无数据时查目录、文件后缀和写入进程。可在 GPU 主机用 bash scripts/vllm-log.sh smoke printf 'alloy-smoke-test\n' 测试文件链路，验证后仍须核对真实 llm.log。
- 各主机同步时钟。命名卷保存读取位置，首次采集旧 Docker 日志可能超过 Loki 接受时间范围。长时间断网可能丢日志。
- 本包提供日志采集、查询和 Grafana 数据源。Prometheus MCP 不会自动获得 Loki 查询能力。接入 Dify 时需另配只读查询工具并限制返回行数、服务和时间窗。
