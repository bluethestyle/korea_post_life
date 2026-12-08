# 요청 56. 종형 구성 보기의 주급부 먼저 버튼이 일부 종형에서 반응하지 않음 (Antigravity 개발 에이전트용)

**한 줄 요약**: PR 23(요청 48과 보완 요청 53, 브랜치 `antigravity/graph-layout-calc`)이 머지된 뒤, 관계 그래프 종형 구성 보기의 "주급부 먼저" 버튼(`data-gr-vf="main"`)이 표준담보마다 대표 급부를 1개만 표시하는 종형(`kLim`이 1인 종형, 8개사 95개 종형 가운데 22개)에서 반응하지 않습니다. 버튼은 눌린 상태가 되지만 표시되는 급부가 켜기 전과 같습니다. PR 23 전 코드에서는 켜면 주급부 후보가 있는 표준담보가 모두 주급부로 대표됐습니다. 새 브랜치에서 이것을 고칩니다.

- PR 23은 요청 53의 머지 조건을 모두 통과해 `main`에 머지했습니다(`bd2548b`). 이 문서는 그 재검수에서 나온 후속입니다. 요청 53의 끝내는 기준은 버튼을 끈 상태만 정했으므로 이 현상은 PR 23의 머지를 막지 않았습니다.
- 측정은 Claude 쪽 서버에서 Playwright(Chromium)로 했습니다. 측정 스크립트 `check56.py`의 전문은 5-2절에 있습니다.
- 코드 행 번호는 PR 23 머지 뒤의 `origin/main` 기준입니다. 전체 화면 모드(요청 52)가 먼저 머지되면 `tab6.js`의 행이 옮겨지므로 행 번호는 참고로만 쓰고 함수 이름과 코드 문구로 찾습니다.
- 이 문서는 요청 52와 같은 파일(`tab6.js`)을 고치므로 요청 52의 PR이 머지된 뒤에 시작합니다. 요청 55는 관계 그래프 파일을 고치지 않으므로 순서에 관계없습니다. 빌드 산출물과 기록 파일만 겹치므로, 나중에 머지되는 쪽이 `git merge origin/main` 뒤 다시 빌드합니다.

## 사람이 할 일

전체 화면 모드(요청 52)의 PR이 머지된 뒤 Antigravity에 이 지시를 넣습니다.

> `git fetch origin` 뒤 `git switch -c antigravity/graph-variant-mainfirst origin/main` 으로 브랜치를 만들고 `docs/gemini_requests/56_시안4_관계그래프_종형구성_주급부먼저_버튼_Antigravity.md` 를 읽어 0절의 시작 조건을 확인한 다음 2절을 고치고 `main` 으로 가는 PR 을 연다. 한도가 다하면 거기까지 푸시하고 기록한다.

---

## 0. 출발 브랜치와 넘기는 방법

1. `git fetch origin` 뒤 `origin/main`에서 브랜치 `antigravity/graph-variant-mainfirst`를 만듭니다.
2. 시작 조건: 전체 화면 모드(요청 52)의 PR이 머지돼 있어야 합니다. `git grep -c data-gr-full origin/main -- proto_src/console4/tab6.js`로 `origin/main`의 `tab6.js`에 `data-gr-full`이 있는지 확인합니다. 없으면 시작하지 않고 기록에만 적습니다.
3. `main`에 직접 푸시하지 않습니다. 끝나면 `main`으로 가는 PR을 엽니다.
4. 작업 중에 `origin/main`이 바뀌면 리베이스가 아니라 머지로 받습니다. `docs/antigravity_log.md`가 충돌하면 두 절을 모두 남기고, `site/proto/console4.html`은 손으로 합치지 않고 `python proto_src/console4/build.py`로 다시 빌드합니다.
5. 아무것도 고치기 전에 5-1절의 빌드를 만들고 5-3절의 명령으로 고치기 전 값을 측정해 기록에 적습니다. 5-4절의 "지금 값"은 Claude 쪽 서버에서 측정한 참고값입니다.
6. 한도가 다하면 그때까지 고친 것을 커밋해 푸시하고, PR 글과 `docs/antigravity_log.md`에 어디까지 했는지 적습니다.

## 1. 배경

- 종형 구성 보기는 특약과 급부가 많은 종형을 열면 표준담보마다 표시할 대표 급부 수(`kLim`)를 줄여서 그립니다. `kLim`은 SVG `#gr-vt-svg`의 `data-gr-k-lim`에 기록되고, 빈 값이면 표시 제한이 없습니다. 8개사 빌드 95개 종형의 버튼을 끈 상태의 `kLim`은 빈 값 69개, 1이 22개, 2가 2개, 10이 2개입니다(PR 23 보완 뒤 빌드, `check56.py --all`).
- "주급부 먼저" 버튼은 대표 급부를 고를 때 급부역할이 주급부인 급부를 먼저 고르게 하는 버튼입니다. PR 23 전 코드에서는 `kLim`이 1인 종형에서 버튼을 켜면, 주급부 후보가 있는 표준담보가 모두 주급부로 대표됐습니다.
- PR 23의 보완(요청 53 1번, 커밋 `6a55682`)은 `kLim`이 1일 때 대표 급부를 고르는 방법을 바꿨습니다. 특약 집합 덮기(표준담보를 가장 많이 덮는 특약부터 고르기)로 특약 수를 줄이고, 특약과 급부의 각도를 연결된 표준담보 각도의 평균으로 다시 정해 교차를 줄였습니다(한화생명 간편가입형(1년) 1920x1080에서 교차 336에서 31). 이 선택이 급부역할을 보지 않아, 버튼을 켜도 대표 급부가 바뀌지 않습니다.
- 표시 제한이 없는 종형(`kLim` 빈 값)은 급부를 모두 표시하므로 버튼을 켜도 표시되는 급부가 같고, 이번 현상과 관계없습니다. `kLim`이 2와 10인 종형 4개는 켠 상태에서 주급부로 대표되지 않은 표준담보가 0입니다.
- 측정에 쓴 빌드는 둘입니다. 둘 다 8개사, 2026-12-07 07:03 주간 마감 자료입니다.

  | 이름 | 코드 |
  | --- | --- |
  | main8 | PR 23 머지 전 `main`(`a98f74c`) |
  | pr8 | PR 23 보완 뒤 브랜치(헤드 `f61cc23`). PR 23 머지 뒤 `main`의 관계 그래프 코드와 같습니다 |

