"""涉农政策文本读取、年份提取、自定义词典分词与公文智能条款切分模块。"""

from __future__ import annotations

import hashlib
import io
import re
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Set

import jieba
from docx import Document
from pypdf import PdfReader

BASE_DIR = Path(__file__).resolve().parent.parent
DEFAULT_AGRI_DICT = BASE_DIR / "data" / "dicts" / "agri_dict.txt"
DEFAULT_STOPWORDS = BASE_DIR / "data" / "dicts" / "stopwords.txt"
DEFAULT_SAMPLE_DIR = BASE_DIR / "data" / "sample_policies"

_DICT_INITIALIZED = False
_CHINESE_WORD_RE = re.compile(r"^[\u4e00-\u9fff]+$")
_YEAR_RE = re.compile(r"(19\d{2}|20\d{2})")
_SENTENCE_SPLIT_RE = re.compile(r"(?<=[。；！？])")

# 公文非实质性条款（标题、落款、电头、纯一级标题、套话结尾）识别正则
_DATELINE_RE = re.compile(r"^新华社.{0,12}日电$")
_DATE_LINE_RE = re.compile(r"^[（(]\d{4}年\d{1,2}月\d{1,2}日[）)]$")
_MAJOR_HEADER_RE = re.compile(r"^[一二三四五六七八九十]+、")
_SUB_ITEM_RE = re.compile(r"^[（(][一二三四五六七八九十百]+[）)]")
_DOC_TITLE_RE = re.compile(r"^中共中央\s*国务院关于.+的意见")
_CLOSING_SLOGAN_RE = re.compile(r"^(让我们|我们要)(更加)?紧密(地)?团结在以.+为核心的党中央周围")


def load_word_list(file_path: Path) -> List[str]:
    """按 UTF-8 读取词表文件，忽略空行与 # 注释行。"""
    if not file_path.exists():
        return []
    words: List[str] = []
    with file_path.open("r", encoding="utf-8") as f:
        for line in f:
            word = line.strip()
            if not word or word.startswith("#"):
                continue
            token = word.split()[0]
            if token:
                words.append(token)
    return words


def init_jieba_dict(
    dict_path: Path = DEFAULT_AGRI_DICT,
    extra_words: Optional[Iterable[str]] = None,
    force_reload: bool = False,
) -> List[str]:
    """加载农经自定义词典到 jieba，确保专业复合词不被错误切分。"""
    global _DICT_INITIALIZED
    words = load_word_list(dict_path)
    if extra_words:
        words.extend(w.strip() for w in extra_words if w and w.strip())

    if not _DICT_INITIALIZED or force_reload:
        for w in words:
            jieba.add_word(w, freq=10000)
        _DICT_INITIALIZED = True
    elif extra_words:
        for w in extra_words:
            if w and w.strip():
                jieba.add_word(w.strip(), freq=10000)
    return words


def load_stopwords(stopwords_path: Path = DEFAULT_STOPWORDS) -> Set[str]:
    """加载中文及涉农公文停用词集合。"""
    return set(load_word_list(stopwords_path))


def extract_year_from_filename(filename: str, fallback_text: str = "") -> Optional[int]:
    """优先从文件名正则提取 4 位年份，未匹配时回退检查正文前 300 字。"""
    match = _YEAR_RE.search(filename)
    if match:
        return int(match.group(1))
    if fallback_text:
        head_match = _YEAR_RE.search(fallback_text[:300])
        if head_match:
            return int(head_match.group(1))
    return None


def read_text_from_bytes(filename: str, raw_bytes: bytes) -> str:
    """根据扩展名从字节流提取纯文本，支持 .txt / .docx / .pdf。"""
    suffix = Path(filename).suffix.lower()
    if suffix == ".txt":
        for enc in ("utf-8-sig", "utf-8", "gb18030"):
            try:
                return raw_bytes.decode(enc)
            except UnicodeDecodeError:
                continue
        return raw_bytes.decode("utf-8", errors="replace")

    if suffix == ".docx":
        doc = Document(io.BytesIO(raw_bytes))
        parts: List[str] = []
        for para in doc.paragraphs:
            text = para.text.strip()
            if text:
                parts.append(text)
        for table in doc.tables:
            for row in table.rows:
                row_text = " ".join(cell.text.strip() for cell in row.cells if cell.text.strip())
                if row_text:
                    parts.append(row_text)
        return "\n".join(parts)

    if suffix == ".pdf":
        reader = PdfReader(io.BytesIO(raw_bytes))
        pages: List[str] = []
        for page in reader.pages:
            extracted = (page.extract_text() or "").strip()
            if extracted:
                pages.append(extracted)
        return "\n".join(pages)

    raise ValueError(f"不支持的文件格式：{suffix}（仅支持 .txt / .docx / .pdf）")


