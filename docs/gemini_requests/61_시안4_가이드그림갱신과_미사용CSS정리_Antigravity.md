# 요청 61. 분석 화면의 미사용 CSS 규칙 정리와 실무 활용 가이드 그림 13장 갱신 (Antigravity 개발 에이전트용)

**요약**: 두 가지를 한 브랜치에서 합니다. (1부) 원문 확인 표시를 보기별 안내 문장으로 바꾼 PR 31번 이후 쓰이지 않게 된 CSS 규칙(`.flag`, `.flag-t`, `.cvp-flg`, `.cvh-flg`, `.gt-flagn`, `.icd-f`와 관련 배치 규칙, `td.gt-qn`의 `padding-left:18px`)을 지웁니다. (2부) 실무 활용 가이드의 그림 13장을 1부를 적용해 재빌드한 지금 분석 화면으로 다시 찍고, 그림 위 핀 상자와 화면 수치가 든 핀 문구를 맞춥니다. 캡처를 다시 찍을 수 있게 캡처 스크립트와 적용 스크립트를 저장소(`proto_src/guide/`)에 둡니다.

- 측정은 Claude 쪽 서버에서 Playwright(Chromium)로 했습니다(2026-12-10, 2026-12-11). 참고 구현 넷(부록 A의 CSS diff, 부록 B의 캡처 스크립트, 부록 C의 적용 스크립트, 부록 D의 점검 스크립트 `check61.py`)을 `origin/main`(`8c4758f`, 2026-12-11 10:49 주간 마감 자료로 재생성한 화면 자료와 화면이 들어간 상태)에 적용해 처음부터 끝까지 실행하고 결과를 확인했습니다. 그대로 옮겨도 되고 더 나은 방법을 써도 됩니다.
- 행 번호는 `d1a2edd`(화면 담보 범위를 표준담보 사전 전체로 넓힌 커밋) 기준입니다. CSS 파일은 `d1a2edd` 이후 `8c4758f`까지 바뀌지 않았습니다(`git diff d1a2edd 8c4758f -- 'proto_src/console4/*.css'`의 출력이 없습니다). 행이 어긋나면 선택자 문구로 찾습니다.
- 2부는 반드시 1부를 적용해 재빌드한 `site/proto/console4.html`로 찍습니다(1부는 화면을 거의 바꾸지 않지만 순서를 지켜야 그림과 배포 화면이 같은 빌드에서 나옵니다).

## 사람이 할 일

Antigravity 앱 세션에 이 지시를 넣습니다(시작 조건은 충족됐습니다).

> `git fetch origin` 뒤 `git switch -c antigravity/guide-captures origin/main` 으로 브랜치를 만들고 `docs/gemini_requests/61_시안4_가이드그림갱신과_미사용CSS정리_Antigravity.md` 를 읽어 0절의 시작 조건을 확인한 다음 2절(1부)과 3절(2부)을 차례로 하고 `main` 으로 가는 PR 을 연다. 확인은 재빌드, 캡처 스크립트와 적용 스크립트 실행, `check61.py`, 용어 검사(`terms_check.py --built`), 6-1절의 `git grep` 과 `git diff --stat`, 그림 13장을 눈으로 한 번 보기, 커밋 뒤 재빌드의 `git status` 까지만 하고 `graph_check.py`, `shoot.py` 9개 해상도 점검, 고치기 전후 화면 비교, `pytest` 전체는 생략한다(Claude 가 검수에서 실행한다). 끝나는 대로 바로 푸시하고 기록은 짧게 적는다. 한도가 다하면 거기까지 푸시하고 기록한다.

---

## 0. 출발 브랜치와 넘기는 방법

1. `git fetch origin` 뒤 `origin/main`에서 브랜치 `antigravity/guide-captures`를 만듭니다.
2. 시작 조건: 새 주간 마감 자료(자료 시각 2026-12-11 10:49)로 재생성한 화면 자료가 `origin/main`에 들어 있어야 합니다. 주간 마감 자료 커밋(`8c4758f`)이 `origin/main`에 있고 `origin/main`의 `sales.json`에 자료 시각 `2026-12-11T10:49:27`이 있는지 한 번에 확인합니다: `git merge-base --is-ancestor 8c4758f origin/main && git show origin/main:proto_src/console4/sales.json | grep -q 2026-12-11T10:49:27 && echo ok`. `ok`가 출력되지 않으면 작업을 시작하지 않고 그 사실을 사용자에게 알립니다.
3. `main`에 직접 푸시하지 않습니다. 끝나면 `main`으로 가는 PR을 엽니다.
4. 작업 중에 `origin/main`이 바뀌면 리베이스가 아니라 머지로 받습니다. `docs/antigravity_log.md`가 충돌하면 두 절을 모두 남기고, `site/proto/console4.html`은 손으로 합치지 않고 `python proto_src/console4/build.py`로 재빌드합니다. 화면 자료나 화면 코드가 바뀐 머지였다면 2부의 캡처와 적용(6-1절 4~5번)을 다시 실행합니다.
5. 고치기 전 값은 측정하지 않아도 됩니다. 6-2절의 "지금 값"(Claude 쪽 서버에서 측정)을 씁니다.
6. 한도가 다하면 그때까지 고친 것을 커밋해 푸시하고, PR 글과 `docs/antigravity_log.md`에 어디까지 했는지 적습니다. 1부만 끝났다면 1부만 커밋해도 됩니다.

## 1. 배경

- 2026-12-10에 PR 31번(요청 59)으로 인수기준에서 나온 값마다 붙던 빨간 원문 확인 표시(빨간 삼각형 `.flag`, 빨간 글자 `.flag-t`, 담보 비교의 작은 삼각형 `.cvp-flg`, `.cvh-flg`)를 없애고 보기별 안내 문장(`p.note[data-src-note]`)으로 바꿨습니다. 그 PR 설명에서 Antigravity가 쓰이지 않게 된 CSS 규칙의 정리를 제안했습니다(`docs/antigravity_log.md`의 요청 59 절 "알림에 대한 의견"). 이번에 그 정리를 합니다.
- 같은 날 화면에 표시하는 담보 범위를 표준담보 사전 전체로 넓혔습니다(표준담보 190개에서 355개, 대분류 5개에서 11개, 급부유형 5개에서 10개. 8개사, 2026-12-07 07:03 주간 마감 자료). 2026-12-11에 담보 매핑 결정 6건을 반영하고 2026-12-11 10:49 주간 마감 자료로 화면 자료를 재생성해 표준담보가 356개가 됐습니다(대분류 11개와 급부유형 10개는 그대로). 이 지시서의 값은 그 화면 자료 기준입니다.
- 실무 활용 가이드는 문서 `docs/실무활용_가이드.md`(그림 13장을 `docs/guide_assets/guide_*.webp`로 참조)와 가이드 화면 `site/guide/index.html`(한 파일)입니다. 가이드 화면의 `<script id="guide-json" type="application/json">` 안에 `images`(그림 13장의 base64 webp), `coords`(그림마다 `width`, `height`, `webp_bytes`, `png_bytes`, `pins`[`num`, `label`, `box`{`x`, `y`, `w`, `h`, `cx`, `cy`. 퍼센트}]와 `guide_06_zones`), `data`(`anatomy`, `tabMap`, `playbooks`, `cheatsheet`)가 있습니다. 이 파일에는 2MB가 넘는 행이 있으니 통째로 출력하지 말고 스크립트로 필요한 부분만 읽습니다.
- 가이드의 글과 수치는 Claude가 2026-12-10에 지금 화면에 맞췄습니다. 그런데 그림 13장은 2026-11-26 기준 세 회사(우체국, 한화생명, 삼성화재) 화면의 캡처라 글과 다릅니다(탭 링 수치, 빨간 원문 확인 표시, 대분류 5개 x 급부유형 5개 표 따위). 핀 문구에도 옛 수치가 남아 있습니다(`guide_06b_insight_missing`의 1번 핀 "'05 미보유 담보 (75건)' 선택". 지금 화면은 117건이고, 옛 그림 안의 값도 24건이라 문구와 그림이 이미 달랐습니다).
- 가이드를 만든 스크립트는 저장소에 없습니다. 이번에 캡처와 적용을 스크립트로 만들어 `proto_src/guide/`에 두고, 다음부터는 화면 자료를 갱신할 때 같은 명령으로 다시 찍을 수 있게 합니다.
- 역할: 가이드 화면의 본문 문장과 `data`의 문장, `docs/실무활용_가이드.md`는 Claude가 맞춥니다. 이번 요청에서 Antigravity가 고칠 것은 그림 파일, `images`, `coords`(크기, 바이트 수, 핀 상자), 3-3절의 핀 문구(화면 수치가 든 것과 이번에 고치는 것), 캡처 스크립트와 적용 스크립트, CSS입니다.

## 2. 1부: 미사용 CSS 규칙 정리

### 2-1. 지울 규칙

Claude 쪽에서 `proto_src/console4/`의 JS(`core.js`, `tab1.js`~`tab6.js`, `tab4.src.js`, 조립 산출물 `tab4.js`), `tpl.html`, 자료 JSON(`sales.json`, `combo.json`, `gate.json`, `cover.json`, `d.json`), 빌드 스크립트(`build.py`, `gen_cover.py`)를 검색해 아래 클래스(`flag`, `flag-t`, `tri`, `cvp-flg`, `cvh-flg`, `gt-flagn`, `icd-f`)를 만드는 코드가 없음을 확인했습니다. PR 31번의 diff에서 지워진 행을 모아 보면 이 클래스를 만들던 코드는 `ui.flag`, `ui.flagText`, `tab4.src.js`의 `cvh-flg`와 `cvp-flg`, `tab3.js`의 `gt-flagn`, `tab5.js`의 `icd-f`였고 모두 지워졌습니다. `core.js`의 `flagDefault` 문구와 `FLAG_TEXT`는 CSV 내보내기용 문구라 남깁니다(CSS와 관계없습니다).

| 파일 | 행 | 지울 것 | 쓰이던 곳 |
| --- | --- | --- | --- |
| `style.css` | 383 | `.rt-ring > .flag{...}` | 위쪽 탭 링의 빨간 삼각형 위치 |
| `style.css` | 817 | `.lrow > .flag{...}` | 목록 행의 빨간 삼각형 위치 |
| `style.css` | 846~852 (853의 빈 행 포함) | `.flag`, `.flag i`, `.flag i::after`, `.flag-t`, `.flag-t .tri`, `.flag-t .tri i`, `.flag-t .tri i::after` | 빨간 삼각형과 빨간 글자 표시 본체 |
| `style.css` | 970 | `#print-root .flag i,#print-root .flag-t .tri i{...}`(인쇄 미디어 쿼리 안의 한 행) | 인쇄할 때 표시 색 |
| `tab1.css` | 42, 43 | `.hm-grp > .flag{...}`, `.hm-grp:first-of-type > .flag{...}` | 첫 화면 그룹의 표시 위치 |
| `tab1.css` | 128 | `.hm-grp > .flag{...}`(좁은 화면 미디어 쿼리 안) | 같은 것의 좁은 화면 위치 |
| `tab1.css` | 161 | `.hp-row > .flag{...}` | 첫 화면 결론 목록 행의 표시 위치 |
| `tab2.css` | 48 | `.mk-ring > .flag{...}` | 고객군 링의 표시 위치 |
| `tab3.css` | 168 | `td.gt-qn` 규칙의 `padding-left:18px;`만 지움(규칙의 나머지는 남김) | 고지항목 표 첫 열의 삼각형 여백 |
| `tab3.css` | 169 | `.gt-modal-root .gt-flagn{...}` | 상세 표 모달의 원문 확인 안내 행 |
| `tab4.css` | 83 | `.cvp-flg{...}` | 담보 막대 위 작은 삼각형 |
| `tab4.css` | 254 | `:is(.cv-modal-root,#print-root) .cv-t td.cv-n .flag{...}` | 담보 비교표 첫 열의 표시 위치 |
| `tab4.css` | 360 | `.cvh-flg{...}` | 좁은 화면 담보 행의 작은 삼각형 |
| `tab5.css` | 51 | `#view-insight .ins-it > .flag,#view-insight .ins-rg > .flag{...}` | 영업 인사이트 항목의 표시 위치 |
| `tab5.css` | 127, 154 | `.ins-card .icd-f{...}`, `.icd-measure .ins-card .icd-f,#print-root .ins-card .icd-f{...}` | 비교 요약지의 원문 확인 문단(`<p class="icd-f">`) |
| `tab5.css` | 128, 155 | `.ins-card .flag-t{...}`, `.icd-measure .ins-card .flag-t,#print-root .ins-card .flag-t{...}` | 비교 요약지의 빨간 글자 표시 |
| `tab5.css` | 173 | `#print-root .ins-card .flag-t .tri i{...}`(인쇄 미디어 쿼리 안의 한 행) | 같은 것의 인쇄 색 |

- 참고 수정안(부록 A)은 원본 CSS에서 1행 추가, 27행 삭제입니다(`tab3.css` 168행은 고친 행이라 추가 1행과 삭제 1행으로 셉니다).
- 요청에 적힌 선택자 밖에서 같은 이유로 쓰이지 않게 된 것으로 확인한 것은 `.icd-f` 두 규칙(`tab5.css` 127, 154행)과 `.flag-t` 안의 `.tri` 규칙입니다. 표에 함께 넣었습니다.

### 2-2. 남길 것(확실하지 않아 이번에 지우지 않음)

