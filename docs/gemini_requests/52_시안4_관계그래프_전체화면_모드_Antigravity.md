# 요청 52. 관계 그래프에 전체 화면 모드 추가 (Antigravity 개발 에이전트용)

**한 줄 요약**: 관계 그래프 탭은 1366x768에서 캔버스가 744x436px로 뷰포트 넓이의 30.9%만 씁니다. 관계 그래프의 세 보기(담보별 연결, 종형 구성, 시장 동향)에 전체 화면 모드를 추가합니다. 전체 화면에서는 앱 머리, 탭 행, 하단 안내 행을 숨기고, 왼쪽 영역(보기 방식, 검색, 필터, 범례)과 오른쪽 상세 패널은 캔버스 위에 겹치는 패널로 바꿉니다. 전체 화면이 아닐 때의 화면은 지금과 같아야 합니다.

- 이 문서의 경로: `docs/gemini_requests/52_시안4_관계그래프_전체화면_모드_Antigravity.md`. 브랜치: `antigravity/graph-fullscreen`.
- 측정은 Claude 쪽 서버에서 Playwright(Chromium)로 했습니다. 측정 스크립트 `check52.py`의 전문은 7-2에 있습니다.
- 코드 행 번호는 **`main` 커밋 `37f5e94` 기준**입니다. 요청 48이 먼저 머지되면 `tab6.js`와 `tab6.css`의 행이 옮겨지므로, 행 번호는 참고로만 쓰고 함수 이름과 선택자로 찾습니다.
- 구현 방법은 정하지 않습니다. 이 문서는 동작, 측정 스크립트가 읽는 규약, 끝내는 기준을 정합니다. 선택한 방법과 이유는 기록에 적습니다.

## 사람이 할 일

이 지시서는 관계 그래프 배치 지시서(요청 48, `docs/gemini_requests/48_시안4_관계그래프_배치_회사수와_화면크기에서_계산_Antigravity.md`, 브랜치 `antigravity/graph-layout-calc`)와 같은 파일(`tab6.js`, `tab6.css`)을 고칩니다. 
- **순서 변경(2026-12-08 오전)**: 요청 48의 PR 23번이 검수에서 보완(요청 53)이 필요해 머지되지 않았으므로, 전체 화면 모드를 데모 화면에 먼저 반영하기 위해 PR 23번을 기다리지 않고 `origin/main`에서 시작하게 했습니다. 그러나 Antigravity가 요청 53을 먼저 실행했습니다.
- **진행 방식 변경(2026-12-08, 두 번째)**: PR 23번은 요청 53의 보완을 받아 재검수한 뒤 머지했습니다(`bd2548b`). 이 지시서는 데모 앱의 최우선이고, 가장 빨리 진행하도록 출발점과 확인 범위를 바꿉니다.
  - 출발점: PR 23번의 브랜치(`origin/antigravity/graph-layout-calc`) 위에서 새 브랜치 `antigravity/graph-fullscreen`을 만들고 `git merge origin/main`으로 최신 `main`을 받은 뒤 시작합니다. PR 23번이 머지된 뒤에는 `origin/main`에서 시작하는 것과 같습니다. 이 문서의 행 번호는 `37f5e94` 기준이라 PR 23번의 변경으로 어긋나 있으므로 함수 이름과 선택자로 찾습니다.
  - Antigravity의 확인 범위: 재빌드(`python proto_src/console4/build.py`), `check52.py`의 `base`, `full`, `roundtrip`, `labels`, 용어 검사(`python proto_src/console4/terms_check.py --built`)까지만 합니다. `graph_check.py` 전체 실행, `python -m pytest -q` 전체, `check52.py snap` 캡처 비교는 하지 않습니다. 이 셋은 Claude가 검수에서 실행합니다(3절의 끝내는 기준 가운데 이 셋으로 확인하는 항목도 Claude가 검수에서 확인합니다).
  - 끝나는 대로 바로 푸시하고, 기록은 짧게 적습니다.
- 요청 51(`docs/gemini_requests/51_시안4_넓힌범위_남은것_상세영역잘림_지급형태_이름표정렬_인쇄합계열_Antigravity.md`)은 관계 그래프 밖의 탭 파일(`tab4.src.js`, `tab4.css`)만 고치므로 이 지시서와 고치는 원본 파일이 겹치지 않습니다. 요청 51과는 순서에 관계없이 진행할 수 있습니다. 다만 한 작업 폴더에서는 한 번에 한 브랜치만 진행합니다.

차례가 되면 아래 한 줄을 붙여 넣습니다.

> git fetch origin 뒤 git switch -c antigravity/graph-fullscreen origin/antigravity/graph-layout-calc 으로 PR 23 브랜치 위에 새 브랜치를 만들고 git merge origin/main 으로 최신 main 을 받은 다음(기록 파일이 충돌하면 두 절 모두 남김) docs/gemini_requests/52_시안4_관계그래프_전체화면_모드_Antigravity.md 를 읽어 2절의 번호 차례대로 구현하고 main 으로 가는 PR 을 연다. 지시서와 다르게 할 것 둘: (1) 출발점은 origin/main 이 아니라 이 브랜치다(PR 23 은 곧 머지된다. 행 번호가 어긋나면 함수 이름으로 찾는다), (2) 확인은 재빌드, check52.py 의 base, full, roundtrip, labels, 용어 검사까지만 하고 graph_check.py 전체 실행, pytest 전체, snap 캡처 비교는 생략한다(Claude 가 검수에서 실행한다). 끝나는 대로 바로 푸시하고 기록은 짧게 적는다. 한도가 다하면 거기까지 푸시하고 기록한다.

(위 한 줄은 2026-12-08에 사용자에게 준 그대로입니다. PR 23번은 그 뒤 머지됐으므로, 지금 시작한다면 `git switch -c antigravity/graph-fullscreen origin/main`으로 만들어도 결과가 같습니다.)

---

## 0. 출발 브랜치와 넘기는 방법

1. `git fetch origin` 뒤 PR 23번의 브랜치(`origin/antigravity/graph-layout-calc`)에서 브랜치 `antigravity/graph-fullscreen`을 만들고, `git merge origin/main`으로 최신 `main`을 받습니다(2026-12-08 두 번째 변경). `docs/antigravity_log.md`가 충돌하면 두 절을 모두 남깁니다. PR 23번이 머지된 뒤(`bd2548b`)에는 `origin/main`에서 만드는 것과 같습니다. 7-1절의 고치기 전 기준값(`out/c52_before.html`)은 이 머지까지 마친 상태, 아무것도 고치기 전의 빌드로 만듭니다.
2. 시작 조건: 요청 48의 PR 23번이 머지됐는지와 관계없이 시작합니다. 위 1번의 머지까지 마친 브랜치의 `proto_src/console4/tab6.js`에 `data-gr-full`이 없는지만 확인합니다(있으면 이미 반영된 것이므로 시작하지 않고 기록에 적습니다). 처음 버전의 조건(PR 23번이 머지될 때까지 기다림)과 2026-12-08 오전의 조건(`origin/main`에서 시작)은 적용하지 않습니다.
3. 확인 범위(2026-12-08 두 번째 변경): Antigravity는 재빌드, `check52.py`의 `base`, `full`, `roundtrip`, `labels`, 용어 검사까지만 실행해 기록에 적습니다. `graph_check.py` 전체 실행, `python -m pytest -q` 전체, `check52.py snap` 캡처 비교는 생략합니다(Claude가 검수에서 실행합니다). 끝나는 대로 바로 푸시하고 기록은 짧게 적습니다.
4. `main`에 직접 푸시하지 않습니다. 끝나면 `main`으로 가는 PR을 엽니다.
5. 작업 중에 `origin/main`이 바뀌면 리베이스하지 말고 머지로 받습니다. 빌드 산출물 `site/proto/console4.html`이 충돌하면 손으로 합치지 말고 `python proto_src/console4/build.py`로 다시 빌드해 커밋합니다. 기록 `docs/antigravity_log.md`가 충돌하면 두 절을 모두 남깁니다.
6. 커밋은 2절의 번호마다 나눕니다.
7. 한도가 다하면 그때까지 고친 것을 커밋해 푸시하고, PR 글과 `docs/antigravity_log.md`에 어디까지 했는지와 남은 번호를 적습니다.

## 1. 배경

- 2026-12-07에 사용자가 관계 그래프에 전체 화면 모드를 추가할 수 있는지 물었습니다. 지금 관계 그래프 탭은 앱 머리, 탭 행, 하단 안내 행, 왼쪽 구역, 오른쪽 구역이 항상 자리를 차지해서 캔버스가 작습니다.
- 지금 `main` 빌드(8개사, 2026-12-07 07:03 자료)를 9가지 조건과 3개 보기, 모두 27건으로 측정했습니다. 그래프 영역은 뷰포트 넓이의 28.1%~47.6%이고, 폭 1280 이상 데스크톱에서는 28.1%~39.0%입니다.
- 그래프 영역은 담보별 연결이 캔버스(`#gr-tensor-canvas`), 종형 구성과 시장 동향이 SVG를 담은 `#gr-net`입니다. 같은 조건에서 종형 구성과 시장 동향이 담보별 연결보다 32~79px 높습니다(캔버스 아래 안내 행이 없기 때문).
- 1366x768 기준으로 화면 위쪽 183px(공지 행과 제목, 조건 행 103px, 탭 행 80px)과 아래 하단 안내 행 31px, 합 214px가 그래프 밖이고, 이는 뷰포트 높이의 약 28%입니다. 왼쪽 구역 208px와 오른쪽 구역 326px도 항상 자리를 차지합니다.
- 높이가 낮은 조건(1280x600, 1366x650, 터치 1280x680)은 문서 높이가 720px로 고정돼 뷰포트보다 크고 페이지가 스크롤됩니다.
- 좁은 화면(`App.isSheetMode()`, 폭 1000 미만이거나 세로가 가로보다 긴 뷰포트)인 터치 1024x1366과 터치 380x800에서는 세 구역이 한 열로 쌓입니다. 목록(`#gr-nl-under`)은 캔버스를 대신하지 않고 캔버스(또는 SVG) 아래에 추가로 그려집니다.

**지금 그래프 영역과 구역 크기** (`check52.py base`, 애니메이션 끔, 단위 px. 머리는 공지 행과 제목, 조건 행의 합입니다. 문서 높이는 스크롤 여부를 보기 위한 값입니다.)

| 해상도 | 보기 | 그래프 영역 폭x높이 | 뷰포트 대비 | 왼쪽 | 가운데 | 오른쪽 | 머리 | 탭 행 | 하단 안내 | 문서 높이 | 좁은 화면 목록 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1920x1080 | 담보별 연결 | 927x727 | 32.5% | 346 | 967 | 511 | 118 | 80 | 22 | 1080 (고정) | 없음 |
| 1920x1080 | 종형 구성 | 927x791 | 35.4% | 346 | 967 | 511 | 118 | 80 | 22 | 1080 (고정) | 없음 |
| 1920x1080 | 시장 동향 | 927x791 | 35.4% | 346 | 967 | 511 | 118 | 80 | 22 | 1080 (고정) | 없음 |
| 1600x900 | 담보별 연결 | 757x567 | 29.8% | 286 | 797 | 421 | 118 | 80 | 22 | 900 (고정) | 없음 |
| 1600x900 | 종형 구성 | 757x611 | 32.1% | 286 | 797 | 421 | 118 | 80 | 22 | 900 (고정) | 없음 |
| 1600x900 | 시장 동향 | 757x611 | 32.1% | 286 | 797 | 421 | 118 | 80 | 22 | 900 (고정) | 없음 |
| 1366x768 | 담보별 연결 | 744x436 | 30.9% | 208 | 768 | 326 | 103 | 80 | 31 | 768 (고정) | 없음 |
| 1366x768 | 종형 구성 | 744x480 | 34.0% | 208 | 768 | 326 | 103 | 80 | 31 | 768 (고정) | 없음 |
| 1366x768 | 시장 동향 | 744x480 | 34.0% | 208 | 768 | 326 | 103 | 80 | 31 | 768 (고정) | 없음 |
| 1280x800 | 담보별 연결 | 693x451 | 30.5% | 194 | 717 | 304 | 103 | 80 | 22 | 800 (고정) | 없음 |
| 1280x800 | 종형 구성 | 693x530 | 35.9% | 194 | 717 | 304 | 103 | 80 | 22 | 800 (고정) | 없음 |
| 1280x800 | 시장 동향 | 693x530 | 35.9% | 194 | 717 | 304 | 103 | 80 | 22 | 800 (고정) | 없음 |
| 1280x600 | 담보별 연결 | 693x353 | 31.9% | 194 | 717 | 304 | 103 | 80 | 31 | 720 (스크롤) | 없음 |
| 1280x600 | 종형 구성 | 693x432 | 39.0% | 194 | 717 | 304 | 103 | 80 | 31 | 720 (스크롤) | 없음 |
| 1280x600 | 시장 동향 | 693x432 | 39.0% | 194 | 717 | 304 | 103 | 80 | 31 | 720 (스크롤) | 없음 |
| 1366x650 | 담보별 연결 | 744x388 | 32.5% | 208 | 768 | 326 | 103 | 80 | 31 | 720 (스크롤) | 없음 |
| 1366x650 | 종형 구성 | 744x432 | 36.2% | 208 | 768 | 326 | 103 | 80 | 31 | 720 (스크롤) | 없음 |
| 1366x650 | 시장 동향 | 744x432 | 36.2% | 208 | 768 | 326 | 103 | 80 | 31 | 720 (스크롤) | 없음 |
| 터치 1280x680 | 담보별 연결 | 693x353 | 28.1% | 194 | 717 | 304 | 103 | 80 | 31 | 720 (스크롤) | 없음 |
| 터치 1280x680 | 종형 구성 | 693x432 | 34.4% | 194 | 717 | 304 | 103 | 80 | 31 | 720 (스크롤) | 없음 |
| 터치 1280x680 | 시장 동향 | 693x432 | 34.4% | 194 | 717 | 304 | 103 | 80 | 31 | 720 (스크롤) | 없음 |
| 터치 1024x1366 | 담보별 연결 | 976x540 | 37.7% | 976 | 976 | 976 | 135 | 96 | 31 | 3531 (스크롤) | 목록 있음 |
| 터치 1024x1366 | 종형 구성 | 976x600 | 41.9% | 976 | 976 | 976 | 135 | 96 | 31 | 1898 (스크롤) | 목록 있음 |
| 터치 1024x1366 | 시장 동향 | 976x600 | 41.9% | 976 | 976 | 976 | 135 | 96 | 31 | 2584 (스크롤) | 목록 있음 |
| 터치 380x800 | 담보별 연결 | 348x384 | 44.0% | 348 | 348 | 348 | 184 | 85 | 72 | 6826 (스크롤) | 목록 있음 |
| 터치 380x800 | 종형 구성 | 348x416 | 47.6% | 348 | 348 | 348 | 184 | 85 | 72 | 2197 (스크롤) | 목록 있음 |
| 터치 380x800 | 시장 동향 | 348x416 | 47.6% | 348 | 348 | 348 | 184 | 85 | 72 | 2875 (스크롤) | 목록 있음 |

