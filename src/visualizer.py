"""涉农政策量化可视化模块（农经学术顶刊风格 Plotly 图表 + 1600×900 农经绿金高分辨率词云）。"""

from __future__ import annotations

import os
import random
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import matplotlib
import matplotlib.pyplot as plt
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from wordcloud import WordCloud

matplotlib.use("Agg")

# 通用中文学术无衬线字体栈
JOURNAL_FONT_FAMILY = "Microsoft YaHei, PingFang SC, Noto Sans CJK SC, SimHei, sans-serif"

# Nature / 经管顶刊低饱和度专业色盘（最多 12 组不重复）
ACADEMIC_PALETTE = [
    "#2E6F40",  # 深森绿
    "#3B7A9E",  # 青灰蓝
    "#D4A03E",  # 大地金
    "#C86D51",  # 陶土橙
    "#5C6BC0",  # 靛青
    "#4DB6AC",  # 松石绿
    "#7E57C2",  # 学术紫
    "#8D6E63",  # 土壤褐
    "#546E7A",  # 岩板灰
    "#689F38",  # 禾苗青
    "#B85C5C",  # 砖红
    "#2A9D8F",  # 碧水青
]

# 经典政策工具类别语义配色（低饱和学术风；自定义类别自动从 ACADEMIC_PALETTE 顺延）
TOOL_COLOR_MAP = {
    "供给型": "#2E6F40",     # 深森绿
    "需求型": "#D4A03E",     # 大地金
    "环境型": "#3B7A9E",     # 青灰蓝
    "命令规制型": "#C86D51",  # 陶土橙
    "经济激励型": "#D4A03E",  # 大地金
    "能力建设型": "#2E6F40",  # 深森绿
    "系统变革型": "#5C6BC0",  # 靛青
}

# 农经绿金学术词云柔和色盘（杜绝杂乱荧光色）
_WORDCLOUD_AGRI_COLORS = [
    "#1E4D2B",  # 墨森绿
    "#2E6F40",  # 主森绿
    "#3C8252",  # 青翠绿
    "#4B7F5E",  # 鼠尾草绿
    "#3B7A9E",  # 青灰蓝（柔和点缀）
    "#B5862B",  # 沉稳麦穗金
    "#C99B3B",  # 暖大地金
    "#55755E",  # 灰松绿
]


def _agri_green_gold_color_func(
    word: str,
    font_size: int,
    position: Tuple[int, int],
    orientation: Optional[int],
    random_state: Optional[random.Random] = None,
    **kwargs: Any,
) -> str:
    """为高分辨率词云分配柔和雅致的农经绿金色系（高频大字偏深森绿，次高频协调过渡绿/金）。"""
    rng = random_state if random_state is not None else random
    if font_size >= 70:
        return rng.choice(["#1E4D2B", "#2E6F40", "#B5862B"])
    return rng.choice(_WORDCLOUD_AGRI_COLORS)


