# Material Paper Radar 架构说明

> 本文描述仓库当前真实实现，不描述理想架构。最近核对：2026-12-16，`main` @ `1d7761a`。
> 数据结构与字段约束见 [data_schema.md](data_schema.md)；开发边界见 [../AGENTS.md](../AGENTS.md)。

## 1. 系统边界

- 本地、单进程、脚本型 Python 应用；没有服务端、数据库、前端、后台任务。
- 入口：`main.py`；Windows 启动器：`run.bat`。
- 外部依赖：arXiv API、期刊 RSS/Atom、DeepSeek（OpenAI 兼容 SDK）。
- 运行配置：项目根 `.env`；知识库与信源配置：`config/*.json`。
- 运行结果：`reports/`（Markdown、JSON、CSV、seen 状态）与 `logs/`。
- 支持 Python 3.10+；当前本地虚拟环境 `.venv` 是 Python 3.11.9，测试基于标准库 `unittest`。

`run.bat` 每次执行时：创建/检查 `.venv` → 升级 pip 并安装 `requirements.txt` → 缺少 `.env` 时从 `.env.example` 复制 → 用 `findstr` 检查 Key 行 → 运行 `main.py`。它会把进度写入 `logs/launcher.log`、安装输出写入 `logs/pip.log`、标准输出写入 `logs/latest_run.log`。当前进度文案仍写着只抓 arXiv，与真实流程不一致（已知文档/脚本债务）。

## 2. 模块依赖关系（静态 import）

```mermaid
flowchart TD
    main[main.py] --> fa[fetch_arxiv.py]
    main --> src[sources.py]
    main --> ana[analyzer.py]
    main --> rep[report.py]
    src --> fa
    ana --> fa
    rep --> ana
    rep --> te[term_enhancer.py]
    te -. 运行时读写 .-> cfg[(config/*.json)]
```

```text
main.py
 ├─ fetch_arxiv.py ── Paper, clean_text, fetch_recent_papers()
 ├─ sources.py ───────→ fetch_arxiv (Paper, clean_text)
 ├─ analyzer.py ──────→ fetch_arxiv (Paper)
 ├─ report.py ────────→ analyzer (PaperAnalysis)
 │                    └→ term_enhancer (render_material_tree_for_text, render_unified_knowledge_sections)
 └─ term_enhancer.py ─→ config/*.json
```

- 静态 import 图**没有环**。
- 依赖不只在 import 层：`report.render_report()` 调用 `term_enhancer` 渲染时，会经由 `upsert_frontier_term()` / `upsert_pending_term()` **写 `config/frontier_knowledge.json` 与 `config/pending_terms.json`**。渲染不是纯函数。
- `fetch_arxiv.py` 还承担全项目共享模型 `Paper` 与 `clean_text()` 的提供者；`sources.py`、`analyzer.py` 都从它 import。这是领域模型位置上的耦合，不是循环依赖。
- `term_enhancer.py` 不 import 其他本地模块，直接依赖模块级文件路径常量和磁盘 JSON。
- `tests/test_sources.py` import `main`、`analyzer`、`fetch_arxiv`、`sources`；`tests/test_term_enhancer.py` import `term_enhancer`。

## 3. 模块职责、输入与输出

