# 요청 58. 넓힌 범위에서 관계 그래프 종형 구성 보기의 간선 교차를 점검 기준 이하로 줄이기 (Antigravity 개발 에이전트용)

**한 줄 요약**: 화면 범위를 표준담보 사전 전체(보장 대분류 14개, 급부유형 10개)로 넓힌 테스트 빌드(`--scope all`)에서 관계 그래프 탭의 종형 구성 보기를 점검 도구(`graph_check.py`)로 검사하면, 한화생명 간편가입형(1년)(`HANWHALIFE_2597_3c2dbb`)의 간선 교차가 230으로 한도 80을 넘어 실패 1건이 납니다. 배포 화면(기본 범위, 대분류 5개)에서는 같은 종형의 교차가 31입니다. 새 대분류가 기본 다섯 대분류 사이에 들어가면서 대분류를 넘는 담보 관계 간선이 길어지고, 그 간선이 표준담보 원 안쪽으로 그려져 매핑 간선을 모두 가로지르기 때문입니다. 새 브랜치에서 이것을 고칩니다.

- 화면 범위를 넓히기 전에 처리할 선행 작업 가운데 하나입니다. 넓히기 전 조사에서 넓힌 범위 빌드의 점검 도구 전체 실행에 실패 1건(`variant|HANWHALIFE_2597_3c2dbb:crossings>80`)이 남았고, 요청 53 기록에도 같은 항목이 있습니다.
- Claude 쪽에서 원인을 분석하고 `tab6.js`의 참고 수정안을 만들어 값을 확인했습니다. 참고 수정안으로 넓힌 범위 1920x1080의 교차가 230에서 42가 됐고, 기본 범위와 3개사 빌드는 모든 종형의 측정값이 하나도 바뀌지 않았습니다. 참고 수정안의 방법은 1-2절에, diff 는 부록 A에 적었습니다. 그대로 따르지 않아도 되고, 더 나은 방법이 있으면 그 방법을 씁니다.
- 측정은 Claude 쪽 서버에서 Playwright(Chromium)로 했습니다. 측정 스크립트 `check58.py`의 전문은 5-2절에 있습니다.
- 코드 행 번호는 요청 57의 PR 머지(`ba4261e`) 뒤 `origin/main` 기준입니다. 행이 어긋나면 함수 이름과 코드 문구로 찾습니다.
- 이 문서는 `tab6.js`만 고칩니다. 다른 요청과 겹치는 것은 빌드 산출물과 기록 파일뿐이므로, 나중에 머지되는 쪽이 `git merge origin/main` 뒤 다시 빌드합니다.

## 사람이 할 일

Antigravity 앱 세션에 이 지시를 넣습니다(시작 조건인 요청 57의 PR 머지는 충족됐습니다).

> `git fetch origin` 뒤 `git switch -c antigravity/variant-crossings-wide origin/main` 으로 브랜치를 만들고 `docs/gemini_requests/58_시안4_관계그래프_종형구성_넓힌범위_교차_Antigravity.md` 를 읽어 0절의 시작 조건을 확인한 다음 2절을 고치고 `main` 으로 가는 PR 을 연다. 확인은 재빌드(기본 범위와 넓힌 범위), 두 빌드의 `graph_check.py --alt-only --sizes 1920x1080`, 두 빌드의 `check58.py` 1920x1080 한 해상도, 한화생명 종형 하나의 결정성 확인, 용어 검사까지만 하고 고치기 전 값 측정, 1366x768 측정, 3개사 빌드, `graph_check.py` 전체 실행, `check56.py`, `pytest` 전체, 다른 탭의 측정은 생략한다(Claude 가 검수에서 실행한다). 끝나는 대로 바로 푸시하고 기록은 짧게 적는다. 한도가 다하면 거기까지 푸시하고 기록한다.

---

## 0. 출발 브랜치와 넘기는 방법

1. `git fetch origin` 뒤 `origin/main`에서 브랜치 `antigravity/variant-crossings-wide`를 만듭니다.
2. 시작 조건: 요청 57의 PR 머지(`ba4261e`)가 `origin/main`에 들어 있어야 합니다. `git merge-base --is-ancestor ba4261e origin/main && echo ok`가 `ok`를 출력하는지 확인합니다. 출력이 없으면 시작하지 않고 기록에만 적습니다.
3. `main`에 직접 푸시하지 않습니다. 끝나면 `main`으로 가는 PR을 엽니다.
4. 작업 중에 `origin/main`이 바뀌면 리베이스가 아니라 머지로 받습니다. `docs/antigravity_log.md`가 충돌하면 두 절을 모두 남기고, `site/proto/console4.html`은 손으로 합치지 않고 `python proto_src/console4/build.py`로 다시 빌드합니다.
5. 고치기 전 값은 측정하지 않아도 됩니다. 5-4절의 "지금 값"(Claude 쪽 서버에서 측정)을 고치기 전 값으로 씁니다. 고치는 동안과 끝낸 뒤의 측정은 1920x1080 한 해상도로 합니다(5-3절). 1366x768, 3개사 빌드, 점검 도구 전체 실행은 Claude가 검수에서 합니다.
6. 한도가 다하면 그때까지 고친 것을 커밋해 푸시하고, PR 글과 `docs/antigravity_log.md`에 어디까지 했는지 적습니다.

## 1. 배경

- 분석 화면은 지금 표준담보 범위를 좁혀서 보여 줍니다(`src/postlife/config.py`의 `SCREEN_GROUPS`, 보장 대분류 다섯: 암보장, 뇌혈관보장, 심장보장, 뇌심장보장, 공통보장. `SCREEN_TYPES`, 급부유형 다섯). 곧 표준담보 사전 전체로 넓힙니다. 넓힌 화면은 `scripts/export_app_data.py`와 `proto_src/graph/build_data.py`의 `--scope all`로 미리 만듭니다(5-1절). 이 문서의 "넓힌 범위"는 이 빌드입니다.
- 종형 구성 보기(`[data-gr-preset="variant"]`, SVG `#gr-vt-svg`)는 종형 하나를 가운데에 두고 특약, 급부, 표준담보를 바깥으로 갈수록 큰 원에 배치하는 방사형 레이아웃입니다. 표준담보 원은 보장 대분류별 부채꼴로 나뉩니다. 간선은 종형-특약(포함), 특약-급부(포함), 급부-표준담보(매핑), 표준담보-표준담보(담보 관계)의 네 종류입니다.
- 점검 도구의 종형 구성 검사(`graph_check.py`의 `alt_checks`, `alt_fails`)는 첫 해상도(1920x1080)에서 두 종형만 봅니다. 기본 기준 종형(`EPOST_P500129_8dba92`)과 종형 목록의 첫 종형(한화생명 간편가입형(1년), `HANWHALIFE_2597_3c2dbb`)입니다. 교차 한도는 `_8dba92`이거나 특약과 급부를 모두 표시하는 종형이면 35, 그 밖은 80입니다(`alt_fails`, 1090행). 이 기준값과 검사 코드는 바꾸지 않습니다.
- 측정에 쓴 빌드는 넷입니다. 모두 요청 57의 PR 머지 뒤 코드(`tab6.js`는 지금 `origin/main`과 같음), 2026-12-07 07:03 주간 마감 자료입니다.

  | 이름 | 자료 범위 | 만드는 방법 |
  | --- | --- | --- |
  | 기본 | 8개사, 기본 범위(배포 화면) | `python proto_src/console4/build.py` |
  | 3개사 | 우체국, 한화생명, 삼성화재, 기본 범위 | `--orgs EPOST,HANWHALIFE,SAMSUNGFIRE`(Claude 검수용) |
  | 넓힌 | 8개사, `--scope all`(표준담보 415개, 대분류 14개) | 5-1절 2번 |
  | config 넓힘 | `config.py`의 범위 값을 사전 전체로 바꾼 빌드(급부가 없는 담보 61개가 빠져 표준담보 355개, 대분류 11개) | 참고용. `config.py`는 수정 금지이므로 Antigravity는 만들지 않습니다 |

- 넓힌 빌드에서 한화생명 간편가입형(1년)은 노드 357, 간선 381(종형-특약 65, 특약-급부 146, 매핑 146, 담보 관계 24)이고 교차 230입니다. 기본 빌드에서는 노드 235, 간선 256, 교차 31입니다. 표시 급부 146개는 모두 표준담보 하나에만 매핑돼 있어, 한 급부가 여러 표준담보에 이어지는 경우는 원인이 아닙니다.

### 1-1. 원인(Claude 쪽 분석. 넓힌 빌드, 1920x1080, "주급부 먼저"를 끈 상태)

1. **교차의 구성**: 교차 230을 간선 종류의 조합으로 나누면 담보 관계 x 매핑 162, 특약-급부 x 특약-급부 29, 매핑 x 매핑 26, 담보 관계 x 담보 관계 13입니다. 기본 빌드(교차 31)는 담보 관계 x 종형-특약 13, 담보 관계 x 특약-급부 8, 담보 관계 x 매핑 3, 담보 관계 x 담보 관계 7입니다. 교차 230건 가운데 153건은 양쪽 간선이 모두 기본 범위에도 있는 담보의 간선이고, 새 대분류 담보끼리의 교차는 36건입니다. 새 담보 자체보다, 새 대분류가 들어오면서 기존 담보의 위치가 바뀐 것이 주된 원인입니다.
2. **교차가 많은 간선**: 대분류를 넘거나 멀리 떨어진 담보 관계 간선입니다(교차 수 순서).
   - 암 중환자실 치료비(암보장)에서 중환자실 치료비(공통보장): 42
   - 뇌심장보장의 에크모, 지속적신대체요법, 저체온요법 치료비 등 네 건에서 공통보장의 같은 이름 담보: 각 32
   - 같은 대분류 안이지만 특약 그룹이 달라 멀리 떨어진 관계: 질병 수술비에서 종별 수술비 15, 항암약물치료비에서 항암방사선 약물치료비(통합) 13, 항암양성자 중입자방사선치료비에서 항암방사선치료비 12

   이 간선들은 양 끝의 각도 차가 65~96도인데, 표준담보 원 안쪽(반지름 비 0.70~0.86)으로 휘는 2차 곡선으로 그려집니다. 그래서 그 각도 범위에 있는 표준담보의 매핑 간선(반지름 비 0.67~0.90)을 모두 가로지릅니다.