## 2. 고칠 것

모든 기준에 공통으로 지킬 것:

- 사용자가 정한 디자인은 바꾸지 않습니다. 글자 크기를 줄이지 않고, 새 색과 새 문구를 추가하지 않습니다.
- 표시를 줄여서 맞추지 않습니다(표시하는 급부 수와 표준담보 수를 줄이지 않습니다). 점검 도구(`graph_check.py`)의 검사 기준과 상한을 느슨하게 하지 않습니다.
- 구현 방법은 정하지 않습니다. 끝내는 기준을 지키는 방법이면 됩니다. 선택한 방법과 이유를 기록에 적습니다.

### 1번. 표준담보마다 대표 급부를 1개만 표시하는 종형에서 "주급부 먼저" 버튼이 반응하지 않음

- **현상**: 8개사 빌드의 관계 그래프 탭에서 보기 방식을 종형 구성(`[data-gr-preset="variant"]`)으로 바꾸고 `kLim`이 1인 종형(예: `KBLIFE_331000106_2c721d`, `HANWHALIFE_2597_3c2dbb`)을 연 뒤 "주급부 먼저" 버튼을 클릭하면, 버튼의 `aria-pressed`는 `true`가 되지만 표시되는 급부, 특약, 교차 수가 켜기 전과 같습니다. 주급부 후보가 있는데 주급부가 아닌 급부로 대표된 표준담보가 그대로 남습니다. 22개 종형 모두 같습니다.
- **재현**: 8개사 빌드를 1920x1080으로 열고 관계 그래프 탭에서 `App.set({ motion: 'off' })`, `document.querySelector('[data-gr-preset="variant"]').click()`. 종형을 열고(`check56.py`의 `open_node`) `#gr-vt-svg`의 `data-gr-k-lim`이 `1`인지 확인한 뒤 `document.querySelector('[data-gr-vf="main"]').click()`. 켜기 전후의 표시 급부 노드(`#gr-vt-svg .gr-l-nodes > .gr-v[data-gr-kind="급부"]`)의 `data-gr-id` 목록이 같습니다. `check56.py`로 측정합니다.
- **측정값**(1920x1080, `check56.py`. 값은 "화면에 표시된 주급부 수 / 주급부 후보가 있는데 주급부가 아닌 급부로 대표된 표준담보 수(`notMain`)"):

  | 종형 | 표시 급부와 표준담보 | main8 끔 | main8 켬 | pr8 끔 | pr8 켬 |
  | --- | --- | --- | --- | --- | --- |
  | `KBLIFE_331000106_2c721d` | 51 | 32/4 | 36/0 | 32/4 | 32/4 |
  | `HANWHALIFE_2597_3c2dbb` | 95 | 79/7 | 86/0 | 79/7 | 79/7 |

  - 22개 종형 전체의 값은 5-4절에 있습니다. main8은 22개 모두 켠 상태의 `notMain`이 0이고, pr8은 22개 모두 켠 상태의 `notMain`이 끈 상태와 같고 1 이상입니다(4~12).
  - 두 빌드 모두 켜고 끄는 사이에 표시 급부 수와 표준담보 수는 같습니다(main8은 켜면 대표 급부가 바뀌어 표시 특약이 0~5개 늘어납니다). 다시 끄면 처음 끈 상태와 같습니다(`off2_same` 참).
- **위치**(PR 23 머지 뒤 `origin/main`의 `tab6.js`. 요청 52 머지 뒤에는 행이 옮겨집니다):
  - 7731행 `function vtLayout(g, vi, W, H)`가 종형 구성 보기의 배치를 계산합니다. 7733행의 캐시 키에 `vf.main`이 들어 있어 버튼을 켜면 다시 계산은 됩니다.
  - 7777행부터 `const ordered = bens.slice().sort(...)`. 7781행 `if (vf.main && ma !== mb) return ma - mb;`로 주급부를 앞에 둡니다. 이 순서로 `perStd`(표준담보별 후보 급부 목록)를 만들고, 7790~7796행 반복문에서 `kLim`을 1까지 줄입니다.
  - 7797~7838행 `if (kLim <= 1 && perStd.size > 0) {` 블록(보완 커밋 `6a55682`가 넣은 대표 급부 선택). 특약마다 후보의 첫 급부를 `byR`에 담고, 표준담보를 가장 많이 덮는 특약을 차례로 골라(`rCovers`, `score`) `chosenBen`에 그 특약의 급부를 대표로 넣습니다. 특약 단위로만 고르고 급부역할(주급부)을 보지 않으므로, `vf.main`의 정렬은 같은 특약 안에서 어느 급부를 첫 급부로 둘지에만 쓰입니다. 그 뒤의 각도 재배정(`for (let pass = 0; pass < 3; pass++)`, 8033행 `if (kLim != null && kLim <= 1) {`)도 이 선택을 그대로 씁니다.
  - 7725행 `function benRole(g, ri, bi)`가 급부역할을 돌려줍니다. 9485행 `else if (k === 'main') vf.main = !vf.main;`이 버튼 처리입니다.
  - 참고: PR 23 전 코드(`a98f74c`의 `tab6.js` 7256행)는 `vf.main`이면 후보를 주급부 우선으로 정렬한 뒤 표준담보마다 첫 후보를 대표로 골랐습니다.