| 模块 | 主要职责 | 输入 | 输出 / 副作用 |
|---|---|---|---|
| [main.py](../main.py) | 启动配置、流程编排、历史去重、索引追加、seen 更新 | `.env`、`config/sources.json`、`reports/seen_papers.json` | 写 `reports/{timestamp}_daily_report.md`、`daily_report.md`、`{timestamp}_analysis.json`、`index.csv`、`seen_papers.json`、`logs/run.log` |
| [fetch_arxiv.py](../fetch_arxiv.py) | arXiv API 抓取；定义 `Paper`；`clean_text`；随机关键词/offset | `ARXIV_*` 参数、网络 | `list[Paper]`；请求失败重试后返回 `[]` |
| [sources.py](../sources.py) | 加载 `SourceConfig`、RSS 抓取、批内去重、DOI 提取、标题归一化 | `config/sources.json`、网络 | `list[SourceConfig]`、`list[Paper]` |
| [analyzer.py](../analyzer.py) | Pydantic 模型（`ScreeningResult` / `KnowledgeMapping` / `PaperAnalysis`）、prompt、初筛、逐篇深度分析、fallback | `list[Paper]`、`DEEPSEEK_API_KEY` / `DEEPSEEK_BASE_URL` / `DEEPSEEK_MODEL`、LLM 响应 | `list[PaperAnalysis]`；外部 API 调用；日志 |
| [term_enhancer.py](../term_enhancer.py) | 知识库加载、别名索引、术语匹配、稳定节点/知识树/前沿/待补充渲染、pending/frontier upsert | 文本、`key_terms`、`config/*.json` | 渲染文本行；**写 pending/frontier JSON**；`term_stats()` |
| [report.py](../report.py) | 日报 Markdown 渲染、写历史与最新日报 | `list[PaperAnalysis]`、当前时间 | Markdown 字符串；写 `reports/*.md`；调用 term_enhancer 触发知识库副作用 |

关键入口函数：`main.main()`、`fetch_arxiv.fetch_recent_papers()`、`sources.fetch_journal_papers()` / `dedupe_papers()`、`analyzer.screen_papers()` / `analyze_one_paper()` / `analyze_papers()`、`report.render_report()` / `write_report()`、`term_enhancer.extract_terms_from_text()` / `render_unified_knowledge_sections()` / `upsert_pending_term()` / `upsert_frontier_term()`。

## 4. 主流程（按 `main.main()` 实际顺序）

```text
main()
 ├─ setup_logging() → logs/run.log（追加；无轮转）
 ├─ load_dotenv(PROJECT_ROOT / ".env")
 ├─ require_key()
 ├─ timestamp = now("%Y-%m-%d_%H%M%S")
 ├─ fetch_count = max(ARXIV_MAX_RESULTS * 3, REPORT_TOP_N * 3)
 ├─ fetch_recent_papers(max_results=fetch_count)       # try/except：失败 → []
 ├─ fetch_journal_papers(config/sources.json, JOURNAL_MAX_RESULTS_PER_SOURCE)  # 单源失败 → 跳过
 ├─ dedupe_papers(journal + arxiv)                     # 批内去重
 ├─ filter_new_papers(raw, seen, max_results)           # 与 seen 历史比较
 ├─ analyze_papers(papers, top_n=REPORT_TOP_N)          # 初筛 → 逐篇深度 → 按 score 排序截断
 ├─ write_report(...)                                   # 渲染 + 写历史/最新日报；此处写 pending/frontier
 ├─ save_analysis_json(...)
 ├─ append_index(...)                                   # append 到 index.csv
 └─ save_seen_links(...)                                # 写 seen_papers.json（即使有 fallback）
```

补充：

- `fetch_recent_papers` 内部把 `max_results` 限制在 1..30；随机选 `MATERIAL_KEYWORDS` 一个词与 offset 0..30，失败最多尝试 `retries` 次（默认 2，无退避）。
- `fetch_journal_papers` 只取 `enabled=True` 且名称不是 `arxiv` 的信源，按 `priority` 升序逐个抓取；单源异常只记 warning 并继续。
- `analyzer.analyze_papers` 内创建 OpenAI client，`model` 每轮从 `DEEPSEEK_MODEL` 读取（为空或不设时回退 `deepseek-chat`），初筛失败则取前 `top_n` 篇，单篇深度分析失败则生成 `fallback()` 占位 `PaperAnalysis` 并继续整批。
- 当前 `filter_new_papers` 在没有任何未见论文时会记录 warning 并**回退为重新分析当前抓到的论文**（`return papers[:limit]`），这是已知的重复分析风险。
- 当前没有事务/锁；写入顺序中断会留下 report、analysis、index、seen 与知识库之间不一致，两个并发进程也可能互相覆盖。详见第 8 节。

## 5. 关键业务规则与接口契约

### 5.1 两套去重（不要混淆）

1. **批内去重** `sources.dedupe_papers()`：按 `(paper.priority, source_level_rank(category, 100))` 升序排序（**数值越小越优先**），依次检查：
   - DOI 已出现（小写、strip 后）→ 丢弃；
   - link 已出现 → 丢弃；
   - 与已保留项标题归一化后 `SequenceMatcher.ratio() >= 0.92` → 丢弃。