3. **레이아웃 단계별 원인**(`tab6.js`의 `vtLayout`, 7933행부터):
   - (가) **부채꼴 순서**: `domOrder`(225행)가 14개 대분류를 암, 뇌혈관, 심장, 뇌심장, 공통 다음에 새 대분류 9개를 이어 붙인 순서로 돌려줍니다. 기본 범위에서는 원을 한 바퀴 돌아 공통보장과 암보장이 이웃하는데, 넓힌 범위에서는 그 사이에 특정질병보장(표준담보 30개) 등 새 대분류가 들어가 둘이 멀어집니다. 한화 종형의 부채꼴 구간은 암보장 0~0.209, 공통보장 0.400~0.671, 특정질병보장 0.671~0.867(한 바퀴를 1로 둔 값)입니다.
   - (나) **부채꼴 안의 순서**(8114~8186행, `kLim <= 1` 분기): 표준담보를 대표 특약별 그룹(`groups`)으로 나누고, 그룹 사이의 담보 관계로 연결 요소(`comps`)를 만든 뒤 평균 `pull`로 정렬합니다. 그룹 안은 표준담보 번호 순서로 너비 우선 탐색합니다. 그래서 질병통합치료보장특약 그룹(`pull` -0.183)이 담보 관계로 수술보장특약, 고액치료비 그룹과 한 요소로 합쳐져 평균 0.061이 되고 공통보장 부채꼴 가운데로 갑니다. 그 그룹 안에서도 에크모 등 네 담보가 번호 순서로 가운데(각도 199~206도)에 놓입니다. 공통보장 부채꼴의 시작은 144도입니다.
   - (다) **담보 관계 곡선 고르기**(8390~8447행): 후보는 2차 곡선 17개뿐입니다. 바깥쪽 후보는 곡선 양 끝이 원 안으로 들어가 이웃 표준담보 노드를 10~18개 지나므로 벌점(노드 하나에 100)을 받습니다. 암 중환자실 간선의 후보 점수는 바깥 후보 1817, 1311, 1008, 안쪽 후보 최저 38이라, 매핑 간선 38개를 가로지르는 안쪽 곡선이 뽑힙니다.
   - (라) 대표 급부 고르기(`kLim` 1의 특약 집합 덮기, 8000행부터)는 이번 교차와 관계가 적습니다. 참고 수정안은 이 단계를 바꾸지 않고 교차를 42까지 줄였습니다.
4. **1366x768**: 참고 수정안 적용 뒤에도 한화 종형의 교차가 89로 80을 넘습니다. 남은 89 가운데 특약-급부끼리 41, 매핑끼리 38입니다. 둘레가 짧아 급부와 표준담보가 3단 지그재그로 배치되면서 이웃한 방사형 간선끼리 교차합니다. 각도 배치(`circSpread`, `pavaSpread`와 3단 배치) 단계의 문제라 부채꼴 순서와 관계 곡선만으로는 줄지 않습니다. 점검 도구는 1366x768에서 종형 구성 검사를 하지 않으므로 이번 끝내는 기준이 아닙니다(3절 알림 1).

### 1-2. 참고 수정안

Claude 쪽에서 `vtLayout` 세 곳을 고쳐 값을 확인했습니다(85행 추가, 6행 삭제, diff 는 부록 A). 세 곳 모두 대분류가 6개를 넘을 때(`nSec > 6`)만 동작하므로 기본 범위와 3개사 빌드는 모든 종형, 두 해상도, 버튼을 끈 상태와 켠 상태에서 측정값이 하나도 바뀌지 않았습니다.

1. **부채꼴 순서 후보**(새 함수 `vtSectorOrders`, `vtLayout` 시작 부분과 `secW` 계산 직전): 대분류가 6개 이하이면 `domOrder` 하나뿐이고, 넓힌 범위에서는 후보가 셋입니다. `domOrder` 그대로, 새 대분류를 첫 대분류(암보장) 바로 뒤에 두고 뇌혈관, 심장, 뇌심장, 공통을 맨 뒤로 보낸 순서(공통보장이 암보장, 뇌심장보장과 이웃), 상해보장을 공통보장 바로 뒤로 옮긴 순서입니다. 종형마다 두 값의 합을 비용으로 계산해 가장 작은 후보를 씁니다. 하나는 대분류를 넘는 담보 관계의 부채꼴 가운데 각도 차 합이고, 다른 하나는 특약마다 급부의 대분류 각도가 특약 평균 각도에서 떨어진 거리의 제곱 x 4의 합입니다. 비용이 같으면 `domOrder`를 씁니다. 색과 범례는 `domIdxOf`를 쓰므로 바뀌지 않습니다.
2. **부채꼴 안의 순서**(`kLim <= 1` 분기): 특약 그룹 안에서 다른 대분류와 담보 관계가 있는 표준담보를 그 대분류 쪽 끝에 둡니다(`sPull`). 같은 쪽으로 끌리는 것끼리는, 앞서 배치한 연결된 표준담보의 위치가 가까운 것을 경계 쪽에 두어 관계 곡선이 서로 감싸게 합니다(`sNest`). 기본 범위의 비교 함수는 원래와 같은 `(x - y)`입니다.
3. **담보 관계 곡선 후보**(8409행 `const ok = cands.filter` 앞): 넓힌 범위에서 3차 곡선 후보 15개를 추가합니다. 양 끝 노드의 바깥 법선 방향으로 h(26, 36, 50px, 간선 길이의 0.3배, 0.45배)만큼 나가고, 접선 방향 성분은 길이의 0, 0.2, 0.35배입니다. 고른 후보가 3차 곡선이면 간선에 `c1`, `c2`를 넣어 `vtSVG`(8592행)가 `C` 경로로 그립니다. 점검 도구의 `CURVE_RE`가 `C` 경로를 받으므로 `orthogonal_edges`는 0입니다.

참고 수정안의 결과(5-4절에 전체 표):

- 넓힌 빌드의 한화생명 간편가입형(1년), 끈 상태 교차(괄호 안은 켠 상태): 1920x1080 230(333)에서 42(105), 1366x768 270(420)에서 89(199). 1920x1080 교차 42는 특약-급부끼리 17, 매핑끼리 17, 담보 관계끼리 8이고, 담보 관계 x 매핑은 162에서 0이 됐습니다.
- 점검 도구 `--alt-only --sizes 1920x1080`: 넓힌 빌드 실패 1(교차 230)에서 0(42), 기본 빌드 0(31) 그대로. 전체 실행은 넓힌 빌드 상태 2,052개 실패 0, 기본 빌드 상태 1,944개 실패 0입니다.
- 넓힌 빌드 전 종형: 끈 상태 교차 합 3299에서 2032(1920x1080), 3480에서 2009(1366x768). 한도 초과 종형 16에서 6(1920x1080), 20에서 13(1366x768). 나빠진 종형은 둘입니다: `EPOST_P400069_00c863` 55에서 79(1920x1080, 한도 35는 고치기 전부터 넘음), `HYUNDAI_131A_4be193` 163에서 182(1920x1080), 281에서 290(1366x768). 부채꼴 순서를 고르는 비용식이 근사라 이 두 종형에서는 실제 교차가 더 많은 순서를 골랐습니다.
- 노드 겹침, 이름표 겹침, 이름표 밖 나감, 가로 스크롤, 선형 간선이 새로 생긴 종형은 0입니다. `kLim` 1 종형 전부에서 켠 상태 `notMain` 0, `pressed` true, `std_no_ben` 0, `badge_ok` 참, 다시 끈 상태가 처음과 같습니다.
- 결정성: 다시 불러온 두 번의 측정에서 세 종형(한화, `HYUNDAI_131A_4be193`, `MERITZ_6AFLT_64162a`), 두 해상도, 끈 상태와 켠 상태의 장면 JSON 이 바이트 단위로 같았습니다. 정렬은 모두 번호를 마지막 비교 기준으로 쓰고 `Math.random`을 쓰지 않습니다.
- 계산 시간(`data-gr-ms`): 넓힌 빌드 한화 1920x1080이 35.7ms에서 37.7~51.0ms(세 번 측정, 서버 부하로 흔들림)입니다.

테스트한 다른 방법(참고):

- 부채꼴 순서를 하나로 고정하는 방법(diff 의 2, 3번은 유지): `domOrder` 그대로이면 한화 1920x1080 끈 상태 66, 1366x768 157입니다. 새 대분류를 암보장 뒤에 두면 한화 103, 166이고 `SAMSUNGLIFE_LP0842003AB01V10A01_cba680`이 146에서 319로 나빠집니다. 상해보장을 공통보장 뒤에 두면 한화 42, 89이고 `EPOST_P400083_33bf47`이 297에서 377로 나빠집니다.
- 후보 순서마다 배치를 모두 계산해 실제 교차가 가장 적은 순서를 쓰는 방법: 한화 42, 89이고 넓힌 빌드 전 종형에서 나빠진 종형이 0입니다(끈 상태 교차 합 1920x1080 1828, 1366x768 1874). 대신 `vtLayout` 시간이 약 3.5배로 늘어(한화 1920x1080 109.3ms, `HYUNDAI_131A_4be193` 1366x768 230.1ms) 참고 수정안에 넣지 않았습니다. 이 방법을 쓰면 레이아웃 캐시 키(`vtCache`, 7935행)에 순서 후보가 들어가지 않으므로 후보별 내부 계산 결과를 캐시에 넣지 않게 해야 합니다.
- 원을 따라 도는 곡선 후보(제어점을 원 바깥 각도에 둔 것)는 양 끝에서 이웃 노드를 지나 선택되지 않아 뺐습니다.

## 2. 고칠 것

모든 기준에 공통으로 지킬 것:

- 사용자가 정한 디자인은 바꾸지 않습니다. 글자 크기를 줄이지 않고, 새 색과 새 문구를 추가하지 않습니다.
- 표시를 줄여서 맞추지 않습니다. 대표 급부 고르기(`kLim` 반복, 특약 집합 덮기, 주급부 우선)와 표시 급부 수, 특약 수, 표준담보 수는 바꾸지 않습니다(요청 56의 금지 사항과 같습니다).
- 점검 도구(`graph_check.py`)의 기준값(35, 80)과 검사 코드를 바꾸지 않습니다.
- 구현 방법은 정하지 않습니다. 1-2절의 참고 수정안은 "이렇게 하면 이 값이 나왔다"는 참고이며, 그대로 옮겨도 되고 더 나은 방법을 써도 됩니다. 선택한 방법과 이유를 기록에 적습니다.

### 1번. 넓힌 범위에서 한화생명 간편가입형(1년)의 종형 구성 보기 교차가 한도 80을 넘음

