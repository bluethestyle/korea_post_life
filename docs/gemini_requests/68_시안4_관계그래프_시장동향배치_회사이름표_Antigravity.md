# 요청 68. 관계 그래프의 시장 동향 배치와 회사 이름표를 회사 수가 많은 자료에 맞추기 (Antigravity 개발 에이전트용)

**요약**: 분석 화면의 회사를 8개사에서 20개 기관(우체국, 생명보험 10곳, 손해보험 9곳)으로 바꿉니다. 회사 수가 늘면 관계 그래프 탭의 두 보기에서 회사를 알아보기 어렵습니다. (1) 시장 동향 보기는 동향이 없는 비교 타사까지 모두 노드로 배치해 이름이 없는 회사 노드가 생깁니다. (2) 담보별 연결 보기는 1920x1080보다 작은 해상도에서 생명보험사와 손해보험사 일부의 이름표가 빠지고, 이름표와 아이콘의 순서가 서로 다른 곳이 있습니다. 동향이 없는 비교 타사를 노드 하나로 모으고, 배치한 회사 노드에 모두 이름을 표시하고, 담보별 연결의 회사 이름표가 아이콘과 하나씩 대응되게 고칩니다. 새 브랜치에서 고칩니다.

- 측정은 Claude 쪽 서버에서 Playwright(Chromium)로 했습니다. 점검 스크립트 `check68.py`의 전문은 부록 B에 있습니다.
- Claude 쪽에서 참고 수정안을 만들어 끝내는 기준이 달성되는 것을 확인했습니다. diff 는 부록 A에 있습니다(`tab6.js` 추가 246행, 삭제 59행, `tab6.css` 추가 2행). 그대로 옮겨도 되고 더 나은 방법을 써도 됩니다.
- 코드 위치는 함수 이름과 코드 문구로 적습니다. 행 번호는 2026-12-29 `main` 기준의 참고용이고, 어긋나면 함수 이름과 코드 문구로 찾습니다.
- 회사 목록(`src/postlife/config.py`의 `SCREEN_ORGS`)은 Claude가 바꿉니다. 이 요청의 머지를 기다리지 않으므로, 작업을 시작할 때 커밋된 화면이 8개사일 수도 20개 기관일 수도 있습니다. 어느 쪽이든 이 문서대로 진행합니다.

## 사람이 할 일

Antigravity 앱 세션에 이 지시를 넣습니다.

> `git fetch origin` 뒤 `git switch -c antigravity/orgs20-graph origin/main` 으로 브랜치를 만들고 `docs/gemini_requests/68_시안4_관계그래프_시장동향배치_회사이름표_Antigravity.md` 를 읽어 0절의 시작 조건을 확인한 다음 2절을 고치고 `main` 으로 가는 PR 을 연다. 확인은 고치기 전 빌드(코드를 고치기 전에 만드는 기본 빌드와 20개 기관 빌드), 재빌드, 고친 20개 기관 빌드, `check68.py`(고치기 전 빌드에 `--before`, 고친 빌드에 `--base`), 2-4절의 직접 확인 다섯 항목(M1~M5), 용어 검사(`terms_check.py --built`), 끝내는 기준 4의 `git diff` 확인, 커밋 뒤 재빌드의 `git status` 까지만 하고 `pytest` 전체, 분석 화면 `proto_src/console4/shoot.py` 전체, `graph_check.py` 전체, 가이드 그림 캡처, 회사 목록(`config.SCREEN_ORGS`) 변경은 하지 않는다(Claude 가 검수에서 한다). 끝나는 대로 바로 푸시하고 기록은 짧게 적는다. 한도가 다하면 거기까지 푸시하고 기록한다.

---

## 0. 출발 브랜치와 시작 조건

1. `git fetch origin` 뒤 `origin/main`에서 브랜치 `antigravity/orgs20-graph`를 만듭니다.
2. 시작 조건: 화면 코드가 아직 고쳐지지 않았어야 합니다. 아래 세 명령의 출력이 차례로 `1`, `1`, `0`인지 확인합니다. 다르면 작업을 시작하지 않고 그 사실을 사용자에게 알립니다. 회사 수와 자료 시각은 시작 조건이 아닙니다.

   ```bash
   git show origin/main:proto_src/console4/tab6.js | grep -cF "const orgs = cmp.concat(rest.map(n => n.i));"
   git show origin/main:proto_src/console4/tab6.js | grep -cF "const firstY = nd.y3 < 0 ? [yUp, yDn] : [yDn, yUp];"
   git show origin/main:proto_src/console4/tab6.js | grep -cF "동향 없는 비교 타사"
   ```

   셋째 명령은 `0`을 출력하면서 종료 코드 1을 냅니다. `grep -c`의 정상 동작입니다.
3. 고치기 전 빌드는 코드를 고치기 전에 만들어 둡니다(5-1절). 20개 기관 빌드는 그 시점의 화면 코드를 복사해 만들므로, 고친 뒤에 만들면 고치기 전 빌드가 되지 않습니다.
4. `main`에 직접 푸시하지 않습니다. 끝나면 `main`으로 가는 PR을 엽니다.
5. 작업 중에 `origin/main`이 바뀌면 리베이스가 아니라 머지로 받습니다. 화면 자료와 회사 목록이 그사이 바뀔 수 있습니다. `docs/antigravity_log.md`가 충돌하면 두 절을 모두 남기고, `site/proto/console4.html`은 손으로 합치지 않고 `python proto_src/console4/build.py`로 재빌드합니다. 화면 자료가 바뀌었으면 고치기 전 빌드도 다시 만듭니다(5-1절의 끝).
6. 한도가 다하면 그때까지 고친 것을 커밋해 푸시하고, PR 글과 `docs/antigravity_log.md`에 어디까지 했는지 적습니다.

## 1. 배경

- **회사 수**: 타사 19곳의 자료 적재가 끝나 화면을 20개 기관으로 바꿉니다. 건강보험 기준 종형의 비교 상대는 19개사, 상해보험 기준 종형은 3개사입니다(2026-12-29 09:23 자료). 두 경우 모두 화면이 맞아야 합니다.
- **확인 대상**: (가) 커밋되는 기본 빌드(`site/proto/console4.html`)와 (나) `--orgs all`로 `out/`에 만든 20개 기관 빌드입니다. 기본 빌드가 이미 20개 기관이면 (나)는 생략해도 됩니다(판별 명령은 5-1절).
- **자료에 의존하지 않기**: 회사 이름, 회사 수, 시장 동향 건수를 화면 코드에 고정하지 않습니다. 업권은 자료에서 읽습니다(시장 동향 보기는 회사 노드의 `업권`, 담보별 연결은 `App.orgSector`). 회사와 동향은 매주 바뀝니다.
- **원인**
  - 시장 동향: `mkData`가 비교 상대 회사(`mkCmpOrgs`)를 동향 유무와 상관없이 모두 배치합니다. `mkLayout`은 회사 이름과 설명을 두 행짜리 상자 하나로 배치하고, 상자를 놓을 곳이 없으면 이름까지 표시하지 않습니다(`if (!b) return;`). 이름을 시장 동향 점보다 나중에 배치하는 것도 원인입니다.
  - 담보별 연결: 회사 아이콘은 생명보험이 위쪽 궤도, 손해보험이 아래쪽 궤도에 놓입니다. `placeCrownArc`가 궤도 길이를 회사 수와 상관없이 정해 회사가 9~10곳이면 아이콘 간격이 이름표 폭의 절반보다 좁습니다. `placeSingleL1Label`은 회사를 하나씩 차례로 배치하므로 먼저 배치한 이름표가 다음 회사의 공간을 차지하고, 남은 공간이 없으면 이름표를 표시하지 않습니다.
- **이름표가 빠지는 곳(측정으로 확정)**: 9개사로 테스트했을 때 어느 보기에서 빠지는지 확정하지 못했던 이름표 누락은 담보별 연결 보기에서 생깁니다. 20개 기관 빌드의 대분류 분포(처음 열리는 배치)에서 건강보험 기준 종형 28개 모두, 1920x1080을 뺀 나머지 해상도(1600x900 1곳, 1366x768 2~3곳, 1280x720과 1280x600 5곳 등)에서 이름표가 빠집니다. 보유 그룹별과 생손보 비교 배치에서도 빠집니다. 8개사 빌드에서는 빠지지 않습니다.
- **화면 높이 제약**: 폭 1280px 이상은 화면 높이(`100dvh`)에 맞춘 고정 레이아웃이라 페이지 스크롤이 없고 패널 안에서 스크롤합니다. 높이가 낮거나(폭 1280~1599px는 720px 미만, 1600px 이상은 760px 미만) 터치 기기이면 페이지를 스크롤합니다. 고친 뒤에도 낮은 높이(1280x600, 1366x650)와 터치 조건에서 잘린 패널이 없어야 합니다.

## 2. 고칠 것

모두 `proto_src/console4/tab6.js`와 `tab6.css` 안에서 고칩니다.

### 2-1. 시장 동향 보기: 동향이 없는 비교 타사 모으기

| 동작 | 고치기 전 | 고친 뒤 | 코드 위치 |
| --- | --- | --- | --- |
| R1 모으기 | 비교 타사를 모두 회사별 노드로 배치 | 선택한 필터(이번 주차 통과, 전체 주차 통과, 전체)에서 표시할 동향이 없는 비교 타사가 둘 이상이면 회사 그룹 노드 하나로 모읍니다. 하나뿐이면 그 회사를 그대로 배치합니다. 우체국은 동향이 없어도 따로 둡니다. 필터나 비교 타사를 바꾸면 다시 계산합니다 | `mkData`(8791행), `mkLayout`(8813행), `mkSVG`(9000행) |
| R2 목록 | (없음) | 회사 그룹 노드나 그 이름을 클릭하거나 Enter를 누르면 상세 패널에 모은 회사 이름을 업권별로 표시합니다. 회사를 클릭하면 그 회사의 상세를 엽니다. 다시 클릭하면 선택을 해제합니다. 선택한 채 필터를 바꾸면 목록도 다시 계산합니다 | `buildMkCatEv`(7420행), `applyAltState`(9336행) |
| R3 이름 | 이름과 설명을 함께 배치하고, 공간이 없으면 이름까지 생략 | 배치한 모든 회사 노드, 회사 그룹 노드, 동향 분류 노드에 이름을 표시합니다. 업권과 건수를 적는 둘째 행은 공간이 있을 때만 표시하고, 없으면 지금처럼 호버로 봅니다. 글자를 줄이지 않습니다 | `mkLayout`의 이름 배치와 점 위치 조정(`for (let it = 0; it < 80; it++)`) |
| R4 범례와 목록 | (없음) | 범례에 회사 그룹 기호를 더하고(그려졌을 때만), 세로 화면의 기관별 목록 끝에도 모은 회사 이름을 표시합니다 | `legendDrawn`(868행), `altLegendHTML`(9583행), `mkNarrowHTML`(9641행) |

참고 수정안의 방법
- 회사 그룹의 선택은 동향 분류가 쓰는 경로(`state.selCat`, `mkc:` 키)를 그대로 씁니다. 실행 취소, 뒤로, 필터를 바꾼 뒤의 다시 선택, 상단 경로 표시가 따로 고치지 않아도 동작합니다.
- 회사 이름과 동향 분류 이름을 먼저 배치하고 시장 동향 점이 그 상자를 피하게 합니다. 이름은 자기 노드가 가장 가까운 위치에만 놓습니다.

확정한 문구(`tab6.js` 안에 둡니다. `core.js`의 문구 표는 고치지 않습니다)

| 위치 | 문구 |
| --- | --- |
| 노드 이름 | `동향 없는 비교 타사 {n}개사` |
| 상세 패널 제목, 범례, 상단 경로 | `동향 없는 비교 타사` |
| 상세 패널 안내 | `비교 타사로 선택했지만 현재 필터 조건에 해당하는 시장 동향이 없는 회사입니다.` |
| 모을 회사가 없어진 상태의 안내 | `현재 필터 조건에서는 해당하는 회사가 없습니다.` |
| 노드의 둘째 행과 패널 배지 | 기존 문구 키(`MK_NONE`: 이번 주차 동향 없음, 통과한 동향 없음, 수집된 동향 없음) |

`check68.py`가 읽는 속성(방법을 바꾸더라도 이 속성은 맞춥니다): 회사 그룹 노드는 `#gr-mk-svg .gr-l-nodes` 바로 아래의 `.gr-v`이고 `data-gr-kind="회사 그룹"`, `data-gr-count="모은 회사 수"`, `data-gr-id`를 가집니다. 이름은 다른 이름과 같이 `.gr-l-labels` 안의 `text`이고 `data-gr-lb`(회사는 `org`, 회사 그룹과 동향 분류는 `cat`), `data-gr-for`(노드의 `data-gr-id`), `data-gr-lbox`를 가집니다. `data-gr-kind`를 `회사`나 `동향 분류`로 두면 `graph_check.py`의 건수 대조와 섞이므로 쓰지 않습니다.

### 2-2. 담보별 연결 보기: 회사 이름표와 아이콘의 대응

| 동작 | 고치기 전 | 고친 뒤 | 코드 위치 |
| --- | --- | --- | --- |
| R5 이름표 | 회사가 많으면 공간이 없는 회사의 이름표를 생략 | 화면 안에 있는 모든 회사 아이콘에 이름표를 표시합니다 | `drawTensorFrame` 안의 `placeSingleL1Label`(4830행)과 6.1b 단계(5009행) |
| R6 대응 | 이름표가 옆으로 밀려 순서가 아이콘과 다른 곳이 있음 | 이름표에 가장 가까운 아이콘이 자기 아이콘이고, 이름표의 왼쪽부터의 순서가 아이콘의 순서와 같습니다 | `buildNearL1Cands`(4753행)의 `firstY` |
| R7 간격 | 궤도 길이가 회사 수와 상관없이 같음 | 회사가 많은 궤도는 아이콘 간격을 이름표 폭에 맞춰 넓힙니다. 담보 영역, 대분류 허브, 조작 바와 겹치지 않게 합니다 | `makeProjector`(3103행), `l1WorldAt`(1572행) |

참고 수정안의 방법
- 궤도 하나에 회사가 5곳 이상이면(비교 상대가 8곳 이상일 때는 4곳 이상) 이름표를 아이콘 위와 아래에 번갈아 배치하고, 하나 건너 이웃한 두 이름표가 겹치지 않는 간격까지 아이콘을 화면 가로 방향으로 옮깁니다. 월드 좌표를 `(-sin yaw, 0, cos yaw)` 방향으로 옮기면 깊이와 높이가 바뀌지 않아 회전, 확대, 연결선, 클릭 판정이 함께 맞습니다.
- 그래도 이름표를 놓을 높이가 부족하면 그림 전체를 위아래로 옮기거나 배율을 조금 줄입니다.
- 회사가 적은 궤도(8개사 빌드의 전체 비교, 상해보험 기준 종형)는 고치기 전과 같습니다.

### 2-3. 고치지 않는 화면

- 종형 구성 보기, 담보별 연결의 담보 점 배치 규칙과 보유 구분, 대분류 허브, 필터, 범례의 나머지 항목.
- 다른 다섯 화면(전체 요약, 고객군과 시장, 인수기준 비교, 담보 비교, 영업 인사이트).
- 담보와 필터의 건수, 시장 동향의 건수와 선별, 요약 복사 글.

### 2-4. 끝내는 기준

1~5는 Antigravity가 확인해 PR 글에 적고, 6은 Claude가 검수에서 합니다. 명령은 5-3절에 있습니다.

1. `check68.py`: 고친 기본 빌드와 고친 20개 기관 빌드 각각에 `--base`를 주고 실행하면 마지막 행이 `실패 0`이고 종료 코드가 0입니다. `--sizes`와 `--step` 없이 실행합니다. 확인하는 내용은 다음과 같습니다.

   | 항목 | 기준 |
   | --- | --- |
   | A1 | 시장 동향 보기에 배치한 회사, 회사 그룹, 동향 분류 노드에 이름이 모두 있음 |
   | A2 | 동향이 없는 비교 타사가 둘 이상이면 회사 그룹 하나로만 나오고 이름에 회사 수가 있음. 우체국은 따로 있음 |
   | A3 | 글자끼리 겹침 0, 글자가 다른 노드를 가림 0, 화면 밖 글자 0, 이름은 자기 노드에 가장 가까움, 글자 크기 13px 이상 |
   | A4 | 회사 그룹의 클릭, Enter, 목록의 회사 클릭, 다시 클릭, 필터를 바꾼 뒤의 목록이 R2와 같음 |
   | A5 | 시장 동향과 연결선이 자료와 같음 |
   | B1, B2, B3 | 담보별 연결의 배치 셋에서 이름표 누락 0, 아이콘과 1:1 대응, 겹침 0(폭 1000px 이상의 해상도, 대분류 분포는 기준 종형 전부) |
   | B4 | 시점, 집중 보기, 비교 타사 범위, 담보 선택을 바꾼 상태에서도 B1~B3이 맞음 |
   | C | 11개 해상도(낮은 높이와 터치 포함)에서 잘린 패널 0, 가로 오버플로 0, 페이지 스크롤이 1절의 높이 규칙과 같음 |
   | D1~D4 | 2-3절의 화면이 고치기 전과 같고, 생손보 비교 배치의 대분류 머리 누락이 늘지 않음 |
   | E | 콘솔 오류 0, 외부 요청 0 |

   `check68.py`가 보지 않는 아래 다섯 동작은 고친 빌드를 브라우저로 열어 직접 확인하고 결과를 PR 글에 적습니다(Claude도 검수에서 다시 확인합니다).

   | 항목 | 직접 확인할 것 |
   | --- | --- |
   | M1 | 시장 동향 보기에서 회사 그룹 노드가 그려진 상태이면 범례에 회사 그룹 기호와 `동향 없는 비교 타사`가 있고, 그려지지 않은 상태이면 없다(R4) |
   | M2 | 세로 화면(폭 380px)의 기관별 목록 끝에 회사 그룹으로 모은 회사 이름이 모두 표시된다(R4) |
   | M3 | 회사 그룹의 이름 글자를 클릭해도 노드를 클릭한 것과 같이 상세 패널이 열리고, 패널의 회사 목록이 업권별로 나뉘어 있다(R2) |
   | M4 | 상세 패널의 제목과 안내, 모을 회사가 없어진 상태의 안내가 2-1절의 확정 문구와 같다 |
   | M5 | 담보별 연결 보기에서 회사 아이콘과 이름표가 조작 바와 겹치지 않는다(R7. 1366x768과 1280x600에서 확인) |

