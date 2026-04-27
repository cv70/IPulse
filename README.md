# IPulse - 个人IP全自动化运营系统

全自动化个人IP运营系统，覆盖**选题发现 → AI创作 → 多平台分发 → 数据分析**全链路。

![Python](https://img.shields.io/badge/Python-3.11+-blue.svg)
![LangChain](https://img.shields.io/badge/LangChain-0.3+-green.svg)
![License](https://img.shields.io/badge/License-MIT-yellow.svg)

## 特性

- **全自动化**：GitHub Actions 定时运行，无需人工干预
- **多平台支持**：插件架构，轻松扩展微博、小红书、YouTube等平台
- **多模型LLM**：LangChain统一抽象，支持Claude/GPT-4等模型
- **双语运营**：支持中英文内容，同时覆盖国内外平台
- **断点恢复**：每阶段checkpoint，崩溃后可从上次继续
- **内容审核**：质量门检查，防止低质量内容发布

## 系统架构

```
┌─────────────────────────────────────────────────────────────────────┐
│                     IPulse 内容管线                                   │
├─────────────────────────────────────────────────────────────────────┤
│  [选题发现]  →  [话题排名]  →  [内容生成]  →  [平台适配]  →  [质检]  →  [发布]  │
│     ↓            ↓              ↓              ↓            ↓         ↓        │
│  HN/知乎API    LLM评分      LangChain LCEL   Tweet适配    去重+长度   Twitter   │
│                                    ↑                               │
│                                    └── 状态存储: SQLite + Git       │
└─────────────────────────────────────────────────────────────────────┘
```

## 快速开始

### 1. 克隆项目

```bash
git clone https://github.com/cv70/IPulse.git
cd IPulse
```

### 2. 安装依赖

```bash
pip install -e .
```

### 3. 配置API密钥

```bash
cp .env.example .env
# 编辑 .env 填入你的API密钥
```

**必需的环境变量**：

| 变量 | 说明 |
|------|------|
| `OPENAI_API_KEY` | OpenAI API密钥 |
| `ANTHROPIC_API_KEY` | Anthropic API密钥 |
| `TWITTER_CONSUMER_KEY` | Twitter API Consumer Key |
| `TWITTER_CONSUMER_SECRET` | Twitter API Consumer Secret |
| `TWITTER_ACCESS_TOKEN` | Twitter Access Token |
| `TWITTER_ACCESS_TOKEN_SECRET` | Twitter Access Token Secret |

### 4. 初始化数据库

```bash
python -m ipulse.cli init
```

### 5. 干跑测试（不实际发布）

```bash
python -m ipulse.cli run --persona tech_ai --dry-run
```

### 6. 查看输出

```bash
cat output/dry_run/*.txt
```

## 使用方法

### CLI 命令

```bash
# 完整管线（发现→生成→发布）
python -m ipulse.cli run --persona tech_ai

# 仅发现选题
python -m ipulse.cli discover --source all

# 仅生成内容（指定阶段）
python -m ipulse.cli run --persona tech_ai --stage generate

# 发布（跳过发现和生成，使用已存储的选题）
python -m ipulse.cli run --persona tech_ai --stage publish

# 生成分析报告
python -m ipulse.cli analytics --output output/reports/
```

### Personas（人设）

| 人设 | 语言 | 领域 | 内容类型 |
|------|------|------|----------|
| `tech_ai` | 英文 | AI/科技/创业 | Tweet |
| `biz_invest` | 中文 | 商业/投资/VC | Tweet |

### 干跑 vs 真实发布

```bash
# 干跑模式（输出到 output/dry_run/）
python -m ipulse.cli run --dry-run

# 真实发布到Twitter
python -m ipulse.cli run --dry-run false
```

## GitHub Actions 自动运行

项目配置了三个自动化工作流：

### 1. Daily Content Pipeline
- **触发**：每天 8:00、14:00、20:00 (UTC)
- **功能**：完整管线运行（发现→生成→发布）
- **手动触发**：GitHub Actions → daily-content.yml → Run workflow

### 2. Hourly Topic Discovery
- **触发**：每2小时
- **功能**：仅发现选题，存储供后续使用
- **手动触发**：GitHub Actions → hourly-discover.yml → Run workflow

### 3. 配置Secrets

在 GitHub 仓库 Settings → Secrets and variables → Actions 中配置：

```
OPENAI_API_KEY
ANTHROPIC_API_KEY
TWITTER_CONSUMER_KEY
TWITTER_CONSUMER_SECRET
TWITTER_ACCESS_TOKEN
TWITTER_ACCESS_TOKEN_SECRET
```

## 项目结构

```
IPulse/
├── .github/workflows/       # GitHub Actions 工作流
│   ├── daily-content.yml    # 每日内容管线
│   └── hourly-discover.yml  # 定时选题发现
├── config/                  # YAML配置文件
│   ├── personas/            # IP人设定义
│   │   ├── tech_ai.yaml     # 科技/AI人设
│   │   └── biz_invest.yaml  # 商业/投资人设
│   ├── platforms/           # 平台配置
│   │   └── twitter.yaml     # Twitter配置
│   ├── sources/             # 选题源配置
│   │   ├── hackernews.yaml  # HN配置
│   │   └── zhihu.yaml       # 知乎配置
│   ├── models.yaml          # LLM模型配置
│   ├── schedule.yaml        # 调度配置
│   └── app.yaml             # 全局配置
├── src/ipulse/
│   ├── cli.py               # CLI入口
│   ├── pipeline/            # 管线编排
│   │   ├── orchestrator.py  # 主编排器
│   │   ├── stages.py        # 阶段定义
│   │   └── context.py       # PipelineContext
│   ├── discovery/           # 选题发现
│   │   ├── hackernews.py    # HN适配器
│   │   ├── zhihu.py         # 知乎适配器
│   │   └── aggregator.py    # 聚合器
│   ├── content/             # 内容生成
│   │   ├── generator.py     # LangChain生成器
│   │   ├── adapters/        # 平台适配器
│   │   └── quality.py       # 质量门
│   ├── publishing/          # 平台发布
│   │   ├── twitter.py       # Twitter发布器
│   │   ├── registry.py      # 平台注册表
│   │   └── dry_run.py       # 干跑发布器
│   ├── state/               # 状态管理
│   │   ├── database.py      # SQLite连接
│   │   └── repository.py    # 数据访问层
│   └── models/
│       └── factory.py       # LLM模型工厂
├── data/                    # 运行时数据
├── output/                  # 生成内容输出
├── pyproject.toml           # 项目配置
└── .env.example             # 环境变量模板
```

## 配置指南

### 更改LLM模型

编辑 `config/models.yaml`：

```yaml
tasks:
  content_generation:
    model: gpt-4o            # 改这里
    provider: openai
    temperature: 0.7
    fallback:
      model: claude-sonnet-4-20250514
      provider: anthropic
```

### 添加新人设

在 `config/personas/` 创建新YAML文件，例如 `crypto.yaml`：

```yaml
persona:
  name: crypto
  display_name: "IPulse Crypto"
  focus_area: "Cryptocurrency, DeFi, blockchain"
  keywords:
    - Bitcoin
    - Ethereum
    - DeFi
    - NFT
  system_prompt: |
    You are a knowledgeable crypto analyst...
  sources:
    - hackernews
```

### 添加新平台

1. 在 `config/platforms/` 创建配置
2. 在 `src/ipulse/publishing/` 创建实现类：

```python
from ipulse.publishing.base import BasePlatform, PublishResult
from ipulse.publishing.registry import PlatformRegistry

@PlatformRegistry.register("weibo")
class WeiboPlatform(BasePlatform):
    @property
    def name(self) -> str:
        return "weibo"

    async def authenticate(self) -> None:
        ...

    async def publish(self, content: str, ...) -> PublishResult:
        ...
```

### 更改调度时间

编辑 `.github/workflows/daily-content.yml` 中的 cron 表达式：

```yaml
on:
  schedule:
    # 每天 9am, 3pm, 9pm 北京时间
    - cron: '0 1,7,13 * * *'
```

## 数据模型

系统使用 SQLite 存储状态，数据库文件为 `data/ipulse.db`：

| 表 | 说明 |
|---|---|
| `topics` | 选题池（来源、热度、去重hash） |
| `content` | 内容（草稿、适配版本、质量分数） |
| `publications` | 发布记录（平台post_id、URL） |
| `metrics` | 互动指标（点赞、转发、曝光） |
| `pipeline_runs` | 管线运行日志 |

内容状态机：
```
DISCOVERED → SELECTED → DRAFTED → ADAPTED → QUALITY_CHECKED → PUBLISHED → ARCHIVED
```

## 扩展开发

### 添加新的选题源

继承 `BaseSource`：

```python
from ipulse.discovery.base import BaseSource, DiscoveredTopic

class MySource(BaseSource):
    @property
    def name(self) -> str:
        return "mysource"

    async def fetch(self, limit: int = 30) -> list[DiscoveredTopic]:
        # 实现选题抓取逻辑
        ...
```

### 添加新的内容适配器

继承 `BaseContentAdapter`：

```python
from ipulse.content.adapters.base import BaseContentAdapter

class ThreadAdapter(BaseContentAdapter):
    @property
    def name(self) -> str:
        return "thread"

    @property
    def platform(self) -> str:
        return "twitter"

    def adapt(self, draft_content: str, ...) -> str:
        # 将长文拆分为多条推文
        ...
```

## 故障排除

### 管线运行失败

1. 检查 GitHub Actions 日志
2. 确认 API 密钥已正确配置
3. 使用 `--dry-run true` 手动触发测试

### LLM调用失败

- 系统会自动尝试 fallback 模型
- 检查 `config/models.yaml` 中的模型配置
- 确认 API 密钥余额充足

### 内容质量不达标

- 调整 `config/personas/` 中的 `system_prompt`
- 修改 `config/app.yaml` 中的 `quality_threshold`

## 许可证

MIT