- `tab4.css` 251행 `:is(.cv-modal-root,#print-root) .cv-t td.cv-n{position:relative}`: 삼각형 배치용으로 보이지만, 같은 셀에 `position:sticky`를 주는 규칙(267, 286, 299~301행)과 겹쳐 있어 지우면 기본 폭에서 셀의 쌓임 순서가 달라질 수 있습니다.
- `tab3.css` 168행 `td.gt-qn`의 `position:relative`: 삼각형 배치용이었지만 지워도 되는지 측정하지 않았습니다. `padding-left:18px`만 지웁니다.
- `tab4.css` 359행 `.cvh-nm-wrap{...gap:5px...}`: 삼각형과 이름표 사이 간격이었지만 클래스는 아직 쓰입니다(자식이 하나라 간격이 화면에 영향을 주지 않습니다).
- 점검 도구 `proto_src/console4/shoot.py` 212행의 선택자 목록에 있는 `.flag`: 점검 도구는 수정 금지이고, 없는 요소를 건너뛸 뿐이라 동작에 영향이 없습니다.

### 2-3. 지킬 것

1. CSS 파일에서 2-1절의 행만 지웁니다. 다른 규칙의 값, 순서, 줄바꿈을 바꾸지 않습니다.
2. JS, `tpl.html`, 자료 JSON은 고치지 않습니다.
3. 재빌드는 `python proto_src/console4/build.py`로만 합니다.

### 2-4. 끝내는 기준(1부)

1~4는 Antigravity가 확인해 PR 글에 적고, 5는 Claude가 검수에서 합니다. 명령은 6-1절에 있습니다.

1. `git grep -nE '\.flag\b|flag-t|cvp-flg|cvh-flg|gt-flagn|icd-f\b|\.tri\b' -- 'proto_src/console4/*.css' site/proto/console4.html`의 출력이 없습니다. `git grep -n 'padding-left:18px' -- proto_src/console4/tab3.css`의 출력이 없습니다.
2. `git diff origin/main --stat -- proto_src/console4`에 CSS 여섯 파일(`style.css`, `tab1.css`~`tab5.css`)만 있습니다.
3. `python proto_src/console4/terms_check.py --built`의 출력이 `원본 검사: console4 0건, graph 0건, 빌드 HTML 0건`입니다.
4. 고친 내용을 커밋한 뒤 `python proto_src/console4/build.py`를 다시 실행해도 `git status`에 변경이 없습니다.
5. (Claude 검수) 고치기 전과 고친 뒤의 화면을 세 해상도(1920x1080, 1366x768, 1280x600)의 17상태(여섯 탭 기본 화면, 고객군 선택, 갱신형 필터, 개정과 시장 모달, 인수기준 단계 선택, 인수기준 상세 표 모달의 맨 위와 고지항목 표, 담보 막대 선택, 담보 상세 표 모달, 영업 인사이트 항목 선택, 다크 모드 첫 화면과 고객군과 시장)에서 픽셀 단위로 비교합니다. Claude 쪽 측정 결과는 6-2절에 있습니다.

## 3. 2부: 가이드 그림 13장 갱신

### 3-1. 만드는 방법

1. 1부를 적용해 재빌드합니다.
2. 부록 B를 `proto_src/guide/shoot.py`로, 부록 C를 `proto_src/guide/apply.py`로 저장합니다(새 파일. 커밋합니다).
3. `python proto_src/guide/shoot.py`: 지금 분석 화면(`site/proto/console4.html`)을 `file://`로 열어 그림마다 새 브라우저 창(1520x950, 배율 1)에서 애니메이션을 끄고(`App.set({ motion: 'off' })`) 3-2절의 상태를 만든 뒤 PNG로 찍어 webp(품질 85)로 저장하고, 핀이 가리키는 요소의 실제 위치(`getBoundingClientRect`)로 핀 상자를 퍼센트로 계산해 `out/guide_shots/coords.json`에 씁니다. 핀 문구의 수치는 화면에서 읽어 `out/guide_shots/values.json`에 씁니다. 관계 그래프의 담보별 연결(캔버스)은 `App.graphDebugState()`가 준비됐다고 알릴 때까지 기다린 뒤 찍습니다. 외부 요청은 없습니다. 이 스크립트는 저장소 파일을 고치지 않습니다.
4. `python proto_src/guide/apply.py`: `out/guide_shots`의 webp 13장을 `docs/guide_assets/`에 덮어쓰고, 가이드 화면의 `images`와 `coords`(크기, 바이트 수, 핀 상자)를 바꾸고, 3-3절의 핀 문구만 `values.json`의 값으로 채웁니다. 가이드 화면의 다른 부분(`data`, 본문 HTML, `guide-json` 밖의 모든 행)은 바이트까지 그대로 둡니다. 핀 수와 번호 순서가 지금 가이드와 다르면 쓰지 않고 멈춥니다(본문 자료 `data`의 `anatomy[].zones[].pinIdx`가 핀 순서로 핀을 가리키기 때문입니다).
5. 그림 바이트와 핀 상자 값은 실행 환경(Chromium 버전, 글꼴 렌더링, libwebp 버전)에 따라 Claude 쪽 값과 다를 수 있습니다. 같을 필요는 없고, `check61.py`가 그림과 `coords`가 서로 맞는지를 봅니다. Claude 쪽에서는 같은 환경에서 두 번 실행해 PNG, webp, 핀 상자가 모두 같았습니다.

### 3-2. 그림별 상태와 핀

그림 구도(무엇을 보여 줄지)는 지금 그림을 따릅니다. 다만 `guide_03_gate_breakthrough`는 옛 그림과 달리 4번 핀 문구에 맞게 셀을 선택한 상태로 찍고, `guide_07_graph_cover`는 지금 화면의 기본 배치(대분류 분포)가 아니라 캡션과 본문에 맞는 보유 그룹별 배치로 찍습니다. 더 잘 보이는 상태를 고르면 부록 B의 `SHOTS` 표를 고치고 PR 설명에 그림과 이유를 적습니다. 핀 수와 번호 순서는 바꾸지 않습니다. 아래 "선택자"는 부록 B의 핀 대상이며, 여러 요소가 잡히면 모두 덮는 상자를 씁니다. 마지막 열의 수치는 Claude 쪽에서 `d1a2edd` 화면으로 찍었을 때의 예시입니다(화면 자료가 갱신되면 달라질 수 있고, 그대로 찍으면 됩니다).

| 그림 | 찍는 상태 | 핀이 가리키는 요소(선택자) | 세 회사 화면(2026-11-26)과 달라진 점 |
| --- | --- | --- | --- |
| `guide_01_home_overview` | 첫 화면(전체 요약), 50세 남성, 이력 없음, 기준 종형 2종(간편가입325) | 1 현재 조건 행(`#cond-sum-t`), 2 표와 도구 및 조건 버튼(`#th-cond-btns`), 3 다섯 영역의 수치와 머리글(`.hm-head`), 4 중앙 요약 설명(`.hm-desc`), 5 비교 막대와 그래프 미리보기(`.hm-pils`) | 비교 타사 "한화생명 외 6개사", 수치 35/48, 4, 113/144, 144(옛 그림 35/48, 2, 20/33, 35), 인수기준 비교 머리의 빨간 삼각형 없음, 담보 비교 막대가 급부유형 10개 |
| `guide_02_cond_outpatient` | 첫 화면에서 조건 변경 패널을 연 상태, 통원수술 3개월~1년 전(`App.set({ since: 0.25, surg: true })` 뒤 `#cond-sum` 클릭) | 1 나이, 성별, 최종 입원·수술 시점 항목(`#cond-body > .cg:nth-child(1) > .cf:nth-child(-n+4)`), 2 이력 구분 스위치(`.cf:nth-child(5)`), 3 기준 종형 선택(`.cg:nth-child(2) > .cf:nth-child(2)`), 4 아래 다섯 영역(`.hm-axis-wrap`) | 비교 대상 "한화생명 외 6개사". 1번 핀 상자를 옛 그림(최종 입원·수술 시점 항목만)보다 넓혀 문구대로 나이와 성별까지 덮음(4절의 5번) |
| `guide_03_gate_breakthrough` | 인수기준 비교 탭, 통원수술 3개월~1년 전, 기준 종형 행(3.2.5, `.gtf-row.is-base`)의 넷째 단계 "수술 포함 여부" 셀 클릭. 오른쪽 상세 패널에 그 단계의 통과와 미통과 타사, 고지항목과 가입나이 범위, 우체국과의 인수기준 차이가 나온 상태 | 1 왼쪽 행 머리(간편심사 유형과 "우체국 가입 가능" 배지, `.gtf-rh`, 가운데 패널 안으로 자름), 2 넷째 단계 "수술 포함 여부" 열의 셀(`.gtf-track > .gtf-cell:nth-of-type(4)`), 3 상세 표 보기 버튼(`#gt-btn-tbl`), 4 오른쪽 상세 패널(`#z-right`) | 맨 위 안내 문장(요청 59), "네 자리 고지 유형 10개" 접힘 행, 행 수 증가, 탭 링의 빨간 삼각형 없음. 옛 그림은 아무것도 선택하지 않은 상태라 4번 핀 문구("선택 단계·종형의 공시 근거 상세 패널")와 달랐으므로 셀을 선택한 상태로 찍음. 선택하면 다른 행의 셀이 옅어지지만 1~3번 핀의 대상은 그대로 보임 |
| `guide_03b_gate_table` | 같은 조건에서 상세 표 보기 모달(맨 위) | 1 닫기 버튼(`#dm-x`), 2 모달 본문(`#dm-body`) | 회사 8개의 가입 가능 수(우체국 6/10 ... 삼성생명 0/6), "비교한 종형 77" |
| `guide_04_market_matrix` | 고객군과 시장 탭, 갱신 유형 갱신형(`App.set({ renewal: '갱신' })`), 입원 3개월~1년 전 30~80세 고객군 클릭(`.mk-ring[data-grid-r="2"][data-grid-c="0"]`, 우체국 간편만 가입 가능) | 1 갱신 유형 필터(`.mk-ren-box`), 2 선택한 고객군 링, 3 오른쪽 고객군 상세 패널(`#z-right`), 4 개정과 시장 버튼(`#mk-btn-rev`) | 맨 위 안내 문장(요청 59), 링마다 붙던 빨간 삼각형과 상세 패널의 "사업방법서 원문 확인 필요" 없음 |
| `guide_05_cover_detail` | 담보 비교 탭, 급부유형 "수술" 클릭(`[data-cv-step="수술"]`), "암 수술비" 막대 클릭 | 1 수술 급부유형 칩(`[data-cv-step="수술"]`), 2 선택한 막대(`.cvp-slot.is-sel`, 아래 패널 위에서 자름), 3 아래 상세 패널(`#z-right`), 4 상세 표 보기와 비교표 복사 버튼 | 급부유형 10개(진단~비용), 수술 6/56, 1번 핀 문구를 급부유형 10개로 고침(3-3절), 상세 패널이 비교 결과 그룹(단순 비교 불가 3개사, 검수 대기 2개사, 판정 보류 2개사) 구조 |
| `guide_05b_cover_table` | 담보 비교 탭 기본 상태에서 상세 표 보기 모달(맨 위) | 1 비교표 복사와 닫기(`#dm-acts`, `#dm-x`), 2 모달 본문(`#dm-body`) | 대분류 11개 x 급부유형 10개 표, 막대가 "우체국"과 "타사 최대(7개사)" |
| `guide_06_insight_talk` | 영업 인사이트 탭 기본 화면(01 인수기준 차이, 오른쪽 비교 요약지 미리보기) | 1 분류 목차(`#z-left`), 2 인사이트 목록(`#z-center`), 3 비교 요약지 미리보기(`#insight-card`, 오른쪽 패널 안으로 자름), 4 인쇄와 비교 요약지 복사 버튼(`.ins-cb`). `guide_06_zones`는 같은 그림에서 1 위쪽 머리 영역(`#top-head`), 2 탭 행(`#rtabs-wrap`), 3 왼쪽(`#z-left`), 4 가운데(`#z-center`), 5 오른쪽(`#z-right`) | 분류 수 4, 5, 17, 1, 117(옛 그림 2, 2, 7, 0, 24), 항목 옆 빨간 표시 없음, 분류 위 안내 문장(요청 59), A4 한 장 안(약 86%). 4번 핀 상자를 옛 그림(오른쪽 패널 전체)에서 문구대로 버튼 그룹으로 좁힘(4절의 5번) |
| `guide_06b_insight_missing` | 영업 인사이트 탭, 분류 목차 "05 미보유 담보" 클릭 | 1 분류 목차의 05 행(`.zl-item`, 글자 "미보유 담보"), 2 가운데 목록(`#z-center`) | 117건, 목록 행이 중분류 머리와 담보 행 구조 |
| `guide_07_graph_cover` | 관계 그래프 탭, 담보별 연결, 보유 그룹별 배치(`[data-gr-lay="venn"]` 클릭), "암 수술비" L2 노드 클릭(`App.graphDebugState().l2`의 `tipX`, `tipY` 좌표) | 1 왼쪽 보기 방식과 범례(`#z-left`), 2 카메라 바(`#gr-cam-bar`), 3 그래프 영역(`#gr-net`), 4 아래 이동 HUD(`#gr-nav-hud`), 5 오른쪽 상세 패널(`#z-right`) | 회사 노드 8개, 배치 버튼 이름(보유 그룹별, 대분류 분포, 생손보 비교), 대분류 필터 11개. 지금 화면의 기본 배치는 대분류 분포라, 캡션과 본문이 말하는 "보유 그룹별 담보"에 맞게 보유 그룹별 버튼을 클릭해 찍음(옛 그림도 보유 그룹 배치) |
| `guide_08a_graph_variant` | 관계 그래프 탭, 종형 구성(`[data-gr-preset="variant"]`), 가운데 종형 상자 클릭(`#gr-vt-svg g.gr-vbox`) | 1 기관 및 종형 선택(`.gr-vt-picker`), 2 곡선 번들 영역(`#gr-vt-svg`), 3 오른쪽 종형 속성 패널(`#z-right`) | 기관 선택 "우체국 (25)", 대분류 11개, 대분류별 담보 수 증가 |
| `guide_08b_graph_news` | 관계 그래프 탭, 시장 동향(`[data-gr-preset="news"]`, 이번 주차 통과 필터 그대로), 배타적사용권 동향 분류 클릭(`g.gr-v[data-gr-id="MKC:배타적사용권"]`) | 1 주차 필터 버튼(`[data-gr-nf]`), 2 곡선 네트워크 영역(`#gr-mk-svg`), 3 오른쪽 동향 분류 패널(`#z-right`) | 이번 주차 통과 3건(전체 주차 통과 47건, 전체 50건), 동향 분류 3개(배타적사용권, 상품개정, 판매중지), 배타적사용권 1건(한화생명, 2026-12-04). 2번 핀 문구에서 동향 분류 수를 뺌(3-3절) |
| `guide_09_dark_mode` | 다크 모드 첫 화면(전체 요약) | 1 라이트 모드와 애니메이션 전환 버튼(`#notice-acts`), 2 첫 화면 다섯 영역(`#home-panel`) | `guide_01`과 같은 차이 |