**지금 빌드에서 전체 화면 측정 모드를 실행한 결과** (버튼이 아직 없으므로 모두 "버튼 없음"으로 끝나는지 확인한 것입니다.)

| 모드 | 실행 범위 | 결과 | 콘솔 오류 |
| --- | --- | --- | --- |
| `full` | 9조건 x 3보기 = 27건 | 27건 모두 버튼 없음 | 0 |
| `roundtrip` | 9조건 x 3보기 = 27건 | 27건 모두 버튼 없음. 전체 화면 없이 탭을 왕복한 대조(`tab_control`)는 27건 모두 상태 차이 0 | 0 |
| `labels` | 9조건, 담보별 연결 | 9건 모두 일반 화면 값 기록. 1366x768 일반 화면: 노드 캔버스 밖 0, 회사 노드 겹침 0, 이름표 겹침 0, 이름표 캔버스 밖 0, 이름표와 노드 겹침 0, 회사 이름표 누락 0, 레이어 제목 누락 없음 | 0 |
| `snap`, `cmp` | 1366x768과 터치 380x800, 6개 탭, 같은 빌드 2회 | 12건 모두 글자와 픽셀 차이 0 | 0 |

## 2. 할 것 (번호 차례대로)

화면 조건은 9가지입니다: 1920x1080, 1600x900, 1366x768, 1280x800, 낮은 높이 1280x600, 1366x650, 터치 1280x680, 터치 1024x1366, 터치 380x800(터치는 `has_touch=True`, `is_mobile=True`).

### 모든 번호에 공통으로 지킬 것

- **전체 화면이 아닐 때의 화면은 지금과 같습니다.** 관계 그래프 툴바에 버튼 하나가 늘어난 것 말고는 달라지지 않습니다. 툴바의 행 수와 높이, 캔버스와 SVG 영역의 크기, 다른 5개 탭도 그대로입니다(3절의 기준 1, 2).
- 새 색을 추가하지 않고 기존 토큰을 씁니다. 글자 크기를 줄이지 않습니다.
- 애니메이션 끔 설정(`:root[data-motion="off"]`)에서는 전환 애니메이션이 없습니다. 기존 예는 `tab6.css` 149~150행입니다.
- 레이아웃 속성(width, height, min/max 크기, top, left, right, bottom, inset, margin, padding, border-width, font-size, line-height, gap, flex 계열, grid-template 계열)의 전환과 애니메이션을 쓰지 않습니다. `transition: all`도 쓰지 않습니다. 패널을 펼치고 접는 전환은 `transform`과 `opacity`만 씁니다. `shoot.py`의 `LAYOUT_ANIM_JS`(371~450행)는 스타일시트 전체에서 이 속성을 찾으므로 전체 화면이 아닐 때도 0건이어야 합니다.
- 외부 요청이 없습니다. 파일을 직접 연 상태(`file://`, 오프라인)에서 동작합니다.
- 키보드로 조작할 수 있습니다. 전체 화면 버튼은 `aria-pressed`, 패널 버튼은 `aria-expanded`를 가집니다. 포커스가 숨은 요소에 남지 않습니다. 전체 화면에서 숨긴 영역은 보조 기술에도 숨깁니다.
- 전체 화면 여부는 주소나 `localStorage`에 저장하지 않습니다. 다시 열면 일반 화면입니다.
- 새 문구는 6절의 다섯 키로만 씁니다. 다른 문구가 필요하면 PR 글의 "문구 요청"에 적습니다.

### 측정 스크립트가 읽는 규약 (반드시 지킬 것)

| 대상 | 규약 |
| --- | --- |
| 전체 화면 버튼 | `button` 요소에 `data-gr-full` 속성. `aria-pressed`는 일반 화면에서 `"false"`, 전체 화면에서 `"true"`. 문구는 `grFullOn`, `grFullOff` |
| 전체 화면 상태 | 루트 요소 `html`(`document.documentElement`)에 `data-gr-full="on"`. 일반 화면에서는 속성 자체가 없습니다(`"off"` 같은 값을 남기지 않습니다) |
| 왼쪽 패널 버튼 | `[data-gr-full-left]`, `aria-expanded`(`"true"` 또는 `"false"`). 문구는 `grFullLeftOpen`, `grFullLeftClose` |
| 오른쪽 상세 닫기 버튼 | `[data-gr-full-right-close]`. 문구는 `grFullRightClose` |

- 루트 속성과 버튼 속성이 같은 이름(`data-gr-full`)이므로 `[data-gr-full]` 선택자는 전체 화면일 때 `html`도 함께 잡습니다. CSS와 JS에서는 `button[data-gr-full]`, `html[data-gr-full="on"]`처럼 요소를 붙여 씁니다. 측정 스크립트도 버튼을 `button[data-gr-full]`로 찾습니다.
- 페이지 안 전체 화면 상태와 브라우저 전체 화면(`document.fullscreenElement`)은 따로 봅니다. 브라우저 전체 화면을 쓸 수 없어도 `html[data-gr-full="on"]`은 켜져야 합니다.
- `App.graphDebugState()`에 필드를 더하는 것은 됩니다. 기존 필드는 바꾸지 않습니다.

### 1번. 전체 화면 버튼과 들어가고 나오기

**할 것**

1. **담보별 연결**: 중앙 툴바(`#gr-cam-bar`, 배치, 시점, 번들, 드래그 방식 버튼이 있는 행) 오른쪽 끝에 전체 화면 버튼을 둡니다.
2. **종형 구성과 시장 동향**: 이 두 보기에는 중앙 툴바가 없습니다. 그래서 세 보기에 공통으로 있는 탐색 경로 행(`.gr-trail`) 오른쪽 끝에 같은 규약의 버튼을 둡니다. 이 버튼이 탐색 경로 행의 높이와 `#gr-net`의 크기를 바꾸면 안 됩니다.
3. **툴바의 행 수와 높이를 바꾸지 않습니다.** Claude 쪽 서버에서 툴바 끝에 글자 버튼(폭 61~73px)을 더해 보니 1920x1080은 2행에서 3행(높이 56px에서 71px)이 됐고, 1600x900, 1366x768, 1366x650은 1행에서 2행(36px에서 71px)이 됐습니다. 그 결과 캔버스 높이가 약 35px 줄었습니다(1366x768에서 436px에서 약 401px). 지금 1366과 1600의 툴바 오른쪽 빈 폭은 37px, 50px뿐입니다. 아이콘 버튼(약 24~28px, 문구는 `aria-label`과 `title`에 넣음)처럼 이 폭에 들어가는 방법을 씁니다. 1280x800과 1280x600은 지금도 2행입니다.
4. 버튼 문구는 일반 화면에서 `grFullOn`("전체 화면"), 전체 화면에서 `grFullOff`("전체 화면 끝내기")입니다. 같은 버튼이 들어가기와 끝내기를 함께 합니다.
5. **Esc**: 전체 화면에서 Esc 한 번은 전체 화면 끝내기만 합니다. 선택 해제나 전체 요약 탭 이동이 함께 일어나면 안 됩니다. 지금 관계 그래프에서 Esc는 core의 `stepUp`(`core.js` 4706~4752행)이 처리합니다. 메뉴, 도움말, 모달 닫기, 탭 안 이전 선택 복원, 선택 해제(주소의 `k` 삭제), 탭 안 이전 단계, 마지막에 `returnToHome`으로 전체 요약 탭 이동의 차례입니다. 그러므로 core의 `stepUp`보다 먼저 처리해야 합니다.
6. **F 키**: 입력란에 포커스가 없을 때 F 키로 들어가고 나옵니다. 아래 조건을 모두 지킵니다.
   - 입력란(`input`, `select`, `textarea`, `[contenteditable="true"]`)에 포커스가 있으면 무시합니다. 검색란 `#gr-search`에 F를 입력하면 글자가 들어가야 합니다.
   - Ctrl, Meta, Alt가 함께 눌린 경우는 무시합니다. Ctrl+F(브라우저 찾기)를 막지 않습니다.
   - 한글 입력 상태에서는 `e.key`가 `'ㄹ'`이므로 `e.code === 'KeyF'`로 판별하고, `e.isComposing`이면 건너뜁니다.
   - 관계 그래프 탭이고 좁은 화면이 아닐 때만 동작합니다.

**관련 코드 위치**

- `tab6.js` `camBarHTML`(1016~1056행): 툴바는 `.gr-cam-pod` 넷(배치 `data-gr-lay`, 시점 `data-gr-cam`, 번들 `data-gr-bundle-mode`, 드래그 방식 `data-gr-drag-mode`)과 `.gr-cam-hint`(`margin-left:auto`, 1820px 이하에서 숨김, `tab6.css` 458~459행)로 되어 있습니다.
- `tab6.js` `syncCamBar`(1058행부터): venn 버튼이 없으면 `bar.outerHTML`을 `camBarHTML()`로 통째로 바꿉니다. 새 버튼의 `aria-pressed`와 문구는 `camBarHTML`과 `syncCamBar` 두 곳에서 맞춰야 합니다.
- `tab6.js` `trailNavHTML`(1008행): 탐색 경로 행. `renderAltView`(8108~8161행)는 `#gr-stage-root`를 `.gr-trail`과 `#gr-net`으로 다시 그리고 `camBarHTML`을 넣지 않습니다(8113행). 1366x768과 1920x1080에서 종형 구성, 시장 동향의 `#gr-stage-root` 자식은 `gr-trail`, `gr-net` 둘뿐이고 `#gr-cam-bar`는 없습니다.
- 클릭 처리: `tab6.js`의 document click 위임 핸들러(8535~8867행)가 `data-gr-*` 속성으로 툴바 버튼을 처리합니다. 새 버튼도 같은 방식으로 넣는 것이 기존 코드와 맞습니다. core의 document click(`core.js` 5862~5867행)은 `#z-center` 안의 비대화형 영역 클릭 때 선택을 해제하는데, `button`은 예외 목록(5863행)에 걸리므로 패널 버튼을 `#z-center` 안에 두어도 문제없습니다.
- 키 처리(core): `core.js` 5870~5985행 document keydown. 탭 행 화살표, 왼쪽 분류 화살표, 격자 화살표, `tr[data-pick]` Enter, 그다음 Escape면 `stepUp()`(5942~5944행), 그다음 입력란이면 종료(5945행), 오버레이 스크롤 키, 마지막에 `[`와 `]`로 탭 이동(5980~5984행) 순서입니다. `core.js`가 `tab6.js`보다 먼저 번들에 들어가므로 이 리스너가 `tab6`의 document keydown보다 먼저 실행됩니다.
- 키 처리(tab6): `tab6.js` 8887~8912행 document keydown(관계 그래프 탭에서만). 입력란 판별은 8906행과 8889행(`#gr-search`), 캔버스 keydown은 5889~5915행(1, 2, 3, 0 시점, +, - 확대, 화살표, Home, End, Enter, Space). 지금 F 키를 쓰는 처리는 없습니다(캔버스에 포커스를 두고 f를 입력해도 주소와 시점이 그대로입니다).
- Esc를 `stepUp`보다 먼저 처리하는 방법은 두 가지입니다. `tab6`에서 window에 capture 단계 keydown 리스너를 달아 전체 화면이면 끝내고 `stopImmediatePropagation`하는 방법, 또는 core의 `stepUp` 맨 앞(`core.js` 4706행 다음)에 탭 정의의 훅을 부르는 행을 추가하는 방법입니다. 어느 쪽이든 됩니다.

**끝내는 기준**: 3절의 기준 1, 2, 5와 7-4의 직접 확인 1, 2, 3.

### 2번. 전체 화면의 화면 구성

**할 것**

