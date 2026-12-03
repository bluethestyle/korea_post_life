# 요청 50. 관계 그래프 생손보 비교 배치 PR 검수 결과: 머지 전에 고칠 것 (Antigravity 개발 에이전트용)

**한 줄 요약**: PR 20(브랜치 `antigravity/graph-fountain`)의 디자인(생손보 비교 배치의 위아래 축을 회사 배치와 맞춘 것, 담보 계층의 네 단 깊이 배치, 장식선)은 사용자 지시이므로 그대로 두고, 검수에서 측정으로 확인한 누락과 겹침 다섯 건과 PR 19(보장금액 비교 구역)의 고정 열 배경 한 건을 같은 브랜치에서 고친다.

- PR 20은 사용자가 Antigravity에 직접 지시한 일입니다. 축 방향, 네 단 깊이 배치, 장식선(링과 세로선)은 바꾸지 않습니다. 이 문서는 그 디자인 안에서 생긴 누락과 겹침만 다룹니다.
- PR 19(보장금액 비교 구역, 요청 45)는 검수 뒤 `main`에 머지했습니다(커밋 `a823960`). 검수에서 나온 고정 열 배경 결함 한 건을 이 브랜치에서 별도 커밋으로 고칩니다(2절 6번).
- 측정은 Claude 쪽 서버에서 Playwright(Chromium)로 했습니다. PR 20은 `main`(커밋 `73865e3`, PR 19 머지 전)과 합친 사본에서 검수했습니다. 코드 행 번호는 그 사본의 `proto_src/console4/tab6.js` 기준입니다. PR 19는 `tab6.js`를 고치지 않았으므로 `origin/main`을 머지한 뒤에도 행 번호는 같습니다. `tab4.css` 행 번호는 지금 `origin/main` 기준입니다.
- 관계 그래프 배치를 회사 수와 화면 크기에서 계산하는 일(요청 48)은 이 문서의 범위가 아닙니다. 요청 48은 이 PR이 머지된 뒤 Claude가 행 번호와 기준값을 다시 맞춰 냅니다.

## 2026-12-03 오후에 바뀐 전제 (먼저 읽기)

이 문서를 쓴 뒤 `main`이 바뀌었습니다(커밋 `310c191`: 표준담보 매핑의 화면 반영, 대표 급부 규칙 보완). 아래 네 가지만 바꿔 읽고, 나머지는 그대로 따릅니다.

1. **담보 수가 이미 늘었습니다.** `origin/main`을 머지하고 다시 빌드하면 기본 기준 종형(우체국 2종(간편가입325))의 담보 비교 행이 84개가 아니라 171개입니다. 2절 4번이 말한 "담보가 약 170개일 때"가 이제 지금 자료의 기본 빌드입니다. 그래서 4번의 미리보기 빌드(5절 1항의 `make_preview_snapshot.py` 명령)는 만들지 않아도 되고, 4번의 끝내는 기준 2와 3은 지금 자료의 8개사 빌드에서 확인합니다.
2. **이 문서에 적힌 측정값은 담보 84개 화면의 값입니다.** 머지 뒤에는 값이 달라집니다. 고치기 전에 `check50.py`로 main 코드 빌드(`origin/main`의 `site/proto/console4.html`)와 머지한 직후에 다시 빌드한 브랜치 빌드를 먼저 측정해 기록에 적고, 끝내는 기준의 "main 코드 빌드 이하"는 그 값과 비교합니다. 2절 2번의 끝내는 기준 2(8개사 1920x1080의 여덟 상태에서 L2 제목 누락 0)는 main 코드 빌드에서 0일 때만 0이고, 아니면 main 코드 빌드 이하입니다.
3. **`graph_check.py`의 "실패 0"은 "main 코드 빌드와 같은 실패 항목만"으로 바꿉니다**(2절 1번의 끝내는 기준 4, 6절의 확인 2항). 지금 `main`의 8개사 기본 실행은 상태 280개 가운데 1개가 실패합니다. 종형 구성 단계의 항목 3개입니다: `variant|EPOST_P500129_8dba92:org_code`, `cover:org_code`(문장 "KB라이프에는 있고 우체국에는 없는 담보입니다"의 "KB"를 기관코드로 읽는 도구 오탐), `variant|HANWHALIFE_2597_3c2dbb:crossings>80`(종형 구성 보기의 선 교차). 셋 다 이 문서의 범위가 아니므로 고치지 않습니다. `node_overlap` 실패는 지금 0이고 0을 유지합니다.
4. **머지 충돌은 한 곳입니다.** `git merge origin/main`에서 내용이 충돌하는 파일은 `docs/antigravity_log.md`뿐입니다(두 절을 모두 남김). `site/proto/console4.html`은 자동으로 합쳐지지만 그대로 쓰지 않고 `python proto_src/console4/build.py`로 다시 빌드한 결과를 커밋합니다. 화면 자료(`proto_src/console4/*.json`, `tab4.js`, `proto_src/graph/graph.json`)는 PR 20이 고치지 않았으므로 `main`의 것이 그대로 들어옵니다.

## 사람이 할 일

Antigravity에 이 지시를 넣습니다.

> `git fetch origin` 뒤 `git switch antigravity/graph-fountain` 으로 PR 20 의 브랜치로 가서 `git merge origin/main` 을 한 다음, `docs/gemini_requests/50_시안4_관계그래프_생손보축_검수결과_머지전에_고칠것_Antigravity.md` 를 읽고 2절의 번호 차례대로 고쳐 같은 브랜치에 푸시하고 PR 20 에 결과를 적는다. 한도가 다하면 거기까지 푸시하고 기록한다.

---

## 0. 출발 브랜치와 넘기는 방법

1. `git fetch origin` 뒤 기존 브랜치 `antigravity/graph-fountain`으로 갑니다. 로컬 브랜치가 원격보다 뒤에 있으면 `git pull --ff-only`로 맞춥니다. 새 PR을 열지 않고 PR 20에 커밋을 더합니다.
2. 먼저 `git merge origin/main`으로 `main`을 받습니다. PR 20을 올린 뒤 `main`에 PR 19가 머지됐습니다(`core.js`, `tab3.js`, `tab4.css`, `tab4.src.js`, `tab4.js`, `docs/antigravity_log.md`, 빌드 산출물). 이미 푸시한 커밋을 다시 쓰지 않도록 리베이스가 아니라 머지로 합칩니다.
   - `docs/antigravity_log.md`가 충돌하면 두 절을 모두 남깁니다.
   - 빌드 산출물(`site/proto/console4.html`)은 손으로 합치지 않습니다. 원본의 충돌만 풀고 `python proto_src/console4/build.py`로 다시 빌드해 그 결과를 커밋합니다. 충돌이 없어도 머지 뒤에 한 번 빌드해 결과가 달라지면 커밋합니다.
   - 머지 충돌은 2026-12-03 오후에 확인했습니다(첫머리 "바뀐 전제" 4번: `docs/antigravity_log.md` 한 곳).
   - 머지 뒤 `python -m pytest -q`를 한 번 실행해 머지 자체로 깨진 것이 없는지 먼저 봅니다.