- **현상**: 넓힌 빌드를 1920x1080으로 열고 관계 그래프 탭에서 보기 방식을 종형 구성으로 바꾸면, 첫 종형인 한화생명 간편가입형(1년)(`HANWHALIFE_2597_3c2dbb`)의 교차가 230입니다(한도 80). 점검 도구 `--alt-only`의 실패 목록에 `variant|HANWHALIFE_2597_3c2dbb:crossings>80`이 나옵니다. 같은 상품의 다른 세 종형(`_aeb54c`, `_f279bf`, `_20d049`)도 230입니다. 배포 화면(기본 빌드)에서는 31이고 점검 도구 실패는 0입니다.
- **재현**: 넓힌 빌드(5-1절 2번)에 `python proto_src/console4/graph_check.py --alt-only --sizes 1920x1080 --html out/console4_wide.html --out out/gc58_alt_wide.json`. 마지막 행이 `실패 ['variant|HANWHALIFE_2597_3c2dbb:crossings>80']`입니다. `check58.py`로는 `python out/check58.py out/console4_wide.html out/c58_hw.json --vids HANWHALIFE_2597_3c2dbb`(약 10초)의 출력에서 `교차 끔 230 켬 333`입니다.
- **위치**(요청 57의 PR 머지 뒤 `origin/main`의 `tab6.js`):
  - 225행 `function domOrder(g)`: 대분류 순서. 색, 범례, 대분류 필터, 허브가 이 순서를 씁니다. 바꾸지 않습니다(요구 3).
  - 7933행 `function vtLayout(g, vi, W, H)`. 7935행 캐시 키, 7939행 `const domsAll = domOrder(g);`, 7952~7958행 `nSec`, `emptyW`, `activePad`, `secW`(부채꼴 폭).
  - 8000행 `if (kLim <= 1 && perStd.size > 0) {`: 대표 급부 고르기(특약 집합 덮기). 바꾸지 않습니다.
  - 8114~8186행 `if (kLim != null && kLim <= 1 && ss.length > 2) {`: 부채꼴 안의 표준담보 순서(특약 그룹 `groups`, 연결 요소 `comps`, 8168행 `comps.sort`, 그룹 안 번호 순서 너비 우선 탐색).
  - 8390~8447행 `// 5) 담보 관계`: 담보 관계 곡선 후보 만들기와 고르기. 8409행 `const ok = cands.filter`, 8447행 `rels.forEach(rl => { const [c, pts] = rl.cands[rl.pick]; edges.push(...) })`.
  - 8568행 `function vtSVG(g, c, lay)`. 8592행 `if (e.c1 && e.c2)`이면 3차 곡선(`C`)으로 그립니다. 7852행 `cubicPts`.
- **요구**:
  1. 넓힌 빌드 1920x1080에서 한화생명 간편가입형(1년) 네 종형의 끈 상태 교차를 80 이하로 줄여 점검 도구의 종형 구성 검사 실패를 0으로 만듭니다. 교차는 배치(부채꼴 순서, 부채꼴 안의 순서, 각도, 곡선 모양)로 줄입니다.
  2. 기본 범위(대분류 5개)의 배치는 바꾸지 않습니다. 기본 빌드와 3개사 빌드의 모든 종형에서 교차, 노드 겹침, 이름표 항목이 고치기 전보다 늘지 않아야 합니다(5-4절의 기준표). 참고 수정안은 `nSec > 6` 조건으로 기본 범위의 값을 하나도 바꾸지 않았습니다. 대분류 수 조건 없이 부채꼴 안의 순서나 곡선 후보를 바꾸면 배포 화면의 `kLim` 1 종형 22개(1366x768은 24개)의 교차, 대표 급부 각도, 요청 56의 끈 상태 측정값이 함께 바뀌어 요청 53과 56의 끝내는 기준(한화 끈 상태 31과 79 이하, 기본 기준 종형 교차 0)을 다시 확인해야 합니다. 기본 범위의 값을 바꾸는 방법이 더 낫다고 보면 코드에 넣지 말고 PR 글의 "제안"에 전후 수치를 적습니다.
  3. 부채꼴 순서를 바꿀 때 `domOrder` 자체(`g.domOrder`)를 바꾸지 않습니다. 대분류 필터, 허브, 색 순서가 모두 바뀝니다. 종형 구성 보기 안에서만 쓰는 순서로 합니다(참고 수정안의 `vtSectorOrders`처럼). 색과 범례는 지금처럼 `domIdxOf` 기준이어야 합니다.
  4. "주급부 먼저" 버튼(요청 56)의 기준을 유지합니다: `kLim` 1 종형의 켠 상태 `pressed` true, `notMain` 0, `std_no_ben` 0, `badge_ok` 참, 다시 끈 상태가 처음과 같음.
  5. 결정성: 같은 빌드를 다시 열어 같은 종형을 그리면 장면이 바이트 단위로 같아야 합니다. `Math.random`과 시각에 의존하는 값을 쓰지 않고, 정렬은 마지막 비교 기준을 번호로 둡니다.
  6. 넓힌 빌드의 다른 종형은 가능하면 나빠지지 않게 합니다(참고 수정안은 `EPOST_P400069_00c863`과 `HYUNDAI_131A_4be193` 두 종형이 나빠졌습니다). 머지 조건은 아니고, 나빠진 종형이 있으면 그 종형과 전후 값을 PR 글에 적습니다.
  7. 계산 시간: 숫자 기준은 PC마다 값이 달라 두지 않습니다. 넓힌 빌드 1920x1080에서 한화 종형만 세 번 실행해(5-3절의 `--vids` 명령) 출력의 `ms`(`data-gr-ms`, `vtLayout` 계산 시간) 가운데 가장 작은 값을 PR 글에 적습니다. Claude 쪽 서버의 값은 고치기 전 35.7ms, 참고 수정안 37.7~51.0ms(서버 부하로 흔들림)였습니다. 종형 하나의 배치 계산을 후보마다 처음부터 반복해 시간이 몇 배로 느는 방법(1-2절의 "후보 순서마다 배치를 모두 계산"은 약 3.5배)은 코드에 넣지 말고 PR 글의 "제안"에 전후 수치와 함께 적습니다(사용자와 정합니다). 전후 비교는 Claude가 검수에서 같은 서버로 합니다(끝내는 기준 6).
- **끝내는 기준**(1~5는 Antigravity가 확인해 PR 글에 적고, 6~8은 Claude가 검수에서 합니다):
  1. 넓힌 빌드의 `graph_check.py --alt-only --sizes 1920x1080`: 실패 0(마지막 행 `실패 []`). 지금 값은 실패 1(`variant|HANWHALIFE_2597_3c2dbb:crossings>80`, 교차 230)입니다. 기본 빌드의 같은 명령도 실패 0(지금 값과 같음. 한화 교차 31, 기본 기준 종형 교차 0)입니다.
  2. 기본 빌드의 `check58.py` 1920x1080(종형 전부): 요약 행이 5-4절 지금 값과 같습니다. "끈 상태 교차 합 1750 켠 상태 교차 합 2091 | 한도 초과(끈 상태) 5 | 노드 겹침 종형 0/0 이름표 문제 종형 0/0 배치 문제 종형 0/0 | 규칙 위반 0 | pageerror 0"이고, 한도 초과 종형 다섯과 값도 같습니다. 종형별 행이 5-4절 기준표와 다르면(특히 늘어난 종형이 있으면) PR 글에 적습니다.
  3. 넓힌 빌드의 `check58.py` 1920x1080(종형 전부): 한화생명 간편가입형(1년) 네 종형의 "교차 끔" 값이 80 이하, 요약 행의 "노드 겹침 종형 0/0 이름표 문제 종형 0/0 배치 문제 종형 0/0 | 규칙 위반 0 | pageerror 0". 요약 행 전체와 한도 초과 종형 목록, 5-4절 기준표보다 늘어난 종형과 값을 PR 글에 적습니다.
  4. 결정성: 넓힌 빌드에서 `check58.py --vids HANWHALIFE_2597_3c2dbb --scene-dir`를 두 번 실행해 저장한 장면 폴더 둘이 `diff -r`로 같습니다(5-3절).
  5. 용어 검사(`python proto_src/console4/terms_check.py --built`) 0건. 고친 내용을 커밋한 뒤 `python proto_src/console4/build.py`를 다시 실행해도 `git status`에 변경이 없습니다. `git diff origin/main --stat`에 4절의 수정 가능 파일만 있고 `graph_check.py`가 없습니다. 글자 크기와 색 값을 추가하지 않았는지는 `git diff origin/main -- proto_src/console4/tab6.js | grep -E '^\+' | grep -ciE 'font-size|fontSize|#[0-9a-f]{3,8}\b|rgba?\(|hsla?\('`의 출력이 0인지로 확인합니다(참고 수정안은 0). 0이 아니면 잡힌 행이 글자 크기나 색 값이 아닌 이유를 PR 글에 적습니다. 추가 행의 문자열에 한글이 있으면 그것이 이미 쓰이는 자료 값이고 화면에 새로 표시되는 문구가 아님을 PR 글에 한 줄로 적습니다(참고 수정안의 한글 문자열은 대분류 이름 `'상해보장'`과 간선 종류 `'담보 관계'` 둘이며 모두 자료 값입니다).
  6. (Claude 검수) `check58.py` 두 해상도(1920x1080, 1366x768)와 `--cmp`: 기본 빌드와 3개사 빌드는 고치기 전 결과와 비교해 "나빠진 0 규칙 위반 0"(참고 수정안은 "값이 달라진 0"). 넓힌 빌드는 "규칙 위반 0"이고, 나빠진 종형은 요구 6에 따라 PR 글과 대조합니다. config 넓힘 빌드도 같은 방법으로 측정해 참고로 기록합니다. 넓힌 빌드 종형 전부의 끈 상태 `ms` 합을 고치기 전과 비교합니다(Claude 쪽 서버의 고치기 전 값은 1920x1080 531.5, 1366x768 625.1이고 참고 수정안은 594.4, 683.8).
  7. (Claude 검수) 넓힌 빌드에서 세 종형(한화, `HYUNDAI_131A_4be193`, `MERITZ_6AFLT_64162a`), 두 해상도의 결정성. 요청 56의 `check56.py`(기본 빌드): 끝내는 기준 유지.
  8. (Claude 검수) `graph_check.py` 전체 실행(기본 빌드, 넓힌 빌드, 3개사 빌드): 실패 0. `python -m pytest -q` 실패 0. 넓힌 빌드 1920x1080에서 한화 종형의 캡처를 보고, 바깥으로 도는 곡선이 표준담보 이름표와 `+N` 배지를 지나는 모양(3절 알림 3)을 사용자에게 확인받습니다.

## 3. 알림 (고치지 않아도 됩니다)

분석에서 나온 것 가운데 이 문서에서 고치라고 하지 않는 것입니다. 고치지 않아도 되고, 원인이나 의견이 있으면 PR 글의 "알림에 대한 의견"에 적습니다. 코드에 넣으려면 먼저 PR 글에 제안으로 적습니다(사용자와 정합니다).

