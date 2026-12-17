# 部署

1. 例设 Web 主机为 192.168.10.21，Prometheus 主机为 192.168.10.30。仅放行采集端实际来源访问 Web 主机 TCP 9113、9201、9202。指标使用明文 HTTP，无认证。业务端口也请限定实验客户端来源。
2. 在 .env 中把 EXPORTER_BIND_IP 设为 Web 主机已有内网 IPv4。它同时控制三个采集端口。保持 .env 与 shell 变量一致，脚本直接读取该文件。修改后 docker compose up -d --build --wait。首次启动待 Docker DNS 稳定后执行检查。
3. 在 Prometheus 主机执行以下检查，按实际地址替换。

```sh
for port in 9113 9201 9202; do
  curl -fsS --max-time 6 http://192.168.10.21:$port/metrics | grep -E '^(nginx_up|mock_backend_ready) '
done
```

4. 合并 prometheus/scrape.example.yml 的两个任务至现有 scrape_configs，替换三处地址。将 nginx-rules.yml 放到 Prometheus 进程可读取的 rules 目录，主配置的 rule_files 列表追加 rules/nginx-rules.yml。容器部署需要挂载该目录。多个 Web 主机请按主机复制 static_configs 条目并区分 nginx_instance。
5. 在采集端运行 promtool check rules rules/nginx-rules.yml 和 promtool check config prometheus.yml，通过后按已有方式重载。检查 Targets 和 Rules，告警通知沿用原有 Alertmanager 路由。

Nginx 使用 stable-alpine 浮动标签，需支持开源 upstream resolve（1.27.3 或更新）和 wget。课堂发布前建议固定验证过的镜像摘要。更新配置执行 docker compose exec nginx nginx -t && docker compose exec nginx nginx -s reload。修改 Python 源码后重新构建。