3. 커밋은 둘 이상으로 나눕니다. 2절 1번부터 5번(관계 그래프)과 2절 6번(PR 19 보완)을 서로 다른 커밋으로 둡니다.
4. 끝나면 같은 브랜치에 푸시합니다. `main`에 직접 푸시하지 않습니다.
5. 한도가 다하면 그때까지 고친 것을 커밋해 푸시하고, PR 20의 글과 `docs/antigravity_log.md`에 어디까지 했는지와 남은 번호를 적습니다.

## 1. 검수에서 확인한 것 (그대로 두는 것)

아래는 검수(Claude)에서 재현으로 확인했고 그대로 둡니다. 되돌리지 않습니다.

| 항목 | 결과 |
| --- | --- |
| 재빌드 | 합친 파일이 스크립트 재빌드 결과와 같음 |
| 자료 파일 | 바뀌지 않음 |
| 용어 검사(`terms_check.py --built`) | 0건 |
| `graph_check.py` | 8개사 상태 266개, 3개사 상태 252개, 모두 실패 0 (main과 같음) |
| 9개 조건(1920x1080, 1600x900, 1366x768, 1280x800, 1280x600, 1366x650, 터치 1280x680, 터치 1024x1366, 터치 380x800) | 가로 오버플로, 잘린 패널, 콘솔 오류, 외부 요청 모두 0 |
| 다른 탭 | 관계 그래프 밖 5개 탭(전체 요약, 시장 동향, 인수기준 비교, 담보 비교, 영업 인사이트)은 1920x1080과 1366x768에서 DOM 글자와 캡처가 바이트까지 같음 |
| 화면 문구 | DOM 문구는 관계 그래프 탭 포함 앞뒤가 같음. `tab6.js`에 새로 들어온 한글은 주석뿐. 캔버스 문구는 문구 표(`t('grSpecAxisLife')`, `t('grDomStarCntTpl')` 등)를 거침 |
| 동작 | 담보 노드와 회사 노드 클릭, 필터 버튼, 배치 버튼, 시점 버튼, 초점 버튼, 드래그 회전, 휠 확대, 초기화 모두 정상, 오류 0 |
| 성능(8개사, 1920x1080) | 정지와 자동 회전 프레임 간격 중앙값 16.7ms(main과 같음). 기본 레이아웃 계산 49~52ms에서 61~65ms |
| 화면 전환 | 배치를 바꿀 때 이전 좌표를 월드 좌표끼리 보간하게 바꾼 것(`prevMap`)은 main의 좌표계 불일치를 고친 개선으로 봄 |

측정으로 확인한 개선:

- **측면 계층 시점의 담보 겹침 감소**(중심 거리가 반지름 합에서 1px 뺀 값보다 작은 쌍, 8개사 보유 그룹별 배치): 1920x1080 63쌍에서 29쌍, 1366x768 106쌍에서 35쌍. 1366x768 생손보 비교 측면 계층은 141쌍에서 37쌍(반지름 합의 0.9배 기준). main에서 측면 시점에 나던 회사 노드 겹침(1~2건)도 없어졌습니다.
- **생손보 비교의 위아래가 회사 배치와 맞음**(8개사, 1920x1080, 입체 등각): 담보의 업권 편향과 화면 세로 좌표의 상관이 0.11에서 0.83. 회사 노드 평균 세로 좌표는 생명보험 181.1, 손해보험 552.5이고, 담보 편향군 평균 세로 좌표는 생명보험 편향 297.3, 업권 균형 333.9, 손해보험 편향 403.0 순입니다.

## 2. 머지 전에 고칠 것 (번호 차례대로)

화면의 기준 해상도는 사무용 모니터 1920x1080, 1600x900, 1366x768, 1280x800이고, 낮은 높이 1280x600, 1366x650과 터치 조건 1280x680(`has_touch=True`, `is_mobile=True`)도 봅니다. 아래 "8개사 빌드"는 커밋된 `site/proto/console4.html`, "3개사 빌드"는 5절 1항의 명령으로 저장소 밖에 만드는 테스트 빌드입니다. 측정 스크립트(`check50.py`)는 5절 2항에 있습니다.

모든 번호에 공통으로 지킬 것:

- 디자인(축 방향, 네 단 깊이 배치, 장식선, 측면 시점에서 회사 계층과 특약 계층을 바깥으로 옮기는 것)은 바꾸지 않습니다.
- 글자 크기를 줄여서 누락이나 겹침을 피하지 않습니다. 새 색을 들이지 않습니다.
- 구현 방법은 정하지 않습니다. 끝내는 기준을 지키는 방법이면 됩니다. 고른 방법과 이유를 기록에 적습니다.

### 1번. 생손보 비교 배치의 입체 등각 시점에서 대분류 열 머리가 빠짐

- **현상**: 이 PR에서 생손보 비교의 가로축이 대분류 열이 됐는데, 열 이름(대분류 열 머리, 예: "암보장 (30)")이 대부분 그려지지 않아 어느 열이 어느 대분류인지 알 수 없습니다.
- **캡처로 본 모습**(8개사, 1366x768, 생손보 비교, 입체 등각):
  - main: 열 머리 다섯 개("암보장 (30)", "뇌혈관보장 (11)", "뇌심장보장 (8)", "심장보장 (13)", "공통보장 (22)")가 담보 무리 오른쪽에 세로로 놓이고, 축 이름표("생명보험 편향", "업권 균형", "손해보험 편향")가 아래쪽에 놓입니다.
  - PR: 열 머리는 "뇌심장보장 (8)"과 "공통보장 (22)" 두 개만 위쪽 생명보험 회사 노드 사이에 놓이고, 암보장, 뇌혈관보장, 심장보장 열에는 머리가 없습니다. 축 이름표는 담보 무리 오른쪽에 세로로 놓입니다.
- **재현**: 관계 그래프 탭에서 `[data-gr-lay="spectrum"]`, `[data-gr-cam="iso"]`를 클릭한 뒤 `App.graphDebugState().headers` 가운데 `type`이 `rowHead`인 것을 셉니다(`check50.py`의 `heads` 모드).
- **측정값**(8개사 빌드, 기본 기준 종형, 대분류 5개 가운데 그려진 열 머리 수):

  | 조건 | main | PR |
  | --- | --- | --- |
  | 1920x1080 | 5 | 4 ("뇌심장보장 (8)" 누락) |
  | 1600x900 | 5 | 2 |
  | 1366x768 | 5 | 2 |
  | 1280x800 | 5 | 1 |
  | 1366x650 | 5 | 1 |
  | 1280x600 | 3 | 0 |
  | 터치 1280x680 | 3 | 0 |

  3개사 빌드는 1920x1080에서 5에서 4, 1600x900부터 터치 1280x680까지 5에서 3입니다.
  정면 평면은 검수 때 `check50.py`로 시험 측정한 값이 main 1366x768 2개, 1280x600 0개, PR 1366x768 2개, 1280x600 0개였습니다(main에서도 빠짐).
