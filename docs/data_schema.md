# 数据结构与持久化规范

> 本文记录仓库当前真实使用的数据结构、字段约束与兼容约定。最近核对：2026-12-16，`main` @ `1d7761a`。
> 字段名、默认值与约束以 [analyzer.py](../analyzer.py)、[fetch_arxiv.py](../fetch_arxiv.py)、[sources.py](../sources.py)、[main.py](../main.py)、[term_enhancer.py](../term_enhancer.py) 为准。实现变化时同步更新本文，不要只改代码。
> 文中"当前数量"是审计时数据快照，不是硬编码的 schema 约束。

## 1. 通用约定

- 编码：代码读取所有 JSON 均使用 `utf-8-sig`；写出分析 JSON、markdown、知识库 JSON 用 `utf-8-sig`（带 BOM）。`config/sources.json` 当前无 BOM，但读取兼容两种形式。不要无故改编码或整文件重排。
- JSON 写出风格：`json.dumps(data, ensure_ascii=False, indent=2)`；代码用 `Path.write_text(..., encoding="utf-8-sig")`（见 `term_enhancer.save_json_object`、`main.save_analysis_json`、`main.save_seen_links`）。
- 时间：`datetime.now()` 的本地时间（无时区）；秒级 ISO 格式 `YYYY-MM-DDTHH:MM:SS`；报告文件名/ index timestamp 为 `%Y-%m-%d_%H%M%S`。
- 路径：`PROJECT_ROOT = Path(__file__).resolve().parent` 或 `Path(__file__).resolve().parents[1]`（tests）；读写路径都是模块级常量。
- **无正式 schema 校验器**：配置 JSON 多由手写 `json.loads` + `dict.get` 读取，类型不匹配可能运行时报错。新增/整理数据后必须运行解析与完整性检查。

## 2. Python 数据结构

### 2.1 `Paper`（dataclass，定义在 `fetch_arxiv.py`）

共享的论文抓取模型；所有信源都构造它。无运行时类型校验，字段均可变。

| 字段 | 类型 | 默认 | 语义 / 备注 |
|---|---|---|---|
| `title` | str | 必填 | 清洗后的标题（`clean_text`） |
| `link` | str | 必填 | 论文/条目链接；RSS 无 link 时回退 `id` 或信源 homepage |
| `summary` | str | 必填 | 摘要/描述，`clean_text` 归一空白 |
| `authors` | list[str] | 必填 | 作者名列表 |
| `published` | str | 必填 | 发表时间字符串；arXiv 缺失时补 UTC 当天日期；RSS 用 published/updated |
| `source` | str | `"arXiv"` | 信源名（如 `Acta Materialia`） |
| `doi` | str | `""` | RSS 经 `extract_doi()` 提取并转小写；arXiv 构造函数未填 DOI |
| `publisher` | str | `"arXiv"` | 出版社/来源 |
| `category` | str | `"Level 5：预印本层"` | 信源层级（与 `sources.LEVEL_PRIORITY` 的键匹配） |
| `priority` | int | `90` | 信源内优先级，**数值越小越优先**；现网范围 20–90 |
| `homepage` | str | `"https://arxiv.org/"` | 信源主页 |

`clean_text(value)`：`html.unescape` → 换行转空格 → `split()`/`join` 压缩空白。

> 审计时观察到：`Paper` 无校验；`priority` 非 int / `category` 拼写不一致不会在构造时报错；`fetch_rss_source` 对无 link 的条目回退 homepage，多个此类条目可能被 `seen_links` 去重掉。修改信源时要特别留意。

### 2.2 `SourceConfig`（dataclass，`sources.py`）

| 字段 | 类型 | 默认 | 说明 |
|---|---|---|---|
| `source_name` / `publisher` / `rss_url` / `homepage` / `category` | str | 必填（读 JSON 缺省为空串） | `load_sources` 要求 `source_name` 与 `rss_url` 非空才保留 |
| `priority` | int | 必填（缺省 JSON 时 100） | `int(item.get(...))`，非数字会抛 ValueError |
| `enabled` | bool | `True` | `bool(item.get("enabled", True))`：JSON 必须写 `true/false`；字符串 `"false"` 也会是 truthy |

