# 요청 71. 대표 급부 대신 비교한 급부의 근거 표시, 단순 비교 불가의 새 종류, 길어진 비교 값의 표시 (Antigravity 개발 에이전트용)

**요약**: 2026-12-31에 비교 규칙을 보완하면서 화면 자료에 새 값이 생겼습니다. 화면 코드를 여기에 맞춥니다. (1) 비교쌍 기록에 `rp`가 있으면 셀의 대표 급부가 아니라 `rp`의 두 급부로 비교한 건입니다. 근거를 보여 주는 곳마다 그 급부를 표시합니다. (2) 단순 비교 불가의 종류가 둘에서 셋이 됐습니다("보장 범위 상이" 추가). 용어 설명과 범례의 글을 고치고, 비교 항목 표가 비교 결과와 다른 말로 읽히지 않게 합니다. (3) 비교 항목의 글이 길어졌습니다. 잘리거나 겹치는 곳이 없는지 확인합니다. (4) 상세 패널의 "회사별 조건" 표가 감액의 예외와 분할지급의 조건을 빠뜨려 바로 아래 비교 결과와 어긋납니다. 새 브랜치에서 고칩니다.

- 측정은 2027-01-01 09:55 주간 마감 자료로 Claude 쪽 서버에서 Playwright(Chromium)로 했습니다. 점검 스크립트 `check71.py`의 전문은 부록에 있습니다.
- 코드 위치는 함수 이름과 코드 문구로 적습니다. 행 번호는 요청 70번을 반영하기 전의 참고용이라 어긋날 수 있습니다. 어긋나면 함수 이름과 코드 문구로 찾습니다.
- 참고 수정안은 없습니다. 2절의 요구를 지키면 구현 방법은 자유입니다.

## 사람이 할 일

Antigravity 앱 세션에 이 지시를 넣습니다. 요청 70번의 PR이 머지된 뒤에 시작합니다(같은 함수를 고칩니다).

> `git fetch origin` 뒤 `git switch -c antigravity/pair-evidence-scope-kind origin/main` 으로 브랜치를 만들고 `docs/gemini_requests/71_시안4_비교급부근거_보장범위상이_비교값표시_Antigravity.md` 를 읽어 0절의 시작 조건을 확인한 다음 2절을 고치고 `main` 으로 가는 PR 을 연다. 확인은 5절의 명령(고치기 전 빌드, 저장소 밖에 만든 `rp` 자료의 빌드, `check71.py`, `terms_check.py --built`, `tests/test_console4_build.py`)과 `git diff`, `git status` 까지만 하고 `pytest` 전체, `shoot.py` 전체, `graph_check.py` 전체, 가이드 그림 캡처는 하지 않는다(Claude 가 검수에서 한다). 커밋되는 화면 자료와 `src/` 는 고치지 않는다. 끝나는 대로 푸시하고 기록은 짧게 적는다. 한도가 다하면 거기까지 푸시하고 기록한다.

---

## 0. 출발 브랜치와 시작 조건

1. `git fetch origin` 뒤 `origin/main`에서 브랜치 `antigravity/pair-evidence-scope-kind`를 만듭니다.
2. 아래 다섯 명령의 출력이 차례로 `1`, `1`, `1` 이상, `0`, `0`인지 확인합니다. 앞의 둘은 보완한 비교 규칙이, 셋째는 요청 70번이 `main`에 있다는 뜻이고, 뒤의 둘은 이번 수정이 아직 없다는 뜻입니다. 다르면 시작하지 않고 사용자에게 알립니다.

   ```bash
   git show origin/main:src/postlife/config.py | grep -cF "SCREEN_TOP_HOSPITAL_PAIRS = False"
   git show origin/main:src/postlife/site/console4.py | grep -cF "q['rp'] = "
   git show origin/main:proto_src/console4/core.js | grep -cF "cvUnsureCntTpl"
   git show origin/main:proto_src/console4/tab4.src.js | grep -cF ".rp"
   git show origin/main:proto_src/console4/core.js | grep -cF "cvPair"
   ```

   `grep`은 찾은 행이 없으면 `0`을 출력하고 종료 코드 1로 끝납니다. 정상입니다.
3. 고치기 전 빌드는 **코드를 고치기 전에** 만듭니다(5-1절).
4. `main`에 직접 푸시하지 않습니다. 작업 중에 `origin/main`이 바뀌면 리베이스가 아니라 머지로 받습니다. 화면 자료(`proto_src/console4/*.json`, `tab3.js`의 자료 행)는 `origin/main`의 것을 그대로 받고, `tab4.js`는 `gen_cover.py --assemble`로, `site/proto/console4.html`은 `build.py`로 다시 만듭니다. 화면 자료가 바뀌었으면 고치기 전 빌드도 새 자료로 다시 만듭니다.

## 1. 배경

규약은 `proto_src/console4/API.md`의 "담보 비교의 쌍판정" 절에 있습니다. "보장 범위 한정 규칙"의 S2(분류), S3(`rp`), S4와 지급 형태 규칙(T5~T17), 감액예외 규칙(R3~R7)을 봅니다.

