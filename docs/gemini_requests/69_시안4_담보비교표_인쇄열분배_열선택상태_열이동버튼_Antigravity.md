# 요청 69. 담보 비교표 후속 보완: 인쇄 열 분배, 열 선택 상태, 열 이동 버튼 (Antigravity 개발 에이전트용)

**요약**: 담보 비교표의 회사 열과 인쇄를 고친 PR 39번(요청 67번)이 머지됐고, 검수에서 후속으로 남긴 세 가지를 고칩니다. 세 가지 모두 요청 67번의 참고 수정안에서 온 것이라 PR 39번의 결함은 아닙니다. (1) 인쇄할 때 회사 수가 4의 배수가 아니면 마지막 표에 타사가 1~2곳만 남으므로, 표 수는 그대로 두고 표마다 열 수를 고르게 나눕니다. (2) 회사별 선택으로 회사를 모두 켠 뒤 상단의 비교 타사 범위를 넓히면 일부 열만 표시되고 눌린 버튼이 없으므로, 모두 켠 상태를 "전체"와 같게 다룹니다. (3) "이전 회사 열"과 "다음 회사 열" 버튼이 열 경계와 맞지 않게 이동하므로, 고정 열의 오른쪽 끝에 타사 열의 경계를 맞춰 넘깁니다. 새 화면 문구는 없습니다. 새 브랜치에서 고칩니다.

- 측정은 Claude 쪽 서버에서 Playwright(Chromium)로 했습니다. 점검 스크립트 `check69.py`의 전문은 부록 B에 있습니다. 요청 67번의 `check67.py`에 새 항목을 더한 것이라 `check67.py`는 따로 실행하지 않아도 됩니다.
- Claude 쪽에서 참고 수정안을 만들어 기본 빌드와 20개 기관 빌드에서 끝내는 기준을 모두 통과하는 것을 확인했습니다. diff 는 부록 A에 있습니다(화면 소스는 `tab4.src.js` 하나, 추가 47행, 삭제 9행). 그대로 옮겨도 되고 더 나은 방법을 써도 됩니다.
- 코드 위치는 함수 이름과 코드 문구로 적습니다. 행 번호는 PR 39번이 머지된 커밋 `b93baa3` 기준의 참고용이고, 어긋나면 함수 이름과 코드 문구로 찾습니다.
- 회사 목록(`src/postlife/config.py`의 `SCREEN_ORGS`)은 이 요청의 머지를 기다리지 않고 Claude가 20개 기관으로 바꿉니다. 작업을 시작할 때 `main`의 커밋된 화면은 8개사일 수도 20개 기관일 수도 있습니다. 두 경우 모두 이 문서대로 진행합니다(1절).

## 사람이 할 일

Antigravity 앱 세션에 이 지시를 넣습니다.

> `git fetch origin` 뒤 `git switch -c antigravity/cover-table-followup origin/main` 으로 브랜치를 만들고 `docs/gemini_requests/69_시안4_담보비교표_인쇄열분배_열선택상태_열이동버튼_Antigravity.md` 를 읽어 0절의 시작 조건을 확인한 다음 2절(인쇄 열 분배, 열 선택 상태, 열 이동 버튼)을 고치고 `main` 으로 가는 PR 을 연다. 확인은 고치기 전 빌드(코드를 고치기 전에 만든다), 재조립(`gen_cover.py --assemble`), 재빌드, 20개 기관 빌드(커밋된 화면이 이미 20개 기관이면 생략), `check69.py`(고치기 전 빌드에 `--is-before`, 고친 빌드에 `--before`), 용어 검사(`terms_check.py --built`), `git diff` 와 `git status` 까지만 하고 `pytest` 전체, `proto_src/console4/shoot.py` 전체, `graph_check.py` 전체, 가이드 그림 캡처, 회사 목록(`config.SCREEN_ORGS`) 변경, 화면 자료 재생성은 하지 않는다(Claude 가 검수에서 한다). 끝나는 대로 바로 푸시하고 기록은 짧게 적는다. 한도가 다하면 거기까지 푸시하고 기록한다.

---

## 0. 출발 브랜치와 시작 조건

1. `git fetch origin` 뒤 `origin/main`에서 브랜치 `antigravity/cover-table-followup`을 만듭니다.
2. 시작 조건: 요청 67번의 화면 코드가 `main`에 있고, 이번에 고칠 코드가 아직 고쳐지지 않았어야 합니다. 아래 네 명령의 출력이 차례로 `2`, `1`, `1`, `1`인지 확인합니다(2026-12-29에 `origin/main`에서 실행해 확인한 값입니다). 다르면 작업을 시작하지 않고 그 사실을 사용자에게 알립니다.

   ```bash
   git show origin/main:proto_src/console4/tab4.src.js | grep -cF "cv-col-mode"
   git show origin/main:proto_src/console4/tab4.src.js | grep -cF "parts.push(cs.idxs.slice(i, i + PRINT_ORGS));"
   git show origin/main:proto_src/console4/tab4.src.js | grep -cF "if (next.length) { colMode = 'pick'; colPick = next; }"
   git show origin/main:proto_src/console4/tab4.src.js | grep -cF "const stepX = innerWidth <= 640 ? 200 : 440;"
   ```

   화면에 표시하는 회사 수와 자료 시각은 시작 조건이 아닙니다. 다음 명령으로 커밋된 화면의 기관 수(우체국 포함)를 확인해, `20`이면 5절의 20개 기관 빌드를 생략해도 됩니다.

   ```bash
   python -c "import json; print(len(json.load(open('proto_src/console4/d.json', encoding='utf-8'))['orgs']))"
   ```

3. 고치기 전 빌드는 **코드를 고치기 전에** 만들어 둡니다(5-3절). 20개 기관 빌드는 그 시점의 화면 코드를 복사해 만들므로, 코드를 고친 뒤에 만들면 고치기 전 빌드가 되지 않습니다.
4. `main`에 직접 푸시하지 않습니다. 끝나면 `main`으로 가는 PR을 엽니다.
5. 작업 중에 `origin/main`이 바뀌면 리베이스가 아니라 머지로 받습니다. Claude가 그사이 회사 목록을 바꾸거나 화면 자료를 재생성할 수 있습니다. `docs/antigravity_log.md`가 충돌하면 두 절을 모두 남기고, 화면 자료(`proto_src/console4/*.json`, `tab3.js`의 자료 행, `proto_src/graph/graph.json`)는 `origin/main`의 것을 그대로 받고, `tab4.js`는 `python proto_src/console4/gen_cover.py --assemble`로 재조립하고, `site/proto/console4.html`은 손으로 합치지 않고 `python proto_src/console4/build.py`로 재빌드합니다. 화면 자료가 바뀌었으면 고치기 전 빌드도 새 자료로 다시 만듭니다(5-3절의 마지막 명령).
6. 한도가 다하면 그때까지 고친 것을 커밋해 푸시하고, PR 글과 `docs/antigravity_log.md`에 어디까지 했는지 적습니다.

## 1. 배경

- **회사 수**: 화면을 20개 기관(우체국, 생명보험 10곳, 손해보험 9곳)으로 바꾸는 중입니다. 이 문서를 쓸 때 커밋된 화면(자료 시각 2026-12-27 09:18)은 8개사입니다. 확인 대상은 (가) 커밋되는 기본 빌드와 (나) `--orgs all`로 `out/`에 만든 20개 기관 빌드이고, 기본 빌드가 이미 20개 기관이면 (나)는 생략해도 됩니다.
- **자료 값에 의존하지 않기**: 화면 자료는 작업 중에도 재생성될 수 있고 건수가 바뀝니다. 회사 이름, 회사 수, 담보 수, 열 너비를 화면 코드에 고정하지 않습니다. 점검 스크립트도 필요한 값을 화면 자료와 화면에서 읽어 계산합니다.
- **지금 문제**(2026-12-29에 측정. 자료가 바뀌면 달라질 수 있는 값입니다):
  1. 인쇄: 표시한 타사를 앞에서부터 4곳씩 자릅니다. 20개 기관 빌드에서 손해보험사 9곳은 4, 4, 1로, 생명보험사 10곳은 4, 4, 2로 나뉘고, 회사별 선택 5곳은 4, 1, 13곳은 4, 4, 4, 1로 나뉩니다.
  2. 열 선택 상태: 회사별 선택으로 선택할 수 있는 회사를 모두 켜면 "전체"가 눌린 상태로 보이지만 내부 상태(`colMode`)는 회사별 선택(`pick`)으로 남습니다. 상단을 생명보험사로 좁혀 모두 켠 뒤 상단을 전체로 넓히면 20개 기관 빌드는 19곳 가운데 10곳, 8개사 빌드는 7곳 가운데 4곳만 표시되고 눌린 버튼이 없습니다.
  3. 열 이동 버튼: 한 번에 440px(폭 640px 이하는 200px)씩 이동합니다. 20개 기관 빌드에서 처음 여는 기준 종형의 전체 열을 처음부터 끝까지 넘기면 1366x768에서 고정 열의 오른쪽 끝과 가장 가까운 열 경계의 차이가 12~132px 이고, 타사 19열 가운데 8열은 클릭으로 멈춘 어느 위치에서도 잘림 없이 보이지 않습니다(1280x600은 13열). PR 39번의 글에서도 열 경계에 맞추자는 의견이 있었습니다.
- **화면 높이 규칙**: 폭 1280px 이상에서는 화면 높이(`100dvh`)에 맞춘 고정 레이아웃이고, 높이가 낮거나 터치 기기이면 페이지를 스크롤합니다. 이번 수정은 레이아웃을 바꾸지 않으므로 이 규칙에 영향이 없어야 합니다(점검 항목 V1).

## 2. 고칠 것

위치는 모두 담보 비교 탭 → 상세 표 보기 → 담보 비교표(`#cover-table`)이고, 고칠 파일은 `proto_src/console4/tab4.src.js`입니다.

### 2-1. 인쇄할 때 회사 열을 고르게 나누기

| 동작 | 고치기 전 | 고친 뒤 |
| --- | --- | --- |
| A1 표 수 | 표시한 타사 수를 4로 나눠 올림한 수 | 그대로 |
| A2 표마다 타사 열 수 | 앞에서부터 4곳씩. 마지막 표에 나머지 | 표마다 4곳 이하이고 표 사이의 차이가 1 이하. 많은 표를 앞에 둠 |
| A3 순서와 비교 결과 열 | 자료의 열 순서, 비교 결과 열은 마지막 표에만 | 그대로 |
| A4 안내 | 표가 둘 이상이면 표마다 "회사 열 1/3: 회사 이름들", 열을 줄였으면 화면의 안내도 인쇄 | 그대로(이름은 그 표에 들어간 회사와 같아야 함) |

나눈 결과의 예: 5곳은 3, 2. 7곳은 4, 3. 9곳은 3, 3, 3. 10곳은 4, 3, 3. 19곳은 4, 4, 4, 4, 3.

- **코드 위치**: `printClone`(2489행)의 `for (let i = 0; i < Math.max(1, cs.idxs.length); i += PRINT_ORGS) parts.push(...)`. 타사가 0곳일 때도 표 하나가 나와야 합니다.
- 많은 표를 앞에 두는 것은 마지막 표에 비교 결과 열이 함께 들어가기 때문입니다.

### 2-2. 회사를 모두 켠 상태를 "전체"와 같게 다루기

| 동작 | 고치기 전 | 고친 뒤 |
| --- | --- | --- |
| B1 회사별 선택으로 모두 켬 | "전체"가 눌린 상태로 보이지만 내부 상태는 회사별 선택 | "전체"를 클릭한 것과 같은 상태 |
| B2 그 뒤 비교 타사 범위를 넓힘 | 전에 켠 회사만 표시되고 눌린 버튼이 없음 | 새 범위의 전체 열이 표시되고 "전체"만 눌린 상태이며 열을 줄였다는 안내가 없음 |
| B3 일부만 켠 선택 | 창을 다시 열거나 범위, 기준 종형을 바꿔도 유지 | 그대로 |

- B2의 "범위를 넓힘"에는 상단의 비교 타사를 업권이나 직접 선택에서 전체로 바꾸는 것과, 비교 상대가 적은 기준 종형(예: 상해보험 기준 종형)에서 많은 기준 종형으로 바꾸는 것이 모두 들어갑니다.
- **B3에서 주의할 것**: "전체"로 바꾸는 시점은 사용자가 회사별 선택의 버튼을 클릭해 모두 켰을 때뿐입니다. 3곳만 켠 뒤 상단에서 비교 타사를 그 3곳으로 좁히면 화면에는 "전체"가 눌린 상태로 보이지만, 다시 넓히면 켜 둔 3곳이 나와야 합니다(지금 동작 그대로). 그래서 화면을 그릴 때(`colState`)가 아니라 클릭을 처리할 때 바꿉니다.
- 그 밖의 선택 유지 규칙(요청 67번 2-1절)은 바꾸지 않습니다. 유지한 회사가 새 범위에 하나도 없으면 비교 요약지 타사, 마지막 남은 회사는 끌 수 없음, 비교 타사가 2곳 이하이면 열 선택을 표시하지 않음, 새로고침하면 처음 선택.
- **코드 위치**: 문서 전체의 클릭 처리에서 `act === 'cv-col-org'`를 다루는 곳(2922행)의 `if (next.length) { colMode = 'pick'; colPick = next; }`.

### 2-3. "이전 회사 열"과 "다음 회사 열" 버튼

| 동작 | 고치기 전 | 고친 뒤 |
| --- | --- | --- |
| C1 멈추는 위치 | 440px(폭 640px 이하는 200px)씩 이동 | 고정 열의 오른쪽 끝에 타사 열의 경계가 오는 위치(차이 2px 이내). 처음과 끝 위치는 예외 |
| C2 다음 | (위와 같음) | 지금 잘림 없이 보이는 열 수만큼(1열 이상) 넘김. 다음에 볼 열을 지나치지 않음 |
| C3 이전 | (위와 같음) | 바로 앞의 열까지 잘림 없이 보이게 되돌림. 한 번에 지금 보이는 열 수를 넘지 않고 1열 이상 |
| C4 처음과 끝 | 처음에서는 이전, 끝에서는 다음 버튼이 비활성 | 그대로 |
| C5 우체국 열을 고정하지 않는 화면 | (위와 같음) | 같은 규칙. 고정 열은 담보 열뿐이고 우체국 열도 넘기는 열에 들어감 |
| C6 어긋난 위치 | (위와 같음) | 손으로 스크롤해 경계가 어긋난 위치에서 클릭해도 경계에 맞춤 |
| C7 연달아 클릭 | (위와 같음) | 부드러운 이동이 끝나기 전에 한 번 더 클릭하면 두 번 넘긴 위치로 감 |

- **고정 열**: 폭 1280px 이상이고 터치 기기가 아니면 담보 열과 우체국 열, 그 밖에는 담보 열입니다. 오른쪽의 비교 결과 열은 폭 640px 이하에서 고정이 풀립니다. 화면 폭으로 나누지 말고 셀의 실제 고정 여부(`getComputedStyle(셀).position`)를 읽으면 CSS의 조건과 어긋나지 않습니다.
- **열 너비**: 회사마다 열 너비가 달라 이전으로 되돌릴 때 같은 열 수를 넘기면 바로 앞의 열이 비교 결과 열에 가려질 수 있습니다. C3은 그래서 "보이는 열 수 이하"로 정했습니다.
- **코드 위치**: 클릭 처리의 `act === 'cv-scroll-l' || act === 'cv-scroll-r'`(2893행 부근, `const stepX = innerWidth <= 640 ? 200 : 440;`). 버튼의 비활성과 고정 머리 행은 `syncCoverTwScroll`(2503행)이 스크롤할 때마다 맞추므로 고치지 않아도 됩니다.
- **구현에서 걸리기 쉬운 곳**(참고 수정안을 만들며 확인): 폭 640px 이하에서는 끝까지 1~2px 남은 위치에서 `has-more-r` 클래스가 바뀔 때 표의 너비도 2px 바뀝니다(전부터 있던 동작). 그 위치에 멈추면 "다음" 버튼이 활성과 비활성을 오갑니다. 참고 수정안은 다음으로 넘겨 끝까지 8px 미만이 남으면 끝으로 맞춥니다.

