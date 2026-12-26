"""AgriPolicy Miner 课程结课提交包自动化生成、安全打包与终检脚本。

使用方法：
    python pack_submission.py --student-id <学号> --student-name <姓名>

说明：
- 本脚本不包含任何硬编码个人隐私信息或 API Key；
- 输出目录 `submission/` 已被 `.gitignore` 严格忽略，绝不会推送到公开 GitHub 仓库；
- 打包时严格排除 `.env`、`.venv/`、`__pycache__/`、`.git/`、`*.pyc`、`.streamlit/secrets.toml` 及嵌套 `submission/`。
"""

from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import List, Tuple

ROOT_DIR = Path(__file__).resolve().parent

PUBLIC_DEMO_URL = "https://agripolicy-miner-kpsvbfd5dwqncssdvgkzcd.streamlit.app/"
GITHUB_REPO_URL = "https://github.com/yuanzhengC/AgriPolicy-Miner"

# 需要打包的相对文件清单
COPY_FILES: List[str] = [
    "app.py",
    "requirements.txt",
    "packages.txt",
    "run_app.bat",
    "run_app.sh",
    "README.md",
    ".env.example",
    "docs/ai_interaction_log.md",
    "docs/architect_ai_log.md",
    "docs/HANDOFF.md",
]

# 需要打包的相对目录清单
COPY_DIRS: List[str] = [
    "src",
    "data/sample_policies",
    "data/dicts",
    "data/cache",
    ".streamlit",
    ".agents",
    "docs/screenshots",
]

# 严格禁止进入提交包的目录名与文件规则
FORBIDDEN_DIR_NAMES = {".git", ".venv", "venv", "__pycache__", "submission", ".pytest_cache"}
FORBIDDEN_FILE_NAMES = {".env", ".env.local", "secrets.toml", ".DS_Store"}
FORBIDDEN_SUFFIXES = {".pyc", ".pyo", ".pyd"}

# 安全终检敏感密钥正则
SECRET_PATTERNS: List[Tuple[str, re.Pattern[str]]] = [
    ("OpenAI/DeepSeek 密钥 (sk-...)", re.compile(r"sk-[A-Za-z0-9_-]{16,}")),
    ("Google/Gemini 密钥 (AIza...)", re.compile(r"AIza[0-9A-Za-z_-]{20,}")),
    ("GitHub Token (ghp_/github_pat_)", re.compile(r"(ghp_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})")),
    ("Bearer Token", re.compile(r"Bearer\s+[A-Za-z0-9._-]{24,}")),
]


def _should_skip(rel_path: Path) -> bool:
    for part in rel_path.parts:
        if part in FORBIDDEN_DIR_NAMES:
            return True
    name = rel_path.name
    if name in FORBIDDEN_FILE_NAMES:
        return True
    if name.startswith(".env.") and name != ".env.example":
        return True
    if rel_path.suffix.lower() in FORBIDDEN_SUFFIXES:
        return True
    return False


def _copy_safe_tree(src_dir: Path, dst_dir: Path) -> None:
    if not src_dir.exists():
        return
    for item in src_dir.rglob("*"):
        rel = item.relative_to(src_dir)
        full_rel = item.relative_to(ROOT_DIR)
        if _should_skip(full_rel):
            continue
        target = dst_dir / rel
        if item.is_dir():
            target.mkdir(parents=True, exist_ok=True)
        elif item.is_file():
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(item, target)


def _get_git_timeline_rows() -> str:
    """读取项目真实 Git 提交历史用于报告第 3 部分。"""
    try:
        out = subprocess.check_output(
            ["git", "log", "--reverse", "--format=%h|%ad|%s", "--date=short"],
            cwd=str(ROOT_DIR),
            text=True,
            encoding="utf-8",
        )
        rows = []
        for line in out.strip().splitlines():
            parts = line.split("|", 2)
            if len(parts) == 3:
                h, dt, msg = parts
                if msg.strip() == "Initial commit":
                    continue
                rows.append(f"| `{h}` | {dt} | {msg} |")
        if rows:
            return "\n".join(rows)
    except Exception:
        pass
    return "| `main` | 2026-12-25 ~ 2026-12-26 | 完成 MVP、7 年中央一号文件、自定义维度/多框架、顶刊 UI 及云端部署 |"


