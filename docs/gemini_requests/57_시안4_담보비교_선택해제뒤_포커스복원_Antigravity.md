# 요청 57. 넓힌 범위에서 담보 선택을 해제한 뒤 선택했던 막대의 키보드 포커스가 사라짐 (Antigravity 개발 에이전트용)

**한 줄 요약**: PR 28번(요청 55, 브랜치 `antigravity/dict-scope-tabs-fix2`)은 넓힌 범위의 담보 비교 탭에서 담보 선택을 해제한 뒤 상세 영역이 잘리는 것을 고쳤지만, 해제 뒤 보정하면서 상세 영역(`#cv-zoom-box`)을 새로 그려 방금 키보드 포커스를 돌려받은 막대를 지웁니다. 요약 바가 두 행인 조건에서 담보를 선택한 채 상세 영역을 다시 그린 뒤 해제하면 포커스가 `BODY`로 빠져, 키보드 사용자가 선택했던 막대에서 다음 조작을 이어 갈 수 없습니다. 새 브랜치에서 이것을 고칩니다.

- PR 28번은 요청 55의 끝내는 기준을 모두 통과해 2026-12-09에 `main`에 머지했습니다(`f9e9019`). 이 문서는 그 검수에서 나온 후속입니다. 요청 55의 끝내는 기준은 잘림만 정했으므로 이 현상은 PR 28번의 머지를 막지 않았습니다.
- 이 현상은 배포 화면(기본 범위, 요약 바 한 행)에는 없습니다. 넓힌 범위에서만 생기므로 화면 범위를 넓히기 전에 머지돼야 합니다.
- 측정은 Claude 쪽 서버에서 Playwright(Chromium)로 했습니다. 측정 스크립트 `check57.py`의 전문은 5-2절에 있습니다.
- 코드 행 번호는 PR 28번 머지 뒤의 `origin/main` 기준입니다. 행이 어긋나면 함수 이름과 선택자로 찾습니다.
- 이 문서는 `tab4.src.js`만 고치므로 관계 그래프 요청과 순서에 관계없습니다. 빌드 산출물과 기록 파일만 겹치므로, 나중에 머지되는 쪽이 `git merge origin/main` 뒤 다시 빌드합니다.

## 사람이 할 일

Antigravity 앱 세션에 이 지시를 넣습니다(시작 조건인 PR 28번 머지는 충족됐습니다).

> `git fetch origin` 뒤 `git switch -c antigravity/cover-unselect-focus origin/main` 으로 브랜치를 만들고 `docs/gemini_requests/57_시안4_담보비교_선택해제뒤_포커스복원_Antigravity.md` 를 읽어 0절의 시작 조건을 확인한 다음 2절을 고치고 `main` 으로 가는 PR 을 연다. 확인은 재조립(`gen_cover.py --assemble`), 재빌드, `check57.py` 의 1280x600 한 조건(넓힌 범위와 기본 범위), 용어 검사까지만 하고 고치기 전 값 측정, `check57.py` 의 조건 넷 전체 실행, `check55.py`, `graph_check.py` 전체 실행, `check51.py`, `check49.py`, `pytest` 전체는 생략한다(Claude 가 검수에서 실행한다). 끝나는 대로 바로 푸시하고 기록은 짧게 적는다. 한도가 다하면 거기까지 푸시하고 기록한다.

---

## 0. 출발 브랜치와 넘기는 방법

1. `git fetch origin` 뒤 `origin/main`에서 브랜치 `antigravity/cover-unselect-focus`를 만듭니다.
2. 시작 조건: PR 28번이 머지돼 있어야 합니다. `git grep -c scheduleTwoRowRefitOnUnselect origin/main -- proto_src/console4/tab4.src.js`의 값이 1 이상인지 확인합니다. 아무것도 출력되지 않으면(머지 전) 시작하지 않고 기록에만 적습니다.
3. `main`에 직접 푸시하지 않습니다. 끝나면 `main`으로 가는 PR을 엽니다.
4. 작업 중에 `origin/main`이 바뀌면 리베이스가 아니라 머지로 받습니다. `docs/antigravity_log.md`가 충돌하면 두 절을 모두 남기고, `site/proto/console4.html`은 손으로 합치지 않고 `python proto_src/console4/build.py`로 다시 빌드합니다. `tab4.js`는 `python proto_src/console4/gen_cover.py --assemble`로 다시 조립합니다.
5. 고치기 전 값은 측정하지 않아도 됩니다. 5-4절의 "지금 값"(Claude 쪽 서버에서 측정)을 고치기 전 값으로 씁니다. 고치는 동안과 끝낸 뒤의 측정은 1280x600 한 조건으로 합니다(5-3절. 넓힌 범위 약 3분 30초). 조건 넷 전체 실행은 Claude가 검수에서 합니다.
6. 한도가 다하면 그때까지 고친 것을 커밋해 푸시하고, PR 글과 `docs/antigravity_log.md`에 어디까지 했는지 적습니다.

## 1. 배경

- 넓힌 범위(대분류 14개, 급부유형 10개)에서 요약 바가 두 행(`.is-two-rows`)이 되면 `fitTwoRowStageHeight`가 막대 높이를 줄여 상세 영역을 `#z-center` 안에 맞춥니다. 담보를 선택한 상태(`#z-right.is-picked`)에서는 이 보정을 건너뜁니다.
- PR 28번은 선택을 해제하면 보정을 다시 실행하게 했습니다. `fitTwoRowStageHeight`가 마지막으로 받은 상세 영역 그리기 함수를 `stageEl._renderTwoRowZoom`에 저장하고, 새 함수 `scheduleTwoRowRefitOnUnselect`, `runTwoRowRefitIfUnselected`, `disconnectUnpickTwoRowObs`가 `App.on('select')`(선택이 빈 경우)와 `renderStage`(선택이 없는 경우)에서 보정을 실행합니다. `#z-right`에 `is-picked`가 남아 있으면(애니메이션을 켠 경우의 닫기 애니메이션 중) `class` 속성을 감시하는 `MutationObserver`로 `is-picked`가 빠지는 순간 한 번 더 보정합니다. 보정이 필요하면 `zoomBox.innerHTML`을 새로 씁니다.
- 검수 결과: 요청 55의 끝내는 기준(넓힌 범위 `check55.py` 모든 경로 0 등)은 모두 통과했습니다. 다만 보정으로 `zoomBox.innerHTML`을 새로 쓰는 시점이 `core.js`가 포커스를 돌려준 뒤라서, 선택했던 막대의 키보드 포커스가 사라지는 결함이 하나 남았습니다. 이 문서는 그 결함만 다룹니다.
- 측정에 쓴 빌드는 넷입니다. 넷 모두 2026-12-07 07:03 주간 마감 자료입니다.

  | 이름 | 코드 | 자료 범위 |
  | --- | --- | --- |
  | 넓힌(PR 28) | PR 28번 머지 뒤 `main` | 넓힌 범위(`--scope all`) |
  | 넓힌(PR 28 전) | PR 28번 머지 전 `main`(`6339c5f`) | 넓힌 범위 |
  | 기본(PR 28) | PR 28번 머지 뒤 `main` | 기본 범위(배포 화면) |
  | 기본(PR 28 전) | PR 28번 머지 전 `main`(`6339c5f`) | 기본 범위 |

- 기준 종형은 요청 55와 같이 둘을 씁니다. 첫 화면의 기본 기준 종형(`EPOST_P500130_099c2b`, 표의 "기본")과 담보가 가장 많은 `EPOST_P400083_33bf47`(넓힌 범위 330행, 표의 "330행")입니다.

## 2. 고칠 것

모든 기준에 공통으로 지킬 것:

- 글자 크기를 줄이지 않습니다. 새 색과 새 문구를 추가하지 않습니다.
- 구현 방법은 정하지 않습니다. 끝내는 기준을 지키는 방법이면 됩니다. 선택한 방법과 이유를 기록에 적습니다.