2. 고치기 전 빌드에 `--before`를 주고 실행하면 종료 코드가 0입니다(점검이 고치기 전의 문제를 잡는지 보는 확인입니다). A1, A2, A3, A4의 실패가 정상이고, 20개 기관 빌드에서는 B1, B2, B4의 실패도 정상입니다.
3. `python proto_src/console4/terms_check.py --built`의 출력이 `원본 검사: console4 0건, graph 0건, 빌드 HTML 0건`입니다.
4. 범위 확인
   - `git diff origin/main --stat`에 4절의 수정 가능 파일만 있습니다.
   - 새 색과 글자 크기가 없습니다. 5-3절의 `grep -ciE` 명령의 출력이 `0`입니다(종료 코드 1은 정상입니다).
   - 커밋한 뒤 `python proto_src/console4/build.py`를 다시 실행해도 `git status --short`에 출력이 없습니다.
5. 기록(6절)과 PR 글을 적었습니다.
6. (Claude 검수) `check68.py` 재실행, 직접 확인 항목 M1~M5의 재확인, `python -m pytest -q` 전체, `proto_src/console4/shoot.py`, `graph_check.py`, 다크 모드와 애니메이션을 켠 상태의 확인.

## 3. 알림 (고치지 않아도 됩니다)

의견이 있으면 PR 글의 "알림에 대한 의견"에 적습니다. 코드에 넣으려면 먼저 PR 글에 제안으로 적습니다.

1. **휴대폰 폭의 시장 동향 글자**: 폭 380px에서는 그림을 약 0.45배로 줄여 그려 이름이 6px 안팎으로 보입니다. 고치기 전부터 그랬고, 화면 안내가 두 손가락 확대이며 아래에 기관별 목록이 있어 이번 범위에 넣지 않았습니다. `check68.py`는 이 폭에서 글자 폭 비교만 생략하고 이름 누락과 겹침은 봅니다.
2. **화면이 좁거나 낮을 때의 생손보 비교 배치**: 20개 기관 빌드의 1280x720, 1280x600, 터치 1280x680과 1180x820에서 이름이 빠지는 보장 대분류 머리가 있습니다. 고치기 전에도 있던 것이고, 참고 수정안에서는 수가 줄거나 같습니다(5-4절의 D4).
3. **동향이 없는 회사가 하나뿐일 때**: 참고 수정안은 그 회사를 회사별 노드로 그대로 둡니다. 8개사 빌드의 전체 주차 통과와 전체 필터가 이 경우입니다.
4. **빈 공간**: 이번 주차 동향이 적은 주에는 회사 그룹으로 모은 뒤 가운데가 넓게 빕니다. 노드를 키우거나 배치를 바꾸는 것은 정하지 않았습니다.
5. **준비 측정의 글자 겹침 건수**: 준비 단계의 자동 측정에서 시장 동향의 글자 겹침이 1920x1080에서 22건으로 나왔지만, 대부분 이름 행과 설명 행의 글자 상자(높이 약 20px)가 행 간격(16px)보다 커서 나온 값이고 글자 획은 겹치지 않습니다. `check68.py`는 행 높이 16px의 상자(`data-gr-lbox`)로 겹침을 봅니다.

## 4. 고치지 않을 것, 수정할 수 있는 파일과 금지 파일

- **고치지 않을 것**: 2-3절의 화면, 기존 문구, 색과 글자 크기(기존 CSS 변수를 씁니다), 탭과 버튼의 순서, 3절의 알림 항목. 판매 종료 안내(종형 패널의 판매종료일)는 자료 쪽에서 처리하므로 화면 코드를 고치지 않습니다.
- **수정 가능**: `proto_src/console4/tab6.js`, `proto_src/console4/tab6.css`, 빌드 산출물 `site/proto/console4.html`(`python proto_src/console4/build.py`로만), 기록 `docs/antigravity_log.md`.
- **수정 금지**
  - `src/` 전부(회사 목록 `config.SCREEN_ORGS` 포함), `scripts/`, `tests/`, `data/`
  - 화면 자료: `proto_src/console4/*.json`, `tab3.js`의 자료 행, `proto_src/graph/graph.json`
  - 다른 화면 코드: `core.js`, `style.css`, `tpl.html`, `tab1`~`tab5`의 js 와 css, `tab4.src.js`
  - 규약과 점검 도구: `proto_src/console4/API.md`, `terms_check.py`, `graph_check.py`, `shoot.py`, `build.py`, `gen_cover.py`, `proto_src/graph/`
  - 덱과 작품설명서(`proto_src/deck/`, `proto_src/form/`, `site/deck/`), 가이드(`docs/실무활용_가이드.md`, `docs/guide_assets/`, `site/guide/`), `docs/`(기록 파일 제외), `site/`의 다른 파일
- 고치기 전 빌드, 20개 기관 빌드, 점검 스크립트, 측정 결과, 캡처는 `out/`(git 제외)에 두고 커밋하지 않습니다.
- 담보 비교표의 회사 열과 비교 타사 선택은 요청 67의 범위입니다. 화면 소스는 겹치지 않고 `site/proto/console4.html`과 `docs/antigravity_log.md`만 겹치므로, 나중에 머지하는 쪽이 0절 5번대로 받습니다.

## 5. 확인 방법

명령은 bash 기준이고 저장소 루트에서 실행합니다. PowerShell에서는 `export PYTHONPATH=src` 대신 `$env:PYTHONPATH='src'`, `mkdir -p <폴더>` 대신 `New-Item -ItemType Directory -Force <폴더>`, `rm -rf <폴더>` 대신 `Remove-Item -Recurse -Force <폴더>`(폴더가 없으면 생략), `cp -r <원본> <대상>` 대신 `Copy-Item -Recurse <원본> <대상>`을 쓰고, `&&`로 이은 명령은 한 행에 하나씩 실행합니다.

### 5-1. 고치기 전 빌드 (코드를 고치기 전에)

```bash
export PYTHONPATH=src
# 기본 빌드의 회사 수. 20 이면 기본 빌드가 이미 20개 기관이라 before20 과 after20 을 생략해도 된다
python -c "import json; print(len(json.load(open('proto_src/console4/d.json', encoding='utf-8'))['orgs']))"

mkdir -p out/before
python proto_src/console4/build.py out/before/console4.html        # 고치기 전 기본 빌드

rm -rf out/before20 && mkdir -p out/before20 && cp -r proto_src/console4 out/before20/console4
python scripts/export_app_data.py --out out/before20/console4 --orgs all
python proto_src/graph/build_data.py out/before20/console4/graph.json --orgs all
python proto_src/console4/build.py out/before20/console4.html --src out/before20/console4   # 고치기 전 20개 기관 빌드
```

- `--orgs all`은 적재한 회사를 모두 포함합니다. 기본과 다른 회사 목록의 자료를 커밋되는 위치에 쓰려고 하면 스크립트가 멈춥니다.
- Claude 쪽 서버에서 `export_app_data.py`가 약 58초, 나머지 명령은 각각 5초 안쪽 걸렸습니다.
- 작업 중에 `origin/main`의 화면 자료나 `data/snapshot`이 바뀌었으면 고치기 전 빌드를 다시 만들어야 D 항목을 비교할 수 있습니다. 이때는 위 명령을 다시 실행하되 `cp -r` 바로 뒤에 아래 두 명령을 넣어 관계 그래프 코드만 고치기 전으로 되돌립니다. 기본 빌드는 `git show origin/main:site/proto/console4.html > out/before/console4.html`로 저장합니다(PowerShell의 `>`는 인코딩을 바꾸므로 Git Bash에서 실행합니다).

  ```bash
  git show origin/main:proto_src/console4/tab6.js > out/before20/console4/tab6.js
  git show origin/main:proto_src/console4/tab6.css > out/before20/console4/tab6.css
  ```

### 5-2. 스크립트 준비

- 부록 B의 전문을 `out/check68.py`로 저장합니다. Playwright(Chromium)만 쓰고, 외부 요청 없이 로컬 HTML을 `file://`로 엽니다.
- 항목마다 한 행씩 `PASS` 또는 `FAIL`과 측정값을 출력하고, 실패가 있으면 그 아래에 네 건까지 상태를 적습니다. 마지막 행이 `실패 N`이고, N은 실패한 상태의 수입니다. 전체 실패 목록은 `--out`의 JSON 에 있습니다.
- 회사 수, 비교 상대, 시장 동향 건수는 빌드에 내장된 자료에서 읽어 계산하므로 자료가 바뀌어도 스크립트를 고치지 않습니다.
- 작업 중의 빠른 확인: `--sizes 1366x768,1280x600 --step 8`을 주면 1분 안쪽입니다. 끝내는 기준 1의 측정은 두 옵션 없이 합니다. PC에서 시간 초과가 나면 `--jobs 3`처럼 동시에 여는 화면 수를 줄입니다.
- `--shots <폴더>`는 두 보기의 화면을 해상도마다 PNG 로 저장합니다.

### 5-3. 실행 예

```bash
export PYTHONPATH=src
# 고치기 전(5-1절의 빌드)
python out/check68.py --html out/before/console4.html --before
python out/check68.py --html out/before20/console4.html --before

# 2절을 고친 뒤
python proto_src/console4/build.py                                  # 고친 기본 빌드(커밋한다)
rm -rf out/after20 && mkdir -p out/after20 && cp -r proto_src/console4 out/after20/console4
python scripts/export_app_data.py --out out/after20/console4 --orgs all
python proto_src/graph/build_data.py out/after20/console4/graph.json --orgs all
python proto_src/console4/build.py out/after20/console4.html --src out/after20/console4     # 고친 20개 기관 빌드(커밋하지 않는다)
python out/check68.py --html site/proto/console4.html --base out/before/console4.html                          # 마지막 행 실패 0
python out/check68.py --html out/after20/console4.html --base out/before20/console4.html --shots out/shots68   # 마지막 행 실패 0
python proto_src/console4/terms_check.py --built

# 끝내는 기준 4
git diff origin/main --stat
git diff origin/main -- 'proto_src/console4/*.js' 'proto_src/console4/*.css' | grep -E '^\+' | grep -ciE 'font-size|fontSize|#[0-9a-f]{3,8}\b|rgba?\(|hsla?\('   # 0

# 커밋한 뒤
python proto_src/console4/build.py && git status --short            # 출력 없음
```

- 고친 뒤에 화면 코드만 다시 고쳤으면 `out/after20/console4/`에 `tab6.js`와 `tab6.css`만 복사하고 마지막 빌드 명령만 다시 실행해도 됩니다.
- 이번에는 `tab4.src.js`를 고치지 않으므로 재조립(`gen_cover.py --assemble`)은 필요 없습니다.

### 5-4. 지금 값

Claude 쪽 서버에서 2026-12-29에 이 문서의 명령으로 측정했습니다. 기본 빌드의 화면 자료는 2026-12-27 09:18, 20개 기관 빌드는 2026-12-29 09:23 주간 마감 자료입니다. **자료나 회사 목록이 바뀌면 달라질 수 있는 값**이고, 끝내는 기준은 고친 뒤의 `실패 0`입니다.

| 빌드 | 크기(바이트) | sha256 앞 16글자 |
| --- | --- | --- |
| 고치기 전 기본 빌드(`main`의 `site/proto/console4.html`과 같음) | 31,020,228 | `edb7695763685cec` |
| 참고 수정안 기본 빌드 | 31,034,653 | `f7e491dd000f7f72` |
| 고치기 전 20개 기관 빌드 | 55,657,969 | `bc03953c1f4d3832` |
| 참고 수정안 20개 기관 빌드 | 55,672,394 | `2d73732268c5a529` |

항목별 결과(실패한 상태 수 / 확인한 상태 수). 아래 출력에서는 `SKIP` 행과 걸린 시간 행을 뺐습니다

| 항목 | 기본 빌드(8개사) 고치기 전 | 기본 빌드 참고 수정안 | 20개 기관 빌드 고치기 전 | 20개 기관 빌드 참고 수정안 |
| --- | --- | --- | --- | --- |
| A1 시장 동향: 회사와 분류 이름 누락 0 | 35 / 51 | 0 / 51 | 43 / 51 | 0 / 51 |
| A2 시장 동향: 동향 없는 비교 타사 모으기 | 17 / 51 | 0 / 51 | 43 / 51 | 0 / 51 |
| A3 시장 동향: 글자 겹침 0, 이름과 노드의 대응 | 37 / 51 | 0 / 51 | 44 / 51 | 0 / 51 |
| A4 시장 동향: 회사 그룹의 목록과 조작 | 11 / 11 | 0 / 11 | 33 / 33 | 0 / 33 |
| A5 시장 동향: 동향과 선이 자료와 같음 | 0 / 51 | 0 / 51 | 0 / 51 | 0 / 51 |
| B1 담보별 연결: 회사 이름표 누락 0 | 0 / 480 | 0 / 480 | 360 / 480 | 0 / 480 |
| B2 담보별 연결: 이름표와 아이콘 1:1 대응 | 0 / 480 | 0 / 480 | 326 / 480 | 0 / 480 |
| B3 담보별 연결: 이름표와 아이콘 겹침 0 | 0 / 480 | 0 / 480 | 0 / 480 | 0 / 480 |
| B4 담보별 연결: 시점과 비교 타사 범위를 바꾼 상태 | 0 / 72 | 0 / 72 | 45 / 72 | 0 / 72 |
| C 잘린 패널, 가로 넘침, 페이지 스크롤 | 0 / 33 | 0 / 42 | 0 / 33 | 0 / 60 |
| D1 다른 다섯 화면의 글이 고치기 전과 같음 | - | 0 / 15 | - | 0 / 15 |
| D2 종형 구성 보기가 고치기 전과 같음 | - | 0 / 3 | - | 0 / 3 |
| D3 담보별 연결의 담보와 필터 건수, 요약 복사가 고치기 전과 같음 | - | 0 / 15 | - | 0 / 15 |
| D4 생손보 비교 배치의 대분류 머리 누락이 늘지 않음 | - | 0 / 10 | - | 0 / 10 |
| E 콘솔 오류와 외부 요청 0 | 0 / 1 | 0 / 1 | 0 / 1 | 0 / 1 |
| **마지막 행** | 실패 100 | 실패 0 | 실패 894 | 실패 0 |
| 걸린 시간(초) | 177 | 201 | 219 | 276 |

고치기 전 20개 기관 빌드, `--before`:

