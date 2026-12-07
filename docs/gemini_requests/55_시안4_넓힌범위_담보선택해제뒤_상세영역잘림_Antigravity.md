# 요청 55. 넓힌 범위에서 담보 선택을 해제한 뒤 상세 영역 세로 잘림이 다시 생김 (Antigravity 개발 에이전트용)

**한 줄 요약**: PR 24(요청 51, 브랜치 `antigravity/dict-scope-tabs-fix`)는 넓힌 범위에서 요약 바가 두 행일 때의 담보 비교 상세 영역 세로 잘림을 첫 상태와 구간 클릭 상태에서 없앴지만, 담보를 선택한 채 요약 바 구간을 클릭하거나 창 크기, 기준 종형, 비교 타사 범위를 바꾼 뒤 선택을 해제하면 같은 잘림이 다시 생깁니다. 새 브랜치에서 이것을 고칩니다.

- PR 24는 끝내는 기준을 모두 통과해 `main`에 머지했습니다(`8d356ca`). 이 문서는 그 후속입니다. 요청 51 1번의 끝내는 기준은 첫 상태와 구간 클릭 상태만 정했으므로 이 현상은 PR 24의 머지를 막지 않았습니다.
- 이 현상은 배포 화면(기본 범위)에는 없습니다. 넓힌 범위에서만 생기므로 화면 범위를 넓히기 전에 머지돼야 합니다.
- 측정은 Claude 쪽 서버에서 Playwright(Chromium)로 했습니다. 측정 스크립트 `check55.py`의 전문은 5-2절에 있습니다.
- 코드 행 번호는 PR 24 머지 뒤의 `origin/main` 기준입니다. 행이 어긋나면 함수 이름과 선택자로 찾습니다.
- 이 문서는 관계 그래프 파일(`tab6.js`, `tab6.css`)을 고치지 않으므로 요청 52, 53과 순서에 관계없습니다. 빌드 산출물과 기록 파일만 겹치므로, 나중에 머지되는 쪽이 `git merge origin/main` 뒤 다시 빌드합니다.

## 사람이 할 일

Antigravity에 이 지시를 넣습니다.

> `git fetch origin` 뒤 `git switch -c antigravity/dict-scope-tabs-fix2 origin/main` 으로 브랜치를 만들고 `docs/gemini_requests/55_시안4_넓힌범위_담보선택해제뒤_상세영역잘림_Antigravity.md` 를 읽어 2절을 고친 다음 `main` 으로 가는 PR 을 연다. 한도가 다하면 거기까지 푸시하고 기록한다.

---

## 0. 출발 브랜치와 넘기는 방법

1. `git fetch origin` 뒤 `origin/main`에서 브랜치 `antigravity/dict-scope-tabs-fix2`를 만듭니다. 시작 전에 PR 24가 머지됐는지 확인합니다: `git branch -r --merged origin/main | grep dict-scope-tabs-fix`. 머지 전이면 시작하지 않고 기록에만 적습니다.
2. `main`에 직접 푸시하지 않습니다. 끝나면 `main`으로 가는 PR을 엽니다.
3. 작업 중에 `origin/main`이 바뀌면 리베이스가 아니라 머지로 받습니다. `docs/antigravity_log.md`가 충돌하면 두 절을 모두 남기고, `site/proto/console4.html`은 손으로 합치지 않고 `python proto_src/console4/build.py`로 다시 빌드합니다. `tab4.js`는 `python proto_src/console4/gen_cover.py --assemble`로 다시 조립합니다.
4. 아무것도 고치기 전에 5-1절의 빌드를 만들고 5-3절의 명령으로 고치기 전 값을 측정해 기록에 적습니다. 5-4절의 "지금 값"은 Claude 쪽 서버에서 측정한 참고값입니다.
5. 한도가 다하면 그때까지 고친 것을 커밋해 푸시하고, PR 글과 `docs/antigravity_log.md`에 어디까지 했는지 적습니다.

## 1. 배경

- PR 24는 넓힌 범위(대분류 14개, 급부유형 10개)에서 요약 바가 두 행이 되면 상세 영역의 막대 높이를 줄여(`fitTwoRowStageHeight`) `#z-center` 안의 세로 오버플로를 없앴습니다. 요청 51의 `check51.py stage`(첫 상태와 요약 바 구간 클릭 상태)로 측정하면 조건 9가지 x 기준 종형 둘, 18개 조합이 모두 0입니다. 고치기 전에는 7개 조합에서 잘림이 있었습니다.
- 그런데 이 보정은 담보를 선택한 상태(`#z-right.is-picked`)에서는 하지 않고, 선택을 해제할 때 다시 하지 않습니다. 그래서 담보를 선택한 채 상세 영역을 다시 그리는 조작(요약 바 구간 클릭, 창 크기 변경, 기준 종형이나 비교 타사 범위 변경)을 한 뒤 선택을 해제하면 보정 없는 상세 영역이 남아 PR 24 전과 같은 세로 잘림이 다시 생깁니다.
- 기준 종형은 요청 51과 같이 기본 기준 종형(`EPOST_P500130_099c2b`, 아래 "기본")과 담보가 가장 많은 `EPOST_P400083_33bf47`(넓힌 범위 330행, 아래 "330행")을 봅니다. 조건도 요청 51과 같은 9가지입니다.
- 측정에 쓴 빌드는 셋입니다.

  | 이름 | 코드 | 자료 범위 |
  | --- | --- | --- |
  | 넓힌(PR 24) | PR 24 머지 뒤 `main` | 넓힌 범위(`--scope all`) |
  | 넓힌(PR 24 전) | PR 24 머지 전 `main` | 넓힌 범위 |
  | 기본(PR 24) | PR 24 머지 뒤 `main` | 기본 범위(배포 화면) |

