# 요청 53. 관계 그래프 배치 계산 PR 검수 결과: 머지 전에 고칠 것 (Antigravity 개발 에이전트용)

**한 줄 요약**: PR 23(요청 48, 브랜치 `antigravity/graph-layout-calc`)은 회사 이름표, 대분류 이름표, L3 허브 이름표의 누락을 크게 줄였지만, 종형 구성 보기에서 교차 검사를 통과하려고 표시하는 특약과 급부를 줄인 것과 점검 도구의 필터 검사가 비활성 버튼을 클릭하지 않게 바뀐 것 때문에 머지를 보류합니다. 같은 브랜치에서 이 두 건(필수)을 고치면 머지하고, 이어서 넓힌 범위의 점검 실패 9건, 3개사 회사 이름표의 두 행 표기, 1024x768의 교보생명 이름표를 고칩니다.

- PR 23은 머지하지 않고 같은 브랜치에서 보완합니다. 2절의 필수 두 건(1번, 2번)이 끝나면 머지합니다. 3~5번은 같은 브랜치에서 이어서 하지만 머지 조건은 아닙니다.
- 측정은 Claude 쪽 서버에서 Playwright(Chromium)로 했습니다. `origin/main`(`33b9c81`)에 PR 23을 머지한 사본(커밋 전)으로 빌드하고 측정했습니다. 측정 스크립트 `check53.py`의 전문은 6-2절에 있습니다.
- 코드 행 번호는 PR 23 헤드(`7c31553`) 기준입니다. 위 머지 사본의 `tab6.js`와 `graph_check.py`는 헤드와 바이트까지 같았습니다. 행이 어긋나면 함수 이름과 변수 이름으로 찾습니다.
- 측정 정의(상태 16개, 조건, gap, 이름표 종류)는 요청 48의 2절, 테스트 빌드 명령은 요청 48의 9-1절을 따릅니다. 여기서는 다시 쓰지 않습니다.
- 관계 그래프 전체 화면 모드(요청 52)는 2026-12-08부터 이 PR보다 먼저 진행합니다(데모 화면에 먼저 반영하기 위해서입니다). 이 브랜치에서는 하지 않고, `main`에 머지된 전체 화면 변경을 0절의 머지로 받습니다.
- 요청 51(브랜치 `antigravity/dict-scope-tabs-fix`)과는 화면 원본 파일이 겹치지 않아 순서에 관계없습니다. 빌드 산출물과 기록 파일만 겹치므로, 나중에 머지되는 쪽이 `git merge origin/main` 뒤 다시 빌드합니다.

## 사람이 할 일

Antigravity에 이 지시를 넣습니다.

> `git fetch origin` 뒤 `git switch antigravity/graph-layout-calc` 으로 PR 23 의 브랜치로 가서 `git merge origin/main` 을 한 다음, `docs/gemini_requests/53_시안4_관계그래프_배치계산_검수결과_머지전에_고칠것_Antigravity.md` 를 읽고 2절의 번호 차례대로 고쳐 같은 브랜치에 푸시하고 PR 23 에 결과를 적는다. 한도가 다하면 거기까지 푸시하고 기록한다.

---

## 0. 출발 브랜치와 넘기는 방법

1. `git fetch origin` 뒤 기존 브랜치 `antigravity/graph-layout-calc`로 갑니다. 로컬 브랜치가 원격보다 뒤에 있으면 `git pull --ff-only`로 맞춥니다. 새 PR을 열지 않고 PR 23에 커밋을 더합니다.
2. 먼저 `git merge origin/main`으로 `main`을 받습니다. 이미 푸시한 커밋을 다시 쓰지 않도록 리베이스하지 않고 머지로 합칩니다.
   - `docs/antigravity_log.md`가 충돌하면 두 절을 모두 남깁니다.
   - 2026-12-08 추가: 전체 화면 모드(요청 52)를 이 PR보다 먼저 진행하기로 했습니다. `origin/main`에 전체 화면 모드가 머지돼 있으면(`proto_src/console4/tab6.js`에 `data-gr-full`이 있음) `tab6.js`, `tab6.css`, `graph_check.py`가 충돌할 수 있습니다. 두 변경을 모두 남기는 방향으로 해소하고(배치 계산은 이 브랜치의 것, 전체 화면의 버튼과 상태와 패널은 `main`의 것), 머지 뒤 요청 52의 `check52.py`(그 지시서의 7-2절)로 전체 화면의 끝내는 기준이 그대로 지켜지는지 확인해 결과를 기록에 적습니다. 전체 화면에서 그래프 영역이 커진 조건에서도 이 브랜치의 배치 계산이 캔버스 크기에서 계산되는지(요청 48의 취지) 함께 봅니다.
   - 빌드 산출물 `site/proto/console4.html`은 손으로 합치지 않습니다. 원본의 충돌만 풀고 `python proto_src/console4/build.py`로 다시 빌드해 그 결과를 커밋합니다. 충돌이 없어도 머지 뒤에 한 번 빌드해 결과가 달라지면 커밋합니다.
   - 머지 뒤 `python -m pytest -q`를 한 번 실행해 머지 자체로 깨진 것이 없는지 먼저 봅니다.
3. 아무것도 고치기 전에 6-1절의 빌드를 만들고 6-3절의 명령으로 고치기 전 값을 측정해 기록에 적습니다. 6-4절의 "지금 값"은 Claude 쪽 서버에서 측정한 참고값입니다.
4. 커밋을 나눕니다. 필수 1번, 필수 2번, 이어서 고칠 것(3번, 4번, 5번)을 서로 다른 커밋으로 둡니다.
5. 끝나면 같은 브랜치에 푸시합니다. `main`에 직접 푸시하지 않습니다.
6. 한도가 다하면 그때까지 고친 것을 커밋해 푸시하고, PR 23의 글과 `docs/antigravity_log.md`에 어디까지 했는지와 남은 번호를 적습니다. 필수 1번과 2번만 푸시해도 됩니다.

## 1. 검수에서 확인한 것 (그대로 두는 것)

아래는 검수에서 측정으로 확인했고 그대로 둡니다. 되돌리지 않습니다.

8개사 배포 화면, 조건마다 160상태(기준 종형 10개 x 상태 16개)를 요청 48의 `check48.py labels`로 측정한 결과입니다.

| 항목 | 결과 |
| --- | --- |
| 회사 이름표 | 화면 안 누락 0(PR 전 1366x768 13상태, 1280x600 39상태), 가장 가까운 노드가 타사인 이름표 0 |
| 레이어 제목, 대분류 열 머리 | 레이어 제목 누락 0. 열 머리 부족, 가로 범위 밖, 세로 간격 100px 초과 0 |
| 대분류 분포의 대분류 이름표 합 | 1920x1080 100(PR 전 65), 1600x900 97(37), 1366x768 88(29), 1280x800 90(26), 1366x650 70(19), 1280x600 69(8), 터치 1280x680 69(8) |
| L3 허브 이름표 | 누락 0(PR 전 최대 222) |
| 이름표 겹침 | 이름표끼리 겹침 0, 캔버스 밖 이름표 0, 조작 바와 겹친 이름표 0 |
| 자료 순서 | 대분류 순서와 급부유형 순서를 자료 순서로 반영(심장보장이 뇌심장보장 앞, 치료가 입원 앞), 급부유형 "통원 및 기타"를 "통원"으로 표시 |
| 재빌드, 검사 | 재빌드 결과가 커밋된 빌드 산출물과 같음. 용어 검사 0건. 전체 테스트 통과(1852 passed, 7 skipped). `graph_check.py` 8개사 전체 실행 1,944상태 실패 0 |
| 다른 탭, 금지 파일 | 관계 그래프 밖 5개 탭은 PR 전과 같음. 금지 파일 위반 없음. 글자 크기 축소, 새 색, 새 문구 없음 |

