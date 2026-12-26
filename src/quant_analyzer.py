"""涉农政策词频统计、六大农经维度演化量化（含每万字词频密度）、Stata 面板与 .do 脚本及学术报告生成模块。"""

from __future__ import annotations

from collections import Counter, defaultdict
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd

from src.text_processor import init_jieba_dict

# 6 大农经核心研究维度词典（键为中文维度名，code 为 Stata 友好变量前缀）
AGRI_DIMENSIONS: Dict[str, Dict[str, Any]] = {
    "粮食安全与耕地保护": {
        "code": "food_sec",
        "keywords": [
            "粮食安全", "高标准农田", "耕地保护", "耕地红线", "永久基本农田",
            "黑土地保护", "盐碱地综合利用", "大面积单产提升", "粮食产能", "粮食主产区",
            "粮食最低收购价", "最低收购价", "生产者补贴", "稻谷补贴", "玉米大豆",
            "大豆油料", "菜篮子", "大食物观", "党政同责", "农田水利",
            "粮食储备", "粮食生产", "播种面积", "耕地占补平衡", "耕地非农化",
            "耕地非粮化", "耕地", "粮食", "种粮", "单产", "主粮", "大豆", "油料",
        ],
    },
    "绿色低碳农业": {
        "code": "green_agri",
        "keywords": [
            "绿色低碳农业", "农业绿色发展", "农业面源污染", "化肥农药减量增效",
            "畜禽粪污资源化利用", "秸秆综合利用", "农膜回收", "生态循环农业",
            "碳达峰", "碳中和", "农业碳汇", "生态保护补偿", "休耕轮作",
            "草原生态保护", "长江十年禁渔", "农村人居环境整治", "厕所革命",
            "农业节水灌溉", "绿色农产品", "有机农产品", "绿色低碳", "绿色兴农",
            "生态", "低碳", "环保", "面源污染", "人居环境", "生态环境", "秸秆", "农膜",
        ],
    },
    "数字乡村与智慧农业": {
        "code": "digital_rural",
        "keywords": [
            "数字乡村", "智慧农业", "农村电商", "数商兴农", "农产品冷链物流",
            "农村物流体系", "物联网", "大数据", "人工智能", "遥感监测",
            "北斗导航", "智能农机", "无人机植保", "数字农田", "智慧牧场",
            "区块链溯源", "信息进村入户", "乡村数字治理", "直播带货", "数字化",
            "互联网", "电商", "信息技术", "冷链物流", "冷链", "信息基础设施", "宽带",
        ],
    },
    "新型经营主体与社会化服务": {
        "code": "new_entity",
        "keywords": [
            "新型农业经营主体", "小农户", "土地流转", "农业社会化服务",
            "农业生产托管", "农民合作社", "家庭农场", "农业产业化龙头企业",
            "适度规模经营", "农村集体经济", "三权分置", "第二轮土地承包",
            "土地延包", "农村产权交易", "职业农民", "高素质农民", "代耕代种",
            "供销合作社", "土地承包", "承包地", "社会化服务", "专业化服务", "宅基地",
        ],
    },
    "乡村产业与农民增收": {
        "code": "rural_ind",
        "keywords": [
            "乡村振兴", "乡村产业", "农民增收", "农产品加工业", "乡村旅游",
            "休闲农业", "地理标志农产品", "区域公用品牌", "县域富民产业",
            "产业融合发展", "农村一二三产业融合", "脱贫攻坚成果", "防止返贫",
            "消费帮扶", "庭院经济", "农民工就业", "以工代赈", "城乡融合发展",
            "宜居宜业和美乡村", "联农带农", "返乡入乡创业", "产销对接",
            "产业兴农", "质量兴农", "返贫", "增收", "富民产业", "脱贫攻坚",
        ],
    },
    "农业科技与种业振兴": {
        "code": "agri_tech",
        "keywords": [
            "农业新质生产力", "种业振兴", "生物育种", "分子育种", "基因编辑",
            "种质资源", "农业科技", "农业关键核心技术", "农机装备", "高端智能农机",
            "丘陵山区农机", "农业科研院所", "基层农技推广", "科技小院",
            "科技特派员", "农业现代化", "农业全要素生产率", "现代设施农业",
            "植物工厂", "农业强国", "种业", "农机", "科技攻关", "自立自强", "设施农业",
        ],
    },
}