- **`rp`**: 상급종합병원 전용 급부끼리 짝지어 비교한 건에만 있습니다. 비교쌍 기록 `CV.b[기준종형ID].rows[k][2][타사 종형ID]`에 `rp = [우체국 급부 번호, 타사 급부 번호]`가 있고, 번호는 `CV.ben`의 차례입니다. 비교 항목 `it`의 값은 이 두 급부의 값입니다. 셀의 대표 급부(`r`)와 다른 타사와의 비교는 바뀌지 않습니다.
- **지금은 `rp`가 없습니다**: 화면 코드가 `rp`를 읽지 않아 자료 쪽 스위치(`src/postlife/config.py`의 `SCREEN_TOP_HOSPITAL_PAIRS`)를 꺼 두었습니다. 커밋된 화면 자료에는 `rp`가 없으므로, 확인은 5-2절대로 저장소 밖(`out/`)에 만든 자료로 합니다. **이 PR이 머지되면 Claude가 스위치를 켜고 화면 자료를 다시 만듭니다.** 스위치는 Antigravity가 고치지 않습니다.
- **보장 범위 상이**: 두 회사가 비교한 급부의 보장 범위 한정(비급여 전용, 일부 암, 일부 부위, 상급종합병원 전용 등)이 서로 달라 우열을 판단하지 않은 건입니다. 쌍판정은 `["단정 주의", ["보장 범위 상이"]]`이고, `sales.json`의 `단정주의` 목록에도 종류 "보장 범위 상이" 항목이 있습니다.
- **화면 코드는 읽기만 합니다**: 건수, 비교 결과, 문장을 다시 계산하지 않습니다. 회사 이름, 담보 이름, 건수를 코드에 고정하지 않습니다.

보완한 규칙으로 만든 자료의 값(2027-01-01 09:55 주간 마감 자료, 20개 기관, 기준 종형 32개. 스위치를 끈 값이 커밋된 화면 자료의 값이고, 자료가 바뀌면 달라집니다)

| 값 | 스위치 끔 | 스위치 켬 |
| --- | --- | --- |
| `rp`가 있는 비교 건 | 0 | 43(기준 종형 9개, 표준담보 4개) |
| 그 비교 결과 | | 단순 비교 불가(지급 형태 상이) 29, 동일 12, 우체국 우위 2 |
| 쌍판정의 사유가 "보장 범위 상이"인 비교 건 | 202 | 202 |
| `단정주의` 목록의 "보장 범위 상이" 항목 | 115 | 115 |

## 2. 고칠 것

### 2-1. `rp`가 있으면 비교한 두 급부를 표시

43건 모두에서 우체국 쪽 `rp`가 셀의 대표 급부와 다르고, 타사 쪽은 28건이 다릅니다. 그래서 지금 코드로 그 자료를 보면 비교 항목 표의 값과 위아래의 급부가 서로 다릅니다. 고칠 곳은 모두 `proto_src/console4/tab4.src.js`입니다.

공통 함수: 비교쌍 기록과 열을 받아 표시할 급부를 돌려주는 함수를 하나 두고(예: `pairBen(row, m, k, side)`) 아래에서 모두 이 함수를 씁니다. `rp`가 있으면 `ben(rp[0])`이나 `ben(rp[1])`, 없으면 `repOf(cell)`입니다. 비교 건이 검수 대기여도 `rp`가 있으면 같은 규칙입니다(지금 자료에는 없습니다).

| 번호 | 곳 | 지금 | 고친 뒤 |
| --- | --- | --- | --- |
| P1 | `rowEvidence`의 `renderPeerJudge`(비교 결과와 비교 항목 표) | 비교한 급부의 이름이 없습니다 | `rp`가 있으면 비교 항목 표 바로 위에 `cvPairNoteTpl`(두 급부의 이름과 쪽)을 한 단락으로 적습니다 |
| P2 | `evidenceList`(근거 문서와 쪽) | 종형마다 `repOf(...)` 하나만 적습니다 | 범위 안의 비교 건에 쓰인 급부를 모두 적습니다. 대표 급부로 비교한 타사가 하나라도 있으면 우체국 대표 급부를 두고, `rp`의 우체국 급부는 특약, 쪽과 함께 항목을 하나 더 두며 `cvPairTag`를 붙입니다. `rp`가 있는 타사는 `rp`의 급부로 바꾸고 `cvPairTag`를 붙입니다. 같은 급부는 한 번만 적습니다 |
| P3 | `condTable`, 타사 3곳 이하의 표와 폭 640px 이하의 형식 | 모든 열이 `repOf`이고 요약 열도 그 값으로 계산합니다 | 표를 나눕니다. 대표 급부로 비교한 타사끼리 지금의 표 하나, `rp`가 있는 타사는 우체국 `rp` 급부별로 표를 하나 더 두고 제목에 `cvPairHeadTpl`을 적습니다. 둘째 표의 우체국 열과 타사 열은 모두 `rp`의 급부 값입니다. 해당 타사가 없는 표는 그리지 않습니다. 이렇게 하면 요약 열(`txt.sameSummary`)을 표마다 그대로 쓸 수 있습니다 |
| P4 | `condTable`, 타사 4곳 이상의 접힌 표(폭 640px 이하의 `mobDet` 형식 포함) | 위쪽 우체국 칸과 그룹 안의 회사 행이 모두 `repOf`입니다 | 우체국 칸은 대표 급부를 그대로 두고, 범위 안에 `rp`가 있으면 그 아래에 `cvPairHeadTpl`과 함께 우체국 `rp` 급부의 값을 한 묶음 더 적습니다. 회사 행은 `rp`의 급부 값으로 바꾸고 회사 이름 옆에 `cvPairTag`를 붙입니다 |
| P5 | `relSVG`(관계도. 영업 인사이트 탭도 `App.cover.rel`로 같은 그림을 씁니다) | 셀의 `i`에 든 급부만 그리고 `r`에 "대표"를 적습니다. `rp`의 급부가 `i`에 없는 경우가 많습니다(우체국 43건 가운데 31건, 타사 28건) | `rp`의 급부가 `i`에 없으면 추가로 그리고, 급부 상자의 둘째 행에 "대표, " 대신 `cvPairTag`를 적습니다(대표 급부이기도 하면 둘 다). 추가로 그린 급부 수만큼 `cvRelMoreTpl`의 `{shown}`도 맞춥니다 |
| P6 | `verdictOf`의 `단정 주의` 가지 | `(대표 급부 간 차이: ...)`라고 적습니다. `rp`가 있으면 대표 급부의 차이가 아닙니다 | `rp`가 있으면 괄호 안을 `cvPairDiffTpl`로 적습니다. 이 글은 상세 패널, 관계도, 관계 그래프 탭, 칩의 호버 글, 표 복사의 사유 열에 함께 쓰입니다 |
| P7 | `renderPeerJudge`의 `cvNoRankNote` | "대표 급부끼리는 조건이 다른 항목이 있지만" | `rp`가 있으면 `cvPairNoRankNote` |
| P8 | `compCell`, `chip`, `copyTable`(담보 비교표) | 셀은 대표 급부의 값입니다 | 셀 값은 바꾸지 않습니다. `rp`가 있는 비교 건은 비교 결과 칩의 호버 글과 표 복사의 사유 열에 `cvPairNoteTpl`을 덧붙입니다. 비교 결과가 동일이나 우체국 우위이면 지금 사유가 비어 있으므로 이 글만 적습니다 |

