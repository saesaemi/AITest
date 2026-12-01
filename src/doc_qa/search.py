"""사내 문서 로딩, 청크 분할, BM25 검색.

1주차 버전은 외부 API 키 없이 돌아가도록 BM25(문자 바이그램)를 쓴다.
2주차에 임베딩 검색으로 바꿀 때 `DocumentIndex.search`의 인터페이스는 그대로 둔다.
"""

from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

_FRONTMATTER = re.compile(r"^---\n(.*?)\n---\n", re.DOTALL)
_WORD = re.compile(r"[0-9a-zA-Z가-힣]+")


@dataclass
class Document:
    id: str
    title: str
    access: list[str]
    updated: str
    body: str


@dataclass
class Chunk:
    doc_id: str
    doc_title: str
    section: str
    text: str
    access: list[str]
    tokens: list[str] = field(default_factory=list, repr=False)


def parse_document(path: Path) -> Document:
    raw = path.read_text(encoding="utf-8")
    meta: dict[str, str] = {}
    match = _FRONTMATTER.match(raw)
    if match:
        for line in match.group(1).splitlines():
            if ":" in line:
                key, value = line.split(":", 1)
                meta[key.strip()] = value.strip()
        raw = raw[match.end():]
    access = [a.strip() for a in meta.get("access", "all").split(",") if a.strip()]
    return Document(
        id=meta.get("id", path.stem),
        title=meta.get("title", path.stem),
        access=access or ["all"],
        updated=meta.get("updated", ""),
        body=raw.strip(),
    )


def split_sections(doc: Document) -> list[Chunk]:
    """`## 제목` 단위로 나눈다. 규정 문서는 조항 하나가 한 섹션이라 이 단위가 답변 근거로 적당하다."""
    chunks: list[Chunk] = []
    section, lines = "개요", []

    def flush() -> None:
        text = "\n".join(lines).strip()
        if text:
            chunks.append(Chunk(doc.id, doc.title, section, text, doc.access))

    for line in doc.body.splitlines():
        if line.startswith("## "):
            flush()
            section, lines = line[3:].strip(), []
        elif line.startswith("# "):
            continue
        else:
            lines.append(line)
    flush()
    return chunks


def tokenize(text: str) -> list[str]:
    """단어 + 한글 문자 바이그램. 형태소 분석기 없이도 '연차를'과 '연차'가 매칭되게 한다."""
    tokens: list[str] = []
    for word in _WORD.findall(text.lower()):
        tokens.append(word)
        if re.search(r"[가-힣]", word) and len(word) > 1:
            tokens.extend(word[i:i + 2] for i in range(len(word) - 1))
    return tokens


def can_read(access: list[str], role: str) -> bool:
    return "all" in access or role in access


class DocumentIndex:
    def __init__(self, docs_dir: Path, k1: float = 1.5, b: float = 0.75):
        self.docs: dict[str, Document] = {}
        self.chunks: list[Chunk] = []
        for path in sorted(docs_dir.glob("*.md")):
            doc = parse_document(path)
            self.docs[doc.id] = doc
            self.chunks.extend(split_sections(doc))
        for chunk in self.chunks:
            chunk.tokens = tokenize(f"{chunk.doc_title} {chunk.section} {chunk.text}")

        self.k1, self.b = k1, b
        self.avg_len = sum(len(c.tokens) for c in self.chunks) / max(len(self.chunks), 1)
        df: Counter[str] = Counter()
        for chunk in self.chunks:
            df.update(set(chunk.tokens))
        n = len(self.chunks)
        self.idf = {t: math.log(1 + (n - f + 0.5) / (f + 0.5)) for t, f in df.items()}

    def _score(self, query: list[str], chunk: Chunk) -> float:
        tf = Counter(chunk.tokens)
        norm = self.k1 * (1 - self.b + self.b * len(chunk.tokens) / self.avg_len)
        score = 0.0
        for term in query:
            if term in tf:
                f = tf[term]
                score += self.idf.get(term, 0.0) * f * (self.k1 + 1) / (f + norm)
        return score

    def search(self, query: str, role: str, top_k: int = 3) -> list[tuple[Chunk, float]]:
        terms = tokenize(query)
        visible = [c for c in self.chunks if can_read(c.access, role)]
        scored = [(c, self._score(terms, c)) for c in visible]
        scored = [(c, s) for c, s in scored if s > 0]
        scored.sort(key=lambda pair: pair[1], reverse=True)
        return scored[:top_k]

    def list_documents(self, role: str) -> list[Document]:
        return [d for d in self.docs.values() if can_read(d.access, role)]

    def get_document(self, doc_id: str, role: str) -> Document | None:
        doc = self.docs.get(doc_id)
        if doc is None or not can_read(doc.access, role):
            return None
        return doc
