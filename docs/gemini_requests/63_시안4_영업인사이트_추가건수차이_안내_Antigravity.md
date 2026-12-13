# 요청 63. 영업 인사이트 탭에서 목록 위 추가 건수와 비교 요약지 건수가 다를 때 이유를 알리는 안내 문구 추가 (Antigravity 개발 에이전트용)

**요약**: 영업 인사이트 탭의 목록 위 요약 바는 "비교 요약지에 추가 N건"을, 오른쪽 비교 요약지 머리는 "비교 요약지에 추가한 항목 M건"을 표시합니다. 요약지는 추가한 항목 가운데 요약지 대상 타사(보통 3개사)와 비교한 항목만 포함하므로 두 수가 다를 수 있고, 기본 상태에서도 8건과 7건으로 다릅니다. 화면에는 그 이유가 없습니다. 사용자 지시(2026-12-13)에 따라 두 수가 다를 때만 요약지 머리 바로 아래에 이유를 알리는 안내 문구를 추가합니다. 같은 혼동의 세 번째 수인 시트 모드(폭 1000px 미만) 토스트의 건수도 목록 위 건수와 같게 고칩니다. 화면이 바뀌므로 실무 활용 가이드의 영업 인사이트 그림도 다시 찍습니다. 새 브랜치에서 고칩니다.

- 측정은 Claude 쪽 서버에서 Playwright(Chromium)로 했습니다. 점검 스크립트 `check63.py`의 전문은 부록 B에 있습니다.
- Claude 쪽에서 참고 수정안을 만들어 측정했습니다. diff 는 부록 A에 있습니다(`core.js` 추가 3행, `tab5.js` 추가 16행, 삭제 2행). 그대로 옮겨도 되고 더 나은 방법을 써도 됩니다.
- 코드 행 번호는 `origin/main`(`f7ae3a3`) 기준입니다. 행이 어긋나면 함수 이름과 코드 문구로 찾습니다.
- 이 문서는 `core.js`(문구 키 3개)와 `tab5.js`를 고치고, 재빌드한 화면으로 가이드 그림을 다시 찍습니다(`docs/guide_assets/`의 그림과 `site/guide/index.html`은 캡처 스크립트와 적용 스크립트로만 바꿉니다).

## 사람이 할 일

Antigravity 앱 세션에 이 지시를 넣습니다.

> `git fetch origin` 뒤 `git switch -c antigravity/insight-pick-diff-note origin/main` 으로 브랜치를 만들고 `docs/gemini_requests/63_시안4_영업인사이트_추가건수차이_안내_Antigravity.md` 를 읽어 0절의 시작 조건을 확인한 다음 2절을 고치고 `main` 으로 가는 PR 을 연다. 확인은 재빌드, `check63.py`(고치기 전 빌드와 고친 빌드), 용어 검사(`terms_check.py --built`), 끝내는 기준 4의 `git diff` 와 `git grep` 확인, 가이드 그림의 `proto_src/guide/shoot.py` 와 `apply.py --check`, `apply.py`, 커밋 뒤 재빌드의 `git status` 까지만 하고 `pytest` 전체, 분석 화면 `proto_src/console4/shoot.py` 9개 해상도 점검, `graph_check.py`, 넓힌 범위 빌드와 넓은 조합 측정은 생략한다(Claude 가 검수에서 실행한다). 끝나는 대로 바로 푸시하고 기록은 짧게 적는다. 한도가 다하면 거기까지 푸시하고 기록한다.

---

## 0. 출발 브랜치와 넘기는 방법

1. `git fetch origin` 뒤 `origin/main`에서 브랜치 `antigravity/insight-pick-diff-note`를 만듭니다.
2. 시작 조건: 기준 커밋(`f7ae3a3`)이 `origin/main`에 들어 있어야 합니다. `git merge-base --is-ancestor f7ae3a3 origin/main && echo ok`가 `ok`를 출력하는지 확인합니다. 출력이 없으면 작업을 시작하지 않고 그 사실을 사용자에게 알립니다.
3. `main`에 직접 푸시하지 않습니다. 끝나면 `main`으로 가는 PR을 엽니다.
4. 작업 중에 `origin/main`이 바뀌면 리베이스가 아니라 머지로 받습니다. `docs/antigravity_log.md`가 충돌하면 두 절을 모두 남기고, `site/proto/console4.html`은 충돌을 손으로 해결하지 않고 `python proto_src/console4/build.py`로 재빌드합니다. 가이드 그림과 `site/guide/index.html`이 충돌하면 손으로 해결하지 않고 2-3절의 명령으로 다시 찍어 적용합니다.
5. 고치기 전 빌드는 코드를 고치기 전에 `python proto_src/console4/build.py out/before.html`로 만들어 둡니다(5-3절). 고치기 전 값은 5-4절의 "지금 값"(Claude 쪽 서버에서 측정)과 비교합니다.
6. 한도가 다하면 그때까지 고친 것을 커밋해 푸시하고, PR 글과 `docs/antigravity_log.md`에 어디까지 했는지 적습니다.

## 1. 배경

- **현상**: 영업 인사이트 탭 기본 상태(50세 남성, 이력 없음, 기준 종형 2종(간편가입325), 비교 타사 전체)에서 목록 위 요약 바는 "전체 144건, 비교 요약지에 추가 8건", 오른쪽 비교 요약지 머리는 "비교 요약지에 추가한 항목 7건"입니다. 왜 1건이 다른지 화면 어디에도 나오지 않습니다. 비교 요약지에서 빠진 1건(질병 입원일당)은 목록에 그대로 있고 다른 항목과 같은 모양으로 체크되어 보이며, 그 항목을 해제했다가 다시 추가해도 요약지에는 아무 변화가 없습니다.
- **원인(코드)**: 두 수는 서로 다른 집합을 셉니다.
  - 목록 위 N: `tab5.js` 85~88행 `pickedCount(c)`. 지금 비교 타사 범위의 포인트(`pts(c)`) 가운데 선택한 것 전부입니다. 표시는 553행(`#ins-picked-n`, 문구 키 `insTopSumPickedPrefix`, `core.js` 881행).
  - 요약지 M: `tab5.js` 284~296행 `cardItems(c)`의 합계. 선택한 포인트 가운데 `비교종형ID`의 회사가 요약지 대상 타사(`sumPeerOrgsOf(c)`, 225행)에 하나라도 드는 것만 남깁니다. 표시는 `cardPanel`(360~369행)의 366행(`#ins-card-picked-n`, 문구 키 `insTalkPickedLabel`, `core.js` 873행).
  - 따라서 N - M은 "선택했지만 비교한 회사가 모두 요약지 대상 타사 밖인 항목"의 수입니다. 기본 선택(자료의 `기준별.먼저.카드`)은 비교 타사 전체의 포인트를 대상으로 하고 요약지 대상 타사를 고려하지 않으므로 기본 상태에서도 차이가 납니다.
- **세 번째 수(시트 모드 토스트)**: 폭 1000px 미만이나 세로 화면(시트 모드)에서 항목을 체크하거나 해제하면 토스트 "비교 요약지에 추가했습니다({n}건)", "비교 요약지에서 제외했습니다({n}건)"가 나옵니다(`tab5.js` 709행, 문구 키 `insToastAddedCntTpl`, `insToastRemovedCntTpl`, `core.js` 882~883행). 이 건수는 `pickSet(c).size`(선택 집합 전체)라서 지금 비교 타사 범위 밖의 선택까지 셉니다. 비교 타사 범위가 생명보험사이고 기준 종형이 여섯 번째일 때 목록 위 7건인데 재추가 토스트는 8건, 해제 토스트는 목록 위 6건인데 7건입니다.
- **측정표 요약**(Claude 쪽 측정, 1920x1080, 기본 조건): 기준 종형 10개 x 비교 타사 범위 셋(전체, 생명보험사, 손해보험사) 30개 조합 가운데 두 수가 다른 조합이 19개, 같은 조합이 11개입니다. 차이는 조합당 1~2건입니다. 직접 선택 범위에서는 요약지 대상 타사가 선택한 회사 전부라서 두 수가 늘 같습니다. 나이, 성별, 이력 같은 조건은 차이에 영향이 없습니다. 조합별 값은 5-4절의 표에 있습니다.

| 범위 | 두 수가 다른 기준 종형(N/M) | 같은 기준 종형 |
| --- | --- | --- |
| 전체 | 1, 2, 3, 5, 6, 8, 9번(모두 8/7) | 4, 7, 10번(8/8) |
| 생명보험사 | 1, 2, 3, 5번(8/7), 8, 9, 10번(8/6) | 4, 7번(8/8), 6번(7/7) |
| 손해보험사 | 1, 2, 3, 6번(7/6), 8번(5/4) | 4, 5번(7/7), 7번(8/8), 9, 10번(5/5) |

- **사용자 결정(2026-12-13)**: 두 수가 다른 이유를 화면에서 알 수 있게 안내 문구를 추가합니다. 기본 선택 규칙과 요약지 구성 규칙은 바꾸지 않습니다.
- **함께 고치는 것(Claude 판단, 사용자에게 알림)**: 같은 혼동을 일으키는 세 번째 수인 시트 모드 토스트의 건수를 목록 위 건수와 같게 고칩니다.

## 2. 고칠 것

### 2-1. 안내 문구 추가

**위치**

- `tab5.js` `cardPanel`(360~369행)에서 요약지 머리의 건수 문단(`<p class="ins-cn">`, 366행) 바로 아래 형제 요소로, 요약지 본문 `${cardHTML(c)}`(367행) 앞에 둡니다. DOM으로는 `#ev-unselected .ins-cw` 안, `#insight-card` 밖입니다(선택자 `#ev-unselected .ins-cw > p.note[data-talk-gap]`).
- `.ins-cn`의 flex 행 안에 넣지 않습니다. Claude 쪽 측정에서 행 안에 넣으면 1520x950에서 "기본 선택으로" 버튼과 A4 표시(`#ins-over`)가 다음 행으로 넘어가(`.ins-cn` 높이 28px에서 76px) 요약지 머리가 바뀌었습니다. 바로 아래 형제로 두면 그 행은 그대로입니다.
- `#insight-card` 밖이므로 인쇄(`#print-root`), 비교 요약지 복사 글(`copyCard`), A4 한 장 비율 계산(`checkPages`)에 들어가지 않습니다. 세 곳 모두 `#insight-card`의 복제본만 씁니다.

**표시 조건과 갱신**

- n = `pickedCount(c)`, m = `cardPanel`이 이미 계산한 요약지 건수(`cardItems(c)` 합계, 366행에 표시하는 수)입니다. n과 m이 다를 때만 안내 요소를 넣고, 같으면 빈 문자열을 돌려줘 요소를 아무것도 넣지 않습니다.
- 체크, 비교 타사 범위 변경, 기준 종형 변경 때는 기존 경로(체크는 `updateRightPreviewWithToggle` 444행에서 `renderDefaultRight` 390행을 거쳐 `cardPanel`)로 요약지 머리가 다시 그려지므로 따로 갱신 코드를 두지 않습니다.

**문구 키와 전문**(`core.js` 문구 표, `insTalkPickedLabel`(873행) 바로 아래에 새 키 3개)

| 키 | 문구(원본 그대로) | 쓰는 곳 |
| --- | --- | --- |
| `insTalkGapTpl` | `` `목록에서 추가한 {n}건 가운데 {k}건은 ${TERM.talk}에 포함하지 않았습니다(포함하지 않은 항목: {titles}).` `` | 첫 문장. 늘 씁니다 |
| `insTalkGapPeerTpl` | `` `${TERM.talk}에는 {names} {m}개사와 비교한 항목만 포함합니다.` `` | 둘째 문장. 요약지 대상 타사가 1개사 이상일 때만 첫 문장 뒤에 공백 하나를 두고 이어 씁니다 |
| `insTalkGapMoreTpl` | `'{names} 외 {n}건'` | 포함하지 않은 항목이 3건을 넘을 때의 제목 나열 |