- `condTable`의 `hasAnyNonMon`(금액 없는 급부가 있는지)도 표시할 급부로 판단합니다.
- 고치지 않아도 되는 곳: 단순 비교 불가 목록에서 연 상세 패널(`mode === 'caution'`)의 근거 목록과 영업 인사이트의 근거는 `sales.json`의 `근거`를 읽고, 그 값은 이미 `rp`의 급부입니다(단순 비교 불가 29건과 조건 우위 포인트 2건 모두 확인). 가입금액 기준 보장금액 표는 `rp`가 있는 건을 계산하지 않습니다(43건 모두 계산하지 않은 사유가 있음).

확인할 예시 둘(5-2절의 `rp` 자료)

| | 예시 1 | 예시 2 |
| --- | --- | --- |
| 기준 종형, 표준담보 | `EPOST_P600169_50e65b`, 암 주요치료비(`STD_CA_TX_MAJOR`) | `EPOST_P400083_33bf47`, 암 통원일당(`STD_CA_OUT`) |
| 타사 | KB손해보험(`KB`) | 현대해상(`HYUNDAI`) |
| 비교 결과 | 동일 | 단순 비교 불가(지급 형태 상이) |
| 지금 근거에 나오는 급부 | 우체국 암주요치료보험금(요약서 68쪽), 타사 비급여 전용 암 주요치료비 급부(요약서 77쪽) | 우체국 암직접치료통원보험금(요약서 22쪽), 타사 종합병원 통원일당(요약서 117쪽) |
| 나와야 하는 급부 | 우체국 상급종합병원Ⅱ암주요치료보험금(요약서 75쪽), 타사 암 주요치료생활비의 상급종합병원 급부(요약서 86쪽) | 우체국 상급종합병원암직접치료통원보험금(요약서 27쪽), 타사 상급종합병원 통원일당(요약서 126쪽) |
| 어긋나는 값 | 급부 이름과 쪽 | 회사별 조건 표의 우체국 지급 형태는 "통원 1회당 + 1일당"인데 비교 항목 표는 "연간 10회 + 통원 1회당 + 1일당" |

예시 1에서 타사를 KB손해보험, 한화생명, 신한라이프 셋으로 선택하면 한화생명은 대표 급부로, 나머지 둘은 `rp`로 비교해 P3의 표가 둘로 나뉘는 경우를 볼 수 있습니다. 비교 결과가 우체국 우위인 예시는 `EPOST_P600172_367318`, 소액암, 유사암 주요치료비(기타피부암, 갑상선암 등)(`STD_CA_TX_MAJOR_SMALL`), 타사 DB손해보험(`DB`)입니다(지금 근거는 요약서 71쪽과 97쪽, 나와야 하는 근거는 79쪽과 100쪽).

새 문구(`core.js`의 문구 표에 추가합니다. `terms_check.py`를 통과한 문구입니다. 다른 새 문구가 필요하면 만들지 말고 PR 글에 적습니다)

| 키 | 문구 |
| --- | --- |
| `cvPairTag` | 비교에 쓴 급부 |
| `cvPairNoteTpl` | 대표 급부 대신 다음 두 급부를 비교했습니다: 우체국 {ours}({op}), {org} {peer}({pp}) |
| `cvPairHeadTpl` | 대표 급부 대신 다른 급부로 비교한 타사 {n}개사 |
| `cvPairDiffTpl` | 비교한 급부 간 차이: {d} |
| `cvPairNoRankNote` | 비교한 급부끼리는 조건이 다른 항목이 있지만, 위 사유로 우열을 판단하지 않았습니다. 아래 표는 "상이"로만 적습니다. |

`{op}`와 `{pp}`는 `txt.pageText(문서, 쪽)`의 글입니다. 한쪽의 `rp`가 대표 급부와 같아도 이 문구를 그대로 씁니다.

### 2-2. 단순 비교 불가의 새 종류 "보장 범위 상이"

목록과 집계는 종류를 자료에서 읽으므로 새 종류가 이미 나옵니다. 단순 비교 불가 목록(`cautionHTML`), 상세 표 보기 창의 요약 띠(`midBand`), 목록 복사(`copyCaution`), 상세 패널(`rowEvidence`), 영업 인사이트의 주의 글과 CSV(`tab5.js`의 `cautionOf`, `cautionNote`), 관계 그래프의 필터(칩 종류로 판단)를 확인했고 알 수 없는 값으로 나오는 곳은 없습니다. 색, 아이콘, 칩은 지금의 단순 비교 불가(`diff`)를 그대로 씁니다. 종류별 필터는 없고 새로 만들지 않습니다.