### 1번. 해제 뒤 보정으로 상세 영역을 다시 그리면 선택했던 막대의 키보드 포커스가 사라짐

- **현상**: 넓힌 범위의 담보 비교 탭에서 요약 바가 두 행이고 해제 뒤 보정이 필요한 조건(아래 표에서 막대 높이가 바뀌는 7개 조합)에서, 담보 막대를 선택한 채 상세 영역을 다시 그리는 조작(요약 바 구간을 갔다가 돌아옴, 창 높이 변경, 기준 종형이나 비교 타사 범위를 바꿨다가 원래 값으로 다시 바꿈)을 한 뒤 Esc 또는 상세 패널의 닫기 버튼(`#ev-x`)으로 선택을 해제하면 `document.activeElement`가 `BODY`가 됩니다. PR 28 전 빌드에서는 같은 조작 뒤 포커스가 선택했던 막대(`.cvp-slot`)에 있습니다. 키보드 사용자는 다음 Tab이나 방향키 조작을 선택했던 막대에서 이어 갈 수 없습니다. 애니메이션을 켠 상태와 끈 상태 모두 같습니다.
- **생기지 않는 경우**: 선택한 뒤 바로 해제하는 경우(`sel_esc`, 다시 그리지 않으므로 보정이 필요 없음), 해제 뒤 보정이 필요 없는 조합(넓힌 범위 1366x768의 330행 종형), 기본 범위 빌드(배포 화면, 요약 바 한 행)에서는 포커스가 선택했던 막대에 남습니다.
- **재현**: 넓힌 범위 빌드를 1280x600으로 열고 `App.set({ tab: 'cover' })`(애니메이션은 켬과 끔 어느 쪽이든). 첫 담보 막대(`#cv-zoom-box .cvp-slot[data-sid]:not([data-nodata])`, 기본 기준 종형에서는 `data-sid="STD_CA_TX_CHEMO"`)를 클릭해 선택하고, 요약 바의 다른 구간(`#cv-ov-segs .cv-ov-seg:not(.is-on)`)을 클릭했다가 원래 구간을 다시 클릭한 뒤 Esc를 누릅니다. 1.5초 뒤 `document.activeElement.tagName`이 `BODY`이고, `#cv-plot-area`의 `--plot-h`가 124px에서 64px로 줄어 있습니다(PR 28번의 보정). PR 28 전 빌드에서는 `BUTTON`(`data-sid` `STD_CA_TX_CHEMO`)이고 `--plot-h`는 124px 그대로입니다(잘림이 있음). `check57.py`의 `seg_back_esc` 경로로 측정합니다.
- **측정값**(`check57.py`, 애니메이션 켬과 끔의 값이 모든 조합에서 같아 한 번만 적었습니다). 값은 "넓힌(PR 28) / 넓힌(PR 28 전)"의 해제 뒤 포커스입니다. "막대"는 포커스가 선택했던 담보의 막대에 있다는 뜻이고, "잘림"은 해제 뒤 `zcScroll`, `headCut`, `barCut`, `maxPx` 가운데 0이 아닌 것이 있다는 뜻입니다. 막대 높이는 넓힌(PR 28)의 `seg_back_esc` 경로에서 해제 직전과 해제 뒤의 `--plot-h`입니다. 경로의 뜻은 5-2절 스크립트 첫머리에 있습니다.

  | 조건 | 기준 종형 | 요약 바 행 수 | 막대 높이 | `sel_esc` | `seg_back_esc` | `resize_esc` | `base_esc` | `peer_esc` | `page_esc` | `close_btn` |
  | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
  | 1366x768 | 기본 | 2 | 124px → 105px | 막대 / 막대 | BODY / 막대 잘림 | BODY / 막대 잘림 | BODY / 막대 잘림 | BODY / 막대 잘림 | BODY / BODY 잘림 | BODY / 막대 잘림 |
  | 1366x768 | 330행 | 2 | 124px → 124px | 막대 / 막대 | 막대 / 막대 | 막대 / 막대 | 막대 / 막대 | 막대 / 막대 | BODY / BODY | 막대 / 막대 |
  | 1280x600 | 기본 | 2 | 124px → 64px | 막대 / 막대 | BODY / 막대 잘림 | BODY / 막대 잘림 | BODY / 막대 잘림 | BODY / 막대 잘림 | BODY / BODY 잘림 | BODY / 막대 잘림 |
  | 1280x600 | 330행 | 2 | 124px → 85px | 막대 / 막대 | BODY / 막대 잘림 | BODY / 막대 잘림 | BODY / 막대 잘림 | BODY / 막대 잘림 | BODY / BODY 잘림 | BODY / 막대 잘림 |
  | 1366x650 | 기본 | 2 | 124px → 64px | 막대 / 막대 | BODY / 막대 잘림 | BODY / 막대 잘림 | BODY / 막대 잘림 | BODY / 막대 잘림 | BODY / BODY 잘림 | BODY / 막대 잘림 |
  | 1366x650 | 330행 | 2 | 124px → 85px | 막대 / 막대 | BODY / 막대 잘림 | BODY / 막대 잘림 | BODY / 막대 잘림 | BODY / 막대 잘림 | BODY / BODY 잘림 | BODY / 막대 잘림 |
  | 터치 1280x680 | 기본 | 2 | 124px → 64px | 막대 / 막대 | BODY / 막대 잘림 | BODY / 막대 잘림 | BODY / 막대 잘림 | BODY / 막대 잘림 | BODY / BODY 잘림 | BODY / 막대 잘림 |
  | 터치 1280x680 | 330행 | 2 | 124px → 85px | 막대 / 막대 | BODY / 막대 잘림 | BODY / 막대 잘림 | BODY / 막대 잘림 | BODY / 막대 잘림 | BODY / BODY 잘림 | BODY / 막대 잘림 |

  - 요약 행: 넓힌(PR 28)은 "경로 112 focusLost 70 scrollMoved 0 잘림 0 해제되지 않음 0 건너뜀 0 pageerror 0", 넓힌(PR 28 전)은 "경로 112 focusLost 0 scrollMoved 0 잘림 84 해제되지 않음 0 건너뜀 0 pageerror 0"입니다. `focusLost` 70은 위 표의 7개 조합 x 다섯 경로(`seg_back_esc`, `resize_esc`, `base_esc`, `peer_esc`, `close_btn`) x 애니메이션 켬과 끔입니다.
  - `page_esc`(선택한 채 다음 페이지로 넘겨 선택했던 막대가 화면에 없는 경우)는 두 빌드 모두 `BODY`입니다. 이 경로는 고치지 않아도 됩니다(요구 3).
  - 다시 그리는 경로에서는 해제 직전에 이미 포커스가 `BODY`입니다(두 빌드 모두. 선택한 채 상세 영역을 다시 그리면 포커스가 있던 막대도 새로 그려지기 때문입니다). Esc를 누르면 `core.js`의 `unselect`가 선택했던 막대에 포커스를 돌려주고, PR 28 전 빌드는 그 상태가 유지되지만 PR 28 빌드는 그 직후 보정이 막대를 새로 그려 포커스가 다시 `BODY`로 빠집니다.
  - 해제 때 `#cv-zoom-box`의 자식 요소 변경 횟수(`zoomMut`, `MutationObserver`의 `childList` 기록 수)는 넓힌(PR 28)의 다시 그리는 경로에서 애니메이션을 끄면 1입니다. 켜면 막대 높이가 64px로 줄어드는 조합(기본 기준 종형의 1280x600, 1366x650, 터치 1280x680)에서 2이고, 나머지 다시 그리는 조합(1366x768의 기본, 1280x600과 1366x650과 터치 1280x680의 330행)에서는 1입니다. PR 28 전 빌드는 모든 경로에서 0입니다.