### 3-3. 핀 문구

핀 문구는 지금 문구를 그대로 둡니다. 아래 여덟 문구만 적용 스크립트가 바꿉니다(부록 C의 `LABELS`. 점검 스크립트 `check61.py`의 `LABELS`도 같은 표이고, 두 표가 다르면 실패로 잡습니다). 여섯은 화면 수치가 든 문구로 `values.json`(캡처할 때 화면에서 읽은 값)으로 채웁니다. 둘은 지금 화면과 맞지 않던 문구를 이번에 고치는 것으로, `guide_05_cover_detail` 1번은 급부유형 목록과 수를 화면에서 읽어 채우고 `guide_08b_graph_news` 2번은 고정 문구입니다. Claude 쪽 화면에서는 셋이 바뀌고 다섯은 문구가 그대로였습니다.

| 그림, 핀 | 지금 문구(바뀌는 부분) | 새 문구(바뀌는 부분, Claude 쪽 화면 기준 예시) | 읽는 곳 |
| --- | --- | --- | --- |
| `guide_02_cond_outpatient` 3 | 10개 종형 전환 | 10개 종형 전환(그대로) | 기준 종형 수(`App.S['기준종형']`) |
| `guide_03_gate_breakthrough` 1 | 당사 간편 6종 | 6종(그대로) | 상세 표 보기 모달의 "우체국 6/10" |
| `guide_03_gate_breakthrough` 2 | 타사 0/5 제한 지점 | 0/5(그대로) | 기준 종형 행(3.2.5)의 넷째 셀 `aria-label` "통과 0/5개사" |
| `guide_03b_gate_table` 2 | 77개 종형 | 77(그대로) | 상세 표 보기 모달의 "비교한 종형 77" |
| `guide_04_market_matrix` 4 | 개정 23건 | 23(그대로) | 고객군과 시장 탭 링의 "개정 23" |
| `guide_05_cover_detail` 1 | 급부유형(진단·수술·치료·입원·통원) | 급부유형 10개(진단·수술·치료·입원·통원·검사·장해·사망·생활자금·비용) | 담보 비교 탭의 급부유형 필터 칩(`.cv-ov-seg[data-cv-step]`)의 이름과 수, 화면 순서 |
| `guide_06b_insight_missing` 1 | (75건)' 선택 — 타사 | (117건)' 선택, 타사 | 분류 목차 05 미보유 담보의 수 |
| `guide_08b_graph_news` 2 | 보험사 × 7개 동향 분류 | 보험사 × 동향 분류 | 읽지 않음(고정 문구) |

- 바뀐 뒤의 전체 문구는 셋입니다.
  - `guide_05_cover_detail` 1: "급부유형 10개(진단·수술·치료·입원·통원·검사·장해·사망·생활자금·비용) 및 핵심 필터 칩". 목록의 구분 기호는 기존 문구의 가운뎃점을 그대로 따릅니다. 상자는 지금처럼 수술 칩만 덮습니다(4절의 4번).
  - `guide_06b_insight_missing` 1: "'05 미보유 담보 (117건)' 선택, 타사 2곳 이상 보유, 당사 미보유 개정 후보군". 기존 문구의 엠대시를 쉼표로 바꿨습니다(문서 문장 규칙에 따라 엠대시를 쓰지 않습니다). 다른 낱말은 바꾸지 않습니다.
  - `guide_08b_graph_news` 2: "보험사 × 동향 분류 곡선 네트워크 (분류 클릭 시 소식·발표 보험사 연결선 동시 강조)". 보이는 동향 분류 수가 주차 필터에 따라 달라지므로(전체 주차 7개, 그림의 이번 주차 통과 필터 3개) 수를 뺐습니다.
- 화면 수치는 실행 시점의 화면에서 읽습니다. 이 지시서를 넣기 전에 화면 자료가 한 번 더 갱신되면(4절의 7번) 표의 예시 값과 달라질 수 있고, 그때는 화면에서 읽은 값을 그대로 씁니다.
- 이 표에 없는 핀 문구는 바꾸지 않습니다. 문구의 뜻이 지금 화면과 어긋나 보이면 고치지 말고 PR 글의 "알림에 대한 의견"에 적습니다(Claude가 정합니다).

### 3-4. 지킬 것

1. 가이드 화면에서 바꾸는 것은 `guide-json` 안의 `images`와 `coords`뿐입니다. `data`와 본문 HTML, `guide-json` 밖의 행은 바이트까지 그대로 둡니다(적용 스크립트는 `guide-json`을 `json.dumps(ensure_ascii=False)`로 다시 쓰며, 지금 파일이 이 형식 그대로라 `data` 부분의 글자는 바뀌지 않습니다. 쓰기 전에 확인합니다).
2. 그림 이름 13개, 그림 크기(1520x950), 핀 수와 번호 순서를 바꾸지 않습니다. `guide_06_zones`의 `webp_bytes`, `png_bytes`는 `null` 그대로 둡니다.
3. `docs/guide_assets/`의 webp와 `images`의 그림은 같은 바이트여야 합니다(지금 저장소에서도 13장 모두 같습니다).
4. 캡처 스크립트는 외부 요청을 하지 않고 서버 절대 경로를 쓰지 않습니다(저장소 루트 기준 상대 경로와 인자).
5. 캡처 산출물(`out/guide_shots/`의 PNG, webp, JSON)은 커밋하지 않습니다(`out/`은 git 제외 폴더).

### 3-5. 끝내는 기준(2부)

1~5는 Antigravity가 확인해 PR 글에 적고, 6은 Claude가 검수에서 합니다.

1. `python proto_src/guide/shoot.py`의 마지막 행이 `그림 13장, 핀 49개, 찾지 못한 핀 0, 페이지 오류 0`입니다.
2. `python proto_src/guide/apply.py`의 마지막 행이 `그림 13장, 핀 49개, 바꾼 핀 문구 3개`입니다(화면 수치가 Claude 쪽 측정 때와 같다면. 다르면 바꾼 문구 수와 바뀐 문구를 PR 글에 적습니다).
3. `python out/check61.py`의 마지막 행이 `실패 0`입니다.
4. `git diff origin/main --stat`에 5절의 수정 가능 파일만 있습니다(`src/`, `tests/`, JS, 자료 JSON, `docs/실무활용_가이드.md`가 없어야 합니다). `git status --short`에 `out/`이 나오지 않습니다.
5. `out/guide_shots/`의 PNG 13장을 한 번씩 열어 3-2절의 상태가 찍혔는지 눈으로 봅니다(로딩 화면, 빈 그래프, 열리지 않은 모달, 남은 호버 표시가 없는지. `guide_03`은 오른쪽 패널에 "수술 포함 여부 기준"이, `guide_07`은 보유 그룹별 배치와 "암 수술비" 상세가 보이는지). 가이드 화면을 브라우저로 열어 아무 그림 하나에서 핀을 눌러 포커스 상자가 요소에 맞는지 봅니다.
6. (Claude 검수) 가이드 화면을 Playwright로 열어 가이드 화면에 표시되는 그림 12장과 `guide_06_zones`의 핀 상자가 요소를 덮는지 스크린샷으로 확인하고, 캡처를 다시 실행해 결과가 같은지 봅니다. `graph_check.py`, `shoot.py` 9개 해상도 점검, `python -m pytest -q`를 실행합니다.

## 4. 알림 (고치지 않아도 됩니다)

고치지 않아도 되고, 의견이 있으면 PR 글의 "알림에 대한 의견"에 적습니다.

1. **핀 문구의 뜻이 지금 화면과 어긋나는 곳(Claude가 정합니다)**: `guide_03b_gate_table` 1번 "모달 상단 회사별 가입 가능 성적표 및 창 닫기 도구"는 옛 그림처럼 상자가 닫기 버튼만 덮습니다. 핀 문구에는 가운뎃점(·) 나열과 `➔`, `&` 기호가 남아 있습니다. 이번 요청에서 고치지 않습니다(급부유형 목록과 동향 분류 수는 3-3절에서 고칩니다).
2. **`guide_09_dark_mode`**: 가이드 화면의 본문 자료(`data`)는 이 그림을 쓰지 않고, `docs/실무활용_가이드.md`만 이 그림을 씁니다. 가이드 화면의 `images`와 `coords`에는 들어 있으므로 다른 그림과 같이 갱신합니다.
3. **1부의 화면 차이**: 1부에서 화면이 달라지는 곳은 인수기준 비교 탭 상세 표 보기 모달 아래쪽의 고지항목 표(`#gt-q-tbl`) 첫 열뿐입니다. 글자가 왼쪽으로 8px 옮겨져 다른 셀과 같은 여백(10px)이 됩니다. 가이드 그림 `guide_03b_gate_table`은 모달 맨 위만 찍어 이 표가 나오지 않습니다.
4. **문구가 상자보다 넓게 말하는 핀(그대로 둡니다)**: `guide_03b_gate_table` 1번(문구는 회사별 가입 가능 성적표까지, 상자는 닫기 버튼), `guide_05b_cover_table` 1번(문구는 모달 상단 안내까지, 상자는 복사와 닫기 버튼), `guide_04_market_matrix` 2번(문구는 선택한 구간까지, 상자는 선택한 링 하나), `guide_05_cover_detail` 1번(문구는 급부유형 10개, 상자는 수술 칩 하나). 모두 예전 그림과 같은 범위라 상자를 넓히지 않았습니다.
5. **예전 그림과 다른 범위를 덮는 핀 상자**: 참고 구현은 `guide_02_cond_outpatient` 1번을 나이, 성별, 최종 입원·수술 시점 세 항목 전체로(예전 그림은 시점 항목만), `guide_06_insight_talk` 4번을 인쇄와 비교 요약지 복사 버튼만으로(예전 그림은 오른쪽 패널 전체) 잡습니다. 문구에는 새 범위가 더 맞다고 봅니다. 예전 범위가 의도였다고 판단하면 부록 B의 `SHOTS`에서 되돌려도 되고, 그렇게 했으면 PR 글에 적습니다.
6. **애니메이션 버튼 표시**: 캡처는 같은 입력에서 같은 그림이 나오게 애니메이션을 끄고 찍으므로 화면 오른쪽 위 버튼이 "애니메이션 끔"으로 보입니다. 가이드 2.3절은 시작 상태를 켬으로 설명합니다. 그대로 두어도 됩니다. `guide_09_dark_mode`와 `guide_01_home_overview`를 켬 상태로 찍는 편이 낫다고 판단하면 그렇게 하고(애니메이션이 끝난 뒤 찍어야 그림이 매번 같습니다) PR 글에 적습니다.
7. **화면 자료 갱신 가능성**: 이 지시서를 넣기 전에 화면 자료가 한 번 더 갱신될 수 있습니다(2026-12-11의 담보 매핑 반영으로 표준담보가 355개에서 356개가 됐고 이 지시서는 그 화면 자료 기준이지만, 이후 또 갱신될 수 있습니다). 지시서의 기대값 가운데 화면에서 읽는 값(3-3절의 핀 문구 수치, `check61.py`의 기대값)은 실행 시점의 화면에서 읽으므로 그대로 따르면 됩니다. 이 문서에 적은 실행 결과 수치(3-2절 마지막 열, 3-3절 표의 값, 6-2절의 그림 크기, 바이트 수, 화면에서 읽은 값)는 Claude 쪽 측정의 예시입니다.
8. **화면에서 본 것(이번 PR에서 고치지 않음)**: 영업 인사이트 탭 기본 상태에서 목록 머리는 "비교 요약지에 추가 8건", 요약지 머리는 "비교 요약지에 추가한 항목 7건"으로 수가 다르게 보입니다. 원인은 Claude가 따로 확인합니다.

## 5. 고치지 않을 것, 수정할 수 있는 파일과 금지 파일

- **고치지 않을 것**: 화면의 동작과 배치, 2-2절의 규칙, 가이드 화면의 본문 문장과 `data`, 3-3절 표 밖의 핀 문구, 4절의 알림 항목.
- **수정 가능**: CSS 여섯 파일(`proto_src/console4/style.css`, `tab1.css`~`tab5.css`. 2-1절의 행만), 빌드 산출물 `site/proto/console4.html`(`python proto_src/console4/build.py`로만), 새 파일 `proto_src/guide/shoot.py`와 `proto_src/guide/apply.py`, 그림 `docs/guide_assets/guide_*.webp` 13장(적용 스크립트로만), `site/guide/index.html`(`guide-json`의 `images`, `coords`, 3-3절의 핀 문구만. 적용 스크립트로만), 기록 `docs/antigravity_log.md`.
- **수정 금지**: JS 전부(`core.js`, `tab1.js`~`tab6.js`, `tab4.src.js`, `tab4.js`), `tpl.html`, 화면 자료(`proto_src/console4/*.json`, `proto_src/graph/graph.json`), `docs/실무활용_가이드.md`, 가이드 화면의 `data`와 본문 문장, 점검 도구(`graph_check.py`, `shoot.py`, `terms_check.py`)와 그 기준값, `src/`, `scripts/`, `tests/`, `data/`, `docs/`(기록 파일과 `docs/guide_assets/` 제외), `site/`의 다른 파일. `check61.py`와 캡처 산출물은 git 제외 폴더 `out/`에 두고 커밋하지 않습니다.