- **요구**:
  1. `kLim`이 1인 종형에서도 "주급부 먼저"를 켜면, 주급부 후보가 있는 표준담보가 모두 주급부로 대표되게 합니다(켠 상태의 `notMain` 0. PR 23 전 코드와 같은 결과). 방법은 자유입니다. 예: 버튼을 켠 상태에서는 표준담보마다 후보를 주급부로 먼저 좁힌 뒤 특약 집합 덮기를 한다, 특약을 고를 때 주급부로 덮는 표준담보 수를 먼저 비교한다.
  2. 버튼을 끈 상태는 지금과 같아야 합니다(표시 급부, 특약, 교차, 배치). 끈 상태를 함께 바꾸는 방법이 더 낫다고 보면 코드에 넣지 말고 PR 글의 "제안"에 전후 수치를 적습니다.
  3. 요청 53의 종형 구성 보기 기준을 켠 상태에서도 지킵니다: 표준담보마다 대표 급부가 1개 이상(급부와 연결되지 않은 표준담보 0), 노드 겹침 0, 이름표 겹침 0, `badge_ok` 참.
  4. 켠 상태의 교차는 정렬과 배치로 줄입니다. 한화생명 간편가입형(1년)(`HANWHALIFE_2597_3c2dbb`)의 켠 상태 교차는 PR 23 전 값(1920x1080은 336, 1366x768은 367) 이하여야 하고, 80을 넘으면 검사 상한과 검사 코드를 바꾸지 말고 측정값(교차 수, 표시 특약 수, 표시 급부 수)과 이유를 PR 글에 적습니다. 참고로 main8의 켠 상태 교차는 308(1920x1080)과 342(1366x768)입니다.
  5. 다른 21개 종형의 켠 상태 교차도 기록에 적습니다. main8의 켠 상태 값(5-4절)보다 많은 종형이 있으면 PR 글에 그 종형과 값을 적습니다(머지 조건은 아닙니다).
- **끝내는 기준**:
  1. 8개사 빌드 1920x1080의 `check56.py`(인자 없이 실행해 `kLim`이 1인 종형 전부): 측정한 모든 종형에서 켠 상태의 `pressed`가 `true`, `notMain` 0, `std_no_ben` 0, `node_overlap` 0, `label_overlap` 0, `badge_ok` 참, `off2_same` 참. 출력 끝의 요약 행이 "켠 상태 notMain 남음 0"입니다. `kLim`이 1인 종형 수는 고치기 전과 같아야 합니다(지금 22).
  2. 끈 상태는 고치기 전과 같습니다: `check56.py --cmp <고치기 전 결과> <고친 뒤 결과>`의 마지막 행이 "끈 상태가 다른 종형 0"입니다.
  3. `HANWHALIFE_2597_3c2dbb`를 1920x1080과 1366x768에서 측정한 `check56.py --vids HANWHALIFE_2597_3c2dbb --sizes 1920x1080,1366x768`: 끈 상태의 교차가 지금 값(31, 79) 이하, 켠 상태의 교차가 336, 367 이하, 두 상태 모두 이름표 겹침 0과 노드 겹침 0.
  4. 요청 53의 `check53.py variant`(8개사 빌드, 1920x1080과 1366x768, `HANWHALIFE_2597_3c2dbb`와 기본 기준 종형): 지금 값을 유지합니다(급부와 연결되지 않은 표준담보 0, 노드 겹침 0, 이름표 겹침 0, `badge_ok` 참, 교차 31과 79 이하, 기본 기준 종형 교차 0).
  5. `python proto_src/console4/graph_check.py --html site/proto/console4.html --out out/gc56.json`(8개사 빌드): 실패 0. 용어 검사(`terms_check.py --built`) 0건, `python -m pytest -q` 실패 0, 다시 빌드한 뒤 `git status`가 깨끗합니다.
  6. 글자 크기를 줄이지 않고 새 색과 새 문구를 추가하지 않습니다(`git diff origin/main -- proto_src/console4/tab6.js`의 추가 행에 글자 크기를 줄이는 값, 새 색 값, 새 문구 키가 없어야 합니다).

## 3. 알림 (고치지 않아도 됩니다)

PR 23 재검수에서 나온 것 가운데 머지를 막지 않고 이 문서에서도 고치라고 하지 않는 것입니다. 고치지 않아도 되고, 원인이나 의견이 있으면 PR 글의 "알림에 대한 의견"에 적습니다. 코드에 넣으려면 먼저 PR 글에 제안으로 적습니다(사용자와 정합니다).

