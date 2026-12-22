# 요청 64. 2026-12-22 주간 마감 자료와 상해보험 기준 종형 공개 뒤의 분석 화면에 맞춰 실무 활용 가이드 그림 13장 다시 찍기 (Antigravity 개발 에이전트용)

**2026-12-22 개정: 상해보험 기준 종형 공개 뒤의 화면 기준으로 다시 발행.** 2026-12-14에 발행한 내용(자료 시각 2026-12-14 12:33 기준, 브랜치 `antigravity/guide-recapture-1214`)은 시작하기 전에 화면이 여러 번 바뀌어 보류했고, 이 문서로 대체합니다.

**요약**: 실무 활용 가이드의 그림 13장은 아직 2026-12-11 10:49 자료의 화면입니다. 그 뒤 분석 화면은 2026-12-22 10:02 주간 마감 자료로 재빌드됐고, 우체국 상해보험 상품 넷이 기준 종형으로 들어가 기준 종형이 10개에서 14개가 됐습니다. 그림 13장이 모두 지금 화면과 다르고 핀 문구 2개의 수치(기준 종형 10개, 미보유 담보 117건)도 옛 값입니다. 저장소에 있는 캡처 스크립트와 적용 스크립트로 그림을 다시 찍어 적용합니다. 화면 코드와 가이드의 글은 고치지 않습니다. 새 브랜치에서 합니다.

- 가이드의 글(`docs/실무활용_가이드.md`, `site/guide/index.html`의 `guide-json` 안 `data` 문장)은 Claude가 새 화면에 맞춰 이미 고쳤습니다(기준 종형 14종, 상해보험 기준 종형 설명, 미보유 담보 119건, 담보 비교 274개). 그림과 핀 문구만 옛 화면입니다.
- 그림 바이트와 핀 상자 값은 실행 환경에 따라 Claude 쪽 값과 다를 수 있고, 같을 필요는 없습니다. 이 그림은 Claude 쪽 서버에서 찍지 않고 Antigravity 쪽에서 찍습니다(Claude 쪽 서버에서 찍으면 글자가 저장소 그림보다 가늘게 렌더링됩니다).

## 사람이 할 일

Antigravity 앱 세션에 이 지시를 넣습니다.

> `git fetch origin` 뒤 `git switch -c antigravity/guide-recapture-1222 origin/main` 으로 브랜치를 만들고 `docs/gemini_requests/64_시안4_가이드그림_자료갱신_재캡처_Antigravity.md` 를 읽어 0절의 시작 조건을 확인한 다음 2절대로 가이드 그림을 다시 찍어 적용하고 `main` 으로 가는 PR 을 연다. 확인은 `proto_src/guide/shoot.py`, `apply.py --check`, `apply.py`, `git status`, `git diff origin/main --stat` 까지만 하고 `pytest` 전체, 분석 화면 `proto_src/console4/shoot.py` 점검, `graph_check.py` 는 생략한다(Claude 가 검수에서 실행한다). 끝나는 대로 바로 푸시하고 기록은 짧게 적는다. 한도가 다하면 거기까지 푸시하고 기록한다.

---

## 0. 출발 브랜치와 넘기는 방법

1. `git fetch origin` 뒤 `origin/main`에서 브랜치 `antigravity/guide-recapture-1222`를 만듭니다.
2. 시작 조건: `origin/main`의 분석 화면과 화면 자료가 2026-12-22 10:02 자료이고, 기준 종형이 14개이며, 가이드의 글이 새 화면 기준이고, 핀 문구는 아직 옛 값이어야 합니다. 아래 다섯 명령의 출력을 확인합니다. 하나라도 다르면 작업을 시작하지 않고 그 사실을 사용자에게 알립니다.

   ```bash
   git show origin/main:site/proto/console4.html | grep -q '2026-12-22T10:02:41' && echo ok
   git show origin/main:proto_src/console4/sales.json | grep -q '2026-12-22T10:02:41' && echo ok
   git show origin/main:proto_src/console4/sales.json | grep -o '"요약이름"' | wc -l
   git show origin/main:site/guide/index.html | grep -c '당사 기준 종형 선택 (총 14종)'
   git show origin/main:site/guide/index.html | grep -o '우체국 기준 종형 선택 ([0-9]*개 종형 전환)'
   ```

   기대 출력(차례대로):

   ```text
   ok
   ok
   14
   1
   우체국 기준 종형 선택 (10개 종형 전환)
   ```

   - 첫째부터 넷째까지가 다르면 화면이나 가이드 글이 아직 `main`에 없거나 그 뒤에 또 바뀐 것입니다. 다섯째가 `14개`이면 그림이 이미 갱신된 것입니다.