def read_policy_file(file_path: Path) -> str:
    """从本地路径读取政策文件，文本文件显式采用 UTF-8 编码。"""
    suffix = file_path.suffix.lower()
    if suffix == ".txt":
        try:
            with file_path.open("r", encoding="utf-8") as f:
                return f.read()
        except UnicodeDecodeError:
            with file_path.open("r", encoding="gb18030", errors="replace") as f:
                return f.read()
    raw_bytes = file_path.read_bytes()
    return read_text_from_bytes(file_path.name, raw_bytes)


def tokenize_text(
    text: str,
    stopwords: Optional[Set[str]] = None,
    min_word_len: int = 2,
) -> List[str]:
    """使用 jieba 对涉农政策文本进行精准分词与停用词清洗。"""
    init_jieba_dict()
    stop_set = stopwords if stopwords is not None else load_stopwords()
    cleaned_tokens: List[str] = []
    for token in jieba.lcut(text):
        word = token.strip()
        if len(word) < min_word_len:
            continue
        if word in stop_set:
            continue
        if not _CHINESE_WORD_RE.match(word):
            continue
        cleaned_tokens.append(word)
    return cleaned_tokens


def _is_non_substantive_line(line: str, min_len: int) -> bool:
    """判断是否为纯标题、发文日期、电头或过短过渡句。"""
    if len(line) < min_len:
        return True
    if _DATELINE_RE.match(line) or _DATE_LINE_RE.match(line):
        return True
    if _DOC_TITLE_RE.match(line) and "。" not in line:
        return True
    # 纯一级章节标题（如“一、确保国家粮食安全”），不含句号实质条文
    if _MAJOR_HEADER_RE.match(line) and "。" not in line and len(line) < 48:
        return True
    # 仅含编号小标题但无正文
    if _SUB_ITEM_RE.match(line) and len(line) < 28 and line.count("。") <= 1:
        return True
    # 末尾号召性套话段落（非具体政策工具）
    if _CLOSING_SLOGAN_RE.match(line):
        return True
    return False


def _split_long_paragraph(para: str, max_len: int = 420, min_len: int = 24) -> List[str]:
    """将超长公文自然段按完整句界切分为适中条款，保留编号前缀。"""
    if len(para) <= max_len:
        return [para]

    sentences = [s.strip() for s in _SENTENCE_SPLIT_RE.split(para) if s.strip()]
    if len(sentences) <= 1:
        return [para]

    chunks: List[str] = []
    buf = ""
    for sent in sentences:
        if not buf:
            buf = sent
        elif len(buf) + len(sent) <= max_len:
            buf += sent
        else:
            if len(buf) >= min_len:
                chunks.append(buf)
            buf = sent
    if buf:
        if len(buf) < min_len and chunks:
            chunks[-1] += buf
        elif len(buf) >= min_len:
            chunks.append(buf)
    return chunks


