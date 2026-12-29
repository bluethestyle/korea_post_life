# 요청 67. 담보 비교표의 회사 열과 인쇄, 비교 타사 선택 팝업 (Antigravity 개발 에이전트용)

**요약**: 분석 화면에 표시하는 회사를 8개사에서 20개 기관(우체국, 생명보험 10곳, 손해보험 9곳)으로 늘립니다. 20개 기관 자료로 만든 화면은 오류 없이 나오지만 담보 비교 탭의 상세 표 보기 창에 있는 담보 비교표가 쓰기 어렵습니다. 타사 열이 19개라 옆으로 스크롤하면 우체국 열이 사라져 당사와 나란히 비교할 수 없고, 인쇄하면 오른쪽이 잘려 타사 대부분과 비교 결과 열이 나오지 않습니다. 비교 타사 선택 팝업에서는 업권 하나를 한꺼번에 선택하거나 해제할 수 없습니다. 이 요청에서 (1) 우체국 열을 왼쪽에 고정하고 표시할 회사 열을 선택하게 하고, (2) 인쇄할 때 회사 열을 나눠 표를 반복하고, (3) 팝업에 업권별 모두 선택과 모두 해제를 둡니다. 비교 결과, 집계, 표 복사, 다른 탭의 화면은 바꾸지 않습니다. 새 브랜치에서 고칩니다.

- 측정은 Claude 쪽 서버에서 Playwright(Chromium)로 했습니다. 점검 스크립트 `check67.py`의 전문은 부록 B에 있습니다.
- Claude 쪽에서 참고 수정안을 만들어 기본 빌드와 20개 기관 빌드에서 끝내는 기준을 모두 통과하는 것을 확인했습니다. diff 는 부록 A에 있습니다(화면 소스 4개 파일, 추가 207행, 삭제 49행). 그대로 옮겨도 되고 더 나은 방법을 써도 됩니다.
- 코드 위치는 함수 이름과 코드 문구로 적습니다. 행 번호는 고치기 전 `origin/main`(2026-12-29) 기준의 참고용이고, 어긋나면 함수 이름과 코드 문구로 찾습니다.
- 회사 목록(`src/postlife/config.py`의 `SCREEN_ORGS`)은 이 요청의 머지를 기다리지 않고 Claude가 바꿉니다. 작업을 시작할 때 `main`의 커밋된 화면은 8개사일 수도 20개 기관일 수도 있습니다. 두 경우 모두 이 문서대로 진행합니다(1절).

## 사람이 할 일

Antigravity 앱 세션에 이 지시를 넣습니다.

> `git fetch origin` 뒤 `git switch -c antigravity/orgs20-cover-table origin/main` 으로 브랜치를 만들고 `docs/gemini_requests/67_시안4_담보비교표_회사열_인쇄_비교타사선택_Antigravity.md` 를 읽어 0절의 시작 조건을 확인한 다음 2절(담보 비교표의 회사 열, 담보 비교표 인쇄, 비교 타사 선택 팝업)을 고치고 `main` 으로 가는 PR 을 연다. 확인은 고치기 전 빌드(코드를 고치기 전에 만든다), 재조립(`gen_cover.py --assemble`), 재빌드, 20개 기관 빌드(커밋된 화면이 이미 20개 기관이면 생략), `check67.py`(고치기 전 빌드에 `--is-before`, 고친 빌드에 `--before`), 2-7절의 직접 확인 다섯 항목(M1~M5), 용어 검사(`terms_check.py --built`), `git diff` 와 `git status` 까지만 하고 `pytest` 전체, `proto_src/console4/shoot.py` 전체, `graph_check.py` 전체, 가이드 그림 캡처, 회사 목록(`config.SCREEN_ORGS`) 변경, 화면 자료 재생성은 하지 않는다(Claude 가 검수에서 한다). 끝나는 대로 바로 푸시하고 기록은 짧게 적는다. 한도가 다하면 거기까지 푸시하고 기록한다.

---

## 0. 출발 브랜치와 시작 조건

1. `git fetch origin` 뒤 `origin/main`에서 브랜치 `antigravity/orgs20-cover-table`을 만듭니다.
2. 시작 조건: 화면 코드가 아직 고쳐지지 않았어야 합니다. 아래 네 명령의 출력이 차례로 `2`, `1`, `0`, `0`인지 확인합니다(2026-12-29에 `origin/main`에서 실행해 확인한 값입니다. `grep -c`가 `0`을 출력하면서 종료 코드 1을 내는 것은 정상입니다). 다르면 작업을 시작하지 않고 그 사실을 사용자에게 알립니다.

   ```bash
   git show origin/main:proto_src/console4/tab4.src.js | grep -cF "const manyOrgs = colIdxs.length >= 4;"
   git show origin/main:proto_src/console4/core.js | grep -cF "root.appendChild(el.cloneNode(true));"
   git show origin/main:proto_src/console4/core.js | grep -cF "data-peer-grp"
   git show origin/main:proto_src/console4/tab4.src.js | grep -cF "cv-col-mode"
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

- **회사 수**: 타사 19곳의 자료 적재가 끝나 화면을 20개 기관으로 바꿉니다. 지금 커밋된 화면(자료 시각 2026-12-27 09:18)은 8개사입니다. 확인 대상은 (가) 커밋되는 기본 빌드와 (나) `--orgs all`로 `out/`에 만든 20개 기관 빌드이고, 기본 빌드가 이미 20개 기관이면 (나)는 생략해도 됩니다.
- **자료 값에 의존하지 않기**: 화면 자료는 작업 중에도 재생성될 수 있고 건수가 바뀝니다. 회사 이름, 회사 수, 담보 수를 화면 코드에 고정하지 않습니다. 업권은 자료에서 읽습니다(`App.txt.orgSector(기관코드)`가 `life`, `nonlife`를 돌려줍니다. 값은 `D.orgs[].업권`에서 옵니다). 점검 스크립트도 필요한 값을 화면 자료에서 읽어 계산합니다.
- **이미 있는 것(다시 만들지 않음)**: 타사가 많을 때 접는 처리, 비교 타사 3곳 이상이면 비교 결과를 열 하나로 모으는 표 구조(`is-many-orgs`), 담보 열과 비교 결과 열의 고정, 고정 머리 행(`#cover-hd`), "이전 회사 열"과 "다음 회사 열" 버튼, 비교 타사 선택 팝업의 높이 제한과 내부 스크롤.
- **지금 문제**(2026-12-29에 측정. 자료가 바뀌면 달라질 수 있는 값입니다):
  1. 담보 비교표: 20개 기관 자료에서 타사가 19곳인 기준 종형의 표는 22열, 폭 6,810px 이고 8개사 자료에서는 10열, 2,998px 입니다. 1366x768에서 표가 보이는 폭은 1,264px 입니다. 옆으로 스크롤하면 우체국 열이 화면 밖으로 나갑니다. 8개사 화면에도 있는 문제입니다.
  2. 인쇄: 표를 나누지 않아 오른쪽이 잘립니다. 처음 여는 기준 종형을 인쇄하면 20개 기관 자료에서는 타사 19곳 가운데 17곳, 8개사 자료에서는 7곳 가운데 5곳의 이름이 PDF에 없고, 두 자료 모두 비교 결과 열이 없습니다. 보장 대분류 행의 제목(예: 암보장)은 흰 바탕에 흰 글자로 지정돼 있어 흐리게 나옵니다.
  3. 비교 타사 선택 팝업: 회사 직접 선택에서 업권 하나를 한꺼번에 선택하거나 해제할 수 없어 회사마다 클릭해야 합니다.
- **비교 상대의 수가 다른 기준 종형**: 건강보험 기준 종형의 비교 상대는 타사 대부분이고 상해보험 기준 종형은 지금 자료에서 3곳입니다. 비교 요약지 타사가 2곳뿐인 기준 종형도 있습니다. 상단에서 타사를 1곳만, 또는 하나도 선택하지 않을 수도 있습니다. 이 경우 모두에서 표가 정상으로 나와야 합니다.
- **화면 높이 규칙**: 폭 1280px 이상에서는 화면 높이(`100dvh`)에 맞춘 고정 레이아웃이라 페이지 스크롤이 없고 패널과 창 안에서 스크롤합니다. 높이가 낮거나(폭 1280~1599px는 720px 미만, 1600px 이상은 760px 미만) 터치 기기이면 문서 높이의 하한(720px, 760px)을 두고 페이지를 스크롤합니다. 이 규칙은 `tests/test_console4_build.py`의 화면 높이 테스트가 확인합니다. 고친 뒤에도 표준 해상도, 낮은 높이(1280x600, 1366x650), 터치 기기 조건에서 잘린 패널이 없어야 합니다.

## 2. 고칠 것

### 2-1. 담보 비교표의 회사 열

위치: 담보 비교 탭 → 상세 표 보기 → 담보 비교표(`#cover-table`).

| 동작 | 고치기 전 | 고친 뒤 |
| --- | --- | --- |
| A1 우체국 열 고정 | 담보 열(왼쪽)과 비교 결과 열(오른쪽)만 고정 | 폭 1280px 이상이고 터치 기기가 아니면 담보 열 바로 오른쪽에 우체국 열도 고정. 고정 머리 행(`#cover-hd`)도 같게 |
| A2 좁은 화면과 터치 | (해당 없음) | 폭 1280px 미만이거나 터치 기기이면 우체국 열을 고정하지 않음(지금과 같음). 고정 열이 화면을 다 차지하지 않게 하려는 것 |
| A3 회사 열 선택 | 비교 타사 전부를 열로 표시 | 표 위에 "표시할 회사 열" 선택을 둠: 비교 요약지 타사(처음 선택), 전체, 생명보험사, 손해보험사, 그리고 회사마다 켜고 끄는 "회사별 선택"(처음에는 접힘) |
| A4 선택 범위 | (해당 없음) | 상단 "비교 타사"에서 선택한 범위의 회사만 선택할 수 있음. 전체와 같거나 해당 회사가 없는 버튼은 표시하지 않음. 마지막 남은 회사 하나는 끌 수 없음 |
| A5 비교 결과 유지 | (해당 없음) | **열 선택은 열만 바꿈.** 비교 결과 열, 집계(`.cv-sum`), "차이 항목만 보기" 필터, 표 복사는 상단에서 선택한 비교 타사 전체 기준을 유지 |
| A6 안내 | (해당 없음) | 열을 줄였으면 표 위에 비교 타사 수와 표시한 열 수를 적음. 전체 열이면 안내 없음 |
| A7 표 구조 | 비교 타사 3곳 이상이면 `is-many-orgs` | 그대로. 표시한 열 수가 아니라 비교 타사 수로 정함(요약지 타사가 2곳뿐이어도 구조가 바뀌지 않음). 비교 타사가 2곳 이하이면 열 선택을 표시하지 않음 |