고칠 곳은 종류를 글로 나열한 설명 셋과 비교 항목 표입니다.

| 곳 | 고친 뒤 |
| --- | --- |
| `core.js`의 `termCautionBody`(용어 설명) | **첫 문장만** 바꿉니다: "단순 비교 불가는 타사가 조건이 다른 특약을 동시 판매하거나, 지급 형태가 다르거나, 비교한 급부의 보장 범위 한정(비급여 치료, 일부 암, 일부 부위, 상급종합병원 등)이 서로 달라 우열을 판단하지 않고 사실만 기재한 담보입니다." 앞의 용어는 지금처럼 `${TERM.noCompare}`로 적습니다. 검수 대기를 설명하는 뒤 문장은 요청 70번의 글을 그대로 둡니다 |
| `core.js`의 `cvLgNeutral`(담보 비교 범례) | "지급 형태 상이" 뒤에 ", 보장 범위 상이"를 넣습니다 |
| `core.js`의 `lgDiff`(비교 결과 범례) | "지급 형태나 판매 구성, 비교한 급부의 보장 범위가 달라 우열을 판단하지 않은 것(중립)" |
| `tab4.src.js`의 `renderPeerJudge`(비교 항목 표의 비교 열) | 이 종류의 비교 건은 `it`의 세 항목 판정이 모두 `판정 보류`라, 칩은 "단순 비교 불가"인데 표에는 "판정 보류"가 세 번 나옵니다(202건 모두). 쌍판정의 첫 값이 `단정 주의`이고 `it`의 판정이 모두 `판정 보류`이면 비교 열에 `App.label('단정 주의')`("단순 비교 불가")를 적습니다. 항목마다 같은 사유 글은 첫 행에만 적어도 됩니다. 자료의 `it`은 바꾸지 않습니다 |

확인할 예시: `EPOST_P500130_099c2b`, 소액암·유사암 수술비(`STD_CA_SURG_SMALL`), 타사 교보생명(`KYOBO`).

요약 띠는 항목이 4개에서 5개로 늘어납니다. 1280x600, 1366x650, 1920x1080, 380x780 터치에서 가로로 넘치지 않는 것을 확인했으므로 레이아웃은 바꾸지 않습니다.

### 2-3. 길어진 비교 값과 사유의 표시

보완한 규칙으로 만든 자료의 가장 긴 글(괄호 안은 글자 수. 감액과 지급 형태는 열 개, 비교 항목의 사유는 일곱 종류 전부입니다)

| 구분 | 긴 순서 |
| --- | --- |
| 감액 | 1년 50%(소액암만. 나머지 암은 감액 없음) (26), 1년 10%, 2년 50%(재해는 감액 없음) (25), 3개월 10%, 1년 50%(재해도 감액) (23), 1년 50%(재해 감액 여부 미확인) (20), 1년 50%(재해는 감액 없음) (17), 2년 50%(재해는 감액 없음) (17), 1년 50%(세부보장 일부만) (16), 3개월 10%, 1년 50% (15), 6개월 25%, 1년 50% (15), 6개월 10%, 1년 50% (15) |
| 지급 형태 | 분할지급(매월, 계약할 때 정한 기간, 장해지급률 50% 이상) (35), 분할지급(매년, 10년, 장해지급률 50% 이상) (27), 분할지급(매월, 10년, 장해지급률 50% 이상) (27), 분할지급(매월, 5년, 장해지급률 20% 이상) (26), 정액 지급(1일당(4일째부터, 120일 한도)) (26), 정액 지급(1일당(4일째부터, 60일 한도)) (25), 연간 1회, 미사용 한도 이연(최대 5회) (23), 연간 10회 + 통원 1회당 + 1일당 (21), 연간 30회 + 통원 1회당 + 1일당 (21), 연간 3회 + 입원 1회당 + 1일당 (20) |
| 비교 항목의 사유 | 두 쪽이 같은 지급 형태(금액 하나로 담기지 않음)라 비교하지 않음 (37), 금액 하나로 담기지 않는 지급 형태라 감액을 비교하지 않음 (32), 보장 범위가 한정된 급부라 조건을 비교하지 않음 (26), 지급 형태 문구를 읽지 못해 비교하지 않음 (23), 지급 형태가 달라 감액을 비교하지 않음 (21), 지급횟수제한 문구가 없어 비교하지 않음 (21), 감액이 일부 경우에만 적용 (14) |
| 판정 보류의 사유 한 줄 | 위 "비교 항목의 사유" 첫째와 둘째를 항목 이름과 함께 이은 글 (82), 대표 급부: 보장 범위가 한정된 급부라 조건을 비교하지 않음(타사: 종합병원 이상 한정) (49), 같은 글의 상급종합병원 한정과 비급여 치료 한정 (48). "대표 급부:"로 시작하는 글은 스위치를 끈 자료에만 있습니다(43건) |

지금 화면 코드로 위 글이 나오는 담보를 1280x600, 1366x650, 1920x1080, 380x780 터치에서 측정했습니다. 비교 항목 표(`.cv-it`)에는 가로 스크롤과 잘린 글이 없었습니다(셀 글은 넓은 화면에서 최대 2행, 380px에서 최대 4행). 1280x600의 접힌 그룹 안 회사별 표(`.cv-ct`)만 다섯 곳에서 가로 스크롤이 최대 27px 있었고, 이것은 보완 전 자료(2026-12-30 13:03)에도 있던 것입니다(최대 85px). 단순 비교 불가 목록과 담보 비교표의 인쇄에서도 쪽 밖으로 나가거나 겹친 글이 없었습니다.

따라서 이 항목에서 요구하는 것은 다음과 같습니다.

