# 요청 64. 2026-12-14 주간 마감 자료로 갱신한 분석 화면에 맞춰 실무 활용 가이드 그림 13장 다시 찍기 (Antigravity 개발 에이전트용)

**요약**: 2026-12-14에 매핑 검수 대기 78행 확정, 급부 문구와 가입 한도 보완, 시장 동향 2건 추가가 들어간 주간 마감 자료(자료 시각 2026-12-14 12:33)로 분석 화면을 재빌드했습니다. 화면의 수치가 바뀌어 실무 활용 가이드의 그림 13장이 모두 지금 화면과 달라졌습니다(13장 모두 상단 탭 머리글의 담보 비교 수치가 `113/144`에서 `117/144`로 바뀜). 요청 61에서 저장소에 들어온 캡처 스크립트와 적용 스크립트로 그림을 다시 찍어 적용합니다. 화면 코드와 가이드의 글은 고치지 않습니다. 새 브랜치에서 합니다.

- 가이드의 글(`docs/실무활용_가이드.md`, `site/guide/index.html`의 `guide-json` 안 `data` 문장)은 Claude가 새 화면에 맞춰 이미 고쳐 `origin/main`에 넣었습니다.
- 그림 바이트와 핀 상자 값은 실행 환경에 따라 Claude 쪽 값과 다를 수 있고, 같을 필요는 없습니다. 이 그림은 Claude 쪽 서버에서 찍지 않고 Antigravity 쪽에서 찍습니다(Claude 쪽 서버에서 찍으면 글자가 저장소 그림보다 가늘게 렌더링됩니다).

## 사람이 할 일

Antigravity 앱 세션에 이 지시를 넣습니다.

> `git fetch origin` 뒤 `git switch -c antigravity/guide-recapture-1214 origin/main` 으로 브랜치를 만들고 `docs/gemini_requests/64_시안4_가이드그림_자료갱신_재캡처_Antigravity.md` 를 읽어 0절의 시작 조건을 확인한 다음 2절대로 가이드 그림을 다시 찍어 적용하고 `main` 으로 가는 PR 을 연다. 확인은 `proto_src/guide/shoot.py`, `apply.py --check`, `apply.py`, `git status`, `git diff origin/main --stat` 까지만 하고 `pytest` 전체, 분석 화면 `proto_src/console4/shoot.py` 점검, `graph_check.py` 는 생략한다(Claude 가 검수에서 실행한다). 끝나는 대로 바로 푸시하고 기록은 짧게 적는다. 한도가 다하면 거기까지 푸시하고 기록한다.

---

## 0. 출발 브랜치와 넘기는 방법

1. `git fetch origin` 뒤 `origin/main`에서 브랜치 `antigravity/guide-recapture-1214`를 만듭니다.
2. 시작 조건: `origin/main`의 분석 화면과 가이드 글이 2026-12-14 12:33 자료 기준이어야 합니다. 아래 명령이 `ok`를 출력하는지 확인합니다. 출력이 없으면 작업을 시작하지 않고 그 사실을 사용자에게 알립니다.

   ```bash
   git show origin/main:site/proto/console4.html | grep -q 2026-12-14T12:33:08 \
     && git show origin/main:proto_src/console4/sales.json | grep -q 2026-12-14T12:33:08 \
     && git show origin/main:site/guide/index.html | grep -q '담보 비교(117/144)' && echo ok
   ```

3. `main`에 직접 푸시하지 않습니다. 끝나면 `main`으로 가는 PR을 엽니다.
4. 작업 중에 `origin/main`이 바뀌면 리베이스가 아니라 머지로 받습니다. `docs/antigravity_log.md`가 충돌하면 두 절을 모두 남깁니다. 그림과 `site/guide/index.html`이 충돌하면 손으로 해결하지 않고 2절의 명령으로 다시 찍어 적용합니다.
5. 한도가 다하면 그때까지 한 것을 커밋해 푸시하고, PR 글과 `docs/antigravity_log.md`에 어디까지 했는지 적습니다.

## 1. 배경

- 2026-12-14에 Claude가 매핑 검수 대기 158행 가운데 78행을 담당자 결정으로 확정하고, 급부 문구 31셀, 교보생명 특약 가입 한도 114셀, 비교역할구분 50셀을 시트에 반영했습니다. 그 뒤 주간 마감 자료(2026-W51, 자료 시각 2026-12-14 12:33)로 화면 자료와 화면을 재빌드했습니다. 일일 수집으로 시장 동향이 50건에서 52건이 됐습니다.
- 기본 기준 종형(간편한건강보험 2606 2종, 간편가입325) 첫 화면의 담보 비교는 `113/144`에서 `117/144`가 됐고(검수 대기 31건에서 27건, 단순 비교 불가 34건에서 36건), 시장 동향의 이번 주차 통과는 3건에서 5건이 됐습니다.
- 가이드 그림은 지금 2026-12-11 10:49 자료의 화면입니다(요청 61의 PR 34번과 요청 63의 PR 35번).