- "비교 요약지"는 화면 용어 상수 `TERM.talk`(`core.js` 34행)로 넣습니다. 글자로 직접 쓰면 빌드의 용어 검사(확정 이름 직접 기재)에 걸립니다.
- 기존 `peerNamesEtc`("{names} 등 {total}개사")는 회사 이름용 형식이라 항목 제목에 맞지 않아 `insTalkGapMoreTpl`을 새로 둡니다.
- 둘째 문장을 별도 키로 나눈 것은 요약지 대상 타사가 0개사일 때 둘째 문장을 생략하기 위해서입니다. 다만 요약지 대상 타사가 0개사가 되는 것은 직접 선택 범위에서 회사를 모두 해제할 때뿐이고 그때는 `pts(c)`도 비어 n = m = 0이라 안내가 나오지 않습니다(Claude 쪽에서 7개사를 모두 해제해 측정: 안내 0개). 이 분기는 방어용입니다.
- 기본 상태(1920x1080)의 실제 문장: "목록에서 추가한 8건 가운데 1건은 비교 요약지에 포함하지 않았습니다(포함하지 않은 항목: 질병 입원일당). 비교 요약지에는 한화생명, 삼성화재, 메리츠화재 3개사와 비교한 항목만 포함합니다."

**값 계산**

| 자리 | 값 |
| --- | --- |
| `{n}` | `fmt(pickedCount(c))` |
| `{k}` | `fmt(n - m)` |
| `{titles}` | 포함하지 않은 항목의 제목. `pts(c)` 가운데 `pickSet(c)`에 들고 `cardItems(c)`의 항목(`포인트ID`)에 없는 것을 `pts(c)` 순서대로 `titleOf(p)`(63행)로 구해 쉼표(`, `)로 잇습니다. 3건을 넘으면 앞 2건과 `insTalkGapMoreTpl`(`{n}`은 `fmt(전체 건수 - 2)`) |
| `{names}` | `sumPeerOrgsOf(c).map(txt.orgShort)`를 쉼표(`, `)로 잇습니다 |
| `{m}` | `fmt(sumPeerOrgsOf(c).length)`. 요약지 대상 타사 수입니다(표시 조건의 m, 곧 요약지 건수와 다른 값입니다) |

- 숫자는 기존 `fmt`, 글자는 `esc`를 거칩니다(참고 수정안은 두 문장을 이은 전체 글을 `esc` 한 번으로 처리합니다. 제목과 회사 이름을 따로 `esc`하고 다시 전체를 `esc`하면 이중 처리가 되므로 한 번만 합니다).
- 문구에 고정 숫자를 넣지 않습니다(8건, 7건은 예시입니다).
- 새 자료 필드를 읽지 않습니다. 위 값은 모두 `tab5.js`가 이미 쓰는 함수로 구합니다.

**요소와 스타일**

- 요소: `<p class="note" data-talk-gap="1" style="margin:0 0 10px;word-break:keep-all">…</p>`.
- 기존 `note` 클래스(`style.css` 908행, 13px, `--ink-1`)만 씁니다. 새 CSS 규칙, 새 색, 새 글자 크기를 추가하지 않고 CSS 파일은 고치지 않습니다. `style` 속성에는 여백과 줄바꿈 규칙(`word-break:keep-all`)만 씁니다.
- 줄바꿈 규칙: `.note`에는 `word-break` 지정이 없어 한글 어절 중간에서도 줄이 바뀝니다. 같은 영역의 이웃 안내(`tab5.css`의 `.ins-ref`, `.ins-gh`, `.ins-hd`, 요약지의 `.icd-sm` 등)는 `word-break:keep-all`이므로 새 안내도 `style` 속성에 같은 값을 줍니다. Claude 쪽 측정(기본 상태)에서 `word-break:keep-all` 없이 넣으면 1280x800, 1280x600, 터치 1280x680에서 "않았습니|다(포함", 1366x768과 1366x650에서 "않았습니다(포|함하지", 1520x950에서 "3개사|와"처럼 어절 중간에서 줄이 바뀌었습니다. `keep-all`을 준 뒤에는 열한 가지 해상도의 기본 상태와 가장 긴 안내 상태에서 어절 중간 줄바꿈이 0입니다(5-4절). 다만 Chromium은 `keep-all`에서도 여는 괄호 앞에서 줄을 바꿀 수 있어("않았습니다|(포함하지", "진단비|(폐렴") 점검 스크립트는 다음 줄이 여는 괄호로 시작하는 곳을 어절 경계로 봅니다(부록 B의 (g)).
- `data-talk-gap`은 점검 스크립트가 찾는 표식이고 CSS 규칙이 없습니다. 이름을 바꾸면 부록 B의 점검 스크립트가 찾지 못하므로 바꾸지 않습니다.
- 보조 기술: 요청 59의 안내 문장(`p.note[data-src-note]`)과 같이 `role`과 `aria` 속성을 붙이지 않은 평문 `<p>`로 둡니다. `aria-hidden` 조상 안에 넣지 않습니다.
- 빌드가 부르는 용어 검사(`terms_check.py`)와 `check_authored`(가운뎃점 나열, 엠대시, "~됨" 압축 등)를 통과해야 합니다. 참고 수정안의 문구는 그대로 통과했습니다. 문구를 고쳐서 검사에 걸리면 `terms_check.py`와 `ALLOWED_PHRASES`를 고치지 말고 뜻을 유지하는 최소 수정으로 통과시킨 뒤 무엇을 바꿨는지 PR 글에 적습니다. 새 문구에 "담은", "뺀", "{m}곳", "바꿀", "고른", "카드", "줄" 같은 낱말을 쓰면 걸립니다.

### 2-2. 시트 모드 토스트의 건수

- `tab5.js` 709행(체크 change 처리의 시트 모드 분기) 토스트 두 곳의 `fmt(sel.size)`를 `fmt(pickedCount(c))`로 바꿉니다. 목록 위 요약 바와 같은 수가 됩니다.
- 넓은 화면의 토스트(건수 없음)와 문구 키(`insToastAddedCntTpl`, `insToastRemovedCntTpl`)는 바꾸지 않습니다.
- 고치기 전과 고친 뒤(Claude 쪽 측정, 900x800과 380x800 같음):

| 조작 | 고치기 전 토스트 | 고친 뒤 토스트 | 목록 위 건수 |
| --- | --- | --- | --- |
| 전체 범위 첫 기준 종형, 요약지에 포함되지 않은 항목(질병 입원일당) 해제 | (7건) | (7건) | 7 |
| 같은 항목 재추가 | (8건) | (8건) | 8 |
| 생명보험사 범위 여섯 번째 기준 종형, 목록의 첫 체크 항목 해제 | (7건) | (6건) | 6 |
| 같은 항목 재추가 | (8건) | (7건) | 7 |

### 2-3. 가이드 그림 다시 찍기

화면이 바뀌어 실무 활용 가이드의 영업 인사이트 그림이 달라지므로, 2-1과 2-2를 고쳐 재빌드한 `site/proto/console4.html`로 요청 61의 2부와 같은 방법으로 그림과 핀 상자를 갱신합니다.

```bash
python proto_src/guide/shoot.py           # 기본값: --html site/proto/console4.html --out out/guide_shots
python proto_src/guide/apply.py --check   # 쓰지 않고 바뀔 핀 문구만 출력
python proto_src/guide/apply.py           # docs/guide_assets 의 그림과 site/guide/index.html 의 images, coords 를 쓴다
git status --short docs/guide_assets site/guide
```

- 준비는 요청 61의 6절과 같습니다(Playwright의 Chromium, webp를 지원하는 Pillow).
- 그림과 `site/guide/index.html`, `docs/guide_assets/`는 이 두 스크립트로만 바꾸고 손으로 고치지 않습니다. 13장을 모두 찍어야 적용 스크립트가 통과합니다(`--only`로 일부만 찍으면 그림 목록이 달라 멈춥니다).
- 가이드의 글(`docs/실무활용_가이드.md`, `site/guide/index.html`의 `guide-json` 안 `data` 문장)은 고치지 않습니다. 안내 문구에 맞춘 글은 Claude가 머지할 때 맞춥니다.
- 적용 스크립트는 13장을 모두 덮어쓰지만 바이트가 같은 그림은 `git status`에 나오지 않습니다. 바이트가 달라진 그림만 커밋되는 것이 정상입니다.
- 바뀔 것으로 예상하는 그림(Claude 쪽에서 고치기 전 빌드와 참고 수정안 빌드를 같은 환경에서 찍어 비교한 결과):
  - `guide_06_insight_talk`: 오른쪽 패널에 안내가 생겨 비교 요약지(`#insight-card`)가 아래로 내려갑니다. 핀 3번(`#insight-card`) 상자가 y 30.78%에서 38.40%로, h 66.91%에서 59.29%로 바뀝니다. 다른 핀과 `guide_06_zones` 상자는 같습니다.
  - `guide_06b_insight_missing`: 오른쪽 패널에 같은 비교 요약지가 보여 그림이 바뀝니다. 핀 상자(05 분류 목차 행, 가운데 목록)는 같습니다.
  - 나머지 11장은 PNG와 webp가 바이트까지 같았습니다. 핀 문구는 바뀌지 않습니다(`apply.py --check`가 `바꾼 핀 문구 0개`).
- 그래서 `git status --short docs/guide_assets site/guide`에는 `docs/guide_assets/guide_06_insight_talk.webp`, `docs/guide_assets/guide_06b_insight_missing.webp`, `site/guide/index.html` 세 파일이 나오는 것이 기대값입니다. 다른 그림도 바뀌어 나오면 요청 61 이후 Chromium이나 글꼴 렌더링 같은 실행 환경이 달라진 것일 수 있습니다. 그 그림도 같은 실행에서 찍은 것이므로 그대로 커밋하고, 바뀐 그림 이름을 PR 글에 적습니다.
- 이 그림은 Claude 쪽 서버에서 찍지 않고 Antigravity 쪽에서 찍습니다. Claude 쪽 서버에서 찍으면 글자가 저장소 그림보다 가늘게 렌더링돼, 두 장만 바꾸면 가이드 안에서 그 두 장만 글자 굵기가 달라 보이기 때문입니다.

### 2-4. 끝내는 기준

1~5는 Antigravity가 확인해 PR 글에 적고, 6은 Claude가 검수에서 합니다. 명령은 5-3절에 있습니다.