### 2-4. 점검 스크립트가 찾는 속성

지금 있는 속성을 그대로 둡니다. `check69.py`가 이 속성으로 화면을 조작합니다.

| 선택자 | 뜻 |
| --- | --- |
| `[data-act="cv-scroll-l"]`, `[data-act="cv-scroll-r"]`, `#cv-tw-bar` | 이전 회사 열, 다음 회사 열 버튼과 그 영역 |
| `[data-act="cv-col-mode"]`, `[data-act="cv-col-open"]`, `[data-act="cv-col-org"]`와 `data-v`, `aria-pressed`, `.cv-cols-note` | 표시할 회사 열 선택과 안내 |
| `#cover-tbl`, `#cover-tw`, `#cover-hd`, `th.cv-n`, `th.cv-c.k열번호`, `.cv-vd` | 담보 비교표와 고정 머리 행 |
| `#print-root`의 `table.cv-t`, `.cv-pt-h`, `.cv-cols-note` | 인쇄에서 나눈 표, 표마다 적는 회사 열 안내, 열을 줄였을 때의 안내 |

### 2-5. 고치지 않는 화면

담보 비교표의 글과 디자인(열, 셀, 버튼 이름, 안내 문장), 비교 결과와 집계, 표 복사의 내용, 비교 타사 선택 팝업, 상세 표 보기 창의 나머지 표, 다른 탭과 다른 패널의 인쇄.

### 2-6. 끝내는 기준

1~5는 Antigravity가 확인해 PR 글에 적고, 6은 Claude가 검수에서 합니다. 명령은 5-3절에 있습니다. 기본 빌드와 20개 기관 빌드 모두에서 통과해야 합니다(기본 빌드가 이미 20개 기관이면 기본 빌드만).

1. 고친 빌드에 `check69.py --before`: 마지막 행이 `실패 0`, 종료 코드 0. 이번에 더한 항목은 다음과 같습니다.

   | 항목 | 동작 | 끝내는 기준 |
   | --- | --- | --- |
   | P3 | A1~A4 | 열 선택(비교 요약지 타사, 전체, 생명보험사, 손해보험사, 회사별 선택 여러 가지)마다 인쇄의 표 수가 타사 수를 4로 나눠 올림한 수이고, 표마다 타사 열이 4곳 이하, 표 사이의 차이가 1 이하, 많은 표가 앞이다. 표시한 타사가 열 순서대로 한 번씩 모두 있고 비교 결과 열은 마지막 표에만 있다. 표마다 안내의 번호와 회사 이름이 맞고, 열을 줄였을 때의 안내가 화면과 같다 |
   | T9 | B1~B3 | 업권, 직접 선택 3곳, 비교 상대가 적은 기준 종형에서 회사를 모두 켠 뒤 범위를 넓히면 전체 열이 표시되고 눌린 버튼이 전체 하나이며 안내가 없다. 일부만 켠 선택은 범위 변경, 창 다시 열기, 기준 종형 변경에서 유지되고, 범위를 좁혀 "전체"로 보였다가 넓혀도 유지된다. 마지막 남은 회사는 끌 수 없고, 비교 타사가 2곳이면 열 선택이 없다 |
   | T10 | C1~C7 | 아홉 해상도에서 처음부터 끝까지, 끝에서 처음까지 한 번씩 클릭할 때마다 고정 열의 끝과 열 경계의 차이가 2px 이내이고(처음과 끝 위치 제외), 넘긴 열 수가 C2와 C3에 맞고, 지나치는 타사 열이 없고, 버튼의 비활성이 위치와 맞고, 고정 머리 행이 어긋나지 않는다. 어긋난 위치에서의 클릭과 애니메이션을 켠 상태의 연속 클릭도 본다 |

   요청 67번에서 온 항목(T1~T8, P1, P2, S1, S2, V1, R1, R2, K)은 회귀 확인입니다. 기준은 요청 67번 2-7절과 같고, R2에 담보 비교표 전체의 글(비교 요약지 타사, 전체)을 고치기 전 빌드와 비교하는 확인을 더했습니다. 아홉 해상도: 1920x1080, 1600x900, 1366x768, 1280x720, 낮은 높이 1280x600과 1366x650, 터치 1280x680, 1180x820, 380x780.

   2절의 동작은 스크립트가 보므로 따로 직접 확인할 항목은 없습니다. 다만 타사가 0곳일 때 인쇄에 표 하나가 나오는지(2-1절)는 스크립트가 보지 않아 Claude가 검수에서 확인합니다.
2. 고치기 전 빌드에 `check69.py --is-before`: `고치기 전 빌드의 기대와 다른 항목: 없음`, 종료 코드 0(T9, T10, P3만 실패. 점검이 고치기 전 문제를 잡는지 보는 확인입니다).
3. `python proto_src/console4/terms_check.py --built`의 출력이 `원본 검사: console4 0건, graph 0건, 빌드 HTML 0건`입니다.
4. 고친 내용을 커밋한 뒤 재조립하고 재빌드해도 `git status`에 변경이 없습니다.
5. `git diff origin/main --stat`에 4절의 수정 가능 파일만 있고, 기록(6절)과 PR 글을 적었습니다.
6. (Claude 검수) `check69.py` 재실행(`--all-bases` 포함), 재조립과 재빌드 결과의 바이트 비교, `pytest` 전체, `proto_src/console4/shoot.py`, `graph_check.py`, 실제 인쇄 미리보기 확인.

## 3. 알림 (고치지 않아도 됩니다)

의견이 있으면 PR 글의 "알림에 대한 의견"에 적습니다. 코드에 넣으려면 먼저 PR 글에 제안으로 적습니다(사용자와 정합니다).

1. **전체 열을 인쇄하기 전의 쪽수 안내**: 전체 열로 인쇄하면 쪽수가 많은데 미리 알리는 안내가 없습니다. 이번 범위가 아닙니다.
2. **가입금액 기준 보장금액 표**: 같은 창의 아래쪽 표는 열 선택과 연동하지 않고 비교 타사를 모두 열로 표시합니다. 이번 범위가 아닙니다.
3. **적재하지 않은 급부가 있는 셀의 표시**: 자료 쪽 작업이 `main`에 올라온 뒤 따로 요청합니다. 이번에 셀의 표시를 바꾸지 않습니다.
4. **끝 위치의 열 경계**: 끝까지 넘기면 스크롤할 폭이 남지 않아 왼쪽 경계가 맞지 않을 수 있습니다. 이때는 마지막 타사 열이 잘림 없이 보이는 것이 기준입니다. 표 오른쪽에 빈 여백을 더해 맞추지 않습니다.
5. **폭 380px 화면의 열 너비**: 고정한 담보 열을 빼면 204px 가 보이는데 타사 열의 폭은 256~348px 라(20개 기관 빌드), 열 경계에 맞춰도 열의 오른쪽 일부는 손으로 스크롤해야 보입니다. 이번에는 "보이는 열이 없으면 1열씩 넘긴다"로 두고 열 너비는 바꾸지 않습니다.
6. **클릭 수**: 20개 기관 빌드의 전체 열을 끝까지 넘기는 클릭 수는 참고 수정안에서 1920x1080은 12번에서 6번으로 줄고, 1366x768은 13번에서 17번으로 늘어납니다. 1366x768에서는 고정 열 사이의 폭이 580px 라 두 열이 다 들어가지 않는 위치가 많습니다.
7. **폭 640px 이하의 표 너비**: 2-3절에 적은 대로 끝 위치 근처에서 표의 너비가 2px 바뀝니다. 참고 수정안은 CSS를 고치지 않고 버튼이 그 위치에 멈추지 않게만 했습니다.

## 4. 고치지 않을 것, 수정할 수 있는 파일과 금지 파일

- **고치지 않을 것**: 2-5절의 화면, 기존 문구 키의 글, 자료의 문장과 비교 결과, 3절의 알림 항목. 색과 화면 글자 크기를 새로 정하지 않고 기존 CSS 변수를 씁니다. 새 화면 문구는 필요하지 않습니다. 꼭 필요하면 `docs/proposals/용어_대조표.md`의 용어를 따르고 PR 글에 이유를 적습니다.
- **수정 가능**: `proto_src/console4/tab4.src.js`, `tab4.css`, `core.js`(새 문구가 꼭 필요할 때만), 재조립 결과 `proto_src/console4/tab4.js`(`gen_cover.py --assemble`로만), 빌드 산출물 `site/proto/console4.html`(`build.py`로만), 기록 `docs/antigravity_log.md`. 참고 수정안은 `tab4.css`와 `core.js`를 고치지 않았습니다.
- **수정 금지**:
  - `tab1`, `tab2`, `tab3`, `tab5`, `tab6`의 js 와 css, `style.css`, `tpl.html`
  - `src/` 전부(회사 목록 `config.SCREEN_ORGS` 포함), `scripts/`, `tests/`, `data/`
  - 화면 자료: `proto_src/console4/*.json`, `tab3.js`의 자료 행, `proto_src/graph/graph.json`
  - 규약과 점검 도구: `proto_src/console4/API.md`(Claude가 머지 때 고칩니다), `terms_check.py`, `graph_check.py`, `shoot.py`, `build.py`, `gen_cover.py`, `proto_src/graph/`의 파일
  - 덱과 작품설명서: `proto_src/deck/`, `proto_src/form/`, `site/deck/`
  - 가이드: `docs/실무활용_가이드.md`, `docs/guide_assets/`, `site/guide/`
  - `docs/`(기록 파일 제외)와 `site/`의 다른 파일
- 고치기 전 빌드, 20개 기관 빌드, 점검 스크립트, 측정 결과는 `out/`(git 제외)에 두고 커밋하지 않습니다.
- **다른 요청과의 관계**: 관계 그래프 요청(68번)과는 이 요청이 고치는 화면 소스(`tab4.src.js`)가 겹치지 않습니다. 빌드 산출물과 기록 파일은 겹치므로 뒤에 머지하는 쪽이 0절 5번대로 재빌드합니다.

## 5. 확인 방법

명령은 bash 기준입니다. PowerShell에서는 `export PYTHONPATH=src` 대신 `$env:PYTHONPATH='src'`, `mkdir -p <폴더>` 대신 `New-Item -ItemType Directory -Force <폴더>`, `rm -rf <폴더>` 대신 `Remove-Item -Recurse -Force <폴더>`(폴더가 없으면 생략), `cp -r <원본> <대상>` 대신 `Copy-Item -Recurse <원본> <대상>`, `grep -cF "<글>"` 대신 `Select-String -SimpleMatch "<글>" | Measure-Object`의 `Count`를 씁니다. `A && B`는 Windows PowerShell 5.1에서 구문 오류이므로 두 명령을 한 행씩 따로 실행합니다. 아래 명령 블록에서도 `&&`가 있는 행은 나눠 실행합니다.

### 5-1. 재조립과 빌드

```bash
export PYTHONPATH=src
python proto_src/console4/gen_cover.py --assemble   # tab4.src.js 를 고쳤으면 먼저 tab4.js 를 재조립한다
python proto_src/console4/build.py                  # 커밋되는 기본 빌드 site/proto/console4.html
```

- `tab4.src.js`를 고치고 재조립을 빠뜨리면 빌드가 "tab4.js 가 cover.json 과 tab4.src.js 를 합친 것과 다르다"로 멈춥니다.
- `gen_cover.py`는 반드시 `--assemble`을 붙이고, `scripts/export_app_data.py`는 반드시 `--out`으로 `out/` 아래를 줍니다. 붙이지 않으면 커밋되는 화면 자료를 다시 만들려고 합니다.

### 5-2. 스크립트 준비

- 부록 B의 전문을 `out/check69.py`로 저장합니다. Playwright(Chromium)를 쓰고, 인쇄 PDF의 글자를 읽는 데 `pdfplumber`나 `pdftotext` 가운데 하나가 필요합니다. 둘 다 없으면 P2가 실패로 나오므로 `python -m pip install pdfplumber`로 설치합니다.
- 항목마다 `항목: 실패 N` 한 행을 출력하고 실패가 있으면 아래에 6건까지 적습니다. 그 뒤에 측정값, `항목별 실패:` 행, 마지막 행 `실패 N`이 나옵니다. 실패가 있으면 종료 코드 1, 두 빌드의 화면 자료가 다르면 종료 코드 2입니다.
- 전체 실행은 한 번에 7~11분이 걸렸습니다(Claude 쪽 서버에서 두 개씩 함께 실행한 값). 고치는 동안에는 새 항목과 해상도를 줄여 확인하고, 마지막에 전체를 실행합니다.

  ```bash
  python out/check69.py --html site/proto/console4.html --only P3,T9                                       # 인쇄 열 분배, 열 선택 상태
  python out/check69.py --html site/proto/console4.html --only T10 --sizes 1366x768,1180x820t,380x780t     # 열 이동 버튼
  ```

### 5-3. 실행 예

2026-12-29에 Claude 쪽 서버에서 아래 빌드 명령을 이 형태로 실행해 확인했습니다. **커밋된 화면이 이미 20개 기관이면** `before_all`과 `after_all`이 들어간 행을 모두 생략하고, `c69.json` 행의 끝에 `--shots out/c69_shots`를 붙여 캡처를 만듭니다.

```bash
export PYTHONPATH=src

# 1. 코드를 고치기 전: 고치기 전 빌드
mkdir -p out/before
python proto_src/console4/build.py out/before/console4.html          # 고치기 전 기본 빌드(커밋된 site/proto/console4.html 과 같은 바이트)
# 커밋된 화면이 아직 20개 기관이 아니면 20개 기관 빌드도 만든다
rm -rf out/before_all
mkdir -p out/before_all
cp -r proto_src/console4 out/before_all/console4
python scripts/export_app_data.py --out out/before_all/console4 --orgs all
python proto_src/graph/build_data.py out/before_all/console4/graph.json --orgs all
python proto_src/console4/build.py out/before_all/console4.html --src out/before_all/console4
python out/check69.py --html out/before/console4.html --is-before
python out/check69.py --html out/before_all/console4.html --is-before

# 2. 2절을 고친 뒤
python proto_src/console4/gen_cover.py --assemble
python proto_src/console4/build.py
# 커밋된 화면이 아직 20개 기관이 아니면 20개 기관 빌드도 만든다
rm -rf out/after_all
mkdir -p out/after_all
cp -r proto_src/console4 out/after_all/console4
python scripts/export_app_data.py --out out/after_all/console4 --orgs all
python proto_src/graph/build_data.py out/after_all/console4/graph.json --orgs all
python proto_src/console4/build.py out/after_all/console4.html --src out/after_all/console4
python out/check69.py --html site/proto/console4.html --before out/before/console4.html --out out/c69.json
python out/check69.py --html out/after_all/console4.html --before out/before_all/console4.html --out out/c69_all.json --shots out/c69_shots
python proto_src/console4/terms_check.py --built

# 3. 커밋한 뒤
python proto_src/console4/gen_cover.py --assemble
python proto_src/console4/build.py
git status --short                                                    # 출력이 없어야 한다
git diff origin/main --stat                                           # 4절의 수정 가능 파일만
```