1. 전체 화면에서는 앱 머리(공지 행 `#head`, 앱 제목과 조건 행 `#top-head`, `#cond`, `#scope`), 탭 행(`#rtabs-wrap`), 하단 안내 행(`#foot`)을 숨깁니다. 그래프 영역이 뷰포트 전체를 씁니다. 숨긴 영역은 보조 기술에서도 빠져야 합니다(`display:none` 또는 `hidden`, `inert`). `#guides`(탭 행 위치를 기준으로 선을 그리는 장식, `placeGuides` `core.js` 4957행)도 숨깁니다.
2. 왼쪽 영역(`#z-left`, 보기 방식, 검색, 필터, 범례)과 오른쪽 상세 패널(`#z-right`)은 캔버스 위에 겹치는 패널로 둡니다. **패널을 펼쳐도 캔버스 크기는 바뀌지 않습니다.**
3. 전체 화면에 들어가면 두 패널은 접힌 상태로 시작합니다.
4. 왼쪽 패널은 `[data-gr-full-left]` 버튼으로 펼치고 접습니다. 문구는 접혀 있을 때 `grFullLeftOpen`("필터와 범례 열기"), 펼쳐져 있을 때 `grFullLeftClose`("필터와 범례 닫기")이고 `aria-expanded`를 맞춥니다.
5. 오른쪽 상세 패널은 노드나 엣지를 선택하면 열립니다. `[data-gr-full-right-close]` 버튼(`grFullRightClose`, "상세 닫기")은 **패널만 접고 선택은 유지합니다.** 캔버스의 선택 강조와 주소의 `k`가 그대로 남습니다. 다른 노드나 엣지를 선택하면 다시 열립니다.
   - 기존 닫기 버튼 `#ev-x`(`aria-label` "상세 닫기", `tpl.html` 187행 고정)는 `unselect`(`core.js` 6271행)를 불러 선택을 해제합니다. 전체 화면의 패널 안에 "상세 닫기"라는 이름의 버튼이 둘 보이지 않게 합니다. 전체 화면에서 `#ev-x`를 숨기는 방법, `#ev-x` 자리에 새 버튼을 두는 방법 등 어느 것이든 됩니다.
   - 선택이 없을 때 기본 패널(`#ev-unselected`의 결론 한 문장이나 필터 목록)은 전체 화면에서 자동으로 열지 않습니다.
   - 상세를 닫은 뒤 같은 선택의 상세를 다시 여는 수단이 필요하다고 판단하면 PR 글의 "문구 요청"에 버튼 문구를 제안합니다.
6. 접힌 패널은 `display:none`, `hidden`, `inert` 중 하나로 숨깁니다. `overflow:hidden`으로 높이만 줄여 숨기지 않습니다. `tests/test_console4_build.py`의 화면 높이 테스트(`_VIEW_JS` 177~190행)는 overflow가 hidden 또는 clip이고 `scrollHeight`가 `clientHeight`보다 6px 넘게 큰 요소를 잘린 패널로 처리합니다. 펼친 패널 안의 스크롤은 `overflow-y:auto`로 둡니다.
7. 펼친 패널은 뷰포트 밖으로 나가지 않습니다. 오른쪽 패널을 펼쳐도 캔버스 오른쪽 아래 하단 조작 바(담보별 연결 `#gr-nav-hud`, 나머지 `#gr-alt-hud`)의 버튼이 가려지지 않게 합니다(7-4의 직접 확인 5).
8. 전체 화면에서는 페이지 스크롤이 없습니다. 낮은 높이와 터치 조건도 포함합니다. 들어갈 때 `window.scrollTo(0, 0)`으로 맨 위로 맞춥니다.
9. 들어가거나 나오면서 레이아웃이 바뀐 직후 그래프를 다시 그립니다(아래 "관련 코드 위치"의 크기 재계산).

**관련 코드 위치**

- 셸 DOM(`tpl.html`): `#head`(116~124행) 다음 `#shell`(126~200행) 안에 `#top-head`(128~139행), `#cond`(141행, hidden), `#scope`(142행, hidden), `#rtabs-wrap`(145~149행), `#work-anchor`(151행), `#axis-bridge`(154행), `#home-panel`(157행), `#board`(160~193행), `#foot`(195~199행)가 차례로 있습니다. `#board` 안에 `#z-left`(168행), `#z-center`(169행), `#z-right`(170~192행: `#ev-unselected` 171행, `#zr-in` 172행, `#ev-x` 187행, `#ev-body` 189행)가 있습니다.
- `#board` 밖, body 바로 아래의 fixed 오버레이: `#data-modal`(z-index 62), `#aim-reticle`(포커스 표시, 66), `#toast`(70), `#help-pop`(범례 팝업, 65), `#hud-tip`(호버 툴팁, 68), `#print-root`. 관계 그래프의 툴팁과 포커스 표시가 여기 있으므로 전체 화면에서도 보여야 합니다.
- `style.css` 셸 레이아웃: `.head`는 sticky, z-index 30(153행). 폭 1280 이상 고정 레이아웃(664~683행)은 `html,body{height:100vh;height:100dvh;overflow:hidden}`, `.board{flex:1 1 0;min-height:0!important;height:auto!important;overflow:hidden}`(671행)입니다. 낮은 높이와 터치 규칙(685~691행)은 html `overflow-y:auto`, body `height:max(100dvh,720px)`(1600 이상은 760px)입니다. 이 규칙이 전체 화면에서 남으면 board가 뷰포트보다 커지고 페이지가 스크롤됩니다.
- **`style.css` 664~691행의 규칙 문자열은 `tests/test_console4_build.py` 168~174행이 글자 그대로 검사하므로 고치면 안 됩니다.** 전체 화면 규칙은 `tab6.css`에 `html[data-gr-full="on"]` 선택자로 추가합니다. 빌드에서 `tab6.css`가 `style.css` 뒤에 붙지만, `.board`의 기존 규칙이 `!important`를 쓰므로 전체 화면 규칙도 우선순위가 더 높은 선택자와 `!important`가 필요합니다.
- 좁은 화면 규칙(`style.css` 698~757행): 선택 때 `#z-right.is-picked`가 position:fixed 하단 시트(712~716행)가 되고, 452행 주석대로 board 조상에 transform, backdrop-filter, contain을 두지 않습니다. 전체 화면 규칙이 좁은 화면 규칙에 영향을 주면 안 됩니다.
- 왼쪽 구역 내용: `renderLeftZone`(`tab6.js` 737~791행)이 innerHTML로 그립니다. 보기 방식 버튼(`data-gr-preset` cover, variant, news), 검색(`#gr-search`, `#gr-sugg`), 실행 취소와 초기화, 담보별 연결이면 `netLeftHTML`(6475행), 종형 구성이면 `vtLeftHTML`(8442행), 시장 동향이면 `mkLeftHTML`(8446행), 범례 `legendBlockHTML`(794행), 끝에 `.gr-left-more`. 왼쪽 구역을 CSS만으로 겹침 패널로 바꾸면 `renderLeftZone`을 다시 부를 필요가 없습니다.
- 오른쪽 구역: core가 관리합니다. 선택이 없으면 `renderDefaultRight`(`tab6.js` 6515~6531행), 필터가 켜져 있으면 `fltPanelHTML`(6487행). 선택하면 core의 `setEvPicked`(`core.js` 3919행)가 `#z-right`에 `is-picked`를 붙이고 `pick(key)` 결과(`buildStdEv` 6352행, `buildNodeEv` 6611행, `buildNetEdgeEv` 6308행 등)를 넣습니다.
- 크기 재계산: `netArea`(`tab6.js` 5976~5997행)가 `#gr-net`의 폭(`host.clientWidth`)과 높이(`#z-center` 아래 끝 - padding-bottom - host 위 끝)를 구합니다. `rerenderNet`(6050~6111행)이 `host.style.height`, `canvas.width/height`(= W*dpr), `canvas.style`을 정하고 `rebuildTensor`(6019행)로 배치를 다시 만듭니다. `renderAltView`는 W, H로 `vtLayout`/`mkLayout`을 다시 계산하고 SVG viewBox를 `0 0 W H`로 둡니다(W<680이면 780x680 고정). 전체 화면 전환 직후, 레이아웃이 바뀐 다음 프레임에 `rerenderGraph(false)`(6839~6846행)를 직접 부릅니다.
- 해상도 변경 경로: core `handleViewportResize`(`core.js` 6301~6324행, window resize와 visualViewport resize, 80ms 디바운스) 끝에 `emit('resize', mode)`. `tab6`의 `App.on('resize')`(9022~9032행)가 담보별 연결은 120ms 디바운스 뒤, 나머지 보기는 바로 `rerenderGraph(false)`를 부릅니다. ResizeObserver는 쓰지 않습니다.
- dpr: `rerenderNet` 6080행 `dpr = min(devicePixelRatio, 2.5)`.
- 하단 조작 바: `navHudHTML`(5189~5215행, `#gr-nav-hud`), `position:absolute; right:10px; bottom:8px`(`tab6.css` 462행), `syncNavHud`(5217행). 종형 구성, 시장 동향은 `altHudHTML`(7910행).
- 포커스 복원: `renderAltView`는 SVG를 새로 만들므로 SVG 안의 포커스를 잃습니다. `restoreGraphNodeFocus`(8197행)로 되돌릴 수 있습니다.
- `graph_check.py`의 `SCREEN_JS`(172~198행)는 L1 이름표 상자 안 15점에서 `elementFromPoint`가 캔버스가 아닌 경우를 `l1LabelCovered`로 셉니다. 전체 화면의 패널 버튼이나 펼친 패널이 캔버스 위에 있으면 이 값이 늘어날 수 있습니다. 일반 화면에는 영향이 없어야 합니다.

**끝내는 기준**: 3절의 기준 3, 4, 7과 7-4의 직접 확인 4, 5, 6.

### 3번. 브라우저 전체 화면 API

**할 것**

1. 들어갈 때 브라우저의 전체 화면 API를 쓸 수 있으면(`document.fullscreenEnabled`, `requestFullscreen`) 함께 요청해 모니터 전체를 씁니다. 대상은 **`document.documentElement`(html)** 로 합니다.
   - 이유: Claude 쪽 서버에서 `#board`를 전체 화면 대상으로 해 보니 board 밖 body의 fixed 요소가 최상위 레이어 뒤로 가려져 보이지 않았습니다. 툴팁(`#hud-tip`), 포커스 표시(`#aim-reticle`), 복사 알림(`#toast`), 범례 팝업(`#help-pop`), `#data-modal`이 모두 board 밖에 있습니다. `document.documentElement`를 대상으로 하면 레이아웃이 그대로이고 fixed 요소도 보였습니다.
2. 지원하지 않거나 요청이 거부되면(Promise 거부, 예외) 페이지 안에서만 넓힙니다. 콘솔 오류를 남기지 않습니다.
3. 브라우저가 전체 화면을 끝내면(`fullscreenchange`에서 `document.fullscreenElement`가 null) 페이지 안 전체 화면도 함께 끝냅니다. 지금 코드에는 fullscreen 관련 리스너가 없으므로 `tab6`에 새로 둡니다.
4. 페이지 안 전체 화면을 끝낼 때(버튼, Esc, F 키, 탭 이동 등) 브라우저 전체 화면 중이면 `document.exitFullscreen()`도 부릅니다.
5. 브라우저 전체 화면을 끝낸 Esc가 페이지까지 전달돼 `stepUp`(선택 해제나 전체 요약 이동)이 함께 실행되면 안 됩니다. 실제 브라우저에서 확인하고 결과를 기록합니다(7-4의 직접 확인 1).
6. 실제 브라우저에서는 전체 화면에 들어가면 뷰포트가 커지면서 resize가 발생해 `App.on('resize')` 경로로도 다시 그려질 수 있습니다. 직접 다시 그리기와 겹쳐 두 번 그려져도 마지막 상태가 같으면 됩니다. 들어가고 나온 뒤의 상태는 4번의 기준을 지킵니다.

**Claude 쪽 서버에서 확인한 것** (Playwright Chromium, `file://`)

- `document.fullscreenEnabled`가 true이고, 클릭 안에서 `requestFullscreen()`이 resolve되고 `fullscreenchange`가 발생했습니다. `exitFullscreen()` 뒤 `fullscreenElement`가 null이 되고 `fullscreenchange`가 다시 발생했습니다.
- 헤드리스에서는 전체 화면에 들어가도 `innerWidth`, `innerHeight`가 그대로(1366x768)이고 window resize 이벤트가 0건이었습니다. 그래서 **구현은 resize 이벤트에 기대지 말고 상태를 바꾼 직후 직접 다시 그려야 합니다.** 측정 스크립트도 헤드리스에서는 페이지 안 전체 화면만으로 측정합니다.
- 헤드리스에서 브라우저 전체 화면 중 `keyboard.press('Escape')`는 브라우저 전체 화면을 끝내지 않았고, 키가 페이지로 전달됐습니다. 그래서 `check52.py roundtrip`의 Esc 항목은 페이지의 keydown Esc 경로(2번 할 것의 Esc 처리)를 확인합니다. 이 경로에서도 `exitFullscreen()`을 불러 브라우저 전체 화면을 함께 끝냅니다.

**끝내는 기준**: 7-4의 직접 확인 1, 2. 헤드리스에서는 3절의 기준 5(Esc 경로)를 지킵니다.

### 4번. 대상 보기와 좁은 화면

**할 것**

1. 관계 그래프의 세 보기(담보별 연결, 종형 구성, 시장 동향) 모두에서 전체 화면을 쓸 수 있습니다. 전체 화면 중에 왼쪽 패널에서 보기 방식을 바꾸면 전체 화면이 유지된 채 보기만 바뀝니다.
2. 좁은 화면(`App.isSheetMode()`, `innerWidth < 1000 || innerHeight > innerWidth`, `core.js` 1760~1761행, `tab6.js` 733행 `isPortraitGraph`)에서는 전체 화면 버튼을 보이지 않습니다. 버튼을 그리지 않거나 숨기면 되고, 둘 다 측정에서 통과로 봅니다("버튼 없음" 또는 "버튼 숨김").
3. 전체 화면 중에 해상도가 바뀌어 좁은 화면이 되면 전체 화면을 끝냅니다(`App.on('resize')`, `tab6.js` 9022~9032행).
4. F 키도 좁은 화면에서는 동작하지 않습니다.
5. 폭 1000 이상 1280 미만의 가로 뷰포트(예: `shoot.py`의 1180x820)는 좁은 화면이 아니므로 버튼이 보입니다. 이 구간은 페이지 스크롤 레이아웃이고 Claude 쪽 서버에서 측정하지 않았습니다. `check52.py full`을 `--sizes 1180x820`으로 실행해 결과를 기록합니다.

**끝내는 기준**: 3절의 기준 3(버튼 숨김 조건)과 7-4의 직접 확인 7.

### 5번. 상태 유지와 전체 화면을 끝내는 조건

**할 것**

