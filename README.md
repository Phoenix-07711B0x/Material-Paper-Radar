# Material Paper Radar

每日自动抓取材料科学领域最新论文，用 LLM 进行两阶段筛选与深度分析，映射到《材料科学基础》教材知识点，生成面向考研复习的 Markdown 日报。

## 项目背景

材料科学研究生入学考试要求对经典教材知识点有深入理解，同时需要跟踪前沿研究动态。手动浏览 arXiv 和期刊网站耗时且容易遗漏重要论文。Material Paper Radar 解决这个问题：自动从 14 个学术信源抓取论文，用 LLM 筛选出与教材知识点相关的研究，生成带有知识映射和名词解释的每日报告。

## 核心功能

- **多源论文抓取**：arXiv API + 13 本材料科学期刊 RSS（Acta Materialia、Scripta Materialia、Progress in Materials Science 等）
- **LLM 两阶段分析**：初筛（标题+摘要快筛）→ 深度分析（微观机理、知识点映射、考研考点）
- **教材知识映射**：将论文内容映射到《材料科学基础》（上海交通大学出版社）6 大章节、160 个知识节点
- **术语解释增强**：139 个教材核心术语定义，自动识别论文中的术语并附上教材原文解释
- **三级知识库**：稳定知识层（教材术语）→ 前沿术语层（论文新术语）→ 待补充术语层（未收录术语）
- **DOI + 标题相似度去重**：跨信源去重，避免同一论文重复分析
- **结构化输出**：Markdown 日报 + JSON 分析档案 + CSV 索引

## 技术栈

| 类别 | 技术 |
|------|------|
| 语言 | Python 3.10+ |
| LLM | DeepSeek API（OpenAI SDK 兼容） |
| 数据验证 | Pydantic v2 |
| 数据获取 | arXiv API、RSS（feedparser）、requests |
| 数据处理 | JSON、CSV、Markdown |
| 配置管理 | python-dotenv |

## 系统架构

```text
arXiv API + 期刊 RSS
        │
        ▼
   论文去重（DOI + 标题相似度）
        │
        ▼
   LLM 初筛（标题+摘要 → 评分排序）
        │
        ▼
   LLM 深度分析（微观机理 + 知识点映射）
        │
        ▼
   术语增强（教材知识库匹配 + 名词解释）
        │
        ▼
   报告生成（Markdown 日报 + JSON + CSV）
```

## 项目成果

以下数据来自实际运行记录（2026-06-12 至 2026-08-10）：

- 已分析论文：115 篇
- 生成报告：27 份
- 数据源：14 个（1 个 arXiv + 13 本期刊）
- 教材知识节点：160 个
- 教材术语定义：139 条
- 期刊分层：Level 2（综述层）→ Level 3（Acta 层）→ Level 4（专业领域层）→ Level 5（预印本层）

## 快速开始

### 环境要求

- Python 3.10+
- Windows（run.bat 为 Windows 批处理；其他系统可直接 python main.py）

### 安装与运行

1. 克隆仓库
```bash
git clone https://github.com/Phoenix-07711B0x/Material-Paper-Radar.git
cd Material-Paper-Radar
```

2. 复制环境配置模板并填写 API Key
```bash
cp .env.example .env
# 编辑 .env，填入你的 DeepSeek API Key
```

3. 运行（Windows 双击 run.bat，或命令行执行）
```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python main.py
```

### 配置说明

在 .env 中修改参数：

| 参数 | 默认值 | 说明 |
|------|--------|------|
| DEEPSEEK_API_KEY | - | DeepSeek API 密钥 |
| DEEPSEEK_MODEL | deepseek-v4-flash | LLM 模型名称 |
| ARXIV_MAX_RESULTS | 8 | 候选论文数量 |
| REPORT_TOP_N | 5 | 日报最终保留论文数 |
| JOURNAL_SOURCES_ENABLED | true | 是否启用期刊 RSS |
| JOURNAL_MAX_RESULTS_PER_SOURCE | 2 | 每个期刊信源最大抓取数 |

## 项目结构

```text
Material-Paper-Radar/
├── main.py                 # 主流程编排
├── fetch_arxiv.py          # arXiv API 抓取
├── sources.py              # 期刊 RSS 抓取 + 去重
├── analyzer.py             # LLM 两阶段分析（Pydantic 验证）
├── report.py               # Markdown 报告生成
├── term_enhancer.py        # 术语增强 + 知识库管理
├── run.bat                 # Windows 一键启动脚本
├── requirements.txt        # Python 依赖
├── .env.example            # 环境变量模板
├── config/
│   ├── sources.json        # 期刊信源配置（14 个源）
│   ├── stable_knowledge.json    # 教材知识库（160 节点）
│   ├── term_definitions_sjtu.json  # 术语定义（139 条）
│   ├── knowledge_tree_sjtu.json # 章节知识树
│   ├── frontier_knowledge.json  # 前沿术语库
│   ├── pending_terms.json      # 待补充术语库
│   └── unknown_terms.json      # 未知术语记录
├── tests/
│   ├── test_sources.py     # 信源加载、RSS 解析、去重测试
│   └── test_term_enhancer.py  # 术语匹配测试
├── reports/                # 生成的报告（日报、JSON、CSV）
├── .dsh/skills/            # DSH 可复用工作流技能
├── AGENTS.md               # 开发守则与修改边界
├── docs/
│   ├── project_overview.md # 项目详细说明
│   ├── architecture.md     # 模块依赖、职责与数据流
│   ├── data_schema.md      # 数据结构与持久化规范
│   └── VERSIONING.md       # 版本管理约定
├── CHANGELOG.md            # 版本变更记录
└── LICENSE                 # MIT 许可证
```

## 日报字段

每篇论文包含以下分析维度：

- 论文摘要（一句话总结）
- 推荐阅读顺序
- 研究问题
- 核心机理
- 材科基知识点（含教材定义、章节、重要程度星级）
- 考研知识点
- 工程价值
- 标准知识点映射（章节名、具体概念、学术理由）
- 关键术语（英文术语 + 中文翻译 + 教材概念解释）
- 评分拆解（材料基础价值、微观机理深度、工程应用价值、考研大纲相关度、前沿学术价值）

## 测试

```bash
python -m unittest discover -s tests -v
```

## 开发文档

- [AGENTS.md](AGENTS.md)：开发守则、修改边界与测试要求
- [docs/architecture.md](docs/architecture.md)：模块依赖、职责、数据流与关键接口
- [docs/data_schema.md](docs/data_schema.md)：核心数据结构、字段约束与兼容规则
- `.dsh/skills/`：可复用工作流（`add-paper-source`、`maintain-knowledge-base`、`regression-test`）

## 版本管理

项目使用 Git 管理版本，稳定主线为 `main`。

- 变更记录：[CHANGELOG.md](CHANGELOG.md)
- 分支、提交与发布约定：[docs/VERSIONING.md](docs/VERSIONING.md)
- 当前发布版本：`v0.1.0`

## License

MIT