1. **1366x768의 한화 종형**: 참고 수정안 적용 뒤에도 89로 80을 넘습니다. 남은 교차는 대부분 특약-급부끼리(41), 매핑끼리(38)의 교차이고, 둘레가 짧아 생기는 3단 지그재그 배치 때문입니다. 줄이려면 각도 배치 단계(`circSpread`의 지그재그, 표준담보 3단 배치)를 손봐야 하며 테스트하지 않아 측정값이 없습니다. 점검 도구는 1366x768에서 종형 구성 검사를 하지 않습니다. 이 해상도의 기준은 사용자와 정할 일입니다.
2. **점검 도구가 보지 않는 종형의 한도 초과**: 점검 도구는 두 종형만 검사하므로, 통과가 다른 종형의 통과를 뜻하지 않습니다.
   - 배포 화면(기본 빌드)에서도 이미 5개 종형이 1920x1080 한도를 넘습니다: `EPOST_P400083_33bf47`과 `EPOST_P400085_e0a7cd` 287(`kLim` 10), `SAMSUNGLIFE_LP0825003AB01K01_cd01cf` 336, `SAMSUNGLIFE_LP0842003AB01V10A01_cba680` 179(`kLim` 2), `HYUNDAI_131A_4be193` 93. `kLim`이 1이 아니어서 부채꼴 안의 순서 분기를 타지 않는 종형이 포함돼 있어 이번 원인과 별개입니다.
   - 넓힌 빌드는 참고 수정안 적용 뒤에도 1920x1080에서 6개(`EPOST_P400083_33bf47`, `EPOST_P400085_e0a7cd` 297, `EPOST_P400069_00c863` 79, `HYUNDAI_131A_4be193` 182, `MERITZ_6AFLT_64162a` 102, `SAMSUNGLIFE_LP0842003AB01V10A01_cba680` 146), 1366x768에서 13개가 한도를 넘습니다.
3. **바깥으로 도는 3차 곡선의 모양**: 참고 수정안의 바깥 곡선은 표준담보 이름표와 `+N` 배지가 있는 띠를 지나갑니다. 이름표 마스크 때문에 이름표 밑에서는 선이 끊겨 보이고, `+N` 배지 위를 지나는 곳이 있습니다(넓힌 빌드 한화 종형, 암 중환자실 치료비에서 중환자실 치료비로 가는 긴 점선). 점검 도구는 선과 이름표의 겹침을 세지 않으므로 통과하지만 디자인 확인이 필요합니다. 같은 방법을 쓰면 PR 글에 이 부분의 캡처를 붙입니다.
4. **config 넓힘과 `--scope all`의 차이**: 실제로 범위를 넓히는 방법(`config.py`의 범위 값 변경)으로 만든 빌드는 표준담보 355개, 대분류 11개로 `--scope all`(415개, 14개)과 다릅니다. 참고 수정안의 값은 config 넓힘 빌드에서 한화 1920x1080 263에서 30, 1366x768 280에서 80이었습니다. Antigravity는 `config.py`를 고치지 않으므로 이 빌드는 Claude가 검수에서 측정합니다.

## 4. 고치지 않을 것, 수정할 수 있는 파일과 금지 파일

- **고치지 않을 것**: 기본 범위(대분류 5개)의 종형 구성 보기 배치, 대표 급부 고르기와 표시 급부, 특약, 표준담보 수, "주급부 먼저" 버튼의 동작(요청 56), 대분류 순서(`domOrder`)와 색, 범례, 대분류 필터, 담보별 연결 보기와 시장 동향 보기, 전체 화면 모드(요청 52), 관계 그래프 밖의 탭, 비교 결과와 그 색, 3절의 알림 항목.
- **수정 가능**: `proto_src/console4/tab6.js`, 빌드 산출물 `site/proto/console4.html`(`python proto_src/console4/build.py`로만), 기록 `docs/antigravity_log.md`. `site/proto/graph2.html`은 `proto_src/graph/tpl.html`로 빌드하고 `tab6.js`를 쓰지 않으므로 이번에는 바뀌지 않아야 합니다(바뀌었으면 PR 글에 이유를 적습니다).
- **수정 금지**: 화면 자료(`proto_src/console4/*.json`, `proto_src/graph/graph.json`), 점검 도구(`graph_check.py`, `shoot.py`, `terms_check.py`)와 그 기준값, `core.js`, `tab1.js`~`tab5.js`, `tab4.src.js`, `tab4.css`, `tab5.css`, `tab6.css`, `style.css`, `src/`, `scripts/`, `tests/`, `data/`, `docs/`(기록 파일 제외), `site/`의 다른 파일, `src/postlife/config.py`의 화면 범위 설정. 측정 스크립트는 저장소 밖(`out/`)에 두고 결과만 기록합니다.

## 5. 확인 방법

### 5-1. 테스트 빌드

요청 57의 5-1절과 같은 명령입니다. 모두 저장소 밖(git 제외 폴더 `out/`)에 만들고 커밋하지 않습니다. 화면 코드를 고칠 때마다 넓힌 빌드는 복사부터 다시 합니다.

```bash
mkdir -p out
# 1. 기본 범위(배포 화면)
python proto_src/console4/build.py

# 2. 넓힌 범위(화면 코드를 고칠 때마다 복사부터 다시 한다)
rm -rf out/console4_wide && cp -r proto_src/console4 out/console4_wide
python scripts/export_app_data.py --out out/console4_wide --scope all
python proto_src/graph/build_data.py out/console4_wide/graph.json --scope all
python proto_src/console4/build.py out/console4_wide.html --src out/console4_wide
```

- 고치기 전에 1번 명령만 실행하면 `git status`에 변경이 없어야 합니다.
- `--scope all`의 출력 경로를 빠뜨리면 커밋되는 위치에 넓힌 자료가 들어갑니다. `export_app_data.py`와 `build_data.py`는 이 경우 멈추지만 `build.py`는 막지 않으므로 넓힌 빌드의 출력 경로(`out/console4_wide.html`)를 꼭 줍니다.
- 고치기 전 빌드가 필요하면(필수 아님) 브랜치를 만든 직후 고치기 전에 `git show origin/main:site/proto/console4.html > out/base_before.html`과, 위 2번을 출력 폴더 `out/console4_wide_before`, 출력 파일 `out/console4_wide_before.html`로 한 번 실행합니다.
- 3개사 빌드(Claude 검수용): 2번과 같은 순서로 `--scope all` 대신 `--orgs EPOST,HANWHALIFE,SAMSUNGFIRE`를 줍니다.

### 5-2. 측정 스크립트 `check58.py`

아래 전문을 `out/check58.py`로 저장하고 저장소 루트에서 `PYTHONPATH=src`로 실행합니다. Claude 쪽 분석 에이전트가 요청 56의 `check56.py`를 바탕으로 만든 전 종형 측정 스크립트에 요약(`--summary`)과 비교(`--cmp`)를 더한 것입니다. 교차, 겹침, 이름표 항목의 정의는 `graph_check.py`의 `alt_layout`, `vt_check`와 같고, 한도는 `alt_fails`와 같습니다. 교차는 점 상자로 먼저 거르되 결과는 `alt_layout`과 같습니다(`--verify`로 대조. Claude 쪽에서 넓힌 빌드 한화 종형 230으로 일치를 확인).

