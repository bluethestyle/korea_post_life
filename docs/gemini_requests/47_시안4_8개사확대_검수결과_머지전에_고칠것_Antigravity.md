# 요청 47. 분석 화면 8개사 확대 PR 검수 결과: 머지 전에 고칠 것 (Antigravity 개발 에이전트용)

**실행 순서: 이 문서는 요청 45(같은 보장금액 기준 구역)와 요청 46(보험료 구역)보다 먼저 실행합니다.** 요청 44(8개사 확대 화면 보완)의 검수 보완이고, 45와 46은 이 문서의 PR이 머지된 뒤에 시작합니다.

요청 44에 따라 올라온 PR "요청 44: 분석 화면 8개사 확대의 화면 보완"(18번, 브랜치 `antigravity/orgs8-screen`, 커밋 `701b6ff`)을 메인 세션이 `main`(커밋 `db5b325`)과 합친 사본에서 재현으로 검수했습니다.

- 통과한 것: 합치기는 충돌 없이 됐고, 합친 파일은 스크립트 재빌드 결과와 바이트까지 같습니다. 전체 테스트 1,690 통과, 용어 검사 0건입니다. PR이 고쳤다고 한 다섯 가지(요약지에 담는 타사, 담보 비교 안내 문장 중복, 인수기준 비교 표 접기, 관계 그래프의 교보생명 앵커, 치료 단계 표 각주)는 8개사 테스트 빌드에서 모두 확인했습니다. 9개 해상도 조건에서 가로 오버플로, 잘린 패널, 콘솔 오류, 외부 요청이 모두 0입니다.
- 머지를 막은 것: 3개사 화면의 관계 그래프가 기본 상태 밖에서 달라진 것(2절 1번)과, 8개사 화면의 관계 그래프에서 회사 이름표가 하단 조작 바에 가려지거나 빠지는 것(2절 2번)입니다.
- 함께 반영할 것: 관계 그래프의 은유 표현을 실무 용어로 바꾸는 일(2절 3번, PR 글의 문구 요청을 메인 세션이 승인)과 인수기준 비교 표의 접힘 상태(2절 4번)입니다.
- 이 문서의 수치는 Claude 쪽 서버에서 Playwright(Chromium)로 측정했습니다. 3개사 화면은 `origin/main` 빌드와 합친 사본의 빌드를, 8개사 화면은 요청 44의 1절 방법으로 만든 테스트 빌드(2026-12-02 14:18 스냅샷)를 열었습니다. 코드 행 번호는 PR 브랜치(`origin/antigravity/orgs8-screen`)의 파일 기준입니다.

## 사람이 할 일

Antigravity에 이 지시를 넣습니다.

> `git fetch origin` 뒤 `git switch antigravity/orgs8-screen` 으로 PR 18 의 브랜치로 가서 `git merge origin/main` 을 한 다음, `docs/gemini_requests/47_시안4_8개사확대_검수결과_머지전에_고칠것_Antigravity.md` 를 읽고 2절의 번호 차례대로 고쳐 같은 브랜치에 푸시하고 PR 18 에 결과를 적는다. 한도가 다하면 거기까지 푸시하고 기록한다.

---

## 0. 출발 브랜치와 넘기는 방법

1. `git fetch origin` 뒤 기존 브랜치 `antigravity/orgs8-screen`으로 갑니다. 로컬 브랜치가 원격보다 뒤에 있으면 `git pull --ff-only`로 맞춥니다. 새 PR을 열지 않고 PR 18에 커밋을 더합니다.
2. 먼저 `git merge origin/main`으로 `main`을 받아 그 위에서 작업합니다. PR을 올린 뒤로 `main`의 화면 자료와 스키마가 바뀌었습니다(2026-12-02 14:18 주간 마감 자료 반영). 검수 때 합친 사본은 충돌이 없었습니다. 이미 푸시한 커밋을 다시 쓰지 않도록 리베이스가 아니라 머지로 합칩니다.
   - 자료 파일과 빌드 산출물은 손으로 합치지 않습니다. 충돌이 나면 원본(`tab4.src.js` 등)의 충돌만 풀고 `python proto_src/console4/gen_cover.py --assemble`로 `tab4.js`를 다시 조립한 뒤 `python proto_src/console4/build.py`로 `site/proto/console4.html`을 재빌드합니다. 충돌이 없어도 머지 뒤에 이 두 명령을 실행해 결과가 달라지면 그 결과를 커밋합니다.
   - 머지 뒤 `python -m pytest -q`를 한 번 실행해 머지 자체로 깨진 것이 없는지 먼저 봅니다(메인 세션의 합친 사본에서 1,690 통과).
3. 끝나면 같은 브랜치에 푸시합니다. `main`에 직접 푸시하지 않습니다.
4. 한도가 다하면 그때까지 고친 것을 커밋해 푸시하고, PR 18의 글과 `docs/antigravity_log.md`에 어디까지 했는지와 남은 번호를 적습니다.

## 1. 8개사 테스트 빌드와 비교용 빌드