2. **历史去重** `main.filter_new_papers()`：读取 `reports/seen_papers.json` 的 `links` / `dois` / `titles`；三者都不命中才算新论文。`titles` 使用 `normalize_title_for_seen`（小写，非字母数字替换为空格并 trim）。这里没有相似度模糊匹配。

信源层级见 `sources.LEVEL_PRIORITY`：`Level 1：教材层`=10、`Level 2：综述层`=20、`Level 3：Acta层`=30、`Level 4：专业领域层`=50、`Level 5：预印本层`=90（均含中文全角冒号与后缀，必须完全一致）。`source_level_rank(category, priority)` 命中表则用表值，否则退回传入优先级。

### 5.2 LLM 调用契约

- SDK：`openai.OpenAI(api_key=..., base_url=DEEPSEEK_BASE_URL 或 https://api.deepseek.com/v1, timeout=120)`。
- 两个阶段共用参数：`temperature=0.1`、`response_format={"type": "json_object"}`、`extra_body={"thinking": {"type": "disabled"}}`（代码注释/交接说明：`deepseek-v4-flash` 默认会返回 `reasoning_content`，须关闭 thinking）。
- 初筛 prompt：返回 `{"papers":[{title, link, keep, screening_score, reason}]}`；最高 keep `top_n`，按 link 映射回原 `Paper`；筛查只截取每篇 summary 的前 1200 字符。
- 深度分析 prompt：返回单个 JSON object，包含 `one_sentence_summary`、`research_problem`、`core_mechanism`、`materials_knowledge`、`exam_points`、`engineering_value`、`learning_order`、`score`、`key_terms`、`score_breakdown`、`target_knowledge_mapping` 及标题/链接等字段。
- `KnowledgeMapping.chapter_name` 必须命中 `ALLOWED_CHAPTERS`（6 个"两校融合"章节名 + `无对应基础知识点`）；不命中会整体降级为无对应并覆盖 `specific_concept` 与 `academic_reason`。
- 评分：`score` 整数 0..100；`score_breakdown` 固定五键（材料基础价值/微观机理深度/工程应用价值/基础理论相关度/前沿学术价值），每项 clamp 0..100；旧版对应评分键可兼容读取；`score` 为 0/缺省时用 breakdown 均值回填（`round`）。
- `key_terms` 最多保留 5 个去空白后的非空项；文本字段经 `normalize_text` 把 list/dict 等归一化成中文逗号连接的字符串。
- 所有 `analyze_one_paper` 异常被捕获后返回 `fallback()`；**当前 fallback 没有任何状态字段**，且会被 main 当作正常分析记录写入 seen。`analyze_one_paper` 对模型返回的 title/link/source/doi/publisher/category/priority 只做 `setdefault`，模型值优先。

### 5.3 知识库与术语增强

- 三层：`stable_knowledge.json`（160 节点，教材稳定层）→ `frontier_knowledge.json`（前沿层，当前仅 1 条示例 `Lomer-Cottrell Lock`）→ `pending_terms.json`（未匹配/待补充层，156 条）。`unknown_terms.json` 是遗留空文件；`record_unknown_terms` 没有被调用。
- `FRONTIER_SEEDS` 硬编码 3 个种子（Lomer-Cottrell Lock、Suzuki Segregation、Stacking Fault Tetrahedron）；只有命中种子的 unknown 才进入 frontier 并记 `pending_review`，其余 `upsert_pending_term` 进入 `pending_definition`。`map_frontier_to_stable()` 对种子直接用 seed.mapped_stable，否则按 stable 节点名/alias 在 context 文本里做子串匹配取前 3 个。
- 匹配：`build_stable_alias_index()` 读取 stable 建立 `alias.lower() → 节点名`；`extract_terms_from_text()` 先对正文逐个 alias 做 `re.IGNORECASE` 的 `re.search(re.escape(alias))` 命中，再处理 `key_terms`（`split_key_term` 先按 ` — / – / - ` 取破折号前段，并拆分英文括号别名）。没有词边界；别名碰撞时后遍历者覆盖前者。
- 渲染：`report.render_report` 对每篇论文把 `materials_knowledge + exam_points + core_mechanism` 拼成文本，先后调用 `render_material_tree_for_text` 和 `render_unified_knowledge_sections`。后者会对 `unknown` 术语调用 `upsert_frontier_term`，**在渲染过程中写文件**；`render_unified_knowledge_sections` 是当前主流程使用的版本；`render_term_blocks` 为未调用遗留实现。
- 两个独立的章节体系目前并存：
  - `analyzer.ALLOWED_CHAPTERS`：两校融合分析映射白名单（6 章 + 无对应），用于限制 LLM 输出；
  - `config/knowledge_tree_sjtu.json`：教材 10 章大纲树（26 个子节点），当前无 Python 代码加载；stable 节点 chapter 字段用"第 N 章 …" 教材章节名。
  两者的章节名交集为空不是 bug，但容易混淆；**未经产品确认不要强行统一**。
