# **Nginx AgenticOps 知识库构建与检索测试**

针对目前采用的 Dify v1.21.0、Qwen3-Embedding、Prometheus MCP 和两套 Agent Workflow，RAG知识库建议按照 **面向 Agent 故障诊断的专业知识库** 来构建，而不是按照普通的文档问答知识库来构建。

两者有一个很重要的区别：普通 RAG 追求的是找到能够回答问题的知识片段，而 AgenticOps RAG 还需要检索出完整的诊断上下文，包括候选根因、PromQL、证据判定方法、反证和关联 Runbook。

## **一、知识库的推荐配置总览**

以下是建议采用的初始配置，后续根据检索测试结果调整。

| 配置项          | 推荐配置                                   |
| --------------- | ------------------------------------------ |
| 知识库名称      | `Nginx-AgenticOps`                         |
| 数据来源        | 上传本地 Markdown 文件                     |
| 文档目录        | `nginx-runbooks/knowledge/`                |
| 文档格式        | UTF-8 Markdown                             |
| 文档组织        | 每个 Runbook 一个文件                      |
| 分段模式        | **父子分段（Parent-child）**               |
| 父块模式        | 优先测试全文模式（Full Doc）               |
| 子块分隔符      | `\n\n`                                     |
| 子块最大长度    | 初始设置 512 Tokens                        |
| 文本预处理      | 保留 URL、代码及 PromQL                    |
| 索引方式        | 高质量（High Quality）                     |
| Embedding       | Qwen3-Embedding-0.6B 或现有 Embedding 服务 |
| 检索方式        | **混合检索（Hybrid Search）**              |
| Rerank          | 第一阶段不单独部署 Rerank 模型             |
| Top-K           | 初始设置 3～5                              |
| Score Threshold | 初次测试关闭，校准后再启用                 |

对于目前仅有十个 Runbook 的知识库，没有必要一开始就引入复杂的知识图谱、独立 Rerank 服务或多级检索架构。先保证检索准确、诊断上下文完整，以及 Prompt 不被大量无关内容占据。

## **二、现有 Runbook 是否需要进行格式改造？**

建议保留整篇文档作为父块、按二级标题划分子块。因此，原则上可以直接导入现有 Markdown 文件，不需要转换成 PDF、JSON、CSV 或问答对。

### **2.1 应该上传哪些文件？**

只上传 `knowledge/` 目录中的十个 Markdown 文件。

| 文件                        | 核心知识主题     | 检索关键词           |
| --------------------------- | ---------------- | -------------------- |
| `RB-001-nginx-down.md`      | Nginx 不可用     | LabNginxScrapeFailed |
| `RB-002-exporter.md`        | Exporter 异常    | LabTargetDown        |
| `RB-003-backend-down.md`    | Backend 不可用   | LabTargetDown        |
| `RB-004-unready.md`         | Backend 未就绪   | LabBackendUnready    |
| `RB-005-http-502.md`        | 网关错误         | HTTP 502             |
| `RB-006-http-504.md`        | 网关超时         | HTTP 504             |
| `RB-007-high-errors.md`     | Backend 高错误率 | LabHighErrors        |
| `RB-008-high-latency.md`    | Backend 高延迟   | LabHighLatency       |
| `RB-009-dependency-down.md` | 下游依赖不可用   | LabDependencyDown    |
| `RB-010-dependency-slow.md` | 下游依赖高延迟   | LabHighLatency       |

> **注意：**不要将 `nginx-runbooks/README.md` 一起导入。

这个 README 包含故障模拟和实验管理说明。如果将其也提供给诊断 Agent，可能导致 Agent 根据实验场景描述猜测故障原因，而不是基于 Prometheus 返回的实际证据作出判断。

### **2.2 推荐的 Markdown 文档结构**

现有文档可以继续沿用。对于未来新增的 Runbook，建议保持如下统一结构：

```
# RB-XXX：故障诊断主题

## 1. 检索入口
- Runbook ID
- AlertName
- 适用对象
- 相关指标
- 典型症状
- 检索关键词

## 2. 故障现象与影响范围

## 3. 候选根因

## 4. Prometheus 证据查询

## 5. 证据判定与反证

## 6. 关联 Runbook

## 7. 人工处置建议

## 8. 恢复验收标准
```