작업 중에 `origin/main`의 화면 자료가 바뀌어 고치기 전 빌드를 새 자료로 다시 만들 때(고친 코드는 그대로 두고 `origin/main`의 화면 소스를 따로 꺼내 빌드합니다. 20개 기관 빌드가 필요하면 `out/before/src/proto_src/console4`를 `out/before_all/console4`로 복사한 뒤 위의 `export_app_data.py`, `build_data.py`, `build.py` 세 명령을 실행합니다):

```bash
rm -rf out/before
mkdir -p out/before/src
git archive --format=tar --output=out/before/src.tar origin/main proto_src/console4 proto_src/graph/graph.json
tar -xf out/before/src.tar -C out/before/src
cp out/before/src/proto_src/graph/graph.json out/before/src/proto_src/console4/graph.json
python proto_src/console4/build.py out/before/console4.html --src out/before/src/proto_src/console4
```

### 5-4. 지금 값

Claude 쪽 서버에서 2026-12-29에 측정했습니다. 기본 빌드는 8개사(자료 시각 2026-12-27 09:18), 20개 기관 빌드는 `--orgs all`(자료 시각 2026-12-29 12:52)입니다. **자료가 바뀌면 달라질 수 있는 값**입니다. 자료가 달라져도 고친 빌드의 `실패 0`과 고치기 전 빌드의 `기대와 다른 항목: 없음`은 지켜야 합니다.

| 빌드 | 크기(바이트) | sha256 앞 16글자 |
| --- | --- | --- |
| 고치기 전 기본 빌드(커밋된 `site/proto/console4.html`과 같음) | 31,031,310 | `7385a1b25d833231` |
| 고치기 전 20개 기관 빌드 | 55,963,950 | `811a8a0ba05da063` |
| 참고 수정안 기본 빌드 | 31,033,880 | `66fe96f17ecb3d4e` |
| 참고 수정안 20개 기관 빌드 | 55,966,520 | `e06d5d23c35a12c4` |

항목별 실패 수:

| 항목 | 고치기 전 기본 | 고치기 전 20개 기관 | 참고 수정안 기본 | 참고 수정안 20개 기관 |
| --- | --- | --- | --- | --- |
| T1 | 0 | 0 | 0 | 0 |
| T2 | 0 | 0 | 0 | 0 |
| T3 | 0 | 0 | 0 | 0 |
| T4 | 0 | 0 | 0 | 0 |
| T5 | 0 | 0 | 0 | 0 |
| T6 | 0 | 0 | 0 | 0 |
| T7 | 0 | 0 | 0 | 0 |
| T8 | 0 | 0 | 0 | 0 |
| T9 | 8 | 8 | 0 | 0 |
| T10 | 247 | 548 | 0 | 0 |
| P1 | 0 | 0 | 0 | 0 |
| P2 | 0 | 0 | 0 | 0 |
| P3 | 2 | 9 | 0 | 0 |
| S1 | 0 | 0 | 0 | 0 |
| S2 | 0 | 0 | 0 | 0 |
| V1 | 0 | 0 | 0 | 0 |
| R1 | 비교하지 않음 | 비교하지 않음 | 0 | 0 |
| R2 | 비교하지 않음 | 비교하지 않음 | 0 | 0 |
| K | 0 | 0 | 0 | 0 |
| 합계 | 257 | 565 | 0 | 0 |

고치기 전 20개 기관 빌드의 출력(`--is-before`. 항목마다 첫 실패만 옮겼습니다):

```text
자료 2026-12-29 12:52, 타사 19곳(생명보험 10, 손해보험 9), 기준 종형 32개, 대표 기준 종형 3개
(R1, R2 는 --before 가 없어 비교하지 않음)
T1: 실패 0
T2: 실패 0
T3: 실패 0
T4: 실패 0
T5: 실패 0
T6: 실패 0
T7: 실패 0
T8: 실패 0
T9: 실패 8  (고치기 전 빌드에서는 실패가 정상)
     간편한건강보험 2606 2종(간편가입325), 비교 타사 life에서 모두 켠 뒤 비교 타사를 전체로 넓힘: 표시한 타사 10곳, 비교 타사 19곳, 눌린 버튼 없음
T10: 실패 548  (고치기 전 빌드에서는 실패가 정상)
     1920x1080 간편한건강보험 2606 2종(간편가입325) all 다음 1번째: 고정 열 끝과 열 경계의 차이 114px
P1: 실패 0
P2: 실패 0
P3: 실패 9  (고치기 전 빌드에서는 실패가 정상)
     간편한건강보험 2606 2종(간편가입325), 인쇄 life 10곳: 표마다 타사 열 [4, 4, 2]
S1: 실패 0
S2: 실패 0
V1: 실패 0
R1: 실패 0
R2: 실패 0
K: 실패 0
(측정값 생략)
항목별 실패: T1 0, T2 0, T3 0, T4 0, T5 0, T6 0, T7 0, T8 0, T9 8, T10 548, P1 0, P2 0, P3 9, S1 0, S2 0, V1 0, R1 0, R2 0, K 0 (590초)
고치기 전 빌드의 기대와 다른 항목: 없음
실패 565
```

참고 수정안 20개 기관 빌드의 출력(`--before`):

```text
자료 2026-12-29 12:52, 타사 19곳(생명보험 10, 손해보험 9), 기준 종형 32개, 대표 기준 종형 3개
T1: 실패 0
T2: 실패 0
T3: 실패 0
T4: 실패 0
T5: 실패 0
T6: 실패 0
T7: 실패 0
T8: 실패 0
T9: 실패 0
T10: 실패 0
P1: 실패 0
P2: 실패 0
P3: 실패 0
S1: 실패 0
S2: 실패 0
V1: 실패 0
R1: 실패 0
R2: 실패 0
K: 실패 0
측정값
     간편한건강보험 2606 2종(간편가입325): 비교 타사 19, 요약지 타사 3, 담보 326행, 열 선택 5가지
     더간편건강보험 2504 1종(간편가입)[2대질병보장형]: 비교 타사 19, 요약지 타사 2, 담보 64행, 열 선택 5가지
     어깨동무보험 2504 3종(상해보장형): 비교 타사 3, 요약지 타사 3, 담보 71행, 열 선택 4가지
     간편한건강보험 2606 2종(간편가입325), 인쇄 sum: 타사 열 3개, 담보 326행, 표 1개, PDF 19쪽
     간편한건강보험 2606 2종(간편가입325), 인쇄 all: 타사 열 19개, 담보 4행, 표 5개, PDF 5쪽
     간편한건강보험 2606 2종(간편가입325), 인쇄 1곳: 타사 열 1개, 담보 4행, 표 1개, PDF 1쪽
     더간편건강보험 2504 1종(간편가입)[2대질병보장형], 인쇄 sum: 타사 열 2개, 담보 64행, 표 1개, PDF 5쪽
     더간편건강보험 2504 1종(간편가입)[2대질병보장형], 인쇄 all: 타사 열 19개, 담보 19행, 표 5개, PDF 10쪽
     어깨동무보험 2504 3종(상해보장형), 인쇄 sum: 타사 열 3개, 담보 71행, 표 1개, PDF 8쪽
     어깨동무보험 2504 3종(상해보장형), 인쇄 all: 타사 열 3개, 담보 2행, 표 1개, PDF 1쪽
     간편한건강보험 2606 2종(간편가입325), 인쇄 열 분배: 3곳 3, 19곳 4+4+4+4+3, 10곳 4+3+3, 9곳 3+3+3, 1곳 1, 2곳 2, 5곳 3+2, 6곳 3+3, 7곳 4+3, 9곳 3+3+3, 10곳 4+3+3, 13곳 4+3+3+3
     더간편건강보험 2504 1종(간편가입)[2대질병보장형], 인쇄 열 분배: 2곳 2, 19곳 4+4+4+4+3, 10곳 4+3+3, 9곳 3+3+3
     어깨동무보험 2504 3종(상해보장형), 인쇄 열 분배: 3곳 3, 1곳 1, 2곳 2
     고치기 전 빌드와 비교한 글 51개
     1920x1080: 화면 10개, 직접 선택 팝업 높이 439px
     1600x900: 화면 10개, 직접 선택 팝업 높이 439px
     1366x768: 화면 10개, 직접 선택 팝업 높이 439px
     1280x720: 화면 10개, 직접 선택 팝업 높이 439px
     1280x600: 화면 10개, 직접 선택 팝업 높이 439px
     1366x650: 화면 10개, 직접 선택 팝업 높이 439px
     1280x680t: 화면 10개, 직접 선택 팝업 높이 439px
     1180x820t: 화면 10개, 직접 선택 팝업 높이 439px
     380x780t: 화면 10개, 직접 선택 팝업 높이 469px
     타사 열 표시 비율 최솟값 0.77
     고정 열 사이 폭 - 가장 넓은 타사 열 최솟값 146px
     열 이동 버튼 클릭 479
     열 경계 차이 최댓값 1.3px
     열 이동을 본 표 25
항목별 실패: T1 0, T2 0, T3 0, T4 0, T5 0, T6 0, T7 0, T8 0, T9 0, T10 0, P1 0, P2 0, P3 0, S1 0, S2 0, V1 0, R1 0, R2 0, K 0 (655초)
실패 0
```

- `--all-bases --sizes 1366x768`(표 항목과 인쇄 열 분배를 기준 종형 32개 모두에서 확인. 12~24분이 걸려 Claude 검수에서만 실행합니다)도 참고 수정안의 두 빌드에서 `실패 0`이었습니다.
- 점검이 잘못된 구현을 잡는지 보려고 참고 수정안을 일부러 여덟 가지로 바꿔 20개 기관 빌드에서 새 항목만 실행했습니다. 모두 실패로 나왔습니다.

  | 바꾼 것 | 실패로 나온 항목 |
  | --- | --- |
  | 앞에서부터 4곳씩 나눔(고치기 전 방식) | P3 |
  | 비교 결과 열을 표마다 넣음 | P3 |
  | 모두 켜도 회사별 선택 상태로 둠(고치기 전 방식) | T9 |
  | 화면을 그릴 때 "전체"로 바꿔 일부만 켠 선택을 잃음 | T9 |
  | 고정된 우체국 열의 폭을 계산에서 뺌 | T10 |
  | 한 열을 더 넘겨 지나치게 함 | T10 |
  | 이전으로 되돌릴 때 바로 앞의 열이 가려지는지 보지 않음 | T10 |
  | 이동 중에 다시 클릭하면 이동 중인 위치에서 계산함 | T10 |

- 용어 검사(`terms_check.py --built`), 참고 수정안 기본 빌드: `원본 검사: console4 0건, graph 0건, 빌드 HTML 0건`.
- `tests/test_console4_build.py`, 참고 수정안을 적용한 작업 폴더: `19 passed`.
- 참고 수정안을 커밋한 뒤 재조립하고 재빌드했을 때 `git status`에 변경이 없었습니다.
- 1366x768의 담보 비교표 한 장과 손해보험사 9곳의 인쇄 PDF(3, 3, 3)는 캡처를 눈으로 확인했습니다. 실제 프린터와 브라우저의 인쇄 미리보기, Chromium 이 아닌 브라우저, 실제 휴대폰과 태블릿은 확인하지 않았습니다.

### 5-5. 하지 않는 확인

`pytest` 전체, `proto_src/console4/shoot.py` 전체, `graph_check.py` 전체, 가이드 그림 캡처는 하지 않습니다. Claude가 검수에서 실행합니다. 회사 목록 변경과 화면 자료 재생성도 하지 않습니다.

## 6. 기록과 PR 글

- `docs/antigravity_log.md` 맨 아래에 "요청 69: 담보 비교표 후속 보완(인쇄 열 분배, 열 선택 상태, 열 이동 버튼)" 절을 날짜와 함께 추가합니다. 이전 절은 지우지 않습니다. 짧게 적습니다.
  - 고친 방법, 고친 파일, 부록 A의 참고 수정안과 다르게 한 것과 이유.
  - 작업할 때 커밋된 화면의 기관 수와 자료 시각.
  - `check69.py` 전체 실행마다의 `항목별 실패:` 행과 마지막 행.
  - 용어 검사 결과, 커밋한 뒤 재빌드의 `git status`.
- PR 글에는 위 요약과 3절의 "알림에 대한 의견"을 적고, `--shots`로 만든 캡처 가운데 담보 비교표(`table_all_1920x1080.png`, `table_all_1366x768.png`)와 전체 열의 인쇄 PDF(`print_0_all.pdf`)를 첨부합니다. 캡처와 PDF 는 커밋하지 않습니다.

## 부록 A. 참고 수정안 diff

화면 소스가 이 문서를 쓸 때의 `origin/main`과 같은 상태에서 `git apply --check`로 적용되는 것을 확인했습니다. 그대로 옮겨도 되고 더 나은 방법을 써도 됩니다(2-4절의 선택자는 지킵니다). 저장소 루트에서 `git apply`로 적용한 뒤 5-1절의 재조립과 재빌드를 실행합니다. 줄바꿈(CRLF, LF) 차이로 적용되지 않으면 2절대로 손으로 고칩니다. 재조립 결과 `tab4.js`와 빌드 산출물의 diff 는 넣지 않았습니다.