- **처음 선택**: `App.ctx().summaryPeerOrgs`(core.js 의 `summaryPeerOrgs`)를 씁니다. 자료의 `S.기준별[종형ID].요약지타사`를 읽고 상단의 비교 타사 범위까지 반영하는 기존 함수라, 비교 요약지에 들어가는 타사와 표의 처음 열이 항상 같습니다. 상단에서 회사를 직접 선택했으면 선택한 회사가 모두 나옵니다.
- **열 순서**: 자료의 열 순서(`model(...).cols`)를 그대로 씁니다. 화면에서 다시 정렬하지 않습니다.
- **선택의 유지**: 창을 닫았다 다시 열거나 기준 종형을 바꿔도 유지하고, 페이지를 새로고침하면 처음 선택으로 돌아갑니다(대분류 필터, "차이 항목만 보기"와 같은 방식입니다). 유지한 회사가 새 범위에 하나도 없으면 비교 요약지 타사를 표시합니다.
- **코드 위치**(`tab4.src.js`): `tableRows`(2343행), `tableHTML`(2376행), `syncCoverTwScroll`(2427행)의 안내 문장, `buildCoverHead`(2468행), `refreshTable`(2555행), 문서 전체의 클릭 처리에서 `cv-group`, `cv-diff`를 다루는 곳. `copyTable`(2600행)은 고치지 않습니다. `tab4.css`: `#data-modal .cv-t.is-many-orgs :is(th.cv-n,td.cv-n){position:sticky`(265행) 부근.
- **구현에서 걸리기 쉬운 곳**(참고 수정안을 만들며 확인):
  - 열이 적으면 표가 창 폭에 맞춰 늘어나 담보 열의 폭이 바뀝니다. 우체국 열의 `left`를 고정값으로 두면 틈이나 겹침이 생기므로, 참고 수정안은 `buildCoverHead`에서 담보 열의 실제 폭을 CSS 변수(`--cv-n-w`)로 넣습니다.
  - 이 표는 `border-collapse: collapse`라 고정 셀의 테두리와 `box-shadow`가 화면에 나오지 않습니다. 참고 수정안은 우체국 열의 오른쪽 선을 배경으로 그립니다. 우체국 열의 바탕(`--hover`)은 반투명이라 아래에 불투명 바탕(`--cv-sticky-bg`)을 함께 깔아야 스크롤한 글이 비치지 않습니다.
  - 열을 바꾸면 머리 행(`thead`)도 바뀌므로 `tbody`만 다시 그리는 `refreshTable`로는 부족합니다. 창의 세로 스크롤 위치와 키보드 포커스는 유지합니다.

### 2-2. 담보 비교표 인쇄

| 동작 | 고치기 전 | 고친 뒤 |
| --- | --- | --- |
| B1 열 나누기 | 표 하나를 그대로 인쇄해 오른쪽이 잘림 | 회사 열을 3~4곳씩 나눠 표를 반복. 나눈 표마다 담보 열과 우체국 열을 반복하고 비교 결과 열은 마지막 표에만 둠 |
| B2 인쇄 대상 | 비교 타사 전부(잘림) | 화면에 표시한 회사 열. 쪽수가 많은 전체 인쇄는 열을 "전체"로 바꿨을 때만 |
| B3 글자 | 대분류 행의 제목이 흐리게 나옴 | 대분류 행의 제목과 "우체국 열위" 표시가 배경 인쇄를 끈 상태에서도 읽힘. 셀 안의 지급, 면책, 감액이 서로 겹치지 않음 |
| B4 안내 | (해당 없음) | 표가 둘 이상이면 표마다 "회사 열 1/5: 회사 이름들"을 적고, 열을 줄였으면 A6의 안내도 인쇄 |

- 참고 수정안은 A4 가로에 타사 4곳씩 넣습니다. 세로에 타사 3곳씩으로도 만들어 봤는데 비교 결과 열이 좁아 행이 높아지고 쪽수가 더 많았습니다. 이름 있는 쪽(`@page cover-table`)을 담보 비교표를 인쇄할 때만 적용해 다른 인쇄(비교 요약지, 급부유형별 현황, 검수 대기)는 세로 그대로입니다.
- **코드 위치**: `core.js`의 `print`(4987행, `root.appendChild(el.cloneNode(true));`). 참고 수정안은 탭이 `printClone(복제한 요소, 원래 요소, 옵션)`을 등록했으면 그 결과를 인쇄하게 한 곳만 고치고, 표를 나누는 코드는 `tab4.src.js`에 두었습니다. `tab4.css`의 `@media print`(488행). 다른 탭과 다른 패널의 인쇄는 바뀌지 않아야 합니다.
- 인쇄 글자 크기는 이 `@media print`에 이미 있는 10.5px를 씁니다(셀 안의 글에 따로 정한 화면용 크기가 있어 적용되지 않던 것입니다).

### 2-3. 비교 타사 선택 팝업

- 회사 직접 선택 상태에서 업권 머리글(생명보험, 손해보험) 옆에 "모두 선택"과 "모두 해제"를 둡니다. 그 업권만 바꾸고 다른 업권의 선택은 그대로 둡니다. 이미 모두 선택했거나 모두 해제한 상태이면 그 버튼을 비활성으로 합니다.
- 다른 방식(전체, 생명보험사, 손해보험사)에서는 버튼을 표시하지 않습니다.
- 상해보험 기준 종형처럼 후보가 일부 회사뿐이면(`peerPool()`) 후보만 바꾸고, 후보가 아닌 회사의 선택(`st.peerPick`)은 그대로 둡니다.
- 버튼을 클릭하면 팝업을 다시 그려 포커스가 사라지므로 같은 업권의 다른 버튼에 포커스를 둡니다.
- **코드 위치**: `core.js`의 `renderPeerPopBody`(5209행)와 클릭 처리의 `[data-peer-org]`(5765행) 앞. `style.css`의 `.peer-gh`(1055행).

### 2-4. 문구 (확정안)

`core.js`의 문구 표에 아래 키로 추가합니다. 용어 대조표와 용어 검사(`terms_check.py`)를 통과한 문구입니다. 다른 새 문구가 필요하면 만들지 말고 PR 글에 적습니다.

| 키 | 문구 |
| --- | --- |
| `cvColsLabel` | 표시할 회사 열 |
| `cvColsSum` | `` `${TERM.talk} 타사` ``(화면에는 "비교 요약지 타사". 이름을 직접 적으면 빌드가 "확정 이름 직접 기재"로 멈춥니다) |
| `cvColsPick` | 회사별 선택 |
| `cvColsNoteTpl` | 비교 타사 {n}개사 가운데 {m}개사의 열을 표시합니다. 비교 결과 열, 집계, 차이 항목만 보기 필터는 {n}개사 전체 기준입니다. |
| `cvColsPrintTpl` | 회사 열 {i}/{k}: {names} |
| `cvTwHintPin` | 담보, 우체국, 비교 결과 열은 고정되고, 가운데 타사 열을 좌우로 스크롤해 확인합니다. |
| `peerGrpAll`, `peerGrpNone` | 모두 선택, 모두 해제 |

"전체", "생명보험사", "손해보험사", "생명보험", "손해보험"은 기존 키(`peerAll`, `peerLife`, `peerNonLife`, `peerLifeGroup`, `peerNonLifeGroup`)를 다시 씁니다. 우체국 열을 고정하지 않는 화면에서는 기존 안내 문장을 그대로 씁니다.

### 2-5. 점검 스크립트가 찾는 속성

구현 방법은 자유지만 아래 선택자는 지킵니다. `check67.py`가 이 속성으로 화면을 조작합니다.

| 선택자 | 뜻 |
| --- | --- |
| `[data-act="cv-col-mode"][data-v="sum"]`, `"all"`, `"life"`, `"nonlife"` | 비교 요약지 타사, 전체, 생명보험사, 손해보험사 |
| `[data-act="cv-col-open"][aria-expanded]` | 회사별 선택 목록을 펼치고 접는 버튼 |
| `[data-act="cv-col-org"][data-v="기관코드"][aria-pressed]` | 회사별 선택의 버튼(목록을 접었을 때도 DOM 에 있음) |
| `#cv-cols`, `.cv-cols-note` | 열 선택 영역과 열을 줄였을 때의 안내 |
| `[data-peer-grp="life"]`, `[data-peer-grp="nonlife"]`와 `[data-v="all"]`, `[data-v="none"]` | 팝업의 업권별 모두 선택, 모두 해제 |
| 기존 속성: `#cover-tbl`, `#cover-tw`, `#cover-hd`, `th.cv-n`, `th.cv-c.k열번호`, `.cv-vd`, `.cv-sum`, `.cv-cnt`, `data-print="cover-table"` | 그대로 둠. 인쇄에서 나눈 표도 `table.cv-t`와 같은 셀 클래스를 씀 |

### 2-6. 고치지 않는 화면

전체 요약, 고객군과 시장, 인수기준 비교, 영업 인사이트, 관계 그래프 탭과 담보 비교 탭의 첫 화면. 상세 표 보기 창에서 담보 비교표를 뺀 나머지(급부유형별 담보 현황, 단순 비교 불가, 검수 대기, 가입금액 기준 보장금액 표). 비교 요약지와 다른 패널의 인쇄. 상단의 비교 타사 버튼과 조건 요약. 표 복사의 내용.

### 2-7. 끝내는 기준

1~5는 Antigravity가 확인해 PR 글에 적고, 6은 Claude가 검수에서 합니다. 명령은 5-3절에 있습니다. 기본 빌드와 20개 기관 빌드 모두에서 통과해야 합니다(기본 빌드가 이미 20개 기관이면 기본 빌드만).

1. 고친 빌드에 `check67.py --before`: 마지막 행이 `실패 0`, 종료 코드 0. 항목은 다음과 같습니다.

   | 항목 | 끝내는 기준 |
   | --- | --- |
   | T1 | 처음 표시하는 타사 열이 비교 요약지 타사와 같고, 열 선택마다 해당하는 회사만 나온다. 상단 비교 타사를 좁히면 그 범위의 회사만 선택할 수 있다 |
   | T2 | 폭 1280px 이상(터치 아님)에서 전체 열로 두고 가로 스크롤 0, 25, 50, 75, 100% 어디에서도 담보, 우체국, 비교 결과 열이 모두 보이고 타사 열 하나 이상이 절반 넘게 보인다. 고정 열 사이의 폭이 가장 넓은 타사 열보다 넓어 모든 타사 열을 잘림 없이 볼 수 있다 |
   | T3 | 폭 1280px 미만이나 터치에서 우체국 열이 고정되지 않고 고정 열이 표 폭의 60%를 넘지 않는다 |
   | T4 | 열 선택을 바꿔도 비교 결과 열의 글, 집계, 행 수, "차이 항목만 보기"의 결과가 바뀌지 않는다 |
   | T5 | 열을 줄이면 안내에 비교 타사 수와 표시한 열 수가 나오고, 전체 열이면 안내가 없다 |
   | T6 | 표 구조는 비교 타사 수로 정해지고, 상해보험 기준 종형, 타사 1곳, 0곳에서도 표가 나온다 |
   | T7 | 표 복사 글이 열 선택과 관계없이 같다 |
   | T8 | 고정 머리 행과 본 표의 열 위치 차이가 2px 이내이고, 우체국 열과 선택 버튼의 글이 잘리거나 겹치지 않는다 |
   | P1 | 인쇄에서 나눈 표마다 담보 열과 우체국 열이 있고, 표시한 타사 열이 한 번씩 모두 있고, 비교 결과 열은 마지막 표에만 있다. 표가 쪽 폭 안에 있고 셀의 글이 겹치지 않는다 |
   | P2 | 인쇄 PDF의 글자에 표시한 타사 이름과 비교 결과 열 제목이 모두 있고, 오른쪽 여백을 넘은 글자가 없다 |
   | S1 | 업권별 모두 선택과 모두 해제가 그 업권의 후보 회사만 바꾸고, 회사 직접 선택이 아니면 쓸 수 없다 |
   | S2 | 아홉 해상도에서 팝업이 화면 안에 있고 버튼과 업권 머리글이 겹치거나 잘리지 않는다 |
   | V1 | 아홉 해상도의 여섯 화면, 담보 비교표, 팝업에서 페이지 가로 오버플로 0, 잘린 패널 0. 페이지 스크롤 여부와 문서 높이가 1절의 화면 높이 규칙과 같다 |
   | R1, R2 | 2-6절의 화면 글, 비교 결과 열의 글, 집계, 표 복사 글, 다른 패널의 인쇄 글이 고치기 전 빌드와 같다 |
   | K | 콘솔 오류 0, 외부 요청 0 |

   아홉 해상도: 1920x1080, 1600x900, 1366x768, 1280x720, 낮은 높이 1280x600과 1366x650, 터치 1280x680, 1180x820, 380x780.

   `check67.py`가 보지 않는 아래 다섯 동작은 고친 빌드를 브라우저로 열어 직접 확인하고 결과를 PR 글에 적습니다(Claude도 검수에서 다시 확인합니다).

   | 항목 | 직접 확인할 것 |
   | --- | --- |
   | M1 | 회사별 선택에서 마지막 남은 회사 하나는 끌 수 없고, 전체와 같거나 해당 회사가 없는 버튼은 나오지 않는다(A4) |
   | M2 | 열 선택이 창을 닫았다 다시 열거나 기준 종형을 바꿔도 유지되고, 유지한 회사가 새 범위에 하나도 없으면 비교 요약지 타사가 나온다(2-1절의 선택의 유지) |
   | M3 | 비교 타사가 2곳 이하이면 열 선택이 나오지 않는다(A7) |
   | M4 | 인쇄에서 나눈 표 하나의 타사 열이 3~4곳이고, 표가 둘 이상이면 표마다 "회사 열 1/5: 회사 이름들" 안내가 있으며, 열을 줄였으면 A6의 안내도 인쇄된다(B1, B4) |
   | M5 | 팝업에서 이미 모두 선택했거나 모두 해제한 업권은 그 버튼이 비활성이고, 버튼을 클릭한 뒤 포커스가 같은 업권의 다른 버튼에 있다(2-3절) |