- **위치**(PR 28번 머지 뒤 `origin/main`):
  - `core.js` 4422~4446행 `function unselect(o = {})`. 4434행 `applySelectionState`, 4435행 `hideEv()` 뒤에 4436~4443행에서 선택했던 담보의 요소(`[data-pick="<선택 키>"]`, 담보 비교에서는 `.cvp-slot` 버튼)에 `hit.focus({ preventScroll: true })`로 포커스를 돌려주고, 그다음 4445행에서 `emit('select', st.tab, null)`을 보냅니다. Esc는 4734행, 상세 패널의 닫기 버튼(`#ev-x`)은 6284행에서 `unselect({ restoreFocus: true })`를 부릅니다. 애니메이션을 켜면 4204~4212행(`showUnselectedEv`의 `zrIn._evAnim.onfinish`)의 4207행에서 `#z-right`의 `is-picked`를 뺍니다. `core.js`는 수정 금지 파일입니다.
  - `tab4.src.js` 2962~2973행 `App.on('select', ...)`. 2969행 `if (!curSel) scheduleTwoRowRefitOnUnselect(stageEl);`가 위 `emit` 안에서 실행됩니다. 즉 포커스를 돌려준 뒤입니다.
  - `tab4.src.js` 770~787행 `scheduleTwoRowRefitOnUnselect`. 773행에서 `runTwoRowRefitIfUnselected`를 바로 실행하고, `is-picked`가 남아 있으면 775~786행의 `MutationObserver`가 `is-picked`가 빠지는 순간 780행에서 한 번 더 실행합니다.
  - `tab4.src.js` 757~768행 `runTwoRowRefitIfUnselected`. 761행에서 `fitTwoRowStageHeight`를 부르고, 보정했으면 762~764행에서 `syncCoverSelectionAndFilter`, `positionOvBracket`, `scrollSelectedBarIntoCenter`를 부릅니다.
  - `tab4.src.js` 710~747행 `fitTwoRowStageHeight`. 715행에서 그리기 함수를 `stageEl._renderTwoRowZoom`에 저장하고, 719~721행에서 선택 상태(`is-picked`, 닫기 애니메이션 중인지)를 판단합니다. 보정이 필요하면 736행과 743행 `zoomBox.innerHTML = renderZoom({ barTrim, lblTrim });`로 상세 영역을 새로 씁니다. 이때 포커스가 있던 막대 요소가 지워집니다.
  - `tab4.src.js` 1008행부터 `renderStage`. 1111행 `if (!c.st.sel.cover) scheduleTwoRowRefitOnUnselect(stageEl);`도 같은 보정을 부릅니다(선택이 없을 때만).
  - 참고: 막대는 `tab4.src.js` 650행의 `<button type="button" class="cvp-slot ..." data-pick="..." data-sid="...">`입니다. 855행부터 `scrollSelectedBarIntoCenter`는 선택이 없으면 866행에서 `#z-center`의 `scrollTop`을 0으로 되돌립니다.
- **요구**:
  1. 보정으로 상세 영역을 다시 그린 뒤에도, 선택했던 담보의 막대가 화면에 있으면 키보드 포커스가 그 막대에 있어야 합니다(PR 28 전 빌드와 같은 요소). 방법은 자유입니다. 예: 다시 그리기 전에 포커스가 상세 영역 안의 막대에 있으면 그 막대의 `data-sid`를 기억했다가, 다시 그린 뒤 같은 `data-sid`의 막대에 `focus({ preventScroll: true })`를 실행한다. 애니메이션을 켜면 조합에 따라 다시 그리기가 한 번 또는 두 번 일어나므로, 몇 번을 그리든 마지막 그리기 뒤에 포커스가 그 막대에 있어야 합니다.
  2. 포커스를 돌려줄 때 화면이 스크롤되지 않아야 합니다(`#z-center`와 페이지 모두).
  3. 선택했던 담보의 막대가 화면에 없는 경우(선택한 채 페이지를 넘긴 뒤 해제, `page_esc`)는 PR 28 전 빌드와 같은 결과이면 됩니다(지금 두 빌드 모두 `BODY`).
  4. 사용자가 해제 뒤 이미 다른 요소로 포커스를 옮긴 경우(감시로 늦게 실행되는 보정. 애니메이션을 켜면 Esc 뒤 약 0.6초에 `is-picked`가 빠지고 그때 실행됩니다)에는 포커스를 빼앗지 않습니다. 포커스가 상세 영역 밖에 있으면 옮기지 않는 방식이면 됩니다. `check57.py`는 이 경우를 측정하지 않으므로 끝내는 기준 7의 방법으로 확인합니다.
  5. PR 28번이 고친 잘림은 그대로 없어야 하고, 선택한 상태의 배치와 기본 범위 화면은 바꾸지 않습니다. `core.js`는 수정 금지입니다. 잘림은 `check57.py`가 같은 경로에서 함께 측정합니다. 선택한 상태의 배치와 기본 범위 화면이 바뀌지 않았는지는 Claude가 검수에서 요청 51의 `check51.py snap`과 `cmp`, 요청 55의 `check55.py`로 확인합니다.
- **끝내는 기준**(1~3과 7은 Antigravity가 확인해 PR 글에 적고, 4~6의 전체 실행은 Claude가 검수에서 합니다):
  1. 넓힌 범위 고친 뒤 빌드의 `check57.py` 1280x600 한 조건(기준 종형 둘, 애니메이션 켬과 끔, 28 경로)의 요약 행이 "경로 28 focusLost 0 scrollMoved 0 잘림 0 해제되지 않음 0 건너뜀 0 pageerror 0"입니다. 지금 값은 "경로 28 focusLost 20 scrollMoved 0 잘림 0 ..."입니다.
     - 스크롤은 `scrollMoved`로 봅니다. 해제 직전과 뒤의 `#z-center.scrollTop` 차이(`scrollDelta`의 첫 값)는 지금 모든 빌드에서 0이 아닙니다(선택한 상태에서는 선택한 막대가 보이게 `#z-center`를 스크롤하고, 해제하면 866행이 맨 위로 되돌립니다). 그래서 해제 뒤 `#z-center.scrollTop`이 0이고 `window.scrollY`가 해제 전과 같으면 스크롤되지 않은 것으로 봅니다.
  2. 같은 결과에서 `page_esc`를 뺀 여섯 경로의 해제 뒤 포커스(`active`)가 모두 선택했던 담보의 막대이고, `page_esc`는 5-4절의 PR 28 전 값(`BODY`)과 같습니다.
  3. 기본 범위 고친 뒤 빌드의 `check57.py` 1280x600 한 조건(`--base default`, 14 경로)의 요약 행이 "경로 14 focusLost 0 scrollMoved 0 잘림 0 해제되지 않음 0 건너뜀 0 pageerror 0"이고, `page_esc`만 `BODY`, 나머지 여섯 경로는 선택했던 막대입니다(지금 값과 같음).
  4. (Claude 검수) `check57.py` 조건 넷 전체: 넓힌 범위 112 경로의 요약 행이 "focusLost 0 scrollMoved 0 잘림 0 해제되지 않음 0 건너뜀 0 pageerror 0"이고, `check57.py --cmp <넓힌 범위 PR 28 전 결과> <넓힌 범위 고친 뒤 결과>`의 마지막 두 행이 "해제 뒤 스크롤이 다른 경로 0"과 "포커스가 다른 경로 0"입니다(`page_esc` 포함). 기본 범위 56 경로는 `--cmp <고치기 전 결과> <고친 뒤 결과>`의 마지막 두 행이 0입니다.
  5. (Claude 검수) 요청 55의 `check55.py`(넓힌 범위와 기본 범위): 모든 경로가 `zcScroll` 0, `headCut` 0, `barCut` 0, `maxPx` 0이고 "선택이 해제되지 않았다"가 없습니다. 요청 51의 `check51.py snap`과 `cmp`(기본 범위): 다른 항목 0. `python -m pytest -q` 실패 0.
  6. 용어 검사(`terms_check.py --built`) 0건. 고친 내용을 커밋한 뒤 재조립(`gen_cover.py --assemble`)과 재빌드(`build.py`)를 다시 실행해도 `git status`에 변경이 없습니다(커밋한 `tab4.js`와 빌드 산출물이 원본에서 그대로 나온다는 뜻입니다). 글자 크기를 줄이지 않고 새 색과 새 문구를 추가하지 않습니다(`git diff origin/main -- proto_src/console4/tab4.src.js`의 추가 행에 `font-size`, `font` 값, 새 색 값, 새 문구 키가 없어야 합니다).
  7. 요구 4: 넓힌 범위 고친 뒤 빌드를 1280x600, 애니메이션을 켠 상태로 열고 2절 1번의 재현 순서대로 조작한 뒤, Esc를 누르고 0.3초 안에 Tab을 한 번 눌러 포커스를 다른 요소로 옮깁니다. 1초 뒤 `document.activeElement`가 Tab으로 옮긴 그 요소 그대로인지 확인해 PR 글에 적습니다(`check57.py`는 이 경우를 측정하지 않습니다).