## 2. 고칠 것

모든 기준에 공통으로 지킬 것:

- 글자 크기를 줄여서 맞추지 않습니다. 새 색과 새 문구를 추가하지 않습니다.
- 구현 방법은 정하지 않습니다. 끝내는 기준을 지키는 방법이면 됩니다. 선택한 방법과 이유를 기록에 적습니다.

### 1번. 담보를 선택한 채 상세 영역을 다시 그린 뒤 선택을 해제하면 세로 잘림이 다시 생김

- **현상**: 넓힌 범위의 담보 비교 탭에서 요약 바가 두 행인 조건(기본 기준 종형의 1366x768, 1280x600, 1366x650, 터치 1280x680과 330행 종형의 1280x600, 1366x650, 터치 1280x680)에서 담보 막대를 클릭해 선택하고, 선택한 채 요약 바의 다른 구간을 클릭한 뒤 Esc로 선택을 해제하면 `#z-center`에 내부 스크롤이 생기고 대분류 이름과 막대, 막대 이름의 아래쪽이 잘립니다. 창 크기, 기준 종형, 비교 타사 범위를 바꿨다가 되돌린 뒤 해제해도 같습니다. 선택한 뒤 바로 해제하거나(Esc, 상세 패널의 닫기 버튼) 선택하지 않은 상태에서는 잘리지 않습니다.
- **재현**: 넓힌 범위 빌드를 1280x600으로 열고 `App.set({ tab: 'cover', motion: 'off' })`. 첫 담보 막대(`#cv-zoom-box .cvp-slot[data-sid]:not([data-nodata])`)를 클릭하고, 요약 바의 다른 구간(`#cv-ov-segs .cv-ov-seg:not(.is-on)`, 이 조건에서는 "진단")을 클릭한 뒤 Esc를 누릅니다. `document.getElementById('z-center')`의 `scrollHeight - clientHeight`가 66이고, 대분류 이름 "암보장", "뇌혈관보장"이 전부 가려집니다. `check55.py`의 `sel_seg_esc` 경로로 측정합니다.
- **측정값**(넓힌(PR 24) 빌드, `check55.py`. 값은 `zcScroll/headCut/barCut/maxPx`이고 넷이 모두 0이면 0으로 적었습니다. 경로의 뜻은 5-2절 스크립트 첫머리에 있습니다):

  | 조건 | 기준 종형 | 요약 바 행 수 | `first` | `sel_esc` | `sel_seg_esc` | `sel_resize_esc` | `sel_base_esc` | `sel_peer_esc` | `sel_close` |
  | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
  | 1366x768 | 기본 | 2 | 0 | 0 | 18/2/0/11 | 18/3/1/11 | 18/3/1/11 | 18/3/1/11 | 0 |
  | 1280x600 | 기본 | 2 | 0 | 0 | 66/2/51/42 | 66/3/53/50 | 66/3/53/50 | 66/3/53/50 | 0 |
  | 1280x600 | 330행 | 2 | 0 | 0 | 38/4/24/20 | 38/2/41/16 | 38/2/41/16 | 38/2/41/16 | 0 |
  | 1366x650 | 기본 | 2 | 0 | 0 | 66/2/51/42 | 66/3/53/50 | 66/3/53/50 | 66/3/53/50 | 0 |
  | 1366x650 | 330행 | 2 | 0 | 0 | 38/4/24/20 | 38/2/41/16 | 38/2/41/16 | 38/2/41/16 | 0 |
  | 터치 1280x680 | 기본 | 2 | 0 | 0 | 66/2/51/42 | 66/3/53/50 | 66/3/53/50 | 66/3/53/50 | 0 |
  | 터치 1280x680 | 330행 | 2 | 0 | 0 | 38/4/24/20 | 38/2/41/16 | 38/2/41/16 | 38/2/41/16 | 0 |

  - 위 표에 없는 조합(1920x1080, 1600x900, 1280x800, 터치 1024x1366, 터치 380x800의 두 기준 종형과 1366x768의 330행)은 일곱 경로 모두 0입니다.
  - 모든 조합에서 막대 클릭으로 선택이 됐고, Esc 한 번으로 해제됐습니다. 구간 클릭, 창 크기 변경, 기준 종형 변경, 비교 타사 범위 변경 뒤에도 선택은 유지됐습니다. `sel_close`는 모든 조합에서 상세 패널의 닫기 버튼(`#ev-x`)으로 해제했습니다.
  - 넓힌(PR 24 전) 빌드와 기본(PR 24) 빌드의 값은 5-4절에 있습니다. 잘림이 남은 네 경로의 값은 넓힌(PR 24 전) 빌드와 같습니다. `sel_seg_esc`는 PR 24 전의 `sel_seg_esc`와 같고, 나머지 셋은 PR 24 전의 `first`와 같습니다. 기본(PR 24) 빌드는 모든 조건과 경로가 0입니다.