아래 변경은 검수에서 받아들였습니다. 그대로 둡니다.

1. **회사 3곳 이하의 L1 궤도선**: 고정 타원(1.7px 실선과 점선)에서 회사 노드 좌표를 잇는 가는 점선(0.95px, `drawPeerTrack`과 같은 스타일)으로 바뀐 것. 요청 48 3절 1번(회사 수 경계 제거)의 결과로 봅니다.
2. **타사 2곳일 때 깊이 배치 식**: `prEff = kp / Math.max(2.5, sc.nPeer)`(1542행)로 바뀌어 타사 1곳만 보유한 담보가 가장 바깥 단(tier 0)에서 다음 단(tier 1)으로 옮겨진 것. 3개사 화면의 측면 계층에서 깊이 폭이 줄어 보입니다. PR 글의 표에 식이 적혀 있습니다.
3. **8개사 초점 버튼 상태의 담보 노드 겹침**: 11개 조합에서 PR 전보다 1~3쌍 많은 것(예: 1366x768 보유 그룹별 + L1 초점 9쌍에서 11쌍). 생손보 비교 + L2 초점은 119쌍에서 1쌍으로 줄었습니다.
4. **넓힌 범위 1280x600 대분류 분포의 담보 노드 겹침 증가**(입체 등각 164쌍에서 284쌍, 정면 평면 529쌍에서 653쌍). PR 전에는 담보의 3분의 1이 그려지지 않던 상태라 직접 비교할 수 없습니다.

## 2. 고칠 것 (번호 차례대로)

"8개사 빌드"는 커밋된 `site/proto/console4.html`, "3개사 빌드"와 "넓힌 범위 빌드"는 요청 48의 9-1절 명령으로 저장소 밖에 만드는 테스트 빌드, "main 코드 빌드"는 같은 자료에 `origin/main`의 `tab6.js`, `tab6.css`를 넣어 만든 비교 기준입니다(6-1절).

모든 번호에 공통으로 지킬 것:

- 사용자가 정한 디자인(4절)은 바꾸지 않습니다. 글자 크기를 줄이지 않고, 새 색과 새 문구를 추가하지 않습니다.
- 점검 도구(`graph_check.py`)의 검사 기준과 상한을 느슨하게 하지 않습니다.
- 구현 방법은 정하지 않습니다. 끝내는 기준을 지키는 방법이면 됩니다. 선택한 방법과 이유를 기록에 적습니다.

### 1번 (필수, 머지 조건). 종형 구성 보기의 표시 축소를 되돌리기

- **현상**: 종형 구성 보기에서 표준담보가 많은 종형을 열면, PR 23은 특약과 급부를 PR 전보다 훨씬 적게 표시합니다. 그래서 표준담보 노드는 그대로 표시되는데 그 표준담보로 이어지는 급부가 하나도 표시되지 않는 경우가 생깁니다. PR 전에는 표준담보마다 대표 급부가 1개 이상 표시됐습니다(`kLim`을 1까지 줄이는 반복문의 하한. main `tab6.js` 7266행 `|| kLim <= 1) break;`).
- **측정값**(`check53.py variant`, 종형 구성 보기에서 `HANWHALIFE_2597_3c2dbb`(한화생명 간편가입형(1년). 특약 213, 급부 896)를 연 상태):

  | 빌드 | 해상도 | 특약 노드 | 급부 노드 | 표준담보 노드 | 매핑 엣지 | 급부와 연결되지 않은 표준담보 | 엣지가 하나도 없는 표준담보 | 교차 수 | 이름표 겹침 | +N 배지 합 |
  | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
  | main8 | 1920x1080 | 54 | 95 | 95 | 95 | 0 | 0 | 336 | 0 | 632 |
  | main8 | 1366x768 | 54 | 95 | 95 | 95 | 0 | 0 | 367 | 8 | 632 |
  | pr8 | 1920x1080 | 16 | 40 | 95 | 40 | 55 | 38 | 72 | 0 | 687 |
  | pr8 | 1366x768 | 16 | 40 | 95 | 40 | 55 | 38 | 68 | 0 | 687 |
  | mainwide | 1920x1080 | 74 | 146 | 146 | 146 | 0 | 0 | 3,514 | 28 | 748 |
  | mainwide | 1366x768 | 74 | 146 | 146 | 146 | 0 | 0 | 3,678 | 68 | 748 |
  | prwide | 1920x1080 | 25 | 40 | 146 | 40 | 106 | 83 | 64 | 0 | 854 |
  | prwide | 1366x768 | 25 | 40 | 146 | 40 | 106 | 83 | 53 | 0 | 854 |

  - 노드 겹침은 mainwide 1366x768의 12쌍 말고는 모두 0, 최소 글자 크기는 모두 13px, `badge_ok`(+N 배지 합이 숨긴 급부 수와 같음)는 모두 참입니다.
  - 기본 기준 종형(`EPOST_P500130_099c2b`)은 PR 전과 같습니다(8개사: 특약 22, 급부 49, 표준담보 25, 급부와 연결되지 않은 표준담보 0, 교차 0).