2. 고치기 전 빌드에 `check67.py --is-before`: `고치기 전 빌드의 기대와 다른 항목: 없음`, 종료 코드 0(T1, T2, T5, P1, P2, S1만 실패. 점검이 고치기 전 문제를 잡는지 보는 확인입니다).
3. `python proto_src/console4/terms_check.py --built`의 출력이 `원본 검사: console4 0건, graph 0건, 빌드 HTML 0건`입니다.
4. 고친 내용을 커밋한 뒤 재조립하고 재빌드해도 `git status`에 변경이 없습니다.
5. `git diff origin/main --stat`에 4절의 수정 가능 파일만 있고, 기록(6절)과 PR 글을 적었습니다.
6. (Claude 검수) `check67.py` 재실행(`--all-bases` 포함), 직접 확인 항목 M1~M5의 재확인, 재조립과 재빌드 결과의 바이트 비교, `pytest` 전체, `proto_src/console4/shoot.py`, `graph_check.py`, 다크 모드와 실제 인쇄 미리보기 확인.

## 3. 알림 (고치지 않아도 됩니다)

의견이 있으면 PR 글의 "알림에 대한 의견"에 적습니다. 코드에 넣으려면 먼저 PR 글에 제안으로 적습니다(사용자와 정합니다).

1. **전체 열 인쇄의 쪽수**: 참고 수정안으로 처음 여는 기준 종형의 담보 전부를 전체 열로 인쇄하면 20개 기관 자료에서 91쪽, 8개사 자료에서 32쪽입니다. 비교 요약지 타사만이면 19쪽과 16쪽입니다. 대분류 필터를 함께 쓰면 줄어듭니다. 인쇄 전에 쪽수를 알리는 안내는 넣지 않았습니다.
2. **인쇄 머리글**: 20개 기관에서는 인쇄 머리글의 비교 대상 종형 나열이 가로 기준 6행입니다. 자료 쪽 문장이라 이번에 줄이지 않습니다.
3. **가입금액 기준 보장금액 표**: 같은 창의 아래쪽 표도 타사 19곳이 모두 열로 나옵니다. 이 요청의 범위가 아닙니다.
4. **"이전 회사 열"과 "다음 회사 열" 버튼**: 한 번에 440px(폭 640px 이하는 200px)씩 이동해 열 경계와 맞지 않습니다. 지금 동작 그대로 두었습니다.
5. **폭 1280px 미만의 우체국 열**: 고정하지 않으므로 옆으로 스크롤하면 우체국 열이 화면 밖으로 나갑니다. 비교 요약지 타사만 표시하면 이동 거리가 짧아집니다.

## 4. 고치지 않을 것, 수정할 수 있는 파일과 금지 파일

- **고치지 않을 것**: 2-6절의 화면, 기존 문구 키의 글, 자료의 문장과 비교 결과, 3절의 알림 항목. 색과 화면 글자 크기를 새로 정하지 않고 기존 CSS 변수를 씁니다.
- **수정 가능**: `proto_src/console4/tab4.src.js`, `tab4.css`, `core.js`, `style.css`, 재조립 결과 `proto_src/console4/tab4.js`(`gen_cover.py --assemble`로만), 빌드 산출물 `site/proto/console4.html`(`build.py`로만), 기록 `docs/antigravity_log.md`.
- **수정 금지**:
  - `tab1`, `tab2`, `tab3`, `tab5`, `tab6`의 js 와 css, `tpl.html`
  - `src/` 전부(회사 목록 `config.SCREEN_ORGS` 포함), `scripts/`, `tests/`, `data/`
  - 화면 자료: `proto_src/console4/*.json`, `tab3.js`의 자료 행, `proto_src/graph/graph.json`
  - 규약과 점검 도구: `proto_src/console4/API.md`(Claude가 머지 때 고칩니다), `terms_check.py`, `graph_check.py`, `shoot.py`, `build.py`, `gen_cover.py`, `proto_src/graph/`의 파일
  - 덱과 작품설명서: `proto_src/deck/`, `proto_src/form/`, `site/deck/`
  - 가이드: `docs/실무활용_가이드.md`, `docs/guide_assets/`, `site/guide/`
  - `docs/`(기록 파일 제외)와 `site/`의 다른 파일
- 고치기 전 빌드, 20개 기관 빌드, 점검 스크립트, 측정 결과는 `out/`(git 제외)에 두고 커밋하지 않습니다.
- **다른 요청과의 관계**: 관계 그래프 요청(68번)과는 화면 소스가 겹치지 않습니다. 빌드 산출물과 기록 파일만 겹치므로 뒤에 머지하는 쪽이 0절 5번대로 재빌드합니다.

## 5. 확인 방법

명령은 bash 기준입니다. PowerShell에서는 `export PYTHONPATH=src` 대신 `$env:PYTHONPATH='src'`, `mkdir -p <폴더>` 대신 `New-Item -ItemType Directory -Force <폴더>`, `rm -rf <폴더>` 대신 `Remove-Item -Recurse -Force <폴더>`(폴더가 없으면 생략), `cp -r <원본> <대상>` 대신 `Copy-Item -Recurse <원본> <대상>`을 씁니다. `A && B`는 Windows PowerShell 5.1에서 구문 오류이므로 두 명령을 한 행씩 따로 실행합니다(PowerShell 7 이상에서는 그대로 실행됩니다).

### 5-1. 재조립과 빌드

```bash
export PYTHONPATH=src
python proto_src/console4/gen_cover.py --assemble   # tab4.src.js 를 고쳤으면 먼저 tab4.js 를 재조립한다
python proto_src/console4/build.py                  # 커밋되는 기본 빌드 site/proto/console4.html
```

- `tab4.src.js`를 고치고 재조립을 빠뜨리면 빌드가 "tab4.js 가 cover.json 과 tab4.src.js 를 합친 것과 다르다"로 멈춥니다.
- `gen_cover.py`는 반드시 `--assemble`을 붙이고, `scripts/export_app_data.py`는 반드시 `--out`으로 `out/` 아래를 줍니다. 붙이지 않으면 커밋되는 화면 자료를 다시 만들려고 합니다.

### 5-2. 스크립트 준비

- 부록 B의 전문을 `out/check67.py`로 저장합니다. Playwright(Chromium)를 쓰고, 인쇄 PDF의 글자를 읽는 데 `pdfplumber`나 `pdftotext` 가운데 하나가 필요합니다. 둘 다 없으면 P2가 실패로 나오므로 `python -m pip install pdfplumber`로 설치합니다.
- 항목마다 `항목: 실패 N` 한 행을 출력하고 실패가 있으면 아래에 6건까지 적습니다. 그 뒤에 측정값, `항목별 실패:` 행, 마지막 행 `실패 N`이 나옵니다. 실패가 있으면 종료 코드 1, 두 빌드의 화면 자료가 다르면 종료 코드 2입니다.
- 한 번 실행에 Claude 쪽 서버에서 3~6분이 걸렸습니다. 고치는 동안에는 `--sizes 1366x768,1280x600`으로 해상도를 줄여 확인하고, 마지막에 전체 해상도로 실행합니다.

### 5-3. 실행 예

2026-12-29에 Claude 쪽 서버에서 아래 빌드 명령을 이 형태로 실행해 확인했습니다.

```bash
export PYTHONPATH=src

# 1. 코드를 고치기 전: 고치기 전 빌드
mkdir -p out/before
python proto_src/console4/build.py out/before/console4.html          # 고치기 전 기본 빌드(커밋된 site/proto/console4.html 과 같은 바이트)
# 커밋된 화면이 아직 20개 기관이 아니면 20개 기관 빌드도 만든다
rm -rf out/before_all && mkdir -p out/before_all && cp -r proto_src/console4 out/before_all/console4
python scripts/export_app_data.py --out out/before_all/console4 --orgs all
python proto_src/graph/build_data.py out/before_all/console4/graph.json --orgs all
python proto_src/console4/build.py out/before_all/console4.html --src out/before_all/console4
python out/check67.py --html out/before/console4.html --is-before
python out/check67.py --html out/before_all/console4.html --is-before

# 2. 2절을 고친 뒤
python proto_src/console4/gen_cover.py --assemble
python proto_src/console4/build.py
# 커밋된 화면이 이미 20개 기관이면 아래 after_all 빌드 네 행과 c67_all 행을 생략하고, c67.json 행에 --shots out/c67_shots 를 붙인다
rm -rf out/after_all && mkdir -p out/after_all && cp -r proto_src/console4 out/after_all/console4
python scripts/export_app_data.py --out out/after_all/console4 --orgs all
python proto_src/graph/build_data.py out/after_all/console4/graph.json --orgs all
python proto_src/console4/build.py out/after_all/console4.html --src out/after_all/console4
python out/check67.py --html site/proto/console4.html --before out/before/console4.html --out out/c67.json
python out/check67.py --html out/after_all/console4.html --before out/before_all/console4.html --out out/c67_all.json --shots out/c67_shots
python proto_src/console4/terms_check.py --built

# 3. 커밋한 뒤
python proto_src/console4/gen_cover.py --assemble && python proto_src/console4/build.py
git status --short                                                    # 출력이 없어야 한다
git diff origin/main --stat                                           # 4절의 수정 가능 파일만
```

작업 중에 `origin/main`의 화면 자료가 바뀌어 고치기 전 빌드를 새 자료로 다시 만들 때(고친 코드는 그대로 두고 `origin/main`의 화면 소스를 따로 꺼내 빌드합니다. 20개 기관 빌드가 필요하면 `out/before/src/proto_src/console4`를 `out/before_all/console4`로 복사한 뒤 위의 세 명령을 실행합니다):

```bash
rm -rf out/before && mkdir -p out/before/src
git archive --format=tar --output=out/before/src.tar origin/main proto_src/console4 proto_src/graph/graph.json
tar -xf out/before/src.tar -C out/before/src
cp out/before/src/proto_src/graph/graph.json out/before/src/proto_src/console4/graph.json
python proto_src/console4/build.py out/before/console4.html --src out/before/src/proto_src/console4
```

### 5-4. 지금 값

Claude 쪽 서버에서 2026-12-29에 측정했습니다. 기본 빌드는 8개사(자료 시각 2026-12-27 09:18), 20개 기관 빌드는 `--orgs all`(자료 시각 2026-12-29 09:23)입니다. **자료가 바뀌면 달라질 수 있는 값**입니다. 자료가 달라져도 고친 빌드의 `실패 0`과 고치기 전 빌드의 `기대와 다른 항목: 없음`은 지켜야 합니다.