3. `main`에 직접 푸시하지 않습니다. 끝나면 `main`으로 가는 PR을 엽니다.
4. 작업 중에 `origin/main`이 바뀌면 리베이스가 아니라 머지로 받습니다. `docs/antigravity_log.md`가 충돌하면 두 절을 모두 남깁니다. 그림과 `site/guide/index.html`이 충돌하면 손으로 해결하지 않고 `origin/main`의 파일을 받은 뒤 2절의 명령으로 다시 찍어 적용합니다.
5. 한도가 다하면 그때까지 한 것을 커밋해 푸시하고, PR 글과 `docs/antigravity_log.md`에 어디까지 했는지 적습니다.

## 1. 배경

- 가이드 그림은 2026-12-11 10:49 자료의 화면입니다(요청 61의 PR 34번에서 13장, 요청 63의 PR 35번에서 두 장을 다시 찍음).
- 그 뒤 분석 화면이 다음과 같이 바뀌었습니다.
  - 2026-12-14: 매핑 검수 대기 78행 확정, 급부 문구와 가입 한도 보완을 반영한 주간 마감 자료로 재빌드.
  - 2026-12-15: 표준담보 사전 보완(담보 17개 추가, 검수 대기 97행 결정, 확정 행 36행 이동).
  - 2026-12-22: 상해보험 기준 종형을 골랐을 때 화면을 보종에 맞게 표시하는 수정(요청 66, PR 37번) 머지, 사전의 비교 단위 10개 변경, 상해보험 기준 종형 공개, 2026-12-22 10:02 주간 마감 자료로 재빌드(시장 동향 79건).
- 기준 종형 목록은 건강보험 10개 뒤에 상해보험 4개(어깨동무보험 2504 3종(상해보장형), 에버리치상해보험 2504, 나르미안전보험 2504 1종(일반형), 안전벨트보험 2504)가 이어집니다. 화면이 처음 여는 기준 종형은 그대로 간편한건강보험 2606 2종(간편가입325)입니다.
- 캡처 스크립트는 기준 종형을 고르지 않고 화면이 처음 여는 기준 종형을 그대로 씁니다. 목록이 14개가 된 지금도 13장 모두 기준 종형이 2종(간편가입325)이고, 탭, 조건, 필터, 선택 항목이 갱신 전 빌드에서 찍을 때와 같은 것을 확인했습니다.

## 2. 할 일

### 2-1. 명령

`origin/main`의 `site/proto/console4.html`을 그대로 씁니다(분석 화면은 다시 빌드하지 않습니다).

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
- 캡처는 Claude 쪽 서버에서 약 38초 걸렸습니다.

### 2-2. 바뀔 것으로 예상하는 것

Claude 쪽 서버에서 갱신 전 빌드(2026-12-11 10:49 자료, 지금 가이드 그림의 화면)와 새 빌드(2026-12-22 10:02 자료)를 같은 환경에서 찍어 비교한 결과입니다.

