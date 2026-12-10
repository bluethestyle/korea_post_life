# 요청 59. 원문 확인 표시를 항목별 빨간 표시에서 보기별 안내 문장으로 바꾸기 (Antigravity 개발 에이전트용)

**한 줄 요약**: 분석 화면은 인수기준에서 나온 값에 "사업방법서 원문 확인 필요" 빨간 표시(빨간 삼각형 `.flag`, 빨간 글자 `.flag-t`)를 항목마다 붙입니다. 이 표시는 항목마다 확인해서 붙는 것이 아니라 인수기준에서 나온 값이면 조건 없이 붙고, 자료에는 사람이 원문을 확인했다는 기록이 항목별로 없어 정보를 주지 못합니다. 사용자가 승인한 대로(2026-12-10) 항목마다 붙는 빨간 표시를 모두 없애고, 안내 문장을 보기마다 한 번만 둡니다. 새 브랜치에서 고칩니다.

- 측정은 Claude 쪽 서버에서 Playwright(Chromium)로 했습니다. 측정 스크립트 `check59.py`의 전문은 5-2절에 있습니다.
- Claude 쪽에서 참고 수정안을 만들어 측정했습니다. diff 는 부록 A에 있습니다. 그대로 옮겨도 되고 더 나은 방법을 써도 됩니다.
- 코드 행 번호는 요청 58의 PR 머지(`429d826`) 뒤 `origin/main` 기준입니다. 행이 어긋나면 함수 이름과 코드 문구로 찾습니다.
- 이 문서는 `core.js`, `tab1.js`, `tab2.js`, `tab3.js`, `tab4.src.js`, `tab5.js`를 고칩니다. 다른 요청과 겹치는 파일이 있으면 나중에 머지되는 쪽이 `git merge origin/main` 뒤 재조립과 재빌드를 합니다.

## 사람이 할 일

Antigravity 앱 세션에 이 지시를 넣습니다(시작 조건인 요청 58의 PR 머지는 충족됐습니다).

> `git fetch origin` 뒤 `git switch -c antigravity/source-check-notice origin/main` 으로 브랜치를 만들고 `docs/gemini_requests/59_시안4_원문확인표시_보기별안내로_변경_Antigravity.md` 를 읽어 0절의 시작 조건을 확인한 다음 2절을 고치고 `main` 으로 가는 PR 을 연다. 확인은 재조립(`gen_cover.py --assemble`), 재빌드, 기본 범위 빌드의 `check59.py` 1920x1080 과 1280x600, 용어 검사(`terms_check.py --built`), 끝내는 기준 4의 `git diff` 와 `git grep` 확인, 커밋 뒤 재조립과 재빌드의 `git status` 까지만 하고 넓힌 범위 빌드, 터치 조건, `shoot.py` 9개 해상도 점검, 다른 탭의 화면 상태 비교, `graph_check.py`, `pytest` 전체는 생략한다(Claude 가 검수에서 실행한다). 끝나는 대로 바로 푸시하고 기록은 짧게 적는다. 한도가 다하면 거기까지 푸시하고 기록한다.

---

## 0. 출발 브랜치와 넘기는 방법

1. `git fetch origin` 뒤 `origin/main`에서 브랜치 `antigravity/source-check-notice`를 만듭니다.
2. 시작 조건: 요청 58의 PR 머지(`429d826`)가 `origin/main`에 들어 있어야 합니다. `git merge-base --is-ancestor 429d826 origin/main && echo ok`가 `ok`를 출력하는지 확인합니다. 출력이 없으면 시작하지 않고 기록에만 적습니다.
3. `main`에 직접 푸시하지 않습니다. 끝나면 `main`으로 가는 PR을 엽니다.
4. 작업 중에 `origin/main`이 바뀌면 리베이스가 아니라 머지로 받습니다. `docs/antigravity_log.md`가 충돌하면 두 절을 모두 남기고, `tab4.js`는 `python proto_src/console4/gen_cover.py --assemble`로 재조립하고, `site/proto/console4.html`은 손으로 합치지 않고 `python proto_src/console4/build.py`로 재빌드합니다.
5. 고치기 전 값은 측정하지 않아도 됩니다. 5-4절의 "지금 값"(Claude 쪽 서버에서 측정)을 고치기 전 값으로 씁니다. 측정은 기본 범위 빌드의 1920x1080과 1280x600 두 해상도로만 합니다(5-3절). 넓힌 범위 빌드, 터치 조건, 9개 해상도 잘림 점검은 Claude가 검수에서 합니다.
6. 한도가 다하면 그때까지 고친 것을 커밋해 푸시하고, PR 글과 `docs/antigravity_log.md`에 어디까지 했는지 적습니다.

## 1. 배경

- 화면 자료(`sales.json`)의 포인트마다 `원문대조`(참이면 원문 확인 필요)와 `원문대조글`("사업방법서 원문 확인 필요") 필드가 있습니다. 지금 자료에서 `원문대조`가 참인 포인트는 846건 가운데 95건이고, 95건 모두 분류가 `관문 차이`(화면 이름 "인수기준 차이")입니다. 인수기준 차이 포인트의 근거는 모두 사업방법서이고 쪽 번호가 없습니다(412건 모두 `쪽` 없음). 전체 요약의 "다" 행(`브리핑`)도 기준 종형에 인수기준 차이가 있으면 `원문대조`가 참입니다.
- 화면은 이 필드 말고도 조건 없이 표시를 붙입니다. 인수기준 비교 탭 상세 표 모달의 고지항목 표는 모든 행에 빨간 삼각형을 붙이고(`tab3.js` 453행 `qRow`), 단계별 통과 막대와 종형 노드의 상세 패널은 간편심사이면 빨간 글자 표시를 붙이고(`tab3.js` 815행, 879행, 889행), 고객군과 시장 탭은 "우체국 간편만 가입 가능" 고객군 링마다 빨간 삼각형을 붙입니다(`tab2.js` 216행, 229행. 지금 자료에서는 갱신 유형 필터가 "갱신"일 때 3개 고객군). 위쪽 탭 링(`core.js` 2978행)과 첫 화면 막대 묶음(`tab1.js` 393행)에도 인수기준 비교 탭 항목에 빨간 삼각형이 붙습니다(전체 요약 "다" 행의 `원문대조`가 참인 기준 종형).
- 자료에는 사람이 원문을 확인했다는 기록이 항목별로 없으므로 표시를 지울 조건도 없습니다. 그래서 표시는 "인수기준에서 나온 값"이라는 뜻만 반복하고, 사실상 모든 인수기준 항목이 빨갛게 보입니다. 5-4절의 지금 값에서 기본 범위 1920x1080의 단계별 통과 막대 80개를 하나씩 선택하면 상세 패널마다 빨간 글자 표시가 5개씩(합 400) 붙고, 상세 표 모달에는 빨간 삼각형이 13개 붙습니다(인수기준 차이가 없는 기준 종형 `EPOST_P500132_e9ef50`에서도 8개).
- 사용자 결정(2026-12-10): 항목마다 붙는 빨간 표시를 없애고, 안내 문장을 보기마다 한 번만 둡니다. 안내 위치는 인수기준 비교 탭과 고객군과 시장 탭의 기본 화면 위쪽(클릭하지 않아도 보이는 위치), 영업 인사이트 탭의 인수기준 차이 분류, 비교 요약지의 네 곳입니다. 요약 탭과 담보 비교 탭은 표시만 없애고 안내를 두지 않습니다.

## 2. 고칠 것

모든 항목에 공통으로 지킬 것:

- 화면 자료(`*.json`)와 `원문대조`, `원문대조글` 필드는 고치지 않습니다. 안내 4번의 조건으로만 읽습니다.
- 안내 문장은 빨간색을 쓰지 않고 이미 있는 보조 문구 스타일(`note` 클래스, 비교 요약지는 유의사항 목록 `icd-nb`의 `li`)을 그대로 씁니다. 새 색, 새 글자 크기, 새 CSS 규칙을 더하지 않습니다(CSS는 수정 금지 파일입니다). 여백은 지금 코드처럼 `style="margin..."` 속성으로 맞춰도 됩니다.
- 안내 요소에는 측정용 속성 `data-src-note`를 답니다. 값은 위치 이름 `gate`, `market`, `insight`, `sheet`입니다.

### 2-1. 없앨 것: 항목마다 붙는 원문 확인 표시 전부

빨간 삼각형 `ui.flag()`(class `flag`), 빨간 글자 표시 `ui.flagText()`(class `flag-t`), 담보 비교 탭 막대 위의 빨간 삼각형(class `cvp-flg`, `cvh-flg`)을 그리는 곳을 모두 없앱니다. 아래 표가 전부입니다(`grep`으로 `ui.flag`, `flagText`, `FLAG_TEXT`, `원문대조`, `flag` 클래스를 모두 확인했습니다. `tab6.js`와 `tpl.html`에는 없습니다).

| 파일 | 행 | 함수 | 지금 조건 | 할 일 |
| --- | --- | --- | --- | --- |
| `core.js` | 1906~1914 | `flag`, `flagText` | | 쓰는 곳이 모두 없어지므로 두 함수와 2148행 `UI` 의 `flag`, `flagText`를 지웁니다. `FLAG_TEXT`는 CSV 내보내기가 쓰므로 남깁니다 |
| `core.js` | 2664, 2673, 2682, 2691, 2701 | `ringTabMetrics` | 전체 요약 가, 다, 라, 마 행의 `원문대조` | 탭 링과 첫 화면 막대 묶음에 넘기는 `flag` 값을 지웁니다 |
| `core.js` | 2978 | `renderRingTabs` | `m.flag` | 위쪽 탭 링(`.rt-ring`)의 빨간 삼각형. 모든 탭에서 보입니다 |
| `core.js` | 4092 | `unselectedConclusion` | 브리핑 행의 `원문대조` | `flag` 값을 만들지만 그리는 곳이 없습니다. 지웁니다 |
| `core.js` | 4306 | `legendHTML` | 없음 | 기본 범례의 "원문 확인" 행 |
| `tab1.js` | 39 | 범례(`registerLegend('brief')`) | 없음 | 범례의 "원문 확인" 행 |
| `tab1.js` | 393 | `renderHome` | `m.flag` | 첫 화면 막대 묶음(`.hm-grp`)의 빨간 삼각형 |
| `tab1.js` | 429 | `renderTextModal` | 브리핑 행의 `원문대조` | 결론 목록 보기 모달의 행 |
| `tab2.js` | 45 | 범례(`registerLegend('market')`) | 없음 | "원문 확인" 행. 범례에는 안내를 두지 않습니다 |
| `tab2.js` | 216, 229 | `renderStage` | 고객군의 라벨이 `우리 간편만 열림`(화면 표시 "우체국 간편만 가입 가능") | 고객군 링(`.mk-ring`)의 빨간 삼각형과 `needFlag` |
| `tab2.js` | 306 | `pointLi` | 포인트의 `원문대조` | 상세 패널 인수기준 차이 목록 |
| `tab2.js` | 344, 359 | `cellSpec` | `anyFlag`(포인트의 `원문대조` 또는 라벨이 `우리 간편만 열림`) | 상세 패널 위쪽의 빨간 글자 표시와 `anyFlag` |
| `tab3.js` | 26 | 범례(`registerLegend('gate')`) | 없음 | "원문 확인" 행 |
| `tab3.js` | 453 | `qRow` | 조건 없음(모든 행) | 상세 표 모달 고지항목 표의 종형 항목 |
| `tab3.js` | 480 | `pointRow` | 포인트의 `원문대조` | 상세 표 모달 인수기준 차이 목록 |
| `tab3.js` | 501 | `qPanel` | 조건 없음 | `gt-flagn` 문단(빨간 글자 표시와 `gtQFlagNote` 문장). 문단 전체를 지웁니다(빨간 표시만 없앤 보조 문구로 남겨도 되지만 `data-src-note`는 달지 않습니다) |
| `tab3.js` | 815 | `flowPillarSpec` | 간편심사 유형의 속성 절(조건 없음) | 단계별 통과 막대 상세 패널 |
| `tab3.js` | 835 | `flowPillarSpec` | 포인트의 `원문대조` | 같은 상세 패널의 차이 목록 |
| `tab3.js` | 879 | `nodeSpec` | 간편심사 종형(조건 없음) | 종형 노드 상세 패널의 고지항목 절 |
| `tab3.js` | 889 | `nodeSpec` | 가입나이 자료가 있으면(조건 없음) | 같은 상세 패널의 가입나이와 한도 절 |
| `tab3.js` | 902 | `pointSpec` | 포인트의 `원문대조` | 인수기준 차이 항목 상세 패널 |
| `tab4.src.js` | 24 | 범례(`registerLegend('cover')`) | 없음 | "원문 확인" 행 |
| `tab4.src.js` | 560, 570 | `buildZoomedHTML`(세로 화면 휴대폰) | 담보 행 포인트의 `원문대조` | `hasFlag`와 `.cvh-flg` |
| `tab4.src.js` | 640, 653 | `buildZoomedHTML` | 같음 | `hasFlag`와 막대 위 `.cvp-flg` |
| `tab4.src.js` | 1923 | `rowEvidence` | 포인트의 `원문대조` | 상세 패널 포인트 목록 |
| `tab4.src.js` | 2362, 2365, 2370 | `tableRows` | 담보 행 포인트의 `원문대조` | 상세 표의 담보 이름 항목(`td.cv-n`) |
| `tab5.js` | 95, 102 | `itemHTML` | 포인트의 `원문대조` | 목록 행 왼쪽 위 빨간 삼각형 |
| `tab5.js` | 111 | `itemHTML` | 같음 | 목록 행 근거 영역(`.ins-m`)의 빨간 글자 표시 |
| `tab5.js` | 337 | `cardHTML` | 같음 | 비교 요약지 항목마다 붙는 `icd-f` 문단 |
| `tab5.js` | 356 | `cardHTML` | 요약지 항목 가운데 `원문대조` 수(`flagN`) | 유의사항의 "원문 확인이 필요한 항목 N건은..." 문장. 안내 4번으로 바꿉니다 |
| `tab5.js` | 864 | `pickPoint` | 포인트의 `원문대조` | 상세 패널 |

