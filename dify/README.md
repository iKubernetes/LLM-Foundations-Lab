# Dify进阶实践



## 安装部署

对于 **Dify v1.21.0 的私有化部署**，若目标是快速构建一个用于 RAG、Workflow、Agent 和 AgenticOps 的实验环境，最简单的方式是使用官方提供的 **Docker Compose +** `.env` **配置文件**，而不必手动部署各个基础组件。

整个初始化过程可以分为六个阶段：

<img src="./images/dify_deployment_stages.svg" alt="dify_deployment_stages" style="zoom:20%;" />

其中，PostgreSQL、Redis、向量数据库、API Server、Worker、Web、Plugin Daemon、Sandbox 等组件，原则上都由官方 Compose 文件统一编排，不需要逐个手动安装。

### **1. v1.21 版需要特别注意的变化**

Dify v1.21.0 引入了新的 Agent 相关能力。相较于之前的 v1.17.1，初始化配置方面有一些值得注意的变化。下面是官方当前的部署文档中提到的重要变动：

- Docker Compose 版本要求为 **v2.35.0 或更高版本**。
- `.env.example` 采用了更加精简的配置方式。
- 大量默认配置被拆分至 `docker/envs/` 目录中。
- 需要为 Agent Local Sandbox 生成一个认证 Token。
- 默认使用 PostgreSQL、Redis 和 Weaviate。
- 增加了一次性的 `init_permissions` 初始化服务。

因此，不宜直接照搬旧版本 Dify 的初始化配置文件。



### **2. 部署环境准备**

#### **2.1 硬件及软件要求**

| 资源           | 最低要求     | 教学实验环境建议 |
| -------------- | ------------ | ---------------- |
| CPU            | 2 Core       | 4～8 Core        |
| 内存           | 4 GiB        | 8～16 GiB        |
| 磁盘           | 视数据量而定 | 50～100 GB SSD   |
| GPU            | 不需要       | 不需要           |
| 操作系统       | 支持 Docker  | Ubuntu 24.04 LTS |
| Docker Engine  | 正常运行     | 较新的稳定版本   |
| Docker Compose | v2.35.0+     | v2.35.0+         |
| OpenSSL        | 需要         | 系统自带         |
| Git            | 用于获取源码 | 系统自带         |

Dify 本身是 AI 应用开发及运行平台，不负责大模型的底层推理计算。因此，Dify 所在主机不需要 GPU，可以通过网络访问独立部署的 vLLM、SGLang 或 LiteLLM-Proxy 服务。

#### **2.2 检查基础环境**

```
docker version
docker compose version
openssl version
git --version
```

特别注意 Docker Compose 的版本，低于 v2.35.0 时，应先升级。

### **3. 获取指定版本的部署文件**

#### **3.1 克隆 Dify 1.21.0**

官方 Git Tag 的名称为 `1.21.0`，而不是 `v1.21.0`。

```
git clone --depth 1 --branch 1.21.0 \
  https://github.com/langgenius/dify.git

cd dify/docker/
```

#### **3.2 查看目录结构**

新版本中，与部署配置相关的主要目录结构如下（简化展示）：

```
dify/docker/
├── .env.example
├── docker-compose.yaml
├── docker-compose-template.yaml
├── envs/
│   ├── core-services/
│   ├── databases/
│   ├── vectorstores/
│   ├── infrastructure/
│   └── security.env.example
├── nginx/
├── ssrf_proxy/
├── volumes/
└── README.md
```

其中，`envs/` 是新版本中需要重点关注的目录。

| 配置文件或目录              | 功能                                     |
| --------------------------- | ---------------------------------------- |
| `.env.example`              | 最小初始化配置模板                       |
| `.env`                      | 全局部署配置及显式覆盖配置               |
| `docker-compose.yaml`       | 容器服务编排                             |
| `envs/core-services/`       | API、Worker、Web、Plugin、Sandbox 等配置 |
| `envs/databases/`           | PostgreSQL、MySQL、Redis 等配置          |
| `envs/vectorstores/`        | 各类向量数据库配置                       |
| `envs/infrastructure/`      | Nginx、代理等基础设施配置                |
| `envs/security.env.example` | 安全配置模板                             |
| `volumes/`                  | 持久化数据                               |

> **提示：**不建议仅从官方仓库下载 `docker-compose.yaml` 一个文件来完成部署。新版本的 Compose 文件依赖于多个目录中的配置文件。

