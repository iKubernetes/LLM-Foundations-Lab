# 故障实验卡

运行 sh scripts/inject-fault.sh backend-01 模式 秒数。默认 300 秒，上限 1800 秒。每次覆盖该实例的前一次配置。两台分别执行可模拟全局异常。恢复用 sh scripts/reset-fault.sh。

|模式|预期现象|优先检查|
|---|---|---|
|slow|约 1.5 秒，通常仍为 200|应用 P95|
|timeout|8 秒处理，网关 5 秒后返回 504|网关错误日志与应用 P95|
|db-slow|模拟依赖等待 7 秒，网关 504|依赖 P95 同时升高|
|db-down|依赖不可用，503|mock_dependency_up|
|500 或 503|应用固定错误|按实例区分状态码|
|intermittent|所选实例约 40% 返回 500|分实例统计，短窗口有波动|
|unready|就绪为 0，业务仍可响应|开源 Nginx 当前没有根据就绪接口摘除节点|

## 独立验证网关 502

只在本实验目录操作。将 conf.d/10-upstream.conf 中第一台的 8000 暂改为容器内未监听的 8001，保留第二台。执行以下命令并观察多次请求。

```sh
docker compose exec nginx nginx -t && docker compose exec nginx nginx -s reload
docker compose logs --tail 20 nginx
```

预期部分请求出现连接拒绝及 502，而两个应用的指标仍可采集。将 8001 改回 8000，再执行同一条检查与重载命令。手改配置没有自动过期。直接停止一个容器时，DNS 可能将其移出轮询，因此不保证持续出现 502。

## 区分采集与业务异常

分别单独执行 docker compose stop nginx-exporter 或 docker compose stop nginx，观察业务和 up、nginx_up，每次用 sh scripts/reset-fault.sh 恢复。手动停止没有计时恢复。验收时暂停流量，再运行 sh scripts/check.sh，确认两个实例都返回 200。
