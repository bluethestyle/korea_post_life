# 요청 64. 2026-12-23 16:20 주간 마감 자료와 암케어보험, 암뇌심주요치료비보험, 뇌심케어보험 기준 종형 추가 뒤의 분석 화면에 맞춰 실무 활용 가이드 그림 13장 다시 찍기 (Antigravity 개발 에이전트용)

**2026-12-24 다시 발행: 우체국 암케어보험 2603 기본형(종형 3개), 암뇌심주요치료비보험(20년갱신형) 2511(종형 2개), 뇌심케어보험 2506(종형 2개)을 기준 종형으로 올린 뒤의 화면 기준.** 앞선 발행분(브랜치 `antigravity/guide-recapture-1223`, 2026-12-23 10:47 자료의 화면 기준)은 PR 38번으로 그림 13장을 다시 찍어 2026-12-23에 머지되며 끝났습니다(`f1ab1f5`). 그 뒤 화면을 새 주간 마감 자료로 재생성해 그림이 다시 낡았으므로, 같은 일을 새 화면으로 한 번 더 합니다. 방법과 스크립트는 지난번과 같고, 바뀌는 곳은 지난번보다 적습니다. 이전 내용을 모두 이 문서로 대체합니다.

**요약**: 실무 활용 가이드의 그림 13장은 2026-12-23 10:47 자료의 화면입니다. 그 뒤 분석 화면은 2026-12-23 16:20 주간 마감 자료로 재빌드됐고, 기준 종형이 21개에서 28개가 됐습니다. 그림 13장의 자료 기준 시각이 모두 지금 화면과 다르고, 핀 문구 3개의 수치(기준 종형 21개, 당사 간편 6종, 비교 종형 84개)도 옛 값입니다. 저장소에 있는 캡처 스크립트와 적용 스크립트를 고치지 않고 그대로 실행해 그림을 다시 찍어 적용합니다. 화면 코드와 가이드의 글도 고치지 않습니다. 새 브랜치에서 합니다.

- 가이드의 글(`docs/실무활용_가이드.md`, `site/guide/index.html`의 `guide-json` 안 `data` 문장)은 Claude가 새 화면에 맞춰 이미 고쳤습니다(기준 종형 28종, 새 기준 종형 설명, 비교 종형 91개, 당사 간편 8종. 담보 비교 117/144, 단순 비교 불가 37건, 검수 대기 27건, 영업 인사이트 147건, 고객군 48개는 그대로). 그림과 핀 문구만 옛 화면입니다.
- 그림 바이트와 핀 상자 값은 실행 환경에 따라 Claude 쪽 값과 다를 수 있고, 같을 필요는 없습니다. 이 그림은 Claude 쪽 서버에서 찍지 않고 Antigravity 쪽에서 찍습니다(Claude 쪽 서버에서 찍으면 글자가 저장소 그림보다 가늘게 렌더링됩니다).

## 사람이 할 일

Antigravity 앱 세션에 이 지시를 넣습니다.

> `git fetch origin` 뒤 `git switch -c antigravity/guide-recapture-1224 origin/main` 으로 브랜치를 만들고 `docs/gemini_requests/64_시안4_가이드그림_자료갱신_재캡처_Antigravity.md` 를 읽어 0절의 시작 조건을 확인한 다음 2절대로 가이드 그림을 다시 찍어 적용하고 `main` 으로 가는 PR 을 연다. 확인은 `proto_src/guide/shoot.py`, `apply.py --check`, `apply.py`, `git status`, `git diff origin/main --stat` 까지만 하고 `pytest` 전체, 분석 화면 `proto_src/console4/shoot.py` 점검, `graph_check.py` 는 생략한다(Claude 가 검수에서 실행한다). 끝나는 대로 바로 푸시하고 기록은 짧게 적는다. 한도가 다하면 거기까지 푸시하고 기록한다.

---

## 0. 출발 브랜치와 넘기는 방법