# Stata 面板变量说明表，用于界面展示、Excel 导出与 .do 变量标签生成
PANEL_VARIABLE_DICTIONARY: List[Dict[str, str]] = [
    {"变量名": "year", "含义": "政策发布年份（面板时间维度 t）", "计算口径": "从文件名或文本首部正则提取的 4 位年份"},
    {"变量名": "doc_count", "含义": "当年纳入样本的政策文件数", "计算口径": "按年度汇总的文件份数"},
    {"变量名": "total_chars", "含义": "当年政策文本总字符数（不含空白）", "计算口径": "原始文本去空白后的字符长度"},
    {"变量名": "total_tokens", "含义": "当年清洗后的有效分词总数", "计算口径": "jieba 分词并剔除停用词、标点及单字后的词数"},
    {"变量名": "dim_total_freq", "含义": "六大农经维度关键词命中总词频", "计算口径": "六大维度词频之和"},
]
for _dim_name, _dim_meta in AGRI_DIMENSIONS.items():
    _code = _dim_meta["code"]
    PANEL_VARIABLE_DICTIONARY.extend(
        [
            {
                "变量名": f"{_code}_freq",
                "含义": f"【{_dim_name}】词频",
                "计算口径": "该维度关键词在当年有效分词中出现的总次数",
            },
            {
                "变量名": f"{_code}_per_10k",
                "含义": f"【{_dim_name}】每万字词频密度",
                "计算口径": f"{_code}_freq / total_chars × 10000（消除不同年份文件篇幅偏差）",
            },
            {
                "变量名": f"{_code}_attn_pct",
                "含义": f"【{_dim_name}】政策关注度占比(%)",
                "计算口径": f"{_code}_freq / total_tokens × 100",
            },
        ]
    )

TOOL_VARIABLE_LABELS: Dict[str, str] = {
    "coded_clauses": "AI 政策工具编码条款总数",
    "tool_supply_cnt": "供给型政策工具条款数",
    "tool_supply_pct": "供给型政策工具占比(%)",
    "tool_demand_cnt": "需求型政策工具条款数",
    "tool_demand_pct": "需求型政策工具占比(%)",
    "tool_env_cnt": "环境型政策工具条款数",
    "tool_env_pct": "环境型政策工具占比(%)",
}


def get_all_dimension_keywords() -> List[str]:
    """汇总六大维度的全部关键词，用于注册到 jieba 词典。"""
    words: List[str] = []
    for meta in AGRI_DIMENSIONS.values():
        words.extend(meta["keywords"])
    return words


def ensure_dimension_words_loaded() -> None:
    """确保六大维度词典均已注册到 jieba，保证分词与统计口径一致。"""
    init_jieba_dict(extra_words=get_all_dimension_keywords())


def compute_word_frequencies(
    docs: List[Dict[str, Any]],
    year: Optional[int] = None,
) -> Counter:
    """计算全部文档或指定年份的有效词频 Counter。"""
    counter: Counter = Counter()
    for doc in docs:
        if year is not None and doc.get("year") != year:
            continue
        counter.update(doc.get("tokens", []))
    return counter


def get_top_keywords_df(
    docs: List[Dict[str, Any]],
    top_n: int = 30,
    year: Optional[int] = None,
) -> pd.DataFrame:
    """返回高频关键词 DataFrame（关键词、词频、占比(%)）。"""
    counter = compute_word_frequencies(docs, year=year)
    total = sum(counter.values())
    if total == 0:
        return pd.DataFrame(columns=["关键词", "词频", "占比(%)"])

    rows = [
        {
            "关键词": word,
            "词频": freq,
            "占比(%)": round(freq / total * 100, 2),
        }
        for word, freq in counter.most_common(top_n)
    ]
    return pd.DataFrame(rows)