1. 2-1, 2-2, 2-4절을 고친 뒤에도 비교 항목 표, 회사별 조건 표, 사유 줄, 이번에 더한 글이 1280x600, 1366x650, 1920x1080과 인쇄에서 잘리거나 겹치지 않습니다. 긴 글은 말줄임으로 줄이지 않고 행을 나눕니다(`check71.py --width`와 인쇄 미리 보기).
2. 2-4절을 고치면 회사별 조건 표의 감액 글이 길어집니다. `.cv-ct`의 `min-width:max-content`와 요약 열의 `white-space:nowrap`(`tab4.css`) 때문에 표가 넓어지므로, 접힌 그룹 안의 회사별 표는 감액과 지급 형태 열에서 행을 나눠 1280x600의 가로 스크롤이 지금보다 커지지 않게 합니다.
3. 인쇄는 `단순 비교 불가` 목록(A4 세로)과 담보 비교표(A4 가로)를 봅니다. 상세 패널에는 인쇄 버튼이 없습니다.

### 2-4. 회사별 조건 표의 감액 예외와 분할지급 조건

`condTable`은 감액과 지급 형태를 비교쌍 기록이 아니라 급부 값(`CV.ben`)으로 적습니다. 급부 값에는 감액의 예외("재해는 감액 없음" 등)와 분할지급의 조건이 정리된 글로 들어 있지 않아, 회사별 조건 표에는 두 회사가 같게 나오고 요약도 "2개사 동일"인데 바로 아래 비교 결과는 다른 경우가 생겼습니다. 보완한 자료에서 감액 81건(비교 항목의 판정이 우체국 우위 4, 열위 77), 지급 형태 5건(상이)이고, 보완 전 자료(2026-12-30 13:03)에는 없었습니다.

확인할 예시: `EPOST_P400063_7e9e6b`, 뇌혈관질환 산정특례 진단비(`STD_BR_DX_SEVERE`), 타사 한화손해보험(`HANWHAFIRE`). 회사별 조건 표는 양쪽 "1년 이내 50%", 요약 "2개사 동일"인데 비교 항목 표는 "1년 50%(재해는 감액 없음)" 대 "1년 50%(재해도 감액)", 우체국 우위입니다.

- **감액**: 지금 글 뒤에, 비교쌍 기록 `it`의 감액 값에서 첫 괄호부터 끝까지를 그대로 붙입니다(예: "1년 이내 50%(재해는 감액 없음)"). 괄호가 없으면 지금 글 그대로입니다. 타사 셀은 그 타사와의 기록(`it`의 셋째 값)을, 우체국 셀은 범위 안의 기록(둘째 값) 가운데 괄호가 있는 것을 씁니다. 우체국 값은 타사에 따라 괄호가 있기도 하고 없기도 한 담보가 5행 있습니다.
- **지급 형태**: 금액 없는 급부(`nonMonKind`)의 `it` 값이 그 종류 이름으로 시작하고 더 길면 `it`의 값을 씁니다(예: "분할지급(매년, 10년, 장해지급률 50% 이상)"). 나머지는 지금 글 그대로입니다.
- **요약 열(타사 3곳 이하)**: 위 규칙으로 글이 바뀐 항목만, 범위 안 비교쌍의 그 항목 판정이 모두 `같음`이면 `sameAllTpl`, `나음`, `못함`, `다름`이 하나라도 있으면 `sameDiff`를 적습니다. 그 밖에는 지금처럼 글을 비교합니다. 글이 달라도 비교 결과가 동일한 건이 있기 때문입니다.
- **담보 비교표**: 셀의 글은 폭 때문에 바꾸지 않습니다. 감액에 괄호 글이 있는 셀은 `title`에 그 글을 덧붙이고, 표 복사의 감액 열에도 붙입니다.
- 급부 값의 감액예외 원문(`CV.ben`의 `exc`)은 공시 문서의 긴 문장이므로 화면에 적지 않습니다.
- `it`이 없는 비교 건은 지금 글 그대로입니다. `rp`가 있는 건도 같은 규칙입니다(`it`이 `rp` 급부의 값입니다).

### 2-5. 끝내는 기준

1~7은 Antigravity가 확인해 PR 글에 적고, 8은 Claude가 검수에서 합니다.

1. `rp` 자료의 빌드에 `check71.py --rp`: `실패 0`. 예시 1과 2, 예시 1의 타사 세 곳 선택에서 P1~P8을 직접 확인했습니다.
2. **커밋된 자료의 빌드가 전과 같습니다**: `check71.py --before`가 `실패 0`입니다. 용어 설명과 범례의 글 셋만 달라집니다. 스크립트는 2-2절과 2-4절로 글이 바뀌는 담보(커밋된 자료가 이미 보완한 규칙으로 만든 것일 때)를 빼고 비교합니다.
3. 커밋된 자료의 빌드와 `rp` 자료의 빌드에 `check71.py --width`: `실패 0`. 1280x600, 1366x650, 1920x1080의 화면과 두 가지 인쇄의 미리 보기를 직접 봤습니다.
4. 2-2절과 2-4절의 예시를 `rp` 자료의 빌드에서 직접 확인했습니다.
5. `python -m pytest -q tests/test_console4_build.py`가 통과합니다(화면 높이와 해상도 테스트 포함).
6. `python proto_src/console4/terms_check.py --built`의 출력이 `원본 검사: console4 0건, graph 0건, 빌드 HTML 0건`입니다.
7. `site/proto/console4.html`은 `proto_src/console4/build.py`로 다시 만든 것이고, 커밋한 뒤 재조립하고 재빌드해도 `git status`에 변경이 없습니다. `git diff origin/main --stat`에 4절의 수정 가능 파일만 있습니다. 자료 파일과 계산 코드(`src/`, `scripts/`, `data/`, `proto_src/console4/*.json`, `API.md`)는 고치지 않았습니다.
8. (Claude 검수) 위 확인의 재실행, `pytest` 전체, `shoot.py`, `graph_check.py`. 머지한 뒤 스위치를 켜고 화면 자료를 다시 만듭니다.