1. 고친 빌드에 `--before out/before.html`을 주고 실행한 `check63.py`의 항목 행 (a)~(i)가 모두 `실패 0`이고, 마지막 행이 `실패 0`, 종료 코드 0입니다. `기본 상태 안내 문장(1920x1080)` 행이 2-1절의 기본 상태 문장과 같습니다. 고치기 전 빌드(`out/before.html`)는 마지막 행이 `실패 36`입니다((a) 6, (c) 1, (d) 19, (h) 10. 5-4절). 고치기 전 빌드의 값이 5-4절과 다르면(화면 자료가 갱신된 경우) 두 출력을 PR 글에 적습니다.
2. `python proto_src/console4/terms_check.py --built`의 출력이 `원본 검사: console4 0건, graph 0건, 빌드 HTML 0건`입니다.
3. 고친 내용을 커밋한 뒤 `python proto_src/console4/build.py`를 다시 실행해도 `git status`에 변경이 없습니다.
4. 범위 확인:
   - `git diff origin/main --stat`에 4절의 수정 가능 파일만 있습니다.
   - `git diff origin/main -- proto_src/console4/ | grep -E '^\+' | grep -ciE 'font-size|fontSize|#[0-9a-f]{3,8}\b|rgba?\(|hsla?\('`의 출력이 0입니다(참고 수정안은 0. 안내 요소의 `style` 속성에는 여백과 줄바꿈 규칙(`word-break:keep-all`)만 허용하고, 이 값은 위 검색에 걸리지 않습니다. 이때 `grep -c`가 종료 코드 1을 내는 것은 정상입니다).
   - `git diff origin/main -- proto_src/console4/core.js | grep -cE '^\+\s+[A-Za-z]+:'`의 출력이 3입니다(새 문구 키 3개. 이름은 바꿔도 됩니다).
   - `git grep -n "sel.size" -- proto_src/console4/tab5.js`의 출력이 없습니다.
   - `git diff origin/main --stat -- 'proto_src/console4/*.css' proto_src/console4/tpl.html proto_src/console4/terms_check.py`의 출력이 없습니다.
5. 가이드 그림: `python proto_src/guide/shoot.py`의 마지막 행이 `그림 13장, 핀 49개, 찾지 못한 핀 0, 페이지 오류 0`, `python proto_src/guide/apply.py --check`가 `그림 13장, 핀 49개, 바꾼 핀 문구 0개 (--check: 쓰지 않음)`, `python proto_src/guide/apply.py`가 `그림 13장, 핀 49개, 바꾼 핀 문구 0개`입니다. `out/guide_shots/guide_06_insight_talk.png`를 열어 오른쪽 패널의 요약지 머리 아래에 안내 문구가 보이는지 눈으로 봅니다.
6. (Claude 검수) `python -m pytest -q` 실패 0(낮은 높이와 터치 조건의 잘림 테스트 포함), 분석 화면 `proto_src/console4/shoot.py` 9개 해상도 점검, `graph_check.py`, 넓힌 범위 빌드와 폭 380~1920px, 세로 화면, 터치 조건의 넓은 조합 측정, 직접 선택 범위의 여러 조합, 가이드 화면의 핀 확인 스크린샷.

## 3. 알림 (고치지 않아도 됩니다)

고치지 않아도 되고, 의견이 있으면 PR 글의 "알림에 대한 의견"에 적습니다. 코드에 넣으려면 먼저 PR 글에 제안으로 적습니다(사용자와 정합니다).

1. **목록 행의 체크 표시**: 요약지에 포함되지 않은 항목도 목록에서는 다른 항목과 같은 체크 표시, 라벨("비교 요약지에 추가"), `aria-label`을 씁니다. 이번에는 요약지 머리의 안내에 그 항목 제목을 적는 것으로 정했고, 목록 행에 꼬리표를 붙이는 것은 하지 않습니다.
2. **재추가 때 요약지에 변화가 없음**: 포함되지 않는 항목을 다시 추가하면 목록 위 건수만 늘고 요약지 본문은 그대로입니다(추가 뒤 요약지 항목으로 스크롤하는 처리가 대상 요소를 찾지 못해 아무것도 하지 않습니다, `tab5.js` 478~490행). 이번 수정 뒤에는 안내가 다시 나타나 이유를 알 수 있습니다. 스크롤 처리는 바꾸지 않습니다.
3. **기본 선택 규칙**: 차이의 근본 원인은 기본 선택(자료의 `기준별.먼저.카드`, `src/postlife/site/sales.py`)이 요약지 대상 타사를 고려하지 않는 것입니다. 사용자 결정으로 이번에는 바꾸지 않습니다.
4. **목록 복사와 요약 복사**: 목록 복사(`copyList`)는 요약지에 포함되지 않은 선택 항목도 "추가"로 내보내고, 요약 복사(`copySummary`)는 "비교 요약지에 추가 N건"으로 목록 위 건수를 씁니다. 바꾸지 않습니다.
5. **안내 문구 안의 가운뎃점**: 포함하지 않은 항목 제목에 자료의 담보 이름 "뇌·심장질환 진단비"가 그대로 들어갑니다(전체 범위와 생명보험사 범위의 아홉 번째 기준 종형). 원본 문구가 아니라 자료 글자라 빌드 검사에 걸리지 않고, 다른 화면에서도 같은 이름을 씁니다. 담보 이름의 괄호가 안내의 괄호 안에 겹쳐 보이는 경우(예: 생명보험사 범위 아홉 번째 기준 종형의 "(포함하지 않은 항목: 특정심장질환 진단비(통합), 뇌·심장질환 진단비)")도 자료의 이름 그대로라 바꾸지 않습니다. 담보 이름 안에 쉼표가 있는 경우(예: "심장염증, 류마티스심장질환 진단비", "영상 검사비(CT, MRI, PET)")에는 제목을 나열하는 쉼표와 섞여 보일 수 있습니다. 30개 조합의 기본 선택에서는 나오지 않았고, 이것도 자료의 이름 그대로 둡니다.
6. **"외 N건" 표기**: 30개 조합에서는 포함하지 않은 항목이 최대 2건이라 나오지 않았습니다. Claude 쪽에서 생명보험사 범위 첫 기준 종형에 범위 밖 항목 3건을 더 체크해 11건 대 7건을 만들어 "(포함하지 않은 항목: 고지 범위 상이, 고액암 진단비 외 2건)"으로 나오는 것을 확인했습니다.
7. **낮은 높이의 요약지 머리**: 1280x600에서는 요약지 머리에서 A4 표시가 다음 행으로 넘어갑니다. 고치기 전에도 같은 기존 동작입니다.
8. **시트 모드의 첫 화면**: 폭 900px과 380px(시트 모드)에서는 요약지가 목록 아래에 있어 기본 상태 첫 화면에는 안내가 보이지 않습니다. "비교 요약지 보기" 버튼으로 내려가면 보입니다(점검 스크립트의 (h)가 이 순서로 확인합니다).
9. **가이드의 글**: `docs/실무활용_가이드.md` 156행 불릿(요약지 대상 타사 3곳 설명)과 `guide-json`의 같은 설명에 안내 문구를 반영하는 것은 Claude가 머지할 때 합니다.
10. **타사 이름의 반복**: 새 안내의 둘째 문장("비교 요약지에는 … m개사와 비교한 항목만 포함합니다")은 요약지 본문의 기존 안내("요약지에 담은 타사: …", `insTalkPeerPickTpl`)와 같은 타사 이름을 한 화면에 한 번 더 보여 줍니다. 안내만 읽어도 이유를 알 수 있게 일부러 타사 이름을 반복한 것입니다. 기존 안내 문구는 용어 검사 허용 목록(`ALLOWED_PHRASES`)에 문구 전체로 등록돼 있어 이번에 고치지 않습니다.

## 4. 고치지 않을 것, 수정할 수 있는 파일과 금지 파일

- **고치지 않을 것**: 기본 선택 규칙, 요약지 구성 규칙(`cardItems`, `sumPeerOrgsOf`, 요약지 대상 타사 선정), 기존 요약지 타사 안내(`peerPickNoteHTML`, `insTalkPeerPickTpl`. 문구 전체가 `ALLOWED_PHRASES`에 등록돼 있어 한 글자라도 바꾸면 빌드가 멈춥니다), 목록 위 요약 바와 넓은 화면 토스트의 문구, 인쇄, 비교 요약지 복사, 목록 복사, 요약 복사, A4 한 장 비율 계산, 3절의 알림 항목.
- **수정 가능**: `proto_src/console4/core.js`(문구 키), `proto_src/console4/tab5.js`, 빌드 산출물 `site/proto/console4.html`(`python proto_src/console4/build.py`로만), 가이드 그림 `docs/guide_assets/*.webp`와 `site/guide/index.html`(`proto_src/guide/shoot.py`와 `apply.py`로만), 기록 `docs/antigravity_log.md`.
- **수정 금지**: 화면 자료(`proto_src/console4/*.json`), `core.js`와 `tab5.js` 밖의 JS 전부(`tab1.js`~`tab4.js`, `tab4.src.js`, `tab6.js`), CSS 전부(`style.css`, `tab*.css`. 새 안내의 스타일은 `tab5.js`가 만드는 요소의 `style` 속성에 여백과 줄바꿈 규칙(`word-break:keep-all`)만 둡니다), `tpl.html`, 점검 도구(`graph_check.py`, `proto_src/console4/shoot.py`, `terms_check.py`와 `ALLOWED_PHRASES`)와 그 기준값, `proto_src/guide/shoot.py`, `proto_src/guide/apply.py`, `proto_src/console4/API.md`(Claude가 머지 때 필요하면 고칩니다), `docs/실무활용_가이드.md`와 `guide-json`의 `data`, `src/`, `scripts/`, `tests/`, `data/`, `docs/`(기록 파일과 가이드 그림 제외), `site/`의 다른 파일. 점검 스크립트, 고치기 전 빌드, 캡처 산출물, 측정 결과는 저장소 밖(`out/`, git 제외 폴더)에 두고 커밋하지 않습니다.

## 5. 확인 방법

명령은 bash 기준입니다. PowerShell에서는 `export PYTHONPATH=src` 대신 `$env:PYTHONPATH='src'`, `mkdir -p out` 대신 `New-Item -ItemType Directory -Force out`을 씁니다.

### 5-1. 빌드

```bash
export PYTHONPATH=src
mkdir -p out
python proto_src/console4/build.py
```

- 고치기 전에 실행하면 `git status`에 변경이 없어야 합니다. Claude 쪽 서버에서 `origin/main`(`f7ae3a3`) 그대로 빌드한 결과는 커밋된 화면 파일과 바이트까지 같았습니다(19,170,771바이트).
- `tab4.src.js`를 고치지 않으므로 재조립(`gen_cover.py --assemble`)은 하지 않아도 됩니다.

### 5-2. 스크립트 준비

- 부록 B의 전문을 `out/check63.py`로 저장합니다. Playwright(Chromium)만 쓰고, 외부 요청 없이 로컬 HTML을 `file://`로 엽니다. 저장소 루트에서 실행합니다.
- 항목 (a)~(i)의 내용은 스크립트 첫머리의 설명에 있습니다. 항목마다 `(x) …: 실패 N` 한 행을 출력하고 실패가 있으면 그 아래에 상태를 적습니다. 그 뒤에 `기본 상태 안내 문장(1920x1080)` 행, `토스트` 행, 결과 파일 경로 행(`-> …`, `--out`을 줄 때)이 나오고, 마지막 행이 `실패 N`입니다. 실패가 있으면 종료 코드 1입니다.
- `--before`를 주면 같은 상태를 고치기 전 빌드에서도 만들어 A4 한 장 비율 표시, 요약지 본문 글자, 잘린 패널, 내부 가로 스크롤을 비교합니다. 고친 빌드에는 `--before`를 주고 실행합니다.

### 5-3. 실행 예