```python
"""요청 58 측정. 저장소 밖 임시 폴더(out/)에 두고 저장소 루트에서 PYTHONPATH=src 로 실행한다(스크립트와 출력은 커밋하지 않는다).
Playwright(Chromium)가 필요하고, 외부 요청 없이 로컬 HTML만 file:// 로 연다.
graph_check.py 의 wait_tensor, wait_alt, open_node, ALT_JS, VT_EXPECT_JS, alt_layout, vt_check, seg_check, CURVE_RE 를 그대로 쓴다.

쓰기: python check58.py <HTML> <결과 JSON> [--sizes 1920x1080,...] [--vids 종형ID,...] [--scene-dir 폴더] [--verify]
  관계 그래프 탭의 종형 구성 보기에서 화면 자료의 종형 전부(--vids 를 주면 그 종형만)를 차례로 열고,
  "주급부 먼저" 버튼(data-gr-vf="main")을 끈 상태(off), 켠 상태(on), 다시 끈 상태(off2)를 측정한다. --sizes 의 기본은 1920x1080.
  교차 수는 graph_check.py 의 alt_layout 과 같은 정의로 세되, 두 간선의 점 상자(bbox)가 겹치지 않으면 건너뛰어 빠르게 센다
  (결과는 같다. --verify 를 붙이면 alt_layout 의 값과 종형마다 대조하고, 다르면 멈춘다. 느리다).
  --scene-dir 를 주면 끈 상태와 켠 상태의 장면(ALT_JS 결과)을 <폴더>/<해상도>/<종형ID>_off.json, _on.json 으로 저장한다(결정성 비교용).
요약: python check58.py --summary <결과 JSON>
  측정 끝에도 같은 요약을 출력한다. 해상도마다 한 행.
비교: python check58.py --cmp <고치기 전 결과 JSON> <고친 뒤 결과 JSON>
  두 결과에 모두 있는 (해상도, 종형, 상태)에서 값이 달라진 것, 나빠진 것(교차, 겹침, 이름표, 가로 스크롤, 선형 간선 등이 늘어난 것),
  "주급부 먼저" 규칙 위반을 출력한다. 마지막 행이 "값이 달라진 N 나빠진 N 규칙 위반 N" 이다.

종형마다 기록하는 값(상태별)
  kLim        : #gr-vt-svg 의 data-gr-k-lim(표준담보마다 표시하는 대표 급부 수 상한. 빈 값이면 제한 없음)
  ms          : #gr-vt-svg 의 data-gr-ms(vtLayout 계산 시간)
  nodes, edges, crossings, node_overlap, node_box_overlap, label_overlap, label_node_overlap, label_box_overlap,
  label_outside, label_font_min, line_edges, orthogonal_edges, node_outside, hscroll : graph_check.py 의 alt_layout 값
  riders, shownBens, shownMain, stds : 표시된 특약, 급부, 그 가운데 주급부, 표준담보 수
  notMain     : 주급부 후보가 있는데 표시된 대표 급부 가운데 주급부가 없는 표준담보 수(요청 56 check56.py 와 같은 정의)
  std_no_ben  : 표시된 표준담보 가운데 표시된 급부와 잇는 간선이 없는 것의 수
  badge_sum, badge_ok, unmapped_ok, riders_all_shown, bens_all_shown : graph_check.py 의 vt_check 값
  idsHash     : 표시 급부 ID 목록(정렬)의 sha1 앞 12자리
종형마다: lim(교차 한도. graph_check.py 의 alt_fails 와 같이 _8dba92 이거나 특약과 급부를 모두 표시하면 35, 그 밖은 80),
  off2_same(다시 끈 상태가 처음 끈 상태와 표시 급부, 교차가 같은가), changed(켠 상태의 표시 급부가 끈 상태와 다른가)
"""
import asyncio, hashlib, itertools, json, sys, time
from pathlib import Path

sys.path.insert(0, str(Path('proto_src/console4').resolve()))
import graph_check as gc  # noqa: E402

VIDS_JS = """() => { const raw = JSON.parse(document.getElementById('graph-data').textContent);
  const NK = Object.fromEntries(raw.kinds.map((n, i) => [n, i]));
  return raw.nodes.filter(n => n[1] === NK['종형']).map(n => [n[0], n[2], n[3]]); }"""

# 주급부 후보와 표시 상태(요청 56 check56.py 의 ROLE_JS 에 ms 를 더함)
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
  return { kLim: svg.dataset.grKLim, ms: +svg.dataset.grMs, pressed: btn ? btn.getAttribute('aria-pressed') : null,
           shownBens: shown.length, shownMain: shown.filter(b => role[b] === '주급부').length, stds: stds.length, notMain,
           ids: shown.slice().sort() };
}"""

VERIFY = False


def bbox(pts):
    xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
    return (min(xs), min(ys), max(xs), max(ys))


def fast_cross(edges):
    """alt_layout 과 같은 교차 정의(끝점을 공유하는 두 간선은 세지 않고, 두 간선 사이의 교차는 한 번만 센다). 점 상자가 겹치지 않는 두 간선은 건너뛴다."""
    bb = [bbox(e['pts']) if e['pts'] else (0, 0, -1, -1) for e in edges]
    cross = 0
    for ia, ib in itertools.combinations(range(len(edges)), 2):
        a, b = edges[ia], edges[ib]
        if {a['s'], a['t']} & {b['s'], b['t']}:
            continue
        A, B = bb[ia], bb[ib]
        if A[2] < B[0] or B[2] < A[0] or A[3] < B[1] or B[3] < A[1]:
            continue
        hit = False
        for i in range(len(a['pts']) - 1):
            for j in range(len(b['pts']) - 1):
                if gc.seg_cross((*a['pts'][i], *a['pts'][i + 1]), (*b['pts'][j], *b['pts'][j + 1])):
                    hit = True; break
            if hit:
                break
        cross += hit
    return cross


def layout(sc):
    """alt_layout 에서 교차 계산만 빠른 계산으로 바꾼다(나머지 항목은 alt_layout 그대로)."""
    edges = sc['edges']
    sc2 = dict(sc); sc2['edges'] = []
    L = gc.alt_layout(sc2)
    L['edges'] = len(edges)
    L['orthogonal_edges'] = sc['lineEdges'] + sum(1 for e in edges if e['tag'] != 'path' or not gc.CURVE_RE.fullmatch(e['d']))
    L['crossings'] = fast_cross(edges)
    if VERIFY:
        L0 = gc.alt_layout(sc)
        assert L0['crossings'] == L['crossings'], (L0['crossings'], L['crossings'])
    return L


LKEYS = ('nodes', 'edges', 'crossings', 'node_overlap', 'node_box_overlap', 'label_overlap', 'label_node_overlap',
         'label_box_overlap', 'label_outside', 'label_font_min', 'line_edges', 'orthogonal_edges', 'node_outside', 'hscroll')


def metrics(sc, exp):
    std = {n['id'] for n in sc['nodes'] if n['kind'] == '표준담보'}
    ben = {n['id'] for n in sc['nodes'] if n['kind'] == '급부'}
    to_ben = set()
    for e in sc['edges']:
        for a, b in ((e['s'], e['t']), (e['t'], e['s'])):
            if a in std and b in ben:
                to_ben.add(a)
    L, D = layout(sc), gc.vt_check(sc, exp)
    out = {k: L[k] for k in LKEYS}
    out.update({'riders': sum(1 for n in sc['nodes'] if n['kind'] == '특약'), 'std_no_ben': len(std - to_ben),
                'badge_sum': D['badge_sum'], 'badge_ok': D['badge_ok'], 'unmapped_ok': D['unmapped_ok'],
                'riders_all_shown': D['riders_all_shown'], 'bens_all_shown': D['bens_all_shown']})
    return out


async def state(pg, vid, scene_dir=None, tag=''):
    r = await pg.evaluate(ROLE_JS, vid)
    sc = await pg.evaluate(gc.ALT_JS)
    r.update(metrics(sc, await pg.evaluate(gc.VT_EXPECT_JS, vid)))
    if scene_dir:
        Path(scene_dir).mkdir(parents=True, exist_ok=True)
        Path(scene_dir, f'{vid}_{tag}.json').write_text(json.dumps(sc, ensure_ascii=False), encoding='utf-8')
    return r


async def click_main(pg):
    await pg.evaluate("(s) => document.querySelector(s).click()", '[data-gr-vf="main"]')
    await pg.wait_for_timeout(300)
    await gc.wait_alt(pg, '#gr-vt-svg')


async def run(html, sizes, vids, scene_dir):
    from playwright.async_api import async_playwright
    url = Path(html).resolve().as_uri() + '#t=graph'
    res = {'html': html, 'res': {}, 'summary': {}}
    async with async_playwright() as p:
        br = await p.chromium.launch()
        for sz in sizes:
            w, h = map(int, sz.split('x'))
            ctx = await br.new_context(viewport={'width': w, 'height': h})
            pg = await ctx.new_page(); errs = []
            pg.on('pageerror', lambda e: errs.append(str(e)[:200]))
            await pg.goto(url, timeout=180000); await gc.wait_tensor(pg)
            await pg.evaluate("() => App.set({ motion: 'off' })")
            await pg.evaluate("(s) => document.querySelector(s).click()", '[data-gr-preset="variant"]')
            await gc.wait_alt(pg, '#gr-vt-svg')
            allv = await pg.evaluate(VIDS_JS)
            names = {v[0]: (v[1], v[2]) for v in allv}
            targets = vids or [v[0] for v in allv]
            for vid in targets:
                await gc.open_node(pg, vid); await gc.wait_alt(pg, '#gr-vt-svg')
                if await pg.evaluate("() => document.querySelector('[data-gr-vf=\"main\"]').getAttribute('aria-pressed')") == 'true':
                    await click_main(pg)  # 앞 종형에서 켜진 채 남았으면 끈다
                sd = (Path(scene_dir) / sz) if scene_dir else None
                off = await state(pg, vid, sd, 'off')
                await click_main(pg); on = await state(pg, vid, sd, 'on')
                await click_main(pg); off2 = await state(pg, vid)
                one = vid.endswith('_8dba92') or (off['riders_all_shown'] and off['bens_all_shown'])
                row = {'name': names.get(vid, ('', ''))[0], 'org': names.get(vid, ('', ''))[1], 'lim': 35 if one else 80,
                       'off': off, 'on': on, 'off2_same': off2['ids'] == off['ids'] and off2['crossings'] == off['crossings'],
                       'changed': on['ids'] != off['ids']}
                for s in (off, on):
                    s['idsHash'] = hashlib.sha1(','.join(s.pop('ids')).encode()).hexdigest()[:12]
                res['res'][f'{sz}|{vid}'] = row
                print(sz, vid, 'kLim', off['kLim'] or '-', '노드', off['nodes'], '간선', off['edges'],
                      '교차 끔', off['crossings'], '켬', on['crossings'], '한도', row['lim'],
                      '노드겹침', off['node_overlap'] + off['node_box_overlap'], on['node_overlap'] + on['node_box_overlap'],
                      'ms', off['ms'], flush=True)
            res['summary'][sz] = {'variants': len(targets), 'pageerror': errs}
            await ctx.close()
        await br.close()
    return res


LABEL_KEYS = ('label_overlap', 'label_node_overlap', 'label_box_overlap', 'label_outside')


def rule_bad(v):
    """요청 56 기준: kLim 1 종형의 켠 상태 pressed true, notMain 0, std_no_ben 0, badge_ok, 다시 끈 상태가 처음과 같음.
    모든 종형의 끈 상태 badge_ok 와 unmapped_ok."""
    on, off = v['on'], v['off']
    bad = []
    if off['kLim'] == '1' and (on['pressed'] != 'true' or on['notMain'] or on['std_no_ben'] or not on['badge_ok'] or not v['off2_same']):
        bad.append('주급부 먼저')
    if not off['badge_ok'] or not off['unmapped_ok']:
        bad.append('배지')
    return bad


def summary(res):
    rows = []
    sizes = sorted({k.split('|')[0] for k in res['res']}, key=lambda s: -int(s.split('x')[0]))
    for sz in sizes:
        R = {k.split('|')[1]: v for k, v in res['res'].items() if k.split('|')[0] == sz}
        drawn = [v for v in R.values() if v['off']['nodes'] > 0]
        over = [(vid, v['off']['crossings'], v['lim']) for vid, v in R.items() if v['off']['crossings'] > v['lim']]
        ov = lambda st: sum(1 for v in R.values() if v[st]['node_overlap'] + v[st]['node_box_overlap'] > 0)
        lb = lambda st: sum(1 for v in R.values() if any(v[st][x] for x in LABEL_KEYS) or (v[st]['nodes'] and v[st]['label_font_min'] < 13))
        lay = lambda st: sum(1 for v in R.values() if v[st]['line_edges'] or v[st]['orthogonal_edges'] or v[st]['node_outside'] or v[st]['hscroll'] > 0)
        rule = sum(1 for v in R.values() if rule_bad(v))
        pe = len((res.get('summary', {}).get(sz) or {}).get('pageerror', []))
        rows.append(f"{sz} 종형 {len(R)} 그린 종형 {len(drawn)} | 끈 상태 교차 합 {sum(v['off']['crossings'] for v in R.values())}"
                    f" 켠 상태 교차 합 {sum(v['on']['crossings'] for v in R.values())} | 한도 초과(끈 상태) {len(over)}"
                    f" | 노드 겹침 종형 {ov('off')}/{ov('on')} 이름표 문제 종형 {lb('off')}/{lb('on')} 배치 문제 종형 {lay('off')}/{lay('on')}"
                    f" | 규칙 위반 {rule} | pageerror {pe}")
        for vid, x, lim in over:
            rows.append(f"    한도 초과 {vid} {x} (한도 {lim})")
    return rows


CMP_KEYS = ('crossings', 'node_overlap', 'node_box_overlap', 'label_overlap', 'label_node_overlap', 'label_box_overlap',
            'label_outside', 'hscroll', 'line_edges', 'orthogonal_edges', 'node_outside', 'std_no_ben')


def cmp(a_path, b_path):
    a = json.loads(Path(a_path).read_text(encoding='utf-8'))['res']
    b = json.loads(Path(b_path).read_text(encoding='utf-8'))['res']
    changed = worse = rule = 0
    for k in a:
        if k not in b:
            continue
        for st in ('off', 'on'):
            x, y = a[k][st], b[k][st]
            d = {f: (x[f], y[f]) for f in CMP_KEYS if x[f] != y[f]}
            if x['idsHash'] != y['idsHash']:
                d['idsHash'] = (x['idsHash'], y['idsHash'])
            if (x['nodes'], x['edges']) != (y['nodes'], y['edges']):
                d['노드,간선'] = ((x['nodes'], x['edges']), (y['nodes'], y['edges']))
            if d:
                changed += 1
                print('  변경', k, st, d)
            w = {f: v for f, v in d.items() if f in CMP_KEYS and v[1] > v[0]}
            if w:
                worse += 1
                print('  나빠짐', k, st, w)
        rb = rule_bad(b[k])
        if rb:
            rule += 1
            print('  규칙 위반', k, rb)
    print('비교한 (해상도, 종형)', sum(1 for k in a if k in b), '값이 달라진', changed, '나빠진', worse, '규칙 위반', rule)


def main():
    global VERIFY
    args = sys.argv[1:]
    if args and args[0] == '--cmp':
        cmp(args[1], args[2])
        return
    if args and args[0] == '--summary':
        print('\n'.join(summary(json.loads(Path(args[1]).read_text(encoding='utf-8')))))
        return
    if '--verify' in args:
        VERIFY = True; args.remove('--verify')
    opt = {'--vids': '', '--sizes': '1920x1080', '--scene-dir': ''}
    for k in list(opt):
        if k in args:
            i = args.index(k); opt[k] = args[i + 1]; del args[i:i + 2]
    html, out = args[0], args[1]
    t0 = time.time()
    res = asyncio.run(run(html, opt['--sizes'].split(','), [v for v in opt['--vids'].split(',') if v], opt['--scene-dir'] or None))
    res['seconds'] = round(time.time() - t0, 1)
    Path(out).write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding='utf-8')
    print('\n'.join(summary(res)))
    print('seconds', res['seconds'], '->', out)


if __name__ == '__main__':
    main()
```