1. **3개사 테스트 빌드의 40px 초과 회사 이름표**: 요청 53 4번에서 회사 이름표를 두 행으로 우선 표시하면서, 자기 노드에서 40px 넘게 떨어진 회사 이름표가 생겼습니다(`check48.py labels`, 기준 종형 둘, 조건마다 32상태). 40px 초과 이름표 수와 거리 최대는 1600x900 1개 88.9px, 1366x650 1개 42.5px, 1280x600 3개 51.6px, 1280x800 3개 77.3px입니다. 보완 전 PR은 모두 0개에 최대 30px 이하였고, PR 23 전 main 코드 3개사 빌드는 1~4개에 최대 41.0px이며 화면 안 누락이 조건별 0~19상태였습니다. 배포 화면(8개사)에는 해당하지 않습니다.
2. **8개사 40px 초과 이름표 1개 증가**: 8개사 빌드 1366x768과 1366x650에서 40px 초과 이름표가 보완 전 2개에서 3개로 늘었습니다(요청 48의 `check48.py labels`, 조건마다 160상태).
3. **넓힌 범위 빌드의 결정성 검사 2건**: 넓힌 범위 빌드의 점검 도구 전체 실행(2,054상태)에서 결정성 검사 2건이 실패했습니다. 다시 불러온 뒤 좌표 차이가 1366x650에서 최대 0.94px, 터치 380x800에서 0.5px입니다. Claude 쪽 서버가 측정 30여 개를 동시에 실행하던 중의 값이라 Claude가 다시 실행해 확인할 예정입니다. 요청 53 기록에는 이 2건이 없습니다(같은 실행의 다른 실패인 종형 구성 보기 교차 상한 1건은 기록에 있습니다).
4. **요청 53 기록의 고치기 전과 고친 뒤 캡처가 같은 파일**: `docs/antigravity_log.md`의 요청 53 절 캡처 목록에서 "고치기 전" 캡처와 "고친 뒤" 캡처가 크기와 sha256까지 같은 비교 건이 둘 있습니다(`var_pr23_before8_1920.png`과 `var_br8_1920.png`, `var_wide_before_1920.png`과 `var_wide_after_1920.png`). 같은 화면을 두 번 찍은 것으로 보이며 코드와 측정값에는 영향이 없습니다. 이번 기록의 캡처는 고치기 전과 후가 실제로 다른 빌드에서 찍혔는지 확인하고 적습니다.

## 4. 고치지 않을 것, 수정할 수 있는 파일과 금지 파일

- **고치지 않을 것**: 버튼을 끈 상태의 종형 구성 보기, 담보별 연결 보기와 시장 동향 보기, 전체 화면 모드(요청 52), 관계 그래프 밖의 탭, 비교 결과와 그 색, 3절의 알림 항목.
- **수정 가능**: `proto_src/console4/tab6.js`, 빌드 산출물 `site/proto/console4.html`(`python proto_src/console4/build.py`로만), 기록 `docs/antigravity_log.md`.
- **수정 금지**: `core.js`, `tab1.js`~`tab5.js`, `tab4.src.js`, `tab4.css`, `tab5.css`, `tab6.css`, `style.css`, 점검 도구(`graph_check.py`, `shoot.py`, `terms_check.py`), 화면 자료(`proto_src/console4/*.json`), `src/`, `scripts/`, `tests/`, `data/`, `docs/`(기록 파일 제외), `site/`의 다른 파일, `src/postlife/config.py`의 화면 범위 설정. 측정 스크립트는 저장소 밖(`out/`)에 두고 결과만 기록합니다.

## 5. 확인 방법

### 5-1. 테스트 빌드

```bash
python proto_src/console4/build.py          # 8개사 배포 화면 site/proto/console4.html
cp site/proto/console4.html out/c56_before.html   # 아무것도 고치기 전에 한 번만. 고치기 전 비교용
```

- 고친 뒤 빌드는 `site/proto/console4.html` 그대로 씁니다. `out/`의 파일은 커밋하지 않습니다.
- PR 23 전 코드의 값(main8)이 필요하면 5-4절의 참고값을 씁니다. 직접 만들려면 `git worktree add out/pre23 a98f74c` 뒤 그 폴더에서 `python proto_src/console4/build.py`를 실행해 `out/pre23/site/proto/console4.html`을 씁니다(필수는 아닙니다. 끝나면 `git worktree remove out/pre23`).

### 5-2. 측정 스크립트 `check56.py`

아래 전문을 `out/check56.py`로 저장하고 저장소 루트에서 실행합니다. `proto_src/console4/graph_check.py`의 `wait_tensor`, `wait_alt`, `open_node`, `ALT_JS`, `VT_EXPECT_JS`, `alt_layout`, `vt_check`를 가져다 씁니다. 교차 수, 노드 겹침, 이름표 겹침, 급부와 연결되지 않은 표준담보의 정의는 요청 53의 `check53.py variant`와 같습니다.

