# Nginx 与 Mock Backend 自动诊断 ｜ Dify 1.17.1

基准为 iKubernetes/LLM-Foundations-Lab 提交 e1cececb，沿用 dify-workflow/vLLM-Diagnosis-Dify-1.17.1-Enhanced-v2.yml 的 DSL 0.7.0、Webhook、内联 Agent 和插件结构。仅导入 Nginx-Mock-Diagnosis-Dify-1.17.1.yml。其余文件供绑定、分流和测试使用。

## 1 · 导入与绑定

1. 在 Dify 创建知识库或复用已有 Nginx 库。仅导入 knowledge 目录的十份 Markdown，避免重复导入。用支持中文的嵌入模型，建议父子分段保留完整文档上下文。检索 LabHighLatency 应出现 RB-008 与 RB-010。
2. 从 DSL 创建独立工作流。选择知识检索节点，绑定该库并保存。dataset_ids 特意留空，沿用 top_k=5。若无法命中，检查索引状态和阈值。
3. 打开 Agent 检查 OpenAI API Compatible 提供方的 qwen3 别名，必要时改选现有支持工具调用的模型。确认已有 prometheus-mcp 连接绑定 query、range_query、list_targets、list_rules、list_alerts 五项只读工具。若实例标识不同，在 Agent 中重新选择。先单测 query，执行 up{project="agenticops",job=~"nginx|mock-backend"} 应出现三个目标。Blackbox 也带 project 标签，单按 project 过滤可能超过三条。
4. 核对归一化节点。默认 nginx_instance=nginx-01，域名 nginx.magedu.com，端口 9113、9201、9202。与仓库 File SD 一致。如果改用 IP 或增加实例，同步修改 targets 白名单、选择器和知识库。高延迟和高错误率告警可能没有 job，已做兼容。
5. 保持 Webhook 原始请求体变量 _webhook_raw。先启动调试监听，再向调试 URL 发送样例。发布后复制生产 URL。只允许可信 Alertmanager 访问，禁止将真实触发地址提交到公开仓库。

## 2 · 测试与验收

从解压目录运行。示例仅测试触发链路，不会改变业务状态，不会伪造历史时间。没有正在发生的故障时，正确结果应指出当前指标不支持告警或无法复核。

```sh
curl -i -X POST "$DIFY_TEST_WEBHOOK" -H 'Content-Type: application/json' --data-binary @tests/firing-LabHighLatency.json
```

异步 HTTP 200 仅表示收到事件。到 Dify 运行历史看 Agent 工具轨迹及结束节点 text。alert_text 保留选中的事件和查询计划，计划不等于已取证。若输入只有 resolved 或未知事件，结束节点只有 status 和 alert_text，模型调用次数应为零。逐次重新监听再发送。可在本地使用 Python 3 与 PyYAML 运行 python tests/verify.py，安装 promql-parser 后额外检查表达式。

|入口|关键验收|
|---|---|
|LabTargetDown|9113 对应 RB-002，9201/9202 对应 RB-003。区分指标不可达与服务退出|
|LabNginxScrapeFailed|RB-001/002，对照 up、nginx_up、首页和业务探测|
|LabBackendUnready|RB-004，区分未就绪与业务失败|
|LabHighErrors|RB-007/009，对照各后端状态码及依赖信号|
|LabHighLatency|RB-008/010，要求同时给出完成量、应用及依赖 P95|
|LabDependencyDown|RB-009/007，区分模拟依赖与真实数据库|

## 3 · Alertmanager 分流

将 alertmanager.merge.yml 的 route.routes 合并到 prometheus/alertmanager/conf/alertmanager.yml 现有 route 下，新增 receiver 追加到原 receivers 列表。用生产 Webhook 替换占位符。保留原默认 dify-webhook 给 vLLM，避免重复顶层键。现有配置中没有按项目分流，不能仅导入 DSL 就期待自动收到事件。核对实际挂载路径后在仓库 prometheus/ 执行：

```sh
docker compose exec alertmanager amtool check-config /etc/alertmanager/alertmanager.yml &&
docker compose kill -s SIGHUP alertmanager
```

触发后核对 receiver 为 nginx-diagnosis、触发时间与指纹，恢复后确认 resolved。需要撤回时删除新增子路由和接收器，重新检查、重载。此版本不做跨次去重，也不向外部平台主动发送报告。

## 4 · 在隔离实验中做对照

在仓库 nginx/ 执行 sh scripts/traffic.sh start，等待约两分钟。执行 sh scripts/inject-fault.sh backend-01 slow 300，观察 LabHighLatency 及同实例依赖延迟。等自动恢复并跨过完整两分钟窗口后，执行 sh scripts/inject-fault.sh backend-01 db-slow 300。两次告警名称相同，第二次依赖 P95 应同步升高。探针的 5 秒超时与代理超时接近，状态码 0 不能视作 504。恢复后执行 sh scripts/traffic.sh stop。只有教师在实验机发起演练，工作流没有任何变更工具。

## 边界

单次最多诊断前六条合规 firing，混合通知中的 resolved 仅登记，最多展示六条恢复详情。异常或未知目标按 ignored 退出。10 次工具调用是提示词预算，实际以运行轨迹为准。知识检索为空与节点连接失败不同，插件、模型、知识库连接异常可导致工作流失败。指标不能还原请求级日志或确认全部用户影响。知识库原文中的人工操作仅作参考。未配置日志查询、自动修复和额外告警规则。
