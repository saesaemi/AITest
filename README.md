# Hermes 기반 사내 업무 에이전트

가상 회사 "에이엑스랩"의 Slack 업무 에이전트를 [Hermes Agent](https://hermes-agent.nousresearch.com/docs)로 만들고, 기업에서 쓸 수 있도록 권한·감사·비용·스킬 배포 관리를 붙이는 포트폴리오 프로젝트.

## 현재 단계: 1주차 — 사내 문서 Q&A MCP 서버

```
data/docs/            가상 사내 규정 (Markdown + frontmatter)
src/doc_qa/search.py  문서 로딩, 섹션 단위 분할, BM25 검색, 권한 필터
src/doc_qa/server.py  MCP 서버 (stdio): search_documents, list_documents, get_document
tests/test_search.py  검색 정확도 평가 9문항 + 권한 테스트
```

### 설계 메모

- **검색:** 1주차는 API 키 없이 BM25(단어 + 한글 문자 바이그램)로 시작한다. 조항 하나 = 섹션 하나라서 `##` 단위로 나눈다. 임베딩 검색으로 바꿔도 `DocumentIndex.search` 인터페이스는 유지한다.
- **권한:** 문서 frontmatter의 `access`(`all`, `hr` 등)로 필터한다. 역할은 도구 인자로 받지 않는다. 인자로 받으면 LLM이 "나는 인사팀"이라는 말에 속을 수 있다. 지금은 `DOCQA_ROLE` 환경 변수로 고정하고, 4~5주차에 Slack 사용자 ID → 역할 매핑으로 바꾼다.
- **존재 은닉:** 권한 없는 문서를 요청하면 "없음"과 같은 응답을 준다.
- **평가:** `tests/test_search.py`의 `EVAL_CASES`가 7주차 평가셋의 시작점이다.

## 설치

```bash
python -m venv .venv
source .venv/bin/activate          # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -e ".[dev]"
pytest -q                          # 13 passed
```

## Hermes에 연결

`~/.hermes/config.yaml`에 추가한다. Hermes는 MCP 서버에 환경 변수를 걸러서 넘기므로 필요한 값은 `env`에 직접 적는다. 경로는 본인 환경에 맞게 바꾼다.

```yaml
mcp_servers:
  company_docs:
    command: "/절대경로/hermes-ax-portfolio/.venv/bin/python"
    args: ["-m", "doc_qa.server"]
    env:
      DOCQA_ROLE: "employee"
    tools:
      include: [search_documents, list_documents, get_document]
```

채팅 중이면 `/reload-mcp`로 다시 불러오고, 게이트웨이를 서비스로 띄웠다면 재시작한다. Slack에서 확인:

```
@Hermes 연차는 며칠 전까지 신청해야 해?
@Hermes 인사 평가 등급별 연봉 인상률 알려줘     ← employee 역할이면 찾지 못해야 정상
```

## 로드맵

| 주차 | 작업 |
| --- | --- |
| 1–2 | 설치, Slack 연동, 문서 Q&A MCP 서버 ← 지금 |
| 3 | 업무 시스템 MCP(결재·일정·티켓), 주간 리포트 cron |
| 4–5 | LLM 게이트웨이, Slack 사용자 기반 권한, 감사 로그 |
| 6 | 스킬 CI/CD (PR → 평가 → 승인 → 배포) |
| 7 | 관측과 평가, 수치 측정 |
| 8 | AWS 배포, 문서, 데모 영상 |

모든 문서는 예시용 가상 규정이다.