- 8개사 테스트 빌드는 요청 44의 1절(`docs/gemini_requests/44_시안4_8개사확대_화면보완_Antigravity.md`, `with8.py`와 세 단계 명령)대로 저장소 밖 `out/console4_8.html`에 만듭니다. 자료가 14:18 스냅샷으로 바뀌어 둘째 단계 마지막 줄의 포인트 수는 요청 44에 적힌 값과 다를 수 있습니다. 기준 종형은 10개입니다.
- 3개사 비교 기준(고치기 전 `main`의 화면)은 `git show origin/main:site/proto/console4.html > out/main3.html`로 저장합니다. 작업 중에 `origin/main`이 다시 바뀌면 받아서 다시 저장합니다.
- 2절 3번(문구 교체)을 한 뒤의 비교 기준은 5절 3항의 방법으로 만듭니다.

## 2. 고칠 것 (번호 차례대로)

화면의 기준 해상도는 사무용 모니터 1920x1080, 1600x900, 1366x768, 1280x800이고, 낮은 높이 1280x600, 1366x650과 터치 기기 조건(`tests/test_console4_build.py`의 화면 높이 테스트 조건: `has_touch=True`, `is_mobile=True`)도 봅니다.

**작업 차례**: 1번, 2번, 4번을 먼저 고쳐 1번의 끝내는 기준(3개사 캔버스 캡처가 `main`과 같음)을 확인하고 커밋합니다. 그다음 3번(문구 교체)을 합니다. 3번은 관계 그래프 캔버스에 그리는 글자도 바꾸므로, 3번 뒤에는 1번의 기준을 5절 3항의 비교용 빌드로 다시 확인합니다.

### 1번. 3개사 화면의 관계 그래프가 기본 상태 밖에서 달라진 것 (머지 전 필수)

- **조건과 기대**: 요청 44의 2절 4번은 3개사 빌드의 관계 그래프 탭이 고치기 전과 같아야 한다고 정했습니다. PR 기록에도 "3개사 분기는 100% 보존"이라고 적혀 있습니다.
- **실제**: 3개사 화면은 1920x1080에서 기본 상태와 보유 그룹 배치(지금 이름 "교집합 성좌")의 세 시점은 `main`과 캔버스 캡처가 바이트까지 같지만, 다음 상태에서 달라집니다(기준 종형 `EPOST_P500130_099c2b`로 측정).
  - 1920x1080: 초점 버튼 셋(L1 기관, L2 성좌, L3 계보), 대분류 분포 배치(지금 이름 "별자리 돔")의 측면 계층 시점, 생손보 비교 배치(지금 이름 "업권 스펙트럼")의 측면 계층 시점.
  - 380x800: 기본 상태를 포함해 13개 상태 가운데 12개(대분류 분포 배치의 입체 등각 시점만 같음).
- **원인으로 보이는 코드 세 곳** (모두 회사 수와 관계없이 바뀌었습니다):
  1. 초점 버튼의 카메라 값(`tab6.js` 4770~4808행 `setFocusZone`)과, 초점 밖 계층을 흐리게 하는 처리(3698~3704행 `fzSpot`, `zoneMul`. 이 값을 쓰는 곳은 3716행, 3735~3738행의 번들 그리기와 3932, 3940, 3953행의 노드 투명도)입니다. `main`에는 초점 밖 계층을 흐리게 하는 처리가 없습니다. 카메라 값은 다음과 같습니다(W는 캔버스 폭, 괄호는 1920x1080에서 W 약 925px일 때의 값).

     | 버튼 | `main` yaw / pitch / zoom / panX | PR yaw / pitch / zoom / panX |
     | --- | --- | --- |
     | L1 기관 | -0.22 / 0.22 / 1.28 / W x 0.16 (148) | -0.58 / 0.18 / 1.18 / W x 0.12 (111) |
     | L2 성좌 | -0.34 / 0.25 / 1.38 / W x 0.02 (19) | -0.92 / 0.16 / 1.14 / 0 |
     | L3 계보 | -0.46 / 0.16 / 1.30 / -W x 0.17 (-158) | -0.56 / 0.14 / 1.18 / -W x 0.13 (-121) |

     3개사 1920x1080에서 L2 초점 화면이 측면에 가깝게 눌려, 그룹 이름표 "한화생명, 삼성화재만 보유 (32)"가 보이지 않습니다. 캔버스 픽셀 차이는 L1 기관 132,617픽셀, L2 성좌 139,132픽셀입니다. `setFocusZone` 첫 줄의 조건도 `main`의 `tensor.focusZone === zone`에서 `!zone || tensor.focusZone === zone`으로 바뀌었습니다.
  2. 좁은 화면의 회사 이름표 방향 규칙(4205~4209행 `pref`)이 `main`의 `trackIdx`를 보던 식(`nd.y3 < 0 ? (nd.trackIdx === 1 ? 'top' : 'bot') : (nd.trackIdx === 1 ? 'bot' : 'top')`)에서 `nd.y3 < 0 ? 'top' : 'bot'`으로 바뀌었습니다. `multiL1`(4192행)은 380 폭의 개요 상태(`narrowOverview`)에서 3개사에도 참이라 이 규칙이 3개사에 적용됩니다. 380x800 기본 상태에서 삼성화재 이름표 상자(캔버스 좌표)가 `main` [119, 243, 174, 263]에서 PR [157, 289, 212, 309]로, 노드 위에서 아래로 옮겨졌습니다.
  3. 대분류 분포 배치와 생손보 비교 배치의 프리즘 밑점(3909~3911행 `nd._xBase`)이 `main`의 `lay.layoutMode === 'venn' ? xBase : lerp(xBase, xTip, morphU)`에서 측면 시점 가중(`sideW`)을 쓰는 식으로 바뀌었습니다. 픽셀 차이는 프리즘 줄기 부분으로 작지만(대분류 분포 측면 714픽셀) 결과가 다릅니다.