1. `git fetch origin` 뒤 `origin/main`에서 브랜치 `antigravity/guide-recapture-1224`를 만듭니다.
2. 시작 조건: `origin/main`의 분석 화면과 화면 자료가 2026-12-23 16:20 자료이고, 기준 종형이 28개이며, 고객군 지도가 48개 고객군이고, 가이드의 글이 새 화면 기준이며, 핀 문구는 아직 옛 값이어야 합니다. 아래 여섯 명령의 출력을 확인합니다. 하나라도 다르면 작업을 시작하지 않고 그 사실을 사용자에게 알립니다.

   ```bash
   git show origin/main:site/proto/console4.html | grep -q '2026-12-23T16:20:00' && echo ok
   git show origin/main:proto_src/console4/sales.json | grep -q '2026-12-23T16:20:00' && echo ok
   git show origin/main:proto_src/console4/sales.json | grep -o '"요약이름"' | wc -l
   git show origin/main:proto_src/console4/sales.json | grep -o '[0-9]*개 고객군 가운데' | sort -u
   git show origin/main:site/guide/index.html | grep -c '당사 기준 종형 선택 (총 28종)'
   git show origin/main:site/guide/index.html | grep -o '우체국 기준 종형 선택 ([0-9]*개 종형 전환)'
   ```

   기대 출력(차례대로):

   ```text
   ok
   ok
   28
   48개 고객군 가운데
   1
   우체국 기준 종형 선택 (21개 종형 전환)
   ```

   - 첫째부터 다섯째까지가 다르면 화면이나 가이드 글이 아직 `main`에 없거나 그 뒤에 또 바뀐 것입니다. 여섯째가 `28개`이면 그림이 이미 갱신된 것입니다.
3. `main`에 직접 푸시하지 않습니다. 끝나면 `main`으로 가는 PR을 엽니다.
4. 작업 중에 `origin/main`이 바뀌면 리베이스가 아니라 머지로 받습니다. `docs/antigravity_log.md`가 충돌하면 두 절을 모두 남깁니다. 그림과 `site/guide/index.html`이 충돌하면 손으로 해결하지 않고 `origin/main`의 파일을 받은 뒤 2절의 명령으로 다시 찍어 적용합니다.
5. 한도가 다하면 그때까지 한 것을 커밋해 푸시하고, PR 글과 `docs/antigravity_log.md`에 어디까지 했는지 적습니다.

## 1. 배경

- 가이드 그림은 2026-12-23 10:47 자료의 화면입니다(이 지시서의 앞선 발행분, PR 38번에서 13장을 다시 찍음).
- 그 뒤 분석 화면이 다음과 같이 바뀌었습니다(2026-12-24).
  - 우체국 암케어보험 2603, 암뇌심주요치료비보험(20년갱신형) 2511, 뇌심케어보험 2506을 적재하고 매핑을 확정한 2026-12-23 16:20 주간 마감 자료로 재빌드.
  - 암케어보험 기본형 3개(암 전용 상품), 암뇌심주요치료비보험 2개(3대질병 전용 상품), 뇌심케어보험 2개(2대질병 전용 상품) 종형을 기준 종형으로 추가(기준 종형 28개). 암케어보험 주니어형은 화면 비교에서 뺌.
  - 담보 관계 자료에 항암방사선치료비가 항암 정위적방사선치료비를 포함한다는 관계를 추가.
- 기준 종형 목록은 건강보험 24개(간편한건강보험 2606 4개, 하나로OK보험 2609 2개, New건강클리닉보험 2509 4개, 온라인종합건강보험 2504, 암케어보험 2603 기본형 3개, 암뇌심주요치료비보험 2511 2개, 뇌심케어보험 2506 2개, 더간편건강보험 2504 4개, 온라인3대질병보험 2504, 온라인암보험 2504) 뒤에 상해보험 4개(어깨동무보험 2504 3종(상해보장형), 에버리치상해보험 2504, 나르미안전보험 2504 1종(일반형), 안전벨트보험 2504)가 이어집니다. 화면이 처음 여는 기준 종형은 그대로 간편한건강보험 2606 2종(간편가입325)입니다.
- 캡처 스크립트는 기준 종형을 고르지 않고 화면이 처음 여는 기준 종형을 그대로 씁니다. 목록이 28개가 된 지금도 13장 모두 기준 종형이 2종(간편가입325)입니다. 기준 종형 선택은 목록이 펼쳐지는 메뉴가 아니라 이전, 다음 버튼이라, 조건 변경 패널을 연 그림(`guide_02_cond_outpatient`)의 모양도 종형 수에 따라 바뀌지 않습니다.
- 고객군 지도의 행 구성은 갱신 전 빌드와 같습니다(갱신형 기준 입원과 통원수술에 15~19세, 20~29세, 30~80세의 6행). 캡처 스크립트는 고객군을 행 번호로 고르는데, 고치지 않은 스크립트로 찍어 `guide_04_market_matrix`에서 가이드의 글이 설명하는 `입원 3개월~1년 전, 30~80세`(우체국 간편만 가입 가능)가 선택되는 것을 확인했습니다. 나머지 12장도 탭, 조건, 필터, 선택 항목이 갱신 전 빌드에서 찍을 때와 같습니다.