## 3. 알림 (고치지 않아도 됩니다)

1. **요약 브리핑의 담보 문장**: 자료 쪽에서 고쳐 새 종류의 건수가 문장에 들어 있습니다. 예: "우열을 판단하지 않은 비교는 조건이 다른 특약을 동시 판매한 것 69건, 지급 형태가 상이한 것 20건, 보장 범위가 상이한 것 7건입니다."(`EPOST_P500130_099c2b`). 그 종류가 없는 기준 종형의 문장은 전과 같습니다. 화면은 자료의 문장을 그대로 표시하므로 고칠 것이 없습니다.
2. **회사별 조건 표의 지급 형태 요약**: "수술 1회당"과 "1회당"처럼 글은 다르지만 비교 결과가 동일한 건은 전부터 요약에 "회사별 상이"로 나옵니다. 이번 범위가 아닙니다.
3. **실무 활용 가이드**: 단순 비교 불가의 종류를 둘로 적은 글과 그림은 Claude가 따로 맞춥니다.

## 4. 수정할 수 있는 파일과 금지 파일

- **수정 가능**: `proto_src/console4/`의 `tab4.src.js`, `tab4.css`, `core.js`, 재조립 결과 `tab4.js`(`gen_cover.py --assemble`로만), 빌드 산출물 `site/proto/console4.html`(`build.py`로만), 기록 `docs/antigravity_log.md`.
- **수정 금지**: `src/`(스위치 `SCREEN_TOP_HOSPITAL_PAIRS` 포함), `scripts/`, `tests/`, `data/`, `proto_src/console4/*.json`, `tab3.js`, `API.md`, `terms_check.py`, `graph_check.py`, `shoot.py`, `build.py`, `gen_cover.py`, `tpl.html`, `style.css`, 나머지 탭의 js와 css, `proto_src/graph/`, `proto_src/deck/`, `proto_src/form/`, `docs/`(기록 파일 제외)와 `site/`의 다른 파일.
- 2절에 없는 기존 문구, 색, 글자 크기, 레이아웃은 바꾸지 않습니다. 고쳐야 할 다른 파일이 있으면 고치지 말고 PR 글에 적습니다.
- 고치기 전 빌드, `rp` 자료, 점검 스크립트와 결과는 `out/`(git 제외)에 두고 커밋하지 않습니다.

## 5. 확인 방법

명령은 저장소 루트에서 bash 기준입니다. PowerShell에서는 `export PYTHONPATH=src` 대신 `$env:PYTHONPATH='src'`, `mkdir -p <폴더>` 대신 `New-Item -ItemType Directory -Force <폴더>`, `cp -r <원본> <대상>` 대신 `Copy-Item -Recurse <원본> <대상>`, `grep -cF "<글>"` 대신 `Select-String -SimpleMatch "<글>" | Measure-Object`의 `Count`를 씁니다.

### 5-1. 코드를 고치기 전

```bash
export PYTHONPATH=src
mkdir -p out/before
python proto_src/console4/build.py out/before/console4.html
```

부록의 전문을 `out/check71.py`로 저장합니다(Playwright의 Chromium을 씁니다).

### 5-2. `rp`가 있는 자료를 저장소 밖에 만들기

스위치를 파일에서 고치지 않고, 실행할 때만 켜서 `out/`에 자료를 만듭니다. 폴더를 먼저 복사하는 것은 손으로 쓴 코드도 그 폴더에 있어야 빌드되기 때문입니다. `out/console4_rp`가 이미 있으면 지우고 복사합니다.

```bash
cp -r proto_src/console4 out/console4_rp
python -c "import sys; sys.path[:0]=['src','scripts']; from postlife import config; config.SCREEN_TOP_HOSPITAL_PAIRS=True; import export_app_data as E; sys.argv=['export_app_data.py','--out','out/console4_rp']; sys.exit(E.main())"
python proto_src/console4/build.py out/console4_rp.html --src out/console4_rp
python out/check71.py --html out/console4_rp.html --rp out/console4_rp/cover.json
git status --short
```

- **`--out out/console4_rp`를 빠뜨리면 커밋되는 화면 자료를 덮어씁니다.** 마지막 `git status`에 `proto_src/console4/`의 변경이 없어야 합니다.
- 자료를 만드는 데 2분쯤 걸립니다. 외부 접속은 없습니다.
- 고치기 전 코드에서는 마지막 점검이 `rp 가 있는 비교 건 43`, `확인 86건, 실패 142`로 끝나는 것이 정상입니다(점검이 고치기 전 문제를 잡는지 보는 확인입니다). 건수는 2027-01-01 09:55 주간 마감 자료의 값이고, 자료가 바뀌면 달라집니다.

### 5-3. 고친 뒤

```bash
python proto_src/console4/gen_cover.py --assemble
python proto_src/console4/build.py
python out/check71.py --html site/proto/console4.html --before out/before/console4.html
python out/check71.py --html site/proto/console4.html --width
python proto_src/console4/terms_check.py --built
python -m pytest -q tests/test_console4_build.py

# rp 자료의 빌드에 고친 코드를 넣기(자료는 다시 만들지 않는다)
cp proto_src/console4/tab4.src.js proto_src/console4/tab4.css proto_src/console4/core.js out/console4_rp/
python out/console4_rp/gen_cover.py --assemble
python proto_src/console4/build.py out/console4_rp.html --src out/console4_rp
python out/check71.py --html out/console4_rp.html --rp out/console4_rp/cover.json
python out/check71.py --html out/console4_rp.html --width
```

