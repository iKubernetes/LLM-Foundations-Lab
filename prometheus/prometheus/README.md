# 配置检测

若修改或添加了规则，请务必先检查其语法。具体方法是在 Prometheus 所在主机上执行如下命令：

```
cd prometheus/

docker compose exec prometheus \
  promtool check rules \
  /etc/prometheus/alert_rules/nginx-rules.yml \
  /etc/prometheus/alert_rules/vllm-alerts.yml
```



检查通过后重新加载配置：

```
docker compose kill -s SIGHUP prometheus
```

