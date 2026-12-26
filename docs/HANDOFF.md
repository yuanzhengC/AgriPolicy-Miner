# AgriPolicy Miner 项目交接文档（HANDOFF）

> 最后更新：2026-12-26 ｜ 当前阶段：**阶段二（科研平台化升级）已完成，全面支持自定义主题维度与多套政策编码理论框架**

## 1. 项目简介与当前进度
**AgriPolicy Miner** 是面向农业经济管理专业的涉农政策文本挖掘与量化分析系统（《AI 在经济管理研究中的应用》课程结课项目）。

已完成事项：
- [x] **阶段一**：环境核验（`Python 3.14.9`、`Git 2.56.0`）、工程规范、`/handoff` 工作流与基础 MVP
- [x] **阶段二·真实语料与四引擎**：内置 **2020—2026 年共 7 份真实中央一号文件全文**（原示例备份于 `data/demo_mock/`）；支持 **DeepSeek / Gemini / OpenAI (GPT) / 离线规则兜底** + 自定义 Base URL、公文编号条款智能切分、实时进度条、本地缓存与 `401`/余额不足快速熔断
- [x] **阶段二·动态自定义主题维度（Tab 2）**：保留 6 大农经核心维度默认预设，支持通过 `st.data_editor` 自由增删编辑研究维度与中/英文逗号关键词，自动注入 `jieba` 重分词并动态联动折线图、每万字词频密度表、Tab 4 面板与 Stata `.do`
- [x] **阶段二·多理论编码框架（Tab 3）**：内置 **Rothwell & Zegveld 三分法（默认）**、**McDonnell & Elmore 四分法** 与 **自定义编码框架**（`st.data_editor`），实现动态 Prompt、缓存键框架哈希隔离、无 `KeyError` 离线兜底与动态堆叠图
- [x] **阶段二·动态实证导出（Tab 4）**：展示启用维度、理论框架、编码引擎与生成时间溯源，一键导出动态适配的 `.xlsx`、`.csv`（`utf-8-sig`）、`.do`（Stata 中文标签与趋势图脚本）与 `.md` 报告

## 2. 本地环境与一键启动命令
在项目根目录 `c:\Users\86150\Desktop\AgriPolicy-Miner` 的 PowerShell 中执行：

```powershell
.\.venv\Scripts\streamlit.exe run app.py
```

- 默认本地访问地址：`http://localhost:8501`
- 大模型密钥配置：复制 `.env.example` 为 `.env` 填入 `DEEPSEEK_API_KEY` / `GEMINI_API_KEY` / `OPENAI_API_KEY`（`.env` 与 `data/cache/*.json` 已被 `.gitignore` 忽略），或在侧边栏密码框临时输入。

## 3. 核心目录结构
- `app.py`：四标签页动态科研界面（概览预处理 / 自定义维度演化 / 多理论框架 AI 编码 / 动态 Stata 面板与 `.do` 导出）
- `src/text_processor.py`：`.txt`/`.docx`/`.pdf` 解析、年份提取、公文编号条款切分、均匀抽样与 `retokenize_documents()` 动态重分词
- `src/quant_analyzer.py`：动态主题维度每万字词频密度/占比、动态变量字典、动态 Stata 面板合并、`.do` 脚本与 Markdown 报告生成
- `src/llm_coder.py`：三模式理论框架（三分法/四分法/自定义）、动态 Prompt、框架哈希缓存隔离、四引擎调用与动态离线兜底
- `src/visualizer.py`：12 色学术色盘动态 Plotly 趋势图/高频词图/多框架政策工具堆叠图 + 跨平台中文字体自适应词云
- `data/sample_policies/`：2020—2026 年 7 份真实中央一号文件全文（`data/demo_mock/` 备份演示短文本；`data/cache/` 本地缓存）
- `.agents/skills/agri-policy-coding/SKILL.md`：已更新支持三分法、四分法与自定义框架编码规范

## 4. 已知问题与注意事项
- **Streamlit 1.69.0 兼容**：全项目统一使用 `width="stretch"`；Tab 3 类别筛选器以 `framework_hash` 为 key，防止切换理论框架时出现默认选项越界报错。
- **自定义维度与缓存说明**：修改自定义维度会实时重新分词更新 Tab 1/2/4；修改编码理论框架或类别定义会自动变更缓存键哈希，确保不会误读旧框架的 `data/cache/*.json`。
- **API 成本建议**：7 份一号文件全量深度模式共 229 条实质条款，首次调用真实大模型建议先用“快速精选模式”（56 条）验证，结果会自动缓存复用。

## 5. 下一步待办事项（TODO）
1. 使用真实 API Key（DeepSeek / Gemini / OpenAI）分别以三分法与四分法跑通 2020–2026 年中央一号文件编码，进行跨理论框架稳健性对比；
2. 截取自定义维度、四分法堆叠图与 Stata `.do` 导出等核心界面截图保存至 `docs/screenshots/`；
3. 编写面向课程答辩与复现的完整 `README.md`，并结合导出的 `.csv` / `.do` / `.md` 完善课程结课论文。
