"""검색 품질과 권한 테스트.

EVAL_CASES는 7주차 평가셋의 씨앗이다. 문서를 추가할 때마다 질문을 같이 늘린다.
"""

from pathlib import Path

import pytest

from doc_qa.search import DocumentIndex, tokenize

DOCS = Path(__file__).resolve().parents[1] / "data" / "docs"


@pytest.fixture(scope="module")
def index() -> DocumentIndex:
    return DocumentIndex(DOCS)


# (질문, 기대하는 문서 id, 기대하는 섹션)
EVAL_CASES = [
    ("연차는 며칠 전까지 신청해야 해?", "leave-policy", "신청 절차"),
    ("반반차 한 달에 몇 번 쓸 수 있어?", "leave-policy", "반차와 반반차"),
    ("배우자 출산하면 휴가 며칠이야", "leave-policy", "경조 휴가"),
    ("서울 출장 숙박비 한도", "travel-expense", "숙박비 한도"),
    ("출장 다녀와서 경비 정산 언제까지 해야 돼?", "travel-expense", "경비 정산"),
    ("해외 출장 일비 얼마야", "travel-expense", "식비와 일비"),
    ("ChatGPT에 고객 정보 넣어도 돼?", "security-policy", "외부 AI 서비스 사용"),
    ("노트북 잃어버렸어 어디에 신고해", "security-policy", "보안 사고 신고"),
    ("비밀번호 몇 자 이상이어야 해", "security-policy", "비밀번호"),
]


@pytest.mark.parametrize("question,doc_id,section", EVAL_CASES)
def test_top1_hits_expected_section(index, question, doc_id, section):
    results = index.search(question, role="employee", top_k=1)
    assert results, f"결과 없음: {question}"
    chunk, _ = results[0]
    assert (chunk.doc_id, chunk.section) == (doc_id, section)


def test_employee_cannot_find_hr_only_document(index):
    results = index.search("평가 등급별 연봉 인상률", role="employee", top_k=5)
    assert all(chunk.doc_id != "hr-evaluation" for chunk, _ in results)
    assert index.get_document("hr-evaluation", role="employee") is None
    assert "hr-evaluation" not in {d.id for d in index.list_documents(role="employee")}


def test_hr_can_read_hr_only_document(index):
    results = index.search("평가 등급별 연봉 인상률", role="hr", top_k=1)
    assert results[0][0].doc_id == "hr-evaluation"
    assert index.get_document("hr-evaluation", role="hr") is not None


def test_unrelated_question_returns_nothing(index):
    assert index.search("xyzzy", role="employee") == []


def test_tokenize_matches_korean_particles():
    # '연차를'로 물어도 '연차'가 들어간 조항과 겹치는 토큰이 있어야 한다.
    assert set(tokenize("연차를")) & set(tokenize("연차"))