## 2. 할 일

### 2-1. 명령

`origin/main`의 `site/proto/console4.html`을 그대로 씁니다(분석 화면은 다시 빌드하지 않습니다).

스크립트는 고치지 않습니다. 아래 명령을 차례로 실행합니다.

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

Claude 쪽 서버에서 갱신 전 빌드(2026-12-23 10:47 자료, 지금 가이드 그림의 화면)와 새 빌드(2026-12-23 16:20 자료)를 같은 환경에서, 같은 캡처 스크립트로 찍어 비교한 결과입니다.

- **그림**: 13장 모두 바뀝니다. 다만 자료 기준 시각(`2026-12-23 10:47`에서 `2026-12-23 16:20`) 말고 내용이 달라지는 그림은 4장(`guide_03_gate_breakthrough`, `guide_03b_gate_table`, `guide_07_graph_cover`, `guide_08a_graph_variant`)입니다. 탭 머리글의 수치(고객군과 시장 `35/48`, 갱신형을 고른 `guide_04_market_matrix`는 `23/36`, 인수기준 비교 `4`, 담보 비교 `117/144`, 영업 인사이트 `147`)는 모두 그대로입니다.

  | 그림 | 자료 기준 시각 말고 달라지는 곳 |
  | --- | --- |
  | `guide_03_gate_breakthrough` | 오른쪽 상세 패널의 우체국 문장에 가입 가능 종형이 2개에서 4개로 늘어(`기본형 2종(간편가입)[20년갱신형]`, `2종(간편가입)`이 더해짐) 문장이 두 행에서 세 행이 되고, 그 아래 내용이 한 행만큼 내려감. 가운데 흐름도는 같음 |
  | `guide_03b_gate_table` | 비교한 종형 84개에서 91개, 가입 가능 12개에서 14개, 우체국 6/17에서 8/24, 우체국의 일반심사 대상 11에서 16, 전체 일반심사 대상 21에서 26. 우체국 열의 종형 목록에 새 종형이 더해짐 |
  | `guide_07_graph_cover` | 왼쪽 패널의 관련 담보로 보장 34에서 35. 그래프에서 담보 노드 하나의 표시가 바뀜. 노드 배치는 같음 |
  | `guide_08a_graph_variant` | 왼쪽 기관 선택의 `우체국 (37)`에서 `우체국 (46)`. 구조도는 같음 |
  | `guide_06_insight_talk`, `guide_06b_insight_missing` | 비교 요약지에 적힌 자료 기준 시각도 함께 바뀜. 그 밖의 내용은 같음 |
  | 나머지 7장(`guide_01_home_overview`, `guide_02_cond_outpatient`, `guide_04_market_matrix`, `guide_05_cover_detail`, `guide_05b_cover_table`, `guide_08b_graph_news`, `guide_09_dark_mode`) | 없음 |

- **요약 바(`guide_05_cover_detail`)**: 급부유형 요약 바는 지난번과 같이 두 행이고(담보 276개 그대로), 막대 아래 담보 이름이 상세 패널에 밀려 그림에 보이지 않는 것도 같습니다. 이번에도 이 상태 그대로 찍습니다. 캡처 스크립트의 창 크기나 화면 코드를 고쳐 맞추지 않습니다. 실행 환경에 따라 한 행으로 찍히면 다시 찍지 않고 PR 글에 적습니다.
- **핀 문구**: 3개가 바뀝니다. 나머지 핀 문구는 그대로입니다(`guide_06b_insight_missing` 1번의 미보유 담보 119건도 그대로).
  - `guide_02_cond_outpatient` 3번: `우체국 기준 종형 선택 (21개 종형 전환)`에서 `우체국 기준 종형 선택 (28개 종형 전환)`으로.
  - `guide_03_gate_breakthrough` 1번: `당사 간편 6종 '우체국 가입 가능' 통과 배지 열`에서 `당사 간편 8종 '우체국 가입 가능' 통과 배지 열`로.
  - `guide_03b_gate_table` 2번: `스크롤 시에도 열 머리글이 상단에 고정되는 84개 종형 고지항목 대조표`에서 `스크롤 시에도 열 머리글이 상단에 고정되는 91개 종형 고지항목 대조표`로.