```diff
diff --git a/proto_src/console4/tab4.src.js b/proto_src/console4/tab4.src.js
index ba2927e..032d5d0 100644
--- a/proto_src/console4/tab4.src.js
+++ b/proto_src/console4/tab4.src.js
@@ -2345,7 +2345,7 @@ function stickyVerdictCellHTML(r, m, pIdxs) {
 let colMode = 'sum';      // sum(비교 요약지 타사), all, life, nonlife, pick(회사별 선택)
 let colPick = [];         // colMode 가 pick 일 때 표시할 기관코드
 let colOpen = false;      // 회사별 선택 목록을 펼쳤는지
-const PRINT_ORGS = 4;     // 인쇄할 때 표 하나에 넣는 타사 열 수(A4 가로)
+const PRINT_ORGS = 4;     // 인쇄할 때 표 하나에 넣는 타사 열 수의 상한(A4 가로)
 function colState(m, c) {
   const pIdxs = peerIdxOf(m, c);
   const by = fn => pIdxs.filter(i => fn(orgOf(m.cols[i + 1])));
@@ -2478,21 +2478,25 @@ function refreshCols(body, c, focusSel) {
   const key = App.state.sel.cover;
   tbl.querySelectorAll('[data-pick]').forEach(el => el.classList.toggle('is-sel', el.dataset.pick === key));
   const tw = body.querySelector('#cover-tw');
-  if (tw) tw.scrollLeft = 0;
+  if (tw) { tw._go = null; tw.scrollLeft = 0; }
   syncCoverTwScroll(body);
   buildCoverHead(body);
   body.scrollTop = top;
   const f = focusSel && body.querySelector(focusSel);
   if (f) f.focus({ preventScroll: true });
 }
-/* 담보 비교표 인쇄: 표시한 회사 열을 PRINT_ORGS 개씩 나눠 표를 반복한다. 담보 열과 우체국 열은 표마다, 비교 결과 열은 마지막 표에 넣는다 */
+/* 표 수는 xs.length / max 를 올림한 수로 두고, 표마다 열 수의 차이가 1 이하가 되게 앞에서부터 나눈다(9개는 3, 3, 3. 10개는 4, 3, 3) */
+function splitEven(xs, max) {
+  const k = Math.max(1, Math.ceil(xs.length / max)), q = Math.floor(xs.length / k), r = xs.length % k;
+  return Array.from({ length: k }, (_, i) => xs.slice(i * q + Math.min(i, r), (i + 1) * q + Math.min(i + 1, r)));
+}
+/* 담보 비교표 인쇄: 표시한 회사 열을 PRINT_ORGS 개 이하로 고르게 나눠 표를 반복한다. 담보 열과 우체국 열은 표마다, 비교 결과 열은 마지막 표에 넣는다 */
 function printClone(node, el) {
   if (!el || el.id !== 'cover-table') return node;
   const c = App.ctx(), m = model(c.baseId), box = node.querySelector('.cv-tbox');
   if (!m || !box) return node;
   const cs = colState(m, c);
-  const parts = [];
-  for (let i = 0; i < Math.max(1, cs.idxs.length); i += PRINT_ORGS) parts.push(cs.idxs.slice(i, i + PRINT_ORGS));
+  const parts = splitEven(cs.idxs, PRINT_ORGS);
   box.innerHTML = parts.map((p, i) => {
     const isLast = i === parts.length - 1;
     const h = parts.length > 1 ? `<p class="cv-pt-h">${esc(t('cvColsPrintTpl', { i: i + 1, k: parts.length, names: p.map(x => orgN(m.cols[x + 1])).join(', ') }))}</p>` : '';
@@ -2500,6 +2504,40 @@ function printClone(node, el) {
   }).join('');
   return node;
 }
+/* "이전 회사 열", "다음 회사 열" 버튼: 고정 열의 오른쪽 끝에 열 경계를 맞춰, 지금 잘림 없이 보이는 열 수만큼(1열 이상) 넘긴다.
+   고정하지 않는 화면에서는 우체국 열도 넘기는 열에 들어간다. dir: 1 은 다음, -1 은 이전 */
+function scrollCoverCols(tw, dir) {
+  const tbl = tw.querySelector('#cover-tbl');
+  if (!tbl || !tbl.tHead) return;
+  const smooth = App.motionOn(), now = performance.now();
+  // 부드러운 이동이 끝나기 전에 다시 클릭하면 이동 중인 위치가 아니라 앞서 정한 위치에서 이어 계산한다
+  const cur = tw._go && now - tw._go.at < 600 ? tw._go.x : tw.scrollLeft;
+  const maxL = Math.max(0, tw.scrollWidth - tw.clientWidth);
+  const x0 = tw.getBoundingClientRect().left - tw.scrollLeft;
+  let lo = 0, hi = tw.clientWidth;
+  const cols = [];
+  [...tbl.tHead.rows[0].cells].forEach(th => {
+    const r = th.getBoundingClientRect(), st = getComputedStyle(th);
+    if (st.position !== 'sticky') cols.push({ l: r.left - x0, r: r.right - x0 });
+    else if (th.classList.contains('cv-vd')) hi -= r.width;
+    else lo = Math.max(lo, (parseFloat(st.left) || 0) + r.width);
+  });
+  if (!cols.length) return;
+  const at = i => (i <= 0 ? 0 : i >= cols.length ? maxL : Math.min(maxL, cols[i].l - lo));   // i 번째 열을 고정 열 바로 오른쪽에 두는 위치
+  let first = cols.findIndex(c => c.l - cur >= lo - 2);
+  if (first < 0) first = cols.length;
+  let n = 0;
+  while (first + n < cols.length && cols[first + n].r - cur <= hi + 2) n++;
+  n = Math.max(1, n);
+  let to = first + n;
+  if (dir < 0) {                                  // 바로 앞의 열까지 빠짐없이 보이는 만큼만 되돌린다
+    to = first - 1;
+    while (to > 0 && first - to < n && cols[first - 1].r - cols[to - 1].l <= hi - lo + 2) to--;
+  }
+  const x = dir > 0 && maxL - at(to) < 8 ? maxL : at(to);   // 다음으로 넘겨 끝까지 몇 px 만 남으면 끝으로 맞춘다
+  tw._go = smooth ? { x, at: now } : null;
+  tw.scrollTo({ left: x, behavior: smooth ? 'smooth' : 'auto' });
+}
 function syncCoverTwScroll(root) {
   const scope = root || document;
   const jw = scope.querySelector('.cvj-w');
@@ -2894,8 +2932,7 @@ document.addEventListener('click', e => {
     if ((act === 'cv-scroll-l' || act === 'cv-scroll-r') && dmBody) {
       e.stopPropagation();
       const tw = dmBody.querySelector('#cover-tw');
-      const stepX = innerWidth <= 640 ? 200 : 440;
-      if (tw) tw.scrollBy({ left: act === 'cv-scroll-l' ? -stepX : stepX, behavior: App.motionOn() ? 'smooth' : 'auto' });
+      if (tw) scrollCoverCols(tw, act === 'cv-scroll-l' ? -1 : 1);
       return;
     }
     if (act === 'cv-mob-nav') {
@@ -2923,9 +2960,10 @@ document.addEventListener('click', e => {
       e.stopPropagation();
       const c = App.ctx(), m = model(c.baseId), code = a.dataset.v;
       if (!m) return;
-      const cur = colState(m, c).idxs.map(i => orgOf(m.cols[i + 1]));
+      const cs = colState(m, c), cur = cs.idxs.map(i => orgOf(m.cols[i + 1]));
       const next = cur.includes(code) ? cur.filter(o => o !== code) : cur.concat([code]);
-      if (next.length) { colMode = 'pick'; colPick = next; }
+      // 선택할 수 있는 회사를 모두 켜면 "전체"와 같은 상태로 둔다(비교 타사 범위를 넓혀도 전체 열을 표시)
+      if (next.length) { colMode = next.length === cs.pIdxs.length ? 'all' : 'pick'; colPick = next; }
       refreshCols(dmBody, c, `[data-act="cv-col-org"][data-v="${code}"]`);
       return;
     }
```

## 부록 B. 점검 스크립트 `check69.py`

`out/check69.py`로 저장합니다(커밋하지 않습니다).