```bash
export PYTHONPATH=src
mkdir -p out
git merge-base --is-ancestor f7ae3a3 origin/main && echo ok

# 코드를 고치기 전에 고치기 전 빌드를 만든다(origin/main 의 화면 파일과 같은 바이트)
python proto_src/console4/build.py out/before.html

# 2-1, 2-2 를 고친 뒤
python proto_src/console4/build.py
python out/check63.py out/before.html --out out/c63_before.json                              # 고치기 전: 마지막 행 실패 36
python out/check63.py site/proto/console4.html --before out/before.html --out out/c63_after.json   # 고친 뒤: 마지막 행 실패 0
python proto_src/console4/terms_check.py --built

# 2-3 가이드 그림
python proto_src/guide/shoot.py
python proto_src/guide/apply.py --check
python proto_src/guide/apply.py
git status --short docs/guide_assets site/guide

# 끝내는 기준 4
git diff origin/main --stat
git diff origin/main -- proto_src/console4/ | grep -E '^\+' | grep -ciE 'font-size|fontSize|#[0-9a-f]{3,8}\b|rgba?\(|hsla?\('
git diff origin/main -- proto_src/console4/core.js | grep -cE '^\+\s+[A-Za-z]+:'
git grep -n "sel.size" -- proto_src/console4/tab5.js
git diff origin/main --stat -- 'proto_src/console4/*.css' proto_src/console4/tpl.html proto_src/console4/terms_check.py

# 커밋한 뒤
python proto_src/console4/build.py && git status --short   # 변경 없음
```

- `check63.py`는 Claude 쪽 서버에서 고친 빌드와 `--before`로 한 번에 약 3분 8초 걸렸습니다(여섯 해상도, 범위 셋 x 기준 종형 10개, 시트 모드 두 폭을 차례로 엽니다).
- 가이드 캡처(`proto_src/guide/shoot.py`)는 Claude 쪽 서버에서 약 40초 걸렸습니다.

### 5-4. 지금 값

Claude 쪽 서버에서 2026-12-13에 이 문서의 명령으로 측정했습니다(`origin/main` `f7ae3a3`). "고치기 전"은 `origin/main` 그대로 빌드한 화면(19,170,771바이트, sha256 앞 16글자 `ede29d1b1b2f5600`), "참고 수정안"은 부록 A를 적용해 빌드한 화면(19,172,178바이트, `88e9297030d4227e`. 주석이나 문구를 바꾸면 값이 달라집니다)입니다.

`check63.py`, 고치기 전 빌드(`--before` 없이):

```text
(a) 여섯 해상도 기본 상태의 안내와 값 일치: 실패 6
     1920x1080 기본: 목록 위 8, 요약지 7인데 보이는 안내 0개
     1366x768 기본: 목록 위 8, 요약지 7인데 보이는 안내 0개
     1280x800 기본: 목록 위 8, 요약지 7인데 보이는 안내 0개
     1280x600 기본: 목록 위 8, 요약지 7인데 보이는 안내 0개
     1366x650 기본: 목록 위 8, 요약지 7인데 보이는 안내 0개
     1280x680t 기본: 목록 위 8, 요약지 7인데 보이는 안내 0개
(b) 두 수가 같은 상태에서 안내 없음: 실패 0
(c) 해제하면 없어지고 다시 추가하면 나옴: 실패 1
     재추가 뒤: 목록 위 8, 요약지 7인데 보이는 안내 0개
(d) 범위 셋 x 기준 종형 10개의 안내 일치: 실패 19
     scan:all:1: 목록 위 8, 요약지 7인데 보이는 안내 0개
     scan:all:2: 목록 위 8, 요약지 7인데 보이는 안내 0개
     scan:all:3: 목록 위 8, 요약지 7인데 보이는 안내 0개
     scan:all:5: 목록 위 8, 요약지 7인데 보이는 안내 0개
     scan:all:6: 목록 위 8, 요약지 7인데 보이는 안내 0개
     scan:all:8: 목록 위 8, 요약지 7인데 보이는 안내 0개
     scan:all:9: 목록 위 8, 요약지 7인데 보이는 안내 0개
     scan:life:1: 목록 위 8, 요약지 7인데 보이는 안내 0개
     scan:life:2: 목록 위 8, 요약지 7인데 보이는 안내 0개
     scan:life:3: 목록 위 8, 요약지 7인데 보이는 안내 0개
     scan:life:5: 목록 위 8, 요약지 7인데 보이는 안내 0개
     scan:life:8: 목록 위 8, 요약지 6인데 보이는 안내 0개
     ... 외 7건
(e) 요약지 밖, 인쇄와 복사 글에 없음, A4 표시 같음: 실패 0
(f) 요약지 본문 글자 같음: 실패 0 (--before 없음: 비교 생략)
(g) 잘린 패널, 가로 오버플로, 안내 잘림과 겹침, 안내 줄바꿈: 실패 0
(h) 시트 모드 안내와 토스트 건수: 실패 10
     900x800 기본: 목록 위 8, 요약지 7인데 보이는 안내 0개
     900x800 요약지 보기 버튼 뒤: 목록 위 8, 요약지 7인데 보이는 안내 0개
     900x800 life:6:해제: 토스트 "비교 요약지에서 제외했습니다(7건)" 건수 7, 목록 위 6
     900x800 life:6:재추가: 토스트 "비교 요약지에 추가했습니다(8건)" 건수 8, 목록 위 7
     900x800:sheet:rechecked: 목록 위 8, 요약지 7인데 보이는 안내 0개
     380x800 기본: 목록 위 8, 요약지 7인데 보이는 안내 0개
     380x800 요약지 보기 버튼 뒤: 목록 위 8, 요약지 7인데 보이는 안내 0개
     380x800 life:6:해제: 토스트 "비교 요약지에서 제외했습니다(7건)" 건수 7, 목록 위 6
     380x800 life:6:재추가: 토스트 "비교 요약지에 추가했습니다(8건)" 건수 8, 목록 위 7
     380x800:sheet:rechecked: 목록 위 8, 요약지 7인데 보이는 안내 0개
(i) 콘솔 오류와 외부 요청: 실패 0
참고: --before 를 주지 않아 (e)의 A4 비교, (f), (g)의 고치기 전 대비 비교는 하지 않았다
기본 상태 안내 문장(1920x1080): 없음
토스트: {"toast:900x800": [["all:1:해제", "비교 요약지에서 제외했습니다(7건)", 7], ["all:1:재추가", "비교 요약지에 추가했습니다(8건)", 8], ["life:6:해제", "비교 요약지에서 제외했습니다(7건)", 6], ["life:6:재추가", "비교 요약지에 추가했습니다(8건)", 7]], "toast:380x800": [["all:1:해제", "비교 요약지에서 제외했습니다(7건)", 7], ["all:1:재추가", "비교 요약지에 추가했습니다(8건)", 8], ["life:6:해제", "비교 요약지에서 제외했습니다(7건)", 6], ["life:6:재추가", "비교 요약지에 추가했습니다(8건)", 7]]}
-> check63_before.json
실패 36
```

`check63.py`, 참고 수정안 빌드(`--before` 고치기 전 빌드):

```text
(a) 여섯 해상도 기본 상태의 안내와 값 일치: 실패 0
(b) 두 수가 같은 상태에서 안내 없음: 실패 0
(c) 해제하면 없어지고 다시 추가하면 나옴: 실패 0
(d) 범위 셋 x 기준 종형 10개의 안내 일치: 실패 0
(e) 요약지 밖, 인쇄와 복사 글에 없음, A4 표시 같음: 실패 0
(f) 요약지 본문 글자 같음: 실패 0
(g) 잘린 패널, 가로 오버플로, 안내 잘림과 겹침, 안내 줄바꿈: 실패 0
(h) 시트 모드 안내와 토스트 건수: 실패 0
(i) 콘솔 오류와 외부 요청: 실패 0
기본 상태 안내 문장(1920x1080): 목록에서 추가한 8건 가운데 1건은 비교 요약지에 포함하지 않았습니다(포함하지 않은 항목: 질병 입원일당). 비교 요약지에는 한화생명, 삼성화재, 메리츠화재 3개사와 비교한 항목만 포함합니다.
토스트: {"toast:900x800": [["all:1:해제", "비교 요약지에서 제외했습니다(7건)", 7], ["all:1:재추가", "비교 요약지에 추가했습니다(8건)", 8], ["life:6:해제", "비교 요약지에서 제외했습니다(6건)", 6], ["life:6:재추가", "비교 요약지에 추가했습니다(7건)", 7]], "toast:380x800": [["all:1:해제", "비교 요약지에서 제외했습니다(7건)", 7], ["all:1:재추가", "비교 요약지에 추가했습니다(8건)", 8], ["life:6:해제", "비교 요약지에서 제외했습니다(6건)", 6], ["life:6:재추가", "비교 요약지에 추가했습니다(7건)", 7]]}
-> check63_after.json
실패 0
```

- 결과 파일 경로 행(`-> …`)은 `--out`에 준 경로가 나옵니다.
- 참고 수정안 빌드에서 모든 상태의 A4 한 장 비율 표시가 고치기 전과 같고(기본 상태 "A4 한 장 안(약 86%)"), 요약지 본문 글자도 같습니다. 새로 잘린 패널과 새 내부 가로 스크롤은 0입니다.
- 안내 높이(`word-break:keep-all` 적용 뒤, 행 높이 20.8px): 기본 상태(107자)는 1920x1080과 900x800에서 2행(42px), 1600x900, 1520x950, 1366x768, 1366x650, 1280x800, 1280x600, 터치 1280x680, 380x800에서 3행(62px), 1180x800에서 4행(83px)입니다. 가장 긴 안내(비교 타사 범위 손해보험사, 열 번째 기준 종형에서 목록의 모든 항목을 추가한 상태. 36건 가운데 4건, 174자)는 1920x1080, 1600x900, 1520x950에서 4행(83px), 1366x768, 1366x650, 1280x800, 1280x600, 터치 1280x680, 380x800에서 5행(104px), 1180x800에서 6행(125px), 900x800에서 2행(42px)입니다. 이 스물두 경우 모두 안내의 계산된 `word-break`가 `keep-all`이고, 어절 중간 줄바꿈이 0이며, 안내의 `scrollWidth`가 `clientWidth` 이하이고 안내가 부모 요소 폭 안에 있습니다. 여는 괄호 앞 줄바꿈은 일곱 경우(기본 상태의 1366x768, 1366x650, 380x800, 가장 긴 안내의 1600x900, 1366x768, 1366x650, 900x800)에 있습니다.
- 줄바꿈 검사 확인: 부록 A에서 `word-break:keep-all`만 뺀 빌드에 `check63.py`를 `--before` 없이 실행하면 (g)가 실패 48(안내가 있는 32개 상태의 `word-break normal` 32건, 어절 중간 줄바꿈 16건)이고 나머지 항목은 실패 0입니다. 참고 수정안 빌드에서는 (g)가 실패 0입니다.
- 용어 검사(참고 수정안): `원본 검사: console4 0건, graph 0건, 빌드 HTML 0건`. 끝내는 기준 4의 명령: 색과 글자 크기 0, 새 문구 키 3, `sel.size` 출력 없음, CSS와 `tpl.html`과 `terms_check.py` 변경 없음. `git diff --stat`은 `core.js` 3행 추가, `tab5.js` 16행 추가 2행 삭제, `site/proto/console4.html`.
- 테스트(Claude 쪽 참고): `tests/test_console4_build.py`와 `tests/test_terms_check_words.py` 22 passed.
- 가이드 캡처: 고치기 전 빌드와 참고 수정안 빌드 모두 `그림 13장, 핀 49개, 찾지 못한 핀 0, 페이지 오류 0`, 화면에서 읽은 값이 같았습니다. 두 빌드의 그림을 비교하면 `guide_06_insight_talk`과 `guide_06b_insight_missing`만 달랐고, 핀 상자는 `guide_06_insight_talk` 3번만 달랐습니다(2-3절). 참고 수정안 빌드의 캡처로 `apply.py --check`를 실행한 결과 `그림 13장, 핀 49개, 바꾼 핀 문구 0개 (--check: 쓰지 않음)`.