`load_sources` 只做字段裁剪/类型转换，不验证 URL、category 白名单、priority 层级一致性。`enabled_journal_sources` 只取启用且名称不是 arxiv 的源。

### 2.3 `ScreeningResult`（Pydantic BaseModel，`analyzer.py`）

| 字段 | 类型 / 约束 | 默认 |
|---|---|---|
| `title` | str | `""` |
| `link` | str | `""` |
| `keep` | bool | `False` |
| `screening_score` | int, `0 <= x <= 100` | `0` |
| `reason` | str | `""` |

仅用于解析初筛响应；`reason` 解析后未进一步使用。Pydantic 默认忽略未知字段。

### 2.4 `KnowledgeMapping`（Pydantic BaseModel，`analyzer.py`）

| 字段 | 注解声明 | 实际归一化 | 默认 |
|---|---|---|---|
| `chapter_name` | `TextValue = Union[str, List[str]]` | 归一为 str | `无对应基础知识点` |
| `specific_concept` | 同上 | 归一为 str | `无对应基础知识点` |
| `academic_reason` | 同上 | 归一为 str | `""` |

- 三个字段 before validator 调 `normalize_text`（None→`""`，list 递归后以中文逗号连接，dict 变 `key: value` 连接，其他 `str(value).strip()`）。
- after validator：章节不在 `ALLOWED_CHAPTERS` → `chapter_name`/`specific_concept` 都设为 `无对应基础知识点`，`academic_reason` 设为固定降级说明。
- 章节 == `无对应基础知识点` → `specific_concept` 强制该值；`academic_reason` 仍空则填 `DEFAULT_MAPPING["academic_reason"]`。
- `ALLOWED_CHAPTERS` **精确字符串**：`无对应基础知识点`、`固体结构与点阵缺陷`、`线缺陷与面缺陷（位错与界面理论）`、`固体中的扩散`、`熔体凝固、相图与材料制备基础`、`材料的塑性变形、力学性能与再结晶`、`固态相变与前沿物理基础`。

### 2.5 `PaperAnalysis`（Pydantic BaseModel，`analyzer.py`）

字段分三组：

**来源/元数据**

| 字段 | 类型 | 默认 | 约束 |
|---|---|---|---|
| `title` | str | `""` | 无校验；`analyze_one_paper` 用 `setdefault`，模型返回则优先（已确认缺陷 P0-4） |
| `link` | str | `""` | 同上 |
| `source` | str | `""` | 同上 |
| `doi` | str | `""` | 同上 |
| `publisher` | str | `""` | 同上 |
| `category` | str | `""` | 同上 |
| `priority` | int | `100` | 无范围约束 |

**分析文本（均经 `normalize_text` 归一为 str）**

`one_sentence_summary`、`research_problem`、`core_mechanism`、`materials_knowledge`、`exam_points`、`engineering_value`、`learning_order`，类型注解均为 `TextValue`，默认 `""`。after validator 的补全规则：

- 若 `materials_knowledge` 为空 → 设为 `{chapter_name} / {specific_concept}：{academic_reason}`；
- 若 `exam_points` 为空 → `无对应基础知识点。`；
- 若 `learning_order` 为空 → `先读标题和摘要，再定位微观机制，最后回到教材章节复习对应概念。`；
- 若 `score` 为 0/缺省 → `round(平均(score_breakdown.values()))`（当前五键均存在）。

**评分与输出**