```python
"""요청 56 측정. 저장소 밖 임시 폴더에 두고 저장소 루트에서 PYTHONPATH=src 로 실행한다(스크립트와 출력은 커밋하지 않는다).
Playwright(Chromium)가 필요하고, 외부 요청 없이 로컬 HTML만 file:// 로 연다.
graph_check.py 의 wait_tensor, wait_alt, open_node, ALT_JS, VT_EXPECT_JS, alt_layout, vt_check 만 쓴다.

쓰기: python check56.py <HTML> <결과 JSON> [--vids 종형ID,...] [--sizes 1920x1080,...] [--all]
  --vids 를 주지 않으면 화면 자료의 종형 전부를 차례로 열고, 꺼진 상태의 kLim(#gr-vt-svg 의 data-gr-k-lim)이 1인
  종형만 측정한다. --all 을 붙이면 kLim 에 관계없이 종형 전부를 측정한다.
  --vids 를 주면 kLim 에 관계없이 그 종형을 측정한다. --sizes 의 기본은 1920x1080.
  해상도 끝에 t 를 붙이면 터치 조건(has_touch, is_mobile).

종형 구성 보기에서 종형마다 "주급부 먼저" 버튼(data-gr-vf="main")을 끈 상태(off), 켠 상태(on), 다시 끈 상태(off2)를 측정한다.
  kLim        : #gr-vt-svg 의 data-gr-k-lim. 빈 값이면 표시 제한 없음
  pressed     : 버튼의 aria-pressed
  riders      : 화면에 표시된 특약 노드 수
  shownBens   : 화면에 표시된 급부 노드 수
  shownMain   : 그 가운데 급부역할이 주급부인 급부 수
  stds        : 화면에 표시된 표준담보 노드 수
  notMain     : 주급부 후보(그 종형의 특약에 포함된 주급부 가운데 그 표준담보에 매핑된 것)가 있는데
                표시된 대표 급부 가운데 주급부가 없는 표준담보 수. 켠 상태에서 0 이어야 한다
  changed     : 켠 상태의 표시 급부 집합이 끈 상태와 다른가
  crossings, node_overlap, label_overlap : graph_check.py 의 alt_layout 값
  std_no_ben  : 표시된 표준담보 가운데 표시된 급부와 잇는 엣지가 하나도 없는 것의 수(check53.py variant 와 같은 정의)
  badge_sum, badge_ok : graph_check.py 의 vt_check 값
  off2_same   : 다시 끈 상태의 표시 급부 집합이 처음 끈 상태와 같은가
  idsHash     : 표시 급부 ID 목록(정렬)의 sha1 앞 12자리. 빌드 사이에 표시 급부가 같은지 비교할 때 쓴다
출력 끝의 요약: 측정한 종형 수, kLim 이 1인 종형 수, 켠 상태에서 notMain 이 남은 종형 수, 켰는데 표시 급부가 그대로인 종형 수.

비교: python check56.py --cmp <고치기 전 결과 JSON> <고친 뒤 결과 JSON>
  두 결과에 모두 있는 종형의 끈 상태(off)에서 idsHash, riders, shownBens, shownMain, stds, notMain, crossings 가
  다른 종형을 출력한다. 마지막 행 "끈 상태가 다른 종형 0" 이면 끈 상태가 고치기 전과 같다.
"""
import asyncio, hashlib, json, sys, time
from pathlib import Path

sys.path.insert(0, str(Path('proto_src/console4').resolve()))
import graph_check as gc  # noqa: E402
from playwright.async_api import async_playwright  # noqa: E402

VIDS_JS = """() => { const raw = JSON.parse(document.getElementById('graph-data').textContent);
  const NK = Object.fromEntries(raw.kinds.map((n, i) => [n, i]));
  return raw.nodes.filter(n => n[1] === NK['종형']).map(n => n[0]); }"""

# 주급부 후보와 표시 상태. 급부역할은 특약 -> 급부 '포함' 엣지의 속성에 있다
ROLE_JS = r"""(vid) => {
  const raw = JSON.parse(document.getElementById('graph-data').textContent);
  const NK = Object.fromEntries(raw.kinds.map((n, i) => [n, i])), EK = Object.fromEntries(raw.ekinds.map((n, i) => [n, i]));
  const ki = raw.keys.indexOf('급부역할');
  const E = raw.edges.concat(raw.edges2 || []);
  const idOf = i => raw.nodes[i][0];
  const vi = raw.nodes.findIndex(n => n[0] === vid);
  const riders = new Set(E.filter(e => e[2] === EK['포함'] && e[0] === vi && raw.nodes[e[1]][1] === NK['특약']).map(e => e[1]));
  const role = {};
  E.forEach(e => {
    if (e[2] === EK['포함'] && riders.has(e[0]) && raw.nodes[e[1]][1] === NK['급부']) {
      const p = e[3] || {}; const r = p[ki] ?? p['급부역할'] ?? '';
      if (r === '주급부') role[idOf(e[1])] = '주급부'; else if (!(idOf(e[1]) in role)) role[idOf(e[1])] = r;
    }
  });
  const benStd = {};
  E.forEach(e => {
    if (e[2] === EK['매핑'] && raw.nodes[e[0]][1] === NK['급부'] && idOf(e[0]) in role) (benStd[idOf(e[1])] = benStd[idOf(e[1])] || []).push(idOf(e[0]));
  });
  const svg = document.querySelector('#gr-vt-svg');
  const shown = [...svg.querySelectorAll('.gr-l-nodes > .gr-v[data-gr-kind="급부"]')].map(e => e.dataset.grId);
  const shownSet = new Set(shown);
  const stds = [...svg.querySelectorAll('.gr-l-nodes > .gr-v[data-gr-kind="표준담보"]')].map(e => e.dataset.grId);
  let notMain = 0;
  stds.forEach(s => {
    const c = benStd[s] || [];
    if (c.some(b => role[b] === '주급부') && !c.filter(b => shownSet.has(b)).some(b => role[b] === '주급부')) notMain++;
  });
  const btn = document.querySelector('[data-gr-vf="main"]');
  return { kLim: svg.dataset.grKLim, pressed: btn ? btn.getAttribute('aria-pressed') : null,
           shownBens: shown.length, shownMain: shown.filter(b => role[b] === '주급부').length, stds: stds.length, notMain,
           ids: shown.slice().sort() };
}"""


def layout_metrics(sc, exp):
    std = {n['id'] for n in sc['nodes'] if n['kind'] == '표준담보'}
    ben = {n['id'] for n in sc['nodes'] if n['kind'] == '급부'}
    to_ben = set()
    for e in sc['edges']:
        for a, b in ((e['s'], e['t']), (e['t'], e['s'])):
            if a in std and b in ben:
                to_ben.add(a)
    L, D = gc.alt_layout(sc), gc.vt_check(sc, exp)
    riders = sum(1 for n in sc['nodes'] if n['kind'] == '특약')
    return {'riders': riders, 'std_no_ben': len(std - to_ben), 'crossings': L['crossings'], 'node_overlap': L['node_overlap'],
            'label_overlap': L['label_overlap'], 'badge_sum': D['badge_sum'], 'badge_ok': D['badge_ok']}


async def state(pg, vid):
    r = await pg.evaluate(ROLE_JS, vid)
    sc = await pg.evaluate(gc.ALT_JS)
    r.update(layout_metrics(sc, await pg.evaluate(gc.VT_EXPECT_JS, vid)))
    return r


async def click_main(pg):
    await pg.evaluate("(s) => document.querySelector(s).click()", '[data-gr-vf="main"]')
    await pg.wait_for_timeout(300)
    await gc.wait_alt(pg, '#gr-vt-svg')


def brief(s):
    return (f"kLim {s['kLim']} pressed {s['pressed']} 특약 {s['riders']} 급부 {s['shownBens']} 주급부 {s['shownMain']} "
            f"표준담보 {s['stds']} notMain {s['notMain']} 교차 {s['crossings']} 노드겹침 {s['node_overlap']} "
            f"이름표겹침 {s['label_overlap']} std_no_ben {s['std_no_ben']} badge_ok {s['badge_ok']}")


async def run(html, sizes, vids, all_vids=False):
    url = Path(html).resolve().as_uri() + '#t=graph'
    res = {'html': html, 'res': {}, 'summary': {}}
    async with async_playwright() as p:
        br = await p.chromium.launch()
        for sz in sizes:
            touch = sz.endswith('t'); w, h = map(int, sz.rstrip('t').split('x'))
            ctx = await br.new_context(viewport={'width': w, 'height': h}, has_touch=touch, is_mobile=touch)
            pg = await ctx.new_page(); errs = []
            pg.on('pageerror', lambda e: errs.append(str(e)[:200]))
            await pg.goto(url, timeout=120000); await gc.wait_tensor(pg)
            await pg.evaluate("() => App.set({ motion: 'off' })")
            await pg.evaluate("(s) => document.querySelector(s).click()", '[data-gr-preset="variant"]')
            await gc.wait_alt(pg, '#gr-vt-svg')
            targets = vids or await pg.evaluate(VIDS_JS)
            kl1, measured, left, same = [], [], [], []
            for vid in targets:
                await gc.open_node(pg, vid); await gc.wait_alt(pg, '#gr-vt-svg')
                if await pg.evaluate("() => document.querySelector('[data-gr-vf=\"main\"]').getAttribute('aria-pressed')") == 'true':
                    await click_main(pg)  # 앞 종형에서 켜진 채 남았으면 끈다
                k = await pg.evaluate("() => document.querySelector('#gr-vt-svg').dataset.grKLim")
                if k == '1':
                    kl1.append(vid)
                if not vids and not all_vids and k != '1':
                    res['res'][f'{sz}|{vid}'] = {'kLim': k}
                    continue
                off = await state(pg, vid)
                await click_main(pg); on = await state(pg, vid)
                await click_main(pg); off2 = await state(pg, vid)
                row = {'off': off, 'on': on, 'off2': off2, 'changed': on['ids'] != off['ids'], 'off2_same': off2['ids'] == off['ids']}
                for s in (off, on, off2):
                    s['idsHash'] = hashlib.sha1(','.join(s.pop('ids')).encode()).hexdigest()[:12]
                res['res'][f'{sz}|{vid}'] = row
                measured.append(vid)
                if on['notMain'] > 0:
                    left.append(vid)
                if not row['changed']:
                    same.append(vid)
                print(sz, vid, '| 끔', brief(off), '| 켬', brief(on), '| 바뀜', row['changed'], '다시 끔 같음', row['off2_same'], flush=True)
            res['summary'][sz] = {'variants': len(targets), 'measured': len(measured), 'kLim1': len(kl1),
                                  'on_notMain_left': len(left), 'on_unchanged': len(same),
                                  'kLim1_ids': kl1, 'on_notMain_left_ids': left, 'on_unchanged_ids': same, 'pageerror': errs}
            print(sz, '종형', len(targets), '측정', len(measured), 'kLim 1', len(kl1), '켠 상태 notMain 남음', len(left),
                  '켜도 그대로', len(same), 'pageerror', len(errs), flush=True)
            await ctx.close()
        await br.close()
    return res


OFF_KEYS = ('idsHash', 'riders', 'shownBens', 'shownMain', 'stds', 'notMain', 'crossings')


def cmp(before, after):
    a = json.loads(Path(before).read_text(encoding='utf-8'))['res']
    b = json.loads(Path(after).read_text(encoding='utf-8'))['res']
    keys = [k for k in a if k in b and 'off' in a[k] and 'off' in b[k]]
    bad = 0
    for k in keys:
        d = {x: (a[k]['off'].get(x), b[k]['off'].get(x)) for x in OFF_KEYS if a[k]['off'].get(x) != b[k]['off'].get(x)}
        if d:
            bad += 1
            print(k, d)
    print('비교한 종형', len(keys), '끈 상태가 다른 종형', bad)


def main():
    args = sys.argv[1:]
    if args and args[0] == '--cmp':
        cmp(args[1], args[2])
        return
    opt = {'--vids': '', '--sizes': '1920x1080'}
    for k in list(opt):
        if k in args:
            i = args.index(k); opt[k] = args[i + 1]; del args[i:i + 2]
    all_vids = '--all' in args
    if all_vids:
        args.remove('--all')
    html, out = args[0], args[1]
    t0 = time.time()
    res = asyncio.run(run(html, opt['--sizes'].split(','), [v for v in opt['--vids'].split(',') if v], all_vids))
    res['seconds'] = round(time.time() - t0, 1)
    Path(out).write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding='utf-8')
    print('seconds', res['seconds'], '->', out)


if __name__ == '__main__':
    main()
```