def find_chinese_font() -> Optional[str]:
    """自动检测 Windows / macOS / Linux 常见中文字体路径，并递归扫描 Linux /usr/share/fonts/ 目录。"""
    windir = Path(os.environ.get("WINDIR", r"C:\Windows"))
    candidate_paths: List[Path] = [
        # Windows 常见中文字体
        windir / "Fonts" / "msyh.ttc",
        windir / "Fonts" / "msyh.ttf",
        windir / "Fonts" / "msyhbd.ttc",
        windir / "Fonts" / "simhei.ttf",
        windir / "Fonts" / "simsun.ttc",
        windir / "Fonts" / "STZHONGS.TTF",
        windir / "Fonts" / "Deng.ttf",
        # macOS 常见中文字体
        Path("/System/Library/Fonts/PingFang.ttc"),
        Path("/System/Library/Fonts/STHeiti Medium.ttc"),
        Path("/System/Library/Fonts/STHeiti Light.ttc"),
        Path("/Library/Fonts/Songti.ttc"),
        Path("/System/Library/Fonts/Hiragino Sans GB.ttc"),
        # Linux / Streamlit Community Cloud 常见中文字体（含 packages.txt 安装的 fonts-wqy-zenhei）
        Path("/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc"),
        Path("/usr/share/fonts/wqy-zenhei/wqy-zenhei.ttc"),
        Path("/usr/share/fonts/truetype/wqy/wqy-microhei.ttc"),
        Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"),
        Path("/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc"),
        Path("/usr/share/fonts/noto-cjk/NotoSansCJK-Regular.ttc"),
        Path("/usr/share/fonts/truetype/droid/DroidSansFallbackFull.ttf"),
    ]

    for font_path in candidate_paths:
        if font_path.exists() and font_path.is_file():
            return str(font_path)

    # 兜底：递归扫描 Linux 系统字体目录，匹配 wqy-zenhei / NotoSansCJK / SourceHan 等中文字体
    preferred_tokens = (
        "wqy-zenhei",
        "wqy-microhei",
        "notosanscjk",
        "notoserifcjk",
        "sourcehansans",
        "droidsansfallback",
        "simhei",
        "msyh",
    )
    font_exts = {".ttc", ".ttf", ".otf"}
    for root_dir in (Path("/usr/share/fonts"), Path("/usr/local/share/fonts")):
        if not root_dir.exists():
            continue
        matched_paths: List[Tuple[int, Path]] = []
        try:
            for p in root_dir.rglob("*"):
                if not p.is_file() or p.suffix.lower() not in font_exts:
                    continue
                lower_name = p.name.lower()
                for prio, token in enumerate(preferred_tokens):
                    if token in lower_name:
                        matched_paths.append((prio, p))
                        break
        except OSError:
            continue
        if matched_paths:
            matched_paths.sort(key=lambda item: (item[0], str(item[1])))
            return str(matched_paths[0][1])

    return None


def plot_dimension_trends(
    dim_long_df: pd.DataFrame,
    metric_col: str = "每万字词频密度",
) -> go.Figure:
    """绘制学术期刊级主题维度年度演化交互式折线图（图例顶部横排、纯白底色、浅虚线网格）。"""
    if dim_long_df.empty:
        fig = go.Figure()
        fig.update_layout(title="暂无维度演化数据", paper_bgcolor="#FFFFFF", plot_bgcolor="#FFFFFF")
        return fig

    ordered_df = dim_long_df.sort_values(["年份数值", "维度"])
    dim_count = ordered_df["维度"].nunique()

    unit_formats = {
        "每万字词频密度": "%{y:.2f} 次/万字",
        "关注度占比(%)": "%{y:.2f}%",
        "维度内部占比(%)": "%{y:.2f}%",
        "六维内部占比(%)": "%{y:.2f}%",
        "词频": "%{y:.0f} 次",
    }
    val_fmt = unit_formats.get(metric_col, "%{y:.2f}")
    hover_tpl = f"<b>%{{fullData.name}}</b><br>年份：%{{x}}<br>{metric_col}：{val_fmt}<extra></extra>"

    fig = px.line(
        ordered_df,
        x="年份",
        y=metric_col,
        color="维度",
        markers=True,
        color_discrete_sequence=ACADEMIC_PALETTE,
        title=f"主题维度年度演化趋势（共 {dim_count} 个维度｜指标：{metric_col}）",
    )
    fig.update_traces(
        line=dict(width=2.6),
        marker=dict(size=8, line=dict(width=1.5, color="#FFFFFF")),
        hovertemplate=hover_tpl,
    )
    fig.update_layout(
        template="plotly_white",
        paper_bgcolor="#FFFFFF",
        plot_bgcolor="#FFFFFF",
        font=dict(family=JOURNAL_FONT_FAMILY, size=13, color="#1F2D24"),
        title=dict(
            font=dict(size=16, color="#1F2D24"),
            x=0.01,
            xanchor="left",
            y=0.97,
        ),
        xaxis=dict(
            title="政策年份",
            showgrid=False,
            showline=True,
            linecolor="#CBD5CE",
            linewidth=1.2,
            tickfont=dict(size=12, color="#334339"),
        ),
        yaxis=dict(
            title=metric_col,
            showgrid=True,
            gridcolor="#E6ECE7",
            griddash="dot",
            gridwidth=1,
            zeroline=False,
            showline=False,
            tickfont=dict(size=12, color="#334339"),
        ),
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.03,
            xanchor="left",
            x=0.0,
            title_text="",
            bgcolor="rgba(255,255,255,0)",
            font=dict(size=12, color="#1F2D24"),
        ),
        hovermode="closest",
        hoverlabel=dict(bgcolor="#FFFFFF", bordercolor="#CBD5CE", font=dict(family=JOURNAL_FONT_FAMILY, size=12.5, color="#1F2D24")),
        margin=dict(l=48, r=24, t=102, b=46),
        height=480,
    )
    return fig