- `gen_cover.py`는 반드시 `--assemble`을 붙입니다.
- `--before`는 기준 종형 32개 전체에 6~8분 걸립니다. 고치는 동안에는 `--bases 1`(약 20초, `확인 678건`)로 봅니다. `--width`는 1분쯤 걸리고 마지막 행은 `확인 408건, 실패 0`입니다(고치기 전 코드에서도 같습니다. 2-3절).
- 점검 스크립트는 이 자료로 실행해 봤습니다. 고치기 전 코드의 같은 빌드끼리 `--before`는 `실패 0`이고, P2(근거 목록)만 고쳐 본 시험 코드에서 `--rp`는 `확인 86건, 실패 0`이었습니다. 그래서 `--rp`의 `실패 0`은 P2만 확인한 것이고 나머지 항목은 직접 확인해야 합니다.
- 화면에서 직접 볼 때는 콘솔에서 `App.set({base:'<기준 종형ID>', tab:'cover', peerScope:'custom', peerPick:['<기관코드>']})` 뒤 `App.select('s:<표준담보ID>')`를 실행하면 예시가 바로 열립니다.

## 6. 기록과 PR 글

- `docs/antigravity_log.md` 맨 아래에 "요청 71: 비교한 급부의 근거, 보장 범위 상이, 비교 값의 표시" 절을 날짜와 함께 추가합니다. 이전 절은 지우지 않습니다. 고친 방법과 파일, 작업할 때 커밋된 화면의 자료 시각, 5-3절 명령마다의 마지막 행, 직접 확인한 결과를 짧게 적습니다.
- PR 글에는 위 요약과 요구대로 하지 못한 것을 적고, 예시 1(타사 세 곳)의 상세 패널, 2-2절과 2-4절 예시의 상세 패널, 단순 비교 불가 목록의 인쇄 미리 보기 캡처를 한 장씩 첨부합니다. 캡처는 커밋하지 않습니다.
- PR 글 마지막에 "머지한 뒤 스위치 켜기와 화면 자료 재생성은 Claude가 함"이라고 적습니다.

## 부록. 점검 스크립트 `check71.py`

`out/check71.py`로 저장해 씁니다(커밋하지 않습니다). 근거 목록은 상세 패널의 `.cv-evl li`에서 급부 이름과 쪽을 찾으므로 이 구조를 유지합니다. P1, P3~P8과 2-2절, 2-4절의 표시는 스크립트가 보지 않으므로 직접 확인합니다.