### 5-3. 실행 예

```bash
export PYTHONPATH=src
# kLim 이 1인 종형 전부(1920x1080). Claude 쪽 서버에서 한 빌드에 약 4분 걸렸습니다
python out/check56.py out/c56_before.html out/c56_before.json
python out/check56.py site/proto/console4.html out/c56_after.json
# 끈 상태가 고치기 전과 같은지
python out/check56.py --cmp out/c56_before.json out/c56_after.json
# 한화생명 간편가입형(1년) 두 해상도
python out/check56.py site/proto/console4.html out/c56_hanwha.json --vids HANWHALIFE_2597_3c2dbb --sizes 1920x1080,1366x768
```

출력 한 행은 해상도, 종형, 끈 상태(끔)와 켠 상태(켬)의 값, 켜서 표시 급부가 바뀌었는지(바뀜), 다시 끈 상태가 처음과 같은지(다시 끔 같음)입니다. 해상도마다 마지막에 요약 행이 있습니다. 종형별 값은 결과 JSON의 `res`, 요약은 `summary`에 있습니다. `--all`을 붙이면 `kLim`에 관계없이 95개 종형 전부를 측정합니다(약 6분 30초).

### 5-4. 지금 값

Claude 쪽 서버에서 2026-12-08에 측정한 값입니다(1920x1080). 실행 시간은 main8 258초, pr8 248초이고(다른 측정 둘과 동시에 실행), 두 빌드 모두 페이지 오류(`pageerror`)는 0입니다. 두 빌드의 `kLim`이 1인 종형은 같은 22개입니다.