## 6. 확인 방법

명령은 bash 기준입니다. PowerShell에서는 환경변수를 `export PYTHONPATH=src` 대신 `$env:PYTHONPATH='src'`로 지정하고, `mkdir -p out`은 `New-Item -ItemType Directory -Force out`으로 바꿉니다. 실행 전에 두 가지를 준비합니다.

- Playwright의 Chromium: `python -m playwright install chromium`(설치돼 있으면 건너뜁니다).
- webp를 지원하는 Pillow: `python -c "from PIL import features; print(features.check('webp'))"`가 `True`를 출력해야 합니다. `False`이면 `python -m pip install -U pillow`로 버전 업합니다.

### 6-1. 실행 순서

```bash
export PYTHONPATH=src
mkdir -p out
git merge-base --is-ancestor 8c4758f origin/main && git show origin/main:proto_src/console4/sales.json | grep -q 2026-12-11T10:49:27 && echo ok

# 1부. 부록 A를 out/css_cleanup.diff 로 저장한 뒤 적용(또는 2-1절대로 손으로 지운다)하고 재빌드
git apply --check out/css_cleanup.diff && git apply out/css_cleanup.diff
python proto_src/console4/build.py
git grep -nE '\.flag\b|flag-t|cvp-flg|cvh-flg|gt-flagn|icd-f\b|\.tri\b' -- 'proto_src/console4/*.css' site/proto/console4.html   # 출력 없음
git grep -n 'padding-left:18px' -- proto_src/console4/tab3.css                                                                 # 출력 없음
git diff origin/main --stat -- proto_src/console4                                                                              # CSS 여섯 파일
python proto_src/console4/terms_check.py --built

# 2부. 부록 B, C를 proto_src/guide/ 에, 부록 D를 out/check61.py 로 저장
python proto_src/guide/shoot.py                 # 기본값: --html site/proto/console4.html --out out/guide_shots
python proto_src/guide/apply.py --check         # 쓰지 않고 바뀔 핀 문구만 출력
python proto_src/guide/apply.py                 # docs/guide_assets 13장과 site/guide/index.html 을 쓴다
python out/check61.py                           # 기본값: --base origin/main --screen site/proto/console4.html
git diff origin/main --stat
git status --short

# 커밋한 뒤
python proto_src/console4/build.py && git status --short   # 변경 없음
```

- `git apply`가 줄바꿈(CRLF, LF) 차이로 실패하면 2-1절 표대로 해당 행을 손으로 지웁니다(결과가 같으면 2-4절 1, 2번의 확인이 그대로 통과합니다).
- `shoot.py`는 `--only guide_04_market_matrix,guide_05_cover_detail`처럼 일부 그림만 다시 찍을 수 있습니다. 이때 `coords.json`에는 찍은 그림만 들어가므로 적용 전에 13장을 모두 다시 찍습니다(적용 스크립트는 그림 목록이 다르면 멈춥니다).
- `check61.py`는 `git show origin/main:...`으로 기준 파일을 읽으므로 `git fetch origin` 뒤에 실행합니다. 줄바꿈(CRLF, LF) 차이는 비교에서 뺍니다.
- `apply.py`는 지금 가이드 화면의 핀 문구를 바탕으로 `LABELS`의 문구만 바꿉니다. 가이드 화면을 손으로 고쳤다가 되살리려면 `git checkout -- site/guide/index.html docs/guide_assets` 뒤에 다시 적용합니다.

### 6-2. 지금 값

Claude 쪽 서버에서 이 문서의 명령 그대로 측정했습니다(`origin/main` `8c4758f`, 자료 시각 2026-12-11 10:49). 수치는 모두 예시입니다(4절의 7번). 화면 자료가 갱신된 뒤에 실행하면 그림 크기와 화면에서 읽은 값이 달라질 수 있고, 같을 필요는 없습니다.

- 1부 빌드(2026-12-11): 화면 파일 19,172,503바이트에서 19,170,576바이트. 참고 수정안의 빌드는 두 번 실행해 같았습니다(sha256 앞 16자리 `9581d81abb216ec8`). 용어 검사 `원본 검사: console4 0건, graph 0건, 빌드 HTML 0건`. 2-4절 1번의 두 `git grep` 출력 없음. `git diff origin/main --stat -- proto_src/console4`는 CSS 여섯 파일, 1행 추가, 27행 삭제.
- 1부 화면 비교(2026-12-10, Claude 검수용, 애니메이션 끔): 세 해상도 x 17상태 = 51장. 고치기 전과 고친 뒤 모두 `상태 51개, 페이지 오류 0`이고, 비교 결과 `같은 상태 48, 다른 상태 3, 한쪽에만 있음 0`. 다른 셋은 모두 인수기준 상세 표 모달의 고지항목 표 상태(1920x1080, 1366x768, 1280x600)이고, 첫 열 글자가 왼쪽으로 8px 옮겨진 차이입니다(4절의 3번). `origin/main`을 그대로 재빌드하면 `git status`에 변경이 없었습니다.
- 2부 캡처(2026-12-11): `그림 13장, 핀 49개, 찾지 못한 핀 0, 페이지 오류 0`, 약 44초. 화면에서 읽은 값 `{"epost_bases": 10, "gate_surg_base": "0/5", "gate_compared": 77, "gate_epost_ok": [6, 10], "market_rev": 23, "cover_types": "진단·수술·치료·입원·통원·검사·장해·사망·생활자금·비용", "cover_types_n": 10, "insight_missing": 117}`. 같은 빌드로 두 번 실행해 PNG 13장, webp 13장, `coords.json`(핀 상자), `values.json`이 모두 같았습니다.
- 2부 적용: `그림 13장, 핀 49개, 바꾼 핀 문구 3개`. webp 크기는 77,184바이트(시장 동향)부터 155,246바이트(영업 인사이트)까지이고(`guide_03_gate_breakthrough` 103,426바이트, `guide_07_graph_cover` 133,902바이트) 옛 그림(76,060~159,490바이트)과 비슷합니다. `git diff origin/main --stat`은 21개 파일(CSS 6, 화면 파일, webp 13, 가이드 화면 1행)이고, 새 폴더 `proto_src/guide/`(`shoot.py`, `apply.py`)가 더해집니다.
- `check61.py`(약 5초): `origin/main` 그대로의 가이드에 실행하면 `실패 5`(아래), 참고 구현을 적용한 뒤에는 `실패 0`.

```text
실패 7. guide_05_cover_detail 1번 핀 문구 "급부유형(진단·수술·치료·입원·통원) 및 핵심 필터 칩", 기대 "급부유형 10개(진단·수술·치료·입원·통원·검사·장해·사망·생활자금·비용) 및 핵심 필터 칩"
실패 7. guide_06b_insight_missing 1번 핀 문구 "'05 미보유 담보 (75건)' 선택 — 타사 2곳 이상 보유, 당사 미보유 개정 후보군", 기대 "'05 미보유 담보 (117건)' 선택, 타사 2곳 이상 보유, 당사 미보유 개정 후보군"
실패 7. guide_08b_graph_news 2번 핀 문구 "보험사 × 7개 동향 분류 곡선 네트워크 (분류 클릭 시 소식·발표 보험사 연결선 동시 강조)", 기대 "보험사 × 동향 분류 곡선 네트워크 (분류 클릭 시 소식·발표 보험사 연결선 동시 강조)"
실패 10. 그림 0/13장이 기준 커밋과 다름(그대로인 그림 ['guide_01_home_overview', ... 13장])
실패 11. proto_src/guide/apply.py 의 LABELS 가 이 점검의 LABELS 와 같음(파일 없음)
실패 5
```

- `check61.py`가 실제로 잘못을 잡는지 Claude 쪽에서 일부러 오류를 넣은 가이드로 확인했습니다(`LABELS` 밖의 핀 문구 변경, 핀 상자가 100%를 넘음, `coords` 폭 1519, `guide_05_cover_detail` 1번을 옛 문구로, `guide_08b_graph_news` 2번에 분류 수를 넣음, `docs/guide_assets`의 그림 한 장 삭제): 여섯 가지 모두 실패로 잡혀 `실패 6`이었습니다. 가이드 화면과 그림을 `git checkout`으로 되살려 다시 적용하자 `실패 0`이었습니다.
- 새 작업 폴더에서 이 문서의 순서대로 처음부터(1부 적용, 재빌드, 캡처, 적용, `check61.py`) 실행했습니다. 재빌드는 두 번 실행해 같은 바이트였습니다.
- 가이드 화면을 Playwright로 열어(1600x1000) 핀 영역(`.hit-zone`)을 보이게 칠한 스크린샷을 찍었고(페이지 오류 0), 바뀐 두 장(`guide_03_gate_breakthrough`, `guide_07_graph_cover`)은 캡처 PNG에 핀 상자를 그려 3-2절의 요소를 덮는 것을 눈으로 확인했습니다.

### 6-3. Claude 검수에서 하는 것

1부의 화면 비교(세 해상도 17상태), 가이드 화면의 핀 확인 스크린샷, 캡처 재실행 비교, `graph_check.py`, `shoot.py` 9개 해상도 점검, `python -m pytest -q`.

## 7. 기록과 PR 글

- `docs/antigravity_log.md` 맨 아래에 "2026-12-XX 요청 61: 가이드 그림 갱신과 미사용 CSS 정리" 절을 추가합니다. 이전 절은 지우지 않습니다. 짧게 적습니다.
  - 1부: 지운 규칙(부록 A와 다르게 한 것이 있으면 이유), 2-4절 1~4의 결과.
  - 2부: 캡처와 적용의 마지막 행, 바꾼 핀 문구, `check61.py`의 마지막 행, 3-2절과 다른 상태를 고른 그림과 이유.
  - 커밋한 뒤 재빌드의 `git status`.
- PR 글에는 위 요약, 새 그림 가운데 두 장(`guide_01_home_overview`, `guide_05_cover_detail`)의 캡처, 4절의 "알림에 대한 의견"을 적습니다.

## 부록 A. 참고 수정안 diff `out/css_cleanup.diff`

`8c4758f`(CSS 파일은 `d1a2edd`와 같습니다)에서 `git apply --check`로 적용되는 것을 확인했습니다(2026-12-11, 새 작업 폴더). 저장소 루트에서 `git apply out/css_cleanup.diff`로 적용합니다(CSS 여섯 파일만 바꿉니다. 화면 파일은 적용 뒤 재빌드합니다).