- **위치**(PR 24 머지 뒤 `origin/main`):
  - `tab4.src.js` 710~744행 `fitTwoRowStageHeight`. 718행 `if (zr && zr.classList.contains('is-picked')) {`부터 724행까지, 선택한 상태에서는 저장해 둔 보정값(`stageEl._twoRowTrim`)이 있으면 그 값으로 다시 그리고, 없으면 보정하지 않고 `false`를 돌려줍니다.
  - `tab4.src.js` 850행부터 `switchCoverStep`(요약 바 구간 클릭). 897행 `stageEl._twoRowTrim = null;`로 보정값을 지우고 898행에서 보정 없이 다시 그린 뒤 899행에서 `fitTwoRowStageHeight`를 부르지만, 선택한 상태라 보정하지 않습니다.
  - `tab4.src.js` 965행부터 `renderStage`. 1049행에서 `#cv-pillar-stage`를 새로 만들므로 보정값이 없고, 1067행과 1070행의 `fitTwoRowStageHeight`도 선택한 상태에서는 보정하지 않습니다. 2933~2939행 `App.on('resize', ...)`이 `renderStage`를 다시 부릅니다. 기준 종형과 비교 타사 범위를 바꿀 때도 측정값이 같으므로 같은 경로로 보입니다.
  - `tab4.src.js` 2918~2927행 `App.on('select', ...)`. 선택을 해제하면 `core.js` 4417행 `unselect`가 4440행에서 `emit('select', st.tab, null)`을 보내고 이 처리기가 실행되지만, 여기서 보정을 다시 하지 않습니다.
  - 참고: 애니메이션을 켜면 `core.js` 4110행 `showUnselectedEv`가 `#z-right`의 `is-picked`를 닫기 애니메이션이 끝날 때(4199행 `zrIn._evAnim.onfinish`) 제거합니다. 이때는 `select` 이벤트가 `is-picked` 제거보다 먼저 발생하므로, `select` 처리기 안에서 `is-picked`로 판단하면 애니메이션을 켠 상태에서 보정이 누락될 수 있습니다(코드에서 확인한 순서이고 측정하지는 않았습니다). `core.js`는 수정 금지 파일입니다.
- **요구**:
  1. 선택을 해제해 선택이 없는 상태로 돌아오면, 그 사이에 상세 영역을 다시 그렸더라도 첫 상태와 같은 보정이 적용되게 합니다. 방법은 자유입니다. 예: 선택 해제 뒤(`App.state.sel.cover`가 비고 `#z-right`에서 `is-picked`가 제거된 뒤) `fitTwoRowStageHeight`를 다시 실행한다, `#z-center`의 높이 변화(ResizeObserver)에 맞춰 선택이 없을 때 다시 보정한다.
  2. 담보를 선택한 상태(상세 패널이 열린 상태)의 배치는 바꾸지 않습니다. 선택한 상태에서 보정을 건너뛰는 지금의 동작이 의도한 것이면 그대로 두고, 해제 쪽만 고칩니다.
  3. 애니메이션을 켠 상태(`motion: 'on'`)에서도 해제 뒤 잘림이 없어야 합니다. `check55.py`는 애니메이션을 끄고 측정하므로, 켠 상태는 같은 경로를 직접 실행해 닫기 애니메이션이 끝난 뒤 `zcScroll`을 확인하고 방법과 결과를 기록에 적습니다.
  4. 해제 뒤 다시 보정할 때 막대가 줄었다 늘었다 하며 깜박이지 않는지 1366x768과 1280x600에서 눈으로 확인하고 기록에 적습니다.