- **그림**: 13장 모두 바뀝니다. 13장 모두 바닥 행의 자료 기준 시각이 `2026-12-11 10:49`에서 `2026-12-22 10:02`로 바뀝니다. 탭 머리글이 보이는 8장(`guide_03_gate_breakthrough`, `guide_04_market_matrix`, `guide_05_cover_detail`, `guide_06_insight_talk`, `guide_06b_insight_missing`, `guide_07_graph_cover`, `guide_08a_graph_variant`, `guide_08b_graph_news`)은 담보 비교가 `113/144`에서 `117/144`로, 영업 인사이트가 `144`에서 `146`으로 바뀝니다. 그 밖에 그림마다 달라지는 곳은 다음과 같습니다.

  | 그림 | 달라지는 곳 |
  | --- | --- |
  | `guide_01_home_overview`, `guide_02_cond_outpatient`, `guide_09_dark_mode` | 큰 수치 담보 비교 113/144에서 117/144, 영업 인사이트 144에서 146. 요약 문장의 검수 대기 31건에서 27건, 비교 113건에서 117건, 동시 판매 조건 상이 24건에서 25건, 지급 형태 상이 10건에서 11건, 타사 보유 담보 61~146개(중앙값 88개)에서 61~147개(중앙값 91개), 시장 동향 3건에서 6건, 미보유 담보 117건에서 119건 |
  | `guide_03_gate_breakthrough`, `guide_04_market_matrix`, `guide_08a_graph_variant` | 탭 머리글의 두 수치와 바닥 행의 시각만 |
  | `guide_03b_gate_table` | 바닥 행의 시각만 |
  | `guide_05_cover_detail` | 급부유형 요약 바가 한 행에서 두 행으로 바뀌어 아래 막대 영역이 내려감(아래 "요약 바 두 행" 참고). 진단 9/87에서 9/88, 치료 5/73에서 5/75, 입원 8/19에서 8/20, 전체 270개에서 274개. 막대 일부의 비교 가능 구간 높이. 오른쪽 위 링의 수치 |
  | `guide_05b_cover_table` | 머리 문장의 수치(위 요약 문장의 담보 비교 부분과 같음). 급부유형별 담보 현황 표의 타사 최대: 암보장 치료 16에서 17, 암보장 입원 2에서 3, 암보장 합계 37에서 38, 뇌혈관보장 치료 2에서 3, 뇌혈관보장 합계 12에서 13, 공통보장 치료 17에서 18, 공통보장 합계 42에서 43 |
  | `guide_06_insight_talk` | 왼쪽 목차의 미보유 담보 117에서 119, 가운데 "전체 144건"에서 "전체 146건", 비교 요약지의 자료 기준 시각, 오른쪽 위 링의 수치 |
  | `guide_06b_insight_missing` | 왼쪽 목차의 미보유 담보 117에서 119, 비교 요약지의 자료 기준 시각, 오른쪽 위 링의 수치. 화면에 보이는 목록의 항목과 글은 같음(위치만 1px 정도 이동) |
  | `guide_07_graph_cover` | 왼쪽 패널의 단순 비교 불가 17에서 18, 관련 담보로 보장 33에서 34, 검수 대기 69에서 56. 그래프의 그룹 이름표 타사 4~6개사 보유 44에서 45, 타사 2~3개사 보유 85에서 86, 타사 1개사만 보유 103에서 105, 담보 노드 배치 일부 |
  | `guide_08b_graph_news` | 가장 많이 바뀌는 그림. 필터 건수 이번 주차 통과 3에서 6, 전체 주차 통과 47에서 74, 전체 50에서 79. 동향 분류가 배타적사용권 1건, 상품개정 1건, 판매중지 1건에서 신담보출시 3건, 배타적사용권 2건, 상품개정 1건으로 바뀜. 동향이 있는 회사가 한화생명 2건, 삼성생명 1건에서 교보생명 4건, 한화생명 2건으로 바뀜. 오른쪽 패널이 한화생명 1건에서 교보생명 2건으로 바뀜. 회사와 동향 노드의 배치도 바뀜. 회사 노드는 화면에 올린 8개사뿐이고 범례에 `그 밖의 회사`가 없음 |

- **요약 바 두 행(`guide_05_cover_detail`)**: 담보가 270개에서 274개로 늘어 캡처 폭 1520px에서 급부유형 요약 바가 두 행이 됩니다. 그래서 막대가 아래로 내려가고, 비스듬한 담보 이름이 아래 상세 패널 위쪽 경계 밖으로 밀려 그림에 보이지 않습니다(갱신 전 그림에서는 이름의 앞부분이 보였습니다. 화면에서는 가운데 영역을 스크롤하면 이름이 나옵니다). 선택 상태(급부유형 수술, 암 수술비 막대)와 상세 패널은 의도대로 찍히고, 선택한 담보의 이름은 상세 패널에 나옵니다.
  - 이번 요청에서는 이 상태 그대로 찍습니다. 캡처 스크립트의 창 크기나 화면 코드를 고쳐 맞추지 않습니다.
  - Claude 쪽 서버에서는 창 폭 1524px까지 두 행이고 1528px부터 한 행이었습니다. 경계가 캡처 폭과 가까워 실행 환경에 따라 한 행으로 찍힐 수도 있습니다. 한 행으로 찍혀도 다시 찍지 않고, 몇 행으로 찍혔는지 PR 글에 적습니다.