- **원인으로 보이는 코드**:
  1. 열 머리 좌표(`tab6.js` 2190~2206행): 월드 좌표 x 42, y는 열마다 -194와 -168을 번갈아, z는 열 가운데(`specColZ`)로 고정입니다. 위쪽(-y)에 생명보험 회사 노드가 놓이는 새 축 방향에서 열 머리 자리가 회사 노드와 이름표 근처로 옮겨졌습니다.
  2. 열 머리 배치(4512~4571행): 후보 상자 9개 가운데 빈 자리가 없으면 `pushLabel`(4311~4320행)이 `null`을 돌려주고 그리지 않습니다. 열 머리는 회사 이름표(4405~4426행, 회사 4곳 이상), 레이어 제목(4428~4452행), 축 이름표(4454~4469행), L3 이름표(4478~4510행) 뒤에 배치되므로 앞에서 자리를 다 쓰면 빠집니다.
  3. 측면 계층 시점에서는 main부터 열 머리를 그리지 않습니다(4513행 `Math.abs(cam.yaw) < 1.08`). 이 조건은 그대로 둡니다.
- **끝내는 기준**:
  1. 8개사 빌드와 3개사 빌드에서, 폭 1280 이상의 일곱 조건(1920x1080, 1600x900, 1366x768, 1280x800, 1280x600, 1366x650, 터치 1280x680), 입체 등각 시점에서 `heads`가 `doms`(대분류 수, 지금 5)와 같습니다. 정면 평면 시점은 main 코드 빌드에서도 열 머리가 빠지므로(1366x768 2개, 1280x600 0개) main 코드 빌드의 수보다 줄지 않으면 됩니다.
  2. 같은 상태에서 열 머리 상자가 서로, 그리고 회사 이름표, 담보 이름표, 축 이름표, 레이어 제목과 겹치지 않습니다(`heads` 모드의 `overlap` 0).
  3. 자리가 없어 짧게 쓸 때는 문구 표(`core.js`의 `COPY`)에 이미 있는 값과 자료의 대분류 이름만 씁니다(예: 건수를 뺀 대분류 이름). 새 문구 키를 만들지 않고, 짧게 쓴 조건과 표기를 기록에 적습니다.
  4. `graph_check.py` 실패 0을 유지합니다.

### 2번. L2 레이어 제목이 빠지는 상태가 늘어남

- **현상**: 8개사 1920x1080에서 "L2 생손보 비교", "L2 보유 그룹별 담보" 같은 L2 레이어 제목이 main에서는 보이던 기본 상태와 배치 셋의 입체 등각에서 빠집니다.
- **재현**: 기준 종형 둘(`EPOST_P500130_099c2b`, `EPOST_P400083_33bf47`) x 상태 16개(기본 상태, 배치 셋, 초점 버튼 셋, 배치 셋과 시점 셋의 조합 9개), 모두 32상태에서 `App.graphDebugState().labels` 가운데 `type`이 `layer`이고 `for`가 `L2`인 것이 없는 상태를 셉니다(`check50.py`의 `layers` 모드).
- **측정값**(8개사 빌드, 32상태 가운데 L2 제목이 빠진 상태 수):

  | 조건 | main | PR |
  | --- | --- | --- |
  | 1920x1080 | 4 | 18 |
  | 1600x900 | 20 | 20 |
  | 1366x768 | 20 | 20 |
  | 1280x800 | 20 | 20 |
  | 1280x600 | 30 | 26 |
  | 1366x650 | 26 | 26 |
  | 터치 1280x680 | 30 | 26 |

  - 1920x1080에서 main의 4상태에는 기본 상태와 배치 셋의 입체 등각이 없고, PR의 18상태에는 그 넷이 모두 들어 있습니다.
  - 1600x900 이하에서는 main에서도 기본 상태와 배치 셋의 입체 등각에서 L2 제목이 빠집니다. 이것은 요청 48에서 다루므로 이번 기준에 넣지 않습니다.
  - 3개사 빌드는 앞뒤가 거의 같습니다(1366x650만 2에서 0, 나머지 조건은 같음).
- **원인으로 보이는 코드**: 레이어 제목 배치(4428~4452행)의 기준점은 `drawAstrolabeFramework`(2926행부터, 3856행에서 호출)가 돌려주는 `layerHeads`입니다. 회사 4곳 이상에서는 후보 상자가 3개뿐이고 회사 이름표 다음에 배치됩니다. 네 단 깊이 배치로 L2 기준점 주변의 자리가 바뀐 것으로 보이나 정확한 원인은 확인하지 못했습니다(확인 필요).
- **끝내는 기준**:
  1. 8개사 빌드와 3개사 빌드에서, 일곱 조건 모두 L2 제목이 빠진 상태 수가 main 코드 빌드 이하입니다.
  2. 8개사 1920x1080에서 기본 상태와 배치 셋의 입체 등각(기준 종형 둘, 8상태)은 L2 제목 누락 0입니다.
  3. L1, L3 제목이 빠진 상태 수도 main 코드 빌드보다 늘지 않습니다.

### 3번. L2 담보 초점 버튼 상태에서 담보 노드 겹침이 늘어남

- **현상**: 하단 조작 바의 "L2 담보" 초점 버튼을 누른 상태에서 담보 노드끼리 겹치는 쌍이 늘었습니다.
- **재현**: 배치 버튼을 누르고 `[data-gr-cam="iso"]`를 누른 뒤 `[data-gr-focus-zone="l2"]`를 클릭하고, 초점 밖으로 흐려지지 않은 담보 노드(`l2` 가운데 `keep`이 참) 둘의 중심 거리가 반지름 합에서 1px 뺀 값보다 작은 쌍을 셉니다(`check50.py`의 `focus` 모드).
- **측정값**(8개사 빌드, 기본 기준 종형, 겹침 쌍 수):

  | 배치 | 1920x1080 main | 1920x1080 PR | 1366x768 main | 1366x768 PR |
  | --- | --- | --- | --- | --- |
  | 대분류 분포 | 4 | 28 | 6 | 29 |
  | 생손보 비교 | 8 | 20 | 8 | 20 |
  | 보유 그룹별 | 54 | 51 | (측정하지 않음) | (측정하지 않음) |