- **끝내는 기준**:
  1. 넓힌 범위 빌드의 조건 9가지, 기준 종형 둘에서 `check55.py`의 모든 경로(`first`, `sel_esc`, `sel_seg_esc`, `sel_resize_esc`, `sel_base_esc`, `sel_peer_esc`, `sel_close`)가 `zcScroll` 0, `headCut` 0, `barCut` 0, `maxPx` 0. 모든 경로에서 선택이 해제돼야 합니다(출력 행 끝에 "선택이 해제되지 않았다"가 없어야 합니다).
  2. 넓힌 범위 빌드의 `check51.py stage`(첫 상태와 구간 클릭)가 18개 조합 모두 0을 유지합니다.
  3. 기본 범위 화면은 바뀌지 않습니다. 기본 빌드의 `check51.py snap`과 `cmp`(고치기 전 `out/base_before.html`과 비교) 다른 항목 0, 기본 빌드의 `check55.py`(조건 9가지, 기본 기준 종형) 모든 경로 0.
  4. 요청 49의 `check49.py` 끝내는 기준을 그대로 지킵니다.
  5. 용어 검사(`terms_check.py --built`) 0건, `python -m pytest -q` 실패 0, 다시 빌드한 뒤 `git status`가 깨끗합니다.
  6. 글자 크기를 줄이지 않고 새 색과 새 문구를 추가하지 않습니다(`git diff origin/main -- proto_src/console4/tab4.css proto_src/console4/tab4.src.js`의 추가 행에 글자 크기를 줄이는 `font-size`, `font` 값과 새 색 값이 없어야 합니다).

## 3. 알림과 기록 보완

- **제안 요청(고치라는 요구가 아닙니다)**: 낮은 높이(1280x600, 1366x650, 터치 1280x680)의 넓힌 범위에서 PR 24의 보정으로 담보 비교 막대의 최대 높이가 98px에서 38px로 줄었습니다(330행 종형은 59px. PR 24 검수의 코드 검토에서 측정한 값입니다). 이 조건은 페이지 스크롤 모드인데도 `#z-center` 높이 안에 맞추려고 막대를 줄입니다. 잘림과 눈금 겹침은 없습니다. 막대를 줄이는 대신 상세 영역의 높이를 늘리는 방법이 가능한지, 가능하다면 장단점이 무엇인지 PR 글의 "제안"에 적습니다. 코드에는 넣지 않습니다(사용자와 정합니다).
- **PR 24 기록에 없던 변경 둘**: 아래 두 변경은 PR 24에 들어 있지만 `docs/antigravity_log.md`의 요청 51 절에 적혀 있지 않습니다. 되돌리지 않고, 이번 기록(6절)에 "요청 51 기록 보완" 항목으로 무엇을 왜 바꿨는지 적습니다.
  1. `tab4.src.js` `renderStage`(965행부터)의 1064행에서 선택자를 `'#cv-pillar-stage'`에서 `'[id="cv-pillar-stage"]'`로 바꾼 것과 그 이유.
  2. `tab4.css`의 `@media print`(491행부터) 안 넓힌 범위 인쇄 규칙 가운데 머리 셀의 가운데 정렬과 패딩 변경(495행 `#print-root .cvj.is-wide-jr .cvj-h{padding:4px 1px;text-align:center}`, 496행 `.cvj-h.cvj-t{padding-right:4px;text-align:right}`, 497행 `.cvj-g{padding:6px 6px 4px 10px;gap:4px}`, 501~506행의 셀과 막대 간격). 기록에는 494행의 열 정의만 적혀 있습니다.

## 4. 고치지 않을 것, 수정할 수 있는 파일과 금지 파일

요청 51의 4절과 같습니다. 핵심만 다시 적습니다.

- **고치지 않을 것**: 기본 범위 화면, 담보를 선택한 상태(상세 패널이 열린 상태)의 배치, 요청 49에서 정한 요약 바 배치 규칙과 그리드, 관계 그래프 탭, 비교 결과와 그 색, 3절의 제안 항목.
- **수정 가능**: `proto_src/console4/tab4.src.js`(고친 뒤 `python proto_src/console4/gen_cover.py --assemble`로 `tab4.js`를 다시 조립), `proto_src/console4/tab4.css`, 빌드 산출물 `site/proto/console4.html`(`python proto_src/console4/build.py`로만), 기록 `docs/antigravity_log.md`.
- **수정 금지**: `core.js`(선택 해제와 Esc 처리는 `core.js`에 있지만 고치지 않습니다), `tab1.js`, `tab2.js`, `tab3.js`, `tab5.js`, `tab5.css`, `tab6.js`, `tab6.css`, `style.css`, 점검 도구(`graph_check.py`, `shoot.py`, `terms_check.py`), 화면 자료(`proto_src/console4/*.json`), `tab4.js`를 손으로 고치는 것, `src/`, `scripts/`, `tests/`, `data/`, `docs/`(기록 파일 제외), `site/`의 다른 파일, `src/postlife/config.py`의 화면 범위 설정. 측정 스크립트는 저장소 밖(`out/`)에 두고 결과만 기록합니다.

## 5. 확인 방법

### 5-1. 테스트 빌드

