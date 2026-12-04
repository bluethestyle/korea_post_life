# 요청 51. 넓힌 범위에서 남은 것 넷: 요약 바가 두 행일 때 상세 영역 잘림, 금액 비교 제외 담보의 지급 형태, 그리드 이름표 정렬, 인쇄의 합계 열 (Antigravity 개발 에이전트용)

**한 줄 요약**: PR 22(요청 49, 관계 그래프 밖의 탭이 보장 대분류 14개와 급부유형 10개를 받게 하는 일)는 기본 범위(지금 배포 화면)에서 회귀가 없어 2026-12-04에 `main`에 머지했고(`a5d4303`), 넓힌 범위(대분류 14개, 급부유형 10개)에서 측정으로 확인한 결함 네 건을 화면 범위를 넓히기 전에 새 브랜치에서 고칩니다.

- 이 문서의 측정은 Claude 쪽 서버에서 Playwright(Chromium)로 했습니다. 측정 스크립트 `check51.py`의 전문은 5-2에 있습니다.
- 코드 행 번호는 **PR 22 머지 뒤의 `main` 기준**입니다(`origin/main`에 PR 21과 PR 22를 머지한 상태). 함수 이름과 선택자도 함께 적었으니 행이 어긋나면 이름으로 찾습니다.
- 파일 규칙과 테스트 빌드 명령은 요청 49(`docs/gemini_requests/49_시안4_대분류14_급부유형10_탭보완과_새키표시_Antigravity.md`)의 것을 따릅니다. 요약 바, 그리드 열 수, 가로 오버플로처럼 요청 49의 `check49.py`로 확인하는 항목은 요청 49의 6-3절을 그대로 씁니다.

## 사람이 할 일

PR 22가 2026-12-04에 `main`에 머지됐으므로(`a5d4303`) 지금 Antigravity에 이 지시를 넣을 수 있습니다. 이 문서는 관계 그래프 파일(`tab6.js`, `tab6.css`, `graph_check.py`)을 고치지 않으므로, 관계 그래프 배치 지시서(요청 48, 브랜치 `antigravity/graph-layout-calc`)와 고치는 원본 파일이 겹치지 않습니다. 요청 48과 순서에 관계없이 진행할 수 있고, 요청 48의 PR이 열려 있는 동안에도 됩니다. 한 작업 폴더에서는 한 번에 한 브랜치만 진행합니다.

> `git fetch origin` 뒤 `git switch -c antigravity/dict-scope-tabs-fix origin/main` 으로 브랜치를 만들고 `docs/gemini_requests/51_시안4_넓힌범위_남은것_상세영역잘림_지급형태_이름표정렬_인쇄합계열_Antigravity.md` 를 읽어 2절의 번호 차례대로 고친 다음 main 으로 가는 PR 을 연다. 한도가 다하면 거기까지 푸시하고 기록한다.

---

## 0. 출발 브랜치와 넘기는 방법

1. `git fetch origin` 뒤 `origin/main`에서 브랜치 `antigravity/dict-scope-tabs-fix`를 만듭니다. 시작 전에 PR 22가 머지됐는지 확인합니다: `git branch -r --merged origin/main | grep dict-scope-tabs`. 머지 전이면 시작하지 않고 기록에만 적습니다.
2. `main`에 직접 푸시하지 않습니다. 끝나면 `main`으로 가는 PR을 엽니다.
3. 요청 48(브랜치 `antigravity/graph-layout-calc`)과 함께 진행할 때:
   - 두 PR 모두 빌드 산출물 `site/proto/console4.html`과 기록 `docs/antigravity_log.md`를 고칩니다. 나중에 머지하는 쪽에서 `git merge origin/main`으로 받고, 기록은 두 절을 모두 남기며, 빌드 산출물은 손으로 합치지 않고 `python proto_src/console4/build.py`로 다시 빌드해 커밋합니다.
   - 작업 중에 `origin/main`이 바뀌면 리베이스가 아니라 머지로 받습니다. `tab4.js`는 `python proto_src/console4/gen_cover.py --assemble`로 다시 조립합니다.
4. 커밋은 번호마다 나눕니다(1번, 2번, 3번, 4번).
5. 한도가 다하면 그때까지 고친 것을 커밋해 푸시하고, PR 글과 `docs/antigravity_log.md`에 어디까지 했는지와 남은 번호를 적습니다.

## 1. 배경

- 화면 범위 설정(`src/postlife/config.py`의 `SCREEN_GROUPS`, `SCREEN_TYPES`) 때문에 지금 배포 화면은 대분류 5개, 급부유형 5개만 표시합니다(기본 범위). 설정을 넓히면 대분류 14개, 급부유형 10개가 됩니다(넓힌 범위). 넓힌 범위는 요청 49의 1-2 "테스트 빌드 둘"의 명령으로 `out/`에만 만듭니다.
- PR 22로 넓힌 범위의 요약 바는 구간이 한 행에 들어가지 않으면 두 행으로 놓이고, 급부유형별 담보 현황 그리드는 열 12개와 고정 첫 열, 인쇄 그리드는 `110px repeat(N + 1, minmax(0,1fr))`이 됐습니다.
- 아래 네 건은 넓힌 범위에서만 생깁니다. 기본 범위의 같은 측정값은 1번과 2번이 0, 3번은 이름표와 자기 막대의 세로 차이 0.5px(다른 막대에 더 가까운 행 0), 4번은 글자 겹침과 용지 밖 요소와 잘린 머리가 0이고(셀 밖으로 나간 글자는 3절 알림의 기존 현상), 기본 범위 화면은 이번에도 바뀌면 안 됩니다(2절 끝의 "모든 번호에 공통으로 지킬 것").
- 측정에 쓴 빌드 넷:

  | 이름 | 코드 | 자료 범위 |
  | --- | --- | --- |
  | 기본(PR 22) | PR 22 머지 뒤 `main` | 기본 범위 |
  | 넓힌(PR 22) | PR 22 머지 뒤 `main` | 넓힌 범위(`--scope all`) |
  | 기본(PR 22 전) | PR 22 머지 전 `main` | 기본 범위 |
  | 넓힌(PR 22 전) | PR 22 머지 전 `main` | 넓힌 범위 |

  담보 비교 탭, 상세 표 모달, 영업 인사이트는 PR 21과 관계가 없으므로 "PR 22" 빌드가 머지 뒤의 `main`과 같습니다.

## 2. 고칠 것 (번호 차례대로)

화면 조건은 요청 49와 같은 9가지입니다: 1920x1080, 1600x900, 1366x768, 1280x800, 1280x600, 1366x650, 터치 1280x680, 터치 1024x1366, 터치 380x800(터치는 `has_touch=True`, `is_mobile=True`). 기준 종형은 기본 기준 종형(우체국 2종(간편가입325), `EPOST_P500130_099c2b`)과 담보가 가장 많은 `EPOST_P400083_33bf47`(넓힌 범위 330행)을 봅니다.

모든 번호에 공통으로 지킬 것:

- 글자 크기를 줄여서 맞추지 않습니다(화면과 인쇄 모두). 새 색을 추가하지 않습니다.
- 구현 방법은 정하지 않습니다. 끝내는 기준을 지키는 방법이면 됩니다. 선택한 방법과 이유를 기록에 적습니다.
- **기본 범위 화면은 바뀌지 않습니다.** 기본 빌드의 1920x1080과 1366x768에서 탭 6개 첫 화면, 상세 표 모달(화면 전체와 그리드), 그리드 인쇄 영역(`#print-root`)의 캡처와 글자가 고치기 전(`origin/main`의 `site/proto/console4.html`)과 같습니다(`check51.py`의 `snap`과 `cmp`, 다른 항목 0).
- **넓힌 범위에서도 네 건 말고는 바뀌지 않습니다.** 넓힌 범위 빌드의 1920x1080과 1600x900(기본 기준 종형에서 요약 바가 한 행인 조건)에서 탭 6개 첫 화면의 캡처와 글자가 고치기 전 넓힌 범위 빌드와 같습니다(`snap`과 `cmp`). 상세 표 모달과 인쇄는 3번, 4번 때문에 달라져도 됩니다.
- 요청 49의 끝내는 기준(`check49.py`의 `strip`, `pages`, `journey`, `ins`, `view`)은 고친 뒤에도 그대로 지킵니다.
- 아래 기준은 `check51.py`와 `check49.py`가 측정하지 않습니다. 적힌 방법으로 확인하고 결과와 쓴 명령을 기록에 적습니다.
  - 글자 크기와 색(공통): `git diff origin/main -- proto_src/console4/tab4.css proto_src/console4/tab4.src.js`의 추가 행에 글자 크기를 줄이는 `font-size`, `font` 값과 새 색 값(`#`, `rgb(`, `hsl(`)이 없습니다.
  - 2번의 2: 넓힌 범위 빌드와 기본 빌드에서 상세 표 모달 담보 비교표의 셀 글자를 고치기 전 빌드와 비교해, 달라진 셀이 없습니다(모달의 지급은 지금도 맞으므로 2번은 상세 패널만 바뀝니다). 상세 패널은 `CV.금액비교제외`가 아닌 담보 가운데 `CV.지급기준`이 있는 담보를 하나 이상 선택해 지급과 지급 형태가 고치기 전과 같은지 봅니다.
  - 2번의 3: 통합생활지원비를 선택한 상태에서 근거 목록의 글자가 고치기 전과 같습니다.
  - 3번의 4: 넓힌 범위 1366x768에서 그리드를 가로로 끝까지 스크롤한 뒤 첫 열 셀의 `getComputedStyle(...).backgroundColor`가 밝은 테마 `rgb(234, 238, 242)`, 다크 모드 `rgb(22, 29, 37)`입니다(알파 없음).
  - 3번의 5: 대분류 이름 요소의 `text-overflow`가 `ellipsis`가 아니고 `scrollWidth`가 `clientWidth` 이하입니다.
  - 4번의 5: 넓힌 범위 기본 기준 종형의 인쇄 영역(`#print-root`)에 대분류 행 14개가 모두 있습니다(화면에서는 처음 11행, 접힌 3행).