## 3. 알림 (고치지 않아도 됩니다)

PR 28번 검수에서 나온 것 가운데 결함으로 보지 않고 이 문서에서도 고치라고 하지 않는 것입니다. 고치지 않아도 되고, 원인이나 의견이 있으면 PR 글의 "알림에 대한 의견"에 적습니다. 코드에 넣으려면 먼저 PR 글에 제안으로 적습니다(사용자와 정합니다).

1. **애니메이션을 켠 상태의 두 단계 축소**: 애니메이션을 켠 상태에서 Esc로 해제하면 막대가 두 단계로 줄어듭니다. 넓힌 범위 1280x600의 기본 기준 종형에서 닫기 애니메이션 중에 124px에서 97px로, `is-picked`가 빠진 뒤 97px에서 64px로 줄어듭니다(검수 에이전트가 3회 측정). 늘어나는 단계는 없습니다. 다시 그리기가 두 번인 조합은 2절 1번의 `zoomMut` 설명에 있습니다.
2. **닫기 애니메이션 도중에 다른 막대를 선택한 경우의 막대 높이**: 닫기 애니메이션 도중(Esc 40ms 뒤)에 다른 막대를 선택하면 선택 상태의 막대 높이가 97px로 남습니다. PR 28 전 빌드는 같은 경로에서 124px이고, 닫힘을 기다린 뒤 선택하면 64px입니다. 잘림과 오류는 없습니다(1회 측정).
3. **`renderStage`의 `requestAnimationFrame` 안의 콜백 저장**: `renderStage`의 `requestAnimationFrame`(1113~1117행) 안에서 `fitTwoRowStageHeight`가 처음 구간의 그리기 함수(`renderInitZoom`)를 `stageEl._renderTwoRowZoom`에 다시 저장합니다. 그 한 프레임 안에 구간을 바꾸면 이전 구간의 그리기 함수가 저장될 수 있습니다. 코드에서 본 순서이고 재현하지는 못했습니다.
4. **PR 28번 글의 "제안"**: 낮은 높이의 넓힌 범위에서 막대를 줄이는 대신 상세 영역 높이를 늘리는 방안은 사용자와 정할 일이라 이 문서에서 다루지 않습니다.
5. **애니메이션 "줄임"(`motion: 'calm'`) 상태**: 측정하지 않았습니다(`check57.py`는 켬과 끔만 측정합니다). 닫기 애니메이션 시간이 0.55배라 `is-picked`가 빠지는 시점이 다릅니다. 시간이 남으면 `check57.py`에 `--motion calm`을 주어 넓힌 범위 1280x600을 실행하고 결과를 PR 글에 적습니다(필수는 아닙니다).

## 4. 고치지 않을 것, 수정할 수 있는 파일과 금지 파일

요청 55의 4절과 같은 범위입니다. 이번에는 `tab4.css`를 고칠 일이 없으므로 고치지 않습니다.

- **고치지 않을 것**: 기본 범위 화면, 담보를 선택한 상태(상세 패널이 열린 상태)의 배치, PR 28번이 고친 해제 뒤 보정의 결과(막대 높이와 잘림 없음), 요청 49에서 정한 요약 바 배치 규칙과 그리드, 관계 그래프 탭, 비교 결과와 그 색, 3절의 알림 항목. 선택한 채 상세 영역을 다시 그리면 해제 전에 이미 포커스가 `BODY`로 빠지는 것(PR 28 전 빌드와 같습니다. 5-4절의 `active0`)도 이번 범위가 아닙니다.
- **수정 가능**: `proto_src/console4/tab4.src.js`(고친 뒤 `python proto_src/console4/gen_cover.py --assemble`로 `tab4.js`를 다시 조립), 빌드 산출물 `site/proto/console4.html`(`python proto_src/console4/build.py`로만), 기록 `docs/antigravity_log.md`.
- **수정 금지**: `core.js`(선택 해제와 포커스 복원은 `core.js`의 `unselect`에 있지만 고치지 않습니다), `tab4.css`, `tab1.js`, `tab2.js`, `tab3.js`, `tab5.js`, `tab5.css`, `tab6.js`, `tab6.css`, `style.css`, 점검 도구(`graph_check.py`, `shoot.py`, `terms_check.py`), 화면 자료(`proto_src/console4/*.json`), `tab4.js`를 손으로 고치는 것, `src/`, `scripts/`, `tests/`, `data/`, `docs/`(기록 파일 제외), `site/`의 다른 파일, `src/postlife/config.py`의 화면 범위 설정. 측정 스크립트는 저장소 밖(`out/`)에 두고 결과만 기록합니다.

## 5. 확인 방법

### 5-1. 테스트 빌드

요청 51의 5-1절(요청 55의 5-1절이 그대로 쓴 명령)을 그대로 씁니다. 모두 저장소 밖(git 제외 폴더 `out/`)에 만들고 커밋하지 않습니다. 화면 코드를 고칠 때마다 넓힌 범위 빌드는 복사부터 다시 합니다.

```bash
mkdir -p out
# 0. 고치기 전 비교용(필수 아님. 고치기 전 값은 5-4절의 지금 값을 쓰면 된다. 직접 비교하려면 브랜치를 만든 직후, 고치기 전에 한 번만)
git show origin/main:site/proto/console4.html > out/base_before.html
rm -rf out/console4_wide_before && cp -r proto_src/console4 out/console4_wide_before
python scripts/export_app_data.py --out out/console4_wide_before --scope all
python proto_src/graph/build_data.py out/console4_wide_before/graph.json --scope all
python proto_src/console4/build.py out/console4_wide_before.html --src out/console4_wide_before

# 1. 기본 범위(tab4.src.js 를 고쳤으면 먼저 tab4.js 를 다시 조립한다)
python proto_src/console4/gen_cover.py --assemble
python proto_src/console4/build.py

# 2. 넓힌 범위(화면 코드를 고칠 때마다 복사부터 다시 한다)
rm -rf out/console4_wide && cp -r proto_src/console4 out/console4_wide
python scripts/export_app_data.py --out out/console4_wide --scope all
python proto_src/graph/build_data.py out/console4_wide/graph.json --scope all
python proto_src/console4/build.py out/console4_wide.html --src out/console4_wide
```

- 고치기 전에 1번 명령만 실행하면 `git status`에 변경이 없어야 합니다.
- `--scope all`의 출력 경로를 빠뜨리면 커밋되는 자리에 넓힌 자료가 들어갑니다. `export_app_data.py`와 `build_data.py`는 이 경우 멈추지만 `build.py`는 막지 않으므로 넓힌 범위의 출력 경로(`out/console4_wide.html`)를 꼭 줍니다.
- 0번의 `out/console4_wide_before.html`과 `out/base_before.html`은 PR 28번 머지 뒤(고치기 전) 빌드입니다. 끝내는 기준의 "PR 28 전 빌드"(`page_esc`와 포커스 비교)는 PR 28번 머지 전 코드가 필요합니다. 직접 만들려면 아래처럼 하고, 만들지 않으면 5-4절의 PR 28 전 값과 대조합니다(필수는 아닙니다).