기준 종형 10개 x 비교 타사 범위 셋의 N, M과 안내 문장(참고 수정안 빌드, `check63.py`의 (d), 1920x1080):

| 범위 | # | 기준 종형ID | N | M | 요약지 대상 타사 | 안내 문장 |
| --- | --- | --- | --- | --- | --- | --- |
| 전체 | 1 | `EPOST_P500130_099c2b` | 8 | 7 | 한화생명, 삼성화재, 메리츠화재 | 목록에서 추가한 8건 가운데 1건은 비교 요약지에 포함하지 않았습니다(포함하지 않은 항목: 질병 입원일당). 비교 요약지에는 한화생명, 삼성화재, 메리츠화재 3개사와 비교한 항목만 포함합니다. |
| 전체 | 2 | `EPOST_P500129_8dba92` | 8 | 7 | 한화생명, 삼성화재, 메리츠화재 | 목록에서 추가한 8건 가운데 1건은 비교 요약지에 포함하지 않았습니다(포함하지 않은 항목: 질병 입원일당). 비교 요약지에는 한화생명, 삼성화재, 메리츠화재 3개사와 비교한 항목만 포함합니다. |
| 전체 | 3 | `EPOST_P500131_bac6c0` | 8 | 7 | 한화생명, 삼성화재, 메리츠화재 | 목록에서 추가한 8건 가운데 1건은 비교 요약지에 포함하지 않았습니다(포함하지 않은 항목: 질병 입원일당). 비교 요약지에는 한화생명, 삼성화재, 메리츠화재 3개사와 비교한 항목만 포함합니다. |
| 전체 | 4 | `EPOST_P500132_e9ef50` | 8 | 8 | 한화생명, 삼성화재, 메리츠화재 | 없음 |
| 전체 | 5 | `EPOST_P400083_33bf47` | 8 | 7 | 한화생명, 삼성화재, 메리츠화재 | 목록에서 추가한 8건 가운데 1건은 비교 요약지에 포함하지 않았습니다(포함하지 않은 항목: 뇌혈관질환 통원일당). 비교 요약지에는 한화생명, 삼성화재, 메리츠화재 3개사와 비교한 항목만 포함합니다. |
| 전체 | 6 | `EPOST_P400085_e0a7cd` | 8 | 7 | 한화생명, 삼성화재, 메리츠화재 | 목록에서 추가한 8건 가운데 1건은 비교 요약지에 포함하지 않았습니다(포함하지 않은 항목: 뇌혈관질환 진단비). 비교 요약지에는 한화생명, 삼성화재, 메리츠화재 3개사와 비교한 항목만 포함합니다. |
| 전체 | 7 | `EPOST_P610197_cd2c91` | 8 | 8 | 한화생명, 삼성화재 | 없음 |
| 전체 | 8 | `EPOST_P610196_feb381` | 8 | 7 | 한화생명, 삼성화재 | 목록에서 추가한 8건 가운데 1건은 비교 요약지에 포함하지 않았습니다(포함하지 않은 항목: 고액암 진단비). 비교 요약지에는 한화생명, 삼성화재 2개사와 비교한 항목만 포함합니다. |
| 전체 | 9 | `EPOST_P610199_3501df` | 8 | 7 | 한화생명, 삼성화재, 메리츠화재 | 목록에서 추가한 8건 가운데 1건은 비교 요약지에 포함하지 않았습니다(포함하지 않은 항목: 뇌·심장질환 진단비). 비교 요약지에는 한화생명, 삼성화재, 메리츠화재 3개사와 비교한 항목만 포함합니다. |
| 전체 | 10 | `EPOST_P610198_3819d8` | 8 | 8 | 한화생명, 삼성화재, 메리츠화재 | 없음 |
| 생명보험사 | 1 | `EPOST_P500130_099c2b` | 8 | 7 | 한화생명 | 목록에서 추가한 8건 가운데 1건은 비교 요약지에 포함하지 않았습니다(포함하지 않은 항목: 질병 입원일당). 비교 요약지에는 한화생명 1개사와 비교한 항목만 포함합니다. |
| 생명보험사 | 2 | `EPOST_P500129_8dba92` | 8 | 7 | 한화생명 | 목록에서 추가한 8건 가운데 1건은 비교 요약지에 포함하지 않았습니다(포함하지 않은 항목: 질병 입원일당). 비교 요약지에는 한화생명 1개사와 비교한 항목만 포함합니다. |
| 생명보험사 | 3 | `EPOST_P500131_bac6c0` | 8 | 7 | 한화생명 | 목록에서 추가한 8건 가운데 1건은 비교 요약지에 포함하지 않았습니다(포함하지 않은 항목: 질병 입원일당). 비교 요약지에는 한화생명 1개사와 비교한 항목만 포함합니다. |
| 생명보험사 | 4 | `EPOST_P500132_e9ef50` | 8 | 8 | 한화생명 | 없음 |
| 생명보험사 | 5 | `EPOST_P400083_33bf47` | 8 | 7 | 한화생명 | 목록에서 추가한 8건 가운데 1건은 비교 요약지에 포함하지 않았습니다(포함하지 않은 항목: 뇌혈관질환 통원일당). 비교 요약지에는 한화생명 1개사와 비교한 항목만 포함합니다. |
| 생명보험사 | 6 | `EPOST_P400085_e0a7cd` | 7 | 7 | 한화생명 | 없음 |
| 생명보험사 | 7 | `EPOST_P610197_cd2c91` | 8 | 8 | 한화생명 | 없음 |
| 생명보험사 | 8 | `EPOST_P610196_feb381` | 8 | 6 | 한화생명 | 목록에서 추가한 8건 가운데 2건은 비교 요약지에 포함하지 않았습니다(포함하지 않은 항목: 고액암 진단비, N대 특정암 진단비). 비교 요약지에는 한화생명 1개사와 비교한 항목만 포함합니다. |
| 생명보험사 | 9 | `EPOST_P610199_3501df` | 8 | 6 | 한화생명 | 목록에서 추가한 8건 가운데 2건은 비교 요약지에 포함하지 않았습니다(포함하지 않은 항목: 특정심장질환 진단비(통합), 뇌·심장질환 진단비). 비교 요약지에는 한화생명 1개사와 비교한 항목만 포함합니다. |
| 생명보험사 | 10 | `EPOST_P610198_3819d8` | 8 | 6 | 한화생명 | 목록에서 추가한 8건 가운데 2건은 비교 요약지에 포함하지 않았습니다(포함하지 않은 항목: 고액암 진단비, N대 특정암 진단비). 비교 요약지에는 한화생명 1개사와 비교한 항목만 포함합니다. |
| 손해보험사 | 1 | `EPOST_P500130_099c2b` | 7 | 6 | 메리츠화재, 삼성화재 | 목록에서 추가한 7건 가운데 1건은 비교 요약지에 포함하지 않았습니다(포함하지 않은 항목: 질병 입원일당). 비교 요약지에는 메리츠화재, 삼성화재 2개사와 비교한 항목만 포함합니다. |
| 손해보험사 | 2 | `EPOST_P500129_8dba92` | 7 | 6 | 메리츠화재, 삼성화재 | 목록에서 추가한 7건 가운데 1건은 비교 요약지에 포함하지 않았습니다(포함하지 않은 항목: 질병 입원일당). 비교 요약지에는 메리츠화재, 삼성화재 2개사와 비교한 항목만 포함합니다. |
| 손해보험사 | 3 | `EPOST_P500131_bac6c0` | 7 | 6 | 메리츠화재, 삼성화재 | 목록에서 추가한 7건 가운데 1건은 비교 요약지에 포함하지 않았습니다(포함하지 않은 항목: 질병 입원일당). 비교 요약지에는 메리츠화재, 삼성화재 2개사와 비교한 항목만 포함합니다. |
| 손해보험사 | 4 | `EPOST_P500132_e9ef50` | 7 | 7 | 메리츠화재, 삼성화재 | 없음 |
| 손해보험사 | 5 | `EPOST_P400083_33bf47` | 7 | 7 | 메리츠화재, 삼성화재 | 없음 |
| 손해보험사 | 6 | `EPOST_P400085_e0a7cd` | 7 | 6 | 메리츠화재, 삼성화재 | 목록에서 추가한 7건 가운데 1건은 비교 요약지에 포함하지 않았습니다(포함하지 않은 항목: 뇌혈관질환 진단비). 비교 요약지에는 메리츠화재, 삼성화재 2개사와 비교한 항목만 포함합니다. |
| 손해보험사 | 7 | `EPOST_P610197_cd2c91` | 8 | 8 | 삼성화재 | 없음 |
| 손해보험사 | 8 | `EPOST_P610196_feb381` | 5 | 4 | 삼성화재 | 목록에서 추가한 5건 가운데 1건은 비교 요약지에 포함하지 않았습니다(포함하지 않은 항목: 고액암 진단비). 비교 요약지에는 삼성화재 1개사와 비교한 항목만 포함합니다. |
| 손해보험사 | 9 | `EPOST_P610199_3501df` | 5 | 5 | 메리츠화재, 삼성화재 | 없음 |
| 손해보험사 | 10 | `EPOST_P610198_3819d8` | 5 | 5 | 메리츠화재, 삼성화재 | 없음 |

### 5-5. 확인 명령

1. `python proto_src/console4/build.py`. 고친 내용을 커밋한 뒤 다시 실행해도 `git status`에 변경이 없어야 합니다.
2. 5-3절의 `check63.py` 두 빌드: 2-4절의 끝내는 기준 1.
3. `python proto_src/console4/terms_check.py --built`: 끝내는 기준 2.
4. 5-3절의 `git diff`와 `git grep`: 끝내는 기준 4.
5. 가이드 그림의 `shoot.py`, `apply.py --check`, `apply.py`, `git status`: 끝내는 기준 5.
6. `python -m pytest -q` 전체, 분석 화면 `proto_src/console4/shoot.py` 9개 해상도 점검, `graph_check.py`, 넓힌 범위 빌드와 넓은 조합 측정은 생략합니다(Claude가 검수에서 실행합니다).

## 6. 기록과 PR 글

- `docs/antigravity_log.md` 맨 아래에 "2026-12-XX 요청 63: 영업 인사이트 추가 건수 차이 안내" 절을 추가합니다. 이전 절은 지우지 않습니다. 짧게 적습니다.
  - 고친 방법, 고친 파일, 부록 A의 참고 수정안과 다르게 한 것과 이유(문구를 바꿨으면 바꾼 낱말과 이유).
  - `check63.py` 두 빌드의 항목 행 (a)~(i)와 마지막 행, `기본 상태 안내 문장(1920x1080)` 행.
  - 용어 검사 결과, 끝내는 기준 4의 명령 출력, 가이드 캡처와 적용의 마지막 행, 바뀐 가이드 그림 이름, 커밋한 뒤 재빌드한 `git status`.
- PR 글에는 위 요약, 캡처 두 장(1920x1080 영업 인사이트 탭 기본 상태의 오른쪽 패널 안내, 폭 380px에서 "비교 요약지 보기" 버튼으로 내려간 뒤의 안내. 고친 뒤만), 3절의 "알림에 대한 의견"을 적습니다.

## 부록 A. 참고 수정안 diff

`origin/main`(`f7ae3a3`)에서 `git apply --check`로 적용되는 것을 확인했습니다. 저장소 루트에서 `git apply`로 적용할 수 있습니다. 적용한 뒤 `python proto_src/console4/build.py`로 재빌드하면 5-4절의 "참고 수정안" 값이 나옵니다. 줄바꿈(CRLF, LF) 차이로 `git apply`가 실패하면 2-1절과 2-2절대로 손으로 고칩니다.