```diff
diff --git a/proto_src/console4/style.css b/proto_src/console4/style.css
index f766e81..ec8ae22 100644
--- a/proto_src/console4/style.css
+++ b/proto_src/console4/style.css
@@ -380,7 +380,6 @@ button{cursor:pointer}
 .rtab:hover{background:var(--hover)}
 .rt-ring{position:relative;flex:none;width:62px;height:62px;display:grid;place-items:center}
 .rt-ring svg{width:100%;height:100%;display:block;overflow:visible}
-.rt-ring > .flag{left:2px;top:2px}
 .rt-num{position:absolute;inset:0;display:flex;align-items:baseline;justify-content:center;padding-top:23px;
   font:600 13px/1 var(--f-num);font-variant-numeric:tabular-nums;color:var(--ink-0);pointer-events:none;letter-spacing:-.04em}
 .rt-num small{font-size:13px;font-weight:600;color:var(--ink-1)}
@@ -814,7 +813,6 @@ body.axis-bridging [data-main-axis]{border-bottom-color:transparent!important}
 .lrow:hover{background:var(--hover)}
 .lrow > *:not(.lrow-hit){position:relative;z-index:2;pointer-events:none}
 .lrow .live, .lrow .live *{pointer-events:auto}
-.lrow > .flag{position:absolute;left:0;top:0;z-index:4;pointer-events:auto}
 .lrow-chev{position:absolute!important;right:10px;top:50%;width:10px;height:16px;margin-top:-8px;color:var(--ink-1)}
 .lrow.is-sel,.lrow.is-sel:hover{background:transparent;box-shadow:inset 3px 0 0 var(--red)}
 .selbar{position:relative}
@@ -843,14 +841,6 @@ body.axis-bridging [data-main-axis]{border-bottom-color:transparent!important}
   font:400 13px/1 var(--f-body);color:var(--ink-1);white-space:nowrap;vertical-align:middle}
 .tag.doc{font-family:var(--f-body)}
 
-.flag{position:absolute;left:0;top:0;width:16px;height:16px;z-index:3;pointer-events:auto}
-.flag i{position:absolute;inset:0;background:var(--red);clip-path:polygon(0 0,100% 0,0 100%)}
-.flag i::after{content:"!";position:absolute;left:3px;top:0;font:600 10px/11px var(--f-num);color:#fff}
-.flag-t{display:inline-flex;align-items:center;gap:6px;font:600 13px/1.3 var(--f-ko);color:var(--red-ink);white-space:nowrap}
-.flag-t .tri{position:relative;width:14px;height:14px;flex:none}
-.flag-t .tri i{position:absolute;inset:0;background:var(--red);clip-path:polygon(0 0,100% 0,0 100%)}
-.flag-t .tri i::after{content:"!";position:absolute;left:2px;top:-1px;font:600 9px/11px var(--f-num);color:#fff}
-
 .scb{display:inline-flex;align-items:center;gap:6px;height:24px;padding:0 8px;border:1px solid var(--ink-2);
   font:600 13px/1 var(--f-ko);color:var(--ink-1);white-space:nowrap;vertical-align:middle;background:transparent}
 .scb svg{flex:none}
@@ -967,7 +957,6 @@ body.ev-open .toast{bottom:calc(var(--sheet-h) + 24px)}
   #print-root .rcard{background:#fff;color:#000;border-top:2.5px solid #000}
   #print-root .rcard *{color:#000!important}
   #print-root .rcard .sec{margin-right:0;border-color:#999}
-  #print-root .flag i,#print-root .flag-t .tri i{background:#000}
   #print-root .vd-better{background:#ddd}
   #print-root .vd-worse{background:#000;color:#fff}
   #print-root .btn,#print-root .no-print{display:none!important}
diff --git a/proto_src/console4/tab1.css b/proto_src/console4/tab1.css
index 7ed736e..a246dd8 100644
--- a/proto_src/console4/tab1.css
+++ b/proto_src/console4/tab1.css
@@ -39,8 +39,6 @@
   color:var(--ink-0);text-align:left;transition:color 180ms var(--ease)}
 .hm-grp:first-of-type{border-left:0;padding-left:4px}
 .hm-grp:last-of-type{padding-right:4px}
-.hm-grp > .flag{left:18px;top:2px}
-.hm-grp:first-of-type > .flag{left:4px}
 
 .hm-head{display:flex;flex-direction:column;align-items:flex-start;gap:4px;min-width:0;flex:0 0 auto}
 .hm-big{display:inline-flex;align-items:baseline;font:400 56px/1 var(--f-num);font-variant-numeric:tabular-nums;
@@ -125,7 +123,6 @@
   .hm-ruler{display:none}
   .hm-grp{border-left:0;border-bottom:2px solid var(--axis);padding:12px 0 0}
   .hm-grp:first-of-type,.hm-grp:last-of-type{padding-left:0;padding-right:0}
-  .hm-grp > .flag{left:0;top:2px}
   .hm-head{width:100%;flex-direction:row-reverse;justify-content:space-between;align-items:baseline;gap:8px}
   .hm-grp:last-of-type .hm-head{flex-direction:row}
   .hm-big{font-size:32px;flex:none}
@@ -158,7 +155,6 @@
 .hp-sent{margin:0;font:400 14px/1.58 var(--f-body);color:var(--ink-0);word-break:keep-all}
 .hp-chev{justify-self:end;align-self:center;color:var(--ink-2)}
 .hp-row > *:not(.hp-hit){position:relative;z-index:2;pointer-events:none}
-.hp-row > .flag{position:absolute;left:0;top:0;z-index:3;pointer-events:auto}
 @media (max-width:999px), (max-aspect-ratio:9999/10000){
   .hp-row{grid-template-columns:34px minmax(0,1fr) 18px;padding:10px 12px 10px 16px;gap:4px 10px}
   .hp-sent{grid-column:1/-1;padding-left:44px;font-size:13.5px}
diff --git a/proto_src/console4/tab2.css b/proto_src/console4/tab2.css
index bb3a863..e40ba8b 100644
--- a/proto_src/console4/tab2.css
+++ b/proto_src/console4/tab2.css
@@ -45,7 +45,6 @@
   display:grid;place-items:center;color:var(--ink-0);transition:transform 120ms var(--ease-in),opacity 180ms var(--ease-in)}
 .mk-ring:not([data-nodata="1"]):is(:hover,:focus-visible,.is-aim) .mkr-trk{stroke:var(--ink-0);stroke-opacity:.88;stroke-width:2.2}
 .mk-ring svg{width:100%;height:100%;display:block;overflow:visible}
-.mk-ring > .flag{left:0;top:0}
 .mk-rn{position:absolute;inset:0;display:grid;place-items:center;font:600 19px/1 var(--f-num);
   font-variant-numeric:tabular-nums;color:var(--ink-0);pointer-events:none}
 
diff --git a/proto_src/console4/tab3.css b/proto_src/console4/tab3.css
index feda8f5..2946684 100644
--- a/proto_src/console4/tab3.css
+++ b/proto_src/console4/tab3.css
@@ -165,8 +165,7 @@
 .gt-modal-root .gt-mid{display:grid;grid-template-columns:minmax(0,1.35fr) minmax(0,1fr);gap:var(--gap);align-items:start}
 .gt-modal-root .gt-scroll{overflow-x:auto;padding:0 16px}
 .gt-modal-root .gt-qt td{white-space:nowrap}
-.gt-modal-root .gt-qt td.gt-qn{position:relative;white-space:normal;padding-left:18px;min-width:180px}
-.gt-modal-root .gt-flagn{display:flex;flex-wrap:wrap;align-items:center;gap:6px 10px;margin:10px 16px 0;font:400 13px/1.5 var(--f-body);color:var(--ink-1)}
+.gt-modal-root .gt-qt td.gt-qn{position:relative;white-space:normal;min-width:180px}
 .gt-modal-root .gt-pts{padding:12px 0 6px}
 .gt-modal-root .gt-pts > h3{margin:0 16px 6px;font:600 15px/1.3 var(--f-ko);color:var(--ink-0)}
 .gt-modal-root .gt-pts > .note,.gt-modal-root .gt-pts > .live{margin:4px 16px 10px}
diff --git a/proto_src/console4/tab4.css b/proto_src/console4/tab4.css
index 976dde4..c5c159d 100644
--- a/proto_src/console4/tab4.css
+++ b/proto_src/console4/tab4.css
@@ -80,7 +80,6 @@
   transition:transform 120ms var(--ease-in)}
 .cvp-dia{position:absolute;left:-3px;top:-7px;width:7px;height:7px;border:1px solid transparent;background:transparent;transform:rotate(45deg);
   transition:transform 120ms var(--ease-in)}
-.cvp-flg{position:absolute;top:2px;left:50%;width:6px;height:6px;margin-left:-3px;background:var(--red);clip-path:polygon(50% 0,100% 100%,0 100%)}
 .cvp-bar{position:relative;display:flex;align-items:flex-end;width:var(--bw,20px);height:var(--ph,14px);transform-origin:center bottom;backface-visibility:hidden}
 .cvs-box{display:flex;flex-direction:column;width:100%;height:100%}
 .cvs-box.is-empty{border:1px dashed var(--ink-2)}
@@ -251,7 +250,6 @@
 :is(.cv-modal-root,#print-root) .cv-t td.cv-n{position:relative}
 :is(.cv-modal-root,#print-root) .cv-t td.cv-n .nm{font:600 14px/1.35 var(--f-ko);color:var(--ink-0);word-break:keep-all}
 :is(.cv-modal-root,#print-root) .cv-t td.cv-n .sub{margin-left:6px;font:400 13px/1 var(--f-body);color:var(--ink-2);white-space:nowrap}
-:is(.cv-modal-root,#print-root) .cv-t td.cv-n .flag{left:-6px;top:0}
 @media (min-width:1280px){
   #data-modal .cv-tw:has(.cv-t.is-compact-orgs){overflow-x:hidden;margin:0 8px;padding:0 0 6px}
   #data-modal .cv-t.is-compact-orgs{width:100%;min-width:0;table-layout:fixed}
@@ -357,7 +355,6 @@
 .cvp-slot.is-mob-row:hover,.cvp-slot.is-mob-row:focus-visible{background:var(--hover)}
 .cvp-slot.is-mob-row.is-sel{box-shadow:inset 3px 0 0 var(--red);padding-left:8px;background:var(--hover)}
 .cvh-nm-wrap{display:flex;align-items:center;gap:5px;min-width:0}
-.cvh-flg{width:7px;height:7px;flex:none;background:var(--red);clip-path:polygon(50% 0,100% 100%,0 100%)}
 .cvp-slot.is-mob-row .cvp-lbl{position:static;transform:none;max-width:none;white-space:normal;word-break:keep-all;overflow:visible;font:600 13.5px/1.32 var(--f-ko);color:var(--ink-0)}
 .cvh-bar-col{display:flex;flex-direction:column;align-items:stretch;gap:3px;min-width:0}
 .cvp-slot.is-mob-row .cvp-bar{width:100%;height:12px;display:block}
diff --git a/proto_src/console4/tab5.css b/proto_src/console4/tab5.css
index 5c98c76..58bb64b 100644
--- a/proto_src/console4/tab5.css
+++ b/proto_src/console4/tab5.css
@@ -48,7 +48,6 @@
 :is(#view-insight,#print-root) .ins-m{display:flex;flex-wrap:wrap;align-items:center;gap:4px 6px;padding:0 40px 10px 0}
 :is(#view-insight,#print-root) .ins-hd{margin:-4px 0 10px;padding:0 40px 0 0;font:400 13px/1.5 var(--f-body);color:var(--ink-1);word-break:keep-all}
 :is(#view-insight,#print-root) .ins-cau{display:flex;flex-wrap:wrap;align-items:center;gap:4px 8px;color:var(--ink-0)}
-#view-insight .ins-it > .flag,#view-insight .ins-rg > .flag{left:0;top:0}
 
 /* 비교 요약지에 추가 체크(누르는 자리 40px) */
 #view-insight .ins-ckw{display:inline-flex}
@@ -124,8 +123,6 @@
 .ins-card .icd-a{margin:0 0 4px;font:400 14px/1.6 var(--f-body);color:#E8EAEB;word-break:keep-all}
 .ins-card .icd-l{display:inline-block;min-width:64px;margin-right:6px;font:600 13px/1.6 var(--f-ko);color:#AEB5BC;vertical-align:0}
 .ins-card .icd-w{margin:0 0 4px;font:400 13px/1.55 var(--f-body);color:#C3C8CD}
-.ins-card .icd-f{margin:2px 0 0}
-.ins-card .flag-t{color:#FF8A85}
 .ins-card .tag{color:#E8EAEB;border-color:rgba(255,255,255,.45)}
 .ins-card .icd-nb{margin:0;padding:0 0 0 16px;font:400 13px/1.6 var(--f-body);color:#C3C8CD}
 .ins-card .icd-nb li{margin:0 0 2px;word-break:keep-all}
@@ -151,8 +148,6 @@
 .icd-measure .ins-card .icd-q,.icd-measure .ins-card .icd-a,#print-root .ins-card .icd-q,#print-root .ins-card .icd-a{margin-bottom:0;font-size:11px;line-height:1.4}
 .icd-measure .ins-card .icd-l,#print-root .ins-card .icd-l{min-width:44px;font-size:9.5px;line-height:1.4}
 .icd-measure .ins-card .icd-w,#print-root .ins-card .icd-w{font-size:10px;line-height:1.35}
-.icd-measure .ins-card .icd-f,#print-root .ins-card .icd-f{margin:0}
-.icd-measure .ins-card .flag-t,#print-root .ins-card .flag-t{font-size:10px}
 .icd-measure .ins-card .tag,#print-root .ins-card .tag{height:auto;min-height:0;padding:0 3px;font-size:8.5px;line-height:1.15;vertical-align:baseline}
 .icd-measure:has(.ins-card[data-multi-org="1"]) .ph,#print-root:has(.ins-card[data-multi-org="1"]) .ph{padding-bottom:3px;margin-bottom:5px;line-height:1.3}
 .icd-measure .ins-card[data-multi-org="1"],#print-root .ins-card[data-multi-org="1"]{padding:4px 2px 1px}
@@ -170,7 +165,6 @@
 @media print{
   #print-root .ins-card .icd-qa{border-color:#ccc}
   #print-root .ins-card .sec{border-color:#999}
-  #print-root .ins-card .flag-t .tri i{background:#000}
 }
 
 /* 좁은 화면 */
```

## 부록 B. 캡처 스크립트 `proto_src/guide/shoot.py`

새 파일로 저장하고 커밋합니다. Playwright 와 Pillow(webp 지원)가 필요합니다. 저장소 루트에서 `python proto_src/guide/shoot.py`로 실행합니다.