- **위치**: `tab6.js` 7758~7788행. 7759행 `const denseStd = stds.length > 68;`, 7760행 `const effCapR = denseStd ? Math.min(capR, 26) : capR;`, 7761행 `const effCapB = denseStd ? Math.min(capB, 40) : capB;`, 7762행부터 `shown`과 `rs`를 대분류별 대표 급부로 다시 선택해 줄이는 블록입니다.
- **경위**: PR은 표준담보가 68개를 넘으면 특약 26개, 급부 40개로 다시 줄여 교차 검사(80 이하)를 통과시켰습니다. 이 방법은 PR 글과 기록에 없고, 기록에는 `crossings = 72 <= 80`만 있습니다. 1366x768에서는 이 상한으로 이름표 겹침도 8에서 0으로 줄었습니다. 요청 48 3절 8번의 6항은 "배치를 조정"하라고 했고, 5절은 "교차 상한을 지킬 수 없으면 측정값과 이유를 적습니다"라고 했습니다.
- **요구**:
  1. 8개사 빌드에서 PR 전처럼 표준담보마다 대표 급부가 1개 이상 보이게 합니다(급부와 연결되지 않은 표준담보 0). 표준담보 수 고정값(68)과 고정 상한(26, 40)으로 다시 줄이는 블록을 제거합니다.
  2. 교차는 표시를 줄이지 않고 정렬과 배치로 줄입니다. 방법은 자유이고 예를 둘 듭니다: 대표 급부를 선택할 때 이미 선택된 특약의 급부를 우선해 특약 수를 줄인다, 특약과 급부의 각도 순서를 연결된 표준담보 각도의 평균으로 정한다.
  3. 그래도 교차가 80을 넘으면 검사 상한과 검사 코드를 바꾸지 말고 측정값(교차 수, 표시 특약 수, 표시 급부 수)과 이유를 PR 글에 적습니다. 이 경우 `graph_check.py`의 `variant|HANWHALIFE_2597_3c2dbb:crossings>80` 한 건은 main 코드 빌드에도 있는 실패 항목이므로 머지를 막지 않습니다. 교차 수는 해상도마다 PR 전 값(1920x1080은 336, 1366x768은 367) 이하여야 합니다.
  4. 1366x768에서는 PR 전에도 이름표 겹침이 8 있었습니다. 상한을 제거한 뒤 이름표 겹침이 다시 생기면 노드와 엣지를 줄이지 말고 이름표 쪽에서 없앱니다(겹치는 이름표의 자리를 옮기거나, 자리가 없는 이름표를 그리지 않습니다. 글자 크기는 줄이지 않습니다).
  5. 넓힌 범위 빌드도 같은 원칙(표준담보마다 급부 1개 이상)으로 합니다. 넓힌 범위에서 이름표 겹침이나 노드 겹침이 남으면 표시를 줄이지 말고 측정값과 함께 대안을 PR 글의 "제안"에 적습니다(화면 범위를 넓히기 전에 사용자와 정합니다). 넓힌 범위의 이 항목은 머지 조건이 아닙니다.
  6. 표시를 줄이는 방식이 더 낫다고 보면 코드에 넣지 말고 PR 글의 "제안"에 전후 캡처와 수치를 적습니다.
- **끝내는 기준**: 8개사 빌드 1920x1080과 1366x768에서 `HANWHALIFE_2597_3c2dbb`와 기본 기준 종형의 종형 구성 보기가 다음을 만족합니다(`check53.py variant`).
  - 급부와 연결되지 않은 표준담보 0, 노드 겹침 0, `badge_ok` 참(두 해상도 모두).
  - 이름표 겹침: 1920x1080은 0. 1366x768은 0이 목표이고, PR 전 값(8)보다 많으면 안 됩니다.
  - 교차 수: 1920x1080은 336 이하, 1366x768은 367 이하(80 이하가 목표. 넘으면 위 3항대로 보고).

### 2번 (필수, 머지 조건). 점검 도구의 필터 검사를 PR 전과 같은 뜻으로 되돌리기

- **현상**: PR 전 필터 검사는 비활성 버튼(`aria-disabled="true"`)도 `btn.click(force=True)`로 실제 클릭해 본 뒤, 비활성인데 눌린 상태(`aria-pressed="true"`)가 되면 `zero_disabled_bad`에 넣었습니다. PR은 비활성 버튼을 클릭하지 않고(`if (!off) el.click();`) 그 버튼의 켜진 담보 수를 0으로 고정합니다. 그래서 화면에서 비활성 버튼의 클릭 방어가 없어져도 PR의 검사는 감지하지 못합니다. 바꾼 이유는 기록에 없습니다.
- **측정값**(`check53.py filter`, 8개사, 1920x1080. 비활성 필터 버튼이 있는 기준 종형 둘: `EPOST_P500132_e9ef50`의 `f:win`, `EPOST_P400085_e0a7cd`의 `f:lose`):

  | 점검 도구 | 빌드 | 변이 없을 때 `zero_disabled_bad` | 변이를 적용한 뒤 `zero_disabled_bad` | 비활성 버튼 클릭 감지 |
  | --- | --- | --- | --- | --- |
  | `origin/main`의 `graph_check.py` | main8 | 없음, 없음 | `win`, `lose` | 예 |
  | PR 23의 `graph_check.py` | pr8 | 없음, 없음 | 없음, 없음 | 아니오 |

  "변이"는 비활성 필터 버튼이 클릭되면 `aria-pressed="true"`를 붙이는 클릭 리스너를 페이지 안에서 문서에 등록하는 것입니다(화면의 클릭 방어가 없어진 경우를 재현합니다. 6-2절). 검수 때 화면 원본에서 클릭 방어를 지운 빌드로도 같은 결과(PR 전 검사는 `win`, `lose`를 보고, PR의 검사는 보고하지 않음)를 확인했습니다.
- **위치**: `graph_check.py` 1137~1161행 `filter_counts`. 1147행 `if (!off) el.click();`, 1154행 `... if not info['off'] else 0`. PR 전 함수는 `origin/main`의 `graph_check.py` 968행부터입니다(`git show origin/main:proto_src/console4/graph_check.py`).
- **요구**: 비활성 버튼도 클릭해 보고, 클릭 뒤 눌린 상태가 되지 않는지와 켜진 담보 수가 바뀌지 않는지를 검사하게 되돌립니다. 실제 마우스 클릭 대신 DOM `click()`을 쓰는 것은 됩니다(바꾼 이유를 기록에 적습니다). 비활성 버튼을 건너뛰면 안 됩니다. 다른 검사의 기준도 PR 전보다 느슨하게 하지 않습니다.
- **끝내는 기준**:
  1. `check53.py filter --html site/proto/console4.html`이 "비활성 버튼 클릭 감지: 예"와 "변이 없을 때 zero_disabled_bad 없음: 예"를 출력합니다.
  2. 8개사 빌드의 `graph_check.py` 실행에서 `zero_disabled_bad`가 없습니다(`filters` 실패 0).

### 3번 (이어서 고칠 것). 넓힌 범위 빌드의 `graph_check.py` 전체 실행에서 실패 9건

- **현상**: PR 기록의 넓힌 범위 "692상태 / 실패 0"은 기준 종형 일부만 실행한 값으로 보입니다(조건당 79상태. 기준 종형 전부를 실행하면 조건당 평균 228상태입니다. 실행 인자는 기록에 없습니다). `--max-bases` 없이 기준 종형 전부를 실행하면 2,052상태 가운데 9건이 실패합니다(PR의 `graph_check.py`에 `--html <넓힌 범위 빌드> --out <JSON>`만 주고 실행). 같은 방식으로 8개사 빌드는 1,944상태 실패 0입니다.

  ```
  1600x900|matrix|EPOST_P610196_feb381|spectrum_front ['spectrum_head_out_x']
  1600x900|matrix|EPOST_P610198_3819d8|spectrum_front ['spectrum_head_out_x']
  1366x768|matrix|EPOST_P610196_feb381|spectrum_front ['spectrum_head_out_x']
  1280x600|matrix|EPOST_P500132_e9ef50|venn_zone_l1 ['l1_label_missing']
  1280x600|matrix|EPOST_P400083_33bf47|venn_zone_l1 ['l1_label_missing']
  1366x650|matrix|EPOST_P610197_cd2c91|spectrum_front ['spectrum_head_out_x']
  1366x650|matrix|EPOST_P610196_feb381|spectrum_front ['spectrum_head_out_x']
  1280x680t|matrix|EPOST_P500132_e9ef50|venn_zone_l1 ['l1_label_missing']
  1280x680t|matrix|EPOST_P400083_33bf47|venn_zone_l1 ['l1_label_missing']
  ```

  생손보 비교 정면 평면의 열 머리 가로 범위 밖 5건과, 낮은 높이의 보유 그룹별 + L1 초점(추가 상태)의 회사 이름표 누락 4건입니다.