요청 51의 5-1절 명령을 그대로 씁니다(기본 범위는 `site/proto/console4.html`, 넓힌 범위는 `out/console4_wide.html`, 고치기 전 비교용은 `out/base_before.html`과 `out/console4_wide_before.html`). 모두 `out/`에 만들고 커밋하지 않습니다. 화면 코드를 고칠 때마다 넓힌 범위 빌드는 복사부터 다시 합니다.

### 5-2. 측정 스크립트 `check55.py`

아래 전문을 `out/check55.py`로 저장하고 저장소 루트에서 실행합니다. 측정 정의는 요청 51의 `check51.py stage`와 같고, 경로마다 새 페이지에서 시작해 선택이 없는 상태로 돌아온 시점에 측정합니다.

```python
"""요청 55 측정. 저장소 밖 임시 폴더에 두고 저장소 루트에서 실행한다(스크립트와 출력은 커밋하지 않는다).
쓰기: python check55.py <HTML> <결과 JSON> [조건,...] [--base 종형ID,...]
  조건 끝의 t 는 터치(has_touch, is_mobile). --base 의 default 는 기준 종형을 바꾸지 않은 첫 화면.
  기본 조건 9가지, 기본 기준 종형 default,EPOST_P400083_33bf47 (check51.py stage 와 같다)
담보 비교 탭에서 담보를 선택했다가 해제하는 경로마다, 선택이 없는 상태로 돌아온 시점에 check51.py stage 와 같은 정의로 측정한다.
  zcScroll : #z-center 내부 스크롤(scrollHeight - clientHeight)
  headCut  : 대분류 머리 글자(.cv-dom-brk 안 글자) 가운데 #z-center 의 보이는 영역 밖으로 세로로 나간 수
  barCut   : 막대와 막대 이름(.cvp-slot, .cvp-lbl) 가운데 같은 방법으로 나간 수
  maxPx    : 잘린 px 의 최댓값. #z-center 가 overflow visible 이면 모두 0
경로(모두 새 페이지에서 시작한다)
  first          : 첫 상태(선택 없음)
  sel_esc        : 담보 막대를 클릭해 선택한 뒤 바로 Esc
  sel_seg_esc    : 선택한 채 요약 바의 다른 구간을 클릭한 뒤 Esc
  sel_resize_esc : 선택한 채 뷰포트 높이를 40px 줄였다가 되돌린 뒤 Esc
  sel_base_esc   : 선택한 채 기준 종형을 바꿨다가 되돌린 뒤 Esc. 바꾸는 시점에 선택이 풀리면 그 시점과 되돌린 시점에 측정
  sel_peer_esc   : 선택한 채 비교 타사 범위를 생명보험(life)으로 바꿨다가 되돌린 뒤 Esc. 선택이 풀리면 같은 방법
  sel_close      : 선택한 뒤 상세 패널의 닫기 버튼(#ev-x) 또는 "선택 해제" 버튼(#ev-back-btn)으로 해제한다. 둘 다 보이지 않으면 건너뛴다
Esc 는 #z-right.is-picked 가 없어질 때까지 최대 3번 누르고 누른 횟수(esc)를 적는다. 3번 뒤에도 선택이 남으면 released 거짓.
경로의 합계(total)는 측정 시점들의 zcScroll 최댓값, headCut 과 barCut 의 합, maxPx 최댓값이다.
"""
import json, sys
from pathlib import Path
from playwright.sync_api import sync_playwright

args = sys.argv[1:]
bases = ['default', 'EPOST_P400083_33bf47']
if '--base' in args:
    i = args.index('--base'); bases = args[i + 1].split(','); del args[i:i + 2]
HTML, OUT = args[0], args[1]
SIZES = (args[2] if len(args) > 2 else '1920x1080,1600x900,1366x768,1280x800,1280x600,1366x650,1280x680t,1024x1366t,380x800t').split(',')
OTHER_BASE = 'EPOST_P400083_33bf47'
PATHS = ('first', 'sel_esc', 'sel_seg_esc', 'sel_resize_esc', 'sel_base_esc', 'sel_peer_esc', 'sel_close')

# check51.py stage 의 측정 정의 그대로(요약 바 행 수와 높이 포함)
STAGE = """() => { const box = e => e.getBoundingClientRect();
  const zc = document.getElementById('z-center'); const clip = zc && getComputedStyle(zc).overflowY !== 'visible' ? box(zc) : null;
  const cut = e => { if (!clip) return 0; const r = box(e); const v = [Math.max(r.top, clip.top), Math.min(r.bottom, clip.bottom)];
    return Math.round((r.bottom - r.top) - Math.max(0, v[1] - v[0])); };
  const agg = els => { const cs = els.map(e => [e, cut(e)]); const bad = cs.filter(x => x[1] > 0);
    return { n: els.length, cut: bad.length, maxPx: Math.max(0, ...bad.map(x => x[1])), ex: bad.slice(0, 3).map(x => [x[0].className, x[0].textContent.trim().slice(0, 12), x[1]]) }; };
  const vis = e => e.offsetWidth > 0 && e.offsetHeight > 0;
  const st = document.getElementById('cv-pillar-stage'); if (!st) return null;
  const heads = [...st.querySelectorAll('.cv-dom-brk *')].filter(e => !e.children.length && e.textContent.trim() && vis(e));
  const bars = [...st.querySelectorAll('.cvp-slot, .cvp-lbl')].filter(vis);
  const strip = document.getElementById('cv-ov-strip');
  const segs = [...document.querySelectorAll('#cv-ov-segs .cv-ov-seg')];
  return { rows: new Set(segs.map(s => Math.round(box(s).top))).size, stripH: Math.round(box(strip).height),
    zcScroll: zc ? zc.scrollHeight - zc.clientHeight : null, zcOverflowY: zc ? getComputedStyle(zc).overflowY : null,
    heads: agg(heads), bars: agg(bars), page: ((document.querySelector('.cv-page-ind') || {}).textContent || '1/1').trim() }; }"""
PICKED = "() => !!document.querySelector('#z-right.is-picked')"


def open_page(br, sz, base, errs):
    touch = sz.endswith('t'); w, h = map(int, sz.rstrip('t').split('x'))
    ctx = br.new_context(viewport={'width': w, 'height': h}, has_touch=touch, is_mobile=touch); pg = ctx.new_page()
    pg.on('pageerror', lambda e: errs.append(str(e)[:160]))
    pg.goto(Path(HTML).resolve().as_uri()); pg.wait_for_timeout(1200)
    pg.evaluate("() => App.set({ motion: 'off' })")
    first_base = pg.evaluate("() => App.state.base")
    if base and base != 'default':
        pg.evaluate("b => App.set({ base: b })", base); pg.wait_for_timeout(400)
    pg.evaluate("() => App.set({ tab: 'cover', motion: 'off' })"); pg.wait_for_timeout(900)
    return ctx, pg, (w, h), first_base


def measure(pg, at, pts):
    q = pg.evaluate(STAGE)
    if q is None: pts.append({'at': at, 'stage': None}); return
    pts.append({'at': at, 'picked': pg.evaluate(PICKED), 'rows': q['rows'], 'stripH': q['stripH'], 'zcScroll': q['zcScroll'] or 0,
                'headCut': q['heads']['cut'], 'barCut': q['bars']['cut'], 'maxPx': max(q['heads']['maxPx'], q['bars']['maxPx']),
                'heads': q['heads']['n'], 'bars': q['bars']['n'], 'ex': (q['heads']['ex'] + q['bars']['ex'])[:3]})


def pick_bar(pg, r):
    """첫 담보 막대를 클릭해 선택한다. 실제 클릭이 안 되면 요소의 click() 으로 실행하고 그렇게 적는다."""
    sel = '#cv-zoom-box .cvp-slot[data-sid]:not([data-nodata])'
    r['sid'] = pg.evaluate("s => (document.querySelector(s) || { dataset: {} }).dataset.sid || null", sel)
    try:
        pg.locator(sel).first.click(timeout=3000); r['clickBy'] = 'mouse'
    except Exception:
        pg.evaluate("s => document.querySelector(s).click()", sel); r['clickBy'] = 'el.click'
    pg.wait_for_timeout(700)
    r['pickedAfterClick'] = pg.evaluate(PICKED)


def esc_release(pg, r):
    n = 0
    while n < 3 and pg.evaluate(PICKED):
        pg.keyboard.press('Escape'); n += 1; pg.wait_for_timeout(900)
    r['esc'] = n; r['released'] = not pg.evaluate(PICKED)


def switch_and_back(pg, r, pts, key, to, back):
    """선택한 채 상태 하나(기준 종형, 비교 타사 범위)를 바꿨다가 되돌린다. 선택이 풀리면 그 시점마다 측정한다."""
    pg.evaluate("o => App.set(Object.assign({ tab: 'cover', motion: 'off' }, o))", {key: to}); pg.wait_for_timeout(900)
    r['pickedAfterSwitch'] = pg.evaluate(PICKED)
    if not r['pickedAfterSwitch']: measure(pg, 'switched', pts)
    pg.evaluate("o => App.set(Object.assign({ tab: 'cover', motion: 'off' }, o))", {key: back}); pg.wait_for_timeout(900)
    r['pickedAfterBack'] = pg.evaluate(PICKED)
    if not r['pickedAfterBack']: measure(pg, 'back', pts)


def run_path(br, sz, base, path, errs):
    ctx, pg, (w, h), first_base = open_page(br, sz, base, errs)
    r, pts = {}, []
    if path == 'first':
        measure(pg, 'first', pts)
    else:
        pick_bar(pg, r)
        if path == 'sel_seg_esc':
            r['seg'] = pg.evaluate("() => { const s = document.querySelector('#cv-ov-segs .cv-ov-seg:not(.is-on)'); if (!s) return null; s.click(); return s.dataset.cvStep; }")
            pg.wait_for_timeout(700); r['pickedAfterSeg'] = pg.evaluate(PICKED)
        elif path == 'sel_resize_esc':
            pg.set_viewport_size({'width': w, 'height': h - 40}); pg.wait_for_timeout(700)
            pg.set_viewport_size({'width': w, 'height': h}); pg.wait_for_timeout(900)
            r['pickedAfterResize'] = pg.evaluate(PICKED)
        elif path == 'sel_base_esc':
            cur = pg.evaluate("() => App.state.base")
            other = OTHER_BASE if cur != OTHER_BASE else first_base
            r['otherBase'] = other
            switch_and_back(pg, r, pts, 'base', other, cur)
        elif path == 'sel_peer_esc':
            cur = pg.evaluate("() => App.state.peerScope || 'all'")
            r['otherScope'] = 'life' if cur != 'life' else 'all'
            switch_and_back(pg, r, pts, 'peerScope', r['otherScope'], cur)
        if path == 'sel_close':
            btn = pg.evaluate("""() => { const v = e => e && !e.hidden && e.offsetWidth > 0 && e.offsetHeight > 0;
              const x = document.getElementById('ev-x'), b = document.getElementById('ev-back-btn');
              if (v(x)) return '#ev-x'; if (v(b) && b.textContent.trim() === '선택 해제') return '#ev-back-btn'; return null; }""")
            r['button'] = btn
            if btn is None:
                r['skipped'] = '닫기 버튼과 선택 해제 버튼이 보이지 않아 건너뛰었다'
            else:
                try:
                    pg.locator(btn).click(timeout=3000)
                except Exception:
                    pg.evaluate("s => document.querySelector(s).click()", btn); r['button'] += '(el.click)'
                pg.wait_for_timeout(900); r['released'] = not pg.evaluate(PICKED)
                if r['released']: measure(pg, 'closed', pts)
        elif pg.evaluate(PICKED):
            esc_release(pg, r)
            if r['released']: measure(pg, 'esc', pts)
    ctx.close()
    ok = [p for p in pts if p.get('stage', 1) is not None]
    r['points'] = pts
    r['total'] = None if not ok else {'zcScroll': max(p['zcScroll'] for p in ok), 'headCut': sum(p['headCut'] for p in ok),
                                      'barCut': sum(p['barCut'] for p in ok), 'maxPx': max(p['maxPx'] for p in ok)}
    return r


res = {'html': HTML, 'res': {}}
errs = []
with sync_playwright() as p:
    br = p.chromium.launch()
    for sz in SIZES:
        for b in bases:
            row = {}
            for path in PATHS:
                r = run_path(br, sz, b, path, errs); row[path] = r
                t = r['total']
                note = r.get('skipped') or ('' if r.get('released', True) else '선택이 해제되지 않았다')
                print(sz, b, path, 'none' if t is None else f"zcScroll {t['zcScroll']} headCut {t['headCut']} barCut {t['barCut']} maxPx {t['maxPx']}",
                      f"esc {r.get('esc', '-')}", note, flush=True)
            res['res'][f'{sz}|{b}'] = row
    br.close()
res['errs'] = errs
Path(OUT).write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding='utf-8')
print('pageerror', len(errs), '->', OUT)
```