def analyze_dimensions_by_year(
    docs: List[Dict[str, Any]],
) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """按年份汇总六大农经核心维度词频、每万字词频密度与关注度占比，输出面板与可视化长表。"""
    ensure_dimension_words_loaded()

    grouped: Dict[int, List[Dict[str, Any]]] = defaultdict(list)
    for doc in docs:
        yr = doc.get("year")
        if yr is None:
            yr = 0
        grouped[int(yr)].append(doc)

    panel_rows: List[Dict[str, Any]] = []
    long_rows: List[Dict[str, Any]] = []

    for yr in sorted(grouped.keys()):
        yr_docs = grouped[yr]
        all_tokens: List[str] = []
        total_chars = 0
        for d in yr_docs:
            all_tokens.extend(d.get("tokens", []))
            total_chars += int(d.get("char_count", 0))

        token_counter = Counter(all_tokens)
        total_tokens = len(all_tokens)

        dim_freqs: Dict[str, int] = {}
        for dim_name, meta in AGRI_DIMENSIONS.items():
            kw_set = set(meta["keywords"])
            freq = sum(cnt for tok, cnt in token_counter.items() if tok in kw_set)
            dim_freqs[dim_name] = freq

        dim_total_freq = sum(dim_freqs.values())

        panel_row: Dict[str, Any] = {
            "year": yr,
            "doc_count": len(yr_docs),
            "total_chars": total_chars,
            "total_tokens": total_tokens,
            "dim_total_freq": dim_total_freq,
        }

        for dim_name, meta in AGRI_DIMENSIONS.items():
            code = meta["code"]
            freq = dim_freqs[dim_name]
            per_10k = round(freq / total_chars * 10000, 2) if total_chars > 0 else 0.0
            attn_pct = round(freq / total_tokens * 100, 2) if total_tokens > 0 else 0.0
            rel_pct = round(freq / dim_total_freq * 100, 2) if dim_total_freq > 0 else 0.0

            panel_row[f"{code}_freq"] = freq
            panel_row[f"{code}_per_10k"] = per_10k
            panel_row[f"{code}_attn_pct"] = attn_pct

            long_rows.append(
                {
                    "年份": str(yr) if yr != 0 else "未识别年份",
                    "年份数值": yr,
                    "维度": dim_name,
                    "词频": freq,
                    "每万字词频密度": per_10k,
                    "关注度占比(%)": attn_pct,
                    "六维内部占比(%)": rel_pct,
                }
            )

        panel_rows.append(panel_row)

    panel_df = pd.DataFrame(panel_rows)
    dim_long_df = pd.DataFrame(long_rows)
    return panel_df, dim_long_df


def merge_tool_shares_into_panel(
    panel_df: pd.DataFrame,
    coded_df: Optional[pd.DataFrame],
) -> pd.DataFrame:
    """若已完成 AI 政策工具编码，则将三类政策工具的年度条款数与占比并入 Stata 面板表。"""
    if panel_df.empty or coded_df is None or coded_df.empty:
        return panel_df.copy()

    merged = panel_df.copy()
    tool_map = {
        "供给型": "tool_supply",
        "需求型": "tool_demand",
        "环境型": "tool_env",
    }

    temp = coded_df.copy()
    temp["year_num"] = pd.to_numeric(temp["年份"], errors="coerce").fillna(0).astype(int)

    stats_rows: List[Dict[str, Any]] = []
    for yr, grp in temp.groupby("year_num"):
        total = len(grp)
        row: Dict[str, Any] = {"year": int(yr), "coded_clauses": total}
        for cn_label, prefix in tool_map.items():
            cnt = int((grp["工具大类"] == cn_label).sum())
            row[f"{prefix}_cnt"] = cnt
            row[f"{prefix}_pct"] = round(cnt / total * 100, 2) if total > 0 else 0.0
        stats_rows.append(row)

    if not stats_rows:
        return merged

    tool_df = pd.DataFrame(stats_rows)
    merged = merged.merge(tool_df, on="year", how="left")
    fill_cols = [c for c in tool_df.columns if c != "year"]
    for col in fill_cols:
        if col.endswith("_cnt") or col == "coded_clauses":
            merged[col] = merged[col].fillna(0).astype(int)
        else:
            merged[col] = merged[col].fillna(0.0).round(2)
    return merged