### 5-3. 실행 예

```bash
export PYTHONPATH=src
# Antigravity 가 실행할 것(1920x1080 한 해상도). graph_check.py --alt-only 는 Claude 쪽 서버에서 빌드 하나에 약 15초
python proto_src/console4/graph_check.py --alt-only --sizes 1920x1080 --html out/console4_wide.html --out out/gc58_alt_wide.json
python proto_src/console4/graph_check.py --alt-only --sizes 1920x1080 --html site/proto/console4.html --out out/gc58_alt_base.json
# 종형 전부. Claude 쪽 서버에서 1920x1080 한 해상도에 약 3분(넓힌 빌드 178초, 기본 빌드 169초)
python out/check58.py out/console4_wide.html out/c58_wide.json
python out/check58.py site/proto/console4.html out/c58_base.json
# 고치는 동안 한화 종형만 빠르게 볼 때(약 10초)
python out/check58.py out/console4_wide.html out/c58_hw.json --vids HANWHALIFE_2597_3c2dbb
# 결정성: 두 번 측정해 장면을 비교한다(출력이 없고 same 이 나오면 같다)
python out/check58.py out/console4_wide.html out/c58_rep1.json --vids HANWHALIFE_2597_3c2dbb --scene-dir out/c58_scene1
python out/check58.py out/console4_wide.html out/c58_rep2.json --vids HANWHALIFE_2597_3c2dbb --scene-dir out/c58_scene2
diff -r out/c58_scene1 out/c58_scene2 && echo same

# 아래는 Claude 가 검수에서 실행합니다(시간이 남으면 실행해도 됩니다)
python out/check58.py out/console4_wide.html out/c58_wide_all.json --sizes 1920x1080,1366x768
python out/check58.py site/proto/console4.html out/c58_base_all.json --sizes 1920x1080,1366x768
python out/check58.py out/base_before.html out/c58_base_before.json --sizes 1920x1080,1366x768
python out/check58.py --cmp out/c58_base_before.json out/c58_base_all.json
python out/check58.py --summary out/c58_wide_all.json
```

출력 한 행은 해상도, 종형, `kLim`, 노드 수, 간선 수, 끈 상태와 켠 상태의 교차, 한도, 끈 상태와 켠 상태의 노드 겹침, 끈 상태의 `ms`입니다. 해상도마다 마지막에 요약 행과 한도를 넘은 종형이 나옵니다. 요약 행의 "a/b"는 끈 상태와 켠 상태의 종형 수입니다. "이름표 문제"는 `label_overlap`, `label_node_overlap`, `label_box_overlap`, `label_outside` 가운데 0이 아닌 것이 있거나 `label_font_min`이 13 미만인 종형, "배치 문제"는 `line_edges`, `orthogonal_edges`, `node_outside`, `hscroll` 가운데 0이 아닌 것이 있는 종형, "규칙 위반"은 요청 56의 "주급부 먼저" 기준이나 배지 기준을 어긴 종형입니다. 시간 초과가 나면 다른 프로그램을 줄이고 다시 실행합니다.

### 5-4. 지금 값

Claude 쪽 서버에서 2026-12-09에 `check58.py`와 같은 측정(분석 에이전트의 원본 스크립트. 값의 정의가 같고, 요약 행은 그 결과 JSON 에 `--summary`를 적용해 다시 낸 것)으로 측정한 값입니다. 모든 빌드에서 `pageerror` 0, 가로 스크롤 0, 이름표 문제 0입니다. 95개 종형 가운데 50개는 그래프 자료에 특약이 없어 그리는 노드가 0이라 표에서 뺐습니다(그리는 종형: 기본과 넓힌 빌드 45개, 3개사 빌드 32개).

**요약 행**

| 빌드 | 해상도 | 고치기 전 | 참고 수정안 적용 뒤 |
| --- | --- | --- | --- |
| 기본 | 1920x1080 | 끈 상태 교차 합 1750 켠 상태 교차 합 2091 \| 한도 초과(끈 상태) 5 \| 노드 겹침 종형 0/0 이름표 문제 종형 0/0 배치 문제 종형 0/0 \| 규칙 위반 0 \| pageerror 0 | 같음 |
| 기본 | 1366x768 | 끈 상태 교차 합 1319 켠 상태 교차 합 1468 \| 한도 초과(끈 상태) 3 \| 노드 겹침 종형 0/1 이름표 문제 종형 0/0 배치 문제 종형 0/0 \| 규칙 위반 0 \| pageerror 0 | 같음 |
| 3개사 | 1920x1080 | 끈 상태 교차 합 897 켠 상태 교차 합 1252 \| 한도 초과(끈 상태) 2 \| 노드 겹침 종형 0/0 이름표 문제 종형 0/0 배치 문제 종형 0/0 \| 규칙 위반 0 \| pageerror 0 | 같음 |
| 3개사 | 1366x768 | 끈 상태 교차 합 877 켠 상태 교차 합 1091 \| 한도 초과(끈 상태) 2 \| 노드 겹침 종형 0/1 이름표 문제 종형 0/0 배치 문제 종형 0/0 \| 규칙 위반 0 \| pageerror 0 | 같음 |
| 넓힌 | 1920x1080 | 끈 상태 교차 합 3299 켠 상태 교차 합 3745 \| 한도 초과(끈 상태) 16 \| 노드 겹침 종형 0/0 이름표 문제 종형 0/0 배치 문제 종형 0/0 \| 규칙 위반 0 \| pageerror 0 | 끈 상태 교차 합 2032 켠 상태 교차 합 2449 \| 한도 초과(끈 상태) 6 \| 나머지 같음 |
| 넓힌 | 1366x768 | 끈 상태 교차 합 3480 켠 상태 교차 합 4089 \| 한도 초과(끈 상태) 20 \| 나머지 위와 같음 | 끈 상태 교차 합 2009 켠 상태 교차 합 2559 \| 한도 초과(끈 상태) 13 \| 나머지 같음 |
| config 넓힘 | 1920x1080 | 끈 상태 교차 합 3379 켠 상태 교차 합 3681 \| 한도 초과(끈 상태) 16 | 끈 상태 교차 합 1973 켠 상태 교차 합 2417 \| 한도 초과(끈 상태) 6 |
| config 넓힘 | 1366x768 | 끈 상태 교차 합 3356 켠 상태 교차 합 3912 \| 한도 초과(끈 상태) 20 | 끈 상태 교차 합 1912 켠 상태 교차 합 2522 \| 한도 초과(끈 상태) 9 |

- 기본 빌드와 3개사 빌드의 1366x768 노드 겹침 1은 `SAMSUNGFIRE_ZPB446030_d5f352`의 켠 상태로, 고치기 전부터 있던 것입니다(요청 56의 알림).
- 참고 수정안 적용 뒤 `--cmp`: 기본 빌드 "비교한 (해상도, 종형) 190 값이 달라진 0 나빠진 0 규칙 위반 0", 3개사 빌드 "86 값이 달라진 0 나빠진 0 규칙 위반 0", 넓힌 빌드 "190 값이 달라진 77 나빠진 6 규칙 위반 0"(나빠진 6은 `EPOST_P400069_00c863`의 두 해상도 끈 상태와 켠 상태 넷, `HYUNDAI_131A_4be193`의 두 해상도 끈 상태 둘).
- 점검 도구 `--alt-only --sizes 1920x1080`: 넓힌 빌드 고치기 전 `실패 ['variant|HANWHALIFE_2597_3c2dbb:crossings>80']`(한화 230, 기본 기준 종형 0), 참고 수정안 적용 뒤 `실패 []`(42, 0). 기본 빌드 참고 수정안 적용 뒤 `실패 []`(31, 0).

**기본 빌드 종형별 기준표**(고치기 전과 참고 수정안 적용 뒤가 모두 같음. 값은 끈 상태/켠 상태 교차, "겹침"은 노드 겹침 수. 3개사 빌드의 32개 종형(우체국 21, 한화생명 4, 삼성화재 7)은 이 표의 같은 종형과 두 해상도 모두 값이 같습니다)