```bash
git worktree add out/pre28 6339c5f
rm -rf out/console4_wide_pre28 && cp -r out/pre28/proto_src/console4 out/console4_wide_pre28
cd out/pre28
python scripts/export_app_data.py --out ../console4_wide_pre28 --scope all
python proto_src/graph/build_data.py ../console4_wide_pre28/graph.json --scope all
python proto_src/console4/build.py ../console4_wide_pre28.html --src ../console4_wide_pre28
cd ../..
git worktree remove out/pre28   # 빌드 뒤 워크트리를 지운다. out/console4_wide_pre28.html 은 남는다
```

- Claude 쪽 서버는 이 명령이 아니라 같은 코드의 검수용 워크트리에서 같은 순서(복사, `export_app_data.py --scope all`, `build_data.py --scope all`, `build.py --src`)로 PR 28 전 빌드를 만들었습니다. 위 명령을 그대로 실행해 보지는 않았습니다.

### 5-2. 측정 스크립트 `check57.py`

아래 전문을 `out/check57.py`로 저장하고 저장소 루트에서 `PYTHONPATH=src`로 실행합니다. 잘림(`zcScroll`, `headCut`, `barCut`, `maxPx`)의 정의는 요청 55의 `check55.py`와 같고, 선택, 구간 클릭, 창 높이 변경, 기준 종형과 비교 타사 범위 변경 조작도 `check55.py`에서 가져왔습니다. 애니메이션을 켜고 끈 두 상태를 모두 측정합니다.

```python
"""요청 57 측정. 저장소 밖 임시 폴더(out/)에 두고 저장소 루트에서 PYTHONPATH=src 로 실행한다(스크립트와 출력은 커밋하지 않는다).
Playwright(Chromium)가 필요하고, 외부 요청 없이 로컬 HTML만 file:// 로 연다.

쓰기: python check57.py <HTML> <결과 JSON> [조건,...] [--base 종형ID,...] [--motion on,off]
  조건 끝의 t 는 터치(has_touch, is_mobile). 기본 조건은 넓힌 범위에서 요약 바가 두 행이 되는 1366x768,1280x600,1366x650,1280x680t.
  --base 의 default 는 기준 종형을 바꾸지 않은 첫 화면. 기본은 default,EPOST_P400083_33bf47.
  --motion 은 애니메이션 켬(on)과 끔(off). 기본은 on,off.
  --wait 는 페이지를 연 뒤 기다리는 ms(기본 1500). 다른 측정과 함께 실행해 시간 초과가 나면 늘린다.
비교: python check57.py --cmp <A 결과 JSON> <B 결과 JSON>
  두 결과에 모두 있는 경로에서 해제 뒤 active 가 다른 경로를 출력하고, 마지막 행에 "포커스가 다른 경로 N"을 적는다.
  그 앞 행에 해제 뒤 스크롤(scrollAfter)이 다른 경로 수를 적는다.

담보 비교 탭에서 담보 막대를 클릭해 선택한 뒤 아래 경로로 선택을 해제하고, 해제 뒤 키보드 포커스와 잘림을 측정한다.
경로(모두 새 페이지에서 시작한다)
  sel_esc      : 선택한 뒤 바로 Esc
  seg_back_esc : 선택한 채 요약 바의 다른 구간을 클릭했다가 원래 구간으로 돌아온 뒤 Esc
  resize_esc   : 선택한 채 뷰포트 높이를 40px 줄였다가 되돌린 뒤 Esc
  base_esc     : 선택한 채 기준 종형을 바꿨다가 되돌린 뒤 Esc
  peer_esc     : 선택한 채 비교 타사 범위를 생명보험(life)으로 바꿨다가 되돌린 뒤 Esc
  page_esc     : 페이지가 둘 이상인 구간(지금 구간부터 차례로 찾는다)에서 첫 담보 막대를 선택하고, 다음 페이지로 넘긴 뒤 Esc.
                 선택한 담보의 막대가 화면에 없는 경우다. 그런 구간이 없으면 건너뛴다
  close_btn    : 선택한 채 요약 바의 다른 구간을 클릭했다가 돌아온 뒤 상세 패널의 닫기 버튼(#ev-x)으로 해제. 버튼이 보이지 않으면 건너뛴다
Esc 는 App.state.sel.cover 가 빌 때까지 최대 3번 누른다(누른 횟수 esc). 해제 뒤 #z-right 에서 is-picked 가 빠질 때까지(최대 4초)
기다리고, 다시 500ms 기다린 뒤 측정한다(애니메이션을 끈 경우에도 같다).
기록(경로마다)
  sel         : 선택했던 담보의 선택 키(App.state.sel.cover, 예 s:STD_CA_TX_CHEMO)
  active0     : 해제 직전 document.activeElement 의 태그와 data-sid
  active      : 해제 뒤 document.activeElement 의 태그와 data-sid (예 BUTTON:STD_CA_TX_CHEMO, BODY)
  focusOnSel  : 해제 뒤 포커스가 선택했던 담보의 막대(#cv-zoom-box .cvp-slot[data-pick=sel])에 있는가
  selShown    : 해제 뒤 선택했던 담보의 막대가 화면(#cv-zoom-box)에 보이는가
  scrollDelta : 해제 직전과 해제 뒤의 #z-center.scrollTop 차이와 window.scrollY 차이 [zc, win]. 선택한 상태에서는 선택한 막대가
                보이게 #z-center 를 스크롤하고 해제하면 맨 위(0)로 되돌리므로(tab4.src.js scrollSelectedBarIntoCenter), zc 값은
                고치기 전에도 0이 아닐 수 있다
  scrollAfter : 해제 뒤의 #z-center.scrollTop 과 window.scrollY [zc, win]
  zcScroll, headCut, barCut, maxPx : 해제 뒤 상세 영역 잘림. 요청 55 check55.py 와 같은 정의
  rows        : 요약 바 행 수
  released    : 선택이 해제됐는가(App.state.sel.cover 가 비고 #z-right.is-picked 가 없다)
  plotH       : 해제 직전과 해제 뒤 #cv-plot-area 의 --plot-h(막대 높이)
  zoomMut     : 해제 뒤 측정까지 #cv-zoom-box 의 childList 변경 횟수
  redrawn     : 해제 때 상세 영역을 다시 그렸는가(plotH 가 바뀌었거나 zoomMut 가 1 이상이거나 #cv-zoom-box 가 바뀌었다)
  pageerror   : 그 경로에서 난 페이지 오류
출력 끝의 요약: 측정한 경로 수, 선택했던 담보의 막대가 화면에 있는데 포커스가 거기에 없는 경로 수(focusLost),
  해제 뒤 스크롤이 어긋난 경로 수(scrollMoved: 해제 뒤 #z-center.scrollTop 이 0이 아니거나 window.scrollY 가 해제 전과 다르다), 잘림이 있는 경로 수(cut), 해제되지 않은 경로 수(notReleased), 건너뛴 경로 수, pageerror 수.
"""
import json, sys, time
from pathlib import Path
from playwright.sync_api import sync_playwright

PATHS = ('sel_esc', 'seg_back_esc', 'resize_esc', 'base_esc', 'peer_esc', 'page_esc', 'close_btn')
OTHER_BASE = 'EPOST_P400083_33bf47'
SLOT = '#cv-zoom-box .cvp-slot[data-sid]:not([data-nodata])'
PICKED = "() => !!document.querySelector('#z-right.is-picked')"
SELKEY = "() => App.state.sel.cover || null"

# 요청 55 check55.py 의 STAGE 와 같은 잘림 정의
STAGE = """() => { const box = e => e.getBoundingClientRect();
  const zc = document.getElementById('z-center'); const clip = zc && getComputedStyle(zc).overflowY !== 'visible' ? box(zc) : null;
  const cut = e => { if (!clip) return 0; const r = box(e); const v = [Math.max(r.top, clip.top), Math.min(r.bottom, clip.bottom)];
    return Math.round((r.bottom - r.top) - Math.max(0, v[1] - v[0])); };
  const agg = els => { const cs = els.map(e => [e, cut(e)]); const bad = cs.filter(x => x[1] > 0);
    return { n: els.length, cut: bad.length, maxPx: Math.max(0, ...bad.map(x => x[1])) }; };
  const vis = e => e.offsetWidth > 0 && e.offsetHeight > 0;
  const st = document.getElementById('cv-pillar-stage'); if (!st) return null;
  const heads = [...st.querySelectorAll('.cv-dom-brk *')].filter(e => !e.children.length && e.textContent.trim() && vis(e));
  const bars = [...st.querySelectorAll('.cvp-slot, .cvp-lbl')].filter(vis);
  const segs = [...document.querySelectorAll('#cv-ov-segs .cv-ov-seg')];
  return { rows: new Set(segs.map(s => Math.round(box(s).top))).size,
    zcScroll: zc ? zc.scrollHeight - zc.clientHeight : null, heads: agg(heads), bars: agg(bars) }; }"""

# 포커스, 스크롤, 막대 높이. sel 은 선택 키
SNAP = """(sel) => { const a = document.activeElement;
  const zc = document.getElementById('z-center'); const box = document.getElementById('cv-zoom-box');
  const plot = document.getElementById('cv-plot-area');
  const slot = sel && box ? box.querySelector(`.cvp-slot[data-pick="${CSS.escape(sel)}"]`) : null;
  return { active: a ? a.tagName + (a.dataset && a.dataset.sid ? ':' + a.dataset.sid : '') : null,
    focusOnSel: !!(slot && a === slot), selShown: !!(slot && slot.offsetWidth > 0 && slot.offsetHeight > 0),
    zcTop: zc ? Math.round(zc.scrollTop) : null, winY: Math.round(window.scrollY),
    plotH: plot ? plot.style.getPropertyValue('--plot-h') : null }; }"""

# 해제 직전에 #cv-zoom-box 의 childList 변경을 세기 시작한다
WATCH = """() => { const box = document.getElementById('cv-zoom-box'); window.__c57 = { n: 0, box };
  if (box) { const o = new MutationObserver(ms => { window.__c57.n += ms.filter(m => m.type === 'childList').length; });
    o.observe(box, { childList: true }); window.__c57.obs = o; } }"""
WATCHED = """() => { const w = window.__c57 || {}; if (w.obs) w.obs.disconnect();
  return { n: w.n || 0, replaced: !!w.box && w.box !== document.getElementById('cv-zoom-box') }; }"""


def open_page(br, sz, base, motion, errs):
    touch = sz.endswith('t'); w, h = map(int, sz.rstrip('t').split('x'))
    ctx = br.new_context(viewport={'width': w, 'height': h}, has_touch=touch, is_mobile=touch); pg = ctx.new_page()
    pg.on('pageerror', lambda e: errs.append(str(e)[:160]))
    pg.goto(Path(HTML).resolve().as_uri(), timeout=120000); pg.wait_for_timeout(WAIT)
    first_base = pg.evaluate("() => App.state.base")
    if base and base != 'default':
        pg.evaluate("b => App.set({ base: b })", base); pg.wait_for_timeout(400)
    pg.evaluate("m => App.set({ tab: 'cover', motion: m })", motion); pg.wait_for_timeout(1500)
    return ctx, pg, (w, h), first_base


def pick_bar(pg, r):
    """첫 담보 막대를 클릭해 선택한다. 실제 클릭이 안 되면 요소의 click() 으로 실행하고 그렇게 적는다."""
    try:
        pg.locator(SLOT).first.click(timeout=5000); r['clickBy'] = 'mouse'
    except Exception:
        pg.evaluate("s => document.querySelector(s).click()", SLOT); r['clickBy'] = 'el.click'
    pg.wait_for_timeout(1200)
    r['sel'] = pg.evaluate(SELKEY)


def seg_back(pg, r):
    orig = pg.evaluate("() => { const s = document.querySelector('#cv-ov-segs .cv-ov-seg.is-on'); return s ? s.dataset.cvStep : null; }")
    other = pg.evaluate("() => { const s = document.querySelector('#cv-ov-segs .cv-ov-seg:not(.is-on)'); if (!s) return null; s.click(); return s.dataset.cvStep; }")
    pg.wait_for_timeout(1200)
    if orig:
        pg.evaluate("st => document.querySelector(`#cv-ov-segs .cv-ov-seg[data-cv-step=\"${st}\"]`).click()", orig)
        pg.wait_for_timeout(1200)
    r['seg'] = [orig, other]