| 字段 | 类型 / 约束 | 默认 | 实际行为 |
|---|---|---|---|
| `score` | int, `ge=0, le=100` | `0` | 越界（含显式负值/大于 100）会 ValidationError → `analyze_one_paper` 走 fallback；缺省/0 用 breakdown 均值 |
| `key_terms` | `list[str]` | `[]` | None→[]；非 list 当单元素包裹；每项归一+strip，去空；**不去重**，最多取前 5 项 |
| `score_breakdown` | `dict[str,int]` | 五个固定键各 0 | before validator：非 dict→全 0；只保留 `SCORE_KEYS` 五键；`int(value.get(key,0))` 失败取 0，然后 clamp 0..100；多余键被丢弃 |
| `target_knowledge_mapping` | `KnowledgeMapping` | `KnowledgeMapping()` | 缺失时默认全无对应映射 |

`SCORE_KEYS` 固定顺序：`材料基础价值`、`微观机理深度`、`工程应用价值`、`基础理论相关度`、`前沿学术价值`。读取旧版分析时，旧评分键兼容映射到基础理论相关度。

> `PaperAnalysis` 使用 Pydantic v2 默认 extra 行为（忽略未知字段）；读取旧 analysis JSON 时缺失字段由默认值补齐。当前 `analyze_one_paper` 会 `setdefault` 来源字段，`fallback()` 使用失败占位文本、`score=0`、`score_breakdown` 全 0、`target_knowledge_mapping=KnowledgeMapping(**DEFAULT_MAPPING)`。**fallback 目前没有 status 字段**，与成功结果无法仅凭 schema 区分（P0-3 待修）。

### 2.6 analysis.json（历史分析档案）

```json
{
  "generated_at": "2026-08-10T23:24:03",
  "count": 5,
  "papers": [ { "...": "PaperAnalysis.model_dump() 的全部字段" } ]
}
```

- 写出：`main.save_analysis_json()`；`papers` 为 `analysis_to_dict(item)`（优先 `model_dump()`）。
- 文件名 `{timestamp}_analysis.json`，位于 `reports/`。
- 旧数据兼容：审计 27 份根目录历史 analysis 共 120 篇，**50 篇**缺 `publisher`/`category`/`priority`/`doi`/`source`，**5 篇**缺 `learning_order`；无未知字段。通过 Pydantic 读取可用默认值补齐；裸 JSON 消费方必须容忍缺字段。
- 当前无代码读取这些历史 analysis（仅测试/报告生成时用内存对象）。

## 3. `config/` 配置文件

### 3.1 `config/sources.json`

顶层 `{"sources": [SourceConfig, ...]}`。当前 14 个，全部 `enabled=true`：Level 2 两个、Level 3 三个、Level 4 八个、Level 5（arXiv）一个。字段见 2.2。`category` 必须使用中文全角的层级字符串（见 architecture.md 5.1）。新增普通 RSS 源流程见 `.dsh/skills/add-paper-source/SKILL.md`。

### 3.2 `config/stable_knowledge.json`

顶层 `{"nodes": {termName: Node}}`。当前 **160** 个节点，全部有 11 个字段：

| 字段 | 类型 | 说明/现状 |
|---|---|---|
| `name` | str | 与 key 相同；value 内也有冗余 name |
| `definition` | str | 教材定义/整理定义 |
| `memorization` | str | 旧版学习说明，隐藏于日报 |
| `chapter` | str | "第 N 章 …" 教材章节名；当前来自 10 章 |
| `importance` | int | 当前 2/3/4/5 = 1/24/67/68；用于内部排序和展开深度，日报隐藏星级 |
| `children` | list[str] | 子知识点；引用不到节点时渲染仍显示纯文本。当前有 1 个悬空：`晶粒细化` |
| `related` | list[str] | 关联知识；当前 73 个名字不是 stable 节点（只展示文本，允许但需知悉） |
| `exam_points` | list[str] | 旧版学习要点，隐藏于日报 |
| `aliases` | list[str] | 别名（含英文）；别名索引对大小写不敏感，当前 `grain growth` 同时属于"晶体长大"和"晶粒长大"→后遍历覆盖，属已知数据问题 |
| `source` | str | 来源说明 |
| `status` | str | 当前全部 `reviewed_base` |