- **고치는 방향**: 새 동작을 다기관 조건으로 한정합니다. 조건은 이 PR이 다른 곳에서 이미 쓴 것(`nP >= 3`, 또는 `lay.l1.length >= 4`)과 같은 것을 씁니다. 회사가 셋 이하(3개사 화면은 모든 기준 종형에서 맞붙는 종형 2개, `nP = 2`, 회사 노드 3개)이면 위 세 곳이 `main`과 같은 값과 결과를 내게 합니다. 카메라 값은 회사 수에 따라 두 벌을 두고, 3개사에서는 초점 밖 계층을 흐리게 하는 처리(`zoneMul`과 번들의 `fzSpot` 분기)가 작동하지 않게 합니다. 위 세 곳 말고도 3개사 캡처가 다른 곳이 나오면 같은 방식으로 한정합니다.
- **끝내는 기준**: 3개사 화면에서 기준 종형 10개, 1920x1080, 1366x768, 380x800, 상태 13개(기본 상태, 초점 버튼 셋, 배치 셋과 시점 버튼 셋(입체 등각, 정면 평면, 측면 계층)의 조합 9개)에서 관계 그래프 캔버스 캡처의 SHA-256이 `main`과 같습니다(5절 1항의 스크립트, `canvas` 모드). 8개사 화면에서는 이 PR이 의도한 다기관 동작(초점 버튼의 새 카메라 값과 흐리게 하는 처리 등)이 그대로 남습니다.

### 2번. 8개사 화면의 관계 그래프에서 회사 이름표가 가려지거나 빠지는 것 (머지 전 필수)

- **실제 1 (조작 바에 가림)**: 8개사 빌드, 1366x768, 관계 그래프 탭(담보별 연결)에서 삼성화재 이름표가 하단 조작 바(`#gr-nav-hud`, `.gr-nav-hud`. 초점 버튼과 회전 버튼이 있는 줄)에 가려집니다. 기준 종형 10개와 배치 셋 모두에서 나타납니다. 이름표 상자 안 15개 확인 지점(5절 1항) 가운데 삼성화재는 10개, 메리츠화재는 3개가 조작 바 아래입니다(메리츠화재는 경계가 맞닿는 정도). 캔버스 좌표로 삼성화재 이름표 [274, 390, 329, 410], 조작 바 [268, 397, 734, 428]입니다. 1920x1080, 1600x900, 1280x800에서는 없습니다.
- **실제 2 (낮은 높이에서 빠짐)**: 1280x600과 터치 조건 1280x680(둘 다 캔버스 693x353)에서 회사 노드는 8개인데 회사 이름표는 7개만 그려지고 삼성화재가 빠집니다. 같은 조건에서 메리츠화재 이름표는 15개 확인 지점 가운데 6개가 조작 바 아래입니다. PR의 `graph_check.py`를 `--sizes 1280x600`으로 실행하면 상태 30개 가운데 10개가 `labels`로 실패합니다(`l1_label_missing`). 기본 해상도 목록(1307행, `1920x1080,1600x900,1366x768,1280x800`)에 낮은 높이가 없어 기본 실행에서는 통과로 보였습니다.
- **원인으로 보이는 코드**: 이름표 자리를 고르는 `pushLabel`(4154행)이 `tryPlaceCanvasLabel(placed, nodeObs, W, H, ...)`로 캔버스 안에서 다른 이름표와 노드만 피하고, 캔버스 위에 겹쳐 놓인 조작 바의 영역은 피하지 않습니다. 회사 이름표 후보(4210~4215행)를 다 써도 자리가 없으면 `null`을 돌려주고 이름표를 그리지 않습니다.
- **고치는 방향**:
  1. 회사가 4곳 이상일 때, 조작 바의 영역(`#gr-nav-hud`의 `getBoundingClientRect()`를 캔버스 좌표로 바꾼 상자, 여백 몇 px 포함)을 이름표 배치의 장애물에 넣습니다. 3개사 화면은 1번의 기준대로 바뀌지 않아야 하므로 이 처리도 다기관 조건으로 한정합니다.
  2. 회사 이름표가 모두 그려지게 합니다. 회사 이름표를 다른 이름표보다 먼저 배치하거나, 후보 반지름과 방향을 넓히거나, 낮은 높이에서 회사 노드 배치를 조작 바 위로 올리는 방법 등이 있습니다. 글자 크기는 줄이지 않습니다.
  3. `graph_check.py`를 보강합니다.
     - 기본 해상도(`--sizes`)에 1280x600과 1366x650을 더합니다.
     - 터치 조건 1280x680을 검사할 수 있게 합니다(예: `--touch-sizes 1280x680` 옵션. 터치 조건은 `br.new_context(viewport=..., has_touch=True, is_mobile=True)`로 연 페이지여야 하므로 지금의 `br.new_page(viewport=...)`와 따로 엽니다). 기본 실행에 포함합니다.
     - 회사 이름표가 캔버스 위의 다른 요소에 가려지는지 검사(예: `l1_label_covered`)를 더합니다. 방법은 5절 1항의 `labels` 모드와 같습니다(캔버스를 화면 안으로 스크롤한 뒤 이름표 상자 안 확인 지점에서 `document.elementFromPoint`가 캔버스인지). 기존 `l1_label_missing`(275~278행)처럼 회사가 4곳 이상일 때만 세고, 0이 아니면 `labels` 실패로 올립니다.