def switch_and_back(pg, r, key, to, back, motion):
    pg.evaluate("o => App.set(o)", {'tab': 'cover', 'motion': motion, key: to}); pg.wait_for_timeout(1200)
    r['selAfterSwitch'] = pg.evaluate(SELKEY)
    pg.evaluate("o => App.set(o)", {'tab': 'cover', 'motion': motion, key: back}); pg.wait_for_timeout(1200)
    r['selAfterBack'] = pg.evaluate(SELKEY)


def find_multi_page(pg):
    """다음 페이지 버튼이 살아 있는 구간을 지금 구간부터 차례로 찾는다. 찾으면 그 구간 이름을 돌려준다."""
    nxt = "() => !!document.querySelector('#cv-zoom-box .cv-pager button[data-cv-page=\"1\"]:not([disabled])')"
    if pg.evaluate(nxt):
        return pg.evaluate("() => (document.querySelector('#cv-ov-segs .cv-ov-seg.is-on') || { dataset: {} }).dataset.cvStep || null")
    steps = pg.evaluate("() => [...document.querySelectorAll('#cv-ov-segs .cv-ov-seg:not(.is-on)')].map(s => s.dataset.cvStep)")
    for st in steps:
        pg.evaluate("st => document.querySelector(`#cv-ov-segs .cv-ov-seg[data-cv-step=\"${st}\"]`).click()", st)
        pg.wait_for_timeout(1200)
        if pg.evaluate(nxt):
            return st
    return None


def release(pg, r, by_button=False):
    """선택을 해제하고 is-picked 가 빠진 뒤 500ms 기다린다."""
    pg.evaluate(WATCH)
    if by_button:
        try:
            pg.locator('#ev-x').click(timeout=3000); r['button'] = '#ev-x'
        except Exception:
            pg.evaluate("() => document.getElementById('ev-x').click()"); r['button'] = '#ev-x(el.click)'
        pg.wait_for_timeout(300)
    else:
        n = 0
        while n < 3 and pg.evaluate(SELKEY):
            pg.keyboard.press('Escape'); n += 1; pg.wait_for_timeout(300)
        r['esc'] = n
    t0 = time.time()
    while pg.evaluate(PICKED) and time.time() - t0 < 4:
        pg.wait_for_timeout(50)
    r['pickedMs'] = round((time.time() - t0) * 1000)
    pg.wait_for_timeout(500)
    r['released'] = not pg.evaluate(SELKEY) and not pg.evaluate(PICKED)
    m = pg.evaluate(WATCHED); r['zoomMut'] = m['n']; r['zoomReplaced'] = m['replaced']