- **원인으로 보이는 코드**: 시점 각도에서 L2 두께 배율을 계산하는 `evalDepthRig`(1304~1312행)에서, 회사 4곳 이상의 L2 초점 카메라(`setFocusZone` 4966~5017행, yaw -0.92)일 때 `sideBloom`이 약 0.77이라 L2 두께가 약 0.86배까지 펼쳐집니다. 초점 버튼의 카메라 값은 PR 전과 같습니다.
- **끝내는 기준**: 8개사 빌드의 1920x1080과 1366x768에서, 배치 셋 각각의 L2 초점 상태 겹침 쌍 수가 main 코드 빌드 이하입니다. L1, L3 초점 상태도 main 코드 빌드보다 늘지 않습니다.

### 4번. 담보가 약 170개일 때 생손보 비교 배치의 겹침

- **배경**: 곧 표준담보 매핑을 넓혀 기본 기준 종형의 담보가 84개에서 약 170개로 늘어납니다. 검수에서는 담보 노드를 복제한 합성 빌드(화면 담보 168개)를 main 코드와 PR 코드로 같은 입력에서 만들어 비교했습니다.
- **측정값**(합성 빌드, 1920x1080, 생손보 비교):

  | 항목 | main 코드 | PR 코드 |
  | --- | --- | --- |
  | 입체 등각 겹침 쌍 | 10 | 49 |
  | 입체 등각 최소 중심 거리 / 반지름 합 | 0.60 | 0.13 |
  | 정면 평면 겹침 쌍 | 12 | 49 |
  | 월드 좌표 겹침(`graph_check.py`의 `node_overlap` 실패 항목인 `world_overlap`) | 0 | 6 |

  1366x768도 같은 경향입니다.
- **원인으로 보이는 코드**:
  1. 열 경계(2033~2051행): 열 전체 범위가 z -170(단독 보유가 없으면 -208)에서 194로 고정이고, 열 폭은 담보 수의 제곱근 가중치로만 나뉩니다.
  2. 열 안 배치(2063~2093행): 차선 이동 문턱 16건과 고정 이동량(18, 11), 세로 범위 [-152, 156] 고정.
  3. 간격 확보 반복(2095행부터): 최소 간격 37.6 고정.
  4. 반복 뒤 범위 제한(2134~2142행): 각 열의 z 범위와 세로 범위 [-146, 158] 안으로 다시 눌러 넣어, 담보가 많으면 밀어낸 노드가 다시 겹칩니다.
  5. 참고: 대분류가 여섯 이상이면 여섯째 이후 담보가 다섯째 열(`공통보장`)로 들어갑니다(2063행 `colCursor`, 2070행 `Math.min(ri, 4)`, 1612행 `specColZ` 기본값 5개). 넓힌 사전의 대분류 수는 확인하지 못했습니다(확인 필요). 미리보기 빌드에서 대분류 수와 열 머리 수를 기록에 적습니다.
- **끝내는 기준**:
  1. 열 폭과 열 안 간격이 담보 수에서 계산되게 합니다(담보가 늘면 열 안 간격 확보에 쓰는 범위가 함께 늘거나, 노드 간격이 유지되는 방식).
  2. 미리보기 빌드(5절 1항)에서 `graph_check.py`의 `node_overlap` 실패 0.
  3. 미리보기 빌드에서 생손보 비교의 입체 등각과 정면 평면 겹침 쌍 수가, main 코드로 만든 같은 자료의 빌드보다 작거나 같습니다(`check50.py`의 `overlap` 모드, 폭 1280 이상의 일곱 조건).
  4. 지금 자료(8개사 빌드, 3개사 빌드)에서도 겹침 쌍 수가 main 코드 빌드보다 늘지 않습니다.
  5. 미리보기 도구가 아직 `main`에 없으면 PR 글에 그 사실을 적고 지금 자료로만 확인합니다(2와 3은 도구가 올라온 뒤 검수에서 확인합니다).

### 5번. 3개사 빌드의 기본 상태에서 회사 이름표가 빠짐

- **현상**: 3개사 빌드의 기본 상태(보유 그룹별, 입체 등각)에서 한화생명 이름표가 그려지지 않습니다. 이 PR의 새 배치(네 단 깊이 배치, 측면 충돌 완화, 두께 배율)가 회사 수와 관계없이 적용돼 3개사 화면도 바뀌었습니다.
- **캡처로 본 모습**(3개사, 1366x768, 기본 상태): PR에서는 캔버스 위쪽 가운데의 파란 회사 노드(한화생명) 바로 위에 "L2 보유 그룹별 담보" 레이어 제목이 놓이고, 한화생명 이름표가 없습니다. 같은 위치의 main 캡처에는 한화생명 이름표가 있습니다. 1920x1080 생손보 비교 입체 등각에서는 한화생명 노드 위에 열 머리 "암보장 (29)", "공통보장 (20)"이 놓입니다.
- **재현**: 3개사 빌드를 열고 기본 상태에서 `App.graphDebugState().l1`의 회사 가운데 `labels`에 `type`이 `l1`이고 `for`가 그 회사 `id`인 이름표가 없는 회사를 셉니다(`check50.py`의 `l1` 모드).
- **측정값**(3개사 빌드, 기본 기준 종형, 기본 상태에서 이름표가 빠진 회사 수):

  | 조건 | main | PR |
  | --- | --- | --- |
  | 1600x900 | 0 | 1 (한화생명) |
  | 1366x768 | 0 | 1 (한화생명) |
  | 1366x650 | 0 | 1 (한화생명) |
  | 1280x600 | 1 | 2 (한화생명, 삼성화재) |
  | 터치 1280x680 | 1 | 2 (한화생명, 삼성화재) |

  상태 16개 전체로 보면, main에는 있고 PR에는 없는 회사 이름표가 1600x900 10건, 1366x768 10건, 1280x800 11건, 1280x600 13건(상태 x 회사 합계)이고, 1920x1080은 생손보 비교에서 4건입니다. 반대로 초점 버튼 상태에서는 이름표가 늘어난 건(28건)도 있습니다.
- **원인으로 보이는 코드**: 회사 수로 한정하지 않은 새 배치(`fountainMetaOf` 1471~1513행, `makeStdNode` 1556~1596행, 측면 충돌 완화 2216~2252행, 그리기 쪽 `l2Mul` 적용 전반). 회사 3곳 이하에서는 회사 이름표를 그룹 이름표, 레이어 제목, 열 머리 뒤에 배치합니다(4573~4575행). 자리를 먼저 차지한 이름표가 바뀐 것으로 보입니다(확인 필요).
- **끝내는 기준**:
  1. 3개사 빌드에서 폭 1280 이상의 일곱 조건, 기본 기준 종형과 기준 종형 둘의 기본 상태에서, 회사 이름표 누락 수가 main 코드 3개사 빌드 이하입니다.
  2. 기본 기준 종형의 기본 상태에서 1600x900, 1366x768, 1366x650은 0입니다(main과 같음).
  3. 3개사 화면에 새 디자인을 적용할지(회사 수로 한정할지)는 정하지 않습니다. 한정했다면 그 조건과 이유를 기록에 적습니다.