| 빌드 | 크기(바이트) | sha256 앞 16글자 |
| --- | --- | --- |
| 고치기 전 기본 빌드(커밋된 `site/proto/console4.html`과 같음) | 31,020,228 | `edb7695763685cec` |
| 고치기 전 20개 기관 빌드 | 55,657,969 | `bc03953c1f4d3832` |
| 참고 수정안 기본 빌드 | 31,031,310 | `7385a1b25d833231` |
| 참고 수정안 20개 기관 빌드 | 55,669,051 | `ed6be5c7604927dc` |

항목별 실패 수:

| 항목 | 고치기 전 기본 | 고치기 전 20개 기관 | 참고 수정안 기본 | 참고 수정안 20개 기관 |
| --- | --- | --- | --- | --- |
| T1 | 5 | 5 | 0 | 0 |
| T2 | 40 | 40 | 0 | 0 |
| T3 | 0 | 0 | 0 | 0 |
| T4 | 0 | 0 | 0 | 0 |
| T5 | 2 | 2 | 0 | 0 |
| T6 | 0 | 0 | 0 | 0 |
| T7 | 0 | 0 | 0 | 0 |
| T8 | 0 | 0 | 0 | 0 |
| P1 | 7 | 7 | 0 | 0 |
| P2 | 14 | 16 | 0 | 0 |
| S1 | 18 | 18 | 0 | 0 |
| S2 | 0 | 0 | 0 | 0 |
| V1 | 0 | 0 | 0 | 0 |
| R1 | 비교하지 않음 | 비교하지 않음 | 0 | 0 |
| R2 | 비교하지 않음 | 비교하지 않음 | 0 | 0 |
| K | 0 | 0 | 0 | 0 |
| 합계 | 86 | 88 | 0 | 0 |

고치기 전 20개 기관 빌드의 출력(`--is-before`. 항목마다 첫 실패만 옮겼습니다):

```text
자료 2026-12-29 09:23, 타사 19곳(생명보험 10, 손해보험 9), 기준 종형 32개, 대표 기준 종형 3개
(R1, R2 는 --before 가 없어 비교하지 않음)
T1: 실패 5  (고치기 전 빌드에서는 실패가 정상)
     간편한건강보험 2606 2종(간편가입325): 회사 열 선택이 없음
T2: 실패 40  (고치기 전 빌드에서는 실패가 정상)
     1920x1080 간편한건강보험 2606 2종(간편가입325) all 스크롤 25%: 고정 열이 화면 밖(담보 0, 우체국 -1070, 비교 결과 0)
T3: 실패 0
T4: 실패 0
T5: 실패 2  (고치기 전 빌드에서는 실패가 정상)
     간편한건강보험 2606 2종(간편가입325): 요약지 타사만 표시할 때 안내에 19, 3 이 없음("")
T6: 실패 0
T7: 실패 0
T8: 실패 0
P1: 실패 7  (고치기 전 빌드에서는 실패가 정상)
     간편한건강보험 2606 2종(간편가입325), 인쇄 sum: 1번째 표가 쪽 폭을 6779px 넘음
P2: 실패 16  (고치기 전 빌드에서는 실패가 정상)
     간편한건강보험 2606 2종(간편가입325), 인쇄 sum: PDF 에 없는 타사 17곳(한화생명, 흥국화재, 흥국생명)
S1: 실패 18  (고치기 전 빌드에서는 실패가 정상)
     간편한건강보험 2606 2종(간편가입325): life none 버튼을 클릭할 수 없음
S2: 실패 0
V1: 실패 0
R1: 실패 0
R2: 실패 0
K: 실패 0
항목별 실패: T1 5, T2 40, T3 0, T4 0, T5 2, T6 0, T7 0, T8 0, P1 7, P2 16, S1 18, S2 0, V1 0, R1 0, R2 0, K 0 (194초)
고치기 전 빌드의 기대와 다른 항목: 없음
실패 88
```

참고 수정안 20개 기관 빌드의 출력(`--before`):

```text
자료 2026-12-29 09:23, 타사 19곳(생명보험 10, 손해보험 9), 기준 종형 32개, 대표 기준 종형 3개
T1: 실패 0
T2: 실패 0
T3: 실패 0
T4: 실패 0
T5: 실패 0
T6: 실패 0
T7: 실패 0
T8: 실패 0
P1: 실패 0
P2: 실패 0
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
     고치기 전 빌드와 비교한 글 45개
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
항목별 실패: T1 0, T2 0, T3 0, T4 0, T5 0, T6 0, T7 0, T8 0, P1 0, P2 0, S1 0, S2 0, V1 0, R1 0, R2 0, K 0 (332초)
실패 0
```

- `--all-bases --sizes 1366x768`(표 항목을 기준 종형 32개 모두에서 확인)도 참고 수정안의 두 빌드에서 `실패 0`이었습니다.
- 점검이 잘못된 구현을 잡는지 보려고 참고 수정안을 일부러 두 가지로 바꿔 실행했습니다. 비교 결과 열과 필터를 표시한 열 기준으로 바꾸면 T4가, 표 구조를 표시한 열 수로 정하고 업권 버튼이 다른 업권까지 바꾸게 하면 T6과 S1이 실패로 나왔습니다.
- 용어 검사(`terms_check.py --built`), 참고 수정안 기본 빌드: `원본 검사: console4 0건, graph 0건, 빌드 HTML 0건`.
- `tests/test_console4_build.py`, 참고 수정안을 적용한 작업 폴더: `19 passed`.
- 참고 수정안을 커밋한 뒤 재조립하고 재빌드했을 때 `git status`에 변경이 없었습니다.
- 다크 모드의 담보 비교표(1366x768)와 인쇄 PDF 일부는 캡처를 눈으로 확인했습니다. 실제 프린터와 브라우저의 인쇄 미리보기, Chromium 이 아닌 브라우저는 확인하지 않았습니다.

### 5-5. 하지 않는 확인

`pytest` 전체, `proto_src/console4/shoot.py` 전체(캡처 해상도 5개: 1920x1080, 1600x900, 1280x800, 1180x820, 380x780), `graph_check.py` 전체, 가이드 그림 캡처는 하지 않습니다. Claude가 검수에서 실행합니다. 회사 목록 변경과 화면 자료 재생성도 하지 않습니다.

## 6. 기록과 PR 글

- `docs/antigravity_log.md` 맨 아래에 "요청 67: 담보 비교표의 회사 열과 인쇄, 비교 타사 선택 팝업" 절을 날짜와 함께 추가합니다. 이전 절은 지우지 않습니다. 짧게 적습니다.
  - 고친 방법, 고친 파일, 부록 A의 참고 수정안과 다르게 한 것과 이유.
  - 작업할 때 커밋된 화면의 기관 수와 자료 시각.
  - `check67.py` 실행마다의 `항목별 실패:` 행과 마지막 행.
  - 용어 검사 결과, 커밋한 뒤 재빌드의 `git status`.
- PR 글에는 위 요약과 3절의 "알림에 대한 의견"을 적고, `--shots`로 만든 캡처 가운데 담보 비교표(1920x1080, 1366x768)와 비교 타사 선택 팝업, 인쇄 PDF 첫 쪽을 첨부합니다. 캡처와 PDF 는 커밋하지 않습니다.

## 부록 A. 참고 수정안 diff

화면 소스가 이 문서를 쓸 때의 `origin/main`과 같은 상태에서 `git apply --check`로 적용되는 것을 확인했습니다. 그대로 옮겨도 되고 더 나은 방법을 써도 됩니다(2-5절의 선택자는 지킵니다). 저장소 루트에서 `git apply`로 적용한 뒤 5-1절의 재조립과 재빌드를 실행합니다. 줄바꿈(CRLF, LF) 차이로 적용되지 않으면 2절대로 손으로 고칩니다. 재조립 결과 `tab4.js`와 빌드 산출물의 diff 는 넣지 않았습니다.

```diff
diff --git a/proto_src/console4/core.js b/proto_src/console4/core.js
index 919e28c..e44d91f 100644
--- a/proto_src/console4/core.js
+++ b/proto_src/console4/core.js
@@ -99,6 +99,8 @@
     peerLifeGroup: '생명보험',
     peerNonLifeGroup: '손해보험',
     peerCustomShortTpl: '선택 {n}개사',
+    peerGrpAll: '모두 선택',
+    peerGrpNone: '모두 해제',
     peerEmptyHint: '선택한 비교 범위에 해당하는 타사가 없습니다.',
     peerRestTpl: '{first} 외 {rest}개사',
     peerEtcTpl: '{names} 등 {total}개사',
@@ -769,6 +771,12 @@
     cvSumCellsTpl: '비교 결과 셀 {tot}개(담보 {rows}행, 타사 {peers}개사)',
     cvSumRestSuffixTpl: '셀은 {bothNone}',
     cvColSelectSr: '선택',
+    cvColsLabel: '표시할 회사 열',
+    cvColsSum: `${TERM.talk} 타사`,
+    cvColsPick: '회사별 선택',
+    cvColsNoteTpl: '비교 타사 {n}개사 가운데 {m}개사의 열을 표시합니다. 비교 결과 열, 집계, 차이 항목만 보기 필터는 {n}개사 전체 기준입니다.',
+    cvColsPrintTpl: '회사 열 {i}/{k}: {names}',
+    cvTwHintPin: '담보, 우체국, 비교 결과 열은 고정되고, 가운데 타사 열을 좌우로 스크롤해 확인합니다.',
     cvTblFoot: '같은 담보를 둘 다 가지면 대표 급부끼리 면책, 감액, 지급 형태로 비교하고, 한쪽에만 있으면 누구에게 없는지 적습니다. 대표 급부는 같은 담보의 급부 가운데 주급부, 금액이 큰 급부, 조건이 엄격한 급부 차례로 선택합니다. 담보 비교는 나이 조건 없이 대표 급부끼리 비교한 값이고, 기준 종형을 변경할 때만 다시 집계합니다. 지급액은 기준 가입금액에서의 금액이라 회사끼리 바로 비교하지 않습니다.',
 
     cvCopyJourneyTitle: '급부유형별 담보 현황(표준담보 수)',
@@ -4991,7 +4999,8 @@
     if (!el) return;
     const root = $('#print-root');
     root.innerHTML = `<div class="ph">${esc(S['고지'])}${o.card ? `<span class="mk">${esc(cp('printMark'))}</span>` : ''}<span class="sc">${esc(o.title ? o.title + ' / ' : '')}${esc(scopeLine({ card: !!o.card }))}</span></div>`;
-    root.appendChild(el.cloneNode(true));
+    const node = el.cloneNode(true);
+    root.appendChild((curT && typeof curT.printClone === 'function' && curT.printClone(node, el, o)) || node);
     document.body.classList.add('printing');
     const done = () => { document.body.classList.remove('printing'); root.innerHTML = ''; window.removeEventListener('afterprint', done); };
     window.addEventListener('afterprint', done);
@@ -5218,12 +5227,19 @@
       { k: 'life', t: cp('peerLifeGroup'), list: peerPool().filter(o => orgSector(o) === 'life') },
       { k: 'nonlife', t: cp('peerNonLifeGroup'), list: peerPool().filter(o => orgSector(o) === 'nonlife') },
     ].filter(g => g.list.length > 0);
+    // 업권별 모두 선택과 모두 해제. 회사 직접 선택 상태에서만 표시한다
+    const grpBtns = g => {
+      if (st.peerScope !== 'custom') return '';
+      const nOn = g.list.filter(o => picked.has(o)).length;
+      return `<span class="peer-gb">${[['all', cp('peerGrpAll'), nOn === g.list.length], ['none', cp('peerGrpNone'), nOn === 0]].map(([v, tx, off]) =>
+        `<button type="button" class="peer-ga" data-peer-grp="${g.k}" data-v="${v}" aria-label="${esc(`${g.t} ${tx}`)}"${off ? ' disabled' : ''}>${esc(tx)}</button>`).join('')}</span>`;
+    };
     return `<div class="help-h"><span>${esc(cp('peerTitle'))}</span><button type="button" class="help-x" data-help-close="1" aria-label="${esc(cp('legendCloseAria'))}"><svg width="11" height="11" viewBox="0 0 14 14" aria-hidden="true"><path d="M1 1l12 12M13 1L1 13" stroke="currentColor" stroke-width="1.8"/></svg></button></div>
       <div class="peer-modes" role="radiogroup" aria-label="${esc(cp('peerTitle'))}">
         ${modes.map(m => `<button type="button" class="peer-m${st.peerScope === m.v ? ' is-on' : ''}" role="radio" aria-checked="${st.peerScope === m.v}" data-peer-mode="${m.v}">${esc(m.t)}</button>`).join('')}
       </div>
       <div class="peer-orgs${st.peerScope === 'custom' ? ' is-custom' : ''}">