def run_path(br, sz, base, motion, path, errs):
    e0 = len(errs)
    ctx, pg, (w, h), first_base = open_page(br, sz, base, motion, errs)
    r = {}
    try:
        if path == 'page_esc':
            r['pageSeg'] = find_multi_page(pg)
            if r['pageSeg'] is None:
                r['skipped'] = '다음 페이지가 있는 구간이 없어 건너뛰었다'
                return r
        pick_bar(pg, r)
        if not r['sel']:
            r['skipped'] = '막대를 클릭해도 선택되지 않았다'
            return r
        if path in ('seg_back_esc', 'close_btn'):
            seg_back(pg, r)
        elif path == 'resize_esc':
            pg.set_viewport_size({'width': w, 'height': h - 40}); pg.wait_for_timeout(900)
            pg.set_viewport_size({'width': w, 'height': h}); pg.wait_for_timeout(1200)
        elif path == 'base_esc':
            cur = pg.evaluate("() => App.state.base")
            other = OTHER_BASE if cur != OTHER_BASE else first_base
            r['otherBase'] = other
            switch_and_back(pg, r, 'base', other, cur, motion)
        elif path == 'peer_esc':
            cur = pg.evaluate("() => App.state.peerScope || 'all'")
            r['otherScope'] = 'life' if cur != 'life' else 'all'
            switch_and_back(pg, r, 'peerScope', r['otherScope'], cur, motion)
        elif path == 'page_esc':
            pg.evaluate("() => document.querySelector('#cv-zoom-box .cv-pager button[data-cv-page=\"1\"]').click()")
            pg.wait_for_timeout(1200)
            r['page'] = pg.evaluate("() => ((document.querySelector('.cv-page-ind') || {}).textContent || '').trim()")
        r['selBefore'] = pg.evaluate(SELKEY)
        if not r['selBefore']:
            r['skipped'] = '해제 전에 선택이 이미 풀렸다'
            return r
        if path == 'close_btn':
            vis = pg.evaluate("() => { const x = document.getElementById('ev-x'); return !!x && !x.hidden && x.offsetWidth > 0 && x.offsetHeight > 0; }")
            if not vis:
                r['skipped'] = '닫기 버튼이 보이지 않아 건너뛰었다'
                return r
        s0 = pg.evaluate(SNAP, r['sel'])
        r['active0'] = s0['active']
        release(pg, r, by_button=(path == 'close_btn'))
        s1 = pg.evaluate(SNAP, r['sel'])
        q = pg.evaluate(STAGE) or {}
        r.update({'active': s1['active'], 'focusOnSel': s1['focusOnSel'], 'selShown': s1['selShown'],
                  'scrollDelta': [None if s0['zcTop'] is None or s1['zcTop'] is None else s1['zcTop'] - s0['zcTop'], s1['winY'] - s0['winY']],
                  'scrollAfter': [s1['zcTop'], s1['winY']], 'plotH': [s0['plotH'], s1['plotH']], 'rows': q.get('rows'), 'zcScroll': q.get('zcScroll') or 0,
                  'headCut': q['heads']['cut'] if q else None, 'barCut': q['bars']['cut'] if q else None,
                  'maxPx': max(q['heads']['maxPx'], q['bars']['maxPx']) if q else None})
        r['redrawn'] = s0['plotH'] != s1['plotH'] or r['zoomMut'] > 0 or r['zoomReplaced']
    finally:
        r['pageerror'] = errs[e0:]
        ctx.close()
    return r


def judge(r):
    """요약에 쓰는 경로별 검사 결과. 건너뛴 경로는 None."""
    if r.get('skipped'):
        return None
    return {'focusLost': bool(r.get('selShown') and not r.get('focusOnSel')),
            'scrollMoved': (r.get('scrollAfter') or [0])[0] not in (0, None) or (r.get('scrollDelta') or [0, 0])[1] != 0,
            'cut': any((r.get(k) or 0) > 0 for k in ('zcScroll', 'headCut', 'barCut', 'maxPx')),
            'notReleased': not r.get('released')}


def line(key, r):
    if r.get('skipped'):
        return f"{key} | {r['skipped']}"
    j = judge(r)
    return (f"{key} | sel {r['sel']} | active {r['active0']} -> {r['active']} focusOnSel {r['focusOnSel']} selShown {r['selShown']}"
            f" | scrollDelta {r['scrollDelta']} scrollAfter {r['scrollAfter']} | zcScroll {r['zcScroll']} headCut {r['headCut']} barCut {r['barCut']} maxPx {r['maxPx']}"
            f" | rows {r['rows']} plotH {r['plotH'][0]}->{r['plotH'][1]} zoomMut {r['zoomMut']} redrawn {r['redrawn']}"
            f" | released {r['released']} pageerror {len(r['pageerror'])}" + (' | 포커스 잃음' if j['focusLost'] else ''))


def summarize(res):
    keys = list(res['res'])
    js = {k: judge(res['res'][k]) for k in keys}
    done = [k for k in keys if js[k] is not None]
    s = {'paths': len(done), 'skipped': len(keys) - len(done),
         'focusLost': sum(js[k]['focusLost'] for k in done), 'scrollMoved': sum(js[k]['scrollMoved'] for k in done),
         'cut': sum(js[k]['cut'] for k in done), 'notReleased': sum(js[k]['notReleased'] for k in done),
         'pageerror': sum(len(res['res'][k].get('pageerror', [])) for k in keys),
         'focusLost_keys': [k for k in done if js[k]['focusLost']]}
    return s


def cmp(a_path, b_path):
    a = json.loads(Path(a_path).read_text(encoding='utf-8'))['res']
    b = json.loads(Path(b_path).read_text(encoding='utf-8'))['res']
    keys = [k for k in a if k in b and not a[k].get('skipped') and not b[k].get('skipped')]
    bad = sc = 0
    for k in keys:
        if a[k].get('scrollAfter') != b[k].get('scrollAfter'):
            sc += 1
            print(k, '| scrollAfter', a[k].get('scrollAfter'), '->', b[k].get('scrollAfter'))
        if a[k].get('active') != b[k].get('active'):
            bad += 1
            print(k, '| active', a[k].get('active'), '->', b[k].get('active'))
    print('해제 뒤 스크롤이 다른 경로', sc)
    print('비교한 경로', len(keys), '포커스가 다른 경로', bad)


def main():
    global HTML, WAIT
    args = sys.argv[1:]
    if args and args[0] == '--cmp':
        cmp(args[1], args[2])
        return
    opt = {'--base': 'default,' + OTHER_BASE, '--motion': 'on,off', '--wait': '1500'}
    for k in list(opt):
        if k in args:
            i = args.index(k); opt[k] = args[i + 1]; del args[i:i + 2]
    HTML, out = args[0], args[1]
    WAIT = int(opt['--wait'])
    sizes = (args[2] if len(args) > 2 else '1366x768,1280x600,1366x650,1280x680t').split(',')
    res = {'html': HTML, 'res': {}}
    errs = []
    t0 = time.time()
    with sync_playwright() as p:
        br = p.chromium.launch()
        for sz in sizes:
            for b in opt['--base'].split(','):
                for mo in opt['--motion'].split(','):
                    for path in PATHS:
                        key = f'{sz}|{b}|{mo}|{path}'
                        r = run_path(br, sz, b, mo, path, errs)
                        res['res'][key] = r
                        print(line(key, r), flush=True)
        br.close()
    res['summary'] = summarize(res)
    res['seconds'] = round(time.time() - t0, 1)
    Path(out).write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding='utf-8')
    s = res['summary']
    print('경로', s['paths'], 'focusLost', s['focusLost'], 'scrollMoved', s['scrollMoved'], '잘림', s['cut'],
          '해제되지 않음', s['notReleased'], '건너뜀', s['skipped'], 'pageerror', s['pageerror'], flush=True)
    print('seconds', res['seconds'], '->', out)


HTML, WAIT = None, 1500
if __name__ == '__main__':
    main()