- **요구**: 넓힌 범위 빌드에서 `--max-bases`를 쓰지 않고 실행해 실패 0이 되게 합니다. 실행 시간이 길면(Claude 쪽에서 30분 이상) 조건을 나눠 실행해도 되지만 기준 종형은 전부 봅니다.
- **끝내는 기준**: 넓힌 범위 빌드의 `graph_check.py` 전체 실행 실패 0. 실행한 상태 수를 기록에 적습니다. 8개사 빌드의 실패 0은 유지합니다.

### 4번 (이어서 고칠 것). 3개사 회사 이름표의 둘째 행(종형명과 보유 건수)

- **현상**: 회사 3곳 이하에서는 회사 이름표가 두 행(회사 이름, 그리고 종형명과 보유 건수)으로 그려집니다. PR 23은 자리가 없을 때 한 행(회사 이름만)의 짧은 표기로 바꿔 그리므로, 3개사 표준 해상도에서 두 행 이름표가 PR 전보다 줄었습니다. 이름표 수 자체는 늘었습니다.
- **측정값**(`check53.py rows`, 3개사 빌드, 기준 종형 전부 x 상태 16개. 폭 1260 이하는 초점 버튼 상태 제외):

  | 해상도 | main3 회사 이름표 | main3 두 행 | main3 한 행 | main3 화면 안 누락 | pr3 회사 이름표 | pr3 두 행 | pr3 한 행 | pr3 화면 안 누락 |
  | --- | --- | --- | --- | --- | --- | --- | --- | --- |
  | 1920x1080 | 469 | 469 | 0 | 1 | 470 | 438 | 32 | 0 |
  | 1600x900 | 470 | 470 | 0 | 0 | 470 | 451 | 19 | 0 |
  | 1366x768 | 443 | 443 | 0 | 27 | 470 | 461 | 9 | 0 |
  | 1280x800 | 435 | 435 | 0 | 35 | 470 | 465 | 5 | 0 |

  - 조건마다 160상태(기준 종형 10개 x 상태 16개), 상태 오류 0입니다. main3은 6-1절의 명령으로 만든 3개사 main 코드 빌드(pr3과 같은 자료에 `origin/main`의 `tab6.js`, `tab6.css`)입니다.
  - 검수 때 다른 집계(상태 13개: 기본 상태, 초점 버튼 셋, 배치 셋 x 시점 셋. 배치 버튼만 누른 상태 셋 제외)로는 1920x1080에서 PR 전 379개 모두 두 행, PR 23은 380개 가운데 354개가 두 행, 1366x768에서 PR 전 353개 모두 두 행, PR 23은 380개 가운데 371개가 두 행이었습니다. 방향은 같습니다.

- **위치**: `tab6.js` 4618행 `placeSingleL1Label`. 4621행 `useCompactPeer`, 4622~4625행 `fullLines`(두 행), 4626행 `shortLines`(한 행), 4637행 `if (fullLines.length > 1) variants.push(shortLines);`, 4640행부터의 반복문에서 `variants`를 차례로 `buildNearL1Cands`(4615행, 자기 노드에서 `maxL1Gap` 23.6px 이내이고 자기 노드가 가장 가까운 후보)에 넣어 처음 들어가는 표기를 씁니다.
- **요구**: 3개사 표준 해상도(1920x1080, 1600x900)에서 두 행 이름표 수가 PR 전 값 이상이 되게 합니다. 자리가 있으면 두 행 후보를 먼저 시도하고, 짧은 표기는 두 행이 들어가지 않을 때만 씁니다. 회사 이름표 누락이 늘면 안 됩니다.
- **끝내는 기준**: 3개사 빌드 1920x1080과 1600x900에서 `check53.py rows`의 두 행 수가 main 코드 3개사 빌드 이상이고, 화면 안 누락이 PR 23 값(지금 값) 이하입니다. 1366x768과 1280x800은 두 행 수가 PR 23 값 이상이면 됩니다.

### 5번 (이어서 고칠 것). 1024x768에서 교보생명 이름표 누락

- **현상**: 측정 조건 밖 해상도 1024x768(8개사)에서 교보생명 이름표가 130상태 가운데 10상태에서 누락됩니다. PR 전에는 이 해상도에서 누락이 0이었습니다. 다만 PR 전에는 24px 초과 이름표와 가장 가까운 노드가 타사인 이름표가 있었고, PR 23에서는 둘 다 0입니다.
- **측정값**(요청 48 9-2절의 `check48.py labels --sizes 1024x768`, 8개사, 기준 종형 전부 x 13상태. 초점 버튼 상태는 폭 1260 이하라 제외):

  | 빌드 | 상태 수 | 화면 안 누락 상태 | 24px 초과 이름표 | 40px 초과 이름표 | 거리 최대 px | 가장 가까운 노드가 타사 | 이름표 겹침 상태 |
  | --- | --- | --- | --- | --- | --- | --- | --- |
  | main8 | 130 | 0 | 50 | 40 | 54.1 | 102 | 0 |
  | pr8 | 130 | 10 (모두 교보생명) | 0 | 0 | 21.5 | 0 | 0 |

  - 캔버스가 542x402라 좁은 화면 개요 상태(`narrowMob`, 캔버스 폭 680 미만)에 해당합니다. 레이어 제목은 두 빌드 모두 130상태에서 그리지 않습니다(개요 상태의 설계, 기준에 넣지 않음).
  - 누락되는 10상태: `EPOST_P500132_e9ef50`의 `default`, `lay_constellation`, `constellation_iso`, `EPOST_P610199_3501df`의 `default`, `lay_venn`, `lay_constellation`, `venn_iso`, `constellation_iso`, `EPOST_P610198_3819d8`의 `lay_venn`, `venn_iso`.
  - 검수 때 배치 셋 x 시점 셋(9상태)만 본 집계에서는 아래 4상태였습니다. 위 10상태는 이 4상태에 기본 상태와 배치 버튼만 누른 상태를 더한 것입니다.

  검수 때 집계의 4상태: `EPOST_P500132_e9ef50|constellation_iso`, `EPOST_P610199_3501df|venn_iso`, `EPOST_P610199_3501df|constellation_iso`, `EPOST_P610198_3819d8|venn_iso`.
