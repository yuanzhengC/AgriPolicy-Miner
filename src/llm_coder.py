"""多理论框架、多引擎（DeepSeek / Gemini / OpenAI GPT / 离线规则兜底）涉农政策工具编码模块。

支持：
- Rothwell & Zegveld 政策工具三分法（默认）；
- McDonnell & Elmore 政策工具四分法；
- 研究者完全自定义的编码框架（动态 Prompt 拼装、动态离线关键词匹配、动态缓存哈希隔离）；
- 自定义 Base URL、实时进度回调、401/余额不足快速熔断与 data/cache/ 本地缓存复用。
"""

from __future__ import annotations

import copy
import hashlib
import json
import os
import re
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

import pandas as pd
from dotenv import load_dotenv
from openai import OpenAI

from src.text_processor import BASE_DIR, select_core_clauses

CACHE_DIR = BASE_DIR / "data" / "cache"
_KW_SPLIT_RE = re.compile(r"[,，、;；\n]+")

# 支持的模型引擎配置（统一走 OpenAI 兼容 SDK）
ENGINE_CONFIGS: Dict[str, Dict[str, Optional[str]]] = {
    "DeepSeek": {
        "base_url": "https://api.deepseek.com",
        "default_model": "deepseek-chat",
        "env_key": "DEEPSEEK_API_KEY",
    },
    "Gemini": {
        "base_url": "https://generativelanguage.googleapis.com/v1beta/openai/",
        "default_model": "gemini-2.5-flash",
        "env_key": "GEMINI_API_KEY",
    },
    "OpenAI (GPT)": {
        "base_url": "https://api.openai.com/v1",
        "default_model": "gpt-4o-mini",
        "env_key": "OPENAI_API_KEY",
    },
    "其他 OpenAI 兼容模型（自定义）": {
        "base_url": "",
        "default_model": "",
        "env_key": "CUSTOM_OPENAI_API_KEY",
    },
    "离线规则兜底": {
        "base_url": None,
        "default_model": "offline-rule-v1",
        "env_key": None,
    },
}

