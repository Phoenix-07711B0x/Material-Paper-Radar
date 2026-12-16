# AGENTS.md — Material Paper Radar 开发守则

本文件适用于所有在本仓库工作的 DSH / 编码智能体。开始任务前先读本文件，再按需阅读对应文档。用户当前指令优先于本文件；本文件未授权的工作不要顺手做。

## 项目速览

- 定位：本地 Python 脚本型材料文献雷达，无服务端、无数据库、无前端。
- 主链路：14 个信源（13 本期刊 RSS + arXiv）→ 批内去重 → 历史去重 → DeepSeek 两阶段分析 → 教材三层知识库增强 → Markdown / JSON / CSV。
- 入口：`main.py`；Windows 一键启动 `run.bat`。Python 3.10+，测试用标准库 `unittest`。
- 数据：`config/` 为知识库与信源；`reports/` 为运行产物；`logs/` 本地日志；`.env` 本地密钥。
- 当前版本基线：`v0.1.0`（见 [CHANGELOG.md](CHANGELOG.md) 与 [docs/VERSIONING.md](docs/VERSIONING.md)）。

## 必读顺序与文档地图

1. [README.md](README.md)：用户视角的用法与项目概览。
2. [docs/architecture.md](docs/architecture.md)：真实模块依赖、职责、数据流与边界。
3. [docs/data_schema.md](docs/data_schema.md)：数据结构、持久化格式、字段约束与兼容规则。
4. 按任务读取 `.dsh/skills/` 下对应技能（见下文“可用技能”）。
5. [docs/VERSIONING.md](docs/VERSIONING.md) 与 [CHANGELOG.md](CHANGELOG.md)：提交、版本号与发布流程。
6. 若工作区存在仅本地保留的 `docs/HANDOFF.md`、`AI_AUDIT_HANDOFF.md`，可作为背景阅读，但其中过时内容以当前代码与正式文档为准。

**文档以真实代码为准。** 行为、公共接口、数据结构、环境变量、输出格式或知识库文件变化时，必须同步更新对应文档与测试；不要只改代码。

## 开发原则（硬约束）

1. **先理解再修改**：先读相关代码与测试，给出最小改动；不得未经分析就大规模重构或移动文件。
2. **保行为优先**：不得为了“整洁”改动已正常工作的业务逻辑。纯重构必须行为不变，并有测试/快照保护。
3. **一次提交一个目的**：缺陷修复、行为变更、纯重构、数据修订分开提交，不混在一起。
4. **数据安全第一**：未经用户明确批准，不得批量改写历史报告、去重记录、index、seen 或任何大型知识库 JSON。批准后也必须先备份、可回滚、有 diff 摘要。
5. **兼容旧数据**：新增字段必须有默认值；不得静默重命名/删除旧字段；结构变更必须写清迁移与回退方式，并保留读取旧数据的测试。
6. **隐私与密钥**：真实 API Key 只能存在于本地 `.env`，绝不可进入代码、日志、报告、文档、对话输出或 Git。不要在命令输出中打印 `.env`、Token 或凭据。
7. **最小依赖**：不引入新第三方库，除非任务明确需要并说明理由、测试与回退。
8. **测试不可省**：任何代码改动都要运行相关测试；修复缺陷要补回归测试；新功能要有离线测试。
9. **审计任务只读**：用户要求“审计”“评审”“提案”时，不修改任何文件，不提前执行后续改造。
10. **不擅自扩大授权**：未经明确要求，不执行生产运行、不调用付费 API、不改仓库可见性、不改写已推送历史；推送按用户要求与版本管理约定执行。

## 修改边界

| 范围 | 默认规则 |
|---|---|
| `main.py`、`analyzer.py`、`fetch_arxiv.py`、`sources.py`、`report.py`、`term_enhancer.py` | 可修改，但必须先读 `docs/architecture.md`；改行为必须加测试并同步文档 |
| `tests/` | 改动或新增行为必须同步测试；测试必须离线、隔离、可重复 |
| `docs/`、`README.md`、`CHANGELOG.md` | 随代码变化同步更新；不写密钥、本机绝对路径或个人信息 |
| `config/sources.json` | 加/改普通 RSS 信源通常只改此文件（见 `add-paper-source` skill） |
| `config/stable_knowledge.json`、`term_definitions_sjtu.json`、`knowledge_tree_sjtu.json`、`frontier_knowledge.json`、`pending_terms.json`、`unknown_terms.json` | **默认只读**；人工审核后的维护见 `maintain-knowledge-base` skill；不得自动把 pending 升级为 stable |
| `reports/index.csv`、`reports/seen_papers.json`、历史 `reports/*_analysis.json`、`*_daily_report.md` | **默认只读**；当前存在历史不一致（见 `docs/data_schema.md` 审计备注），修复须单独批准、先备份 |
| `.env`、`.env.*`、`.venv/`、`logs/`、`.uploads/`、`__pycache__/` | 本地文件，永不提交；`.env.example` 模板可以提交 |
| `AI_AUDIT_HANDOFF.md`、`docs/HANDOFF.md`、`docs/term_*.md` | 仅本地的内部/研究资料，已通过忽略规则排除，不推送公开仓库 |

大型 JSON（stable 约 100 KB、term_definitions 约 72 KB、pending 约 90 KB）手改极易出错：改完必须用 `utf-8-sig` 重新解析全部文件并复核结构。

## 环境与常用命令

```powershell
# 项目根目录；本地虚拟环境已存在 .venv
.\.venv\Scripts\python.exe --version          # 当前为 Python 3.11.9（代码要求 3.10+）
.\.venv\Scripts\python.exe main.py             # 真实运行：会请求网络、调用 DeepSeek、写 reports/config

# 基线测试（不需要 pytest，不需要真实 API Key，不访问真实网络）
.\.venv\Scripts\python.exe -m unittest discover -s tests -v

# 只跑某个测试文件
.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test_sources.py" -v
```