- **3개사 빌드 명령**: 5절 1항(요청 45 첫머리의 명령과 같음).

### 6번. PR 19 보완: 보장금액 비교 표의 고정 첫 열 배경이 반투명 (별도 커밋)

- **현상**: 담보 비교 상세 패널의 "보장금액 비교" 구역 표와, 상세 표 모달의 보장금액 비교 표를 가로로 스크롤하면 고정된 첫 열 뒤로 스크롤된 칸의 글자가 비쳐 보입니다.
- **캡처로 본 모습**(8개사, 1366x768, 기본 기준 종형의 암 수술비, 구역 표를 가로 400px 스크롤): 첫 열의 "특약", "가입금액 1,000만 원 기준 지급액", "당사 대비" 글자 뒤로, 스크롤된 칸의 특약 이름과 "당사 대비" 태그, "구조 상이" 문장이 흐리게 겹쳐 보입니다. 기존 담보 비교표는 같은 조작에서 비치지 않습니다.
- **재현**: 5절 3항의 스크립트.
- **측정값**:

  | 표 | 고정 열 | 배경(측정값) | CSS |
  | --- | --- | --- | --- |
  | 상세 패널 구역 표 | `th.cv-amt-rh` | `rgba(237,240,243,0.9)` | `tab4.css` 395~396행 `background:var(--panel-hi)` |
  | 모달 보장금액 비교 표 | `td.cv-n`, `th.cv-n` | `rgba(228,232,237,0.84)` | `tab4.css` 412행 `background:var(--panel)` |
  | (비교) 기존 담보 비교표 | `td.cv-n` | `rgb(234,238,242)` 불투명 | `tab4.css` 245행 `var(--cv-sticky-bg)` |

  - `--cv-sticky-bg`는 `tab4.css` 219~220행에 밝은 테마 `#EAEEF2`, 다크 모드 `#161D25`로 정의돼 있습니다.
  - 모달 표의 호버 배경(413행 `var(--hover)`, `rgba(21,29,36,.06)`)도 반투명입니다. 기존 표는 `--cv-sticky-hover`를 씁니다. 이것은 코드로만 확인했고 화면에서 측정하지 않았습니다.
  - 다크 모드도 반투명입니다. 검수 때 5절 3항의 스크립트로 측정한 값은 구역 표 `rgba(28, 37, 46, 0.92)`, 모달 표 `rgba(22, 29, 37, 0.88)`이고, 모달 표를 가로 400px 스크롤한 캡처에서 첫 열 "암 수술비" 뒤로 "00만원", "가입금액이 곧 지급액", "당사 대비 3.3333배, 타사가 많음"이 비쳐 보입니다.
- **끝내는 기준**:
  1. 두 표의 고정 열 배경(호버 포함)이 밝은 테마와 다크 모드 모두에서 불투명합니다(`getComputedStyle(...).backgroundColor`의 알파가 1).
  2. 1366x768에서 두 표를 가로로 400px 스크롤했을 때 고정 열 뒤의 글자가 보이지 않습니다(캡처로 확인).
  3. 새 색을 들이지 않고 기존 담보 비교표의 값(`--cv-sticky-bg`, `--cv-sticky-hover`)을 씁니다.
  4. 인쇄(`#print-root`)와 380 폭 규칙(`@media (max-width:640px)`, 420~425행)의 결과가 달라지지 않습니다.

## 3. 알림 (고치지 않아도 되는 것, 판단은 사용자)

- **비유 표현**: 코드 주석, 기록(`docs/antigravity_log.md`), PR 글에 "초콜릿 분수", "스파우트", "수조", "리브", "개화", "애니머스", "캐스케이드 리브"가 있습니다. 화면에는 나오지 않으므로 그대로 둬도 됩니다. 다만 기록 문서에는 실무 용어로 풀어 쓰기를 권합니다(예: "네 단 깊이 배치", "장식선", "측면 시점의 계층 간격").
- **낮은 높이에서 회사 이름표가 자기 노드에서 멀어지는 것**: 1280x600과 터치 1280x680에서 40px 넘게 떨어진 이름표가 27개에서 17개로 줄었지만 최대 53px입니다. 요청 48에서 다룹니다.
- **`graphDebugState`의 `x3`**: 그린 월드 좌표와 다릅니다. L2는 그린 값이 `x3 * l2Mul`이고, L1과 L3은 측면 시점의 이동량이 빠져 있습니다. `sx`, `sy`는 그린 값입니다. 고친다면 기존 필드의 뜻을 바꾸지 말고 필드를 더하는 방식으로 하고 기록에 적습니다.
- **측면 계층에서 L2 담보가 한쪽으로 모임**: 겹침은 줄었지만 담보가 한쪽으로 모입니다. 디자인 판단이라 사용자에게 맡깁니다.
- **정면 평면의 생손보 비교 겹침**: 낮은 높이에서 늘었습니다(1280x600 25쌍에서 39쌍, 1366x650 19쌍에서 29쌍, 380x800 16쌍에서 24쌍). 1280x800과 1024x1366에서는 줄었습니다. 2절 4번의 기준(일곱 조건에서 main 이하)을 맞추는 과정에서 함께 줄면 기록에 적습니다.
- **3개사 보유 그룹별 그룹 이름표**: 그려지는 수는 같지만 "모두 보유 (14)" 대신 "우체국, 한화생명 보유 (1)"이 나오는 등 표시되는 그룹이 바뀌었습니다.
- **실효가 없는 상수**: 보유 그룹별 루프의 밑점 간격 18과 프리즘 +220은 뒤의 측면 루프(26, +250)가 덮어씁니다.
- **3개사 삼성화재 이름표가 조작 바에 가리는 것**: main부터 있던 현상입니다.
- **레이아웃 계산 시간**: 8개사 1920x1080 기본 레이아웃 계산이 49~52ms에서 61~65ms로 약 25% 늘었습니다(지시 범위 안).
- **PR 19의 화면 쪽 알림**:
  - 표의 행 머리 "항목", 모달의 "기준" 태그, `aria-label`의 "근거 보기"가 문구 표(`COPY`) 밖에 직접 적혀 있습니다. 기존 표도 같은 방식이라 규약 위반은 아닙니다.
  - 구역 (나)의 펼친 상태는 담보, 비교 범위, 기준 종형을 바꾸면 다시 접힙니다. 지시서는 상태 유지를 요구하지 않았습니다.
  - 모달 보장금액 표의 선택 행 표시(`is-sel`)는 그릴 때만 계산하고 `refreshTable`에서 갱신하지 않습니다. 행을 클릭하면 모달이 닫혀 영향은 작습니다(코드로만 확인).
  - 금액 표기가 표에서는 "300만원"(기존 도우미 `won()`), 자료의 문장에서는 "300만 원"이라 한 화면에 섞입니다. 지시대로 기존 도우미를 쓴 결과입니다.
  - 터치 1024x1366과 380x800에서 상세 패널이 접힌 시트일 때 `ev-body`가 잘린 패널 검사(`tests/test_console4_build.py`의 `_VIEW_JS`)에 걸립니다. main에서도 같은 기존 현상이고, 펼치면 잘림 0입니다.