- 문구 키 3개(`insTalkGapTpl`, `insTalkGapPeerTpl`, `insTalkGapMoreTpl`)를 `insTalkPickedLabel` 바로 아래에 두었습니다.
- 새 함수 `pickGapNoteHTML(c, m)`을 `cardPanel` 바로 앞에 두고, `cardPanel`에서 `.ins-cn` 문단 바로 뒤, `cardHTML(c)` 앞에 넣었습니다.
- 시트 모드 토스트 두 곳의 건수를 `pickedCount(c)`로 바꿨습니다.

```diff
diff --git a/proto_src/console4/core.js b/proto_src/console4/core.js
index 549ce23..b7ad157 100644
--- a/proto_src/console4/core.js
+++ b/proto_src/console4/core.js
@@ -871,6 +871,9 @@
     insMobTopBtn: '목록 위로',
     insMobTalkBtn: `${TERM.talk} 보기`,
     insTalkPickedLabel: `${TERM.talk}에 추가한 항목 `,
+    insTalkGapTpl: `목록에서 추가한 {n}건 가운데 {k}건은 ${TERM.talk}에 포함하지 않았습니다(포함하지 않은 항목: {titles}).`,
+    insTalkGapPeerTpl: `${TERM.talk}에는 {names} {m}개사와 비교한 항목만 포함합니다.`,
+    insTalkGapMoreTpl: '{names} 외 {n}건',
     insResetBtn: '기본 선택으로',
     insPrintHeadPrefix: `${TERM.talk} / `,
     insPageOverTpl: 'A4 한 장 초과(약 {pages}장)',
diff --git a/proto_src/console4/tab5.js b/proto_src/console4/tab5.js
index e110c1b..06b6fc6 100644
--- a/proto_src/console4/tab5.js
+++ b/proto_src/console4/tab5.js
@@ -357,6 +357,20 @@ App.registerTab((function () {
     </div>`;
   }
 