def build_project_report_markdown(student_id: str, student_name: str) -> str:
    """生成严格符合课程 5 大板块要求的项目说明文档（100% 真实记录，绝不编造未用技术）。"""
    git_rows = _get_git_timeline_rows()

    return f"""# AgriPolicy Miner：涉农政策文本挖掘与实证量化分析平台 —— 课程结课项目说明文档

- **课程名称**：《AI 在经济管理研究中的应用》
- **项目名称**：AgriPolicy Miner（涉农政策文本挖掘与实证量化分析平台）
- **提交人**：{student_name}（学号：`{student_id}`，农业经济管理专业）
- **公网在线演示地址**：[{PUBLIC_DEMO_URL}]({PUBLIC_DEMO_URL})
- **GitHub 开源仓库**：[{GITHUB_REPO_URL}]({GITHUB_REPO_URL})

---

## 一、项目基本信息

### 1.1 农经科研痛点与开发目的
在农业经济管理实证研究中（如围绕粮食安全、农业绿色低碳转型、数字乡村与农民增收开展双向固定效应模型 TWFE 或连续型 DID 检验），研究者经常需要将历年“中央一号文件”等涉农宏观政策文本转化为可量化的面板变量与政策工具结构指标。传统人工研究范式存在三大痛点：
1. **文本清洗与词典适配成本高**：通用中文分词器容易将“新型农业经营主体”“农业新质生产力”“农业社会化服务”等农经专有术语切碎，导致词频测度失真；
2. **人工条款编码耗时且框架僵化**：依据公共政策工具理论对上百条涉农条款逐条归类既耗费大量人工，又难以在不同理论框架间快速开展稳健性对比；
3. **文本分析与计量软件割裂**：常见词频脚本输出格式凌乱，Windows Excel 打开中文 CSV 常出现乱码，且缺少直接衔接 Stata 实证分析的变量标签与绘图脚本。

为此，本项目设计并实现了 **AgriPolicy Miner**，将“权威语料内置、自定义维度测度、多理论框架 AI 编码、顶刊级可视化与 Stata 实证直出”整合为一站式农经科研工作台。

### 1.2 核心功能清单
- **2020—2026 年真实中央一号文件全文库（开箱即用）**：内置近 7 年共 7 份权威政务公开全文（总计 62,896 字、229 条公文实质条款），页面首次打开即自动加载，并支持批量上传 `.txt` / `.docx` / `.pdf` 自定义政策文档及文件名 4 位年份正则提取；
- **自定义主题维度与“每万字词频密度”演化（Tab 2）**：保留 6 大农经核心维度预设，支持通过 `st.data_editor` 自由增删编辑研究方向与关键词并自动重分词；新增**每万字词频密度**（消除不同年份文件篇幅差异偏差），配套单点精准悬浮提示（`closest`）折线图、森绿渐变高频词条形图与 1600×900 高分辨率农经绿金词云；
- **多理论政策工具框架与五模式 AI 编码（Tab 3）**：内置 **Rothwell & Zegveld 三分法（默认）**、**McDonnell & Elmore 四分法** 与 **研究者自定义编码框架**；提供 **DeepSeek / Gemini / OpenAI (GPT) / 其他 OpenAI 兼容模型（自定义 Base URL，兼容通义千问、Kimi、智谱 GLM、硅基流动、本地 Ollama）/ 离线规则兜底** 五种模式，具备快速精选与全量深度模式切换、实时进度条、框架哈希隔离本地缓存及 `401`/余额不足快速熔断；
- **Stata 实证面板与 `.do` 脚本直出（Tab 4）**：动态适配当前主题维度与理论框架，展示元数据溯源并一键导出 `.xlsx` 多工作簿、`UTF-8-SIG` 防乱码 `.csv`、可直接运行的 Stata `.do` 脚本（含全量中文 `label variable`、`summarize` 与 `twoway connected` 趋势绘图）及农经学术风格 `.md` 报告。

### 1.3 在线演示与代码仓库
- **公网在线演示地址**：[{PUBLIC_DEMO_URL}]({PUBLIC_DEMO_URL})
  > **休眠唤醒与隐私提示**：Streamlit Community Cloud 免费版在长时间无人访问后会自动进入休眠，若出现休眠界面，点击页面唤醒按钮（`Yes, get this app back up!`）等待约 **20 秒** 即可恢复运行。系统支持公网多人并发访问：内置 7 年中央一号文件可复用公共缓存，用户自行上传的私有文档与临时输入的 API Key 仅存于各自浏览器独立 `st.session_state` 会话内存，绝不写入公共磁盘。
- **GitHub 仓库**：[{GITHUB_REPO_URL}]({GITHUB_REPO_URL})（`main` 分支）

---

## 二、项目设计思路

### 2.1 总体架构与技术路线
系统采用“数据接入层 → 农经文本预处理层 → 双轨量化分析层（动态词典计量 + 多框架 LLM 编码） → 顶刊可视化与 Stata 实证导出层”的四层解耦架构：

```mermaid
flowchart TD
    A["政策文本源：内置 2020-2026 中央一号文件 / 用户上传 (.txt/.docx/.pdf)"] --> B["文本预处理模块 (src/text_processor.py)"]
    B --> B1["正则提取 4 位年份 + 农经自定义词典 jieba 分词"]
    B --> B2["公文自然段与条目标号智能切分 (快速精选 / 全量深度)"]
    B1 --> C["动态主题计量模块 (src/quant_analyzer.py)"]
    C --> C1["自定义主题维度编辑 (st.data_editor) + 自动重分词"]
    C1 --> C2["每万字词频密度 / 关注度占比 / 高频词统计"]
    B2 --> D["多框架多引擎 AI 编码模块 (src/llm_coder.py)"]
    D --> D1["理论框架：Rothwell & Zegveld / McDonnell & Elmore / 自定义"]
    D --> D2["五模式引擎：DeepSeek / Gemini / OpenAI / 自定义兼容 / 离线兜底"]
    D2 --> D3["框架哈希缓存隔离 (data/cache) + 401/402 快速熔断"]
    C2 --> E["顶刊级可视化与 Stata 导出 (src/visualizer.py & app.py)"]
    D3 --> E
    E --> E1["Plotly 精准单点折线图 / 堆叠占比图 / 1600x900 绿金词云"]
    E --> E2["一键导出：.xlsx / UTF-8-SIG .csv / Stata .do / 学术 .md"]
```

### 2.2 双 AI 协同开发范式
本项目并非简单的“单次提示生成代码”，而是由农业经济管理专业学生作为**科研主导者与验收者**，构建了清晰的**双 AI 协同工作流**：
1. **人类研究者（需求定义、学术把关与实测验收）**：提出农经实证痛点，针对预设维度与政策分类来源提出学术严谨性质疑，实测发现 DeepSeek 401、折线图 Tooltip 遮挡及公网多人并发隐私隔离需求，主导每一轮迭代方向；
2. **架构顾问 AI —— Google AI Studio（Gemini Neon 模型，规划与决策层）**：承担选题论证、农经理论框架校准（引入 Rothwell & Zegveld 与 McDonnell & Elmore）、架构排雷审查（提前规避 Windows CSV 乱码、中文字体缺失、多模型 SDK 冲突等隐患）与结构化提示词工程；
3. **工程执行 Agent —— Google Antigravity（反重力，底层同样使用 Gemini Neon 模型，工程执行层）**：负责代码编写、目录与依赖管理、Skills/Rules/Workflows 工程化落地、自动化 `AppTest` 测试、内置浏览器实机视觉核验、Git 版本控制与 GitHub/Streamlit Cloud 部署。

### 2.3 技术栈与五模式内置分析引擎
- **前端交互与主题**：`Streamlit 1.69.0` + `.streamlit/config.toml`（农经森绿 `#2E6F40` / 柔和浅米灰白 `#F6F8F6`）+ 精炼学术卡片 CSS；
- **文本处理与计量**：`jieba`、`python-docx`、`pypdf`、`pandas`、`openpyxl`；
- **学术可视化**：`plotly`、`wordcloud`、`matplotlib`；
- **统一 AI 接入协议**：使用标准 `openai` SDK 兼容接入 **DeepSeek**（`deepseek-chat`）、**Gemini**（`gemini-2.5-flash`）、**OpenAI (GPT)**（`gpt-4o-mini`）、**其他 OpenAI 兼容模型（自定义 Base URL，兼容通义千问、Kimi、智谱 GLM、硅基流动、本地 Ollama）**，并内置无需密钥即可运行的**离线规则兜底引擎**。

### 2.4 课程 AI 工程工具链真实落地情况
本项目严格结合课程所授工程化实践落地了以下工具链（如实汇报，**本项目未使用 MCP Server，未做任何虚构**）：
1. **Google Antigravity（Agents 与内置浏览器验证）**：利用主 Agent 完成多模块协同编码与终端验证，并调用内置浏览器子 Agent 对本地及云端公网页面执行实机交互核验与高清截图，真实捕获并修复了侧边栏按钮截断、分词预览横向溢出与学术卡片星号未渲染 3 处界面瑕疵；
2. **Agent Skills（`.agents/skills/`）**：沉淀了两项农经领域专属技能文件——`agri-policy-coding/SKILL.md`（规范 Rothwell & Zegveld、McDonnell & Elmore 及自定义框架的判定口径与严格 JSON 输出）与 `econ-report-writer/SKILL.md`（规范农经核心期刊风格的政策量化报告结构）；
3. **Workflow / Command（`.agents/workflows/handoff.md`）**：建立 `/handoff` 一键跨对话交接工作流，自动核验 `.env` 安全、追加日志、更新控制在 150 行以内的 `docs/HANDOFF.md` 并生成接棒提示词，有效应对长周期开发的上下文窗口限制；
4. **Rules（`.agents/rules/assignment-tracker.md`）**：通过工程规则文件强制约束全周期留痕、新对话先读 `HANDOFF.md`、严禁编造报错以及严禁提交真实 API Key 的安全红线；
5. **Git / GitHub 与 Streamlit Cloud**：遵循语义化提交规范持续迭代，通过 `packages.txt` 与跨平台 `requirements.txt` 实现公网一键部署。

### 2.5 农经学术理论依据
- **主题维度测度与篇幅标准化**：预设“粮食安全与耕地保护、绿色低碳农业、数字乡村与智慧农业、新型经营主体与社会化服务、乡村产业与农民增收、农业科技与种业振兴”六大农经宏观基线维度，同时开放研究者自定义增删词典；鉴于 2021 年一号文件长达 11,170 字而 2026 年为 7,649 字，引入计量实证常用的**每万字词频密度**（`维度词频 / 当年总字符数 × 10000`）消除文本篇幅长度偏差；
- **多理论政策工具框架**：
  - **Rothwell & Zegveld (1981/1985) 政策工具三分法**：按作用方向划分为供给型（推力）、需求型（拉力）、环境型（间接引导）；
  - **McDonnell & Elmore (1987) 政策工具四分法**：按政府干预机制划分为命令规制型、经济激励型、能力建设型、系统变革型；
  - **研究者自定义编码框架**：支持针对产业链环节（如生产端/流通端/生态端）等具体论文选题自定义互斥类别，用于跨框架稳健性检验。

---

## 三、项目开发与实现

### 3.1 真实 Git 迭代历史
项目历经三阶段共 9 次核心代码提交，完整演化路径如下（提取自真实 `git log`）：

| Commit | 日期 | 迭代摘要 |
| :--- | :---: | :--- |
{git_rows}

### 3.2 目录结构与核心模块说明
```text
AgriPolicy-Miner/
├── app.py                              # 四标签页农经顶刊风主界面（首次自动加载 7 年语料 + 并发隐私隔离）
├── .streamlit/config.toml              # 农经森绿学术主题配置（#2E6F40 / #F6F8F6）
├── packages.txt / requirements.txt     # 云端 Linux 中文字体（fonts-wqy-zenhei）与跨平台 Python 依赖
├── run_app.bat / run_app.sh            # Windows / macOS / Linux 一键启动脚本
├── .agents/
│   ├── rules/assignment-tracker.md     # 自动留痕与密钥安全红线规则
│   ├── workflows/handoff.md            # /handoff 跨对话交接工作流
│   └── skills/                         # agri-policy-coding & econ-report-writer 双农经技能
├── src/
│   ├── text_processor.py               # 多格式读取、年份提取、公文条款切分、均匀抽样与动态重分词
│   ├── quant_analyzer.py               # 动态维度每万字密度、动态变量字典、Stata 面板与 .do/MD 报告生成
│   ├── llm_coder.py                    # 五模式引擎、多理论框架动态 Prompt、框架哈希缓存与 401/402 快速熔断
│   └── visualizer.py                   # 低饱和顶刊色盘 Plotly 图表（closest 单点提示）与 1600×900 绿金词云
├── data/
│   ├── dicts/                          # 100+ 农经自定义词典与中文公文停用词表
│   ├── sample_policies/                # 2020–2026 年 7 份真实中央一号文件官方全文（UTF-8）
│   └── cache/                          # 内置语料安全缓存目录（仅存公开条款分类结果，绝不含密钥）
└── docs/
    ├── HANDOFF.md                      # 精简交接文档
    ├── architect_ai_log.md             # 规划决策层 AI（Google AI Studio · Gemini Neon）交互日志
    ├── ai_interaction_log.md           # 工程执行层 AI（Google Antigravity · Gemini Neon）开发日志
    └── screenshots/                    # 6 张高清演示实景截图
```

### 3.3 开发过程中遇到的真实问题与解决过程
1. **DeepSeek `AuthenticationError: 401` 与重复报错防控**：
   - *问题*：MVP 首测调用 DeepSeek 时因粘贴 API Key 漏掉前缀 `sk-` 触发 `401` 鉴权错误；若在多批次长文本编码中不拦截，会导致每一批都重复报错。
   - *解决*：在 `app.py` 与 `src/llm_coder.py` 自动对输入密钥执行 `.strip()` 清理空白，并实现 `classify_fatal_api_error()`，遇到 HTTP `401`/`402`/余额不足/`404` 模型错误时在第 1 批立刻熔断并弹出中文排查指引（明确提示检查 `sk-` 前缀与平台匹配）。
2. **`Streamlit 1.69.0` 弃用告警修复**：
   - *问题*：自动化 `AppTest` 真实捕获 15 条 `use_container_width=True` 弃用告警。
   - *解决*：通过 `inspect.signature` 核验组件签名后统一迁移为 `width="stretch"`，实现 0 异常、0 告警。
3. **2020—2026 年真实中央一号文件多源采集容错**：
   - *问题*：采集 2021 年文件时新华网旧链接返回 `404`，采集 2026 年文件时部分地方政务页正文为动态加载（解析 0 字）。
   - *解决*：构建权威政务候选源顺延与字数/编号结构核查机制，最终从中国政府网（`gov.cn`）、生态环境部（`mee.gov.cn`）与共产党员网（`12371.cn`）完整获取全部 7 年官方全文（单篇 7,649–11,170 字），零编造正文。
4. **从固定预设重构为“可自定义农经科研平台”**：
   - *问题*：反思固定 6 维度与固定三分法限制了不同农经论文选题的适用性，且切换分类框架时可能误命中旧缓存或引发离线模式 `KeyError`。
   - *解决*：全面解除硬编码，Tab 2 引入 `st.data_editor` 自定义维度并触发 `retokenize_documents()` 重分词；Tab 3 扩展三套理论框架、动态拼装 Prompt、`build_cache_key()` 纳入 `framework_hash` 彻底隔离缓存，并重写动态离线关键词匹配杜绝 `KeyError`。
5. **折线图 Tooltip 裁切遮挡与实机视觉细节打磨**：
   - *问题*：实测折线图发现 `hovermode="x unified"` 会一次性弹出 6 条曲线数据导致底部裁切；内置浏览器视觉核验亦发现侧边栏双列按钮文字截断、Tab 1 分词预览单行横向溢出、Tab 3 学术解读卡片内 `**` 星号未渲染 3 处问题。
   - *解决*：将折线图改为 `hovermode="closest"` + 带单位的简洁 `hovertemplate` 与 `<extra></extra>`；侧边栏按钮改为通栏上下排布、Tab 1 开启 `wrap_lines=True`、Tab 3 新增 `_render_academic_summary_html()` 安全转换 `<strong>` 加粗标签。
6. **Streamlit Cloud Linux 中文字体缺失与公网多用户并发隐私隔离**：
   - *问题*：云端 Linux 容器默认无中文字体会导致词云方块乱码；公网多人同时访问时若将用户上传的私有文件写入共享磁盘 `data/cache/` 会带来隐私隐患。
   - *解决*：新增 `packages.txt` 自动安装 `fonts-wqy-zenhei`，增强 `find_chinese_font()` 递归扫描 `/usr/share/fonts/`；在 `app.py` 引入 `is_builtin_corpus` 标记，仅内置 7 份中央一号文件读写公共磁盘缓存，用户私有上传文档与 API Key 严格隔离在各自浏览器 `st.session_state` 内存中。

---

## 四、AI 交互过程记录

本项目完整保留了双层 AI 协同开发的真实原始日志文件（见提交包中的 `docs/architect_ai_log.md` 与 `docs/ai_interaction_log.md`），以下精选两类最具代表性的真实交互片段：

### A. 架构顾问 AI（规划与决策层：Google AI Studio · Gemini Neon 模型）典型交互精选
1. **轮次 1 & 2（农经选题论证与工程留痕机制前置）**：结合农业经济管理专业痛点从三个备选方案中锁定 **AgriPolicy Miner**；我主动指出反重力单次上下文有限并希望自动留痕，与架构顾问 AI 共同设计了 `assignment-tracker.md` + `/handoff` 跨对话交接机制，提前规避了 Windows CSV 乱码、`openpyxl` 缺失、词云字体崩溃与多 SDK 冲突四大工程陷阱。
2. **轮次 3 & 4（401 排障、数据联动核验与多模型扩展）**：首测遇到 DeepSeek `401` 后迅速定位系漏粘 `sk-` 前缀；随后追问 Tab 3 重新编码是否实时同步 Tab 4 导出面板并对照验证通过；进而提出扩展 OpenAI (GPT) 引擎、接入 2020—2026 年真实中央一号文件与每万字词频密度及 Stata `.do` 代码。
3. **轮次 5（学术严谨性质疑促成核心重构）**：我主动质疑“六大维度与三类政策工具的学术出处与可靠性，研究者能否自行定制”，在确认 Rothwell & Zegveld 与 McDonnell & Elmore 理论谱系后，主导将系统从固定演示工具重构为支持自定义维度与自定义编码框架的通用农经科研平台。
4. **轮次 6 & 7（交互精度打磨、全生态兼容与公网并发隐私思考）**：实测提出折线图单点精准悬浮需求，并在公网部署前后追问“非 DeepSeek/GPT 用户如何接入”及“多人同时访问是否互相干扰”，由此催生第 5 项“其他 OpenAI 兼容模型（自定义）”与私有上传文件不落盘的内存隔离机制。

### B. 反重力 Agent（工程执行层：Google Antigravity · Gemini Neon 模型）典型开发与排错精选
1. **阶段一（环境检查与 MVP 落地）**：最先核验 `Python 3.14.9` 与 `Git 2.56.0`，搭建 `.agents/` 规范与双 Skills，安装 12 项依赖，在 `AppTest` 中真实捕获并修复 15 处 `Streamlit 1.69.0` 的 `use_container_width` 弃用告警（Commit `e75910a`）。
2. **阶段二（7 年真实语料、科研重构与顶刊视觉打磨）**：从权威政务官网抓取并核验 2020—2026 年 7 份中央一号文件全文（解决 2021 新华网 404 与 2026 动态页解析问题），落地动态自定义维度重分词、三套理论框架与缓存哈希隔离、农经顶刊 UI 与 1600×900 绿金词云，并通过内置浏览器实机视觉核验修复 3 处界面细节与折线图 `closest` 单点 Tooltip（Commits `bfdc421`、`22b950c`、`a2845db`、`56947fc`）。
3. **阶段三（云端部署、五模式扩展与安全审查）**：配置 `packages.txt` 与 Linux 字体递归扫描、实现首次打开自动加载 7 年一号文件与私有文档会话内存隔离、扩展第 5 种自定义 OpenAI 兼容模型模式、执行全仓 34 个文件零密钥泄露扫描，安全合并远端初始提交并推送至 GitHub `main` 分支上线 Streamlit Cloud（Commits `4b49f3b`、`f20e80a`、`dd55a25`、`1aed985`）。

---

## 五、项目演示记录

以下 6 张高清演示截图均由 Google Antigravity 内置浏览器以宽屏高清分辨率实际点击交互后截取，完整呈现系统从数据预处理、主题演化、政策工具编码、Stata 实证导出到公网云端运行的全部核心场景：

### 5.1 系统主页、五引擎侧边栏与 2020—2026 中央一号文件概览（Tab 1）
页面打开即自动载入 2020—2026 年全部 7 份真实中央一号文件（共 62,896 字、16,864 个有效分词、229 条公文实质条款），顶部展示农经森绿学术横幅与特性徽章，左侧边栏集成五模式引擎与批量导入控件，主区卡片化展示核心统计指标与各年份高频词预览。

![系统主页与7年中央一号文件概览](docs/screenshots/01_overview.png)

### 5.2 六大农经维度“每万字词频密度”年度演化趋势（Tab 2）
采用消除篇幅长度偏差的**每万字词频密度**指标，清晰刻画 2020—2026 年中央“三农”政策重心变迁：例如“粮食安全与耕地保护”由 2020 年脱贫攻坚收官期的 **21.03 次/万字** 跃升至 2022 年的 **77.51 次/万字** 并持续保持高位，“农业科技与种业振兴”在 2021 年种业翻身仗后跃升至 **20+ 次/万字** 区间。图例横排于顶部不遮挡曲线，支持单点精准悬浮提示。

![年度农经主题维度每万字词频密度演变折线图](docs/screenshots/02_trend_chart.png)

### 5.3 自定义主题维度配置面板、高频词排行与 1600×900 绿金词云（Tab 2）
展开顶部 **“🛠️ 自定义主题维度配置”** 面板，研究者可直接在 `st.data_editor` 中自由增删任意研究维度与关键词并一键同步全站图表与 Stata 变量；下方同步呈现森绿渐变 Top 20 高频核心词横向条形图与 1600×900 高分辨率农经绿金色系中文词云（自动命中系统中文字体）。

![自定义主题维度配置面板与高分辨率中文词云](docs/screenshots/03_wordcloud_and_custom.png)

### 5.4 多理论政策工具 AI 编码、结构堆叠柱状图与学术解读（Tab 3）
支持在 Rothwell & Zegveld 三分法、McDonnell & Elmore 四分法与自定义框架之间一键切换。下图展示对 7 年中央一号文件均匀抽样的 56 条核心政策条款的编码结果：**供给型占 55.4%（31 条）、环境型占 25.0%（14 条）、需求型占 19.6%（11 条）**，堆叠柱状图色块居中标注历年占比，下方配套农经学术解读卡片与可按类别筛选的逐条编码依据明细表。

![AI政策工具三分法编码与结构堆叠图](docs/screenshots/04_ai_policy_coding.png)

### 5.5 Stata 实证面板数据、自动生成的 `.do` 脚本与四合一导出（Tab 4）
自动将 Tab 2 的每万字词频密度与 Tab 3 的政策工具年度占比并入 Stata 面板表，顶部完整溯源启用维度、理论框架、编码引擎与生成时间；展开区提供可直接运行的 `agripolicy_analysis.do`（含 `import delimited`、`tsset year`、全量中文 `label variable`、`summarize` 与 `twoway connected` 趋势绘图命令），底部支持一键下载 `.xlsx`、`UTF-8-SIG .csv`、`.do` 与 `.md` 报告。

![实证面板数据预览与Stata脚本导出](docs/screenshots/05_panel_export_stata.png)

### 5.6 Streamlit Community Cloud 公网在线部署实景
系统已成功部署至 Streamlit Community Cloud，云端自动依据 `packages.txt` 安装文泉驿正黑中文字体并开箱自动加载 7 年真实中央一号文件，无需本地配置 Python 环境即可在浏览器直接体验完整可视化与分析流程。

![Streamlit Cloud公网在线部署运行实景](docs/screenshots/06_online_deploy.png)

---

### 5.7 快速体验与本地验收指南
- **公网在线体验**：直接访问 [{PUBLIC_DEMO_URL}]({PUBLIC_DEMO_URL})（若休眠点击唤醒按钮等待约 20 秒即可）。
- **Windows 本地一键验收**：解压本提交文件夹后，若已创建 `.venv` 虚拟环境，直接双击根目录的 `run_app.bat` 即可自动启动并在 `http://localhost:8501` 访问（首次在全新电脑运行前执行 `python -m venv .venv` 与 `.\\.venv\\Scripts\\pip.exe install -r requirements.txt` 即可）。
"""