## 4. 고치지 않을 것, 수정할 수 있는 파일과 금지 파일

- **고치지 않을 것**:
  - 이 PR의 디자인: 생손보 비교의 축 방향(위 생명보험 편향, 가운데 업권 균형, 아래 손해보험 편향, 가로 대분류 열), 네 단 깊이 배치, 장식선, 측면 시점의 계층 이동.
  - 요청 48의 일: 회사 노드 배치, 카메라 값, 이름표 후보 위치를 회사 수와 화면 크기에서 계산하는 일, 낮은 높이의 회사 이름표 거리, `graph_check.py` 보강.
  - 3절의 알림 항목(사용자 판단 전).
- **수정 가능**: `proto_src/console4/tab6.js`, `proto_src/console4/tab6.css`, `proto_src/console4/tab4.css`(2절 6번만), 빌드 산출물 `site/proto/console4.html`(`python proto_src/console4/build.py`로만), 기록 `docs/antigravity_log.md`.
- **수정 금지**:
  - `proto_src/console4/graph_check.py`, `proto_src/console4/terms_check.py`.
  - 화면 자료(`proto_src/console4/*.json`, `tab3.js`의 자료 줄, `tab4.js`는 손으로 고치지 않음)와 그 밖의 화면 원본(`core.js`, `tab3.js`, `tab4.src.js`, `tab5.js`, `style.css` 등). 새 문구 키도 만들지 않습니다.
  - `src/`, `scripts/`, `tests/`, `data/`, `proto_src/graph/`, `proto_src/deck/`(덱), `proto_src/form/`(작품설명서), `presentation_animation/`, `docs/`(기록 파일 제외), `site/`의 다른 파일, `src/postlife/config.py`의 `SCREEN_ORGS`와 `SITE_ORGS`.

## 5. 확인 방법

### 5-1. 테스트 빌드

모두 저장소 밖(git 제외 폴더 `out/`)에 만들고 커밋하지 않습니다. 화면 코드를 고칠 때마다 다시 만듭니다. "main 코드 빌드"는 같은 자료에 `origin/main`의 `tab6.js`, `tab6.css`를 넣어 만든 비교 기준입니다.

```bash
mkdir -p out
# 8개사: 브랜치 빌드는 커밋된 site/proto/console4.html, main 코드 빌드는 아래
git show origin/main:site/proto/console4.html > out/main8.html

# 3개사 테스트 빌드(요청 45 첫머리의 명령과 같음)
rm -rf out/console4_3 && cp -r proto_src/console4 out/console4_3
python scripts/export_app_data.py --orgs EPOST,HANWHALIFE,SAMSUNGFIRE --out out/console4_3
python proto_src/graph/build_data.py out/console4_3/graph.json --orgs EPOST,HANWHALIFE,SAMSUNGFIRE
python proto_src/console4/build.py out/console4_3.html --src out/console4_3
# 3개사 main 코드 빌드
rm -rf out/console4_3_main && cp -r out/console4_3 out/console4_3_main
for f in tab6.js tab6.css; do git show origin/main:proto_src/console4/$f > out/console4_3_main/$f; done
python proto_src/console4/build.py out/console4_3_main.html --src out/console4_3_main
```

담보가 약 170개인 미리보기 빌드(2절 4번). 미리보기 도구(`scripts/dev/make_preview_snapshot.py`와 매핑 제안 파일 `data/proposals/담보매핑_6차행선지.jsonl`)가 `origin/main`에 있으면 아래 명령으로 만들고, 없으면 PR 글에 그 사실을 적고 지금 자료로만 확인합니다. **(이 도구는 2026-12-03에 `main`에 올렸습니다. 아래 명령은 Claude 쪽 서버에서 그대로 실행해 확인했고, 기본 기준 종형의 담보가 171개인 화면(16,910,926바이트)이 만들어집니다. 브랜치에 `origin/main`을 머지한 뒤 `scripts/dev/make_preview_snapshot.py`가 없으면 머지가 덜 된 것입니다.)**

```bash
python scripts/dev/make_preview_snapshot.py out/preview_snap --mapping data/proposals/담보매핑_6차행선지.jsonl
rm -rf out/console4_m && cp -r proto_src/console4 out/console4_m
python scripts/export_app_data.py --snapshot out/preview_snap --out out/console4_m
python proto_src/graph/build_data.py out/console4_m/graph.json --snapshot out/preview_snap
python proto_src/console4/build.py out/console4_m.html --src out/console4_m
# 같은 자료의 main 코드 빌드
rm -rf out/console4_m_main && cp -r out/console4_m out/console4_m_main
for f in tab6.js tab6.css; do git show origin/main:proto_src/console4/$f > out/console4_m_main/$f; done
python proto_src/console4/build.py out/console4_m_main.html --src out/console4_m_main
```

### 5-2. 측정 스크립트 `check50.py`

아래 스크립트를 저장소 밖의 임시 폴더에 `check50.py`로 저장하고 **저장소 루트에서** 실행합니다(`proto_src/console4/graph_check.py`의 `wait_tensor`, `SCREEN_JS`, `layout_metrics`를 가져다 씁니다). Playwright(Chromium)가 필요합니다. 스크립트와 출력은 커밋하지 않습니다. Claude가 이 스크립트로 시험 실행해 검수 값(1번 1366x768과 1280x600의 열 머리 수, 2번 1920x1080의 18상태, 3번 1920x1080의 28쌍과 20쌍, 4번 합성 빌드의 49쌍과 월드 좌표 겹침 6, 5번 1366x768의 한화생명)이 그대로 나오는 것을 확인했습니다.

