---
description: >
  프로필의 보험상품 JSON을 판례·법령으로 검증한다.
  --bm25(기본) 또는 --embedding 방식 선택 가능.
  workspace/{profile}/{product}/validated_findings.json 저장.
---

# /validate

보험상품 취약점 JSON(DRAFT)을 판례·분쟁사례·법령으로 검증한다.

## 사용법

```
# 기본 (BM25, 빠름)
/validate --profile 김민준

# 임베딩 벡터 유사도 (정확, ANTHROPIC_API_KEY 필요)
/validate --profile 김민준 --embedding

# 특정 상품만
/validate --profile 김민준 --product 교보생명_통합암보험

# 최소 confidence 필터
/validate --profile 김민준 --min-confidence 0.7

# 방식 명시
/validate --profile 김민준 --bm25
/validate --profile 김민준 --embedding
```

## 사전 조건

```
data/profiles/{profile}/
  교보생명_통합암보험.json   ← contract-parser + vulnerability-spotter 결과
  삼성생명_종신보험.json
  ...

data/precedents.json         ← law.py로 수집한 판례
data/statutes_db.json        ← 법령 DB (citation-gate 참조)
```

## 실행 절차

Claude Code는 아래 순서로 실행한다.

### Step 1: 인자 파싱

| 인자 | 기본값 | 설명 |
|---|---|---|
| `--profile` | (필수) | `data/profiles/` 하위 폴더명 |
| `--product` | 전체 | 특정 상품 JSON 파일명 (확장자 제외) |
| `--bm25` | 기본 | BM25 + 형태소 분석 검색 |
| `--embedding` | - | Anthropic voyage-3 임베딩 코사인 유사도 |
| `--min-confidence` | 0.0 | 이 값 미만 confidence 항목 스킵 |

### Step 2: Bash로 batch_validate.py 실행

```bash
# --bm25 (기본)
python scripts/batch_validate.py \
  --profile {profile} \
  --mode bm25 \
  [--product {product}] \
  [--min-confidence {값}]

# --embedding
python scripts/batch_validate.py \
  --profile {profile} \
  --mode embedding \
  [--product {product}] \
  [--min-confidence {값}]
```

### Step 3: 결과 확인 및 요약 출력

```
✓ 검증 완료 (mode: bm25)

  교보생명_통합암보험
    CONFIRMED:           {N}건  (판례 grounding 완료)
    UNVERIFIED:          {K}건  (판례 미확인, 주의 수준)
    REJECTED:            {M}건  (오탐)
    할루시네이션 차단:   {J}건

  결과 저장:
    workspace/김민준/교보생명_통합암보험/validated_findings.json
    workspace/김민준/summary.json

다음 단계: /report --profile 김민준
```

## 검색 방식 비교

| 항목 | BM25 (`--bm25`) | 임베딩 (`--embedding`) |
|---|---|---|
| 속도 | 빠름 (로컬) | 느림 (API 호출) |
| API 키 | 불필요 | ANTHROPIC_API_KEY 필요 |
| 정확도 | 키워드 매칭 | 의미론적 유사도 |
| 판례 30건 수준 | 충분 | 더 정확 |
| 캐시 | 없음 | data/.embedding_cache.json |
| 권장 상황 | 빠른 검토 | 최종 검증 |

## 결과 파일 구조

```
workspace/
  {profile}/
    summary.json                          ← 전체 상품 요약
    {product}/
      validated_findings.json             ← 취약점별 검증 결과
```

`validated_findings.json` 스키마:
```json
{
  "session_id": "김민준_교보생명_통합암보험",
  "product": "교보생명_교보통합암보험_(무배당)",
  "profile_name": "김민준",
  "validated_at": "2026-04-29T...",
  "search_mode": "bm25",
  "summary": {
    "total_draft": 10,
    "confirmed": 4,
    "rejected": 0,
    "unverified": 6,
    "hallucination_blocked": 2
  },
  "findings": [
    {
      "finding_id": "V-001",
      "vuln_id": "INS-02",
      "vuln_name": "고지의무 위반 면책 남용 위험",
      "triggered_by": "원문 인용...",
      "status": "CONFIRMED",
      "confidence": 0.85,
      "user_relevance_score": 0.80,
      "search_mode": "bm25",
      "legal_grounds": {
        "statutes": [
          {
            "law_name": "상법",
            "article": "제651조",
            "content_summary": "고지의무위반으로 인한 계약해지",
            "verified": true
          }
        ],
        "precedents": [
          {
            "case_number": "2024다272941",
            "court": "대법원",
            "date": "20250109",
            "summary": "...",
            "relevance_score": 0.82,
            "source": "data/precedents.json"
          }
        ],
        "dispute_cases": []
      },
      "hallucination_blocked": 0,
      "validator_note": "판례 1건 매칭 / 법령 2건 확인"
    }
  ]
}
```

## 오류 처리

| 상황 | 행동 |
|---|---|
| `data/profiles/{profile}` 없음 | 오류 메시지 + 경로 안내 |
| `data/precedents.json` 없음 | 전체 UNVERIFIED 처리 |
| `--embedding` + API 키 없음 | BM25 fallback 자동 전환 |
| 법령 DB 미확인 인용 | 해당 법령 드롭 + hallucination_blocked 카운트 |

## 절대 규칙

- `data/statutes_db.json`에 없는 법령 조항은 결과에 포함하지 않는다
- `data/precedents.json`에 없는 판례 번호는 인용하지 않는다
- `UNVERIFIED`는 "위험"이 아니라 "판례로 미확인" 수준으로 해석한다