- 담보 비교 탭(`tab4.src.js`)의 표시는 지금 자료에서 그려지지 않습니다(담보 행에 연결된 포인트 가운데 `원문대조`가 참인 것이 없어 5-4절의 측정값이 모두 0입니다). 자료가 바뀌어도 나타나지 않게 코드에서 지웁니다.
- `tab4.src.js`를 고친 뒤 `python proto_src/console4/gen_cover.py --assemble`로 `tab4.js`를 재조립합니다. `tab4.js`를 손으로 고치지 않습니다.

### 2-2. 추가할 것: 보기마다 한 번 두는 안내 문장

| 번호 | 위치 | 조건 | 요소 | 문구 키와 문장 |
| --- | --- | --- | --- | --- |
| 1 | 인수기준 비교 탭의 기본 화면 위쪽. `tab3.js` `renderStage`(182행부터)의 `center.innerHTML`(293행), `.gtf-stage`의 첫 자식으로 단계 축 머리(`.gtf-axis-head`) 위 | 조건 없음 | `<p class="note" data-src-note="gate" style="margin:0">` | `srcNoteGate`: "이 탭의 인수기준은 사업방법서에서 추출한 값이며 원문 쪽 번호가 없습니다. 영업 자료에 활용하기 전에 사업방법서의 해당 조항과 대조해 확인하세요." |
| 2 | 고객군과 시장 탭의 기본 화면 위쪽. `tab2.js` `renderStage`(186행부터)의 `center.innerHTML`(248행), 갱신 유형 필터가 있는 도구 행(`.mk-top-ctrl`)의 첫 자식. 도구 행은 오른쪽 정렬 flex 행이라 `margin-right:auto`로 왼쪽에 두면 필터와 같은 행에 놓입니다 | 조건 없음 | `<p class="note" data-src-note="market" style="margin:0 auto 0 0">` | `srcNoteMarket`: "가입 가능 여부는 각 사 사업방법서의 인수기준에서 추출한 값입니다. 영업 자료에 활용하기 전에 원문과 대조해 확인하세요." |
| 3 | 영업 인사이트 탭, "인수기준 차이" 분류(자료 키 `관문 차이`)의 분류 머리(`.panel-h`) 바로 아래 | 그 분류에 표시하는 항목이 있을 때(`catHTML`의 `shown.length`가 1 이상) | `<p class="note" data-src-note="insight">` | `srcNoteInsight`: "인수기준 차이 항목은 사업방법서에서 추출한 값으로 작성했습니다. 영업 자료에 활용하기 전에 원문과 대조해 확인하세요." 분류 이름은 `TERM.catGate`로 씁니다 |
| 4 | 비교 요약지(미리 보기와 인쇄). 유의사항 목록(`ul.icd-nb`)의 지금 356행 항목 위치 | 조건 없음(요약지의 인수기준 절은 항목 선택과 관계없이 늘 들어갑니다). 지금의 `flagN` 계산(314행)과 `insTalkNoticeNoFlag` 문장은 지웁니다 | `<li data-src-note="sheet">` | `srcNoteSheet`: "이 비교 요약지의 인수기준과 인수기준 차이 항목은 사업방법서에서 추출한 값입니다. 영업 자료에 활용하기 전에 원문과 대조해 확인하세요." "비교 요약지"와 "인수기준 차이"는 화면 용어 상수 `TERM.talk`, `TERM.catGate`로 넣습니다 |

- 상세 패널, 상세 표 모달, 범례 패널에는 안내를 두지 않습니다. 요약 탭과 담보 비교 탭에도 안내를 두지 않습니다.
- 안내 1번과 2번은 새 CSS 없이 기존 `note` 클래스와 `style` 속성의 여백만 씁니다. 화면은 폭 1280px 이상에서 화면 높이에 맞춘 고정 레이아웃이고 `#z-center` 안에서 스크롤하므로, 한 행을 더해도 다른 패널이 잘리거나 페이지에 오버플로가 생기지 않는지 5-4절의 값으로 확인했습니다.
- 인쇄는 `core.js`의 `print`가 요약지 요소를 복제해 `#print-root`에 넣으므로, 4번 안내는 미리 보기에 있으면 인쇄에도 들어갑니다. 따로 고칠 것은 없습니다.
- 문구의 낱말은 화면이 이미 쓰는 용어에 맞췄습니다. 탭 이름 "인수기준 비교", 분류 이름 "인수기준 차이", "가입 가능 여부", "고지항목"은 지금 화면 문구와 `docs/proposals/용어_대조표.md`(5번, 22번, 40번 행)와 같습니다. 다른 말로 바꾸지 않습니다.

### 2-3. 지울 문구 키와 남길 것

- 지울 문구 키(`core.js`): `flagShort`(160행), `lgFlag`(179행), `gtQFlagNote`(478행), `insTalkNoticeFlagTpl`(866행), `insTalkNoticeNoFlag`(867행). 다른 곳에서 쓰지 않습니다.
- 남길 것:
  - `flagDefault`(159행)와 `FLAG_TEXT`: 영업 인사이트 탭의 CSV 내보내기(`tab5.js` 812행 `copyList`)의 원문 확인 열이 씁니다. 파일로 내보내는 자료라 행별 표기를 그대로 둡니다.
  - "감액은 원문 확인"처럼 다른 뜻으로 쓰는 문구, 비교 요약지의 시연용 고지(`S['고지']`, `.icd-nt`).
  - `style.css`, `tab1.css`, `tab2.css`, `tab3.css`, `tab4.css`, `tab5.css`의 `.flag`, `.flag-t`, `.cvp-flg`, `.cvh-flg`, `.gt-flagn` 규칙(CSS는 수정 금지. 쓰지 않게 된 규칙을 지우자는 제안은 PR 글에 적습니다).
  - `conclusion` 함수들이 돌려주는 `flag: ''` 값(`tab2.js` 299행 등). 표시와 관계없습니다.

### 2-4. 끝내는 기준

1~4는 Antigravity가 기본 범위 빌드(`site/proto/console4.html`)에서 확인해 PR 글에 적고, 5는 Claude가 검수에서 합니다.

1. `check59.py`(5-2절)를 1920x1080과 1280x600으로 실행한 요약에서 두 해상도 모두 `flag 0 flagT 0 flg4 0`, `noteBad 0`, `기본화면안내안보임 0`, `hOver상태 0`, `cut상태 0`, `측정못함 0`이고, `note`가 `{'gate': 7, 'market': 4, 'insight': 5, 'sheet': 7}`(상태별 수의 합)이며, 출력 끝의 결과 파일 경로 행(`-> ...`) 바로 앞 행이 `기대와 다른 상태 0`, 그 앞 행이 `pageerror 0`입니다. 상태별 기대값은 5-2절 스크립트 첫머리와 `expect` 함수에 있습니다. 인수기준 비교 탭과 고객군과 시장 탭의 안내는 기본 상태(`gate:default`, `market:default`, `market:renew`)에서 화면에 보여야 하고(`기본화면안내안보임 0`), 인수기준 차이 항목이 없는 기준 종형 `EPOST_P500132_e9ef50`에서는 영업 인사이트 안내가 0, 요약지 안내가 1이어야 합니다.
2. `python proto_src/console4/terms_check.py --built`가 0건입니다.
3. 고친 내용을 커밋한 뒤 재조립(`gen_cover.py --assemble`)과 재빌드(`build.py`)를 다시 실행해도 `git status`에 변경이 없습니다.
4. `git diff origin/main -- proto_src/console4/`의 추가 행에 새 색 값, `font-size`나 `font` 값이 없고, 새 문구 키는 `srcNoteGate`, `srcNoteMarket`, `srcNoteInsight`, `srcNoteSheet` 넷(이름은 바꿔도 됩니다)뿐입니다. `git grep -nE "ui\.flag\(|flagText\(|flagShort|lgFlag|gtQFlagNote|insTalkNoticeFlagTpl|insTalkNoticeNoFlag|cvp-flg|cvh-flg" -- proto_src/console4/*.js`의 출력이 없습니다.
5. (Claude 검수) 기본 범위와 넓힌 범위 빌드의 `check59.py` 여섯 조건(1920x1080, 1366x768, 1280x800, 1280x600, 1366x650, 터치 1280x680)에서 1과 같은 결과와, 고치기 전 빌드와 비교한 `--cmp`의 "새로 잘린 패널 0, 새 내부 스크롤 0, 가로 오버플로가 늘어난 상태 0", 9개 해상도와 터치 조건의 `shoot.py` 잘림 점검, 다른 탭의 화면 상태 비교, `graph_check.py`, `python -m pytest -q` 실패 0.

## 3. 알림 (고치지 않아도 됩니다)

고치지 않아도 되고, 의견이 있으면 PR 글의 "알림에 대한 의견"에 적습니다. 코드에 넣으려면 먼저 PR 글에 제안으로 적습니다(사용자와 정합니다).

1. **쓰지 않게 되는 CSS 규칙**: `.flag`, `.flag-t`, `.cvp-flg`, `.cvh-flg`, `.gt-flagn`(`tab3.css` 169행)과 이들을 배치하는 규칙(`tab1.css` 42~43행, 128행, 161행, `tab2.css` 48행, `tab4.css` 83행, 254행, 360행, `tab5.css` 51행, 128행, 155행, 173행, `style.css` 383행, 817행, 846~852행, 970행)이 남습니다. 고지항목 표의 종형 항목(`tab3.css` 168행 `td.gt-qn`)은 삼각형이 들어갈 여백으로 `padding-left:18px`를 두고 있어, 삼각형을 없애면 왼쪽 여백만 남습니다. CSS 정리는 다음 요청에서 합니다.
2. **폭 1000px 미만과 세로 화면의 고객군과 시장 탭**: 이 조건에서는 `tab2.css` 128행이 고객군 열 머리(`.mk-thead`)를 `position:sticky; top:92px`로 고정하므로, 안내가 들어간 도구 행(`.mk-top-ctrl`)이 높아지면 열 머리와 겹칠 수 있습니다. Claude 쪽에서 참고 수정안 빌드를 `shoot.py`(폭 380px과 1180px을 포함한 93개 상태)로 점검한 결과 오버플로 0, 고치기 전과 달라진 오버플로 0이었고, 폭 380px과 1180px의 고객군과 시장 탭 캡처에서 겹침이 없었습니다(폭 380px에서는 안내가 필터 왼쪽에서 네 행, 1180px에서는 두 행으로 접힙니다). 스크롤한 상태의 고정 열 머리와 세로 화면 태블릿(1024x1366)은 측정하지 않았고 Claude가 검수에서 확인합니다. 겹침이 확인되면 CSS 는 고치지 않고 안내를 도구 행 밖(`.mkc-stage`의 첫 자식)으로 옮기는 후속 수정을 따로 요청합니다.

## 4. 고치지 않을 것, 수정할 수 있는 파일과 금지 파일