### 1번. 요약 바가 두 행이 되면 담보 비교 상세 영역에 세로 오버플로가 생겨 대분류 이름과 막대 이름이 잘림

- **현상**: 넓힌 범위의 담보 비교 탭에서 요약 바가 두 행이 되면 요약 바 높이가 66px에서 136px로 늘어나는데, 그 아래 상세 영역(막대, 막대 이름, 대분류 이름)의 높이는 한 행일 때와 같습니다. 그래서 `#z-center` 안에 내부 스크롤이 생기고, 1366x768에서는 대분류 이름(`.cv-dom-brk` 안 글자, 높이 16px)의 아래 11px이 잘리며, 1280x600, 1366x650, 터치 1280x680에서는 대분류 이름이 전부 가려지고 막대와 막대 이름 대부분의 아래쪽이 잘립니다. 요청 49의 `check49.py`는 가로 잘림과 overflow hidden만 보므로 이것을 잡지 못했습니다.
- **재현**: 넓힌 범위 빌드를 1366x768로 열고 `App.set({ tab: 'cover', motion: 'off' })`. `document.getElementById('z-center')`의 `scrollHeight - clientHeight`가 18이고, 대분류 이름이 상세 영역 아래 끝에서 잘려 보입니다. `check51.py stage`로 측정합니다.
- **측정값**(넓힌(PR 22) 빌드. "첫 상태"는 담보 비교 탭을 연 직후(선택 없음), "구간 클릭"은 요약 바 구간 10개를 하나씩 클릭하고 페이지를 끝까지 넘긴 상태 전부의 합계):

  | 조건 | 기준 종형 | 요약 바 행 수, 높이(px) | `#z-center` 내부 스크롤(px) | 첫 상태 잘린 대분류 이름 | 첫 상태 잘린 막대와 막대 이름 | 구간 클릭 잘린 대분류 이름 | 구간 클릭 잘린 막대와 막대 이름 | 잘린 높이 최댓값(px) |
  | --- | --- | --- | --- | --- | --- | --- | --- | --- |
  | 1920x1080 | 기본, 330행 | 1, 66 | 0 | 0 | 0 | 0 | 0 | 0 |
  | 1600x900 | 기본 | 1, 66 | 0 | 0 | 0 | 0 | 0 | 0 |
  | 1600x900 | 330행 | 2, 136 | 0 | 0 | 0 | 0 | 0 | 0 |
  | 1366x768 | 기본 | 2, 136 | 18 | 3/3 | 1/56 | 45/45 | 2/596 | 11 |
  | 1366x768 | 330행 | 2, 136 | 0 | 0 | 0 | 0 | 0 | 0 |
  | 1280x800 | 기본, 330행 | 2, 136 | 0 | 0 | 0 | 0 | 0 | 0 |
  | 1280x600 | 기본 | 2, 136 | 66 | 3/3 | 53/56 | 46/46 | 543/596 | 50 |
  | 1280x600 | 330행 | 2, 136 | 38 | 2/2 | 41/64 | 49/49 | 508/724 | 22 |
  | 1366x650 | 기본 | 2, 136 | 66 | 3/3 | 53/56 | 45/45 | 543/596 | 50 |
  | 1366x650 | 330행 | 2, 136 | 38 | 2/2 | 41/64 | 49/49 | 508/724 | 22 |
  | 터치 1280x680 | 기본 | 2, 136 | 66 | 3/3 | 53/56 | 46/46 | 543/596 | 50 |
  | 터치 1280x680 | 330행 | 2, 136 | 38 | 2/2 | 41/64 | 49/49 | 508/724 | 22 |
  | 터치 1024x1366 | 기본, 330행 | 2, 136 | 0 | 0 | 0 | 0 | 0 | 0 |
  | 터치 380x800 | 기본, 330행 | 2, 100(719px 이하 그리드) | 0 | 0 | 0 | 0 | 0 | 0 |

  - "3/3"은 잘린 수/측정한 수입니다. "막대와 막대 이름"은 `.cvp-slot`과 `.cvp-lbl`을 함께 셉니다.
  - 넓힌(PR 22 전) 빌드는 9가지 조건, 두 기준 종형 모두 요약 바가 한 행(66px. 380x800은 두 행 93px)이고 내부 스크롤과 잘림이 0입니다. 기본(PR 22), 기본(PR 22 전) 빌드도 모두 한 행, 0입니다.
  - 1280x800, 1600x900(330행), 1366x768(330행), 터치 1024x1366은 두 행이어도 잘림이 0입니다. 고친 뒤에도 0이어야 합니다.
- **원인으로 보이는 코드**(`proto_src/console4/tab4.src.js`, `tab4.css`):
  1. 상세 영역의 높이는 화면 높이(`innerHeight`)로만 정해집니다. `measureZoomLayout`(397~449행)의 409행 `maxBarH`(840 미만 98, 960 미만 112, 그 밖 156)와, `buildZoomedHTML`(547행부터)의 685행 `--plot-h`(`maxBarH + 26`), `--lbl-h`(960 미만 106, 그 밖 116)입니다. 요약 바의 실제 높이는 계산에 들어가지 않습니다. `tab4.css` 103행 `.cvp-lbl-box`가 `--lbl-h`를 씁니다.
  2. `renderStage`(909행부터)는 987행에서 상세 영역 HTML을 먼저 만들고, 그 뒤 1009행 `fitOvStripLayout`(1045행부터)이 요약 바를 두 행으로 바꿉니다(1163~1182행, 1170행 `is-two-rows`. `tab4.css` 38~40행, 두 행 사이 간격 9px). 상세 영역 높이를 정할 때는 요약 바가 한 행이라는 전제입니다.
  3. 구간을 클릭하면 `switchCoverStep`(797행부터)의 843행이 상세 영역만 같은 `buildZoomedHTML`로 다시 그리므로 클릭한 상태도 같은 높이입니다. 해상도가 바뀔 때는 2871행 `App.on('resize', ...)`에서 다시 그립니다.
  4. `#z-center`는 `overflow-y:auto`(`style.css` 481행. 수정 금지 파일)라 오버플로한 높이가 내부 스크롤이 됩니다. 낮은 높이에서 페이지를 스크롤하는 조건(1280x600, 1366x650, 터치 1280x680)에서도 `#z-center`의 내부 스크롤이 남습니다.
- **끝내는 기준**(`check51.py stage`, 요청 49의 `check49.py`):
  1. 넓힌 범위 빌드와 기본 빌드, 9가지 조건, 두 기준 종형에서 첫 상태와 구간 클릭 상태 모두 `#z-center` 내부 스크롤 0, 잘린 대분류 이름 0, 잘린 막대와 막대 이름 0(`stage` 결과의 `total`이 `zcScroll` 0, `headCut` 0, `barCut` 0, `maxPx` 0).
  2. 같은 조건에서 요청 49의 요약 바 기준을 유지합니다: `check49.py`의 `strip`이 `spill` 0, `cut` 0, `tickOut` 0, `textOv` 0이고 `den` = `rows`.
  3. 같은 조건에서 요청 49의 `pages` 기준을 유지합니다: `reach` = 담보 비교 행 수, `amb` 0, `headClip` 0.
  4. 방법은 정하지 않습니다. 예: 상세 영역 높이를 요약 바의 실제 높이에서 계산하는 방법, 요약 바를 한 행에 넣는 다른 배치. 어느 방법이든 글자 크기를 줄이지 않고, 기본 범위 화면은 바뀌지 않습니다(요약 바가 한 행인 조건에서는 지금 높이 계산 결과가 그대로 나와야 함).
  5. 9가지 조건, 탭 6개의 가로 오버플로 0px, 잘린 패널 0(`check49.py`의 `view`).