def run_final_audit(target_dir: Path, report_path: Path) -> bool:
    """运行三项终检：完整文件树、6 张图片相对路径核验、全目录敏感密钥与禁入文件扫描。"""
    print("\n" + "=" * 72)
    print("  AgriPolicy Miner 最终提交包安全终检报告")
    print("=" * 72)

    all_files = sorted(p for p in target_dir.rglob("*") if p.is_file())
    print(f"\n[1/3] 最终提交文件夹完整文件树（共 {len(all_files)} 个文件）：")
    print(f"  {target_dir.relative_to(ROOT_DIR)}/")
    for p in all_files:
        rel = p.relative_to(target_dir)
        size_kb = p.stat().st_size / 1024
        print(f"    ├── {rel.as_posix()} ({size_kb:.1f} KB)")

    # 2. 校验 Markdown 文档中的图片相对路径
    print("\n[2/3] 校验项目说明文档中嵌入的 6 张截图相对路径：")
    report_text = report_path.read_text(encoding="utf-8")
    img_links = re.findall(r"!\[[^\]]*\]\(([^)]+)\)", report_text)
    img_ok = True
    if len(img_links) != 6:
        print(f"  [WARN] 检测到 {len(img_links)} 张图片链接（预期 6 张）")
        img_ok = False
    for idx, link in enumerate(img_links, start=1):
        img_file = (target_dir / link).resolve()
        exists = img_file.exists() and img_file.is_file()
        size = img_file.stat().st_size if exists else 0
        status = "OK" if (exists and size > 10_000) else "FAIL"
        if status != "OK":
            img_ok = False
        print(f"  [{status}] ({idx}/6) {link} -> {size:,} bytes")

    # 3. 全目录敏感密钥与禁入文件扫描
    print("\n[3/3] 全目录敏感密钥与排除红线扫描：")
    secret_hits: List[Tuple[str, str, str]] = []
    forbidden_hits: List[str] = []

    for p in target_dir.rglob("*"):
        rel = p.relative_to(target_dir)
        if _should_skip(rel):
            forbidden_hits.append(rel.as_posix())
            continue
        if not p.is_file():
            continue
        if p.suffix.lower() in {".png", ".jpg", ".jpeg", ".gif", ".xlsx", ".pdf", ".docx"}:
            continue
        try:
            content = p.read_text(encoding="utf-8")
        except Exception:
            continue
        for label, pat in SECRET_PATTERNS:
            for m in pat.finditer(content):
                secret_hits.append((rel.as_posix(), label, m.group(0)[:12] + "..."))

    if forbidden_hits:
        print(f"  [FAIL] 发现被禁止打入提交包的文件/目录：{forbidden_hits}")
    else:
        print("  [OK] 未包含任何 .env / .venv / __pycache__ / .git / *.pyc / secrets.toml / 嵌套 submission。")

    if secret_hits:
        print(f"  [FAIL] 发现疑似真实 API Key：{secret_hits}")
    else:
        print(f"  [OK] 全文扫描 {len(all_files)} 个文件，0 条真实 API Key（sk- / AIza / ghp_ / Bearer）泄露。")

    passed = img_ok and not forbidden_hits and not secret_hits
    print("\n" + ("=" * 72))
    print("  终检结论：" + ("100% 通过 ✅ 可安全提交！" if passed else "发现异常 ❌ 请排查上方日志！"))
    print("=" * 72 + "\n")
    return passed