```python
"""관계 그래프 측정(요청 50). 저장소 루트에서 실행한다.
쓰기: python <임시 폴더>/check50.py <HTML> <결과 JSON> <모드> [해상도,...]
  heads   : 생손보 비교 배치의 입체 등각, 정면 평면에서 대분류 열 머리 수, 대분류 수, 열 머리와 다른 이름표의 겹침 (2절 1번)
  layers  : 기준 종형 둘 x 상태 16개에서 빠진 레이어 제목 (2절 2번)
  focus   : 배치 셋에서 입체 등각으로 초점 버튼 셋을 누른 상태의 담보 노드 겹침 쌍 (2절 3번)
  overlap : 배치 셋 x 시점 셋의 담보 노드 겹침 쌍과 월드 좌표 겹침(graph_check 의 world_overlap) (2절 4번)
  l1      : 기본 기준 종형과 기준 종형 둘의 기본 상태에서 이름표가 없는 회사 (2절 5번)
해상도 끝에 t 를 붙이면 터치 조건(has_touch, is_mobile)이다. 생략하면 폭 1280 이상의 일곱 조건.
겹침 쌍: 초점 밖으로 흐려지지 않은 담보 노드 둘의 화면 중심 거리가 두 반지름 합에서 1px 를 뺀 값보다 작은 경우.
"""
import asyncio, itertools, json, math, sys
from pathlib import Path
sys.path.insert(0, str(Path('proto_src/console4').resolve()))
import graph_check as gc  # wait_tensor, SCREEN_JS, layout_metrics 를 그대로 쓴다
from playwright.async_api import async_playwright

HTML, OUT, MODE = sys.argv[1], sys.argv[2], sys.argv[3]
SIZES = (sys.argv[4] if len(sys.argv) > 4 else
         '1920x1080,1600x900,1366x768,1280x800,1280x600,1366x650,1280x680t').split(',')
URL = Path(HTML).resolve().as_uri() + '#t=graph'
LAYS, CAMS, ZONES = ('venn', 'constellation', 'spectrum'), ('iso', 'front', 'side'), ('l1', 'l2', 'l3')
BASES = ('EPOST_P500130_099c2b', 'EPOST_P400083_33bf47')
STATES = [('default', [])] + [(f'lay_{l}', [f'[data-gr-lay="{l}"]']) for l in LAYS] \
    + [(f'zone_{z}', [f'[data-gr-focus-zone="{z}"]']) for z in ZONES] \
    + [(f'{l}_{c}', [f'[data-gr-lay="{l}"]', f'[data-gr-cam="{c}"]']) for l in LAYS for c in CAMS]


def pairs(sc):
    l2 = [n for n in sc['l2'] if n.get('keep', True)]
    return sum(1 for a, b in itertools.combinations(l2, 2)
               if math.hypot(a['sx'] - b['sx'], a['sy'] - b['sy']) < a['sr'] + b['sr'] - 1)


def boxes_overlap(a, b):
    return min(a[2], b[2]) - max(a[0], b[0]) > 1 and min(a[3], b[3]) - max(a[1], b[1]) > 1


async def click(pg, sel):
    await pg.evaluate("(s) => document.querySelector(s).click()", sel)
    await pg.wait_for_timeout(150)
    await gc.wait_tensor(pg)


async def open_page(ctx, base=None):
    pg = await ctx.new_page()
    await pg.goto(URL)
    await gc.wait_tensor(pg)
    await pg.evaluate("() => App.set({ motion: 'off' })")
    if base:
        await pg.evaluate("(b) => App.set({ base: b })", base)
        await pg.wait_for_timeout(300)
        await gc.wait_tensor(pg)
    return pg


async def measure(ctx):
    out = {}
    if MODE == 'heads':
        pg = await open_page(ctx)
        await click(pg, '[data-gr-lay="spectrum"]')
        for c in ('iso', 'front'):
            await click(pg, f'[data-gr-cam="{c}"]')
            sc = await pg.evaluate(gc.SCREEN_JS)
            heads = [h for h in sc['headers'] if h.get('type') == 'rowHead']
            others = [l for l in sc['labels'] if l.get('type') != 'rowHead']
            ov = sum(1 for h in heads for l in others if boxes_overlap(h['box'], l['box'])) \
                + sum(1 for a, b in itertools.combinations(heads, 2) if boxes_overlap(a['box'], b['box']))
            out[c] = {'heads': len(heads), 'doms': len({n['dom'] for n in sc['l2']}),
                      'overlap': ov, 'texts': [h['text'] for h in heads]}
        await pg.close()
    elif MODE == 'layers':
        for base in BASES:
            for name, sels in STATES:
                pg = await open_page(ctx, base)
                for s in sels:
                    await click(pg, s)
                sc = await pg.evaluate(gc.SCREEN_JS)
                got = {l.get('for') for l in sc['labels'] if l.get('type') == 'layer'}
                out[f'{base}|{name}'] = [s for s in ('L1', 'L2', 'L3') if s not in got]
                await pg.close()
    elif MODE == 'focus':
        pg = await open_page(ctx)
        for l in LAYS:
            await click(pg, f'[data-gr-lay="{l}"]')
            for z in ZONES:
                await click(pg, '[data-gr-cam="iso"]')
                await click(pg, f'[data-gr-focus-zone="{z}"]')
                out[f'{l}|{z}'] = pairs(await pg.evaluate(gc.SCREEN_JS))
                await click(pg, f'[data-gr-focus-zone="{z}"]')
        await pg.close()
    elif MODE == 'overlap':
        pg = await open_page(ctx)
        for l in LAYS:
            await click(pg, f'[data-gr-lay="{l}"]')
            for c in CAMS:
                await click(pg, f'[data-gr-cam="{c}"]')
                sc = await pg.evaluate(gc.SCREEN_JS)
                out[f'{l}|{c}'] = {'pairs': pairs(sc), 'world_overlap': gc.layout_metrics(sc)['world_overlap']}
        await pg.close()
    elif MODE == 'l1':
        for base in (None,) + BASES:
            pg = await open_page(ctx, base)
            sc = await pg.evaluate(gc.SCREEN_JS)
            got = {l.get('for') for l in sc['labels'] if l.get('type') == 'l1'}
            out[base or 'default'] = [n['org'] for n in sc['l1'] if n['id'] not in got]
            await pg.close()
    return out


async def main():
    res = {}
    async with async_playwright() as p:
        br = await p.chromium.launch()
        for sz in SIZES:
            touch = sz.endswith('t')
            w, h = map(int, sz.rstrip('t').split('x'))
            ctx = await br.new_context(viewport={'width': w, 'height': h}, has_touch=touch, is_mobile=touch)
            for k, v in (await measure(ctx)).items():
                res[f'{sz}|{k}'] = v
                print(sz, k, {x: v[x] for x in ('heads', 'doms', 'overlap')} if MODE == 'heads' else v)
            await ctx.close()
        await br.close()
    Path(OUT).write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding='utf-8')
    print(f'{len(res)}개 -> {OUT}')


asyncio.run(main())
```

실행 예(`<임시 폴더>`는 스크립트를 저장한 곳). main 코드 빌드와 브랜치 빌드를 같은 모드로 재고 키마다 비교합니다.