### 5-3. 실행 예

```bash
# 넓힌 범위(조건 9가지, 기준 종형 둘). Claude 쪽 서버에서 한 빌드에 12분 정도 걸렸습니다
PYTHONPATH=src python out/check55.py out/console4_wide.html out/c55_wide.json
# 기본 범위(조건 9가지, 기본 기준 종형)
PYTHONPATH=src python out/check55.py site/proto/console4.html out/c55_base.json 1920x1080,1600x900,1366x768,1280x800,1280x600,1366x650,1280x680t,1024x1366t,380x800t --base default
# 고치기 전 넓힌 범위(지금 값과 비교)
PYTHONPATH=src python out/check55.py out/console4_wide_before.html out/c55_wide_before.json
```

출력 한 행은 조건, 기준 종형, 경로, 그 경로의 합계(`zcScroll`, `headCut`, `barCut`, `maxPx`), Esc를 누른 횟수입니다. 선택이 해제되지 않았거나 경로를 건너뛰면 행 끝에 그 이유가 붙습니다. 측정 시점별 값과 잘린 요소의 예(`ex`)는 결과 JSON의 `points`에 있습니다.

### 5-4. 지금 값

Claude 쪽 서버에서 2026-12-07에 측정한 값입니다. 표기는 2절 1번의 표와 같습니다(`zcScroll/headCut/barCut/maxPx`, 넷이 모두 0이면 0). 실행 시간은 넓힌 범위 빌드 하나에 약 10분, 기본 빌드에 약 5분이었습니다. 세 빌드 모두 페이지 오류(`pageerror`)는 0입니다.