- **위치**: `tab6.js` 4652행 `if (narrowOverview) return null;`. `buildNearL1Cands`의 후보가 모두 막힌 뒤 지시선 배치(4654행부터)로 넘어가기 전에, 좁은 화면 개요 상태(`narrowOverview`, 4062행 `narrowMob && cam.zoom < 1.35`, `narrowMob`은 4061행 캔버스 폭 `W < 680`)이면 이름표를 포기합니다.
- **요구**: 1024x768에서 화면 안 회사 이름표 누락 0. 다른 지표(24px 초과, 가장 가까운 노드가 타사, 이름표 겹침)는 지금 값(0)을 유지합니다. 좁은 화면 개요 상태의 처리를 바꾼다면 터치 380x800의 값(요청 48 5절의 예외 기준)이 나빠지지 않는지 함께 봅니다.
- **끝내는 기준**: `check48.py labels --sizes 1024x768`(8개사)에서 화면 안 누락 상태 0, 24px 초과 0, 가장 가까운 노드가 타사 0, 이름표 겹침 상태 0.

## 3. 끝내는 기준

| 구분 | 항목 | 기준 |
| --- | --- | --- |
| 필수 | 1번 종형 구성 보기 | 8개사 1920x1080, 1366x768의 `HANWHALIFE_2597_3c2dbb`와 기본 기준 종형: 급부와 연결되지 않은 표준담보 0, 노드 겹침 0, `badge_ok` 참. 이름표 겹침은 1920x1080에서 0, 1366x768에서 PR 전 값(8) 이하(0이 목표). 교차는 1920x1080에서 336 이하, 1366x768에서 367 이하(80 초과면 측정값과 이유를 PR 글에) |
| 필수 | 2번 필터 검사 | `check53.py filter`에서 "비활성 버튼 클릭 감지: 예", 8개사 `graph_check.py`에서 `zero_disabled_bad` 없음 |
| 이어서 | 3번 넓힌 범위 | `graph_check.py` 전체 실행(`--max-bases` 없이) 실패 0 |
| 이어서 | 4번 3개사 두 행 | 1920x1080, 1600x900의 두 행 이름표 수가 main 코드 3개사 빌드 이상 |
| 이어서 | 5번 1024x768 | 화면 안 회사 이름표 누락 0, 다른 지표 0 유지 |
| 공통 | 요청 48 기준 유지 | 요청 48의 5절 기준 가운데 PR 23이 이미 통과한 것(회사 이름표, 레이어 제목, 열 머리, 대분류 분포의 대분류 이름표, L3 허브 이름표, 이름표 겹침 등)이 나빠지지 않음. 8개사 빌드에서 `check48.py labels`의 지금 값(1절)과 `graph_check.py` 실패 0을 유지. 필수 1번의 `variant\|HANWHALIFE_2597_3c2dbb:crossings>80` 한 건만 예외 |
| 공통 | 용어 | `python proto_src/console4/terms_check.py --built` 0건 |
| 공통 | 테스트 | `python -m pytest -q` 실패 0, 통과 수를 기록에 적음 |
| 공통 | 재빌드 | `python proto_src/console4/build.py` 뒤 `git status`가 깨끗함 |
| 공통 | 다른 탭 | 관계 그래프 밖 5개 탭은 1920x1080과 1366x768에서 `origin/main`과 같음 |

## 4. 고치지 않을 것, 수정할 수 있는 파일과 금지 파일

요청 48의 6절과 같습니다. 핵심만 다시 적습니다.

- **고치지 않을 것**: 사용자가 정한 디자인(생명보험 위와 손해보험 아래의 축 방향, 담보 계층의 네 단 깊이 배치, 곡선 장식선과 장식 링, 측면 계층 시점에서 회사 계층과 특약 계층을 바깥으로 옮기는 것), 1절에서 받아들인 변경 네 가지, 관계 그래프 밖의 탭, 자료 파일과 자료를 만드는 코드.
- **수정 가능**: `proto_src/console4/tab6.js`, `proto_src/console4/tab6.css`, `proto_src/console4/graph_check.py`, 빌드 산출물 `site/proto/console4.html`(`python proto_src/console4/build.py`로만), 기록 `docs/antigravity_log.md`.
- **지킬 것**: 점검 도구의 기준을 느슨하게 하지 않습니다. 글자 크기를 줄이지 않습니다. 새 색과 새 문구를 추가하지 않습니다(새 문구가 필요하면 PR 글의 "문구 요청"에 적습니다).
- **수정 금지**: 그 밖의 파일 전부(요청 48의 6절 목록). 측정 스크립트 `check53.py`와 `check48.py`는 저장소 밖에 두고 커밋하지 않습니다.

## 5. 기록과 PR 글

- PR 23의 글에 "요청 53 보완" 절을 더합니다. 번호마다 다음을 적습니다.
  - 한 일과 고친 파일, 이 문서와 다르게 한 것과 이유.
  - 고치기 전과 후의 `check53.py` 값(1번은 `variant`의 표 열 전부, 2번은 `filter`의 출력, 4번은 `rows`의 조건별 표, 5번은 `check48.py labels --sizes 1024x768`의 표).
  - 필수 1번의 교차 수와 줄인 방법. 80을 넘으면 측정값(교차 수, 표시 특약 수, 표시 급부 수)과 이유.
  - 남긴 것과 이유. 넓힌 범위의 종형 구성 보기 대안, 표시를 줄이는 방식에 대한 의견은 "제안"에 전후 캡처와 수치와 함께 적습니다.
  - 6-5절 확인 명령의 결과(`graph_check.py`의 빌드별 상태 수와 실패 항목, 용어 검사, 테스트 통과 수).
- `docs/antigravity_log.md`의 PR 23 절 아래에 "2026-12-0X 요청 53: 관계 그래프 배치 계산 PR 검수 결과 보완" 절을 더하고 같은 내용을 적습니다. 이전 절은 지우지 않습니다.
- 실패를 통과로 적지 않습니다. 기준 종형 일부만 실행했으면(`--max-bases` 등) 그렇게 적고, 전체 실행의 상태 수와 구분합니다.

## 6. 확인 방법

### 6-1. 테스트 빌드

모두 저장소 루트에서 실행하고 결과는 저장소 밖(git 제외 폴더 `out/`)에만 만들며 커밋하지 않습니다. 화면 코드를 고칠 때마다 3개사와 넓힌 범위는 복사부터 다시 합니다.

- 8개사: 커밋된 `site/proto/console4.html`(브랜치 빌드), `git show origin/main:site/proto/console4.html > out/main8.html`(main 코드 빌드).
- 3개사(`out/console4_3.html`)와 넓힌 범위(`out/console4_wide.html`): 요청 48의 9-1절 1번(`ORGS=EPOST,HANWHALIFE,SAMSUNGFIRE; N=3`)과 2번 명령.
- 고치기 전 값: 고치기 전에 위 빌드를 한 번 만들어 이름 끝에 `_before`를 붙여 둡니다(예: `out/console4_3_before.html`, `out/console4_wide_before.html`, `out/pr23_before8.html`).
- 3개사 main 코드 빌드(4번의 비교 기준):

```bash
rm -rf out/console4_3_main && cp -r out/console4_3 out/console4_3_main
for f in tab6.js tab6.css; do git show origin/main:proto_src/console4/$f > out/console4_3_main/$f; done
python proto_src/console4/build.py out/console4_3_main.html --src out/console4_3_main
```