- 요약 행: main8은 "종형 95 측정 22 kLim 1 22 켠 상태 notMain 남음 0 켜도 그대로 0", pr8은 "종형 95 측정 22 kLim 1 22 켠 상태 notMain 남음 22 켜도 그대로 22"입니다.
- 22개 종형 모두 두 빌드, 두 상태에서 `std_no_ben` 0, `node_overlap` 0, `label_overlap` 0, `badge_ok` 참, `off2_same` 참이고, 켠 상태의 `pressed`는 `true`입니다. 표시 급부 수와 표준담보 수는 두 빌드와 두 상태에서 같습니다.
- 값의 표기: 주급부는 "화면에 표시된 주급부 수 / `notMain`", 특약과 교차는 "main8 끔/켬, pr8"입니다(pr8은 켜도 끈 상태와 같아 한 값만 적었습니다).

| 종형 | 표시 급부와 표준담보 | main8 끔 | main8 켬 | pr8 끔 | pr8 켬 | 특약(main8 끔/켬, pr8) | 교차(main8 끔/켬, pr8) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `HANWHALIFE_2597_3c2dbb` | 95 | 79/7 | 86/0 | 79/7 | 79/7 | 54/57, 45 | 336/308, 31 |
| `HANWHALIFE_2597_aeb54c` | 95 | 79/7 | 86/0 | 79/7 | 79/7 | 54/57, 45 | 336/308, 31 |
| `HANWHALIFE_2597_f279bf` | 95 | 79/7 | 86/0 | 79/7 | 79/7 | 54/57, 45 | 336/308, 31 |
| `HANWHALIFE_2597_20d049` | 95 | 76/8 | 84/0 | 73/11 | 73/11 | 54/57, 45 | 336/308, 31 |
| `HYUNDAI_131A_4be193` | 107 | 47/10 | 57/0 | 45/12 | 45/12 | 84/89, 76 | 191/197, 93 |
| `HYUNDAI_11F0_f6ca67` | 77 | 33/8 | 41/0 | 30/11 | 30/11 | 59/63, 53 | 110/96, 28 |
| `KBLIFE_331000106_2c721d` | 51 | 32/4 | 36/0 | 32/4 | 32/4 | 43/46, 42 | 33/35, 8 |
| `KBLIFE_335000106_3a1c10` | 51 | 33/3 | 36/0 | 32/4 | 32/4 | 45/47, 42 | 22/22, 10 |
| `KYOBO_1001042_7e1d2f` | 69 | 34/1 | 35/0 | 28/7 | 28/7 | 51/51, 46 | 160/160, 25 |
| `KYOBO_1001042_f440fa` | 69 | 34/1 | 35/0 | 28/7 | 28/7 | 51/51, 46 | 160/160, 25 |
| `KYOBO_1001031_c44797` | 80 | 35/3 | 38/0 | 31/7 | 31/7 | 56/59, 51 | 203/194, 42 |
| `MERITZ_6AFMG_dd5aa0` | 66 | 37/5 | 42/0 | 34/8 | 34/8 | 48/51, 46 | 73/67, 33 |
| `MERITZ_6AFMG_32c659` | 66 | 37/5 | 42/0 | 34/8 | 34/8 | 48/51, 46 | 73/67, 33 |
| `MERITZ_6AFMG_3b716f` | 66 | 37/5 | 42/0 | 34/8 | 34/8 | 48/51, 46 | 73/67, 33 |
| `MERITZ_6AFLT_64162a` | 80 | 52/8 | 60/0 | 52/8 | 52/8 | 69/73, 68 | 57/31, 8 |
| `SAMSUNGFIRE_ZPB446030_d5f352` | 83 | 49/5 | 54/0 | 47/7 | 47/7 | 75/77, 73 | 81/56, 6 |
| `SAMSUNGFIRE_ZPB357050_9bf87f` | 85 | 53/5 | 58/0 | 51/7 | 51/7 | 79/80, 75 | 128/93, 25 |
| `SAMSUNGFIRE_ZPB357050_a9cfb1` | 85 | 53/5 | 58/0 | 51/7 | 51/7 | 79/80, 75 | 128/93, 25 |
| `SAMSUNGFIRE_ZPB357050_ef5263` | 85 | 53/5 | 58/0 | 51/7 | 51/7 | 79/80, 75 | 128/93, 25 |
| `SAMSUNGFIRE_ZPB357050_deafb3` | 85 | 53/5 | 58/0 | 51/7 | 51/7 | 79/80, 75 | 128/93, 25 |
| `SAMSUNGFIRE_ZPB357050_71baba` | 85 | 53/5 | 58/0 | 51/7 | 51/7 | 79/80, 75 | 128/93, 25 |
| `SAMSUNGFIRE_ZPB358050_863d5a` | 85 | 53/5 | 58/0 | 48/10 | 48/10 | 78/79, 75 | 76/100, 8 |