1. 들어가고 나올 때 선택(`k`), 필터, 배치, 시점, 번들, 드래그 방식, 확대 배율, 기준 종형(`App.state.base`, 종형 구성의 `varIdx`), 보기 방식, 검색어를 유지합니다. 나온 뒤의 그래프 영역 크기와 노드 화면 좌표는 들어가기 전과 같습니다.
2. 다른 탭으로 가면 전체 화면을 끝냅니다. 탭 이동은 탭 버튼 클릭 말고도 `App.set({ tab })`, `go()`(4837행), popstate(1845~1857행, 브라우저 뒤로 가기), `[`와 `]` 키(5980행), 오른쪽 패널의 `data-go` 버튼(`tab6.js` 6585~6586행 "담보 비교에서 보기", `grGoGateBtn`)으로도 일어납니다. 전체 화면에서는 탭 행이 숨어 있어도 이 경로들은 동작합니다.
3. 전체 화면 끝내기는 **탭 전환을 그리기 전에** 해야 합니다. `renderActiveScreen`(3209행부터)은 탭 전환 스냅샷(`snapScreenTransition` 2784행, `#rtabs`의 버튼 위치)을 먼저 측정하고, 전체 요약으로 갈 때는 `#board`에 지금 rect로 `position:fixed`, `left`, `top`, `width`, `height` 인라인 스타일을 넣고 투명도로 사라지게 합니다(3248~3271행). 그런데 `emit('tab')`은 렌더 뒤에 오고, 지금 core에는 탭 전환 직전 이벤트가 없습니다. 그래서 `showTab`(4755~4773행) 시작이나 `set`(1738행)에서 tab이 바뀔 때 부르는 탭 전환 직전 훅을 core에 하나 추가합니다(emit이나 탭 정의의 훅 호출 등, 방법은 자유).
4. 상세 표 모달을 열면 끝냅니다. 관계 그래프 탭 코드는 `openModal`을 부르지 않으므로(호출은 tab1~tab4뿐) 지금 호출 경로는 없지만, 사양대로 `openModal`(`core.js` 4545~4579행) 맨 앞에 끝내기 훅을 둡니다.
5. 인쇄를 실행하면 끝냅니다. core의 `print`(4918~4929행)는 `[data-print]` 버튼(5833행)에서만 불리고 관계 그래프에는 이 버튼이 없습니다. Ctrl+P 같은 브라우저 인쇄는 이 함수를 거치지 않으므로 `tab6`에서 window의 `beforeprint` 이벤트로 끝냅니다. `print` 맨 앞의 훅은 선택 사항입니다.
6. 전체 화면 여부는 `App.set`으로 다루지 않습니다. core의 `st`(1398~1413행)는 정해진 키만 갖고, `App.set`(1738~1757행)은 바뀐 것이 있으면 `pushHistory`와 전 탭 다시 그리기를 합니다. `tab6`의 지역 변수와 `html`의 data 속성으로 둡니다. 주소(`encodeHash` 1797~1816행)와 `localStorage`(1299행, `postlife-c4-skin`, `postlife-c4-motion` 둘)에 넣지 않습니다.

**관련 코드 위치**

- 상태 유지 경로: `rerenderNet`은 캔버스를 재사용하고 `cam.zoom`, `cam.mode`, `layoutPref`, `state.sel*`, `state.filter`를 그대로 씁니다. `renderAltView`는 `alt.cam`의 `camKey`(preset|varIdx)가 같고 `animate=false`이면 zoom, vx, vy를 유지하고 `dispW`, `dispH`만 갱신합니다(8130~8138행).
- 관계 그래프 내부 상태(보기 방식, 필터, 배치, 시점, 확대 배율, 번들, 드래그 방식, `varIdx`)는 주소에도 `localStorage`에도 없고 `tab6` 안의 `state`, `cam`, `tensor`, `alt`에만 있습니다.

**끝내는 기준**: 3절의 기준 5, 6과 7-4의 직접 확인 8.

### 6번. 문구

1. 6절의 다섯 키를 `core.js`의 문구 표 `COPY`(46행부터. `gr`로 시작하는 키는 355행부터 1202행 사이에 흩어져 있습니다)에 추가합니다. 문구는 한 글자도 바꾸지 않습니다.
2. 버튼의 `aria-label`, `title`, 보이는 글자는 모두 이 키에서 읽습니다. 화면 코드에 문구를 직접 쓰지 않습니다.

**끝내는 기준**: 3절의 기준 9(용어 검사 0건)와 6절 표의 문구가 그대로 쓰였는지 PR 글에 적습니다.

## 3. 끝내는 기준

모두 7절의 명령으로 측정합니다. "전"은 브랜치를 만든 직후 고치기 전의 빌드(7-1의 `out/c52_before.html`), "후"는 고친 뒤의 빌드(`site/proto/console4.html`)입니다.

| 번호 | 기준 | 확인 명령과 읽는 값 |
| --- | --- | --- |
| 1 | 전체 화면이 아닐 때 6개 탭의 캡처와 글자가 전과 같습니다(관계 그래프 툴바 `#gr-cam-bar` 영역은 가림). 9가지 조건 모두 | `check52.py snap`을 전과 후에 실행하고 `cmp`: "모두 같음: True", 종료 코드 0 |
| 2 | 전체 화면이 아닐 때 27건의 그래프 영역 크기, 세 구역 폭, 머리와 탭 행과 하단 안내 행 높이가 전과 같습니다(툴바 행 수가 늘지 않았는지 확인) | `check52.py base`를 전과 후에 실행하고 7-3의 비교 명령: "27 행, 다른 행 0" |
| 3 | 전체 화면 버튼은 폭 1280 이상 7가지 조건의 세 보기(21건)에서 보이고, 터치 1024x1366과 터치 380x800(6건)에서는 보이지 않습니다 | `check52.py full`의 `result`: 21건 "측정", 6건 "버튼 없음" 또는 "버튼 숨김" |
| 4 | 전체 화면에서 그래프 영역이 뷰포트를 채웁니다. 폭 ≥ 뷰포트 폭의 95%, 높이 ≥ 뷰포트 높이의 75%. 앱 머리, 탭 행, 하단 안내 행의 보이는 높이 0이고 보조 기술에서 숨김. 페이지 스크롤 없음(낮은 높이와 터치 조건 포함). 루트 속성 켜짐, 버튼 `aria-pressed` "true" | `full`의 측정 21건: `area.w ≥ 0.95 × vp 폭`, `area.h ≥ 0.75 × vp 높이`, `chrome`의 `head`, `top-head`, `rtabs-wrap`, `foot` 모두 `visH` 0이고 `hiddenAT` true, `doc_equals_viewport`의 `eqW`, `eqH` true, `page_scroll`의 `scrollX`, `scrollY` false, `on` true, `btn_after.pressed` "true" |
| 5 | 들어갔다 나오면 선택, 필터, 배치, 시점, 번들, 드래그 방식, 확대 배율, 기준 종형, 보기 방식, 그래프 영역 크기, 노드 화면 좌표가 들어가기 전과 같습니다. Esc, 버튼, 탭 전환 각각 | `check52.py roundtrip`의 측정 21건: `esc.full_off`, `button.full_off`, `tab.full_off_on_other_tab` 모두 true, `esc.diff`, `button.diff`, `tab.diff` 모두 빈 목록. `tab_control.diff`도 빈 목록(지금 27건 모두 0) |
| 6 | 두 패널이 접힌 상태로 시작하고, 펼쳐도 캔버스 크기가 그대로이며 뷰포트 밖으로 나가지 않습니다. 상세 닫기 뒤에도 전체 화면과 캔버스 크기가 유지됩니다 | `full`의 측정 21건: `panels_collapsed_at_start` true, `left_start.btn.exp` "false", `left_open.aria_expanded` "true", `left_open.canvas_same` true, `left_open.inView` true, `left_open.visW` > 0, `right_open.visW` > 0, `right_open.inView` true, `right_open.canvas_same` true, `right_open.full_still_on` true, `right_open.close_btn.visible` true, `right_closed_after_btn`의 `visW` 0 또는 `hiddenAT` true, `canvas_same` true, `full_still_on` true |
| 7 | 전체 화면 상태의 담보별 연결에서 노드가 캔버스 밖 0, 이름표가 캔버스 밖 0, 이름표 겹침 0, 회사 이름표 누락과 레이어 제목 누락이 같은 조건의 일반 화면 값 이하 | `check52.py labels`의 측정 7건: `full.node_outside` 0, `full.label_outside` 0, `full.label_overlap` 0, `full.l1_label_missing` ≤ `normal.l1_label_missing`, `full.layer_missing` 개수 ≤ `normal.layer_missing` 개수 |
| 8 | 콘솔 오류 0, 외부 요청 0 | `full`, `roundtrip`, `labels`, `snap`의 `console_errors` 모두 빈 목록, `full`의 `external_requests` 빈 목록 |
| 9 | 용어 검사 0건 | `python proto_src/console4/terms_check.py --built`: 0건 |
| 10 | `graph_check.py`의 실패 항목이 전과 같습니다 | 7-1의 `out/gc_before.json`과 후의 `out/gc_after.json`: 상태 수와 실패 항목이 같음 |
| 11 | 레이아웃 속성 전환과 애니메이션 0, 콘솔 오류 0, 외부 요청 0 | `python proto_src/console4/shoot.py out/c52_shots`: 출력의 "레이아웃 유발 전환/애니메이션" 0, "레이아웃 속성 전환/애니메이션" 0, "오류와 외부 요청: 없음", "넘침" 값이 모두 0px |
| 12 | 테스트 실패 0 | `python -m pytest -q`: 실패 0, 통과 수를 기록 |
| 13 | 다시 빌드해도 `git status`가 깨끗합니다 | `python proto_src/console4/build.py` 뒤 `git status` |

- 기준 4의 하한은 이렇게 정했습니다. 지금 1366x768에서 그래프 밖은 위 183px, 아래 31px, 왼쪽 208px, 오른쪽 326px인데, 이것을 모두 빼더라도 가운데 구역 안에는 툴바, 탐색 경로 행, 캔버스 아래 안내(담보별 연결)가 높이를 차지합니다. 그래서 높이는 75%로, 폭은 95%로 정했습니다. 이 하한을 지키지 못하는 조건이 있으면 기준을 바꾸지 말고 조건과 값을 기록에 적어 PR 글의 "제안"에 올립니다.
- 측정 스크립트가 측정하지 못하는 것(브라우저 전체 화면 API의 실제 동작, 키보드 포커스, 보조 기술 숨김, 다크 모드, 모달과 인쇄)은 7-4의 방법으로 확인하고 결과를 기록에 적습니다.

## 4. 알림 (측정하지 않은 것, 판단은 사용자)

- **큰 캔버스의 프레임 비용**: 1920x1080 전체 화면에서 캔버스가 약 1920x1080(dpr 2이면 내부 3840x2160)으로 지금(927x727)의 약 3배 면적이 됩니다. `drawTensorFrame` 비용이 늘 수 있습니다. `shoot.py`의 관계 그래프 프레임 측정은 전체 화면에 들어가지 않으므로 이 차이를 측정하지 않습니다. 실제 브라우저에서 전체 화면 상태로 회전, 확대, 드래그를 해 보고 끊김이 느껴지면 기록에 적습니다. 측정하지 않았습니다.
- **dpr 변화**: 전체 화면에서 다른 모니터로 옮겨 dpr이 바뀌는 경우를 감지하는 코드는 지금도 없습니다. 이번 범위가 아닙니다.
- **태블릿과 휴대폰**: 태블릿 사파리(iPadOS)의 요소 전체 화면 지원, 안드로이드 크롬의 동작은 확인하지 못했습니다. 버튼은 좁은 화면에서 숨기므로 가로로 든 태블릿(터치 1280x680)만 해당합니다. 지원하지 않으면 페이지 안 전체 화면만 동작하면 됩니다.
- **사용자 동작 요구**: 브라우저는 사용자 동작(클릭, 키 입력) 안에서만 `requestFullscreen`을 허용합니다. Playwright의 evaluate는 사용자 동작으로 취급되므로 헤드리스에서는 이 제한을 확인할 수 없습니다. 버튼과 F 키 말고 자동으로 전체 화면을 요청하는 경로를 만들지 않습니다.
- **요청 48과의 관계**: 2026-12-08부터 이 지시서를 요청 48의 PR 23번보다 먼저 진행합니다(사람이 할 일의 "순서 변경"). 3절 기준 1, 2, 10의 "전"은 지금 `origin/main`에서 만든 빌드이고, 1절의 값이 그대로 기준입니다. 요청 48이 나중에 머지되면 그래프 영역 안의 배치와 이름표 지표는 달라지지만 그래프 영역 크기와 구역 폭은 같습니다.
- 수치는 8개사(2026-12-07 07:03 자료) 빌드 기준입니다. 3개사 빌드는 측정하지 않았습니다.

## 5. 고치지 않을 것, 수정할 수 있는 파일과 금지 파일

- **고치지 않을 것**:
  - 전체 화면이 아닐 때의 화면(툴바 버튼 하나 말고). 다른 5개 탭.
  - 관계 그래프의 배치, 카메라 값, 이름표 후보 위치(요청 48의 일).
  - 기존 Esc 동작(전체 화면이 아닐 때 선택 해제, 전체 요약 이동)과 기존 `#ev-x`의 선택 해제 동작.
