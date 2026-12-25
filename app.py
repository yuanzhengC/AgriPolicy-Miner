"""AgriPolicy Miner —— 涉农政策文本挖掘与量化分析系统（Streamlit 主界面）。"""

from __future__ import annotations

import io
from typing import Any, Dict, List

import matplotlib.pyplot as plt
import pandas as pd
import streamlit as st

from src.llm_coder import (
    ENGINE_CONFIGS,
    code_policy_clauses,
    has_env_api_key,
    prepare_clause_records,
)
from src.quant_analyzer import (
    AGRI_DIMENSIONS,
    PANEL_VARIABLE_DICTIONARY,
    analyze_dimensions_by_year,
    compute_word_frequencies,
    ensure_dimension_words_loaded,
    generate_markdown_report,
    get_top_keywords_df,
    merge_tool_shares_into_panel,
)
from src.text_processor import (
    load_sample_documents,
    load_stopwords,
    process_document,
    read_text_from_bytes,
)
from src.visualizer import (
    generate_wordcloud_figure,
    plot_dimension_trends,
    plot_policy_tool_distribution,
    plot_top_keywords,
)

st.set_page_config(
    page_title="AgriPolicy Miner · 涉农政策文本挖掘与量化分析系统",
    page_icon="🌾",
    layout="wide",
    initial_sidebar_state="expanded",
)