### 2번. 금액 비교 제외 담보에서 같은 셀의 지급과 지급 형태가 서로 다른 이름으로 표시됨

- **현상**: 넓힌 범위의 담보 비교 상세 패널, 회사별 조건 표에서 통합생활지원비(`STD_CM_LIVING_SUPPORT`)의 메리츠화재 셀은 지급이 "분할지급", 지급 형태가 "차등지급"으로 표시됩니다. 자료의 `CV.금액비교제외['STD_CM_LIVING_SUPPORT']`는 "분할지급"이고, "차등지급"은 그 셀 대표 급부의 `CV.지급기준` 값입니다. 요청 49의 3절 3번은 지급과 지급 형태 자리 모두에 `CV.금액비교제외[표준담보ID]`를 쓰라고 했습니다. 상세 표 모달 담보 비교표의 지급(`.pv`)은 "분할지급"으로 맞습니다.
- **재현**: 넓힌 범위 빌드를 1920x1080으로 열고 `App.set({ tab: 'cover', motion: 'off' })`, `App.select('s:STD_CM_LIVING_SUPPORT', { animate: false })`. 상세 패널 "회사별 조건(면책, 감액, 지급)"의 메리츠화재 행에서 지급과 지급 형태를 비교합니다. `check51.py form`으로 측정합니다.
- **측정값**(1920x1080, 담보 비교 자료가 있는 기준 종형 전부. "셀"은 `CV.금액비교제외`에 든 담보의 행에서 급부가 있는 회사 셀. 불일치는 상세 패널의 지급, 지급 형태, 모달 셀의 지급 가운데 `CV.금액비교제외` 값과 다른 자리 수):

  | 빌드 | 기준 종형 | 담보 수 | 셀 | 불일치 |
  | --- | --- | --- | --- | --- |
  | 넓힌(PR 22) | 10개 | 8~19(종형별) | 169 | 10(종형마다 1. 모두 통합생활지원비 메리츠화재 셀의 상세 지급 형태 "차등지급") |
  | 기본(PR 22) | 10개(그 밖의 급여 특정시술 치료비가 있는 종형 6개) | 1 | 8 | 0 |
  | 넓힌(PR 22 전) | 10개 | 8~19 | 169 | 231(PR 22 전에는 이 표기가 없음) |
  | 기본(PR 22 전) | 10개 | 1 | 8 | 24 |

  넓힌(PR 22)의 종형별 셀 수: `EPOST_P500130_099c2b` 10, `EPOST_P500129_8dba92` 10, `EPOST_P500131_bac6c0` 10, `EPOST_P500132_e9ef50` 26, `EPOST_P400083_33bf47` 26, `EPOST_P400085_e0a7cd` 11, `EPOST_P610197_cd2c91` 11, `EPOST_P610196_feb381` 11, `EPOST_P610199_3501df` 27, `EPOST_P610198_3819d8` 27. 상세 패널에서 셀을 찾지 못한 경우(`notShown`)는 0입니다.
- **원인으로 보이는 코드**(`tab4.src.js`):
  1. 53~54행: `noAmtKindOf(sid)`는 `CV.금액비교제외[sid]`, `effNonMonKind(b, sid)`는 `nonMonKind(b) || noAmtKindOf(sid)`로 급부 단위 값(`CV.지급기준`)을 먼저 봅니다.
  2. 58~66행 `payText`는 60~61행에서 `noAmtKindOf(sid)`를 먼저 봅니다. 86~92행 `formText`는 88행에서 `effNonMonKind`를 써서 급부 단위 값을 먼저 봅니다. 그래서 한 셀 안에서 두 자리가 서로 다른 값을 씁니다. `formHTML`(94~98행)이 `formText`를 씁니다.
  3. 쓰는 곳: `condTable`(1376행부터, 1386행 지급, 1390행 지급 형태, 1428행 당사 항목, 1447행, 1457행, 1460행 회사별 행, 1521행, 1534행).
  4. `baseText`(67~71행), `redText`(74~77행), `redShort`(78~81행)도 `effNonMonKind`를 쓰지만 표시 글이 종류와 관계없이 `nonMonCopy`라 화면에는 차이가 없습니다.
- **끝내는 기준**(`check51.py form`):
  1. 넓힌 범위 빌드와 기본 빌드, 담보 비교 자료가 있는 기준 종형 전부에서 `CV.금액비교제외` 담보의 모든 회사 셀의 상세 패널 지급, 지급 형태, 모달 셀 지급이 `CV.금액비교제외[표준담보ID]`와 같습니다(`bad` 0, `notShown` 0).
  2. `CV.금액비교제외`가 아닌 담보의 표기(금액 없는 급부의 `CV.지급기준` 표기 포함)는 바뀌지 않습니다.
  3. 근거 목록(`evidenceList`, 1756행부터)의 급부 단위 지급 형태 설명("차등지급: ...")은 요청 49에서 그대로 두기로 했으므로 바꾸지 않습니다.

### 3번. 넓힌 범위의 급부유형별 담보 현황 그리드에서 회사 이름표가 막대와 어긋남

- **현상**: 상세 표 모달의 급부유형별 담보 현황 그리드에서 넓힌 범위(급부유형이 5개보다 많아 `.cvj.is-wide-jr`)일 때, 첫 열의 회사 이름표("우체국", "타사 최대(7개사)")를 대분류 이름 아래에 쌓았기 때문에 이름표가 자기 막대보다 아래로 내려갑니다. 모든 대분류 행에서 "우체국" 이름표가 자기 막대보다 타사 막대에 더 가깝게 놓입니다. 기본 범위(급부유형 5개)는 이 규칙이 적용되지 않아 이름표와 막대가 맞습니다.
- **재현**: 넓힌 범위 빌드를 1366x768로 열고 담보 비교 탭의 "상세 표 보기"(`#cv-btn-tbl`)를 클릭합니다. 암보장 행의 "우체국" 이름표 중심과 그 행 셀의 첫째 막대(`.cvj-b`) 중심의 세로 위치를 비교합니다. `check51.py grid`로 측정합니다.
- **측정값**(폭 1280 이상의 일곱 조건, 두 기준 종형. 값은 조건과 기준 종형에 관계없이 같았습니다. 행 수는 대분류 행과 급부유형 합계 행, 접힌 행은 펼쳐서 셈):

  | 빌드 | 행 | 이름표와 자기 막대의 세로 차이 최댓값(px) | 다른 막대에 더 가까운 행 | 첫 열 밖으로 나간 이름표 | 첫 열 안 글자 겹침 |
  | --- | --- | --- | --- | --- | --- |
  | 넓힌(PR 22) | 15 | 12.3(대분류 행 11.8, 급부유형 합계 행 12.3) | 15 | 0 | 0 |
  | 기본(PR 22) | 6 | 0.5 | 0 | 0 | 0 |
  | 넓힌(PR 22 전) | 15 | 136.5(그리드 열이 어긋난 상태) | 15 | 1366x768, 1366x650에서 4, 1280x800, 1280x600, 터치 1280x680에서 14 | 0 |
  | 기본(PR 22 전) | 6 | 0.5 | 0 | 0 | 0 |

- **원인으로 보이는 코드**:
  1. `tab4.css` 169~170행: `.cvj.is-wide-jr .cvj-g{flex-direction:column;align-items:flex-start;...}`, `.cvj.is-wide-jr .cvj-l{text-align:left}`. 대분류 이름(`.cvj-n`, 15px, 1.3)과 이름표 묶음(`.cvj-ls`)을 세로로 쌓아 이름표가 대분류 이름 높이와 간격만큼 아래로 내려갑니다.
  2. 이름표 묶음과 막대의 세로 배치: `tab4.css` 179~180행(`.cvj-ls` 간격 3px, `.cvj-l` 높이 15px), 181행(`.cvj-c` 세로 가운데 정렬, `gap:3px`), 189행(`.cvj-b` 높이 15px). 기본 범위는 `.cvj-g`가 가로 배치(167행 `align-items:center`)라 이름표 묶음과 막대 묶음의 세로 가운데가 같습니다.
  3. 그리드 HTML: `journeyHTML`(1900행부터)의 1916행 이름표, 1918행 대분류 행 첫 열, 1942행 급부유형 합계 행 첫 열, 1965행 `is-wide-jr`.
  4. 넓힌 범위의 첫 열은 고정 열(`tab4.css` 171~177행, `position:sticky`, `--cv-sticky-bg`)이고 최소 폭은 156px입니다(159행, 1904행 `minW`). 대분류 이름과 이름표를 가로로 두면 폭이 모자라 PR 22가 세로로 쌓은 것으로 보입니다(확인 필요).