### 6-2. 측정 스크립트 `check53.py`

아래 스크립트를 저장소 밖의 임시 폴더에 `check53.py`로 저장하고 **저장소 루트에서** `PYTHONPATH=src`로 실행합니다. `proto_src/console4/graph_check.py`의 `wait_tensor`, `wait_alt`, `open_node`, `set_cond`, `filter_counts`, `ALT_JS`, `VT_EXPECT_JS`, `alt_layout`, `vt_check`를 가져다 씁니다(`origin/main`의 도구와 PR 23의 도구 양쪽에 있는 이름만 씁니다). Playwright(Chromium)가 필요하고, 외부 요청 없이 로컬 HTML만 엽니다. 스크립트와 출력은 커밋하지 않습니다. Claude 쪽 서버에서 이 스크립트로 6-4절의 값을 측정했습니다.

```python
"""관계 그래프 측정(요청 53). 저장소 루트에서 PYTHONPATH=src 로 실행한다. Playwright(Chromium)가 필요하다.
graph_check.py 의 wait_tensor, wait_alt, open_node, set_cond, filter_counts, ALT_JS, VT_EXPECT_JS, alt_layout, vt_check 만 쓴다.

  python check53.py variant --html <HTML> --out <JSON> [--sizes 1920x1080,1366x768] [--vids HANWHALIFE_2597_3c2dbb]
      종형 구성 보기에서 기본 기준 종형과 --vids 의 종형을 열어 노드 수, 엣지 수, 급부와 연결되지 않은 표준담보,
      엣지가 하나도 없는 표준담보, 교차 수, 노드 겹침, 이름표 겹침, 최소 글자 크기, +N 배지 합(badge_sum, badge_ok).
  python check53.py filter --html <HTML> --out <JSON>
      graph_check.py 의 필터 검사(filter_counts)가 비활성 필터 버튼의 클릭 반응을 감지하는지 본다.
      (가) 변이 없이 실행해 zero_disabled_bad 가 없는지, (나) 페이지 안에서 비활성 필터 버튼이 클릭되면
      aria-pressed="true" 를 붙이는 캡처 단계 리스너를 등록한 뒤 실행해 zero_disabled_bad 에 그 버튼이 들어가는지.
  python check53.py rows --html <HTML> --out <JSON> [--sizes 1920x1080,1600x900,1366x768,1280x800]
      기준 종형 전부 x 상태 16개(요청 48 의 check48.py labels 와 같은 상태. 폭 1260 이하는 초점 버튼 상태 제외)에서
      회사 이름표 수, 두 행 이름표 수(종형명과 보유 건수 행이 있는 것), 한 행 이름표 수, 화면 안 회사 이름표 누락 수.

해상도 끝에 t 를 붙이면 터치 조건(has_touch, is_mobile).
"""
import asyncio, itertools, json, sys
from pathlib import Path

sys.path.insert(0, str(Path('proto_src/console4').resolve()))
import graph_check as gc  # noqa: E402
from playwright.async_api import async_playwright  # noqa: E402

LAYS, CAMS, ZONES = ('venn', 'constellation', 'spectrum'), ('iso', 'front', 'side'), ('l1', 'l2', 'l3')
STATES = [('default', [])] + [(f'lay_{l}', [f'[data-gr-lay="{l}"]']) for l in LAYS] \
    + [(f'zone_{z}', [f'[data-gr-focus-zone="{z}"]']) for z in ZONES] \
    + [(f'{l}_{c}', [f'[data-gr-lay="{l}"]', f'[data-gr-cam="{c}"]']) for l in LAYS for c in CAMS]


def parse_size(sz):
    touch = sz.endswith('t')
    w, h = map(int, sz.rstrip('t').split('x'))
    return w, h, touch


async def new_ctx(br, sz):
    w, h, touch = parse_size(sz)
    return await br.new_context(viewport={'width': w, 'height': h}, has_touch=touch, is_mobile=touch)


async def open_page(ctx, url, base=None):
    pg = await ctx.new_page()
    await pg.goto(url, timeout=120000)
    await gc.wait_tensor(pg)
    await pg.evaluate("() => App.set({ motion: 'off' })")
    if base:
        await pg.evaluate("(b) => App.set({ base: b })", base)
        await pg.wait_for_timeout(300)
        await gc.wait_tensor(pg)
    return pg


# ---------------- variant: 종형 구성 보기 ----------------
def variant_metrics(sc, exp):
    kinds = {}
    for n in sc['nodes']:
        kinds[n['kind']] = kinds.get(n['kind'], 0) + 1
    ek = {}
    for e in sc['edges']:
        ek[e['k']] = ek.get(e['k'], 0) + 1
    std = {n['id'] for n in sc['nodes'] if n['kind'] == '표준담보'}
    ben = {n['id'] for n in sc['nodes'] if n['kind'] == '급부'}
    touched, to_ben = set(), set()
    for e in sc['edges']:
        for a, b in ((e['s'], e['t']), (e['t'], e['s'])):
            if a in std:
                touched.add(a)
                if b in ben:
                    to_ben.add(a)
    L, D = gc.alt_layout(sc), gc.vt_check(sc, exp)
    return {
        'var': sc['varId'], 'nodes': kinds, 'edges': ek,
        'std_no_ben': len(std - to_ben), 'std_no_edge': len(std - touched),
        'crossings': L['crossings'], 'node_overlap': L['node_overlap'], 'label_overlap': L['label_overlap'],
        'font_min': L['label_font_min'], 'riders': D['riders'], 'bens': D['bens'],
        'badge_sum': D['badge_sum'], 'hidden_mapped_bens': D['hidden_mapped_bens'], 'badge_ok': D['badge_ok'],
    }


async def run_variant(html, sizes, vids):
    url = Path(html).resolve().as_uri() + '#t=graph'
    res = {}
    async with async_playwright() as p:
        br = await p.chromium.launch()
        for sz in sizes:
            ctx = await new_ctx(br, sz)
            pg = await open_page(ctx, url)
            await pg.evaluate("(s) => document.querySelector(s).click()", '[data-gr-preset="variant"]')
            await gc.wait_alt(pg, '#gr-vt-svg')
            for vid in [None] + vids:
                if vid:
                    await gc.open_node(pg, vid)
                    await gc.wait_alt(pg, '#gr-vt-svg')
                sc = await pg.evaluate(gc.ALT_JS)
                m = variant_metrics(sc, await pg.evaluate(gc.VT_EXPECT_JS, sc['varId']))
                res[f"{sz}|{'default' if vid is None else vid}"] = m
                print(sz, m['var'], '특약', m['nodes'].get('특약', 0), '급부', m['nodes'].get('급부', 0),
                      '표준담보', m['nodes'].get('표준담보', 0), '엣지', m['edges'], '급부와 연결되지 않은 표준담보', m['std_no_ben'],
                      '엣지 없는 표준담보', m['std_no_edge'], '교차', m['crossings'], '노드 겹침', m['node_overlap'],
                      '이름표 겹침', m['label_overlap'], '최소 글자', m['font_min'], 'badge_sum', m['badge_sum'],
                      'badge_ok', m['badge_ok'], flush=True)
            await ctx.close()
        await br.close()
    return res


# ---------------- filter: 비활성 필터 버튼 클릭 검사 ----------------
DISABLED_JS = """() => [...document.querySelectorAll('[data-gr-filter^="f:"][aria-disabled="true"]')]
  .map(e => e.dataset.grFilter.slice(2))"""
# 비활성 필터 버튼이 클릭되면 눌린 상태로 바꾸는 변이(화면의 클릭 방어가 없어진 경우를 재현한다)
MUT_ON_JS = """() => {
  window.__mut53 = ev => {
    const el = ev.target && ev.target.closest ? ev.target.closest('[data-gr-filter^="f:"]') : null;
    if (el && el.getAttribute('aria-disabled') === 'true') { el.setAttribute('aria-pressed', 'true'); window.__mut53n = (window.__mut53n || 0) + 1; }
  };
  window.__mut53n = 0;
  document.addEventListener('click', window.__mut53, true);
}"""
MUT_OFF_JS = """() => {
  document.removeEventListener('click', window.__mut53, true);
  document.querySelectorAll('[data-gr-filter^="f:"][aria-disabled="true"]').forEach(e => e.setAttribute('aria-pressed', 'false'));
  return window.__mut53n || 0;
}"""


async def run_filter(html, want=2):
    url = Path(html).resolve().as_uri() + '#t=graph'
    res = {'cases': []}
    async with async_playwright() as p:
        br = await p.chromium.launch()
        ctx = await new_ctx(br, '1920x1080')
        pg = await open_page(ctx, url)
        for b in await pg.evaluate("() => Object.keys(App.S['기준별'])"):
            await gc.set_cond(pg, b, 'all')
            dis = await pg.evaluate(DISABLED_JS)
            if not dis:
                continue
            plain = await gc.filter_counts(pg)            # (가) 변이 없음
            await gc.set_cond(pg, b, 'all')
            await pg.evaluate(MUT_ON_JS)
            mut = await gc.filter_counts(pg)              # (나) 변이 있음
            hits = await pg.evaluate(MUT_OFF_JS)
            await gc.set_cond(pg, b, 'all')
            case = {'base': b, 'disabled': dis, 'plain_bad': plain.get('zero_disabled_bad', []),
                    'mut_bad': mut.get('zero_disabled_bad', []), 'mut_clicks': hits,
                    'detected': all(f in mut.get('zero_disabled_bad', []) for f in dis)}
            res['cases'].append(case)
            print(case, flush=True)
            if len(res['cases']) >= want:
                break
        await br.close()
    cs = res['cases']
    res['plain_ok'] = bool(cs) and all(not c['plain_bad'] for c in cs)
    res['detected'] = bool(cs) and all(c['detected'] for c in cs)
    print('비활성 버튼이 있는 기준 종형', len(cs), '| 변이 없을 때 zero_disabled_bad 없음:', '예' if res['plain_ok'] else '아니오',
          '| 비활성 버튼 클릭 감지:', '예' if res['detected'] else '아니오')
    return res


# ---------------- rows: 회사 이름표의 행 수 ----------------
def rows_metrics(d):
    W, H = d['W'], d['H']
    on = lambda n: 0 <= n['sx'] <= W and 0 <= n['sy'] <= H
    lab = [l for l in d['labels'] if l.get('type') == 'l1']
    got = {l.get('for') for l in lab}
    l1 = [n for n in d['l1'] if n.get('keep', True)]
    two = sum(1 for l in lab if ' | ' in l['text'])
    return {'labels': len(lab), 'two': two, 'one': len(lab) - two,
            'missing_onscreen': sum(1 for n in l1 if on(n) and n['id'] not in got)}


async def run_rows(html, sizes, conc=4):
    url = Path(html).resolve().as_uri() + '#t=graph'
    res, summary = {}, {}
    async with async_playwright() as p:
        br = await p.chromium.launch()
        for sz in sizes:
            w, _, _ = parse_size(sz)
            states = [s for s in STATES if w > 1260 or not s[0].startswith('zone_')]
            ctx = await new_ctx(br, sz)
            pg = await open_page(ctx, url)
            bases = await pg.evaluate("() => Object.keys(App.S['기준별'])")
            await pg.close()
            sem = asyncio.Semaphore(conc)

            async def one(b, sn, sels):
                async with sem:
                    pg = None
                    try:
                        pg = await open_page(ctx, url, b)
                        for s in sels:
                            await pg.evaluate("(s) => document.querySelector(s).click()", s)
                            await pg.wait_for_timeout(150)
                            await gc.wait_tensor(pg)
                        res[f'{sz}|{b}|{sn}'] = rows_metrics(await pg.evaluate("() => App.graphDebugState()"))
                    except Exception as e:  # 시간 초과 등은 상태 오류로 남긴다
                        res[f'{sz}|{b}|{sn}'] = {'error': str(e)[:200]}
                    finally:
                        if pg:
                            await pg.close()
            await asyncio.gather(*[one(b, sn, sels) for b, (sn, sels) in itertools.product(bases, states)])
            await ctx.close()
            vs = [v for k, v in res.items() if k.startswith(sz + '|')]
            ok = [v for v in vs if 'error' not in v]
            s = {k: sum(v[k] for v in ok) for k in ('labels', 'two', 'one', 'missing_onscreen')}
            s.update(states=len(ok), errors=len(vs) - len(ok), bases=len(bases))
            summary[sz] = s
            print(sz, f"상태 {s['states']}(오류 {s['errors']}) 회사 이름표 {s['labels']} 두 행 {s['two']} 한 행 {s['one']}"
                  f" 화면 안 누락 {s['missing_onscreen']}", flush=True)
        await br.close()
    return {'summary': summary, 'states': res}


if __name__ == '__main__':
    mode, a = sys.argv[1], sys.argv[2:]
    opt = {'--html': None, '--out': None, '--vids': 'HANWHALIFE_2597_3c2dbb',
           '--sizes': '1920x1080,1366x768' if mode == 'variant' else '1920x1080,1600x900,1366x768,1280x800'}
    for i, x in enumerate(a):
        if x in opt:
            opt[x] = a[i + 1]
    if not opt['--html'] or mode not in ('variant', 'filter', 'rows'):
        sys.exit(__doc__)
    sizes = opt['--sizes'].split(',')
    if mode == 'variant':
        out = asyncio.run(run_variant(opt['--html'], sizes, [v for v in opt['--vids'].split(',') if v]))
    elif mode == 'filter':
        out = asyncio.run(run_filter(opt['--html']))
    else:
        out = asyncio.run(run_rows(opt['--html'], sizes))
    if opt['--out']:
        Path(opt['--out']).write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding='utf-8')
        print('->', opt['--out'])
```