- **핀 문구**: 2개가 바뀝니다. 나머지 핀 문구는 그대로입니다.
  - `guide_02_cond_outpatient` 3번: `우체국 기준 종형 선택 (10개 종형 전환)`에서 `우체국 기준 종형 선택 (14개 종형 전환)`으로.
  - `guide_06b_insight_missing` 1번: `'05 미보유 담보 (117건)' 선택, ...`에서 `'05 미보유 담보 (119건)' 선택, ...`으로.
- **핀 상자**: 49개 가운데 47개는 갱신 전 빌드와 새 빌드에서 같았고, 저장소의 지금 `coords`와도 1퍼센트 포인트 이내였습니다. 요약 바가 두 행이 되는 `guide_05_cover_detail`의 1번과 2번만 달라집니다(단위 퍼센트. 한 행으로 찍히면 지금 값과 비슷합니다). 적용 스크립트에는 좌표 차이로 멈추는 검사가 없습니다.

  | 핀 | 지금 `coords` | 새 빌드 |
  | --- | --- | --- |
  | 1번(급부유형 수술) | x 20.99, y 23.42, w 11.84, h 6.42 | x 26.97, y 22.79, w 15.53, h 6.42 |
  | 2번(암 수술비 막대) | x 3.82, y 38.47, w 4.74, h 23.6 | x 3.82, y 45.21, w 4.74, h 16.86 |

- 그래서 `git status --short`에는 `docs/guide_assets/`의 webp 13장과 `site/guide/index.html`, 그리고 기록 파일 `docs/antigravity_log.md`만 나오는 것이 기대값입니다.

### 2-3. 끝내는 기준

1~4는 Antigravity가 확인해 PR 글에 적고, 5는 Claude가 검수에서 합니다.

1. `python proto_src/guide/shoot.py`의 마지막 행이 `그림 13장, 핀 49개, 찾지 못한 핀 0, 페이지 오류 0`입니다.
2. `python proto_src/guide/apply.py --check`의 마지막 행이 `그림 13장, 핀 49개, 바꾼 핀 문구 2개 (--check: 쓰지 않음)`이고, `python proto_src/guide/apply.py`의 마지막 행이 `그림 13장, 핀 49개, 바꾼 핀 문구 2개`입니다. 바뀐 문구가 2-2절의 두 문구와 다르면 그 문구를 PR 글에 적습니다.
3. `git diff origin/main --stat`에 3절의 수정 가능 파일만 있고, `git status --short`에 `out/`이 나오지 않습니다.
4. `out/guide_shots/`의 PNG 13장을 한 번씩 열어 상태가 제대로 찍혔는지 눈으로 봅니다(로딩 화면, 빈 그래프, 열리지 않은 모달, 남은 호버 표시가 없는지). 다음을 확인합니다.
   - 바닥 행의 자료 기준 시각이 `2026-12-22 10:02`이고, 상단 조건 요약의 기준 종형이 `2종(간편가입325)`입니다(`guide_03b_gate_table`과 `guide_05b_cover_table`은 모달이 상단을 가리므로 시각만 봅니다).
   - `guide_01_home_overview`의 담보 비교가 `117/144`, 영업 인사이트가 `146`입니다.
   - `guide_08b_graph_news`의 이번 주차 통과가 `6`이고 오른쪽 패널이 배타적사용권 2건(교보생명)입니다.
   - `guide_05_cover_detail`의 요약 바가 몇 행인지 적습니다.
5. (Claude 검수) 가이드 화면을 Playwright로 열어 핀 상자가 요소를 덮는지 스크린샷으로 확인하고, `docs/guide_assets/`의 그림과 `images`가 같은 바이트인지, `data`와 `guide-json` 밖의 HTML이 그대로인지 봅니다. 요청 61 부록 D의 `check61.py`와 `python -m pytest -q`를 실행합니다.

## 3. 고치지 않을 것, 수정할 수 있는 파일과 금지 파일