- **끝내는 기준**(`check51.py grid`, 넓힌 범위 빌드와 기본 빌드, 폭 1280 이상의 일곱 조건, 두 기준 종형, 접힌 행 포함):
  1. 이름표와 자기 막대의 세로 차이 최댓값(`maxDy`)이 0.5px 이하입니다(기본 범위의 지금 값).
  2. 이름표가 자기 막대보다 다른 막대에 더 가까운 행(`nearOther`) 0.
  3. 이름표가 고정 첫 열(`.cvj-g`) 밖으로 나가거나 가로로 잘리지 않습니다(`outCol` 0). 대분류 이름과 이름표가 겹치지 않습니다(`ovl` 0).
  4. 요청 49의 `journey` 기준(`gridCols` 12, `headsOnFirstRow` = `heads` = 12, `pageOverX` 0, `copyBadRows` 0)과, 넓힌 범위 1366x768에서 가로로 끝까지 스크롤했을 때 고정 첫 열 배경이 불투명한 것(알파 1, 밝은 테마와 다크 모드)을 유지합니다.
  5. 대분류 이름을 말줄임으로 자르지 않습니다(지금 `word-break:keep-all`로 줄바꿈). 기본 범위 그리드 캡처는 바뀌지 않습니다(`snap`의 `modal_grid`).

### 4번. 넓힌 범위의 그리드 인쇄에서 "대분류 합계" 열이 좁아 글자가 겹치고 잘림

- **현상**: 넓힌 범위에서 급부유형별 담보 현황의 "인쇄"를 실행하면(print 미디어) 인쇄 그리드가 `110px` 한 열과 58px 열 11개(용지 폭 794px 기준)가 됩니다. 마지막 "대분류 합계" 열이 좁아, 급부유형 합계 행의 마지막 셀(`.cvj-all`)에서 "우체국" 글자가 폭 4px로 한 글자씩 세로로 줄바꿈되어 "타사 최대(7개사)"와 겹치고, "타사 최대(7개사)"와 숫자가 셀 아래로 나가며, 머리 "대분류 합계" 글자는 오른쪽 끝이 804px로 용지 폭 밖으로 나갑니다. 기본 범위 인쇄(7열)에서는 이 셀과 머리가 정상입니다. PR 22 전 코드의 넓힌 범위 인쇄는 그리드 열이 7개로 고정돼 용지 밖으로 나갔고(요소 10개), PR 22가 그것은 고쳤습니다.
- **재현**: 넓힌 범위 빌드를 1366x768로 열고 상세 표 모달을 연 뒤, `window.print`를 막고 print 미디어와 폭 794px로 바꿔 그리드의 "인쇄" 버튼(`[data-print="cover-journey"]`)을 실행합니다. `#print-root .cvj`의 마지막 행을 봅니다. `check51.py print`로 측정합니다.
- **측정값**(두 기준 종형에서 같은 값. 688px 폭은 `--paper 688`로 측정한 값으로, A4에서 `@page` 여백 14mm(`style.css` 958행)를 뺀 폭):

  | 빌드 | 용지 폭(px) | 열 수와 열 폭(px) | 셀 밖으로 나간 글자 | 같은 셀 안 글자 겹침 | 용지 밖 요소와 글자 | 잘린 머리 글자 |
  | --- | --- | --- | --- | --- | --- | --- |
  | 넓힌(PR 22) | 794 | 12: 110, 58 x 11 | 2(합계 셀의 "타사 최대(7개사)"와 숫자) | 1("우체국"과 "타사 최대(7개사)") | 1("대분류 합계" 글자) | 1("대분류 합계") |
  | 넓힌(PR 22) | 688 | 12: 110, 49 x 11 | 1 | 0 | 1 | 2 |
  | 기본(PR 22) | 794 | 7: 110 x 7 | 12(3절 알림. 첫 열 이름표) | 0 | 0 | 0 |
  | 기본(PR 22) | 688 | 7: 110, 92 x 6 | 13(3절 알림) | 0 | 0 | 0 |
  | 넓힌(PR 22 전) | 794 | 7: 110 x 7(머리 12개) | 31 | 0 | 10 | 0 |
  | 기본(PR 22 전) | 794 | 7: 110 x 7 | 12 | 0 | 0 | 0 |

  688px의 넓힌(PR 22)은 기본 기준 종형에서만 측정했습니다. 688px에서 겹침이 0인 것은 글자가 더 좁게 줄바꿈되어 요소 상자가 겹치지 않기 때문이고, 셀 밖 글자와 잘린 머리는 남습니다.
- **원인으로 보이는 코드**:
  1. `tab4.css` 487~493행의 `@media print`, 489행 `#print-root .cvj,#print-root .cvj-zero-grid{min-width:0;grid-template-columns:110px repeat(calc(var(--cvj-n,5) + 1),minmax(0,1fr))}`. 열 N + 1개가 같은 폭을 나누므로 N = 10이면 합계 열도 다른 열과 같은 58px입니다.
  2. 합계 셀: `journeyHTML` 1944행 `.cvj-all`(이름표 `.cvj-l2`와 숫자를 한 행에 둠), `tab4.css` 195~197행(`.cvj-all .cvj-b`의 숫자 열 30px).
  3. 머리 "대분류 합계"는 1934행에 직접 적혀 있고 `tab4.css` 165행 `white-space:nowrap`입니다.
  4. 인쇄 용지 설정은 `style.css` 957~958행 `@media print{ @page{size:A4;margin:14mm} }`입니다(수정 금지 파일).
- **끝내는 기준**(`check51.py print`, 넓힌 범위 빌드, 두 기준 종형, 용지 폭 794px와 688px 모두):
  1. 셀 밖으로 나간 글자(`outCell`) 0, 같은 셀 안 글자 겹침(`ovl`) 0, 용지 밖 요소와 글자(`offPage`) 0, 잘린 머리 글자(`headCut`) 0.
  2. 인쇄에서도 글자 크기를 줄이지 않습니다. 머리 "대분류 합계"와 이름표 문구를 줄이거나 바꾸지 않습니다(문구가 필요하면 PR 글의 "문구 요청").
  3. 열이 많을 때 인쇄 방향이나 열 폭을 어떻게 할지는 정하지 않습니다. 선택한 방법과 이유, 검토한 다른 방법을 PR 글의 "제안"에 적습니다. 방법이 수정 금지 파일(`style.css`의 `@page` 등)을 고쳐야만 가능하면 고치지 말고 "제안"에 적은 뒤 4번을 미완으로 둡니다.
  4. 기본 범위 인쇄는 바뀌지 않습니다(`snap`의 `print_journey`, 1920x1080과 1366x768).
  5. 인쇄를 실행하면 `window.print`가 한 번 불립니다(`printed` 1). 접은 대분류 행은 인쇄에 모두 나옵니다(요청 49 3절 2번 4).

## 3. 알림 (고치지 않아도 되는 것, 판단은 사용자)

- **기본 범위 인쇄의 첫 열 이름표**: 기본 범위(7열) 인쇄에서도 첫 열(110px)의 회사 이름표 "우체국", "타사 최대(7개사)"가 대분류 이름 오른쪽에 놓여 자기 셀 밖으로 나가고, 다음 열(진단) 셀 뒤로 가려집니다(용지 794px에서 12개, 688px에서 13개. PR 22 전 코드도 같음). 캡처에서 "타사 최대(7개사)"는 앞부분만 보입니다. 이 문서는 기본 범위 화면을 바꾸지 않으므로 고치지 않습니다. 3번이나 4번을 고치면서 넓힌 범위 인쇄의 첫 열이 같은 모양이 되면 4번의 `outCell`에 잡힙니다.
- **1번의 두 행 조건**: 넓힌 범위에서 요약 바가 두 행이 되는 조건은 기본 기준 종형에서 1366x768 이하의 폭(1366x768, 1280x800, 1280x600, 1366x650, 터치 1280x680, 터치 1024x1366), 330행 종형에서는 1600x900도 포함됩니다.
- **같은 빌드를 두 번 캡처할 때의 차이**: 같은 빌드를 두 번 캡처하면 전체 요약 탭에서 글자 가장자리 17픽셀이 밝기 1단계 다르게 나온 적이 있습니다. 그래서 `cmp`는 해시가 다를 때 밝기 차이 8단계를 넘는 픽셀 수로 판정합니다. 같은 빌드를 1366x768에서 두 번 캡처해 `cmp`한 결과는 다른 항목 0이었습니다.