- **수정 가능**:
  - `proto_src/console4/tab6.js`: 전체 화면 상태와 들어가기, 끝내기, 버튼과 패널 버튼, 키 처리, `fullscreenchange`와 `beforeprint` 리스너, resize와 탭 이동 때 끝내기, 다시 그리기와 포커스 복원.
  - `proto_src/console4/tab6.css`: `html[data-gr-full="on"]` 상태의 셸 숨김, html과 body 높이 고정과 스크롤 막기, `#board`를 뷰포트 전체로, 겹침 패널, 좁은 화면에서 버튼 숨김.
  - `proto_src/console4/core.js`: 아래 범위만 고칩니다.
    - 문구 표 `COPY`에 6절의 다섯 키 추가.
    - 탭 전환 직전 훅 하나(`showTab` 시작이나 `set`에서 tab이 바뀔 때).
    - `openModal` 맨 앞의 끝내기 훅, 필요하면 `print` 맨 앞의 끝내기 훅.
    - Esc를 core 쪽에서 처리하기로 했다면 `stepUp` 맨 앞의 탭 훅 호출.
    - 이 훅들은 관계 그래프 탭이 전체 화면이 아닐 때 아무것도 하지 않아야 합니다. 다른 탭의 동작은 바뀌지 않습니다.
  - `proto_src/console4/API.md`(선택): 화면 폭 표(214행 근처)나 키보드 설명에 전체 화면 모드와 F, Esc를 적을 수 있습니다.
  - `proto_src/console4/graph_check.py`: 전체 화면 상태의 검사를 **더하는 것만** 됩니다. 기존 검사와 기준을 느슨하게 하지 않습니다. 요청 48도 이 파일을 고치므로 머지할 때 두 변경을 모두 남깁니다.
  - 빌드 산출물 `site/proto/console4.html`(`python proto_src/console4/build.py`로만), 기록 `docs/antigravity_log.md`.
- **수정 금지**:
  - `proto_src/console4/style.css`, `proto_src/console4/tpl.html`. 전체 화면 규칙은 `tab6.css`에서 덮을 수 있고, 버튼과 패널 버튼은 `tab6.js`가 만들 수 있습니다. 꼭 필요하면 고치지 말고 PR 글의 "제안"에 이유를 적습니다. 특히 `style.css` 664~691행의 규칙 문자열은 테스트가 글자 그대로 검사합니다.
  - 점검과 빌드 도구 `shoot.py`, `terms_check.py`, `build.py`. 점검 도구의 기준을 완화하지 않습니다.
  - 화면 자료 `proto_src/console4/`의 `d.json`, `sales.json`, `gate.json`, `cover.json`, `combo.json`, `graph.json`.
  - 다른 탭의 화면 코드 `tab1.js`~`tab5.js`, `tab4.src.js`, 각 탭의 css.
  - `src/`, `scripts/`, `tests/`, `data/`, `proto_src/graph/`, `proto_src/deck/`, `proto_src/form/`, `presentation_animation/`, `docs/`(기록 파일 제외), `site/`의 다른 파일.
  - 측정 스크립트는 저장소 밖에 두고 결과만 기록합니다.

## 6. 화면 문구

아래 다섯 키를 `core.js`의 `COPY`에 추가하고 문구를 한 글자도 바꾸지 않고 씁니다. 다섯 문구는 용어 검사(`terms_check.check_tokens`)에서 오류 0건이었습니다.

| 키 | 문구 | 쓰는 곳 |
| --- | --- | --- |
| `grFullOn` | 전체 화면 | 일반 화면의 전체 화면 버튼(`button[data-gr-full]`) |
| `grFullOff` | 전체 화면 끝내기 | 전체 화면일 때의 같은 버튼 |
| `grFullLeftOpen` | 필터와 범례 열기 | 왼쪽 패널이 접혀 있을 때의 `[data-gr-full-left]` |
| `grFullLeftClose` | 필터와 범례 닫기 | 왼쪽 패널이 펼쳐져 있을 때의 `[data-gr-full-left]` |
| `grFullRightClose` | 상세 닫기 | 오른쪽 상세 패널의 `[data-gr-full-right-close]` |

이 밖의 문구(예: 단축키 안내, 상세를 다시 여는 버튼)가 필요하면 PR 글의 "문구 요청"에 키 이름 제안과 함께 적습니다.

## 7. 확인 방법

### 7-1. 빌드와 고치기 전 기준값

모두 저장소 밖(git 제외 폴더 `out/`)에 만들고 커밋하지 않습니다. `graph_check.py`는 `--out`을 빼면 저장소 안 기본 경로에 쓰므로 꼭 `--out`을 줍니다.

```bash
mkdir -p out
# 0. 고치기 전 비교용(브랜치를 만든 직후, 고치기 전에 한 번만)
python proto_src/console4/build.py out/c52_before.html
python proto_src/console4/graph_check.py --html out/c52_before.html --out out/gc_before.json
PYTHONPATH=src python <임시 폴더>/check52.py base out/c52_before.html out/c52_base_before.json
PYTHONPATH=src python <임시 폴더>/check52.py snap out/c52_before.html out/c52_snap_before.json

# 1. 고친 뒤 빌드
python proto_src/console4/build.py
```

- 고치기 전에 `python proto_src/console4/build.py`만 실행하면 `git status`가 깨끗해야 합니다.
- `snap`은 9가지 조건 x 6개 탭을 캡처하므로 시간이 걸립니다. 실행 시간 제한이 있는 환경이면 `--sizes`로 나눠 실행하고, 전과 후를 같은 나눔으로 실행합니다.

### 7-2. 측정 스크립트 `check52.py`

아래 스크립트를 저장소 밖의 임시 폴더에 `check52.py`로 저장하고 **저장소 루트에서** `PYTHONPATH=src`로 실행합니다. `proto_src/console4/graph_check.py`의 `wait_tensor`, `wait_alt`, `open_node`, `SCREEN_JS`, `layout_metrics`를 가져다 씁니다. Playwright(Chromium)가 필요하고, `cmp`에는 Pillow가 필요합니다. 스크립트와 출력은 커밋하지 않습니다. Claude 쪽 서버에서 이 스크립트를 지금 빌드에 실행해 1절의 표를 만들었습니다. 같은 빌드를 두 번 `snap`해 `cmp`한 결과(1366x768, 터치 380x800)는 글자와 픽셀 차이가 모두 0이었습니다.

전체 화면 버튼이 아직 없어 지금 빌드에서는 실행할 수 없는 분기(`full`, `roundtrip`, `labels`의 측정 부분)는 전체 화면을 흉내 낸 임시 빌드에서 실행해 확인했습니다(1366x768에서 그래프 영역 1342x669px, 뷰포트 폭의 98%, 높이의 87%). 임시 빌드는 사양을 다 지키지 않는 흉내이므로, 실제 구현에서 스크립트가 오류를 내거나 측정이 구현과 맞지 않으면 끝내는 기준을 바꾸지 말고 스크립트의 문제와 고친 내용을 PR 글에 적습니다.