- **참고 (이번에 고치지 않음)**: 3개사 화면에도 `main`부터 삼성화재 이름표의 일부(15개 확인 지점 가운데 2~6개)가 조작 바와 겹치는 곳이 있습니다(1366x768, 1280x600, 1366x650, 터치 조건 1280x680). 3개사 화면은 1번의 기준대로 이번에 바꾸지 않으므로 고치지 않고, 위 가림 검사도 회사 4곳 이상일 때만 셉니다. 이 건은 메인 세션이 따로 판단합니다.
- **끝내는 기준**:
  1. 8개사 테스트 빌드에서 기준 종형 10개, 배치 셋, 해상도 1920x1080, 1600x900, 1366x768, 1280x800, 1280x600, 1366x650, 터치 조건 1280x680에서 회사 이름표가 회사 노드 수(8개)만큼 그려지고, 가려진 확인 지점이 0입니다(5절 1항의 `labels` 모드에서 실패 0).
  2. 보강한 `graph_check.py`의 기본 실행이 8개사 빌드에서 실패 0, 3개사 화면에서 실패 0입니다.
  3. 1번의 끝내는 기준을 그대로 지킵니다.

### 3번. 관계 그래프의 은유 표현을 실무 용어로 (이 PR에 함께 반영)

PR 글의 문구 요청 2번(관계 그래프 은유 표현)을 메인 세션이 승인했습니다. 문구 표(`core.js`의 `COPY`)의 **값만** 바꿉니다. 키 이름, 코드 안의 변수 이름과 주석은 바꾸지 않아도 됩니다.

- **확정 문구** (메인 세션이 정한 것이니 그대로 씁니다). PR 글에는 `grGroupLayout`, `grEdgeModeBundle`이라는 키가 적혀 있지만 PR 브랜치의 `core.js`에는 그런 키가 없어, 실제 키로 바로잡아 적습니다.

  | 키 (`core.js` 행) | 지금 값 | 바꿀 값 |
  | --- | --- | --- |
  | `grBarCatLay` (1080) | 성좌 배치 | 담보 배치 |
  | `grLayVenn` (1073) | 교집합 성좌 | 보유 그룹별 |
  | `grLayConst` (1074) | 별자리 돔 | 대분류 분포 |
  | `grLaySpec` (1075) | 업권 스펙트럼 | 생손보 비교 |
  | `grBundleOn` (1071) | 광섬유 번들 | 경로 번들 |
  | `grLgBundle` (977) | 보유(광섬유 번들) | 보유(경로 번들) |

  "연결 광섬유"라는 값은 PR 브랜치의 `core.js`에 없습니다. 화면에 보이는 문구에서 이 말이 나오면 "연결선"으로 바꿉니다.