## 4. 고치지 않을 것, 수정할 수 있는 파일과 금지 파일

- **고치지 않을 것**:
  - 기본 범위 화면(2절 첫머리의 공통 기준).
  - 요청 49에서 정한 것: 요약 바 구간 배치 규칙(눈금 폭을 줄이는 차례, 두 행 배치), 그리드 열 정의와 최소 폭, 접은 대분류 행, 표 복사, 새 자료 키의 표시 규칙, 영업 인사이트 접기, 7절 문구. 1번을 고치면서 요약 바 배치를 바꾸는 경우에도 요청 49 3절 1번의 끝내는 기준은 지킵니다.
  - 관계 그래프 탭과 요청 48의 일.
  - 비교 결과(칩, 막대, `쌍판정`, `판정요약`)와 그 색, 보장금액 비교 구역의 표기, 근거 목록의 급부 단위 설명.
  - 3절의 알림 항목.
- **수정 가능**:
  - `proto_src/console4/tab4.src.js`(고친 뒤 `python proto_src/console4/gen_cover.py --assemble`로 `tab4.js`를 다시 조립)
  - `proto_src/console4/tab4.css`
  - 빌드 산출물 `site/proto/console4.html`(`python proto_src/console4/build.py`로만), 기록 `docs/antigravity_log.md`
- **수정 금지**:
  - `core.js`(문구 표 `COPY` 포함. 새 문구나 바꿀 문구가 필요하면 PR 글의 "문구 요청"에 적습니다), `tab5.js`, `tab5.css`, `tab6.js`, `tab6.css`, `tab1.js`, `tab2.js`, `tab3.js`, `style.css`.
  - 점검 도구 `graph_check.py`, `shoot.py`, `terms_check.py`.
  - 화면 자료(`proto_src/console4/*.json`, `tab3.js`의 자료 행), `tab4.js`를 손으로 고치는 것.
  - `src/`, `scripts/`, `tests/`, `data/`, `proto_src/graph/`, `proto_src/deck/`, `proto_src/form/`, `presentation_animation/`, `docs/`(기록 파일 제외), `site/`의 다른 파일, `src/postlife/config.py`의 `SCREEN_ORGS`, `SITE_ORGS`, `SCREEN_GROUPS`, `SCREEN_TYPES`.
  - 측정 스크립트가 더 필요하면 저장소 밖에 두고 결과만 기록합니다.

## 5. 확인 방법

### 5-1. 테스트 빌드

요청 49의 1-2 "테스트 빌드 둘"의 명령을 그대로 씁니다. 모두 저장소 밖(git 제외 폴더 `out/`)에 만들고 커밋하지 않습니다. 화면 코드를 고칠 때마다 넓힌 범위 빌드는 복사부터 다시 합니다.

```bash
mkdir -p out
# 0. 고치기 전 비교용(브랜치를 만든 직후, 고치기 전에 한 번만)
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

- 고치기 전에 1번 명령만 실행하면 `git status`가 깨끗해야 합니다.
- `--scope all`의 출력 경로를 빠뜨리면 커밋되는 자리에 넓힌 자료가 들어갑니다. `export_app_data.py`와 `build_data.py`는 이 경우 멈추지만 `build.py`는 막지 않으므로 넓힌 범위의 출력 경로(`out/console4_wide.html`)를 꼭 줍니다.

### 5-2. 측정 스크립트 `check51.py`

아래 스크립트를 저장소 밖의 임시 폴더에 `check51.py`로 저장하고 저장소 루트에서 실행합니다. Playwright(Chromium)가 필요하고, `cmp`의 픽셀 비교에는 Pillow가 필요합니다(없으면 해시만 비교). 스크립트와 출력은 커밋하지 않습니다. Claude 쪽 서버에서 이 스크립트로 1절의 빌드 넷을 측정해 2절의 측정값 표를 만들었습니다.

```python
"""요청 51 측정. 저장소 밖 임시 폴더에 두고 저장소 루트에서 실행한다(스크립트와 출력은 커밋하지 않는다).
쓰기: python check51.py <모드> <HTML> <결과 JSON> [조건,...] [--base 종형ID,...] [--paper 폭]
  조건 끝의 t 는 터치(has_touch, is_mobile). --base 의 default 는 기준 종형을 바꾸지 않은 첫 화면, all 은 담보 비교 자료가 있는 기준 종형 전부.
모드
  stage : 담보 비교 탭 첫 상태(선택 없음)와 요약 바 구간을 하나씩 클릭한 상태(모든 페이지)에서
          요약 바 행 수(rows)와 높이(stripH), #z-center 내부 스크롤(scrollHeight - clientHeight),
          대분류 머리 글자(.cv-dom-brk 안 글자)와 막대, 막대 이름(.cvp-slot, .cvp-lbl) 가운데
          #z-center 의 보이는 영역(스크롤 위치 그대로) 밖으로 세로로 나간 수와 잘린 px(최댓값). #z-center 가 overflow visible 이면 0
          기본 조건 9가지, 기본 기준 종형 default,EPOST_P400083_33bf47
  form  : CV.금액비교제외 담보를 가진 회사 셀마다 상세 패널 회사별 조건 표의 지급, 지급 형태 글자와
          상세 표 모달 담보 비교표 셀의 지급(.pv)이 CV.금액비교제외[표준담보ID]와 같은지. 기본 1920x1080, 기준 종형 all
  grid  : 상세 표 모달의 급부유형별 담보 현황 그리드에서 대분류 행(합계 행 포함, 접힌 행은 펼쳐서)마다
          회사 이름표(.cvj-l) 중심과 같은 순서 막대(.cvj-b) 중심의 세로 차이 최댓값(maxDy, px),
          이름표가 자기 막대보다 다른 막대에 더 가까운 행 수(nearOther), 고정 첫 열(.cvj-g) 밖으로 나가거나 가로로 잘린 이름표 수(outCol),
          첫 열 안 글자(대분류 이름과 이름표) 요소끼리 겹친 쌍(ovl). 가로는 Range 로 측정한 실제 글자 폭, 세로는 요소 상자로 본다. 기본 조건은 폭 1280 이상의 일곱 가지, 기준 종형 default,EPOST_P400083_33bf47
  print : 1366x768 에서 상세 표 모달을 연 뒤 print 미디어, 폭 794px(--paper 로 바꿈)로 바꾸고 그리드의 "인쇄" 버튼을 실행(window.print 는 막음).
          #print-root 그리드에서 글자가 자기 셀 밖으로 나간 수(outCell. 가로는 Range 로 측정한 글자 폭, 세로는 요소 상자), 같은 셀 안에서 서로 겹친 글자 요소 쌍(ovl),
          용지 폭 밖으로 나간 요소와 글자 수(offPage), 자기 셀보다 넓거나 용지 밖으로 나간 머리 글자 수(headCut), 열 수와 열 폭
          조건 인자는 쓰지 않음, 기준 종형 default,EPOST_P400083_33bf47. --paper 688 은 A4 에서 @page 여백 14mm 를 뺀 폭
  snap  : 바뀌지 않아야 하는 화면의 비교용. 탭 6개 첫 화면, 담보 비교 탭의 상세 표 모달(화면 전체와 그리드 .cvj-w),
          그리드 인쇄(print 미디어, 폭 794px, 페이지 전체)의 캡처와 글자(innerText)의 sha256 앞 16자리.
          캡처 파일은 결과 JSON 과 같은 이름의 폴더에 둔다. 기본 1920x1080,1366x768, 기준 종형 default
  cmp   : snap 결과 둘의 비교. python check51.py cmp <A.json> <B.json>
          항목마다 글자가 같은지와, 캡처 해시가 다르면 밝기 차이가 8 단계를 넘는 픽셀 수(diffPx)를 출력한다
          (같은 빌드를 두 번 캡처해도 글자 가장자리 몇 픽셀이 1 단계 다를 수 있어 해시만으로 보지 않는다. Pillow 가 없으면 해시만 비교)
"""
import hashlib, json, sys
from pathlib import Path
from playwright.sync_api import sync_playwright

args = sys.argv[1:]
bases = None
PAPER = 794
if '--paper' in args:
    i = args.index('--paper'); PAPER = int(args[i + 1]); del args[i:i + 2]
if '--base' in args:
    i = args.index('--base'); bases = args[i + 1].split(','); del args[i:i + 2]