-        ${groups.map(g => `<div class="peer-grp"><div class="peer-gh">${esc(g.t)} (${g.list.length})</div><div class="peer-gl">${g.list.map(code => {
+        ${groups.map(g => `<div class="peer-grp"><div class="peer-gh"><span>${esc(g.t)} (${g.list.length})</span>${grpBtns(g)}</div><div class="peer-gl">${g.list.map(code => {
           const on = st.peerScope === 'custom' ? picked.has(code) : activePeerOrgs().includes(code);
           return `<button type="button" class="peer-chk${on ? ' is-on' : ''}" data-peer-org="${esc(code)}" aria-pressed="${on}"><i></i><span>${esc(orgShort(code))}</span></button>`;
         }).join('')}</div></div>`).join('')}
@@ -5762,6 +5778,21 @@
       if (pop && !pop.hidden) { pop.innerHTML = renderPeerPopBody(); positionPop(pop, helpAnchor || pb || $('#peer-tgl')); }
       return;
     }
+    const pg = e.target.closest('[data-peer-grp]');
+    if (pg) {
+      e.stopPropagation();
+      const sec = pg.dataset.peerGrp, v = pg.dataset.v;
+      const grpSet = new Set(peerPool().filter(o => orgSector(o) === sec));
+      const cur = new Set(st.peerPick || []);
+      set({ peerScope: 'custom', peerPick: PEER_ORGS.filter(o => (grpSet.has(o) ? v === 'all' : cur.has(o))) }, { keepPop: true });
+      const pop = $('#help-pop');
+      if (pop && !pop.hidden) {
+        pop.innerHTML = renderPeerPopBody();
+        const nb = $(`[data-peer-grp="${sec}"]:not(:disabled)`, pop);   // 클릭한 버튼은 비활성이 되므로 같은 업권의 다른 버튼에 포커스를 둔다
+        if (nb) nb.focus({ preventScroll: true });
+      }
+      return;
+    }
     const po = e.target.closest('[data-peer-org]');
     if (po) {
       e.stopPropagation();
diff --git a/proto_src/console4/style.css b/proto_src/console4/style.css
index 4d7beea..79e0f3b 100644
--- a/proto_src/console4/style.css
+++ b/proto_src/console4/style.css
@@ -1052,7 +1052,11 @@ body.ev-open .toast{bottom:calc(var(--sheet-h) + 24px)}
 .peer-m.is-on{background:var(--slate);color:var(--on-slate);border-color:transparent}
 /* 380px 에서도 업권 2열 격자로 19곳이 한 화면에 모두 보이게 유지한다 */
 .peer-orgs{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px;padding-top:8px;border-top:1px solid var(--line)}
-.peer-gh{font:600 13px/1.2 var(--f-ko);color:var(--ink-2);margin-bottom:5px}
+.peer-gh{display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:4px 8px;font:600 13px/1.2 var(--f-ko);color:var(--ink-2);margin-bottom:5px}
+.peer-gb{display:inline-flex;gap:4px}
+.peer-ga{height:24px;padding:0 7px;border:1px solid var(--line-2);background:var(--white);color:var(--ink-0);font:600 13px/1 var(--f-ko);white-space:nowrap}
+.peer-ga:hover:not(:disabled){background:var(--hover)}
+.peer-ga:disabled{opacity:.45;cursor:default}
 .peer-gl{display:flex;flex-direction:column;gap:3px}
 .peer-chk{display:flex;align-items:center;gap:6px;min-height:28px;padding:3px 8px;border:1px solid var(--line-2);
   background:var(--white);color:var(--ink-1);font:400 13px/1.2 var(--f-ko);text-align:left}
diff --git a/proto_src/console4/tab4.css b/proto_src/console4/tab4.css
index c5c159d..8ad956f 100644
--- a/proto_src/console4/tab4.css
+++ b/proto_src/console4/tab4.css
@@ -233,6 +233,14 @@
 :is(.cv-modal-root,#print-root) .cv-cnt{margin-left:auto;font:400 13px/1.4 var(--f-body);color:var(--ink-1)}
 :is(.cv-modal-root,#print-root) .cv-sum{display:flex;flex-wrap:wrap;align-items:center;gap:6px 8px;padding:0 20px 10px;font:400 13px/1.5 var(--f-body);color:var(--ink-1)}
 :is(.cv-modal-root,#print-root) .cv-sum b{font:600 14px/1 var(--f-num);color:var(--ink-0);margin-right:8px}
+:is(.cv-modal-root,#print-root) .cv-cols{display:flex;flex-direction:column;gap:6px;padding:0 20px 10px}
+:is(.cv-modal-root,#print-root) .cv-cols[hidden],:is(.cv-modal-root,#print-root) .cv-cols [hidden]{display:none}
+.cv-modal-root .cv-cols .cv-seg{align-items:center}
+.cv-modal-root .cv-cols .cv-sb[aria-expanded="true"]{background:var(--hover)}
+.cv-modal-root .cv-cols .cv-sb:disabled{cursor:default}
+.cv-modal-root .cv-cols-l{min-width:58px;margin-right:6px;font:600 13px/1.3 var(--f-ko);color:var(--ink-1)}
+.cv-modal-root .cv-cols-list{display:flex;flex-direction:column;gap:6px;padding:8px 0;border-top:1px solid var(--line);border-bottom:1px solid var(--line)}
+:is(.cv-modal-root,#print-root) .cv-cols-note{margin:0;font:400 13px/1.5 var(--f-body);color:var(--ink-1);word-break:keep-all}
 #data-modal .cv-tw-bar{position:sticky;top:-18px;z-index:6;display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:6px 12px;
   padding:6px 16px;background:var(--cv-sticky-bg);border-top:1px solid var(--line-2);border-bottom:1px solid var(--line-2);font:600 13px/1.3 var(--f-ko);color:var(--ink-0)}
 #data-modal .cv-tw-bar[hidden]{display:none!important}
@@ -280,6 +288,12 @@
 #data-modal .cv-t :is(th,td).cv-c + :is(th,td).cv-vd{border-left:2px solid var(--ink-3)}
 #data-modal .cv-t :is(th,td).cv-vd + :is(th,td).cv-vd{border-left:1px solid var(--line-2)}
 #data-modal .cv-t thead tr.cv-h2 th{border-bottom:2px solid var(--line-2)}
+/* 우체국 열 고정: 담보 열 바로 오른쪽. 테두리가 합쳐진 표라 고정 셀의 테두리는 따라오지 않아 오른쪽 선을 배경으로 그린다. 폭 1280px 미만과 터치 기기에서는 고정 열이 화면을 다 차지하지 않게 고정하지 않는다 */
+@media (min-width:1280px) and (hover:hover) and (pointer:fine){
+  #data-modal .cv-t.is-many-orgs :is(th,td).cv-c.k0{position:sticky;left:calc(var(--cv-n-w,178px) - 1px);z-index:2;max-width:250px;background:linear-gradient(var(--ink-3),var(--ink-3)) right/2px 100% no-repeat,linear-gradient(var(--hover),var(--hover)),var(--cv-sticky-bg)}
+  #data-modal .cv-t.is-many-orgs thead th.cv-c.k0{z-index:3}
+  #data-modal .cv-t.is-many-orgs tr.pick:hover td.cv-c.k0{background:linear-gradient(var(--ink-3),var(--ink-3)) right/2px 100% no-repeat,var(--cv-sticky-hover)}
+}
 @media (max-width:1279px){
   #data-modal .cv-t.is-compact-orgs :is(th.cv-n,td.cv-n){position:sticky;left:0;z-index:3;background:var(--cv-sticky-bg);min-width:140px;max-width:180px}
   #data-modal .cv-t.is-compact-orgs thead th.cv-n{z-index:4}
@@ -486,6 +500,9 @@
 :is(#z-right,.ev) .rl-lb.rep{border-width:2px;border-color:var(--ink-0)}
 
 @media print{
+  /* 담보 비교표는 A4 가로로 인쇄한다. 머리글(.ph)과 같은 쪽에서 시작하게 #print-root 전체에 적용한다 */
+  @page cover-table{size:A4 landscape;margin:14mm}
+  #print-root:has(> #cover-table){page:cover-table}
   #print-root .cvj-w,#print-root .cv-tw,#print-root .cv-pd-t{overflow:visible;margin:0;padding:0}
   #print-root .cvj,#print-root .cvj-zero-grid{min-width:0;grid-template-columns:110px repeat(calc(var(--cvj-n,5) + 1),minmax(0,1fr))}
   #print-root .cvj.is-wide-jr,#print-root .cvj.is-wide-jr .cvj-zero-grid{grid-template-columns:102px repeat(var(--cvj-n,5),minmax(0,1fr)) 74px;gap:2px}
@@ -502,8 +519,22 @@
   #print-root .cvj.is-wide-jr .cvj-all .cvj-l2{line-height:1.25;word-break:keep-all}
   #print-root .cvj.is-wide-jr .cvj-all .cvj-b b{text-align:right}
   #print-root .cvj-ch,#print-root .cv-ch,#print-root .lrow-chev,#print-root .cv-tools{display:none!important}
-  #print-root .cv-t{min-width:0;font-size:10.5px}
+  #print-root .cv-t{width:100%;min-width:0;table-layout:fixed;font-size:10.5px}
   #print-root .cv-t th,#print-root .cv-t td{padding:3px 5px}
+  #print-root .cv-t thead th{white-space:normal;word-break:keep-all}
+  #print-root .cv-t :is(th,td).cv-n{width:16%;min-width:0}
+  #print-root .cv-t :is(th,td).cv-c{width:auto;min-width:0}
+  #print-root .cv-t :is(th,td).cv-vd{width:12%;min-width:0}
+  #print-root .cv-t :is(th,td).cv-vd-sticky{width:23%}
+  #print-root .cv-t .rchev{display:none}
+  #print-root .cv-t td.cv-n .nm,#print-root .cv-t td.cv-n .sub,#print-root .cv-t thead .sub,#print-root .cv-v,#print-root .cv-v.hd span,
+  #print-root .cv-x,#print-root .cv-both,#print-root .cv-vds-it,#print-root .cv-vds-o,#print-root .cv-t .vd,#print-root .cv-t .tag{font-size:10.5px}
+  #print-root .cv-v{grid-template-columns:minmax(min-content,1.1fr) auto minmax(min-content,.9fr);gap:1px 6px}
+  #print-root .cv-t :is(.vd,.tag){max-width:100%;height:auto;min-height:0;padding:1px 4px;white-space:normal;line-height:1.3}
+  #print-root .cv-t tr.cv-gh :is(th,.num){color:var(--ink-0)}
+  #print-root :is(.cv-t,.cv-sum) .vd-worse{-webkit-print-color-adjust:exact;print-color-adjust:exact}
+  #print-root .cv-pt + .cv-pt{break-before:page}
+  #print-root .cv-pt-h{margin:0 0 4px;font:600 12px/1.5 var(--f-body)}
   #print-root .lrow-hit{display:none}
   #print-root tr,#print-root li{break-inside:avoid}
 }
diff --git a/proto_src/console4/tab4.src.js b/proto_src/console4/tab4.src.js
index 355e956..ba2927e 100644
--- a/proto_src/console4/tab4.src.js
+++ b/proto_src/console4/tab4.src.js
@@ -2340,71 +2340,113 @@ function stickyVerdictCellHTML(r, m, pIdxs) {
   return `<span class="cv-vds-list is-wrap">${parts.join(' ')}</span>`;
 }
 
-function tableRows(c) {
-  const m = model(c.baseId);
+/* 담보 비교표의 회사 열. 열 선택은 표시하는 열만 바꾼다. 비교 결과 열, 집계, 차이 항목만 보기 필터, 표 복사, 표 구조(many)는
+   상단에서 선택한 비교 타사 전체(peerIdxOf)를 그대로 쓴다. */
+let colMode = 'sum';      // sum(비교 요약지 타사), all, life, nonlife, pick(회사별 선택)
+let colPick = [];         // colMode 가 pick 일 때 표시할 기관코드
+let colOpen = false;      // 회사별 선택 목록을 펼쳤는지
+const PRINT_ORGS = 4;     // 인쇄할 때 표 하나에 넣는 타사 열 수(A4 가로)
+function colState(m, c) {
   const pIdxs = peerIdxOf(m, c);
-  const colIdxs = [0].concat(pIdxs.map(i => i + 1));
-  const manyOrgs = colIdxs.length >= 4;
-  const colSpan = manyOrgs ? (2 + colIdxs.length) : (2 + colIdxs.length + pIdxs.length);
+  const by = fn => pIdxs.filter(i => fn(orgOf(m.cols[i + 1])));
+  const sum = new Set(c.summaryPeerOrgs || []), pick = new Set(colPick);
+  const sets = { sum: by(o => sum.has(o)), all: pIdxs, life: by(o => txt.orgSector(o) === 'life'), nonlife: by(o => txt.orgSector(o) === 'nonlife'), pick: by(o => pick.has(o)) };
+  const many = pIdxs.length >= 3;
+  let mode = many ? [colMode, 'sum', 'all'].find(k => sets[k].length) || 'all' : 'all';
+  if (sets[mode].length === pIdxs.length) mode = 'all';
+  const modes = ['sum', 'all', 'life', 'nonlife'].filter(k => k === 'all' || (sets[k].length && sets[k].length < pIdxs.length));
+  return { pIdxs, many, mode, modes, idxs: sets[mode] };
+}
+function colsNote(cs) {
+  return cs.idxs.length < cs.pIdxs.length ? t('cvColsNoteTpl', { n: cs.pIdxs.length, m: cs.idxs.length }) : '';
+}
+function colsHTML(m, cs) {
+  if (!cs.many) return '<div class="cv-cols" id="cv-cols" hidden></div>';
+  const names = { sum: t('cvColsSum'), all: t('peerAll'), life: t('peerLife'), nonlife: t('peerNonLife') };
+  const on = new Set(cs.idxs);
+  const chipBtn = i => {
+    const o = orgOf(m.cols[i + 1]), isOn = on.has(i);
+    return `<button type="button" class="cv-sb" data-act="cv-col-org" data-v="${esc(o)}" aria-pressed="${isOn}"${isOn && on.size === 1 ? ' disabled' : ''}>${esc(orgN(m.cols[i + 1]))}</button>`;
+  };
+  const grps = [['life', t('peerLifeGroup')], ['nonlife', t('peerNonLifeGroup')]]
+    .map(([k, nm]) => [nm, cs.pIdxs.filter(i => txt.orgSector(orgOf(m.cols[i + 1])) === k)]).filter(x => x[1].length);
+  const note = colsNote(cs);
+  return `<div class="cv-cols" id="cv-cols">
+    <div class="cv-seg no-print" role="group" aria-label="${esc(t('cvColsLabel'))}"><span class="cv-cols-l">${esc(t('cvColsLabel'))}</span>
+      ${cs.modes.map(k => `<button type="button" class="cv-sb" data-act="cv-col-mode" data-v="${k}" aria-pressed="${cs.mode === k}">${esc(names[k])}</button>`).join('')}
+      <button type="button" class="cv-sb" data-act="cv-col-open" aria-expanded="${colOpen}" aria-controls="cv-cols-list">${esc(t('cvColsPick'))}</button></div>
+    <div class="cv-cols-list no-print" id="cv-cols-list"${colOpen ? '' : ' hidden'}>${grps.map(([nm, xs]) => `<div class="cv-seg" role="group" aria-label="${esc(nm)}"><span class="cv-cols-l">${esc(nm)}</span>${xs.map(chipBtn).join('')}</div>`).join('')}</div>
+    <p class="cv-cols-note" aria-live="polite"${note ? '' : ' hidden'}>${esc(note)}</p>
+  </div>`;
+}
+/* idxs: 표시할 타사 열, withVd: 비교 결과 열을 넣는지(인쇄에서 나눈 표는 마지막 표에만 넣는다) */
+function tableHead(m, cs, idxs, withVd) {
+  const colIdxs = [0].concat(idxs.map(i => i + 1));
+  const head2 = '<span class="cv-v hd"><span class="pv">지급</span><span class="wv">면책</span><span class="rv">감액</span></span>';
+  const orgThs = colIdxs.map(k => { const v = m.cols[k]; return `<th scope="col" class="cv-c k${k}" title="${esc(fullN(v))}">${esc(orgN(v))} <span class="sub">${esc(txt.shortName(kindN(v)).short)}</span>${k ? '' : ' ' + ui.tag('기준')}</th>`; }).join('');
+  let vdThs = '';
+  if (withVd && cs.many) vdThs = '<th scope="col" class="cv-vd cv-vd-sticky" rowspan="2">비교 결과<br><span class="sub">우체국 기준</span></th>';
+  else if (withVd) vdThs = `${cs.pIdxs.map(i => { const v = m.cols[i + 1]; return `<th scope="col" class="cv-vd" rowspan="2">${esc(t('cvPeerCmpTpl', { peer: txt.josa(orgN(v), '과') }))}<br><span class="sub">우체국 기준</span></th>`; }).join('')}<th rowspan="2" class="cv-ch"><span class="sr">${esc(t('cvColSelectSr'))}</span></th>`;
+  return `<thead><tr><th scope="col" rowspan="2" class="cv-n">담보</th>${orgThs}
+        ${vdThs}</tr>
+        <tr class="cv-h2">${colIdxs.map(k => `<th scope="col" class="cv-c k${k}">${head2}</th>`).join('')}</tr></thead>`;
+}
+function tableRows(c, m, cs, idxs = cs.idxs, withVd = true) {
+  const pIdxs = cs.pIdxs;
+  const colIdxs = [0].concat(idxs.map(i => i + 1));
+  const colSpan = 1 + colIdxs.length + (!withVd ? 0 : cs.many ? 1 : pIdxs.length + 1);
   let rows = m.rows;
   if (fGroup) rows = rows.filter(r => r.major === fGroup);
   if (diffOnly) rows = rows.filter(r => pIdxs.some(i => { const v = verdFor(r, m, i, pIdxs); return v && v.kind !== 'same'; }));
   let html = '', last = '';
   const cnt = {};
   rows.forEach(r => { cnt[r.major] = (cnt[r.major] || 0) + 1; });
-  const pSet = new Set(c.activePeerOrgs || []);
+  const vdTds = r => {
+    if (!withVd) return '';
+    if (cs.many) return `<td class="cv-vd cv-vd-sticky">${stickyVerdictCellHTML(r, m, pIdxs)}${ui.RCHEV}</td>`;
+    return `${pIdxs.map(i => { const v = verdFor(r, m, i, pIdxs); return `<td data-l="${esc(t('cvPeerCmpTpl', { peer: txt.josa(orgN(m.cols[i + 1]), '과') }))}" class="cv-vd${v && v.kind === 'better' ? ' vl-better' : v && v.kind === 'worse' ? ' vl-worse' : ''}">${chip(v)}</td>`; }).join('')}
+        <td class="cv-ch" aria-hidden="true">${ui.IC.chevR}</td>`;
+  };
   rows.forEach(r => {
     if (r.major !== last) {
       last = r.major;
       html += `<tr class="cv-gh no-copy"><th colspan="${colSpan}" scope="colgroup"><span class="cv-gh-pin"><span class="cv-ghn">${esc(r.major)}</span> <span class="num">${cnt[r.major]}</span>${esc(t('cvRowUnit'))}</span></th></tr>`;
     }
-    if (manyOrgs) {
-      html += `<tr class="pick" data-pick="s:${esc(r.sid)}" tabindex="0" aria-label="${esc(`${stdN(r.sid)}. 근거 보기`)}">
+    html += `<tr class="pick" data-pick="s:${esc(r.sid)}" tabindex="0" aria-label="${esc(`${stdN(r.sid)}. 근거 보기`)}">
         <td class="cv-n"><span class="nm">${esc(stdN(r.sid))}</span><span class="sub">${esc(r.type)}</span></td>
         ${colIdxs.map(k => compCell(r, k, m.cols[k])).join('')}
-        <td class="cv-vd cv-vd-sticky">${stickyVerdictCellHTML(r, m, pIdxs)}${ui.RCHEV}</td></tr>`;
-    } else {
-      html += `<tr class="pick" data-pick="s:${esc(r.sid)}" tabindex="0" aria-label="${esc(`${stdN(r.sid)}. 근거 보기`)}">
-        <td class="cv-n"><span class="nm">${esc(stdN(r.sid))}</span><span class="sub">${esc(r.type)}</span></td>
-        ${colIdxs.map(k => compCell(r, k, m.cols[k])).join('')}
-        ${pIdxs.map(i => { const v = verdFor(r, m, i, pIdxs); return `<td data-l="${esc(t('cvPeerCmpTpl', { peer: txt.josa(orgN(m.cols[i + 1]), '과') }))}" class="cv-vd${v && v.kind === 'better' ? ' vl-better' : v && v.kind === 'worse' ? ' vl-worse' : ''}">${chip(v)}</td>`; }).join('')}
-        <td class="cv-ch" aria-hidden="true">${ui.IC.chevR}</td></tr>`;
-    }
+        ${vdTds(r)}</tr>`;
   });
-  return { html, n: rows.length, total: m.rows.length, manyOrgs };
+  return { html, n: rows.length, total: m.rows.length };
+}
+function twHint(tw) {
+  const tbl = tw && tw.querySelector('#cover-tbl');
+  const many = !!(tbl && tbl.classList.contains('is-many-orgs'));
+  const k0 = tbl && tbl.querySelector('thead th.k0');
+  if (many && k0 && getComputedStyle(k0).position === 'sticky') return t('cvTwHintPin');
+  return innerWidth <= 640 || !many
+    ? '담보 열은 고정되고, 회사 및 비교 결과 열을 좌우로 스크롤해 확인합니다.'
+    : '담보와 비교 결과 열은 고정되고, 가운데 회사 열을 좌우로 스크롤해 확인합니다.';
 }
 function tableHTML(c) {
   const m = model(c.baseId);
   const B = CV && CV.b[c.baseId];
   if (!m || !B) return `<section class="panel"><p class="placeholder">${esc(t('cvNoDataTable'))}</p></section>`;
-  const pIdxs = peerIdxOf(m, c);
-  const colIdxs = [0].concat(pIdxs.map(i => i + 1));
-  const manyOrgs = colIdxs.length >= 4;
-  const peerN = pIdxs.length;
+  const cs = colState(m, c);
+  const peerN = cs.pIdxs.length;
   const totCells = m.rows.length * peerN;
   const groups = [...new Set(m.rows.map(r => r.major))];
-  const tr = tableRows(c);
+  const tr = tableRows(c, m, cs);
   const { order, byName } = sumVerdictSummary(B, c);
   const chipNames = order.filter(nm => nm !== BOTH_NONE_TEXT);
   const sumChipsHTML = chipNames.map(nm => `${ui.verdict(chipKindByName(nm), nm)} <b class="num" data-sum-name="${esc(nm)}">${byName[nm] || 0}</b>`).join(' ');
-  const head2 = '<span class="cv-v hd"><span class="pv">지급</span><span class="wv">면책</span><span class="rv">감액</span></span>';
-  const twHintTxt = (innerWidth <= 640 || !manyOrgs)
-    ? '담보 열은 고정되고, 회사 및 비교 결과 열을 좌우로 스크롤해 확인합니다.'
-    : '담보와 비교 결과 열은 고정되고, 가운데 회사 열을 좌우로 스크롤해 확인합니다.';
   const scrollBarHTML = `<div class="cv-tw-bar no-print" id="cv-tw-bar" hidden>
-    <span class="cv-tw-hint" id="cv-tw-hint">${esc(twHintTxt)}</span>
+    <span class="cv-tw-hint" id="cv-tw-hint"></span>
     <span class="cv-tw-btns">
       <button type="button" class="btn sm ghost" id="cv-scroll-l" data-act="cv-scroll-l" disabled>${ui.IC.chevL}<span>이전 회사 열</span></button>
       <button type="button" class="btn sm ghost" id="cv-scroll-r" data-act="cv-scroll-r"><span>다음 회사 열</span>${ui.IC.chevR}</button>
     </span>
   </div>`;
-  const theadHTML = manyOrgs
-    ? `<thead><tr><th scope="col" rowspan="2" class="cv-n">담보</th>${colIdxs.map(k => { const v = m.cols[k]; return `<th scope="col" class="cv-c k${k}" title="${esc(fullN(v))}">${esc(orgN(v))} <span class="sub">${esc(txt.shortName(kindN(v)).short)}</span>${k ? '' : ' ' + ui.tag('기준')}</th>`; }).join('')}
-        <th scope="col" class="cv-vd cv-vd-sticky" rowspan="2">비교 결과<br><span class="sub">우체국 기준</span></th></tr>
-        <tr class="cv-h2">${colIdxs.map(k => `<th scope="col" class="cv-c k${k}">${head2}</th>`).join('')}</tr></thead>`
-    : `<thead><tr><th scope="col" rowspan="2" class="cv-n">담보</th>${colIdxs.map(k => { const v = m.cols[k]; return `<th scope="col" class="cv-c k${k}" title="${esc(fullN(v))}">${esc(orgN(v))} <span class="sub">${esc(txt.shortName(kindN(v)).short)}</span>${k ? '' : ' ' + ui.tag('기준')}</th>`; }).join('')}
-        ${pIdxs.map(i => { const v = m.cols[i + 1]; return `<th scope="col" class="cv-vd" rowspan="2">${esc(t('cvPeerCmpTpl', { peer: txt.josa(orgN(v), '과') }))}<br><span class="sub">우체국 기준</span></th>`; }).join('')}<th rowspan="2" class="cv-ch"><span class="sr">${esc(t('cvColSelectSr'))}</span></th></tr>
-        <tr class="cv-h2">${colIdxs.map(k => `<th scope="col" class="cv-c k${k}">${head2}</th>`).join('')}</tr></thead>`;
   return `${tableBand(c, m, byName, peerN)}<section class="panel tbl-wrap cv-tb" id="cover-table" aria-labelledby="cover-table-h">
     <div class="panel-h"><div><span class="k">${ui.scope('base')} 표준담보마다 대표 급부끼리, 우체국 기준</span><h2 id="cover-table-h">담보 비교표</h2></div>
       <div class="r"><span class="live">${ui.btn(t('cvCopyTableBtn'), { sm: true, ghost: true, icon: 'copy', attrs: 'data-act="cv-copy-table"' })}${ui.btn('인쇄', { sm: true, ghost: true, icon: 'print', attrs: 'data-print="cover-table" data-title="담보 비교표"' })}</span></div></div>
@@ -2417,13 +2459,47 @@ function tableHTML(c) {
       <span class="cv-cnt" aria-live="polite">${esc(tr.n === tr.total ? t('cvRowCntAllTpl', { total: tr.total }) : t('cvRowCntPartTpl', { total: tr.total, n: tr.n }))}</span>
     </div>
     <div class="cv-sum">${esc(t('cvSumCellsTpl', { tot: totCells, rows: m.rows.length, peers: peerN }))}: ${sumChipsHTML} <span class="note">나머지 <b class="num" data-sum-name="${esc(BOTH_NONE_TEXT)}">${byName[BOTH_NONE_TEXT] || 0}</b>${esc(t('cvSumRestSuffixTpl', { bothNone: App.label(BOTH_NONE_TEXT) }))}</span></div>
+    ${colsHTML(m, cs)}
     ${scrollBarHTML}
-    <div class="cv-tbox" id="cover-tbox"><div class="cv-tw" id="cover-tw"><table class="tbl cv-t ${manyOrgs ? 'is-many-orgs' : 'is-compact-orgs'}" id="cover-tbl">
-      ${theadHTML}
+    <div class="cv-tbox" id="cover-tbox"><div class="cv-tw" id="cover-tw"><table class="tbl cv-t ${cs.many ? 'is-many-orgs' : 'is-compact-orgs'}" id="cover-tbl">
+      ${tableHead(m, cs, cs.idxs, true)}
       <tbody>${tr.html}</tbody></table></div></div>
     <div class="panel-f">${esc(t('cvTblFoot'))}</div>
   </section>`;
 }
+/* 회사 열 선택을 바꿨을 때: 표와 선택 버튼만 다시 그린다(창의 세로 스크롤 위치는 그대로) */
+function refreshCols(body, c, focusSel) {
+  const m = model(c.baseId), tbl = body.querySelector('#cover-tbl'), box = body.querySelector('#cv-cols');
+  if (!m || !tbl || !box) return;
+  const cs = colState(m, c);
+  const top = body.scrollTop;
+  box.outerHTML = colsHTML(m, cs);
+  tbl.innerHTML = `${tableHead(m, cs, cs.idxs, true)}<tbody>${tableRows(c, m, cs).html}</tbody>`;
+  const key = App.state.sel.cover;
+  tbl.querySelectorAll('[data-pick]').forEach(el => el.classList.toggle('is-sel', el.dataset.pick === key));
+  const tw = body.querySelector('#cover-tw');
+  if (tw) tw.scrollLeft = 0;
+  syncCoverTwScroll(body);
+  buildCoverHead(body);
+  body.scrollTop = top;
+  const f = focusSel && body.querySelector(focusSel);
+  if (f) f.focus({ preventScroll: true });
+}
+/* 담보 비교표 인쇄: 표시한 회사 열을 PRINT_ORGS 개씩 나눠 표를 반복한다. 담보 열과 우체국 열은 표마다, 비교 결과 열은 마지막 표에 넣는다 */
+function printClone(node, el) {
+  if (!el || el.id !== 'cover-table') return node;
+  const c = App.ctx(), m = model(c.baseId), box = node.querySelector('.cv-tbox');
+  if (!m || !box) return node;
+  const cs = colState(m, c);
+  const parts = [];
+  for (let i = 0; i < Math.max(1, cs.idxs.length); i += PRINT_ORGS) parts.push(cs.idxs.slice(i, i + PRINT_ORGS));
+  box.innerHTML = parts.map((p, i) => {
+    const isLast = i === parts.length - 1;
+    const h = parts.length > 1 ? `<p class="cv-pt-h">${esc(t('cvColsPrintTpl', { i: i + 1, k: parts.length, names: p.map(x => orgN(m.cols[x + 1])).join(', ') }))}</p>` : '';
+    return `<div class="cv-pt">${h}<table class="tbl cv-t ${cs.many ? 'is-many-orgs' : 'is-compact-orgs'}">${tableHead(m, cs, p, isLast)}<tbody>${tableRows(c, m, cs, p, isLast).html}</tbody></table></div>`;
+  }).join('');
+  return node;
+}
 function syncCoverTwScroll(root) {
   const scope = root || document;
   const jw = scope.querySelector('.cvj-w');
@@ -2448,13 +2524,7 @@ function syncCoverTwScroll(root) {
   if (bar) {
     bar.hidden = !hasOver;
     const hint = bar.querySelector('#cv-tw-hint');
-    if (hint) {
-      const tbl = tw.querySelector('#cover-tbl');
-      const manyOrgs = !!(tbl && tbl.classList.contains('is-many-orgs'));
-      hint.textContent = (innerWidth <= 640 || !manyOrgs)
-        ? '담보 열은 고정되고, 회사 및 비교 결과 열을 좌우로 스크롤해 확인합니다.'
-        : '담보와 비교 결과 열은 고정되고, 가운데 회사 열을 좌우로 스크롤해 확인합니다.';
-    }
+    if (hint) hint.textContent = twHint(tw);
     const btnL = bar.querySelector('#cv-scroll-l');
     const btnR = bar.querySelector('#cv-scroll-r');
     if (btnL) btnL.disabled = !moreL;
@@ -2498,6 +2568,8 @@ function buildCoverHead(root) {
   tw._hdTries = 0;
   const rect = tbl.getBoundingClientRect();
   const k = tblW && rect.width ? rect.width / tblW : 1;
+  // 우체국 열을 담보 열 바로 오른쪽에 고정하기 위한 담보 열의 실제 폭(tab4.css 의 .cv-c.k0)
+  box.style.setProperty('--cv-n-w', Math.floor(thead.rows[0].cells[0].getBoundingClientRect().width / k) + 'px');
   const widths = [...thead.rows[0].cells].map(c => (c.getBoundingClientRect().width / k).toFixed(2));
   const ct = tbl.cloneNode(false);
   ct.removeAttribute('id');
@@ -2555,7 +2627,8 @@ function bindCoverTw(root) {
 function refreshTable(body, c) {
   const tb = body.querySelector('#cover-tbl tbody');
   if (!tb) return;
-  const tr = tableRows(c);
+  const m = model(c.baseId);
+  const tr = tableRows(c, m, colState(m, c));
   tb.innerHTML = tr.html;
   body.querySelectorAll('[data-act="cv-group"]').forEach(b => b.setAttribute('aria-pressed', String((b.dataset.v || null) === fGroup)));
   const sw = body.querySelector('[data-act="cv-diff"]'); if (sw) sw.setAttribute('aria-checked', String(diffOnly));
@@ -2837,6 +2910,25 @@ document.addEventListener('click', e => {
     }
     if (act === 'cv-group' && dmBody) { e.stopPropagation(); fGroup = a.dataset.v || null; refreshTable(dmBody, App.ctx()); return; }
     if (act === 'cv-diff' && dmBody) { e.stopPropagation(); diffOnly = !diffOnly; refreshTable(dmBody, App.ctx()); return; }
+    if (act === 'cv-col-mode' && dmBody) { e.stopPropagation(); colMode = a.dataset.v; refreshCols(dmBody, App.ctx(), `[data-act="cv-col-mode"][data-v="${colMode}"]`); return; }
+    if (act === 'cv-col-open' && dmBody) {
+      e.stopPropagation();
+      colOpen = !colOpen;
+      a.setAttribute('aria-expanded', String(colOpen));
+      const list = dmBody.querySelector('#cv-cols-list');
+      if (list) list.hidden = !colOpen;
+      return;
+    }
+    if (act === 'cv-col-org' && dmBody) {
+      e.stopPropagation();
+      const c = App.ctx(), m = model(c.baseId), code = a.dataset.v;
+      if (!m) return;
+      const cur = colState(m, c).idxs.map(i => orgOf(m.cols[i + 1]));
+      const next = cur.includes(code) ? cur.filter(o => o !== code) : cur.concat([code]);
+      if (next.length) { colMode = 'pick'; colPick = next; }
+      refreshCols(dmBody, c, `[data-act="cv-col-org"][data-v="${code}"]`);
+      return;
+    }
     if (act === 'cv-copy-journey') { e.stopPropagation(); copyJourney(); return; }
     if (act === 'cv-copy-caution') { e.stopPropagation(); copyCaution(); return; }
     if (act === 'cv-copy-table') { e.stopPropagation(); copyTable(); return; }
@@ -3016,4 +3108,4 @@ App.cover = {
   switchStep: switchCoverStep,
 };
 
-App.registerTab({ id: 'cover', layout: 'band', kicker: '상세 비교, 담보', renderStage, conclusion, pick, actions, copySummary: copyTable, focus, enter });
+App.registerTab({ id: 'cover', layout: 'band', kicker: '상세 비교, 담보', renderStage, conclusion, pick, actions, copySummary: copyTable, focus, enter, printClone });
```

## 부록 B. 점검 스크립트 `check67.py`

`out/check67.py`로 저장합니다(커밋하지 않습니다).

```python
"""지시서 67 점검: 담보 비교표의 회사 열과 인쇄, 비교 타사 선택 팝업이 끝내는 기준대로 동작하는지, 범위 밖의 화면은 그대로인지 본다.

회사 이름, 회사 수, 담보 수를 스크립트에 고정하지 않는다. 필요한 값은 빌드에 내장된 자료(App.S, App.cover.peerCols, App.summaryPeerOrgs)에서
읽으므로 8개사 빌드와 20개 기관 빌드에 같은 명령을 쓴다. Playwright(Chromium)가 필요하고, 인쇄 PDF 의 글자를 읽는 데 pdfplumber 나
pdftotext 가운데 하나가 필요하다. 외부 요청 없이 로컬 HTML 을 file:// 로 연다. 저장소 루트에서 실행한다.

쓰기:
  python out/check67.py --html out/before/console4.html --is-before                                   # 고치기 전 빌드
  python out/check67.py --html site/proto/console4.html --before out/before/console4.html             # 고친 기본 빌드
  python out/check67.py --html out/after_all/console4.html --before out/before_all/console4.html      # 고친 20개 기관 빌드

  --html <HTML>    점검할 빌드
  --before <HTML>  같은 화면 자료로 만든 고치기 전 빌드. 주면 범위 밖의 화면 글과 비교 결과, 표 복사 글을 두 빌드에서 비교한다(R 항목)
  --is-before      점검할 빌드가 고치기 전 빌드라는 표시. 실패해야 하는 항목(EXPECT_FAIL)이 모두 실패하고 나머지가 모두 통과하면
                   종료 코드 0 이다(점검이 고치기 전 문제를 잡는지 보는 용도)
  --all-bases      표 항목(T)을 모든 기준 종형에서 본다(기본은 대표 기준 종형만)
  --sizes <목록>   해상도를 쉼표로 이어 줄인다(예: 1366x768,1280x600). 끝의 t 는 터치 기기
  --out <JSON>     측정 결과를 JSON 으로 저장
  --shots <폴더>   해상도별 담보 비교표와 비교 타사 선택 팝업의 PNG, 인쇄 PDF 를 저장

화면에서 찾는 것(지시서 2절의 "점검 스크립트가 찾는 속성"):
  #cover-tbl 의 thead 첫 행 th.cv-n, th.cv-c.k<열 번호>, th.cv-vd   담보 열, 회사 열(k0 은 우체국, 나머지는 자료의 열 번호), 비교 결과 열
  [data-act="cv-col-mode"][data-v="sum|all|life|nonlife"]           회사 열 선택(비교 요약지 타사, 전체, 생명보험사, 손해보험사)
  [data-act="cv-col-org"][data-v="<기관코드>"][aria-pressed]        회사별 선택
  .cv-cols-note                                                      열을 줄였을 때의 안내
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
  P1  인쇄(요약지 타사, 전체, 타사 1곳): 나눈 표마다 담보 열과 우체국 열이 있고, 표시한 타사 열이 한 번씩 모두 있으며, 비교 결과 열은
      마지막 표에만 있다. 표가 쪽 폭 안에 있고 셀의 글이 서로 겹치지 않는다
  P2  인쇄 PDF 의 글자에 표시한 타사 이름과 비교 결과 열 제목이 모두 있고, 글자가 쪽의 오른쪽 여백을 넘지 않는다
  S1  비교 타사 선택 팝업의 회사 직접 선택: 업권별 모두 선택과 모두 해제가 그 업권만 바꾼다. 다른 방식(전체, 생명보험사, 손해보험사)에서는
      쓸 수 있는 업권 버튼이 없다. 상해보험 기준 종형에서는 후보 회사만 바꾸고 나머지 선택은 그대로 둔다
  S2  모든 해상도에서 팝업이 화면 안에 있고 버튼과 업권 머리글이 겹치거나 잘리지 않는다
  V1  모든 해상도의 전체 요약과 다섯 탭, 담보 비교표(요약지 타사, 전체, 회사별 선택을 펼친 상태), 팝업: 페이지 가로 오버플로 0,
      잘린 패널 0(tests/test_console4_build.py 의 _VIEW_JS 와 같은 식). 폭 1280px 이상에서 페이지 스크롤 가능 여부와 문서 높이가
      화면 높이 규칙(폭 1280~1599px 는 720px, 1600px 이상은 760px 보다 낮거나 터치 기기이면 페이지 스크롤)과 같다.
      잘린 패널이 있고 --before 가 있으면 고치기 전 빌드에 이미 있던 것은 뺀다
  R1  --before 와 비교: 대표 기준 종형의 여섯 화면, 상세 표 보기 창에서 담보 비교표를 뺀 나머지, 팝업(직접 선택이 아닌 방식)의 글이 같다
  R2  --before 와 비교: 비교 결과 열의 글, 집계, 표 복사 글, 다른 패널(급부유형별 현황, 검수 대기)의 인쇄 글이 같다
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
ITEMS = ['T1', 'T2', 'T3', 'T4', 'T5', 'T6', 'T7', 'T8', 'P1', 'P2', 'S1', 'S2', 'V1', 'R1', 'R2', 'K']
EXPECT_FAIL = ['T1', 'T2', 'T5', 'P1', 'P2', 'S1']     # 고치기 전 빌드에서 실패해야 하는 항목
MARGIN_PT = 14 / 25.4 * 72                              # @page 여백 14mm

INIT_JS = r"""
window.__cap = [];
window.print = () => {};
try {
  Object.defineProperty(navigator, 'clipboard', { configurable: true, value: { writeText: t => { window.__cap.push(String(t)); return Promise.resolve(); } } });
} catch (e) { /* */ }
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
    pick: [...sec.querySelectorAll('[data-act="cv-col-org"]')].map(b => [b.dataset.v, b.getAttribute('aria-pressed') === 'true']),
  };
}"""

# 가로 스크롤 위치 p(0~1)에서 열의 위치
SCROLL_JS = r"""async (p) => {
  const tw = document.querySelector('#cover-tw'), tbl = document.querySelector('#cover-tbl');
  tw.style.scrollBehavior = 'auto';
  tw.scrollLeft = Math.round((tw.scrollWidth - tw.clientWidth) * p);
  tw.dispatchEvent(new Event('scroll'));
  await new Promise(ok => setTimeout(ok, 70));      // 고정 머리 행이 따라 맞춰진 뒤에 측정한다
  const box = tw.getBoundingClientRect(), L = box.left, R = box.left + tw.clientWidth;
  const r = el => { const b = el.getBoundingClientRect(); return [b.left - L, b.right - L]; };
  const row = tbl.tBodies[0].querySelector('tr:not(.cv-gh)');
  const of = tr => ({ n: r(tr.querySelector('.cv-n')), k0: r(tr.querySelector('.cv-c.k0')), vd: r([...tr.querySelectorAll('.cv-vd')].pop()),
    peers: [...tr.querySelectorAll('.cv-c:not(.k0)')].map(r) });
  const hd = document.querySelector('#cover-hd table');
  const heads = t => [...t.tHead.rows[0].cells].map(c => { const b = c.getBoundingClientRect(); return [b.left - L, b.right - L]; });
  return { w: R - L, over: tw.scrollWidth - tw.clientWidth, body: of(row), head: heads(tbl), hd: hd ? heads(hd) : null };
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
    vdRight: Math.max(0, ...[...t.querySelectorAll('.cv-vd')].map(x => x.getBoundingClientRect().right)) })), text: root.textContent.replace(/\s+/g, ' ').trim() };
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
            p.ev("""() => {
              const n = {}; let g = '';
              document.querySelectorAll('#cover-tbl tbody tr').forEach(tr => { if (tr.classList.contains('cv-gh')) { g = tr.querySelector('.cv-ghn').textContent; n[g] = 0; } else n[g]++; });
              const k = Object.keys(n).sort((a, b) => n[a] - n[b])[0];
              const b = [...document.querySelectorAll('#data-modal [data-act="cv-group"]')].find(x => x.dataset.v === k); if (b) b.click();
            }""")
            p.wait(150)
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
        p.mode('sum')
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
    ap.add_argument('--out')
    ap.add_argument('--shots')
    a = ap.parse_args()
    t0 = time.time()
    shots = Path(a.shots) if a.shots else None
    if shots:
        shots.mkdir(parents=True, exist_ok=True)
    sizes = [s for s in a.sizes.split(',') if s]
    bad = {k: [] for k in ITEMS}
    info, mins, log = [], {}, []
    with tempfile.TemporaryDirectory() as td, sync_playwright() as pw:
        tmp = shots or Path(td)
        br = pw.chromium.launch()
        p = Page(br, a.html, MAIN_SIZE, log)
        D = p.ev(DATA_JS)
        rep = pick_bases(D)
        secn = [sum(1 for o in D['orgs'] if D['sector'][o] == s) for s in ('life', 'nonlife')]
        print(f'자료 {D["asof"]}, 타사 {len(D["orgs"])}곳(생명보험 {secn[0]}, 손해보험 {secn[1]}), 기준 종형 {len(D["bases"])}개, 대표 기준 종형 {len(rep)}개')
        for b in (D['bases'] if a.all_bases else rep):
            check_table(p, b, D, bad, info)
        for b in rep:
            check_scope(p, b, D, bad)
            check_popup_logic(p, b, D, bad)
            check_print(p, b, D, bad, info, tmp, b is rep[0])
        p.close()
        cur = None
        if a.before:                              # 앞 단계의 조작 이력이 글에 섞이지 않게 두 빌드 모두 새로 연 화면에서 읽는다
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
        for sz in sizes:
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
    for k, v in mins.items():
        info.append(f'{k} 최솟값 {v:.2f}' if v < 9 else f'{k} 최솟값 {v:.0f}px')
    if a.is_before or a.before is None:
        print('(R1, R2 는 --before 가 없어 비교하지 않음)')
    for k in ITEMS:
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
    print('항목별 실패: ' + ', '.join(f'{k} {len(v)}' for k, v in bad.items()) + f' ({time.time() - t0:.0f}초)')
    if a.is_before:
        wrong = [k for k in ITEMS if bool(bad[k]) != (k in EXPECT_FAIL)]
        print('고치기 전 빌드의 기대와 다른 항목: ' + (', '.join(wrong) or '없음'))
        print(f'실패 {total}')
        return 1 if wrong else 0
    print(f'실패 {total}')
    return 1 if total else 0


if __name__ == '__main__':
    sys.exit(main())
```