- **같은 은유가 남은 다른 문구**: 성좌, 별자리, 광섬유, 돔, 스펙트럼이 화면에 보이는 다른 문구(버튼, 범례, 해설, 도움말, `title` 속성, `aria-label`)에 남아 있으면 같은 방식으로 바꿉니다. PR 브랜치의 `core.js`에서 찾은 키와 권장 문구는 아래와 같습니다. 그대로 쓰고, 화면에서 잘리거나 문장이 어색하면 PR 글의 "문구 요청"에 적습니다. 초점 버튼 표기도 대상입니다.

  | 키 (`core.js` 행) | 지금 값 | 권장 값 |
  | --- | --- | --- |
  | `grNavFocusL2` (1096) | L2 성좌 | L2 담보 |
  | `grLayerL2` (1129) | L2 교집합 담보 성좌 | L2 보유 그룹별 담보 |
  | `grLayerL2Const` (1130) | L2 보급률 별자리 돔 | L2 대분류 분포 |
  | `grLayerL2Spec` (1131) | L2 업권 편향 스펙트럼 | L2 생손보 비교 |
  | `grLgPrismGold` (1146) | 금색 성좌(단독 보유 / 우위 포함) | 금색 담보(단독 보유 / 우위 포함) |
  | `grLgPrismRed` (1147) | 적색 성좌(타사만 보유 기회) | 적색 담보(타사만 보유 기회) |
  | `grLgPrismSlate` (1148) | 슬레이트 성좌(공통 보유) | 슬레이트 담보(공통 보유) |
  | `grLgFiber` (1149) | 광섬유 번들 곡선 | 경로 번들 곡선 |
  | `grLineBundle` (1033) | 광섬유 번들 곡선 (업권과 보장 대분류 수렴) | 경로 번들 곡선 (업권과 보장 대분류 수렴) |
  | `grPresetCoverSub` (868) | 회사 종형 궤도, 교집합 담보 성좌, 특약 계보의 3층 입체 비교 | 회사 종형 궤도, 보유 그룹별 담보, 특약 계보의 3층 입체 비교 |
  | `grCenterDesc` (361) | 담보별 교집합 성좌와 궤도 광섬유 번들, 종형 구성과 시장 동향 구조로 상품과 담보, 시장 흐름을 탐색합니다. | 담보별 보유 그룹과 경로 번들, 종형 구성과 시장 동향 구조로 상품과 담보, 시장 흐름을 탐색합니다. |
  | `grNetEvBody` (999) | 표준담보나 교집합 성좌, 회사 종형, 대분류 허브를 클릭하면 궤도 광섬유 계보와 타사별 비교 결과를 확인할 수 있습니다. | 표준담보나 보유 그룹, 회사 종형, 대분류 허브를 클릭하면 특약 계보 연결선과 타사별 비교 결과를 확인할 수 있습니다. |

  이번 대상은 위 다섯 말입니다. "궤도"만 들어간 키(`grWpLifeOrbit`, `grWpNonlifeOrbit`, `grLayerL1`, `grPrismHead` 등)는 그대로 둡니다. `tab6.js` 안에 화면에 보이는 문자열로 직접 적힌 은유는 PR 브랜치 기준으로 찾지 못했습니다(3행 주석뿐). 다른 탭 파일과 `tpl.html`에서도 찾아보고, 있으면 같은 방식으로 바꿉니다.
- **3개사 화면**: 이 문구 변경은 3개사 화면에도 적용되므로, 이 항목만은 3개사 화면이 달라지는 것을 허용합니다. 달라지는 것은 글자뿐이어야 합니다(5절 3항으로 확인).
- **기록**: 바꾼 키와 앞뒤 값을 `docs/antigravity_log.md`에 표로 남깁니다(위 두 표에 없는 키를 바꿨으면 그것도).
- **끝내는 기준**:
  1. 빌드한 3개사 화면과 8개사 빌드의 관계 그래프 탭에서 화면에 보이는 글자(innerText, `title`, `aria-label`, 그리고 캔버스에 그리는 글자가 있으면 그 문구 표 값)에 성좌, 별자리, 광섬유, 돔, 스펙트럼이 0건입니다.
  2. 새 문구가 네 해상도와 380 폭에서 잘리거나 겹치지 않고(버튼 안 말줄임 포함), 가로 오버플로 0입니다.
  3. `python proto_src/console4/terms_check.py --built` 0건.
  4. 3개사 화면이 5절 3항의 비교용 빌드와 캔버스 캡처까지 같습니다.

### 4번. 인수기준 비교 표의 접힘 상태 (이 PR에 함께 반영)

- **실제**: 네 자리 고지 유형 그룹의 접힘 상태가 변수 하나(`tab3.js` 138행 `fold4Open`)로 유지됩니다. 한 번 펼치거나(968행의 토글), 네 자리 유형 행을 선택하면(204행) 다른 기준 종형으로 바꿔도 펼친 채로 남습니다. 새로 열면 기본이 접힘이라 요청 44의 끝내는 기준에는 영향이 없었습니다.
- **고치는 방향**: 기준 종형(`c.baseId`)이 바뀌면 `fold4Open`을 기본(접힘, `false`)으로 되돌립니다. 예: 마지막으로 그린 기준 종형 ID를 변수에 두고, 표를 그릴 때 값이 다르면 `fold4Open = false`로 한 뒤 204행의 규칙(기준 종형의 유형이 그룹 안이거나 선택한 행이 네 자리 유형이면 펼침)을 적용합니다.
- **끝내는 기준**: 8개사 빌드에서 그룹을 펼친 뒤 다른 기준 종형으로 바꾸면 그룹이 접힌 상태(보이는 행 17행 이하)로 나옵니다. 같은 기준 종형 안에서는 펼친 상태가 유지됩니다. 3개사 화면의 인수기준 비교 탭은 고치기 전과 같습니다.

## 3. 확인했고 그대로 두는 것

아래는 요청 44에 없던 변경이지만 메인 세션이 확인했고 그대로 둡니다. 되돌리지 않습니다.