def split_clauses(text: str, min_len: int = 24) -> List[str]:
    """按公文自然段与条目标号（如“一、”“（一）”）智能提取实质性政策条款。

    自动过滤纯标题、发文日期、电头、号召性结语及过短过渡句；
    对于不含自然段结构的短文本，自动按句号/分号回退切分。
    """
    normalized = text.replace("\r\n", "\n").strip()
    raw_paras = [re.sub(r"\s+", " ", p).strip() for p in re.split(r"\n+", normalized) if p.strip()]

    # 若文本包含标准公文条目标号（如“（一）”），按自然段为主提取完整政策条目
    has_official_subitems = sum(1 for p in raw_paras if _SUB_ITEM_RE.match(p)) >= 3

    clauses: List[str] = []
    if has_official_subitems:
        for para in raw_paras:
            compact = re.sub(r"\s+", "", para)
            if _is_non_substantive_line(compact, min_len=min_len):
                continue
            # 保留完整条目段落；仅当单段极长（>520字）时才按句切分，避免 LLM 截断
            for chunk in _split_long_paragraph(compact, max_len=520, min_len=min_len):
                clauses.append(chunk)
    else:
        for para in raw_paras:
            compact = re.sub(r"\s+", "", para)
            if _is_non_substantive_line(compact, min_len=min_len):
                continue
            # 无条目标号的普通政策文本，按句号/分号切分实质句子
            for seg in re.split(r"[。；！？]+", compact):
                seg = seg.strip("、，：:()（） ")
                if not _is_non_substantive_line(seg, min_len=min_len):
                    clauses.append(seg)

    return clauses


def select_core_clauses(clauses: List[str], max_count: int = 8) -> List[str]:
    """快速精选模式：按全文位置均匀抽样代表性核心条款，覆盖前中后全部章节。"""
    if len(clauses) <= max_count:
        return list(clauses)
    if max_count <= 0:
        return []

    # 优先挑选带正式编号（一）（二）...的实质性政策条目
    numbered = [c for c in clauses if _SUB_ITEM_RE.match(c)]
    pool = numbered if len(numbered) >= max_count else clauses

    step = (len(pool) - 1) / max(1, max_count - 1) if max_count > 1 else 0
    picked_indices = sorted({int(round(i * step)) for i in range(max_count)})
    return [pool[idx] for idx in picked_indices if idx < len(pool)]


def process_document(
    filename: str,
    raw_text: str,
    stopwords: Optional[Set[str]] = None,
) -> Dict[str, Any]:
    """将单份政策原文解析为标准化结构字典。"""
    normalized_text = raw_text.replace("\r\n", "\n").strip()
    year = extract_year_from_filename(filename, fallback_text=normalized_text)
    tokens = tokenize_text(normalized_text, stopwords=stopwords)
    clauses = split_clauses(normalized_text)
    non_space_chars = len(re.sub(r"\s+", "", normalized_text))
    content_hash = hashlib.sha256(normalized_text.encode("utf-8")).hexdigest()[:16]

    return {
        "filename": filename,
        "year": year,
        "char_count": non_space_chars,
        "token_count": len(tokens),
        "clause_count": len(clauses),
        "content_hash": content_hash,
        "raw_text": normalized_text,
        "tokens": tokens,
        "clauses": clauses,
    }


def retokenize_documents(
    docs: List[Dict[str, Any]],
    extra_dict_words: Optional[Iterable[str]] = None,
) -> List[Dict[str, Any]]:
    """当用户新增自定义主题维度关键词后，动态注册词典并重新分词，保证统计与词云口径一致。"""
    init_jieba_dict(extra_words=extra_dict_words)
    stopwords = load_stopwords()
    updated: List[Dict[str, Any]] = []
    for doc in docs:
        tokens = tokenize_text(doc.get("raw_text", ""), stopwords=stopwords)
        new_doc = dict(doc)
        new_doc["tokens"] = tokens
        new_doc["token_count"] = len(tokens)
        updated.append(new_doc)
    return updated


def load_sample_documents(
    sample_dir: Path = DEFAULT_SAMPLE_DIR,
    extra_dict_words: Optional[Iterable[str]] = None,
) -> List[Dict[str, Any]]:
    """一键读取 data/sample_policies/ 下的涉农政策文档（已升级为 2020–2026 真实中央一号文件）。"""
    init_jieba_dict(extra_words=extra_dict_words)
    stopwords = load_stopwords()
    if not sample_dir.exists():
        return []

    docs: List[Dict[str, Any]] = []
    supported_ext = {".txt", ".docx", ".pdf"}
    for path in sorted(sample_dir.iterdir()):
        if path.is_file() and path.suffix.lower() in supported_ext:
            text = read_policy_file(path)
            docs.append(process_document(path.name, text, stopwords=stopwords))

    docs.sort(key=lambda d: (d["year"] is None, d["year"] or 9999, d["filename"]))
    return docs
