# GEO 工作区

面向生成式引擎优化（GEO）的多模型研究工作区。可以整理用户提问、对比模型回答和引用、分析推荐情况，并根据证据生成报告、图文和视频方案。

本仓库同时维护前端、Python 服务、测试和设计文档。部署时通过本地环境变量配置站点和数据目录。生产环境的配置、用户账号、项目、采集记录、上传资料和媒体文件均不随源码分发。

查找图号、简称、模块指代、符号和统计口径，请看 [GEO 指代与术语表](GLOSSARY.md)。

## 开发入口

[Agent 定义与运行记录](docs/Agent定义.md)收录了工作台、仿真、判读、研究和报告等业务的角色入口。可在 scripts 目录执行 `python3 -m geo_core.agents` 导出当前定义与队列绑定，不读取项目或部署配置。


先看[源码导航](docs/源码导航.md)，从十个分区找到前端、命令、后端、存储和测试。旧路径见[文件迁移表](docs/源码索引.md)，跨模块修改前查[导入关系](docs/模块依赖.md)。[回归与部署说明](docs/工程回归.md)记录了完整测试环境与整理基线。

根目录保留单页入口、app.js、style.css 和图片。分区脚本与样式在 ui/，按 index.html 中的顺序加载。Python 业务包和离线测试分别位于 scripts/geo_core/ 下的业务子目录和 tests/，包内路径由 paths.py 集中定位。

## GEO 双向驱动图

图号 `GEO-ARCH-01` · [查看或编辑 SVG 原图](docs/GEO-ARCH-01.svg)。文件开头的 `<desc>` 说明各模块及其关系。

![GEO 双向驱动图。品牌资料与采集记录汇入事实数据库，支撑可扩展的研究策略。监测、内容和交付中的问题又能触发研究与补采。](docs/GEO-ARCH-01.svg)

蓝色实线表示数据如何支撑研究和业务输出。研究方向可以并列组合，省略号表示还可扩展。橙色虚线表示业务需求如何反向驱动研究。例如，交付报告缺少证据时，先定位关键问题，再针对性补充提问与采集。新记录进入事实数据库后，可用于复核结论和更新报告。

## V6 实现图

先看 [GEO 研究协作流](docs/GEO-ARCH-07.svg) 和 [交付报告协作流](docs/GEO-ARCH-02.svg)。另可查看 [提问与采集](docs/GEO-ARCH-03.svg) 与 [Agent 定义](docs/GEO-ARCH-05.svg)。

<details open>
<summary>GEO 研究 · 六个方向怎样并行取证、等待上游结论和综合研判</summary>

![六方向的研判依赖和一次研究的 13 次调用时间线](docs/GEO-ARCH-07.svg)

图中时间来自 2026 年 12 月 26 日的一次六方向实测，只统计从取证到综合研判的 3 分 56 秒。橙色虚线表示等待，长度不计入模型执行时间。

</details>

<details open>
<summary>报告交付 · 默认白皮书如何分册撰写、设计、审校和排印</summary>

![两册并行编制，图文到齐后审校，程序试印后由审核角色评图](docs/GEO-ARCH-02.svg)

复用研究版本时，默认白皮书每册有 5 次模型请求。全新六方向研究接双册共 13 ＋ 10 ＝ 23 次基础请求。此数按当前任务配置计算，不含提问采集、补标、额外检索和重试。两册设计按队列先后执行，图中以洞察册先行。

</details>

<details>
<summary>提问与采集 · 怎样从业务简述得到题单、平台原答和可核验的证据</summary>

![五步问题仿真、两种选题方式、指定原问、授权采集与核验](docs/GEO-ARCH-03.svg)

</details>

<details>
<summary>Agent 定义 · 用 XML 对照设计角色的 12 个字段与中文说明</summary>

![设计 Agent 的 XML 结构、字段说明与当前白皮书设计入口](docs/GEO-ARCH-05.svg)

[查看可复制的 XML 与运行记录说明](docs/Agent定义.md) · [早期统一架构草案](docs/GEO-ARCH-04.svg)

</details>

