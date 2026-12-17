# 请求链路

- nginx 同时加入项目内 backend 与 monitoring 网络，Exporter 只加入 monitoring。8080 不发布到宿主机，在项目内可达。两个后端和可选流量容器使用 backend 网络。
- 80 的 / 是静态首页，/healthz 检查 Nginx，/readyz 检查首页存在，/backend-health 只探测轮询选中的一个后端存活接口。/api/users、/api/products、/api/orders 由双后端轮询处理。关闭重试及被动摘除，Docker DNS 动态解析，缓存约 5 秒。
- 8000 为容器内业务接口。/readyz 由模拟状态控制。/delay/2、/status/500 等仅容器直连可用，例如 docker compose exec nginx wget -qO- http://backend-01:8000/delay/2 。业务入口不代理管理路径。
- 每个后端单进程，9101 输出 Prometheus 指标。9000 仅容器内回环可达，GET /admin/state 查询，POST /admin/state 整体替换，POST /admin/reset 重置。用 sh scripts/control.sh backend-01 state '{"delay_ms":200,"error_rate":0.2,"ttl":120}' 组合实验。状态按单调时钟过期，重建后丢失。管理接口只供教师使用。
- 流量容器固定访问本项目业务路径，4 个串行循环各最多每秒 1 次，慢请求会降低实际 QPS。访问日志以 JSON 写入 stdout，错误写到 stderr。按 request_id 关联后端记录。Docker 日志每个容器最多 5 个 20 MB 文件。