- **핀 상자**: 49개 모두 갱신 전 빌드와 새 빌드에서 같았습니다. Claude 쪽 측정값은 저장소의 지금 `coords`(Antigravity 쪽에서 찍은 값)와도 1퍼센트 포인트 이내였습니다. 적용 스크립트에는 좌표 차이로 멈추는 검사가 없습니다.

- 그래서 `git status --short`에는 `docs/guide_assets/`의 webp 13장, `site/guide/index.html`, 그리고 기록 파일 `docs/antigravity_log.md`만 나오는 것이 기대값입니다.

### 2-3. 끝내는 기준

1~4는 Antigravity가 확인해 PR 글에 적고, 5는 Claude가 검수에서 합니다.

1. `python proto_src/guide/shoot.py`의 마지막 행이 `그림 13장, 핀 49개, 찾지 못한 핀 0, 페이지 오류 0`입니다.
2. `python proto_src/guide/apply.py --check`의 마지막 행이 `그림 13장, 핀 49개, 바꾼 핀 문구 3개 (--check: 쓰지 않음)`이고, `python proto_src/guide/apply.py`의 마지막 행이 `그림 13장, 핀 49개, 바꾼 핀 문구 3개`입니다. 바뀐 문구가 2-2절의 세 문구와 다르면 그 문구를 PR 글에 적습니다.
3. `git diff origin/main --stat`에 3절의 수정 가능 파일만 있고, `git status --short`에 `out/`이 나오지 않습니다.
4. `out/guide_shots/`의 PNG 13장을 한 번씩 열어 상태가 제대로 찍혔는지 눈으로 봅니다(로딩 화면, 빈 그래프, 열리지 않은 모달, 남은 호버 표시가 없는지). 다음을 확인합니다.
   - 바닥 행의 자료 기준 시각이 `2026-12-23 16:20`이고, 상단 조건 요약의 기준 종형이 `2종(간편가입325)`입니다(`guide_03b_gate_table`과 `guide_05b_cover_table`은 모달이 상단을 가리므로 시각만 봅니다).
   - `guide_01_home_overview`의 고객군과 시장이 `35/48`, 담보 비교가 `117/144`, 영업 인사이트가 `147`입니다.
   - `guide_03b_gate_table`의 우체국이 `8/24`이고 비교한 종형이 `91`입니다.
   - `guide_04_market_matrix`의 상단 경로와 오른쪽 패널 제목이 `입원 3개월~1년 전, 30~80세`이고 `우체국 간편만 가입 가능`이 표시됩니다. 다른 고객군이면 적용하지 않고 그 사실을 PR 글에 적습니다.
   - `guide_08b_graph_news`의 이번 주차 통과가 `9`이고 오른쪽 패널이 배타적사용권 4건(교보생명 2건, DB손해보험 1건, 삼성화재 1건)입니다.
   - `guide_05_cover_detail`의 요약 바가 몇 행인지 적습니다.
5. (Claude 검수) 가이드 화면을 Playwright로 열어 핀 상자가 요소를 덮는지 스크린샷으로 확인하고, `docs/guide_assets/`의 그림과 `images`가 같은 바이트인지, `data`와 `guide-json` 밖의 HTML이 그대로인지 봅니다. 요청 61 부록 D의 `check61.py`와 `python -m pytest -q`를 실행합니다.

## 3. 고치지 않을 것, 수정할 수 있는 파일과 금지 파일

- **고치지 않을 것**: 화면 코드와 화면 자료, 가이드의 글(`docs/실무활용_가이드.md`와 `guide-json`의 `data`), 핀 수와 번호 순서, 그림 이름과 크기(1520x950). 그림을 새로 더하지 않습니다.
- **수정 가능**: 가이드 그림 `docs/guide_assets/*.webp`와 `site/guide/index.html`(`proto_src/guide/shoot.py`와 `apply.py`로만), 기록 `docs/antigravity_log.md`.
- **수정 금지**: 위 밖의 모든 파일. 특히 `proto_src/guide/shoot.py`와 `proto_src/guide/apply.py`(`LABELS` 포함), `proto_src/console4/`, `proto_src/graph/`, `site/proto/`, `src/`(기준 종형 스위치 `config.SCREEN_INJURY_BASES` 포함), `scripts/`, `tests/`, `data/`. 캡처 산출물(`out/guide_shots/`의 PNG, webp, JSON)은 커밋하지 않습니다(`out/`은 git 제외 폴더).

