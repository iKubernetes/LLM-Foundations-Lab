# 观察顺序

1. up{project="agenticops"} 表示采集链路。nginx_up 反映状态页读取结果，业务 504 时它仍可能为 1。
2. mock_backend_ready 表示就绪状态。mock_dependency_up 表示模拟依赖可用性。mock_http_inprogress_requests 表示在途请求。
3. 以下 PromQL 分别观察实例请求速率、应用 P95 和依赖 P95。

```promql
sum by(instance,status)(rate(mock_http_requests_total[2m]))

histogram_quantile(0.95,sum by(instance,le)(rate(mock_http_request_duration_seconds_bucket[2m])))

histogram_quantile(0.95,sum by(instance,le)(rate(mock_dependency_duration_seconds_bucket[2m])))
```

六条规则覆盖采集失败、状态页异常、未就绪、依赖异常、应用 P95 大于 1 秒和应用 5xx 比例大于 10%。规则每 15 秒评估，持续 30 秒触发，速率使用 2 分钟窗口。恢复后窗口仍可能保留异常样本。

后端只统计已完成业务请求。网关在 5 秒后超时，应用仍可能在 8 秒后记为 200。网关真实 502/504 需要查看访问日志 status、upstream_status、upstream_addr、upstream_response_time 及错误日志。包内未部署 Loki 或日志告警。