当前代码只读此文件，不写。由 `load_stable_knowledge()`（`load_json_object` → `nodes`）读取；`load_term_definitions()` 是不同结构，不能混用。

### 3.3 `config/term_definitions_sjtu.json`

顶层直接是 `{termName: {definition, memorization, chapter, importance, aliases, related, definition_source, needs_review}}`（没有 `nodes` 包装）。当前 **139** 条；`needs_review` 全部 `false`，`definition_source` 全部为"教材目录、关键词中英对照表及章节上下文整理版"。

- 该 139 个 term 全部也存在于 stable 的 160 节点中，且 `definition`/`memorization`/`chapter`/`importance`/`aliases` 当前逐项一致；stable 另有 21 个节点（如教材章节归纳/root 节点）。
- 读取：`load_term_definitions()`；用于 `term_stats()` 以及 stable 为空时的渲染/别名回退。
- 维护时两份数据必须同步对应项，避免漂移（见 maintain-knowledge-base skill）。

### 3.4 `config/knowledge_tree_sjtu.json`

顶层 `{章节名: 嵌套大纲对象}`，教材 10 章大纲。当前 10 个顶层章节 key，递归得到 26 个节点名，全部能在 stable 找到；顶层章节名与 stable 的 chapter 集合一致。**当前没有任何 Python 代码读取该文件**（审计确认）。它是教材大纲的人工参考/未来整合素材，不要误认为 `analyzer.ALLOWED_CHAPTERS` 的来源；两套章节字符串交集为空。

### 3.5 `config/frontier_knowledge.json`

顶层 `{"nodes": {displayName: FrontierNode}}`。当前只有 **1** 条：`Lomer-Cottrell Lock`（示例数据，`source_papers=[{title:"示例：…",link:"https://example.com/sample"}]`，`journals=["示例"]`，`count=4`，`first_seen=2026-06-19T00:28:19`，`last_seen=2026-06-19T00:52:14`，`status=pending_review`）。

字段（新节点由 `upsert_frontier_term` 用 `FRONTIER_SEEDS` 创建）：

| 字段 | 类型 | 说明 |
|---|---|---|
| `name` | str | 显示名（来自 seed["name"]）；它是 nodes 的 key |
| `definition` | str | 种子定义 |
| `source_papers` | list[{title,link}] | 来源论文；相同对象只追加一次 |
| `journals` | list[str] | 期刊名；去重追加 |
| `first_seen` / `last_seen` | str | 本地 ISO 秒；last_seen 每次 upsert 更新 |
| `related` | list[str] | 种子关联词 |
| `mapped_stable` | list[str] | 映射到的 stable 节点名；空时 `map_frontier_to_stable(term, context)` 取前 3 个匹配 |
| `status` | str | 当前新建为 `pending_review` |
| `confidence` | str | seed 的 confidence（默认 `medium`） |
| `count` | int | **当前每次渲染命中 seed 就 +1，不是唯一论文数**（P0-2 待修） |

种子硬编码在 `term_enhancer.FRONTIER_SEEDS`：`lomer-cottrell lock`、`suzuki segregation`、`stacking fault tetrahedron`（3 个）；只有命中种子才会创建 frontier 节点，其他 unknown 全部走 pending。

### 3.6 `config/pending_terms.json`

顶层 `{"terms": {rawTerm: PendingTerm}}`。当前 **156** 条，全部有 6 字段：

| 字段 | 类型 | 说明 |
|---|---|---|
| `term` | str | 与 key 相同；**以原始字符串为 key**，无大小写/词序归一 |
| `source_papers` | list[{title,link}] | 来源论文；title 非空且对象未出现过才追加 |
| `journals` | list[str] | 期刊名，去重追加 |
| `count` | int | 每调用一次 upsert 就 +1（**当前不按论文幂等**，存量 12 条 count > 去重来源论文数） |
| `first_seen` | str | 第一次创建时的本地 ISO 时间（已存在项不更新） |
| `status` | str | 当前全部 `pending_definition` |

