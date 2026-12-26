# 历史核心代码 · 技术摘录

> **声明：本目录是历史版本的技术摘录，用于展示项目的核心实现与工程思路，不是当前完整运行版，也不是生产部署包。** 摘录自早期历史版本。原有的私人知识库、历史报告、个人学习数据、运行配置、凭据与本地自动化连接均不在本目录内；现行证据核验与云端模块也不在这套历史摘录内。历史代码不代表当前安全与可靠性水平。

## 代码结构

| 模块 | 主要实现 |
| --- | --- |
| [fetch_arxiv.py](fetch_arxiv.py) | 构建查询、获取预印本、结构化论文对象 |
| [sources.py](sources.py) | 期刊 RSS 解析、DOI 提取、标题相似度与跨源去重 |
| [analyzer.py](analyzer.py) | 两阶段模型分析、Pydantic 结构验证、知识映射、评分 |
| [term_enhancer.py](term_enhancer.py) | 名词别名匹配、基础/前沿术语与待审核概念分层 |
| [report.py](report.py) | 结构化分析转 Markdown、术语与知识映射呈现 |
| [main.py](main.py) | 历史运行编排、历史去重与报告索引；仅供代码阅读 |
| [demo.py](demo.py) | 人工构造的数据进行离线演示，不调用网络或模型 |

数据流：

```mermaid
flowchart LR
    A[期刊 RSS / arXiv] --> B[论文对象]
    B --> C[来源去重]
    C --> D[候选筛选]
    D --> E[结构化分析]
    E --> F[术语与知识映射]
    F --> G[Markdown 报告]
```

## 离线演示

在独立 Python 3.11/3.12 环境中：

```bash
cd core
python -m pip install -r requirements.txt
python demo.py
python -m unittest discover -s tests -v
```

演示只使用合成论文身份、假设性的描述、内存中的最小术语映射。无需 API Key，不发送数据，不生成本地历史记录。勿直接执行历史 main.py：该入口需要本展示版有意省略的业务配置和数据，历史网络逻辑也没有当前版本的全部防护。

历史代码遵循所附 [MIT License](LICENSE)。[返回项目主页](../README.md) · [当前功能更新日志](../CHANGELOG.md)