- **넓힌(PR 24)**: 2절 1번의 표와 같습니다. 표에 없는 11개 조합은 일곱 경로 모두 0입니다.
- **넓힌(PR 24 전)**: 아래 7개 조합 말고는 일곱 경로 모두 0입니다. PR 24 전에는 첫 상태부터 잘렸고, 선택 해제 경로의 값도 첫 상태와 같습니다. `sel_seg_esc`만 해제 뒤에 다른 구간("진단" 등)을 표시하므로 값이 다릅니다.

| 조건 | 기준 종형 | 요약 바 행 수 | `first` | `sel_esc` | `sel_seg_esc` | `sel_resize_esc` | `sel_base_esc` | `sel_peer_esc` | `sel_close` |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1366x768 | 기본 | 2 | 18/3/1/11 | 18/3/1/11 | 18/2/0/11 | 18/3/1/11 | 18/3/1/11 | 18/3/1/11 | 18/3/1/11 |
| 1280x600 | 기본 | 2 | 66/3/53/50 | 66/3/53/50 | 66/2/51/42 | 66/3/53/50 | 66/3/53/50 | 66/3/53/50 | 66/3/53/50 |
| 1280x600 | 330행 | 2 | 38/2/41/16 | 38/2/41/16 | 38/4/24/20 | 38/2/41/16 | 38/2/41/16 | 38/2/41/16 | 38/2/41/16 |
| 1366x650 | 기본 | 2 | 66/3/53/50 | 66/3/53/50 | 66/2/51/42 | 66/3/53/50 | 66/3/53/50 | 66/3/53/50 | 66/3/53/50 |
| 1366x650 | 330행 | 2 | 38/2/41/16 | 38/2/41/16 | 38/4/24/20 | 38/2/41/16 | 38/2/41/16 | 38/2/41/16 | 38/2/41/16 |
| 터치 1280x680 | 기본 | 2 | 66/3/53/50 | 66/3/53/50 | 66/2/51/42 | 66/3/53/50 | 66/3/53/50 | 66/3/53/50 | 66/3/53/50 |
| 터치 1280x680 | 330행 | 2 | 38/2/41/16 | 38/2/41/16 | 38/4/24/20 | 38/2/41/16 | 38/2/41/16 | 38/2/41/16 | 38/2/41/16 |