- **고치지 않을 것**: 화면 자료와 그 필드(`원문대조`, `원문대조글`), CSV 내보내기의 원문 확인 열, 2-3절의 남길 것, 3절의 알림 항목, 안내를 두는 네 곳 밖의 배치, 비교 결과와 그 색.
- **수정 가능**: `proto_src/console4/core.js`, `tab1.js`, `tab2.js`, `tab3.js`, `tab4.src.js`, `tab5.js`, 재조립 결과 `tab4.js`(`python proto_src/console4/gen_cover.py --assemble`로만), 빌드 산출물 `site/proto/console4.html`(`python proto_src/console4/build.py`로만), 기록 `docs/antigravity_log.md`.
- **수정 금지**: 화면 자료(`proto_src/console4/*.json`), `tab6.js`, CSS 전부(`style.css`, `tab*.css`), `tpl.html`, 점검 도구(`graph_check.py`, `shoot.py`, `terms_check.py`), `proto_src/console4/API.md`(Claude가 머지 때 고칩니다), `tab4.js`를 손으로 고치는 것, `src/`, `scripts/`, `tests/`, `data/`, `docs/`(기록 파일 제외), `site/`의 다른 파일. 측정 스크립트는 저장소 밖(`out/`)에 두고 결과만 기록합니다.

## 5. 확인 방법

### 5-1. 빌드

```bash
python proto_src/console4/gen_cover.py --assemble   # tab4.src.js 를 고쳤으면 먼저 tab4.js 를 재조립한다
python proto_src/console4/build.py                  # site/proto/console4.html
```

- 고치기 전에 두 명령만 실행하면 `git status`에 변경이 없어야 합니다.
- 넓힌 범위 빌드(`--scope all`)는 만들지 않아도 됩니다. Claude가 검수에서 만들어 측정합니다.

### 5-2. 측정 스크립트 `check59.py`

아래 전문을 `out/check59.py`로 저장하고 저장소 루트에서 `PYTHONPATH=src`로 실행합니다. 기본 범위 1920x1080과 1280x600 두 해상도에 Claude 쪽 서버에서 약 2분 20초(다른 측정 둘과 동시에 실행) 걸렸습니다.

