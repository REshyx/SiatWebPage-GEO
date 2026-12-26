# GEO Agent 定义与运行记录

[源码导航](源码导航.md) · [模块依赖](模块依赖.md) · [角色定义图](GEO-ARCH-05.svg) · [研究协作流](GEO-ARCH-07.svg) · [报告交付协作流](GEO-ARCH-02.svg) · [17 次调用历史实测](GEO-ARCH-06.svg) · [统一架构草案](GEO-ARCH-04.svg)

<details>
<summary>设计 Agent 的 12 个字段 · 展开查看可复制的 XML</summary>

这是 `reports.design` 的字段示例。线上用 Python 的 `AgentSpec` 定义角色，XML 仅用于阅读。前三个字段写在起始标签中，列表使用 `item` 表示各项。

```xml
<AgentSpec id="reports.design" name="设计" version="1">
  <responsibility>
    设计封面和图表，看样、修订并比较版本
  </responsibility>
  <model>创作模型或主笔</model>
  <prompt>design.vector_plate + design.design_loop</prompt>
  <context>总编简述、观测和校样</context>
  <memory>仅使用本次授权范围内的输入</memory>
  <skills/>
  <tools>
    <item>vector_plate</item>
    <item>generative</item>
    <item>proof</item>
  </tools>
  <output>图层方案、修订或选择</output>
  <evaluation>几何边界、数据标记、校样比较</evaluation>
</AgentSpec>
```

`prompt` 保存角色目录登记的指令入口。当前默认白皮书的 `geoArt` 由 `reports.report_pipeline.Design.run` 转到 `design.study_art`。任务绑定和实际调用记录另存，历史实测图中的 17 次请求对应当时启用设计回看的那次实测。

</details>

## 查一条记录

打开项目的 **研究工具 → 研究记录**。在授权与用量列表中，带角色记录的新请求显示角色名和版本。读到“设计 v1”时，结合原来的任务名区分首次出图、修改和方案比较。旧项目保留原样，不用当前定义反推历史身份。

登录后只读访问 `GET /geo/api/agents`，返回稳定编号、名称、版本、定义摘要、输出、验收条件和直接负责的队列任务。接口不依赖当前项目，未登录时返回 401，不提供写操作。主对话、协作者、行业选题、资料识图和联合研究内的具体方向等没有独立的项目队列任务，`jobs` 可为空。

在源码仓库的 `scripts` 目录运行以下命令，可以只读导出完整目录，或验证注册和调用约定。

```bash
python3 -m geo_core.agents
python3 -B -m unittest geo_core.tests.test_agents
```

导出内容只来自静态定义。`schema` 是导出格式版本，`agents` 是角色列表，`jobs` 是队列任务到执行入口及类别的绑定。第二阶段首次接入 61 份角色定义和 82 种队列任务，其中 61 种由 Agent 承担、15 种为工具、6 种为平台观测。两处 61 恰好相同。请求数以实际派发、尝试和授权记录为准。

## 角色怎样工作

| 模块 | 代表性角色或任务 | 运行边界 |
|---|---|---|
| 工作台 | `desk.primary` 与四类 `consult.*` | 单一主答者。协作者只收到精简材料，每模型每轮至多一次，协作总数仍为两次。直接匹配计划的程序分支没有主模型调用 |
| 品牌与资料 | `sources.caption`、`design.colors` | 识图仍使用视觉配置。建议配色保留采用与锁定逻辑 |
| 问题仿真 | `questions.scope / generate / classify / audit / review` | 需求、出题、归纳、补题、复核。三家独立出题复用一份角色定义。完整样例仍为 7 次模型请求。调权选题由程序计算 |
| 采集与判读 | `collect / follow / repeat`、`capture.review` | 平台作答单独记录为观测。主体和推荐由判读角色处理。抓取与主张核验分开 |
| GEO 研究 | `research.plan / analyse / synthesis`、六个 `direction.*` 及各专项角色 | 各方向独立取证，研判按已选依赖启动。选择多项时，所有方向完成后再综合核对 |
| 内容生产 | `studio.draft` | 与工作台共用一次对话。仅在存在创作上下文且未用尽原上限时提供草稿工具。媒体执行沿用原有显式确认 |
| GEO 监测 | `monitor.read` | 读取冻结快照中指定的题位。快照创建、复测与模型判读分别记账 |
| 交付中心 | `reports.editor / content / design / review` | 默认白皮书每册由总编、主笔、设计各调用一次，审核分正文和视觉两次。程序负责 `geoPrint`。启用设计回看的其他版式另有 `geoRevise` 和 `geoCompare` |
| 研究工具 | `research.method / assessor` | 方法设计、方法评判与隔离计算分开。工具测试仍在原有隔离边界运行 |
| 行业研究 | `team.suggest` | 团队独立队列、身份及预算。行业问答仍保留为回答样本 |
| 项目管理 | 成员权限、档案、删除和历史记录 | 由已有服务校验和执行，没有新增模型角色或模型权限 |