- 인쇄와 A4 측정에서 범위 표시 태그의 글자 크기를 인쇄용 크기(8.5px, `tab5.css` 152행)로 맞춘 것과 다기관 요약지의 줄 간격 조정. 인쇄 규칙이 빠져 화면 크기로 측정되던 것을 맞춘 것으로 보고 받아들입니다.
- 8개사 화면에 보유 그룹별 배치(지금 이름 "교집합 성좌") 버튼을 허용한 것(`tab6.js` 872행, 1026행). 8개사 10개 기준 종형, 1920과 1366에서 노드 겹침, 이름표 겹침, 회사 이름표 누락이 0이었습니다.
- 요약지 소제목의 연속 중복 제거(`tab5.js` 310행 부근). 3개사 요약지 글자는 바뀌지 않았습니다.
- 요청 44에 없던 문구 키 `gtFlowFoldPeersTpl: '타사 {n}개사'`.
- 비교 타사를 직접 선택했을 때 3개사 화면에도 "요약지에 담은 타사" 줄이 나오는 것.

## 4. 참고: 메인 세션(자료 쪽)이 따로 할 일

- 비교 요약지의 포인트 문장(자료의 `카드질문`, 예: "한화생명, 현대해상, KB라이프생명 등 7개사에는 ~가 있던데요")과 헤더("비교 기준: 7개사 상품 7개 / 구조 상이: …")에 요약지에 담지 않은 회사가 남습니다. 이 문장은 자료에서 오므로 화면에서 고치지 않습니다. 메인 세션이 자료 쪽에서 요약지에 담는 타사 범위에 맞춘 문장을 준비해 다음 지시서로 넘깁니다. 이 PR에서는 손대지 않습니다.

## 5. 측정 방법

### 5-1. 캔버스 캡처와 회사 이름표 가림 측정 스크립트

아래 스크립트를 저장소 밖의 임시 폴더에 `check47.py`로 저장하고 저장소 루트에서 실행합니다. Playwright(Chromium)가 필요합니다. 스크립트와 출력은 커밋하지 않습니다. 상태마다 페이지를 새로 열고 애니메이션을 끈(`App.set({ motion: 'off' })`) 뒤 기준 종형을 바꾸고 버튼을 클릭하며, 화면 전환이 끝난 것(`App.graphDebugState()`의 `ready`가 참이고 `morphing`, `camTweening`이 거짓)을 기다려 측정합니다.

- `canvas` 모드: 상태마다 `#gr-tensor-canvas` 요소의 캡처 PNG를 SHA-256으로 기록합니다. 두 빌드의 결과를 비교해 키마다 값이 같은지 봅니다.
- `labels` 모드: 배치 셋에서 회사 노드 수(`App.graphDebugState().l1`), 그려진 회사 이름표 수(`labels` 가운데 `type`이 `l1`), 이름표 상자 안 15개 확인 지점(가로 5, 세로 3, 가장자리 1px 안쪽)에서 `document.elementFromPoint`가 캔버스가 아닌 곳의 수를 셉니다. 측정 전에 캔버스를 화면 안으로 스크롤합니다(낮은 높이에서는 페이지가 스크롤됩니다).