```python
"""요청 59 측정. 저장소 밖 폴더(out/)에 두고 저장소 루트에서 PYTHONPATH=src 로 실행한다(스크립트와 출력은 커밋하지 않는다).
Playwright(Chromium)가 필요하고, 외부 요청 없이 로컬 HTML만 file:// 로 연다.

쓰기: python check59.py <HTML> <결과 JSON> [--sizes 1920x1080,1280x600]
  해상도 끝의 t 는 터치(has_touch, is_mobile). 예: --sizes 1920x1080,1366x768,1280x800,1280x600,1366x650,1280x680t
  여섯 탭을 차례로 열고, 탭마다 아래 상태를 만들어 상태마다 다음을 기록한다.
    flag    : 보이는 .flag 수(빨간 삼각형)
    flagT   : 보이는 .flag-t 수(빨간 글자 표시)
    flg4    : 보이는 .cvp-flg, .cvh-flg 수(담보 비교 탭 막대 위 빨간 삼각형)
    note    : 보이는 [data-src-note] 의 값별 수. 인쇄 상태는 #print-root 안만 센다
    noteOut : 안내 요소 가운데 크기가 0 이거나, 뷰포트 밖이거나, overflow 가 visible 이 아닌 조상(스크롤 패널 포함)의
              보이는 영역 밖에 일부라도 있는 것의 값별 수(지금 스크롤 위치 그대로. 스크롤해야 보이면 센다)
    noteBad : 안내 요소 가운데 빨간색(--red, --red-ink)이거나, overflow 가 hidden 또는 clip 인 조상 밖으로 잘리거나,
              자기 폭보다 글자가 넓거나(scrollWidth > clientWidth), 화면 가로 밖으로 나간 것의 수.
              스크롤 패널(overflow auto, scroll) 밖에 있는 것은 스크롤하면 보이므로 잘림으로 세지 않는다.
              스크롤 패널 안에 있지 않은데 화면 아래로 나갔고 페이지도 스크롤되지 않으면 offY 로 센다
    hOver   : 페이지 가로 오버플로(px. documentElement.scrollWidth - innerWidth, 0 이면 없음)
    vOver   : 페이지 세로 오버플로(px. documentElement.scrollHeight - innerHeight. 낮은 높이와 터치 조건은 페이지 스크롤이 정상이다)
    scroll  : 보이는 스크롤 패널(#z-left, #z-center, #z-right, #ev-body, #ev-unselected, #dm-body, #help-pop) 가운데
              overflow-y 가 auto 또는 scroll 인 것의 내부 스크롤 양 {이름: scrollHeight - clientHeight}
    cut     : 보이는 패널(#z-left, #z-center, #z-right, #ev-body, #ev-unselected, #dm-body, #help-pop, .panel) 가운데
              overflow-y 가 hidden 또는 clip 인데 내용이 넘쳐(scrollHeight > clientHeight + 1) 잘린 것 [이름, 잘린 px]
  상태(기준 종형을 바꾸지 않은 첫 화면 기준. e9ef50: 으로 시작하는 상태는 기준 종형 EPOST_P500132_e9ef50)
    brief:default, brief:legend(범례 버튼), brief:text(결론 목록 보기 모달)
    market:default, market:legend, market:renew(갱신 유형 필터를 "갱신"으로 바꾼 상태. 우체국 간편만 가입 가능 고객군이 이 필터에만 있다),
    market:pick(market:renew 에서 우체국 간편만 가입 가능 고객군 링을 하나씩 선택한 상태들의 합. 선택한 수는 picks. 그런 링이 없으면 측정 못 함)
    gate:default, gate:legend, gate:flow(단계별 통과 막대를 하나씩 선택한 상태들의 합), gate:node(기준 종형 노드 선택),
    gate:point(인수기준 차이 항목 선택), gate:modal(상세 표 보기 모달)
    cover:default, cover:legend, cover:pick(첫 막대 선택), cover:modal(상세 표 보기 모달)
    insight:default(비교 요약지 미리 보기 포함), insight:legend, insight:pick(인수기준 차이 항목 선택),
    insight:jump(왼쪽 목차로 분류 전환), insight:unpick(비교 요약지에서 인수기준 차이 항목을 모두 뺀 상태),
    insight:print(비교 요약지 인쇄. print 미디어, window.print 는 막음)
    graph:default
    e9ef50:gate:modal, e9ef50:insight:default, e9ef50:insight:print
  기대값(요청 59 끝내는 기준, expect 함수): 모든 상태에서 flag 0, flagT 0, flg4 0, noteBad 0, hOver 0.
    note 는 gate: 로 시작하는 상태와 e9ef50:gate:modal 에 gate 1(탭 기본 화면의 안내. 모달, 범례, 상세 패널을 열어도 뒤에 남는다),
    market: 으로 시작하는 상태에 market 1,
    insight:default, insight:legend, insight:jump, insight:unpick 에 insight 1 과 sheet 1, insight:pick 에 insight 1
    (오른쪽이 상세 패널이라 요약지 미리 보기가 없음), insight:print 에 sheet 1(#print-root 안),
    e9ef50:insight:default 와 e9ef50:insight:print 에 sheet 1(인수기준 차이 항목이 없어 insight 0), 나머지 상태는 모두 0.
    gate:default, market:default, market:renew 에서는 noteOut 이 0 이어야 한다(클릭하지 않아도 보임).
  insight:default 와 e9ef50:insight:default 에는 비교 요약지의 A4 한 장 측정 글(#ins-over)을 insOver 로 함께 기록한다.
  요약: 해상도마다 한 행. 마지막 행이 "기대와 다른 상태 N" 이다(지금 화면은 표시가 남아 있어 N 이 0 이 아니다).
  비교: python check59.py --cmp <고치기 전 결과 JSON> <고친 뒤 결과 JSON>
    두 결과의 같은 (해상도, 상태)에서 cut 이 새로 생겼거나 잘린 px 이 늘어난 패널, 내부 스크롤이 새로 생긴 패널(전 1px 이하, 뒤 1px 초과),
    이미 스크롤되던 패널의 스크롤 양 증가, hOver 와 vOver 가 늘어난 상태를 출력한다(1px 초과만).
    마지막 행이 "새로 잘린 패널 N, 새 내부 스크롤 N, 내부 스크롤 증가 N, 가로 오버플로가 늘어난 상태 N, 세로 오버플로가 늘어난 상태 N" 이다.
"""
import json
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

NOTE_KEYS = ('gate', 'market', 'insight', 'sheet')
ALT_BASE = 'EPOST_P500132_e9ef50'
IN_VIEW = ('gate:default', 'market:default', 'market:renew')


def expect(k):
    if k.startswith('gate:') or k == 'e9ef50:gate:modal':
        return {'gate': 1}
    if k.startswith('market:'):
        return {'market': 1}
    if k in ('insight:default', 'insight:legend', 'insight:jump', 'insight:unpick'):
        return {'insight': 1, 'sheet': 1}
    if k == 'insight:pick':
        return {'insight': 1}
    if k in ('insight:print', 'e9ef50:insight:default', 'e9ef50:insight:print'):
        return {'sheet': 1}
    return {}

MEASURE = r"""(printOnly) => {
  const vis = e => { if (!e.getClientRects().length) return false; const cs = getComputedStyle(e); return cs.visibility !== 'hidden' && cs.display !== 'none'; };
  const root = printOnly ? document.getElementById('print-root') : document;
  const cnt = sel => [...root.querySelectorAll(sel)].filter(vis).length;
  const rs = getComputedStyle(document.documentElement);
  const tmp = document.createElement('span'); document.body.appendChild(tmp);
  const reds = ['--red', '--red-ink'].map(v => { tmp.style.color = rs.getPropertyValue(v).trim(); return getComputedStyle(tmp).color; });
  tmp.remove();
  const note = {}; const bad = []; const noteOut = {};
  [...root.querySelectorAll('[data-src-note]')].filter(vis).forEach(e => {
    const k = e.dataset.srcNote; note[k] = (note[k] || 0) + 1;
    const r = e.getBoundingClientRect(); const why = [];
    let out = !(r.width > 0 && r.height > 0) || r.top < -0.5 || r.left < -0.5 || r.bottom > innerHeight + 0.5 || r.right > innerWidth + 0.5;
    for (let a = e.parentElement; a && a !== document.documentElement && !out; a = a.parentElement) {
      const cs = getComputedStyle(a); if (cs.overflowX === 'visible' && cs.overflowY === 'visible') continue;
      const b = a.getBoundingClientRect();
      if (r.top < b.top - 0.5 || r.bottom > b.bottom + 0.5 || r.left < b.left - 0.5 || r.right > b.right + 0.5) out = true;
    }
    if (out) noteOut[k] = (noteOut[k] || 0) + 1;
    if (reds.includes(getComputedStyle(e).color)) why.push('red');
    if (e.scrollWidth > e.clientWidth + 1) why.push('textWide');
    if (r.right > innerWidth + 0.5 || r.left < -0.5) why.push('offX');
    let chkY = true, chkX = true;
    for (let a = e.parentElement; a && a !== document.body && (chkY || chkX); a = a.parentElement) {
      const cs = getComputedStyle(a); const b = a.getBoundingClientRect();
      const outY = r.top < b.top - 0.5 || r.bottom > b.bottom + 0.5, outX = r.left < b.left - 0.5 || r.right > b.right + 0.5;
      const cut = (on, out, ov) => on && out && (ov === 'hidden' || ov === 'clip');
      if (cut(chkY, outY, cs.overflowY) || cut(chkX, outX, cs.overflowX)) { why.push('clip:' + (a.id || a.className).toString().slice(0, 30)); break; }
      if (outY && ['auto', 'scroll'].includes(cs.overflowY)) chkY = false;
      if (outX && ['auto', 'scroll'].includes(cs.overflowX)) chkX = false;
    }
    if (!printOnly && chkY && !why.some(w => w.startsWith('clip')) && r.bottom > innerHeight + 0.5
        && document.documentElement.scrollHeight <= innerHeight + 1) why.push('offY');
    if (why.length) bad.push([k, why]);
  });
  const cut = []; const scroll = {};
  if (!printOnly) {
    ['#z-left', '#z-center', '#z-right', '#ev-body', '#ev-unselected', '#dm-body', '#help-pop'].forEach(sel => { const p = document.querySelector(sel);
      if (!p || !vis(p) || !['auto', 'scroll'].includes(getComputedStyle(p).overflowY)) return;
      scroll[sel] = p.scrollHeight - p.clientHeight; });
    const seen = new Set();
    ['#z-left', '#z-center', '#z-right', '#ev-body', '#ev-unselected', '#dm-body', '#help-pop', '.panel'].forEach(sel => document.querySelectorAll(sel).forEach(p => {
      if (seen.has(p) || !vis(p)) return; seen.add(p);
      const oy = getComputedStyle(p).overflowY;
      if ((oy === 'hidden' || oy === 'clip') && p.scrollHeight > p.clientHeight + 1)
        cut.push([(p.id ? '#' + p.id : '.' + [...p.classList].join('.')).slice(0, 40), p.scrollHeight - p.clientHeight]);
    }));
  }
  return { flag: cnt('.flag'), flagT: cnt('.flag-t'), flg4: cnt('.cvp-flg, .cvh-flg'), note, noteOut, noteBad: bad.length, noteBadEx: bad.slice(0, 3),
    hOver: Math.max(0, document.documentElement.scrollWidth - innerWidth), vOver: Math.max(0, document.documentElement.scrollHeight - innerHeight), scroll, cut };
}"""


def wait(pg, ms=500):
    pg.wait_for_timeout(ms)


def measure(pg, print_only=False):
    return pg.evaluate(MEASURE, print_only)


def merge(a, b):
    if a is None:
        return b
    out = {k: a[k] + b[k] for k in ('flag', 'flagT', 'flg4', 'noteBad')}
    out['note'] = {k: max(a['note'].get(k, 0), b['note'].get(k, 0)) for k in set(a['note']) | set(b['note'])}
    out['noteBadEx'] = (a['noteBadEx'] + b['noteBadEx'])[:3]
    out['noteOut'] = {k: max(a['noteOut'].get(k, 0), b['noteOut'].get(k, 0)) for k in set(a['noteOut']) | set(b['noteOut'])}
    out['hOver'] = max(a['hOver'], b['hOver'])
    out['vOver'] = max(a['vOver'], b['vOver'])
    out['scroll'] = {k: max(a['scroll'].get(k, 0), b['scroll'].get(k, 0)) for k in set(a['scroll']) | set(b['scroll'])}
    cut = dict(map(tuple, a['cut']))
    for n, px in b['cut']:
        cut[n] = max(px, cut.get(n, 0))
    out['cut'] = [list(x) for x in cut.items()]
    return out


def go_tab(pg, tab):
    pg.evaluate("t => { App.select(null, { animate: false }); App.set({ tab: t, motion: 'off' }); }", tab)
    wait(pg, 1500 if tab == 'graph' else 900)


def unselect(pg):
    pg.evaluate("() => App.select(null, { animate: false })"); wait(pg, 250)


def legend(pg):
    if not pg.evaluate("() => { const b = document.querySelector('.leg-btn'); if (!b) return false; b.click(); return true; }"):
        return None
    wait(pg, 500)
    r = measure(pg)
    pg.keyboard.press('Escape'); wait(pg, 300)
    pg.evaluate("() => { const p = document.getElementById('help-pop'); if (p && !p.hidden) { const b = document.querySelector('.leg-btn[aria-expanded=\"true\"]'); if (b) b.click(); } }"); wait(pg, 250)
    return r


def modal(pg, btn_id):
    if not pg.evaluate("i => { const b = document.getElementById(i); if (!b) return false; b.click(); return true; }", btn_id):
        return None
    wait(pg, 1300)
    r = measure(pg)
    pg.evaluate("() => App.closeModal(false, true)"); wait(pg, 400)
    return r


def pick_each(pg, keys, limit=None):
    acc = None
    for k in keys[:limit]:
        pg.evaluate("k => App.select(k, { animate: false })", k); wait(pg, 450)
        acc = merge(acc, measure(pg))
    unselect(pg)
    if acc is not None:
        acc['picks'] = len(keys[:limit])
    return acc


def gate_point_ids(pg):
    return pg.evaluate("""() => { const b = App.S['기준별'][App.state.base] || {};
      return (b['포인트'] || []).filter(id => (App.S['포인트'][id] || {})['분류'] === '관문 차이'); }""")


def ins_over(pg):
    return pg.evaluate("() => { const o = document.getElementById('ins-over'); return o ? o.textContent : null; }")


def print_card(pg):
    pg.evaluate("() => { window.print = () => {}; }")
    pg.emulate_media(media='print')
    ok = pg.evaluate("() => { const b = document.querySelector('[data-print=\"insight-card\"]'); if (!b) return false; b.click(); return true; }")
    wait(pg, 600)
    r = measure(pg, True) if ok else None
    pg.evaluate("() => window.dispatchEvent(new Event('afterprint'))")
    pg.emulate_media(media='screen'); wait(pg, 300)
    return r


def run(br, sz, errs):
    touch = sz.endswith('t'); w, h = map(int, sz.rstrip('t').split('x'))
    ctx = br.new_context(viewport={'width': w, 'height': h}, has_touch=touch, is_mobile=touch)
    pg = ctx.new_page()
    pg.on('pageerror', lambda e: errs.append(f'{sz} {str(e)[:160]}'))
    pg.goto(Path(HTML).resolve().as_uri()); wait(pg, 1500)
    pg.evaluate("() => App.set({ motion: 'off' })")
    S = {}

    go_tab(pg, 'brief'); S['brief:default'] = measure(pg)
    S['brief:legend'] = legend(pg); S['brief:text'] = modal(pg, 'home-text-btn')

    go_tab(pg, 'market'); S['market:default'] = measure(pg); S['market:legend'] = legend(pg)
    pg.evaluate("() => App.set({ renewal: '갱신', motion: 'off' })"); wait(pg, 900)
    S['market:renew'] = measure(pg)
    keys = pg.evaluate("() => [...document.querySelectorAll('#z-center .mk-ring.st-only[data-pick]:not([data-nodata])')].map(e => e.dataset.pick)")
    S['market:pick'] = pick_each(pg, keys) if keys else None
    pg.evaluate("() => App.set({ renewal: null, motion: 'off' })"); wait(pg, 600)

    go_tab(pg, 'gate'); S['gate:default'] = measure(pg); S['gate:legend'] = legend(pg)
    keys = pg.evaluate("() => [...new Set([...document.querySelectorAll('#z-center [data-pick^=\"gf:\"]')].map(e => e.dataset.pick))]")
    S['gate:flow'] = pick_each(pg, keys)
    S['gate:node'] = pick_each(pg, ['g:' + pg.evaluate("() => App.state.base")])
    gp = gate_point_ids(pg)
    S['gate:point'] = pick_each(pg, ['p:' + gp[0]]) if gp else None
    S['gate:modal'] = modal(pg, 'gt-btn-tbl')

    go_tab(pg, 'cover'); S['cover:default'] = measure(pg); S['cover:legend'] = legend(pg)
    keys = pg.evaluate("() => [...document.querySelectorAll('#z-center .cvp-slot[data-pick]:not([data-nodata])')].slice(0, 1).map(e => e.dataset.pick)")
    S['cover:pick'] = pick_each(pg, keys)
    S['cover:modal'] = modal(pg, 'cv-btn-tbl')

    go_tab(pg, 'insight'); S['insight:default'] = measure(pg); S['insight:default']['insOver'] = ins_over(pg)
    S['insight:legend'] = legend(pg)
    S['insight:pick'] = pick_each(pg, ['p:' + gp[0]]) if gp else None
    pg.evaluate("() => { const b = document.querySelector('#z-left .zl-item[data-jump-sec=\"ins-cat-2\"]'); if (b) b.click(); }"); wait(pg, 700)
    S['insight:jump'] = measure(pg)
    pg.evaluate("() => { const b = document.querySelector('#z-left .zl-item[data-jump-sec=\"ins-cat-0\"]'); if (b) b.click(); }"); wait(pg, 500)
    S['insight:print'] = print_card(pg)
    n = pg.evaluate("""() => { let n = 0; document.querySelectorAll('#ins-cat-0 input[data-act="ins-pick"]').forEach(i => { if (i.checked) { i.click(); n++; } }); return n; }""")
    wait(pg, 700)
    S['insight:unpick'] = measure(pg); S['insight:unpick']['unpicked'] = n

    go_tab(pg, 'graph'); S['graph:default'] = measure(pg)

    pg.evaluate("b => App.set({ base: b, motion: 'off' })", ALT_BASE); wait(pg, 600)
    go_tab(pg, 'gate'); S['e9ef50:gate:modal'] = modal(pg, 'gt-btn-tbl')
    go_tab(pg, 'insight'); S['e9ef50:insight:default'] = measure(pg); S['e9ef50:insight:default']['insOver'] = ins_over(pg)
    S['e9ef50:insight:print'] = print_card(pg)
    ctx.close()
    return S


def summarize(res):
    bad_states = 0
    for sz, S in res['res'].items():
        tot = {'flag': 0, 'flagT': 0, 'flg4': 0, 'noteBad': 0}
        hover = cut = missing = out_n = 0
        diff = []
        for k, r in S.items():
            if r is None:
                missing += 1; diff.append(f'{k}:측정 못 함'); continue
            for x in tot:
                tot[x] += r[x]
            hover += r['hOver'] > 0; cut += bool(r['cut'])
            want = expect(k)
            got = {x: r['note'].get(x, 0) for x in NOTE_KEYS}
            hidden = sum(r['noteOut'].values()) if k in IN_VIEW else 0
            out_n += hidden
            ok = all(got[x] == want.get(x, 0) for x in NOTE_KEYS) and not (r['flag'] or r['flagT'] or r['flg4'] or r['noteBad'] or r['hOver'] or hidden)
            if not ok:
                diff.append(k)
        bad_states += len(diff)
        notes = {x: sum(r['note'].get(x, 0) for r in S.values() if r) for x in NOTE_KEYS}
        print(f"{sz} 상태 {len(S)} flag {tot['flag']} flagT {tot['flagT']} flg4 {tot['flg4']} note {notes} noteBad {tot['noteBad']} "
              f"기본화면안내안보임 {out_n} hOver상태 {hover} cut상태 {cut} 측정못함 {missing} | 기대와 다른 상태 {len(diff)}: {', '.join(diff)}")
    print(f'pageerror {len(res.get("errs", []))}')
    print(f'기대와 다른 상태 {bad_states}')


def cmp(a_path, b_path):
    A, B = (json.loads(Path(f).read_text(encoding='utf-8')) for f in (a_path, b_path))
    new_cut = h_more = v_more = new_scr = more_scr = 0
    for sz, SA in A['res'].items():
        for k, ra in SA.items():
            rb = B['res'].get(sz, {}).get(k)
            if not ra or not rb:
                continue
            ca = dict(map(tuple, ra['cut']))
            for n, px in rb['cut']:
                if px > ca.get(n, 0) + 1:
                    new_cut += 1; print(sz, k, '잘림', n, ca.get(n, 0), '->', px)
            for n, px in rb.get('scroll', {}).items():
                pa = ra.get('scroll', {}).get(n, 0)
                if pa <= 1 < px:
                    new_scr += 1; print(sz, k, '새 내부 스크롤', n, pa, '->', px)
                elif px > pa + 1:
                    more_scr += 1; print(sz, k, '내부 스크롤 증가', n, pa, '->', px)
            if rb['hOver'] > ra['hOver'] + 1:
                h_more += 1; print(sz, k, '가로 오버플로', ra['hOver'], '->', rb['hOver'])
            if rb.get('vOver', 0) > ra.get('vOver', 0) + 1:
                v_more += 1; print(sz, k, '세로 오버플로', ra.get('vOver', 0), '->', rb['vOver'])
    print(f'새로 잘린 패널 {new_cut}, 새 내부 스크롤 {new_scr}, 내부 스크롤 증가 {more_scr}, 가로 오버플로가 늘어난 상태 {h_more}, 세로 오버플로가 늘어난 상태 {v_more}')


if __name__ == '__main__':
    args = sys.argv[1:]
    if args and args[0] == '--cmp':
        cmp(args[1], args[2]); sys.exit(0)
    sizes = '1920x1080,1280x600'
    if '--sizes' in args:
        i = args.index('--sizes'); sizes = args[i + 1]; del args[i:i + 2]
    HTML, OUT = args[0], args[1]
    res = {'html': HTML, 'res': {}, 'errs': []}
    with sync_playwright() as p:
        br = p.chromium.launch()
        for sz in sizes.split(','):
            res['res'][sz] = run(br, sz, res['errs'])
        br.close()
    Path(OUT).write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding='utf-8')
    summarize(res)
    print('->', OUT)
```

### 5-3. 실행 예

```bash
export PYTHONPATH=src
mkdir -p out
# Antigravity 가 실행할 것: 기본 범위 빌드, 1920x1080 과 1280x600(기본값)
python out/check59.py site/proto/console4.html out/c59_after.json

# 아래는 Claude 가 검수에서 실행합니다(여섯 조건. 한 빌드에 약 7분)
Z=1920x1080,1366x768,1280x800,1280x600,1366x650,1280x680t
git show origin/main:site/proto/console4.html > out/c59_before.html
python out/check59.py out/c59_before.html out/c59_before.json --sizes $Z
python out/check59.py site/proto/console4.html out/c59_after6.json --sizes $Z
python out/check59.py --cmp out/c59_before.json out/c59_after6.json
# 넓힌 범위 빌드(요청 58의 5-1절 2번 명령으로 고치기 전과 고친 뒤의 out/console4_wide.html 을 만든 뒤 같은 순서)
```