MODE, HTML, OUT = args[0], args[1], args[2]
if MODE == 'cmp':
    A, B = (json.loads(Path(f).read_text(encoding='utf-8')) for f in (HTML, OUT))
    try:
        from PIL import Image, ImageChops
    except ImportError:
        Image = None
    bad = 0
    for k, items in A['res'].items():
        for x, va in items.items():
            vb = B['res'].get(k, {}).get(x)
            if vb is None: print(k, x, 'B 에 없음'); bad += 1; continue
            diff = 0
            if va['png'] != vb['png']:
                if Image is None: diff = -1
                else:
                    ia, ib = (Image.open(Path(f).with_suffix('') / f"{k.replace('|', '_')}_{x}.png").convert('L') for f in (HTML, OUT))
                    diff = -2 if ia.size != ib.size else sum(ImageChops.difference(ia, ib).histogram()[9:])
            same_text = va['text'] == vb['text']
            if diff or not same_text: bad += 1; print(k, x, 'text', '같음' if same_text else '다름', 'diffPx', diff, '(-1 해시 다름, -2 크기 다름)' if diff < 0 else '')
    print('다른 항목', bad); sys.exit(0)
ALL9 = '1920x1080,1600x900,1366x768,1280x800,1280x600,1366x650,1280x680t,1024x1366t,380x800t'
WIDE7 = '1920x1080,1600x900,1366x768,1280x800,1280x600,1366x650,1280x680t'
DEF_SIZES = {'stage': ALL9, 'form': '1920x1080', 'grid': WIDE7, 'print': '1366x768', 'snap': '1920x1080,1366x768'}
SIZES = (args[3] if len(args) > 3 else DEF_SIZES[MODE]).split(',')
if bases is None:
    bases = ['all'] if MODE == 'form' else ['default'] if MODE == 'snap' else ['default', 'EPOST_P400083_33bf47']

SRC = Path(HTML).read_text(encoding='utf-8')
_i = SRC.find('const CV = ') + len('const CV = ')
CV, _ = json.JSONDecoder().raw_decode(SRC, _i)
EXC = CV.get('금액비교제외', {})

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

DETAIL = """() => { const host = [...document.querySelectorAll('.ev-sec')].find(s => (s.querySelector('h3') || {}).textContent === '회사별 조건(면책, 감액, 지급)');
  if (!host) return null; const res = { ours: {}, peers: {}, flat: null };
  host.querySelectorAll('.cv-ct-fold .cv-ours-kv').forEach(kv => { const s = kv.querySelector('span'); const b = kv.querySelector('b'); res.ours[s.textContent] = b.textContent; });
  host.querySelectorAll('.cv-vg-list table.cv-ct tr').forEach(tr => { const th = tr.querySelector('th[scope=row]'); const tds = tr.querySelectorAll('td'); if (!th || tds.length < 4) return;
    res.peers[th.firstChild.textContent.trim()] = { pay: tds[0].textContent, form: tds[3].textContent }; });
  const flat = host.querySelector('table.cv-ct:not(.cv-ct-fold):not(.cv-ct-mob)');
  if (flat && !host.querySelector('.cv-ct-fold')) { res.flat = {};
    [...flat.querySelectorAll('tr')].slice(1).forEach(tr => { res.flat[tr.querySelector('th').textContent] = [...tr.querySelectorAll('td')].map(x => x.textContent); }); }
  return res; }"""
MODAL = """() => { const heads = {}, rows = {};
  document.querySelectorAll('#cover-tw thead th.cv-c').forEach(th => { const k = [...th.classList].find(x => /^k\\d+$/.test(x)); if (k && !(k in heads)) heads[k] = th.firstChild.textContent.trim(); });
  document.querySelectorAll('#cover-tw tr[data-pick^="s:"]').forEach(tr => { const cells = {};
    tr.querySelectorAll('td.cv-c').forEach(td => { const k = [...td.classList].find(x => /^k\\d+$/.test(x)); const pv = td.querySelector('.pv'); cells[k] = pv ? pv.textContent : null; });
    rows[tr.dataset.pick.slice(2)] = cells; });
  return { heads, rows }; }"""

GRID = """() => { const g = document.querySelector('#dm-body .cvj'); if (!g) return null; const box = e => e.getBoundingClientRect();
  const tbox = e => { const r = document.createRange(); r.selectNodeContents(e); return r.getBoundingClientRect(); };
  const cy = e => { const r = box(e); return (r.top + r.bottom) / 2; };
  const ov = (a, b) => Math.min(a.right, b.right) - Math.max(a.left, b.left) > 1 && Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top) > 1;
  const out = [];
  g.querySelectorAll('.cvj-g').forEach(rg => { if (!rg.offsetHeight) return;
    const labs = [...rg.querySelectorAll('.cvj-l')]; const cells = [];
    for (let s = rg.nextElementSibling; s && !s.classList.contains('cvj-g') && s.classList.contains('cvj-c'); s = s.nextElementSibling) cells.push(s);
    let maxDy = 0, nearOther = false;
    cells.forEach(c => { const bars = [...c.querySelectorAll('.cvj-b')]; if (bars.length !== labs.length) return;
      labs.forEach((l, i) => { const d = bars.map(b => Math.abs(cy(l) - cy(b))); maxDy = Math.max(maxDy, d[i]);
        if (d.some((x, j) => j !== i && x < d[i])) nearOther = true; }); });
    const rr = box(rg); const txt = [rg.querySelector('.cvj-n'), ...labs].filter(Boolean);
    const outCol = labs.filter(l => { const t = tbox(l), r = box(l); return t.right > rr.right + 0.5 || t.left < rr.left - 0.5 || r.bottom > rr.bottom + 0.5 || r.top < rr.top - 0.5 || l.scrollWidth > l.clientWidth + 0.5; }).length;
    let ovl = 0; for (let a = 0; a < txt.length; a++) for (let b = a + 1; b < txt.length; b++) if (ov(box(txt[a]), box(txt[b]))) ovl++;
    out.push({ n: (rg.querySelector('.cvj-n') || {}).textContent, maxDy: Math.round(maxDy * 10) / 10, nearOther, outCol, ovl }); });
  return { wide: g.classList.contains('is-wide-jr'), rows: out }; }"""

PRINT = """() => { const root = document.getElementById('print-root'); const j = root && root.querySelector('.cvj'); if (!j) return null;
  const box = e => e.getBoundingClientRect(); const W = innerWidth;
  const tbox = e => { const r = document.createRange(); r.selectNodeContents(e); return r.getBoundingClientRect(); };
  const ov = (a, b) => Math.min(a.right, b.right) - Math.max(a.left, b.left) > 1 && Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top) > 1;
  const leaves = c => [...c.querySelectorAll('*')].filter(e => !e.children.length && e.textContent.trim() && e.offsetWidth);
  const cells = [...j.querySelectorAll(':scope > *, .cvj-zero-grid > *')].filter(e => e.offsetWidth && !e.matches('details'));
  let outCell = 0, ovl = 0; const ex = [];
  cells.forEach(c => { const cr = box(c); const ls = leaves(c);
    ls.forEach(e => { const t = tbox(e), r = box(e); if (t.right > cr.right + 0.5 || t.left < cr.left - 0.5 || r.bottom > cr.bottom + 0.5 || r.top < cr.top - 0.5) { outCell++; if (ex.length < 4) ex.push(['out', c.className, e.textContent.trim().slice(0, 14)]); } });
    for (let a = 0; a < ls.length; a++) for (let b = a + 1; b < ls.length; b++) if (ov(box(ls[a]), box(ls[b]))) { ovl++; if (ex.length < 4) ex.push(['ovl', c.className, ls[a].textContent.trim().slice(0, 14), ls[b].textContent.trim().slice(0, 14)]); } });
  const offPage = [...root.querySelectorAll('*')].filter(e => e.offsetWidth && (box(e).right > W + 0.5 || box(e).left < -0.5)).length
    + [...root.querySelectorAll('*')].filter(e => !e.children.length && e.textContent.trim() && e.offsetWidth && (tbox(e).right > W + 0.5 || tbox(e).left < -0.5)).length;
  const hs = [...j.querySelectorAll(':scope > .cvj-h')];
  const headCut = hs.filter(h => h.textContent.trim() && (h.scrollWidth > h.clientWidth + 0.5 || tbox(h).right > box(h).right + 0.5 || tbox(h).right > W + 0.5)).length;
  const cols = getComputedStyle(j).gridTemplateColumns.split(' ');
  return { cols: cols.length, colW: cols.map(x => Math.round(parseFloat(x))), outCell, ovl, offPage, headCut, heads: hs.map(h => h.textContent.trim()), ex }; }"""