```text
빌드 out/before20/console4.html: 자료 시각 2026-12-29T09:23, 화면 회사 20개사, 기준 종형 32개, 비교 상대 3~19개사, 시장 동향 이번 주차 5건, 전체 100건
FAIL(고치기 전 정상) A1 시장 동향: 회사와 분류 이름 누락 0: 확인 51개 상태, 실패 43개
     1920x1080 전체 19개사 전체: 이름 없는 노드 4개(DB손해보험, 미래에셋생명, NH농협손해보험, 동양생명)
     1600x900 전체 19개사 이번 주차: 이름 없는 노드 5개(KB라이프생명, 메리츠화재, 메트라이프생명, 신한라이프, 동양생명)
     1600x900 전체 19개사 전체 주차: 이름 없는 노드 8개(DB손해보험, 현대해상, KB라이프생명, 교보생명, 메리츠화재)
     1600x900 전체 19개사 전체: 이름 없는 노드 10개(흥국생명, KB라이프생명, 교보생명, 롯데손해보험, 메트라이프생명)
     ... 외 39건
FAIL(고치기 전 정상) A2 시장 동향: 동향 없는 비교 타사 모으기: 확인 51개 상태, 실패 43개 / 동향 없는 비교 타사 이번 주차 17곳, 전체 주차 5곳, 전체 5곳
     1920x1080 전체 19개사 이번 주차: 동향 없는 비교 타사 17곳이 회사별 노드로 나옴
     1920x1080 전체 19개사 이번 주차: 회사 그룹 노드 0개(기대 1개, 회사 17곳)
     1920x1080 전체 19개사 전체 주차: 동향 없는 비교 타사 5곳이 회사별 노드로 나옴
     1920x1080 전체 19개사 전체 주차: 회사 그룹 노드 0개(기대 1개, 회사 5곳)
     ... 외 82건
FAIL(고치기 전 정상) A3 시장 동향: 글자 겹침 0, 이름과 노드의 대응: 확인 51개 상태, 실패 44개
     1920x1080 전체 19개사 전체 주차: 다른 노드에 더 가까운 이름 1개(메트라이프생명)
     1920x1080 전체 19개사 전체: 다른 노드에 더 가까운 이름 2개(KB라이프생명, 신담보출시 18건)
     1600x900 전체 19개사 이번 주차: 다른 노드에 더 가까운 이름 1개(미래에셋생명)
     1600x900 전체 19개사 전체 주차: 다른 노드에 더 가까운 이름 5개(롯데손해보험, NH농협생명, 배타적사용권 30건)
     ... 외 42건
FAIL(고치기 전 정상) A4 시장 동향: 회사 그룹의 목록과 조작: 확인 33개 상태, 실패 33개
     1920x1080 전체 19개사 이번 주차: 회사 그룹 노드가 없어 목록을 볼 수 없음
     1920x1080 전체 19개사 전체 주차: 회사 그룹 노드가 없어 목록을 볼 수 없음
     1920x1080 전체 19개사 전체: 회사 그룹 노드가 없어 목록을 볼 수 없음
     1600x900 전체 19개사 이번 주차: 회사 그룹 노드가 없어 목록을 볼 수 없음
     ... 외 29건
PASS A5 시장 동향: 동향과 선이 자료와 같음: 확인 51개 상태, 실패 0개
FAIL(고치기 전 정상) B1 담보별 연결: 회사 이름표 누락 0: 확인 480개 상태, 실패 360개
     1920x1080 보유 그룹별 간병비보험 2504 1종(일반가입): 이름표 없는 회사 1곳(NH농협생명)
     1600x900 대분류 분포 New건강클리닉보험 2509 1종(20년갱신형)[실속형]: 이름표 없는 회사 1곳(메트라이프생명)
     1600x900 대분류 분포 New건강클리닉보험 2509 1종(20년갱신형)[일반형]: 이름표 없는 회사 1곳(메트라이프생명)
     1600x900 대분류 분포 New건강클리닉보험 2509 2종(비갱신형)[실속형]: 이름표 없는 회사 1곳(메트라이프생명)
     ... 외 356건
FAIL(고치기 전 정상) B2 담보별 연결: 이름표와 아이콘 1:1 대응: 확인 480개 상태, 실패 326개
     1920x1080 대분류 분포 New건강클리닉보험 2509 1종(20년갱신형)[실속형]: 이름표 순서가 아이콘 순서와 다름(흥국생명과 KB라이프생명)
     1920x1080 대분류 분포 New건강클리닉보험 2509 1종(20년갱신형)[일반형]: 이름표 순서가 아이콘 순서와 다름(흥국생명과 KB라이프생명)
     1920x1080 대분류 분포 New건강클리닉보험 2509 2종(비갱신형)[실속형]: 이름표 순서가 아이콘 순서와 다름(흥국생명과 KB라이프생명)
     1920x1080 대분류 분포 New건강클리닉보험 2509 2종(비갱신형)[일반형]: 이름표 순서가 아이콘 순서와 다름(흥국생명과 KB라이프생명)
     ... 외 322건
PASS B3 담보별 연결: 이름표와 아이콘 겹침 0: 확인 480개 상태, 실패 0개
FAIL(고치기 전 정상) B4 담보별 연결: 시점과 비교 타사 범위를 바꾼 상태: 확인 72개 상태, 실패 45개
     1366x768 대분류 분포 L1 기관 집중 보기: 이름표 없는 회사 1곳(롯데손해보험)
     1366x768 대분류 분포 L2 담보 집중 보기: 이름표 없는 회사 4곳(교보생명, 삼성생명, 신한라이프, 메리츠화재)
     1366x768 대분류 분포 L2 담보 집중 보기: 회사 아이콘끼리 겹침 2건
     1366x768 대분류 분포 L3 계보 집중 보기: 이름표 없는 회사 1곳(NH농협생명)
     ... 외 70건
PASS C 잘린 패널, 가로 넘침, 페이지 스크롤: 확인 33개 상태, 실패 0개
PASS E 콘솔 오류와 외부 요청 0: 확인 1개 상태, 실패 0개
고치기 전 빌드: 점검이 문제를 잡음
실패 894
```

참고 수정안 20개 기관 빌드, `--base`:

```text
빌드 out/after20/console4.html: 자료 시각 2026-12-29T09:23, 화면 회사 20개사, 기준 종형 32개, 비교 상대 3~19개사, 시장 동향 이번 주차 5건, 전체 100건
PASS A1 시장 동향: 회사와 분류 이름 누락 0: 확인 51개 상태, 실패 0개
PASS A2 시장 동향: 동향 없는 비교 타사 모으기: 확인 51개 상태, 실패 0개 / 동향 없는 비교 타사 이번 주차 17곳, 전체 주차 5곳, 전체 5곳
PASS A3 시장 동향: 글자 겹침 0, 이름과 노드의 대응: 확인 51개 상태, 실패 0개
PASS A4 시장 동향: 회사 그룹의 목록과 조작: 확인 33개 상태, 실패 0개
PASS A5 시장 동향: 동향과 선이 자료와 같음: 확인 51개 상태, 실패 0개
PASS B1 담보별 연결: 회사 이름표 누락 0: 확인 480개 상태, 실패 0개
PASS B2 담보별 연결: 이름표와 아이콘 1:1 대응: 확인 480개 상태, 실패 0개
PASS B3 담보별 연결: 이름표와 아이콘 겹침 0: 확인 480개 상태, 실패 0개
PASS B4 담보별 연결: 시점과 비교 타사 범위를 바꾼 상태: 확인 72개 상태, 실패 0개
PASS C 잘린 패널, 가로 넘침, 페이지 스크롤: 확인 60개 상태, 실패 0개
PASS D1 다른 다섯 화면의 글이 고치기 전과 같음: 확인 15개 상태, 실패 0개
PASS D2 종형 구성 보기가 고치기 전과 같음: 확인 3개 상태, 실패 0개
PASS D3 담보별 연결의 담보와 필터 건수, 요약 복사가 고치기 전과 같음: 확인 15개 상태, 실패 0개
PASS D4 생손보 비교 배치의 대분류 머리 누락이 늘지 않음: 확인 10개 상태, 실패 0개 / 1920x1080 0→0 1600x900 0→0 1366x768 0→0 1280x800 0→0 1280x720 14→6 1280x600 14→6 1366x650 0→0 1280x680t 14→6 1180x820t 5→2 1024x1366t 0→0
PASS E 콘솔 오류와 외부 요청 0: 확인 1개 상태, 실패 0개
실패 0
```

고치기 전 기본 빌드, `--before`:

```text
빌드 out/before/console4.html: 자료 시각 2026-12-27T09:18, 화면 회사 8개사, 기준 종형 32개, 비교 상대 3~7개사, 시장 동향 이번 주차 18건, 전체 95건
FAIL(고치기 전 정상) A1 시장 동향: 회사와 분류 이름 누락 0: 확인 51개 상태, 실패 35개
     1600x900 전체 7개사 전체 주차: 이름 없는 노드 1개(한화생명)
     1600x900 전체 7개사 전체: 이름 없는 노드 3개(한화생명, KB라이프생명, 삼성생명)
     1366x768 생명보험사 7개사 전체 주차: 이름 없는 노드 2개(교보생명, 삼성생명)
     1366x768 생명보험사 7개사 전체: 이름 없는 노드 5개(한화생명, KB라이프생명, 교보생명, MKC:한도한시상향, MKC:간편고지완화)
     ... 외 31건
FAIL(고치기 전 정상) A2 시장 동향: 동향 없는 비교 타사 모으기: 확인 51개 상태, 실패 17개 / 동향 없는 비교 타사 이번 주차 4곳, 전체 주차 1곳, 전체 1곳
     1920x1080 전체 7개사 이번 주차: 동향 없는 비교 타사 4곳이 회사별 노드로 나옴
     1920x1080 전체 7개사 이번 주차: 회사 그룹 노드 0개(기대 1개, 회사 4곳)
     1600x900 전체 7개사 이번 주차: 동향 없는 비교 타사 4곳이 회사별 노드로 나옴
     1600x900 전체 7개사 이번 주차: 회사 그룹 노드 0개(기대 1개, 회사 4곳)
     ... 외 30건
FAIL(고치기 전 정상) A3 시장 동향: 글자 겹침 0, 이름과 노드의 대응: 확인 51개 상태, 실패 37개
     1920x1080 전체 7개사 전체: 다른 노드에 더 가까운 이름 3개(상품개정 16건, 판매중지 11건, 간편고지완화 2건)
     1600x900 전체 7개사 전체 주차: 다른 노드에 더 가까운 이름 5개(현대해상, KB라이프생명, 교보생명)
     1600x900 전체 7개사 전체: 다른 노드에 더 가까운 이름 6개(현대해상, 교보생명, 삼성화재)
     1366x768 생명보험사 7개사 전체 주차: 다른 노드에 더 가까운 이름 3개(금융위원회, 배타적사용권 28건, 상품개정 14건)
     ... 외 34건
FAIL(고치기 전 정상) A4 시장 동향: 회사 그룹의 목록과 조작: 확인 11개 상태, 실패 11개
     1920x1080 전체 7개사 이번 주차: 회사 그룹 노드가 없어 목록을 볼 수 없음
     1600x900 전체 7개사 이번 주차: 회사 그룹 노드가 없어 목록을 볼 수 없음
     1366x768 전체 7개사 이번 주차: 회사 그룹 노드가 없어 목록을 볼 수 없음
     1280x800 전체 7개사 이번 주차: 회사 그룹 노드가 없어 목록을 볼 수 없음
     ... 외 7건
PASS A5 시장 동향: 동향과 선이 자료와 같음: 확인 51개 상태, 실패 0개
PASS B1 담보별 연결: 회사 이름표 누락 0: 확인 480개 상태, 실패 0개
PASS B2 담보별 연결: 이름표와 아이콘 1:1 대응: 확인 480개 상태, 실패 0개
PASS B3 담보별 연결: 이름표와 아이콘 겹침 0: 확인 480개 상태, 실패 0개
PASS B4 담보별 연결: 시점과 비교 타사 범위를 바꾼 상태: 확인 72개 상태, 실패 0개
PASS C 잘린 패널, 가로 넘침, 페이지 스크롤: 확인 33개 상태, 실패 0개
PASS E 콘솔 오류와 외부 요청 0: 확인 1개 상태, 실패 0개
고치기 전 빌드: 점검이 문제를 잡음
실패 100
```

참고 수정안 기본 빌드, `--base`:

```text
빌드 site/proto/console4.html: 자료 시각 2026-12-27T09:18, 화면 회사 8개사, 기준 종형 32개, 비교 상대 3~7개사, 시장 동향 이번 주차 18건, 전체 95건
PASS A1 시장 동향: 회사와 분류 이름 누락 0: 확인 51개 상태, 실패 0개
PASS A2 시장 동향: 동향 없는 비교 타사 모으기: 확인 51개 상태, 실패 0개 / 동향 없는 비교 타사 이번 주차 4곳, 전체 주차 1곳, 전체 1곳
PASS A3 시장 동향: 글자 겹침 0, 이름과 노드의 대응: 확인 51개 상태, 실패 0개
PASS A4 시장 동향: 회사 그룹의 목록과 조작: 확인 11개 상태, 실패 0개
PASS A5 시장 동향: 동향과 선이 자료와 같음: 확인 51개 상태, 실패 0개
PASS B1 담보별 연결: 회사 이름표 누락 0: 확인 480개 상태, 실패 0개
PASS B2 담보별 연결: 이름표와 아이콘 1:1 대응: 확인 480개 상태, 실패 0개
PASS B3 담보별 연결: 이름표와 아이콘 겹침 0: 확인 480개 상태, 실패 0개
PASS B4 담보별 연결: 시점과 비교 타사 범위를 바꾼 상태: 확인 72개 상태, 실패 0개
PASS C 잘린 패널, 가로 넘침, 페이지 스크롤: 확인 42개 상태, 실패 0개
PASS D1 다른 다섯 화면의 글이 고치기 전과 같음: 확인 15개 상태, 실패 0개
PASS D2 종형 구성 보기가 고치기 전과 같음: 확인 3개 상태, 실패 0개
PASS D3 담보별 연결의 담보와 필터 건수, 요약 복사가 고치기 전과 같음: 확인 15개 상태, 실패 0개
PASS D4 생손보 비교 배치의 대분류 머리 누락이 늘지 않음: 확인 10개 상태, 실패 0개 / 1920x1080 0→0 1600x900 0→0 1366x768 0→0 1280x800 0→0 1280x720 0→0 1280x600 0→0 1366x650 0→0 1280x680t 0→0 1180x820t 0→0 1024x1366t 0→0
PASS E 콘솔 오류와 외부 요청 0: 확인 1개 상태, 실패 0개
실패 0
```

- 용어 검사(`terms_check.py --built`), 참고 수정안: `원본 검사: console4 0건, graph 0건, 빌드 HTML 0건`.
- `tests/test_console4_build.py`(낮은 높이와 터치 조건의 잘림 테스트 포함), 참고 수정안을 적용한 작업 폴더: `19 passed`.
- 담보별 연결의 한 프레임 계산 시간(1920x1080, 40회 평균): 20개 기관 빌드 고치기 전 23.5ms, 참고 수정안 8.5ms. 기본 빌드 7.6ms, 6.9ms.
- 자료가 바뀐 경우의 확인: 2026-12-29 10:50 주간 마감 자료로 만든 20개 기관 빌드(참고 수정안)에서도 `check68.py`(`--base` 없이, D 항목 제외)가 `실패 0`입니다.
- `graph_check.py`를 일부 상태로 실행한 결과(전체 실행은 검수에서 합니다): 기본 빌드(기준 종형 3개, 1366x768, 1280x600, 터치 1280x680)의 실패는 종형 구성 보기의 선 교차 수 1건(`variant|HANWHALIFE_2597_3c2dbb:crossings>80`)이고, 고치기 전 빌드에도 같은 실패가 있습니다. 20개 기관 빌드(기준 종형 2개, 같은 해상도)의 실패는 담보 점의 월드 좌표 간격 2건(`node_overlap`), 측면 계층의 회사, 담보, 허브 가로 분리(`cam_side`), 1280x600과 터치 1280x680의 대분류 머리 누락(`spectrum_head_missing`) 세 종류이고, 셋 모두 고치기 전 20개 기관 빌드에도 있습니다. 회사 이름표 항목의 실패는 없습니다.
- 참고 수정안의 캡처(두 보기, 1366x768, 1280x720, 380x800)를 일부 눈으로 확인했고 잘림과 겹침은 보지 못했습니다. 다크 모드와 애니메이션을 켠 상태는 1366x768에서 두 보기를 한 장씩만 봤습니다(나머지는 Claude 검수에서 확인합니다).

### 5-5. 확인 범위

1. 5-3절의 명령까지 확인합니다.
2. `python -m pytest -q` 전체, `proto_src/console4/shoot.py` 전체, `graph_check.py` 전체, 가이드 그림 캡처, 회사 목록 변경은 하지 않습니다(Claude가 검수에서 실행하거나 따로 처리합니다).

## 6. 기록과 PR 글

- `docs/antigravity_log.md` 맨 아래에 "요청 68: 관계 그래프의 시장 동향 배치와 회사 이름표" 절을 날짜와 함께 추가합니다. 이전 절은 지우지 않습니다. 짧게 적습니다.
  - 고친 방법, 고친 파일, 부록 A의 참고 수정안과 다르게 한 것과 이유.
  - `check68.py`를 실행한 빌드마다 첫 행(자료 시각과 회사 수)과 마지막 행.
  - 용어 검사 결과, 끝내는 기준 4의 출력.
- PR 글에는 위 요약과 3절의 "알림에 대한 의견"을 적고, 20개 기관 빌드의 캡처 네 장(시장 동향 이번 주차와 담보별 연결 대분류 분포, 1920x1080과 1366x768)을 첨부합니다. 캡처는 커밋하지 않습니다.

## 부록 A. 참고 수정안 diff

2026-12-29의 `main` 화면 소스에서 `git apply --check`로 적용되는 것을 확인했습니다. 저장소 루트에서 `git apply`로 적용할 수 있고, 적용한 뒤 `python proto_src/console4/build.py`를 실행합니다. 그대로 옮겨도 되고 더 나은 방법을 써도 됩니다. 줄바꿈(CRLF, LF) 차이로 `git apply`가 실패하면 2절대로 손으로 고칩니다. 빌드 산출물의 diff 는 넣지 않았습니다.