- `check56.py --cmp check56_main8.json check56_pr8.json`은 22개 종형 모두 끈 상태가 다르다고 출력합니다(PR 23이 끈 상태의 배치를 바꾼 결과라 정상입니다). 고친 뒤에는 pr8에 해당하는 고치기 전 결과와 비교합니다.
- 한화생명 간편가입형(1년) 1366x768: main8은 끈 상태 특약 54, 주급부 79/7, 교차 367, 이름표 겹침 8이고, 켠 상태 특약 57, 주급부 86/0, 교차 342, 이름표 겹침 8입니다. pr8은 두 상태 모두 특약 45, 주급부 79/7, 교차 79, 이름표 겹침 0입니다.
- 고친 뒤의 목표는 pr8의 끈 상태를 그대로 두고 켠 상태의 `notMain`을 0으로 만드는 것입니다(2절 1번의 끝내는 기준).

### 5-5. 확인 명령

1. `python proto_src/console4/build.py`. 다시 빌드해도 `git status`가 깨끗해야 합니다.
2. 5-3의 `check56.py` 네 명령: 2절의 끝내는 기준 1~3.
3. 요청 53의 `check53.py variant --html site/proto/console4.html --out out/v56.json`: 2절의 끝내는 기준 4.
4. `python proto_src/console4/graph_check.py --html site/proto/console4.html --out out/gc56.json`(8개사 빌드): 실패 0.
5. `python proto_src/console4/terms_check.py --built`: 0건.
6. `python -m pytest -q`: 실패 0. 통과 수를 기록에 적습니다.

## 6. 기록과 PR 글

- `docs/antigravity_log.md` 맨 아래에 "2026-12-0X 요청 56: 종형 구성 보기의 주급부 먼저 버튼" 절을 추가합니다. 이전 절은 지우지 않습니다.
  - 고친 방법, 고친 파일, 이 문서와 다르게 한 것과 이유.
  - 고치기 전과 후의 `check56.py` 값 표(22개 종형의 켠 상태 주급부와 `notMain`, 특약 수, 교차 수)와 `--cmp` 결과, 한화생명 간편가입형(1년) 두 해상도의 값.
  - `check53.py variant`, `graph_check.py`, 용어 검사, 테스트 통과 수.
- PR 글에는 위 요약과 앞뒤 측정값 표, 1920x1080에서 `KBLIFE_331000106_2c721d`와 `HANWHALIFE_2597_3c2dbb`의 종형 구성 보기를 버튼을 끈 상태와 켠 상태로 찍은 캡처(고치기 전과 후. 고치기 전과 후 캡처의 sha256이 다른지 확인), 3절의 "알림에 대한 의견", 2절 1번 요구 4와 5에 해당하는 교차 값을 적습니다.