출력은 해상도마다 한 행이고, 끝의 결과 파일 경로 행(`-> ...`) 앞 두 행이 `pageerror N`과 `기대와 다른 상태 N`입니다. 상태별 값은 결과 JSON의 `res`에 있습니다. `--cmp`의 마지막 행은 "새로 잘린 패널 N, 새 내부 스크롤 N, 내부 스크롤 증가 N, 가로 오버플로가 늘어난 상태 N, 세로 오버플로가 늘어난 상태 N"입니다.

### 5-4. 지금 값

Claude 쪽 서버에서 2026-12-10에 측정한 값입니다. "기본 범위"는 지금 배포 화면과 바이트까지 같은 빌드(`origin/main` `429d826`), "넓힌 범위"는 같은 화면 코드에 `--scope all` 자료(`export_app_data.py`, `build_data.py`)를 넣은 빌드입니다. "참고 수정안"은 부록 A의 diff 를 적용해 재조립, 재빌드한 빌드입니다. 여섯 조건(1920x1080, 1366x768, 1280x800, 1280x600, 1366x650, 터치 1280x680)을 모두 측정했고, 네 빌드 모두 페이지 오류(`pageerror`)는 0, 측정하지 못한 상태는 없습니다.

- **요약**(조건마다 `check59.py`가 출력하는 행에서 뽑은 값)

  | 빌드 | 조건 | `flag` / `flagT` / `flg4` | `note` | `noteBad` | 기본화면안내안보임 | `hOver상태` / `cut상태` | 기대와 다른 상태 |
  | --- | --- | --- | --- | --- | --- | --- | --- |
  | 기본 범위 지금 | 1920x1080 | 157 / 445 / 0 | `{'gate': 0, 'market': 0, 'insight': 0, 'sheet': 0}` | 0 | 0 | 0 / 0 | 27 |
  | 기본 범위 지금 | 1366x768 | 157 / 445 / 0 | `{'gate': 0, 'market': 0, 'insight': 0, 'sheet': 0}` | 0 | 0 | 0 / 0 | 27 |
  | 기본 범위 지금 | 1280x800 | 157 / 445 / 0 | `{'gate': 0, 'market': 0, 'insight': 0, 'sheet': 0}` | 0 | 0 | 0 / 0 | 27 |
  | 기본 범위 지금 | 1280x600 | 157 / 445 / 0 | `{'gate': 0, 'market': 0, 'insight': 0, 'sheet': 0}` | 0 | 0 | 0 / 0 | 27 |
  | 기본 범위 지금 | 1366x650 | 157 / 445 / 0 | `{'gate': 0, 'market': 0, 'insight': 0, 'sheet': 0}` | 0 | 0 | 0 / 0 | 27 |
  | 기본 범위 지금 | 1280x680t | 157 / 445 / 0 | `{'gate': 0, 'market': 0, 'insight': 0, 'sheet': 0}` | 0 | 0 | 0 / 0 | 27 |
  | 넓힌 범위 지금 | 1920x1080 | 157 / 445 / 0 | `{'gate': 0, 'market': 0, 'insight': 0, 'sheet': 0}` | 0 | 0 | 0 / 0 | 27 |
  | 넓힌 범위 지금 | 1366x768 | 157 / 445 / 0 | `{'gate': 0, 'market': 0, 'insight': 0, 'sheet': 0}` | 0 | 0 | 0 / 0 | 27 |
  | 넓힌 범위 지금 | 1280x800 | 157 / 445 / 0 | `{'gate': 0, 'market': 0, 'insight': 0, 'sheet': 0}` | 0 | 0 | 0 / 0 | 27 |
  | 넓힌 범위 지금 | 1280x600 | 157 / 445 / 0 | `{'gate': 0, 'market': 0, 'insight': 0, 'sheet': 0}` | 0 | 0 | 0 / 0 | 27 |
  | 넓힌 범위 지금 | 1366x650 | 157 / 445 / 0 | `{'gate': 0, 'market': 0, 'insight': 0, 'sheet': 0}` | 0 | 0 | 0 / 0 | 27 |
  | 넓힌 범위 지금 | 1280x680t | 157 / 445 / 0 | `{'gate': 0, 'market': 0, 'insight': 0, 'sheet': 0}` | 0 | 0 | 0 / 0 | 27 |
  | 기본 범위 참고 수정안 | 1920x1080 | 0 / 0 / 0 | `{'gate': 7, 'market': 4, 'insight': 5, 'sheet': 7}` | 0 | 0 | 0 / 0 | 0 |
  | 기본 범위 참고 수정안 | 1366x768 | 0 / 0 / 0 | `{'gate': 7, 'market': 4, 'insight': 5, 'sheet': 7}` | 0 | 0 | 0 / 0 | 0 |
  | 기본 범위 참고 수정안 | 1280x800 | 0 / 0 / 0 | `{'gate': 7, 'market': 4, 'insight': 5, 'sheet': 7}` | 0 | 0 | 0 / 0 | 0 |
  | 기본 범위 참고 수정안 | 1280x600 | 0 / 0 / 0 | `{'gate': 7, 'market': 4, 'insight': 5, 'sheet': 7}` | 0 | 0 | 0 / 0 | 0 |
  | 기본 범위 참고 수정안 | 1366x650 | 0 / 0 / 0 | `{'gate': 7, 'market': 4, 'insight': 5, 'sheet': 7}` | 0 | 0 | 0 / 0 | 0 |
  | 기본 범위 참고 수정안 | 1280x680t | 0 / 0 / 0 | `{'gate': 7, 'market': 4, 'insight': 5, 'sheet': 7}` | 0 | 0 | 0 / 0 | 0 |
  | 넓힌 범위 참고 수정안 | 1920x1080 | 0 / 0 / 0 | `{'gate': 7, 'market': 4, 'insight': 5, 'sheet': 7}` | 0 | 0 | 0 / 0 | 0 |
  | 넓힌 범위 참고 수정안 | 1366x768 | 0 / 0 / 0 | `{'gate': 7, 'market': 4, 'insight': 5, 'sheet': 7}` | 0 | 0 | 0 / 0 | 0 |
  | 넓힌 범위 참고 수정안 | 1280x800 | 0 / 0 / 0 | `{'gate': 7, 'market': 4, 'insight': 5, 'sheet': 7}` | 0 | 0 | 0 / 0 | 0 |
  | 넓힌 범위 참고 수정안 | 1280x600 | 0 / 0 / 0 | `{'gate': 7, 'market': 4, 'insight': 5, 'sheet': 7}` | 0 | 0 | 0 / 0 | 0 |
  | 넓힌 범위 참고 수정안 | 1366x650 | 0 / 0 / 0 | `{'gate': 7, 'market': 4, 'insight': 5, 'sheet': 7}` | 0 | 0 | 0 / 0 | 0 |
  | 넓힌 범위 참고 수정안 | 1280x680t | 0 / 0 / 0 | `{'gate': 7, 'market': 4, 'insight': 5, 'sheet': 7}` | 0 | 0 | 0 / 0 | 0 |

- **고치기 전 빌드와 비교**(`check59.py --cmp <지금> <참고 수정안>`, 같은 범위끼리)

  | 범위 | 조건 | 새로 잘린 패널 | 새 내부 스크롤 | 내부 스크롤 증가 | 가로 오버플로 증가 | 세로 오버플로 증가 |
  | --- | --- | --- | --- | --- | --- | --- |
  | 기본 범위 | 1920x1080 | 0 | 0 | 14 | 0 | 0 |
  | 기본 범위 | 1366x768 | 0 | 0 | 14 | 0 | 0 |
  | 기본 범위 | 1280x800 | 0 | 0 | 14 | 0 | 0 |
  | 기본 범위 | 1280x600 | 0 | 0 | 14 | 0 | 0 |
  | 기본 범위 | 1366x650 | 0 | 0 | 14 | 0 | 0 |
  | 기본 범위 | 1280x680t | 0 | 0 | 14 | 0 | 0 |
  | 넓힌 범위 | 1920x1080 | 0 | 0 | 14 | 0 | 0 |
  | 넓힌 범위 | 1366x768 | 0 | 0 | 14 | 0 | 0 |
  | 넓힌 범위 | 1280x800 | 0 | 0 | 14 | 0 | 0 |
  | 넓힌 범위 | 1280x600 | 0 | 0 | 14 | 0 | 0 |
  | 넓힌 범위 | 1366x650 | 0 | 0 | 14 | 0 | 0 |
  | 넓힌 범위 | 1280x680t | 0 | 0 | 14 | 0 | 0 |

- **두 탭 기본 화면의 안내와 `#z-center` 내부 스크롤**(px, 지금 → 참고 수정안. 안내는 모든 조건에서 화면 안에 보입니다(`noteOut` 0). 페이지 세로 오버플로(`vOver`)는 낮은 높이와 터치 조건에서 페이지 스크롤로 정상이고 지금과 같습니다)

  | 범위 | 조건 | `gate:default` | `market:default` | `market:renew` | 페이지 `vOver` |
  | --- | --- | --- | --- | --- | --- |
  | 기본 범위 | 1920x1080 | 266 → 295 | 228 → 228 | 0 → 0 | 0 → 0 |
  | 기본 범위 | 1366x768 | 580 → 609 | 294 → 294 | 98 → 98 | 0 → 0 |
  | 기본 범위 | 1280x800 | 531 → 560 | 113 → 113 | 0 → 0 | 0 → 0 |
  | 기본 범위 | 1280x600 | 628 → 657 | 210 → 210 | 50 → 50 | 120 → 120 |
  | 기본 범위 | 1366x650 | 628 → 657 | 342 → 342 | 146 → 146 | 70 → 70 |
  | 기본 범위 | 1280x680t | 628 → 657 | 210 → 210 | 50 → 50 | 40 → 40 |
  | 넓힌 범위 | 1920x1080 | 266 → 295 | 228 → 228 | 0 → 0 | 0 → 0 |
  | 넓힌 범위 | 1366x768 | 580 → 609 | 294 → 294 | 98 → 98 | 0 → 0 |
  | 넓힌 범위 | 1280x800 | 531 → 560 | 113 → 113 | 0 → 0 | 0 → 0 |
  | 넓힌 범위 | 1280x600 | 628 → 657 | 210 → 210 | 50 → 50 | 120 → 120 |
  | 넓힌 범위 | 1366x650 | 628 → 657 | 342 → 342 | 146 → 146 | 70 → 70 |
  | 넓힌 범위 | 1280x680t | 628 → 657 | 210 → 210 | 50 → 50 | 40 → 40 |

- **상태별 `.flag` / `.flag-t` 수**(1920x1080. `.cvp-flg`, `.cvh-flg`는 모든 빌드와 상태에서 0입니다). 위쪽 탭 링의 인수기준 비교 탭 삼각형 1개가 요약 탭 밖의 모든 상태에 들어 있습니다. `pick`과 `flow` 상태는 선택한 상태들의 합이고 선택한 수를 괄호에 적었습니다.

  | 상태 | 기본 범위 지금 | 넓힌 범위 지금 | 기본 범위 참고 수정안 | 참고 수정안의 안내(`data-src-note`) |
  | --- | --- | --- | --- | --- |
  | `brief:default` | 1 / 0 | 1 / 0 | 0 / 0 | 없음 |
  | `brief:legend` | 1 / 1 | 1 / 1 | 0 / 0 | 없음 |
  | `brief:text` | 2 / 0 | 2 / 0 | 0 / 0 | 없음 |
  | `market:default` | 1 / 0 | 1 / 0 | 0 / 0 | market 1 |
  | `market:legend` | 1 / 1 | 1 / 1 | 0 / 0 | market 1 |
  | `market:renew` | 4 / 0 | 4 / 0 | 0 / 0 | market 1 |
  | `market:pick` (3) | 12 / 10 | 12 / 10 | 0 / 0 | market 1 |
  | `gate:default` | 1 / 0 | 1 / 0 | 0 / 0 | gate 1 |
  | `gate:legend` | 1 / 1 | 1 / 1 | 0 / 0 | gate 1 |
  | `gate:flow` (80) | 80 / 400 | 80 / 400 | 0 / 0 | gate 1 |
  | `gate:node` (1) | 1 / 2 | 1 / 2 | 0 / 0 | gate 1 |
  | `gate:point` (1) | 1 / 1 | 1 / 1 | 0 / 0 | gate 1 |
  | `gate:modal` | 13 / 1 | 13 / 1 | 0 / 0 | gate 1 |
  | `cover:default` | 1 / 0 | 1 / 0 | 0 / 0 | 없음 |
  | `cover:legend` | 1 / 1 | 1 / 1 | 0 / 0 | 없음 |
  | `cover:pick` (1) | 1 / 0 | 1 / 0 | 0 / 0 | 없음 |
  | `cover:modal` | 1 / 0 | 1 / 0 | 0 / 0 | 없음 |
  | `insight:default` | 5 / 5 | 5 / 5 | 0 / 0 | insight 1, sheet 1 |
  | `insight:legend` | 5 / 6 | 5 / 6 | 0 / 0 | insight 1, sheet 1 |
  | `insight:pick` (1) | 5 / 5 | 5 / 5 | 0 / 0 | insight 1 |
  | `insight:jump` | 5 / 5 | 5 / 5 | 0 / 0 | insight 1, sheet 1 |
  | `insight:print` | 0 / 1 | 0 / 1 | 0 / 0 | sheet 1 |
  | `insight:unpick` | 5 / 4 | 5 / 4 | 0 / 0 | insight 1, sheet 1 |
  | `graph:default` | 1 / 0 | 1 / 0 | 0 / 0 | 없음 |
  | `e9ef50:gate:modal` | 8 / 1 | 8 / 1 | 0 / 0 | gate 1 |
  | `e9ef50:insight:default` | 0 / 0 | 0 / 0 | 0 / 0 | sheet 1 |
  | `e9ef50:insight:print` | 0 / 0 | 0 / 0 | 0 / 0 | sheet 1 |