```python
"""관계 그래프 전체 화면 측정(요청 52). 저장소 루트에서 PYTHONPATH=src 로 실행한다.
proto_src/console4/graph_check.py 의 wait_tensor, wait_alt, SCREEN_JS, layout_metrics 를 그대로 쓴다. Playwright(Chromium)와 Pillow 가 필요하다.

  python check52.py base <HTML> <결과 JSON> [--sizes ...]
      지금 화면의 크기. 해상도 x 보기 3(담보별 연결, 종형 구성, 시장 동향)마다 뷰포트, 그래프 영역(담보별 연결은 캔버스
      #gr-tensor-canvas, 나머지는 SVG 를 담은 #gr-net)의 폭, 높이, 뷰포트 대비 넓이 비율, #z-left/#z-center/#z-right 폭,
      앱 머리(#head 공지 행, #top-head 제목과 조건 행, #cond, #scope), 탭 행(#rtabs-wrap), 하단 안내 행(#foot) 높이,
      페이지 스크롤(문서 크기와 뷰포트), 좁은 화면 목록(#gr-nl-under) 여부.
  python check52.py full <HTML> <결과 JSON> [--sizes ...]
      button[data-gr-full] 버튼(루트 요소 html 도 data-gr-full 속성을 가지므로 button 으로 한정한다)이 없으면 "버튼 없음", 있어도 보이지 않으면 "버튼 숨김"으로 기록한다. 보이면 클릭해 들어간 뒤
      html[data-gr-full="on"] 확인, 그래프 영역 크기와 비율, 머리, 탭 행, 하단 안내 행의 보이는 높이와 보조 기술 숨김,
      페이지 스크롤(문서 크기 == 뷰포트), 두 패널의 접힘, 왼쪽 패널([data-gr-full-left])을 펼쳤을 때와 노드를 선택해
      오른쪽 상세가 열렸을 때 캔버스 크기 불변, 패널이 뷰포트 안인지, 상세 닫기([data-gr-full-right-close]), 콘솔 오류.
  python check52.py roundtrip <HTML> <결과 JSON> [--sizes ...]
      들어가기 전 상태(선택, 배치, 시점, 번들, 드래그 방식, 확대 배율, 필터, 기준 종형, 그래프 영역 크기, 노드 화면 좌표)를
      기록하고, 전체 화면에 들어갔다 Esc 로 나오기, 버튼으로 나오기, 다른 탭으로 갔다 돌아오기를 각각 한 뒤 같은지 비교한다.
      탭 왕복은 전체 화면 없이 왕복한 대조(tab_control)도 함께 기록한다.
  python check52.py labels <HTML> <결과 JSON> [--sizes ...]
      담보별 연결 보기의 이름표 지표를 일반 화면과 전체 화면(버튼이 있을 때)에서 구해 나란히 기록한다.
  python check52.py snap <HTML> <결과 JSON> [--sizes ...]
      전체 화면이 아닐 때 6개 탭(brief, market, gate, cover, insight, graph) 첫 화면의 캡처(PNG, 결과 JSON 옆
      <결과 JSON 이름>_png 폴더)와 글자(innerText)를 저장한다. 관계 그래프 탭은 툴바(#gr-cam-bar)를 캡처에서 가리고
      글자에서 뺀다.
  python check52.py cmp <snap A JSON> <snap B JSON> <결과 JSON>
      두 snap 을 탭별로 비교한다(글자 일치, 픽셀 차이 개수). 모두 같으면 종료 코드 0, 다르면 1.
  python check52.py table <base 결과 JSON>      base 결과를 마크다운 표로 출력한다.
  python check52.py table-full <full 결과 JSON> full 결과를 마크다운 표로 출력한다.

해상도 끝에 t 를 붙이면 터치 조건(has_touch, is_mobile). 기본은 아홉 조건:
1920x1080,1600x900,1366x768,1280x800,1280x600,1366x650,1280x680t,1024x1366t,380x800t
브라우저의 전체 화면 API(requestFullscreen)는 헤드리스에서 기대할 수 없어 페이지 안 전체 화면 상태만 측정한다.
"""
import asyncio, hashlib, itertools, json, math, sys
from pathlib import Path

sys.path.insert(0, str(Path('proto_src/console4').resolve()))
import graph_check as gc  # noqa: E402
from playwright.async_api import async_playwright  # noqa: E402

SIZES9 = '1920x1080,1600x900,1366x768,1280x800,1280x600,1366x650,1280x680t,1024x1366t,380x800t'
VIEWS = [('cover', '담보별 연결'), ('variant', '종형 구성'), ('news', '시장 동향')]
TABS = ['brief', 'market', 'gate', 'cover', 'insight', 'graph']
FULL_BTN, FULL_LEFT, FULL_RIGHT_CLOSE = 'button[data-gr-full]', '[data-gr-full-left]', '[data-gr-full-right-close]'
CHROME_IDS = ['head', 'top-head', 'cond', 'scope', 'rtabs-wrap', 'foot']

# 공통 DOM 도우미. vis(el): 표시 여부와 뷰포트와 겹치는 크기, hidAT(el): 보조 기술에서 숨겨졌는지
HELPERS_JS = r"""
const q = s => document.querySelector(s);
const VW = innerWidth, VH = innerHeight;
const hidAT = el => { for (let e = el; e && e.nodeType === 1; e = e.parentElement) { const c = getComputedStyle(e);
  if (c.display === 'none' || c.visibility === 'hidden' || e.hidden || e.getAttribute('aria-hidden') === 'true' || e.inert) return true; } return false; };
const vis = el => { if (!el) return null; const c = getComputedStyle(el);
  const r = el.getBoundingClientRect();
  const shown = c.display !== 'none' && c.visibility !== 'hidden' && !el.hidden;
  const ix = Math.max(0, Math.min(r.right, VW) - Math.max(r.left, 0)), iy = Math.max(0, Math.min(r.bottom, VH) - Math.max(r.top, 0));
  return { display: c.display, w: shown ? r.width : 0, h: shown ? r.height : 0, left: r.left, top: r.top, right: r.right, bottom: r.bottom,
    visW: shown ? ix : 0, visH: shown ? iy : 0, hiddenAT: hidAT(el), inView: r.left >= -0.5 && r.top >= -0.5 && r.right <= VW + 0.5 && r.bottom <= VH + 0.5 }; };
const area = view => view === 'cover' ? q('#gr-tensor-canvas') : q('#gr-net');
"""

STRUCT_JS = "(view) => {" + HELPERS_JS + r"""
  scrollTo(0, 0);
  const a = area(view), svg = view === 'cover' ? null : q('.gr-alt-svg');
  const ar = a ? a.getBoundingClientRect() : null;
  const ratio = ar ? (ar.width * ar.height) / (VW * VH) : null;
  const chrome = {}; CHROME_IDS.forEach(id => { chrome[id] = vis(q('#' + id)); });
  const board = q('#board'), br = board ? board.getBoundingClientRect() : null;
  const de = document.documentElement;
  const sw = Math.max(de.scrollWidth, document.body.scrollWidth), sh = Math.max(de.scrollHeight, document.body.scrollHeight);
  const fb = q('button[data-gr-full]');
  const under = q('#gr-nl-under');
  const sheet = App.isSheetMode ? App.isSheetMode() : null;
  return {
    vp: { w: VW, h: VH, clientW: de.clientWidth, clientH: de.clientHeight },
    area: ar ? { el: a.id, w: ar.width, h: ar.height, x: ar.left, y: ar.top, ratio, display: getComputedStyle(a).display } : null,
    svg: svg ? (() => { const r = svg.getBoundingClientRect(); return { w: r.width, h: r.height }; })() : null,
    zones: { left: vis(q('#z-left')), center: vis(q('#z-center')), right: vis(q('#z-right')) },
    chrome,
    topChromeH: br ? br.top + scrollY : null,
    footH: chrome['foot'] ? chrome['foot'].h : null,
    scroll: { docW: sw, docH: sh, scrollX: sw > VW + 1, scrollY: sh > VH + 1 },
    narrow: { sheetMode: sheet, portrait: App.isPortrait ? App.isPortrait() : null, mode: App.mode ? App.mode() : null,
      listUnder: !!under, listUnderH: under ? under.getBoundingClientRect().height : 0,
      canvasShown: !!(a && a.getBoundingClientRect().width > 0 && getComputedStyle(a).display !== 'none') },
    fullBtn: fb ? { visible: !!(fb.offsetWidth || fb.offsetHeight), text: fb.textContent.trim(), pressed: fb.getAttribute('aria-pressed') } : null,
    fullOn: de.dataset.grFull || null,
    docVsView: { eqW: sw === VW, eqH: sh === VH },
  };
}"""

STATE_JS = "(view) => {" + HELPERS_JS + r"""
  const pr = q('[data-gr-preset].is-on');
  const attr = (sel, name) => [...document.querySelectorAll(sel + '.is-on')].map(b => b.getAttribute(name));
  const dbg = App.graphDebugState ? App.graphDebugState() : null;
  const zt = q('#gr-nh-pct') || q('#gr-alt-pct');
  const a = area(view), ar = a ? a.getBoundingClientRect() : null;
  return {
    tab: App.state.tab, base: App.state.base, preset: pr ? pr.dataset.grPreset : null,
    lay: attr('[data-gr-lay]', 'data-gr-lay'), cam: attr('[data-gr-cam]', 'data-gr-cam'),
    bundle: attr('[data-gr-bundle-mode]', 'data-gr-bundle-mode'), drag: attr('[data-gr-drag-mode]', 'data-gr-drag-mode'),
    zoomText: zt ? zt.textContent.trim() : null,
    filters: [...document.querySelectorAll('[data-gr-filter][aria-pressed="true"],[data-gr-filter].is-on')].map(b => b.dataset.grFilter),
    search: (q('#gr-search') || {}).value || '',
    sel: dbg && dbg.ready ? dbg.sel : null, camState: dbg && dbg.ready ? dbg.cam : null,
    layoutMode: dbg && dbg.ready ? dbg.layoutMode : null,
    area: ar ? { w: ar.width, h: ar.height } : null,
  };
}"""

ALT_NODES_JS = "(view) => {" + HELPERS_JS + r"""
  const svg = q('#gr-vt-svg, #gr-mk-svg'); const a = area(view); if (!svg || !a) return null;
  const o = a.getBoundingClientRect();
  return [...svg.querySelectorAll('.gr-l-nodes > .gr-v')].map(el => { const r = el.getBoundingClientRect();
    return { id: el.dataset.grId, kind: el.dataset.grKind, x: r.left + r.width / 2 - o.left, y: r.top + r.height / 2 - o.top, r: el.dataset.grR || '' }; });
}"""

STD_IDS_JS = """() => { const r = JSON.parse(document.getElementById('graph-data').textContent);
  const k = r.kinds.indexOf('표준담보'); return r.nodes.filter(n => n[1] === k).map(n => n[0]); }"""


def parse_size(sz):
    touch = sz.endswith('t')
    w, h = map(int, sz.rstrip('t').split('x'))
    return w, h, touch


async def open_page(b, url, size, hash_='#t=graph'):
    w, h, touch = parse_size(size)
    ctx = await b.new_context(viewport={'width': w, 'height': h}, device_scale_factor=1, has_touch=touch, is_mobile=touch)
    await ctx.add_init_script("try{localStorage.setItem('postlife-c4-skin','light');localStorage.setItem('postlife-c4-motion','off')}catch(e){}")
    pg = await ctx.new_page()
    pg.errs, pg.ext = [], []
    pg.on('console', lambda m: pg.errs.append(m.text[:200]) if m.type == 'error' else None)
    pg.on('pageerror', lambda e: pg.errs.append('pageerror ' + str(e)[:200]))
    pg.on('request', lambda r: pg.ext.append(r.url[:80]) if not r.url.startswith(('file:', 'data:', 'blob:')) else None)
    await pg.goto(url + hash_)
    await pg.wait_for_timeout(500)
    try:
        await pg.evaluate("() => App.set({ motion: 'off' })")
    except Exception:
        pass
    return ctx, pg


async def cur_view(pg, view):
    """지금 켜진 보기(cover, variant, news). 표준담보를 선택하면 종형 구성과 시장 동향에서 담보별 연결로 바뀔 수 있다."""
    try:
        v = await pg.evaluate("() => { const b = document.querySelector('[data-gr-preset].is-on'); return b ? b.dataset.grPreset : null; }")
    except Exception:
        v = None
    return v if v in ('cover', 'variant', 'news') else view


async def wait_view(pg, view):
    """보기가 그려질 때까지 기다린다. 실패해도 예외 없이 False."""
    view = await cur_view(pg, view)
    try:
        if view == 'cover':
            await gc.wait_tensor(pg)
        else:
            await gc.wait_alt(pg, '#gr-vt-svg' if view == 'variant' else '#gr-mk-svg')
        await pg.wait_for_timeout(200)
        return True
    except Exception:
        return False


async def goto_view(pg, view):
    if view != 'cover':
        await pg.evaluate("(s) => document.querySelector(s).click()", f'[data-gr-preset="{view}"]')
        await pg.wait_for_timeout(250)
    ok = await wait_view(pg, view)
    if view == 'cover' and not ok:  # 좁은 화면에서 캔버스가 없을 수 있다
        await pg.wait_for_timeout(500)
    return ok


async def view_labels(pg):
    return await pg.evaluate("() => Object.fromEntries([...document.querySelectorAll('[data-gr-preset]')].map(b => [b.dataset.grPreset, b.dataset.tipTitle || b.textContent.trim().replace(/\\s+/g, ' ').slice(0, 20)]))")


async def struct(pg, view):
    view = await cur_view(pg, view)
    return await pg.evaluate(STRUCT_JS.replace('CHROME_IDS', json.dumps(CHROME_IDS)), view)


def rnd(o, n=1):
    if isinstance(o, float):
        return round(o, n if abs(o) >= 1 or o == 0 else 3)
    if isinstance(o, dict):
        return {k: rnd(v, n) for k, v in o.items()}
    if isinstance(o, list):
        return [rnd(v, n) for v in o]
    return o


# ---------------- base ----------------
def base_row(size, view, view_label, ok, st, errs):
    ch = st['chrome']
    return {
        'size': size, 'view': view, 'view_label': view_label, 'ready': ok,
        'vp': st['vp'], 'area': st['area'], 'svg': st['svg'],
        'zone_w': {k: (v['w'] if v else None) for k, v in st['zones'].items()},
        'zone_display': {k: (v['display'] if v else None) for k, v in st['zones'].items()},
        'chrome_h': {k: (ch[k]['h'] if ch[k] else None) for k in CHROME_IDS},
        'top_chrome_h': st['topChromeH'], 'foot_h': st['footH'],
        'scroll': st['scroll'], 'narrow': st['narrow'], 'full_button': st['fullBtn'], 'full_on': st['fullOn'],
        'console_errors': errs,
    }


async def run_base(url, out, sizes):
    res = []
    async with async_playwright() as p:
        b = await p.chromium.launch()
        for sz in sizes:
            ctx, pg = await open_page(b, url, sz)
            await wait_view(pg, 'cover')
            labels = await view_labels(pg)
            for view, nm in VIEWS:
                ok = await goto_view(pg, view)
                st = await struct(pg, view)
                res.append(base_row(sz, view, labels.get(view, nm), ok, st, list(pg.errs)))
            await ctx.close()
        await b.close()
    return {'mode': 'base', 'html': url, 'sizes': sizes, 'rows': rnd(res)}


# ---------------- full ----------------
def hid_row(st):
    return {k: ({'visH': round(v['visH'], 1), 'hiddenAT': v['hiddenAT']} if v else None) for k, v in st['chrome'].items() if k in ('head', 'top-head', 'rtabs-wrap', 'foot')}


def same_size(a, b, tol=0.5):
    return bool(a and b and abs(a['w'] - b['w']) <= tol and abs(a['h'] - b['h']) <= tol)


async def settle(pg, view, tries=12):
    """그래프 영역 크기가 두 번 연속 같을 때까지 기다린다(다시 그리기가 늦어도 옛 크기를 읽지 않게)."""
    prev = None
    for _ in range(tries):
        cur = await pg.evaluate("(v) => { const a = v === 'cover' ? document.querySelector('#gr-tensor-canvas') : document.querySelector('#gr-net'); if (!a) return null; const r = a.getBoundingClientRect(); return [Math.round(r.width), Math.round(r.height), document.documentElement.dataset.grFull || '']; }", await cur_view(pg, view))
        if cur is not None and cur == prev:
            return True
        prev = cur
        await pg.wait_for_timeout(150)
    return False


async def select_std(pg, view):
    ids = await pg.evaluate(STD_IDS_JS)
    if not ids:
        return None
    await gc.open_node(pg, ids[0])
    await pg.wait_for_timeout(500)
    await wait_view(pg, view)
    return ids[0]


async def enter_full(pg, view):
    await pg.locator(FULL_BTN).first.click()
    await pg.wait_for_timeout(450)
    await wait_view(pg, view)
    await settle(pg, view)


async def run_full(url, out, sizes):
    res = []
    async with async_playwright() as p:
        b = await p.chromium.launch()
        for sz in sizes:
            for view, nm in VIEWS:
                ctx, pg = await open_page(b, url, sz)
                await wait_view(pg, 'cover')
                ok = await goto_view(pg, view)
                row = {'size': sz, 'view': view, 'view_label': nm, 'ready': ok}
                pre = await struct(pg, view)
                row['pre'] = {'area': pre['area'], 'ratio': pre['area'] and pre['area']['ratio'], 'fullBtn': pre['fullBtn']}
                if pre['fullBtn'] is None:
                    row['result'] = '버튼 없음'
                elif not pre['fullBtn']['visible']:
                    row['result'] = '버튼 숨김'
                else:
                    await enter_full(pg, view)
                    st = await struct(pg, view)
                    row['result'] = '측정'
                    row['on'] = st['fullOn'] == 'on'
                    row['area'] = st['area']
                    row['svg'] = st['svg']
                    row['chrome'] = hid_row(st)
                    row['page_scroll'] = st['scroll']
                    row['doc_equals_viewport'] = st['docVsView']
                    row['btn_after'] = st['fullBtn']
                    zl, zr = st['zones']['left'], st['zones']['right']
                    lbtn = await pg.evaluate("() => { const b = document.querySelector('[data-gr-full-left]'); return b ? { exp: b.getAttribute('aria-expanded'), visible: !!(b.offsetWidth || b.offsetHeight) } : null; }")
                    row['left_start'] = {'btn': lbtn, 'visW': zl['visW'], 'hiddenAT': zl['hiddenAT']}
                    row['right_start'] = {'visW': zr['visW'], 'hiddenAT': zr['hiddenAT']}
                    row['panels_collapsed_at_start'] = bool((zl['visW'] == 0 or zl['hiddenAT']) and (zr['visW'] == 0 or zr['hiddenAT']))
                    a0 = st['area']
                    # 왼쪽 패널 펼치기
                    if lbtn and lbtn['visible']:
                        await pg.locator(FULL_LEFT).first.click()
                        await pg.wait_for_timeout(350)
                        s2 = await struct(pg, view)
                        lb2 = await pg.evaluate("() => document.querySelector('[data-gr-full-left]').getAttribute('aria-expanded')")
                        row['left_open'] = {'aria_expanded': lb2, 'visW': s2['zones']['left']['visW'], 'inView': s2['zones']['left']['inView'],
                                            'hiddenAT': s2['zones']['left']['hiddenAT'], 'canvas_same': same_size(a0, s2['area']),
                                            'area': s2['area'] and {'w': s2['area']['w'], 'h': s2['area']['h']},
                                            'zoneRect': {k: s2['zones']['left'][k] for k in ('left', 'right', 'top', 'bottom')}}
                        await pg.locator(FULL_LEFT).first.click()
                        await pg.wait_for_timeout(300)
                    else:
                        row['left_open'] = '왼쪽 패널 버튼 없음 또는 숨김'
                    # 노드 선택으로 오른쪽 상세 열기
                    sid = await select_std(pg, view)
                    eff = await cur_view(pg, view)
                    switched = eff != view
                    s3 = await struct(pg, view)
                    cb = await pg.evaluate("() => { const b = document.querySelector('[data-gr-full-right-close]'); return b ? { visible: !!(b.offsetWidth || b.offsetHeight), exp: b.getAttribute('aria-expanded') } : null; }")
                    row['right_open'] = {'selected': sid, 'view_switched_to': eff if switched else None, 'visW': s3['zones']['right']['visW'], 'inView': s3['zones']['right']['inView'],
                                         'hiddenAT': s3['zones']['right']['hiddenAT'], 'canvas_same': same_size(a0, s3['area']),
                                         'area': s3['area'] and {'w': s3['area']['w'], 'h': s3['area']['h']}, 'close_btn': cb,
                                         'zoneRect': {k: s3['zones']['right'][k] for k in ('left', 'right', 'top', 'bottom')},
                                         'full_still_on': s3['fullOn'] == 'on'}
                    if cb and cb['visible']:
                        await pg.locator(FULL_RIGHT_CLOSE).first.click()
                        await pg.wait_for_timeout(350)
                        s4 = await struct(pg, view)
                        row['right_closed_after_btn'] = {'visW': s4['zones']['right']['visW'], 'hiddenAT': s4['zones']['right']['hiddenAT'],
                                                         'canvas_same': same_size(a0, s4['area']), 'full_still_on': s4['fullOn'] == 'on'}
                        if switched:  # 선택이 보기를 바꿨으면 보기가 같은 닫은 뒤 크기를 기준으로 다시 비교한다
                            row['right_open']['canvas_same'] = same_size(s4['area'], s3['area'])
                            row['right_closed_after_btn']['canvas_same'] = same_size(s4['area'], s3['area'])
                    row['console_errors'] = list(pg.errs)
                row['external_requests'] = list(pg.ext)
                row.setdefault('console_errors', list(pg.errs))
                await ctx.close()
                res.append(row)
        await b.close()
    return {'mode': 'full', 'html': url, 'sizes': sizes, 'rows': rnd(res)}


# ---------------- roundtrip ----------------
async def setup_state(pg, view):
    """들어가기 전에 선택, 배치, 시점, 번들, 확대 배율, 필터, 기준 종형을 기본값과 다르게 만든다."""
    steps = []
    bases = await pg.evaluate("() => Object.keys(App.S['기준별'] || {})")
    if len(bases) > 1:
        await pg.evaluate("(b) => App.set({ base: b })", bases[1])
        await pg.wait_for_timeout(400)
        steps.append('base')
    ok = await goto_view(pg, view)
    async def click(sel):
        try:
            n = await pg.evaluate("(s) => { const e = document.querySelector(s); if (!e || e.disabled) return 0; e.click(); return 1; }", sel)
            await pg.wait_for_timeout(250)
            await wait_view(pg, view)
            if n:
                steps.append(sel)
        except Exception:
            pass
    if view == 'cover':
        for s in ('[data-gr-lay="venn"]', '[data-gr-cam="front"]', '[data-gr-bundle-mode="curve"]', '[data-gr-drag-mode="pan"]', '[data-gr-zoom-step="1"]', '[data-gr-filter="f:win"]'):
            await click(s)
    else:
        for s in ('[data-gr-alt-zoom="1"]', '[data-gr-filter="f:win"]'):
            await click(s)
    if view == 'news':  # 표준담보를 선택하면 담보별 연결로 바뀌어 시장 동향 상태를 측정하지 못한다
        steps.append('select:skipped(news)')
    else:
        sid = await select_std(pg, view)
        steps.append('select:' + str(sid))
    return steps


async def node_coords(pg, view):
    if view == 'cover':
        sc = await pg.evaluate(gc.SCREEN_JS)
        if not sc:
            return None
        return {'l1': {n['id']: [round(n['sx'], 1), round(n['sy'], 1)] for n in sc['l1']},
                'l2': {n['id']: [round(n['sx'], 1), round(n['sy'], 1)] for n in sc['l2'] if n.get('keep', True)}}
    ns = await pg.evaluate(ALT_NODES_JS, view)
    if ns is None:
        return None
    return {'nodes': {f"{n['kind']}:{n['id']}": [round(n['x'], 1), round(n['y'], 1)] for n in ns}}


async def capture(pg, view):
    view = await cur_view(pg, view)
    s = await pg.evaluate(STATE_JS, view)
    s['coords'] = await node_coords(pg, view)
    return s


def diff_state(a, b, tol=0.6):
    d = []
    for k in ('tab', 'base', 'preset', 'lay', 'cam', 'bundle', 'drag', 'zoomText', 'filters', 'search', 'sel', 'camState', 'layoutMode'):
        if a.get(k) != b.get(k):
            d.append({'key': k, 'before': a.get(k), 'after': b.get(k)})
    if not same_size(a.get('area'), b.get('area'), 0.6):
        d.append({'key': 'area', 'before': a.get('area'), 'after': b.get('area')})
    ca, cb = a.get('coords'), b.get('coords')
    if (ca is None) != (cb is None):
        d.append({'key': 'coords', 'before': ca is not None, 'after': cb is not None})
    elif ca:
        moved, missing = [], 0
        for grp in ca:
            for k, v in ca[grp].items():
                w = cb[grp].get(k)
                if w is None:
                    missing += 1
                elif abs(v[0] - w[0]) > tol or abs(v[1] - w[1]) > tol:
                    moved.append([k, v, w])
        total = sum(len(v) for v in ca.values())
        if moved or missing or sum(len(v) for v in cb.values()) != total:
            d.append({'key': 'coords', 'nodes': total, 'moved': len(moved), 'missing': missing, 'examples': moved[:3]})
    return d


async def tab_roundtrip(pg, view, enter):
    if enter:
        await enter_full(pg, view)
    await pg.evaluate("() => App.set({ tab: 'market' })")
    await pg.wait_for_timeout(500)
    mid = await pg.evaluate("() => ({ tab: App.state.tab, full: document.documentElement.dataset.grFull || null })")
    await pg.evaluate("() => { const b = document.getElementById('tab-graph'); if (b) b.click(); else App.set({ tab: 'graph' }); }")
    await pg.wait_for_timeout(500)
    await wait_view(pg, view)
    await pg.wait_for_timeout(300)
    return mid


async def run_roundtrip(url, out, sizes):
    """테스트마다 새 페이지에서 같은 설정(setup_state)을 만들고 전후를 비교한다(앞 테스트가 다음 테스트의 출발 상태를 바꾸지 않게)."""
    res = []
    async with async_playwright() as p:
        b = await p.chromium.launch()
        for sz in sizes:
            for view, nm in VIEWS:
                row = {'size': sz, 'view': view, 'view_label': nm, 'console_errors': []}

                async def fresh():
                    ctx, pg = await open_page(b, url, sz)
                    await wait_view(pg, 'cover')
                    await goto_view(pg, view)
                    pre = await struct(pg, view)
                    return ctx, pg, pre

                ctx, pg, pre = await fresh()
                has_btn = pre['fullBtn'] is not None and pre['fullBtn']['visible']
                row['result'] = '측정' if has_btn else ('버튼 없음' if pre['fullBtn'] is None else '버튼 숨김')
                row['setup'] = await setup_state(pg, view)
                before = await capture(pg, view)
                row['before'] = {k: before[k] for k in before if k != 'coords'}
                if not has_btn:
                    mid = await tab_roundtrip(pg, view, False)
                    row['tab_control'] = {'mid': mid, 'diff': diff_state(before, await capture(pg, view))}
                    row['console_errors'] += list(pg.errs)
                    await ctx.close()
                    res.append(row)
                    continue
                # 1. Esc
                await enter_full(pg, view)
                row['inside_area'] = (await capture(pg, view))['area']
                await pg.keyboard.press('Escape')
                await pg.wait_for_timeout(450)
                await wait_view(pg, view)
                st = await struct(pg, view)
                row['esc'] = {'full_off': st['fullOn'] != 'on', 'diff': diff_state(before, await capture(pg, view))}
                row['console_errors'] += list(pg.errs)
                await ctx.close()
                # 2. 버튼
                ctx, pg, _ = await fresh()
                await setup_state(pg, view)
                before = await capture(pg, view)
                await enter_full(pg, view)
                await pg.locator(FULL_BTN).first.click()
                await pg.wait_for_timeout(450)
                await wait_view(pg, view)
                st = await struct(pg, view)
                row['button'] = {'full_off': st['fullOn'] != 'on', 'diff': diff_state(before, await capture(pg, view))}
                row['console_errors'] += list(pg.errs)
                await ctx.close()
                # 3. 탭 왕복
                ctx, pg, _ = await fresh()
                await setup_state(pg, view)
                before = await capture(pg, view)
                mid = await tab_roundtrip(pg, view, True)
                row['tab'] = {'mid': mid, 'full_off_on_other_tab': mid['full'] != 'on', 'diff': diff_state(before, await capture(pg, view))}
                row['console_errors'] += list(pg.errs)
                await ctx.close()
                # 대조: 전체 화면 없이 탭 왕복(탭 왕복만으로 생기는 차이)
                ctx, pg, _ = await fresh()
                await setup_state(pg, view)
                before = await capture(pg, view)
                mid = await tab_roundtrip(pg, view, False)
                row['tab_control'] = {'mid': mid, 'diff': diff_state(before, await capture(pg, view))}
                await ctx.close()
                res.append(row)
        await b.close()
    return {'mode': 'roundtrip', 'html': url, 'sizes': sizes, 'rows': rnd(res)}


# ---------------- labels ----------------
def l2_pairs(l2):
    l2 = [n for n in l2 if n.get('keep', True)]
    return sum(1 for a, b in itertools.combinations(l2, 2) if math.hypot(a['sx'] - b['sx'], a['sy'] - b['sy']) < a['sr'] + b['sr'] - 1)


def label_row(sc):
    m = gc.layout_metrics(sc)
    got = {l.get('for') for l in sc['labels'] if l.get('type') == 'layer'}
    return {'W': m['W'], 'H': m['H'], 'layoutMode': sc.get('layoutMode'), 'l3Mode': sc.get('l3Mode'),
            'l1_nodes': m['l1_nodes'], 'l2_nodes': m['l2_nodes'], 'node_outside': m['node_outside'],
            'l1_overlap': m['l1_overlap'], 'l1_l2_overlap': m['l1_l2_overlap'], 'l2_overlap': l2_pairs(sc['l2']), 'l3_overlap': m['l3_overlap'],
            'label_count': m['label_count'], 'label_overlap': m['label_overlap'], 'label_outside': m['label_outside'],
            'label_node_overlap': m['label_node_overlap'], 'l1_label_missing': m['l1_label_missing'],
            'layer_missing': [s for s in ('L1', 'L2', 'L3') if s not in got], 'label_font_min': m['label_font_min']}


async def run_labels(url, out, sizes):
    res = []
    async with async_playwright() as p:
        b = await p.chromium.launch()
        for sz in sizes:
            ctx, pg = await open_page(b, url, sz)
            ok = await wait_view(pg, 'cover')
            row = {'size': sz, 'view': 'cover', 'view_label': '담보별 연결', 'ready': ok}
            pre = await struct(pg, 'cover')
            sc = await pg.evaluate(gc.SCREEN_JS)
            row['normal'] = label_row(sc) if sc else None
            if pre['fullBtn'] is None:
                row['full'] = '버튼 없음'
            elif not pre['fullBtn']['visible']:
                row['full'] = '버튼 숨김'
            else:
                await enter_full(pg, 'cover')
                sc2 = await pg.evaluate(gc.SCREEN_JS)
                row['full'] = label_row(sc2) if sc2 else None
            row['console_errors'] = list(pg.errs)
            await ctx.close()
            res.append(row)
        await b.close()
    return {'mode': 'labels', 'html': url, 'sizes': sizes, 'rows': rnd(res)}


# ---------------- snap, cmp ----------------
TEXT_JS = r"""() => { const c = document.body.cloneNode(true);
  c.querySelectorAll('#gr-cam-bar, script, style, template, [hidden]').forEach(e => e.remove());
  return c.innerText.replace(/[ \t]+/g, ' ').replace(/\n{2,}/g, '\n').trim(); }"""


async def run_snap(url, out, sizes):
    png_dir = Path(out).with_suffix('') .parent / (Path(out).stem + '_png')
    png_dir.mkdir(parents=True, exist_ok=True)
    res = []
    async with async_playwright() as p:
        b = await p.chromium.launch()
        for sz in sizes:
            for tab in TABS:
                ctx, pg = await open_page(b, url, sz, '#t=' + tab)
                if tab == 'graph':
                    await wait_view(pg, 'cover')
                await pg.wait_for_timeout(900)
                await pg.evaluate("() => scrollTo(0, 0)")
                f = png_dir / f'{sz}_{tab}.png'
                mask = [pg.locator('#gr-cam-bar')] if tab == 'graph' else []
                await pg.screenshot(path=str(f), animations='disabled', mask=mask, mask_color='#000000')
                txt = await pg.evaluate(TEXT_JS)
                res.append({'size': sz, 'tab': tab, 'png': str(f), 'sha': hashlib.sha1(f.read_bytes()).hexdigest(),
                            'text': txt, 'text_sha': hashlib.sha1(txt.encode()).hexdigest(), 'console_errors': list(pg.errs)})
                await ctx.close()
        await b.close()
    return {'mode': 'snap', 'html': url, 'sizes': sizes, 'rows': res}


def run_cmp(a_path, b_path, out):
    from PIL import Image, ImageChops
    A, B = json.load(open(a_path)), json.load(open(b_path))
    key = lambda r: (r['size'], r['tab'])
    bm = {key(r): r for r in B['rows']}
    rows, allsame = [], True
    for r in A['rows']:
        o = bm.get(key(r))
        if o is None:
            rows.append({'size': r['size'], 'tab': r['tab'], 'same': False, 'note': 'B 에 없음'})
            allsame = False
            continue
        text_same = r['text'] == o['text']
        px = 0
        size_same = True
        if r['sha'] != o['sha']:
            ia, ib = Image.open(r['png']).convert('RGB'), Image.open(o['png']).convert('RGB')
            if ia.size != ib.size:
                size_same = False
                px = -1
            else:
                diff = ImageChops.difference(ia, ib).convert('L')
                px = sum(c for i, c in enumerate(diff.histogram()) if i > 0)
        same = text_same and px == 0 and size_same
        allsame &= same
        d = {'size': r['size'], 'tab': r['tab'], 'same': same, 'text_same': text_same, 'pixel_diff': px, 'png_size_same': size_same}
        if not text_same:
            ta, tb = r['text'].split('\n'), o['text'].split('\n')
            d['text_first_diff'] = next(([x, y] for x, y in itertools.zip_longest(ta, tb) if x != y), None)
        rows.append(d)
    res = {'mode': 'cmp', 'a': a_path, 'b': b_path, 'all_same': allsame, 'rows': rows}
    Path(out).write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding='utf-8')
    print(f"비교 {len(rows)}건, 모두 같음: {allsame}")
    for d in rows:
        if not d['same']:
            print('  다름:', d)
    return 0 if allsame else 1


# ---------------- 표 ----------------
def table_base(path):
    R = json.load(open(path))['rows']
    print('| 해상도 | 보기 | 뷰포트 | 그래프 영역 폭x높이 | 뷰포트 대비 | 왼쪽 | 가운데 | 오른쪽 | 머리 | 탭 행 | 하단 안내 | 문서 높이 | 좁은 화면 목록 |')
    print('| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |')
    for r in R:
        a = r['area'] or {}
        z = r['zone_w']
        ch = r['chrome_h']
        head = sum((ch[k] or 0) for k in ('head', 'top-head', 'cond', 'scope'))
        n = r['narrow']
        lst = '목록 있음' if n['listUnder'] else '없음'
        print(f"| {r['size']} | {r['view_label']} | {r['vp']['w']}x{r['vp']['h']} | {round(a.get('w', 0))}x{round(a.get('h', 0))} | {100 * a.get('ratio', 0):.1f}% "
              f"| {round(z['left'] or 0)} | {round(z['center'] or 0)} | {round(z['right'] or 0)} | {round(head)} | {round(ch['rtabs-wrap'] or 0)} | {round(r['foot_h'] or 0)} "
              f"| {r['scroll']['docH']} ({'스크롤' if r['scroll']['scrollY'] else '고정'}) | {lst} |")


def table_full(path):
    R = json.load(open(path))['rows']
    print('| 해상도 | 보기 | 결과 | 영역 폭x높이 | 뷰포트 대비 | 머리, 탭 행, 하단 보이는 높이 | 스크롤 없음 | 패널 접힘 시작 | 왼쪽 펼침 캔버스 불변 | 상세 열림 캔버스 불변 | 오류 |')
    print('| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |')
    for r in R:
        if r['result'] != '측정':
            print(f"| {r['size']} | {r['view_label']} | {r['result']} |  |  |  |  |  |  |  | {len(r.get('console_errors', []))} |")
            continue
        a = r['area'] or {}
        ch = r['chrome']
        vh = '/'.join(str(round(ch[k]['visH'])) for k in ('head', 'top-head', 'rtabs-wrap', 'foot'))
        lo = r['left_open']
        lo = lo['canvas_same'] if isinstance(lo, dict) else lo
        print(f"| {r['size']} | {r['view_label']} | 측정 | {round(a.get('w', 0))}x{round(a.get('h', 0))} | {100 * a.get('ratio', 0):.1f}% | {vh} "
              f"| {r['doc_equals_viewport']['eqW'] and r['doc_equals_viewport']['eqH']} | {r['panels_collapsed_at_start']} | {lo} | {r['right_open']['canvas_same']} | {len(r['console_errors'])} |")


def main():
    a = sys.argv[1:]
    if not a:
        sys.exit(__doc__)
    cmd = a[0]
    if cmd == 'cmp':
        sys.exit(run_cmp(a[1], a[2], a[3]))
    if cmd == 'table':
        return table_base(a[1])
    if cmd == 'table-full':
        return table_full(a[1])
    runner = {'base': run_base, 'full': run_full, 'roundtrip': run_roundtrip, 'labels': run_labels, 'snap': run_snap}.get(cmd)
    if not runner:
        sys.exit(__doc__)
    url, out = a[1], a[2]
    if not url.startswith(('file:', 'http')):
        url = 'file://' + str(Path(url).resolve())
    sizes = (a[a.index('--sizes') + 1] if '--sizes' in a else SIZES9).split(',')
    res = asyncio.run(runner(url, out, sizes))
    Path(out).write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding='utf-8')
    print(f"{cmd}: {len(res['rows'])}건 -> {out}")


if __name__ == '__main__':
    main()
```

