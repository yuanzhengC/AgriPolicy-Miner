# AgriPolicy Miner 项目交接文档（HANDOFF）

> 最后更新：2026-12-26 ｜ 当前阶段：**阶段三（Streamlit Community Cloud 云端适配、安全审查与 GitHub 推送准备）已完成**

## 1. 项目简介与当前进度
**AgriPolicy Miner** 是面向农业经济管理专业的涉农政策文本挖掘与实证量化分析平台（《AI 在经济管理研究中的应用》课程结课项目）。

已完成事项：
- [x] **阶段一**：环境核验（`Python 3.14.9`、`Git 2.56.0`）、工程规范、`/handoff` 工作流与基础 MVP
- [x] **阶段二**：内置 **2020—2026 年共 7 份真实中央一号文件全文**；五模式全平台引擎（DeepSeek / Gemini / OpenAI GPT / 其他 OpenAI 兼容模型自定义 / 离线规则兜底）+ 自定义 Base URL + 缓存 + 快速熔断；Tab 2 自定义主题维度（`st.data_editor`）与 Tab 3 多套理论框架（三分法 / 四分法 / 自定义）；农经顶刊级 UI/图表、精准单点折线图 Tooltip 与 `run_app.bat` / `run_app.sh` 一键启动脚本
- [x] **阶段三·云端适配与安全审查**：新增 `packages.txt`（`fonts-wqy-zenhei`）、增强 Linux `/usr/share/fonts/` 递归扫描、`app.py` 首次打开自动加载 7 份一号文件、`.gitignore` 放行不含密钥的 `data/cache/*.json`、全仓安全扫描（0 密钥泄露）并生成完整 `README.md`；切换至 `main` 分支并关联 `https://github.com/yuanzhengC/AgriPolicy-Miner.git`

## 2. 本地与云端启动方式
- **Windows 一键启动**：双击 `run_app.bat`（macOS/Linux 执行 `bash run_app.sh`）
- **命令行启动**：`.\.venv\Scripts\streamlit.exe run app.py`（访问 `http://localhost:8501`）
- **Streamlit Cloud 部署**：仓库 `yuanzhengC/AgriPolicy-Miner`、分支 `main`、入口 `app.py`；云端自动安装 `packages.txt` 与 `requirements.txt`，打开页面即自动加载 7 年中央一号文件

## 3. 核心目录结构
- `packages.txt` / `requirements.txt`：Streamlit Cloud Linux 中文字体与跨平台 Python 依赖
- `README.md`：项目完整说明与部署文档（待替换为最终公网 URL）
- `.streamlit/config.toml` / `run_app.bat` / `run_app.sh`：农经森绿学术主题与一键验收启动脚本
- `app.py`：四标签页动态科研界面（默认自动加载 7 年一号文件，全链路动态联动）
- `src/`：`text_processor.py`、`quant_analyzer.py`、`llm_coder.py`、`visualizer.py`
- `data/`：`dicts/`、`sample_policies/`（2020–2026 一号文件）、`demo_mock/`、`cache/`（安全演示缓存可提交云端）

## 4. 已知问题与注意事项
- **安全红线**：`.env`、`.venv/`、`__pycache__/`、`*.pyc` 与 `.streamlit/secrets.toml` 均被 `.gitignore` 严格忽略；云端配置真实 API Key 请在 Streamlit Cloud `Settings -> Secrets` 中设置。
- **云端免 Key 演示缓存**：当前 `data/cache/` 中尚未生成 DeepSeek 缓存 JSON；如需老师在公网不填 Key 即看 DeepSeek 编码结果，可在本地跑通一次 DeepSeek 编码后 `git add data/cache/ && git commit && git push`。

## 5. 下一步待办事项（TODO）
1. 在 Streamlit Community Cloud 完成公网部署，获取正式在线演示 URL 并回填至 `README.md`；
2. （可选）在本地跑通一次 DeepSeek 快速/全量编码并推送安全缓存 JSON 至 `data/cache/`，提升公网免 Key 演示体验；
3. 截取最终云端与本地核心页面截图保存至 `docs/screenshots/`，完成结课论文与项目答辩材料。