- **안내를 둔 뒤의 잘림과 오버플로**: 참고 수정안 빌드에서 여섯 조건, 두 범위 모두 안내 요소의 `noteBad`가 0이고(빨간색 아님, 잘림 없음, 가로로 넘치지 않음), 두 탭 기본 화면의 안내는 화면 안에 보이며(`noteOut` 0), `hOver`와 `cut`이 모든 상태에서 0입니다. `--cmp`로 고치기 전 빌드와 비교하면 새로 잘린 패널, 새 내부 스크롤, 가로와 세로 오버플로 증가가 모두 0입니다.
  - "내부 스크롤 증가"는 이미 스크롤되던 패널의 스크롤 양이 늘어난 것입니다. 인수기준 비교 탭의 `#z-center`는 모든 조건에서 지금도 스크롤되고(266~628px) 안내 한 행만큼 29px 늘어납니다. 영업 인사이트 탭의 `#z-center`는 안내 3번만큼 26~27px, 비교 요약지 미리 보기(`#ev-unselected`)는 안내 4번이 새로 들어가는 상태(`insight:unpick`, `e9ef50:insight:default`)에서 21~42px 늘어납니다.
  - 고객군과 시장 탭은 안내가 갱신 유형 필터와 같은 행에 들어가 `#z-center` 스크롤 양이 모든 조건에서 지금과 같습니다(예: 1920x1080 228px, 1280x600 210px).
  - 페이지 세로 오버플로(`vOver`)는 1280x600 120px, 1366x650 70px, 터치 1280x680 40px, 나머지 0으로 지금과 같습니다(낮은 높이와 터치 조건의 페이지 스크롤).
- **비교 요약지의 A4 한 장 측정**(`#ins-over`): 기본 기준 종형은 모든 조건과 두 범위에서 지금 "A4 한 장 안(약 89%)", 참고 수정안 "A4 한 장 안(약 86%)"입니다. `EPOST_P500132_e9ef50`은 안내 4번이 새로 들어가지만 고치기 전과 참고 수정안 모두 "A4 한 장 안(약 94%)"입니다.
- **측정하지 않은 조건**: 폭 1280px 미만, 세로 화면(1024x1366 터치, 380x800 터치)은 측정하지 않았습니다. Claude가 검수에서 `shoot.py`로 확인합니다(3절 2번).

### 5-5. 확인 명령

1. `python proto_src/console4/gen_cover.py --assemble`, `python proto_src/console4/build.py`. 고친 내용을 커밋한 뒤 다시 실행해도 `git status`에 변경이 없어야 합니다.
2. 5-3절의 `check59.py`(기본 범위, 1920x1080과 1280x600): 2-4절의 끝내는 기준 1.
3. `python proto_src/console4/terms_check.py --built`: 0건.
4. 2-4절의 끝내는 기준 4의 `git diff`와 `git grep`.
5. 넓힌 범위 빌드, 고치기 전 빌드와의 `--cmp`, 여섯 조건 측정, `shoot.py` 9개 해상도 점검, 다른 탭의 화면 상태 비교, `graph_check.py`, `python -m pytest -q`는 생략합니다(Claude가 검수에서 실행합니다).

## 6. 기록과 PR 글

- `docs/antigravity_log.md` 맨 아래에 "2026-12-XX 요청 59: 원문 확인 표시를 보기별 안내로 변경" 절을 추가합니다. 이전 절은 지우지 않습니다. 짧게 적습니다.
  - 고친 방법, 고친 파일, 부록 A의 참고 수정안과 다르게 한 것과 이유.
  - `check59.py` 두 해상도의 요약 행과 `pageerror`, `기대와 다른 상태` 행.
  - 용어 검사 결과, 끝내는 기준 4의 `git grep` 결과, 커밋한 뒤 재조립과 재빌드한 `git status`.
- PR 글에는 위 요약, 안내 네 곳의 캡처(1920x1080, 고친 뒤만. 인수기준 비교 탭과 고객군과 시장 탭의 기본 화면, 영업 인사이트 탭의 인수기준 차이 분류와 비교 요약지 미리 보기), 3절의 "알림에 대한 의견"을 적습니다.

## 부록 A. 참고 수정안 diff

2절의 참고 수정안입니다. 요청 58의 PR 머지(`429d826`) 뒤 `proto_src/console4/`의 손으로 쓰는 파일 여섯(`core.js`, `tab1.js`, `tab2.js`, `tab3.js`, `tab4.src.js`, `tab5.js`)에 대한 것이고 커밋하지 않았습니다. `git apply --check`로 `429d826`에 적용되는 것을 확인했습니다(문맥 행 1개로 줄인 diff 입니다). 적용한 뒤 `gen_cover.py --assemble`과 `build.py`를 실행하면 5-4절의 "참고 수정안" 값이 나옵니다. 그대로 옮겨도 되고 더 나은 방법을 써도 됩니다.

- 문구 키 넷(`srcNoteGate`, `srcNoteMarket`, `srcNoteInsight`, `srcNoteSheet`)을 `flagDefault` 바로 아래에 두었습니다.
- 안내 1번은 `renderStage`가 그리는 `.gtf-stage`의 첫 자식으로 두었습니다. 상세 표 모달의 `gt-flagn` 문단은 지웠습니다.
- 안내 2번은 갱신 유형 필터가 있는 도구 행(`.mk-top-ctrl`)의 첫 자식으로 두고 `margin-right:auto`로 왼쪽에 붙였습니다. 범례 패널에는 두지 않았습니다.
- 영업 인사이트 안내(3번)는 `catHTML`에서 `cat === '관문 차이' && shown.length`일 때만 그립니다. 목적 필터를 바꾸면 `refreshList`가 `catHTML`을 다시 부르므로 따로 고칠 것이 없습니다.
- 요약지 안내(4번)는 조건 없이 유의사항 목록의 한 항목(`<li data-src-note="sheet">`)으로 둡니다. `flagN` 계산과 `insTalkNoticeNoFlag`는 지웠습니다.

```diff
diff --git a/proto_src/console4/core.js b/proto_src/console4/core.js
index d7dc1bf..549ce23 100644
--- a/proto_src/console4/core.js
+++ b/proto_src/console4/core.js
@@ -159,3 +159,6 @@
     flagDefault: '사업방법서 원문 확인 필요',
-    flagShort: '원문 확인',
+    srcNoteGate: '이 탭의 인수기준은 사업방법서에서 추출한 값이며 원문 쪽 번호가 없습니다. 영업 자료에 활용하기 전에 사업방법서의 해당 조항과 대조해 확인하세요.',
+    srcNoteMarket: '가입 가능 여부는 각 사 사업방법서의 인수기준에서 추출한 값입니다. 영업 자료에 활용하기 전에 원문과 대조해 확인하세요.',
+    srcNoteInsight: `${TERM.catGate} 항목은 사업방법서에서 추출한 값으로 작성했습니다. 영업 자료에 활용하기 전에 원문과 대조해 확인하세요.`,
+    srcNoteSheet: `이 ${TERM.talk}의 인수기준과 ${TERM.catGate} 항목은 사업방법서에서 추출한 값입니다. 영업 자료에 활용하기 전에 원문과 대조해 확인하세요.`,
 
@@ -178,3 +181,2 @@
     lgUnknown: '검수 대기이거나 자료가 아직 없는 구간(빗금)',
-    lgFlag: '화면에 표시한 값이 사업방법서 원문과 같은지 사람이 확인해야 합니다',
     lgSel: '현재 선택한 항목으로, 상세 패널과 가는 선으로 연결됩니다',
@@ -477,3 +479,2 @@
     gtQColAgeTpl: '가입나이({sex})',
-    gtQFlagNote: ' 항목은 사업방법서에서 추출한 값이며 원문 쪽 번호가 없으므로, 사업방법서 해당 조항과 직접 대조해 확인하세요.',
     gtPtsHeadTpl: `${TERM.catGate} {n}건`,
@@ -865,4 +866,2 @@
     insTalkNoticeUnderwrite: `가입 여부는 청약 후 인수심사로 결정됩니다. 이 ${TERM.talk}는 인수심사를 대신하지 않습니다.`,
-    insTalkNoticeFlagTpl: '원문 확인이 필요한 항목 {n}건은 사업방법서 원문과 대조한 뒤 활용하세요.',
-    insTalkNoticeNoFlag: `이 ${TERM.talk}에는 원문 확인이 필요한 항목이 없습니다.`,
     insTalkNoticeRefTpl: '안내 문장은 기본 조건({ref})과 수집한 공시 문서를 바탕으로 작성했습니다.',
@@ -1906,10 +1905,2 @@
   const FLAG_TEXT = COPY.flagDefault;
-  function flag(text) {
-    const t = text || cp('flagDefault');
-    return `<span class="flag" role="img" aria-label="${esc(t)}" data-tip="${esc(t)}" title="${esc(t)}"><i></i></span>`;
-  }
-  function flagText(text) {
-    const t = text || cp('flagDefault');
-    return `<span class="flag-t"><span class="tri" aria-hidden="true"><i></i></span><span>${esc(t)}</span></span>`;
-  }
   function scope(kind) {
@@ -2147,3 +2138,3 @@
 
-  const UI = { esc, fmt, firstSentence, t: cp, IC, verdict, flag, flagText, FLAG_TEXT, scope, fullScopeTag, tag, name, title, big, ring, drawRings, countUp, hbar, btn, table, RCHEV, band, eq, fadeBand, cells, MAP_CLS, swatch, chevSel, stepper, help, legendBtn, registerLegend, notes };
+  const UI = { esc, fmt, firstSentence, t: cp, IC, verdict, FLAG_TEXT, scope, fullScopeTag, tag, name, title, big, ring, drawRings, countUp, hbar, btn, table, RCHEV, band, eq, fadeBand, cells, MAP_CLS, swatch, chevSel, stepper, help, legendBtn, registerLegend, notes };
   const TXT = { josa, fixJosa, hasFinal, shortName, sameSummary, orgShort, orgSector, vname, vkind, vinfo, sinceText, sexText, stateWhy, pageText, PAGE_WHY, ORG_ORDER, PEER_ORGS, ORG_SHORT, firstSentence };
@@ -2663,3 +2654,2 @@
         max: Math.max(1, gaTotal), segs: [{ v: gaOnly, cls: 'gold' }, { v: gaBoth, cls: '' }],
-        flag: bGa && bGa['원문대조'] ? (bGa['원문대조글'] || cp('flagDefault')) : '',
         fullBadge: false,
@@ -2672,3 +2662,2 @@
         max: daMax, segs: [{ v: daVal, cls: '' }],
-        flag: bDa && bDa['원문대조'] ? (bDa['원문대조글'] || cp('flagDefault')) : '',
         fullBadge: daFullBadge,
@@ -2681,3 +2670,2 @@
         max: Math.max(1, raTot || 1), segs: [{ v: raCmp, cls: '' }],
-        flag: bRa && bRa['원문대조'] ? (bRa['원문대조글'] || cp('flagDefault')) : '',
         fullBadge: false,
@@ -2690,3 +2678,2 @@
         max: Math.max(1, maVal || 1), segs: [{ v: maGold, cls: 'gold' }, { v: Math.max(0, maVal - maGold), cls: '' }],
-        flag: bMa && bMa['원문대조'] ? (bMa['원문대조글'] || cp('flagDefault')) : '',
         fullBadge: false,
@@ -2700,3 +2687,2 @@
         max: 1, segs: [],
-        flag: '',
         fullBadge: false,
@@ -2977,3 +2963,3 @@
       return `<button class="rtab" type="button" role="tab" id="tab-${id}" data-rtab="${id}" aria-selected="${on}" tabindex="${on ? 0 : -1}">