### 7-3. 실행 예

`<임시 폴더>`는 스크립트를 저장한 곳입니다. 모두 저장소 루트에서 실행합니다.

```bash
# 3절 기준 1: 전체 화면이 아닐 때 6개 탭이 같은지
PYTHONPATH=src python <임시 폴더>/check52.py snap site/proto/console4.html out/c52_snap_after.json
PYTHONPATH=src python <임시 폴더>/check52.py cmp out/c52_snap_before.json out/c52_snap_after.json out/c52_cmp.json

# 3절 기준 2: 전체 화면이 아닐 때 27건의 영역과 구역 크기가 같은지
PYTHONPATH=src python <임시 폴더>/check52.py base site/proto/console4.html out/c52_base_after.json
python -c "import json;A=json.load(open('out/c52_base_before.json'))['rows'];B=json.load(open('out/c52_base_after.json'))['rows'];k=lambda r:((r['area'] or {}).get('w'),(r['area'] or {}).get('h'),r['zone_w'],r['chrome_h']);d=[(a['size'],a['view']) for a,b in zip(A,B) if k(a)!=k(b)];print(len(A),'행, 다른 행',len(d),d)"

# 3절 기준 3, 4, 6, 8: 전체 화면 상태
PYTHONPATH=src python <임시 폴더>/check52.py full site/proto/console4.html out/c52_full.json
PYTHONPATH=src python <임시 폴더>/check52.py table-full out/c52_full.json

# 3절 기준 5: 상태 유지(Esc, 버튼, 탭 왕복)
PYTHONPATH=src python <임시 폴더>/check52.py roundtrip site/proto/console4.html out/c52_roundtrip.json

# 3절 기준 7: 전체 화면의 이름표 지표
PYTHONPATH=src python <임시 폴더>/check52.py labels site/proto/console4.html out/c52_labels.json

# 4번의 5: 폭 1000~1279 가로 뷰포트(측정하지 않은 구간)
PYTHONPATH=src python <임시 폴더>/check52.py full site/proto/console4.html out/c52_full_1180.json --sizes 1180x820
```