```python
"""관계 그래프의 캔버스 캡처 SHA-256 과 회사 이름표 가림을 측정한다.
쓰기: python check47.py <HTML> <결과 JSON> [canvas|labels] [해상도,...] [기준 종형 수]
  canvas: 기준 종형마다 13개 상태의 캔버스 캡처 SHA-256 (3개사 화면을 main 과 비교할 때)
  labels: 기준 종형마다 배치 셋에서 회사 노드 수, 회사 이름표 수, 가려진 이름표 (8개사 화면)
  해상도 끝에 t 를 붙이면 터치 조건(has_touch, is_mobile)이다. 예: 1280x680t
  기준 종형 수를 주면 앞에서 그 수만 본다(시험 실행용). 생략하면 전부.
"""
import asyncio, hashlib, json, sys
from pathlib import Path
from playwright.async_api import async_playwright

HTML, OUT = sys.argv[1], sys.argv[2]
MODE = sys.argv[3] if len(sys.argv) > 3 else 'canvas'
SIZES = (sys.argv[4] if len(sys.argv) > 4 else '1920x1080,1366x768,380x800').split(',')
LIMIT = int(sys.argv[5]) if len(sys.argv) > 5 else None
URL = Path(HTML).resolve().as_uri() + '#t=graph'
READY = "() => { const d = window.App && App.graphDebugState ? App.graphDebugState() : null; return !!(d && d.ready && !d.morphing && !d.camTweening); }"
LAYS = ['venn', 'constellation', 'spectrum']
CAMS = ['iso', 'front', 'side']
if MODE == 'canvas':
    STATES = [('default', [])] + [(f'zone_{z}', [f'[data-gr-focus-zone="{z}"]']) for z in ('l1', 'l2', 'l3')] \
        + [(f'{l}_{c}', [f'[data-gr-lay="{l}"]', f'[data-gr-cam="{c}"]']) for l in LAYS for c in CAMS]
else:
    STATES = [(l, [f'[data-gr-lay="{l}"]']) for l in LAYS]
COVER = """() => {
  const cv = document.getElementById('gr-tensor-canvas');
  cv.scrollIntoView({block: 'center'});
  const cr = cv.getBoundingClientRect();
  const d = App.graphDebugState();
  const labels = (d.labels || []).filter(l => l.type === 'l1').map(l => {
    const [x0, y0, x1, y1] = l.box; let hit = 0; const by = new Set();
    for (let i = 0; i < 5; i++) for (let j = 0; j < 3; j++) {
      const x = cr.left + x0 + 1 + (x1 - x0 - 2) * i / 4, y = cr.top + y0 + 1 + (y1 - y0 - 2) * j / 2;
      const e = document.elementFromPoint(x, y);
      if (e !== cv) { hit++; by.add(e ? ((e.closest('[id]') || {}).id || e.tagName) : 'outside'); }
    }
    return {org: l.text.split(' | ')[0], covered: hit, by: [...by]};
  });
  return {nodes: d.l1.length, labels};
}"""


async def open_state(ctx, base, sels):
    pg = await ctx.new_page()
    await pg.goto(URL)
    await pg.wait_for_function("() => window.App && App.S", timeout=60000)
    await pg.evaluate("() => App.set({ motion: 'off' })")
    await pg.evaluate("(b) => App.set({ base: b })", base)
    await pg.wait_for_function(READY, timeout=60000)
    for s in sels:
        await pg.evaluate("(s) => document.querySelector(s).click()", s)
        await pg.wait_for_timeout(400)
        await pg.wait_for_function(READY, timeout=60000)
    await pg.wait_for_timeout(800)
    return pg


async def main():
    res = {}
    fails = 0
    async with async_playwright() as p:
        br = await p.chromium.launch()
        for sz in SIZES:
            touch = sz.endswith('t')
            w, h = map(int, sz.rstrip('t').split('x'))
            ctx = await br.new_context(viewport={'width': w, 'height': h}, has_touch=touch, is_mobile=touch)
            pg = await ctx.new_page()
            await pg.goto(URL)
            await pg.wait_for_function("() => window.App && App.S", timeout=60000)
            bases = await pg.evaluate("() => Object.keys(App.S['기준별'])")
            await pg.close()
            for base in bases[:LIMIT]:
                for name, sels in STATES:
                    pg = await open_state(ctx, base, sels)
                    key = f'{sz}|{base}|{name}'
                    if MODE == 'canvas':
                        png = await pg.locator('#gr-tensor-canvas').screenshot()
                        res[key] = hashlib.sha256(png).hexdigest()
                    else:
                        r = await pg.evaluate(COVER)
                        bad = [x for x in r['labels'] if x['covered']]
                        ok = len(r['labels']) == r['nodes'] and not bad
                        fails += 0 if ok else 1
                        res[key] = {'nodes': r['nodes'], 'labels': len(r['labels']), 'covered': bad, 'ok': ok}
                        if not ok:
                            print(key, '노드', r['nodes'], '이름표', len(r['labels']), '가림', bad)
                    await pg.close()
            await ctx.close()
        await br.close()
    Path(OUT).write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding='utf-8')
    print(f'상태 {len(res)}개' + (f', 실패 {fails}개' if MODE == 'labels' else '') + f' -> {OUT}')


asyncio.run(main())
```

실행 예(`<임시 폴더>`는 스크립트를 저장한 곳):

```bash
# 1번: 3개사 화면을 main 과 비교 (상태 390개씩, 시간이 걸립니다)
python <임시 폴더>/check47.py out/main3.html out/c_main3.json canvas
python <임시 폴더>/check47.py site/proto/console4.html out/c_branch3.json canvas
python -c "import json; a=json.load(open('out/c_main3.json')); b=json.load(open('out/c_branch3.json')); d=[k for k in a if a[k]!=b.get(k)]; print(len(a), '개 가운데 다른 것', len(d), d[:20])"
# 2번: 8개사 빌드의 회사 이름표
python <임시 폴더>/check47.py out/console4_8.html out/l_8.json labels 1920x1080,1600x900,1366x768,1280x800,1280x600,1366x650,1280x680t
```

Claude 쪽에서 PR 브랜치를 `main`과 합친 사본으로 시험 실행한 출력입니다(기준 종형 앞 1~2개만).

```
# canvas 모드, 기준 종형 EPOST_P500130_099c2b, main 과 합친 사본의 비교
1920x1080: 다른 것 zone_l1, zone_l2, zone_l3, constellation_side, spectrum_side (나머지 8개 같음)
380x800:   다른 것 12개 (constellation_iso 만 같음)
# labels 모드, 8개사 빌드, 기준 종형 2개
1366x768|EPOST_P500130_099c2b|venn 노드 8 이름표 8 가림 [메리츠화재 3, 삼성화재 10 (gr-nav-hud)]
1280x600|EPOST_P500130_099c2b|venn 노드 8 이름표 7 가림 [메리츠화재 6 (gr-nav-hud)]
1280x680t|EPOST_P500130_099c2b|venn 노드 8 이름표 7 가림 [메리츠화재 6 (gr-nav-hud)]
상태 18개, 실패 18개
```

고친 뒤에는 `canvas` 비교에서 다른 것 0개, `labels` 모드에서 실패 0개여야 합니다.