def plot_top_keywords(top_words_df: pd.DataFrame, top_n: int = 20) -> go.Figure:
    """绘制农经森绿渐变高频核心词横向条形图（柱子右侧清晰标注词频）。"""
    if top_words_df.empty:
        fig = go.Figure()
        fig.update_layout(title="暂无高频词数据", paper_bgcolor="#FFFFFF", plot_bgcolor="#FFFFFF")
        return fig

    plot_df = top_words_df.head(top_n).sort_values("词频", ascending=True)
    max_freq = float(plot_df["词频"].max()) if not plot_df.empty else 10.0

    fig = px.bar(
        plot_df,
        x="词频",
        y="关键词",
        orientation="h",
        text="词频",
        color="词频",
        color_continuous_scale=["#CFE3D4", "#6EA57E", "#2E6F40"],
        hover_data={"占比(%)": ":.2f"},
        title=f"涉农政策高频核心词排行（Top {len(plot_df)}）",
    )
    fig.update_traces(
        textposition="outside",
        textfont=dict(size=12, color="#1F2D24", family=JOURNAL_FONT_FAMILY),
        marker_line_width=0,
        cliponaxis=False,
    )
    fig.update_layout(
        template="plotly_white",
        paper_bgcolor="#FFFFFF",
        plot_bgcolor="#FFFFFF",
        font=dict(family=JOURNAL_FONT_FAMILY, size=12.5, color="#1F2D24"),
        title=dict(font=dict(size=15.5, color="#1F2D24"), x=0.01, xanchor="left"),
        xaxis=dict(
            title="词频（次）",
            range=[0, max_freq * 1.16],
            showgrid=True,
            gridcolor="#E6ECE7",
            griddash="dot",
            zeroline=False,
            showline=True,
            linecolor="#CBD5CE",
        ),
        yaxis=dict(
            title="",
            showgrid=False,
            tickfont=dict(size=12, color="#1F2D24"),
        ),
        coloraxis_showscale=False,
        margin=dict(l=16, r=42, t=56, b=40),
        height=max(440, len(plot_df) * 24 + 92),
    )
    return fig