### **4. 初始化配置**

#### **4.1 创建** `.env` **文件**

```
cp .env.example .env
```

Dify 1.21.0 官方提供的 `.env.example` 中，真正需要关注的核心配置只有两项：

```
COMPOSE_PROFILES=weaviate,postgresql,collaboration

DIFY_AGENT_LOCAL_SANDBOX_AUTH_TOKEN=
```

这一点已经与官方 `1.21.0` Tag 对应的配置文件核对确认。

#### **4.2 生成 Agent Local Sandbox Token**

```
openssl rand -hex 32
```

将生成的随机字符串填入 `.env` 文件中的：

```
DIFY_AGENT_LOCAL_SANDBOX_AUTH_TOKEN=生成的随机字符串
```

也可以直接通过 Shell 命令自动完成：

```
sed -i \
  "s/^DIFY_AGENT_LOCAL_SANDBOX_AUTH_TOKEN=.*/DIFY_AGENT_LOCAL_SANDBOX_AUTH_TOKEN=$(openssl rand -hex 32)/" \
  .env

chmod 600 .env
```

这个 Token 用于 Agent Backend 与 Local Sandbox 之间的身份认证。

#### **4.3 理解 COMPOSE_PROFILES**

```
COMPOSE_PROFILES=weaviate,postgresql,collaboration
```

| Profile         | 功能                               |
| --------------- | ---------------------------------- |
| `weaviate`      | 启用内置 Weaviate 向量数据库       |
| `postgresql`    | 启用内置 PostgreSQL 数据库         |
| `collaboration` | 启用工作流协作相关的 WebSocket API |

对于初次部署，保留默认值即可。如果希望使用 Qdrant 替代 Weaviate，则可以配置：

```
VECTOR_STORE=qdrant
COMPOSE_PROFILES=qdrant,postgresql,collaboration
```

新部署时，不需要再逐一配置内置 Qdrant 的连接参数，Compose 会加载相应的默认配置。

#### **4.4 按需修改对外服务端口**

考虑到 AgenticOps 实验环境中可能已经存在独立的 Nginx 服务，建议将 Dify 的对外访问端口设置为 `8080`，避免与已有的 HTTP 服务产生端口冲突。这需要在 `.env` 中追加如下配置：

```
EXPOSE_NGINX_PORT=8080
EXPOSE_NGINX_SSL_PORT=8443
```

#### **4.5 最小可用的** `.env` **配置**

```yaml
COMPOSE_PROFILES=weaviate,postgresql,collaboration
DIFY_AGENT_LOCAL_SANDBOX_AUTH_TOKEN=<YOUR_RANDOM_TOKEN>

EXPOSE_NGINX_PORT=8080
EXPOSE_NGINX_SSL_PORT=8443
```

### **5. 启动 Dify**

#### **5.1 检查配置**

```
docker compose config --quiet
```

如果没有任何报错信息，则说明 Compose 配置通过了语法及模型校验。

#### **5.2 下载镜像**

```
docker compose pull
```

该步骤不是必须的，提前执行主要是为了将镜像下载和服务启动两个过程分开，方便排查问题。

#### **5.3 启动所有服务**

```
docker compose up -d
```

#### **5.4 查看服务状态**

```
docker compose ps -a
```

重点关注以下服务：

| 服务               | 核心职责               | 预期状态          |
| ------------------ | ---------------------- | ----------------- |
| `init_permissions` | 初始化存储目录权限     | Exited (0)        |
| `nginx`            | 统一访问入口           | Running           |
| `web`              | Web UI                 | Running           |
| `api`              | 核心 API 服务          | Running / Healthy |
| `api_websocket`    | 工作流协作             | Running           |
| `worker`           | 异步任务处理           | Running           |
| `worker_beat`      | 周期性任务调度         | Running           |
| `db_postgres`      | 关系型数据库           | Running / Healthy |
| `redis`            | 缓存及任务队列         | Running           |
| `weaviate`         | 向量数据存储           | Running           |
| `plugin_daemon`    | 插件管理与执行         | Running           |
| `sandbox`          | Workflow 代码执行环境  | Running / Healthy |
| `agent_backend`    | Agent 后端服务         | Running           |
| `local_sandbox`    | Agent 本地隔离执行环境 | Running           |
| `ssrf_proxy`       | 网络访问代理           | Running           |

上述为主要服务，并非完整容器清单。