```bash
# 1번(8개사, 3개사)
python <임시 폴더>/check50.py out/main8.html out/h_main8.json heads
python <임시 폴더>/check50.py site/proto/console4.html out/h_br8.json heads
python <임시 폴더>/check50.py out/console4_3_main.html out/h_main3.json heads
python <임시 폴더>/check50.py out/console4_3.html out/h_br3.json heads
# 2번(시간이 걸립니다: 조건마다 32상태)
python <임시 폴더>/check50.py out/main8.html out/y_main8.json layers
python <임시 폴더>/check50.py site/proto/console4.html out/y_br8.json layers
# 3번
python <임시 폴더>/check50.py out/main8.html out/f_main8.json focus 1920x1080,1366x768
python <임시 폴더>/check50.py site/proto/console4.html out/f_br8.json focus 1920x1080,1366x768
# 4번(미리보기 빌드가 있을 때), 지금 자료에서도 같은 모드로 8개사와 3개사를 잽니다
python <임시 폴더>/check50.py out/console4_m_main.html out/o_main_m.json overlap
python <임시 폴더>/check50.py out/console4_m.html out/o_br_m.json overlap
# 5번
python <임시 폴더>/check50.py out/console4_3_main.html out/l_main3.json l1
python <임시 폴더>/check50.py out/console4_3.html out/l_br3.json l1
# 두 결과의 차이(키마다)
python -c "import json,sys; a,b=(json.load(open(f)) for f in sys.argv[1:3]); [print(k, a[k], '->', b.get(k)) for k in a if a[k]!=b.get(k)]" out/h_main8.json out/h_br8.json
```

검수 값은 검수 스크립트로 측정한 값이라 이 스크립트의 값과 조건 일부가 다를 수 있습니다. 끝내는 기준의 "main 코드 빌드 이하"는 이 스크립트로 main 코드 빌드를 다시 측정한 값과 비교합니다.

### 5-3. 2절 6번의 확인

1366x768에서 8개사 빌드를 열고 확인합니다. 다크 모드는 상단의 "다크 모드" 버튼을 누르거나 `document.documentElement.setAttribute('data-theme', 'dark')`로 바꿉니다.

```python
"""보장금액 비교 표의 고정 열 배경 확인. 쓰기: python fix6.py <HTML> <캡처 폴더>"""
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright

HTML, OUTD = sys.argv[1], Path(sys.argv[2]); OUTD.mkdir(parents=True, exist_ok=True)
BG = "(s) => [...document.querySelectorAll(s)].map(e => getComputedStyle(e).backgroundColor).filter((v, i, a) => a.indexOf(v) === i)"
with sync_playwright() as p:
    b = p.chromium.launch()
    for theme in ('light', 'dark'):
        pg = b.new_page(viewport={'width': 1366, 'height': 768})
        pg.goto(Path(HTML).resolve().as_uri()); pg.wait_for_timeout(800)
        pg.evaluate("(t) => { App.set({ tab: 'cover', motion: 'off' }); if (t === 'dark') document.documentElement.setAttribute('data-theme', 'dark'); }", theme)
        pg.wait_for_timeout(400)
        pg.evaluate("App.select('s:STD_CA_SURG', { animate: false })"); pg.wait_for_timeout(400)
        print(theme, '구역 표', pg.evaluate(BG, '.cv-amt-sec th.cv-amt-rh[scope=row]'))
        pg.evaluate("document.querySelector('.cv-amt-sec').scrollIntoView({ block: 'start' })")
        pg.evaluate("document.querySelector('.cv-amt-sec .cv-ct-w').scrollLeft = 400"); pg.wait_for_timeout(300)
        pg.screenshot(path=str(OUTD / f'panel_{theme}.png'))
        pg.evaluate("document.getElementById('cv-btn-tbl').click()"); pg.wait_for_timeout(600)
        print(theme, '모달 표', pg.evaluate(BG, '#cover-amt-table td.cv-n'))
        pg.evaluate("document.querySelector('#cover-amt-table').scrollIntoView({ block: 'start' })")
        pg.evaluate("document.querySelector('#cover-amt-table .dm-tbl-x').scrollLeft = 400"); pg.wait_for_timeout(300)
        pg.screenshot(path=str(OUTD / f'modal_{theme}.png'))
        pg.close()
    b.close()
```

출력의 배경색이 모두 `rgb(...)`(알파 없음)이고, 캡처 네 장에서 고정 열 뒤의 글자가 보이지 않으면 됩니다. 고치기 전(지금 `main`)에는 다음이 나옵니다(검수 때 이 스크립트로 실행한 출력).

```
light 구역 표 ['rgba(237, 240, 243, 0.9)']
light 모달 표 ['rgba(228, 232, 237, 0.84)']
dark 구역 표 ['rgba(28, 37, 46, 0.92)']
dark 모달 표 ['rgba(22, 29, 37, 0.88)']
```

### 5-4. 확인 명령

1. `python proto_src/console4/build.py`로 재빌드하고 결과를 커밋합니다. 다시 빌드해도 `git status`가 깨끗해야 합니다.
2. `python proto_src/console4/graph_check.py`(8개사, 기본 실행): 실패 0. `python proto_src/console4/graph_check.py --html out/console4_3.html --out out/gc3.json`(3개사): 실패 0. 미리보기 빌드가 있으면 `--html out/console4_m.html --out out/gc_m.json`: `node_overlap` 실패 0. 상태 수와 실패 수를 기록에 적습니다.
3. `python proto_src/console4/shoot.py <폴더>`: 9개 조건에서 가로 오버플로 0px, 콘솔 오류 0, 외부 요청 0, 잘린 패널 0.
4. `python proto_src/console4/terms_check.py --built`: 0건.
5. `python -m pytest -q`: 실패 0. 통과 수를 기록에 적습니다.
6. 관계 그래프 밖 5개 탭은 1920x1080과 1366x768에서 머지한 `origin/main`과 같아야 합니다. 단 2절 6번으로 담보 비교 탭의 보장금액 비교 표 고정 열 배경만 달라집니다.

## 6. 기록과 PR 글

- `docs/antigravity_log.md`의 PR 20 절 아래에 "2026-12-0X 요청 50: 관계 그래프 생손보 비교 배치 PR 검수 결과 보완" 절을 더합니다. 이전 절은 지우지 않습니다.
  - 번호별 고치기 전과 후의 측정값 표(main 코드 빌드, 고치기 전 브랜치, 고친 뒤 브랜치의 세 열). 1번은 조건과 시점별 열 머리 수와 겹침, 2번은 조건별 L1, L2, L3 제목 누락 상태 수, 3번은 배치와 초점 버튼별 겹침 쌍, 4번은 조건과 시점별 겹침 쌍과 `world_overlap`(미리보기 빌드와 지금 자료), 5번은 조건과 기준 종형별 이름표가 빠진 회사, 6번은 두 표와 두 테마의 고정 열 배경색.
  - 번호별 고친 방법과 고친 파일, 이 문서와 다르게 한 것과 이유.
  - 4번의 미리보기 빌드를 만들었는지, 만들었다면 담보 수와 대분류 수.
  - 5절 4항의 확인 결과(빌드, `graph_check.py`의 상태 수와 실패 수, `shoot.py`, 용어 검사, 테스트 통과 수).
  - 3절의 비유 표현을 기록에서 실무 용어로 바꿨다면 그 목록.
- PR 20의 글(또는 댓글)에 위 요약과 번호별 앞뒤 측정값 표, 2절 6번은 PR 19 보완 커밋이라는 것, "문구 요청"(있으면)을 적습니다.