-        <span class="rt-ring">${m.flag ? flag(m.flag) : ''}${rtabRingSVG(m, false)}${m.numHTML ? `<span class="rt-num num">${m.numHTML}</span>` : ''}</span>
+        <span class="rt-ring">${rtabRingSVG(m, false)}${m.numHTML ? `<span class="rt-num num">${m.numHTML}</span>` : ''}</span>
         <span class="rt-txt"><span class="rt-name"><span>${esc(m.name)}</span>${badge}</span>${sub}</span>
@@ -4091,3 +4077,2 @@
           text: firstSentence(row['문장']),
-          flag: row['원문대조'] ? (row['원문대조글'] || cp('flagDefault')) : '',
         };
@@ -4305,3 +4290,2 @@
       <dt>${verdict('unknown')}</dt><dd>${esc(cp('lgUnknown'))}</dd>
-      <dt>${flagText(cp('flagShort'))}</dt><dd>${esc(cp('lgFlag'))}</dd>
       <dt>${scope('all')}</dt><dd>${esc(cp('lgScopeAll'))}</dd>
diff --git a/proto_src/console4/tab1.js b/proto_src/console4/tab1.js
index 1c09fef..bbedea0 100644
--- a/proto_src/console4/tab1.js
+++ b/proto_src/console4/tab1.js
@@ -38,3 +38,2 @@
       <dt>${ui.IC.only}</dt><dd>${esc(t('homeLgRed'))}</dd>
-      <dt>${ui.flagText(t('flagShort'))}</dt><dd>${esc(t('lgFlag'))}</dd>
     </dl>`);
@@ -392,3 +391,2 @@
       return `<button type="button" class="hm-grp" id="tab-${id}" data-rtab="${id}" data-aim="rect" tabindex="${idx === 0 ? 0 : -1}">
-        ${m.flag ? ui.flag(m.flag) : ''}
         <div class="hm-head">
@@ -428,3 +426,2 @@
           <button type="button" class="hp-hit" data-go="${esc(go.tab)}"${go.grp ? ` data-grp="${esc(go.grp)}"` : ''} aria-label="${esc(`${nm}: ${b['문장']}`)}"></button>
-          ${b['원문대조'] ? ui.flag(b['원문대조글']) : ''}
           <span class="hp-no num"><span class="z">0</span>${idx + 1}</span>