```python
"""실무 활용 가이드의 그림 13장을 지금 분석 화면에서 다시 찍는다(요청 61).

저장소 루트에서 실행한다. 외부 요청 없이 file:// 로 분석 화면 파일만 연다. 그림마다 새 브라우저 창(1520x950, 배율 1)에서
애니메이션을 끄고(App.set({ motion: 'off' })) 화면 상태를 만든 뒤 PNG 로 찍어 webp 로 저장하고, 핀이 가리키는 요소의 실제 위치로
핀 상자(퍼센트)를 계산해 가이드 화면의 coords 형식으로 쓴다. 핀 문구는 쓰지 않는다(적용 스크립트가 가이드 화면의 문구를 쓴다).

쓰기:
  python proto_src/guide/shoot.py [--html site/proto/console4.html] [--out out/guide_shots] [--only guide_01_home_overview,...]
산출물(--out 폴더):
  <그림 이름>.png, <그림 이름>.webp   그림 13장
  coords.json   {그림 이름: {width, height, webp_bytes, png_bytes, pins: [{num, box: {x, y, w, h, cx, cy}, target}]}},
                guide_06_zones(guide_06_insight_talk 그림 위의 구역 상자, webp_bytes 와 png_bytes 는 null)
  values.json   핀 문구에 들어가는 수치를 화면에서 읽은 값
  errors.json   페이지 오류, 콘솔 오류, 외부 요청
마지막 행: "그림 N장, 핀 N개, 찾지 못한 핀 N, 페이지 오류 N"
"""
import argparse
import asyncio
import json
from pathlib import Path

VW, VH = 1520, 950
WEBP_QUALITY = 85

# 관계 그래프(캔버스)가 다 그려졌는지
GRAPH_READY = ("() => { const cv = document.getElementById('gr-tensor-canvas'); const d = window.App && App.graphDebugState ? "
               "App.graphDebugState() : null; return !!(cv && d && d.ready && !d.morphing && !d.camTweening); }")
# 담보별 연결에서 이름이 같은 L2 표준담보 노드의 화면 좌표
GRAPH_NODE_XY = ("(name) => { const cv = document.getElementById('gr-tensor-canvas'); const d = App.graphDebugState(); "
                 "const r = cv.getBoundingClientRect(); const n = d.l2.find(x => x.name === name); "
                 "return n ? [r.left + n.tipX, r.top + n.tipY] : null; }")
# 담보 비교 막대(cvp-slot) 가운데 이름표가 같은 것의 화면 좌표
COVER_SLOT_XY = ("(name) => { const e = [...document.querySelectorAll('#z-center .cvp-slot')].find(s => "
                 "((s.querySelector('.cvp-lbl') || {}).textContent || '').trim() === name); if (!e) return null; "
                 "e.scrollIntoView({ block: 'nearest', inline: 'center' }); const r = e.getBoundingClientRect(); "
                 "return [r.left + r.width / 2, r.top + r.height / 2]; }")

COND_PRESET = {'since': 0.25, 'surg': True}   # 통원수술 3개월~1년 전(지도 첫 열)

# 그림마다: 스킨, 상태를 만드는 순서, 핀(번호, 가리키는 요소). 핀의 sel 은 CSS 선택자 목록이고 찾은 요소를 모두 덮는 상자를 쓴다.
#   text: 요소 글자에 이 문자열이 든 것만, text_any: 이 문자열 가운데 하나가 든 것만, first: 첫 요소만,
#   clip: 이 요소의 영역 안으로 자른다, above: 이 요소의 위쪽 끝에서 자른다(아래 패널과 겹치지 않게), pad: 상자를 넓히는 px
SHOTS = [
    {'key': 'guide_01_home_overview', 'state': '첫 화면(전체 요약), 50세 남성, 이력 없음, 기준 종형 2종(간편가입325)',
     'steps': [],
     'pins': [
         (1, {'sel': ['#cond-sum-t']}),
         (2, {'sel': ['#th-cond-btns']}),
         (3, {'sel': ['#home-panel .hm-head']}),
         (4, {'sel': ['#home-panel .hm-desc']}),
         (5, {'sel': ['#home-panel .hm-pils']}),
     ]},
    {'key': 'guide_02_cond_outpatient', 'state': '첫 화면에서 조건 변경 패널을 연 상태, 통원수술 3개월~1년 전(이력 구분 스위치 켬)',
     'steps': [('set', COND_PRESET), ('click', '#cond-sum'), ('wait', 500)],
     'pins': [
         (1, {'sel': ['#cond-body > .cg:nth-child(1) > .cf:nth-child(-n+4)']}),
         (2, {'sel': ['#cond-body > .cg:nth-child(1) > .cf:nth-child(5)']}),
         (3, {'sel': ['#cond-body > .cg:nth-child(2) > .cf:nth-child(2)']}),
         (4, {'sel': ['#home-panel .hm-axis-wrap']}),
     ]},
    {'key': 'guide_03_gate_breakthrough',
     'state': '인수기준 비교 탭, 통원수술 3개월~1년 전, 기준 종형 행의 넷째 단계(수술 포함 여부) 셀 선택(오른쪽 상세 패널에 근거 표시)',
     'steps': [('set', dict(COND_PRESET, tab='gate')), ('wait', 500),
               ('click', '#gt-flow-rows .gtf-row.is-base .gtf-track > .gtf-cell:nth-of-type(4)'), ('wait', 600)],
     'pins': [
         (1, {'sel': ['#gt-flow-rows .gtf-rh'], 'clip': '#z-center'}),
         (2, {'sel': ['#gt-flow-rows .gtf-row .gtf-track > .gtf-cell:nth-of-type(4)'], 'clip': '#z-center', 'pad': 4}),
         (3, {'sel': ['#gt-btn-tbl']}),
         (4, {'sel': ['#z-right']}),
     ]},
    {'key': 'guide_03b_gate_table', 'state': '인수기준 비교 탭의 상세 표 보기 모달(맨 위), 통원수술 3개월~1년 전',
     'steps': [('set', dict(COND_PRESET, tab='gate')), ('wait', 400), ('click', '#gt-btn-tbl'), ('wait', 600)],
     'pins': [
         (1, {'sel': ['#dm-x']}),
         (2, {'sel': ['#dm-body']}),
     ]},
    {'key': 'guide_04_market_matrix', 'state': '고객군과 시장 탭, 갱신 유형 갱신형, 입원 3개월~1년 전 30~80세 고객군(우체국 간편만 가입 가능) 선택',
     'steps': [('set', {'tab': 'market', 'renewal': '갱신'}), ('wait', 400),
               ('click', '#z-center .mk-ring[data-grid-r="2"][data-grid-c="0"]'), ('wait', 500)],
     'pins': [
         (1, {'sel': ['#view-market .mk-ren-box']}),
         (2, {'sel': ['#z-center .mk-ring[data-grid-r="2"][data-grid-c="0"]'], 'pad': 6}),
         (3, {'sel': ['#z-right']}),
         (4, {'sel': ['#mk-btn-rev']}),
     ]},
    {'key': 'guide_05_cover_detail', 'state': '담보 비교 탭, 급부유형 수술, 암 수술비 막대 선택',
     'steps': [('set', {'tab': 'cover'}), ('wait', 400), ('click', '[data-cv-step="수술"]'), ('wait', 500),
               ('click_xy', (COVER_SLOT_XY, '암 수술비')), ('wait', 600)],
     'pins': [
         (1, {'sel': ['[data-cv-step="수술"]']}),
         (2, {'sel': ['#z-center .cvp-slot.is-sel'], 'pad': 4, 'above': '#z-right'}),
         (3, {'sel': ['#z-right']}),
         (4, {'sel': ['#cv-btn-tbl', '#th-act-btns .btn'], 'text_any': ['상세 표 보기', '비교표 복사']}),
     ]},
    {'key': 'guide_05b_cover_table', 'state': '담보 비교 탭의 상세 표 보기 모달(맨 위)',
     'steps': [('set', {'tab': 'cover'}), ('wait', 400), ('click', '#cv-btn-tbl'), ('wait', 600)],
     'pins': [
         (1, {'sel': ['#dm-acts', '#dm-x']}),
         (2, {'sel': ['#dm-body']}),
     ]},
    {'key': 'guide_06_insight_talk', 'state': '영업 인사이트 탭 기본 화면(01 인수기준 차이, 오른쪽 비교 요약지 미리보기)',
     'steps': [('set', {'tab': 'insight'}), ('wait', 600)],
     'pins': [
         (1, {'sel': ['#z-left']}),
         (2, {'sel': ['#z-center']}),
         (3, {'sel': ['#insight-card'], 'clip': '#z-right'}),
         (4, {'sel': ['#z-right .ins-cb']}),
     ],
     'zones': [
         (1, {'sel': ['#top-head']}),
         (2, {'sel': ['#rtabs-wrap']}),
         (3, {'sel': ['#z-left']}),
         (4, {'sel': ['#z-center']}),
         (5, {'sel': ['#z-right']}),
     ]},
    {'key': 'guide_06b_insight_missing', 'state': '영업 인사이트 탭, 분류 목차 05 미보유 담보 선택',
     'steps': [('set', {'tab': 'insight'}), ('wait', 500), ('click_text', ('#z-left .zl-item', '미보유 담보')), ('wait', 600)],
     'pins': [
         (1, {'sel': ['#z-left .zl-item'], 'text': '미보유 담보'}),
         (2, {'sel': ['#z-center']}),
     ]},
    {'key': 'guide_07_graph_cover', 'state': '관계 그래프 탭, 담보별 연결, 보유 그룹별 배치, 암 수술비 노드 선택',
     'steps': [('set', {'tab': 'graph'}), ('waitf', GRAPH_READY), ('wait', 500),
               ('click', '[data-gr-lay="venn"]'), ('wait', 300), ('waitf', GRAPH_READY), ('wait', 500),
               ('click_xy', (GRAPH_NODE_XY, '암 수술비')), ('wait', 400), ('waitf', GRAPH_READY), ('wait', 800)],
     'pins': [
         (1, {'sel': ['#z-left']}),
         (2, {'sel': ['#gr-cam-bar']}),
         (3, {'sel': ['#gr-net']}),
         (4, {'sel': ['#gr-nav-hud']}),
         (5, {'sel': ['#z-right']}),
     ]},
    {'key': 'guide_08a_graph_variant', 'state': '관계 그래프 탭, 종형 구성, 기준 종형 상자 선택',
     'steps': [('set', {'tab': 'graph'}), ('waitf', GRAPH_READY), ('wait', 300),
               ('click', '[data-gr-preset="variant"]'), ('waitf', "() => !!document.getElementById('gr-vt-svg')"), ('wait', 600),
               ('click', '#gr-vt-svg g.gr-vbox'), ('wait', 600)],
     'pins': [
         (1, {'sel': ['#z-left .gr-vt-picker']}),
         (2, {'sel': ['#gr-vt-svg']}),
         (3, {'sel': ['#z-right']}),
     ]},
    {'key': 'guide_08b_graph_news', 'state': '관계 그래프 탭, 시장 동향(이번 주차 통과), 배타적사용권 동향 분류 선택',
     'steps': [('set', {'tab': 'graph'}), ('waitf', GRAPH_READY), ('wait', 300),
               ('click', '[data-gr-preset="news"]'), ('waitf', "() => !!document.getElementById('gr-mk-svg')"), ('wait', 600),
               ('click', '#gr-mk-svg g.gr-v[data-gr-id="MKC:배타적사용권"]'), ('wait', 600)],
     'pins': [
         (1, {'sel': ['#z-left [data-gr-nf]']}),
         (2, {'sel': ['#gr-mk-svg']}),
         (3, {'sel': ['#z-right']}),
     ]},
    {'key': 'guide_09_dark_mode', 'state': '다크 모드 첫 화면(전체 요약)', 'skin': 'dark',
     'steps': [],
     'pins': [
         (1, {'sel': ['#notice-acts']}),
         (2, {'sel': ['#home-panel']}),
     ]},
]

BOX_JS = r"""
([specs, vw, vh]) => specs.map(sp => {
  let els = [];
  for (const s of sp.sel) els.push(...document.querySelectorAll(s));
  els = els.filter((e, i) => els.indexOf(e) === i);
  if (sp.text) els = els.filter(e => (e.textContent || '').includes(sp.text));
  if (sp.text_any) els = els.filter(e => sp.text_any.some(t => (e.textContent || '').includes(t)));
  els = els.filter(e => { const r = e.getBoundingClientRect(); const cs = getComputedStyle(e);
    return r.width > 0 && r.height > 0 && cs.visibility !== 'hidden' && cs.display !== 'none'; });
  if (sp.first) els = els.slice(0, 1);
  let cx0 = 0, cy0 = 0, cx1 = vw, cy1 = vh;
  if (sp.clip) { const c = document.querySelector(sp.clip); if (c) { const r = c.getBoundingClientRect();
    cx0 = Math.max(0, r.left); cy0 = Math.max(0, r.top); cx1 = Math.min(vw, r.right); cy1 = Math.min(vh, r.bottom); } }
  if (sp.above) { const c = document.querySelector(sp.above); if (c) cy1 = Math.min(cy1, c.getBoundingClientRect().top - 2); }
  let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity, n = 0;
  const pad = sp.pad || 0;
  for (const e of els) { const r = e.getBoundingClientRect();
    const a = Math.max(r.left - pad, cx0), b = Math.max(r.top - pad, cy0), c = Math.min(r.right + pad, cx1), d = Math.min(r.bottom + pad, cy1);
    if (c - a < 1 || d - b < 1) continue;
    x0 = Math.min(x0, a); y0 = Math.min(y0, b); x1 = Math.max(x1, c); y1 = Math.max(y1, d); n++; }
  return n ? [x0, y0, x1, y1, n] : null;
})
"""

# 핀 문구의 수치를 화면에서 읽는다(그림을 찍은 상태에서). 키: (그림 이름, 읽는 JS)
VALUES_JS = {
    'guide_02_cond_outpatient': {
        'epost_bases': "() => App.S['기준종형'].length",
    },
    'guide_03_gate_breakthrough': {
        # 기준 종형 행의 넷째 단계(수술 포함 여부) 셀의 aria-label "통과 0/5개사"
        'gate_surg_base': "() => { const c = document.querySelectorAll('.gtf-row.is-base .gtf-cell')[3]; "
                          "const m = (c && (c.getAttribute('aria-label') || '')).match(/통과 (\\d+)\\/(\\d+)/); return m ? m[1] + '/' + m[2] : null; }",
    },
    'guide_03b_gate_table': {
        'gate_compared': "() => { const m = ((document.querySelector('#dm-body .gt-eq') || {}).textContent || '').match(/비교한 종형\\s*(\\d+)/); return m ? +m[1] : null; }",
        'gate_epost_ok': "() => { const m = ((document.querySelector('#dm-body') || {}).textContent || '').match(/우체국\\s*(\\d+)\\s*\\/\\s*(\\d+)/); return m ? [+m[1], +m[2]] : null; }",
    },
    'guide_04_market_matrix': {
        'market_rev': "() => { const m = ((document.querySelector('#tab-market .rt-txt') || {}).textContent || '').match(/개정\\s*(\\d+)/); return m ? +m[1] : null; }",
    },
    'guide_05_cover_detail': {
        # 급부유형 필터 칩의 이름(화면 순서)과 수
        'cover_types': "() => [...document.querySelectorAll('.cv-ov-seg[data-cv-step]')].map(e => e.dataset.cvStep).join('·')",
        'cover_types_n': "() => document.querySelectorAll('.cv-ov-seg[data-cv-step]').length",
    },
    'guide_06b_insight_missing': {
        'insight_missing': "() => { const e = [...document.querySelectorAll('#z-left .zl-item')].find(x => (x.textContent || '').includes('미보유 담보')); "
                           "return e ? +(e.querySelector('.ins-zl-cnt') || {}).textContent : null; }",
    },
}


async def run_steps(pg, steps):
    for kind, arg in steps:
        if kind == 'set':
            await pg.evaluate("(p) => App.set(p)", arg)
        elif kind == 'click':
            await pg.locator(arg).first.click()
        elif kind == 'click_text':
            await pg.locator(arg[0]).filter(has_text=arg[1]).first.click()
        elif kind == 'click_xy':
            xy = await pg.evaluate(arg[0], arg[1])
            if not xy:
                raise RuntimeError(f'요소를 찾지 못함: {arg[1]}')
            await pg.mouse.click(xy[0], xy[1])
        elif kind == 'wait':
            await pg.wait_for_timeout(arg)
        elif kind == 'waitf':
            await pg.wait_for_function(arg, timeout=30000)
        else:
            raise ValueError(kind)


def to_pins(boxes, specs):
    pins, miss = [], []
    for (num, sp), bx in zip(specs, boxes):
        if not bx:
            miss.append(num)
            continue
        x0, y0, x1, y1, n = bx
        x, y, w, h = x0 / VW * 100, y0 / VH * 100, (x1 - x0) / VW * 100, (y1 - y0) / VH * 100
        pins.append({'num': num, 'box': {'x': round(x, 2), 'y': round(y, 2), 'w': round(w, 2), 'h': round(h, 2),
                                         'cx': round(x + w / 2, 2), 'cy': round(y + h / 2, 2)},
                     'target': ', '.join(sp['sel']) + (f" (글자 {sp.get('text')})" if sp.get('text') else '') + f' 요소 {n}개'})
    return pins, miss


async def shoot(args):
    from playwright.async_api import async_playwright
    from PIL import Image
    html = Path(args.html).resolve()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    only = set(filter(None, (args.only or '').split(',')))
    coords, values, errs = {}, {}, []
    n_pins = n_miss = 0
    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        for sh in SHOTS:
            key = sh['key']
            if only and key not in only:
                continue
            skin = sh.get('skin', 'light')
            ctx = await b.new_context(viewport={'width': VW, 'height': VH}, device_scale_factor=1)
            await ctx.add_init_script(f"try{{localStorage.setItem('postlife-c4-skin','{skin}');"
                                      "localStorage.setItem('postlife-c4-motion','off')}catch(e){}")
            pg = await ctx.new_page()
            pg.on('pageerror', lambda e, k=key: errs.append(f'{k} pageerror {e}'))
            pg.on('console', lambda m, k=key: errs.append(f'{k} console {m.text}') if m.type == 'error' else None)
            pg.on('request', lambda r, k=key: errs.append(f'{k} external {r.url}')
                  if not r.url.startswith(('file:', 'data:', 'blob:')) else None)
            await pg.goto(html.as_uri())
            await pg.wait_for_function("() => !!(window.App && App.state)", timeout=30000)
            await pg.wait_for_timeout(600)
            await pg.evaluate("() => App.set({ motion: 'off' })")
            await run_steps(pg, sh['steps'])
            await pg.mouse.move(2, VH - 2)   # 호버 표시가 남지 않게 아래쪽 끝(바닥 안내 행)으로 옮긴다
            await pg.wait_for_timeout(400)
            if key.startswith('guide_07'):
                await pg.wait_for_function(GRAPH_READY, timeout=30000)
                await pg.wait_for_timeout(300)
            png = out / f'{key}.png'
            await pg.screenshot(path=str(png))
            boxes = await pg.evaluate(BOX_JS, [[sp for _, sp in sh['pins']], VW, VH])
            pins, miss = to_pins(boxes, sh['pins'])
            for k, js in VALUES_JS.get(key, {}).items():
                values[k] = await pg.evaluate(js)
            webp = out / f'{key}.webp'
            Image.open(png).convert('RGB').save(webp, 'WEBP', quality=WEBP_QUALITY, method=6)
            coords[key] = {'width': VW, 'height': VH, 'webp_bytes': webp.stat().st_size, 'png_bytes': png.stat().st_size,
                           'state': sh['state'], 'pins': pins}
            n_pins += len(pins); n_miss += len(miss)
            line = f'{key}: 핀 {len(pins)}개' + (f', 찾지 못한 핀 {miss}' if miss else '')
            if sh.get('zones'):
                zb = await pg.evaluate(BOX_JS, [[sp for _, sp in sh['zones']], VW, VH])
                zpins, zmiss = to_pins(zb, sh['zones'])
                coords['guide_06_zones'] = {'width': VW, 'height': VH, 'webp_bytes': None, 'png_bytes': None,
                                            'state': sh['state'], 'pins': zpins}
                n_pins += len(zpins); n_miss += len(zmiss)
                line += f' / guide_06_zones: 핀 {len(zpins)}개' + (f', 찾지 못한 핀 {zmiss}' if zmiss else '')
            print(line)
            await ctx.close()
        await b.close()
    (out / 'coords.json').write_text(json.dumps(coords, ensure_ascii=False, indent=1), encoding='utf-8')
    (out / 'values.json').write_text(json.dumps(values, ensure_ascii=False, indent=1), encoding='utf-8')
    (out / 'errors.json').write_text(json.dumps(errs, ensure_ascii=False, indent=1), encoding='utf-8')
    for e in errs[:20]:
        print(' ', e[:200])
    print('화면에서 읽은 값:', json.dumps(values, ensure_ascii=False))
    n_img = sum(1 for k in coords if k != 'guide_06_zones')
    print(f'그림 {n_img}장, 핀 {n_pins}개, 찾지 못한 핀 {n_miss}, 페이지 오류 {len(errs)}')
    return 1 if (n_miss or errs) else 0


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--html', default='site/proto/console4.html', help='분석 화면 파일(저장소 루트 기준)')
    ap.add_argument('--out', default='out/guide_shots', help='산출 폴더(저장소 밖이나 git 제외 폴더)')
    ap.add_argument('--only', default='', help='찍을 그림 이름(쉼표로 구분). 비우면 13장 전부')
    raise SystemExit(asyncio.run(shoot(ap.parse_args())))


if __name__ == '__main__':
    main()
```