+  /** 목록에서 추가한 수(pickedCount)와 비교 요약지에 포함한 수(m)가 다를 때만 이유를 알리는 안내. 요약지 머리(.ins-cn) 바로 아래, #insight-card 밖에 두어 인쇄, 요약지 복사, A4 측정에 들어가지 않는다 */
+  function pickGapNoteHTML(c, m) {
+    const n = pickedCount(c);
+    if (n === m) return '';
+    const sel = pickSet(c);
+    const inCard = new Set(cardItems(c).flatMap(g => g.xs.map(p => p['포인트ID'])));
+    const left = pts(c).filter(p => sel.has(p['포인트ID']) && !inCard.has(p['포인트ID'])).map(titleOf);
+    const titles = left.length > 3 ? t('insTalkGapMoreTpl', { names: left.slice(0, 2).join(', '), n: fmt(left.length - 2) }) : left.join(', ');
+    const orgs = sumPeerOrgsOf(c);
+    let s = t('insTalkGapTpl', { n: fmt(n), k: fmt(n - m), titles });
+    if (orgs.length) s += ' ' + t('insTalkGapPeerTpl', { names: orgs.map(txt.orgShort).join(', '), m: fmt(orgs.length) });
+    return `<p class="note" data-talk-gap="1" style="margin:0 0 10px;word-break:keep-all">${esc(s)}</p>`;
+  }
+
   function cardPanel(c) {
     const groups = cardItems(c);
     const n = groups.reduce((a, g) => a + g.xs.length, 0);
@@ -364,7 +378,7 @@ App.registerTab((function () {
       <div class="ins-ct"><div><span class="k">${ui.scope('base')} 산출물</span><h2>${esc(t('insTalkHeadTitle'))}</h2></div>
         <div class="ins-cb">${ui.btn('인쇄', { main: true, sm: true, icon: 'print', attrs: `data-print="insight-card" data-card="1" data-title="${esc(t('insTalkPrintTitle'))}"` })}${ui.btn(t('insTalkCopyBtn'), { sm: true, ghost: true, icon: 'copy', attrs: 'data-act="ins-copy-card"' })}<button type="button" class="btn sm ghost ins-mob-top-btn" data-act="ins-go-top">${esc(t('insMobTopBtn'))}</button></div></div>
       <p class="ins-cn"><span>${esc(t('insTalkPickedLabel'))}<b class="num" id="ins-card-picked-n">${fmt(n)}</b>건</span>${ui.btn(t('insResetBtn'), { sm: true, ghost: true, attrs: 'data-act="ins-reset"' })}<span class="ins-over" id="ins-over" role="status"></span></p>
-      ${cardHTML(c)}
+      ${pickGapNoteHTML(c, n)}${cardHTML(c)}
     </div>`;
   }
 
@@ -706,7 +720,7 @@ App.registerTab((function () {
       body.querySelectorAll(`input[data-act="ins-pick"][data-id="${CSS.escape(id)}"]`).forEach(x => { x.checked = ck.checked; });
       updateRightPreviewWithToggle(id, ck.checked);
       if (App.isSheetMode ? App.isSheetMode() : innerWidth < 1000) {
-        App.toast(ck.checked ? t('insToastAddedCntTpl', { n: fmt(sel.size) }) : t('insToastRemovedCntTpl', { n: fmt(sel.size) }), {
+        App.toast(ck.checked ? t('insToastAddedCntTpl', { n: fmt(pickedCount(c)) }) : t('insToastRemovedCntTpl', { n: fmt(pickedCount(c)) }), {
           actLabel: '보기',
           onAct: () => {
             if (App.state.sel.insight != null) App.unselect({ restoreFocus: false, animate: false });
```

## 부록 B. 점검 스크립트 `check63.py`

`out/check63.py`로 저장합니다(커밋하지 않습니다).

```python
"""요청 63 점검: 영업 인사이트 탭에서 목록 위 건수(비교 요약지에 추가 N건)와 비교 요약지 머리의 건수(추가한 항목 M건)가
다를 때만 요약지 머리 아래에 안내 문장([data-talk-gap])이 보이는지, 시트 모드 토스트의 건수가 목록 위 건수와 같은지 본다.

저장소 밖 폴더(out/)에 두고 저장소 루트에서 실행한다(스크립트와 결과는 커밋하지 않는다).
Playwright(Chromium)만 필요하고, 외부 요청 없이 로컬 HTML 을 file:// 로 연다.

쓰기:
  python out/check63.py site/proto/console4.html --before out/before.html --out out/check63.json
  python out/check63.py out/before.html                       # 고치기 전 빌드만(비교 항목 e 의 A4, f, g 의 비교는 건너뜀)

  <빌드 HTML>        점검할 빌드
  --before <HTML>    고치기 전 빌드(origin/main 에서 build.py 로 만든 것). 주면 같은 상태를 두 빌드에서 만들어
                     A4 한 장 비율 표시, 요약지 본문 글자, 잘린 패널, 내부 가로 스크롤을 비교한다
  --out <JSON>       측정 결과를 JSON 으로 저장(기준 종형 10개 x 비교 타사 범위 셋의 N, M, 안내 문장 포함)

항목(항목마다 실패 수를 센다. 마지막 행이 "실패 N" 이고 실패가 있으면 종료 코드 1):
  (a) 여섯 해상도(1920x1080, 1366x768, 1280x800, 1280x600, 1366x650, 터치 1280x680)의 기본 상태에서 안내가 정확히 한 번 보이고
      (화면 안, 스크롤 패널의 보이는 영역 안), 안내의 첫 건수가 목록 위 건수(#ins-picked-n), 둘째 건수가 목록 위 건수와
      요약지 건수(#ins-card-picked-n)의 차, 포함하지 않은 항목 제목이 실제로 요약지(.icd-qa)에 없는 선택 항목의 제목
      (3건을 넘으면 앞 2건과 "외 N건"), 타사 이름과 수가 요약지 대상 타사(App.ctx().summaryPeerOrgs)와 같다
  (b) 두 수가 같은 상태(전체 범위 네 번째 기준 종형, 직접 선택 범위)에서 안내 요소가 없다
  (c) 포함되지 않은 항목을 해제하면 안내가 없어지고(두 수가 같아짐), 다시 추가하면 다시 나온다
  (d) 비교 타사 범위 전체, 생명보험사, 손해보험사 x 기준 종형 10개(1920x1080)에서 두 수가 다르면 (a)와 같은 일치, 같으면 안내 없음
  (e) 안내가 #insight-card 밖에 있고, 요약지 인쇄(#print-root)와 요약지 복사 글에 안내 문장이 없다.
      --before 를 주면 모든 상태의 A4 한 장 비율 표시(#ins-over)가 고치기 전 빌드와 같다
  (f) --before 를 주면 모든 상태의 요약지 본문(#insight-card 글자)이 고치기 전 빌드와 같다
  (g) 잘린 패널(tests/test_console4_build.py 의 _VIEW_JS 와 같은 식)과 페이지 가로 오버플로가 없다.
      --before 를 주면 새로 잘린 패널과 새 내부 가로 스크롤이 없다. 안내 요소가 잘리지 않고(overflow hidden/clip 조상 밖,
      글자 폭 초과, 화면 가로 밖) 이웃 요소(앞뒤 형제)와 겹치지 않는다. 안내 요소의 계산된 word-break 가 keep-all 이고,
      줄이 어절 경계(원문의 공백, 또는 다음 줄이 여는 괄호로 시작하는 곳)에서만 바뀐다(안내가 보이는 상태에서만 검사한다)
  (h) 좁은 폭(900x800, 380x800, 시트 모드)에서 기본 상태의 안내가 (a)와 같이 맞고("비교 요약지 보기" 버튼으로 요약지로
      내려간 뒤 화면 안에 보이는지 확인. 시트 모드에서는 요약지가 목록 아래에 있다), 항목을 해제했다가 다시 추가할 때
      토스트의 건수가 목록 위 건수와 같다(전체 범위 첫 기준 종형, 생명보험사 범위 여섯 번째 기준 종형)
  (i) 콘솔 오류(pageerror, console error)와 외부 요청이 0 이다
"""
import argparse
import json
import re
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

SIZES = ['1920x1080', '1366x768', '1280x800', '1280x600', '1366x650', '1280x680t']
SHEET_SIZES = ['900x800', '380x800']
SCAN_SCOPES = ['all', 'life', 'nonlife']

READ_JS = r"""() => {
  const q = s => document.querySelector(s);
  const vis = e => !!e && e.getClientRects().length > 0 && getComputedStyle(e).visibility !== 'hidden' && getComputedStyle(e).display !== 'none';
  const num = s => { const e = q(s); return e ? parseInt(e.textContent.replace(/[^0-9]/g, ''), 10) : null; };
  const S = App.S; const c = App.ctx();
  const sumOrgs = (c.summaryPeerOrgs || (App.summaryPeerOrgs ? App.summaryPeerOrgs(c.st) : []) || []).map(o => App.txt.orgShort(o));
  const pids = new Set([...document.querySelectorAll('#insight-card .icd-qa[data-pid]')].map(e => e.dataset.pid));
  const checked = [...new Set([...document.querySelectorAll('#view-insight input[data-act="ins-pick"]:checked')].map(e => e.dataset.id))];
  const titleOf = id => {
    const p = S['포인트'][id] || {};
    if (p['표준담보ID'] && S['표준담보'][p['표준담보ID']]) return S['표준담보'][p['표준담보ID']]['이름'];
    const row = q(`#view-insight .lrow[data-pick="p:${CSS.escape(id)}"] .ins-t`);
    if (row) return row.textContent.trim();
    const inp = q(`#view-insight input[data-act="ins-pick"][data-id="${CSS.escape(id)}"]`);
    const rn = inp && inp.closest('li') ? inp.closest('li').querySelector('.rn') : null;
    return rn ? rn.textContent.trim() : '';
  };
  const missing = checked.filter(id => !pids.has(id)).map(id => ({ id, title: titleOf(id) }));
  const all = [...document.querySelectorAll('[data-talk-gap]')];
  const notes = all.filter(vis);
  const g = notes[0];
  let geo = null;
  if (g) {
    const r = g.getBoundingClientRect(); const why = []; let out = !(r.width > 0 && r.height > 0) || r.top < -0.5 || r.left < -0.5 || r.bottom > innerHeight + 0.5 || r.right > innerWidth + 0.5;
    for (let a = g.parentElement; a && a !== document.documentElement && !out; a = a.parentElement) {
      const cs = getComputedStyle(a); if (cs.overflowX === 'visible' && cs.overflowY === 'visible') continue;
      const b = a.getBoundingClientRect();
      if (r.top < b.top - 0.5 || r.bottom > b.bottom + 0.5 || r.left < b.left - 0.5 || r.right > b.right + 0.5) out = true;
    }
    if (g.scrollWidth > g.clientWidth + 1) why.push('textWide');
    if (r.right > innerWidth + 0.5 || r.left < -0.5) why.push('offX');
    let chkY = true, chkX = true;
    for (let a = g.parentElement; a && a !== document.body && (chkY || chkX); a = a.parentElement) {
      const cs = getComputedStyle(a); const b = a.getBoundingClientRect();
      const outY = r.top < b.top - 0.5 || r.bottom > b.bottom + 0.5, outX = r.left < b.left - 0.5 || r.right > b.right + 0.5;
      const cut = (on, o, ov) => on && o && (ov === 'hidden' || ov === 'clip');
      if (cut(chkY, outY, cs.overflowY) || cut(chkX, outX, cs.overflowX)) { why.push('clip:' + String(a.id || a.className).slice(0, 30)); break; }
      if (outY && ['auto', 'scroll'].includes(cs.overflowY)) chkY = false;
      if (outX && ['auto', 'scroll'].includes(cs.overflowX)) chkX = false;
    }
    const overlap = [];
    [g.previousElementSibling, g.nextElementSibling].forEach(s => {
      if (!s || !vis(s)) return; const b = s.getBoundingClientRect();
      const w = Math.min(r.right, b.right) - Math.max(r.left, b.left), h = Math.min(r.bottom, b.bottom) - Math.max(r.top, b.top);
      if (w > 0.5 && h > 0.5) overlap.push((s.id || String(s.className).split(' ')[0]) + ' ' + Math.round(w * h));
    });
    // 줄바꿈 위치: 글자마다 Range.getClientRects 로 줄을 나누고, 줄이 바뀌는 곳(앞 줄의 끝 글자와 다음 줄의 첫 글자 사이)이
    // 원문에서 공백인지 본다. 공백이 아니면 어절 중간에서 줄이 바뀐 것이다. 다만 다음 줄이 여는 괄호로 시작하는 경우는
    // 문장부호 앞의 줄바꿈이라 허용한다(Chromium 은 word-break:keep-all 에서도 여는 괄호 앞에서 줄을 바꾼다)
    const tw = document.createTreeWalker(g, NodeFilter.SHOW_TEXT); const tn = []; let txt = '';
    for (let n = tw.nextNode(); n; n = tw.nextNode()) { tn.push([n, txt.length]); txt += n.data; }
    const rg = document.createRange(); let prev = null, lines = 0; const midBreaks = [], parenBreaks = [];
    for (const [n, off] of tn) for (let i = 0; i < n.data.length; i++) {
      if (/\s/.test(n.data[i])) continue;
      rg.setStart(n, i); rg.setEnd(n, i + 1); const rs = rg.getClientRects(); if (!rs.length) continue;
      const k = off + i, top = rs[0].top;
      if (!prev) lines = 1;
      else if (top > prev.top + rs[0].height / 2) {
        lines++;
        const at = txt.slice(Math.max(0, prev.k - 3), prev.k + 1) + '|' + txt.slice(k, k + 3);
        if (!/\s/.test(txt.slice(prev.k + 1, k))) (/^[(\[{]/.test(txt[k]) ? parenBreaks : midBreaks).push(at);
      }
      prev = { k, top };
    }
    geo = { out, why, overlap, inCard: !!g.closest('#insight-card'), h: Math.round(r.height), role: g.getAttribute('role'), ariaHidden: g.closest('[aria-hidden="true"]') ? 1 : 0,
            wordBreak: getComputedStyle(g).wordBreak, lines, midBreaks, parenBreaks };
  }
  const de = document.documentElement;
  const clipped = []; const hScroll = [];
  for (const el of document.querySelectorAll('body *')) {
    const s = getComputedStyle(el);
    if (s.display === 'none' || s.visibility === 'hidden' || el.closest('#print-root,.bg')) continue;
    const key = (el.id || String(el.className.baseVal ?? el.className).split(' ')[0]);
    if ((s.overflowY === 'hidden' || s.overflowY === 'clip') && el.clientHeight > 60
        && el.getBoundingClientRect().width >= 40 && el.scrollHeight - el.clientHeight > 6)
      clipped.push(key + ' ' + el.clientHeight + '<' + el.scrollHeight);
    if (['auto', 'scroll'].includes(s.overflowX) && el.clientWidth > 0 && el.scrollWidth > el.clientWidth + 1) hScroll.push(key);
  }
  const card = q('#insight-card');
  const tEl = q('#toast');
  return {
    top: num('#ins-picked-n'), card: num('#ins-card-picked-n'), sumOrgs, missing,
    noteAll: all.length, noteVis: notes.length, note: g ? g.textContent.replace(/\s+/g, ' ').trim() : '', geo,
    insOver: q('#ins-over') ? q('#ins-over').textContent : null,
    cardText: card ? card.innerText.replace(/\s+/g, ' ').trim() : null,
    clipped, hScroll: [...new Set(hScroll)].sort(), hOver: Math.max(0, de.scrollWidth - innerWidth),
    base: c.baseId, scope: c.peerScope,
  };
}"""

TOAST_JS = "() => { const t = document.getElementById('toast'); if (!t) return ''; const m = t.querySelector('.toast-msg'); return (m || t).textContent.trim(); }"


class Page:
    def __init__(self, br, html, sz, log):
        touch = sz.endswith('t')
        w, h = map(int, sz.rstrip('t').split('x'))
        self.sz = sz
        self.ctx = br.new_context(viewport={'width': w, 'height': h}, has_touch=touch, is_mobile=touch)
        self.pg = pg = self.ctx.new_page()
        pg.on('pageerror', lambda e: log['errors'].append(f'{sz} pageerror {str(e)[:160]}'))
        pg.on('console', lambda m: m.type == 'error' and log['errors'].append(f'{sz} console {m.text[:160]}'))
        pg.on('request', lambda r: r.url.split(':', 1)[0] not in ('file', 'data', 'blob', 'about') and log['external'].append(r.url[:120]))
        pg.goto(Path(html).resolve().as_uri())
        pg.wait_for_timeout(1500)
        pg.evaluate("App.set({ motion: 'off' })")
        pg.evaluate("App.set({ tab: 'insight', motion: 'off' })")
        pg.wait_for_timeout(700)

    def wait(self, ms):
        self.pg.wait_for_timeout(ms)

    def read(self):
        return self.pg.evaluate(READ_JS)

    def top(self):
        # 팝업은 페이지 스크롤에 닫히므로 시트 모드에서는 맨 위로 돌아간 뒤 조작한다
        self.pg.evaluate("() => window.scrollTo(0, 0)")
        self.wait(150)

    def open_cond(self):
        self.top()
        if self.pg.get_attribute('#cond-sum', 'aria-expanded') != 'true':
            self.pg.click('#cond-sum')
            self.wait(450)

    def close_cond(self):
        if self.pg.get_attribute('#cond-sum', 'aria-expanded') == 'true':
            self.pg.click('#cond-sum')
            self.wait(450)

    def base_next(self):
        self.open_cond()
        self.pg.click('#cond .cg[data-g="base"] .chev-sel button.n')
        self.wait(700)
        self.close_cond()

    def set_scope(self, mode):
        self.top()
        self.pg.click('#peer-tgl')
        self.wait(350)
        self.pg.click(f'#help-pop [data-peer-mode="{mode}"]')
        self.wait(500)
        self.pg.keyboard.press('Escape')
        self.wait(400)

    def toggle_org(self, code):
        self.top()
        self.pg.click('#peer-tgl')
        self.wait(350)
        self.pg.click(f'#help-pop [data-peer-org="{code}"]')
        self.wait(500)
        self.pg.keyboard.press('Escape')
        self.wait(400)

    def click_pick(self, pid):
        loc = self.pg.locator(f'#view-insight label.ins-ck:has(input[data-act="ins-pick"][data-id="{pid}"])').first
        loc.scroll_into_view_if_needed()
        loc.click()
        self.wait(300)
        return self.pg.evaluate(TOAST_JS)

    def print_card(self):
        pg = self.pg
        pg.evaluate("() => { window.print = () => {}; }")
        pg.emulate_media(media='print')
        pg.evaluate("() => { const b = document.querySelector('[data-print=\"insight-card\"]'); if (b) b.click(); }")
        self.wait(600)
        r = pg.evaluate("() => { const p = document.getElementById('print-root'); return p ? { text: p.innerText, gap: p.querySelectorAll('[data-talk-gap]').length } : null; }")
        pg.evaluate("() => window.dispatchEvent(new Event('afterprint'))")
        pg.emulate_media(media='screen')
        self.wait(300)
        return r

    def copy_card(self):
        self.pg.evaluate("() => { window.__c63 = null; App.copyText = (t) => { window.__c63 = t; }; const b = document.querySelector('[data-act=\"ins-copy-card\"]'); if (b) b.click(); }")
        self.wait(200)
        return self.pg.evaluate("() => window.__c63")

    def close(self):
        self.ctx.close()


def collect(br, html):
    log = {'errors': [], 'external': []}
    st = {}      # 상태 이름 -> 측정값
    ev = {}      # 인쇄, 복사, 토스트 같은 사건

    for sz in SIZES:
        p = Page(br, html, sz, log)
        st[f'{sz}:default'] = p.read()
        if sz == '1920x1080':
            ev['print'] = p.print_card()
            ev['copy'] = p.copy_card()
            # (c) 포함되지 않은 항목 해제와 재추가
            miss = [m['id'] for m in st[f'{sz}:default']['missing']]
            for pid in miss:
                p.click_pick(pid)
            st[f'{sz}:c:unchecked'] = p.read()
            for pid in miss:
                p.click_pick(pid)
            st[f'{sz}:c:rechecked'] = p.read()
            ev['c_missing'] = miss
            # (b) 직접 선택 범위(전체에서 한화생명 해제)
            p.toggle_org('HANWHALIFE')
            st[f'{sz}:b:custom'] = p.read()
        p.close()

    # (d) 기준 종형 10개 x 범위 셋 (1920x1080)
    for scope in SCAN_SCOPES:
        p = Page(br, html, '1920x1080', log)
        if scope != 'all':
            p.set_scope(scope)
        for i in range(10):
            if i:
                p.base_next()
            st[f'scan:{scope}:{i + 1}'] = p.read()
        p.close()

    # (h) 시트 모드
    for sz in SHEET_SIZES:
        p = Page(br, html, sz, log)
        r = p.read()
        st[f'{sz}:default'] = r
        # 시트 모드에서는 요약지가 목록 아래에 있으므로 "비교 요약지 보기" 버튼으로 내려간 뒤 보이는지 본다
        p.pg.evaluate("() => { const b = document.querySelector('[data-act=\"ins-go-card\"]'); if (b) b.click(); }")
        p.wait(900)
        st[f'{sz}:sheet:gocard'] = p.read()
        toasts = []
        target = (r['missing'] or [{'id': None}])[0]['id']
        if target:
            t1 = p.click_pick(target); a = p.read(); toasts.append(('all:1:해제', t1, a['top']))
            st[f'{sz}:sheet:unchecked'] = a
            t2 = p.click_pick(target); b = p.read(); toasts.append(('all:1:재추가', t2, b['top']))
            st[f'{sz}:sheet:rechecked'] = b
        p.set_scope('life')
        for _ in range(5):
            p.base_next()
        r = p.read()
        st[f'{sz}:life:6'] = r
        tid = p.pg.evaluate("() => { const c = document.querySelector('#view-insight input[data-act=\"ins-pick\"]:checked'); return c ? c.dataset.id : null; }")
        if tid:
            t1 = p.click_pick(tid); a = p.read(); toasts.append(('life:6:해제', t1, a['top']))
            t2 = p.click_pick(tid); b = p.read(); toasts.append(('life:6:재추가', t2, b['top']))
        ev[f'toast:{sz}'] = toasts
        p.close()
    return {'html': str(html), 'states': st, 'events': ev, 'log': log}


def note_problems(r, need_visible=True):
    """두 수가 다르면 안내가 한 번 보이고 내용이 맞는지, 같으면 안내가 없는지. 문제 목록을 돌려준다."""
    n, m = r['top'], r['card']
    if n is None or m is None:
        return ['건수 요소 없음']
    if n == m:
        return [f'두 수가 같은데 안내 {r["noteAll"]}개'] if r['noteAll'] else []
    pr = []
    if r['noteVis'] != 1:
        return [f'목록 위 {n}, 요약지 {m}인데 보이는 안내 {r["noteVis"]}개']
    t = r['note']
    nums = [int(x.replace(',', '')) for x in re.findall(r'(\d[\d,]*)건', t)]
    if len(nums) < 2 or nums[0] != n or nums[1] != n - m:
        pr.append(f'건수 불일치(안내 {nums[:2]}, 기대 {[n, n - m]})')
    titles = [x['title'] for x in r['missing']]
    if len(titles) != n - m:
        pr.append(f'요약지에 없는 선택 항목 {len(titles)}건과 차 {n - m} 불일치')
    shown = titles if len(titles) <= 3 else titles[:2]
    for x in shown:
        if x not in t:
            pr.append(f'제목 없음: {x}')
    if len(titles) > 3 and f'외 {len(titles) - 2}건' not in t:
        pr.append(f'"외 {len(titles) - 2}건" 없음')
    so = r['sumOrgs']
    if so and (', '.join(so) not in t or f'{len(so)}개사' not in t):
        pr.append(f'타사 불일치(기대 {", ".join(so)} {len(so)}개사)')
    g = r['geo'] or {}
    if g.get('inCard'):
        pr.append('안내가 #insight-card 안')
    if g.get('ariaHidden'):
        pr.append('aria-hidden 안')
    if need_visible and g.get('out'):
        pr.append('화면이나 스크롤 패널의 보이는 영역 밖')
    return pr


def layout_problems(r):
    pr = []
    if r['clipped']:
        pr.append(f'잘린 패널 {r["clipped"]}')
    if r['hOver']:
        pr.append(f'가로 오버플로 {r["hOver"]}px')
    g = r['geo']
    if g and g['why']:
        pr.append(f'안내 잘림 {g["why"]}')
    if g and g['overlap']:
        pr.append(f'안내 겹침 {g["overlap"]}')
    if g and g['wordBreak'] != 'keep-all':
        pr.append(f'안내 word-break {g["wordBreak"]}(기대 keep-all)')
    if g and g['midBreaks']:
        pr.append(f'안내 어절 중간 줄바꿈 {g["midBreaks"]}')
    return pr


def evaluate(A, B=None):
    st, ev = A['states'], A['events']
    fails = {k: [] for k in 'abcdefghi'}

    for sz in SIZES:
        r = st[f'{sz}:default']
        pr = note_problems(r)
        if r['top'] == r['card']:
            pr.append(f'기본 상태인데 두 수가 같음({r["top"]})')
        fails['a'] += [f'{sz} 기본: {x}' for x in pr]

    for k in ('1920x1080:b:custom', 'scan:all:4'):
        r = st[k]
        if r['top'] != r['card']:
            fails['b'].append(f'{k}: 두 수가 다름({r["top"]}, {r["card"]})')
        if r['noteAll']:
            fails['b'].append(f'{k}: 두 수가 같은데 안내 {r["noteAll"]}개')

    u, rc = st['1920x1080:c:unchecked'], st['1920x1080:c:rechecked']
    if not ev.get('c_missing'):
        fails['c'].append('기본 상태에 요약지에 없는 선택 항목이 없어 확인 못 함')
    if u['top'] != u['card'] or u['noteAll']:
        fails['c'].append(f'해제 뒤 목록 위 {u["top"]}, 요약지 {u["card"]}, 안내 {u["noteAll"]}개(기대: 같은 수, 안내 0)')
    pr = note_problems(rc)
    if rc['top'] == rc['card']:
        pr.append('재추가 뒤 두 수가 같음')
    fails['c'] += [f'재추가 뒤: {x}' for x in pr]

    for k, r in st.items():
        if k.startswith('scan:'):
            fails['d'] += [f'{k}: {x}' for x in note_problems(r, need_visible=False)]

    pt = ev.get('print')
    if not pt:
        fails['e'].append('인쇄 영역을 만들지 못함')
    else:
        if pt['gap']:
            fails['e'].append(f'인쇄 영역 안 안내 {pt["gap"]}개')
    note_txt = st['1920x1080:default']['note']
    if note_txt and pt and note_txt in pt['text']:
        fails['e'].append('인쇄 영역에 안내 문장')
    cp = ev.get('copy')
    if cp is None:
        fails['e'].append('요약지 복사 글을 받지 못함')
    elif note_txt and (note_txt in cp or note_txt[:20] in cp):
        fails['e'].append('요약지 복사 글에 안내 문장')
    for k, r in st.items():
        if r['geo'] and r['geo']['inCard']:
            fails['e'].append(f'{k}: 안내가 #insight-card 안')

    for k, r in st.items():
        fails['g'] += [f'{k}: {x}' for x in layout_problems(r)]

    if B:
        bst = B['states']
        for k, r in st.items():
            b = bst.get(k)
            if not b:
                fails['e'].append(f'{k}: 고치기 전 빌드에 같은 상태 없음')
                continue
            if r['insOver'] != b['insOver']:
                fails['e'].append(f'{k}: A4 표시 {b["insOver"]} -> {r["insOver"]}')
            if r['cardText'] != b['cardText']:
                fails['f'].append(f'{k}: 요약지 본문 글자가 다름')
            bc = {x.split(' ')[0] for x in b['clipped']}
            new_c = [x for x in r['clipped'] if x.split(' ')[0] not in bc]
            if new_c:
                fails['g'].append(f'{k}: 새로 잘린 패널 {new_c}')
            new_h = sorted(set(r['hScroll']) - set(b['hScroll']))
            if new_h:
                fails['g'].append(f'{k}: 새 내부 가로 스크롤 {new_h}')

    for sz in SHEET_SIZES:
        r = st[f'{sz}:default']
        pr = note_problems(r, need_visible=False)
        if r['top'] == r['card']:
            pr.append('기본 상태인데 두 수가 같음')
        fails['h'] += [f'{sz} 기본: {x}' for x in pr]
        fails['h'] += [f'{sz} 요약지 보기 버튼 뒤: {x}' for x in note_problems(st[f'{sz}:sheet:gocard'])]
        fails['h'] += [f'{sz} life:6: {x}' for x in note_problems(st[f'{sz}:life:6'], need_visible=False)]
        toasts = ev.get(f'toast:{sz}', [])
        if len(toasts) < 4:
            fails['h'].append(f'{sz}: 토스트 확인 {len(toasts)}건(기대 4건)')
        for name, text, top in toasts:
            mm = re.search(r'\((\d[\d,]*)건\)', text or '')
            got = int(mm.group(1).replace(',', '')) if mm else None
            if got != top:
                fails['h'].append(f'{sz} {name}: 토스트 "{text}" 건수 {got}, 목록 위 {top}')
        for k in (f'{sz}:sheet:rechecked',):
            if k in st:
                fails['h'] += [f'{k}: {x}' for x in note_problems(st[k], need_visible=False)]

    log = A['log']
    fails['i'] += log['errors'] + [f'외부 요청 {u}' for u in log['external']]
    if B:
        fails['i'] += [f'(고치기 전 빌드) {x}' for x in B['log']['errors']]
    return fails


LABEL = {
    'a': '여섯 해상도 기본 상태의 안내와 값 일치',
    'b': '두 수가 같은 상태에서 안내 없음',
    'c': '해제하면 없어지고 다시 추가하면 나옴',
    'd': '범위 셋 x 기준 종형 10개의 안내 일치',
    'e': '요약지 밖, 인쇄와 복사 글에 없음, A4 표시 같음',
    'f': '요약지 본문 글자 같음',
    'g': '잘린 패널, 가로 오버플로, 안내 잘림과 겹침, 안내 줄바꿈',
    'h': '시트 모드 안내와 토스트 건수',
    'i': '콘솔 오류와 외부 요청',
}


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0], formatter_class=argparse.RawDescriptionHelpFormatter,
                                 epilog='예: python out/check63.py site/proto/console4.html --before out/before.html --out out/check63.json')
    ap.add_argument('html')
    ap.add_argument('--before')
    ap.add_argument('--out')
    a = ap.parse_args()
    with sync_playwright() as p:
        br = p.chromium.launch()
        A = collect(br, a.html)
        B = collect(br, a.before) if a.before else None
        br.close()
    fails = evaluate(A, B)
    scan = []
    for k, r in A['states'].items():
        if k.startswith('scan:'):
            _, scope, i = k.split(':')
            scan.append({'scope': scope, 'idx': int(i), 'base': r['base'], 'top': r['top'], 'card': r['card'], 'note': r['note'], 'missing': [x['title'] for x in r['missing']], 'sumOrgs': r['sumOrgs']})
    total = 0
    for k in 'abcdefghi':
        skip = ' (--before 없음: 비교 생략)' if k in 'f' and not B else ''
        print(f'({k}) {LABEL[k]}: 실패 {len(fails[k])}{skip}')
        for x in fails[k][:12]:
            print('    ', x)
        if len(fails[k]) > 12:
            print(f'     ... 외 {len(fails[k]) - 12}건')
        total += len(fails[k])
    if not B:
        print('참고: --before 를 주지 않아 (e)의 A4 비교, (f), (g)의 고치기 전 대비 비교는 하지 않았다')
    sd = A['states']
    print('기본 상태 안내 문장(1920x1080):', sd['1920x1080:default']['note'] or '없음')
    print('토스트:', json.dumps({k: v for k, v in A['events'].items() if k.startswith('toast:')}, ensure_ascii=False))
    if a.out:
        Path(a.out).write_text(json.dumps({'after': A, 'before': B, 'fails': fails, 'scan': scan}, ensure_ascii=False, indent=1), encoding='utf-8')
        print('->', a.out)
    print(f'실패 {total}')
    sys.exit(1 if total else 0)


if __name__ == '__main__':
    main()
```