## 统一定义与职责边界

- [contracts.py](../scripts/geo_core/agents/contracts.py) 定义不可变的 `AgentSpec` 和 `Binding`，加载时拒绝重复项、未知角色及无效类别。角色定义包含编号、名称、职责、模型策略、提示词入口、技能、工具、上下文、输出、验收、记忆范围与版本。
- [catalog.py](../scripts/geo_core/agents/catalog.py) 提供问题仿真五步、联合研究职责原文、协作角色和双册步骤依赖。业务模块从这里读取定义。复杂提示词继续由原函数按授权资料拼装，技能文件路径和冻结版本保持兼容。
- [routes.py](../scripts/geo_core/agents/routes.py) 注册队列任务及执行类别。`workspace.execute` 通过服务器绑定选择执行模块。工作台按角色和本轮已获准能力的交集提供工具，未提供的工具调用不会执行。研究中由程序执行的证据检索、图层绘制等能力在对应模块校验。
- 角色的 `model` 表示选择规则，`prompt` 定位指令来源，`output` 和 `evaluation` 说明产出与验收。实际模型路由、结构化参数校验、证据核对、预算、重试、任务合并及签发仍由原业务模块执行。`memory` 描述既有可读范围，没有新增跨项目记忆。
- 对应的 `role` 旧字段、`report-4a-v1` 编制协议、`research-v1` 题池技能版本和项目版本继续独立存在。模型平台返回的原答、选择范围与已签发报告均保持不变。

## 执行与版本

每次派发使用独立记录。程序从任务类型推导角色，外部传入的 `role` 不能替换注册项。完成或失败后，项目队列的 `attempts.detail.agent` 和对应任务的 `agent` 保存编号、名称、版本及定义摘要。`geoPlan / geoAnalyse` 额外保留选中方向。重试另记尝试，旧尝试可回查。已派发但服务中断、尚未结算的任务沿用原来的挂起和对账处理。

`revision` 是静态定义内容摘要，不等于运行时提示词或程序源码摘要。`study.ask` 对已登记调用另记实际模型标识和发送消息摘要，仿真继续保留 `skillHash`，视觉校样沿用自己的提示与图片摘要。主答记录用 `agentRef`，协作者在原有记录中保存 `agent`，成功使用内容草稿工具时附加 `creative`。资料识图随成功结果记入索引，行业选题随团队任务记入队列。不会向模型消息中追加这些标识。

## 扩展一个角色

1. 在 `catalog.py` 声明职责、输入、输出与实际校验位置。职责相同的多个动作可以共用一个角色。行为变更时审查角色版本、使用的技能和原有协议版本。
2. 在 `routes.py` 绑定任务种类。新增处理模块时同步 `workspace` 的适配入口、合并函数、预演额度、允许的操作和恢复路径。只读或确定性步骤按工具登记，平台原答按观测登记。
3. 用 `test_agents` 校验绑定覆盖，再运行原模块的业务测试、完整服务自检和界面测试。检查既有请求数、工具清单、提示词和报告步骤。刷新 `scripts/source_map.py --write` 的结果。

本阶段没有增加编排引擎、自动创建子任务、自动刷新下游或在线修改角色的功能。