特别注意，`init_permissions` 是一次性初始化容器，正常退出并不代表服务出现故障。

#### **5.5 Dify 部署后的整体架构**

下面是逻辑架构简图，仅展示主要组件及典型交互关系，并非完整的容器网络拓扑。

<img src="./images/dify_deployment_arch.svg" alt="dify_deployment_arch" style="zoom:33%;" />

### **6. 初始化 Dify 平台**

#### **6.1 初始化管理员账户**

在浏览器中访问：

```
http://<DIFY_HOST_IP>:8080/install
```

如果没有修改默认端口，则访问：

```
http://<DIFY_HOST_IP>/install
```

根据页面提示填写管理员邮箱、用户名和密码，完成账户创建。随后访问：

```
http://<DIFY_HOST_IP>:8080/
```

而后即可登录到 Dify 管理控制台。

#### **6.2 配置模型供应商**

Dify 平台可以在没有配置任何模型的情况下启动，但要真正运行 AI 应用，还需要配置模型供应商。

针对现有的 AgenticOps 教学实验环境，建议采用以下模型组合：

| 模型类型       | 推荐模型                                          | 用途                     |
| -------------- | ------------------------------------------------- | ------------------------ |
| LLM            | Qwen3.5-4B / Qwen3.5-9B / Qwen3.8-27B / Qwen4-35B | 告警分析、推理、故障归纳 |
| Text Embedding | Qwen3-Embedding                                   | Runbook 向量化及检索     |
| Rerank         | 可选                                              | 提升知识库检索准确率     |

在 Dify 中进入：

```
设置
  └── 模型供应商
        └── 安装 OpenAI-API-compatible 插件
              └── 添加模型
```

以 LiteLLM-Proxy 作为统一模型访问入口为例：

| 配置项           | 示例值                              |
| ---------------- | ----------------------------------- |
| Model Type       | LLM                                 |
| Model Name       | Qwen3.5-4B                          |
| API Endpoint URL | `http://litellm.magedu.com:4000/v1` |
| API Key          | 实际配置的 API Key                  |
| Function Calling | 根据模型及推理服务的实际能力设置    |

Embedding 模型也可以通过相同方式接入，前提是 LiteLLM-Proxy 已经配置对应的模型路由。

**注意：不要直接使用** `127.0.0.1` **作为外部模型服务地址。** 在容器环境中，它通常指向发起请求的容器自身，而非 Docker 宿主机。

### **7. 新版本配置文件的管理方式**

Dify 1.21.0 引入了模块化的的配置管理方式，它适用于加载根 .env 的服务；部分基础设施服务仅通过显式变量映射接收根配置。原则上，我们不需要直接修改官方的 `.defaults` 文件。需要自定义配置时，可以直接创建对应的 `.env` 文件。例如，需要修改 Nginx 的文件上传大小限制：

```
cp envs/infrastructure/nginx.defaults \
   envs/infrastructure/nginx.env
```

编辑：

```
NGINX_CLIENT_MAX_BODY_SIZE=200M
```

应用配置：

```
docker compose up -d
```

常见配置项的推荐存放位置如下：

| 配置需求               | 推荐配置文件                        |
| ---------------------- | ----------------------------------- |
| 对外暴露端口           | `.env`                              |
| Agent Sandbox Token    | `.env`                              |
| 数据库类型选择         | `.env`                              |
| 向量数据库类型选择     | `.env`                              |
| 公共访问 URL           | `envs/core-services/urls.env`       |
| API 进程配置           | `envs/core-services/api.env`        |
| Worker 并发配置        | `envs/core-services/worker.env`     |
| API 和 Worker 共享配置 | `envs/core-services/api-worker.env` |
| Nginx 上传限制         | `envs/infrastructure/nginx.env`     |
| PostgreSQL 配置        | `envs/databases/db-postgres.env`    |
| Redis 配置             | `envs/databases/redis.env`          |

配置文件修改完成后，应执行 `docker compose up -d`，而不是简单地执行 `docker compose restart`。后者不会重新加载环境变量配置。



### **8. 正式使用前的安全配置**

前面给出的最小配置适用于隔离的教学实验环境。如果要长期使用，或者提供给多个用户访问，还需要调整默认安全配置。