## 2. 할 일

### 2-1. 명령

재빌드가 끝난 `origin/main`의 `site/proto/console4.html`을 그대로 씁니다(분석 화면은 다시 빌드하지 않아도 됩니다).

```bash
export PYTHONPATH=src
mkdir -p out
python proto_src/guide/shoot.py           # 기본값: --html site/proto/console4.html --out out/guide_shots
python proto_src/guide/apply.py --check   # 쓰지 않고 바뀔 핀 문구만 출력
python proto_src/guide/apply.py           # docs/guide_assets 의 그림과 site/guide/index.html 의 images, coords 를 쓴다
git status --short
git diff origin/main --stat
```

- PowerShell에서는 `export PYTHONPATH=src` 대신 `$env:PYTHONPATH='src'`, `mkdir -p out` 대신 `New-Item -ItemType Directory -Force out`을 씁니다.
- 준비는 요청 61의 6절과 같습니다(Playwright의 Chromium, webp를 지원하는 Pillow).
- 그림과 `site/guide/index.html`, `docs/guide_assets/`는 이 두 스크립트로만 바꾸고 손으로 고치지 않습니다. 13장을 모두 찍어야 적용 스크립트가 통과합니다(`--only`로 일부만 찍으면 그림 목록이 달라 멈춥니다).
- 적용 스크립트는 `guide-json` 안의 `images`와 `coords`만 바꾸고 `data`와 `guide-json` 밖의 HTML은 바이트까지 그대로 둡니다.
- 캡처는 Claude 쪽 서버에서 약 40초 걸렸습니다.

### 2-2. 바뀔 것으로 예상하는 것

Claude 쪽 서버에서 갱신 전 빌드(2026-12-11 10:49 자료)와 새 빌드(2026-12-14 12:33 자료)를 같은 환경에서 찍어 비교한 결과입니다.

- 그림: 13장 모두 바뀝니다. 13장 모두 상단 탭 머리글의 담보 비교 수치가 `113/144`에서 `117/144`로 바뀝니다. 그 밖에 그림마다 달라지는 곳은 다음과 같습니다.
  - `guide_01_home_overview`, `guide_02_cond_outpatient`, `guide_09_dark_mode`: 첫 화면 담보 비교 영역의 수치와 막대, 가운데 요약 설명 문장(검수 대기 27건, 비교 117건, 동시 판매 조건 상이 25건, 지급 형태 상이 11건, 시장 동향 5건), 바닥 행의 자료 기준 시각.
  - `guide_05b_cover_table`: 상세 표 보기 모달의 머리 문장 수치, 급부유형별 현황 표의 일부 항목(암보장, 공통보장, 뇌혈관보장 등의 타사 최대).
  - `guide_06_insight_talk`, `guide_06b_insight_missing`: 오른쪽 비교 요약지의 자료 기준 시각. `guide_06b_insight_missing`은 목록 안 항목 순서와 "상해 후유장해" 항목의 오른쪽 상세 문구도 바뀝니다.
  - `guide_07_graph_cover`: 왼쪽 패널의 단순 비교 불가 17에서 18, 검수 대기 69에서 58, 노드 배치 일부.
  - `guide_08b_graph_news`: 필터 칩의 건수(이번 주차 통과 5, 전체 주차 통과 49, 전체 52), 이번 주차 통과 필터에 동양생명과 NH농협손해보험 노드가 더해지고 범례에 `그 밖의 회사`가 나옴, 오른쪽 패널의 배타적사용권 2건과 관련 회사 2개사. 가장 많이 바뀌는 그림입니다.
  - `guide_03_gate_breakthrough`, `guide_03b_gate_table`, `guide_04_market_matrix`, `guide_05_cover_detail`, `guide_08a_graph_variant`: 상단 탭 머리글의 수치와 바닥 행의 자료 기준 시각만 바뀝니다(`guide_05_cover_detail`은 막대 일부의 높이도 조금 달라집니다).
- 핀 상자: 49개 모두 갱신 전 빌드와 새 빌드에서 같았고, 저장소의 지금 `coords`와도 1퍼센트 포인트 이내로 같았습니다. 실행 환경 차이로 조금 달라질 수 있습니다.
- 핀 문구: 바뀌지 않습니다. 캡처 때 화면에서 읽는 값이 전후 같습니다(`{"epost_bases": 10, "gate_surg_base": "0/5", "gate_compared": 77, "gate_epost_ok": [6, 10], "market_rev": 23, "cover_types_n": 10, "insight_missing": 117}`).
- 그래서 `git status --short`에는 `docs/guide_assets/`의 webp 13장과 `site/guide/index.html`, 그리고 기록 파일 `docs/antigravity_log.md`만 나오는 것이 기대값입니다.