- `base`의 비교 명령은 Claude 쪽 서버에서 같은 결과 파일 둘로 실행해 "27 행, 다른 행 0 []"이 나오는 것을 확인했습니다.
- `roundtrip`의 Esc 항목은 헤드리스에서 페이지의 keydown Esc 경로를 확인합니다(3번의 "Claude 쪽 서버에서 확인한 것"). Esc 한 번에 전체 화면 종료와 선택 해제를 함께 하면 `esc.diff`에 `sel` 차이로 나옵니다. 사양은 선택 유지입니다.
- 측정 스크립트는 노드 선택으로만 오른쪽 상세를 엽니다. 엣지 선택은 7-4의 직접 확인 4에서 봅니다.
- 시장 동향 보기에서 표준담보를 선택하면 화면이 담보별 연결 보기로 바뀝니다. 그래서 `full`의 시장 동향 행은 선택 뒤의 보기(`right_open.view_switched_to`가 `cover`)에서 상세 패널을 열고 닫은 크기를 비교하고, `roundtrip`의 시장 동향 행은 담보를 선택하지 않고 왕복합니다(`setup`에 `select:skipped(news)`).
- 전체 화면에 들어간 뒤 스크립트는 그래프 영역의 크기가 150ms 간격으로 두 번 연속 같을 때까지 기다린 다음 측정합니다(최대 12번). 다시 그리기가 이보다 늦으면 옛 크기를 읽을 수 있으니, 그런 경우 값과 함께 기록에 적습니다.

### 7-4. 직접 확인 (측정 스크립트가 다루지 않는 것)

각 항목의 결과(통과 여부, 쓴 브라우저와 버전, 관찰한 내용)를 기록에 적습니다.

1. **실제 브라우저의 전체 화면 API와 Esc**: 크롬과 엣지에서 `site/proto/console4.html`을 파일로 직접 엽니다(`file://`). 관계 그래프에서 노드를 하나 선택하고, 전체 화면 버튼을 클릭해 모니터 전체로 넓어지는지 봅니다. Esc를 한 번 입력해 브라우저 전체 화면과 페이지 안 전체 화면이 함께 끝나고, **관계 그래프 탭에 그대로 있고 선택이 유지되는지** 봅니다. 선택이 없는 상태에서도 Esc 한 번에 전체 요약 탭으로 이동하지 않는지 봅니다.
2. **API 거부와 미지원**: 개발자 도구 콘솔에서 `Element.prototype.requestFullscreen = function () { return Promise.reject(new Error('test')); }`를 실행한 뒤 버튼을 클릭해 페이지 안 전체 화면만 켜지고 콘솔 오류가 없는지 봅니다. `document.documentElement.requestFullscreen = undefined`로도 같은 것을 봅니다. 이 상태에서 Esc와 버튼으로 끝낼 수 있는지 봅니다.
3. **F 키**: 캔버스에 포커스를 두고 F를 입력해 들어가고 다시 F로 나오는지 봅니다. 검색란(`#gr-search`)에 F를 입력하면 글자가 들어가고 전체 화면이 바뀌지 않는지, Ctrl+F가 브라우저 찾기를 여는지, 한글 입력 상태에서 F 자리 키(ㄹ)로도 동작하는지 봅니다.
4. **키보드 포커스와 보조 기술 숨김**: 전체 화면에 들어간 직후 `document.activeElement`가 보이는 요소(전체 화면 버튼이나 캔버스)인지 봅니다. Tab을 30번 입력하면서 매번 `document.activeElement`가 숨긴 영역(`#head`, `#top-head`, `#rtabs-wrap`, `#foot`, 접힌 패널) 안에 있지 않은지 봅니다. 패널을 접을 때 패널 안에 있던 포커스가 패널 버튼으로 옮겨지는지 봅니다. 엣지를 선택했을 때도 오른쪽 상세가 열리고 상세 닫기로 닫히는지 봅니다.
5. **하단 조작 바**: 전체 화면에서 오른쪽 상세를 펼친 상태로, 하단 조작 바(`#gr-nav-hud`, `#gr-alt-hud`)의 각 버튼 중심점에서 `document.elementFromPoint(x, y)`가 그 버튼 안의 요소인지 봅니다(1920x1080, 1366x768, 1280x600).
6. **다크 모드와 애니메이션 끔**: 다크 모드에서 겹침 패널의 배경과 글자 대비가 일반 화면의 왼쪽, 오른쪽 구역과 같은 토큰인지 캡처로 봅니다. 애니메이션 끔(`App.set({ motion: 'off' })`)에서 패널을 펼치고 접을 때 전환이 없는지, `document.getAnimations().length`가 0인지 봅니다.
7. **좁은 화면 전환**: 1366x768에서 전체 화면에 들어간 뒤 뷰포트를 900x700으로 바꾸면 전체 화면이 끝나고 버튼이 보이지 않는지 봅니다.
8. **모달과 인쇄**: 전체 화면에서 `App.set({ tab: 'cover' })`처럼 다른 탭 경로와 브라우저 뒤로 가기로 탭이 바뀌면 끝나는지 봅니다. 전체 화면에서 Ctrl+P를 입력하면 인쇄 미리보기 전에 전체 화면이 끝나는지 봅니다. 콘솔에서 상세 표 모달을 여는 경로가 있으면 그것도 봅니다.

### 7-5. 확인 명령

1. `python proto_src/console4/build.py`. 다시 빌드해도 `git status`가 깨끗해야 합니다.
2. 7-3의 `check52.py` 모드 다섯(`base`, `full`, `roundtrip`, `labels`, `snap`과 `cmp`): 3절의 기준 1~8.
3. `python proto_src/console4/terms_check.py --built`: 0건.
4. `python proto_src/console4/graph_check.py --out out/gc_after.json`: 상태 수와 실패 항목이 `out/gc_before.json`과 같습니다. 전체 화면 상태의 검사를 더했다면 그 결과를 따로 적습니다.
5. `python proto_src/console4/shoot.py out/c52_shots`: 출력의 "레이아웃 유발 전환/애니메이션" 0, "레이아웃 속성 전환/애니메이션" 0, "오류와 외부 요청: 없음", "넘침" 값이 모두 0px. 이 도구의 기본 해상도는 1920x1080, 1600x900, 1280x800, 1180x820, 380x780 다섯입니다. 잘린 패널은 이 도구가 출력하지 않으므로 6번의 테스트(`tests/test_console4_build.py`의 화면 높이 테스트)로 확인합니다.
6. `python -m pytest -q`: 실패 0. 통과 수를 기록에 적습니다.
7. 7-4의 직접 확인 1~8.

## 8. 기록과 PR 글

- `docs/antigravity_log.md` 맨 아래에 "2026-12-0X 요청 52: 관계 그래프 전체 화면 모드" 절을 더합니다. 이전 절은 지우지 않습니다.
  - 시작 조건 확인 결과(요청 48 브랜치의 상태).
  - 번호마다 고친 방법, 고친 파일, 이 문서와 다르게 한 것과 이유. 특히 아래 선택과 이유를 적습니다.
    - 버튼의 모양(아이콘 버튼인지)과 종형 구성, 시장 동향에서의 위치.
    - Esc를 `stepUp`보다 먼저 처리한 방법(window capture 리스너 또는 core 훅).
    - 탭 전환 직전 훅을 core의 어디에 두었는지.
    - 겹침 패널의 숨김 방법(`display:none`, `hidden`, `inert`)과 전환 방법.
    - 전체 화면에서 `#ev-x`를 어떻게 처리했는지.
  - `check52.py table-full`의 표(9가지 조건과 1180x820), `roundtrip`의 차이 목록(빈 목록이면 "0"), `labels`의 일반 화면과 전체 화면 값 표, `base` 비교 결과, `snap`과 `cmp` 결과.
  - 7-5의 확인 결과(빌드, 용어 검사, `graph_check.py`의 상태 수와 실패 항목, `shoot.py`, 테스트 통과 수)와 7-4 직접 확인 1~8의 결과.
  - 4절 알림 가운데 실제로 관찰한 것(프레임 끊김, 두 번 그리기 등).
- PR 글에는 위 요약과 아래 캡처를 넣습니다.
  - 1366x768 담보별 연결의 일반 화면(툴바 버튼이 보이게)과 전체 화면.
  - 전체 화면에서 왼쪽 패널을 펼친 상태, 노드를 선택해 오른쪽 상세가 열린 상태.
  - 1920x1080 종형 구성과 시장 동향의 전체 화면.
  - 1280x600 전체 화면.
- PR 글에 "제안"(기준 4의 하한을 지키지 못한 조건이 있으면 그 값, `style.css`나 `tpl.html`을 고쳐야 한다고 판단한 이유), "문구 요청"(있으면)을 적습니다. 6절 다섯 문구를 그대로 썼는지도 적습니다.