```diff
diff --git a/proto_src/console4/tab6.css b/proto_src/console4/tab6.css
index 5f30fe9..6e828df 100644
--- a/proto_src/console4/tab6.css
+++ b/proto_src/console4/tab6.css
@@ -317,6 +317,8 @@ button.gr-lg-it.is-on{background:var(--slate);color:var(--on-slate)}
 .gr-mk-o .gr-v-c{fill:var(--slate-solid);stroke:var(--ink-0);stroke-width:1}
 .gr-mk-o.is-cmp .gr-v-c{fill:var(--panel-t);stroke-width:4}
 .gr-mk-o.is-ours .gr-v-c{stroke:var(--gold-line)}
+.gr-mk-p-in{fill:none;stroke:var(--ink-0);stroke-width:1.5;pointer-events:none}
+.gr-mk-p.is-sel .gr-mk-p-in{stroke:var(--panel-t)}
 .gr-mk-c .gr-v-c{fill:var(--panel-t);stroke:var(--ink-0);stroke-width:2}
 .gr-alt-svg .gr-mk-c{cursor:pointer}
 .gr-mk-svg .gr-tx[data-gr-lb="cat"]{cursor:pointer;pointer-events:auto}
diff --git a/proto_src/console4/tab6.js b/proto_src/console4/tab6.js
index 12476fd..7c16ba9 100644
--- a/proto_src/console4/tab6.js
+++ b/proto_src/console4/tab6.js
@@ -209,7 +209,7 @@
     fountain: { stageSpan: 17, domSpan: 9.2, pinDrop: 26, prismFloor: 250 },
     growth: { constBase: 85, constSpan: 90, specBase: 80, specSpan: 95, extraRef: 155, extraCap: 1.15 },
     hub: { baseHalfY: 170, extraPerDom: 12, maxHalfY: 282, baseZ: 336, zOutGap: 58 },
-    label: { maxL1Gap: 23.6, nearMargin: 0.62, l1H1: 19, l1H2: 35, hudReserveShort: 30, hudReserveTall: 10 },
+    label: { maxL1Gap: 23.6, nearMargin: 0.62, l1H1: 19, l1H2: 35, denseCrown: 5, crownGap: 10, crownEdge: 18, crownR: 7.2, freeSlack: 12, crownPull: 26, hudReserveShort: 30, hudReserveTall: 10 },
   };
   const usePrevalenceBins = nPeer => nPeer > LAYOUT_CFG.vennComboPeerMax;
   const REL_TARGET_IS_WIDE = true;
@@ -898,10 +898,11 @@
     }
     if (state.preset === 'news') {
       const lay = alt.lay && alt.lay.kind === 'mk' ? alt.lay : null;
-      const out = { cmp: false, other: false, cat: false, passed: false, below: false, pub: false, catEdge: false };
-      if (!lay) return Object.assign(out, { cmp: true, other: true, cat: true, passed: true, below: true, pub: true, catEdge: true });
+      const out = { cmp: false, other: false, pack: false, cat: false, passed: false, below: false, pub: false, catEdge: false };
+      if (!lay) return Object.assign(out, { cmp: true, other: true, pack: true, cat: true, passed: true, below: true, pub: true, catEdge: true });
       lay.nodes.forEach(nd => {
         if (nd.kind === 'o') out[nd.cmp ? 'cmp' : 'other'] = true;
+        else if (nd.kind === 'p') out.pack = true;
         else if (nd.kind === 'c') out.cat = true;
         else out[g.N[nd.ni].p['선별상태'] === 'below' ? 'below' : 'passed'] = true;
       });
@@ -1575,14 +1576,59 @@
     const l1Shift = isObj ? rigOrFrontness.l1Shift : 0;
     const sideBloom = isObj ? (rigOrFrontness.sideBloom || 0) : 0;
     const bx = nd.x3 + l1Shift + (nd.sideDx || 0) * sideBloom * (1 - frontness);
-    if (!frontness || frontness <= 0.0005 || nd.fx3 == null) return [bx, nd.y3, nd.z3];
+    const [mx, my, mz] = (isObj && rigOrFrontness.l1Shifts && rigOrFrontness.l1Shifts.get(nd.slot)) || [0, 0, 0];
+    if (!frontness || frontness <= 0.0005 || nd.fx3 == null) return [bx + mx, nd.y3 + my, nd.z3 + mz];
     return [
-      lerp(bx, nd.fx3, frontness),
-      lerp(nd.y3, nd.fy3, frontness),
-      lerp(nd.z3, nd.fz3, frontness),
+      lerp(bx, nd.fx3, frontness) + mx,
+      lerp(nd.y3, nd.fy3, frontness) + my,
+      lerp(nd.z3, nd.fz3, frontness) + mz,
     ];
   }
 
+  // 회사 궤도(북측, 남측) 하나에 회사가 많으면 아이콘 간격을 이름표 폭에 맞춰 화면 가로 방향으로 넓히고,
+  // 담보 영역과 조작 바가 이름표를 가리지 않게 궤도 전체를 위아래로 옮긴다. 이름표를 위아래로 번갈아 배치하므로
+  // 하나 건너 이웃한 두 이름표가 겹치지 않는 간격이면 된다. 회사가 적은 궤도는 바꾸지 않는다
+  const crownSideOf = nd => (nd.y3 < 0 ? 'n' : 's');
+  const isDenseCrown = (lay, nd) => nd.slot > 0 && ((lay.crownCnt || {})[crownSideOf(nd)] || 0) >= LAYOUT_CFG.label.denseCrown - (lay.l1.length > 8 ? 1 : 0);
+  function crownShiftOf(lay, W, H, at, hubLeft, stdPts, hud, view) {
+    const LB = LAYOUT_CFG.label, out = new Map(), slack = {};
+    ['n', 's'].forEach(side => {
+      const arr = lay.l1.filter(n => isDenseCrown(lay, n) && crownSideOf(n) === side).sort((a, b) => a.z3 - b.z3);
+      if (!arr.length) return;
+      const ws = arr.map(n => textW(n.org, 600) + 8);
+      let gap = 0;
+      ws.forEach((w, i) => { if (i + 2 < ws.length) gap = Math.max(gap, ((w + ws[i + 2]) * 0.5 + LB.crownGap) * 0.5); });
+      const pts = arr.map(at);
+      const lo = LB.crownEdge, hiW = W - LB.crownEdge;
+      // 궤도 오른쪽 끝이 L3 허브와 겹치지 않게 한다. 그러면 간격이 너무 좁아지는 폭에서는 화면 오른쪽 끝까지 쓴다
+      const hi = hubLeft - lo >= gap * (arr.length - 1) * 0.8 ? Math.min(hiW, hubLeft) : hiW;
+      const [xs] = pavaSpread(pts.map(q => q[0]), lo, hi, gap);
+      const sg = side === 'n' ? -1 : 1, reach = LB.crownR + LB.l1H1 + 2;
+      // 원근 투영으로 기울어진 궤도를 바깥쪽 끝 높이에 맞춰 수평으로 배치한다(담보 영역과 L3 허브에서 멀어지는 방향)
+      const e = arr.length - 1 - ((arr.length - 1) % 2), slope = (pts[e][1] - pts[0][1]) / Math.max(1, xs[e] - xs[0]);
+      const lineY = xs.map(x => pts[0][1] + slope * (x - xs[0]));
+      const outerY = sg < 0 ? Math.min(...lineY) : Math.max(...lineY);
+      const lv = lineY.map(y => outerY - y);
+      // 담보 영역 쪽에는 이름표 한 행, 생손보 비교 배치에서는 보장 대분류 머리 두 행의 높이까지 비운다
+      const inner = reach + 5 + (lay.layoutMode === 'spectrum' ? 2 * (LB.l1H1 + 4) : 0);
+      // 이름표와 조작 바는 확대해도 크기가 그대로라, 빈 공간은 확대와 이동을 적용한 화면 좌표로 계산한다
+      let need = 0, room = Infinity;
+      arr.forEach((n, i) => {
+        const [x, y] = view([xs[i], pts[i][1] + lv[i]]), x0 = x - ws[i] * 0.5, x1 = x + ws[i] * 0.5;
+        if (n.trackIdx === 0) {
+          stdPts.forEach(q => { const [qx, qy] = view(q); if (qx > x0 - 5 && qx < x1 + 5) need = Math.max(need, sg * (qy - y) + inner); });
+        } else {
+          const lim = sg < 0 ? 4 : (hud && x1 > hud[0] && x0 < hud[2] ? hud[1] : H - 4);
+          room = Math.min(room, sg * (lim - y) - reach);
+        }
+      });
+      slack[side] = room - need;
+      const dy = sg * Math.max(-LB.crownPull, Math.min(need, room)) / view.z;
+      arr.forEach((n, i) => out.set(n.slot, [xs[i] - pts[i][0], lv[i] + dy]));
+    });
+    return { shifts: out, slack };
+  }
+
   // 3계층 비평면 곡면 궤도 및 다중 스케일 성좌 월드 좌표 계산(완전 결정론)
   function buildTensorLayout(g, c) {
     const t0 = performance.now();
@@ -3059,6 +3105,7 @@
       sc, jd, doms, colNames, layoutMode, specBandY, specColZ, specZRange,
       clusters, clusterByKey, domRimHeaders, specAxisHeaders, sectorWedges,
       l1, l1BySlot, l2, l2BySi, l3, l3Mode, activeStd,
+      crownCnt: { n: l1.filter(n => n.slot > 0 && n.y3 < 0).length, s: l1.filter(n => n.slot > 0 && n.y3 >= 0).length },
       trunksL12, fibersL12, fibersL23, l3Intra, allRelEdges, ms,
     };
   }
@@ -3116,7 +3163,7 @@
       return [rx * k, ry * k, rz, k];
     };
 
-    let minX = -380, maxX = 390, minY = -260, maxY = 260;
+    let minX = -380, maxX = 390, minY = -260, maxY = 260, hubMinX = Infinity;
     if (lay) {
       minX = Infinity; maxX = -Infinity; minY = Infinity; maxY = -Infinity;
       const acc = (x, y, z, pad) => {
@@ -3154,6 +3201,7 @@
         const hx = (244 - drop * 0.5) + rig.l3Shift;
         const hz = (hubBaseZProj - 18) - drop;
         acc(hx, hy, hz, 22);
+        hubMinX = Math.min(hubMinX, rawUnit(hx, hy, hz)[0] - 22);
         if (W >= 560) acc((266 - drop * 0.5) + rig.l3Shift, hy, (hubBaseZProj + 28) - drop, 26);
       });
       acc(36 * rig.l2Mul, -244, -20, 16);
@@ -3176,12 +3224,33 @@
     const availH = Math.max(160, H - padT - padB);
     const spanX = Math.max(360, maxX - minX);
     const spanY = Math.max(280, maxY - minY);
-    const fitScale = Math.min(availW / spanX, availH / spanY);
-    const baseScale = fitScale * cam.zoom;
+    let fitScale = Math.min(availW / spanX, availH / spanY);
     const midUnitX = (minX + maxX) * 0.5;
     const midUnitY = (minY + maxY) * 0.5;
     const cx0 = padL + availW * 0.5;
-    const cy0 = padT + availH * 0.5;
+    let cy0 = padT + availH * 0.5;
+    if (lay && lay.l1.some(n => isDenseCrown(lay, n))) {
+      const toPx = u => [cx0 + (u[0] - midUnitX) * fitScale, cy0 + (u[1] - midUnitY) * fitScale];
+      const unitOf = n => { const w = l1WorldAt(n, rig); return rawUnit(w[0], w[1], w[2]); };
+      const shiftsAt = view => crownShiftOf(lay, W, H, n => toPx(unitOf(n)), toPx([hubMinX, 0])[0] - 12, lay.l2.map(n => toPx(rawUnit(n.x3 * rig.l2Mul, n.y3, n.z3))), hudBox, view);
+      const fitView = Object.assign(q => q, { z: 1 });
+      // 이름표 공간이 부족하면 그림 전체를 여유가 있는 쪽으로 옮기고, 그래도 부족하면 배율을 조금 줄인다
+      for (let pass = 0; pass < 3; pass++) {
+        const { slack } = shiftsAt(fitView);
+        const sN = slack.n ?? LAYOUT_CFG.label.freeSlack, sS = slack.s ?? LAYOUT_CFG.label.freeSlack;
+        if (Math.min(sN, sS) >= 0) break;
+        cy0 += (sS - sN) * 0.5;
+        if (sN + sS < 0) fitScale *= Math.max(0.94, 1 + (sN + sS) / (H * 0.3));
+      }
+      const { shifts } = shiftsAt(Object.assign(q => [cx0 + (q[0] - cx0) * cam.zoom + cam.panX, cy0 + (q[1] - cy0) * cam.zoom + cam.panY], { z: cam.zoom }));
+      // 화면 가로 방향의 월드 벡터는 (-sin yaw, 0, cos yaw)라 깊이와 높이가 바뀌지 않고, 세로는 y 만 옮긴다
+      rig.l1Shifts = new Map();
+      shifts.forEach(([dx, dy], slot) => {
+        const k = fitScale * unitOf(lay.l1BySlot.get(slot))[3];
+        rig.l1Shifts.set(slot, [-sy * dx / k, dy / (k * Math.max(0.5, cp)), cy * dx / k]);
+      });
+    }
+    const baseScale = fitScale * cam.zoom;
     const cx = cx0 - midUnitX * baseScale + cam.panX;
     const cyScreen = cy0 - midUnitY * baseScale + cam.panY;
     tensor.lastScale = baseScale;
@@ -4797,7 +4866,9 @@
         }
         const yUp = nd.sy - nd.sr - dr - h;
         const yDn = nd.sy + nd.sr + dr;
-        const firstY = nd.y3 < 0 ? [yUp, yDn] : [yDn, yUp];
+        // 회사가 많은 궤도는 바깥 아이콘의 이름표를 바깥쪽, 안쪽 아이콘의 이름표를 안쪽에 먼저 배치한다
+        const inward = isDenseCrown(lay, nd) && nd.trackIdx === 0;
+        const firstY = (nd.y3 < 0) !== inward ? [yUp, yDn] : [yDn, yUp];
         firstY.forEach((by0, yi) => {
           slides.forEach(sf => {
             const cx = nd.sx + sf * w;
@@ -4827,7 +4898,7 @@
       return out.filter(b => gapToL1Node(b, nd) <= LAYOUT_CFG.label.maxL1Gap && isNearestOwnL1(b, nd));
     };
 
-    const placeSingleL1Label = (nd, isSelChip) => {
+    const placeSingleL1Label = (nd, isSelChip, straightOnly) => {
       if (!isNodeOnScreen(nd.sx, nd.sy, W, H)) return null;
       const isL1Hov = tensor.hover && tensor.hover.kind === 'l1' && tensor.hover.slot === nd.slot;
       const useCompactPeer = usePrevalenceBins(lay.sc.nPeer) || lay.l1.length > 3 || narrowOverview;
@@ -4965,6 +5036,17 @@
         return null;
       };
 
+      if (straightOnly) {
+        const w = textW(baseName, 600) + 8, h = LAYOUT_CFG.label.l1H1;
+        const isOuter = nd.trackIdx === 1, up = (nd.y3 < 0) === isOuter;
+        const cands = [];
+        [0.5, 1.6, 3.2].forEach(dr => [0, 0.08, -0.08, 0.16, -0.16, 0.26, -0.26, 0.38, -0.38, 0.48, -0.48].forEach(sf => {
+          const bx0 = Math.max(3.2, Math.min(W - 3.2 - w, nd.sx + (sf - 0.5) * w));
+          const by0 = up ? nd.sy - nd.sr - dr - h : nd.sy + nd.sr + dr;
+          cands.push([bx0, by0, bx0 + w, by0 + h]);
+        }));
+        return pushLabel('l1', nd.id, shortLines, cands.filter(b => isNearestOwnL1(b, nd)), ownKey, styleOpts, null, 2.0, 0.8);
+      }
       const hitFullNear = tryNearLines(fullLines);
       if (hitFullNear) return hitFullNear;
       if (!narrowOverview && fullLines.length > 1) {
@@ -4983,6 +5065,14 @@
       return tryLeaderLines(fallbackLns);
     };
 
+    // 6.0 회사가 많은 궤도: 이름표를 모두 아이콘 바로 위아래에 번갈아 먼저 배치한다. 배치하지 못한 것만 6.1b 의 일반 규칙으로 다시 찾는다
+    const crownDone = new Set();
+    const edgeGap = nd => Math.min(nd.sx, W - nd.sx) - textW(nd.org, 600) * 0.5;
+    lay.l1.slice().sort((a, b) => Math.min(0, edgeGap(a)) - Math.min(0, edgeGap(b)) || a.slot - b.slot).forEach(nd => {
+      const isHov = tensor.hover && tensor.hover.kind === 'l1' && tensor.hover.slot === nd.slot;
+      if (isDenseCrown(lay, nd) && !isHov && state.selNode !== nd.vi && placeSingleL1Label(nd, false, true)) crownDone.add(nd.slot);
+    });
+
     // 6.1 선택 항목 글래스 리드아웃 칩 최우선 배치(조작 바와 타 노드 원과 무겹침)
     if (lay.activeStd != null) {
       const nd = lay.l2BySi.get(lay.activeStd);
@@ -5025,6 +5115,7 @@
         const edgeB = Math.min(b.sx, W - b.sx, b.sy, (hudGuardBox && b.sx > hudGuardBox[0] - 80 ? hudGuardBox[1] : H) - b.sy);
         return edgeA - edgeB || a.slot - b.slot;
       })
+      .filter(nd => !crownDone.has(nd.slot))
       .forEach(nd => placeSingleL1Label(nd, false));
 
     // 6.2a 생손보 비교 모드: 실제 투영된 열 담보의 가로와 세로 범위 안에서 열 머리 배치(out_x = 0, v_gap <= 50 우선)
@@ -7417,7 +7508,21 @@
     };
   }
 
+  function buildMkPackEv(g) {
+    const pack = mkData(g, App.ctx()).pack;
+    const bySec = new Map();
+    pack.forEach(oi => { const k = g.N[oi].p['업권'] || ''; if (!bySec.has(k)) bySec.set(k, []); bySec.get(k).push(oi); });
+    const secs = Array.from(bySec, ([k, list]) => `<div class="ev-sec"><h3>${esc(k ? App.label(k) : MK_PACK_TX.other)} (${fmt(list.length)})</h3><ul class="evl gr-glist">${list.map(oi => `<li><button type="button" class="cv-lk" data-gr-sel-idx="${oi}">${esc(orgLabel(g.N[oi].o))}</button></li>`).join('')}</ul></div>`).join('');
+    return {
+      kicker: t('grNodeKickerTpl', { kind: g.kindLabels[NK['회사']] }),
+      title: MK_PACK_KEY,
+      badges: [ui.tag(`${fmt(pack.length)}개사`), ui.tag(t(MK_NONE[state.nf] || MK_NONE.week))],
+      body: `<div class="ev-sec"><p class="note">${esc(pack.length ? MK_PACK_TX.note : MK_PACK_TX.empty)}</p></div>${secs}`,
+    };
+  }
+
   function buildMkCatEv(g, cat) {
+    if (cat === MK_PACK_KEY) return buildMkPackEv(g);
     const c = App.ctx();
     const d = mkData(g, c);
     const items = d.news.filter(ni => d.catOf(ni) === cat)
@@ -7701,9 +7806,17 @@
   const VT_MARGIN = 14, VT_RHO = { r: 0.42, b: 0.67, s: 0.90 }, VT_R = { r: 5, b: 4.5, s: 6 };
   const VT_GAP = 14, VT_STD_GAP = 16, VT_STD_PAD = 12, VT_BOX = [188, 46], VT_GO = 22, VT_LB_PAD = 2, VT_LBL_MAX = 16, VT_LBL_H = 16;
   const VT_SECTOR_MIN = 10, VT_SECTOR_PAD = 1;
-  const MK_RO = 14, MK_RN = 7, MK_RC = 11, MK_MX = 96, MK_MY = 24, MK_CAT_RHO = 0.36, MK_CAT_GAP = 96, MK_U = 0.5;
+  const MK_RO = 14, MK_RN = 7, MK_RC = 11, MK_MX = 96, MK_MY = 24, MK_CAT_RHO = 0.36, MK_CAT_GAP = 96, MK_U = 0.5, MK_FAR = 44;
   const MK_TITLE_N = 12, MK_TITLE_LEN = [16, 10];
   const MK_NONE = { week: 'grNewsNoneWeek', allweek: 'grNewsNoneAllWeek', all: 'grNewsNoneAll' };
+  // 표시할 동향이 없는 비교 타사를 모은 회사 그룹 노드. 동향 분류와 같은 선택 경로(state.selCat, 'mkc:')를 쓰고 자료에는 없는 키다
+  const MK_PACK_KEY = '동향 없는 비교 타사', MK_PACK_I = -1;
+  const MK_PACK_TX = {
+    name: n => `${MK_PACK_KEY} ${fmt(n)}개사`,
+    note: '비교 타사로 선택했지만 현재 필터 조건에 해당하는 시장 동향이 없는 회사입니다.',
+    empty: '현재 필터 조건에서는 해당하는 회사가 없습니다.',
+    other: '그 밖의 회사',
+  };
   const alt = {
     lay: null,
     bloomT: 0,
@@ -8797,12 +8910,15 @@
     const cmp = mkCmpOrgs(g, c);
     const rank = n => { const k = n.p['기관구분']; if (k === '보험회사') return n.p['업권'] === '생명보험' ? 0 : n.p['업권'] === '손해보험' ? 1 : 2; return k === '감독기관' ? 3 : k === '협회' ? 4 : k === '업계 공통' ? 5 : 6; };
     const rest = g.N.filter(n => n.k === NK['회사'] && !cmp.includes(n.i) && byOrg.has(n.i)).sort((a, b) => rank(a) - rank(b) || String(a.o).localeCompare(String(b.o)));
-    const orgs = cmp.concat(rest.map(n => n.i));
+    // 표시할 동향이 없는 비교 타사가 둘 이상이면 노드 하나로 모은다(우체국은 동향이 없어도 따로 둔다)
+    const none = cmp.filter(oi => g.N[oi].o !== 'EPOST' && !byOrg.has(oi));
+    const pack = none.length > 1 ? none : [];
+    const orgs = cmp.filter(oi => !pack.includes(oi)).concat(rest.map(n => n.i));
     const catOf = ni => String(g.N[ni].p['분류유형'] || '');
     const catCnt = new Map();
     news.forEach(ni => catCnt.set(catOf(ni), (catCnt.get(catOf(ni)) || 0) + 1));
     const cats = Array.from(catCnt.keys()).sort((a, b) => catCnt.get(b) - catCnt.get(a) || a.localeCompare(b));
-    return { news, byOrg, cmp, orgs, cats, catCnt, catOf };
+    return { news, byOrg, cmp, orgs, pack, cats, catCnt, catOf };
   }
 
   function norm2(dx, dy) {
@@ -8810,10 +8926,13 @@
     return [dx / L, dy / L, L];
   }
 
-  function mkLayout(g, c, W, H) {
+  function mkLayout(g, c, W, H, shrunk) {
     const t0 = performance.now();
-    const d = mkData(g, c);
+    const d0 = mkData(g, c);
+    const d = d0.pack.length ? Object.assign({}, d0, { orgs: d0.orgs.concat(MK_PACK_I) }) : d0;
     const LH = VT_LBL_H;
+    // 폭이 좁아 그림을 줄여 그리면 글자가 배율보다 조금 넓게 그려진다(Chromium 측정 최대 6%). 그만큼 이름 상자를 넓게 계산한다
+    const tw = (tx, wt) => textW(tx, wt) * (shrunk ? 1.07 : 1);
     const cx = W / 2, cy = (MK_MY + (H - MK_MY - LH)) / 2;
     const rx = Math.max(80, W / 2 - MK_MX), ry = Math.max(80, (H - 2 * MK_MY - LH) / 2);
     const crx = rx * MK_CAT_RHO, cry = ry * MK_CAT_RHO;
@@ -8836,8 +8955,11 @@
       placeCats();
     }
     const ord = d.orgs.slice().sort((a, b) => tO.get(a) - tO.get(b) || a - b);
-    const base = circMean(ord.map((oi, k) => tO.get(oi) - k / Math.max(1, nO)));
-    ord.forEach((oi, k) => tO.set(oi, (base + k / Math.max(1, nO)) % 1));
+    // 둘레를 균등하게 나누되 이름이 긴 회사 그룹에는 두 배의 간격을 준다
+    const slots = Math.max(1, nO + (d.pack.length ? 1 : 0)), iPack = ord.indexOf(MK_PACK_I);
+    const slotOf = k => (iPack < 0 || k < iPack ? k : k === iPack ? k + 0.5 : k + 1) / slots;
+    const base = circMean(ord.map((oi, k) => tO.get(oi) - slotOf(k)));
+    ord.forEach((oi, k) => tO.set(oi, (base + slotOf(k)) % 1));
     placeCats();
 
     const nodes = [], edges = [], cedges = [], labels = [];
@@ -8845,7 +8967,9 @@
     d.orgs.forEach(oi => {
       const [x, y] = at(tO.get(oi), rx, ry);
       const th = 2 * Math.PI * tO.get(oi) - Math.PI / 2;
-      const nd = { ni: oi, kind: 'o', x, y, r: MK_RO, cnt: (d.byOrg.get(oi) || []).length, cmp: d.cmp.includes(oi), nx: Math.cos(th), ny: Math.sin(th) };
+      const nd = oi === MK_PACK_I
+        ? { ni: oi, key: 'MKC:' + MK_PACK_KEY, kind: 'p', x, y, r: MK_RO, cnt: d.pack.length, cmp: true, nx: Math.cos(th), ny: Math.sin(th) }
+        : { ni: oi, kind: 'o', x, y, r: MK_RO, cnt: (d.byOrg.get(oi) || []).length, cmp: d.cmp.includes(oi), nx: Math.cos(th), ny: Math.sin(th) };
       nodes.push(nd);
       pos.set('o' + oi, nd);
     });
@@ -8873,7 +8997,48 @@
     });
 
     const fixed = nodes.slice();
-    for (let it = 0; it < 80; it++) {
+    const placed = [];
+    let nodeBox = nodes.map(n => [n.kind === 'c' ? n.key : n.ni, cbox(n.x, n.y, n.r + 1)]), eb = [];
+    const free = (b, own) => b[0] >= 1 && b[1] >= 1 && b[2] <= W - 1 && b[3] <= H - 1 && !placed.some(q => boxOv(b, q)) && !nodeBox.some(([k, q]) => k !== own && boxOv(b, q));
+    // 이름은 자기 노드 둘레에 배치하고, 공간이 없으면 조금 떨어진 위치까지 본다. 다른 회사나 동향 분류가 더 가까운 위치는 쓰지 않는다
+    const gapTo = (b, n) => Math.hypot(Math.max(b[0] - n.x, 0, n.x - b[2]), Math.max(b[1] - n.y, 0, n.y - b[3])) - n.r;
+    const isOwn = (b, nd) => { const g0 = gapTo(b, nd); return g0 <= MK_FAR && fixed.every(n => n === nd || gapTo(b, n) > g0 + 1); };
+    const block = (nd, own, w, h) => {
+      const pick1 = cands => bestCand(cands.filter(b => isOwn(b, nd)), b => free(b, own), eb, own);
+      return pick1(labelCands(nd.x, nd.y, nd.r, w, h, nd.nx, nd.ny).concat(labelCands(nd.x, nd.y, nd.r + 18, w, h, nd.nx, nd.ny)))
+        || pick1(farCands(nd.x, nd.y, nd.r, w, h));
+    };
+    // 회사 이름과 동향 분류 이름을 시장 동향 점보다 먼저 배치하고(점은 아래에서 이름을 피해 옮긴다), 업권과 건수를 적는 둘째 행은 공간이 있을 때만 이름 아래에 표시한다(없으면 호버로 본다)
+    const orgLbs = d.orgs.map(oi => {
+      const nd = pos.get('o' + oi), n = nd.kind === 'p' ? null : g.N[oi];
+      const none = t(MK_NONE[state.nf] || MK_NONE.week);
+      if (!n) return { oi, nd, nm: MK_PACK_TX.name(nd.cnt), tx2: none };
+      const sub = [];
+      if (n.p['기관구분'] && n.p['기관구분'] !== '보험회사') sub.push(App.label(n.p['기관구분']));
+      if (n.p['업권'] === '생명보험' || n.p['업권'] === '손해보험') sub.push(App.label(n.p['업권']));
+      if (nd.cmp && n.o !== 'EPOST') sub.push(t('grCmpPeer'));
+      sub.push(nd.cnt ? t('grNewsCntTpl', { n: fmt(nd.cnt) }) : none);
+      return { oi, nd, nm: orgLabel(n.o), tx2: sub.join(', ') };
+    });
+    // 이름이 긴 것부터 배치한다(회사 그룹의 이름이 가장 길다)
+    orgLbs.slice().sort((a, b) => tw(b.nm, 600) - tw(a.nm, 600) || a.oi - b.oi).forEach(o => {
+      const w = tw(o.nm, 600);
+      const b = block(o.nd, o.oi, w, LH);
+      if (!b) return;
+      placed.push(b);
+      o.box = b;
+      labels.push({ kind: o.nd.kind === 'p' ? 'cat' : 'org', ni: o.oi, id: o.nd.key, tx: o.nm, box: b, strong: true });
+    });
+    d.cats.forEach(k => {
+      const nd = pos.get('c' + k);
+      const tx = `${App.label(k)} ${t('grNewsCntTpl', { n: fmt(nd.cnt) })}`, w = tw(tx, 600);
+      const b = block(nd, nd.key, w, LH);
+      if (!b) return;
+      placed.push(b);
+      labels.push({ kind: 'cat', id: nd.key, tx, box: b, strong: true });
+    });
+    const nameBox = placed.slice();
+    for (let it = 0; it < 120; it++) {
       let moved = false;
       dots.forEach((a, i) => {
         const push = (b, both) => {
@@ -8886,10 +9051,31 @@
         };
         for (let j = i + 1; j < dots.length; j++) push(dots[j], true);
         fixed.forEach(b => push(b, false));
+        nameBox.forEach(b => {
+          const need = a.r + 2, px = Math.min(Math.max(a.x, b[0]), b[2]), py = Math.min(Math.max(a.y, b[1]), b[3]);
+          const dx = a.x - px, dy = a.y - py, dist = Math.hypot(dx, dy);
+          if (dist >= need) return;
+          if (dist > 0) { a.x += dx / dist * (need - dist); a.y += dy / dist * (need - dist); }
+          else a.y = a.y < (b[1] + b[3]) / 2 ? b[1] - need : b[3] + need;
+          moved = true;
+        });
       });
       dots.forEach(a => { a.x = Math.min(Math.max(a.x, a.r + 1), W - a.r - 1); a.y = Math.min(Math.max(a.y, a.r + 1), H - a.r - 1); });
       if (!moved) break;
     }
+    // 반복 계산으로도 이름이나 다른 노드와 겹치는 점은 가장 가까운 빈 위치로 옮긴다
+    const dotFree = (a, x, y) => x > a.r + 1 && y > a.r + 1 && x < W - a.r - 1 && y < H - a.r - 1
+      && fixed.every(b => Math.hypot(b.x - x, b.y - y) >= a.r + b.r + 2) && dots.every(b => b === a || Math.hypot(b.x - x, b.y - y) >= a.r + b.r + 1)
+      && nameBox.every(b => Math.hypot(Math.max(b[0] - x, 0, x - b[2]), Math.max(b[1] - y, 0, y - b[3])) >= a.r + 1);
+    dots.forEach(a => {
+      if (dotFree(a, a.x, a.y)) return;
+      for (let d = 3; d <= 120; d += 3) {
+        for (let k = 0; k < 24; k++) {
+          const x = a.x + d * Math.cos(k * Math.PI / 12), y = a.y + d * Math.sin(k * Math.PI / 12);
+          if (dotFree(a, x, y)) { a.x = x; a.y = y; return; }
+        }
+      }
+    });
 
     // 동향 분류 허브별 중력장 수렴 스파인 계산(beta = 0.68)
     const BETA_MK = 0.68;
@@ -8940,38 +9126,27 @@
       cedges.push({ s: nd.ni, t: 'MKC:' + nd.cat, p0: p0c, c1: c1c, c2: c2c, p3: p3c, pts: cubicPts(p0c, c1c, c2c, p3c, 14) });
     });
 
-    const nodeBox = nodes.map(n => [n.kind === 'c' ? n.key : n.ni, cbox(n.x, n.y, n.r + 1)]);
-    const placed = [];
-    const free = (b, own) => b[0] >= 1 && b[1] >= 1 && b[2] <= W - 1 && b[3] <= H - 1 && !placed.some(q => boxOv(b, q)) && !nodeBox.some(([k, q]) => k !== own && boxOv(b, q));
-    const eb = edges.concat(cedges).map(e => [e, ptsBox(e.pts)]);
-    const block = (nd, own, w, h) => {
-      const cands = labelCands(nd.x, nd.y, nd.r, w, h, nd.nx, nd.ny).concat(labelCands(nd.x, nd.y, nd.r + 18, w, h, nd.nx, nd.ny));
-      return bestCand(cands, b => free(b, own), eb, own);
-    };
-    d.orgs.forEach(oi => {
-      const nd = pos.get('o' + oi), n = g.N[oi];
-      const nm = orgLabel(n.o), w1 = textW(nm, 600);
-      const sub = [];
-      if (n.p['기관구분'] && n.p['기관구분'] !== '보험회사') sub.push(App.label(n.p['기관구분']));
-      if (n.p['업권'] === '생명보험' || n.p['업권'] === '손해보험') sub.push(App.label(n.p['업권']));
-      if (nd.cmp && n.o !== 'EPOST') sub.push(t('grCmpPeer'));
-      sub.push(nd.cnt ? t('grNewsCntTpl', { n: fmt(nd.cnt) }) : t(MK_NONE[state.nf] || MK_NONE.week));
-      const tx2 = sub.join(', '), w2 = textW(tx2), w = Math.max(w1, w2);
-      const b = block(nd, oi, w, 2 * LH);
-      if (!b) return;
-      placed.push(b);
-      const al = b[0] >= nd.x ? 0 : b[2] <= nd.x ? 1 : 0.5;
-      const lx = wi => b[0] + (w - wi) * al;
-      labels.push({ kind: 'org', ni: oi, tx: nm, box: [lx(w1), b[1], lx(w1) + w1, b[1] + LH], strong: true },
-        { kind: 'orgb', ni: oi, tx: tx2, box: [lx(w2), b[1] + LH, lx(w2) + w2, b[3]] });
-    });
-    d.cats.forEach(k => {
-      const nd = pos.get('c' + k);
-      const tx = `${App.label(k)} ${t('grNewsCntTpl', { n: fmt(nd.cnt) })}`, w = textW(tx, 600);
-      const b = block(nd, nd.key, w, LH);
-      if (!b) return;
-      placed.push(b);
-      labels.push({ kind: 'cat', id: nd.key, tx, box: b, strong: true });
+    nodeBox = nodes.map(n => [n.kind === 'c' ? n.key : n.ni, cbox(n.x, n.y, n.r + 1)]);
+    eb = edges.concat(cedges).map(e => [e, ptsBox(e.pts)]);
+    orgLbs.forEach(o => {
+      if (!o.box) return;
+      const b = o.box, w = tw(o.tx2), mid = (b[0] + b[2]) / 2;
+      const lefts = b[0] >= o.nd.x ? [b[0], b[2] - w, mid - w / 2] : b[2] <= o.nd.x ? [b[2] - w, b[0], mid - w / 2] : [mid - w / 2, b[0], b[2] - w];
+      const at2 = y => bestCand(lefts.map(x => [x, y, x + w, y + LH]), x => free(x, null), eb, o.oi);
+      let hit = at2(b[3]);
+      // 이름이 노드 위에 있으면 이름을 한 행 올리고 그 아래에 둘째 행을 표시한다(이름을 늘 첫 행에 둔다)
+      if (!hit && b[3] <= o.nd.y) {
+        const up = [b[0], b[1] - LH, b[2], b[1]];
+        if (free(up, null) && isOwn(up, o.nd)) {
+          const old = b.slice();
+          b.splice(0, 4, ...up);
+          hit = at2(old[1]);
+          if (!hit) b.splice(0, 4, ...old);
+        }
+      }
+      if (!hit) return;
+      placed.push(hit);
+      labels.push({ kind: 'orgb', ni: o.oi, id: o.nd.key, tx: o.tx2, box: hit });
     });
     const withTitle = dots.length <= MK_TITLE_N;
     dots.forEach(nd => {
@@ -8979,7 +9154,7 @@
       const vars = (withTitle && title ? MK_TITLE_LEN.map(k => `${date} ${title.length > k ? title.slice(0, k).trim() + '…' : title}`) : []).concat([date]);
       for (let i = 0; i < vars.length; i++) {
         if (i && vars[i] === vars[i - 1]) continue;
-        const tx = vars[i], w = textW(tx);
+        const tx = vars[i], w = tw(tx);
         const b = bestCand(labelCands(nd.x, nd.y, nd.r, w, LH, nd.nx, nd.ny), x => free(x, nd.ni), eb, nd.ni);
         if (!b || (i < vars.length - 1 && lineHits(b, eb, nd.ni))) continue;
         placed.push(b);
@@ -8987,7 +9162,7 @@
         break;
       }
     });
-    return { kind: 'mk', W, H, Hs: H, scroll: false, nodes, edges, cedges, labels, orgs: d.orgs, news: dots.map(x => x.ni), cats: d.cats, ctr: [cx, cy], rad: [rx, ry], catPos: new Map(d.cats.map(k => [k, [pos.get('c' + k).x, pos.get('c' + k).y]])), ms: performance.now() - t0 };
+    return { kind: 'mk', W, H, Hs: H, scroll: false, nodes, edges, cedges, labels, orgs: d0.orgs, pack: d0.pack, news: dots.map(x => x.ni), cats: d.cats, ctr: [cx, cy], rad: [rx, ry], catPos: new Map(d.cats.map(k => [k, [pos.get('c' + k).x, pos.get('c' + k).y]])), ms: performance.now() - t0 };
   }
 
   function mkNewsTip(g, ni) {
@@ -9013,6 +9188,11 @@
         parts.push(`<g class="gr-v gr-mk-c" transform="translate(${f1(nd.x)} ${f1(nd.y)})" tabindex="-1" role="button" aria-label="${esc(App.label(nd.cat))}" data-gr-fk="mkc:${esc(nd.cat)}" data-gr-mkc="${esc(nd.cat)}" data-gr-id="${esc(nd.key)}" data-gr-kind="동향 분류" data-gr-r="${nd.r}" data-gr-count="${nd.cnt}" data-aim="circle" data-tip-title="${esc(t('grMkCatTipTpl', { cat: App.label(nd.cat), n: fmt(nd.cnt) }))}" data-tip-sub="${esc(t('grMkCatNode'))}"><g class="gr-v-in" style="${pullTo(nd, mcx, mcy, 0.62)}"><rect class="gr-v-c" x="${f1(-s2)}" y="${f1(-s2)}" width="${f1(2 * s2)}" height="${f1(2 * s2)}" transform="rotate(45)"/></g></g>`);
         return;
       }
+      if (nd.kind === 'p') {
+        const names = lay.pack.map(oi => orgLabel(g.N[oi].o)).join(', ');
+        parts.push(`<g class="gr-v gr-mk-o gr-mk-p is-cmp" transform="translate(${f1(nd.x)} ${f1(nd.y)})" tabindex="-1" role="button" aria-label="${esc(MK_PACK_TX.name(nd.cnt))}" data-gr-fk="mkc:${esc(MK_PACK_KEY)}" data-gr-mkc="${esc(MK_PACK_KEY)}" data-gr-id="${esc(nd.key)}" data-gr-kind="회사 그룹" data-gr-r="${nd.r}" data-gr-count="${nd.cnt}" data-aim="circle" data-tip-title="${esc(MK_PACK_TX.name(nd.cnt))}" data-tip-sub="${esc(names)}"><g class="gr-v-in" style="${pullTo(nd, mcx, mcy, 0.24)}"><circle class="gr-v-c" r="${nd.r}"/><circle class="gr-mk-p-in" r="${f1(nd.r * 0.46)}"/></g></g>`);
+        return;
+      }
       const n = g.N[nd.ni];
       if (nd.kind === 'o') {
         const sub = [n.p['기관구분'] ? App.label(n.p['기관구분']) : '', n.p['업권'] ? App.label(n.p['업권']) : '', nd.cmp && n.o !== 'EPOST' ? t('grCmpPeer') : '', t('grNewsCntTpl', { n: fmt(nd.cnt) })].filter(Boolean).join(' / ');
@@ -9028,7 +9208,7 @@
     parts.push('</g><g class="gr-l-labels">');
     lay.labels.forEach(lb => {
       const b = lb.box;
-      const forId = lb.kind === 'cat' ? lb.id : g.N[lb.ni].id;
+      const forId = lb.id || g.N[lb.ni].id;
       const mkcAttr = lb.kind === 'cat' ? ` data-gr-mkc="${esc(lb.id.slice(4))}"` : '';
       parts.push(`<text class="gr-tx gr-mlb${lb.strong ? ' gl-1' : ''}" data-gr-lb="${lb.kind}" data-gr-for="${esc(forId)}"${mkcAttr} data-gr-lbox="${b.map(f1).join(',')}" x="${f1(b[0])}" y="${f1(b[1] + 1 + asc)}">${esc(lb.tx)}</text>`);
     });
@@ -9253,7 +9433,7 @@
     tensor.hover = null;
     const layW = W < 680 ? 780 : W;
     const layH = W < 680 ? 680 : H;
-    const lay = state.preset === 'variant' ? vtLayout(g, state.varIdx, layW, layH) : mkLayout(g, c, layW, layH);
+    const lay = state.preset === 'variant' ? vtLayout(g, state.varIdx, layW, layH) : mkLayout(g, c, layW, layH, W < 680);
     alt.lay = lay;
     host.classList.toggle('is-scroll', !!lay.scroll && W >= 680);
     host.style.height = H + 'px';
@@ -9362,6 +9542,11 @@
       }
     }
     const selId = state.selNode != null && g.N[state.selNode] ? g.N[state.selNode].id : null;
+    const packHas = selId && state.preset === 'news' && alt.lay && (alt.lay.pack || []).includes(state.selNode);
+    if (packHas) {
+      dim = true;
+      svg.querySelectorAll(`[data-gr-id="${CSS.escape('MKC:' + MK_PACK_KEY)}"], [data-gr-for="${CSS.escape('MKC:' + MK_PACK_KEY)}"]`).forEach(x => x.classList.add('is-keep'));
+    }
     const el = selId ? svg.querySelector(`[data-gr-id="${CSS.escape(selId)}"]`) : null;
     if (el) {
       el.classList.add('is-sel', 'is-keep');
@@ -9590,6 +9775,7 @@
         ours && row('<g class="gr-mk-o is-ours is-cmp" transform="translate(11 9)"><circle class="gr-v-c" r="6.5"/></g>', t('grLgOursOrg')),
         on('cmp') && row('<g class="gr-mk-o is-cmp" transform="translate(11 9)"><circle class="gr-v-c" r="6.5"/></g>', t('grLgCmpOrg')),
         on('other') && row('<g class="gr-mk-o" transform="translate(11 9)"><circle class="gr-v-c" r="6.5"/></g>', t('grLgOtherOrg')),
+        on('pack') && row('<g class="gr-mk-o gr-mk-p is-cmp" transform="translate(11 9)"><circle class="gr-v-c" r="6.5"/><circle class="gr-mk-p-in" r="2.4"/></g>', MK_PACK_KEY),
         on('cat') && row('<g class="gr-mk-c" transform="translate(11 9)"><rect class="gr-v-c" x="-5" y="-5" width="10" height="10" transform="rotate(45)"/></g>', t('grMkCatNode')),
         on('passed') && row('<g class="gr-mk-n" transform="translate(11 9)"><circle class="gr-v-c" r="5"/></g>', g.kindLabels[NK['시장 동향']]),
         on('below') && row('<g class="gr-mk-n is-below" transform="translate(11 9)"><circle class="gr-v-c" r="5"/></g>', App.label('below')),
@@ -9640,8 +9826,9 @@
 
   function mkNarrowHTML(g, c) {
     const d = mkData(g, c);
+    const packHTML = d.pack.length ? `<div class="gr-nl-step"><div class="gr-nl-hd"><span>${esc(MK_PACK_TX.name(d.pack.length))}</span></div><p class="note">${esc(d.pack.map(oi => orgLabel(g.N[oi].o)).join(', '))}</p></div>` : '';
     return d.orgs.map(oi => { const list = d.byOrg.get(oi) || []; return `<div class="gr-nl-step"><div class="gr-nl-hd"><span>${esc(orgLabel(g.N[oi].o))}</span><span>${esc(t('grNewsCntTpl', { n: fmt(list.length) }))}</span></div>