# 内置经典公共政策工具编码理论框架 + 自定义模板初始样例
PRESET_FRAMEWORKS: Dict[str, Dict[str, Any]] = {
    "Rothwell & Zegveld 政策工具三分法": {
        "framework_id": "rothwell_zegveld",
        "name": "Rothwell & Zegveld 政策工具三分法",
        "description": (
            "Rothwell & Zegveld (1985) 经典政策工具三分法：从政策作用方向划分为“供给推力、需求拉力、环境引导”三大类，"
            "是中国农业经济与公共政策文本量化研究中最常用的经典分析框架。"
        ),
        "categories": [
            {
                "name": "供给型",
                "code": "tool_supply",
                "description": "政府通过直接提供资金、技术、人才、基础设施、公共服务与生产要素等“推力”，改善农业生产条件与供给能力。",
                "keywords": [
                    "高标准农田", "农田水利", "灌区", "种业振兴", "生物育种", "基因编辑", "分子育种",
                    "关键核心技术", "农业新质生产力", "农业科技", "农机", "智慧农业", "数字农田",
                    "设施农业", "物联网", "大数据", "人工智能", "北斗导航", "无人机", "社会化服务",
                    "生产托管", "科技小院", "科技特派员", "农技推广", "高素质农民", "乡村人才",
                    "盐碱地", "黑土地", "单产提升", "粮食产能", "以工代赈", "数字乡村", "基础设施",
                    "公共服务", "财政投入", "防灾减灾",
                ],
            },
            {
                "name": "需求型",
                "code": "tool_demand",
                "description": "政府通过拉动市场需求、稳定农产品价格与收益预期、开拓流通与消费市场等“拉力”，降低经营风险并引导生产行为。",
                "keywords": [
                    "最低收购价", "生产者补贴", "稻谷补贴", "购置与应用补贴", "农业保险", "完全成本保险",
                    "种植收入保险", "保险+期货", "保险加期货", "农村电商", "数商兴农", "直播带货",
                    "产销对接", "区域公用品牌", "地理标志", "消费帮扶", "乡村消费", "消费需求",
                    "冷链物流", "农村物流", "乡村旅游", "休闲农业", "农文旅", "农产品贸易",
                    "收益预期", "保供稳价", "出村进城", "农民增收", "务工就业",
                ],
            },
            {
                "name": "环境型",
                "code": "tool_env",
                "description": "政府通过法律法规、制度改革、红线管制、考核督查、税收金融与生态规制等“间接引导”手段营造发展环境。",
                "keywords": [
                    "党政同责", "耕地红线", "耕地保护", "非农化", "非粮化", "占补平衡", "永久基本农田",
                    "第二轮土地承包", "延长三十年", "三权分置", "土地流转", "宅基地", "产权交易",
                    "普惠金融", "金融服务", "投融资机制", "利益补偿", "生态保护", "面源污染",
                    "化肥农药减量", "碳达峰", "碳中和", "农业碳汇", "十年禁渔", "人居环境",
                    "乡村治理", "基层党组织", "五级书记", "移风易俗", "平安乡村", "防止返贫",
                    "常态化帮扶", "监测帮扶", "利益联结", "形式主义",
                ],
            },
        ],
    },
    "McDonnell & Elmore 政策工具四分法": {
        "framework_id": "mcdonnell_elmore",
        "name": "McDonnell & Elmore 政策工具四分法",
        "description": (
            "McDonnell & Elmore (1987) 公共政策工具四分法：依据政府干预的强制力与资源配置机制划分为"
            "“命令规制型、经济激励型、能力建设型、系统变革型”四类，适合深入剖析“三农”治理逻辑与制度变迁。"
        ),
        "categories": [
            {
                "name": "命令规制型",
                "code": "tool_mandate",
                "description": "政府通过法律法规、强制标准、底线红线、行政问责与执法督查，对地方政府或经营主体设定必须遵守的行为规范。",
                "keywords": [
                    "耕地红线", "永久基本农田", "党政同责", "五级书记", "非农化", "非粮化",
                    "严格", "严厉打击", "坚决守住", "红线", "底线", "考核", "督查", "追责问责",
                    "十年禁渔", "用途管制", "占补平衡", "安全监管", "法治", "执法", "依法打击",
                    "平安乡村", "形式主义", "负总责", "责任制",
                ],
            },
            {
                "name": "经济激励型",
                "code": "tool_inducement",
                "description": "政府通过财政补贴、价格托底、税收优惠、贴息信贷、政策性保险或生态补偿等资金转移支付，引导目标群体采取期望行动。",
                "keywords": [
                    "补贴", "最低收购价", "生产者补贴", "稻谷补贴", "农机购置", "农业保险",
                    "完全成本保险", "种植收入保险", "保险+期货", "利益补偿", "生态保护补偿",
                    "财政投入", "专项债", "贴息", "普惠金融", "信贷", "小额信贷", "以工代赈",
                    "消费帮扶", "奖励", "激励", "保供稳价", "获利", "收益",
                ],
            },
            {
                "name": "能力建设型",
                "code": "tool_capacity",
                "description": "政府通过长期投资基础设施、科技创新、种业攻关、教育医疗与人才培训，提升农业生产能力与农村公共服务水平。",
                "keywords": [
                    "高标准农田", "农田水利", "灌区", "基础设施", "种业振兴", "生物育种",
                    "关键核心技术", "农业科技", "农业新质生产力", "农机装备", "智慧农业",
                    "数字乡村", "设施农业", "冷链物流", "科技小院", "科技特派员", "高素质农民",
                    "人才", "教育", "医疗卫生", "公共服务", "人居环境", "单产提升", "防灾减灾",
                    "黑土地", "盐碱地", "农技推广",
                ],
            },
            {
                "name": "系统变革型",
                "code": "tool_syschange",
                "description": "政府通过土地产权改革、组织体系重构、城乡要素市场化配置与体制机制创新，在主体间重新分配权力与制度安排。",
                "keywords": [
                    "改革", "第二轮土地承包", "延长三十年", "三权分置", "土地流转", "宅基地",
                    "集体经济", "产权交易", "新型农业经营主体", "农民合作社", "家庭农场",
                    "社会化服务", "生产托管", "城乡融合", "要素流动", "投融资机制", "体制机制",
                    "乡村治理", "基层党组织", "常态化帮扶", "监测帮扶", "利益联结", "县管校聘",
                    "一二三产业融合", "产销对接",
                ],
            },
        ],
    },
}

DEFAULT_CUSTOM_FRAMEWORK_ROWS: List[Dict[str, str]] = [
    {
        "类别名称": "生产端",
        "判定标准与学术说明": "聚焦耕地、种业、农机、水利、农业科技及新型经营主体等农业生产要素与产能环节。",
        "代表关键词（中/英文逗号分隔）": "高标准农田，耕地保护，粮食生产，单产提升，种业振兴，农机，农业科技，设施农业，社会化服务，新型农业经营主体",
    },
    {
        "类别名称": "流通与市场端",
        "判定标准与学术说明": "聚焦价格支持、农业保险、农产品加工、冷链物流、农村电商、品牌消费与农民增收环节。",
        "代表关键词（中/英文逗号分隔）": "最低收购价，生产者补贴，农业保险，农村电商，冷链物流，区域公用品牌，产销对接，乡村消费，农产品加工，农民增收",
    },
    {
        "类别名称": "生态与治理端",
        "判定标准与学术说明": "聚焦绿色低碳转型、面源污染治理、农村人居环境、土地产权改革与基层乡村治理环节。",
        "代表关键词（中/英文逗号分隔）": "绿色低碳，生态保护，面源污染，人居环境，碳汇，土地承包，土地流转，乡村治理，基层党组织，防返贫",
    },
]