def generate_stata_do_script(
    panel_df: pd.DataFrame,
    engine_label: str = "尚未执行 AI 政策工具编码（仅含六大农经维度指标）",
    generated_at: Optional[str] = None,
    csv_filename: str = "agripolicy_panel.csv",
) -> str:
    """自动生成可直接运行的 Stata 实证分析 .do 脚本（导入、中文变量标签、描述统计、趋势图）。"""
    ts = generated_at or datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    label_map: Dict[str, str] = {item["变量名"]: item["含义"] for item in PANEL_VARIABLE_DICTIONARY}
    label_map.update(TOOL_VARIABLE_LABELS)

    lines: List[str] = [
        "* =============================================================================",
        "* AgriPolicy Miner —— 涉农政策文本量化实证分析 Stata 示例脚本",
        f"* 编码引擎来源 : {engine_label}",
        f"* 面板生成时间 : {ts}",
        "* 编码说明     : 本脚本与导出的 UTF-8-SIG CSV 面板文件配套使用（建议 Stata 16+）",
        "* =============================================================================",
        "",
        "clear all",
        "set more off",
        "",
        "* 1. 导入 AgriPolicy Miner 导出的涉农政策年度面板数据（将路径替换为本地保存目录）",
        f'import delimited "{csv_filename}", encoding("utf-8") clear',
        "",
        "* 2. 声明年度时间序列结构",
        "sort year",
        "tsset year",
        "",
        "* 3. 为面板变量设置中文学术标签",
    ]

    for col in panel_df.columns:
        cn_label = label_map.get(col, col)
        lines.append(f'label variable {col} "{cn_label}"')

    per_10k_vars = [f"{meta['code']}_per_10k" for meta in AGRI_DIMENSIONS.values() if f"{meta['code']}_per_10k" in panel_df.columns]
    attn_vars = [f"{meta['code']}_attn_pct" for meta in AGRI_DIMENSIONS.values() if f"{meta['code']}_attn_pct" in panel_df.columns]
    tool_pct_vars = [c for c in ("tool_supply_pct", "tool_demand_pct", "tool_env_pct") if c in panel_df.columns]

    lines.extend(
        [
            "",
            "* 4. 核心政策量化指标描述性统计（每万字词频密度与关注度占比）",
            f"summarize total_chars total_tokens {' '.join(per_10k_vars)}",
            f"summarize {' '.join(attn_vars)}",
        ]
    )

    if tool_pct_vars:
        lines.extend(
            [
                "",
                "* 4.1 Rothwell & Zegveld 三类政策工具结构占比描述性统计",
                f"summarize coded_clauses {' '.join(tool_pct_vars)}",
            ]
        )

    lines.extend(
        [
            "",
            "* 5. 绘制六大农经核心维度“每万字词频密度”年度演化趋势图",
            "twoway ///",
        ]
    )

    dim_items = list(AGRI_DIMENSIONS.items())
    legend_parts: List[str] = []
    for idx, (dim_name, meta) in enumerate(dim_items, start=1):
        var_name = f"{meta['code']}_per_10k"
        if var_name not in panel_df.columns:
            continue
        sep = " ///"
        lines.append(f"    (connected {var_name} year, lwidth(medthick) msize(small)){sep}")
        legend_parts.append(f'{idx} "{dim_name}"')

    lines.extend(
        [
            '    , title("历年中央一号文件六大农经维度政策关注度演化") ///',
            '      subtitle("指标：每万字词频密度（次/万字，已消除篇幅长度偏差）") ///',
            '      xtitle("年份") ytitle("每万字词频密度（次/万字）") ///',
            "      xlabel(#7) ///",
            f"      legend(order({' '.join(legend_parts)}) cols(2) size(small) position(6)) ///",
            '      scheme(s1color) graphregion(color(white))',
            "",
            "* 导出高清论文插图",
            'graph export "agripolicy_dim_trends.png", replace width(2400)',
            "",
        ]
    )

    if tool_pct_vars:
        lines.extend(
            [
                "* 6. 绘制三类政策工具年度占比变化趋势图",
                "twoway ///",
                '    (connected tool_supply_pct year, lwidth(medthick)) ///',
                '    (connected tool_demand_pct year, lwidth(medthick)) ///',
                '    (connected tool_env_pct year, lwidth(medthick)) ///',
                '    , title("涉农政策工具三分法结构占比演化（%）") ///',
                '      xtitle("年份") ytitle("工具占比（%）") ///',
                '      legend(order(1 "供给型工具" 2 "需求型工具" 3 "环境型工具") cols(3) position(6)) ///',
                '      scheme(s1color) graphregion(color(white))',
                'graph export "agripolicy_tool_trends.png", replace width(2400)',
                "",
            ]
        )

    lines.extend(
        [
            "* 7. 实证对接提示：可按 year 与省级宏观面板或农户微观调查数据 merge m:1 year",
            "* 示例：merge m:1 year using \"provincial_agri_panel.dta\", keep(match) nogen",
            "",
        ]
    )
    return "\n".join(lines)