<details>
<summary>历史实测 · 早期联合研究与全书设计回看，共 17 次调用</summary>

![六个主责角色完成十七次调用。两册共享联合研究，封面依次出稿，洞察册重试时策略册继续推进](docs/GEO-ARCH-06.svg)

这轮使用早期联合研判和全书设计回看。图中编号按实际开始时间排列，蓝色箭头表示依赖。两册总编同时开工，各册的正文和封面都完成后才进入审校。策略册封面还要参考洞察册初稿的构图和配色。

橙色标出 2026 年 12 月 26 日实测中的一次重试。后来加入的[封面校验回退机制](docs/GEO研究与报告.md)允许在内页完整、其他校验通过时，单独沿用出错方案的原封面。实际请求次数随编制范围和重试情况变化。

</details>

## 运行前准备

建议使用 Linux 和 Python 3.10。前端是静态 HTML、CSS 和 JavaScript，后端使用 Python 标准库与 SQLite。部分视频功能依赖 FFmpeg。隔离计算功能需要 Bubblewrap，具体系统路径见 `scripts/geo_core/research/isolation.py`。模型和联网服务需自行配置，可能产生费用。

在仓库根目录执行以下命令，准备 Markdown 渲染依赖和本地配置。前端测试使用 Node.js 22 或更高版本。

```bash
npm install --no-save --no-package-lock --ignore-scripts marked@15.0.7 jsdom@26
mkdir -p vendor
cp node_modules/marked/marked.min.js vendor/
test -e scripts/.env || install -m 600 scripts/.env.example scripts/.env
```

编辑 `scripts/.env`，只填入可信的 shell 变量赋值。启动脚本会通过 Bash 加载这个文件。

| 变量 | 用途 |
| --- | --- |
| `GEO_ORIGIN` | 浏览器访问的 HTTPS 源，包含非默认端口，省略路径。例如 `https://geo.example.org` |
| `GEO_HOST`、`GEO_PORT` | 后端默认监听 `127.0.0.1:8097` |
| `GEO_PROJECTS` | 默认使用服务账户主目录下的 `.local/share/geo/projects`。将其及其父目录放在网站和 Git 仓库之外 |
| `GEO_SHARED_PROJECTS` | 默认按项目授权。设置为 1 会让所有登录成员共享项目 |
| `GEO_DEEPSEEK_KEY`、`DASHSCOPE_API_KEY`、`ARK_API_KEY` | 模型服务凭据，按需配置 |

## 启动和登录

用专用的普通系统账户运行服务。在同一账户下初始化首个管理员，密码通过终端输入。已存在的同名账号不会被覆盖。

```bash
bash scripts/geo-svc.sh start
curl -fsS http://127.0.0.1:8097/health
(
  cd scripts
  python3 - <<'PY'
from getpass import getpass
from importlib import import_module
geo = import_module('geo-api')
password = getpass('管理员密码: ')
if not 8 <= len(password.strip()) <= 128 or len(password) > 128 or password != getpass('确认密码: '):
    raise SystemExit('密码长度应为 8–128 个字符且两次输入须一致')
store = geo.access.Access(geo.PROJECTS.parent / 'geo-access.sqlite3')
print('已创建' if store.enroll('admin', password, admin=True) else '账号已存在')
PY
)
```

将根目录的 HTML、CSS、JS、SVG、PNG、整个 `ui/` 目录和 `vendor/marked.min.js` 部署到 HTTPS 站点的 `/geo/`。将 `/geo/api/` 反向代理到后端根路径，保留请求头并关闭流式响应缓冲。仅发布前端静态文件，避免暴露服务代码、隐藏文件、日志和数据库。页面使用安全 Cookie，打开 HTTPS 站点后以 `admin` 登录。

## 回归测试

在单独的开发环境运行测试，使用空白配置和临时数据目录。

```bash
python3 scripts/source_map.py
python3 scripts/geo-api.py --self-test
(cd scripts && python3 -m unittest discover -s geo_core -t .)
node --test scripts/test-ui.cjs
```

`docs/` 中保留了各阶段的设计与实施记录。部分历史接口和页面布局已变化，以当前源码为准。