### 2-3. 끝내는 기준

1~4는 Antigravity가 확인해 PR 글에 적고, 5는 Claude가 검수에서 합니다.

1. `python proto_src/guide/shoot.py`의 마지막 행이 `그림 13장, 핀 49개, 찾지 못한 핀 0, 페이지 오류 0`입니다.
2. `python proto_src/guide/apply.py --check`의 마지막 행이 `그림 13장, 핀 49개, 바꾼 핀 문구 0개 (--check: 쓰지 않음)`이고, `python proto_src/guide/apply.py`의 마지막 행이 `그림 13장, 핀 49개, 바꾼 핀 문구 0개`입니다. 바꾼 핀 문구가 0개가 아니면 그 문구를 PR 글에 적습니다.
3. `git diff origin/main --stat`에 3절의 수정 가능 파일만 있고, `git status --short`에 `out/`이 나오지 않습니다.
4. `out/guide_shots/`의 PNG 13장을 한 번씩 열어 상태가 제대로 찍혔는지 눈으로 봅니다(로딩 화면, 빈 그래프, 열리지 않은 모달, 남은 호버 표시가 없는지). `guide_01_home_overview`의 담보 비교 영역이 `117/144`이고, `guide_08b_graph_news`에 동양생명과 NH농협손해보험이 보이는지 확인합니다.
5. (Claude 검수) 가이드 화면을 Playwright로 열어 핀 상자가 요소를 덮는지 스크린샷으로 확인하고, `docs/guide_assets/`의 그림과 `images`가 같은 바이트인지, `data`와 `guide-json` 밖의 HTML이 그대로인지 봅니다. 요청 61 부록 D의 `check61.py`와 `python -m pytest -q`를 실행합니다.

## 3. 고치지 않을 것, 수정할 수 있는 파일과 금지 파일

- **고치지 않을 것**: 화면 코드와 화면 자료, 가이드의 글(`docs/실무활용_가이드.md`와 `guide-json`의 `data`), 핀 수와 번호 순서, 그림 이름과 크기(1520x950).
- **수정 가능**: 가이드 그림 `docs/guide_assets/*.webp`와 `site/guide/index.html`(`proto_src/guide/shoot.py`와 `apply.py`로만), 기록 `docs/antigravity_log.md`.
- **수정 금지**: 위 밖의 모든 파일. 특히 `proto_src/guide/shoot.py`, `proto_src/guide/apply.py`(`LABELS` 포함), `proto_src/console4/`, `site/proto/`, `src/`, `scripts/`, `tests/`, `data/`. 캡처 산출물(`out/guide_shots/`의 PNG, webp, JSON)은 커밋하지 않습니다(`out/`은 git 제외 폴더).

## 4. 지금 값

Claude 쪽 서버에서 새 빌드(자료 시각 2026-12-14 12:33)로 측정했습니다. 수치는 예시이고, 실행 환경에 따라 그림 바이트와 핀 상자는 달라질 수 있습니다.

- 캡처: `그림 13장, 핀 49개, 찾지 못한 핀 0, 페이지 오류 0`. 갱신 전 빌드도 같은 행이었습니다.
- 적용 확인: `apply.py --check --shots <새 캡처 폴더>`의 마지막 행이 `그림 13장, 핀 49개, 바꾼 핀 문구 0개 (--check: 쓰지 않음)`.
- 분석 화면 점검(`proto_src/console4/shoot.py`)은 가로 오버플로 0, 콘솔 오류와 외부 요청 없음이었습니다(Claude 쪽 확인. Antigravity는 실행하지 않아도 됩니다).

## 5. 기록과 PR 글

- `docs/antigravity_log.md` 맨 아래에 "2026-12-XX 요청 64: 자료 갱신에 맞춘 가이드 그림 다시 찍기" 절을 추가합니다. 이전 절은 지우지 않습니다. 짧게 적습니다.
  - 캡처와 적용의 마지막 행, 바뀐 그림 이름, `git diff origin/main --stat`의 출력.
  - 2-2절의 예상과 다른 점(바뀌지 않은 그림, 바뀐 핀 문구, 찾지 못한 핀)이 있으면 그 내용.
- PR 글에는 위 요약과 `guide_01_home_overview`, `guide_08b_graph_news` 두 장의 새 캡처를 적습니다.