- 稳定节点渲染：`importance <=3` 输出定义和章节；`4` 输出部分子节点与关联知识；`5` 展示更多子节点与深度 2 的知识树。等级与旧学习辅助字段保留在知识库内，日报隐藏其展示。`render_material_tree_for_text` 根据命中 stable 节点的 chapter 子串硬编码映射到根节点（晶体缺陷/晶体结构/扩散/凝固/相图/固态相变/强化机制/回复/再结晶），最多展示前 4 个根、深度 3。

## 6. 输入、输出与持久化归属

| 路径 | 角色 | 读取者 | 写入者 | 备注 |
|---|---|---|---|---|
| `.env` | 本地密钥/参数 | `main.load_dotenv` 后各 `os.getenv` | 用户 | `.gitignore` 忽略；永不提交 |
| `config/sources.json` | 信源配置 | `sources.load_sources`、`main` | 人工维护 | 当前 14 个启用源 |
| `config/stable_knowledge.json` | 稳定知识节点 | `term_enhancer`、`analyzer`（间接） | 人工维护（当前代码不写） | 160 节点，BOM |
| `config/term_definitions_sjtu.json` | 教材术语定义 | `term_enhancer` 回退/统计 | 人工维护 | 139 条，与 stable 重叠项取值一致 |
| `config/knowledge_tree_sjtu.json` | 章节大纲树 | 暂无代码引用 | 人工维护 | 10 章/26 节点 |
| `config/frontier_knowledge.json` | 前沿术语层 | `load_frontier_knowledge`、`upsert_frontier_term` | `term_enhancer.upsert_frontier_term`（渲染时触发） | 当前仅 1 条示例 |
| `config/pending_terms.json` | 待补充术语层 | `load_pending_terms`、`term_stats` | `term_enhancer.upsert_pending_term`（渲染时触发） | 156 条；count 非幂等 |
| `config/unknown_terms.json` | 遗留未识别层 | `load_unknown_terms`（仅 term_stats） | `record_unknown_terms`（无调用） | 当前 `{"terms": {}}` |
| `reports/{timestamp}_daily_report.md` | 历史日报 | 无代码读取 | `report.write_report` | 每次运行新增；`reports/*_daily_report.md` 被 gitignore（`reports/examples/` 除外） |
| `reports/daily_report.md` | 最新日报 | 无代码读取 | `report.write_report` | 被 Git 跟踪；每次运行覆盖 |
| `reports/{timestamp}_analysis.json` | 分析档案 | 无代码读取（外部/审计用） | `main.save_analysis_json` | 被 gitignore，除 `reports/examples/` |
| `reports/index.csv` | 长期索引 | 无代码读取（外部消费） | `main.append_index` | 追加入口；被 Git 跟踪 |
| `reports/seen_papers.json` | 历史去重状态 | `main.load_seen_state` | `main.save_seen_links` | 被 gitignore；当前 links=index=115 |
| `logs/*` | 日志 | 人/工具 | logging、run.bat | 本地，gitignore；`run.log` 无轮转 |

字段级定义与约束见 [data_schema.md](data_schema.md)。

## 7. 扩展指引