| 종형 | 한도 | kLim | 1920x1080 끈 상태/켠 상태 | 1366x768 끈 상태/켠 상태 |
| --- | --- | --- | --- | --- |
| `EPOST_P400083_33bf47` | 80 | 10 | 287/287 | 179/179 |
| `EPOST_P400085_e0a7cd` | 80 | 10 | 287/287 | 179/179 |
| `EPOST_P500129_8dba92` | 35 | - | 0/0 | 0/0 |
| `EPOST_P500130_099c2b` | 35 | - | 0/0 | 0/0 |
| `EPOST_P500131_bac6c0` | 35 | - | 0/0 | 0/0 |
| `EPOST_P500132_e9ef50` | 35 | - | 0/0 | 0/0 |
| `EPOST_P510062_00c863` | 35 | - | 0/0 | 0/0 |
| `EPOST_P410061_6dc5de` | 35 | - | 0/0 | 0/0 |
| `EPOST_P610182_772768` | 35 | - | 0/0 | 0/0 |
| `EPOST_P510060_36d76b` | 35 | - | 0/0 | 0/0 |
| `EPOST_P510059_00c863` | 35 | - | 0/0 | 0/0 |
| `EPOST_P500101_4be193` | 35 | - | 0/0 | 0/0 |
| `EPOST_P610197_cd2c91` | 35 | - | 0/0 | 0/0 |
| `EPOST_P610196_feb381` | 35 | - | 2/2 | 2/2 |
| `EPOST_P610199_3501df` | 35 | - | 0/0 | 0/0 |
| `EPOST_P610198_3819d8` | 35 | - | 2/2 | 2/2 |
| `EPOST_P500095_00c863` | 35 | - | 0/0 | 0/0 |
| `EPOST_P400069_00c863` | 35 | - | 26/26 | 26/26 |
| `EPOST_P500109_1dac2a` | 35 | - | 10/10 | 10/10 |
| `EPOST_P500110_907fdd` | 35 | - | 10/10 | 10/10 |
| `EPOST_P500108_19aa78` | 35 | - | 10/10 | 10/10 |
| `HANWHALIFE_2597_3c2dbb` | 80 | 1 | 31/42 | 79/63 |
| `HANWHALIFE_2597_aeb54c` | 80 | 1 | 31/42 | 79/63 |
| `HANWHALIFE_2597_f279bf` | 80 | 1 | 31/42 | 79/63 |
| `HANWHALIFE_2597_20d049` | 80 | 1 | 31/42 | 79/64 |
| `HYUNDAI_131A_4be193` | 80 | 1 | 93/90 | 114/76 |
| `HYUNDAI_11F0_f6ca67` | 80 | 1 | 28/13 | 26/26 |
| `KBLIFE_331000106_2c721d` | 80 | 1 | 8/10 | 10/10 |
| `KBLIFE_335000106_3a1c10` | 80 | 1 | 10/12 | 15/12 |
| `KYOBO_1001042_7e1d2f` | 80 | 1 | 25/24 | 25/7 |
| `KYOBO_1001042_f440fa` | 80 | 1 | 25/24 | 25/7 |
| `KYOBO_1001031_c44797` | 80 | 1 | 42/33 | 42/46 |
| `MERITZ_6AFMG_dd5aa0` | 80 | 1 | 33/38 | 36/40 |
| `MERITZ_6AFMG_32c659` | 80 | 1 | 33/38 | 36/40 |
| `MERITZ_6AFMG_3b716f` | 80 | 1 | 33/38 | 36/40 |
| `MERITZ_6AFLT_64162a` | 80 | 1 | 8/4 | 20/10 |
| `SAMSUNGFIRE_ZPB446030_d5f352` | 80 | 1 | 6/6 | 9/11 겹침0/1 |
| `SAMSUNGFIRE_ZPB357050_9bf87f` | 80 | 1 | 25/88 | 25/81 |
| `SAMSUNGFIRE_ZPB357050_a9cfb1` | 80 | 1 | 25/88 | 25/81 |
| `SAMSUNGFIRE_ZPB357050_ef5263` | 80 | 1 | 25/88 | 25/81 |
| `SAMSUNGFIRE_ZPB357050_deafb3` | 80 | 1 | 25/88 | 25/81 |
| `SAMSUNGFIRE_ZPB357050_71baba` | 80 | 1 | 25/88 | 25/81 |
| `SAMSUNGFIRE_ZPB358050_863d5a` | 80 | 1 | 8/4 | 9/4 |
| `SAMSUNGLIFE_LP0825003AB01K01_cd01cf` | 80 | 2 | 336/336 | 57/63 |
| `SAMSUNGLIFE_LP0842003AB01V10A01_cba680` | 80 | 2 | 179/179 | 0/0 |

- `kLim`은 1920x1080 끈 상태 값입니다(`-`는 표시 제한 없음). `EPOST_P400083_33bf47`과 `EPOST_P400085_e0a7cd`는 1366x768에서 4입니다.

**넓힌 빌드 종형별 표**(값은 끈 상태/켠 상태 교차. 노드 겹침과 이름표 문제는 모든 종형에서 0입니다. 끝내는 기준 3에서 "기준표보다 늘어난 종형"은 고치기 전 열과 비교합니다)

| 종형 | 한도 | 1920x1080 고치기 전 | 1920x1080 참고 수정안 적용 뒤 | 1366x768 고치기 전 | 1366x768 참고 수정안 적용 뒤 |
| --- | --- | --- | --- | --- | --- |
| `EPOST_P400083_33bf47` | 80 | 297/297 | 297/297 | 12/2 | 12/2 |
| `EPOST_P400085_e0a7cd` | 80 | 297/297 | 297/297 | 12/2 | 12/2 |
| `EPOST_P500129_8dba92` | 35 | 0/0 | 0/0 | 0/0 | 0/0 |
| `EPOST_P500130_099c2b` | 35 | 0/0 | 0/0 | 0/0 | 0/0 |
| `EPOST_P500131_bac6c0` | 35 | 0/0 | 0/0 | 0/0 | 0/0 |
| `EPOST_P500132_e9ef50` | 35 | 0/0 | 0/0 | 0/0 | 0/0 |
| `EPOST_P510062_00c863` | 35 | 0/0 | 0/0 | 0/0 | 0/0 |
| `EPOST_P410061_6dc5de` | 35 | 0/0 | 0/0 | 0/0 | 0/0 |
| `EPOST_P610182_772768` | 35 | 0/0 | 0/0 | 0/0 | 0/0 |
| `EPOST_P510060_36d76b` | 35 | 0/0 | 0/0 | 0/0 | 0/0 |
| `EPOST_P510059_00c863` | 35 | 0/0 | 0/0 | 0/0 | 0/0 |
| `EPOST_P500101_4be193` | 35 | 0/0 | 0/0 | 0/0 | 0/0 |
| `EPOST_P610197_cd2c91` | 35 | 2/2 | 2/2 | 2/2 | 2/2 |
| `EPOST_P610196_feb381` | 35 | 5/5 | 1/1 | 5/5 | 1/1 |
| `EPOST_P610199_3501df` | 35 | 2/2 | 2/2 | 2/2 | 2/2 |
| `EPOST_P610198_3819d8` | 35 | 5/5 | 1/1 | 5/5 | 1/1 |
| `EPOST_P500095_00c863` | 35 | 0/0 | 0/0 | 0/0 | 0/0 |
| `EPOST_P400069_00c863` | 35 | 55/55 | 79/79 | 48/48 | 79/79 |
| `EPOST_P500109_1dac2a` | 35 | 10/10 | 10/10 | 10/10 | 10/10 |
| `EPOST_P500110_907fdd` | 35 | 10/10 | 10/10 | 10/10 | 10/10 |
| `EPOST_P500108_19aa78` | 35 | 10/10 | 10/10 | 10/10 | 10/10 |
| `HANWHALIFE_2597_3c2dbb` | 80 | 230/333 | 42/105 | 270/420 | 89/199 |
| `HANWHALIFE_2597_aeb54c` | 80 | 230/333 | 42/105 | 270/420 | 89/199 |
| `HANWHALIFE_2597_f279bf` | 80 | 230/333 | 42/105 | 270/420 | 89/199 |
| `HANWHALIFE_2597_20d049` | 80 | 230/340 | 42/102 | 270/431 | 89/189 |
| `HYUNDAI_131A_4be193` | 80 | 163/82 | 182/63 | 281/207 | 290/190 |
| `HYUNDAI_11F0_f6ca67` | 80 | 70/67 | 14/11 | 108/103 | 28/26 |
| `KBLIFE_331000106_2c721d` | 80 | 1/1 | 1/1 | 1/1 | 1/1 |
| `KBLIFE_335000106_3a1c10` | 80 | 15/1 | 2/1 | 2/1 | 2/1 |
| `KYOBO_1001042_7e1d2f` | 80 | 99/64 | 13/19 | 153/126 | 38/26 |
| `KYOBO_1001042_f440fa` | 80 | 99/64 | 13/19 | 153/126 | 38/26 |
| `KYOBO_1001031_c44797` | 80 | 144/108 | 50/47 | 169/112 | 62/58 |
| `MERITZ_6AFMG_dd5aa0` | 80 | 106/111 | 75/87 | 137/144 | 75/88 |
| `MERITZ_6AFMG_32c659` | 80 | 106/111 | 75/87 | 137/144 | 75/88 |
| `MERITZ_6AFMG_3b716f` | 80 | 106/111 | 75/87 | 137/144 | 75/88 |
| `MERITZ_6AFLT_64162a` | 80 | 204/153 | 102/80 | 241/195 | 139/109 |
| `SAMSUNGFIRE_ZPB446030_d5f352` | 80 | 6/6 | 6/6 | 47/50 | 27/31 |
| `SAMSUNGFIRE_ZPB357050_9bf87f` | 80 | 77/139 | 77/139 | 100/154 | 99/154 |
| `SAMSUNGFIRE_ZPB357050_a9cfb1` | 80 | 77/139 | 77/139 | 98/154 | 97/154 |
| `SAMSUNGFIRE_ZPB357050_ef5263` | 80 | 77/139 | 77/139 | 98/154 | 97/154 |
| `SAMSUNGFIRE_ZPB357050_deafb3` | 80 | 77/139 | 77/139 | 98/154 | 97/154 |
| `SAMSUNGFIRE_ZPB357050_71baba` | 80 | 77/139 | 77/139 | 98/154 | 97/154 |
| `SAMSUNGFIRE_ZPB358050_863d5a` | 80 | 10/4 | 10/4 | 44/21 | 26/21 |
| `SAMSUNGLIFE_LP0825003AB01K01_cd01cf` | 80 | 26/27 | 6/8 | 37/35 | 6/8 |
| `SAMSUNGLIFE_LP0842003AB01V10A01_cba680` | 80 | 146/108 | 146/108 | 145/123 | 145/123 |

### 5-5. 확인 명령

1. 5-1절 1번과 2번. 고친 내용을 커밋한 뒤 1번을 다시 실행해도 `git status`에 변경이 없어야 합니다.
2. 5-3절의 `graph_check.py --alt-only` 두 명령: 2절의 끝내는 기준 1.
3. 5-3절의 `check58.py` 1920x1080 두 명령(넓힌 빌드, 기본 빌드): 끝내는 기준 2와 3.
4. 5-3절의 결정성 명령: 끝내는 기준 4.
5. `python proto_src/console4/terms_check.py --built`: 0건. 끝내는 기준 5의 `git diff` 확인.
6. 고치기 전 값 측정, 1366x768 측정, 3개사 빌드, config 넓힘 빌드, `graph_check.py` 전체 실행, `check56.py`, `python -m pytest -q`, 다른 탭의 측정은 생략합니다(Claude가 검수에서 실행합니다).

## 6. 기록과 PR 글

- `docs/antigravity_log.md` 맨 아래에 "2026-12-XX 요청 58: 넓힌 범위 종형 구성 보기의 교차" 절을 추가합니다. 이전 절은 지우지 않습니다. 짧게 적습니다.
  - 고친 방법과 이유, 고친 파일, 1-2절의 참고 수정안과 다르게 한 것과 이유.
  - `graph_check.py --alt-only` 두 빌드의 실패 목록과 한화 종형의 교차.
  - `check58.py` 1920x1080 요약 행(넓힌 빌드, 기본 빌드)과 한도 초과 종형 목록, 5-4절 기준표보다 늘어난 종형과 값(없으면 "없음").
  - 결정성 확인 결과, 용어 검사 결과, 커밋한 뒤 다시 빌드한 `git status`, 한화 종형의 `data-gr-ms`(넓힌 빌드 1920x1080).