def _df_to_markdown_table(df: pd.DataFrame) -> str:
    """不依赖 tabulate 外部库，将 DataFrame 转为标准 GitHub 风格 Markdown 表格。"""
    if df.empty:
        return "_暂无数据_"
    headers = [str(col) for col in df.columns]
    lines = [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join(["---"] * len(headers)) + " |",
    ]
    for _, row in df.iterrows():
        cells = [str(val).replace("|", "\\|").replace("\n", " ") for val in row.values]
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def generate_markdown_report(
    docs: List[Dict[str, Any]],
    panel_df: pd.DataFrame,
    dim_long_df: pd.DataFrame,
    top_words_df: pd.DataFrame,
    coded_df: Optional[pd.DataFrame] = None,
    academic_summary: Optional[str] = None,
    coding_engine: Optional[str] = None,
    generated_at: Optional[str] = None,
) -> str:
    """依据 econ-report-writer 规范生成农经学术风格 Markdown 量化分析报告。"""
    now_str = generated_at or datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    valid_years = sorted({d["year"] for d in docs if d.get("year") is not None})
    year_span = (
        f"{valid_years[0]}—{valid_years[-1]}年"
        if len(valid_years) >= 2
        else (f"{valid_years[0]}年" if len(valid_years) == 1 else "未识别年份")
    )
    total_chars = sum(int(d.get("char_count", 0)) for d in docs)
    total_tokens = sum(int(d.get("token_count", 0)) for d in docs)

    lines: List[str] = [
        "# 涉农政策文本挖掘与量化分析报告",
        "",
        "- **生成系统**：AgriPolicy Miner（涉农政策文本挖掘与量化分析系统）",
        f"- **生成时间**：{now_str}",
        f"- **样本跨度**：{year_span}（共 {len(docs)} 份政策文本，总字符数 {total_chars:,} 字，清洗后有效词数 {total_tokens:,} 词）",
        f"- **政策工具编码引擎**：{coding_engine or '尚未执行政策工具编码'}",
        "",
        "---",
        "",
        "## 一、研究样本与文本预处理说明",
        "",
        (
            f"本研究共纳入 {len(docs)} 份涉农政策文本，覆盖时间区间为 {year_span}。"
            "在文本预处理环节，系统基于 `jieba` 分词引擎加载了涵盖粮食安全、新型农业经营主体、绿色低碳农业、"
            "数字乡村与农业新质生产力等领域的农经专业自定义词典，并剔除通用中文及涉农公文停用词、"
            "单字及非中文符号，同时采用**每万字词频密度**消除不同年份政策文件篇幅长度差异带来的测度偏差。"
        ),
        "",
    ]

    sample_overview = pd.DataFrame(
        [
            {
                "文件名": d["filename"],
                "年份": d["year"] if d["year"] is not None else "未识别",
                "字符数": d["char_count"],
                "有效词数": d["token_count"],
                "实质条款数": d["clause_count"],
            }
            for d in docs
        ]
    )
    lines.append(_df_to_markdown_table(sample_overview))
    lines.append("")

    # 二、六大核心维度演化分析
    lines.extend(["## 二、政策注意力演化分析（六大农经核心维度）", ""])
    if not dim_long_df.empty:
        pivot_density = (
            dim_long_df.pivot_table(
                index="年份",
                columns="维度",
                values="每万字词频密度",
                aggfunc="sum",
                fill_value=0.0,
            )
            .reset_index()
        )
        lines.append("下表汇报了各年度六大农经核心维度的**每万字词频密度**（计算口径：`维度词频 / 当年总字符数 × 10000`，消除篇幅长度偏差）：")
        lines.append("")
        lines.append(_df_to_markdown_table(pivot_density))
        lines.append("")

        dim_avg = dim_long_df.groupby("维度")["每万字词频密度"].mean().sort_values(ascending=False)
        top_dim = dim_avg.index[0]
        top_dim_val = dim_avg.iloc[0]
        insight_parts = [
            f"从样本期平均词频密度来看，**{top_dim}**保持最高政策关注强度（均值 {top_dim_val:.2f} 次/万字），"
            "体现出其在国家“三农”战略布局中的核心压舱石地位。"
        ]
        if len(valid_years) >= 2:
            first_yr, last_yr = str(valid_years[0]), str(valid_years[-1])
            first_map = dim_long_df[dim_long_df["年份"] == first_yr].set_index("维度")["每万字词频密度"]
            last_map = dim_long_df[dim_long_df["年份"] == last_yr].set_index("维度")["每万字词频密度"]
            diffs = (last_map - first_map).dropna().sort_values(ascending=False)
            if not diffs.empty and diffs.iloc[0] > 0:
                fastest_dim = diffs.index[0]
                insight_parts.append(
                    f"从历时演化看，对比 {first_yr} 年与 {last_yr} 年，**{fastest_dim}**的每万字词频密度增幅最为显著"
                    f"（净增 {diffs.iloc[0]:.2f} 次/万字），反映出中央“三农”政策重心正加速向农业农村现代化演进。"
                )
        lines.append(" ".join(insight_parts))
        lines.append("")
    else:
        lines.append("_暂无可用的维度演化数据。_")
        lines.append("")

    # 三、政策工具结构特征分析
    lines.extend(["## 三、政策工具结构特征分析（Rothwell & Zegveld 三分法）", ""])
    if coded_df is not None and not coded_df.empty:
        total_coded = len(coded_df)
        tool_counts = coded_df["工具大类"].value_counts()
        tool_table = pd.DataFrame(
            [
                {
                    "政策工具大类": t,
                    "条款数": int(tool_counts.get(t, 0)),
                    "占比(%)": round(int(tool_counts.get(t, 0)) / total_coded * 100, 2),
                }
                for t in ["供给型", "需求型", "环境型"]
            ]
        )
        lines.append(f"基于 Rothwell & Zegveld 政策工具三分法，本次共完成 **{total_coded}** 条核心涉农政策条款编码，整体分布如下：")
        lines.append("")
        lines.append(_df_to_markdown_table(tool_table))
        lines.append("")
        if academic_summary:
            lines.append("### 学术解读与结构评述")
            lines.append("")
            lines.append(academic_summary)
            lines.append("")
        if coding_engine and "离线" in coding_engine:
            lines.append(
                "> **方法稳健性提示**：本次编码采用离线规则兜底模式，结果基于领域词库规则匹配生成；"
                "正式学术论文实证建议切换至 DeepSeek、Gemini 或 OpenAI (GPT) 大模型引擎并辅以人工抽样复核（如计算 Cohen's Kappa 一致性系数）。"
            )
            lines.append("")
    else:
        lines.append("_当前尚未运行 AI 政策工具编码。建议在系统“AI 政策工具编码”标签页运行编码后再重新导出报告，以纳入完整三类政策工具结构分析。_")
        lines.append("")

    # 四、高频关键词洞察
    lines.extend(["## 四、高频核心词与政策热词洞察", ""])
    if not top_words_df.empty:
        top15 = top_words_df.head(15)
        lines.append("样本期内出现频次最高的前 15 个涉农专业核心词如下：")
        lines.append("")
        lines.append(_df_to_markdown_table(top15))
        lines.append("")
    else:
        lines.append("_暂无高频词统计结果。_")
        lines.append("")

    # 五、实证研究变量构建建议与政策启示
    lines.extend(
        [
            "## 五、实证研究变量构建建议与政策启示",
            "",
            "### 1. Stata 实证面板变量对接建议",
            (
                "本系统导出的面板数据（`.csv` 采用 `UTF-8-SIG` 编码，并配套提供可直接运行的 `.do` 实证脚本）"
                "包含年份 `year`、总字符数 `total_chars`、有效总词数 `total_tokens` 以及六大维度的词频（`*_freq`）、"
                "**每万字词频密度**（`*_per_10k`）与政策关注度占比（`*_attn_pct`）。在农业经济管理实证研究中建议："
            ),
            "- **基准回归核心变量**：优先选用消除篇幅长度偏差的 `*_per_10k`（每万字词频密度）作为宏观政策强度核心解释变量，与《中国农村统计年鉴》省级面板或 CFPS/CRRS 农户微观数据按 `year` 合并，构建交互项进行连续型 DID 或双向固定效应（TWFE）估计；",
            "- **稳健性检验**：可将 `*_per_10k` 替换为关注度占比 `*_attn_pct` 或对数词频 `ln(*_freq + 1)` 检验结果稳健性。",
            "",
            "### 2. 政策优化启示",
            "1. **保持供给型与环境型工具协同，补齐需求型工具短板**：在强化高标准农田、种业攻关等要素供给与耕地红线制度约束的同时，宜进一步丰富价格保险、乡村消费新业态与产销对接等需求拉动手段，稳定小农户种粮增收预期。",
            "2. **强化农业新质生产力与小农户衔接机制**：将智慧农业、数字乡村基建与农业社会化服务托管深度融合，降低小农户采纳数字化与绿色低碳生产技术的边际成本。",
            "",
        ]
    )

    return "\n".join(lines)