其中，对于 AgenticOps 而言，最重要的是第 4、5 节。不能只有 PromQL，还必须提供如何理解查询结果、如何排除其他候选根因的知识。

### **2.3 格式上的关键要求**

| 内容          | 建议                                     |
| ------------- | ---------------------------------------- |
| 文件编码      | UTF-8                                    |
| 一级标题 `#`  | 标识整篇 Runbook 的主题                  |
| 二级标题 `##` | 划分完整诊断知识单元                     |
| PromQL        | 使用 Markdown 代码块                     |
| 告警名称      | 保留完整英文原名                         |
| 指标名称      | 保留完整原名                             |
| 实例及标签    | 明确 `job`、`instance`、`backend` 等含义 |
| 表格          | 保留 Markdown 格式                       |
| 关联 Runbook  | 明确写出 RB 编号                         |
| 图片          | 不作为核心知识载体                       |
| 故障模拟答案  | 不导入诊断知识库                         |

不建议将这些技术文档进一步简化成大量问答对，因为问答对容易丢失故障诊断的前后依赖关系。

## **三、为什么特别推荐父子分段？**

这是整个知识库配置中最重要的一项。假设 Agent 接收到 `LabHighLatency` 告警，它可能需要同时检索应用延迟、下游依赖延迟和网关超时相关的知识。普通分段可能只返回某一条 PromQL，而父子分段可以让 Agent 在命中这条 PromQL 后，同时获得它所在的完整诊断上下文。

普通分段与父子分段的检索机制对比：

![parent_child](./images/parent_child.svg)

Dify 的父子分段机制中，子块用于精确匹配，父块用于向模型提供更加完整的上下文。全文模式尤其适用于篇幅较短、内部逻辑联系紧密的独立文档。这与现有十篇 Runbook 的设计高度匹配。

## **四、在 Dify v1.21.0 中创建知识库**

### **4.1 选择知识库模板和上传文件**

进入 Dify 的「知识库」，创建新的知识库。如果界面提供 Knowledge Pipeline 模板，可以直接选择 `Parent-child-HQ`，该模板已经预设了父子分段、高质量索引和混合检索。

随后上传十个 Markdown 文件。如果本地已经检出了仓库，可以通过下面的命令确认待上传文件。

```
cd LLM-Foundations-Lab
ls -lh nginx-runbooks/knowledge/*.md
```

不要将十篇 Runbook 合并成一个大的 Markdown 文件，否则使用全文父块模式时，会导致每次检索返回过多无关知识。

### **4.2 分段设置（Chunk Settings）**

![segmentation_method](./images/segmentation_method.png)

这里建议优先使用 `\n##  ` 作为子块分隔符，比普通的 `\n\n` 更符合仓库中现有 Runbook 的章节组织方式。不过，Dify 的实际分段还会受到最大长度限制影响，因此不保证每个二级标题下面的内容恰好形成一个子块。

建议对比以下两种配置。

| 参数         | 方案 A（优先） | 方案 B（对照）     |
| ------------ | -------------- | ------------------ |
| 父块         | 全文           | 全文               |
| 子块分隔符   | `\n## `        | `\n\n`             |
| 子块最大长度 | 512            | 384                |
| 特征         | 保留章节语义   | 更细粒度的匹配     |
| 适合场景     | 完整故障诊断   | 精确指标及术语检索 |

配置完成后，务必先点击「预览分段」，观察实际效果。



### **4.3 分段预览时重点检查什么？**

**RB-008-high-latency.md**

重点检查：

- 整篇文档是否只对应一个父块。
- PromQL 是否因清洗或分段而丢失重要字符。
- 告警名称、指标名称和 Runbook 编号是否保留。
- Markdown 代码块是否被不合理地截断。
- 父块中是否同时保留查询方法和结果判定依据。

如果子块中的 PromQL 经常被截断，可以尝试将最大长度增加到 768 Tokens。