### 5-2. 확인 명령

1. `tab4.src.js`를 고쳤으면 `python proto_src/console4/gen_cover.py --assemble`, 그다음 `python proto_src/console4/build.py`로 3개사 화면을 재빌드하고 결과를 커밋합니다. 다시 빌드해도 `git status`가 깨끗해야 합니다.
2. `python proto_src/console4/graph_check.py`(보강한 기본 실행): 3개사 화면 실패 0. 8개사 빌드는 `python proto_src/console4/graph_check.py --html out/console4_8.html --out out/graph_check_8.json`: 실패 0. 상태 수와 실패 수를 기록에 적습니다.
3. `python proto_src/console4/shoot.py <폴더>`(3개사)와 `python proto_src/console4/shoot.py <폴더> "" --html out/console4_8.html`(8개사): 요청 44의 5절 3항의 해상도와 조건에서 가로 오버플로 0px, 콘솔 오류 0, 외부 요청 0, 잘린 패널 0.
4. `python proto_src/console4/terms_check.py --built`: 0건.
5. `python -m pytest -q`: 실패 0. 통과 수를 기록에 적습니다(메인 세션의 합친 사본에서 1,690 통과).
6. 3개사 화면의 다른 탭(전체 요약, 시장 동향, 인수기준, 담보 비교, 영업 인사이트)은 지금 PR 상태와 같아야 합니다(1920x1080, 1366x768). 이번 수정은 관계 그래프 탭, 인수기준 비교 표의 접힘 상태, 3번의 문구만 바꿉니다.

### 5-3. 문구 교체(3번) 뒤의 3개사 비교용 빌드

3번은 캔버스에 그리는 글자도 바꾸므로, 3번을 한 뒤에는 `main`에 같은 문구 변경만 적용한 빌드와 비교합니다.

```bash
git worktree add out/main_base origin/main
# out/main_base/proto_src/console4/core.js 의 COPY 에서 2절 3번에서 바꾼 키의 값만 같은 글자로 바꾼다(다른 줄은 건드리지 않는다)
python proto_src/console4/build.py out/main3_copy.html --src out/main_base/proto_src/console4
python <임시 폴더>/check47.py out/main3_copy.html out/c_main3_copy.json canvas
```

브랜치의 3개사 화면과 `out/main3_copy.html`의 `canvas` 결과가 모두 같고, 관계 그래프 탭의 innerText 차이가 바꾼 문구뿐이면 됩니다. 확인이 끝나면 `git worktree remove out/main_base`로 지웁니다.

## 6. 수정할 수 있는 파일과 금지 파일

요청 44의 4절과 같습니다.

- 수정 가능: `proto_src/console4/core.js`(문구 표 `COPY`의 값 교체와 요약지 타사 계산), `tab3.js`(표식 밖의 손으로 쓴 코드만), `tab3.css`, `tab4.src.js`(고친 뒤 `gen_cover.py --assemble`로 `tab4.js` 재조립), `tab4.css`, `tab5.js`, `tab5.css`, `tab6.js`, `tab6.css`, `style.css`, `graph_check.py`, `shoot.py`(측정 항목을 더할 때만), 빌드 산출물 `site/proto/console4.html`(`build.py`로만), 기록 `docs/antigravity_log.md`.
- 수정 금지: 화면 자료(`proto_src/console4/*.json`, `tab3.js`의 자료 줄, `tab4.js`는 손으로 고치지 않음), `proto_src/graph/`, `proto_src/deck/`, `proto_src/form/`, `src/`, `scripts/`, `tests/`, `data/`, `docs/`(기록 파일 제외), `presentation_animation/`, `site/`의 다른 파일, `src/postlife/config.py`의 `SCREEN_ORGS`와 `SITE_ORGS`.
- 글자 크기를 줄여서 겹침이나 가림을 피하지 않습니다. 새 색을 들이지 않습니다.

## 7. 기록과 PR 글

- `docs/antigravity_log.md`의 "요청 44" 절 아래에 "2026-12-0X 요청 47: 8개사 확대 PR 검수 결과 보완" 절을 더합니다. 이전 절은 지우지 않습니다.
  - 건별로 고치기 전과 후의 측정값(1번은 `canvas` 비교에서 다른 상태 수, 2번은 해상도별 회사 이름표 수와 가려진 이름표 수), 고친 방법, 고친 파일.
  - 3번에서 바꾼 키와 앞뒤 값의 표.
  - 5절 확인 결과(빌드, `graph_check.py`의 상태 수와 실패 수, `shoot.py`, 용어 검사, 테스트 통과 수).
  - 요청 44 절의 틀린 두 곳을 바로잡습니다: `summaryPeerIds(bid, s)`는 실제로 `summaryPeerIds(s)`이고, "3개사 빌드 nP <= 2 분기는 100% 보존"은 이번 1번 수정 뒤의 측정 결과로 고쳐 적습니다.
- PR 18의 글(또는 댓글)에 위 요약, 이 문서와 다르게 한 것과 이유, "데이터 요청"과 "문구 요청"(있으면)을 적습니다.