# 轻量农经学术风格界面微调
st.markdown(
    """
    <style>
    .block-container { padding-top: 1.4rem; padding-bottom: 2.2rem; }
    .hero-banner {
        background: linear-gradient(135deg, #0F4C3A 0%, #1B6B4A 58%, #2E8B57 100%);
        color: #FFFFFF;
        padding: 1.25rem 1.5rem;
        border-radius: 12px;
        margin-bottom: 1.1rem;
    }
    .hero-banner h1 { margin: 0; font-size: 1.65rem; font-weight: 700; letter-spacing: 0.3px; }
    .hero-banner p { margin: 0.35rem 0 0; font-size: 0.95rem; opacity: 0.92; }
    .academic-card {
        background-color: #F6FBF8;
        border-left: 4px solid #1B6B4A;
        padding: 1rem 1.2rem;
        border-radius: 6px;
        line-height: 1.75;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


def _init_session_state() -> None:
    if "documents" not in st.session_state:
        st.session_state["documents"] = []
    if "data_source_label" not in st.session_state:
        st.session_state["data_source_label"] = "尚未加载数据"
    if "coding_result" not in st.session_state:
        st.session_state["coding_result"] = None
    if "selected_engine" not in st.session_state:
        st.session_state["selected_engine"] = "离线规则兜底"
    if "model_name_input" not in st.session_state:
        st.session_state["model_name_input"] = ENGINE_CONFIGS["离线规则兜底"]["default_model"]


def _sync_default_model() -> None:
    engine = st.session_state["selected_engine"]
    st.session_state["model_name_input"] = ENGINE_CONFIGS[engine]["default_model"] or ""


def _build_excel_bytes(
    panel_df: pd.DataFrame,
    dim_long_df: pd.DataFrame,
    top_words_df: pd.DataFrame,
    coded_df: pd.DataFrame | None,
) -> bytes:
    """生成多工作表 Excel 文件字节流。"""
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        panel_df.to_excel(writer, sheet_name="Stata实证面板", index=False)
        dim_long_df.to_excel(writer, sheet_name="六大维度年度演化", index=False)
        top_words_df.to_excel(writer, sheet_name="高频涉农词表", index=False)
        pd.DataFrame(PANEL_VARIABLE_DICTIONARY).to_excel(writer, sheet_name="变量定义说明", index=False)
        if coded_df is not None and not coded_df.empty:
            coded_df.to_excel(writer, sheet_name="AI政策工具编码明细", index=False)
    return output.getvalue()


def main() -> None:
    _init_session_state()
    ensure_dimension_words_loaded()

    # 顶部标题横幅
    st.markdown(
        """
        <div class="hero-banner">
            <h1>🌾 AgriPolicy Miner · 涉农政策文本挖掘与量化分析系统</h1>
            <p>面向农业经济管理实证研究：自动化政策分词 · 六大农经维度演化 · Rothwell &amp; Zegveld 政策工具 AI 编码 · Stata 实证面板一键导出</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # ==================== 左侧边栏 ====================
    with st.sidebar:
        st.header("⚙️ 模型与数据源配置")

        st.subheader("1. AI 编码引擎")
        engine = st.selectbox(
            "选择分析引擎",
            options=["DeepSeek", "Gemini", "离线规则兜底"],
            key="selected_engine",
            on_change=_sync_default_model,
            help="DeepSeek 与 Gemini 统一通过 OpenAI 兼容协议调用；不填 API Key 时可使用离线规则兜底模式直接演示。",
        )

        is_offline = engine == "离线规则兜底"
        model_name = st.text_input(
            "模型名称（可自定义修改）",
            key="model_name_input",
            disabled=is_offline,
            help="DeepSeek 默认 deepseek-chat；Gemini 默认 gemini-2.5-flash，可随时按需修改。",
        )

        api_key_input = ""
        if not is_offline:
            env_detected = has_env_api_key(engine)
            api_key_input = st.text_input(
                f"{engine} API Key",
                type="password",
                value="",
                placeholder="留空则自动读取本地 .env 环境变量" if env_detected else "请输入 API Key（不落盘、不回显）",
                help="出于安全规范，程序优先读取 .env 中的密钥但绝不回显明文；若在此填写则临时覆盖本次会话。",
            )
            if env_detected and not api_key_input:
                st.success(f"已检测到本地 .env 中的 {engine} 密钥（安全隐藏不回显）。")
            elif api_key_input:
                st.info("将使用本次临时输入的 API Key 进行调用。")
            else:
                st.warning(f"未检测到 {engine} 密钥。运行时若未填写将自动降级为离线规则兜底模式。")
        else:
            st.info("当前为【离线规则兜底模式】，无需 API Key 即可完整演示政策工具三分法编码与学术解读。")

        max_clauses_per_doc = st.slider(
            "单文件最大编码条款数",
            min_value=5,
            max_value=30,
            value=12,
            step=1,
            help="控制每份政策参与 AI 编码的条款上限，兼顾速度与 API 成本。",
        )

        st.divider()
        st.subheader("2. 政策文本导入")

        uploaded_files = st.file_uploader(
            "批量上传涉农政策文件",
            type=["txt", "docx", "pdf"],
            accept_multiple_files=True,
            help="建议文件名包含 4 位年份（如 2024_中央一号文件.pdf），系统将自动提取年份。",
        )

        col_btn1, col_btn2 = st.columns(2)
        load_sample_clicked = col_btn1.button("📂 一键加载示例数据", width="stretch", type="primary")
        clear_clicked = col_btn2.button("🗑️ 清空数据", width="stretch")

        if clear_clicked:
            st.session_state["documents"] = []
            st.session_state["coding_result"] = None
            st.session_state["data_source_label"] = "尚未加载数据"
            st.rerun()

        if load_sample_clicked:
            sample_docs = load_sample_documents()
            if sample_docs:
                st.session_state["documents"] = sample_docs
                st.session_state["coding_result"] = None
                st.session_state["data_source_label"] = f"内置示例政策（{len(sample_docs)} 份）"
                st.success(f"已加载 {len(sample_docs)} 份示例涉农政策！")
            else:
                st.error("未在 data/sample_policies/ 目录找到示例文件。")

        if uploaded_files:
            stopwords = load_stopwords()
            parsed_docs: List[Dict[str, Any]] = []
            errors: List[str] = []
            for uf in uploaded_files:
                try:
                    raw_text = read_text_from_bytes(uf.name, uf.getvalue())
                    parsed_docs.append(process_document(uf.name, raw_text, stopwords=stopwords))
                except Exception as exc:
                    errors.append(f"{uf.name}: {exc}")
            if parsed_docs:
                parsed_docs.sort(key=lambda d: (d["year"] is None, d["year"] or 9999, d["filename"]))
                # 仅当上传集合变化时重置旧编码缓存
                new_sig = [(d["filename"], d["char_count"]) for d in parsed_docs]
                old_sig = [(d["filename"], d["char_count"]) for d in st.session_state["documents"]]
                if new_sig != old_sig:
                    st.session_state["coding_result"] = None
                st.session_state["documents"] = parsed_docs
                st.session_state["data_source_label"] = f"用户上传政策（{len(parsed_docs)} 份）"
            for err in errors:
                st.error(f"文件解析失败 — {err}")

        st.divider()
        st.caption(f"当前数据源：{st.session_state['data_source_label']}")
        st.caption("数据安全提示：所有分析均在本地执行，绝不写入或上传你的 .env 密钥。")

    # ==================== 主区域 ====================
    docs: List[Dict[str, Any]] = st.session_state["documents"]

    if not docs:
        st.info("👈 请先在左侧边栏点击 **「一键加载示例数据」** 快速体验完整流程，或批量上传你的历年涉农政策文件（支持 `.txt` / `.docx` / `.pdf`）。")
        with st.expander("查看 AgriPolicy Miner 内置的六大农经研究维度", expanded=True):
            dim_preview = pd.DataFrame(
                [
                    {
                        "农经核心维度": dim_name,
                        "Stata 变量前缀": meta["code"],
                        "代表性关键词（节选）": "、".join(meta["keywords"][:10]),
                    }
                    for dim_name, meta in AGRI_DIMENSIONS.items()
                ]
            )
            st.dataframe(dim_preview, width="stretch", hide_index=True)
        return

    # 预先计算面板与维度统计
    panel_df, dim_long_df = analyze_dimensions_by_year(docs)
    top_words_all_df = get_top_keywords_df(docs, top_n=50)
    coding_result = st.session_state.get("coding_result")
    coded_df = coding_result["df"] if coding_result else None
    export_panel_df = merge_tool_shares_into_panel(panel_df, coded_df)

    tab1, tab2, tab3, tab4 = st.tabs(
        [
            "📄 数据概览与预处理",
            "📈 主题演化与可视化",
            "🤖 AI 政策工具编码",
            "📊 实证面板导出",
        ]
    )

    # ---------- Tab 1: 数据概览与预处理 ----------
    with tab1:
        valid_years = sorted({d["year"] for d in docs if d.get("year") is not None})
        year_span = (
            f"{valid_years[0]}–{valid_years[-1]}"
            if len(valid_years) >= 2
            else (str(valid_years[0]) if len(valid_years) == 1 else "未识别")
        )
        total_chars = sum(d["char_count"] for d in docs)
        total_tokens = sum(d["token_count"] for d in docs)
        total_clauses = sum(d["clause_count"] for d in docs)

        c1, c2, c3, c4 = st.columns(4)
        c1.metric("政策文件数", f"{len(docs)} 份")
        c2.metric("覆盖年份", year_span)
        c3.metric("总字符数（去空白）", f"{total_chars:,} 字")
        c4.metric("有效分词 / 切分条款", f"{total_tokens:,} / {total_clauses}")

        st.subheader("已加载政策文件清单")
        meta_df = pd.DataFrame(
            [
                {
                    "文件名": d["filename"],
                    "提取年份": d["year"] if d["year"] is not None else "未识别",
                    "字符数": d["char_count"],
                    "有效分词数": d["token_count"],
                    "可编码条款数": d["clause_count"],
                    "高频词预览（Top 8）": " / ".join(
                        w for w, _ in compute_word_frequencies([d]).most_common(8)
                    ),
                }
                for d in docs
            ]
        )
        st.dataframe(meta_df, width="stretch", hide_index=True)

        st.subheader("单文档分词与条款切分预览")
        selected_filename = st.selectbox(
            "选择要查看预处理效果的政策文件",
            options=[d["filename"] for d in docs],
        )
        selected_doc = next(d for d in docs if d["filename"] == selected_filename)

        prev_col1, prev_col2 = st.columns([1, 1])
        with prev_col1:
            st.markdown("**清洗后分词预览（前 80 个有效词）**")
            st.code(" / ".join(selected_doc["tokens"][:80]), language=None)
        with prev_col2:
            st.markdown(f"**切分条款预览（共 {selected_doc['clause_count']} 条，展示前 5 条）**")
            for i, cl in enumerate(selected_doc["clauses"][:5], start=1):
                st.markdown(f"{i}. {cl}")

    # ---------- Tab 2: 主题演化与可视化 ----------
    with tab2:
        st.subheader("六大农经核心维度年度演化趋势")
        metric_choice = st.radio(
            "选择纵轴量化指标",
            options=["关注度占比(%)", "词频", "六维内部占比(%)"],
            horizontal=True,
            help="“关注度占比(%)”= 维度词频 / 当年有效分词总数 × 100%，为农经文本实证常用口径。",
        )
        fig_trend = plot_dimension_trends(dim_long_df, metric_col=metric_choice)
        st.plotly_chart(fig_trend, width="stretch")

        st.divider()
        vis_col1, vis_col2 = st.columns([1.05, 1])

        with vis_col1:
            st.subheader("高频涉农核心词排行")
            top_n = st.slider("展示高频词数量", min_value=10, max_value=35, value=20, step=5)
            fig_bar = plot_top_keywords(top_words_all_df, top_n=top_n)
            st.plotly_chart(fig_bar, width="stretch")

        with vis_col2:
            st.subheader("涉农政策中文词云")
            year_options = ["全部年份"] + [str(y) for y in valid_years]
            wc_year_choice = st.selectbox("选择词云统计范围", options=year_options)
            target_year = None if wc_year_choice == "全部年份" else int(wc_year_choice)
            wc_freq = dict(compute_word_frequencies(docs, year=target_year))

            wc_fig, font_used, wc_warn = generate_wordcloud_figure(wc_freq, max_words=80)
            if wc_warn:
                st.warning(wc_warn)
            if wc_fig is not None:
                st.pyplot(wc_fig, width="stretch")
                plt.close(wc_fig)
                st.caption(f"自动检测中文字体：`{font_used}`")

    # ---------- Tab 3: AI 政策工具编码 ----------
    with tab3:
        st.subheader("Rothwell & Zegveld 政策工具三分法编码（供给型 / 需求型 / 环境型）")
        st.markdown(
            "系统将自动提取每份政策的核心条款，依据 `.agents/skills/agri-policy-coding/SKILL.md` 规范调用 "
            f"**{engine}**（模型：`{model_name}`）执行逐条编码并生成农经学术解读。"
        )

        clause_records = prepare_clause_records(docs, max_clauses_per_doc=max_clauses_per_doc)
        run_col1, run_col2 = st.columns([1.4, 2.6])
        with run_col1:
            run_coding = st.button(
                f"🚀 开始政策工具编码（共 {len(clause_records)} 条）",
                type="primary",
                width="stretch",
            )
        with run_col2:
            if coding_result:
                st.caption(f"最近一次运行引擎：{coding_result['engine_used']}")

        if run_coding:
            with st.spinner(f"正在使用 {engine} 对 {len(clause_records)} 条涉农政策条款进行分类编码..."):
                res = code_policy_clauses(
                    clause_records=clause_records,
                    engine=engine,
                    model_name=model_name,
                    api_key=api_key_input,
                )
                st.session_state["coding_result"] = res
                coding_result = res
                coded_df = res["df"]
                export_panel_df = merge_tool_shares_into_panel(panel_df, coded_df)

        if coding_result is None:
            st.info("点击上方按钮即可启动政策工具三分法编码（未配置 API Key 时可直接用“离线规则兜底”模式演示）。")
        else:
            if coding_result.get("warning"):
                st.warning(coding_result["warning"])

            res_df: pd.DataFrame = coding_result["df"]
            total_n = len(res_df)
            counts = res_df["工具大类"].value_counts() if not res_df.empty else {}

            m1, m2, m3, m4 = st.columns(4)
            m1.metric("已编码条款总数", f"{total_n} 条")
            for col_box, tool_label in zip((m2, m3, m4), ("供给型", "需求型", "环境型")):
                cnt = int(counts.get(tool_label, 0)) if total_n > 0 else 0
                pct = cnt / total_n * 100 if total_n > 0 else 0.0
                col_box.metric(f"{tool_label}工具", f"{cnt} 条", f"{pct:.1f}%")

            fig_tool = plot_policy_tool_distribution(res_df)
            st.plotly_chart(fig_tool, width="stretch")

            st.subheader("AI 农经学术解读")
            st.markdown(
                f'<div class="academic-card">{coding_result["academic_summary"]}</div>',
                unsafe_allow_html=True,
            )

            st.subheader("逐条政策工具编码明细表")
            filter_tool = st.multiselect(
                "按工具大类筛选",
                options=["供给型", "需求型", "环境型"],
                default=["供给型", "需求型", "环境型"],
            )
            filtered_df = res_df[res_df["工具大类"].isin(filter_tool)] if not res_df.empty else res_df
            st.dataframe(filtered_df, width="stretch", hide_index=True)

    # ---------- Tab 4: 实证面板导出 ----------
    with tab4:
        st.subheader("Stata 实证面板数据预览")
        st.markdown(
            "下表按年度汇总了文本规模、六大农经核心维度词频（`*_freq`）与政策关注度占比（`*_attn_pct`）；"
            "完成「AI 政策工具编码」后，三类政策工具的年度数量与占比也会自动并入面板。"
        )
        st.dataframe(export_panel_df, width="stretch", hide_index=True)

        with st.expander("查看变量定义说明与 Stata 读取示例代码"):
            st.dataframe(pd.DataFrame(PANEL_VARIABLE_DICTIONARY), width="stretch", hide_index=True)
            st.code(
                '* Stata 16+ 读取 AgriPolicy Miner 导出的 UTF-8-SIG CSV 面板数据\n'
                'import delimited "agripolicy_panel.csv", encoding("utf-8") clear\n'
                'tsset year\n'
                'summarize food_sec_attn_pct green_agri_attn_pct digital_rural_attn_pct agri_tech_attn_pct\n',
                language="stata",
            )

        st.subheader("一键导出研究数据与学术报告")
        excel_bytes = _build_excel_bytes(export_panel_df, dim_long_df, top_words_all_df, coded_df)
        # Windows Excel 防乱码：显式使用 utf-8-sig
        csv_bytes = export_panel_df.to_csv(index=False).encode("utf-8-sig")
        md_report = generate_markdown_report(
            docs=docs,
            panel_df=export_panel_df,
            dim_long_df=dim_long_df,
            top_words_df=top_words_all_df,
            coded_df=coded_df,
            academic_summary=coding_result["academic_summary"] if coding_result else None,
            coding_engine=coding_result["engine_used"] if coding_result else None,
        )
        md_bytes = md_report.encode("utf-8")

        dl1, dl2, dl3 = st.columns(3)
        dl1.download_button(
            label="📥 下载 Excel 工作簿 (.xlsx)",
            data=excel_bytes,
            file_name="agripolicy_analysis_pack.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            width="stretch",
        )
        dl2.download_button(
            label="📥 下载 Stata 面板 (.csv, UTF-8-SIG)",
            data=csv_bytes,
            file_name="agripolicy_panel.csv",
            mime="text/csv",
            width="stretch",
        )
        dl3.download_button(
            label="📥 下载学术分析报告 (.md)",
            data=md_bytes,
            file_name="agripolicy_academic_report.md",
            mime="text/markdown",
            width="stretch",
        )

        with st.expander("在线预览 Markdown 学术分析报告"):
            st.markdown(md_report)


if __name__ == "__main__":
    main()