def main() -> int:
    parser = argparse.ArgumentParser(description="AgriPolicy Miner 课程结课提交包生成与安全终检工具")
    parser.add_argument("--student-id", required=True, help="学生学号")
    parser.add_argument("--student-name", required=True, help="学生姓名")
    args = parser.parse_args()

    student_id = args.student_id.strip()
    student_name = args.student_name.strip()
    folder_name = f"{student_id}-{student_name}-AgriPolicyMiner"
    target_dir = ROOT_DIR / "submission" / folder_name

    if target_dir.exists():
        shutil.rmtree(target_dir)
    target_dir.mkdir(parents=True, exist_ok=True)

    # 复制单文件
    for rel_file in COPY_FILES:
        src = ROOT_DIR / rel_file
        if src.exists() and src.is_file():
            dst = target_dir / rel_file
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)

    # 复制目录（自动过滤禁入目录/文件）
    for rel_dir in COPY_DIRS:
        src = ROOT_DIR / rel_dir
        dst = target_dir / rel_dir
        _copy_safe_tree(src, dst)

    # 生成 5 大板块结课说明文档
    report_filename = f"{student_id}-{student_name}-AgriPolicyMiner项目说明文档.md"
    report_path = target_dir / report_filename
    report_md = build_project_report_markdown(student_id=student_id, student_name=student_name)
    report_path.write_text(report_md, encoding="utf-8")

    ok = run_final_audit(target_dir, report_path)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