def plot_policy_tool_distribution(
    coded_df: pd.DataFrame,
    framework_name: str = "政策工具编码框架",
    category_order: Optional[List[str]] = None,
) -> go.Figure:
    """绘制学术期刊级政策工具结构堆叠柱状图（色块居中显示百分比标签，图例上方横排）。"""
    if coded_df.empty:
        fig = go.Figure()
        fig.update_layout(title="暂无政策工具编码数据", paper_bgcolor="#FFFFFF", plot_bgcolor="#FFFFFF")
        return fig

    temp = coded_df.copy()
    temp["年份标签"] = temp["年份"].astype(str)
    grouped = (
        temp.groupby(["年份标签", "工具大类"])
        .size()
        .reset_index(name="条款数")
    )
    totals = grouped.groupby("年份标签")["条款数"].transform("sum")
    grouped["占比(%)"] = (grouped["条款数"] / totals * 100).round(1)

    year_order = sorted(grouped["年份标签"].unique())
    observed_cats = list(grouped["工具大类"].dropna().unique())
    if category_order:
        tool_order = list(dict.fromkeys(list(category_order) + observed_cats))
    else:
        tool_order = observed_cats

    dynamic_color_map: Dict[str, str] = {}
    palette_idx = 0
    for cat in tool_order:
        if cat in TOOL_COLOR_MAP:
            dynamic_color_map[cat] = TOOL_COLOR_MAP[cat]
        else:
            dynamic_color_map[cat] = ACADEMIC_PALETTE[palette_idx % len(ACADEMIC_PALETTE)]
            palette_idx += 1

    fig = px.bar(
        grouped,
        x="年份标签",
        y="占比(%)",
        color="工具大类",
        barmode="stack",
        text=grouped["占比(%)"].map(lambda v: f"{v:.1f}%" if v >= 4.5 else ""),
        category_orders={"年份标签": year_order, "工具大类": tool_order},
        color_discrete_map=dynamic_color_map,
        hover_data={"条款数": True, "占比(%)": ":.1f"},
        title=f"{framework_name} 年度政策工具结构占比（%）",
    )
    fig.update_traces(
        textposition="inside",
        insidetextanchor="middle",
        textfont=dict(size=12, color="#FFFFFF", family=JOURNAL_FONT_FAMILY),
        marker=dict(line=dict(width=0.8, color="#FFFFFF")),
        width=0.58,
    )
    fig.update_layout(
        template="plotly_white",
        paper_bgcolor="#FFFFFF",
        plot_bgcolor="#FFFFFF",
        font=dict(family=JOURNAL_FONT_FAMILY, size=13, color="#1F2D24"),
        title=dict(font=dict(size=16, color="#1F2D24"), x=0.01, xanchor="left", y=0.97),
        xaxis=dict(
            title="政策年份",
            showgrid=False,
            showline=True,
            linecolor="#CBD5CE",
            linewidth=1.2,
            tickfont=dict(size=12, color="#334339"),
        ),
        yaxis=dict(
            title="工具占比（%）",
            range=[0, 102],
            showgrid=True,
            gridcolor="#E6ECE7",
            griddash="dot",
            zeroline=False,
            tickfont=dict(size=12, color="#334339"),
        ),
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.03,
            xanchor="left",
            x=0.0,
            title_text="",
            bgcolor="rgba(255,255,255,0)",
            font=dict(size=12.5, color="#1F2D24"),
        ),
        hoverlabel=dict(bgcolor="#FFFFFF", bordercolor="#CBD5CE", font=dict(family=JOURNAL_FONT_FAMILY, size=12)),
        margin=dict(l=48, r=24, t=96, b=46),
        height=450,
    )
    return fig


def generate_wordcloud_figure(
    word_freq: Dict[str, int],
    max_words: int = 85,
) -> Tuple[Optional[plt.Figure], Optional[str], Optional[str]]:
    """生成 1600×900 高分辨率学术中文词云（纯白底色 + 农经绿金色系），缺字体时优雅提示不崩溃。"""
    if not word_freq:
        return None, None, "当前筛选范围内没有可用于生成词云的有效词汇。"

    font_path = find_chinese_font()
    if not font_path:
        return (
            None,
            None,
            "未在当前操作系统中检测到常见中文字体（如微软雅黑 msyh.ttc、黑体 simhei.ttf 或苹方 PingFang.ttc），"
            "已自动跳过词云渲染以避免中文乱码或程序报错。您仍可正常使用上方的高频词排行图与维度趋势图。",
        )

    try:
        wc = WordCloud(
            font_path=font_path,
            width=1600,
            height=900,
            background_color="#FFFFFF",
            max_words=max_words,
            max_font_size=148,
            min_font_size=16,
            prefer_horizontal=0.90,
            margin=6,
            relative_scaling=0.45,
            color_func=_agri_green_gold_color_func,
            random_state=42,
        )
        wc.generate_from_frequencies(word_freq)

        fig, ax = plt.subplots(figsize=(11.5, 6.45), dpi=180, facecolor="#FFFFFF")
        ax.set_facecolor("#FFFFFF")
        ax.imshow(wc, interpolation="bilinear")
        ax.axis("off")
        fig.tight_layout(pad=0.15)
        return fig, font_path, None
    except Exception as exc:
        return (
            None,
            font_path,
            f"生成词云时遇到渲染异常（{type(exc).__name__}: {exc}），已安全跳过词云展示。",
        )