- 当前数据有重复变体：`machine learning (机器学习)` / `Machine learning (机器学习)`；`Orowan强化 (Orowan strengthening)` / `Orowan strengthening (Orowan强化)`。前者大小写不同、后者词序不同，会被当成两条。
- 没有 `last_seen` 字段。pending **不会自动升级** stable，需人工审核后合并。当前 `sum(count)=180`；`first_seen` 范围 2026-06-19 至 2026-08-10。

### 3.7 `config/unknown_terms.json`（遗留）

顶层 `{"terms": {}}`，当前为空。`load_unknown_terms()`、`save_unknown_terms()`、`record_unknown_terms()` 仍存在，但 `record_unknown_terms` **无调用**；只有 `term_stats()` 读取它计数。若被手动调用，单条结构为 `{term, first_seen_at, sources:[{title,link}], status:"待补充"}`（与 pending 不同，不要混用）。当前主流程不会写它。

## 4. 运行产物与状态

### 4.1 `reports/index.csv`

- 格式：UTF-8 with BOM，`csv.DictWriter`，`newline=""`，首行表头，之后追加；当前只有 1 个开头 BOM（append 多次未重复插入 BOM）。
- 列（固定顺序）：`timestamp`, `title`, `score`, `link`, `chapter`, `concept`, `key_terms`。
  - `timestamp`：`%Y-%m-%d_%H%M%S`；`score`：整数文本；`chapter`/`concept` 来自 `target_knowledge_mapping`；`key_terms` 用 `" | "` 连接。
  - **当前没有 DOI 列**；新增列属 schema 变更，需考虑旧消费方。
- 当前 115 行、115 个不同 link、无重复行/空字段。缺少最早 run `2026-06-12_000034` 的 5 篇（见 §6）。
- 写入：`main.append_index()`（先检查 `exists` 再决定写表头；如果文件存在但为空则不写表头，是小边界）。

### 4.2 `reports/seen_papers.json`

```json
{
  "updated_at": "2026-08-10T23:24:03",
  "links": ["..."],
  "dois": ["..."],
  "titles": ["..."]
}
```

- `links`/`dois`/`titles` 均为排序后的去重列表。`dois` 小写；`titles` 由 `main.normalize_title_for_seen()` 归一（lower → 非 `[a-z0-9]` 连续替换为单空格 → strip）。当前 115 links、8 dois、70 titles。
- 写入：`main.save_seen_links()` 覆盖写；读取：`load_seen_state()`。若 JSON 解码失败静默返回空集合（风险 P0-5）。
- 兼容：旧格式可能是 link 列表（`load_seen_state` 把 list 当 links；`load_seen_links` 旧函数也支持 dict.links 或 list，但当前主流程不使用）。
- 当前已不一致：links 与 index 均为 115；titles 仅 70 条——审计发现缺少的 45 个归一化标题来自 2026-06-18 之前的运行。link 去重目前覆盖完整到 index；titles 去重对早期数据有缺口（见 §6）。

### 4.3 日报 Markdown（`reports/{timestamp}_daily_report.md` 与 `reports/daily_report.md`）

`report.render_report()` 产出纯文本（用 `"\n".join`），写出时 `utf-8-sig`。两文件内容相同（同一 `content`）。

结构（按当前 `render_report` 顺序）：

