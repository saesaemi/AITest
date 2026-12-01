"""사내 문서 Q&A MCP 서버 (stdio).

Hermes가 이 서버를 하위 프로세스로 띄우고 도구 3개를 쓴다.
- search_documents: 질문과 관련된 조항을 찾는다.
- list_documents: 읽을 수 있는 문서 목록을 본다.
- get_document: 문서 전체를 읽는다.

권한(role)은 일부러 도구 인자로 받지 않는다. 인자로 받으면 LLM이 "나는 인사팀이야"라는
말에 속아 hr 문서를 열 수 있다. 1주차에는 환경 변수로 고정하고, 4~5주차에 Slack 사용자 ID에서
역할을 찾아 넣는 방식으로 바꾼다.
"""

from __future__ import annotations

import os
from pathlib import Path

from mcp.server.mcpserver import MCPServer

from doc_qa.search import DocumentIndex

ROOT = Path(__file__).resolve().parents[2]
DOCS_DIR = Path(os.environ.get("DOCQA_DOCS_DIR", ROOT / "data" / "docs"))
ROLE = os.environ.get("DOCQA_ROLE", "employee")

index = DocumentIndex(DOCS_DIR)

server = MCPServer(
    name="company-docs",
    instructions=(
        "가상 회사 '에이엑스랩'의 사내 규정 문서를 검색한다. "
        "규정 관련 질문에는 먼저 search_documents로 근거 조항을 찾고, "
        "답변 끝에 [문서 제목 > 섹션] 형식으로 출처를 붙인다. "
        "검색 결과가 없으면 추측하지 말고 해당 내용을 찾지 못했다고 답한다."
    ),
)


@server.tool()
def search_documents(query: str, top_k: int = 3) -> str:
    """사내 규정에서 질문과 관련된 조항을 찾는다. 휴가, 출장, 경비, 보안 같은 질문에 쓴다.

    Args:
        query: 찾을 내용 (예: "연차 신청은 며칠 전까지?")
        top_k: 돌려받을 조항 수 (1~5)
    """
    top_k = max(1, min(top_k, 5))
    results = index.search(query, role=ROLE, top_k=top_k)
    if not results:
        return "관련 조항을 찾지 못했습니다."
    blocks = []
    for chunk, score in results:
        blocks.append(
            f"[{chunk.doc_title} > {chunk.section}] (doc_id={chunk.doc_id}, score={score:.2f})\n{chunk.text}"
        )
    return "\n\n---\n\n".join(blocks)


@server.tool()
def list_documents() -> str:
    """현재 사용자가 읽을 수 있는 사내 문서 목록을 보여준다."""
    docs = index.list_documents(role=ROLE)
    return "\n".join(f"- {d.id}: {d.title} (수정일 {d.updated})" for d in docs)


@server.tool()
def get_document(doc_id: str) -> str:
    """문서 전체 내용을 읽는다. doc_id는 list_documents나 search_documents 결과에서 얻는다."""
    doc = index.get_document(doc_id, role=ROLE)
    # 권한이 없을 때도 "없음"과 같은 답을 준다. 문서가 존재한다는 사실 자체를 숨기기 위해서다.
    if doc is None:
        return f"'{doc_id}' 문서를 찾을 수 없습니다."
    return f"# {doc.title}\n(수정일 {doc.updated})\n\n{doc.body}"


def main() -> None:
    server.run("stdio")


if __name__ == "__main__":
    main()