def compute_framework_hash(framework: Dict[str, Any]) -> str:
    """计算编码理论框架名称与类别结构的确定性哈希，防止切换框架时误命中旧缓存。"""
    canonical = {
        "name": framework.get("name", ""),
        "categories": [
            {
                "name": c.get("name", ""),
                "description": c.get("description", ""),
                "keywords": sorted(c.get("keywords", [])),
            }
            for c in framework.get("categories", [])
        ],
    }
    raw = json.dumps(canonical, ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


def get_preset_framework(framework_name: str) -> Dict[str, Any]:
    """返回内置理论框架的深拷贝，并附带 framework_hash。"""
    base = copy.deepcopy(
        PRESET_FRAMEWORKS.get(framework_name, PRESET_FRAMEWORKS["Rothwell & Zegveld 政策工具三分法"])
    )
    base["framework_hash"] = compute_framework_hash(base)
    return base


def get_default_custom_framework_df() -> pd.DataFrame:
    """返回自定义编码框架的初始示例 DataFrame（供 st.data_editor 展示与修改）。"""
    return pd.DataFrame(DEFAULT_CUSTOM_FRAMEWORK_ROWS)


def parse_custom_framework_from_editor_df(
    editor_df: pd.DataFrame,
    custom_name: str = "自定义政策编码框架",
) -> Tuple[Optional[Dict[str, Any]], List[str]]:
    """从 st.data_editor 解析用户自定义编码框架，生成合法 Stata 变量前缀与唯一哈希。"""
    warnings: List[str] = []
    categories: List[Dict[str, Any]] = []
    seen_names: set[str] = set()

    if editor_df is None or editor_df.empty:
        return None, ["自定义编码框架为空，请至少配置 2 个有效类别。"]

    for idx, row in editor_df.iterrows():
        raw_name = "" if pd.isna(row.get("类别名称")) else str(row.get("类别名称")).strip()
        raw_desc = "" if pd.isna(row.get("判定标准与学术说明")) else str(row.get("判定标准与学术说明")).strip()
        raw_kws = "" if pd.isna(row.get("代表关键词（中/英文逗号分隔）")) else str(row.get("代表关键词（中/英文逗号分隔）")).strip()

        if not raw_name and not raw_desc and not raw_kws:
            continue
        if not raw_name:
            warnings.append(f"第 {int(idx) + 1} 行缺少类别名称，已跳过。")
            continue
        if raw_name in seen_names:
            warnings.append(f"检测到重复类别名称「{raw_name}」，已跳过重复行。")
            continue
        seen_names.add(raw_name)

        kws = list(dict.fromkeys(k.strip() for k in _KW_SPLIT_RE.split(raw_kws) if k.strip()))
        desc = raw_desc or f"归属“{raw_name}”维度的政策条款。"
        cat_code = f"tool_cat{len(categories) + 1}"
        categories.append(
            {
                "name": raw_name,
                "code": cat_code,
                "description": desc,
                "keywords": kws,
            }
        )

    if len(categories) < 2:
        warnings.append("有效类别不足 2 个，请至少填写 2 个类别名称后再执行编码。")
        return None, warnings

    fw_name = (custom_name or "自定义政策编码框架").strip() or "自定义政策编码框架"
    framework: Dict[str, Any] = {
        "framework_id": "custom",
        "name": fw_name,
        "description": f"研究者自定义政策文本编码框架（共 {len(categories)} 类：{' / '.join(c['name'] for c in categories)}）。",
        "categories": categories,
    }
    framework["framework_hash"] = compute_framework_hash(framework)
    return framework, warnings


def build_system_prompt(framework: Dict[str, Any]) -> str:
    """将当前选定/自定义的理论框架类别与判定标准动态拼装为严格 JSON 系统提示词。"""
    categories = framework.get("categories", [])
    valid_names = [c["name"] for c in categories]
    valid_union = " | ".join(valid_names)

    cat_lines: List[str] = []
    for idx, cat in enumerate(categories, start=1):
        kw_sample = "、".join(cat.get("keywords", [])[:12])
        kw_part = f"（代表关键词参考：{kw_sample}）" if kw_sample else ""
        cat_lines.append(f"{idx}. **{cat['name']}**：{cat.get('description', '')}{kw_part}")

    categories_block = "\n".join(cat_lines)
    example_cat = valid_names[0] if valid_names else "类别1"

    return f"""你是一位资深的中国农业经济管理学者与公共政策文本分析专家。
请严格依据【{framework.get('name', '政策编码框架')}】，对给定的中国涉农政策条款逐条进行标准化分类编码。

框架说明：{framework.get('description', '')}

本框架包含以下 {len(categories)} 个互斥主类别与判定标准：
{categories_block}

强制判定原则：
- 每条条款必须归入唯一主类别，且 `tool_type` 字段**必须严格等于**以下合法类别名称之一：{valid_names}（严禁自行发明其他类别名）。
- 严格忠实原文，使用规范的农业经济管理与公共政策学术术语。
- 必须且仅返回合法 JSON，禁止输出 Markdown 代码块标记外的任何额外说明文字。

输出 JSON 格式严格如下：
{{
  "items": [
    {{
      "clause_id": 1,
      "tool_type": "{example_cat}",
      "sub_tool": "4到12字具体子工具或政策手段名称",
      "confidence": 0.90,
      "reason": "20到60字简明编码依据，说明为何符合该类别的判定标准"
    }}
  ],
  "academic_summary": "180到320字农经学术风格综合解读，基于【{framework.get('name', '当前框架')}】概括各类别（{valid_union}）的配比特征、政策逻辑与优化建议"
}}
"""


def _is_placeholder_key(val: Optional[str]) -> bool:
    if not val:
        return True
    cleaned = val.strip()
    if not cleaned:
        return True
    lowered = cleaned.lower()
    return lowered.startswith("your_") or "placeholder" in lowered or cleaned in {"sk-xxx", "xxx"}


def has_env_api_key(engine: str) -> bool:
    """检查 .env 或系统环境变量中是否已配置有效密钥（不返回密钥明文）。"""
    load_dotenv(override=False)
    cfg = ENGINE_CONFIGS.get(engine)
    if not cfg or not cfg.get("env_key"):
        return False
    val = os.getenv(cfg["env_key"] or "")
    return not _is_placeholder_key(val)


def resolve_api_key(engine: str, user_input_key: str = "") -> str:
    """自动 strip 界面输入密钥；为空时回退读取 .env / 系统环境变量。"""
    cleaned_user = (user_input_key or "").strip()
    if cleaned_user and not _is_placeholder_key(cleaned_user):
        return cleaned_user
    load_dotenv(override=False)
    cfg = ENGINE_CONFIGS.get(engine)
    if not cfg or not cfg.get("env_key"):
        return ""
    env_val = (os.getenv(cfg["env_key"] or "", "") or "").strip()
    return "" if _is_placeholder_key(env_val) else env_val


def resolve_base_url(engine: str, custom_base_url: str = "") -> Optional[str]:
    """解析最终生效的 Base URL（优先使用高级设置中填写的自定义地址）。"""
    cleaned_custom = (custom_base_url or "").strip()
    if cleaned_custom:
        return cleaned_custom.rstrip("/")
    cfg = ENGINE_CONFIGS.get(engine)
    return cfg["base_url"] if cfg else None


def prepare_clause_records(
    docs: List[Dict[str, Any]],
    mode: str = "fast",
    max_clauses_per_doc: int = 8,
) -> List[Dict[str, Any]]:
    """按编码模式提取待编码政策条款。"""
    records: List[Dict[str, Any]] = []
    cid = 1
    for doc in docs:
        all_clauses = doc.get("clauses", [])
        chosen = (
            list(all_clauses)
            if mode == "full"
            else select_core_clauses(all_clauses, max_count=max_clauses_per_doc)
        )
        for clause in chosen:
            records.append(
                {
                    "clause_id": cid,
                    "year": doc.get("year"),
                    "source_file": doc.get("filename", ""),
                    "clause": clause,
                }
            )
            cid += 1
    return records


def build_cache_key(
    docs: List[Dict[str, Any]],
    engine: str,
    model_name: str,
    custom_base_url: str,
    mode: str,
    max_clauses_per_doc: int,
    framework: Optional[Dict[str, Any]] = None,
) -> str:
    """生成确定性缓存键，严格包含编码理论框架名称与类别结构哈希，防止跨框架误读缓存。"""
    active_fw = framework or get_preset_framework("Rothwell & Zegveld 政策工具三分法")
    fw_hash = active_fw.get("framework_hash") or compute_framework_hash(active_fw)

    doc_sig = [
        {
            "filename": d.get("filename", ""),
            "char_count": d.get("char_count", 0),
            "content_hash": d.get("content_hash", ""),
        }
        for d in sorted(docs, key=lambda x: x.get("filename", ""))
    ]
    payload = {
        "docs": doc_sig,
        "engine": engine,
        "model": (model_name or "").strip(),
        "base_url": resolve_base_url(engine, custom_base_url) or "",
        "mode": mode,
        "max_clauses": max_clauses_per_doc if mode == "fast" else "all",
        "framework_name": active_fw.get("name", ""),
        "framework_hash": fw_hash,
    }
    digest = hashlib.sha256(json.dumps(payload, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()
    if engine == "其他 OpenAI 兼容模型（自定义）":
        safe_engine = "custom_openai"
    else:
        safe_engine = re.sub(r"[^a-zA-Z0-9]+", "_", engine).strip("_").lower() or "engine"
    safe_fw = re.sub(r"[^a-zA-Z0-9]+", "_", active_fw.get("framework_id", "fw")).strip("_").lower() or "fw"
    return f"{safe_engine}_{safe_fw}_{mode}_{digest[:16]}"


def load_cached_coding_result(cache_key: str) -> Optional[Dict[str, Any]]:
    """尝试从 data/cache/ 读取已完成的本地编码缓存。"""
    cache_file = CACHE_DIR / f"{cache_key}.json"
    if not cache_file.exists():
        return None
    try:
        with cache_file.open("r", encoding="utf-8") as f:
            data = json.load(f)
        records = data.get("records", [])
        if not isinstance(records, list) or not records:
            return None
        return {
            "df": pd.DataFrame(records),
            "academic_summary": data.get("academic_summary", ""),
            "engine_used": data.get("engine_used", ""),
            "framework_name": data.get("framework_name", "Rothwell & Zegveld 政策工具三分法"),
            "framework_categories": data.get("framework_categories", []),
            "framework_hash": data.get("framework_hash", ""),
            "generated_at": data.get("generated_at", ""),
            "coding_mode": data.get("coding_mode", "fast"),
            "fallback_used": bool(data.get("fallback_used", False)),
            "warning": data.get("warning"),
            "fatal_error": None,
            "aborted": False,
            "from_cache": True,
            "cache_file": str(cache_file),
        }
    except Exception:
        return None


def save_coding_result_to_cache(cache_key: str, result: Dict[str, Any]) -> Optional[str]:
    """将成功完成的编码结果以 UTF-8 JSON 持久化到 data/cache/。"""
    if result.get("aborted") or result.get("fatal_error"):
        return None
    df: pd.DataFrame = result.get("df", pd.DataFrame())
    if df.empty:
        return None
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    cache_file = CACHE_DIR / f"{cache_key}.json"
    payload = {
        "cache_key": cache_key,
        "engine_used": result.get("engine_used", ""),
        "framework_name": result.get("framework_name", ""),
        "framework_categories": result.get("framework_categories", []),
        "framework_hash": result.get("framework_hash", ""),
        "generated_at": result.get("generated_at", ""),
        "coding_mode": result.get("coding_mode", "fast"),
        "fallback_used": bool(result.get("fallback_used", False)),
        "warning": result.get("warning"),
        "academic_summary": result.get("academic_summary", ""),
        "records": df.to_dict(orient="records"),
    }
    with cache_file.open("w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
    return str(cache_file)


def _extract_terms_from_category(cat: Dict[str, Any]) -> List[Tuple[str, float]]:
    """从任意类别定义中动态提取离线匹配关键词与权重（防 KeyError，支持任意自定义框架）。"""
    terms: List[Tuple[str, float]] = []
    seen: set[str] = set()

    # 1. 显式配置的代表关键词（最高权重，越长越精准）
    for kw in cat.get("keywords", []):
        k = kw.strip()
        if len(k) >= 2 and k not in seen:
            seen.add(k)
            weight = 3.0 if len(k) >= 4 else 2.4
            terms.append((k, weight))

    # 2. 类别名称本身去“型/端/类”后的核心词
    core_name = re.sub(r"[型端类]$", "", cat.get("name", "").strip())
    if len(core_name) >= 2 and core_name not in seen:
        seen.add(core_name)
        terms.append((core_name, 2.2))

    # 3. 从判定标准/学术说明中提取 2-4 字中文实质短语作为补充匹配词
    desc = cat.get("description", "")
    desc_chunks = re.findall(r"[\u4e00-\u9fff]{2,6}", desc)
    generic_skip = {"政府", "通过", "以及", "方式", "手段", "政策", "工具", "条款", "领域", "发展", "环节", "聚焦", "归属", "维度", "行为", "主体"}
    for chunk in desc_chunks:
        # 切取有意义的 2-4 字短语
        sub_candidates = [chunk] if len(chunk) <= 4 else [chunk[:2], chunk[-2:], chunk[:4]]
        for c in sub_candidates:
            if len(c) >= 2 and c not in seen and c not in generic_skip:
                seen.add(c)
                terms.append((c, 1.0))

    return terms


def _offline_classify_single_dynamic(
    clause: str,
    framework: Dict[str, Any],
    compiled_rules: Dict[str, List[Tuple[str, float]]],
) -> Tuple[str, str, float, str]:
    """基于当前理论框架动态关键词对单条政策条款进行离线规则分类（绝不发生 KeyError）。"""
    categories = framework.get("categories", [])
    if not categories:
        return "未分类", "通用政策条款", 0.50, "未检测到有效类别定义。"

    scores: Dict[str, float] = {c["name"]: 0.0 for c in categories}
    hits_by_cat: Dict[str, List[Tuple[str, float]]] = {c["name"]: [] for c in categories}

    for cat in categories:
        cat_name = cat["name"]
        for term, weight in compiled_rules.get(cat_name, []):
            if term in clause:
                scores[cat_name] += weight
                hits_by_cat[cat_name].append((term, weight))

    best_cat = max(scores.items(), key=lambda x: x[1])[0]
    best_score = scores[best_cat]
    total_score = sum(scores.values())

    if best_score <= 0:
        # 兜底：按条款与各类别说明的字符重叠度选择最相近类别，保证安全不报错
        best_overlap = -1
        for cat in categories:
            desc_chars = set(re.findall(r"[\u4e00-\u9fff]", cat.get("name", "") + cat.get("description", "")))
            overlap = sum(1 for ch in desc_chars if ch in clause)
            if overlap > best_overlap:
                best_overlap = overlap
                best_cat = cat["name"]
        return (
            best_cat,
            f"{best_cat}综合举措",
            0.60,
            f"未直接命中预设高权重词，依据文本语义重叠度兜底归入【{best_cat}】（建议切换大模型进一步精细编码）。",
        )

    hits_sorted = sorted(hits_by_cat[best_cat], key=lambda x: x[1], reverse=True)
    top_kws = [h[0] for h in hits_sorted[:3]]
    sub_tool = f"{top_kws[0]}相关工具" if len(top_kws[0]) <= 8 else top_kws[0][:10]
    dominance = best_score / total_score if total_score > 0 else 0.7
    confidence = round(min(0.95, 0.66 + 0.27 * dominance), 2)
    reason = f"条款命中【{best_cat}】核心特征词“{'、'.join(top_kws)}”，符合该类别在【{framework.get('name', '当前框架')}】下的判定口径。"
    return best_cat, sub_tool, confidence, reason


def _build_offline_academic_summary(df: pd.DataFrame, framework: Dict[str, Any]) -> str:
    """完全动态地根据当前理论框架与编码分布生成农经学术风格解读。"""
    if df.empty:
        return "当前样本暂无可编码政策条款。"
    total = len(df)
    counts = df["工具大类"].value_counts()
    categories = framework.get("categories", [])
    cat_names = [c["name"] for c in categories] if categories else list(counts.index)

    stats = []
    for name in cat_names:
        n = int(counts.get(name, 0))
        pct = n / total * 100 if total > 0 else 0.0
        stats.append((name, n, pct))

    stats_sorted = sorted(stats, key=lambda x: x[2], reverse=True)
    dist_text = "、".join(f"**{name}**占比 **{pct:.1f}%**（{n}条）" for name, n, pct in stats)
    dominant = stats_sorted[0][0]
    weakest = stats_sorted[-1][0]

    return (
        f"基于【{framework.get('name', '当前编码框架')}】对 {total} 条核心涉农政策条款的离线量化编码结果显示，"
        f"各类别分布为：{dist_text}。整体上呈现以**{dominant}**为主导、多维政策手段协同发力的结构特征，"
        f"而**{weakest}**所占比重相对偏低。从农业经济管理实证视角看，建议在保持核心政策定力的同时，"
        f"进一步关注{weakest}相关举措的配套落地，提升政策组合的结构均衡性；正式论文发表前建议使用大模型引擎复核编码并检验稳健性。"
    )


def offline_code_clauses(
    clause_records: List[Dict[str, Any]],
    framework: Optional[Dict[str, Any]] = None,
    coding_mode: str = "fast",
    progress_callback: Optional[Callable[[int, int, str], None]] = None,
) -> Dict[str, Any]:
    """无需 API Key 的动态离线规则兜底编码模式（自动适配三分法、四分法及任意自定义框架）。"""
    active_fw = framework or get_preset_framework("Rothwell & Zegveld 政策工具三分法")
    fw_hash = active_fw.get("framework_hash") or compute_framework_hash(active_fw)

    if progress_callback:
        progress_callback(0, 1, f"正在使用离线规则引擎按【{active_fw['name']}】编码 {len(clause_records)} 条政策条款...")

    compiled_rules = {
        cat["name"]: _extract_terms_from_category(cat)
        for cat in active_fw.get("categories", [])
    }

    rows: List[Dict[str, Any]] = []
    for rec in clause_records:
        tool_type, sub_tool, conf, reason = _offline_classify_single_dynamic(
            rec["clause"], active_fw, compiled_rules
        )
        rows.append(
            {
                "条款编号": rec["clause_id"],
                "年份": rec["year"] if rec["year"] is not None else "未识别",
                "来源文件": rec["source_file"],
                "政策条款": rec["clause"],
                "工具大类": tool_type,
                "子工具": sub_tool,
                "置信度": conf,
                "编码依据": reason,
            }
        )
    df = pd.DataFrame(rows)
    if progress_callback:
        progress_callback(1, 1, f"离线规则编码完成（共 {len(df)} 条）。")

    return {
        "df": df,
        "academic_summary": _build_offline_academic_summary(df, active_fw),
        "engine_used": "离线规则兜底 (offline-rule-v1)",
        "framework_name": active_fw["name"],
        "framework_categories": [{"name": c["name"], "code": c["code"]} for c in active_fw.get("categories", [])],
        "framework_hash": fw_hash,
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "coding_mode": coding_mode,
        "fallback_used": False,
        "warning": None,
        "fatal_error": None,
        "aborted": False,
        "from_cache": False,
    }


def _extract_json_payload(raw_content: str) -> Dict[str, Any]:
    """从大模型返回文本中容错提取合法 JSON 对象。"""
    cleaned = (raw_content or "").strip()
    fence_match = re.search(r"```(?:json)?\s*([\s\S]*?)```", cleaned, flags=re.IGNORECASE)
    if fence_match:
        cleaned = fence_match.group(1).strip()

    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start != -1 and end != -1 and end > start:
            return json.loads(cleaned[start : end + 1])
        raise


def _normalize_tool_type(raw_label: str, valid_names: List[str]) -> str:
    """将模型输出的工具类别严格映射到当前框架的合法类别列表中。"""
    text = (raw_label or "").strip()
    if text in valid_names:
        return text
    for valid in valid_names:
        if valid in text or text in valid:
            return valid
    # 针对三分法英文输出兜底
    lowered = text.lower()
    if "supply" in lowered and "供给型" in valid_names:
        return "供给型"
    if "demand" in lowered and "需求型" in valid_names:
        return "需求型"
    if "env" in lowered and "环境型" in valid_names:
        return "环境型"
    return valid_names[0] if valid_names else text


def classify_fatal_api_error(exc: Exception, engine: str, model_name: str, base_url: str) -> Optional[str]:
    """识别 401 鉴权失败、402/余额不足或模型配置错误，命中时立即停止后续批次并输出中文排查指引。"""
    status_code = getattr(exc, "status_code", None)
    raw_msg = str(exc)
    lowered = raw_msg.lower()
    exc_name = type(exc).__name__.lower()

    if (
        status_code == 401
        or "authenticationerror" in exc_name
        or "401" in lowered
        or "invalid_api_key" in lowered
        or "incorrect api key" in lowered
        or "unauthorized" in lowered
        or "api key not valid" in lowered
    ):
        return (
            f"鉴权失败（HTTP 401，已立即终止后续批次以避免重复报错）。\n"
            f"排查建议：\n"
            f"1. 检查 API Key 是否复制完整（例如 DeepSeek / OpenAI 密钥是否漏掉了开头的 `sk-`）；\n"
            f"2. 确认当前所选引擎（{engine}）及接口地址（`{base_url}`）与该 API Key 所属平台一致；\n"
            f"3. 确认密钥未过期、未被禁用，或先切换为【离线规则兜底】模式继续体验。"
        )

    if (
        status_code == 402
        or "insufficient balance" in lowered
        or "insufficient_quota" in lowered
        or "exceeded your current quota" in lowered
        or "arrearage" in lowered
        or "billing" in lowered
        or "余额不足" in raw_msg
        or "credit balance is too low" in lowered
    ):
        return (
            f"账户余额不足或 API 额度已用尽（已立即终止后续批次）。\n"
            f"排查建议：\n"
            f"1. 前往 {engine} 开放平台控制台检查账户余额、账单状态或免费额度；\n"
            f"2. 充值或更换可用账号后重试，或先切换为【离线规则兜底】模式演示。"
        )

    if (
        status_code == 404
        or "model_not_found" in lowered
        or "does not exist" in lowered
    ):
        return (
            f"接口或模型不存在（HTTP 404，已立即终止后续批次）。\n"
            f"排查建议：请检查侧边栏模型名称 `{model_name}` 与接口地址 `{base_url}` 是否拼写正确且当前账号有权限调用。"
        )

    return None


def code_policy_clauses(
    clause_records: List[Dict[str, Any]],
    engine: str = "离线规则兜底",
    model_name: Optional[str] = None,
    api_key: str = "",
    custom_base_url: str = "",
    framework: Optional[Dict[str, Any]] = None,
    coding_mode: str = "fast",
    batch_size: int = 12,
    progress_callback: Optional[Callable[[int, int, str], None]] = None,
) -> Dict[str, Any]:
    """统一执行多理论框架政策工具编码：支持 DeepSeek / Gemini / OpenAI (GPT) 与离线兜底。"""
    active_fw = framework or get_preset_framework("Rothwell & Zegveld 政策工具三分法")
    fw_hash = active_fw.get("framework_hash") or compute_framework_hash(active_fw)
    fw_cats_meta = [{"name": c["name"], "code": c["code"]} for c in active_fw.get("categories", [])]
    valid_names = [c["name"] for c in fw_cats_meta]
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    if not clause_records:
        return {
            "df": pd.DataFrame(
                columns=["条款编号", "年份", "来源文件", "政策条款", "工具大类", "子工具", "置信度", "编码依据"]
            ),
            "academic_summary": "暂无可编码的政策条款，请先加载政策文本。",
            "engine_used": engine,
            "framework_name": active_fw["name"],
            "framework_categories": fw_cats_meta,
            "framework_hash": fw_hash,
            "generated_at": now_str,
            "coding_mode": coding_mode,
            "fallback_used": False,
            "warning": "未检测到有效政策条款。",
            "fatal_error": None,
            "aborted": False,
            "from_cache": False,
        }

    if engine == "离线规则兜底" or engine not in ENGINE_CONFIGS:
        return offline_code_clauses(
            clause_records,
            framework=active_fw,
            coding_mode=coding_mode,
            progress_callback=progress_callback,
        )

    cfg = ENGINE_CONFIGS[engine]
    resolved_key = resolve_api_key(engine, api_key)
    chosen_model = (model_name or cfg["default_model"] or "").strip()
    effective_base_url = (resolve_base_url(engine, custom_base_url) or "").strip()

    if engine == "其他 OpenAI 兼容模型（自定义）":
        missing_fields: List[str] = []
        if not effective_base_url:
            missing_fields.append("Base URL（接口地址）")
        if not chosen_model:
            missing_fields.append("模型名称（Model）")
        if missing_fields:
            return {
                "df": pd.DataFrame(
                    columns=["条款编号", "年份", "来源文件", "政策条款", "工具大类", "子工具", "置信度", "编码依据"]
                ),
                "academic_summary": "",
                "engine_used": f"{engine} ({chosen_model or '未填写模型'})",
                "framework_name": active_fw["name"],
                "framework_categories": fw_cats_meta,
                "framework_hash": fw_hash,
                "generated_at": now_str,
                "coding_mode": coding_mode,
                "fallback_used": False,
                "warning": None,
                "fatal_error": f"使用【其他 OpenAI 兼容模型（自定义）】前，请先在左侧边栏填写：{'、'.join(missing_fields)}。",
                "aborted": True,
                "from_cache": False,
            }

    if not resolved_key:
        offline_res = offline_code_clauses(
            clause_records,
            framework=active_fw,
            coding_mode=coding_mode,
            progress_callback=progress_callback,
        )
        offline_res["fallback_used"] = True
        offline_res["warning"] = (
            f"未检测到 {engine} 的有效 API Key（既未在侧边栏填写，也未在 .env 中配置 {cfg['env_key']}），"
            f"已自动降级为【离线规则兜底模式】按【{active_fw['name']}】完成编码演示。"
        )
        return offline_res

    system_prompt = build_system_prompt(active_fw)
    compiled_offline_rules = {
        cat["name"]: _extract_terms_from_category(cat)
        for cat in active_fw.get("categories", [])
    }

    client = OpenAI(
        api_key=resolved_key,
        base_url=effective_base_url,
        timeout=75.0,
    )

    batches = [
        clause_records[i : i + batch_size]
        for i in range(0, len(clause_records), batch_size)
    ]
    total_batches = len(batches)

    all_rows: List[Dict[str, Any]] = []
    summaries: List[str] = []
    warnings: List[str] = []
    fallback_used = False

    for batch_idx, batch in enumerate(batches, start=1):
        if progress_callback:
            progress_callback(
                batch_idx - 1,
                total_batches,
                f"正在调用 {engine} ({chosen_model}) 按【{active_fw['name']}】处理第 {batch_idx}/{total_batches} 批（本批 {len(batch)} 条）...",
            )

        prompt_lines = [
            f"请严格依据【{active_fw['name']}】（合法类别仅限：{valid_names}），对以下 {len(batch)} 条涉农政策条款编码并输出严格 JSON："
        ]
        for rec in batch:
            yr_str = f"{rec['year']}年" if rec["year"] is not None else "未知年份"
            clause_excerpt = rec["clause"][:450]
            prompt_lines.append(f"[{rec['clause_id']}] ({yr_str}·{rec['source_file']}) {clause_excerpt}")
        user_prompt = "\n".join(prompt_lines)

        try:
            response = client.chat.completions.create(
                model=chosen_model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                temperature=0.1,
            )
            content = response.choices[0].message.content or ""
            payload = _extract_json_payload(content)
            items = payload.get("items", [])
            if not isinstance(items, list) or not items:
                raise ValueError("模型返回的 JSON 缺少有效的 items 列表。")

            item_by_id = {
                int(it.get("clause_id")): it
                for it in items
                if str(it.get("clause_id", "")).isdigit()
            }

            for idx, rec in enumerate(batch):
                matched = item_by_id.get(rec["clause_id"])
                if matched is None and idx < len(items):
                    matched = items[idx]

                if matched is not None:
                    tool_type = _normalize_tool_type(str(matched.get("tool_type", "")), valid_names)
                    sub_tool = str(matched.get("sub_tool", "政策子工具")).strip() or "政策子工具"
                    try:
                        conf = round(max(0.0, min(1.0, float(matched.get("confidence", 0.85)))), 2)
                    except (TypeError, ValueError):
                        conf = 0.85
                    reason = str(matched.get("reason", "模型依据当前框架判定标准分类。")).strip()
                else:
                    tool_type, sub_tool, conf, reason = _offline_classify_single_dynamic(
                        rec["clause"], active_fw, compiled_offline_rules
                    )
                    fallback_used = True

                all_rows.append(
                    {
                        "条款编号": rec["clause_id"],
                        "年份": rec["year"] if rec["year"] is not None else "未识别",
                        "来源文件": rec["source_file"],
                        "政策条款": rec["clause"],
                        "工具大类": tool_type,
                        "子工具": sub_tool,
                        "置信度": conf,
                        "编码依据": reason,
                    }
                )

            batch_summary = str(payload.get("academic_summary", "")).strip()
            if batch_summary:
                summaries.append(batch_summary)

        except Exception as exc:
            fatal_msg = classify_fatal_api_error(exc, engine, chosen_model, effective_base_url)
            if fatal_msg:
                if progress_callback:
                    progress_callback(total_batches, total_batches, "检测到鉴权或额度异常，已立即中止后续请求。")
                return {
                    "df": pd.DataFrame(all_rows),
                    "academic_summary": "",
                    "engine_used": f"{engine} ({chosen_model})",
                    "framework_name": active_fw["name"],
                    "framework_categories": fw_cats_meta,
                    "framework_hash": fw_hash,
                    "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    "coding_mode": coding_mode,
                    "fallback_used": False,
                    "warning": None,
                    "fatal_error": fatal_msg,
                    "aborted": True,
                    "from_cache": False,
                }

            fallback_used = True
            err_msg = f"{type(exc).__name__}: {str(exc)[:160]}"
            warnings.append(
                f"第 {batch_idx}/{total_batches} 批调用 {engine} ({chosen_model}) 失败（{err_msg}），该批次已自动回退为离线规则兜底编码。"
            )
            batch_offline = offline_code_clauses(batch, framework=active_fw, coding_mode=coding_mode)["df"]
            all_rows.extend(batch_offline.to_dict(orient="records"))

    if progress_callback:
        progress_callback(total_batches, total_batches, f"全部 {total_batches} 批编码完成！")

    final_df = pd.DataFrame(all_rows)
    if summaries:
        academic_summary = "\n\n".join(summaries[:3])
    else:
        academic_summary = _build_offline_academic_summary(final_df, active_fw)

    engine_label = f"{engine} ({chosen_model})"
    if custom_base_url.strip():
        engine_label += " [自定义端点]"
    if fallback_used:
        engine_label += " [部分离线兜底]"

    return {
        "df": final_df,
        "academic_summary": academic_summary,
        "engine_used": engine_label,
        "framework_name": active_fw["name"],
        "framework_categories": fw_cats_meta,
        "framework_hash": fw_hash,
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "coding_mode": coding_mode,
        "fallback_used": fallback_used,
        "warning": "；".join(warnings) if warnings else None,
        "fatal_error": None,
        "aborted": False,
        "from_cache": False,
    }