| 配置项                                | 作用                     |
| ------------------------------------- | ------------------------ |
| `SECRET_KEY`                          | 应用加密相关密钥         |
| `DB_PASSWORD`                         | 数据库认证密码           |
| `REDIS_PASSWORD`                      | Redis 认证密码           |
| `PLUGIN_DAEMON_KEY`                   | Plugin Daemon 认证密钥   |
| `PLUGIN_DIFY_INNER_API_KEY`           | 插件与内部 API 通信认证  |
| `SANDBOX_API_KEY`                     | Code Sandbox 认证密钥    |
| `CODE_EXECUTION_API_KEY`              | 代码执行服务认证密钥     |
| `DIFY_AGENT_LOCAL_SANDBOX_AUTH_TOKEN` | Agent Local Sandbox 认证 |

需要特别注意，`SANDBOX_API_KEY` 和 `CODE_EXECUTION_API_KEY` 必须保持一致。数据库及 Redis 的服务端密码与客户端连接密码也需要保持一致。

可以参考官方安全配置模板：

```
cat envs/security.env.example
```

同时建议配置 HTTPS、访问控制、数据备份及合理的网络隔离，不要直接将使用默认凭据的实验环境暴露到公网。

### **9. 常用管理及故障排查命令**

| 操作               | 命令                                   |
| ------------------ | -------------------------------------- |
| 启动服务           | `docker compose up -d`                 |
| 停止服务           | `docker compose stop`                  |
| 恢复已停止服务     | `docker compose start`                 |
| 删除容器及默认网络 | `docker compose down`                  |
| 查看所有容器状态   | `docker compose ps -a`                 |
| 查看镜像           | `docker compose images`                |
| 查看资源使用量     | `docker compose stats`                 |
| 查看 API 日志      | `docker compose logs -f api`           |
| 查看 Worker 日志   | `docker compose logs -f worker`        |
| 查看插件日志       | `docker compose logs -f plugin_daemon` |
| 查看 Agent 日志    | `docker compose logs -f agent_backend` |
| 校验配置           | `docker compose config --quiet`        |
| 应用新配置         | `docker compose up -d`                 |

### **10. 最简部署命令汇总**

如果只是希望快速启动 Dify 1.21.0，那么前面的大部分内容都可以简化为下面这组命令。

```
# 1. 获取指定版本
git clone --depth 1 --branch 1.21.0 \
  https://github.com/langgenius/dify.git

cd dify/docker/

# 2. 初始化配置
cp .env.example .env

# 3. 自动生成 Agent Sandbox Token
sed -i \
  "s/^DIFY_AGENT_LOCAL_SANDBOX_AUTH_TOKEN=.*/DIFY_AGENT_LOCAL_SANDBOX_AUTH_TOKEN=$(openssl rand -hex 32)/" \
  .env

chmod 600 .env

# 4. 修改服务端口（可选）
cat >> .env <<'EOF'

EXPOSE_NGINX_PORT=8080
EXPOSE_NGINX_SSL_PORT=8443
EOF

# 5. 校验配置
docker compose config --quiet

# 6. 下载镜像
docker compose pull

# 7. 启动服务
docker compose up -d

# 8. 检查服务
docker compose ps -a
```

随后，在浏览器中完成管理员初始化、模型供应商配置即可。

**最终结论：** Dify 1.21.0 的初始化相比旧版本更加简单。在采用默认组件的情况下，启动前唯一必须手动生成并填写的配置项是 `DIFY_AGENT_LOCAL_SANDBOX_AUTH_TOKEN`。其余配置均可以使用官方默认值。

以上部署方法已经与官方 `1.21.0` Tag 下的部署文档及配置模板核对，但未实际启动容器进行运行测试。示例采用全新安装、内置数据库、Weaviate 和 HTTP 8080 端口，不涉及旧版本的数据迁移。

官方参考资料：