## **五、检索方式及参数配置**

### **5.1 为什么应该选择混合检索？**

现有 Runbook 中同时存在两种性质完全不同的知识。

| 查询内容                 | 更适合的检索机制 |
| ------------------------ | ---------------- |
| `LabHighLatency`         | 关键词检索       |
| `RB-008`                 | 关键词检索       |
| `mock_dependency_up`     | 关键词检索       |
| 后端服务响应缓慢         | 语义检索         |
| 应用自身慢还是下游依赖慢 | 语义检索         |
| 监控失联但业务正常       | 语义检索         |

混合检索可以结合两者的优势。Dify 支持不依赖独立 Rerank 模型的加权评分方式。



### **5.2 推荐初始检索配置**

### **知识库检索参数**

![hybrid_search](./images/hybrid_search.png)

初始建议语义和关键词权重各占 50%。考虑到当前 Workflow 生成的检索词包含准确的告警名称和指标名称，后续也可以测试提高关键词权重至 0.6 或 0.7 的效果。

### **5.3 Top-K 设置为多少合适？**

| Top-K | 特点                           | 建议         |
| ----- | ------------------------------ | ------------ |
| 1     | 容易遗漏关联 Runbook           | 不推荐       |
| 2     | 可以覆盖主要根因及一个关联原因 | 可测试       |
| 3     | 兼顾上下文完整性和精度         | **首选**     |
| 5     | 覆盖更多候选原因               | 复杂故障场景 |
| 10    | 可能返回几乎全部知识           | 不推荐       |

由于采用了全文父块模式，对于 Qwen3.5-4B 这类小参数量模型，Top-K 设置过大反而可能引入过多干扰信息。

另外，Top-K 表示检索结果数量上限，并不保证返回相同数量的不同 Runbook，需要检查实际召回结果。



## **六、与现有两套 Workflow 进行集成测试**

前面提供的 Classic Agent 和 New Agent DSL，都使用独立的 Knowledge Retrieval 节点。因此，两个工作流可以直接复用同一个知识库，无需分别构建。

### **6.1 知识检索节点配置**

| 配置项          | 建议                                |
| --------------- | ----------------------------------- |
| 查询变量        | 告警解析 Code 节点生成的 RAG 查询词 |
| 知识库          | `Nginx-AgenticOps`                  |
| 检索方式        | 混合检索                            |
| Top-K           | 使用测试得到的最佳值                |
| Score Threshold | 使用测试得到的最佳值                |
| Rerank          | 初期不使用独立模型                  |
| 输出变量        | `result`                            |

这里需要特别注意：知识库自身的检索参数与 Workflow 知识检索节点的参数可能存在不同层次的配置，应该分别检查。

### **6.2 Workflow 中 RAG 的完整工作机制**

这里需要强调一个核心知识点：**RAG 提供诊断知识，MCP 提供真实证据，Agent 负责基于知识与证据进行判断。**

三个组件承担不同职责，不能相互替代。

### **6.3 集成测试案例**

例如，在 Workflow 中使用一个 `LabHighLatency` 告警测试样本。

假设它包含：

```
{
  "alertname": "LabHighLatency",
  "job": "mock-backend",
  "backend": "backend-01",
  "project": "agenticops",
  "nginx_instance": "nginx-01"
}
```

这只是告警标签的示意片段，不是完整的 AlertManager Webhook Payload。

进入 Workflow 运行日志，依次检查各节点的输入输出。

| 检查节点            | 预期结果                        |
| ------------------- | ------------------------------- |
| Webhook             | 正确接收告警 JSON               |
| Code                | 正确生成告警描述与 RAG 查询词   |
| Knowledge Retrieval | 召回 RB-008 和 RB-010           |
| Agent               | 读取两篇 Runbook 的诊断知识     |
| MCP                 | 查询应用 P95、依赖 P95 和请求量 |
| Output              | 根据真实指标形成诊断报告        |

如果知识检索节点没有同时命中 RB-008 和 RB-010，应先检查 Code 节点生成的真实查询词，而不是立即更换 Embedding 模型。