-      <div class="gr-nl-items">${list.map(([ni]) => { const p = g.N[ni].p; return `<button type="button" class="gr-nl-it${state.selNode === ni ? ' is-sel' : ''}" data-gr-node="${esc(g.N[ni].id)}" data-gr-idx="${ni}">${esc([p['발표일자'], p['분류유형'] ? App.label(p['분류유형']) : ''].filter(Boolean).join(', '))} ${esc(String(p['핵심요약'] || g.N[ni].l))}</button>`; }).join('')}</div></div>`; }).join('');
+      <div class="gr-nl-items">${list.map(([ni]) => { const p = g.N[ni].p; return `<button type="button" class="gr-nl-it${state.selNode === ni ? ' is-sel' : ''}" data-gr-node="${esc(g.N[ni].id)}" data-gr-idx="${ni}">${esc([p['발표일자'], p['분류유형'] ? App.label(p['분류유형']) : ''].filter(Boolean).join(', '))} ${esc(String(p['핵심요약'] || g.N[ni].l))}</button>`; }).join('')}</div></div>`; }).join('') + packHTML;
   }
 
   function altCopy(g) {
```

## 부록 B. 점검 스크립트 `check68.py`

`out/check68.py`로 저장합니다(커밋하지 않습니다).

```python
"""지시서 68 점검: 관계 그래프의 시장 동향 보기(회사 모으기, 회사 이름)와 담보별 연결 보기(회사 이름표와 아이콘의 대응)를 본다.

구현 방법이 아니라 화면에 그려진 결과를 본다. 회사 수, 비교 상대, 시장 동향 건수는 빌드에 내장된 자료(graph-data, App.S)에서 읽어
계산하므로 자료가 바뀌거나 회사 수가 달라져도 그대로 쓴다. Playwright(Chromium)만 필요하고, 외부 요청 없이 로컬 HTML 을 file:// 로 연다.
out/ 에 저장하고 저장소 루트에서 실행한다.

쓰기:
  python out/check68.py --html out/before20/console4.html --before                                  # 고치기 전 빌드
  python out/check68.py --html out/after20/console4.html --base out/before20/console4.html          # 고친 빌드

  --html <HTML>   점검할 빌드
  --before        --html 이 고치기 전 빌드라는 표시. 고치기 전에 실패하는 것이 정상인 항목을 "FAIL(고치기 전 정상)"로 적고,
                  A2 가 실패하고 나머지 항목(A5, C, D, E)에 실패가 없으면 종료 코드 0 이다
  --base <HTML>   같은 자료로 만든 고치기 전 빌드. 주면 D(범위 밖 화면이 그대로인지)를 비교한다. 없으면 D 는 건너뛴다
  --sizes <목록>  해상도를 줄인다(쉼표로 구분, 끝의 t 는 터치. 예: 1366x768,1280x600). 작업 중의 빠른 확인용
  --step <N>      담보별 연결에서 기준 종형을 N 개 걸러 하나씩만 본다(기본 1, 전부)
  --jobs <N>      동시에 여는 브라우저 화면 수(기본 6)
  --out <JSON>    항목별 실패 내용을 모두 저장한다
  --shots <폴더>  시장 동향(이번 주차, 전체)과 담보별 연결 화면을 PNG 로 저장한다

항목(한 행에 하나, PASS 또는 FAIL 과 측정값. 마지막 행이 "실패 N" 이고 실패가 있으면 종료 코드 1)
  A  시장 동향 보기. 해상도마다 필터 셋(이번 주차, 전체 주차, 전체)을 보고, 두 해상도에서는 비교 타사 범위(생명보험사, 손해보험사)도 바꾼다
    A1 배치한 회사 노드, 회사 그룹 노드, 동향 분류 노드에 이름이 모두 있다
    A2 표시할 동향이 없는 비교 타사가 둘 이상이면 회사 그룹 노드 하나로만 나오고(회사별 노드 없음), 그룹 이름에 회사 수가 있다.
       하나면 그룹이 없다. 우체국은 동향이 없어도 따로 있다
    A3 이름과 설명, 날짜 글이 서로 겹치지 않고 다른 노드를 가리지 않으며, 노드끼리도 겹치지 않고, 화면 밖으로 나가지 않는다. 이름은 자기 노드에 가장 가깝다
    A4 회사 그룹을 클릭하거나 Enter 를 누르면 상세 패널에 모은 회사 이름이 빠짐없이 나오고, 회사를 고르면 그 회사의 상세가 열리며,
       필터를 바꾸면 목록이 다시 계산되고, 다시 클릭하면 선택이 풀린다
    A5 그려진 시장 동향과 회사, 분류를 잇는 선이 자료와 같다(동향이 빠지거나 다른 회사에 붙지 않는다)
  B  담보별 연결 보기. 폭 1000px 이상 화면 구성에서 담보 배치 셋(보유 그룹별, 대분류 분포, 생손보 비교)을 본다
    B1 비교 상대 회사와 우체국의 이름표가 하나씩 모두 있다
    B2 이름표와 아이콘이 하나씩 대응한다: 이름표에 가장 가까운 아이콘이 자기 아이콘이고, 떨어진 거리가 24px 이하이거나 지시선이 있고,
       같은 줄에서 이름표의 왼쪽부터의 순서가 아이콘의 순서와 같다
    B3 회사 이름표가 다른 이름표나 아이콘, 담보 점, 허브와 겹치지 않고 화면 안에 있다. 회사 아이콘끼리도 겹치지 않는다
    B4 두 해상도에서 시점(정면 평면, 측면 계층, 초기 시점)과 집중 보기(L1 기관, L2 담보, L3 계보), 비교 타사 범위(생명보험사, 손해보험사,
       회사 직접 선택)를 바꾸거나 담보를 선택해도 B1~B3 이 맞다
       (확대하는 집중 보기에서는 순서를 보지 않고, 화면 밖으로 나간 회사는 가장자리의 방향 표시가 있으면 된다)
  C  화면 제약: 세 보기에서 잘린 패널, 가로 넘침이 없고, 페이지 스크롤 여부가 화면 높이 규칙(폭 1280~1599px 는 720px 미만,
     1600px 이상은 760px 미만이거나 터치이면 스크롤)과 같다. 회사 그룹을 고른 상태도 본다
  D  범위 밖 화면이 고치기 전과 같다(--base)
    D1 다른 다섯 화면(전체 요약, 고객군과 시장, 인수기준 비교, 담보 비교, 영업 인사이트)의 글
    D2 종형 구성 보기의 그림(노드, 선, 이름의 위치까지)
    D3 담보별 연결의 담보 목록과 보유 구분, 필터 건수, 세 보기의 요약 복사 글
    D4 생손보 비교 배치에서 이름이 빠진 보장 대분류 머리의 수가 늘지 않았다
  E  콘솔 오류와 외부 요청이 없다
"""
import argparse
import asyncio
import itertools
import json
import math
import sys
import time
from pathlib import Path

from playwright.async_api import async_playwright

SIZES = ['1920x1080', '1600x900', '1366x768', '1280x800', '1280x720', '1280x600', '1366x650', '1280x680t', '1180x820t', '1024x1366t', '380x800t']
SCOPE_SIZES = {'1366x768', '1280x600'}
FILTERS = ['week', 'allweek', 'all']
FNAME = {'week': '이번 주차', 'allweek': '전체 주차', 'all': '전체'}
LAYS = {'venn': '보유 그룹별', 'constellation': '대분류 분포', 'spectrum': '생손보 비교'}
CAMS = {'front': '정면 평면', 'side': '측면 계층', 'reset': '초기 시점'}
ZONES = {'l1': 'L1 기관', 'l2': 'L2 담보', 'l3': 'L3 계보'}
SCOPE_NAME = {'all': '전체', 'life': '생명보험사', 'nonlife': '손해보험사'}
NAMES = {
    'A1': '시장 동향: 회사와 분류 이름 누락 0', 'A2': '시장 동향: 동향 없는 비교 타사 모으기', 'A3': '시장 동향: 글자 겹침 0, 이름과 노드의 대응',
    'A4': '시장 동향: 회사 그룹의 목록과 조작', 'A5': '시장 동향: 동향과 선이 자료와 같음',
    'B1': '담보별 연결: 회사 이름표 누락 0', 'B2': '담보별 연결: 이름표와 아이콘 1:1 대응', 'B3': '담보별 연결: 이름표와 아이콘 겹침 0',
    'B4': '담보별 연결: 시점과 비교 타사 범위를 바꾼 상태', 'C': '잘린 패널, 가로 넘침, 페이지 스크롤',
    'D1': '다른 다섯 화면의 글이 고치기 전과 같음', 'D2': '종형 구성 보기가 고치기 전과 같음', 'D3': '담보별 연결의 담보와 필터 건수, 요약 복사가 고치기 전과 같음',
    'D4': '생손보 비교 배치의 대분류 머리 누락이 늘지 않음', 'E': '콘솔 오류와 외부 요청 0',
}
BEFORE_OK = {'A1', 'A2', 'A3', 'A4', 'B1', 'B2', 'B3', 'B4'}   # 고치기 전 빌드에서 실패가 정상인 항목(B 는 회사가 적으면 통과한다)

INIT_JS = r"""
window.__cap = [];
try {
  Object.defineProperty(navigator, 'clipboard', { configurable: true, value: { writeText: t => { window.__cap.push(String(t)); return Promise.resolve(); } } });
} catch (e) { /* */ }
document.execCommand = function (c) {
  if (c === 'copy') { const a = document.activeElement; window.__cap.push(a && 'value' in a ? String(a.value) : ''); }
  return true;
};
"""

DATA_JS = r"""() => {
  const raw = JSON.parse(document.getElementById('graph-data').textContent);
  const NK = Object.fromEntries(raw.kinds.map((n, i) => [n, i])), EK = Object.fromEntries(raw.ekinds.map((n, i) => [n, i]));
  const prop = (n, k) => (n[4] || {})[raw.keys.indexOf(k)];
  const nodes = raw.nodes, byId = new Map(nodes.map(n => [n[0], n]));
  const orgs = {};
  nodes.filter(n => n[1] === NK['회사']).forEach(n => { orgs[n[0]] = { code: n[3], name: n[2], sector: prop(n, '업권') || '' }; });
  const pub = {}, cat = {}, state = {};
  raw.edges.concat(raw.edges2 || []).forEach(e => { if (e[2] === EK['발표'] && nodes[e[0]][1] === NK['회사']) pub[nodes[e[1]][0]] = nodes[e[0]][0]; });
  nodes.filter(n => n[1] === NK['시장 동향']).forEach(n => { cat[n[0]] = prop(n, '분류유형') || ''; state[n[0]] = prop(n, '선별상태') || ''; });
  const all = Object.keys(cat), week = ((App.S['시장소식'] || {})['소식'] || []).map(x => x['동향ID']);
  const bases = App.S['기준종형'].map(b => b['종형ID']);
  const peers = {};
  bases.forEach(b => { peers[b] = (raw.summary['맞붙는종형'][b] || []).map(id => byId.get(id)[3]); });
  return { orgs, pub, cat, bases, peers, asOf: raw.snapshotAt || App.S['자료시각'] || '', nOrg: App.D.orgs.length,
    baseName: Object.fromEntries(App.S['기준종형'].map(b => [b['종형ID'], b['표시이름'] || b['이름'] || b['종형ID']])),
    news: { week, allweek: all.filter(i => state[i] === 'passed'), all } };
}"""

ALT_JS = r"""() => {
  const svg = document.querySelector('#gr-mk-svg');
  if (!svg) return null;
  const nodes = [...svg.querySelectorAll('.gr-l-nodes > .gr-v')].map(el => {
    const m = /translate\(([-\d.]+)[ ,]+([-\d.]+)\)/.exec(el.getAttribute('transform') || '') || [0, 0, 0];
    return { id: el.dataset.grId, kind: el.dataset.grKind, x: +m[1], y: +m[2], r: +el.dataset.grR, count: +(el.dataset.grCount || 0) };
  });
  const edges = [...svg.querySelectorAll('.gr-l-edges .gr-e')].map(el => [el.dataset.grEkind === '발표' ? 'pub' : 'cat', el.dataset.grS, el.dataset.grT]);
  const labels = [...svg.querySelectorAll('.gr-l-labels [data-gr-lbox]')].map(el => {
    const b = el.getBBox();
    return { type: el.dataset.grLb, for: el.dataset.grFor, text: el.textContent, box: el.dataset.grLbox.split(',').map(Number), bx: [b.x, b.x + b.width], fs: parseFloat(getComputedStyle(el).fontSize) };
  });
  const vb = svg.viewBox.baseVal;
  return { W: +svg.dataset.grW, H: +svg.dataset.grH, scale: svg.getBoundingClientRect().width / vb.width, nodes, edges, labels };
}"""

COVER_JS = r"""() => {
  const cv = document.getElementById('gr-tensor-canvas'), d = App.graphDebugState();
  if (!cv || !d || !d.ready) return null;
  return { W: d.W, H: d.H, mode: d.layoutMode, narrow: d.narrowOverview, l1: d.l1, l3: d.l3.map(n => ({ id: n.id, sx: n.sx, sy: n.sy, sr: n.sr })),
    l2: d.l2.map(n => ({ id: n.id, sx: n.sx, sy: n.sy, sr: n.sr, dom: n.dom, keep: n.keep, cls: n.cls, group: n.group })), labels: d.labels, wp: d.waypoints.map(w => w.for),
    flt: d.flt.map(f => [f.id, f.n]) };
}"""

VIEW_JS = r"""() => {
  const de = document.documentElement, clipped = [];
  for (const el of document.querySelectorAll('body *')) {
    const s = getComputedStyle(el);
    if (s.display === 'none' || s.visibility === 'hidden' || el.closest('#print-root,.bg')) continue;
    if ((s.overflowY === 'hidden' || s.overflowY === 'clip') && el.clientHeight > 60
        && el.getBoundingClientRect().width >= 40 && el.scrollHeight - el.clientHeight > 6)
      clipped.push((el.id || String(el.className.baseVal ?? el.className).split(' ')[0]) + ' ' + el.clientHeight + '<' + el.scrollHeight);
  }
  return { clipped, hOver: Math.max(0, de.scrollWidth - innerWidth),
    pageScroll: getComputedStyle(de).overflowY !== 'hidden' || getComputedStyle(document.body).overflowY !== 'hidden' };
}"""

READY_JS = """() => { const bl = document.getElementById('boot-loader');
  const done = !bl || bl.hidden || getComputedStyle(bl).pointerEvents === 'none' || getComputedStyle(bl).display === 'none';
  return !!(done && window.App && App.S && App.state && App.graphDebugState); }"""
TENSOR_JS = "() => { const d = App.graphDebugState(); return !!(d && d.ready && !d.morphing && !d.camTweening); }"


def ov(a, b, tol=0.5):
    return a[0] < b[2] - tol and b[0] < a[2] - tol and a[1] < b[3] - tol and b[1] < a[3] - tol


def gap(b, x, y, r):
    """이름표 상자와 원(노드) 사이의 거리. 겹치면 음수."""
    return math.hypot(max(b[0] - x, 0, x - b[2]), max(b[1] - y, 0, y - b[3])) - r


class Page:
    def __init__(self, br, html, sz, log):
        self.br, self.html, self.sz, self.log = br, html, sz, log
        self.touch = sz.endswith('t')
        self.w, self.h = map(int, sz.rstrip('t').split('x'))

    async def __aenter__(self):
        self.ctx = await self.br.new_context(viewport={'width': self.w, 'height': self.h}, has_touch=self.touch, is_mobile=self.touch)
        await self.ctx.add_init_script(INIT_JS)
        pg = self.pg = await self.ctx.new_page()
        pg.on('pageerror', lambda e: self.log.append(f'{self.sz} pageerror {str(e)[:160]}'))
        pg.on('console', lambda m: self.log.append(f'{self.sz} console {m.text[:160]}') if m.type == 'error' else None)
        pg.on('request', lambda r: self.log.append(f'{self.sz} 외부 요청 {r.url[:120]}') if r.url.split(':', 1)[0] not in ('file', 'data', 'blob', 'about') else None)
        await pg.goto(Path(self.html).resolve().as_uri() + '#t=graph')
        await pg.wait_for_function(READY_JS, timeout=60000)
        await pg.evaluate("() => { App.set({ motion: 'off' }); if (App.state.tab !== 'graph') App.go('graph'); }")
        await self.tensor()
        return self

    async def __aexit__(self, *a):
        await self.ctx.close()

    async def ev(self, js, arg=None):
        return await self.pg.evaluate(js, arg)

    async def tensor(self):
        await self.pg.wait_for_function(TENSOR_JS, timeout=30000)
        await self.pg.wait_for_timeout(60)

    async def click(self, q):
        return await self.ev("(q) => { const e = document.querySelector(q); if (!e || e.getAttribute('aria-disabled') === 'true') return false; e.dispatchEvent(new MouseEvent('click', { bubbles: true, cancelable: true })); return true; }", q)

    async def preset(self, name):
        await self.click(f'[data-gr-preset="{name}"]')
        if name == 'cover':
            await self.tensor()
        else:
            q = '#gr-mk-svg' if name == 'news' else '#gr-vt-svg'
            await self.pg.wait_for_function("(q) => !!document.querySelector(q)", arg=q, timeout=20000)
            await self.pg.wait_for_timeout(120)

    async def news_filter(self, f):
        await self.click(f'[data-gr-nf="{f}"]')
        await self.pg.wait_for_timeout(150)

    async def cond(self, base, scope='all'):
        await self.ev("([b, s]) => App.set({ base: b, peerScope: s })", [base, scope])
        await self.pg.wait_for_timeout(60)

    async def panel(self):
        return await self.ev("() => { const p = document.getElementById('z-right'); return { on: !!p && p.classList.contains('is-picked'), text: p ? p.innerText.replace(/\\s+/g, ' ').trim() : '' }; }")


class Checks:
    def __init__(self):
        self.bad = {k: [] for k in NAMES}
        self.n = {k: 0 for k in NAMES}
        self.note = {k: '' for k in NAMES}
        self.skip = set()

    def add(self, key, where, probs):
        self.n[key] += 1
        self.bad[key] += [f'{where}: {p}' for p in probs]


# ---------- A 시장 동향 ----------
def expect_news(D, base, scope, f):
    want = {'life': '생명보험', 'nonlife': '손해보험'}.get(scope)
    byc = {o['code']: (i, o) for i, o in D['orgs'].items()}
    cmp_ids = []
    for c in D['peers'][base]:
        i, o = byc[c]
        if i not in cmp_ids and (not want or o['sector'] == want):
            cmp_ids.append(i)
    news = [n for n in D['news'][f] if n in D['pub']]
    have = {D['pub'][n] for n in news}
    ours = next(i for i, o in D['orgs'].items() if o['code'] == 'EPOST')
    none = [i for i in cmp_ids if i not in have]
    return {'news': news, 'have': have, 'ours': ours, 'none': none, 'solo': have | {ours} | (set(none) if len(none) < 2 else set())}


def check_news(C, D, E, sc, where):
    orgs = [n for n in sc['nodes'] if n['kind'] == '회사']
    packs = [n for n in sc['nodes'] if n['kind'] == '회사 그룹']
    cats = [n for n in sc['nodes'] if n['kind'] == '동향 분류']
    big = orgs + packs + cats
    name = lambda i: (D['orgs'].get(i) or {}).get('name') or i
    lb = {}
    for x in sc['labels']:
        if x['type'] in ('org', 'cat'):
            lb.setdefault(x['for'], x)
    miss = [name(n['id']) for n in big if n['id'] not in lb]
    C.add('A1', where, [f'이름 없는 노드 {len(miss)}개({", ".join(miss[:5])})'] if miss else [])
    p = []
    got = {n['id'] for n in orgs}
    if len(E['none']) >= 2:
        solo = [name(i) for i in E['none'] if i in got]
        if solo:
            p.append(f'동향 없는 비교 타사 {len(solo)}곳이 회사별 노드로 나옴')
        if len(packs) != 1:
            p.append(f'회사 그룹 노드 {len(packs)}개(기대 1개, 회사 {len(E["none"])}곳)')
        elif packs[0]['count'] != len(E['none']) or str(len(E['none'])) not in (lb.get(packs[0]['id']) or {}).get('text', ''):
            p.append(f'그룹의 회사 수 {packs[0]["count"]}, 이름 "{(lb.get(packs[0]["id"]) or {}).get("text", "")}"(기대 {len(E["none"])}곳)')
    elif packs:
        p.append(f'동향 없는 비교 타사가 {len(E["none"])}곳인데 회사 그룹이 있음')
    lost = [name(i) for i in E['solo'] - got]
    if lost:
        p.append(f'따로 있어야 할 회사 노드 없음({", ".join(lost[:4])})')
    C.add('A2', where, p)
    p = []
    L, N = sc['labels'], sc['nodes']
    k = sum(1 for a, b in itertools.combinations(L, 2) if ov(a['box'], b['box']))
    if k:
        p.append(f'글자 겹침 {k}건')
    k = sum(1 for a in L for n in N if n['id'] != a['for'] and gap(a['box'], n['x'], n['y'], n['r']) < -0.5)
    if k:
        p.append(f'글자가 다른 노드를 가림 {k}건')
    k = sum(1 for a in L if a['box'][0] < 0 or a['box'][1] < 0 or a['box'][2] > sc['W'] or a['box'][3] > sc['H'] 
            or (sc['scale'] > 0.6 and (a['bx'][1] > a['box'][2] + 1.5 or a['bx'][0] < a['box'][0] - 1.5)))   # 휴대폰 폭처럼 절반 아래로 줄여 그리면 글자 폭의 반올림 오차가 커서 보지 않는다
    if k:
        p.append(f'화면이나 자리 밖으로 나간 글자 {k}건')
    k = sum(1 for a, b in itertools.combinations(N, 2) if math.hypot(a['x'] - b['x'], a['y'] - b['y']) < a['r'] + b['r'] - 0.5)
    if k:
        p.append(f'노드끼리 겹침 {k}건')
    k = [x['text'] for i, x in lb.items() for me in [next((n for n in big if n['id'] == i), None)] if me and any(
        gap(x['box'], n['x'], n['y'], n['r']) <= gap(x['box'], me['x'], me['y'], me['r']) for n in big if n is not me)]
    if k:
        p.append(f'다른 노드에 더 가까운 이름 {len(k)}개({", ".join(k[:3])})')
    k = [x['text'] for x in L if x['fs'] < 13]
    if k:
        p.append(f'13px 보다 작은 글자 {len(k)}개')
    C.add('A3', where, p)
    p = []
    dots = {n['id'] for n in N if n['kind'] == '시장 동향'}
    if dots != set(E['news']):
        p.append(f'시장 동향 {len(dots)}건(자료 {len(E["news"])}건)')
    want = sorted([('pub', D['pub'][i], i) for i in E['news']] + [('cat', i, 'MKC:' + D['cat'][i]) for i in E['news']])
    if sorted(map(tuple, sc['edges'])) != want:
        p.append(f'선 {len(sc["edges"])}개가 자료({len(want)}개)와 다름')
    C.add('A5', where, p)
    return packs


async def run_news(C, D, br, args, sz, log):
    async with Page(br, args.html, sz, log) as p:
        rich = max(D['bases'], key=lambda b: len(set(D['peers'][b])))
        poor = min(D['bases'], key=lambda b: len(set(D['peers'][b])))
        combos = [(rich, 'all')] + ([(rich, 'life'), (rich, 'nonlife'), (poor, 'all')] if sz in SCOPE_SIZES else [])
        await p.preset('news')
        for base, scope in combos:
            await p.cond(base, scope)
            await p.preset('news')
            for f in FILTERS:
                await p.news_filter(f)
                sc = await p.ev(ALT_JS)
                E = expect_news(D, base, scope, f)
                where = f'{sz} {SCOPE_NAME[scope]} {len(set(D["peers"][base]))}개사 {FNAME[f]}'
                if not sc:
                    C.add('A1', where, ['시장 동향 보기가 그려지지 않음'])
                    continue
                packs = check_news(C, D, E, sc, where)
                if args.shots and scope == 'all' and base == rich and f != 'allweek':
                    await p.pg.screenshot(path=str(Path(args.shots) / f'news_{f}_{sz}.png'))
                if scope == 'all' and base == rich and len(E['none']) >= 2:
                    await check_pack(C, D, E, p, packs, where, f)
        await p.cond(rich, 'all')


async def check_pack(C, D, E, p, packs, where, f):
    short = await p.ev("(cs) => Object.fromEntries(cs.map(c => [c, App.txt.orgShort(c)]))", [o['code'] for o in D['orgs'].values()])
    label = lambda i: [D['orgs'][i]['name'], short.get(D['orgs'][i]['code']) or '']
    bad = []
    if not packs:
        C.add('A4', where, ['회사 그룹 노드가 없어 목록을 볼 수 없음'])
        return
    q = f'#gr-mk-svg .gr-v[data-gr-id="{packs[0]["id"]}"]'
    await p.click(q)
    await p.pg.wait_for_timeout(200)
    r = await p.panel()
    lack = [label(i)[0] for i in E['none'] if not any(x and x in r['text'] for x in label(i))]
    if not r['on'] or lack:
        bad.append(f'클릭한 뒤 상세 패널에 없는 회사 {len(lack) if r["on"] else len(E["none"])}곳({", ".join(lack[:4])})')
    v = await p.ev(VIEW_JS)
    if not await p.ev("() => App.isSheetMode()"):   # 세로 화면은 상세 패널이 접힌 시트라 본문이 원래 가려진다
        C.add('C', where + ' 회사 그룹 선택', ([f'잘린 패널 {v["clipped"]}'] if v['clipped'] else []) + ([f'가로 넘침 {v["hOver"]}px'] if v['hOver'] else []))
    if f == 'week':
        await p.news_filter('all')
        r2 = await p.panel()
        E2 = expect_news(D, max(D['bases'], key=lambda b: len(set(D['peers'][b]))), 'all', 'all')
        gone = [i for i in E['none'] if i not in E2['none']]
        stay = [label(i)[0] for i in gone if D['orgs'][i]['name'] in r2['text'] or (label(i)[1] and label(i)[1] in r2['text'])]
        if len(E2['none']) >= 2 and stay:
            bad.append(f'필터를 바꾼 뒤에도 목록에 남은 회사 {len(stay)}곳({", ".join(stay[:4])})')
        await p.news_filter('week')
    await p.click(q)
    await p.pg.wait_for_timeout(200)
    if await p.ev("() => App.state.sel.graph != null"):
        bad.append('다시 클릭해도 선택이 풀리지 않음')
        await p.ev("() => App.unselect({ restoreFocus: false, animate: false })")
    await p.ev("(q) => { const e = document.querySelector(q); e.focus({ preventScroll: true }); e.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', bubbles: true, cancelable: true })); }", q)
    await p.pg.wait_for_timeout(200)
    r = await p.panel()
    first = label(E['none'][0])
    if not r['on'] or not any(x and x in r['text'] for x in first):
        bad.append('Enter 로 목록이 열리지 않음')
    else:
        hit = await p.ev("(ns) => { const b = [...document.querySelectorAll('#z-right button')].find(x => ns.includes(x.textContent.trim())); if (!b) return false; b.click(); return true; }", [x for x in first if x])
        await p.pg.wait_for_timeout(250)
        sel = await p.ev("() => App.state.sel.graph")
        if not hit or not sel or not str(sel).endswith(E['none'][0]):
            bad.append(f'목록의 회사({first[0]})를 클릭해도 그 회사의 상세가 열리지 않음')
    await p.ev("() => App.unselect({ restoreFocus: false, animate: false })")
    await p.preset('news')
    await p.news_filter(f)
    C.add('A4', where, bad)


# ---------- B 담보별 연결 ----------
def check_cover(sc, in_order=True):
    """이름표 누락, 대응, 겹침을 (누락, 대응, 겹침) 세 목록으로 돌려준다. in_order 가 거짓이면 이름표 순서는 보지 않는다."""
    W, H = sc['W'], sc['H']
    L1 = sc['l1']
    on = [n for n in L1 if 0 <= n['sx'] <= W and 0 <= n['sy'] <= H]
    lbs = {}
    for x in sc['labels']:
        if x['type'] == 'l1':
            lbs.setdefault(x['for'], []).append(x)
    miss = [n['org'] for n in on if len(lbs.get(n['id'], [])) != 1]
    miss += [n['org'] + '(화면 밖, 방향 표시 없음)' for n in L1 if n not in on and n['id'] not in sc['wp']]
    b1 = [f'이름표 없는 회사 {len(miss)}곳({", ".join(miss[:5])})'] if miss else []
    far, other, order = [], [], []
    for n in on:
        for x in lbs.get(n['id'], [])[:1]:
            g = gap(x['box'], n['sx'], n['sy'], n['sr'])
            if g > 24 and not x.get('leader'):
                far.append(n['org'])
            if any(gap(x['box'], o['sx'], o['sy'], o['sr']) <= g for o in L1 if o is not n):
                other.append(n['org'])
    for up in (True, False) if in_order else ():
        row = sorted([n for n in on if n['slot'] > 0 and (n['y3'] < 0) == up and n['id'] in lbs], key=lambda n: n['sx'])
        cx = [(lbs[n['id']][0]['box'][0] + lbs[n['id']][0]['box'][2]) / 2 for n in row]
        order += [f'{a["org"]}과 {b["org"]}' for a, b, u, v in zip(row, row[1:], cx, cx[1:]) if v <= u]
    b2 = ([f'24px 넘게 떨어진 이름표 {len(far)}개({", ".join(far[:3])})'] if far else []) + ([f'다른 아이콘에 더 가까운 이름표 {len(other)}개({", ".join(other[:3])})'] if other else []) \
        + ([f'이름표 순서가 아이콘 순서와 다름({", ".join(order[:3])})'] if order else [])
    cir = [(n['id'], n['sx'], n['sy'], n['sr']) for n in L1 + sc['l3'] + [n for n in sc['l2'] if n['keep']]]
    mine = [x for v in lbs.values() for x in v]
    k1 = sum(1 for a in mine for b in sc['labels'] if a is not b and ov(a['box'], b['box']))
    k2 = sum(1 for a in mine for (i, x, y, r) in cir if i != a['for'] and gap(a['box'], x, y, r) < -0.5)
    k3 = sum(1 for a in mine if a['box'][0] < -0.5 or a['box'][1] < -0.5 or a['box'][2] > W + 0.5 or a['box'][3] > H + 0.5)
    k4 = sum(1 for a, b in itertools.combinations(L1, 2) if math.hypot(a['sx'] - b['sx'], a['sy'] - b['sy']) < a['sr'] + b['sr'] - 1)
    k5 = sum(1 for a in L1 for b in sc['l3'] if math.hypot(a['sx'] - b['sx'], a['sy'] - b['sy']) < a['sr'] + b['sr'] - 1)
    b3 = [f'{t} {k}건' for t, k in (('이름표끼리 겹침', k1), ('이름표가 노드를 가림', k2), ('화면 밖 이름표', k3), ('회사 아이콘끼리 겹침', k4), ('회사 아이콘과 대분류 허브 겹침', k5)) if k]
    return b1, b2, b3


def heads_missing(sc):
    have = {x['for'].split(':', 1)[1] for x in sc['labels'] if x['type'] == 'rowHead' and str(x.get('for', '')).startswith('DOMHEAD:')}
    return len({n['dom'] for n in sc['l2'] if n['keep']} - have)


async def run_cover(C, D, br, args, sz, lay, log, heads, html=None, only_heads=False):
    async with Page(br, html or args.html, sz, log) as p:
        name = LAYS[lay]
        bases = D['bases'][::args.step if lay == 'constellation' else max(args.step, 4)]
        await p.cond(bases[0])
        await p.click(f'[data-gr-lay="{lay}"]')
        await p.tensor()
        for b in bases:
            await p.cond(b)
            await p.tensor()
            sc = await p.ev(COVER_JS)
            if lay == 'spectrum':
                heads[(sz, b)] = heads_missing(sc)
            if only_heads:
                continue
            where = f'{sz} {name} {D["baseName"][b]}'
            for k, v in zip(('B1', 'B2', 'B3'), check_cover(sc)):
                C.add(k, where, v)
        if only_heads:
            return
        if args.shots:
            await p.cond(max(D['bases'], key=lambda b: len(set(D['peers'][b]))))
            await p.tensor()
            await p.pg.screenshot(path=str(Path(args.shots) / f'cover_{lay}_{sz}.png'))
        if sz not in SCOPE_SIZES:
            return
        rich = max(D['bases'], key=lambda b: len(set(D['peers'][b])))
        for scope in ('life', 'nonlife'):
            await p.cond(rich, scope)
            await p.tensor()
            C.add('B4', f'{sz} {name} {SCOPE_NAME[scope]}', sum(check_cover(await p.ev(COVER_JS)), []))
        codes = list(dict.fromkeys(D['peers'][rich]))
        for part in (0.35, 0.6, 0.8):
            k = round(len(codes) * part)
            if k < 2:
                continue
            await p.ev("([b, c]) => App.set({ base: b, peerScope: 'custom', peerPick: c })", [rich, codes[:k]])
            await p.tensor()
            sc = await p.ev(COVER_JS)
            C.add('B4', f'{sz} {name} 회사 직접 선택 {k}개사', sum(check_cover(sc), [] if len(sc['l1']) == k + 1 else [f'회사 노드 {len(sc["l1"]) - 1}개']))
        await p.cond(rich, 'all')
        await p.ev("""() => { const d = App.graphDebugState(), s = d.l2.slice().sort((a, b) => b.kp - a.kp || (a.id < b.id ? -1 : 1))[0]; App.select('n:' + s.id, { animate: false, focus: false }); }""")
        await p.tensor()
        C.add('B4', f'{sz} {name} 담보 선택', sum(check_cover(await p.ev(COVER_JS)), []))
        await p.ev("() => App.unselect({ restoreFocus: false, animate: false })")
        await p.tensor()
        for cam in CAMS:
            if await p.click(f'[data-gr-cam="{cam}"]'):
                await p.tensor()
                C.add('B4', f'{sz} {name} {CAMS[cam]}', sum(check_cover(await p.ev(COVER_JS)), []))
        for zone in ZONES:
            await p.click('[data-gr-cam="reset"]')
            await p.tensor()
            if await p.click(f'[data-gr-focus-zone="{zone}"]'):
                await p.tensor()
                C.add('B4', f'{sz} {name} {ZONES[zone]} 집중 보기', sum(check_cover(await p.ev(COVER_JS), False), []))


# ---------- C 화면 제약 ----------
async def run_view(C, br, args, sz, log):
    async with Page(br, args.html, sz, log) as p:
        want = p.touch or p.w < 1280 or p.h < (760 if p.w >= 1600 else 720)
        for pr, nm in (('cover', '담보별 연결'), ('variant', '종형 구성'), ('news', '시장 동향')):
            await p.preset(pr)
            await p.pg.wait_for_timeout(150)
            v = await p.ev(VIEW_JS)
            bad = ([f'잘린 패널 {v["clipped"]}'] if v['clipped'] else []) + ([f'가로 넘침 {v["hOver"]}px'] if v['hOver'] else [])
            if v['pageScroll'] is not want:
                bad.append(f'페이지 스크롤 {v["pageScroll"]}(기대 {want})')
            C.add('C', f'{sz} {nm}', bad)


# ---------- D 범위 밖 화면 ----------
async def collect(br, html, bases, log):
    out = {'D1': {}, 'D2': {}, 'D3': {}}
    async with Page(br, html, '1920x1080', log) as p:
        for b in bases:
            await p.cond(b)
            for tab in ('brief', 'market', 'gate', 'cover', 'insight'):
                await p.ev("(t) => App.set({ tab: t })", tab)
                await p.pg.wait_for_timeout(500 if tab == 'cover' else 300)
                out['D1'][f'{b} {tab}'] = await p.ev("() => ['#top-head', '#rtabs-wrap', '#home-panel', '#board'].map(q => { const e = document.querySelector(q); return e && !e.hidden ? e.innerText.replace(/\\s+/g, ' ').trim() : ''; }).join(' | ')")
            await p.ev("() => App.set({ tab: 'graph' })")
            await p.pg.wait_for_timeout(300)
            await p.preset('cover')
            sc = await p.ev(COVER_JS)
            out['D3'][f'{b} 담보'] = [[n['id'], n['dom'], n['cls'], n['group']] for n in sc['l2']]
            out['D3'][f'{b} 필터'] = sc['flt']
            for pr in ('cover', 'variant', 'news'):
                await p.preset(pr)
                if pr == 'variant':
                    out['D2'][b] = await p.ev("() => document.querySelector('#gr-vt-svg').outerHTML.replace(/ data-gr-ms=\"[^\"]*\"/, '')")
                await p.ev("() => { window.__cap.length = 0; const n = App.t('actCopySum'); const b = [...document.querySelectorAll('#th-act-btns button')].find(x => x.innerText.trim() === n); if (b) b.click(); }")
                await p.pg.wait_for_timeout(150)
                out['D3'][f'{b} {pr} 요약 복사'] = await p.ev("() => window.__cap.slice()")
            await p.preset('cover')
    return out


async def main_async(args):
    C, log, heads, heads0, t0 = Checks(), [], {}, {}, time.time()
    sizes = args.sizes.split(',') if args.sizes else SIZES
    if args.shots:
        Path(args.shots).mkdir(parents=True, exist_ok=True)
    async with async_playwright() as pw:
        br = await pw.chromium.launch()
        async with Page(br, args.html, '1920x1080', log) as p:
            D = await p.ev(DATA_JS)
        print(f'빌드 {args.html}: 자료 시각 {str(D["asOf"])[:16]}, 화면 회사 {D["nOrg"]}개사, 기준 종형 {len(D["bases"])}개, 비교 상대 '
              f'{min(len(set(v)) for v in D["peers"].values())}~{max(len(set(v)) for v in D["peers"].values())}개사, 시장 동향 이번 주차 {len(D["news"]["week"])}건, 전체 {len(D["news"]["all"])}건')
        sem = asyncio.Semaphore(args.jobs)

        async def lim(co):
            async with sem:
                return await co
        wide = [s for s in sizes if int(s.split('x')[0]) >= 1000]
        jobs = [run_news(C, D, br, args, s, log) for s in sizes] + [run_view(C, br, args, s, log) for s in sizes]
        jobs += [run_cover(C, D, br, args, s, lay, log, heads) for s in wide for lay in LAYS]
        both = []
        if args.base:
            rich = max(D['bases'], key=lambda b: len(set(D['peers'][b])))
            poor = min(D['bases'], key=lambda b: len(set(D['peers'][b])))
            pick = list(dict.fromkeys([rich, D['bases'][len(D['bases']) // 2], poor]))
            both = [collect(br, args.html, pick, log), collect(br, args.base, pick, [])]
            jobs += [run_cover(C, D, br, args, s, 'spectrum', [], heads0, args.base, True) for s in wide]
        res = await asyncio.gather(*[lim(j) for j in both + jobs])
        await br.close()
    if args.base:
        a, b = res[0], res[1]
        for k in ('D1', 'D2', 'D3'):
            for key in b[k]:
                C.add(k, D['baseName'].get(key.split(' ')[0], '') + ' ' + ' '.join(key.split(' ')[1:]), [] if a[k].get(key) == b[k][key] else ['고치기 전과 다름'])
        for s in wide:
            n1, n0 = (sum(v for (z, _), v in h.items() if z == s) for h in (heads, heads0))
            C.note['D4'] += f' {s} {n0}→{n1}'
            C.add('D4', s, [f'이름이 빠진 대분류 머리 {n1}개(고치기 전 {n0}개)'] if n1 > n0 else [])
    else:
        C.skip = {'D1', 'D2', 'D3', 'D4'}
    rich = max(D['bases'], key=lambda b: len(set(D['peers'][b])))
    C.note['A2'] = ' 동향 없는 비교 타사 ' + ', '.join(f'{FNAME[f]} {len(expect_news(D, rich, "all", f)["none"])}곳' for f in FILTERS)
    C.add('E', '모든 단계', log)
    return C, D, time.time() - t0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--html', required=True)
    ap.add_argument('--before', action='store_true')
    ap.add_argument('--base')
    ap.add_argument('--sizes')
    ap.add_argument('--step', type=int, default=1)
    ap.add_argument('--jobs', type=int, default=6)
    ap.add_argument('--out')
    ap.add_argument('--shots')
    args = ap.parse_args()
    C, D, sec = asyncio.run(main_async(args))
    total = 0
    for k, nm in NAMES.items():
        if k in C.skip:
            print(f'SKIP {k} {nm}: --base 가 없어 건너뜀')
            continue
        rank = {z: i for i, z in enumerate(args.sizes.split(',') if args.sizes else SIZES)}
        C.bad[k].sort(key=lambda x: (rank.get(x.split(' ', 1)[0], 99), x))   # 동시에 실행해도 출력 순서가 같게
        states = len({x.split(': ', 1)[0] for x in C.bad[k]}) if k != 'E' else len(C.bad[k])
        total += states
        mark = 'PASS' if not states else 'FAIL(고치기 전 정상)' if args.before and k in BEFORE_OK else 'FAIL'
        print(f'{mark} {k} {nm}: 확인 {C.n[k]}개 상태, 실패 {states}개' + (f' /{C.note[k]}' if C.note[k] else ''))
        for x in C.bad[k][:4]:
            print(f'     {x}')
        if len(C.bad[k]) > 4:
            print(f'     ... 외 {len(C.bad[k]) - 4}건')
    if args.out:
        Path(args.out).write_text(json.dumps({'html': args.html, 'n': C.n, 'bad': C.bad}, ensure_ascii=False, indent=1), encoding='utf-8')
    print(f'걸린 시간 {sec:.0f}초')
    if args.before:
        odd = [k for k in NAMES if k not in C.skip and k not in BEFORE_OK and C.bad[k]]
        print('고치기 전 빌드: ' + ('점검이 문제를 잡음' if C.bad['A2'] else 'A2 가 실패하지 않음(이미 고친 빌드이거나 점검이 문제를 잡지 못함)') + (f', 고치기 전에도 통과해야 할 항목의 실패 {", ".join(odd)}' if odd else ''))
        print(f'실패 {total}')
        return 0 if C.bad['A2'] and not odd else 1
    print(f'실패 {total}')
    return 1 if total else 0


if __name__ == '__main__':
    sys.exit(main())
```