## 부록 C. 적용 스크립트 `proto_src/guide/apply.py`

새 파일로 저장하고 커밋합니다. 표준 라이브러리만 씁니다. `LABELS`는 3-3절의 표이고 부록 D의 `LABELS`와 같아야 합니다. 저장소 루트에서 `python proto_src/guide/apply.py`로 실행합니다.

```python
"""캡처 스크립트(proto_src/guide/shoot.py)의 산출물을 실무 활용 가이드에 넣는다(요청 61).

저장소 루트에서 실행한다. 바꾸는 것은 셋뿐이다.
  1. docs/guide_assets/<그림 이름>.webp 13장(새 그림으로 덮어쓴다)
  2. site/guide/index.html 의 guide-json 안 images(그림 13장의 base64 webp)
  3. 같은 guide-json 안 coords(그림 크기, webp_bytes, png_bytes, 핀 상자). 핀 문구는 기존 문구를 그대로 두고, 아래 LABELS 표에
     있는 핀(화면 수치가 든 문구와 요청 61에서 고친 문구)만 values.json(화면에서 읽은 값)으로 채운 문구로 바꾼다.
guide-json 의 data 와 그 밖의 HTML 은 바이트까지 그대로 둔다(guide-json 은 json.dumps(ensure_ascii=False)로 다시 쓰며,
지금 파일이 이 형식 그대로라 data 부분의 글자는 바뀌지 않는다. 쓰기 전에 확인한다).

쓰기:
  python proto_src/guide/apply.py [--shots out/guide_shots] [--guide site/guide/index.html] [--assets docs/guide_assets] [--check]
  --check 는 쓰지 않고 바뀔 내용만 출력한다.
마지막 행: "그림 N장, 핀 N개, 바꾼 핀 문구 N개"
"""
import argparse
import base64
import json
import sys
from pathlib import Path

OPEN = '<script id="guide-json" type="application/json">'
CLOSE = '</script>'
ZONES = 'guide_06_zones'

# 화면 수치가 든 핀 문구와 요청 61에서 고친 핀 문구. (그림 이름, 핀 번호): 문구 템플릿. {이름} 은 values.json 의 값이다.
# 수치가 아닌 부분은 기존 문구와 같게 두었다. 기존 문구와 다르게 쓴 것은 셋이다.
#   guide_05_cover_detail 1번: 급부유형 목록을 화면의 급부유형 필터 칩(10개)에서 읽는다(기존 문구는 5개만 적었다).
#   guide_06b_insight_missing 1번: 기존 문구의 엠대시를 쉼표로 바꿨다.
#   guide_08b_graph_news 2번: 필터에 따라 보이는 동향 분류 수가 달라 수를 뺐다(기존 문구 "보험사 × 7개 동향 분류 ...").
LABELS = {
    ('guide_02_cond_outpatient', 3): '우체국 기준 종형 선택 ({epost_bases}개 종형 전환)',
    ('guide_03_gate_breakthrough', 1): "당사 간편 {gate_epost_ok[0]}종 '우체국 가입 가능' 통과 배지 열",
    ('guide_03_gate_breakthrough', 2): "4단계 '수술 포함 여부' 관문 (타사 {gate_surg_base} 제한 지점)",
    ('guide_03b_gate_table', 2): '스크롤 시에도 열 머리글이 상단에 고정되는 {gate_compared}개 종형 고지항목 대조표',
    ('guide_04_market_matrix', 4): "'개정과 시장' 버튼 (고정 머리글 표로 직전 대비 개정 {market_rev}건 확인)",
    ('guide_05_cover_detail', 1): '급부유형 {cover_types_n}개({cover_types}) 및 핵심 필터 칩',
    ('guide_06b_insight_missing', 1): "'05 미보유 담보 ({insight_missing}건)' 선택, 타사 2곳 이상 보유, 당사 미보유 개정 후보군",
    ('guide_08b_graph_news', 2): '보험사 × 동향 분류 곡선 네트워크 (분류 클릭 시 소식·발표 보험사 연결선 동시 강조)',
}


def split_guide(html: str):
    a = html.index(OPEN) + len(OPEN)
    b = html.index(CLOSE, a)
    return html[:a], html[a:b], html[b:]


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--shots', default='out/guide_shots', help='캡처 스크립트의 산출 폴더')
    ap.add_argument('--guide', default='site/guide/index.html')
    ap.add_argument('--assets', default='docs/guide_assets')
    ap.add_argument('--check', action='store_true', help='쓰지 않고 바뀔 내용만 출력')
    args = ap.parse_args()
    shots, guide, assets = Path(args.shots), Path(args.guide), Path(args.assets)

    html = guide.read_bytes().decode('utf-8')   # 줄바꿈을 바꾸지 않게 바이트로 읽고 쓴다
    head, body, tail = split_guide(html)
    db = json.loads(body)
    if json.dumps(db, ensure_ascii=False) != body:
        sys.exit('guide-json 이 json.dumps(ensure_ascii=False) 형식이 아니라 data 를 바이트까지 지킬 수 없습니다. 멈춥니다')
    new_coords = json.loads((shots / 'coords.json').read_text(encoding='utf-8'))
    values = json.loads((shots / 'values.json').read_text(encoding='utf-8'))
    unread = sorted(k for k, v in values.items() if v in (None, '', []))
    if unread:
        sys.exit(f'화면에서 읽지 못한 값이 있습니다: {unread}. 캡처를 다시 실행합니다')

    keys = list(db['images'])
    if set(new_coords) != set(db['coords']):
        sys.exit(f'그림 목록이 다릅니다: 가이드 {sorted(db["coords"])}, 캡처 {sorted(new_coords)}')
    changed_labels = n_pins = 0
    coords = {}
    for key, old in db['coords'].items():
        new = new_coords[key]
        olds, news = old['pins'], {p['num']: p for p in new['pins']}
        if [p['num'] for p in olds] != sorted(news) or len(olds) != len(news):
            sys.exit(f'{key}: 핀 번호가 다릅니다(가이드 {[p["num"] for p in olds]}, 캡처 {sorted(news)}). '
                     '본문 자료(data)가 핀 순서(pinIdx)로 핀을 가리키므로 핀 수와 순서를 바꾸지 않습니다')
        pins = []
        for p in olds:
            nb = news[p['num']]['box']
            label = p['label']
            if (key, p['num']) in LABELS:
                label = LABELS[(key, p['num'])].format(**values)
                if label != p['label']:
                    changed_labels += 1
                    print(f'  핀 문구 {key} {p["num"]}: {p["label"]} -> {label}')
            pins.append({'num': p['num'], 'label': label, 'box': {k: nb[k] for k in p['box']}})
            n_pins += 1
        ent = dict(old)
        ent['width'], ent['height'] = new['width'], new['height']
        if 'webp_bytes' in old:
            ent['webp_bytes'], ent['png_bytes'] = new['webp_bytes'], new['png_bytes']
        ent['pins'] = pins
        coords[key] = ent

    images = {}
    for key in keys:
        raw = (shots / f'{key}.webp').read_bytes()
        if len(raw) != new_coords[key]['webp_bytes']:
            sys.exit(f'{key}: webp 크기가 coords.json 과 다릅니다')
        images[key] = 'data:image/webp;base64,' + base64.b64encode(raw).decode('ascii')
    out_db = {'images': images, 'coords': coords, 'data': db['data']}
    out_db = {k: out_db[k] for k in db}   # 키 순서를 지금 파일과 같게
    new_body = json.dumps(out_db, ensure_ascii=False)
    if json.dumps(db['data'], ensure_ascii=False) not in new_body:
        sys.exit('data 부분이 바뀌었습니다. 멈춥니다')

    if not args.check:
        for key in keys:
            (assets / f'{key}.webp').write_bytes((shots / f'{key}.webp').read_bytes())
        guide.write_bytes((head + new_body + tail).encode('utf-8'))
    print(f'그림 {len(keys)}장, 핀 {n_pins}개, 바꾼 핀 문구 {changed_labels}개' + (' (--check: 쓰지 않음)' if args.check else ''))


if __name__ == '__main__':
    main()
```

## 부록 D. 점검 스크립트 `out/check61.py`

`out/check61.py`로 저장합니다(git 제외 폴더 `out/`에 두고 커밋하지 않습니다). Playwright 와 Pillow 가 필요합니다. 저장소 루트에서 `python out/check61.py`로 실행합니다.