def open_page(br, sz, base, errs):
    touch = sz.endswith('t'); w, h = map(int, sz.rstrip('t').split('x'))
    ctx = br.new_context(viewport={'width': w, 'height': h}, has_touch=touch, is_mobile=touch); pg = ctx.new_page()
    pg.on('pageerror', lambda e: errs.append(str(e)[:160]))
    pg.goto(Path(HTML).resolve().as_uri()); pg.wait_for_timeout(1200)
    pg.evaluate("() => App.set({ motion: 'off' })")
    if base and base != 'default':
        pg.evaluate("b => App.set({ base: b })", base); pg.wait_for_timeout(400)
    pg.evaluate("() => App.set({ tab: 'cover', motion: 'off' })"); pg.wait_for_timeout(900)
    return ctx, pg


def pages_of(pg):
    return int(pg.evaluate("() => ((document.querySelector('.cv-page-ind') || {}).textContent || '1/1').trim()").split('/')[1])


def merge(acc, q):
    for k in ('heads', 'bars'):
        a = acc.setdefault(k, {'n': 0, 'cut': 0, 'maxPx': 0, 'ex': []})
        a['n'] += q[k]['n']; a['cut'] += q[k]['cut']; a['maxPx'] = max(a['maxPx'], q[k]['maxPx']); a['ex'] = (a['ex'] + q[k]['ex'])[:3]
    acc['zcScroll'] = max(acc.get('zcScroll') or 0, q['zcScroll'] or 0)
    acc['rows'] = max(acc.get('rows', 0), q['rows']); acc['stripH'] = max(acc.get('stripH', 0), q['stripH'])


def run_stage(br, sz, base, errs):
    ctx, pg = open_page(br, sz, base, errs)
    first = pg.evaluate(STAGE)
    clicked = {}
    for st in pg.evaluate("() => [...document.querySelectorAll('#cv-ov-segs .cv-ov-seg')].map(s => s.dataset.cvStep)"):
        pg.evaluate("s => document.querySelector(`#cv-ov-segs .cv-ov-seg[data-cv-step=\"${s}\"]`).click()", st); pg.wait_for_timeout(450)
        for _ in range(40):
            if pg.evaluate("() => ((document.querySelector('.cv-page-ind') || {}).textContent || '1/1').trim()").startswith('1/'): break
            pg.evaluate("() => document.querySelector('.cv-pager button').click()"); pg.wait_for_timeout(200)
        acc = {}; n = pages_of(pg)
        for i in range(n):
            merge(acc, pg.evaluate(STAGE))
            if i < n - 1:
                pg.evaluate("() => { const b = document.querySelectorAll('.cv-pager button'); b[b.length - 1].click(); }"); pg.wait_for_timeout(220)
        acc['pages'] = n; clicked[st] = acc
    ctx.close()
    tot = {'zcScroll': max([first['zcScroll'] or 0] + [v['zcScroll'] for v in clicked.values()]),
           'headCut': first['heads']['cut'] + sum(v['heads']['cut'] for v in clicked.values()),
           'barCut': first['bars']['cut'] + sum(v['bars']['cut'] for v in clicked.values()),
           'maxPx': max([first['heads']['maxPx'], first['bars']['maxPx']] + [max(v['heads']['maxPx'], v['bars']['maxPx']) for v in clicked.values()])}
    return {'first': first, 'clicked': clicked, 'total': tot}


def run_form(br, sz, base_list, errs):
    ctx, pg = open_page(br, sz, None, errs)
    bl = pg.evaluate("() => Object.keys(App.S['기준별']).filter(b => App.cover.rawB(b))") if base_list == ['all'] else base_list
    out = {}
    for b in bl:
        if b != 'default':
            pg.evaluate("b => App.set({ base: b, tab: 'cover', motion: 'off' })", b); pg.wait_for_timeout(700)
        bid = pg.evaluate("() => App.state.base")
        B = CV['b'][bid]
        exrows = [r for r in B['rows'] if r[0] in EXC]
        pg.evaluate("() => document.getElementById('cv-btn-tbl') && document.getElementById('cv-btn-tbl').click()"); pg.wait_for_timeout(1200)
        md = pg.evaluate(MODAL)
        pg.keyboard.press('Escape'); pg.wait_for_timeout(500)
        rec = {'sids': len(exrows), 'cells': 0, 'checked': 0, 'notShown': 0, 'bad': []}
        for r in exrows:
            sid, want = r[0], EXC[r[0]]
            pg.evaluate("s => App.select('s:' + s, { animate: false })", sid); pg.wait_for_timeout(450)
            d = pg.evaluate(DETAIL)
            for k, c in enumerate(r[1]):
                if not (c and c.get('i')): continue
                rec['cells'] += 1
                nm = md['heads'].get(f'k{k}')
                pv = md['rows'].get(sid, {}).get(f'k{k}')
                pay = form = None
                if d is None:
                    pass
                elif k == 0 and d['ours']:
                    pay, form = d['ours'].get('지급'), d['ours'].get('지급 형태')
                elif k > 0 and nm in d['peers']:
                    pay, form = d['peers'][nm]['pay'], d['peers'][nm]['form']
                elif d['flat'] and '지급' in d['flat']:
                    pay = d['flat']['지급'][k] if k < len(d['flat']['지급']) else None
                    form = d['flat'].get('지급 형태', [None] * (k + 1))[k] if k < len(d['flat'].get('지급 형태', [])) else None
                if pay is None and form is None:
                    rec['notShown'] += 1
                else:
                    rec['checked'] += 1
                for where, v in (('상세 지급', pay), ('상세 지급 형태', form), ('모달 지급', pv)):
                    if v is not None and v != want:
                        rec['bad'].append({'sid': sid, 'org': nm, 'where': where, 'shown': v, 'want': want})
            pg.evaluate("() => App.select(null, { animate: false })"); pg.wait_for_timeout(200)
        out[bid] = rec
        print(sz, bid, {k: (len(v) if k == 'bad' else v) for k, v in rec.items()}, flush=True)
    ctx.close()
    return out


def run_grid(br, sz, base, errs):
    ctx, pg = open_page(br, sz, base, errs)
    if not pg.evaluate("() => { const b = document.getElementById('cv-btn-tbl'); return !!(b && b.offsetWidth); }"):
        ctx.close(); return None
    pg.evaluate("() => document.getElementById('cv-btn-tbl').click()"); pg.wait_for_timeout(1500)
    pg.evaluate("() => document.querySelectorAll('#dm-body details.cvj-zero-det').forEach(d => { d.open = true; })"); pg.wait_for_timeout(200)
    r = pg.evaluate(GRID); ctx.close()
    if r is None: return None
    rows = r['rows']
    return {'wide': r['wide'], 'rows': len(rows), 'maxDy': max(x['maxDy'] for x in rows), 'nearOther': sum(x['nearOther'] for x in rows),
            'outCol': sum(x['outCol'] for x in rows), 'ovl': sum(x['ovl'] for x in rows), 'perRow': rows}


def run_print(br, sz, base, errs):
    ctx, pg = open_page(br, sz, base, errs)
    pg.evaluate("() => { window.print = () => { window.__printed = (window.__printed || 0) + 1; }; }")
    pg.evaluate("() => document.getElementById('cv-btn-tbl').click()"); pg.wait_for_timeout(1200)
    pg.emulate_media(media='print'); pg.set_viewport_size({'width': PAPER, 'height': 1123})
    pg.evaluate("() => document.querySelector('[data-print=\"cover-journey\"]').click()"); pg.wait_for_timeout(800)
    r = pg.evaluate(PRINT); r['printed'] = pg.evaluate("() => window.__printed || 0")
    ctx.close(); return r


TABS = ('brief', 'market', 'gate', 'cover', 'insight', 'graph')
SHA = lambda b: hashlib.sha256(b).hexdigest()[:16]


def run_snap(br, sz, base, errs):
    pngdir = Path(OUT).with_suffix(''); pngdir.mkdir(parents=True, exist_ok=True)
    ctx, pg = open_page(br, sz, base, errs)
    out = {}
    def rec(key, png, text):
        (pngdir / f'{sz}_{base}_{key}.png').write_bytes(png)
        out[key] = {'png': SHA(png), 'text': SHA(text.encode('utf-8'))}
    for tab in TABS:
        pg.evaluate("t => App.set({ tab: t, motion: 'off' })", tab); pg.wait_for_timeout(1500 if tab == 'graph' else 900)
        rec(tab, pg.screenshot(), pg.evaluate("() => document.body.innerText"))
    pg.evaluate("() => App.set({ tab: 'cover', motion: 'off' })"); pg.wait_for_timeout(900)
    pg.evaluate("() => { window.print = () => {}; }")
    if pg.evaluate("() => { const b = document.getElementById('cv-btn-tbl'); return !!(b && b.offsetWidth); }"):
        pg.evaluate("() => document.getElementById('cv-btn-tbl').click()"); pg.wait_for_timeout(1500)
        rec('modal', pg.screenshot(), pg.evaluate("() => document.getElementById('dm-body').innerText"))
        rec('modal_grid', pg.locator('#dm-body .cvj-w').screenshot(), pg.evaluate("() => document.querySelector('#dm-body .cvj-w').innerText"))
        pg.emulate_media(media='print'); pg.set_viewport_size({'width': 794, 'height': 1123})
        pg.evaluate("() => document.querySelector('[data-print=\"cover-journey\"]').click()"); pg.wait_for_timeout(800)
        rec('print_journey', pg.screenshot(full_page=True), pg.evaluate("() => document.getElementById('print-root').innerText"))
    ctx.close()
    return out