- **고치지 않을 것**: 화면 코드와 화면 자료, 가이드의 글(`docs/실무활용_가이드.md`와 `guide-json`의 `data`), 핀 수와 번호 순서, 그림 이름과 크기(1520x950). 그림을 새로 더하지 않습니다.
- **수정 가능**: 가이드 그림 `docs/guide_assets/*.webp`와 `site/guide/index.html`(`proto_src/guide/shoot.py`와 `apply.py`로만), 기록 `docs/antigravity_log.md`.
- **수정 금지**: 위 밖의 모든 파일. 특히 `proto_src/guide/shoot.py`, `proto_src/guide/apply.py`(`LABELS` 포함), `proto_src/console4/`, `proto_src/graph/`, `site/proto/`, `src/`(기준 종형 스위치 `config.SCREEN_INJURY_BASES` 포함), `scripts/`, `tests/`, `data/`. 캡처 산출물(`out/guide_shots/`의 PNG, webp, JSON)은 커밋하지 않습니다(`out/`은 git 제외 폴더).

### 알림(이번 범위가 아님)

- 가이드의 글에는 상해보험 기준 종형 설명이 새로 들어갔지만(`docs/실무활용_가이드.md` 2.2절 ③과 그 아래 항목, 가이드 화면의 "당사 기준 종형 선택 (총 14종)" 설명) 그에 해당하는 그림은 없습니다. 13장은 모두 건강보험 기준 종형의 화면입니다. 상해보험 기준 종형을 고른 화면의 그림을 더하는 것이 좋을지, 더한다면 어느 화면 상태가 좋을지 의견만 PR 글에 적습니다.
- `guide_05_cover_detail`에서 담보 이름이 보이지 않게 되는 것(2-2절 "요약 바 두 행")도 고치지 않고 의견만 받습니다.

## 4. 지금 값

Claude 쪽 서버에서 새 빌드(자료 시각 2026-12-22 10:02)로 측정했습니다. 수치는 예시이고, 실행 환경에 따라 그림 바이트와 핀 상자는 달라질 수 있습니다.

- 캡처: `그림 13장, 핀 49개, 찾지 못한 핀 0, 페이지 오류 0`. 갱신 전 빌드도 같은 행이었습니다.
- 캡처 때 화면에서 읽은 값(`out/guide_shots/values.json`). 갱신 전 빌드와 다른 것은 `epost_bases`(10에서 14)와 `insight_missing`(117에서 119) 둘입니다.

  ```json
  {"epost_bases": 14, "gate_surg_base": "0/5", "gate_compared": 77, "gate_epost_ok": [6, 10], "market_rev": 23, "cover_types": "진단·수술·치료·입원·통원·검사·장해·사망·생활자금·비용", "cover_types_n": 10, "insight_missing": 119}
  ```

  `gate_compared`(77)와 `gate_epost_ok`의 10은 인수기준을 비교하는 건강보험 종형의 수라 기준 종형이 14개가 돼도 바뀌지 않습니다.
- 적용 확인: `apply.py --check`의 마지막 행이 `그림 13장, 핀 49개, 바꾼 핀 문구 2개 (--check: 쓰지 않음)`.
- 적용: 실행한 뒤 `git status --short`에 `docs/guide_assets/`의 webp 13장과 `site/guide/index.html`만 나왔고, `guide-json`의 `data`와 `guide-json` 밖의 HTML은 바이트까지 같았으며, 요청 61 부록 D의 `check61.py`가 `실패 0`이었습니다(확인한 뒤 모두 되돌렸습니다).

## 5. 기록과 PR 글

- `docs/antigravity_log.md` 맨 아래에 "2026-12-XX 요청 64: 상해보험 기준 종형 공개 뒤의 화면에 맞춘 가이드 그림 다시 찍기" 절을 추가합니다(XX는 작업한 날). 이전 절은 지우지 않습니다. 짧게 적습니다.
  - 캡처와 적용의 마지막 행, 바뀐 핀 문구, 바뀐 그림 이름, `git diff origin/main --stat`의 출력.
  - 2-2절의 예상과 다른 점(바뀌지 않은 그림, 예상 밖의 핀 문구, 찾지 못한 핀)이 있으면 그 내용.
- PR 글에는 위 요약과 `guide_01_home_overview`, `guide_05_cover_detail`, `guide_08b_graph_news` 세 장의 새 캡처, `guide_05_cover_detail`의 요약 바 행 수, 3절 알림에 대한 의견을 적습니다.
