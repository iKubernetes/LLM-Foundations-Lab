# MageEdu ｜ Loki 与 Grafana Alloy 采集实验

将 loki/ 放在 LLM-Foundations-Lab 根目录，与 nginx/、prometheus/ 平级。适用于 Linux Docker Compose v2。不同主机只复制所需目录。没有跨主机 Docker 网络要求。

|角色|示例地址|启动项|
|---|---|---|
|Loki 单机服务与现有 Grafana|172.29.0.165|server|
|Nginx 与两个 Mock Backend|172.29.0.133|agent 的 docker profile|
|命令行启动的 vLLM|172.29.0.165 或独立 GPU 主机|agent 的 files profile|

## 升级与范围

先解压至临时目录，保留本地配置备份。原 agent/.env 的参数迁入 agent/nginx.env，LOKI_BASE 只填写协议、主机和端口。沿用 lab-loki 与 lab-log-agent 项目名及命名卷。升级已有 Grafana 数据源时手动合并同一 uid 的 URL，cp -n 不会覆盖已有文件。修改 Alloy 配置后执行对应 up -d --force-recreate。只需 Nginx 时跳过第 3 节。

## 1 · 中央服务

假设 Loki 与仓库 vllm.magedu.com 对应主机同址。在完整 loki/ 内执行 `python3 scripts/set-address.py 172.29.0.165`，按需替换为本机内网地址。可追加第二个参数 loki.magedu.com 供客户端使用，前提是容器与主机均可解析。脚本会更新四个配置文件，分发前运行即可。绑定地址须属于本机。实验使用无认证 HTTP，先限制 TCP 3100 仅供可信采集端、Grafana 与管理员访问，勿开放公网。写入端也可能读取日志。需要多租户时加认证代理及 TLS。

在 loki/server 执行。首次启动可等约一分钟。init 一次性容器退出码 0 属正常情况。

```sh
docker compose config -q
docker compose up -d
docker compose logs --tail 30 loki
sh wait-ready.sh
```

使用 TSDB v13、本地命名卷与 7 天保留，清理由 compactor 异步完成。保留天数不限制峰值磁盘用量。不要执行 down -v，删除数据卷会丢失历史日志。

## 2 · Web 主机

先在仓库 nginx/ 下执行以下命令获取实际项目名（容器已运行）。

```sh
docker inspect -f '{{ index .Config.Labels "com.docker.compose.project" }}' "$(docker compose ps -q nginx)"
```

将输出填到 agent/nginx.env 的 COMPOSE_PROJECT_FILTER，默认假设为 nginx。过滤值为完整匹配的 RE2 正则。检查 LAB_HOST、NGINX_INSTANCE 与监控标签一致。env 文件由 Compose 解析，请勿 source。多机使用不同 host，避免共用同一 nginx_instance。若同机还要采集 vLLM 文件，将 VLLM_LOG_DIR 加到 nginx.env，用同一份环境文件同时启用两个 profile。

在 loki/agent 执行。默认匹配 Compose 服务名 nginx、nginx-exporter、backend-01、backend-02。Docker 套接字即使只读挂载也能调用高权限 API，仅在可信实验机使用。采集器不发布管理端口。

```sh
docker compose --env-file nginx.env --profile docker config -q
docker compose --env-file nginx.env --profile docker up -d
docker compose --env-file nginx.env logs --tail 30 docker-logs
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

若 vLLM 已容器化，使用 docker profile，服务名为 vllm 或 vllm-*，不要同时重复收集同一份文件。同一主机兼有容器与文件时设置一个统一的 LAB_HOST，在 agent 运行 docker compose --env-file gpu.env --profile docker --profile files up -d。此模式还能采集匹配白名单的 LiteLLM 和 SGLang。白名单按服务名选择，若同机有同名项目，收窄 gpu.env 的 COMPOSE_PROJECT_FILTER（非 Compose 容器项目名为空）。

## 4 · 接入已有 Grafana

从仓库根目录运行。先确认目标文件尚不存在，已有时合并。当前 Compose 已挂载 provisioning 目录。重启期间 Grafana 短暂不可用。

```sh
cp -n loki/integrations/loki.yaml prometheus/grafana/provisioning/datasources/loki.yaml
cd prometheus
docker compose restart grafana
```

在 Explore 选择 Loki-Lab，使用 docs/LogQL.md。保留原 Prometheus 默认数据源。stream 区分 Docker stdout 和 stderr，backend 区分两个实例。JSON 在查询阶段解析，request_id、URI、客户端地址不作为索引标签。使用合成流量，避免在日志写入密钥、真实提示词和个人信息。

## 5 · 验收与排查

在有 curl 和 Python 3 的机器进入 loki/，最近 5 分钟内每个指定来源须至少有一行日志。未启动的服务可从参数列表移除。

```sh
sh scripts/check.sh
sh scripts/verify-nginx.sh normal
# GPU 主机按需执行
LAB_CONFIG=../agent/gpu.env sh scripts/check.sh vllm
```

- ready 失败先查 IP、访问控制、init 退出码、Loki 日志与磁盘。
- Docker 无数据时查 docker compose logs docker-logs、容器服务名、Docker API 兼容性、套接字权限及 docker logs 是否有输出。未启用 traffic 时应用可能无新请求。
- 文件无数据时查目录、文件后缀和写入进程。可在 GPU 主机用 bash scripts/vllm-log.sh smoke printf 'alloy-smoke-test\n' 测试文件链路，验证后仍须核对真实 llm.log。
- 各主机同步时钟。命名卷保存读取位置，首次采集旧 Docker 日志可能超过 Loki 接受时间范围。长时间断网可能丢日志。
- 本包提供日志采集、查询和 Grafana 数据源。Prometheus MCP 不会自动获得 Loki 查询能力。接入 Dify 时需另配只读查询工具并限制返回行数、服务和时间窗。

## 6 · 课堂验收

在 loki/ 运行脚本。默认只读查询最近 5 分钟，每个目标最多取最近 500 行。normal 要求两个后端各有一条带有效耗时、相同 32 位请求 ID 和双端 HTTP 200 的记录。它验证关联能力，不能排除同时存在的失败请求。无数据先确认项目名与 stream 标签，再生成流量。脚本读取 agent/nginx.env，LAB_CONFIG 相对 scripts/ 解析。

在隔离实验环境、基线正常且持续有流量时，按 nginx/ 原实验手册注入 timeout。出现超时后运行下列第一条。清除故障后保持流量，多等两分钟直到旧错误退出窗口，再运行第二条。502 可用同名参数独立检查。stderr 平时可以为空。

```sh
SINCE=2m sh scripts/verify-nginx.sh 504
SINCE=2m sh scripts/verify-nginx.sh recovered
```

recovered 要求抽样内有效 API 记录全为 2xx 且两个后端均通过关联，仍需用 Prometheus 确认流量、Ready 与延迟恢复。脚本退出码非零表示没有通过或查询失败。文件采集按 llm、embedding、reranker 分类，其他文件仍采集并标 other。已有旧日志不会自动补标签。

[手工查询](docs/LogQL.md) · [Agent 的十个模板](docs/Agent-Queries.md)。本目录不修改应用、告警规则或 Dify DSL。查询模板供后续绑定只读工具使用。
