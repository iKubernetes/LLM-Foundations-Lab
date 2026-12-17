# 马哥教育 · Nginx AgenticOps 实验 V1.1

一台 Web 主机运行本目录，另一台主机运行已有的 Prometheus。无需共享 Docker 网络。双后端基于同一份源码构建。首次运行需要现代 Docker Compose v2、curl、可用镜像仓库和 PyPI。仅在隔离实验环境使用。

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

在途请求仍可能延迟完成。脚本重启已停止的核心服务并清除两实例内存状态，不回滚手改配置。清理整个实验用 docker compose --profile traffic down。

- [部署与跨机接入](docs/deployment.md)
- [架构与接口](docs/architecture.md)
- [指标与告警](docs/metrics.md)
- [故障实验](docs/fault-scenarios.md)