- [Dify 1.21.0 Release](https://github.com/langgenius/dify/releases/tag/1.21.0?utm_source=chatgpt.com)
- [Dify 1.21.0 Docker 部署文档](https://github.com/langgenius/dify/blob/1.21.0/docker/README.md?utm_source=chatgpt.com)
- [Dify 1.21.0 初始化配置模板](https://github.com/langgenius/dify/blob/1.21.0/docker/.env.example?utm_source=chatgpt.com)

## 接入MCP Server并开放Trigger

针对 **Dify 1.21.0**，AgenticOps实践架构依赖于两种需求，它们分别涉及两种不同的网络配置：一个是 Dify 向外访问 MCP Server，另一个是外部系统向 Dify 发送 Webhook 请求。相关的核心环境变量如下：

| 配置需求                           | 环境变量                           |
| ---------------------------------- | ---------------------------------- |
| 允许访问内网 MCP Server 的 IP 地址 | `SSRF_PROXY_ALLOW_PRIVATE_IPS`     |
| 允许访问内网 MCP Server 的域名     | `SSRF_PROXY_ALLOW_PRIVATE_DOMAINS` |
| 设置 Workflow Trigger 的接入地址   | `TRIGGER_URL`                      |

不需要关闭整个 SSRF 防护机制，只需要将可信的 MCP Server 加入允许访问的地址列表。

### **1. 配置 Dify 允许访问本地 MCP Server**

Dify 的内置 MCP 客户端访问外部 MCP Server 时，会经过 SSRF Proxy（Squid）。默认情况下，该代理会限制对私有网络地址的访问。

#### **1.1 修改** `.env` **文件**

对于 Dify 1.21.0，最简单的配置方式是在 `docker/.env` 文件中追加以下配置。假设 Prometheus MCP Server 所在主机的 IP 地址为 `192.168.1.100`：

```
SSRF_PROXY_ALLOW_PRIVATE_IPS=192.168.1.100/32
```

如果有多个内部 MCP Server，可以使用逗号分隔：

```
SSRF_PROXY_ALLOW_PRIVATE_IPS=192.168.1.100/32,192.168.1.101/32
```

如果使用内部 DNS 域名访问 MCP Server，则可以配置：

```
SSRF_PROXY_ALLOW_PRIVATE_DOMAINS=prometheus-mcp.example.internal
```

两个环境变量可以同时使用。在 Dify 1.21.0 中，这两个变量的默认定义位于：

```
docker/envs/infrastructure/ssrf-proxy.defaults
```

也可以检查其原始定义：

```
grep SSRF_PROXY_ALLOW_PRIVATE \
    envs/infrastructure/ssrf-proxy.defaults
```

其默认值均为空。官方配置支持逗号分隔的 IP/CIDR 和域名后缀列表。

> 注意：建议仅允许实际需要访问的 MCP Server 地址，而不是整个私有网络地址段。

#### **1.2 重新创建容器**

```
docker compose up -d
```

检查 SSRF Proxy 容器中的环境变量是否已经生效：

```
docker compose exec ssrf_proxy \
    printenv SSRF_PROXY_ALLOW_PRIVATE_IPS
```

预期输出：

```
192.168.1.100/32
```

查看代理服务日志：

```
docker compose logs -f ssrf_proxy
```

#### **1.3 在 Dify 中添加 MCP Server**

进入 Dify 管理控制台：

```
工具
  └── MCP
        └── 添加 MCP 服务（HTTP）
```

填写相应的服务地址，例如：

```
http://192.168.1.100:9100/mcp
```

或者，对于采用 SSE Transport 的 MCP Server：

```
http://192.168.1.100:9100/sse
```

具体使用哪个路径，取决于 MCP Server 实际提供的 Transport 和 Endpoint。即使 MCP Server 和 Dify 部署于同一台物理主机，也不要直接使用 `127.0.0.1`，因为在容器内部，它通常指向容器自身。

另外，Dify 1.21.0 新增的 Agent Local Sandbox 使用独立的 `agent_ssrf_proxy`，与普通 Workflow 的 MCP 工具访问机制并不完全相同。上述配置主要针对常规 Workflow、MCP 工具及 HTTP Request 节点。



### **2. 配置 Workflow Trigger 的接入地址**

#### **2.1 核心环境变量**

```
TRIGGER_URL=http://192.168.1.100:8080
```

该变量用于指定外部系统访问 Dify Trigger 的基础 URL。

Dify 1.21.0 中，该环境变量的默认定义位于：

```
docker/envs/core-services/api-worker.defaults
```

默认配置为：

```
TRIGGER_URL=${TRIGGER_URL-http://localhost}
```

因此，如果没有显式修改，Dify 生成的 Webhook Trigger URL 可能会以 `http://localhost` 开头。



#### **2.2 修改** `.env` **文件**

假设 Dify 的宿主机地址为 `192.168.1.100`，对外暴露端口为 `8080`，则在 `docker/.env` 文件中设置：

```
EXPOSE_NGINX_PORT=8080

TRIGGER_URL=http://192.168.1.100:8080
```

如果使用独立的反向代理和域名，则配置为：

```
TRIGGER_URL=https://dify.example.com
```

**TRIGGER****_****URL 只需要配置基础 URL，不需要添加** `/v1`**、**`/api` **或** `/triggers/webhook` **等路径。**

Dify 会自动拼接对应的 Trigger 路径和 ID。

Dify Docs



#### **2.3 应用配置**

```
docker compose up -d
```

验证环境变量：

```
docker compose exec api printenv TRIGGER_URL

docker compose exec worker printenv TRIGGER_URL
```

#### **2.4 创建 Webhook Trigger**

在 Workflow 中添加 Webhook Trigger 节点，选择 `POST` 请求方法，完成配置并发布工作流。

此时，Dify 生成的 Webhook URL 格式如下：

```
http://192.168.1.100:8080/triggers/webhook/<trigger_id>
```

将这个完整 URL 配置到 AlertManager 的 `webhook_configs` 中即可。

### **3. 几个容易混淆的 URL 环境变量**

| 环境变量                | 功能                       | 本次是否需要 |
| ----------------------- | -------------------------- | ------------ |
| `TRIGGER_URL`           | Workflow Trigger 接入地址  | **需要**     |
| `SERVICE_API_URL`       | 应用 Service API 基础地址  | 可选         |
| `CONSOLE_API_URL`       | 管理控制台 API 地址        | 可选         |
| `CONSOLE_WEB_URL`       | 管理控制台 Web 地址        | 可选         |
| `APP_API_URL`           | 已发布 Web App 的 API 地址 | 可选         |
| `APP_WEB_URL`           | 已发布 Web App 的访问地址  | 可选         |
| `FILES_URL`             | 文件预览及访问地址         | 按需         |
| `ENDPOINT_URL_TEMPLATE` | 插件 Endpoint 地址模板     | 本次不需要   |

特别需要区分 `TRIGGER_URL` 和 `ENDPOINT_URL_TEMPLATE`，后者不是普通 Workflow Webhook Trigger 的配置项。

### **4. 针对 AgenticOps 实验环境的完整配置示例**

结合目前基于 Nginx、Mock Backend、vLLM、Prometheus、AlertManager 和 Prometheus MCP Server 构建的 AgenticOps 环境，可以采用如下配置。两个配置分别解决告警的入站触发和诊断工具的出站访问问题。

<img src="./images/agenticops.svg" alt="agenticops" style="zoom:33%;" />

假设部署环境如下：

| 服务                  | 地址                |
| --------------------- | ------------------- |
| Dify                  | `172.29.0.165:80`   |
| Prometheus MCP Server | `172.29.0.133:9100` |
| Prometheus            | `172.29.0.133:9090` |
| AlertManager          | `172.29.0.133:9093` |
| LiteLLM-Proxy         | `172.29.0.133:4000` |

在现有 `docker/.env` 中追加：

```
# =========================================
# Dify 服务暴露端口
# =========================================
EXPOSE_NGINX_PORT=80
EXPOSE_NGINX_SSL_PORT=443

# =========================================
# Workflow Webhook Trigger
# =========================================
TRIGGER_URL=http://172.29.0.165

# =========================================
# SSRF Proxy - Trusted Private Endpoints
# =========================================
SSRF_PROXY_ALLOW_PRIVATE_IPS=172.29.0.133/32

# =========================================
# Service API（可选）
# =========================================
SERVICE_API_URL=http://172.29.0.165
```

以上地址为示例地址，实践时需要替换为实际部署地址。

### **5. 总结**

如果只是解决目前提出的两个问题，那么最少只需要在 `docker/.env` 中追加两个环境变量：

```
SSRF_PROXY_ALLOW_PRIVATE_IPS=172.29.0.133/32
TRIGGER_URL=http://172.29.0.165
```

然后执行：

```
docker compose up -d
```

不需要修改 `docker-compose.yaml`，也不需要直接修改 Squid 的配置模板。

对应的官方版本配置文件如下：

- [ssrf-proxy.defaults](https://github.com/langgenius/dify/blob/1.21.0/docker/envs/infrastructure/ssrf-proxy.defaults?utm_source=chatgpt.com)
- [api-worker.defaults](https://github.com/langgenius/dify/blob/1.21.0/docker/envs/core-services/api-worker.defaults?utm_source=chatgpt.com)
- [docker-compose.yaml](https://github.com/langgenius/dify/blob/1.21.0/docker/docker-compose.yaml?utm_source=chatgpt.com)