- `variant`의 "급부와 연결되지 않은 표준담보"는 표시된 표준담보 노드 가운데 표시된 급부 노드와 잇는 엣지가 하나도 없는 것, "엣지가 하나도 없는 표준담보"는 어떤 엣지(포함, 매핑, 담보 관계 등)도 없는 것입니다. 교차 수, 노드 겹침, 이름표 겹침, 최소 글자 크기는 `graph_check.py`의 `alt_layout`, `badge_sum`과 `badge_ok`는 `vt_check`의 값입니다.
- `filter`의 변이는 화면 원본을 고치지 않고 페이지 안에서만 적용합니다. 문서에 캡처 단계 클릭 리스너를 등록해, 클릭된 요소가 비활성 필터 버튼(`[data-gr-filter^="f:"][aria-disabled="true"]`) 안이면 그 버튼에 `aria-pressed="true"`를 붙입니다. 마우스 클릭이든 DOM `click()`이든 클릭 이벤트가 발생하면 리스너가 실행되므로, 점검 도구가 비활성 버튼을 클릭하기만 하면 감지됩니다.
- `rows`의 "두 행"은 `graphDebugState().labels` 가운데 `type`이 `l1`이고 `text`에 행 구분자 `' | '`가 있는 이름표(회사 이름과, 종형명과 보유 건수의 두 행), "한 행"은 나머지입니다. "화면 안 누락"은 중심이 캔버스 안이고 흐려지지 않은(`keep`) 회사 노드 가운데 `l1` 이름표가 없는 것입니다(요청 48 `check48.py`와 같은 정의).