- PR 글에는 위 요약과 측정값, 넓힌 빌드 1920x1080에서 한화생명 간편가입형(1년)의 종형 구성 보기를 고치기 전과 후로 찍은 캡처(두 캡처의 sha256이 다른지 확인), 3절의 "알림에 대한 의견"을 적습니다. 바깥으로 도는 곡선을 썼으면 그 곡선이 이름표와 `+N` 배지를 지나는 부분의 확대 캡처를 붙입니다.

## 부록 A. 참고 수정안 diff

1-2절 참고 수정안의 diff 입니다. 요청 57의 PR 머지 뒤 `tab6.js`(blob `34ca86e`)에 대한 것이고 커밋하지 않았습니다. 그대로 적용하면 5-4절의 "참고 수정안 적용 뒤" 값이 나옵니다. 그대로 따르지 않아도 됩니다. 주석의 용어는 저장소의 용어 교체표에 맞춰 바꿨습니다(코드는 같습니다).

```diff
diff --git a/proto_src/console4/tab6.js b/proto_src/console4/tab6.js
index 34ca86e..5a39a18 100644
--- a/proto_src/console4/tab6.js
+++ b/proto_src/console4/tab6.js
@@ -7929,6 +7929,19 @@
     return e >= 0 ? (g.E[e].p || {})['급부역할'] || '' : '';
   }
 
+  // 종형 구성 보기의 부채꼴 순서 후보. 대분류가 6개 이하(기본 범위)이면 domOrder 하나뿐이라 배치가 바뀌지 않는다.
+  // 7개 이상(넓힌 범위)이면 domOrder, 새 대분류를 첫 대분류(암보장) 바로 뒤에 둔 순서(공통보장이 암보장, 뇌심장보장과 이웃),
+  // 상해보장을 공통보장 바로 뒤에 둔 순서 셋 가운데 종형마다 vtLayout 이 고른다.
+  function vtSectorOrders(g) {
+    const d = domOrder(g);
+    if (d.length <= 6) return [d];
+    if (!g.vtSecOrders) {
+      const rest = d.slice(5);
+      g.vtSecOrders = [d, [d[0]].concat(rest, d.slice(1, 5)), d.slice(0, 5).concat(rest.filter(x => x === '상해보장'), rest.filter(x => x !== '상해보장'))];
+    }
+    return g.vtSecOrders;
+  }
+
   // 종형 구성 레이아웃(모든 간선 100% 방사형 계층 곡선 및 대분류 스파인 번들)
   function vtLayout(g, vi, W, H) {
     const vf = state.vf;
@@ -7936,7 +7949,8 @@
     if (vtCache.has(key)) return vtCache.get(key);
     const t0 = performance.now();
     const ring = ringOf(W, H);
-    const domsAll = domOrder(g);
+    const secOrders = vtSectorOrders(g);
+    let domsAll = secOrders[0];
     let riders = vtRiders(g, vi);
     const rIdx = new Map(riders.map((r, i) => [r, i]));
     const benRider = new Map();
@@ -7952,10 +7966,39 @@
     const nSec = Math.max(1, domsAll.length);
     const emptyW = nSec > 6 ? 0.55 : (VT_SECTOR_MIN + VT_SECTOR_PAD);
     const activePad = nSec > 6 ? 1.1 : VT_SECTOR_PAD;
-    const secW = domsAll.map(d => {
+    const wOf = d => {
       const cnt = listsByDom.get(d).length;
       return cnt > 0 ? (Math.max(cnt, nSec > 6 ? 1.5 : VT_SECTOR_MIN) + activePad) : emptyW;
-    });
+    };
+    if (secOrders.length > 1) {
+      // 후보 순서마다 부채꼴 가운데 각도를 구해, 대분류를 넘는 담보 관계의 각도 거리와 특약이 급부를 둔 대분류들의 퍼짐
+      // (급부마다 특약 평균 각도에서 떨어진 거리의 제곱)을 더해 가장 작은 순서를 쓴다. 같으면 앞 후보(domOrder)를 쓴다
+      const cd = (a, b) => { const x = ((a - b) % 1 + 1) % 1; return x > 0.5 ? 1 - x : x; };
+      const stdSet = new Set(stds);
+      let best = null;
+      secOrders.forEach(ord => {
+        const tw = ord.reduce((acc, d) => acc + wOf(d), 0) || 1;
+        const mid = new Map();
+        let ca = 0;
+        ord.forEach(d => { const w = wOf(d) / tw; mid.set(d, ca + w / 2); ca += w; });
+        let cost = 0;
+        stds.forEach(s => (g.stdRels.get(s) || []).forEach(rl => {
+          if (rl.dir !== 'out' || !stdSet.has(rl.other)) return;
+          const da = domOf(g, s), db = domOf(g, rl.other);
+          if (da !== db) cost += cd(mid.get(da), mid.get(db));
+        }));
+        riders.forEach(r => {
+          const ts = [];
+          (g.riderBens.get(r) || []).forEach(b => { if (benRider.get(b) === r) stdsOf(b).forEach(s => ts.push(mid.get(domOf(g, s)))); });
+          if (ts.length < 2) return;
+          const m = circMean(ts);
+          ts.forEach(x => { const v = cd(x, m); cost += v * v * 4; });
+        });
+        if (!best || cost < best[0] - 1e-9) best = [cost, ord];
+      });
+      domsAll = best[1];
+    }
+    const secW = domsAll.map(wOf);
     const totW = secW.reduce((a, b) => a + b, 0) || 1;
     const sectors = [];
     const domMidT = new Map();
@@ -8166,18 +8209,38 @@
           comps.push({ comp, avgP, first: comp[0] });
         });
         comps.sort((x, y) => (x.avgP - y.avgP) || (x.first - y.first));
+        // 넓힌 범위(대분류 7개 이상): 같은 특약 그룹 안에서도 다른 대분류와 담보 관계가 있는 표준담보를 그 대분류 쪽 끝에 둔다(sPull).
+        // 같은 대분류로 끌리는 것끼리는, 연결된 표준담보의 위치가 이미 정해졌으면(앞서 배치한 대분류) 그 위치가 가까운 것을
+        // 경계 쪽에 두어 관계 곡선이 서로 감싸는 모양(교차 없음)이 되게 한다(sNest). 기본 범위는 지금처럼 번호 순서다
+        const sPull = new Map(), sNest = new Map();
+        if (nSec > 6) {
+          ss.forEach(s => {
+            let sum = 0, cnt = 0, ps = 0, pc = 0;
+            (g.stdRels.get(s) || []).forEach(rl => {
+              if (ssSet.has(rl.other) || !stds.includes(rl.other)) return;
+              const od = domOf(g, rl.other);
+              if (od && od !== dom && domMidT.has(od)) {
+                sum += circDiff(domMidT.get(od), dMid); cnt++;
+                if (target.has(rl.other)) { ps += circDiff(target.get(rl.other), dMid); pc++; }
+              }
+            });
+            sPull.set(s, cnt ? sum / cnt : 0);
+            if (pc) sNest.set(s, -ps / pc);
+          });
+        }
+        const mCmp = (x, y) => ((sPull.get(x) || 0) - (sPull.get(y) || 0)) || ((sNest.get(x) || 0) - (sNest.get(y) || 0)) || (x - y);
         comps.forEach(({ comp }) => {
           comp.forEach(gk => {
             const mem = groups.get(gk);
             const mSet = new Set(mem);
             const mVis = new Set();
-            mem.sort((x, y) => x - y).forEach(s0 => {
+            mem.sort(mCmp).forEach(s0 => {
               if (mVis.has(s0)) return;
               const q = [s0]; mVis.add(s0);
               while (q.length) {
                 const cur = q.shift();
                 orderedSs.push(cur);
-                (g.stdRels.get(cur) || []).map(rl => rl.other).filter(o => mSet.has(o) && !mVis.has(o)).sort((x, y) => x - y).forEach(nx => {
+                (g.stdRels.get(cur) || []).map(rl => rl.other).filter(o => mSet.has(o) && !mVis.has(o)).sort(mCmp).forEach(nx => {
                   mVis.add(nx); q.push(nx);
                 });
               }
@@ -8406,6 +8469,18 @@
         const ci = [2 * A[0] - mx, 2 * A[1] - my];
         cands.push([ci, quadPts(p0, ci, p1, 12)]);
       });
+      // 넓힌 범위: 표준담보 원 바깥으로 돌아가는 3차 곡선 후보(양 끝에서 바깥 법선 방향으로 나갔다가 들어온다).
+      // 원 안쪽 곡선은 두 표준담보 사이에 있는 표준담보의 매핑 간선을 모두 가로지르므로, 노드를 지나지 않는 바깥 곡선이 있으면 교차가 줄어든다
+      if (nSec > 6) {
+        const dx = p1[0] - p0[0], dy = p1[1] - p0[1];
+        const tan = (nd, sg) => { let tx = -nd.ny, ty = nd.nx; if ((tx * dx + ty * dy) * sg < 0) { tx = -tx; ty = -ty; } return [tx, ty]; };
+        const [t0x, t0y] = tan(p, 1), [t1x, t1y] = tan(q, -1);
+        [26, 36, 50, 0.3 * L, 0.45 * L].forEach(hh => [0, 0.2, 0.35].forEach(kf => {
+          const c1 = [p0[0] + p.nx * hh + t0x * kf * L, p0[1] + p.ny * hh + t0y * kf * L];
+          const c2 = [p1[0] + q.nx * hh + t1x * kf * L, p1[1] + q.ny * hh + t1y * kf * L];
+          cands.push([null, cubicPts(p0, c1, c2, p1, 12), c1, c2]);
+        }));
+      }
       const ok = cands.filter(c => c[1].every(([x0, y0]) => x0 >= 1 && x0 <= W - 1 && y0 >= 1 && y0 <= H - 1));
       rels.push({ s, t2: x.other, e: x.e, rel: (g.E[x.e].p || {})['관계'] || '', cands: ok.length ? ok : cands.slice(0, 1), len: L });
     }));
@@ -8444,7 +8519,11 @@
         done.add(i);
       });
     }
-    rels.forEach(rl => { const [c, pts] = rl.cands[rl.pick]; edges.push({ k: '담보 관계', s: rl.s, t: rl.t2, e: rl.e, rel: rl.rel, ctrl: c, pts }); });
+    rels.forEach(rl => {
+      const [c, pts, c1, c2] = rl.cands[rl.pick];
+      if (c1) edges.push({ k: '담보 관계', s: rl.s, t: rl.t2, e: rl.e, rel: rl.rel, c1, c2, pts });
+      else edges.push({ k: '담보 관계', s: rl.s, t: rl.t2, e: rl.e, rel: rl.rel, ctrl: c, pts });
+    });
 
     const secLines = sectors.map(sc => [ring.pt(sc.a, VT_RHO.b + 0.08), ring.pt(sc.a, 1.0)]);
     const rv = vf.rev ? revOf(g, vi) : null;
```