1. `# Material Paper Radar Daily Report (YYYY-MM-DD)`
2. `生成时间：...`、`入选论文数量：N`
3. `## 今日学习建议`
4. 空列表时 `今日未生成有效论文分析。`
5. 每篇：`## {idx}. {title}` → `来源：`、`层级：`、`DOI：`、`链接：`、`评分：{score}/100`
6. `### 论文摘要`、`### 推荐阅读顺序`、`### 研究问题`、`### 核心结论`
7. `### 材料基础知识树`（由 `render_material_tree_for_text` 生成；无命中时整节省略）
8. `### 材科基知识点`（由 `render_unified_knowledge_sections` 生成；可能为空并显示"未匹配到教材知识点。"）
9. 可选 `### 前沿术语`、`### 未收录术语`；`### 工程价值` 总会输出（为空则显示"未生成。"）
10. `### 标准知识点映射`（当前 `KnowledgeMapping` 对象恒为真，总会有）
11. 可选 `### 关键术语`（逐条 `- {term}`）、`### 评分拆解`（按 score_breakdown 顺序五条 `- {key}: {value}/100`）
12. `---` 分隔；每节后有空行。输出以 `"\n".join` 结尾，无额外强制换行。

渲染期间调用 term_enhancer 会有写知识的副作用（P0-2）。

### 4.4 日志

`logs/run.log`（`logging.FileHandler` 追加、无轮转）、`logs/latest_run.log`（run.bat 重定向 stdout/stderr，每次覆盖）、`logs/pip.log`、`logs/launcher.log`；`logs/` 被 `.gitignore` 忽略。测试/审计不应依赖日志目录在 Git 中。

## 5. 兼容性与变更规则

- **新增字段**：必须有默认值，并在 `docs/data_schema.md` 记录；对旧 analysis JSON 的读取测试要保留。删除/重命名必须提供迁移脚本、兼容读取期与用户批准。
- **`PaperAnalysis` 约束变更是行为变更**：如要强制 provenance 由 `Paper` 回填、给 fallback 增加状态字段，先协调 `analyzer.py`、`main.py`、`report.py`、测试与本文件。
- **不改旧数据正文**：`reports/*_daily_report.md`、历史 `*_analysis.json` 是审计轨迹；对账/回填只按批准方案进行，先备份。
- **知识库 JSON 修改**：保留 BOM/缩进，改后全部 `json.load(..., encoding='utf-8-sig')` 验证；stable 与 term_definitions 重叠项保持同步；见 `.dsh/skills/maintain-knowledge-base/SKILL.md`。
- **写入幂等性**：当前尚不满足（`count` 依赖调用次数），在 P0-2 修复前不要把 count 当作"唯一论文数"指标。

## 6. 审计快照中已知的数据不一致（2026-12-16，修复需单独批准）

| 观测 | 数值 / 事实 |
|---|---|
| 27 份根目录 analysis 的论文总数 | **120** |
| index 行数 / 去重 link / seen links | 115 / 115 / 115 |
| 缺失 run | `2026-06-12_000034`（analysis 5 篇，无 index 行；这 5 个 link 不在 seen） |
| seen.titles | 70 条；相对当前归一化索引标题 115 条缺 45 条（全部来自 2026-06-18 之前的运行） |
| 旧 analysis 字段缺失 | 50 篇缺 `publisher/category/priority/doi/source`，5 篇缺 `learning_order` |
| fallback | 3 条（2026-07-04_235820、2026-07-18_202154、2026-08-10_232256），3 条 link 均在 seen 中，score=0 |
| pending | 156 条，sum(count)=180，12 条 count > 去重 source_papers 数；大小写/词序变体重复 |
| frontier | 仅 `Lomer-Cottrell Lock` 示例，count=4 但仅 1 条示例论文；journals=["示例"] |
| stable | `grain growth` 别名碰撞；child `晶粒细化` 不存在；related 中 73 个名字不在 nodes |
| 历史 chapter 分布 | 全部命中当前 ALLOWED_CHAPTERS；`无对应基础知识点` 40、固态相变 26、线缺陷 23、…（120 条合计） |
| README 口径 | README 写"已分析论文 115 篇"；实际全部分析 120 篇（index 口径是 115） |

对账属于 P1-6 范围：必须先备份、先出只读差异报告，由用户选择是否回填/清理；不要自动化批量修改这些文件。