### 6-3. 실행 예

```bash
export PYTHONPATH=src
C=<임시 폴더>/check53.py
# 1번: 8개사(브랜치, main 코드), 넓힌 범위(고치기 전, 고친 뒤)
python $C variant --html site/proto/console4.html --out out/v_br8.json
python $C variant --html out/main8.html --out out/v_main8.json
python $C variant --html out/console4_wide_before.html --out out/v_wide_before.json
python $C variant --html out/console4_wide.html --out out/v_wide.json
# 2번: 고친 뒤 브랜치의 점검 도구로 8개사 빌드
python $C filter --html site/proto/console4.html --out out/f_br8.json
# 4번: 3개사(main 코드, 고치기 전, 고친 뒤). 네 해상도라 시간이 걸립니다
python $C rows --html out/console4_3_main.html --out out/r_main3.json
python $C rows --html out/console4_3_before.html --out out/r_before3.json
python $C rows --html out/console4_3.html --out out/r_br3.json
# 5번: 요청 48 의 check48.py
python <임시 폴더>/check48.py labels out/pr23_before8.html out/lab1024_before8.json --sizes 1024x768
python <임시 폴더>/check48.py labels site/proto/console4.html out/lab1024_br8.json --sizes 1024x768
python <임시 폴더>/check48.py agg 고치기전=out/lab1024_before8.json 고친뒤=out/lab1024_br8.json
```

### 6-4. 지금 값 (Claude 쪽 서버에서 측정한 참고값)

빌드 이름: main8 = `origin/main`의 8개사 배포 화면, pr8 = PR 23을 머지한 8개사 빌드, main3 = main 코드 3개사 빌드, pr3 = PR 23의 3개사 빌드, mainwide와 prwide = main 코드와 PR 23의 넓힌 범위 빌드(대분류 14, 급부유형 10).

| 모드 | 값이 있는 곳 |
| --- | --- |
| `check53.py variant`(main8, pr8, mainwide, prwide. 1920x1080, 1366x768) | 2절 1번의 표 |
| `check53.py filter`(main 쪽 도구 + main8, PR 쪽 도구 + pr8) | 2절 2번의 표 |
| `check53.py rows`(main3, pr3. 네 해상도) | 2절 4번의 표 |
| `check48.py labels --sizes 1024x768`(main8, pr8) | 2절 5번의 표 |

- `variant`의 기본 기준 종형(`EPOST_P500130_099c2b`): 8개사 빌드는 main8과 pr8 모두 특약 22, 급부 49, 표준담보 25, 매핑 엣지 44, 넓힌 범위 빌드는 mainwide와 prwide 모두 특약 22, 급부 49, 표준담보 30, 매핑 엣지 49입니다. 네 빌드 모두 급부와 연결되지 않은 표준담보 0, 노드 겹침 0, 이름표 겹침 0, `badge_sum` 0이고, 교차는 mainwide 1366x768만 2이고 나머지는 0입니다.
- `graph_check.py`(PR 23의 도구, 기준 종형 전부, `--max-bases` 없이): pr8 1,944상태 실패 0, prwide 2,052상태 실패 9(2절 3번의 목록).
- `check53.py filter`의 출력 예(PR 23의 도구 + pr8):

  ```
  {'base': 'EPOST_P500132_e9ef50', 'disabled': ['win'], 'plain_bad': [], 'mut_bad': [], 'mut_clicks': 0, 'detected': False}
  {'base': 'EPOST_P400085_e0a7cd', 'disabled': ['lose'], 'plain_bad': [], 'mut_bad': [], 'mut_clicks': 0, 'detected': False}
  비활성 버튼이 있는 기준 종형 2 | 변이 없을 때 zero_disabled_bad 없음: 예 | 비활성 버튼 클릭 감지: 아니오
  ```

  `origin/main`의 도구 + main8에서는 `mut_bad`가 `['win']`, `['lose']`, `mut_clicks`가 1이고 "비활성 버튼 클릭 감지: 예"가 나옵니다. `mut_clicks`는 변이 리스너가 비활성 버튼의 클릭을 받은 횟수입니다.

### 6-5. 확인 명령

1. `python proto_src/console4/build.py`로 재빌드하고 결과를 커밋합니다. 다시 빌드해도 `git status`가 깨끗해야 합니다.
2. `python proto_src/console4/graph_check.py --html site/proto/console4.html --out out/gc8.json`(8개사): 실패 0. 필수 1번에서 교차가 80을 넘으면 `variant|HANWHALIFE_2597_3c2dbb:crossings>80` 한 건만 남고, 그 사실과 측정값을 PR 글에 적습니다.
3. `python proto_src/console4/graph_check.py --html out/console4_wide.html --out out/gc_wide.json`(넓힌 범위, `--max-bases` 없이): 3번을 했으면 실패 0. 상태 수와 실패 항목을 기록에 적습니다. `--html out/console4_3.html --out out/gc3.json`(3개사)도 실행해 상태 수와 실패 항목을 적습니다.
4. 6-3절의 `check53.py`와 `check48.py`로 고친 뒤 값을 측정해 3절 기준과 비교합니다. 8개사 `check48.py labels`(일곱 조건, 기준 종형 전부)가 1절의 값보다 나빠지지 않았는지 봅니다.
5. `python proto_src/console4/shoot.py <폴더>`: 기본 해상도 다섯에서 가로 오버플로 0px, 콘솔 오류 0, 외부 요청 0, 잘린 패널 0.
6. `python proto_src/console4/terms_check.py --built`: 0건.
7. `python -m pytest -q`: 실패 0. 통과 수를 기록에 적습니다.
8. 관계 그래프 밖 5개 탭은 1920x1080과 1366x768에서 `origin/main`과 같아야 합니다.