diff --git a/proto_src/console4/tab2.js b/proto_src/console4/tab2.js
index 594bc40..4110b5d 100644
--- a/proto_src/console4/tab2.js
+++ b/proto_src/console4/tab2.js
@@ -44,3 +44,2 @@ App.registerTab((function () {
       <dt>${ui.IC.pin}</dt><dd>${esc(t('mkLgRed'))}</dd>
-      <dt>${ui.flagText(t('flagShort'))}</dt><dd>${esc(t('lgFlag'))}</dd>
     </dl>`);
@@ -215,3 +214,2 @@ App.registerTab((function () {
         const numStr = (isNoData && cc.total > 0 && cc.unknown === cc.total) ? t('mkUnknownSym') : fmt(cc.openAny);
-        const needFlag = cell && cell['라벨'] === '우리 간편만 열림';
         const partNote = cc.partialOnly ? ` (${t('mkPartialOnlyMark')})` : '';
@@ -228,3 +226,2 @@ App.registerTab((function () {
         trackParts.push(`<button type="button" class="mk-ring ${stateCls}" data-pick="${esc(pk)}" data-toggle="1" data-aim="circle"${isNoData ? ' data-nodata="1" aria-disabled="true"' : ''} data-grid-r="${rIdx}" data-grid-c="${cIdx}" data-tip="${esc(tip)}" data-tip-title="${esc(tipTitle)}" data-tip-sub="${esc(tipSub)}" data-tip-chip="${chipKind}" aria-pressed="false" aria-label="${esc(tip)}" style="--d:${(rIdx * 4 + cIdx) * 10}ms">
-          ${needFlag ? ui.flag() : ''}
           ${cellRingSVG(cc)}
@@ -249,2 +246,3 @@ App.registerTab((function () {
       <div class="mk-top-ctrl">
+        <p class="note" data-src-note="market" style="margin:0 auto 0 0">${esc(t('srcNoteMarket'))}</p>
         <div class="mk-ren-box">
@@ -305,3 +303,3 @@ App.registerTab((function () {
     const docs = (p['근거'] || []).map(g => ui.tag(`${txt.orgShort((txt.vinfo(g['종형ID']) || {})['기관코드'] || '')} ${txt.pageText(g['문서'], g['쪽'])}`, '', 'doc')).join(' ');
-    return `<li><span class="tag">${esc(p['세부이름'] || p['분류'])}</span> ${p['원문대조'] ? ui.flagText(p['원문대조글']) : ''}<p>${esc(p['문장'])}</p>${docs ? `<div style="margin-top:4px;display:flex;flex-wrap:wrap;gap:4px">${docs}</div>` : ''}${hd ? `<p class="note">${esc(hd)}</p>` : ''}</li>`;
+    return `<li><span class="tag">${esc(p['세부이름'] || p['분류'])}</span><p>${esc(p['문장'])}</p>${docs ? `<div style="margin-top:4px;display:flex;flex-wrap:wrap;gap:4px">${docs}</div>` : ''}${hd ? `<p class="note">${esc(hd)}</p>` : ''}</li>`;
   }
@@ -343,3 +341,2 @@ App.registerTab((function () {
     });
-    const anyFlag = scopedPts.some(id => S['포인트'][id] && S['포인트'][id]['원문대조']) || cell['라벨'] === '우리 간편만 열림';
 
@@ -358,3 +355,2 @@ App.registerTab((function () {
       ${gateOnly.length ? `<p class="note" style="margin-top:4px">${esc(txt.peerNamesEtc(gateOnly.map(x => `${x['이름']} - ${x['안내']}`), 2))}</p>` : ''}
-      ${anyFlag ? `<p style="margin-top:6px">${ui.flagText()}</p>` : ''}
       <div style="margin-top:10px;display:flex;flex-wrap:wrap;gap:6px">
diff --git a/proto_src/console4/tab3.js b/proto_src/console4/tab3.js
index 03f2f72..e0a6224 100644
--- a/proto_src/console4/tab3.js
+++ b/proto_src/console4/tab3.js
@@ -25,3 +25,2 @@ App.registerTab((function () {
       <dt><i class="cq m-ours" aria-hidden="true"></i></dt><dd>${esc(t('gtLgOurs'))}</dd>
-      <dt>${ui.flagText(t('flagShort'))}</dt><dd>${esc(t('lgFlag'))}</dd>
     </dl>`);
@@ -293,2 +292,3 @@ App.registerTab((function () {
     center.innerHTML = `<div class="gtf-stage${flowRows.length > 8 ? ' is-dense' : ''}" id="gt-flow-stage">
+      <p class="note" data-src-note="gate" style="margin:0">${esc(t('srcNoteGate'))}</p>
       <div class="gtf-axis-head" data-main-axis="1">
@@ -452,3 +452,3 @@ App.registerTab((function () {
     return `<tr${vid === c.baseId ? ' class="gt-base"' : ''}>
-      <td class="gt-qn" data-cp="${esc(`${txt.orgShort(f['회사'])} ${vk(vid)}`)}">${ui.flag()}<b>${esc(txt.orgShort(f['회사']))}</b> ${esc(vk(vid))}${vid === c.baseId ? ' ' + ui.tag(t('gtTagBase')) : ''}</td>
+      <td class="gt-qn" data-cp="${esc(`${txt.orgShort(f['회사'])} ${vk(vid)}`)}"><b>${esc(txt.orgShort(f['회사']))}</b> ${esc(vk(vid))}${vid === c.baseId ? ' ' + ui.tag(t('gtTagBase')) : ''}</td>
       ${simple ? cell(`<span class="num">${esc(q.months)}</span>${esc(t('gtMonthUnit'))}`, `${q.months}${t('gtMonthUnit')}`) : cell(gen, genTxt)}
@@ -479,3 +479,2 @@ App.registerTab((function () {
       <button type="button" class="lrow-hit" aria-pressed="false" aria-label="${esc(t('gtEvidenceAriaTpl', { name: p['세부이름'] || App.label(p['분류']) }))}"></button>
-      ${p['원문대조'] ? ui.flag(p['원문대조글'] || ui.FLAG_TEXT) : ''}
       <div class="selbar gt-pth">${ui.tag(p['세부이름'] || App.label(p['분류']))}${now ? ui.scope('now') : ui.scope('base')}</div>
@@ -500,3 +499,2 @@ App.registerTab((function () {
         <tbody>${rows}</tbody></table></div>
-      <p class="gt-flagn">${ui.flagText()}${esc(t('gtQFlagNote'))}</p>
       <div class="gt-pts">
@@ -814,3 +812,3 @@ App.registerTab((function () {
 
-      body += sec(t('gtFlowSecAttr'), `<p>${ui.flagText()}</p><dl class="kv" style="margin-top:6px">
+      body += sec(t('gtFlowSecAttr'), `<dl class="kv" style="margin-top:6px">
         ${periodLine}
@@ -834,3 +832,3 @@ App.registerTab((function () {
           const p = S['포인트'][id];
-          return `<li><span class="tag">${esc(p['세부이름'] || App.label(p['분류']))}</span> ${p['원문대조'] ? ui.flagText(p['원문대조글']) : ''}<p>${esc(p['문장'])}${c.peerScope !== 'all' ? ' ' + ui.fullScopeTag() : ''}</p></li>`;
+          return `<li><span class="tag">${esc(p['세부이름'] || App.label(p['분류']))}</span><p>${esc(p['문장'])}${c.peerScope !== 'all' ? ' ' + ui.fullScopeTag() : ''}</p></li>`;
         }).join('')}</ul>`
@@ -878,3 +876,3 @@ App.registerTab((function () {
     let body = sec('', `<p>${t('gtNodeStateLeadTpl', { cond: esc(condText()), state: esc(stT), only: k === 'only' ? esc(t('gtNodeOnlyNote')) : '' })}</p>${why.length ? `<ul class="evl">${why.map(w => `<li>${esc(w)}</li>`).join('')}</ul>` : ''}${f['관문전용'] ? `<p class="note">${esc(t('gtNodeGateOnlyNote'))}</p>` : ''}`);
-    body += sec(t('gtNodeSecQ'), simple ? `<p>${ui.flagText()}</p><dl class="kv">
+    body += sec(t('gtNodeSecQ'), simple ? `<dl class="kv">
         <dt>${esc(t('gtQColOpinion'))}</dt><dd class="num">${esc(q.months)}${esc(t('gtMonthUnit'))}${f['고지소견범위'] ? ` (${esc(f['고지소견범위'])})` : ''}</dd>
@@ -888,3 +886,3 @@ App.registerTab((function () {
         ${segs.map(s => `<dt class="num">${s.lo}~${s.hi}${esc(t('condAgeUnit'))}</dt><dd class="num">${esc(man(s.max))}${s.pend ? esc(t('gtNodeLimWaitSuffix')) : ''}</dd>`).join('')}</dl>
-      ${!span ? `<p class="note">${esc(txt.stateWhy(f['회사'], '나이 자료 없음'))}</p>` : ''}${span ? `<p>${ui.flagText()}</p>` : ''}`);
+      ${!span ? `<p class="note">${esc(txt.stateWhy(f['회사'], '나이 자료 없음'))}</p>` : ''}`);
     body += sec(t('gtNodeSecStruct'), `<dl class="kv"><dt>${esc(t('gtNodeRenewDt'))}</dt><dd>${esc(f['갱신'] || '')}${f['갱신주기'] ? ` ${esc(f['갱신주기'])}${esc(t('gtYearUnit'))}` : ''}</dd><dt>${esc(t('gtNodeRefundDt'))}</dt><dd>${esc(f['환급'] || '')}</dd></dl>${structDiff ? `<p class="note">${esc(txt.josa(t('gtNodeStructDiffTpl', { base: vk(c.baseId), ren: bi['갱신'], ref: bi['환급'] }), '와'))}${esc(t('gtNodeDiffSuffix'))}</p>` : ''}`);
@@ -901,3 +899,3 @@ App.registerTab((function () {
     const scBadge = c && c.peerScope !== 'all' ? ' ' + ui.fullScopeTag() : '';
-    let body = sec('', `<p>${esc(p['문장'])}${scBadge}</p>${p['원문대조'] ? `<p>${ui.flagText(p['원문대조글'] || ui.FLAG_TEXT)}</p>` : ''}`);
+    let body = sec('', `<p>${esc(p['문장'])}${scBadge}</p>`);
     body += sec(t('gtPtSecScope'), `${head ? `<p class="note">${esc(head)}${scBadge}</p>` : ''}${p['구조다름'] ? `<p class="note">${ui.tag(t('gtPtDiffStructTag'))}${esc(t('gtPtDiffStructNote'))}</p>` : ''}`);
diff --git a/proto_src/console4/tab4.src.js b/proto_src/console4/tab4.src.js
index 48e0e23..0c6633b 100644
--- a/proto_src/console4/tab4.src.js
+++ b/proto_src/console4/tab4.src.js
@@ -23,3 +23,2 @@ ui.registerLegend('cover', 'legendVerdictTitle', () => `<p class="note" style="m
     <dt>${ui.verdict('none')}</dt><dd>${esc(t('cvLgNone'))}</dd>
-    <dt>${ui.flagText(App.t('flagShort'))}</dt><dd>${esc(App.t('lgFlag'))}</dd>
   </dl>`);
@@ -559,3 +558,2 @@ function buildZoomedHTML(c, m, B, curStep, pageIdx, pIdxs, totPeerOrgs, rawPeerO
         const passFilter = matchesCoverFilter(rm);
-        const hasFlag = r.pts.some(p => p['원문대조'] && (c.peerScope === 'all' || (p['관련기관코드'] || []).some(o => pSet.has(o))));
         const pk = `s:${r.sid}`;
@@ -569,3 +567,3 @@ function buildZoomedHTML(c, m, B, curStep, pageIdx, pIdxs, totPeerOrgs, rawPeerO
         return `<button type="button" class="cvp-slot is-mob-row${rm.oursHas ? '' : ' is-miss'}${passFilter ? '' : ' is-filtered-out'}" style="--pd:${Math.min(260, idxInPage * 9)}ms" data-layers="${layerVec}" data-pick="${esc(pk)}" data-sid="${esc(r.sid)}" data-toggle="1" data-aim="rect"${isNoData ? ' data-nodata="1" aria-disabled="true"' : ''} data-tip-title="${esc(fullNm)}" data-tip-sub="${esc(`${grp.dom} / ${ownDesc}`)}"${tipChipsAttr} aria-pressed="false" aria-label="${esc(aria)}">
-          <span class="cvh-nm-wrap">${hasFlag ? '<i class="cvh-flg" aria-hidden="true"></i>' : ''}<span class="cvp-lbl">${esc(fullNm)}</span></span>
+          <span class="cvh-nm-wrap"><span class="cvp-lbl">${esc(fullNm)}</span></span>
           <span class="cvh-bar-col"><span class="cvp-bar" data-link-pt="1" data-aim-box="1">${horizShapeHTML(rm)}</span><span class="cvh-sub">${esc(ownDesc)}</span></span>
@@ -639,3 +637,2 @@ function buildZoomedHTML(c, m, B, curStep, pageIdx, pIdxs, totPeerOrgs, rawPeerO
       const pil = stackedShapeHTML(rm, barW, effMaxBarH, lay.minBarH);
-      const hasFlag = r.pts.some(p => p['원문대조'] && (c.peerScope === 'all' || (p['관련기관코드'] || []).some(o => pSet.has(o))));
       const pk = `s:${r.sid}`;
@@ -652,3 +649,2 @@ function buildZoomedHTML(c, m, B, curStep, pageIdx, pIdxs, totPeerOrgs, rawPeerO
           <span class="cvp-stem" aria-hidden="true"><i class="cvp-dia"></i></span>
-          ${hasFlag ? '<i class="cvp-flg" aria-hidden="true"></i>' : ''}
           <span class="cvp-bar" data-link-pt="1" data-aim-box="1">${pil.html}</span>
@@ -1922,3 +1918,3 @@ function rowEvidence(c, sid, mode) {
   const scopedPts = c.peerScope === 'all' ? row.pts : row.pts.filter(p => (p['관련기관코드'] || []).some(o => pSet.has(o)));
-  const pts = scopedPts.map(p => `<li>${ui.tag(App.label(p['분류']))} ${p['원문대조'] ? ui.flagText(p['원문대조글']) : ''}<p>${esc(p['문장'])}${scBadge}</p>${p['주의'] && !(p['문장'] || '').includes(p['주의']) ? `<p class="note">주의: ${esc(p['주의'])}${scBadge}</p>` : ''}</li>`).join('');
+  const pts = scopedPts.map(p => `<li>${ui.tag(App.label(p['분류']))}<p>${esc(p['문장'])}${scBadge}</p>${p['주의'] && !(p['문장'] || '').includes(p['주의']) ? `<p class="note">주의: ${esc(p['주의'])}${scBadge}</p>` : ''}</li>`).join('');
   const cauEv = mode === 'caution' ? scopedCau.flatMap(x => (x['근거'] || []).filter(g => g['종형ID'] === c.baseId || c.peerScope === 'all' || pSet.has(orgOf(g['종형ID']))).map(g => `<li><b>${esc(orgN(g['종형ID']))}</b> ${ui.tag(txt.pageText(g['문서'], g['쪽']))} ${g['구분'] ? ui.tag(g['구분']) : ''} <span>${esc(fixG(g['급부명'] || ''))}</span></li>`)).join('') : '';
@@ -2361,6 +2357,5 @@ function tableRows(c) {
     }
-    const flag = r.pts.some(p => p['원문대조'] && (c.peerScope === 'all' || (p['관련기관코드'] || []).some(o => pSet.has(o)))) ? ui.flag() : '';
     if (manyOrgs) {
       html += `<tr class="pick" data-pick="s:${esc(r.sid)}" tabindex="0" aria-label="${esc(`${stdN(r.sid)}. 근거 보기`)}">
-        <td class="cv-n">${flag}<span class="nm">${esc(stdN(r.sid))}</span><span class="sub">${esc(r.type)}</span></td>
+        <td class="cv-n"><span class="nm">${esc(stdN(r.sid))}</span><span class="sub">${esc(r.type)}</span></td>
         ${colIdxs.map(k => compCell(r, k, m.cols[k])).join('')}
@@ -2369,3 +2364,3 @@ function tableRows(c) {
       html += `<tr class="pick" data-pick="s:${esc(r.sid)}" tabindex="0" aria-label="${esc(`${stdN(r.sid)}. 근거 보기`)}">
-        <td class="cv-n">${flag}<span class="nm">${esc(stdN(r.sid))}</span><span class="sub">${esc(r.type)}</span></td>
+        <td class="cv-n"><span class="nm">${esc(stdN(r.sid))}</span><span class="sub">${esc(r.type)}</span></td>
         ${colIdxs.map(k => compCell(r, k, m.cols[k])).join('')}
diff --git a/proto_src/console4/tab5.js b/proto_src/console4/tab5.js
index b528f8d..e110c1b 100644
--- a/proto_src/console4/tab5.js
+++ b/proto_src/console4/tab5.js
@@ -94,3 +94,2 @@ App.registerTab((function () {
     const cau = cautionOf(c, p);
-    const flag = p['원문대조'] ? ui.flag(p['원문대조글'] || ui.FLAG_TEXT) : '';
     const scBadge = c.peerScope !== 'all' ? ' ' + ui.fullScopeTag() : '';
@@ -101,3 +100,3 @@ App.registerTab((function () {
     return `<li class="lrow ins-it" data-pick="p:${esc(p['포인트ID'])}" data-aim="rect">
-      <button type="button" class="lrow-hit" aria-pressed="false" aria-label="${esc(`${cLab}, ${titleLong(p)}. 근거 보기`)}"></button>${flag}
+      <button type="button" class="lrow-hit" aria-pressed="false" aria-label="${esc(`${cLab}, ${titleLong(p)}. 근거 보기`)}"></button>
       <div class="ins-ih selbar">
@@ -110,3 +109,3 @@ App.registerTab((function () {
       ${p['주의'] && !(p['문장'] || '').includes(p['주의']) ? `<p class="ins-w">주의: ${esc(p['주의'])}${scBadge}</p>` : ''}
-      <div class="ins-m">${(p['근거'] || []).map(evChip).join('')}${p['원문대조'] ? ui.flagText(p['원문대조글'] || ui.FLAG_TEXT) : ''}</div>
+      <div class="ins-m">${(p['근거'] || []).map(evChip).join('')}</div>
       ${h && h !== groupHead ? `<p class="ins-hd">${esc(h)}${scBadge}</p>` : ''}
@@ -209,2 +208,3 @@ App.registerTab((function () {
         <h2 id="ins-cat-${i}-h"><span class="ins-no num">0${i + 1}</span><span>${esc(cLab)}</span>${purpNote}</h2></div>${revActs}</div>
+      ${cat === '관문 차이' && shown.length ? `<p class="note" data-src-note="insight" style="margin:0 0 6px">${esc(t('srcNoteInsight'))}</p>` : ''}
       ${groupHead ? `<p class="ins-gh">${esc(groupHead)}${c.peerScope !== 'all' ? ' ' + ui.fullScopeTag() : ''}</p>` : ''}
@@ -313,3 +313,2 @@ App.registerTab((function () {
     const n = groups.reduce((a, g) => a + g.xs.length, 0);
-    const flagN = groups.reduce((a, g) => a + g.xs.filter(p => p['원문대조']).length, 0);
     const sumPeerIds = sumPeerIdsOf(c);
@@ -335,4 +334,3 @@ App.registerTab((function () {
           ${cautionOf(c, p) ? `<p class="icd-w">주의: ${esc(cautionNote(cautionOf(c, p)))}${scBadge}</p>` : ''}
-          ${p['주의'] && !(p['카드답'] || p['문장'] || '').includes(p['주의']) ? `<p class="icd-w">주의: ${esc(p['주의'])}${scBadge}</p>` : ''}
-          ${p['원문대조'] ? `<p class="icd-f">${ui.flagText(p['원문대조글'] || ui.FLAG_TEXT)}</p>` : ''}</div>`;
+          ${p['주의'] && !(p['카드답'] || p['문장'] || '').includes(p['주의']) ? `<p class="icd-w">주의: ${esc(p['주의'])}${scBadge}</p>` : ''}</div>`;
         }).join('')}`;
@@ -355,3 +353,3 @@ App.registerTab((function () {
         <li>유지 중인 다른 회사 계약의 해지를 권하지 않습니다.</li>
-        <li>${esc(flagN ? t('insTalkNoticeFlagTpl', { n: flagN }) : t('insTalkNoticeNoFlag'))}</li>
+        <li data-src-note="sheet">${esc(t('srcNoteSheet'))}</li>
         <li>${esc(t('insTalkNoticeRefTpl', { ref: `${c.ref['나이']}세 ${txt.sexText(c.ref['성별'])}, ${txt.sinceText(c.ref['이력'])}` }))}</li>
@@ -863,3 +861,3 @@ App.registerTab((function () {
     const sLab = subLabel(p['세부'], p['세부이름']);
-    let body = sec('', `<p>${esc(p['문장'])}${scBadge}</p>${p['원문대조'] ? `<p>${ui.flagText(p['원문대조글'] || ui.FLAG_TEXT)}</p>` : ''}${cau ? `<p>${ui.verdict('diff')}</p><p class="note">${esc(cautionNote(cau))} ${esc(cau['문장'])}${scBadge}</p>` : ''}${p['주의'] && !(p['문장'] || '').includes(p['주의']) ? `<p class="note">주의: ${esc(p['주의'])}${scBadge}</p>` : ''}
+    let body = sec('', `<p>${esc(p['문장'])}${scBadge}</p>${cau ? `<p>${ui.verdict('diff')}</p><p class="note">${esc(cautionNote(cau))} ${esc(cau['문장'])}${scBadge}</p>` : ''}${p['주의'] && !(p['문장'] || '').includes(p['주의']) ? `<p class="note">주의: ${esc(p['주의'])}${scBadge}</p>` : ''}
       ${tableV ? `<p class="note" style="margin-top:8px">담보 비교표의 비교 결과: </p><div class="cv-bds">${tableV}</div>` : ''}${grJump}`);
```
