# AgriPolicy Miner 项目交接文档（HANDOFF）

> 最后更新：2026-12-25 ｜ 当前阶段：**阶段一已完成（MVP 可运行并通过端到端验证）**

## 1. 项目简介与当前进度
**AgriPolicy Miner** 是面向农业经济管理专业的涉农政策文本挖掘与量化分析系统（《AI 在经济管理研究中的应用》课程结课项目）。

已完成事项：
- [x] 环境核验：`Python 3.14.9`、`Git 2.56.0`，已创建 `.venv` 并安装全部依赖
- [x] 工程与记录规范：`.gitignore`、`.agents/rules/assignment-tracker.md`、`.agents/workflows/handoff.md`、`docs/ai_interaction_log.md`、`docs/screenshots/`
- [x] 农经专属 Skills：`agri-policy-coding`（Rothwell & Zegveld 三分法）与 `econ-report-writer`（农经学术报告规范）
- [x] 数据资产：`data/dicts/agri_dict.txt`（100+ 农经词）、`stopwords.txt`、3 份示例涉农政策（2022–2024）
- [x] 核心模块与界面：`src/text_processor.py`、`src/quant_analyzer.py`、`src/llm_coder.py`、`src/visualizer.py`、`app.py`
- [x] 端到端测试：模块测试、Streamlit AppTest（0 异常 0 告警）与本地 8501 端口启动验证通过

## 2. 本地环境与一键启动命令
在项目根目录 `c:\Users\86150\Desktop\AgriPolicy-Miner` 的 PowerShell 中执行：

```powershell
# 启动 Streamlit 应用
.\.venv\Scripts\streamlit.exe run app.py
```

- 默认本地访问地址：`http://localhost:8501`
- 如需接入真实大模型（DeepSeek / Gemini）：复制 `.env.example` 为 `.env` 填入密钥（`.env` 已被忽略，严禁提交 Git），或在侧边栏密码框临时输入。不填密钥时可直接用「离线规则兜底」模式演示。

## 3. 核心目录结构
- `app.py`：Streamlit 四标签页主界面（概览预处理 / 主题演化 / AI 政策工具编码 / 实证面板导出）
- `src/text_processor.py`：`.txt`/`.docx`/`.pdf` 读取、4 位年份正则提取、`jieba` 精准分词、条款切分
- `src/quant_analyzer.py`：六大农经维度词频与关注度占比、Stata 面板构建、Markdown 学术报告生成
- `src/llm_coder.py`：OpenAI SDK 统一对接 DeepSeek / Gemini + 离线规则兜底 + JSON/API 容错
- `src/visualizer.py`：Plotly 交互式趋势图/条形图/政策工具堆叠图 + 跨平台中文字体自适应词云
- `data/dicts/` & `data/sample_policies/`：农经自定义词典、停用词表与示例政策文本
- `.agents/`：规则文件、`handoff` 工作流与两大农经 Skills

## 4. 已知问题与注意事项
- **Streamlit 版本兼容**：本机安装版本为 `Streamlit 1.69.0`，已全部采用 `width="stretch"` 替代已弃用的 `use_container_width=True`，后续新增组件请沿用 `width="stretch"`。
- **词云字体**：当前 Windows 环境自动命中 `C:\windows\Fonts\msyh.ttc`；跨平台迁移若缺失中文字体，界面会优雅提示且不崩溃。
- **示例数据局限**：目前 `data/sample_policies/` 为 3 份教学演示短文本，正式实证分析前需替换为历年完整中央一号文件（如 2004–2025 年）。

## 5. 下一步待办事项（TODO）
1. 导入真实历年中央一号文件（`.txt` / `.docx` / `.pdf`），校验年份识别、词典覆盖度与六大维度趋势结果；
2. 配置本地 `.env`（`DEEPSEEK_API_KEY` 或 `GEMINI_API_KEY`），开展真实 LLM 政策工具三分法编码测试并对比离线规则一致性；
3. 根据实证需求扩展功能（如自定义维度词典编辑、TF-IDF / 政策相似度矩阵、人工抽样复核与 Kappa 检验、导出图表高清图片）；
4. 截取系统运行界面保存到 `docs/screenshots/`，结合导出的 `.csv`/`.md` 完善结课论文与项目 README。