res = {'html': HTML, 'mode': MODE, 'res': {}}
errs = []
with sync_playwright() as p:
    br = p.chromium.launch()
    for sz in SIZES:
        if MODE == 'form':
            res['res'][sz] = run_form(br, sz, bases, errs); continue
        for b in bases:
            fn = {'stage': run_stage, 'grid': run_grid, 'print': run_print, 'snap': run_snap}[MODE]
            r = fn(br, sz, b, errs); res['res'][f'{sz}|{b}'] = r
            if MODE == 'stage':
                f = r['first']
                print(sz, b, 'first rows', f['rows'], 'stripH', f['stripH'], 'zcScroll', f['zcScroll'], 'headCut', f['heads']['cut'], '/', f['heads']['n'],
                      'barCut', f['bars']['cut'], '/', f['bars']['n'], 'maxPx', max(f['heads']['maxPx'], f['bars']['maxPx']), '| all', r['total'], flush=True)
            elif MODE == 'grid':
                print(sz, b, None if r is None else {k: v for k, v in r.items() if k != 'perRow'}, flush=True)
            else:
                print(sz, b, r, flush=True)
    br.close()
res['errs'] = errs
Path(OUT).write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding='utf-8')
print('pageerror', len(errs), '->', OUT)
```

실행 예(`<임시 폴더>`는 스크립트를 저장한 곳). `stage`는 빌드 하나에 3분 정도 걸립니다.

```bash
# 1번
python <임시 폴더>/check51.py stage out/console4_wide_before.html out/c51_stage_wide_before.json
python <임시 폴더>/check51.py stage out/console4_wide.html out/c51_stage_wide_after.json
python <임시 폴더>/check51.py stage site/proto/console4.html out/c51_stage_base_after.json
# 2번
python <임시 폴더>/check51.py form out/console4_wide.html out/c51_form_wide.json
python <임시 폴더>/check51.py form site/proto/console4.html out/c51_form_base.json
# 3번
python <임시 폴더>/check51.py grid out/console4_wide.html out/c51_grid_wide.json
python <임시 폴더>/check51.py grid site/proto/console4.html out/c51_grid_base.json
# 4번(용지 폭 794px 와 688px)
python <임시 폴더>/check51.py print out/console4_wide.html out/c51_print_wide.json
python <임시 폴더>/check51.py print out/console4_wide.html out/c51_print_wide688.json --paper 688
# 기본 범위가 바뀌지 않았는지(다른 항목 0)
python <임시 폴더>/check51.py snap out/base_before.html out/c51_snap_base_before.json
python <임시 폴더>/check51.py snap site/proto/console4.html out/c51_snap_base_after.json
python <임시 폴더>/check51.py cmp out/c51_snap_base_before.json out/c51_snap_base_after.json
# 넓힌 범위에서 네 건 말고는 바뀌지 않았는지(탭 6개 첫 화면 다른 항목 0. modal, modal_grid, print_journey 는 달라져도 됨)
python <임시 폴더>/check51.py snap out/console4_wide_before.html out/c51_snap_wide_before.json 1920x1080,1600x900
python <임시 폴더>/check51.py snap out/console4_wide.html out/c51_snap_wide_after.json 1920x1080,1600x900
python <임시 폴더>/check51.py cmp out/c51_snap_wide_before.json out/c51_snap_wide_after.json
```

고치기 전 출력(Claude 쪽 서버, 넓힌(PR 22) 빌드. 2절 측정값 표의 원자료):

```
# stage, 1366x768 과 1280x600 의 기본 기준 종형
1366x768 default first rows 2 stripH 136 zcScroll 18 headCut 3 / 3 barCut 1 / 56 maxPx 11 | all {'zcScroll': 18, 'headCut': 45, 'barCut': 2, 'maxPx': 11}
1280x600 default first rows 2 stripH 136 zcScroll 66 headCut 3 / 3 barCut 53 / 56 maxPx 50 | all {'zcScroll': 66, 'headCut': 46, 'barCut': 543, 'maxPx': 50}
# form, 기본 기준 종형
1920x1080 EPOST_P500130_099c2b {'sids': 8, 'cells': 10, 'checked': 10, 'notShown': 0, 'bad': 1}
# grid, 1366x768 기본 기준 종형
1366x768 default {'wide': True, 'rows': 15, 'maxDy': 12.3, 'nearOther': 15, 'outCol': 0, 'ovl': 0}
# print, 기본 기준 종형(794px)
1366x768 default {'cols': 12, 'colW': [110, 58, 58, 58, 58, 58, 58, 58, 58, 58, 58, 58], 'outCell': 2, 'ovl': 1, 'offPage': 1, 'headCut': 1, ...}
```

### 5-3. 요청 49의 `check49.py`

요약 바 기준(`strip`), 상세 영역 페이지(`pages`), 그리드 열 수와 표 복사(`journey`), 탭 6개의 가로 오버플로와 잘린 패널(`view`)은 요청 49 6-3절의 `check49.py`로 확인합니다. 실행 명령은 요청 49 6-2절 3번과 같고, 넓힌 범위의 330행 종형은 `--base EPOST_P400083_33bf47`로 9가지 조건 모두 측정합니다.

### 5-4. 확인 명령

1. `python proto_src/console4/gen_cover.py --assemble`, `python proto_src/console4/build.py`. 다시 빌드해도 `git status`가 깨끗해야 합니다.
2. 5-2의 `check51.py` 모드 다섯(`stage`, `form`, `grid`, `print`, `snap`과 `cmp`)과 5-3의 `check49.py`: 2절 번호별 끝내는 기준.
3. `python proto_src/console4/terms_check.py --built`: 0건.
4. `python proto_src/console4/graph_check.py --out out/gc.json`(기본 빌드. `--out`을 빼면 저장소 안 기본 경로에 씁니다): 실패 항목이 고치기 전과 같습니다. 관계 그래프가 바뀌지 않았는지 보는 것입니다.
5. `python proto_src/console4/shoot.py <폴더>`: 기본 해상도 다섯(1920x1080, 1600x900, 1280x800, 1180x820, 380x780)에서 콘솔 오류 0, 외부 요청 0, 가로 오버플로 0px, 잘린 패널 0. 9가지 조건의 가로 오버플로와 잘린 패널은 `check49.py`의 `view`로 확인합니다(5-3).
6. `python -m pytest -q`: 실패 0. 통과 수를 기록에 적습니다.

## 6. 기록과 PR 글

- `docs/antigravity_log.md` 맨 아래에 "2026-12-0X 요청 51: 넓힌 범위에서 남은 것 넷" 절을 더합니다. 이전 절은 지우지 않습니다.
  - 번호마다 고친 방법, 고친 파일, 이 문서와 다르게 한 것과 이유.
  - 번호마다 고치기 전과 후의 측정값 표(넓힌 범위 빌드와 기본 빌드, 두 기준 종형). 1번은 조건별 요약 바 행 수와 높이, `zcScroll`, 첫 상태와 구간 클릭 상태의 잘린 대분류 이름, 잘린 막대와 막대 이름, `maxPx`, 그리고 `check49.py`의 `strip`, `pages`. 2번은 기준 종형별 셀 수와 불일치 수. 3번은 조건별 `maxDy`, `nearOther`, `outCol`, `ovl`. 4번은 794px과 688px의 열 수와 열 폭, `outCell`, `ovl`, `offPage`, `headCut`.
  - `snap`과 `cmp` 결과(기본 범위의 다른 항목 수, 넓힌 범위 탭 6개의 다른 항목 수).
  - 5-4의 확인 결과(빌드, 용어 검사, `graph_check.py`의 상태 수와 실패 항목, `shoot.py`, 테스트 통과 수).
- PR 글에는 위 요약과 번호별 앞뒤 측정값 표, 넓힌 범위 빌드의 캡처(담보 비교 탭 1366x768과 1280x600의 첫 상태, 상세 표 모달 그리드 1366x768, 그리드 인쇄 794px), 4번의 "제안"(선택한 인쇄 방법과 이유, 검토한 다른 방법), "문구 요청"(있으면)을 적습니다.