- 不要在未获用户要求时真实运行 `main.py` 或 `run.bat`：它们会消耗 API 配额，并改写 `reports/` 与 `config/pending_terms.json` / `frontier_knowledge.json`。
- 需要跑 LLM 或 HTTP 路径时，用 mock 的 `OpenAI` client / `requests.get` 与临时目录；不要读取真实 Key。
- 写盘类测试必须 patch 路径常量（如 `term_enhancer.PENDING_FILE`）到 `tempfile.TemporaryDirectory()`；结束确认 `git status` 干净。

## 可用技能（`.dsh/skills/`）

任务触发时先用 `skill` 工具加载对应技能，再按其步骤执行：

- `add-paper-source`：新增或调整 RSS/arXiv 文献信源 → `.dsh/skills/add-paper-source/SKILL.md`
- `maintain-knowledge-base`：维护 / 审核 stable、术语定义、frontier、pending 知识库 → `.dsh/skills/maintain-knowledge-base/SKILL.md`
- `regression-test`：任何代码、配置或数据修改后的回归测试 → `.dsh/skills/regression-test/SKILL.md`

技能是流程与护栏，不是执行许可；涉及大规模数据修改仍需用户明确确认。

## 测试要求（按改动范围）

| 改动 | 最低测试要求 |
|---|---|
| `fetch_arxiv.py` / `sources.py` | `tests/test_sources.py`；mock `requests.get`，覆盖成功、失败降级、重复项与优先级 |
| `analyzer.py` | 用假 OpenAI client 覆盖：Pydantic 归一化、score 边界、章节白名单降级、key_terms 截断、fallback、来源字段保护；不得真实调用 API |
| `report.py` / `term_enhancer.py` | 临时目录 + golden/片段断言：Markdown 关键标题与空值兜底、别名匹配、pending/frontier 写入幂等；不得改真实 config |
| `main.py` | 使用 mock 的 fetch/analyze 与临时目录验证过滤、去重状态、索引与写入顺序 |
| `config/*.json` | 解析全部 JSON；运行完整性检查（别名冲突、悬空引用、重复变体等）与相关测试 |
| 仅文档 | 核对命令、路径、字段名与代码一致；运行基线测试确认仓库状态健康 |

- 现有 13 个基线测试通过不等于改动安全；新增行为或修复必须补测试，且先写可复现问题的失败用例。
- 测试结束后必须确认 `git status --short` 只有预期改动，`config/`、`reports/` 的已跟踪文件没有被测试意外改写。
- 交付时说明：运行了什么命令、通过/失败数量、未覆盖的部分与风险。

## 数据与隐私规则

- 所有 JSON 以 `utf-8-sig` 读取/写出；`reports/analysis.json` 与日报为 `utf-8-sig`；`sources.json` 当前无 BOM 但读时兼容。不要无故改编码或重排整个文件。
- 知识节点允许的字段、默认值、枚举与现状见 `docs/data_schema.md`；不要凭偏好新增/改名。
- `stable_knowledge.json` 与 `term_definitions_sjtu.json` 有 139 条重叠数据，当前取值一致；修改别名/定义时须保持对应项同步（见 `maintain-knowledge-base`）。
- pending → stable 必须经人工审核；不得为了减少 pending 数量自动升级或删除。
- 历史 `reports/*_analysis.json` 中存在缺字段旧记录；读取必须给默认值，不得假设字段齐全。
- `.env` 与运行日志不纳入版本控制；分享日志或错误栈前先脱敏。发现疑似泄露：停止传播、提醒用户轮换 Key，再做清理，不要在输出中回显密钥。

## 提交、版本与发布

- 遵循 [docs/VERSIONING.md](docs/VERSIONING.md)：`main` 为稳定主线，小文档改动可直接提交，功能/修复建议用短分支。
- 提交信息采用 Conventional Commits：`feat:`、`fix:`、`docs:`、`refactor:`、`test:`、`chore:`。
- 提交前：`git status` → 检查 `git diff --cached` → 运行测试 → 扫描敏感文件/密钥 → 更新 `CHANGELOG.md` 的 `[未发布]` → 提交。
- 不得提交 `.env`、`.venv/`、`logs/`、`.uploads/`、缓存、内部 `HANDOFF` / 审计文档或任何真实凭据。
- 版本发布：仅在用户要求时按 `docs/VERSIONING.md` 更新 CHANGELOG、打附注标签并推送；日常文档/修复提交不要随手打新版本标签。

## 当前已确认的高风险项（不要擅自在无关任务中修改）

2026-12-16 工程化审计已确认的高风险项见 [docs/architecture.md](docs/architecture.md) 第 8 节；数据不一致明细见 [docs/data_schema.md](docs/data_schema.md) 第 6 节。后续在用户明确要求时按 P0→P1→P2 逐项处理（P0：测试安全网、渲染去副作用与幂等计数、fallback 不进入 seen、来源字段保护、知识 JSON 原子写与损坏保护），并同步更新文档与测试：

1. 报告渲染会写 pending/frontier，重复渲染会重复累加计数（`report.py` → `term_enhancer.py`）。
2. LLM 失败的 fallback 结果会被写入 `seen_papers.json`，以后不再重试。
3. LLM 返回的 title/link/source 等字段可能覆盖权威 `Paper` 元数据。
4. 损坏的知识 JSON 会被静默当空，下一次 upsert 覆盖原文件。
5. 历史 `index.csv` / `seen_papers.json` 与 27 份 analysis（120 篇）存在口径差异；任何修复须单独获准，禁止擅自回填或重写。