- **新增普通 RSS/Atom 信源**：只改 `config/sources.json`，按 `.dsh/skills/add-paper-source/SKILL.md` 校验；非 RSS/API 或需改抓取逻辑的另当别论。
- **新增分析字段**：先改 `analyzer` 的 Pydantic 模型（给默认值以兼容旧数据）→ 更新 `report.render_report` 输出（若需展示）→ 更新 `docs/data_schema.md` 和测试 → 考虑 `CHANGELOG.md`。
- **修改知识库内容**：只按 `.dsh/skills/maintain-knowledge-base/SKILL.md` 进行，先备份与 diff；stable 与 term_definitions 的重叠项应同步；不要手改 pending count、不要把 pending 自动升 stable。
- **新增/修改文献抓取逻辑**：只改 `fetch_arxiv.py` 或 `sources.py`，用 mock 覆盖成功/失败/去重/优先级，按 `.dsh/skills/regression-test/SKILL.md` 跑测试。
- **改动配置/路径/环境变量**：同步更新 `docs/data_schema.md` 对应表与 `README.md`；确保旧 `.env` 兼容（新增变量给默认值）。
- **任何代码改动**：遵循 [../AGENTS.md](../AGENTS.md)、[VERSIONING.md](VERSIONING.md) 与相应 skill。

## 8. 已知架构风险（2026-12-16 审计基线，待后续批准修复）

以下为审计已确认的当前事实，**不是**应当保持的规范；修复后请同步更新本节：

1. `report.render_report()` → `term_enhancer.render_unified_knowledge_sections()` 会在渲染时写 pending/frontier；`upsert_*` 无条件累加 `count`，同一篇论文重绘会重复计数（已复现：同论文同术语两次 → count=2、source_papers=1）。存量 156 条 pending 中 12 条 count 大于去重来源论文数。
2. `analyzer.analyze_one_paper()` 的 fallback 不区分状态；`main` 仍把全部 analyses 的 link/title/doi 写入 seen（存量 3 条 fallback 的 link 已在 seen 中），导致偶发失败后不再重试。
3. `analyze_one_paper()` 的 `data.setdefault(...)` 会让模型返回的 title/link/source/doi/publisher/category/priority 覆盖原始 `Paper` 权威值（已用假 client 复现）。
4. `term_enhancer.load_json_object()` 在 JSON 解析失败时静默返回空默认值，下一次 upsert 会覆盖原损坏文件；`main.load_seen_state()` 坏 JSON 静默返回空集；写文件全部是直接 `write_text`，非原子。
5. 历史数据口径：27 份 analysis 共 120 篇，但 `index.csv` 与 seen links 均 115（最早 run `2026-06-12_000034` 的 5 篇未进索引/seen）；`seen.titles` 70 条 vs 归一化索引标题 115 条（缺 45 条，集中在 2026-06-18 前）；旧 analysis 中 50 篇缺 publisher/category/priority/doi/source，5 篇缺 learning_order。
6. 知识数据：stable alias `grain growth` 同时属于"晶体长大"和"晶粒长大"；`children` 引用不存在的 `晶粒细化`；pending 有大小写与词序变体重复；`FRONTIER_SEEDS` 硬编码且 frontier 仅有示例数据；`knowledge_tree_sjtu.json` 未被加载。
7. 错误/可靠性：多处 `except Exception` 吞掉异常；RSS 无重试、arXiv 无退避、LLM 未显式配置重试/限流；无并发锁/事务；`load_sources` 等无 schema 校验；日志无轮转；每次 `run.bat` 都 pip 升级/安装。
8. 代码坏味：`render_report` 等 8 个热点函数复杂度高；`fetch_arxiv.Paper` / `clean_text` 被跨模块复用；`main.normalize_title_for_seen` 与 `sources.normalize_title` 重复；`record_unknown_terms`、`render_term_blocks` 等死代码；默认模型存在 `deepseek-chat` vs `.env.example` `deepseek-v4-flash` 不一致。
9. 测试：审计时 13 个 unittest 通过；`report.py` 近似行覆盖约 8%、`render_report`/`write_report`、`analyze_papers` 等关键函数从未被测试执行，缺少离线端到端/ golden 测试。