```python
"""요청 61 검수 점검. 실무 활용 가이드 화면(site/guide/index.html)과 그림 파일(docs/guide_assets)을 점검한다.

저장소 루트에서 실행한다. git 제외 폴더 out/ 에 두고 실행하며 커밋하지 않는다. Pillow 와 Playwright 가 필요하다.
쓰기: python out/check61.py [--base origin/main] [--screen site/proto/console4.html]
  --base   비교 기준 커밋(가이드의 data, 본문 HTML, 핀 수와 순서, 수치가 없는 핀 문구가 이 커밋과 같아야 한다)
  --screen 핀 문구의 화면 수치를 읽을 분석 화면 파일
점검 항목(항목마다 한 행, 실패한 항목은 "실패"로 시작):
  1. guide-json 이 JSON 으로 읽히고 images, coords, data 가 있다
  2. images 가 13장이고 coords 에 같은 13장과 guide_06_zones 가 있다(이름이 기준 커밋과 같다)
  3. images 의 그림마다 docs/guide_assets 의 같은 이름 파일과 바이트가 같다. docs/guide_assets 의 webp 가 이 13장뿐이다
  4. coords 의 width, height 가 실제 그림 크기와 같고 webp_bytes 가 그림 바이트 수와 같다(guide_06_zones 는 guide_06_insight_talk 그림 크기)
  5. 핀 상자 x, y, w, h 가 0~100 안이고(x+w, y+h 도 100 이하) 넓이가 0보다 크다. cx, cy 가 있으면 상자 가운데와 같다
  6. 그림마다 핀 수와 번호 순서가 기준 커밋과 같다(본문 자료 data 가 핀 순서로 핀을 가리킨다)
  7. 화면 수치가 든 핀 문구와 요청 61에서 고친 핀 문구(아래 LABELS)가 화면 자료나 화면에서 읽은 값으로 채운 기대 문구와 같다
  8. LABELS 밖의 핀 문구가 기준 커밋과 같다
  9. data 와 guide-json 밖의 HTML 이 기준 커밋과 바이트까지 같다(줄바꿈 CRLF, LF 차이는 뺀다). docs/실무활용_가이드.md 가 기준 커밋과 같다
 10. 그림 13장이 모두 기준 커밋의 그림과 다르다(새로 찍었다)
 11. 적용 스크립트(proto_src/guide/apply.py)가 있고 그 LABELS 가 이 점검의 LABELS 와 같다
마지막 행: "실패 N"
"""
import argparse
import ast
import asyncio
import base64
import io
import json
import re
import string
import subprocess
from pathlib import Path

OPEN = '<script id="guide-json" type="application/json">'
CLOSE = '</script>'
GUIDE = 'site/guide/index.html'
ASSETS = Path('docs/guide_assets')
ZONES = 'guide_06_zones'
COND = {'since': 0.25, 'surg': True}

# 화면 수치가 든 핀 문구와 요청 61에서 고친 핀 문구의 기대 문구 템플릿(적용 스크립트 proto_src/guide/apply.py 의 LABELS 와 같다).
# {이름} 은 아래 data_values(화면 자료 파일)와 screen_values(분석 화면)에서 따로 읽은 값으로 채운다.
LABELS = {
    ('guide_02_cond_outpatient', 3): '우체국 기준 종형 선택 ({epost_bases}개 종형 전환)',
    ('guide_03_gate_breakthrough', 1): "당사 간편 {gate_epost_ok[0]}종 '우체국 가입 가능' 통과 배지 열",
    ('guide_03_gate_breakthrough', 2): "4단계 '수술 포함 여부' 관문 (타사 {gate_surg_base} 제한 지점)",
    ('guide_03b_gate_table', 2): '스크롤 시에도 열 머리글이 상단에 고정되는 {gate_compared}개 종형 고지항목 대조표',
    ('guide_04_market_matrix', 4): "'개정과 시장' 버튼 (고정 머리글 표로 직전 대비 개정 {market_rev}건 확인)",
    ('guide_05_cover_detail', 1): '급부유형 {cover_types_n}개({cover_types}) 및 핵심 필터 칩',
    ('guide_06b_insight_missing', 1): "'05 미보유 담보 ({insight_missing}건)' 선택, 타사 2곳 이상 보유, 당사 미보유 개정 후보군",
    ('guide_08b_graph_news', 2): '보험사 × 동향 분류 곡선 네트워크 (분류 클릭 시 소식·발표 보험사 연결선 동시 강조)',
}


def split(html):
    a = html.index(OPEN) + len(OPEN)
    b = html.index(CLOSE, a)
    return html[:a], html[a:b], html[b:]


def git_show(ref, path):
    return subprocess.run(['git', 'show', f'{ref}:{path}'], capture_output=True, check=True).stdout


def data_values():
    """화면 자료 파일에서 계산하는 기대값"""
    S = json.loads(Path('proto_src/console4/sales.json').read_text(encoding='utf-8'))
    base = S['기준종형'][0]['종형ID']   # 화면의 첫 기준 종형(core.js 의 BASES[0])
    pair = [p for p in S['개정변동']['짝'] if p['후'] == base]
    return {
        'epost_bases': str(len(S['기준종형'])),
        'market_rev': str(sum(p['신설'] + p['변경'] + p['종료'] for p in pair)) if pair else None,
        'insight_missing': str(S['기준별'][base]['분류집계'].get('개정 검토 후보')),
    }


async def screen_values(html):
    """분석 화면에서 읽는 기대값(인수기준 비교 탭은 통원수술 3개월~1년 전, 담보 비교 탭은 기본 조건. 1520x950)"""
    from playwright.async_api import async_playwright
    out = {}
    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        ctx = await b.new_context(viewport={'width': 1520, 'height': 950})
        await ctx.add_init_script("try{localStorage.setItem('postlife-c4-motion','off')}catch(e){}")
        pg = await ctx.new_page()
        await pg.goto(Path(html).resolve().as_uri())
        await pg.wait_for_function("() => !!(window.App && App.state)", timeout=30000)
        await pg.wait_for_timeout(600)
        await pg.evaluate("(p) => App.set(p)", dict(COND, tab='gate'))
        await pg.wait_for_timeout(500)
        lab = await pg.evaluate("() => { const c = document.querySelectorAll('.gtf-row.is-base .gtf-cell')[3]; return c ? c.getAttribute('aria-label') : ''; }")
        m = re.search(r'수술 포함 여부: 통과 (\d+/\d+)', lab or '')
        out['gate_surg_base'] = m.group(1) if m else None
        await pg.locator('#gt-btn-tbl').first.click()
        await pg.wait_for_timeout(600)
        txt = await pg.evaluate("() => (document.querySelector('#dm-body') || {}).textContent || ''")
        m = re.search(r'비교한 종형\s*(\d+)', txt)
        out['gate_compared'] = m.group(1) if m else None
        m = re.search(r'우체국\s*(\d+)\s*/\s*(\d+)', txt)
        out['gate_epost_ok'] = [int(m.group(1)), int(m.group(2))] if m else None
        # 담보 비교 탭의 급부유형 필터 칩(화면 순서)
        pg2 = await ctx.new_page()
        await pg2.goto(Path(html).resolve().as_uri())
        await pg2.wait_for_function("() => !!(window.App && App.state)", timeout=30000)
        await pg2.wait_for_timeout(600)
        await pg2.evaluate("(p) => App.set(p)", {'tab': 'cover'})
        await pg2.wait_for_timeout(500)
        types = await pg2.evaluate("() => [...document.querySelectorAll('.cv-ov-seg[data-cv-step]')].map(e => e.dataset.cvStep)")
        out['cover_types'] = '·'.join(types) if types else None
        out['cover_types_n'] = len(types) if types else None
        await b.close()
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--base', default='origin/main')
    ap.add_argument('--screen', default='site/proto/console4.html')
    args = ap.parse_args()
    from PIL import Image
    fails, lines = [], []

    def ok(cond, msg):
        lines.append(('' if cond else '실패 ') + msg)
        if not cond:
            fails.append(msg)

    # 줄바꿈(CRLF, LF) 차이는 비교에서 뺀다(Windows 의 git 설정에 따라 작업 폴더의 줄바꿈이 다를 수 있다)
    raw = Path(GUIDE).read_bytes().decode('utf-8').replace('\r\n', '\n')
    base_raw = git_show(args.base, GUIDE).decode('utf-8').replace('\r\n', '\n')
    head, body, tail = split(raw)
    bhead, bbody, btail = split(base_raw)
    try:
        db = json.loads(body)
        ok(all(k in db for k in ('images', 'coords', 'data')), '1. guide-json 파싱, images/coords/data 있음')
    except Exception as e:   # noqa: BLE001
        ok(False, f'1. guide-json 파싱 오류: {e}')
        print('\n'.join(lines)); print(f'실패 {len(fails)}'); return
    bdb = json.loads(bbody)
    imgs, coords = db['images'], db['coords']
    names = list(bdb['images'])
    ok(len(imgs) == 13 and set(imgs) == set(names), f'2. images {len(imgs)}장, 이름이 기준 커밋과 같음')
    ok(set(coords) == set(names) | {ZONES}, f'2. coords {len(coords)}개(그림 13장과 {ZONES})')

    blobs = {}
    for k in names:
        if k not in imgs:
            continue
        pre, b64 = imgs[k].split(',', 1)
        blobs[k] = base64.b64decode(b64)
        f = ASSETS / f'{k}.webp'
        ok(pre == 'data:image/webp;base64' and f.exists() and f.read_bytes() == blobs[k], f'3. {k}: images 와 {f} 바이트 같음')
    extra = sorted(p.name for p in ASSETS.glob('*.webp') if p.stem not in names)
    ok(not extra, f'3. docs/guide_assets 의 webp 가 13장뿐임' + (f'(그 밖의 파일 {extra})' if extra else ''))

    for k, c in coords.items():
        src = 'guide_06_insight_talk' if k == ZONES else k
        if src not in blobs:
            continue
        w, h = Image.open(io.BytesIO(blobs[src])).size
        ok(c.get('width') == w and c.get('height') == h, f'4. {k}: coords 크기 {c.get("width")}x{c.get("height")}, 그림 {w}x{h}')
        if k != ZONES:
            ok(c.get('webp_bytes') == len(blobs[k]), f'4. {k}: webp_bytes {c.get("webp_bytes")}, 그림 {len(blobs[k])}바이트')
        bad = []
        for p in c.get('pins', []):
            b = p.get('box') or {}
            x, y, bw, bh = (b.get(t) for t in ('x', 'y', 'w', 'h'))
            good = all(isinstance(v, (int, float)) for v in (x, y, bw, bh)) and 0 <= x <= 100 and 0 <= y <= 100 \
                and bw > 0 and bh > 0 and x + bw <= 100.01 and y + bh <= 100.01
            if good and 'cx' in b:
                good = abs(b['cx'] - (x + bw / 2)) < 0.02 and abs(b['cy'] - (y + bh / 2)) < 0.02
            if not good:
                bad.append(p.get('num'))
        ok(not bad, f'5. {k}: 핀 상자 {len(c.get("pins", []))}개 범위 안' + (f'(벗어난 핀 {bad})' if bad else ''))
        bp = bdb['coords'].get(k, {}).get('pins', [])
        ok([p.get('num') for p in c.get('pins', [])] == [p['num'] for p in bp], f'6. {k}: 핀 번호 순서 기준 커밋과 같음')

    vals = data_values()
    vals.update(asyncio.run(screen_values(args.screen)))
    checked = set()
    for (k, n), tpl in LABELS.items():
        checked.add((k, n))
        p = next((p for p in coords.get(k, {}).get('pins', []) if p.get('num') == n), None)
        got = p.get('label') if p else None
        fields = [f.split('[')[0] for _, f, _, _ in string.Formatter().parse(tpl) if f]
        unread = [nm for nm in fields if vals.get(nm) in (None, '', [])]
        want = None if unread else tpl.format(**vals)
        ok(want is not None and got == want,
           f'7. {k} {n}번 핀 문구 ' + (f'기대값을 읽지 못함 {unread}' if unread else
                                       ('기대 문구와 같음' if got == want else f'"{got}", 기대 "{want}"')))
    diff_lab = []
    for k, c in coords.items():
        bl = {p['num']: p['label'] for p in bdb['coords'].get(k, {}).get('pins', [])}
        for p in c.get('pins', []):
            if (k, p.get('num')) not in checked and bl.get(p.get('num')) != p.get('label'):
                diff_lab.append(f'{k} {p.get("num")}')
    ok(not diff_lab, '8. LABELS 밖의 핀 문구가 기준 커밋과 같음' + (f'(다른 핀 {diff_lab})' if diff_lab else ''))

    ok(json.dumps(db['data'], ensure_ascii=False) == json.dumps(bdb['data'], ensure_ascii=False), '9. data 가 기준 커밋과 같음')
    ok(head == bhead and tail == btail, '9. guide-json 밖의 HTML 이 기준 커밋과 바이트까지 같음')
    md = 'docs/실무활용_가이드.md'
    ok(Path(md).read_bytes().replace(b'\r\n', b'\n') == git_show(args.base, md).replace(b'\r\n', b'\n'), f'9. {md} 가 기준 커밋과 같음')
    same = [k for k in names if k in blobs and blobs[k] == base64.b64decode(bdb['images'][k].split(',', 1)[1])]
    ok(not same, f'10. 그림 {len(names) - len(same)}/{len(names)}장이 기준 커밋과 다름' + (f'(그대로인 그림 {same})' if same else ''))

    ap_py = Path('proto_src/guide/apply.py')
    ap_labels = None
    if ap_py.exists():
        for node in ast.parse(ap_py.read_text(encoding='utf-8')).body:
            if isinstance(node, ast.Assign) and any(getattr(t, 'id', '') == 'LABELS' for t in node.targets):
                ap_labels = ast.literal_eval(node.value)
    ok(ap_labels == LABELS, f'11. {ap_py} 의 LABELS 가 이 점검의 LABELS 와 같음'
       + ('' if ap_py.exists() else '(파일 없음)'))

    print('\n'.join(lines))
    print('기대값:', json.dumps(vals, ensure_ascii=False))
    print(f'실패 {len(fails)}')


if __name__ == '__main__':
    main()
```
