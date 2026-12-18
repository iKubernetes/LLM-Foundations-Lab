# 配置测试命令

修改配置，并核对实际挂载路径后在仓库 prometheus/ 执行：

```sh
docker compose exec alertmanager amtool check-config /etc/alertmanager/alertmanager.yml &&
docker compose kill -s SIGHUP alertmanager
```