### 알림(이번 범위가 아님)

- 가이드의 글에는 상해보험, New건강클리닉보험, 온라인 상품, 암케어보험 등 전용 상품 기준 종형 설명이 있지만(`docs/실무활용_가이드.md` 2.2절 ③과 그 아래 항목, 가이드 화면의 "당사 기준 종형 선택 (총 28종)" 설명) 그에 해당하는 그림은 없습니다. 13장은 모두 간편한건강보험 2606 2종(간편가입325) 기준의 화면입니다. 상해보험이나 전용 상품 기준 종형을 고른 화면의 그림을 더하는 것이 좋을지, 더한다면 어느 화면 상태가 좋을지 의견만 PR 글에 적습니다.
- `guide_05_cover_detail`에서 담보 이름이 보이지 않는 것(2-2절 "요약 바")도 고치지 않고 의견만 받습니다.
- 기준 종형 선택이 이전, 다음 버튼으로 28개를 하나씩 넘기는 방식이라 목록형 선택이 필요해 보입니다. 이번에는 고치지 않고, 의견이 있으면 PR 글에 적습니다.

## 4. 지금 값

Claude 쪽 서버에서 새 빌드(자료 시각 2026-12-23 16:20)와 고치지 않은 캡처 스크립트로 측정했습니다. 수치는 예시이고, 실행 환경에 따라 그림 바이트와 핀 상자는 달라질 수 있습니다.

- 캡처: `그림 13장, 핀 49개, 찾지 못한 핀 0, 페이지 오류 0`. 갱신 전 빌드도 같은 행이었습니다.
- 캡처 때 화면에서 읽은 값(`out/guide_shots/values.json`). 갱신 전 빌드와 다른 것은 `epost_bases`(21에서 28), `gate_compared`(84에서 91), `gate_epost_ok`(6과 17에서 8과 24)입니다. `gate_epost_ok`는 첫째 값(8)이 `guide_03_gate_breakthrough` 1번 문구에 쓰입니다. `insight_missing`은 119 그대로입니다.

  ```json
  {"epost_bases": 28, "gate_surg_base": "0/5", "gate_compared": 91, "gate_epost_ok": [8, 24], "market_rev": 23, "cover_types": "진단·수술·치료·입원·통원·검사·장해·사망·생활자금·비용", "cover_types_n": 10, "insight_missing": 119}
  ```

  `gate_compared`(91)와 `gate_epost_ok`의 24는 인수기준을 비교하는 건강보험 종형의 수라 상해보험 기준 종형 4개는 세지 않습니다.
- 적용 확인: `apply.py --check`의 마지막 행이 `그림 13장, 핀 49개, 바꾼 핀 문구 3개 (--check: 쓰지 않음)`.
- 적용: 실행한 뒤 `git status --short`에 `docs/guide_assets/`의 webp 13장과 `site/guide/index.html`만 나왔고, `guide-json`의 `data`와 `guide-json` 밖의 HTML은 바이트까지 같았으며, 요청 61 부록 D의 `check61.py`가 `실패 0`이었습니다(저장소 밖 사본에서 확인했고 커밋하지 않았습니다).

## 5. 기록과 PR 글

- `docs/antigravity_log.md` 맨 아래에 "2026-12-XX 요청 64(다시 발행): 암케어보험, 암뇌심주요치료비보험, 뇌심케어보험 기준 종형 추가 뒤의 화면에 맞춘 가이드 그림 다시 찍기" 절을 추가합니다(XX는 작업한 날). 이전 절은 지우지 않습니다. 짧게 적습니다.
  - 캡처와 적용의 마지막 행, 바뀐 핀 문구, 바뀐 그림 이름, `git diff origin/main --stat`의 출력.
  - 2-2절의 예상과 다른 점(바뀌지 않은 그림, 예상 밖의 핀 문구, 찾지 못한 핀)이 있으면 그 내용.
- PR 글에는 위 요약과 `guide_01_home_overview`, `guide_03_gate_breakthrough`, `guide_03b_gate_table`, `guide_05_cover_detail` 네 장의 새 캡처, `guide_05_cover_detail`의 요약 바 행 수, 3절 알림에 대한 의견을 적습니다.