```python
"""지시서 71 점검. 저장소 루트에서 실행한다. 회사 이름과 건수는 고정하지 않고 빌드에 내장된 자료에서 읽는다.
  python out/check71.py --html <고친 빌드> --before <고치기 전 빌드>   같은 화면 자료의 두 빌드에서 담보 상세 패널, 상세 표 보기 창의 글이 같은지(--bases 로 줄인다)
  python out/check71.py --html <rp 가 있는 자료의 빌드> --rp <cover.json>   rp 가 있는 비교 건마다 근거 목록에 짝지은 두 급부의 이름과 쪽이 있는지
  python out/check71.py --html <빌드> --width                          비교 표와 값의 글이 상세 패널 밖으로 나가지 않는지(네 해상도)
"""
import argparse
import json
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

N = "const n=s=>String(s||'').normalize('NFKC').replace(/\\s+/g,' ').trim();"
SEL = "k=>{App.unselect({restoreFocus:false,animate:false});App.select('s:'+k)}"
EV = "()=>{" + N + "const e=document.querySelector('#ev-body');return e?n(e.textContent):''}"
LIST = "()=>{" + N + "return [...document.querySelectorAll('#ev-body .cv-evl li')].map(x=>n(x.textContent))}"
MODAL = "()=>{" + N + "return [...document.querySelectorAll('#data-modal .panel, #data-modal .sband')].map(x=>n(x.textContent)).join('\\n')}"
RP = """ben=>{""" + N + """const o=[];App.S['기준종형'].forEach(z=>{const b=z['종형ID'],B=App.cover.rawB(b);B.rows.forEach(r=>Object.entries(r[2]||{}).forEach(([p,q])=>{
  if(q.rp)o.push({b,s:r[0],p,org:App.txt.vinfo(p)['기관코드'],v:B['쌍판정'][r[0]][B.cols.indexOf(p)-1][0],want:q.rp.map(i=>[n(ben[i][0]),n(App.txt.pageText(ben[i][10],ben[i][11]))])})}))});return o}"""
# 지시서 71 로 글이 바뀌는 담보(rp, 감액의 예외 글, 분할지급의 조건, 보장 범위 상이)는 전후 비교에서 뺀다
SAME = """B=>B.rows.filter(r=>!Object.values(r[2]||{}).some(q=>q.rp||(q.it||[]).some(t=>[t[1],t[2]].some(x=>(t[0]==='감액'&&x.includes('('))||x.startsWith('분할지급('))))
  &&!B['쌍판정'][r[0]].some(v=>v&&v[1].includes('보장 범위 상이'))).map(r=>r[0])"""
OVER = """()=>{const e=document.querySelector('#ev-body'),out=[];if(!e)return ['상세 패널 없음'];e.querySelectorAll('details').forEach(d=>d.open=true);const R=e.getBoundingClientRect().right;
  if(e.scrollWidth>e.clientWidth+1)out.push('패널 가로 오버플로 '+(e.scrollWidth-e.clientWidth));
  e.querySelectorAll('.cv-it').forEach(t=>{const w=t.closest('.cv-ct-w');if(w&&w.scrollWidth>w.clientWidth+1)out.push('비교 항목 표 가로 스크롤 '+(w.scrollWidth-w.clientWidth))});
  e.querySelectorAll('.cv-it td,.cv-it th,.cv-ct:not(.cv-amt-t) td,.cv-ct:not(.cv-amt-t) th').forEach(c=>{if(c.scrollWidth>c.clientWidth+1)out.push('셀 글 잘림: '+c.innerText.slice(0,40))});
  e.querySelectorAll('.cv-ours-kv,.cv-jd p').forEach(c=>{const r=c.getBoundingClientRect();if(r.width&&r.right>R+1)out.push('패널 밖: '+c.innerText.slice(0,40))});return [...new Set(out)]}"""
LONG = """()=>{const C=[],seen={};App.S['기준종형'].forEach(z=>{const b=z['종형ID'],B=App.cover.rawB(b);B.rows.forEach(r=>Object.entries(r[2]||{}).forEach(([p,q])=>(q.it||[]).forEach(t=>[t[1],t[2],t[4]].forEach((x,i)=>{
  if(!x||seen[t[0]+(i>1)+x])return;seen[t[0]+(i>1)+x]=1;C.push({n:x.length,g:t[0]+(i>1),b,s:r[0],org:App.txt.vinfo(p)['기관코드'],x})}))))});C.sort((a,b)=>b.n-a.n);const k={};return C.filter(c=>(k[c.g]=(k[c.g]||0)+1)<=10)}"""


def main() -> int:
    a = argparse.ArgumentParser()
    a.add_argument('--html', required=True)
    a.add_argument('--before')
    a.add_argument('--rp', metavar='COVER_JSON', help='그 빌드를 만든 자료 폴더의 cover.json')
    a.add_argument('--bases', type=int, default=99, help='--before 에서 볼 기준 종형 수')
    a.add_argument('--width', action='store_true')
    a = a.parse_args()
    bad, seen = [], 0
    with sync_playwright() as p:
        br = p.chromium.launch()

        def page(html, w=1366, h=768, touch=False):
            pg = br.new_context(viewport={'width': w, 'height': h}, has_touch=touch, is_mobile=touch).new_page()
            pg.on('pageerror', lambda e: bad.append(f'콘솔 오류: {e}'))
            pg.goto(Path(html).resolve().as_uri())
            pg.wait_for_function('window.App && App.cover')
            pg.evaluate("App.set({motion:'off'})")
            return pg

        def show(pg, base, sid, orgs=None):
            pg.evaluate("([b,o])=>App.set(Object.assign({base:b,tab:'cover',peerScope:o?'custom':'all'},o?{peerPick:o}:{}))", [base, orgs])
            pg.evaluate(SEL, sid)

        if a.before:
            A, B = page(a.html), page(a.before)
            if A.evaluate('App.asofText()') != B.evaluate('App.asofText()'):
                print('두 빌드의 화면 자료가 다르다')
                return 2
            rows = A.evaluate("()=>App.S['기준종형'].map(z=>[z['종형ID'],(" + SAME + ")(App.cover.rawB(z['종형ID'])),App.cover.peerCols(z['종형ID']).slice(1).map(v=>App.txt.vinfo(v)['기관코드'])])")
            for base, sids, orgs in rows[:a.bases]:
                for pick in (None, orgs[:3]):
                    for sid in sids:
                        show(A, base, sid, pick)
                        show(B, base, sid, pick)
                        seen += 1
                        if A.evaluate(EV) != B.evaluate(EV):
                            bad.append(f'상세 패널의 글이 다름: {base} {sid} {"전체" if pick is None else "3곳"}')
                for pg in (A, B):
                    pg.evaluate("()=>{App.set({peerScope:'all'});document.getElementById('cv-btn-tbl').click()}")
                    pg.wait_for_timeout(300)
                if A.evaluate(MODAL) != B.evaluate(MODAL):
                    bad.append(f'상세 표 보기 창의 글이 다름: {base}')
                for pg in (A, B):
                    pg.keyboard.press('Escape')
                    pg.wait_for_timeout(100)
        if a.rp:
            pg = page(a.html)
            pairs = pg.evaluate(RP, json.loads(Path(a.rp).read_text(encoding='utf-8'))['ben'])
            print(f'rp 가 있는 비교 건 {len(pairs)}')
            if not pairs:
                bad.append('rp 가 있는 비교 건이 없다(자료를 확인)')
            for x in pairs:
                for pick in ([x['org']], None):
                    show(pg, x['b'], x['s'], pick)
                    li = pg.evaluate(LIST)
                    seen += 1
                    for side, (name, where) in zip(('우체국', '타사'), x['want']):
                        if not any(name in t and where in t for t in li):
                            bad.append(f'근거 목록에 짝지은 급부가 없음: {x["b"]} {x["s"]} {x["org"]} {"한 곳" if pick else "전체"} {side} {name} {where}')
        if a.width:
            for w, h, t in ((1280, 600, False), (1366, 650, False), (1920, 1080, False), (380, 780, True)):
                pg = page(a.html, w, h, t)
                for x in pg.evaluate(LONG):
                    orgs = pg.evaluate("b=>App.cover.peerCols(b).slice(1).map(v=>App.txt.vinfo(v)['기관코드'])", x['b'])
                    for pick in ([x['org']], ([x['org']] + [o for o in orgs if o != x['org']])[:3], None):
                        show(pg, x['b'], x['s'], pick)
                        pg.wait_for_timeout(60)
                        seen += 1
                        bad += [f'{w}x{h} {x["b"]} {x["s"]}: {m}' for m in pg.evaluate(OVER)]
        br.close()
    for m in bad[:12]:
        print('  ' + m)
    print(f'확인 {seen}건, 실패 {len(bad)}')
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
```
