# AgriPolicy Miner 项目交接文档（HANDOFF）

> 最后更新：2026-12-26 ｜ 当前阶段：**阶段二已完成（7 年真实中央一号文件 + 四引擎 + 缓存 + Stata .do 导出均验证通过）**

## 1. 项目简介与当前进度
**AgriPolicy Miner** 是面向农业经济管理专业的涉农政策文本挖掘与量化分析系统（《AI 在经济管理研究中的应用》课程结课项目）。

已完成事项：
- [x] **阶段一**：环境核验（`Python 3.14.9`、`Git 2.56.0`）、工程记录与 `/handoff` 规范、双农经 Skills、基础 MVP 与首次提交
- [x] **阶段二·真实语料库**：原 3 份示例文本已备份至 `data/demo_mock/`；已从 `gov.cn` / `mee.gov.cn` / `12371.cn` 采集并核验 **2020—2026 年共 7 份真实中央一号文件全文**（单篇 7,649–11,170 字）至 `data/sample_policies/`
- [x] **阶段二·四引擎与长文本优化**：支持 **DeepSeek / Gemini / OpenAI (GPT) / 离线规则兜底** + 自定义 Base URL；实现公文编号条款智能切分（全量 229 条 / 精选 56 条）、`st.progress` 进度条、`data/cache/` 本地 JSON 缓存复用、API Key 自动 `.strip()` 与 `401`/余额不足快速熔断
- [x] **阶段二·农经科研升级**：新增六大维度**每万字词频密度**（`*_per_10k`），Tab 4 展示面板引擎溯源与生成时间，并支持一键下载可直接运行的 **Stata `.do` 脚本**

## 2. 本地环境与一键启动命令
在项目根目录 `c:\Users\86150\Desktop\AgriPolicy-Miner` 的 PowerShell 中执行：

```powershell
# 启动 Streamlit 应用
.\.venv\Scripts\streamlit.exe run app.py
```

- 默认本地访问地址：`http://localhost:8501`
- 大模型配置：复制 `.env.example` 为 `.env` 填入 `DEEPSEEK_API_KEY` / `GEMINI_API_KEY` / `OPENAI_API_KEY`（`.env` 与 `data/cache/*.json` 均已被 `.gitignore` 忽略），或在侧边栏临时输入（自动去空格、不落盘）；也可在“高级设置”填写任意 OpenAI 兼容自定义 Base URL。

## 3. 核心目录结构
- `app.py`：Streamlit 四标签页主界面（概览预处理 / 主题演化 / AI 政策工具编码与缓存 / 实证面板与 Stata `.do` 导出）
- `src/text_processor.py`：`.txt`/`.docx`/`.pdf` 解析、年份提取、`jieba` 精准分词、公文自然段/编号条款切分与均匀抽样
- `src/quant_analyzer.py`：六大维度词频、**每万字词频密度**、关注度占比、Stata 面板构建、`.do` 脚本与 Markdown 报告生成
- `src/llm_coder.py`：四引擎统一调用、自定义 Base URL、`data/cache/` 缓存读写、实时进度回调与 401/402 快速熔断
- `src/visualizer.py`：Plotly 维度趋势图/高频词图/政策工具堆叠图 + 跨平台中文字体自动检测词云
- `data/sample_policies/`：2020—2026 年 7 份真实中央一号文件全文（原示例备份于 `data/demo_mock/`）
- `data/cache/`：本地大模型编码结果 JSON 缓存目录（已被 Git 忽略）

## 4. 已知问题与注意事项
- **Streamlit 版本兼容**：本机为 `Streamlit 1.69.0`，全项目组件均采用 `width="stretch"`（不再使用已弃用的 `use_container_width=True`）。
- **API 成本提示**：7 份中央一号文件全量深度模式共 229 条实质条款（约 20 批），首次演示建议先用“快速精选模式”（56 条，约 5 批）验证效果；完成后会自动写入 `data/cache/` 免重复计费。
- **Stata 绘图中文兼容**：导出的 `.do` 脚本采用 UTF-8 编码，建议在 Stata 16+ 环境中运行以完美显示中文标签与图例。

## 5. 下一步待办事项（TODO）
1. 使用真实 API Key（DeepSeek / Gemini / OpenAI）对 2020–2026 年中央一号文件执行一次完整 LLM 政策工具编码，并对比离线规则与大模型的编码差异；
2. 截取系统四大核心页面高清截图保存至 `docs/screenshots/`，用于结课报告与项目展示；
3. 按需拓展高阶科研功能（如自定义维度词典可视化编辑、政策文本 TF-IDF/余弦相似度矩阵、人工抽样复核与 Cohen's Kappa 一致性检验）；
4. 编写完整项目 `README.md` 并结合导出的 `.csv` / `.do` / `.md` 撰写课程结课论文。