```

### 5-3. 실행 예

```bash
export PYTHONPATH=src
# Antigravity 가 실행할 것: 1280x600 한 조건. Claude 쪽 서버에서 넓힌 범위 28 경로에 약 3분 30초 걸렸습니다
python out/check57.py out/console4_wide.html out/c57_wide.json 1280x600
python out/check57.py site/proto/console4.html out/c57_base.json 1280x600 --base default

# 아래는 Claude 가 검수에서 실행합니다(시간이 남으면 실행해도 됩니다)
# 넓힌 범위(조건 넷, 기준 종형 둘, 애니메이션 켬과 끔, 112 경로). 한 빌드에 약 14분(다른 측정과 동시에 실행)
python out/check57.py out/console4_wide.html out/c57_wide_all.json
# 기본 범위(조건 넷, 기본 기준 종형, 56 경로). 약 7분
python out/check57.py site/proto/console4.html out/c57_base_all.json 1366x768,1280x600,1366x650,1280x680t --base default
# 고치기 전 빌드와 비교(5-1절 0번의 빌드나 PR 28 전 빌드를 만든 경우)
python out/check57.py out/base_before.html out/c57_base_before.json 1366x768,1280x600,1366x650,1280x680t --base default
python out/check57.py --cmp out/c57_base_before.json out/c57_base_all.json
python out/check57.py out/console4_wide_pre28.html out/c57_wide_pre28.json
python out/check57.py --cmp out/c57_wide_pre28.json out/c57_wide_all.json
```

출력 한 행은 조건, 기준 종형, 애니메이션(on, off), 경로와 그 경로의 값입니다. 해제 직전과 뒤의 포커스(`active`), 포커스가 선택했던 막대에 있는지(`focusOnSel`), 그 막대가 화면에 있는지(`selShown`), 스크롤(`scrollDelta`, `scrollAfter`), 잘림(`zcScroll`, `headCut`, `barCut`, `maxPx`), 요약 바 행 수, 막대 높이(`plotH`), 다시 그렸는지(`zoomMut`, `redrawn`), 해제 여부와 페이지 오류 수를 적고, 포커스를 잃은 경로는 행 끝에 "포커스 잃음"이 붙습니다. 마지막에 요약 행이 있습니다. 시간 초과가 나면 `--wait 3000`처럼 페이지를 연 뒤 기다리는 시간을 늘려 다시 실행합니다.

### 5-4. 지금 값

Claude 쪽 서버에서 2026-12-09에 측정한 값입니다. 네 빌드를 동시에 실행해 넓힌 범위 빌드는 각각 약 850초, 기본 범위 빌드는 각각 약 415초 걸렸습니다. 네 빌드 모두 페이지 오류(`pageerror`)는 0이고, 건너뛴 경로는 없습니다. 모든 경로에서 막대를 마우스 클릭으로 선택했고, Esc 한 번 또는 닫기 버튼(`#ev-x`)으로 해제됐습니다.

- **요약 행**

  | 빌드 | 요약 행 |
  | --- | --- |
  | 넓힌(PR 28) | 경로 112 focusLost 70 scrollMoved 0 잘림 0 해제되지 않음 0 건너뜀 0 pageerror 0 |
  | 넓힌(PR 28 전) | 경로 112 focusLost 0 scrollMoved 0 잘림 84 해제되지 않음 0 건너뜀 0 pageerror 0 |
  | 기본(PR 28) | 경로 56 focusLost 0 scrollMoved 0 잘림 0 해제되지 않음 0 건너뜀 0 pageerror 0 |
  | 기본(PR 28 전) | 경로 56 focusLost 0 scrollMoved 0 잘림 0 해제되지 않음 0 건너뜀 0 pageerror 0 |

- **1280x600 한 조건의 요약 행**(위 결과에서 1280x600만 센 값): 넓힌(PR 28)은 "경로 28 focusLost 20 scrollMoved 0 잘림 0", 넓힌(PR 28 전)은 "경로 28 focusLost 0 scrollMoved 0 잘림 24", 기본(PR 28)은 "경로 14 focusLost 0 scrollMoved 0 잘림 0"입니다. 넓힌(PR 28)의 1280x600 한 조건만 따로 실행한 값도 같습니다(212초).
- **`--cmp`**: 넓힌(PR 28 전)과 넓힌(PR 28)은 "해제 뒤 스크롤이 다른 경로 0", "비교한 경로 112 포커스가 다른 경로 70"입니다. 기본(PR 28 전)과 기본(PR 28)은 "해제 뒤 스크롤이 다른 경로 0", "비교한 경로 56 포커스가 다른 경로 0"입니다.
- **넓힌 범위 경로별 값**: 2절 1번의 측정값 표와 같습니다. 애니메이션 켬과 끔의 포커스, 잘림, 해제 뒤 막대 높이, 해제 뒤 스크롤은 16개 조합 모두 같습니다. 고친 뒤의 목표는 표의 앞쪽 값(넓힌(PR 28))이 뒤쪽 값(넓힌(PR 28 전))의 포커스와 같고 잘림은 없는 것입니다.
- **기본 범위 경로별 값**: 조건 넷 모두 요약 바가 한 행이고, 두 빌드, 애니메이션 켬과 끔에서 `page_esc`만 `BODY`, 나머지 여섯 경로는 "막대"입니다. 잘림과 다시 그리기(`redrawn`)는 없습니다.
- **해제 직전 포커스(`active0`)**: 네 빌드 모두 `sel_esc`는 선택한 막대, 나머지 여섯 경로는 `BODY`입니다.
- **`page_esc`가 넘긴 페이지**: 넓힌 범위의 기본 기준 종형은 "치료" 구간 2/3쪽, 330행 종형은 "진단" 구간 2/5쪽, 기본 범위는 "치료" 구간 2/2쪽입니다. 선택한 담보는 기본 기준 종형 `s:STD_CA_TX_CHEMO`, 330행 종형 `s:STD_CA_DX_BORDER`입니다.
- **스크롤**: 모든 빌드와 경로에서 해제 뒤 `#z-center.scrollTop`은 0이고 `window.scrollY`는 해제 전과 같습니다(1280x600은 해제 전후 모두 넓힌 범위 10, 기본 범위 7이고, 나머지 조건은 0).

### 5-5. 확인 명령

1. `python proto_src/console4/gen_cover.py --assemble`, `python proto_src/console4/build.py`, 5-1절 2번(넓힌 범위). 고친 내용을 커밋한 뒤 다시 실행해도 `git status`에 변경이 없어야 합니다.
2. 5-3의 `check57.py` 1280x600 한 조건(넓힌 범위와 기본 범위): 2절의 끝내는 기준 1~3.
3. 2절의 끝내는 기준 7(요구 4)을 직접 조작해 확인합니다.
4. `python proto_src/console4/terms_check.py --built`: 0건.
5. 고치기 전 값 측정, `check57.py`의 조건 넷 전체 실행, `check55.py`, `graph_check.py` 전체 실행, `check51.py`, `check49.py`, `python -m pytest -q`는 생략합니다(Claude가 검수에서 실행합니다).

## 6. 기록과 PR 글

- `docs/antigravity_log.md` 맨 아래에 "2026-12-0X 요청 57: 담보 비교 선택 해제 뒤 포커스 복원" 절을 추가합니다. 이전 절은 지우지 않습니다. 짧게 적습니다.
  - 고친 방법과 이유, 고친 파일, 이 문서와 다르게 한 것과 이유.
  - 고친 뒤의 `check57.py` 1280x600 요약 행(넓힌 범위와 기본 범위). 고친 뒤에도 `focusLost`가 남은 경로가 있으면 그 경로와 `active` 값.
  - 끝내는 기준 7(요구 4)을 확인한 방법과 결과, 용어 검사 결과, 커밋한 뒤 다시 빌드한 `git status`.
- PR 글에는 위 요약과 `check57.py` 요약 행, 3절의 "알림에 대한 의견"을 적습니다. 캡처는 필요 없습니다.