```python
"""지시서 69 점검: 담보 비교표의 인쇄 열 분배, 열 선택 상태, 열 이동 버튼이 끝내는 기준대로 동작하는지, 지시서 67 의 동작과 범위 밖의
화면은 그대로인지 본다. 지시서 67 의 check67.py 에 새 항목(P3, T9, T10)과 담보 비교표 글의 전후 비교(R2)를 더한 것이다.

회사 이름, 회사 수, 담보 수를 스크립트에 고정하지 않는다. 필요한 값은 빌드에 내장된 자료(App.S, App.cover.peerCols, App.summaryPeerOrgs)에서
읽으므로 8개사 빌드와 20개 기관 빌드에 같은 명령을 쓴다. Playwright(Chromium)가 필요하고, 인쇄 PDF 의 글자를 읽는 데 pdfplumber 나
pdftotext 가운데 하나가 필요하다. 외부 요청 없이 로컬 HTML 을 file:// 로 연다. 저장소 루트에서 실행한다.

쓰기:
  python out/check69.py --html out/before/console4.html --is-before                                   # 고치기 전 빌드
  python out/check69.py --html site/proto/console4.html --before out/before/console4.html             # 고친 기본 빌드
  python out/check69.py --html out/after_all/console4.html --before out/before_all/console4.html      # 고친 20개 기관 빌드

  --html <HTML>    점검할 빌드
  --before <HTML>  같은 화면 자료로 만든 고치기 전 빌드. 주면 범위 밖의 화면 글과 비교 결과, 표 복사 글을 두 빌드에서 비교한다(R 항목)
  --is-before      점검할 빌드가 고치기 전 빌드라는 표시. 실패해야 하는 항목(EXPECT_FAIL)이 모두 실패하고 나머지가 모두 통과하면
                   종료 코드 0 이다(점검이 고치기 전 문제를 잡는지 보는 용도)
  --all-bases      표 항목(T)을 모든 기준 종형에서 본다(기본은 대표 기준 종형만)
  --sizes <목록>   해상도를 쉼표로 이어 줄인다(예: 1366x768,1280x600). 끝의 t 는 터치 기기
  --only <목록>    그 항목의 점검만 실행한다(새 항목 P3, T9, T10 만 줄 수 있다. 예: --only P3,T9). 고치는 동안 짧게 보는 용도
  --out <JSON>     측정 결과를 JSON 으로 저장
  --shots <폴더>   해상도별 담보 비교표와 비교 타사 선택 팝업의 PNG, 인쇄 PDF 를 저장

화면에서 찾는 것(지시서 2-4절의 "점검 스크립트가 찾는 속성"):
  #cover-tbl 의 thead 첫 행 th.cv-n, th.cv-c.k<열 번호>, th.cv-vd   담보 열, 회사 열(k0 은 우체국, 나머지는 자료의 열 번호), 비교 결과 열
  [data-act="cv-col-mode"][data-v="sum|all|life|nonlife"]           회사 열 선택(비교 요약지 타사, 전체, 생명보험사, 손해보험사)
  [data-act="cv-col-org"][data-v="<기관코드>"][aria-pressed]        회사별 선택
  .cv-cols-note                                                      열을 줄였을 때의 안내
  [data-act="cv-scroll-l"], [data-act="cv-scroll-r"], #cv-tw-bar      이전 회사 열, 다음 회사 열 버튼과 그 영역(가로 오버플로가 없으면 hidden)
  #print-root .cv-pt-h, .cv-cols-note                                인쇄에서 표마다 적는 회사 열 안내, 열을 줄였을 때의 안내
  [data-peer-grp="life|nonlife"][data-v="all|none"]                  비교 타사 선택 팝업의 업권별 모두 선택, 모두 해제

대표 기준 종형: 처음 여는 기준 종형, 비교 상대가 3곳 이상이면서 요약지 타사가 가장 적은 기준 종형, 첫 상해보험 기준 종형(보종안내가 있는 것).

항목(항목마다 실패 수를 센다. 마지막 행이 "실패 N" 이고 실패가 있으면 종료 코드 1)
  T1  회사 열 선택이 있고 처음 표시하는 타사 열이 요약지 타사(App.summaryPeerOrgs)와 같다. 상단 비교 타사를 좁히면 그 범위의 회사만 선택할 수 있다
  T2  폭 1280px 이상(터치 아님), 전체 열: 가로 스크롤 다섯 위치에서 담보, 우체국, 비교 결과 열이 모두 보이고 서로 겹치지 않으며,
      그 사이에 타사 열 하나 이상이 절반 넘게 보인다. 고정 열 사이의 폭이 가장 넓은 타사 열보다 넓다
  T3  폭 1280px 미만이나 터치: 끝까지 스크롤하면 우체국 열이 고정되지 않고, 고정 열이 표 폭의 60% 를 넘지 않는다
  T4  열 선택(전체, 요약지 타사, 업권, 회사 하나)과 차이 항목만 보기를 바꿔도 비교 결과 열의 글, 집계(.cv-sum), 행 수가 전체 열일 때와 같다
  T5  열을 줄이면 안내에 비교 타사 수와 표시한 열 수가 나오고, 전체 열이면 안내가 없다
  T6  표 구조(is-many-orgs)는 표시한 열 수가 아니라 비교 타사 수(3곳 이상)로 정해진다. 타사 1곳, 0곳에서도 표가 나온다
  T7  표 복사 글이 열 선택과 관계없이 같다
  T8  고정 머리 행(#cover-hd)의 열 위치가 본 표의 열 위치와 2px 안에서 같고, 우체국 열과 선택 버튼의 글이 잘리지 않는다
  T9  열 선택 상태: 선택할 수 있는 회사를 회사별 선택으로 모두 켜면 "전체"와 같다. 비교 타사 범위를 넓혀도(업권에서 전체로, 비교 상대가 적은
      기준 종형에서 많은 기준 종형으로) 전체 열이 표시되고 눌린 버튼이 전체 하나이며 안내가 없다. 일부만 켠 선택은 지금처럼 유지한다
      (범위 변경, 창 다시 열기, 기준 종형 변경. 범위를 좁혀 "전체"로 보이는 동안에도 유지하고, 새 범위에 하나도 없으면 요약지 타사). 마지막 남은 회사는 끌 수 없고, 비교 타사가 2곳 이하이면
      열 선택이 없다
  T10 열 이동 버튼: 처음부터 끝까지, 끝에서 처음까지 한 번씩 클릭한다. 클릭할 때마다 고정 열의 오른쪽 끝과 타사 열 경계의 차이가 2px
      이내이고(처음과 끝 위치는 제외), 클릭 전에 잘림 없이 보이던 열 수만큼(1열 이상) 넘어가며, 보지 못하고 지나치는 타사 열이 없다.
      이전은 이보다 적게 넘길 수 있다(열 너비가 달라 바로 앞 열이 잘리게 될 때). 처음에서는 이전, 끝에서는 다음 버튼이 비활성이다.
      손으로 스크롤해 경계가 어긋난 위치에서도 클릭하면 경계에 맞고, 애니메이션을 켠 상태에서 연달아 두 번 클릭해도 두 번 넘긴 위치와 같다
  P1  인쇄(요약지 타사, 전체, 타사 1곳): 나눈 표마다 담보 열과 우체국 열이 있고, 표시한 타사 열이 한 번씩 모두 있으며, 비교 결과 열은
      마지막 표에만 있다. 표가 쪽 폭 안에 있고 셀의 글이 서로 겹치지 않는다
  P2  인쇄 PDF 의 글자에 표시한 타사 이름과 비교 결과 열 제목이 모두 있고, 글자가 쪽의 오른쪽 여백을 넘지 않는다
  P3  인쇄의 열 분배(요약지 타사, 전체, 생명보험사, 손해보험사, 회사별 선택 여러 가지): 표 수가 타사 수를 4 로 나눠 올림한 수이고, 표마다
      타사 열이 4곳 이하, 표 사이의 차이가 1 이하, 많은 표가 앞이다. 표시한 타사가 자료의 열 순서로 한 번씩 모두 있고 비교 결과 열은 마지막
      표에만 있다. 표가 둘 이상이면 표마다 "i/k"와 그 표의 회사 이름이 안내에 있고, 열을 줄였으면 화면의 안내도 인쇄된다
  S1  비교 타사 선택 팝업의 회사 직접 선택: 업권별 모두 선택과 모두 해제가 그 업권만 바꾼다. 다른 방식(전체, 생명보험사, 손해보험사)에서는
      쓸 수 있는 업권 버튼이 없다. 상해보험 기준 종형에서는 후보 회사만 바꾸고 나머지 선택은 그대로 둔다
  S2  모든 해상도에서 팝업이 화면 안에 있고 버튼과 업권 머리글이 겹치거나 잘리지 않는다
  V1  모든 해상도의 전체 요약과 다섯 탭, 담보 비교표(요약지 타사, 전체, 회사별 선택을 펼친 상태), 팝업: 페이지 가로 오버플로 0,
      잘린 패널 0(tests/test_console4_build.py 의 _VIEW_JS 와 같은 식). 폭 1280px 이상에서 페이지 스크롤 가능 여부와 문서 높이가
      화면 높이 규칙(폭 1280~1599px 는 720px, 1600px 이상은 760px 보다 낮거나 터치 기기이면 페이지 스크롤)과 같다.
      잘린 패널이 있고 --before 가 있으면 고치기 전 빌드에 이미 있던 것은 뺀다
  R1  --before 와 비교: 대표 기준 종형의 여섯 화면, 상세 표 보기 창에서 담보 비교표를 뺀 나머지, 팝업(직접 선택이 아닌 방식)의 글이 같다
  R2  --before 와 비교: 비교 결과 열의 글, 집계, 표 복사 글, 담보 비교표 전체의 글(요약지 타사, 전체), 다른 패널(급부유형별 현황, 검수 대기)의 인쇄 글이 같다
  K   모든 단계에서 콘솔 오류와 외부 요청이 0
"""
import argparse
import json
import logging
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

SIZES = ['1920x1080', '1600x900', '1366x768', '1280x720', '1280x600', '1366x650', '1280x680t', '1180x820t', '380x780t']
MAIN_SIZE = '1366x768'
SCROLL_ALL = {'1366x768', '1280x600', '380x780t'}         # 가로 스크롤을 대표 기준 종형 모두에서 보는 해상도(나머지는 처음 기준 종형만)
TABS = ['brief', 'market', 'gate', 'cover', 'insight', 'graph']
ITEMS = ['T1', 'T2', 'T3', 'T4', 'T5', 'T6', 'T7', 'T8', 'T9', 'T10', 'P1', 'P2', 'P3', 'S1', 'S2', 'V1', 'R1', 'R2', 'K']
NEW_ITEMS = ['T9', 'T10', 'P3']                         # 지시서 69 에서 더한 항목
EXPECT_FAIL = NEW_ITEMS                                 # 고치기 전 빌드에서 실패해야 하는 항목
PRINT_MAX = 4                                           # 인쇄에서 표 하나에 넣는 타사 열 수의 상한
MARGIN_PT = 14 / 25.4 * 72                              # @page 여백 14mm

INIT_JS = r"""
window.__cap = [];
window.print = () => {};
try {
  Object.defineProperty(navigator, 'clipboard', { configurable: true, value: { writeText: t => { window.__cap.push(String(t)); return Promise.resolve(); } } });
} catch (e) { /* */ }
// 고정 머리 행은 표의 크기가 바뀐 다음 프레임에 다시 맞춰진다. 열 위치가 맞을 때까지 최대 0.8초 기다린다(그래도 다르면 다른 채로 측정한다)
window.__settle = async () => {
  for (let i = 0; i < 16; i++) {
    const a = document.querySelector('#cover-tbl'), b = document.querySelector('#cover-hd table');
    const L = t => [...t.tHead.rows[0].cells].map(c => c.getBoundingClientRect());
    if (a && b) { const x = L(a), y = L(b); if (x.length === y.length && x.every((r, k) => Math.abs(r.left - y[k].left) <= 1 && Math.abs(r.right - y[k].right) <= 1)) return; }
    await new Promise(ok => setTimeout(ok, 50));
  }
};
const __ex = document.execCommand.bind(document);
document.execCommand = function (c) {
  if (c === 'copy') { const a = document.activeElement; window.__cap.push(a && 'value' in a ? String(a.value) : ''); return true; }
  return __ex.apply(document, arguments);
};
"""

DATA_JS = r"""() => {
  const S = App.S, V = App.txt.vinfo;
  return {
    asof: App.asofText(), orgs: App.PEER_ORGS,
    bases: S['기준종형'].map(b => {
      const id = b['종형ID'], cols = App.cover.peerCols(id).slice(1).map(v => (V(v) || {})['기관코드']);
      return { id, name: (b['상품약칭'] || '') + ' ' + b['이름'], line: !!(S['기준별'][id] || {})['보종안내'], cols,
        sum: ((S['기준별'][id] || {})['요약지타사'] || []).filter(o => cols.includes(o)).length };
    }),
    short: Object.fromEntries(App.PEER_ORGS.map(o => [o, App.txt.orgShort(o)])),
    sector: Object.fromEntries(App.PEER_ORGS.map(o => [o, App.orgSector(o)])),
  };
}"""

# 담보 비교표의 지금 상태
TABLE_JS = r"""() => {
  const norm = s => String(s || '').replace(/\s+/g, ' ').trim();
  const tbl = document.querySelector('#data-modal #cover-tbl');
  if (!tbl) return null;
  const ids = App.cover.peerCols(App.state.base);
  const org = th => { const k = [...th.classList].map(x => (x.match(/^k(\d+)$/) || [])[1]).find(x => x != null); return k == null ? null : +k === 0 ? 'EPOST' : (App.txt.vinfo(ids[+k]) || {})['기관코드']; };
  const note = document.querySelector('#data-modal .cv-cols-note');
  const vis = el => !!(el && !el.closest('[hidden]') && el.getClientRects().length);
  const sec = document.querySelector('#data-modal #cover-table');
  return {
    orgs: [...tbl.tHead.rows[0].querySelectorAll('th.cv-c')].map(org),
    many: tbl.classList.contains('is-many-orgs'),
    vd: [...tbl.tBodies[0].querySelectorAll('tr:not(.cv-gh)')].map(tr => [...tr.querySelectorAll('.cv-vd')].map(td => norm(td.innerText)).join(' | ')),
    names: [...tbl.tBodies[0].querySelectorAll('tr:not(.cv-gh) td.cv-n')].map(td => norm(td.innerText)),
    sum: norm(sec.querySelector('.cv-sum').innerText), cnt: norm(sec.querySelector('.cv-cnt').innerText),
    note: vis(note) ? norm(note.innerText) : '',
    modes: [...sec.querySelectorAll('[data-act="cv-col-mode"]')].filter(b => b.getClientRects().length).map(b => b.dataset.v),
    on: [...sec.querySelectorAll('[data-act="cv-col-mode"][aria-pressed="true"]')].map(b => b.dataset.v),
    lock: [...sec.querySelectorAll('[data-act="cv-col-org"]')].filter(b => b.disabled).map(b => b.dataset.v),
    text: norm(sec.innerText),
    pick: [...sec.querySelectorAll('[data-act="cv-col-org"]')].map(b => [b.dataset.v, b.getAttribute('aria-pressed') === 'true']),
  };
}"""

# 가로 스크롤 위치 p(0~1)에서 열의 위치
SCROLL_JS = r"""async (p) => {
  const tw = document.querySelector('#cover-tw'), tbl = document.querySelector('#cover-tbl');
  tw.style.scrollBehavior = 'auto';
  tw.scrollLeft = Math.round((tw.scrollWidth - tw.clientWidth) * p);
  tw.dispatchEvent(new Event('scroll'));
  await new Promise(ok => setTimeout(ok, 70));
  await window.__settle();                          // 고정 머리 행이 따라 맞춰진 뒤에 측정한다
  const box = tw.getBoundingClientRect(), L = box.left, R = box.left + tw.clientWidth;
  const r = el => { const b = el.getBoundingClientRect(); return [b.left - L, b.right - L]; };
  const row = tbl.tBodies[0].querySelector('tr:not(.cv-gh)');
  const of = tr => ({ n: r(tr.querySelector('.cv-n')), k0: r(tr.querySelector('.cv-c.k0')), vd: r([...tr.querySelectorAll('.cv-vd')].pop()),
    peers: [...tr.querySelectorAll('.cv-c:not(.k0)')].map(r) });
  const hd = document.querySelector('#cover-hd table');
  const heads = t => [...t.tHead.rows[0].cells].map(c => { const b = c.getBoundingClientRect(); return [b.left - L, b.right - L]; });
  return { w: R - L, over: tw.scrollWidth - tw.clientWidth, body: of(row), head: heads(tbl), hd: hd ? heads(hd) : null };
}"""

# 열 이동 버튼: 고정되지 않은 열(cols)의 위치와 고정 열 사이의 범위(lo~hi). 좌표는 표가 보이는 영역의 왼쪽 끝 기준이다
MOVE_JS = r"""async () => {
  await window.__settle();
  const tw = document.querySelector('#cover-tw'), tbl = document.querySelector('#cover-tbl'), L = tw.getBoundingClientRect().left;
  const q = s => document.querySelector('#data-modal [data-act="' + s + '"]'), bar = document.querySelector('#cv-tw-bar');
  let lo = 0, hi = tw.clientWidth;
  const cols = [], hs = [...tbl.tHead.rows[0].cells];
  hs.forEach(c => {
    const b = c.getBoundingClientRect(), fix = getComputedStyle(c).position === 'sticky';
    if (fix && c.classList.contains('cv-vd')) hi = Math.min(hi, b.left - L);
    else if (fix) lo = Math.max(lo, b.right - L);
    else if (!c.classList.contains('cv-ch')) cols.push({ l: b.left - L, r: b.right - L, peer: c.classList.contains('cv-c') && !c.classList.contains('k0') });
  });
  const hd = document.querySelector('#cover-hd table');
  const off = hd ? Math.max(...hs.map((c, i) => Math.abs(c.getBoundingClientRect().left - hd.tHead.rows[0].cells[i].getBoundingClientRect().left))) : 0;
  return { lo, hi, cols, x: tw.scrollLeft, max: tw.scrollWidth - tw.clientWidth, over: !!bar && !bar.hidden, offL: q('cv-scroll-l').disabled, offR: q('cv-scroll-r').disabled, hd: off };
}"""

# 글 잘림: 우체국 열의 셀과 선택 버튼
FIT_JS = r"""() => {
  const bad = [];
  const ck = (box, el, nm) => { const a = box.getBoundingClientRect(), b = el.getBoundingClientRect(); if (b.width && (b.right > a.right + 1 || b.left < a.left - 1)) bad.push(nm); };
  document.querySelectorAll('#cover-tbl :is(th,td).cv-c.k0').forEach(c => c.querySelectorAll('span').forEach(s => ck(c, s, '우체국 열: ' + c.innerText.replace(/\s+/g, ' ').slice(0, 30))));
  const box = document.querySelector('#data-modal #cv-cols');
  if (box && !box.hidden) {
    const bs = [...box.querySelectorAll('button')].filter(b => b.getClientRects().length);
    bs.forEach(b => { ck(box, b, '선택 버튼: ' + b.innerText); if (b.scrollWidth > b.clientWidth + 1) bad.push('선택 버튼 글: ' + b.innerText); });
    for (let i = 0; i < bs.length; i++) for (let j = i + 1; j < bs.length; j++) {
      const a = bs[i].getBoundingClientRect(), b = bs[j].getBoundingClientRect();
      if (Math.min(a.right, b.right) - Math.max(a.left, b.left) > 1 && Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top) > 1) bad.push(`선택 버튼 겹침: ${bs[i].innerText}, ${bs[j].innerText}`);
    }
  }
  return [...new Set(bad)];
}"""

# 인쇄 영역(#print-root)의 담보 비교표들
PRINT_JS = r"""() => {
  const root = document.querySelector('#print-root'), ids = App.cover.peerCols(App.state.base);
  const org = th => { const k = +([...th.classList].map(x => (x.match(/^k(\d+)$/) || [])[1]).find(x => x != null)); return k === 0 ? 'EPOST' : (App.txt.vinfo(ids[k]) || {})['기관코드']; };
  const W = root.getBoundingClientRect().right;
  const overlap = [];
  const tbls = [...root.querySelectorAll('table.cv-t')].filter(t => !t.closest('.no-print'));
  tbls.forEach(t => t.querySelectorAll('td .cv-v').forEach(v => {
    const td = v.closest('td').getBoundingClientRect();
    const rs = [...v.children].map(s => { const g = document.createRange(); g.selectNodeContents(s); return g.getBoundingClientRect(); }).filter(b => b.width);
    if (rs.some((b, i) => b.right > td.right + 1 || rs.slice(i + 1).some(d => Math.min(b.right, d.right) - Math.max(b.left, d.left) > 1 && Math.min(b.bottom, d.bottom) - Math.max(b.top, d.top) > 1)))
      overlap.push(v.innerText.replace(/\s+/g, ' '));
  }));
  return { w: W, overlap: [...new Set(overlap)], tbls: tbls.map(t => ({ n: t.querySelectorAll('thead th.cv-n').length, orgs: [...t.tHead.rows[0].querySelectorAll('th.cv-c')].map(org),
    vd: t.querySelectorAll('thead th.cv-vd').length, right: t.getBoundingClientRect().right, rows: t.tBodies[0].querySelectorAll('tr:not(.cv-gh)').length,
    vdRight: Math.max(0, ...[...t.querySelectorAll('.cv-vd')].map(x => x.getBoundingClientRect().right)),
    cap: ((t.parentElement.querySelector('.cv-pt-h') || {}).textContent || '').replace(/\s+/g, ' ').trim() })),
    note: [...root.querySelectorAll('.cv-cols-note')].filter(x => x.getClientRects().length).map(x => x.textContent.replace(/\s+/g, ' ').trim()).join(' '), text: root.textContent.replace(/\s+/g, ' ').trim() };
}"""

POP_JS = r"""() => {
  const p = document.querySelector('#help-pop');
  if (!p || p.hidden) return null;
  const r = p.getBoundingClientRect(), bad = [];
  if (r.left < -1 || r.right > innerWidth + 1 || r.top < -1 || r.bottom > innerHeight + 1) bad.push(`팝업이 화면 밖(${Math.round(r.left)},${Math.round(r.top)},${Math.round(r.right)},${Math.round(r.bottom)})`);
  const els = [...p.querySelectorAll('.peer-gh > span:first-child, button')].filter(e => e.getClientRects().length);
  const rs = els.map(e => e.getBoundingClientRect());
  els.forEach((e, i) => {
    if (rs[i].left < r.left - 1 || rs[i].right > r.right + 1) bad.push('팝업 밖: ' + e.innerText);
    if (e.tagName === 'BUTTON' && e.innerText.trim() && e.scrollWidth > e.clientWidth + 1) bad.push('글 잘림: ' + e.innerText);
    for (let j = i + 1; j < els.length; j++) {
      if (e.contains(els[j]) || els[j].contains(e)) continue;
      const a = rs[i], b = rs[j];
      if (Math.min(a.right, b.right) - Math.max(a.left, b.left) > 1 && Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top) > 1) bad.push(`겹침: ${e.innerText}, ${els[j].innerText}`);
    }
  });
  return { bad, h: Math.round(r.height), scroll: p.scrollHeight - p.clientHeight, text: p.innerText.replace(/\s+/g, ' ').trim(),
    grp: [...p.querySelectorAll('[data-peer-grp]')].filter(b => b.getClientRects().length && !b.disabled).map(b => b.dataset.peerGrp + ':' + b.dataset.v),
    on: [...p.querySelectorAll('[data-peer-org]')].filter(b => b.getAttribute('aria-pressed') === 'true').map(b => b.dataset.peerOrg),
    all: [...p.querySelectorAll('[data-peer-org]')].map(b => b.dataset.peerOrg) };
}"""

VIEW_JS = r"""() => {
  const de = document.documentElement, bs = getComputedStyle(document.body), hs = getComputedStyle(de);
  const clipped = [];
  for (const el of document.querySelectorAll('body *')) {
    const s = getComputedStyle(el);
    if (s.display === 'none' || s.visibility === 'hidden' || el.closest('#print-root,.bg')) continue;
    if ((s.overflowY === 'hidden' || s.overflowY === 'clip') && el.clientHeight > 60
        && el.getBoundingClientRect().width >= 40 && el.scrollHeight - el.clientHeight > 6)
      clipped.push((el.id || String(el.className.baseVal ?? el.className).split(' ')[0]) + ' ' + el.clientHeight + '<' + el.scrollHeight);
  }
  return { clipped, hOver: Math.max(0, de.scrollWidth - innerWidth), docH: Math.max(de.scrollHeight, document.body.scrollHeight),
    pageScroll: hs.overflowY !== 'hidden' || bs.overflowY !== 'hidden' };
}"""

REGION_JS = r"""() => {
  const norm = s => String(s || '').replace(/[ \t\u00a0]+/g, ' ').replace(/\s*\n\s*/g, '\n').trim();
  return ['#top-head', '#rtabs-wrap', '#home-panel', '#board'].map(q => { const el = document.querySelector(q); return el && !el.hidden ? norm(el.innerText) : ''; }).join('\n');
}"""

# 상세 표 보기 창에서 담보 비교표(#cover-table)를 뺀 글
REST_JS = r"""() => {
  const b = document.querySelector('#dm-body').cloneNode(true);
  const t = b.querySelector('#cover-table'); if (t) t.remove();
  b.querySelectorAll('.no-copy').forEach(x => x.remove());
  return b.textContent.replace(/\s+/g, ' ').trim();
}"""


def parse_size(sz):
    t = sz.endswith('t')
    w, h = map(int, sz.rstrip('t').split('x'))
    return w, h, t


class Page:
    def __init__(self, br, html, sz, log):
        w, h, touch = parse_size(sz)
        self.w, self.h, self.touch, self.sz = w, h, touch, sz
        self.ctx = br.new_context(viewport={'width': w, 'height': h}, has_touch=touch, is_mobile=touch)
        self.ctx.add_init_script(INIT_JS)
        self.pg = pg = self.ctx.new_page()
        pg.on('pageerror', lambda e: log.append(f'{sz} pageerror {str(e)[:160]}'))
        pg.on('console', lambda m: m.type == 'error' and log.append(f'{sz} console {m.text[:160]}'))
        pg.on('request', lambda r: r.url.split(':', 1)[0] not in ('file', 'data', 'blob', 'about') and log.append(f'{sz} 외부 요청 {r.url[:100]}'))
        pg.goto(Path(html).resolve().as_uri())
        pg.wait_for_function('() => window.App && App.S && App.state && App.cover', timeout=60000)
        pg.wait_for_timeout(1200)
        pg.evaluate("App.set({ motion: 'off' })")
        pg.wait_for_timeout(200)

    def ev(self, js, arg=None):
        return self.pg.evaluate(js, arg) if arg is not None else self.pg.evaluate(js)

    def wait(self, ms):
        self.pg.wait_for_timeout(ms)

    def reset(self):
        self.ev("""() => {
          try { App.closeModal(false, true); } catch (e) { /* */ }
          const x = document.querySelector('#help-pop:not([hidden]) [data-help-close]'); if (x) x.click();
          try { App.unselect && App.unselect({ restoreFocus: false, animate: false }); } catch (e) { /* */ }
        }""")

    def state(self, base, tab='cover', scope='all', pick=None):
        self.reset()
        self.ev("([b, s, p]) => App.set(Object.assign({ base: b, peerScope: s }, p ? { peerPick: p } : {}))", [base, scope, pick])
        self.ev("(t) => App.set({ tab: t })", tab)
        self.wait(500 if tab in ('cover', 'graph') else 300)

    def open_table(self):
        self.ev("() => { App.closeModal(false, true); document.querySelector('#cv-btn-tbl').click(); }")
        self.wait(450)
        self.ev("() => { const s = document.querySelector('#data-modal .cv-tbox'); if (s) s.scrollIntoView({ block: 'start' }); }")
        self.wait(80)

    def click(self, sel):
        """있으면 클릭하고 True. 좁은 화면이나 접힌 목록에서도 동작하도록 DOM 클릭을 쓴다."""
        ok = self.ev("(q) => { const b = document.querySelector(q); if (!b || b.disabled) return false; b.click(); return true; }", sel)
        if ok:
            self.wait(180)
        return ok

    def mode(self, v):
        return self.click(f'#data-modal [data-act="cv-col-mode"][data-v="{v}"]')

    def table(self):
        return self.ev(TABLE_JS)

    def pick(self, orgs):
        """회사별 선택으로 orgs 만 남긴다(전체에서 시작해 나머지를 끈다)."""
        self.mode('all')
        for o, on in self.table()['pick']:
            if on and o not in orgs:
                self.click(f'#data-modal [data-act="cv-col-org"][data-v="{o}"]')

    def pick_all(self):
        """꺼진 회사를 하나씩 켜서 모두 켠다. 이미 모두 켜져 있으면 하나를 껐다 켠다."""
        xs = self.table()['pick']
        off = [o for o, on in xs if not on] or [xs[-1][0]] * 2
        for o in off:
            self.click(f'#data-modal [data-act="cv-col-org"][data-v="{o}"]')

    def few_rows(self):
        """인쇄 시간을 줄이려고 행이 가장 적은 대분류만 남긴다(열은 그대로)."""
        self.ev("""() => {
          const n = {}; let g = '';
          document.querySelectorAll('#cover-tbl tbody tr').forEach(tr => { if (tr.classList.contains('cv-gh')) { g = tr.querySelector('.cv-ghn').textContent; n[g] = 0; } else n[g]++; });
          const k = Object.keys(n).sort((a, b) => n[a] - n[b])[0];
          const b = [...document.querySelectorAll('#data-modal [data-act="cv-group"]')].find(x => x.dataset.v === k); if (b) b.click();
        }""")
        self.wait(150)

    def copy(self):
        self.ev("() => { window.__cap.length = 0; }")
        self.click('#data-modal #cover-table [data-act="cv-copy-table"]')
        c = self.ev("() => window.__cap.slice()")
        return c[-1] if c else None

    def diff(self, on):
        self.ev("(on) => { const s = document.querySelector('#data-modal [data-act=\"cv-diff\"]'); if (s && (s.getAttribute('aria-checked') === 'true') !== on) s.click(); }", on)
        self.wait(150)

    def print_dom(self, elid, pdf=None):
        """인쇄 버튼을 클릭해 #print-root 를 채우고 인쇄 매체의 배치를 측정한다. pdf 를 주면 PDF 로도 만든다."""
        self.pg.emulate_media(media='print')
        # 인쇄 배치의 폭: A4 가로(269mm)나 세로(182mm)에서 여백을 뺀 폭. 인쇄 영역이 쓰는 이름 있는 쪽(page)이 있으면 가로로 본다
        self.click(f'#data-modal [data-print="{elid}"]')
        named = self.ev("() => { const p = getComputedStyle(document.querySelector('#print-root')).page; return !!p && p !== 'auto'; }")
        self.pg.set_viewport_size({'width': 1017 if named else 688, 'height': 900})
        self.wait(200)
        r = self.ev(PRINT_JS)
        if pdf:
            self.pg.pdf(path=str(pdf), prefer_css_page_size=True)
        self.ev("() => window.dispatchEvent(new Event('afterprint'))")
        self.pg.set_viewport_size({'width': self.w, 'height': self.h})
        self.pg.emulate_media(media='screen')
        self.wait(200)
        return r

    def popup(self, on=True):
        self.ev("(on) => { const p = document.querySelector('#help-pop'); const op = p && !p.hidden && p.classList.contains('is-peer'); if (on !== !!op) { const b = on ? document.querySelector('[data-peer-pop]') : p.querySelector('[data-help-close]'); if (b) b.click(); } }", on)
        self.wait(250)

    def close(self):
        self.ctx.close()


def pdf_info(path):
    """(글자만 이은 글, 쪽 수, 오른쪽 여백을 넘은 글자 수). 읽을 도구가 없으면 None."""
    try:
        import pdfplumber
        logging.getLogger('pdfminer').setLevel(logging.ERROR)     # 글꼴 정보 경고를 끈다
    except ImportError:
        pdfplumber = None
    if pdfplumber:
        out, over = [], 0
        with pdfplumber.open(str(path)) as d:
            for p in d.pages:
                cs = [c for c in p.chars if c['text'].strip()]
                over += sum(1 for c in cs if c['x1'] > p.width - MARGIN_PT + 2)
                out.append(p.extract_text() or '')
                p.close()
            n = len(d.pages)
        return re.sub(r'\s+', '', '\n'.join(out)), n, over
    if shutil.which('pdftotext'):
        t = subprocess.run(['pdftotext', '-enc', 'UTF-8', str(path), '-'], capture_output=True, check=True).stdout.decode('utf-8', 'replace')
        return re.sub(r'\s+', '', t), t.count('\f'), 0
    return None


def pick_bases(D):
    bs = D['bases']
    first = bs[0]
    many = [b for b in bs if len(b['cols']) >= 3 and not b['line']]
    few = min(many, key=lambda b: b['sum']) if many else None
    line = next((b for b in bs if b['line']), None)
    out = []
    for b in (first, few, line):
        if b and b['id'] not in [x['id'] for x in out]:
            out.append(b)
    return out


def active_cols(p, b):
    """상단에서 선택한 비교 타사 가운데 이 기준 종형의 표에 열이 있는 회사(자료의 열 순서)."""
    act = set(p.ev('() => App.activePeerOrgs()'))
    return [o for o in b['cols'] if o in act]


def check_table(p, b, D, bad, info):
    """T1, T4~T7: 열 선택과 비교 결과, 안내, 표 구조, 복사 (한 해상도)."""
    nm = b['name']
    p.state(b['id'])
    p.diff(False)
    p.open_table()
    act = active_cols(p, b)
    want = [o for o in act if o in set(p.ev('() => App.summaryPeerOrgs()'))] if len(act) >= 3 else act
    t = p.table()
    if len(act) >= 3 and not t['modes']:
        bad['T1'].append(f'{nm}: 회사 열 선택이 없음')
    if t['orgs'][1:] != want:
        bad['T1'].append(f'{nm}: 처음 표시한 타사 열 {len(t["orgs"]) - 1}개, 요약지 타사 {len(want)}개')
    if len(want) < len(act) and not (re.search(rf'\b{len(act)}\D', t['note']) and re.search(rf'\b{len(want)}\D', t['note'])):
        bad['T5'].append(f'{nm}: 요약지 타사만 표시할 때 안내에 {len(act)}, {len(want)} 이 없음("{t["note"][:40]}")')
    if t['many'] != (len(act) >= 3):
        bad['T6'].append(f'{nm}: 처음 상태의 표 구조')
    # 전체 열을 기준으로 다른 선택과 비교한다
    p.mode('all')
    full, full_copy = p.table(), p.copy()
    if full['orgs'][1:] != act:
        bad['T1'].append(f'{nm}: 전체 열 {len(full["orgs"]) - 1}개, 비교 타사 {len(act)}개')
    if full['note']:
        bad['T5'].append(f'{nm}: 전체 열인데 안내가 있음')
    p.diff(True)
    full_d = p.table()
    p.diff(False)
    sels = [('mode', m) for m in full['modes'] if m != 'all'] + ([('org', act[-1])] if full['pick'] else [])
    for kind, v in sels:
        if kind == 'mode':
            p.mode(v)
        else:                                     # 회사 하나만 남긴다
            p.mode('all')
            for o in act[:-1]:
                p.click(f'#data-modal [data-act="cv-col-org"][data-v="{o}"]')
        x = p.table()
        exp = {'sum': want, 'life': [o for o in act if D['sector'][o] == 'life'], 'nonlife': [o for o in act if D['sector'][o] == 'nonlife']}.get(v, [v])
        lab = f'{nm}, 열 선택 {v}'
        if x['orgs'][1:] != exp:
            bad['T1'].append(f'{lab}: 표시한 타사 열 {x["orgs"][1:]}, 기대 {exp}')
        for k, ko in (('vd', '비교 결과 열'), ('sum', '집계'), ('cnt', '행 수'), ('names', '담보 행')):
            if x[k] != full[k]:
                bad['T4'].append(f'{lab}: {ko}이 전체 열과 다름')
        if x['many'] != full['many']:
            bad['T6'].append(f'{lab}: 표 구조가 바뀜')
        if not (re.search(rf'\b{len(act)}\D', x['note']) and re.search(rf'\b{len(exp)}\D', x['note'])):
            bad['T5'].append(f'{lab}: 안내에 {len(act)}, {len(exp)} 이 없음("{x["note"][:40]}")')
        if p.copy() != full_copy:
            bad['T7'].append(f'{lab}: 표 복사 글이 다름')
        p.diff(True)
        y = p.table()
        if (y['vd'], y['cnt'], y['names']) != (full_d['vd'], full_d['cnt'], full_d['names']):
            bad['T4'].append(f'{lab}: 차이 항목만 보기의 결과가 전체 열과 다름')
        p.diff(False)
    if not full_copy or full_copy.count('\n') < len(full['names']):
        bad['T7'].append(f'{nm}: 표 복사 글이 없거나 행이 부족함')
    if not p.mode('sum') and full['modes']:       # 요약지 타사가 비교 타사 전부라 그 버튼이 없으면 다른 기준 종형에서 처음 선택으로 되돌린다
        o = next((x for x in D['bases'] if not x['line'] and 0 < x['sum'] < len(x['cols'])), None)
        if o:
            p.state(o['id'])
            p.open_table()
            p.mode('sum')
    info.append(f'{nm}: 비교 타사 {len(act)}, 요약지 타사 {len(want)}, 담보 {len(full["names"])}행, 열 선택 {len(sels) + 1}가지')
    return {'vd': full['vd'], 'sum': full['sum'], 'cnt': full['cnt'], 'copy': full_copy}


def check_scope(p, b, D, bad):
    """T1, T6: 상단 비교 타사를 좁힌 상태(업권, 1곳, 0곳)."""
    nm = b['name']
    secs = {s: [o for o in b['cols'] if D['sector'][o] == s] for s in ('life', 'nonlife')}
    cases = [(s, s, None) for s in ('life', 'nonlife') if secs[s]] + [('1곳', 'custom', [b['cols'][0]]), ('0곳', 'custom', [])]
    for lab, scope, pick in cases:
        p.state(b['id'], 'cover', scope, pick)
        p.open_table()
        act = active_cols(p, b)
        p.mode('all')
        t = p.table()
        if not t or t['orgs'] != ['EPOST'] + act:
            bad['T1'].append(f'{nm}, 비교 타사 {lab}: 전체 열이 비교 타사와 다름')
            continue
        if t['pick'] and [x[0] for x in t['pick']] and {x[0] for x in t['pick']} != set(act):
            bad['T1'].append(f'{nm}, 비교 타사 {lab}: 선택할 수 있는 회사가 비교 타사와 다름')
        if t['many'] != (len(act) >= 3) or not t['names']:
            bad['T6'].append(f'{nm}, 비교 타사 {lab}: 표 구조나 행이 맞지 않음')
        p.mode('sum')
    p.ev("(o) => App.set({ peerScope: 'all', peerPick: o })", D['orgs'])


def check_scroll(p, b, bad, mins):
    """T2, T3, T8: 가로 스크롤 위치마다 고정 열과 타사 열."""
    lab = f'{p.sz} {b["name"]}'
    p.state(b['id'])
    p.open_table()
    for m in ('sum', 'all'):
        if not p.mode(m) and m == 'sum':
            continue
        desk = p.w >= 1280 and not p.touch
        p.wait(250)                               # 고정 머리 행을 다시 맞출 시간
        fr = [p.ev(SCROLL_JS, q) for q in (0, .25, .5, .75, 1)]
        many = p.table()['many']
        if not many:
            continue
        for q, r in zip((0, 25, 50, 75, 100), fr):
            B, W = r['body'], r['w']
            if desk:
                fix = [B['n'], B['k0'], B['vd']]
                if any(x[0] < -2 or x[1] > W + 2 for x in fix):
                    bad['T2'].append(f'{lab} {m} 스크롤 {q}%: 고정 열이 화면 밖(담보 {B["n"][0]:.0f}, 우체국 {B["k0"][0]:.0f}, 비교 결과 {B["vd"][1] - W:.0f})')
                    continue
                if B['k0'][0] < B['n'][1] - 3 or B['vd'][0] < B['k0'][1] - 2:
                    bad['T2'].append(f'{lab} {m} 스크롤 {q}%: 고정 열이 서로 겹침')
                lo, hi = B['k0'][1], B['vd'][0]
                best = max((min(x[1], hi) - max(x[0], lo)) / (x[1] - x[0]) for x in B['peers'])
                wide = max(x[1] - x[0] for x in B['peers'])
                mins['타사 열 표시 비율'] = min(mins.get('타사 열 표시 비율', 9), best)
                mins['고정 열 사이 폭 - 가장 넓은 타사 열'] = min(mins.get('고정 열 사이 폭 - 가장 넓은 타사 열', 9999), hi - lo - wide)
                if best < .5 or hi - lo < wide - 1:
                    bad['T2'].append(f'{lab} {m} 스크롤 {q}%: 타사 열이 {best * 100:.0f}% 만 보임(사이 폭 {hi - lo:.0f}, 가장 넓은 열 {wide:.0f})')
            else:
                fixed = B['n'][1] - max(0, B['n'][0]) + (W - B['vd'][0] if q < 100 and B['vd'][0] < W - 2 and p.w > 640 else 0)
                if q == 100 and r['over'] > B['k0'][1] and B['k0'][1] > B['n'][1] + 2:
                    bad['T3'].append(f'{lab} {m}: 끝까지 스크롤했는데 우체국 열이 남아 있음')
                if fixed > W * .6:
                    bad['T3'].append(f'{lab} {m} 스크롤 {q}%: 고정 열이 {fixed / W * 100:.0f}%')
            if r['hd'] is None:
                bad['T8'].append(f'{lab} {m}: 고정 머리 행이 없음')
            elif len(r['hd']) != len(r['head']) or any(abs(x[0] - y[0]) > 2 or abs(x[1] - y[1]) > 2 for x, y in zip(r['hd'], r['head'])):
                bad['T8'].append(f'{lab} {m} 스크롤 {q}%: 고정 머리 행의 열 위치가 본 표와 다름')
        p.click('#data-modal [data-act="cv-col-open"][aria-expanded="false"]')
        bad['T8'] += [f'{lab} {m}: {x}' for x in p.ev(FIT_JS)[:3]]
        p.click('#data-modal [data-act="cv-col-open"][aria-expanded="true"]')
        p.ev(SCROLL_JS, 0)
    p.mode('sum')


def check_state(p, b, D, bad):
    """T9: 회사별 선택으로 모두 켠 상태와 일부만 켠 상태의 유지."""
    nm = b['name']

    def go(scope='all', pick=None, base=b):
        p.state(base['id'], 'cover', scope, pick)
        p.open_table()
        return p.table(), active_cols(p, base)

    def is_all(lab, t, act):
        if t['orgs'][1:] != act or t['on'] != ['all'] or t['note']:
            bad['T9'].append(f'{lab}: 표시한 타사 {len(t["orgs"]) - 1}곳, 비교 타사 {len(act)}곳, 눌린 버튼 {t["on"] or "없음"}')

    def is_pick(lab, t, want):
        if t['orgs'][1:] != want or t['on']:
            bad['T9'].append(f'{lab}: 표시한 타사 {t["orgs"][1:]}, 기대 {want}, 눌린 버튼 {t["on"] or "없음"}')

    secs = {s: [o for o in b['cols'] if D['sector'][o] == s] for s in ('life', 'nonlife')}
    narrow = [(f'비교 타사 {s}', s, None, b) for s in secs if 3 <= len(secs[s]) < len(b['cols'])]
    if len(b['cols']) > 3:
        narrow.append(('비교 타사 직접 선택 3곳', 'custom', b['cols'][:3], b))
    line = next((x for x in D['bases'] if x['line'] and 3 <= len(x['cols']) < len(b['cols'])), None)
    if line:
        narrow.append((f'기준 종형 {line["name"]}', 'all', None, line))
    for lab, scope, pick, base in narrow:
        t, act = go(scope, pick, base)
        p.mode('all')
        p.pick(act[:1])
        p.pick_all()
        is_all(f'{nm}, {lab}에서 모두 켬', p.table(), act)
        t, act = go()
        is_all(f'{nm}, {lab}에서 모두 켠 뒤 비교 타사를 전체로 넓힘', t, act)
        if t['pick']:                             # 전체에서 하나를 끄면 그 회사만 빠진다
            p.click(f'#data-modal [data-act="cv-col-org"][data-v="{act[0]}"]')
            is_pick(f'{nm}, 전체에서 1곳을 끔', p.table(), act[1:])
    # 일부만 켠 선택의 유지
    s = next((k for k in secs if 3 <= len(secs[k]) < len(b['cols'])), None)
    if s:
        two, other = secs[s][:2], {'life': 'nonlife', 'nonlife': 'life'}[s]
        go(s)
        p.pick(two)
        is_pick(f'{nm}, {s}에서 2곳만 켬', p.table(), two)
        is_pick(f'{nm}, {s}에서 2곳만 켠 뒤 비교 타사를 전체로 넓힘', go()[0], two)
        is_pick(f'{nm}, 2곳만 켠 뒤 창을 다시 엶', go()[0], two)
        t, act = go(other)
        want = [o for o in act if o in set(p.ev('() => App.summaryPeerOrgs()'))] or act
        if len(act) >= 3 and t['orgs'][1:] != want:
            bad['T9'].append(f'{nm}, 켠 2곳이 없는 범위: 표시한 타사 {t["orgs"][1:]}, 요약지 타사 {want}')
        three = secs[s][:3]                       # 일부만 켠 선택은 범위를 좁혀 "전체"로 보이는 동안에도 유지한다
        go()
        p.pick(three)
        t, act = go('custom', three)
        is_all(f'{nm}, 3곳만 켠 뒤 비교 타사를 그 3곳으로 좁힘', t, act)
        is_pick(f'{nm}, 3곳만 켜고 범위를 좁혔다가 전체로 넓힘', go()[0], three)
        p.pick(two)
        o = next((x for x in D['bases'] if x['id'] != b['id'] and set(two) < set(x['cols'])), None)
        if o:
            is_pick(f'{nm}에서 2곳만 켠 뒤 기준 종형 {o["name"]}', go(base=o)[0], [x for x in o['cols'] if x in two])
        go()
        p.pick(two[:1])
        if p.table()['lock'] != two[:1]:
            bad['T9'].append(f'{nm}: 마지막 남은 회사를 끌 수 있음')
    t, act = go('custom', b['cols'][:2])
    if t['modes'] or t['pick']:
        bad['T9'].append(f'{nm}: 비교 타사 2곳인데 열 선택이 있음')
    p.state(b['id'])
    p.open_table()
    p.mode('sum')
    p.ev("(o) => App.set({ peerScope: 'all', peerPick: o })", D['orgs'])


def check_move(p, b, bad, cnt):
    """T10: 이전 회사 열, 다음 회사 열 버튼."""
    p.state(b['id'])
    p.open_table()
    for m in ('sum', 'all'):
        if not p.mode(m) and m == 'sum':
            continue
        p.wait(250)
        lab = f'{p.sz} {b["name"]} {m}'
        s = p.ev(MOVE_JS)
        if not s['over']:
            continue
        E = bad['T10']

        def first(s):                             # 고정 열 오른쪽에서 시작하는 첫 열
            return next((i for i, c in enumerate(s['cols']) if c['l'] >= s['lo'] - 2), len(s['cols']))

        def seen(s, i):                           # 잘림 없이 보이거나, 보이는 폭보다 넓어 왼쪽 끝을 맞춘 열
            c = s['cols'][i]
            return c['l'] >= s['lo'] - 2 and (c['r'] <= s['hi'] + 2 or c['l'] <= s['lo'] + 2)

        def step(d, s, lab):
            """한 번 클릭하고 새 상태를 돌려준다. 클릭할 수 없거나 움직이지 않으면 None."""
            f = first(s)
            n = 0
            while f + n < len(s['cols']) and s['cols'][f + n]['r'] <= s['hi'] + 2:
                n += 1
            n = max(1, n)
            if not p.click(f'#data-modal [data-act="cv-scroll-{d}"]'):
                E.append(f'{lab}: 버튼을 클릭할 수 없음')
                return None
            t = p.ev(MOVE_JS)
            cnt['열 이동 버튼 클릭'] = cnt.get('열 이동 버튼 클릭', 0) + 1
            if (t['x'] - s['x']) * (1 if d == 'r' else -1) <= 0:
                E.append(f'{lab}: 움직이지 않음')
                return None
            g = first(t)
            edge = t['x'] <= 2 if d == 'l' else t['x'] >= t['max'] - 2
            gap = min(abs(c['l'] - t['lo']) for c in t['cols'])
            if not edge:
                cnt['열 경계 차이 최댓값'] = max(cnt.get('열 경계 차이 최댓값', 0.0), float(gap))
                if gap > 2:
                    E.append(f'{lab}: 고정 열 끝과 열 경계의 차이 {gap:.0f}px')
                elif d == 'r' and g - f != n:
                    E.append(f'{lab}: 보이던 열 {n}개, 넘긴 열 {g - f}개')
                elif d == 'l' and not 1 <= f - g <= n:
                    E.append(f'{lab}: 보이던 열 {n}개, 되돌린 열 {f - g}개')
            nxt = f + n if d == 'r' else f - 1    # 다음에 보여야 하는 열
            if 0 <= nxt < len(t['cols']) and not seen(t, nxt) and s['cols'][nxt]['r'] - s['cols'][nxt]['l'] <= s['hi'] - s['lo']:
                E.append(f'{lab}: 다음에 볼 열이 잘리거나 지나침')
            if t['offL'] != (t['x'] <= 2) or t['offR'] != (t['x'] >= t['max'] - 2):
                E.append(f'{lab}: 버튼의 비활성 상태가 위치({t["x"]:.0f}/{t["max"]:.0f})와 다름')
            if t['hd'] > 2:
                E.append(f'{lab}: 고정 머리 행이 {t["hd"]:.0f}px 어긋남')
            return t

        if not s['offL'] or s['offR']:
            E.append(f'{lab}: 처음 위치의 버튼 상태')
        for d, ko in (('r', '다음'), ('l', '이전')):
            k = 0
            while s and not s['offR' if d == 'r' else 'offL'] and k <= len(s['cols']) + 1:
                k += 1
                s = step(d, s, f'{lab} {ko} {k}번째')
            if s is None:
                break
            if not s['offR' if d == 'r' else 'offL']:
                E.append(f'{lab} {ko}: {k}번 클릭해도 끝나지 않음')
        # 손으로 스크롤해 경계가 어긋난 위치
        for d in ('r', 'l'):
            p.ev(SCROLL_JS, .43)
            s = p.ev(MOVE_JS)
            if not s['offR'] and not s['offL']:
                step(d, s, f'{lab} 어긋난 위치에서 {"다음" if d == "r" else "이전"}')
        # 애니메이션을 켠 상태에서 연달아 두 번 클릭
        p.ev(SCROLL_JS, 0)
        p.click('#data-modal [data-act="cv-scroll-r"]')
        p.click('#data-modal [data-act="cv-scroll-r"]')
        want = p.ev(MOVE_JS)['x']
        p.ev(SCROLL_JS, 0)
        p.ev("() => { document.querySelector('#cover-tw').style.scrollBehavior = ''; App.set({ motion: 'on' }); }")
        p.wait(200)
        p.ev("""async () => { const b = document.querySelector('#data-modal [data-act="cv-scroll-r"]'); b.click(); await new Promise(ok => setTimeout(ok, 90)); b.click(); }""")
        p.wait(1500)
        got = p.ev(MOVE_JS)['x']
        if abs(got - want) > 2:
            E.append(f'{lab}: 애니메이션을 켜고 연달아 두 번 클릭한 위치 {got:.0f}, 두 번 넘긴 위치 {want:.0f}')
        p.ev("() => App.set({ motion: 'off' })")
        p.wait(200)
        p.ev(SCROLL_JS, 0)
        cnt['열 이동을 본 표'] = cnt.get('열 이동을 본 표', 0) + 1
    p.mode('sum')


def check_split(p, b, D, bad, info, full):
    """P3: 인쇄에서 표마다 넣는 타사 열 수."""
    nm = b['name']
    p.state(b['id'])
    p.open_table()
    act = active_cols(p, b)
    sels = [('mode', m) for m in p.table()['modes']]
    if full:                                      # 회사별 선택: 앞에서부터가 아니라 흩어진 회사로 수를 맞춘다
        for n in (1, 2, 5, 6, 7, 9, 10, 13):
            if n < len(act):
                sels.append(('pick', [act[i * len(act) // n] for i in range(n)]))
    p.few_rows()
    out = []
    for kind, v in sels:
        p.mode(v) if kind == 'mode' else p.pick(v)
        t = p.table()
        shown = t['orgs'][1:]
        T = p.print_dom('cover-table')
        T, note = T['tbls'], T['note']
        ns = [len(x['orgs']) - 1 for x in T]
        lab = f'{nm}, 인쇄 {v if kind == "mode" else "회사별 선택"} {len(shown)}곳'
        out.append(f'{len(shown)}곳 {"+".join(map(str, ns))}')
        if len(T) != max(1, -(-len(shown) // PRINT_MAX)):
            bad['P3'].append(f'{lab}: 표 {len(T)}개({ns})')
        if max(ns) > PRINT_MAX or max(ns) - min(ns) > 1 or ns != sorted(ns, reverse=True):
            bad['P3'].append(f'{lab}: 표마다 타사 열 {ns}')
        if [o for x in T for o in x['orgs'][1:]] != shown:
            bad['P3'].append(f'{lab}: 인쇄한 타사 열이 화면과 다름')
        if [x['vd'] > 0 for x in T] != [False] * (len(T) - 1) + [True]:
            bad['P3'].append(f'{lab}: 비교 결과 열이 마지막 표에만 있지 않음')
        for i, x in enumerate(T):
            if len(T) > 1 and (f'{i + 1}/{len(T)}' not in x['cap'] or any(D['short'][o] not in x['cap'] for o in x['orgs'][1:])):
                bad['P3'].append(f'{lab}: {i + 1}번째 표의 안내("{x["cap"][:40]}")')
        if note != t['note']:
            bad['P3'].append(f'{lab}: 열을 줄였을 때의 안내가 화면과 다름')
    info.append(f'{nm}, 인쇄 열 분배: ' + ', '.join(out))
    p.click('#data-modal [data-act="cv-group"][data-v=""]')
    p.mode('sum')


def check_print(p, b, D, bad, info, tmp, first):
    """P1, P2: 인쇄."""
    nm = b['name']
    cases = [('sum', 'all', None), ('all', 'all', None)] + ([('1곳', 'custom', [b['cols'][0]])] if first else [])
    for lab, scope, pick in cases:
        p.state(b['id'], 'cover', scope, pick)
        p.open_table()
        p.mode(lab if lab in ('sum', 'all') else 'all')
        act = active_cols(p, b)
        if lab != 'sum':                          # 쪽 수를 줄이려고 행이 가장 적은 대분류만 남긴다(열은 그대로)
            p.few_rows()
        t = p.table()
        shown = t['orgs'][1:]
        pdf = tmp / f'print_{D["bases"].index(b)}_{lab}.pdf'
        r = p.print_dom('cover-table', pdf)
        T, w = r['tbls'], f'{nm}, 인쇄 {lab}'
        if not T:
            bad['P1'].append(f'{w}: 인쇄할 표가 없음')
        for i, x in enumerate(T):
            if x['n'] != 1 or x['orgs'][:1] != ['EPOST']:
                bad['P1'].append(f'{w}: {i + 1}번째 표에 담보 열이나 우체국 열이 없음')
            if (x['vd'] > 0) != (i == len(T) - 1):
                bad['P1'].append(f'{w}: {i + 1}번째 표의 비교 결과 열')
            if x['rows'] != len(t['names']):
                bad['P1'].append(f'{w}: {i + 1}번째 표의 담보 {x["rows"]}행, 화면 {len(t["names"])}행')
            if max(x['right'], x['vdRight']) > r['w'] + 1:
                bad['P1'].append(f'{w}: {i + 1}번째 표가 쪽 폭을 {max(x["right"], x["vdRight"]) - r["w"]:.0f}px 넘음')
        got = [o for x in T for o in x['orgs'][1:]]
        if got != shown:
            bad['P1'].append(f'{w}: 인쇄한 타사 열 {len(got)}개, 화면 {len(shown)}개')
        if r['overlap']:
            bad['P1'].append(f'{w}: 셀의 글이 겹침 {len(r["overlap"])}가지({r["overlap"][0]})')
        z = pdf_info(pdf)
        if z is None:
            bad['P2'].append('PDF 글자를 읽을 도구가 없음(python -m pip install pdfplumber)')
        else:
            text, n, over = z
            head = text.split('나머지', 1)[-1]     # 머리글(비교 대상 이름이 모두 있다)과 집계 뒤의 표 부분만 본다
            miss = [D['short'][o] for o in shown if D['short'][o].replace(' ', '') not in head]
            if miss:
                bad['P2'].append(f'{w}: PDF 에 없는 타사 {len(miss)}곳({", ".join(miss[:3])})')
            if '비교결과우체국기준' not in head and '비교우체국기준' not in head and not re.search('비교.{0,40}우체국기준', head):
                bad['P2'].append(f'{w}: PDF 에 비교 결과 열 제목이 없음')
            if over:
                bad['P2'].append(f'{w}: 오른쪽 여백을 넘은 글자 {over}개')
            info.append(f'{w}: 타사 열 {len(shown)}개, 담보 {len(t["names"])}행, 표 {len(T)}개, PDF {n}쪽')
        p.click('#data-modal [data-act="cv-group"][data-v=""]')
        p.mode('sum')
    p.ev("(o) => App.set({ peerScope: 'all', peerPick: o })", D['orgs'])


def check_popup_logic(p, b, D, bad):
    """S1: 업권별 모두 선택과 모두 해제."""
    nm = b['name']
    p.state(b['id'], 'cover', 'custom', D['orgs'])
    p.popup()
    x = p.ev(POP_JS)
    pool, sec = x['all'], D['sector']
    secs = [s for s in ('life', 'nonlife') if any(sec[o] == s for o in pool)]
    outside = [o for o in D['orgs'] if o not in pool]
    for s in secs:
        oth = [o for o in pool if sec[o] != s]
        mine = [o for o in pool if sec[o] == s]
        for v, want in (('none', oth), ('all', pool)):
            if not p.click(f'#help-pop [data-peer-grp="{s}"][data-v="{v}"]'):
                bad['S1'].append(f'{nm}: {s} {v} 버튼을 클릭할 수 없음')
                continue
            y = p.ev(POP_JS)
            act = p.ev('() => App.activePeerOrgs()')
            pk = p.ev('() => App.state.peerPick')
            if y is None or set(y['on']) != set(want) or set(act) != set(want):
                bad['S1'].append(f'{nm}: {s} {v} 뒤 선택 {len(y["on"]) if y else "팝업 없음"}곳, 기대 {len(want)}곳')
            if [o for o in outside if o not in pk]:
                bad['S1'].append(f'{nm}: {s} {v} 뒤 후보가 아닌 회사의 선택이 바뀜')
        if mine and p.click(f'#help-pop [data-peer-org="{mine[0]}"]') and set(p.ev(POP_JS)['grp']) & {f'{s}:all', f'{s}:none'} == set():
            bad['S1'].append(f'{nm}: {s} 일부만 선택했을 때 쓸 수 있는 업권 버튼이 없음')
        p.click(f'#help-pop [data-peer-grp="{s}"][data-v="all"]')
    for m in ('all', 'life', 'nonlife'):
        p.click(f'#help-pop [data-peer-mode="{m}"]')
        if p.ev(POP_JS)['grp']:
            bad['S1'].append(f'{nm}: 선택 방식 {m} 에서 업권 버튼을 쓸 수 있음')
    p.click('#help-pop [data-peer-mode="all"]')
    p.popup(False)
    p.ev("(o) => App.set({ peerScope: 'all', peerPick: o })", D['orgs'])


def rule_scroll(p):
    """화면 높이 규칙: 낮거나 터치 기기이면 페이지를 스크롤한다(폭 1280px 이상일 때만 본다)."""
    if p.w < 1280:
        return None
    return p.touch or p.h < (760 if p.w >= 1600 else 720)


def views(p, b, D, shots, full):
    """V1, S2: 화면마다의 잘림과 오버플로."""
    out = {}
    p.state(b['id'], 'brief')
    for tab in TABS:
        p.ev("(t) => App.set({ tab: t })", tab)
        p.wait(550 if tab in ('cover', 'graph') else 350)
        out[tab] = p.ev(VIEW_JS)
    p.state(b['id'])
    p.open_table()
    out['표 처음'] = p.ev(VIEW_JS)
    if shots:
        p.pg.screenshot(path=str(shots / f'table_sum_{p.sz}.png'))
    if full:
        p.mode('all')
        p.click('#data-modal [data-act="cv-col-open"][aria-expanded="false"]')
        out['표 전체 열'] = p.ev(VIEW_JS)
        if shots:
            p.ev(SCROLL_JS, .5)
            p.pg.screenshot(path=str(shots / f'table_all_{p.sz}.png'))
        p.click('#data-modal [data-act="cv-col-open"][aria-expanded="true"]')
        p.mode('sum')
    p.reset()
    pops = {}
    for m in ('all', 'custom'):
        p.ev("([m, o]) => App.set({ peerScope: m, peerPick: o })", [m, D['orgs']])
        p.wait(150)
        p.popup()
        pops[m] = p.ev(POP_JS)
        out['팝업 ' + m] = p.ev(VIEW_JS)
        if shots:
            p.pg.screenshot(path=str(shots / f'popup_{m}_{p.sz}.png'))
        p.popup(False)
    p.ev("(o) => App.set({ peerScope: 'all', peerPick: o })", D['orgs'])
    return out, pops


def texts(p, bases, D):
    """R1, R2: 범위 밖의 화면 글과 바뀌지 않아야 하는 값."""
    out = {}
    for b in bases:
        k = b['name']
        for tab in TABS:
            p.state(b['id'], tab)
            out[f'R1|{k}|{tab} 화면'] = p.ev(REGION_JS)
        p.state(b['id'])
        p.open_table()
        out[f'R1|{k}|상세 표 보기 창의 나머지'] = p.ev(REST_JS)
        p.mode('all')
        t = p.table()
        out[f'R2|{k}|비교 결과 열'] = t['vd']
        out[f'R2|{k}|집계와 행 수'] = [t['sum'], t['cnt']]
        out[f'R2|{k}|표 복사 글'] = p.copy()
        out[f'R2|{k}|담보 비교표 글, 전체 열'] = t['text']
        p.mode('sum')
        out[f'R2|{k}|담보 비교표 글, 요약지 타사'] = p.table()['text']
        for e in ('cover-journey', 'cover-pending'):
            out[f'R2|{k}|{e} 인쇄 글'] = p.print_dom(e)['text']
        for m in ('all', 'life', 'nonlife'):
            p.reset()
            p.ev("(m) => App.set({ peerScope: m })", m)
            p.popup()
            out[f'R1|{k}|팝업 {m}'] = (p.ev(POP_JS) or {}).get('text')
            p.popup(False)
        p.ev("() => App.set({ peerScope: 'all' })")
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--html', required=True)
    ap.add_argument('--before')
    ap.add_argument('--is-before', action='store_true')
    ap.add_argument('--all-bases', action='store_true')
    ap.add_argument('--sizes', default=','.join(SIZES))
    ap.add_argument('--only', default='')
    ap.add_argument('--out')
    ap.add_argument('--shots')
    a = ap.parse_args()
    t0 = time.time()
    shots = Path(a.shots) if a.shots else None
    if shots:
        shots.mkdir(parents=True, exist_ok=True)
    sizes = [s for s in a.sizes.split(',') if s]
    only = [x for x in a.only.split(',') if x]
    if set(only) - set(NEW_ITEMS):
        ap.error('--only 에는 ' + ', '.join(NEW_ITEMS) + ' 만 준다')
    bad = {k: [] for k in ITEMS}
    info, mins, cnt, log = [], {}, {}, []
    with tempfile.TemporaryDirectory() as td, sync_playwright() as pw:
        tmp = shots or Path(td)
        br = pw.chromium.launch()
        p = Page(br, a.html, MAIN_SIZE, log)
        D = p.ev(DATA_JS)
        rep = pick_bases(D)
        secn = [sum(1 for o in D['orgs'] if D['sector'][o] == s) for s in ('life', 'nonlife')]
        print(f'자료 {D["asof"]}, 타사 {len(D["orgs"])}곳(생명보험 {secn[0]}, 손해보험 {secn[1]}), 기준 종형 {len(D["bases"])}개, 대표 기준 종형 {len(rep)}개')
        for b in ([] if only else D['bases'] if a.all_bases else rep):
            check_table(p, b, D, bad, info)
        for b in ([] if only else rep):
            check_scope(p, b, D, bad)
            check_popup_logic(p, b, D, bad)
            check_print(p, b, D, bad, info, tmp, b is rep[0])
        if not only or 'T9' in only:
            check_state(p, rep[0], D, bad)
        if not only or 'P3' in only:
            for b in (D['bases'] if a.all_bases else rep):
                check_split(p, b, D, bad, info, b is rep[0])
        p.close()
        if a.before and not only:                              # 앞 단계의 조작 이력이 글에 섞이지 않게 두 빌드 모두 새로 연 화면에서 읽는다
            p = Page(br, a.html, MAIN_SIZE, log)
            cur = texts(p, rep, D)
            p.close()
            q = Page(br, a.before, MAIN_SIZE, log)
            if q.ev(DATA_JS)['asof'] != D['asof'] or q.ev(DATA_JS)['orgs'] != D['orgs']:
                print('두 빌드의 화면 자료가 다르다(자료 시각이나 회사 목록). 같은 자료로 만든 고치기 전 빌드를 --before 에 준다')
                return 2
            old = texts(q, rep, D)
            q.close()
            for k, v in cur.items():
                if v != old[k]:
                    it, rest = k.split('|', 1)
                    bad[it].append(f'{rest}: 고치기 전 빌드와 다름')
            info.append(f'고치기 전 빌드와 비교한 글 {len(cur)}개')
        for sz in sizes if not only or 'T10' in only else []:
            p = Page(br, a.html, sz, log)
            for b in (rep if sz in SCROLL_ALL else rep[:1]):
                check_move(p, b, bad, cnt)
            p.close()
            if only:
                continue
            p = Page(br, a.html, sz, log)
            vs, pops = views(p, rep[0], D, shots, True)
            ov = {}
            if a.before and any(v['clipped'] for v in vs.values()):   # 잘린 패널이 있을 때만 고치기 전 빌드에도 있던 것인지 본다
                q = Page(br, a.before, sz, log)
                ov = views(q, rep[0], D, None, False)[0]
                q.close()
            want = rule_scroll(p)
            for k, v in vs.items():
                prev = ov.get(k) or ov.get('표 처음' if k.startswith('표') else k) or {}
                new = [c for c in v['clipped'] if c.split(' ')[0] not in {x.split(' ')[0] for x in prev.get('clipped', [])}]
                if new:
                    bad['V1'].append(f'{sz} {k}: 잘린 패널 {new[:3]}')
                if v['hOver']:
                    bad['V1'].append(f'{sz} {k}: 페이지 가로 오버플로 {v["hOver"]}px')
                if want is not None and k in TABS and v['pageScroll'] is not want:
                    bad['V1'].append(f'{sz} {k}: 페이지 스크롤 {v["pageScroll"]}, 규칙 {want}')
                if want is not None and k in TABS and v['docH'] != max(p.h, 760 if p.w >= 1600 else 720):
                    bad['V1'].append(f'{sz} {k}: 문서 높이 {v["docH"]}')
            for m, x in pops.items():
                bad['S2'] += [f'{sz} {m}: {y}' for y in (x['bad'][:3] if x else ['팝업이 나오지 않음'])]
            info.append(f'{sz}: 화면 {len(vs)}개, 직접 선택 팝업 높이 {pops["custom"]["h"] if pops["custom"] else "-"}px')
            for b in (rep if sz in SCROLL_ALL else rep[:1]):
                check_scroll(p, b, bad, mins)
            p.close()
        br.close()
    bad['K'] = log
    if (not only or 'T10' in only) and not cnt.get('열 이동 버튼 클릭'):
        bad['T10'].append('열 이동 버튼을 클릭한 표가 없음')
    for k, v in mins.items():
        info.append(f'{k} 최솟값 {v:.2f}' if v < 9 else f'{k} 최솟값 {v:.0f}px')
    for k, v in cnt.items():
        info.append(f'{k} {v:.1f}px' if isinstance(v, float) else f'{k} {v}')
    items = [k for k in ITEMS if not only or k in only or k == 'K']
    if only:
        print('(--only: ' + ', '.join(only) + ' 만 점검)')
    elif a.is_before or a.before is None:
        print('(R1, R2 는 --before 가 없어 비교하지 않음)')
    for k in items:
        tail = '  (고치기 전 빌드에서는 실패가 정상)' if a.is_before and k in EXPECT_FAIL else ''
        print(f'{k}: 실패 {len(bad[k])}{tail}')
        for s in bad[k][:6]:
            print('     ' + s)
        if len(bad[k]) > 6:
            print(f'     ... 외 {len(bad[k]) - 6}건')
    print('측정값')
    for s in info:
        print('     ' + s)
    total = sum(len(v) for v in bad.values())
    if a.out:
        Path(a.out).write_text(json.dumps({'html': a.html, 'before': a.before, 'data': D, 'bad': bad, 'info': info}, ensure_ascii=False, indent=1), encoding='utf-8')
        print(f'-> {a.out}')
    print('항목별 실패: ' + ', '.join(f'{k} {len(bad[k])}' for k in items) + f' ({time.time() - t0:.0f}초)')
    if a.is_before:
        wrong = [k for k in items if bool(bad[k]) != (k in EXPECT_FAIL)]
        print('고치기 전 빌드의 기대와 다른 항목: ' + (', '.join(wrong) or '없음'))
        print(f'실패 {total}')
        return 1 if wrong else 0
    print(f'실패 {total}')
    return 1 if total else 0


if __name__ == '__main__':
    sys.exit(main())
```
