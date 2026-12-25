"""涉农政策文本读取、年份提取、自定义词典分词与条款切分模块。"""

from __future__ import annotations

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
_CLAUSE_SPLIT_RE = re.compile(r"[。；！？\r\n]+")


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
            # 仅取第一列词条，兼容带词频/词性的词典行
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


def split_clauses(text: str, min_len: int = 18) -> List[str]:
    """将政策全文按句号、分号与换行切分为独立可编码条款。"""
    clauses: List[str] = []
    for seg in _CLAUSE_SPLIT_RE.split(text):
        cleaned = re.sub(r"\s+", "", seg).strip("、，：:()（） ")
        if len(cleaned) < min_len:
            continue
        # 过滤纯章节标题行（例如“一、确保国家粮食安全”）
        if re.match(r"^[一二三四五六七八九十]+、", cleaned) and len(cleaned) < 28:
            continue
        clauses.append(cleaned)
    return clauses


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

    return {
        "filename": filename,
        "year": year,
        "char_count": non_space_chars,
        "token_count": len(tokens),
        "clause_count": len(clauses),
        "raw_text": normalized_text,
        "tokens": tokens,
        "clauses": clauses,
    }


def load_sample_documents(
    sample_dir: Path = DEFAULT_SAMPLE_DIR,
    extra_dict_words: Optional[Iterable[str]] = None,
) -> List[Dict[str, Any]]:
    """一键读取 data/sample_policies/ 下的示例涉农政策文档。"""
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
