# 🌾 AgriPolicy Miner · 涉农政策文本挖掘与实证量化分析平台

[![Streamlit App](https://static.shields.io/badge/Streamlit-Online%20Demo-2E6F40?logo=streamlit)](https://agripolicy-miner-kpsvbfd5dwqncssdvgkzcd.streamlit.app/)
[![Python](https://img.shields.io/badge/Python-3.9%2B-3B7A9E?logo=python)](https://www.python.org/)

> 《AI 在经济管理研究中的应用》课程结课项目 —— 面向农业经济管理实证研究的可自定义涉农政策文本挖掘、多理论政策工具 AI 编码与 Stata 面板自动生成平台。

- **公网在线演示地址（Streamlit Community Cloud）**：[https://agripolicy-miner-kpsvbfd5dwqncssdvgkzcd.streamlit.app/](https://agripolicy-miner-kpsvbfd5dwqncssdvgkzcd.streamlit.app/)
  > 提示：云端免费版如长时间无人访问会自动进入休眠状态，点击页面上的唤醒按钮（`Yes, get this app back up!`）等待约 20 秒即可恢复运行；支持多人并发访问，用户私有上传文档与 API Key 仅存于各自浏览器独立会话内存，绝不写入公共磁盘。
- **GitHub 仓库**：[https://github.com/yuanzhengC/AgriPolicy-Miner](https://github.com/yuanzhengC/AgriPolicy-Miner)

---

## 一、 核心功能亮点

1. **内置 2020—2026 年真实中央一号文件全文库（开箱即用）**
   - 采集自中国政府网（`gov.cn`）、生态环境部（`mee.gov.cn`）与共产党员网（`12371.cn`）权威公开页面，单篇 7,649–11,170 字，支持批量扩展上传 `.txt` / `.docx` / `.pdf` 文件并自动正则提取年份。
   - 内置 100+ 农经专业自定义词典（`data/dicts/agri_dict.txt`）与公文停用词表，智能识别“一、”“（一）”等公文条目标号切分实质政策条款。

2. **自定义主题维度与每万字词频密度演化（Tab 2）**
   - 保留 6 大农经核心维度（粮食安全与耕地保护、绿色低碳农业、数字乡村与智慧农业、新型经营主体与社会化服务、乡村产业与农民增收、农业科技与种业振兴）作为默认预设；
   - 支持通过表格编辑器自由增删任意研究维度与关键词，自动重分词并动态联动**每万字词频密度**（消除篇幅长度偏差）、高频词排行与 1600×900 高分辨率农经绿金词云。

3. **多理论政策工具框架 + 五模式全平台 AI 编码（Tab 3）**
   - 内置 **Rothwell & Zegveld 三分法（默认）**、**McDonnell & Elmore 四分法** 以及 **研究者自定义编码框架**；
   - 统一基于 OpenAI 兼容协议提供 5 种引擎模式：**DeepSeek**、**Gemini**、**OpenAI (GPT)**、**其他 OpenAI 兼容模型（自定义）**（无缝兼容通义千问、Kimi、智谱 GLM、硅基流动及本地 Ollama，本地 Ollama 的 API Key 填 `ollama` 即可）与无需 API Key 的**离线规则兜底模式**；
   - 内置**快速精选 / 全量深度**模式切换、`st.progress` 实时进度条、框架与模型哈希隔离的本地结果缓存（`data/cache/`）及 `401`/余额不足快速熔断提示。

4. **Stata 实证最后一公里直出（Tab 4）**
   - 面板数据与变量说明完全随当前自定义维度和编码理论框架动态生成，并标注编码引擎与生成时间溯源；
   - 一键导出 **Excel 多工作簿（`.xlsx`）**、**防 Windows Excel 乱码 CSV（`.csv`, `UTF-8-SIG`）**、**可直接运行的 Stata 实证代码（`.do`）** 以及 **农经学术风格 Markdown 报告（`.md`）**。

---

## 二、 本地快速启动

### 方式 A：一键启动脚本（推荐课程验收）
- **Windows**：直接双击项目根目录的 `run_app.bat`
- **macOS / Linux**：在项目根目录终端执行 `bash run_app.sh`

### 方式 B：手动命令行安装与运行
```powershell
# 1. 创建并激活虚拟环境
python -m venv .venv
.\.venv\Scripts\activate

# 2. 安装跨平台依赖
pip install -r requirements.txt

# 3. （可选）配置大模型 API Key，不配置也可使用离线规则兜底模式
copy .env.example .env
# 在 .env 中填入 DEEPSEEK_API_KEY / GEMINI_API_KEY / OPENAI_API_KEY（.env 已被 Git 忽略）

# 4. 启动应用
streamlit run app.py
```

启动后在浏览器访问 `http://localhost:8501`。

---

## 三、 项目目录结构

```text
AgriPolicy-Miner/
├── app.py                        # Streamlit 四标签页主界面（农经森绿学术风）
├── packages.txt                  # Streamlit Cloud Linux 中文字体依赖（fonts-wqy-zenhei）
├── requirements.txt              # 跨平台 Python 依赖清单
├── run_app.bat / run_app.sh      # Windows / macOS / Linux 一键启动脚本
├── .streamlit/config.toml        # 农经森绿学术主题配置
├── .env.example                  # 环境变量密钥占位符模板（绝不含真实密钥）
├── src/
│   ├── text_processor.py         # 多格式解析、年份提取、自定义词典分词与公文条款切分
│   ├── quant_analyzer.py         # 动态维度每万字词频密度、Stata 面板与 .do 脚本生成
│   ├── llm_coder.py              # 五模式引擎（含自定义 OpenAI 兼容）、多理论框架动态 Prompt、本地缓存与快速熔断
│   └── visualizer.py             # 学术期刊级 Plotly 图表与跨平台高分辨率中文词云
├── data/
│   ├── dicts/                    # 农经专业词典与停用词表
│   ├── sample_policies/          # 2020–2026 年 7 份真实中央一号文件全文
│   ├── demo_mock/                # 早期教学演示示例文本备份
│   └── cache/                    # 编码结果缓存目录（仅存公开条款分类结果，不含密钥）
└── docs/
    ├── HANDOFF.md                # 项目交接文档
    ├── ai_interaction_log.md     # 全周期真实 AI 辅助开发交互日志
    └── screenshots/              # 界面与图表截图目录
```

---

## 四、 Streamlit Community Cloud 部署说明

1. 登录 [Streamlit Community Cloud](https://share.streamlit.io/) 并关联 GitHub 仓库 `yuanzhengC/AgriPolicy-Miner`；
2. 分支选择 `main`，入口文件选择 `app.py`；
3. 云端将自动读取 `packages.txt` 安装 `fonts-wqy-zenhei` 中文字体与 `requirements.txt` 依赖，打开公网链接后自动载入 2020–2026 年 7 份中央一号文件全文；
4. 如需在云端默认启用大模型在线编码，可在 Streamlit Cloud 控制台 **Settings → Secrets** 中配置 `DEEPSEEK_API_KEY` / `OPENAI_API_KEY` / `GEMINI_API_KEY`（切勿将密钥写入仓库代码）。