- **기본(PR 24)**: 조건 9가지(기본 기준 종형) 모두 요약 바가 한 행이고, 일곱 경로 모두 0입니다.
- 세 빌드 모두 막대 클릭으로 선택이 됐고, Esc 한 번 또는 닫기 버튼(`#ev-x`)으로 해제됐습니다. 건너뛴 경로는 없습니다.
- 고친 뒤의 목표는 넓힌 범위 빌드의 모든 항목이 0인 것입니다(2절 1번의 끝내는 기준).

### 5-5. 확인 명령

1. `python proto_src/console4/gen_cover.py --assemble`, `python proto_src/console4/build.py`. 다시 빌드해도 `git status`가 깨끗해야 합니다.
2. 5-3의 `check55.py`: 2절의 끝내는 기준.
3. 요청 51의 `check51.py stage`(넓힌 범위, 조건 9가지, 기준 종형 둘): 첫 상태와 구간 클릭 상태 모두 0 유지. `check51.py snap`과 `cmp`(기본 범위, 고치기 전 `out/base_before.html`과 비교): 다른 항목 0.
4. 요청 49의 `check49.py`(`strip`, `pages`, `journey`, `ins`, `view`): 요청 49의 끝내는 기준 유지.
5. `python proto_src/console4/terms_check.py --built`: 0건.
6. `python -m pytest -q`: 실패 0. 통과 수를 기록에 적습니다.

## 6. 기록과 PR 글

- `docs/antigravity_log.md` 맨 아래에 "2026-12-0X 요청 55: 넓힌 범위에서 담보 선택을 해제한 뒤 상세 영역 잘림" 절을 추가합니다. 이전 절은 지우지 않습니다.
  - 고친 방법, 고친 파일, 이 문서와 다르게 한 것과 이유. 애니메이션을 켠 상태에서 확인한 방법과 결과.
  - 고치기 전과 후의 `check55.py` 측정값 표(넓힌 범위 빌드의 조건 9가지와 기준 종형 둘, 기본 빌드의 조건 9가지).
  - `check51.py stage`, `snap`과 `cmp`, `check49.py`, 용어 검사, 테스트 통과 수.
  - "요청 51 기록 보완" 항목: 3절의 변경 둘(선택자 변경, 넓힌 범위 인쇄의 머리 정렬과 패딩)을 무엇을 왜 바꿨는지.
- PR 글에는 위 요약과 앞뒤 측정값 표, 넓힌 범위 빌드 1366x768과 1280x600에서 `sel_seg_esc` 경로를 실행한 뒤의 담보 비교 탭 캡처(고치기 전과 후), 3절의 "제안"(막대를 줄이는 대신 상세 영역 높이를 늘리는 방법에 대한 의견)을 적습니다.
