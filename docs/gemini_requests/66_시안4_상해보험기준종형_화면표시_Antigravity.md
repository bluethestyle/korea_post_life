# 요청 66. 상해보험 기준 종형을 골랐을 때 분석 화면을 보종에 맞게 표시 (Antigravity 개발 에이전트용)

**요약**: 2026-12-14에 우체국 상해보험 상품 넷(어깨동무보험 2504 3종(상해보장형), 에버리치상해보험 2504, 나르미안전보험 2504 1종(일반형), 안전벨트보험 2504)을 분석 화면의 기준 종형으로 올리는 자료 쪽 코드를 넣었습니다. 스위치(`config.SCREEN_INJURY_BASES`)는 꺼 두었고, 켠 자료는 저장소에 커밋하지 않는 폴더에만 만듭니다. 켠 빌드에서 상해보험 기준 종형을 고르면 화면 코드가 보종을 구분하지 않아 건강보험 간편심사 내용(인수기준 비교 탭의 간편심사 관문 나무, 고객군별 가입 가능 현황, 전체 요약과 탭 바의 35/48 게이지, 비교 요약지의 인수기준 비교 절, 간편심사 이력 조건 입력, 비교 상대가 없는 회사가 든 비교 타사 메뉴 등)이 그대로 나옵니다. 자료 쪽(Claude 담당)은 보종 판별 키와 안내 문장을 화면 자료에 추가했고(2026-12-15), 화면 코드가 그 키를 읽어 상해보험 기준 종형에서는 해당 구역을 안내 문장이나 "해당 없음"으로 바꾸도록 고칩니다. 건강보험 기준 종형의 화면은 고치기 전과 완전히 같아야 합니다. 새 브랜치에서 고칩니다.

- 측정은 Claude 쪽 서버에서 Playwright(Chromium)로 했습니다. 점검 스크립트 `check66.py`의 전문은 부록 B에 있습니다.
- Claude 쪽에서 참고 수정안을 만들어 측정했습니다. diff 는 부록 A에 있습니다(화면 소스 7개 파일, 추가 164행, 삭제 35행). 그대로 옮겨도 되고 더 나은 방법을 써도 됩니다.
- 코드 위치는 함수 이름으로 적습니다. 행 번호는 고치기 전 `origin/main` 기준의 참고용이고, 어긋나면 함수 이름과 코드 문구로 찾습니다.
- 커밋되는 분석 화면(`site/proto/console4.html`)은 지금처럼 스위치를 끈 상태로 재빌드합니다. 상해보험 기준 종형이 든 켠 빌드는 `out/`에만 만들고 커밋하지 않습니다. 스위치는 이 요청이 머지된 뒤 Claude가 켭니다.
- 요청 64(가이드 그림 다시 찍기)는 이 요청이 머지되고 상해보험 기준 종형을 공개한 뒤에 시작 조건과 수치를 고쳐 다시 넘길 예정이므로 지금은 시작하지 않습니다(4절의 "요청 64와의 관계").

## 사람이 할 일

Antigravity 앱 세션에 이 지시를 넣습니다.

> `git fetch origin` 뒤 `git switch -c antigravity/injury-base-screen origin/main` 으로 브랜치를 만들고 `docs/gemini_requests/66_시안4_상해보험기준종형_화면표시_Antigravity.md` 를 읽어 0절의 시작 조건을 확인한 다음 2절을 고치고 `main` 으로 가는 PR 을 연다. 확인은 고치기 전 빌드 두 개(코드를 고치기 전에 만드는 끈 빌드와 켠 빌드), 재조립(`gen_cover.py --assemble`), 재빌드, 켠 빌드, `check66.py` 두 번(고치기 전 켠 빌드, 고친 켠 빌드에 `--before`, `--off`, `--off-before`), 용어 검사(`terms_check.py --built`), 끝내는 기준 4의 `git diff` 확인, 커밋 뒤 `export_app_data.py`, 재조립, 재빌드의 `git status` 까지만 하고 `pytest` 전체, 분석 화면 `proto_src/console4/shoot.py` 9개 해상도 점검, `graph_check.py`, 가이드 그림 캡처, 스위치(`config.SCREEN_INJURY_BASES`) 켜기는 하지 않는다(Claude 가 검수와 머지 뒤에 한다). 끝나는 대로 바로 푸시하고 기록은 짧게 적는다. 한도가 다하면 거기까지 푸시하고 기록한다.

---

## 0. 출발 브랜치와 넘기는 방법

1. `git fetch origin` 뒤 `origin/main`에서 브랜치 `antigravity/injury-base-screen`을 만듭니다.
2. 시작 조건: `origin/main`의 화면 자료 규약(`proto_src/console4/API.md`)에 이번 화면 변경 요구 문단이 있고, 화면 자료(`sales.json`)에 보종 표시 키가 있으며, 화면 코드가 아직 고쳐지지 않았어야 합니다. 아래 네 명령의 출력이 모두 `1`인지 확인합니다. 다르면 작업을 시작하지 않고 그 사실을 사용자에게 알립니다.

   ```bash
   git show origin/main:proto_src/console4/API.md | grep -c "2026-12-15 화면 코드 변경 요구(지시서 66번)"
   git show origin/main:proto_src/console4/sales.json | grep -cF '"보종표시"'
   git show origin/main:proto_src/console4/core.js | grep -cF "if (sc === 'life') return PEER_ORGS.filter(o => orgSector(o) === 'life');"
   git show origin/main:proto_src/console4/tab5.js | grep -cF "const subNames = (SUB[cat] || []).map(k => subLabel(k)).filter(Boolean).join(', ');"
   ```

   - 첫째와 둘째가 `0`이면 자료 쪽 변경이 아직 `main`에 없는 것이고, 셋째나 넷째가 `0`이면 화면 코드가 이미 고쳐진 것입니다.
3. `main`에 직접 푸시하지 않습니다. 끝나면 `main`으로 가는 PR을 엽니다.
4. 작업 중에 `origin/main`이 바뀌면 리베이스가 아니라 머지로 받습니다. `docs/antigravity_log.md`가 충돌하면 두 절을 모두 남기고, `tab4.js`는 `python proto_src/console4/gen_cover.py --assemble`로 재조립하고, `site/proto/console4.html`은 손으로 합치지 않고 `python proto_src/console4/build.py`로 재빌드합니다.
5. 고치기 전 빌드 두 개(끈 빌드와 켠 빌드)는 코드를 고치기 전에 만들어 둡니다(5-3절). 켠 빌드는 그 시점의 화면 코드를 복사해 만들므로, 코드를 고친 뒤에 만들면 고치기 전 빌드가 되지 않습니다.
6. 한도가 다하면 그때까지 고친 것을 커밋해 푸시하고, PR 글과 `docs/antigravity_log.md`에 어디까지 했는지 적습니다.

## 1. 배경

- **상해보험 기준 종형과 스위치**: 분석 화면은 우체국 상품의 한 종형을 기준 종형으로 골라 타사와 비교합니다. 지금 커밋된 화면(자료 시각 2026-12-15 11:36의 주간 마감 자료)은 건강보험 기준 종형 10개, 포인트 1,228개입니다. 스위치 `config.SCREEN_INJURY_BASES`(`src/postlife/config.py`, 기본 끔)를 켜고 만든 자료(켠 빌드)는 기준 종형 14개(건강보험 10, 상해보험 4), 포인트 1,329개입니다. 상해보험 기준 종형의 비교 상대는 현대해상, 교보생명, 메리츠화재의 상해보험 종형 셋뿐이고, 비교하는 담보는 상해보장, 장해보장, 사망보장과 공통보장입니다. 자료 규약은 `proto_src/console4/API.md`의 "상해보험 기준 종형과 보종" 절에 있습니다(먼저 읽습니다).
- **켠 빌드를 만드는 방법**: 화면 자료를 만드는 명령에 `--injury-bases on`을 주고 저장소에 커밋하지 않는 폴더(`out/`, git 제외)에 만듭니다. 기본과 다른 값으로 커밋되는 자리(`proto_src/console4`, `proto_src/graph/graph.json`)에 쓰려고 하면 스크립트가 멈춥니다. 명령은 5-3절에 있습니다(API.md 의 명령과 같고, 같은 폴더에 다시 만들 때 덮어쓰도록 지우는 명령을 앞에 붙였습니다).
- **켠 빌드에서 확인된 문제(화면 코드가 할 것)**: 화면 코드가 보종을 구분하지 않아 상해보험 기준 종형을 골라도 건강보험 간편심사 내용을 그대로 보입니다.
  1. 인수기준 비교 탭: 간편심사 관문 나무 전체("3·0·5 (4) 우체국 가입 가능 4/4 ...", 네 자리 고지 유형 10개)가 나옵니다. `tab3.js`가 전역 자료 `T3.관문`으로 그립니다.
  2. 고객군과 시장 탭: 고객군별 가입 가능 현황 격자("입원 15~19세 0/6" 등)가 나옵니다. 전역 자료 `S.지도`입니다. 개정과 시장 창의 개정 내역도 건강보험 상품의 개정 전후 비교 건입니다.
  3. 전체 요약과 탭 바: 고객군과 시장 열의 35/48 게이지와 막대, 인수기준 비교 열의 큰 숫자와 막대, 탭 바의 35/48과 "개정 0", 인수기준 비교 게이지가 건강보험 지도에서 센 값입니다(`core.js`의 `ringTabMetrics`, `tab1.js`).
  4. 비교 요약지(영업 인사이트 탭 하단, 요약지 복사): 인수기준 비교 절("50세 남성, 입원·수술 이력 없음: 함께 가입 가능 ... 이 고객군의 우체국 대표 종형은 3종(간편가입355)입니다.")과 간편심사 유형 기준의 타사 안내("요약지에 담은 타사: ...(비교 타사 7개사 가운데 3곳. 같은 간편심사 유형의 타사를 먼저 담았고 ...)")가 나옵니다.
  5. 영업 인사이트 탭 분류 목차: 인수기준 차이 분류의 설명이 "우체국만 가입 가능, 우체국만 가입 제한, 고지 범위 상이"입니다.
  6. 조건 변경 패널과 상단 조건 요약: "50세 남성, 입원·수술 이력 없음", 최종 입원 또는 수술 시점, 이력 구분(통원수술) 입력은 건강보험 간편심사 조건입니다.
  7. 비교 타사 선택 메뉴: 타사 7개를 모두 보입니다. 상해보험 기준 종형의 비교 상대가 있는 회사는 3개사이고, 상단 조건 요약의 회사 수(3)와 메뉴의 회사 수(7)가 다릅니다.
  8. 기준 종형 이름: 조건 변경 패널의 기준 종형 선택이 종 구분이 없는 상품(에버리치상해보험 2504, 안전벨트보험 2504)에서 "단일"을 보입니다.
- **자료 쪽에서 이미 해결한 것(화면 코드 변경 없음)**:
  - 구성 예시: 상해보험 기준 종형을 구성 예시 자료(`combo.json`의 `종형`, `tab3.js` 자료 행의 `구성.V`)에서 뺐습니다. 고치기 전 화면 코드에서도 비교 요약지의 구성 예시 줄이 "…50세 남성은 자료가 없어 구성 예시를 산출할 수 없습니다."로 나옵니다(전에는 "…암 관련 특약 0개를 한도까지 선택할 경우 주요 보장은 입니다."처럼 값이 빈 문장이었습니다).
  - 담보 비교표의 매핑 검수 대기 급부: 기준 종형에 매핑 검수 대기이면서 매핑 후보 담보도 없는 급부가 있으면, 자료 쪽이 그 급부가 해당될 수 있는 담보 행의 우체국 칸을 기존의 검수 대기 칸(`w`)으로 적고, 타사가 가진 쌍의 쌍판정을 "우체국에 없음"에서 "검토 대기"로 바꿉니다(화면 코드 변경 없음). 2026-12-14 18:15 자료에서는 나르미안전보험 2504 1종(일반형)의 교통재해장해보험금이 그런 급부였고 세 행(상해 후유장해 보험금(지급률형), 상해 후유장해(80% 이상), 교통재해 장해보험금(지급률형))이 "검수 대기 1건"으로 나왔습니다. 2026-12-15 표준담보 사전 보완 반영으로 그 급부가 새 담보 교통재해 후유장해(50% 이상)에 매핑돼, 지금 자료(2026-12-15 11:36)의 켠 빌드에는 그런 급부가 없습니다. 그래서 `check66.py`의 R10 정보 행이 네 종형 모두 "담보 행 0개"로 나오는 것이 정상입니다(5-4절).
  - 브리핑 (가)의 괄호 안 용어를 확정 용어 "고객군별 가입 가능 현황"으로 바꿨습니다.
- **추가한 자료 키(끈 상태 자료에서 달라진 것)**: `S.기준종형[]`에 `보종`과 `요약이름`, 최상위에 `S.보종표시`(끈 상태 `{}`)를 더했습니다. 건강보험 기준 종형 10개의 기존 값은 바뀌지 않았습니다(`보종`은 모두 "건강보험", `요약이름`은 모두 `이름`과 같음). 상해보험 기준 종형에만 `S.기준별[ID].보종안내`가 있습니다. 그래서 `origin/main`의 커밋된 분석 화면은 `sales-data` 블록 밖이 자료 변경 전과 바이트 단위로 같습니다. 지금 화면 코드는 새 키를 읽지 않으므로 표시도 그대로입니다.

## 2. 고칠 것

### 2-1. 판별과 읽을 자료

- **판별**: 고른 기준 종형의 `S.기준별[st.base].보종안내`가 있으면 상해보험 기준 종형입니다. 그때 `S.보종표시[보종안내.보종]`에서 보종 단위의 문구를 읽습니다. `보종안내`가 없는 기준 종형(건강보험 10개)은 새 분기에 들어가지 않게 합니다. `S.기준종형[].보종 === "상해보험"`으로 판별해도 결과는 같습니다.
- **읽을 키**(값은 켠 빌드 기준. 자세한 규약은 API.md 의 "화면 표시 자료" 소절):

| 자리 | 키 | 값의 예 | 쓰는 동작 |
| --- | --- | --- | --- |
| `S.기준별[ID].보종안내` | `보종` | "상해보험" | 판별 |
| 〃 | `인수기준` | "에버리치상해보험 2504는 일반심사 상해보험 상품이라 간편심사 고지항목별 인수기준 비교 대상이 아닙니다(…). 가입나이는 15~70세이고 50세 기준 주계약 가입한도는 1,000만원입니다." | R2 |
| 〃 | `고객군현황` | "에버리치상해보험 2504는 일반심사 상해보험 상품이라 간편심사 고객군 비교 대상이 아닙니다. 고객군별 가입 가능 현황은 우체국 건강보험 간편심사 상품 기준입니다." | R3 |
| 〃 | `개정내역` | "우체국 상해보험 상품의 직전 개정 대비 변경 내역은 수집된 자료에 없습니다." | R3 |
| 〃 | `개정짝수` | 0 | R3, R4 |
| `S.보종표시["상해보험"]` | `해당없음` | "해당 없음" | R4 |
| 〃 | `해당없음설명` | "상해보험 상품은 간편심사 고객군과 인수기준 비교 대상이 아닙니다." | R4 호버 글, R7 적용 범위 표시 |
| 〃 | `인수기준차이설명` | "상해보험 상품이라 해당 없음" | R6 |
| 〃 | `조건안내` | "상해보험 상품에는 간편심사 고객군 조건(최종 입원 또는 수술 시점, 이력 구분)과 갱신 유형 필터를 적용하지 않습니다. 나이와 성별은 가입나이와 가입한도에 적용합니다." | R7 |
| 〃 | `요약지타사안내` | "요약지에 포함한 타사: {names}(비교 타사 {n}개사 가운데 {m}개사. …)" | R5. `{names}`, `{n}`, `{m}`은 `insTalkPeerPickTpl`과 같은 값으로 `App.t(글, { names, n, m })`이 채웁니다 |
| `S.기준종형[]` | `요약이름` | "에버리치상해보험 2504", "1종(일반형)", "2종(간편가입325)" | R9 |
| `S.기준별[ID].맞붙는종형`, `S.종형[ID].기관코드` | (기존 키) | 상해보험 기준 종형 넷은 현대해상, 교보생명, 메리츠화재 | R8 |

- **문구**: 화면에 보이는 새 문장은 모두 위 자료에서 읽습니다. 새 문구 키(COPY)와 화면 코드 안의 새 한국어 문장을 추가하지 않습니다(주석은 괜찮습니다). 기존 문구 키는 그대로 씁니다.
- **디자인**: 새 디자인 요소(새 구성 요소, 새 색, 새 글꼴 크기, 새 아이콘)를 만들지 않습니다. 안내 문장은 기존 클래스(`.concl`, `.note`, `.hint`, `.hm-sub`)로 보입니다. CSS 는 비활성 상태와 안내 줄의 배치에 필요한 규칙만 기존 변수로 추가합니다(참고 수정안은 `style.css`에 네 규칙: `.cf-line`, `.cf-line .hint`, `.chev-sel.is-dis .v`, `.sel:disabled`).
- **건드리지 않는 것**: 스위치 값(`config.SCREEN_INJURY_BASES`, 끔 그대로), 화면 자료 파일(`proto_src/console4/*.json`, `tab3.js`의 자료 행), `src/`. 화면 자료에 필요한 키가 없거나 문장을 바꿔야 하면 코드로 만들지 말고 PR 글에 적습니다(Claude가 자료 쪽에서 고칩니다).

### 2-2. 동작과 코드 위치

참고 수정안은 `core.js`에 판별 함수 `lineNoteOf`, `lineDispOf`와 비교 타사 후보 함수 `peerPool`을 두어 `App`에 내보내고, `ctx()`의 결과에 `line`(보종안내)과 `lineDisp`(보종표시)를 더해 각 탭이 `c.line`, `c.lineDisp`로 판별합니다. 건강보험 기준 종형에서는 둘 다 `null`입니다.

| 동작 | 고치기 전(켠 빌드) | 고친 뒤 | 코드 위치(참고 수정안) |
| --- | --- | --- | --- |
| R1 건강보험 기준 종형 | (해당 없음) | 고치기 전과 완전히 같음(끈 빌드와 켠 빌드의 건강보험 기준 종형 10개 모두) | 모든 새 분기를 `line`, `lineDisp`가 있을 때만 실행 |
| R2 인수기준 비교 탭 | 간편심사 관문 나무, 고지항목 비교, 고객군별 표 | 출처 안내(`srcNoteGate`)와 `보종안내.인수기준` 한 단락. 상세 표 보기 창은 `보종안내.인수기준`과 나이 구간별 가입한도 표(`limitPanel`, `S.한도표`)만 | `tab3.js` `renderStage`(181행) 첫 행에서 새 `renderLineStage`로 보냄, `renderFullTablesModal`(662행) |
| R3 고객군과 시장 탭 | 고객군별 가입 가능 현황 격자, 갱신 유형 선택, 지도 집계 버튼 | 가운데에 `보종안내.고객군현황`. 상세 표 보기(지도 집계) 버튼 없음. 개정과 시장 창의 개정 내역 탭은 `개정짝수`가 0이면 목록 대신 `보종안내.개정내역`, 0보다 크면 목록 위에 그 문장. 개정 내역 탭 머리의 건수는 `개정짝수`. 시장 동향 탭은 그대로. 요약 복사는 `고객군현황` 한 행 | `tab2.js` `renderStage`(185행), `conclFullText`(286행), `renderRevModalHTML`(441행, 인수 `c` 추가)과 `renderRevModal`(508행), `actions`(609행), `copyCells`(616행), 창을 여는 클릭 처리(`key === 'tally'`) |
| R4 전체 요약과 탭 바 | 35/48, 개정 0, 인수기준 비교 큰 숫자 0, 막대와 링 채움 | 고객군과 시장, 인수기준 비교 두 열과 탭 바의 두 게이지에서 숫자, 분모, 막대, 링 채움을 비우고 `보종표시.해당없음`. 호버 글은 `해당없음설명`. "개정 n"은 `개정짝수`가 0보다 클 때만. 각 열의 설명 문장(브리핑)은 그대로 | `core.js` `ringTabMetrics`(2594행, 결과에 `na`, `naText`, `naTip` 추가), `renderRingTabs`(2933행, 탭 버튼 `title`), `tab1.js` `renderHome`(368행, 두 열의 막대 SVG 비움, `hm-sub`에 해당 없음과 `title`), 결론 목록의 기본 조건 글(`refBanner`)은 나이와 성별만 |
| R5 비교 요약지 | 인수기준 비교 절과 대표 종형 문장, 간편심사 유형 기준 타사 안내 | 인수기준 비교 절(머리 `insTalkSecGate`와 `gateLine`, 그 안의 대표 종형 문장)을 뺌. 타사 안내는 보일 때(`m !== n`) `보종표시.요약지타사안내`를 같은 값으로 채움. 비교 타사 선택에서 고른 경우의 `insTalkPeerPickCustomTpl`은 그대로. 유의사항의 기본 조건 글은 나이와 성별만. 구성 예시 줄은 지금처럼 자료 없음 문장 | `tab5.js` `cardHTML`(311행), `peerPickNoteHTML`(298행), 새 `refText`, `refNote`(555행), `tab4.src.js` `refNote`(2645행, 갱신 안내 뺌) |
| R6 영업 인사이트 분류 목차 | 인수기준 차이 설명 "우체국만 가입 가능, 우체국만 가입 제한, 고지 범위 상이" | `보종표시.인수기준차이설명`. 0건 문장은 그대로 | `tab5.js` `catHTML`(190행)의 `subNames` |
| R7 조건 변경 패널과 상단 요약 | 간편심사 이력 조건 입력이 활성, 요약에 "입원·수술 이력 없음" | 최종 입원 또는 수술 시점 선택, 이력 구분 스위치, 갱신 유형 선택을 비활성(값은 유지해 건강보험 기준 종형으로 돌아가면 그대로 적용). 현재 고객군 묶음에 `보종표시.조건안내`. 상단 요약, `condSegOnly`, 기본 조건 여부(`isRefCond`)는 나이와 성별만. 적용 범위 띠의 현재 고객군 줄은 지도 칸 대신 나이와 성별, `해당없음설명` | `core.js` `isRefCond`(1672행), `condSummary`(2169행), `condSegOnly`(2180행), `chevSel`(2079행, `setDisabled` 추가), `syncCond`(2515행)에서 새 `syncCondLine` 호출, `renderScope`(2533행) |
| R8 비교 타사 선택 메뉴 | 타사 7개 모두 | 그 기준 종형의 `맞붙는종형`이 있는 회사만 화면 회사 차례로. 생명보험, 손해보험 묶음과 비교 타사 수(`activePeerOrgs().length`)도 같은 회사로. 상단 요약의 회사 수와 같음 | `core.js` `activePeerOrgs`(1428행), `renderPeerPopBody`(5138행), 새 `peerPool` |
| R9 기준 종형 이름 | 기준 종형 선택에 "단일" | 선택지 글 `t`를 `요약이름`으로. `요약이름`이 `상품약칭`과 같으면 보조 글 `s`를 비움 | `core.js` `renderCond`(2467행)의 `C.base` |
| R10 담보 비교표 | 매핑 후보 없는 검수 대기 급부가 해당될 수 있는 담보 행은 검수 대기 칸(지금 자료에는 대상 행 없음) | 자료 쪽에서 해결. 화면 코드 변경 없음 | (1절) |

R7 에서 비활성으로 하는 입력은 화면 코드를 읽어 정했고, 참고 수정안에서 실행으로도 확인했습니다(5-4절 `R7b`).

- 상해보험 기준 종형의 화면 값에 영향을 주는 입력은 나이와 성별뿐입니다(`limitOf`가 읽는 `S.한도표`, 구성 예시의 `comboAt`).
- 최종 입원 또는 수술 시점(`#c-since`, `st.since`)과 이력 구분(`#c-surg`, `st.surg`)은 고객군 지도 칸(`cellOf`)과 관문 나무(`gateAt`)에만 쓰입니다.
- 갱신 유형(`C.ren`, `st.renewal`)은 지도(`mapOf`)에만 쓰입니다. 담보 비교와 영업 인사이트의 갱신 안내 글(`cvRefRenewal`, `insRefNoteRenewal`)은 값에 영향이 없어 상해보험 기준 종형에서는 빼고 있습니다.
- 참고 수정안을 적용한 뒤 이 세 입력만 바꿨을 때 전체 요약과 다섯 탭의 글이 기본 조건의 글과 같았습니다.

### 2-3. 고치지 않는 화면

- 담보 비교 탭(`tab4.src.js`)의 표, 상세 패널, 비교 결과. R10 은 자료로 해결했고, `refNote`의 갱신 안내 한 곳만 R5, R7 에 맞춰 고칩니다.
- 관계 그래프 탭(`tab6.js`), 시장 동향 구역, 담보 비교 열과 영업 인사이트 열과 관계 그래프 열의 게이지.
- 범례 버튼의 기호 설명(지도와 관문 기호). R 목록에 없어 이번에 고치지 않습니다(3절 알림).
- 탭과 탭 바의 차례, 탭 이름.

### 2-4. 끝내는 기준

1~5는 Antigravity가 확인해 PR 글에 적고, 6은 Claude가 검수에서 합니다. 명령은 5-3절에 있습니다.

1. `check66.py` 두 번의 결과가 5-4절과 같습니다.
   - 고친 켠 빌드에 `--before`, `--off`, `--off-before`: 마지막 행 `실패 0`, 종료 코드 0. (b) 두 행(켠 빌드, 끈 빌드)이 모두 `실패 0`이어야 합니다(R1: 건강보험 기준 종형의 화면이 고치기 전과 같음).
   - 고치기 전 켠 빌드에 `--before` 없이: 마지막 행이 `실패 0`이 아닙니다(지금 자료에서 `실패 242`. 점검 스크립트가 고치기 전 코드를 실패로 잡는지 보는 확인입니다).
   - 화면 자료가 5-4절 측정 때와 달라졌으면 숫자는 달라도 되고, 두 출력을 PR 글에 적습니다. 고친 빌드의 `실패 0`은 자료가 달라져도 지켜야 합니다.
2. `python proto_src/console4/terms_check.py --built`의 출력이 `원본 검사: console4 0건, graph 0건, 빌드 HTML 0건`입니다(커밋되는 끈 빌드 기준).
3. 고친 내용을 커밋한 뒤 `python scripts/export_app_data.py`, `python proto_src/console4/gen_cover.py --assemble`, `python proto_src/console4/build.py`를 다시 실행해도 `git status`에 변경이 없습니다(화면 자료와 `tab3.js` 자료 행을 손으로 고치지 않았고, 커밋한 분석 화면이 끈 상태 빌드라는 확인입니다).
4. 범위 확인:
   - `git diff origin/main --stat`에 3절의 수정 가능 파일만 있습니다.
   - `git diff origin/main -- 'proto_src/console4/*.js' 'proto_src/console4/*.css' | grep -E '^\+' | grep -ciE 'font-size|fontSize|#[0-9a-f]{3,8}\b|rgba?\(|hsla?\('`의 출력이 0입니다(`grep -c`가 종료 코드 1을 내는 것은 정상입니다. 참고 수정안도 0입니다).
   - `git diff origin/main --stat -- proto_src/console4/tpl.html proto_src/console4/tab6.js proto_src/console4/API.md proto_src/console4/terms_check.py 'proto_src/console4/*.json' src scripts tests data`의 출력이 없습니다.
5. 기록(6절)과 PR 글을 적었습니다.
6. (Claude 검수) `check66.py` 재실행, `python -m pytest -q` 전체(낮은 높이와 터치 조건의 잘림 테스트 포함), 분석 화면 `proto_src/console4/shoot.py` 9개 해상도 점검, `graph_check.py`, 켠 빌드의 좁은 화면(380px, 1180px)과 다크 모드 확인. 통과하면 머지하고 스위치를 켜는 작업은 Claude가 따로 합니다.

## 3. 알림 (고치지 않아도 됩니다)

고치지 않아도 되고, 의견이 있으면 PR 글의 "알림에 대한 의견"에 적습니다. 코드에 넣으려면 먼저 PR 글에 제안으로 적습니다(사용자와 정합니다).

1. **빈 가운데 열**: 참고 수정안에서 인수기준 비교 탭과 고객군과 시장 탭은 상해보험 기준 종형일 때 가운데 열에 안내 문장 한 단락만 있어 아래가 비어 있습니다(잘림이나 오류는 없습니다). 인수기준 비교 탭 가운데에 나이 구간별 가입한도 표(`S.한도표`)를 둘지는 정하지 않았습니다. 참고 수정안은 그 표를 상세 표 보기 창에만 둡니다.
2. **한도 표의 행**: 상해보험 기준 종형의 인수기준 비교 상세 표 보기 창의 한도 표는 `S.한도표` 전체(판매 중인 우체국 종형 전체)라 건강보험 종형 행도 함께 보입니다. 상해보험 종형 행만 남길지는 정하지 않았습니다.
3. **지도 집계 버튼**: 참고 수정안은 상해보험 기준 종형에서 고객군과 시장 탭의 상세 표 보기(지도 집계) 버튼을 아예 뺐습니다. 버튼을 남기고 창에 안내만 보이는 방식도 가능합니다.
4. **범례**: 범례 버튼은 상해보험 기준 종형에서도 지도와 관문 기호 설명을 그대로 보입니다.
5. **개정 전후 비교 건이 있는 경우**: `개정짝수`가 0보다 크면 개정 내역 문장은 있지만, `S.개정변동` 목록에는 보종 구분이 없어 목록을 보종별로 거를 수 없습니다. 지금 자료는 0이라 영향이 없고 실행으로 확인하지 못했습니다.
6. **요약지 타사 안내**: 지금 자료에서는 상해보험 기준 종형 넷 모두 요약지 타사가 비교 타사 전부(`m === n`)라 `요약지타사안내` 문장이 나오지 않습니다. `check66.py`의 `R5b`는 화면 안에서 요약지 타사를 한 회사로 바꾼 상태로 확인합니다.

## 4. 고치지 않을 것, 수정할 수 있는 파일과 금지 파일

- **고치지 않을 것**: 2-3절의 화면, 기존 문구 키의 글, 자료의 문장과 비교 결과, 3절의 알림 항목.
- **수정 가능**: `proto_src/console4/core.js`, `tab1.js`, `tab2.js`, `tab3.js`(자료 행 밖의 코드만), `tab5.js`, `tab4.src.js`(필요한 곳만), 재조립 결과 `proto_src/console4/tab4.js`(`python proto_src/console4/gen_cover.py --assemble`로만), `proto_src/console4/style.css`(2-1절의 범위만), 빌드 산출물 `site/proto/console4.html`(스위치를 끈 상태로 `python proto_src/console4/build.py`로만), 기록 `docs/antigravity_log.md`.
- **수정 금지**: 스위치 값(`src/postlife/config.py`의 `SCREEN_INJURY_BASES`)과 `src/` 전부, 화면 자료(`proto_src/console4/*.json`, `tab3.js`의 자료 행), `tab6.js`, `tpl.html`, `tab*.css`, 점검 도구(`graph_check.py`, `proto_src/console4/shoot.py`, `terms_check.py`와 `ALLOWED_PHRASES`)와 그 기준값, `proto_src/console4/API.md`(Claude가 머지 때 필요하면 고칩니다), 가이드 그림(`docs/guide_assets/`)과 `site/guide/index.html`, `docs/실무활용_가이드.md`, `scripts/`, `tests/`, `data/`, `docs/`(기록 파일 제외), `site/`의 다른 파일. 켠 빌드, 고치기 전 빌드, 점검 스크립트, 측정 결과는 `out/`(git 제외)에 두고 커밋하지 않습니다.
- **요청 64와의 관계**: 요청 64(가이드 그림 다시 찍기)는 `docs/guide_assets/`와 `site/guide/index.html`만 바꾸고 이 문서와 파일이 겹치지 않습니다. 다만 이 요청이 머지되고 Claude가 스위치를 켜 상해보험 기준 종형을 공개하면 분석 화면의 기준 종형 메뉴와 상단 탭 머리글의 수치가 바뀌어 가이드 그림을 다시 찍어야 합니다. 그래서 요청 64는 그때 시작 조건과 수치를 고쳐 다시 넘길 예정이고, 지금은 시작하지 않습니다. 이 요청의 수정은 커밋되는 끈 빌드의 화면을 바꾸지 않으므로(끝내는 기준 1의 (b) 끈 빌드 `실패 0`) 가이드 그림을 따로 다시 찍을 필요가 없습니다.

## 5. 확인 방법

명령은 bash 기준입니다. PowerShell에서는 `export PYTHONPATH=src` 대신 `$env:PYTHONPATH='src'`, `mkdir -p <폴더>` 대신 `New-Item -ItemType Directory -Force <폴더>`, `rm -rf <폴더>` 대신 `Remove-Item -Recurse -Force <폴더>`(폴더가 없으면 생략), `cp -r <원본> <대상>` 대신 `Copy-Item -Recurse <원본> <대상>`을 씁니다.

### 5-1. 재조립과 빌드

```bash
export PYTHONPATH=src
python proto_src/console4/gen_cover.py --assemble   # tab4.src.js 를 고쳤으면 먼저 tab4.js 를 재조립한다
python proto_src/console4/build.py                  # 커밋되는 끈 빌드 site/proto/console4.html
```

- 고치기 전에 실행하면 `git status`에 변경이 없어야 합니다.
- `tab4.src.js`를 고치고 재조립을 빠뜨리면 빌드가 "tab4.js 가 cover.json 과 tab4.src.js 를 합친 것과 다르다"로 멈춥니다.
- 켠 빌드는 화면 자료를 만드는 스크립트(`scripts/export_app_data.py`)가 `proto_src/console4`의 손으로 쓴 코드(`tab3.js`의 자료 행 밖, `tab4.src.js`)를 읽어 만듭니다. 화면 코드를 고친 뒤에는 위 두 명령 다음에 5-3절의 켠 빌드 명령을 다시 실행합니다.

### 5-2. 스크립트 준비

- 부록 B의 전문을 `out/check66.py`로 저장합니다. Playwright(Chromium)만 쓰고, 외부 요청 없이 로컬 HTML을 `file://`로 엽니다. 저장소 루트에서 실행합니다.
- 항목의 내용은 스크립트 첫머리의 설명에 있습니다. 요약하면 (a)는 상해보험 기준 종형 넷마다 R2~R10 을 1920x1080에서 보고(`R5b`는 요약지 타사를 한 회사로 줄인 상태, `R7b`는 간편심사 조건만 바꾼 상태), (b)는 R1 로 건강보험 기준 종형 10개의 화면 글, 창, 요약 복사 글, 조건 변경 패널과 비교 타사 메뉴의 글을 고치기 전 빌드와 비교하고, (c)는 네 해상도(1920x1080, 1366x768, 1280x600, 터치 1280x680)에서 상해보험 기준 종형 화면의 가로 오버플로, 잘린 패널, 화면 글의 undefined, null, NaN 을 봅니다. 콘솔 오류와 외부 요청은 모든 단계에서 셉니다.
- 판별 문자열은 빌드에 내장된 자료(`App.S`, `const CV`)와 문구 표(`App.t`)에서 읽으므로, 자료 문장이 바뀌어도 스크립트를 고치지 않아도 됩니다.
- 항목마다 `… 실패 N` 한 행을 출력하고 실패가 있으면 그 아래에 상태를 적습니다(항목마다 10건까지, 나머지는 `... 외 N건`). 끝에 `항목별 실패:` 행, 결과 파일 경로 행(`-> …`, `--out`을 줄 때)이 나오고, 마지막 행이 `실패 N`입니다. 실패가 있으면 종료 코드 1입니다.

### 5-3. 실행 예

```bash
export PYTHONPATH=src
git show origin/main:proto_src/console4/API.md | grep -c "2026-12-15 화면 코드 변경 요구(지시서 66번)"                                                   # 1
git show origin/main:proto_src/console4/sales.json | grep -cF '"보종표시"'                                                                          # 1
git show origin/main:proto_src/console4/core.js | grep -cF "if (sc === 'life') return PEER_ORGS.filter(o => orgSector(o) === 'life');"           # 1
git show origin/main:proto_src/console4/tab5.js | grep -cF "const subNames = (SUB[cat] || []).map(k => subLabel(k)).filter(Boolean).join(', ');"  # 1

# 코드를 고치기 전에 고치기 전 빌드 두 개를 만든다
mkdir -p out/before_off
python proto_src/console4/build.py out/before_off/console4.html     # 고치기 전 끈 빌드(origin/main 의 site/proto/console4.html 과 같은 바이트)
rm -rf out/before_on && mkdir -p out/before_on && cp -r proto_src/console4 out/before_on/console4
python scripts/export_app_data.py --out out/before_on/console4 --injury-bases on
python proto_src/graph/build_data.py out/before_on/console4/graph.json --injury-bases on
python proto_src/console4/build.py out/before_on/console4.html --src out/before_on/console4   # 고치기 전 켠 빌드
python out/check66.py --html out/before_on/console4.html --out out/c66_before.json           # 고치기 전: 마지막 행 실패 242

# 2절을 고친 뒤
python proto_src/console4/gen_cover.py --assemble
python proto_src/console4/build.py                                  # 고친 끈 빌드(커밋한다)
rm -rf out/injury_on && mkdir -p out/injury_on && cp -r proto_src/console4 out/injury_on/console4
python scripts/export_app_data.py --out out/injury_on/console4 --injury-bases on
python proto_src/graph/build_data.py out/injury_on/console4/graph.json --injury-bases on
python proto_src/console4/build.py out/injury_on/console4.html --src out/injury_on/console4   # 고친 켠 빌드(커밋하지 않는다)
python out/check66.py --html out/injury_on/console4.html --before out/before_on/console4.html \
    --off site/proto/console4.html --off-before out/before_off/console4.html --out out/c66_after.json   # 마지막 행 실패 0
python proto_src/console4/terms_check.py --built

# 끝내는 기준 4
git diff origin/main --stat
git diff origin/main -- 'proto_src/console4/*.js' 'proto_src/console4/*.css' | grep -E '^\+' | grep -ciE 'font-size|fontSize|#[0-9a-f]{3,8}\b|rgba?\(|hsla?\('
git diff origin/main --stat -- proto_src/console4/tpl.html proto_src/console4/tab6.js proto_src/console4/API.md proto_src/console4/terms_check.py 'proto_src/console4/*.json' src scripts tests data

# 커밋한 뒤
python scripts/export_app_data.py && python proto_src/console4/gen_cover.py --assemble && python proto_src/console4/build.py && git status --short   # 변경 없음
```

- 고친 켠 빌드에 `--before`, `--off`, `--off-before`를 모두 준 `check66.py`는 Claude 쪽 서버에서 16분 21초 걸렸습니다. 작업 중의 빠른 확인에는 `--skip-b`(R1 비교 생략)나 `--skip-c`(네 해상도 생략)를 쓰고, 끝내는 기준 1의 측정은 옵션을 모두 준 실행으로 합니다.
- `check66.py --shots <폴더>`는 상해보험 기준 종형의 탭별 화면을 1920x1080과 1280x600의 PNG 와 화면 글(.txt)로 저장합니다(`out/` 아래에 두고 커밋하지 않습니다). 고친 화면을 눈으로 확인할 때 씁니다.
- 끈 상태 화면 자료를 다시 만드는 `scripts/export_app_data.py`(인자 없음)는 Claude 쪽 서버에서 약 47초 걸렸고(켠 빌드의 `--injury-bases on`은 약 27초), 커밋된 화면 자료와 같은 파일 7개(바이트 단위)를 만들었습니다.

### 5-4. 지금 값

Claude 쪽 서버에서 2026-12-15에 이 문서의 명령으로 측정했습니다. 화면 자료는 자료 시각 2026-12-15 11:36의 주간 마감 자료(자료 쪽 변경 반영)로 만든 것입니다. 아래 수치는 이 주간 마감 자료 기준이라 자료가 갱신되면 달라질 수 있고, 끝내는 기준은 고친 뒤 `실패 0`과 건강보험 기준 종형 화면이 고치기 전과 같음(R1)입니다. 빌드의 크기와 sha256 앞 16글자는 다음과 같습니다(주석을 바꾸면 값이 달라집니다).

| 빌드 | 크기(바이트) | sha256 앞 16글자 |
| --- | --- | --- |
| 고치기 전 끈 빌드(`origin/main`의 `site/proto/console4.html`과 같음) | 19,512,662 | `7c587e5b2860ef3d` |
| 고치기 전 켠 빌드 | 19,994,210 | `4fd3a84d88a2649a` |
| 참고 수정안 끈 빌드 | 19,520,606 | `6b4367012c488115` |
| 참고 수정안 켠 빌드 | 20,002,154 | `c6aa743f5481277a` |

참고 수정안 켠 빌드의 화면 자료(`sales.json`, `combo.json`, `gate.json`, `cover.json`, `d.json`, `graph.json`)는 고치기 전 켠 빌드와 JSON 내용이 같았습니다.

고치기 전 켠 빌드, `--before` 없이(결과 파일 경로 행은 뺐습니다):

```text
기준 종형 14개(상해보험 4, 건강보험 10)
(a) R2: 실패 8
     어깨동무보험 2504 3종(상해보장형): 인수기준 비교 탭에 보종안내.인수기준 없음
     어깨동무보험 2504 3종(상해보장형): 인수기준 비교 탭에 간편심사 유형 15개(3·0·5, 3·1·5, 3·2·5, 3·3·5)
     에버리치상해보험 2504 단일: 인수기준 비교 탭에 보종안내.인수기준 없음
     에버리치상해보험 2504 단일: 인수기준 비교 탭에 간편심사 유형 15개(3·0·5, 3·1·5, 3·2·5, 3·3·5)
     나르미안전보험 2504 1종(일반형): 인수기준 비교 탭에 보종안내.인수기준 없음
     나르미안전보험 2504 1종(일반형): 인수기준 비교 탭에 간편심사 유형 15개(3·0·5, 3·1·5, 3·2·5, 3·3·5)
     안전벨트보험 2504 단일: 인수기준 비교 탭에 보종안내.인수기준 없음
     안전벨트보험 2504 단일: 인수기준 비교 탭에 간편심사 유형 15개(3·0·5, 3·1·5, 3·2·5, 3·3·5)
(a) R3: 실패 20
     어깨동무보험 2504 3종(상해보장형): 고객군과 시장 탭에 보종안내.고객군현황 없음
     어깨동무보험 2504 3종(상해보장형): 고객군과 시장 탭에 고객군 지도 나이 열 4개
     어깨동무보험 2504 3종(상해보장형): 개정과 시장 창에 보종안내.개정내역 없음
     어깨동무보험 2504 3종(상해보장형): 개정과 시장 창에 건강보험 종형 이름 3개(2종(간편가입325), 3종(간편가입355), 4종(일반가입))
     어깨동무보험 2504 3종(상해보장형): 고객군과 시장 상세 표 보기에 지도 나이 열
     에버리치상해보험 2504 단일: 고객군과 시장 탭에 보종안내.고객군현황 없음
     에버리치상해보험 2504 단일: 고객군과 시장 탭에 고객군 지도 나이 열 4개
     에버리치상해보험 2504 단일: 개정과 시장 창에 보종안내.개정내역 없음
     에버리치상해보험 2504 단일: 개정과 시장 창에 건강보험 종형 이름 3개(2종(간편가입325), 3종(간편가입355), 4종(일반가입))
     에버리치상해보험 2504 단일: 고객군과 시장 상세 표 보기에 지도 나이 열
     ... 외 10건
(a) R4: 실패 56
     어깨동무보험 2504 3종(상해보장형): 전체 요약 고객군과 시장 열에 숫자 "35 /48 개정 0"
     어깨동무보험 2504 3종(상해보장형): 전체 요약 고객군과 시장 열에 보종표시.해당없음 없음
     어깨동무보험 2504 3종(상해보장형): 전체 요약 인수기준 비교 열에 숫자 "0"
     어깨동무보험 2504 3종(상해보장형): 전체 요약 인수기준 비교 열에 보종표시.해당없음 없음
     어깨동무보험 2504 3종(상해보장형): 고객군과 시장 탭에서 탭 바 고객군과 시장에 숫자 "35 /48   개정 0"
     어깨동무보험 2504 3종(상해보장형): 탭 바 고객군과 시장에 보종표시.해당없음 없음
     어깨동무보험 2504 3종(상해보장형): 고객군과 시장 탭에서 탭 바 인수기준 비교에 숫자 "0"
     어깨동무보험 2504 3종(상해보장형): 탭 바 인수기준 비교에 보종표시.해당없음 없음
     어깨동무보험 2504 3종(상해보장형): 고객군과 시장 탭 오른쪽 위 큰 링에 숫자 "35
/48"
     어깨동무보험 2504 3종(상해보장형): 인수기준 비교 탭에서 탭 바 고객군과 시장에 숫자 "35 /48   개정 0"
     ... 외 46건
(a) R5: 실패 72
     어깨동무보험 2504 3종(상해보장형) all 요약지: 인수기준 비교 절 머리
     어깨동무보험 2504 3종(상해보장형) all 요약지: "이 고객군의 우체국 대표 종형은"
     어깨동무보험 2504 3종(상해보장형) all 요약지: "곳. 같은 간편심사 유형의 타사를 먼저 담았"
     어깨동무보험 2504 3종(상해보장형) all 요약지 복사: 인수기준 비교 절 머리
     어깨동무보험 2504 3종(상해보장형) all 요약지 복사: "이 고객군의 우체국 대표 종형은"
     어깨동무보험 2504 3종(상해보장형) all 요약지 복사: "곳. 같은 간편심사 유형의 타사를 먼저 담았"
     어깨동무보험 2504 3종(상해보장형) life 요약지: 인수기준 비교 절 머리
     어깨동무보험 2504 3종(상해보장형) life 요약지: "이 고객군의 우체국 대표 종형은"
     어깨동무보험 2504 3종(상해보장형) life 요약지: "곳. 같은 간편심사 유형의 타사를 먼저 담았"
     어깨동무보험 2504 3종(상해보장형) life 요약지 복사: 인수기준 비교 절 머리
     ... 외 62건
(a) R5b: 실패 8
     어깨동무보험 2504 3종(상해보장형): 보종표시.요약지타사안내 글 없음(기대 "요약지에 포함한 타사: 현대해상(비교 타사 3개사 가운데 1개사. 상해보")
     어깨동무보험 2504 3종(상해보장형): insTalkPeerPickTpl 글이 나옴
     에버리치상해보험 2504 단일: 보종표시.요약지타사안내 글 없음(기대 "요약지에 포함한 타사: 현대해상(비교 타사 3개사 가운데 1개사. 상해보")
     에버리치상해보험 2504 단일: insTalkPeerPickTpl 글이 나옴
     나르미안전보험 2504 1종(일반형): 보종표시.요약지타사안내 글 없음(기대 "요약지에 포함한 타사: 현대해상(비교 타사 3개사 가운데 1개사. 상해보")
     나르미안전보험 2504 1종(일반형): insTalkPeerPickTpl 글이 나옴
     안전벨트보험 2504 단일: 보종표시.요약지타사안내 글 없음(기대 "요약지에 포함한 타사: 현대해상(비교 타사 3개사 가운데 1개사. 상해보")
     안전벨트보험 2504 단일: insTalkPeerPickTpl 글이 나옴
(a) R6: 실패 4
     어깨동무보험 2504 3종(상해보장형): 영업 인사이트 탭에 건강보험 인수기준 차이 설명 "우체국만 가입 가능, 우체국만 가입 제한, 고지 범위 상이"
     에버리치상해보험 2504 단일: 영업 인사이트 탭에 건강보험 인수기준 차이 설명 "우체국만 가입 가능, 우체국만 가입 제한, 고지 범위 상이"
     나르미안전보험 2504 1종(일반형): 영업 인사이트 탭에 건강보험 인수기준 차이 설명 "우체국만 가입 가능, 우체국만 가입 제한, 고지 범위 상이"
     안전벨트보험 2504 단일: 영업 인사이트 탭에 건강보험 인수기준 차이 설명 "우체국만 가입 가능, 우체국만 가입 제한, 고지 범위 상이"
(a) R7: 실패 40
     어깨동무보험 2504 3종(상해보장형): 조건 변경 패널의 선택 목록(최종 입원 수술 시점)이 활성
     어깨동무보험 2504 3종(상해보장형): 조건 변경 패널의 갱신 유형 선택이 활성
     어깨동무보험 2504 3종(상해보장형): 조건 변경 패널에 보종표시.조건안내 없음
     어깨동무보험 2504 3종(상해보장형): 상단 조건 요약에 "입원·수술 이력 없음"
     어깨동무보험 2504 3종(상해보장형): 전체 요약 요약 복사 글에 "입원·수술 이력 없음"
     어깨동무보험 2504 3종(상해보장형): 고객군과 시장 요약 복사 글에 "입원·수술 이력 없음"
     어깨동무보험 2504 3종(상해보장형): 인수기준 비교 요약 복사 글에 "입원·수술 이력 없음"
     어깨동무보험 2504 3종(상해보장형): 담보 비교 요약 복사 글에 "입원·수술 이력 없음"
     어깨동무보험 2504 3종(상해보장형): 영업 인사이트 요약 복사 글에 "입원·수술 이력 없음"
     어깨동무보험 2504 3종(상해보장형): 관계 그래프 요약 복사 글에 "입원·수술 이력 없음"
     ... 외 30건
(a) R7b: 실패 4
     어깨동무보험 2504 3종(상해보장형): 간편심사 조건만 바꿨는데 글이 달라진 화면 ['brief', 'market', 'gate', 'cover', 'insight', 'graph']
     에버리치상해보험 2504 단일: 간편심사 조건만 바꿨는데 글이 달라진 화면 ['brief', 'market', 'gate', 'cover', 'insight', 'graph']
     나르미안전보험 2504 1종(일반형): 간편심사 조건만 바꿨는데 글이 달라진 화면 ['brief', 'market', 'gate', 'cover', 'insight', 'graph']
     안전벨트보험 2504 단일: 간편심사 조건만 바꿨는데 글이 달라진 화면 ['brief', 'market', 'gate', 'cover', 'insight', 'graph']
(a) R8: 실패 8
     어깨동무보험 2504 3종(상해보장형): 비교 타사 메뉴에 비교 상대가 없는 회사 ['한화생명', 'KB라이프', '삼성화재', '삼성생명']
     어깨동무보험 2504 3종(상해보장형): 상단 조건 요약의 회사 수 3, 비교 타사 메뉴의 회사 수 7
     에버리치상해보험 2504 단일: 비교 타사 메뉴에 비교 상대가 없는 회사 ['한화생명', 'KB라이프', '삼성화재', '삼성생명']
     에버리치상해보험 2504 단일: 상단 조건 요약의 회사 수 3, 비교 타사 메뉴의 회사 수 7
     나르미안전보험 2504 1종(일반형): 비교 타사 메뉴에 비교 상대가 없는 회사 ['한화생명', 'KB라이프', '삼성화재', '삼성생명']
     나르미안전보험 2504 1종(일반형): 상단 조건 요약의 회사 수 3, 비교 타사 메뉴의 회사 수 7
     안전벨트보험 2504 단일: 비교 타사 메뉴에 비교 상대가 없는 회사 ['한화생명', 'KB라이프', '삼성화재', '삼성생명']
     안전벨트보험 2504 단일: 상단 조건 요약의 회사 수 3, 비교 타사 메뉴의 회사 수 7
(a) R9: 실패 2
     에버리치상해보험 2504 단일: 기준 종형 선택에 "단일"가 따로 나옴("에버리치상해보험 2504 단일")
     안전벨트보험 2504 단일: 기준 종형 선택에 "단일"가 따로 나옴("안전벨트보험 2504 단일")
(a) R10: 실패 0
     정보 R6 어깨동무보험 2504 3종(상해보장형): 보종표시.인수기준차이설명 안 보임
     정보 R10 어깨동무보험 2504 3종(상해보장형): 매핑 후보 없는 대기 급부가 해당될 수 있는 담보 행 0개
     정보 R6 에버리치상해보험 2504 단일: 보종표시.인수기준차이설명 안 보임
     정보 R10 에버리치상해보험 2504 단일: 매핑 후보 없는 대기 급부가 해당될 수 있는 담보 행 0개
     정보 R6 나르미안전보험 2504 1종(일반형): 보종표시.인수기준차이설명 안 보임
     정보 R10 나르미안전보험 2504 1종(일반형): 매핑 후보 없는 대기 급부가 해당될 수 있는 담보 행 0개
     정보 R6 안전벨트보험 2504 단일: 보종표시.인수기준차이설명 안 보임
     정보 R10 안전벨트보험 2504 단일: 매핑 후보 없는 대기 급부가 해당될 수 있는 담보 행 0개
(b) R1: --before 나 --off/--off-before 가 없어 건너뜀
(c) 네 해상도 상해보험 기준 종형 화면(144개 상태): 실패 0
콘솔 오류 20, 외부 요청 0: 실패 20
     a 1920x1080 pageerror Cannot read properties of undefined (reading 'state')
     a 1920x1080 pageerror Cannot read properties of undefined (reading 'state')
     a 1920x1080 pageerror Cannot read properties of undefined (reading 'state')
     a 1920x1080 pageerror Cannot read properties of undefined (reading 'state')
     c 1920x1080 pageerror Cannot read properties of undefined (reading 'state')
     c 1920x1080 pageerror Cannot read properties of undefined (reading 'state')
     c 1920x1080 pageerror Cannot read properties of undefined (reading 'state')
     c 1920x1080 pageerror Cannot read properties of undefined (reading 'state')
항목별 실패: a-R2 8, a-R3 20, a-R4 56, a-R5 72, a-R5b 8, a-R6 4, a-R7 40, a-R7b 4, a-R8 8, a-R9 2, a-R10 0, b 0, c 0, console 20
실패 242
```

- 콘솔 오류 20건은 고치기 전 코드에서 상해보험 기준 종형의 인수기준 비교 상세 표 보기를 열 때 나는 페이지 오류("Cannot read properties of undefined (reading 'state')")입니다((a)에서 4건, (c)의 네 해상도에서 4건씩. 출력에는 앞의 8건만 나옵니다). 참고 수정안에서는 0건입니다.

참고 수정안 켠 빌드, `--before out/before_on/console4.html --off site/proto/console4.html --off-before out/before_off/console4.html`(결과 파일 경로 행과 실행 시간 행은 뺐습니다. 종료 코드 0):

```text
기준 종형 14개(상해보험 4, 건강보험 10)
(a) R2: 실패 0
(a) R3: 실패 0
(a) R4: 실패 0
(a) R5: 실패 0
(a) R5b: 실패 0
(a) R6: 실패 0
(a) R7: 실패 0
(a) R7b: 실패 0
(a) R8: 실패 0
(a) R9: 실패 0
(a) R10: 실패 0
     정보 R6 어깨동무보험 2504 3종(상해보장형): 보종표시.인수기준차이설명 보임
     정보 R10 어깨동무보험 2504 3종(상해보장형): 매핑 후보 없는 대기 급부가 해당될 수 있는 담보 행 0개
     정보 R6 에버리치상해보험 2504 단일: 보종표시.인수기준차이설명 보임
     정보 R10 에버리치상해보험 2504 단일: 매핑 후보 없는 대기 급부가 해당될 수 있는 담보 행 0개
     정보 R6 나르미안전보험 2504 1종(일반형): 보종표시.인수기준차이설명 보임
     정보 R10 나르미안전보험 2504 1종(일반형): 매핑 후보 없는 대기 급부가 해당될 수 있는 담보 행 0개
     정보 R6 안전벨트보험 2504 단일: 보종표시.인수기준차이설명 보임
     정보 R10 안전벨트보험 2504 단일: 매핑 후보 없는 대기 급부가 해당될 수 있는 담보 행 0개
(b) R1 켠 빌드: 건강보험 기준 종형 10개, 상태 80개, 도구 결과 180개 비교: 실패 0
(b) R1 끈 빌드: 건강보험 기준 종형 10개, 상태 80개, 도구 결과 180개 비교: 실패 0
(c) 네 해상도 상해보험 기준 종형 화면(144개 상태): 실패 0
콘솔 오류 0, 외부 요청 0: 실패 0
항목별 실패: a-R2 0, a-R3 0, a-R4 0, a-R5 0, a-R5b 0, a-R6 0, a-R7 0, a-R7b 0, a-R8 0, a-R9 0, a-R10 0, b 0, c 0, console 0
실패 0
```

- 용어 검사(`terms_check.py --built`), 참고 수정안 끈 빌드: `원본 검사: console4 0건, graph 0건, 빌드 HTML 0건`.
- 관련 테스트 파일(`tests/test_console4_build.py`), 참고 수정안을 적용한 작업 폴더: `19 passed`.
- 커밋한 뒤의 확인과 같은 재생성(`export_app_data.py`, 재조립, 재빌드), 참고 수정안을 적용한 작업 폴더: 화면 자료 파일은 바뀌지 않았고 `git status`에는 참고 수정안의 화면 소스와 재조립한 `tab4.js`, 빌드 산출물만 있었습니다. 재빌드한 끈 빌드는 위 표의 참고 수정안 끈 빌드와 같은 sha256였습니다.
- 분석 화면 `proto_src/console4/shoot.py`(끈 빌드, 2026-12-14 18:15 자료에서 측정. 2026-12-15 11:36 자료에서는 측정하지 않았습니다): 오류와 외부 요청 없음. 측정 93행이 고치기 전 끈 빌드에서 실행한 결과와 글자까지 같았습니다(한도초과 경고 13건은 고치기 전 빌드에도 같게 있습니다).
- 참고 수정안 캡처(1920x1080, 1280x600, 2026-12-14 18:15 자료)를 일부 눈으로 확인했고 잘림과 겹침은 보지 못했습니다. 380px, 1180px 같은 좁은 화면과 다크 모드의 상해보험 기준 종형 화면은 측정하지 않았습니다(Claude 검수에서 확인합니다).

### 5-5. 확인 명령

1. `python proto_src/console4/gen_cover.py --assemble`, `python proto_src/console4/build.py`. 고친 내용을 커밋한 뒤 `python scripts/export_app_data.py`와 함께 다시 실행해도 `git status`에 변경이 없어야 합니다.
2. 5-3절의 `check66.py` 두 번: 2-4절의 끝내는 기준 1.
3. `python proto_src/console4/terms_check.py --built`: 끝내는 기준 2.
4. 5-3절의 `git diff`: 끝내는 기준 4.
5. `python -m pytest -q` 전체, 분석 화면 `proto_src/console4/shoot.py` 9개 해상도 점검, `graph_check.py`, 가이드 그림 캡처는 생략합니다(Claude가 검수에서 실행합니다. 가이드 그림은 4절의 이유로 지금 다시 찍지 않습니다).

## 6. 기록과 PR 글

- `docs/antigravity_log.md` 맨 아래에 "2026-12-XX 요청 66: 상해보험 기준 종형 화면 표시" 절을 추가합니다. 이전 절은 지우지 않습니다. 짧게 적습니다.
  - 고친 방법, 고친 파일, 부록 A의 참고 수정안과 다르게 한 것과 이유.
  - `check66.py` 두 번의 `항목별 실패:` 행과 마지막 행.
  - 용어 검사 결과, 끝내는 기준 4의 명령 출력, 커밋한 뒤 재생성과 재빌드의 `git status`.
- PR 글에는 위 요약과 3절의 "알림에 대한 의견"을 적습니다. 커밋되는 끈 빌드의 화면은 바뀌지 않으므로 캡처는 넣지 않아도 됩니다(넣으려면 `--shots`의 PNG 몇 장을 PR 글에 첨부하고 커밋하지 않습니다).

## 부록 A. 참고 수정안 diff

화면 소스가 이 문서를 쓸 때의 `origin/main`(자료 쪽 변경을 반영한 상태)과 같은 상태에서 `git apply --check`로 적용되는 것을 확인했습니다. 저장소 루트에서 `git apply`로 적용할 수 있습니다. 적용한 뒤 `python proto_src/console4/gen_cover.py --assemble`과 `python proto_src/console4/build.py`, 5-3절의 켠 빌드 명령을 실행하면 5-4절의 "참고 수정안" 값이 나옵니다(화면 자료가 같을 때). 줄바꿈(CRLF, LF) 차이로 `git apply`가 실패하면 2-2절대로 손으로 고칩니다. 재조립 결과 `tab4.js`와 빌드 산출물은 넣지 않았습니다.

```diff
diff --git a/proto_src/console4/core.js b/proto_src/console4/core.js
index b7ad157..919e28c 100644
--- a/proto_src/console4/core.js
+++ b/proto_src/console4/core.js
@@ -1425,15 +1425,28 @@
   let scopeOpen = false;
   let lastRenderedTab = 'brief';
 
+  // ---------- 보종 기준 종형(상해보험 등) ----------
+  // 판별은 자료의 S.기준별[ID].보종안내(상해보험 기준 종형에만 있다)로 한다. 없으면 null 이고 화면은 기존 경로 그대로다(API.md "상해보험 기준 종형과 보종")
+  const lineNoteOf = (baseId = st.base) => { const b = S['기준별'][baseId]; return (b && b['보종안내']) || null; };
+  const lineDispOf = (baseId = st.base) => { const n = lineNoteOf(baseId); return n ? ((S['보종표시'] || {})[n['보종']] || {}) : null; };
+  // 비교 타사 후보: 보종 기준 종형이면 그 기준 종형의 비교 상대(맞붙는종형)가 있는 회사만, 아니면 화면의 타사 전체
+  function peerPool(s = st) {
+    const b = S['기준별'][s.base];
+    if (!b || !b['보종안내']) return PEER_ORGS;
+    const have = new Set((b['맞붙는종형'] || []).map(v => (vinfo(v) || {})['기관코드']).filter(Boolean));
+    return PEER_ORGS.filter(o => have.has(o));
+  }
+
   function activePeerOrgs(s = st) {
     const sc = s.peerScope || 'all';
-    if (sc === 'life') return PEER_ORGS.filter(o => orgSector(o) === 'life');
-    if (sc === 'nonlife') return PEER_ORGS.filter(o => orgSector(o) === 'nonlife');
+    const pool = peerPool(s);
+    if (sc === 'life') return pool.filter(o => orgSector(o) === 'life');
+    if (sc === 'nonlife') return pool.filter(o => orgSector(o) === 'nonlife');
     if (sc === 'custom') {
       const picked = new Set(Array.isArray(s.peerPick) ? s.peerPick : []);
-      return PEER_ORGS.filter(o => picked.has(o));
+      return pool.filter(o => picked.has(o));
     }
-    return PEER_ORGS.slice();
+    return pool.slice();
   }
   function activeOrgs(s = st) { return ['EPOST'].concat(activePeerOrgs(s)); }
   function summaryPeerOrgs(s = st) {
@@ -1669,7 +1682,8 @@
     const lo = seg.length ? seg[0].lo : null, hi = seg.length ? seg[seg.length - 1].hi : null;
     return { table: t, hit: hit || null, lo, hi };
   }
-  const isRefCond = () => st.age === REF['나이'] && st.sex === REF['성별'] && st.since === REF['이력'] && !st.surg;
+  // 보종 기준 종형은 간편심사 이력 조건을 적용하지 않으므로 나이와 성별만으로 기본 조건 여부를 본다
+  const isRefCond = () => st.age === REF['나이'] && st.sex === REF['성별'] && (lineNoteOf() ? true : (st.since === REF['이력'] && !st.surg));
 
   function ctx(changed) {
     const base = S['기준별'][st.base];
@@ -1695,6 +1709,7 @@
       gateFlowRows: (m, cell) => gateFlowRows(m, cell, st),
       coverStageStacks: bid => coverStageStacks(bid || st.base, st),
       seg: cellOf(), limit: limitOf(), ref: REF, isRef: isRefCond(),
+      line: lineNoteOf(), lineDisp: lineDispOf(),
       ui: UI, txt: TXT, t: cp,
     };
   }
@@ -2083,6 +2098,7 @@
     el.innerHTML = `<button type="button" class="p" aria-label="${esc(o.label + cp('chevPrevSuffix'))}">${IC.chevL}</button><span class="v" aria-live="polite"></span><button type="button" class="n" aria-label="${esc(o.label + cp('chevNextSuffix'))}">${IC.chevR}</button>`;
     const opts = o.options;
     let idx = Math.max(0, opts.findIndex(x => x.v === o.value));
+    let dis = false;
     const vEl = $('.v', el), pB = $('.p', el), nB = $('.n', el);
     function sync() {
       const cur = opts[idx];
@@ -2090,9 +2106,11 @@
       if (cur.s) { vEl.classList.add('two'); vEl.innerHTML = `<span class="vs">${esc(cur.s)}</span><span class="vt">${esc(cur.t)}</span>`; }
       else { vEl.classList.remove('two'); vEl.textContent = cur.t; }
       vEl.title = cur.title || '';
-      if (!o.wrap) { pB.disabled = idx <= 0; nB.disabled = idx >= opts.length - 1; }
+      if (dis) { pB.disabled = true; nB.disabled = true; }
+      else if (!o.wrap) { pB.disabled = idx <= 0; nB.disabled = idx >= opts.length - 1; }
     }
     function step(d) {
+      if (dis) return;
       const next = o.wrap ? (idx + d + opts.length) % opts.length : Math.max(0, Math.min(opts.length - 1, idx + d));
       if (next === idx) return;
       idx = next; sync(); o.onChange(opts[idx].v);
@@ -2107,6 +2125,17 @@
       if (e.key === 'ArrowRight' || e.key === 'ArrowUp') { e.preventDefault(); step(1); }
     });
     el.set = val => { const i = opts.findIndex(x => x.v === val); if (i >= 0) { idx = i; sync(); } };
+    // 값은 그대로 두고 바꾸지 못하게 한다(보종 기준 종형에서 적용하지 않는 조건). 다시 풀면 같은 값이 적용된다
+    el.setDisabled = on => {
+      const next = !!on;
+      if (next === dis) return;
+      dis = next;
+      el.classList.toggle('is-dis', dis);
+      el.setAttribute('aria-disabled', String(dis));
+      el.tabIndex = dis ? -1 : 0;
+      if (!dis && o.wrap) { pB.disabled = false; nB.disabled = false; }
+      sync();
+    };
     sync();
     return el;
   }
@@ -2175,9 +2204,11 @@
       : [];
     const shownOrgs = st.peerScope === 'all' ? rawOrgs : rawOrgs.filter(o => pSet.has(o));
     const peers = peerNamesShort(shownOrgs.map(orgShort));
-    return `${st.age}${cp('condAgeUnit')} ${sexText(st.sex)}, ${hist} / ${cp('condBasePrefix')} ${vkind(st.base)} / ${cp('condPeerPrefix')} ${peers}`;
+    const who = lineNoteOf() ? `${st.age}${cp('condAgeUnit')} ${sexText(st.sex)}` : `${st.age}${cp('condAgeUnit')} ${sexText(st.sex)}, ${hist}`;
+    return `${who} / ${cp('condBasePrefix')} ${vkind(st.base)} / ${cp('condPeerPrefix')} ${peers}`;
   }
   function condSegOnly() {
+    if (lineNoteOf()) return `${st.age}${cp('condAgeUnit')} ${sexText(st.sex)}`;
     const hist = st.since == null ? cp('condNoHist') : `${st.surg ? cp('condSurgOnly') : cp('condHospOrSurg')} ${sinceText(st.since)}`;
     return `${st.age}${cp('condAgeUnit')} ${sexText(st.sex)}, ${hist}`;
   }
@@ -2497,7 +2528,7 @@
       </div>`;
     C.age = stepper({ label: cp('condAge'), value: st.age, min: 1, max: 100, unit: cp('condAgeUnit'), onChange: (v, keepCond) => set({ age: v }, { keepCond }) });
     C.sex = chevSel({ label: cp('condSex'), options: [{ v: 'M', t: cp('condMale') }, { v: 'F', t: cp('condFemale') }], value: st.sex, w: '56px', onChange: v => set({ sex: v }) });
-    C.base = chevSel({ label: cp('condBase'), options: BASES.map(b => ({ v: b['종형ID'], t: b['이름'], s: b['상품약칭'] || '', title: (vinfo(b['종형ID']) ? vinfo(b['종형ID'])['전체이름'] : (b['표시이름'] || '')) + (b['전용표시'] ? ` (${b['전용표시']})` : '') })), value: st.base, w: '150px', onChange: v => set({ base: v }) });
+    C.base = chevSel({ label: cp('condBase'), options: BASES.map(b => ({ v: b['종형ID'], t: b['요약이름'] || b['이름'], s: (b['요약이름'] && b['요약이름'] === b['상품약칭']) ? '' : (b['상품약칭'] || ''), title: (vinfo(b['종형ID']) ? vinfo(b['종형ID'])['전체이름'] : (b['표시이름'] || '')) + (b['전용표시'] ? ` (${b['전용표시']})` : '') })), value: st.base, w: '150px', onChange: v => set({ base: v }) });
     C.ren = chevSel({ label: cp('condRenewal'), options: [{ v: null, t: cp('condRenAll') }, { v: '갱신', t: cp('condRenRenew') }, { v: '비갱신', t: cp('condRenNon') }], value: st.renewal, w: '64px', onChange: v => set({ renewal: v }) });
     $('[data-slot="age"]', el).replaceWith(C.age);
     $('[data-slot="sex"]', el).replaceWith(C.sex);
@@ -2518,6 +2549,7 @@
     const sel = $('#c-since'); sel.value = String(SINCE_OPTS.findIndex(o => o.v === st.since));
     const sw = $('#c-surg'); sw.setAttribute('aria-checked', String(!!st.surg)); sw.disabled = st.since == null;
     sw.title = st.since == null ? cp('condSurgDisHint') : cp('condSurgHint');
+    syncCondLine(sel, sw);
     const base = S['기준별'][st.base];
     const pSet = new Set(activePeerOrgs());
     const peerVids = base ? (st.peerScope === 'all' ? base['맞붙는종형'] : base['맞붙는종형'].filter(v => pSet.has((vinfo(v) || {})['기관코드']))) : [];
@@ -2529,6 +2561,25 @@
     if (cs) cs.textContent = condSummary();
   }
 
+  // 보종 기준 종형: 화면 값에 영향이 없는 간편심사 이력 조건과 갱신 유형을 비활성으로 하고 자료의 안내 문장을 보인다(값은 지우지 않는다)
+  function syncCondLine(sel, sw) {
+    const ld = lineDispOf();
+    const on = !!ld;
+    if (on || sel.disabled) sel.disabled = on;
+    if (on) { sw.disabled = true; sw.title = ld['조건안내'] || ''; }
+    if (C.ren && C.ren.setDisabled) C.ren.setDisabled(on);
+    const grp = $('#cond .cg[data-g="seg"]');
+    let note = $('#c-line-note');
+    if (!on) { if (note) note.remove(); return; }
+    if (!note && grp) {
+      note = document.createElement('div');
+      note.className = 'cf cf-line';
+      note.id = 'c-line-note';
+      grp.appendChild(note);
+    }
+    if (note) note.innerHTML = `<span class="hint">${esc(ld['조건안내'] || '')}</span>`;
+  }
+
   const STATE_IC = { '열림': IC.open, '일부 나이만 열림': IC.open, '닫힘': IC.lock, '심사로 확인': IC.check, '나이 자료 없음': IC.hatch, '질문 자료 없음': IC.hatch };
   function renderScope() {
     const el = $('#scope');
@@ -2558,8 +2609,12 @@
       <span class="it">${esc(cp('scopePairTpl', { total: fmt(pairTot), wait: fmt(pairWait) }))}</span> ${pairScoped ? '' : fullScopeTag()}
       ${scope('base')}</div>`;
     const g = cellOf();
+    const ld = lineDispOf();
     let line2;
-    if (!g.cell) {
+    if (ld) {
+      // 보종 기준 종형: 간편심사 고객군 지도의 칸을 보이지 않고 해당 없음 안내(자료)를 보인다
+      line2 = `<div class="scope-l"><span class="k">${esc(cp('scopeNowSeg'))}</span><span class="it">${esc(condSegOnly())}</span><span class="why">${esc(ld['해당없음설명'] || '')}</span></div>`;
+    } else if (!g.cell) {
       line2 = `<div class="scope-l"><span class="k">${esc(cp('scopeNowSeg'))}</span><span class="it">${esc(condSegOnly())}</span><span class="why">${esc(g.reason)}</span></div>`;
     } else {
       const c = g.cell;
@@ -2581,7 +2636,7 @@
         <span class="it" style="display:inline-flex;align-items:center;gap:6px">${swatch(c['라벨'])}<b style="font-weight:600">${esc(label(c['라벨']))}</b>${ns.length ? `<span style="color:var(--ink-1)">(${esc(ns.join(', '))})</span>` : ''}</span>
         ${states}${repT}${why.concat(g.sexNote ? [g.sexNote] : []).map(w => `<span class="why">${esc(w)}</span>`).join('')}${act}</div>`;
     }
-    if (!g.cell && g.sexNote) line2 += `<div class="scope-l"><span class="k">${esc(cp('scopeNoData'))}</span><span class="why">${esc(g.sexNote)}</span></div>`;
+    if (!ld && !g.cell && g.sexNote) line2 += `<div class="scope-l"><span class="k">${esc(cp('scopeNoData'))}</span><span class="why">${esc(g.sexNote)}</span></div>`;
     if (!el._closingBand) el.hidden = !scopeOpen;
     el.innerHTML = fadeBand(line1 + line2);
   }
@@ -2648,7 +2703,7 @@
       });
     }
 
-    return {
+    const out = {
       market: {
         id: 'market', name: TAB_NAME.market,
         val: gaOpen, denom: gaTotal, revCnt,
@@ -2691,6 +2746,22 @@
         fullBadge: false,
       },
     };
+    // 보종 기준 종형: 고객군과 시장, 인수기준 비교의 수치는 건강보험 간편심사 지도에서 센 값이라 보이지 않고 해당 없음(자료)을 보인다
+    const ln = curC.line || null;
+    const ld = curC.lineDisp || null;
+    if (ln && ld) {
+      const revN = ln['개정짝수'] || 0;
+      ['market', 'gate'].forEach(id => {
+        const m = out[id];
+        m.na = true;
+        m.naText = ld['해당없음'] || '';
+        m.naTip = ld['해당없음설명'] || '';
+        m.val = null; m.denom = null; m.numHTML = ''; m.segs = []; m.fullBadge = false;
+        m.subText = id === 'market' && revN > 0 ? `${m.naText}, ${cp('homeRevBadgeTpl', { n: fmt(revN) })}` : m.naText;
+        if (id === 'market') m.revCnt = revN;
+      });
+    }
+    return out;
   }
 
   function graphGlyphSVG() {
@@ -2963,7 +3034,7 @@
       const on = st.tab === id;
       const badge = m.fullBadge ? ` <span class="tag" title="${esc(cp('fullScopeHint'))}">${esc(cp('fullScopeBadge'))}</span>` : '';
       const sub = m.subText ? `<span class="rt-sub">${esc(m.subText)}</span>` : '';
-      return `<button class="rtab" type="button" role="tab" id="tab-${id}" data-rtab="${id}" aria-selected="${on}" tabindex="${on ? 0 : -1}">
+      return `<button class="rtab" type="button" role="tab" id="tab-${id}" data-rtab="${id}" aria-selected="${on}" tabindex="${on ? 0 : -1}"${m.naTip ? ` title="${esc(m.naTip)}"` : ''}>
         <span class="rt-ring">${rtabRingSVG(m, false)}${m.numHTML ? `<span class="rt-num num">${m.numHTML}</span>` : ''}</span>
         <span class="rt-txt"><span class="rt-name"><span>${esc(m.name)}</span>${badge}</span>${sub}</span>
       </button>`;
@@ -5144,8 +5215,8 @@
     ];
     const picked = new Set(st.peerPick || []);
     const groups = [
-      { k: 'life', t: cp('peerLifeGroup'), list: PEER_ORGS.filter(o => orgSector(o) === 'life') },
-      { k: 'nonlife', t: cp('peerNonLifeGroup'), list: PEER_ORGS.filter(o => orgSector(o) === 'nonlife') },
+      { k: 'life', t: cp('peerLifeGroup'), list: peerPool().filter(o => orgSector(o) === 'life') },
+      { k: 'nonlife', t: cp('peerNonLifeGroup'), list: peerPool().filter(o => orgSector(o) === 'nonlife') },
     ].filter(g => g.list.length > 0);
     return `<div class="help-h"><span>${esc(cp('peerTitle'))}</span><button type="button" class="help-x" data-help-close="1" aria-label="${esc(cp('legendCloseAria'))}"><svg width="11" height="11" viewBox="0 0 14 14" aria-hidden="true"><path d="M1 1l12 12M13 1L1 13" stroke="currentColor" stroke-width="1.8"/></svg></button></div>
       <div class="peer-modes" role="radiogroup" aria-label="${esc(cp('peerTitle'))}">
@@ -6357,7 +6428,7 @@
     ui: UI, txt: TXT, mode, motionOn, motionRich, motionScale,
     cellOf, cellCounts, gateFlowRows, coverStageStacks, scopedPairs, firstSentence,
     segPatch, segPatchText, samePatch, activePeerOrgs, activeOrgs, summaryPeerOrgs, summaryPeerIds, orgSector, inScope, filterScopeCodes, ringTabMetrics,
-    limitOf, mapOf, condSummary, condSegOnly, scopeLine, asofText,
+    limitOf, mapOf, condSummary, condSegOnly, scopeLine, asofText, lineNoteOf, lineDispOf, peerPool,
     copyText, copyRows, copyTable, print, toast, fitSel,
     boot,
   };
diff --git a/proto_src/console4/style.css b/proto_src/console4/style.css
index ec8ae22..4d7beea 100644
--- a/proto_src/console4/style.css
+++ b/proto_src/console4/style.css
@@ -310,6 +310,8 @@ button{cursor:pointer}
 .cf > .lb{display:inline-flex;align-items:center;gap:4px;font:600 13px/1.2 var(--f-ko);color:var(--ink-1);white-space:nowrap}
 .cf .ro{display:flex;align-items:center;min-height:40px;font:400 14px/1.4 var(--f-body);color:var(--ink-0);white-space:nowrap}
 .cf .hint{font:400 13px/1.2 var(--f-body);color:var(--ink-2);white-space:nowrap}
+.cf-line{flex:1 1 100%}
+.cf-line .hint{white-space:normal;line-height:1.45;word-break:keep-all}
 @media (max-width:999px), (max-aspect-ratio:9999/10000){
   .cond-body{flex-direction:column}
   .cg{padding:10px 14px;gap:8px 14px}
@@ -330,11 +332,13 @@ button{cursor:pointer}
   color:var(--ink-0);font-variant-numeric:tabular-nums;padding:0}
 .chev-sel input:focus{outline:none}
 .chev-sel:focus-within{box-shadow:inset 0 -3px 0 var(--red)}
+.chev-sel.is-dis .v{color:var(--ink-3)}
 .sel{height:38px;min-width:170px;padding:0 34px 0 12px;border:1px solid var(--line-2);border-radius:0;background:var(--white);
   font:600 14px/1 var(--f-body);color:var(--ink-0);-webkit-appearance:none;appearance:none;
   background-image:linear-gradient(45deg,transparent 50%,currentColor 50%),linear-gradient(135deg,currentColor 50%,transparent 50%);
   background-position:calc(100% - 18px) 16px,calc(100% - 13px) 16px;background-size:5px 5px;background-repeat:no-repeat}
 .sel:focus{outline:none;box-shadow:inset 0 -3px 0 var(--red)}
+.sel:disabled{color:var(--ink-3);cursor:default}
 :root[data-theme="dark"] .sel option{background:#1A2128;color:#E8EAEB}
 .sw{display:inline-flex;align-items:center;gap:10px;min-height:38px;border:0;background:transparent;padding:0;
   font:600 13px/1.2 var(--f-ko);color:var(--ink-1)}
diff --git a/proto_src/console4/tab1.js b/proto_src/console4/tab1.js
index bbedea0..01d0e1b 100644
--- a/proto_src/console4/tab1.js
+++ b/proto_src/console4/tab1.js
@@ -18,6 +18,8 @@
   const rowName = b => (ROW_NAME_KEY[b['줄']] ? t(ROW_NAME_KEY[b['줄']]) : '');
   const lineOf = (base, k) => ((base && base['브리핑']) || []).find(x => x['줄'] === k) || null;
   const refCondText = () => `${S['기준조건']['나이']}${t('condAgeUnit')} ${txt.sexText(S['기준조건']['성별'])}, ${txt.sinceText(S['기준조건']['이력'])}`;
+  // 보종 기준 종형은 간편심사 이력 조건을 적용하지 않으므로 기본 조건도 나이와 성별만 적는다
+  const refAgeSexText = () => `${S['기준조건']['나이']}${t('condAgeUnit')} ${txt.sexText(S['기준조건']['성별'])}`;
 
   function limitLine(c) {
     const L = c.limit;
@@ -371,8 +373,8 @@
     const metrics = App.ringTabMetrics(c);
     const maxW = colBudgets();
     const svgByTab = {
-      market: marketPillarsSVG(c, maxW.market),
-      gate: gatePillarsSVG(c, maxW.gate),
+      market: metrics.market.na ? '' : marketPillarsSVG(c, maxW.market),
+      gate: metrics.gate.na ? '' : gatePillarsSVG(c, maxW.gate),
       cover: coverPillarsSVG(c, maxW.cover),
       insight: insightPillarsSVG(c, maxW.insight),
       graph: graphNodesSVG(maxW.graph),
@@ -384,9 +386,11 @@
         const den = m.denom != null ? `<small>/${esc(fmt(m.denom))}</small>` : '';
         bigHTML = `<span class="hm-big num"><span class="hm-val" data-count-to="${esc(m.val)}">${esc(fmt(m.val))}</span>${den}</span>`;
       }
-      const extraTag = id === 'market' && m.subText
-        ? `<span class="hm-sub">${esc(m.subText)}</span>`
-        : (m.fullBadge ? `<span class="tag" title="${esc(t('fullScopeHint'))}">${esc(t('fullScopeBadge'))}</span>` : '');
+      const extraTag = m.na
+        ? `<span class="hm-sub" title="${esc(m.naTip || '')}">${esc(m.subText)}</span>`
+        : id === 'market' && m.subText
+          ? `<span class="hm-sub">${esc(m.subText)}</span>`
+          : (m.fullBadge ? `<span class="tag" title="${esc(t('fullScopeHint'))}">${esc(t('fullScopeBadge'))}</span>` : '');
       const descHTML = groupDescHTML(id, base, c);
       return `<button type="button" class="hm-grp" id="tab-${id}" data-rtab="${id}" data-aim="rect" tabindex="${idx === 0 ? 0 : -1}">
         <div class="hm-head">
@@ -414,7 +418,7 @@
     const rows = (base && base['브리핑']) || [];
     const lim = !c.isRef ? limitLine(c) : '';
     const refBanner = !c.isRef
-      ? `<p class="hp-ref">${esc(t('briefOffCondTpl', { cond: App.condSegOnly(), ref: refCondText() }))}${lim ? ' ' + esc(lim) : ''}</p>`
+      ? `<p class="hp-ref">${esc(t('briefOffCondTpl', { cond: App.condSegOnly(), ref: c.line ? refAgeSexText() : refCondText() }))}${lim ? ' ' + esc(lim) : ''}</p>`
       : '';
     const listHTML = `<div class="panel flat">
       ${refBanner}
diff --git a/proto_src/console4/tab2.js b/proto_src/console4/tab2.js
index 4110b5d..a35dab3 100644
--- a/proto_src/console4/tab2.js
+++ b/proto_src/console4/tab2.js
@@ -182,7 +182,15 @@ App.registerTab((function () {
     });
   }
 
+  // 보종 기준 종형(상해보험 등): 고객군별 가입 가능 현황은 건강보험 간편심사 상품 기준이라 지도 대신 자료의 안내 문장을 보인다
+  function renderLineStage(center, c) {
+    center.innerHTML = `<div class="mkc-stage" id="mk-map" data-line-note="market">
+      <p class="concl">${esc(c.line['고객군현황'] || '')}</p>
+    </div>`;
+  }
+
   function renderStage(center, c) {
+    if (c.line) { renderLineStage(center, c); return; }
     const map = App.mapOf(c.st.renewal);
     const gm = buildRowsModel(map);
     const basisTxt = c.seg && c.seg.sexNote ? c.seg.sexNote : t('mkMaleBasis');
@@ -285,7 +293,7 @@ App.registerTab((function () {
 
   function conclFullText(c) {
     const map = App.mapOf(c.st.renewal);
-    if (c.st.renewal == null) {
+    if (c.st.renewal == null || c.line) {
       const b = ((c.base && c.base['브리핑']) || []).find(x => x['줄'] === '가');
       if (b) return b['문장'];
     }
@@ -438,8 +446,9 @@ App.registerTab((function () {
   }
 
   // ---------- [개정과 시장] 모달과 [표로 보기(집계와 일러두기)] 모달 ----------
-  function renderRevModalHTML() {
+  function renderRevModalHTML(c) {
     const n = REV['수'];
+    const ln = c && c.line;
     const pairSum = REV['짝'].reduce((a, p) => a + p['신설'] + p['변경'] + p['종료'], 0);
     const pairs = REV['짝'].map(p => `<li><b>${esc(vk(p['후']))}</b><span class="num">${esc(t('mkRevNew'))} ${fmt(p['신설'])}, ${esc(t('mkRevChg'))} ${fmt(p['변경'])}, ${esc(t('mkRevEnd'))} ${fmt(p['종료'])}</span></li>`).join('');
     const ages = (REV['가입나이변경'] || []).map(vk);
@@ -468,7 +477,9 @@ App.registerTab((function () {
       </li>`;
     }).join('');
 
-    const revBody = `<div class="mk-pane-scroll">
+    // 보종 기준 종형: 개정 전후 비교 건(건강보험 상품)이 그 보종에 없으면 목록 대신 자료의 문장을, 있으면 목록 위에 그 문장을 보인다
+    const lineRev = ln ? `<p class="concl">${esc(ln['개정내역'] || '')}</p>` : '';
+    const revBody = ln && !(ln['개정짝수'] > 0) ? `<div class="mk-pane-scroll">${lineRev}</div>` : `<div class="mk-pane-scroll">${lineRev}
       <div class="mkc-head">
         <h2>${esc(t('mkRevHead'))}</h2>
         ${ui.btn(t('mkRevCopyBtn'), { sm: true, ghost: true, icon: 'copy', attrs: 'data-copy="mk-rev-tbl" data-title="' + esc(t('mkRevHead')) + '"' })}
@@ -497,7 +508,7 @@ App.registerTab((function () {
     return `<div class="mk-pane-scroll" id="mk-news">
       <div class="mkc-head">
         <div class="mk-subtabs" role="tablist">
-          <button type="button" class="mk-subtab${revSub === 'rev' ? ' is-on' : ''}" data-mk-sub="rev">${esc(t('mkRevTabVar'))} <span class="num">${fmt(n['전체'])}</span></button>
+          <button type="button" class="mk-subtab${revSub === 'rev' ? ' is-on' : ''}" data-mk-sub="rev">${esc(t('mkRevTabVar'))} <span class="num">${fmt(ln ? (ln['개정짝수'] || 0) : n['전체'])}</span></button>
           <button type="button" class="mk-subtab${revSub === 'news' ? ' is-on' : ''}" data-mk-sub="news">${esc(t('mkRevTabNews'))} <span class="num">${fmt(NEWS['건수'])}</span></button>
         </div>
       </div>
@@ -512,7 +523,7 @@ App.registerTab((function () {
       kicker: App.TAB_NAME.market,
       title: t('mkRevModalTitle'),
       badges: [ui.scope('all')],
-      html: lead + renderRevModalHTML(),
+      html: lead + renderRevModalHTML(c),
       after(body) { syncModalTables(body); },
     };
   }
@@ -607,6 +618,8 @@ App.registerTab((function () {
   }
 
   function actions() {
+    // 보종 기준 종형: 지도 집계 표(표로 보기)는 건강보험 간편심사 상품 기준이라 버튼을 두지 않는다
+    if (App.lineNoteOf()) return ui.btn(t('mkGroupRev'), { sm: true, ghost: true, icon: 'doc', attrs: 'id="mk-btn-rev" data-mk-modal="rev"' });
     return [
       ui.btn(t('actModeTable'), { sm: true, ghost: true, icon: 'table', attrs: 'id="mk-btn-tally" data-mk-modal="tally"' }),
       ui.btn(t('mkGroupRev'), { sm: true, ghost: true, icon: 'doc', attrs: 'id="mk-btn-rev" data-mk-modal="rev"' }),
@@ -615,6 +628,10 @@ App.registerTab((function () {
 
   function copyCells() {
     const c = App.ctx();
+    if (c.line) {
+      App.copyRows([App.TAB_NAME.market], [[c.line['고객군현황'] || '']], { title: App.TAB_NAME.market });
+      return;
+    }
     const map = App.mapOf(c.st.renewal);
     const allCats = CATS.concat(['검토 대기']);
     const rows = [];
@@ -642,7 +659,7 @@ App.registerTab((function () {
     if (key === 'news' || key === 'rev') {
       revSub = key === 'news' ? 'news' : 'rev';
       App.openModal({ trigger: document.getElementById('mk-btn-rev'), render: renderRevModal });
-    } else if (key === 'tally') {
+    } else if (key === 'tally' && !App.lineNoteOf()) {
       App.openModal({ trigger: document.getElementById('mk-btn-tally'), render: renderTallyModal });
     }
   }
diff --git a/proto_src/console4/tab3.js b/proto_src/console4/tab3.js
index dcd1786..d0653bf 100644
--- a/proto_src/console4/tab3.js
+++ b/proto_src/console4/tab3.js
@@ -178,7 +178,16 @@ App.registerTab((function () {
     lastGateSelRowKey = selRowKey || null;
   }
 
+  // 보종 기준 종형(상해보험 등): 간편심사 관문 나무와 고객군별 표 대신 자료의 안내 문장을 보인다
+  function renderLineStage(center, c) {
+    center.innerHTML = `<div class="gtf-stage" id="gt-flow-stage" data-line-note="gate">
+      <p class="note" data-src-note="gate" style="margin:0">${esc(t('srcNoteGate'))}</p>
+      <p class="concl">${esc(c.line['인수기준'] || '')}</p>
+    </div>`;
+  }
+
   function renderStage(center, c) {
+    if (c.line) { renderLineStage(center, c); return; }
     const map = App.mapOf(c.st.renewal);
     const g = gateAt(c.st);
     const cell = c.seg ? c.seg.cell : null;
@@ -660,6 +669,19 @@ App.registerTab((function () {
   }
 
   function renderFullTablesModal(c) {
+    if (c.line) {
+      // 보종 기준 종형: 관문 나무, 고지항목 비교, 구성 예시는 건강보험 간편심사 상품 기준이라 넣지 않고 나이 구간별 한도 표(S.한도표)만 남긴다
+      return {
+        kicker: App.TAB_NAME.gate,
+        title: t('gtLimTitle'),
+        badges: [ui.scope('base'), ui.fullScopeTag()].filter(Boolean),
+        html: `<div id="view-gate-modal" class="gt-modal-root">
+      <p class="concl">${esc(c.line['인수기준'] || '')}</p>
+      <div class="dm-sec">${limitPanel(c)}</div>
+    </div>`,
+        after: body => { if (typeof window.__syncModalTables === 'function') window.__syncModalTables(body); },
+      };
+    }
     const g = gateAt(c.st);
     const html = `<div id="view-gate-modal" class="gt-modal-root">
       <p class="concl">${esc(conclText(c, g))}</p>
diff --git a/proto_src/console4/tab4.src.js b/proto_src/console4/tab4.src.js
index 42b99f9..355e956 100644
--- a/proto_src/console4/tab4.src.js
+++ b/proto_src/console4/tab4.src.js
@@ -2645,7 +2645,7 @@ function concl(c) {
 function refNote(c) {
   const parts = [];
   if (!c.isRef) parts.push(t('cvRefCondTpl', { cond: App.condSegOnly() }));
-  if (c.st.renewal) parts.push(t('cvRefRenewal'));
+  if (c.st.renewal && !c.line) parts.push(t('cvRefRenewal'));
   return parts.length ? `<p class="cv-ref">${esc(parts.join(' '))}</p>` : '';
 }
 
diff --git a/proto_src/console4/tab5.js b/proto_src/console4/tab5.js
index 06b6fc6..aa152a9 100644
--- a/proto_src/console4/tab5.js
+++ b/proto_src/console4/tab5.js
@@ -190,7 +190,10 @@ App.registerTab((function () {
   function catHTML(c, cat, i, sel) {
     const all = pts(c).filter(p => p['분류'] === cat);
     const shown = all.filter(inPurpose);
-    const subNames = (SUB[cat] || []).map(k => subLabel(k)).filter(Boolean).join(', ');
+    // 보종 기준 종형: 인수기준 차이 분류의 설명은 자료의 보종 문구(인수기준차이설명)로 바꾼다
+    const subNames = (cat === '관문 차이' && c.lineDisp && c.lineDisp['인수기준차이설명'])
+      ? c.lineDisp['인수기준차이설명']
+      : (SUB[cat] || []).map(k => subLabel(k)).filter(Boolean).join(', ');
     const heads = [...new Set(shown.map(head))];
     const groupHead = heads.length === 1 ? heads[0] : '';
     const cLab = catLabel(cat);
@@ -213,6 +216,13 @@ App.registerTab((function () {
     </section>`;
   }
 
+  // 기본 조건 글. 보종 기준 종형은 간편심사 이력 조건을 적용하지 않으므로 나이와 성별만 적는다
+  function refText(c) {
+    return c.line
+      ? `${c.ref['나이']}세 ${txt.sexText(c.ref['성별'])}`
+      : `${c.ref['나이']}세 ${txt.sexText(c.ref['성별'])}, ${txt.sinceText(c.ref['이력'])}`;
+  }
+
   function emptyWhy(c, cat) {
     const bi = c.baseInfo || {};
     if (cat === '관문 차이' && bi['심사'] === '일반심사') return t('insEmptyGateGeneral');
@@ -305,7 +315,8 @@ App.registerTab((function () {
     }
     const n = (c.activePeerOrgs || []).length;
     if (m === n) return '';
-    return `<p class="icd-sm ins-peer-pick-note">${esc(t('insTalkPeerPickTpl', { names, n: fmt(n), m: fmt(m) }))}</p>`;
+    const lineTpl = c.lineDisp && c.lineDisp['요약지타사안내'];
+    return `<p class="icd-sm ins-peer-pick-note">${esc(t(lineTpl || 'insTalkPeerPickTpl', { names, n: fmt(n), m: fmt(m) }))}</p>`;
   }
 
   function cardHTML(c) {
@@ -341,8 +352,8 @@ App.registerTab((function () {
       <h3>우체국 ${esc(kindN(c.baseId))}<br><span class="gold-t">${esc(App.condSegOnly())}</span></h3>
       <div class="sec">${esc(t('insTalkSecCmp'))}</div>
       <p class="icd-sm">${esc(t('insTalkCmpBodyTpl', { base: `${kindN(c.baseId)}(${vinfo(c.baseId)['적용시작일'] || '기준일 자료 없음'})`, peers: txt.josa(peers, '를'), asof: App.asofText() }))}</p>${peerNote ? `\n      ${peerNote}` : ''}
-      <div class="sec">${esc(t('insTalkSecGate'))}</div>
-      <p class="icd-sm">${esc(gateLine(c))}</p>
+      ${c.line ? '' : `<div class="sec">${esc(t('insTalkSecGate'))}</div>
+      <p class="icd-sm">${esc(gateLine(c))}</p>`}
       ${n ? body : `<div class="sec">${esc(t('insTalkSecAdded'))}</div><p class="icd-sm">${esc(t('insTalkAddedEmpty'))}</p>`}
       <div class="sec" data-sec="compose">${esc(t('insTalkSecCompose'))}</div>
       <p class="icd-sm">${esc(comp.t)}</p>
@@ -352,7 +363,7 @@ App.registerTab((function () {
         <li>보험료와 질병코드는 반영하지 않았습니다.</li>
         <li>유지 중인 다른 회사 계약의 해지를 권하지 않습니다.</li>
         <li data-src-note="sheet">${esc(t('srcNoteSheet'))}</li>
-        <li>${esc(t('insTalkNoticeRefTpl', { ref: `${c.ref['나이']}세 ${txt.sexText(c.ref['성별'])}, ${txt.sinceText(c.ref['이력'])}` }))}</li>
+        <li>${esc(t('insTalkNoticeRefTpl', { ref: refText(c) }))}</li>
       </ul>
     </div>`;
   }
@@ -554,8 +565,8 @@ App.registerTab((function () {
 
   function refNote(c) {
     const parts = [];
-    if (!c.isRef) parts.push(t('insRefNoteCondTpl', { cond: App.condSegOnly(), ref: `${c.ref['나이']}세 ${txt.sexText(c.ref['성별'])}, ${txt.sinceText(c.ref['이력'])}` }));
-    if (c.st.renewal) parts.push(t('insRefNoteRenewal'));
+    if (!c.isRef) parts.push(t('insRefNoteCondTpl', { cond: App.condSegOnly(), ref: refText(c) }));
+    if (c.st.renewal && !c.line) parts.push(t('insRefNoteRenewal'));
     return parts.length ? `<p class="ins-ref">${esc(parts.join(' '))}</p>` : '';
   }
 
```

## 부록 B. 점검 스크립트 `check66.py`

`out/check66.py`로 저장합니다(커밋하지 않습니다).

```python
"""지시서 66 점검: 상해보험 기준 종형을 골랐을 때 분석 화면이 보종에 맞게 보이는지, 건강보험 기준 종형의 화면은 그대로인지 본다.

구현 방법이 아니라 화면에 보이는 결과(동작 R1~R10)를 본다. 판별 문자열은 빌드에 내장된 자료(App.S 와 const CV)와 화면 문구 표(App.t)에서
읽고 스크립트에 화면 문구를 고정하지 않는다. Playwright(Chromium)만 필요하고, 외부 요청 없이 로컬 HTML 을 file:// 로 연다.
저장소 밖 폴더(out/ 등)에 두고 저장소 루트에서 실행한다.

쓰기:
  python out/check66.py --html out/injury_on/console4.html
  python out/check66.py --html out/injury_on/console4.html --before out/before_on/console4.html \
      --off site/proto/console4.html --off-before out/before_off/console4.html --out out/c66.json --shots out/c66_shots

  --html <HTML>        점검할 켠 빌드(--injury-bases on 으로 만든 화면)
  --before <HTML>      고치기 전 켠 빌드. 주면 (b)에서 건강보험 기준 종형 10개의 화면 글을 두 빌드에서 비교한다
  --off <HTML>         끈 빌드(커밋되는 site/proto/console4.html). --off-before 와 함께 주면 끈 빌드끼리도 (b)를 비교한다
  --off-before <HTML>  고치기 전 끈 빌드
  --out <JSON>         측정 결과를 JSON 으로 저장
  --shots <폴더>       상해보험 기준 종형의 탭별 화면을 1920x1080 과 1280x600 에서 PNG 로 저장(화면 글은 같은 이름의 .txt)
  --skip-b, --skip-c   (b) 또는 (c)를 건너뛴다(빠른 확인용)

상해보험 기준 종형: S.기준종형[] 가운데 S.기준별[ID].보종안내 가 있는 것. 건강보험 기준 종형: 나머지.

항목(항목마다 실패 수를 센다. 마지막 행이 "실패 N" 이고 실패가 있으면 종료 코드 1)
  (a) 상해보험 기준 종형마다(--html 빌드, 1920x1080)
    R2  인수기준 비교 탭: 화면 글에 보종안내.인수기준이 있고 간편심사 유형(S.고지유형속성의 열쇠 가운데 숫자가 든 것)이 없다.
        상세 표 보기를 열면 그 안에도 간편심사 유형이 없다
    R3  고객군과 시장 탭: 보종안내.고객군현황이 있고 고객군 지도의 나이 열(S.지도.전체.열)이 없다. 개정과 시장 창에는
        개정짝수가 0이면 보종안내.개정내역이 있고 건강보험 기준 종형의 이름이 없으며 시장 동향 탭 이름이 남아 있다.
        상세 표 보기 버튼이 있으면 그 창에도 지도의 나이 열이 없다
    R4  전체 요약의 고객군과 시장 열과 인수기준 비교 열, 탭 바의 두 탭, 오른쪽 위 큰 링: 자료 문장(브리핑)과 탭 이름을 뺀
        나머지 글에 숫자가 없고 보종표시.해당없음이 있다(큰 링은 숫자가 없는지만 본다)
    R5  비교 요약지(화면과 요약지 복사 글): 인수기준 비교 절 머리(insTalkSecGate)가 한 줄로 나오지 않고, 대표 종형 문장
        (insOurRepNoteTpl), 간편심사 유형의 타사 안내(insTalkPeerPickTpl), 빈 구성 예시 문장(gtComboLineTpl), 건강보험
        기준 종형의 상품 이름과 종형 이름이 없다. 비교 타사 범위 전체, 생명보험사, 손해보험사에서 각각 본다
    R5b 요약지 타사를 한 회사로 줄인 상태(S.기준별[ID].요약지타사 를 화면 안에서 바꿈): 타사 안내가 보종표시.요약지타사안내를
        같은 값(names, n, m)으로 채운 글이고 insTalkPeerPickTpl 의 글이 없다
    R6  영업 인사이트 탭: 인수기준 차이 분류의 건강보험 설명(G1, G2, G3 표시명을 쉼표로 이은 글)이 없다. 보종표시.인수기준차이설명이
        보이는지는 정보로 적는다
    R7  조건 변경 패널: 선택 목록(select)과 스위치(role=switch), 갱신 유형 선택이 비활성이고 나이와 성별은 활성이며 보종표시.조건안내가
        보인다. 상단 조건 요약과 요약 복사 글(scopeLine)에 이력 글(condNoHist, condHospOrSurg)이 없다
    R7b 최종 입원 수술 시점, 이력 구분, 갱신 유형만 바꾼 상태의 여섯 화면(전체 요약과 다섯 탭) 글이 기본 조건의 글과 같다
    R8  비교 타사 선택 메뉴: 그 기준 종형의 비교 상대가 있는 회사 이름만 있고 나머지 화면 회사 이름은 없다. 상단 조건 요약의
        회사 수가 메뉴의 회사 수와 맞다
    R9  상단 조건 요약과 조건 변경 패널의 기준 종형 선택에 S.기준종형[].요약이름이 보이고, 이름이 요약이름과 다르면(종 구분 없는
        상품의 "단일") 그 이름이 따로 나오지 않는다
    R10 담보 비교 탭 상세 표 보기: 기준 종형 칸에 u(매핑 후보 없는 대기 급부 수)가 있는 담보 행의 기준 종형 칸이 cvCellWaitTpl(w)이다
  (b) R1: --before 가 있으면 건강보험 기준 종형 10개 x 여섯 화면의 글, 화면 위 도구 버튼(뒤로 말고 전부)으로 연 창과 범례,
      요약 복사 글, 조건 변경 패널과 비교 타사 선택 메뉴의 글이 고치기 전 켠 빌드와 같다. --off, --off-before 가 있으면 끈 빌드끼리도
  (c) 네 해상도(1920x1080, 1366x768, 1280x600, 터치 1280x680)에서 상해보험 기준 종형의 여섯 화면, 조건 변경 패널, 인수기준 비교와
      개정과 시장 창: 가로 오버플로, 잘린 패널(tests/test_console4_build.py 의 _VIEW_JS 와 같은 식. 같은 빌드의 첫 건강보험 기준
      종형의 같은 화면에 없던 것만), 화면 글의 undefined, null, NaN. 콘솔 오류(pageerror, console error)와 외부 요청은 모든 단계에서 센다
"""
import argparse
import json
import re
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

SIZES = ['1920x1080', '1366x768', '1280x600', '1280x680t']
SHOT_SIZES = {'1920x1080', '1280x600'}
TABS = ['brief', 'market', 'gate', 'cover', 'insight', 'graph']
CV_RE = re.compile(r'^const CV = (\{.*\});$', re.M)
BAD_RE = re.compile(r'\b(undefined|null|NaN)\b')
DIGIT_RE = re.compile(r'\d')

INIT_JS = r"""
window.__cap = [];
try {
  Object.defineProperty(navigator, 'clipboard', { configurable: true, value: { writeText: t => { window.__cap.push(String(t)); return Promise.resolve(); } } });
} catch (e) { /* */ }
const __ex = document.execCommand.bind(document);
document.execCommand = function (c) {
  if (c === 'copy') { const a = document.activeElement; window.__cap.push(a && 'value' in a ? String(a.value) : ''); return true; }
  return __ex.apply(document, arguments);
};
"""

REGION_JS = r"""() => {
  const norm = s => String(s || '').replace(/[ \t ]+/g, ' ').replace(/\s*\n\s*/g, '\n').trim();
  return ['#top-head', '#rtabs-wrap', '#home-panel', '#board'].map(q => {
    const el = document.querySelector(q);
    return el && !el.hidden ? norm(el.innerText) : '';
  }).join('\n');
}"""

TEXT_JS = r"""(q) => {
  const el = document.querySelector(q);
  if (!el) return null;
  return String(el.innerText || '').replace(/[ \t ]+/g, ' ').replace(/\s*\n\s*/g, '\n').trim();
}"""

DATA_JS = r"""() => {
  const S = App.S, t = App.t, txt = App.txt;
  const vinfo = v => S['종형'][v] || {};
  const lit = k => String(t(k)).split(/\{[^}]+\}/).map(x => x.trim()).filter(Boolean).sort((a, b) => b.length - a.length)[0] || '';
  const bases = S['기준종형'].map(b => {
    const B = S['기준별'][b['종형ID']] || {};
    const ln = B['보종안내'] || null;
    const orgs = [...new Set((B['맞붙는종형'] || []).map(v => vinfo(v)['기관코드']).filter(Boolean))];
    const ordered = txt.ORG_ORDER.filter(o => orgs.includes(o));
    const brief = {};
    (B['브리핑'] || []).forEach(x => { brief[x['줄']] = x['문장']; });
    return {
      id: b['종형ID'], 이름: b['이름'], 요약이름: b['요약이름'] || b['이름'], 상품약칭: b['상품약칭'] || '', 표시이름: b['표시이름'] || '',
      line: ln, disp: ln ? ((S['보종표시'] || {})[ln['보종']] || {}) : null,
      peerOrgs: ordered, peerShorts: ordered.map(txt.orgShort), brief, 요약지타사: B['요약지타사'] || [],
    };
  });
  const allOrgs = txt.ORG_ORDER.filter(o => o !== 'EPOST');
  const unit = t('condAgeUnit');
  return {
    bases,
    allOrgs, allShorts: allOrgs.map(txt.orgShort),
    typeKeys: Object.keys(S['고지유형속성'] || {}).filter(k => /\d/.test(k)),   // 간편심사 유형(숫자 표기). 일반심사 열쇠는 뺀다
    mapCols: ((S['지도'] && S['지도']['전체'] && S['지도']['전체']['열']) || []).map(c => `${c.lo}~${c.hi}${unit}`),
    sinceVals: ((S['지도'] && S['지도']['전체'] && S['지도']['전체']['행']) || []).filter(r => r['종류'] === '입원' && r.since != null && r.since !== 5).map(r => r.since),
    ref: S['기준조건'],
    t: {
      secGate: t('insTalkSecGate'), repNote: lit('insOurRepNoteTpl'), peerPick: lit('insTalkPeerPickTpl'), comboLine: lit('gtComboLineTpl'),
      noHist: t('condNoHist'), hospOrSurg: t('condHospOrSurg'), mkGroupRev: t('mkGroupRev'), mkRevTabNews: t('mkRevTabNews'),
      actModeTable: t('actModeTable'), condRenewal: t('condRenewal'), condBase: t('condBase'), condAge: t('condAge'), condSex: t('condSex'),
      insTalkCopyBtn: t('insTalkCopyBtn'), actCopySum: t('actCopySum'), tabNames: App.TAB_NAME,
      gateSub: ['G1', 'G2', 'G3'].map(k => App.label(k)).filter(x => x && !/^G\d$/.test(x)).join(', '),
    },
  };
}"""

VIEW_JS = r"""() => {
  const de = document.documentElement;
  const clipped = [];
  for (const el of document.querySelectorAll('body *')) {
    const s = getComputedStyle(el);
    if (s.display === 'none' || s.visibility === 'hidden' || el.closest('#print-root,.bg')) continue;
    if ((s.overflowY === 'hidden' || s.overflowY === 'clip') && el.clientHeight > 60
        && el.getBoundingClientRect().width >= 40 && el.scrollHeight - el.clientHeight > 6)
      clipped.push((el.id || String(el.className.baseVal ?? el.className).split(' ')[0]) + ' ' + el.clientHeight + '<' + el.scrollHeight);
  }
  return { clipped, hOver: Math.max(0, de.scrollWidth - innerWidth) };
}"""


def read_cv(path):
    m = CV_RE.search(Path(path).read_text(encoding='utf-8'))
    return json.loads(m.group(1)) if m else None


def fill(tpl, **kw):
    s = tpl
    for k, v in kw.items():
        s = s.replace('{' + k + '}', str(v))
    return s


def strip_all(text, parts):
    for p in sorted([p for p in parts if p], key=len, reverse=True):
        text = text.replace(p, ' ')
    return text


class Page:
    def __init__(self, br, html, sz, log, tag=''):
        touch = sz.endswith('t')
        w, h = map(int, sz.rstrip('t').split('x'))
        self.sz = sz
        self.ctx = br.new_context(viewport={'width': w, 'height': h}, has_touch=touch, is_mobile=touch)
        self.ctx.add_init_script(INIT_JS)
        self.pg = pg = self.ctx.new_page()
        lab = f'{tag} {sz}'.strip()
        pg.on('pageerror', lambda e: log['errors'].append(f'{lab} pageerror {str(e)[:160]}'))
        pg.on('console', lambda m: m.type == 'error' and log['errors'].append(f'{lab} console {m.text[:160]}'))
        pg.on('request', lambda r: r.url.split(':', 1)[0] not in ('file', 'data', 'blob', 'about') and log['external'].append(r.url[:120]))
        pg.goto(Path(html).resolve().as_uri())
        pg.wait_for_function('() => window.App && App.S && App.state', timeout=30000)
        pg.wait_for_timeout(1200)
        pg.evaluate("App.set({ motion: 'off' })")
        pg.wait_for_timeout(200)

    def ev(self, js, arg=None):
        return self.pg.evaluate(js, arg) if arg is not None else self.pg.evaluate(js)

    def wait(self, ms):
        self.pg.wait_for_timeout(ms)

    def reset(self):
        self.ev("""() => {
          try { App.closeModal(false, true); } catch (e) { /* */ }
          const x = document.querySelector('#help-pop:not([hidden]) [data-help-close]'); if (x) x.click();
          try { App.unselect && App.unselect({ restoreFocus: false, animate: false }); } catch (e) { /* */ }
          const cond = document.getElementById('cond'); const b = document.getElementById('cond-sum');
          if (cond && !cond.hidden && b && b.getAttribute('aria-expanded') === 'true') b.click();
        }""")

    def state(self, base, tab, cond=None, scope='all'):
        self.reset()
        self.ev("""([b, s, c]) => {
          const R = App.S['기준조건'];
          App.set({ base: b, peerScope: s, age: 'age' in c ? c.age : R['나이'], sex: 'sex' in c ? c.sex : R['성별'],
                    since: 'since' in c ? c.since : R['이력'], surg: !!c.surg, renewal: 'renewal' in c ? c.renewal : null });
        }""", [base, scope, cond or {}])
        self.wait(150)
        self.ev("(t) => App.set({ tab: t })", tab)
        self.wait(700 if tab in ('cover', 'graph') else 350)

    def regions(self):
        return self.ev(REGION_JS)

    def text(self, q):
        return self.ev(TEXT_JS, q)

    def caps(self):
        return self.ev("() => { const c = window.__cap.slice(); window.__cap.length = 0; return c; }")

    def act_buttons(self):
        return self.ev("""() => [...document.querySelectorAll('#th-act-btns button')].map((b, i) => ({ i, t: b.innerText.replace(/\\s+/g, ' ').trim(), back: !!(b.id === 'act-back' || b.dataset.layerUp) }))""")

    def click_act(self, i):
        """도구 버튼 i 를 눌러 열린 창(자료 창 또는 도움말)의 글과 복사한 글을 돌려주고 닫는다."""
        self.caps()
        self.ev("(i) => { const b = document.querySelectorAll('#th-act-btns button')[i]; if (b) b.click(); }", i)
        self.wait(450)
        out = self.ev("""() => {
          const m = document.getElementById('data-modal'); const h = document.getElementById('help-pop');
          const norm = s => String(s || '').replace(/[ \\t\\u00a0]+/g, ' ').replace(/\\s*\\n\\s*/g, '\\n').trim();
          return { modal: m && !m.hidden ? norm(m.innerText) : null, help: h && !h.hidden ? norm(h.innerText) : null };
        }""")
        out['copy'] = self.caps()
        self.reset()
        self.wait(150)
        return out

    def click_named(self, name):
        bs = self.act_buttons()
        hit = [b for b in bs if b['t'] == name and not b['back']]
        return self.click_act(hit[0]['i']) if hit else None

    def open_cond(self):
        self.ev("() => { const b = document.getElementById('cond-sum'); if (b && b.getAttribute('aria-expanded') !== 'true') b.click(); }")
        self.wait(500)

    def open_peer(self):
        self.ev("() => { const b = document.querySelector('[data-peer-pop]'); if (b) b.click(); }")
        self.wait(350)
        txt = self.ev("() => { const h = document.getElementById('help-pop'); return h && !h.hidden ? h.innerText.replace(/\\s+/g, ' ').trim() : null; }")
        self.reset()
        return txt

    def shot(self, path):
        self.pg.screenshot(path=str(path))

    def close(self):
        self.ctx.close()


# ---------- (a) 상해보험 기준 종형 ----------
def check_line(br, html, D, cv, log, fails, lines, detail):
    items = ['R2', 'R3', 'R4', 'R5', 'R5b', 'R6', 'R7', 'R7b', 'R8', 'R9', 'R10']
    bad = {k: [] for k in items}
    info = []
    T = D['t']
    health = [b for b in D['bases'] if not b['line']]
    health_names = sorted({x for b in health for x in (b['표시이름'], b['상품약칭']) if x}, key=len, reverse=True)
    p = Page(br, html, '1920x1080', log, 'a')
    for b in [b for b in D['bases'] if b['line']]:
        bid, ln, ds = b['id'], b['line'], b['disp'] or {}
        nm = b['표시이름'] or bid
        # R2
        p.state(bid, 'gate')
        board = p.text('#board') or ''
        if ln.get('인수기준') and ln['인수기준'] not in board:
            bad['R2'].append(f'{nm}: 인수기준 비교 탭에 보종안내.인수기준 없음')
        keys = [k for k in D['typeKeys'] if k in board]
        if keys:
            bad['R2'].append(f'{nm}: 인수기준 비교 탭에 간편심사 유형 {len(keys)}개({", ".join(keys[:4])})')
        m = p.click_named(T['actModeTable'])
        if m and m['modal']:
            keys = [k for k in D['typeKeys'] if k in m['modal']]
            if keys:
                bad['R2'].append(f'{nm}: 인수기준 비교 상세 표 보기에 간편심사 유형 {len(keys)}개')
        # R3
        p.state(bid, 'market')
        board = p.text('#board') or ''
        if ln.get('고객군현황') and ln['고객군현황'] not in board:
            bad['R3'].append(f'{nm}: 고객군과 시장 탭에 보종안내.고객군현황 없음')
        cols = [c for c in D['mapCols'] if c in board]
        if cols:
            bad['R3'].append(f'{nm}: 고객군과 시장 탭에 고객군 지도 나이 열 {len(cols)}개')
        m = p.click_named(T['mkGroupRev'])
        if not m or not m['modal']:
            bad['R3'].append(f'{nm}: {T["mkGroupRev"]} 창을 열지 못함')
        else:
            if not (ln.get('개정짝수') or 0) and ln.get('개정내역') and ln['개정내역'] not in m['modal']:
                bad['R3'].append(f'{nm}: {T["mkGroupRev"]} 창에 보종안내.개정내역 없음')
            hn = [x for x in {h['이름'] for h in health} if x and x in m['modal']]
            if not (ln.get('개정짝수') or 0) and hn:
                bad['R3'].append(f'{nm}: {T["mkGroupRev"]} 창에 건강보험 종형 이름 {len(hn)}개({", ".join(sorted(hn)[:3])})')
            if T['mkRevTabNews'] not in m['modal']:
                bad['R3'].append(f'{nm}: {T["mkGroupRev"]} 창에 {T["mkRevTabNews"]} 없음')
        m = p.click_named(T['actModeTable'])
        if m and m['modal'] and any(c in m['modal'] for c in D['mapCols']):
            bad['R3'].append(f'{nm}: 고객군과 시장 상세 표 보기에 지도 나이 열')
        # R4
        p.state(bid, 'brief')
        for tab, rows in (('market', ['가', '나']), ('gate', ['다'])):
            g = p.text(f'#home-panel [data-rtab="{tab}"]') or ''
            rest = strip_all(g, [b['brief'].get(r, '') for r in rows] + [T['tabNames'][tab]])
            if DIGIT_RE.search(rest):
                bad['R4'].append(f'{nm}: 전체 요약 {T["tabNames"][tab]} 열에 숫자 "{" ".join(rest.split())[:40]}"')
            if ds.get('해당없음') and ds['해당없음'] not in g:
                bad['R4'].append(f'{nm}: 전체 요약 {T["tabNames"][tab]} 열에 보종표시.해당없음 없음')
        for cur in ('market', 'gate'):
            p.state(bid, cur)
            for tab in ('market', 'gate'):
                g = p.ev("(t) => { const e = document.querySelector('#rtabs [data-rtab=\"' + t + '\"]'); return e ? e.innerText.replace(/\\s+/g, ' ').trim() : null; }", tab)
                if g is None:
                    bad['R4'].append(f'{nm}: 탭 바에 {tab} 탭 없음')
                    continue
                rest = strip_all(g, [T['tabNames'][tab]])
                if DIGIT_RE.search(rest):
                    bad['R4'].append(f'{nm}: {T["tabNames"][cur]} 탭에서 탭 바 {T["tabNames"][tab]}에 숫자 "{rest.strip()[:30]}"')
                if ds.get('해당없음') and ds['해당없음'] not in g:
                    bad['R4'].append(f'{nm}: 탭 바 {T["tabNames"][tab]}에 보종표시.해당없음 없음')
            big = p.text('#th-total') or ''
            if DIGIT_RE.search(big):
                bad['R4'].append(f'{nm}: {T["tabNames"][cur]} 탭 오른쪽 위 큰 링에 숫자 "{big[:20]}"')
        # R5, R6
        for scope in ('all', 'life', 'nonlife'):
            p.state(bid, 'insight', scope=scope)
            card = p.text('#insight-card') or ''
            if not card:
                bad['R5'].append(f'{nm} {scope}: 비교 요약지 없음')
                continue
            copied = ''
            bs = [x for x in p.ev("""() => [...document.querySelectorAll('#board button')].map((b, i) => ({ i, t: b.innerText.replace(/\\s+/g, ' ').trim() }))""") if x['t'] == T['insTalkCopyBtn']]
            if bs:
                p.caps()
                p.ev("(i) => document.querySelectorAll('#board button')[i].click()", bs[0]['i'])
                p.wait(200)
                copied = '\n'.join(p.caps())
            else:
                bad['R5'].append(f'{nm} {scope}: {T["insTalkCopyBtn"]} 버튼 없음')
            for where, s in (('요약지', card), ('요약지 복사', copied)):
                ls = [x.strip() for x in s.split('\n')]
                if T['secGate'] in ls or f'[{T["secGate"]}]' in ls:
                    bad['R5'].append(f'{nm} {scope} {where}: 인수기준 비교 절 머리')
                for k in ('repNote', 'peerPick', 'comboLine'):
                    if T[k] and T[k] in s:
                        bad['R5'].append(f'{nm} {scope} {where}: "{T[k][:24]}"')
                hn = [x for x in health_names if x in s]
                if hn:
                    bad['R5'].append(f'{nm} {scope} {where}: 건강보험 상품 이름 {hn[:2]}')
            if scope == 'all':
                board = p.text('#board') or ''
                if T['gateSub'] and T['gateSub'] in board:
                    bad['R6'].append(f'{nm}: 영업 인사이트 탭에 건강보험 인수기준 차이 설명 "{T["gateSub"]}"')
                info.append(f'R6 {nm}: 보종표시.인수기준차이설명 {"보임" if ds.get("인수기준차이설명") and ds["인수기준차이설명"] in board else "안 보임"}')
        # R5b
        if b['peerOrgs'] and ds.get('요약지타사안내'):
            one = b['peerOrgs'][0]
            p.reset()
            p.ev("([b, o]) => { App.S['기준별'][b]['요약지타사'] = [o]; }", [bid, one])
            p.state(bid, 'insight', scope='life')
            p.state(bid, 'insight', scope='all')
            card = p.text('#insight-card') or ''
            want = fill(ds['요약지타사안내'], names=b['peerShorts'][0], n=len(b['peerOrgs']), m=1)
            if want not in card:
                bad['R5b'].append(f'{nm}: 보종표시.요약지타사안내 글 없음(기대 "{want[:40]}")')
            if T['peerPick'] and T['peerPick'] in card:
                bad['R5b'].append(f'{nm}: insTalkPeerPickTpl 글이 나옴')
            p.ev("([b, v]) => { App.S['기준별'][b]['요약지타사'] = v; }", [bid, b['요약지타사']])
        # R7, R8, R9
        p.state(bid, 'brief')
        p.open_cond()
        st = p.ev("""([ren, age, sex, base]) => {
          const cond = document.getElementById('cond');
          const sels = [...cond.querySelectorAll('select')];
          const sws = [...cond.querySelectorAll('[role="switch"]')];
          const chev = l => cond.querySelector('[aria-label="' + l + '"]');
          const btnsOn = el => el ? [...el.querySelectorAll('button')].some(b => !b.disabled) : null;
          const a = chev(age);
          const inp = a && a.tagName === 'INPUT' ? a : (a ? a.querySelector('input') : cond.querySelector('input'));
          const bs = chev(base);
          return { selDis: sels.length ? sels.every(s => s.disabled) : null, swDis: sws.length ? sws.every(s => s.disabled) : null,
                   renOn: btnsOn(chev(ren)), sexOn: btnsOn(chev(sex)), ageOn: inp ? !inp.disabled && !inp.readOnly : null,
                   text: cond.innerText.replace(/\\s+/g, ' ').trim(), baseSel: bs ? bs.innerText.replace(/\\s+/g, ' ').trim() : null,
                   sum: (document.getElementById('cond-sum-t') || {}).textContent || '' };
        }""", [T['condRenewal'], T['condAge'], T['condSex'], T['condBase']])
        if st['selDis'] is not True:
            bad['R7'].append(f'{nm}: 조건 변경 패널의 선택 목록(최종 입원 수술 시점)이 활성')
        if st['swDis'] is not True:
            bad['R7'].append(f'{nm}: 조건 변경 패널의 스위치(이력 구분)가 활성')
        if st['renOn'] is not False:
            bad['R7'].append(f'{nm}: 조건 변경 패널의 갱신 유형 선택이 활성')
        if st['sexOn'] is False or st['ageOn'] is False:
            bad['R7'].append(f'{nm}: 나이나 성별 입력이 비활성')
        if ds.get('조건안내') and ds['조건안내'] not in st['text']:
            bad['R7'].append(f'{nm}: 조건 변경 패널에 보종표시.조건안내 없음')
        for k in ('noHist', 'hospOrSurg'):
            if T[k] and T[k] in st['sum']:
                bad['R7'].append(f'{nm}: 상단 조건 요약에 "{T[k]}"')
        if b['요약이름'] not in st['sum']:
            bad['R9'].append(f'{nm}: 상단 조건 요약에 요약이름 "{b["요약이름"]}" 없음')
        if st['baseSel'] is None:
            bad['R9'].append(f'{nm}: 기준 종형 선택을 찾지 못함')
        else:
            if b['요약이름'] not in st['baseSel']:
                bad['R9'].append(f'{nm}: 기준 종형 선택에 요약이름 없음("{st["baseSel"]}")')
            if b['이름'] != b['요약이름'] and re.search(r'(^|\s)' + re.escape(b['이름']) + r'(\s|$)', st['baseSel']):
                bad['R9'].append(f'{nm}: 기준 종형 선택에 "{b["이름"]}"가 따로 나옴("{st["baseSel"]}")')
        p.reset()
        pop = p.open_peer() or ''
        exp = set(b['peerShorts'])
        miss = [s for s in exp if s not in pop]
        extra = [s for s in D['allShorts'] if s not in exp and s in pop]
        if miss:
            bad['R8'].append(f'{nm}: 비교 타사 메뉴에 비교 상대 회사 없음 {miss}')
        if extra:
            bad['R8'].append(f'{nm}: 비교 타사 메뉴에 비교 상대가 없는 회사 {extra}')
        menu_n = sum(1 for s in D['allShorts'] if s in pop)
        sum_orgs = [s for s in D['allShorts'] if s in st['sum']]
        mm = re.search(r'외\s*(\d+)', st['sum'])
        sum_n = (len(sum_orgs) + int(mm.group(1))) if mm else len(sum_orgs)
        if sum_n != menu_n:
            bad['R8'].append(f'{nm}: 상단 조건 요약의 회사 수 {sum_n}, 비교 타사 메뉴의 회사 수 {menu_n}')
        # 요약 복사 글(scopeLine)
        for tab in TABS:
            p.state(bid, tab)
            m = p.click_named(T['actCopySum'])
            txt = '\n'.join((m or {}).get('copy') or [])
            for k in ('noHist', 'hospOrSurg'):
                if T[k] and T[k] in txt:
                    bad['R7'].append(f'{nm}: {T["tabNames"].get(tab, tab)} 요약 복사 글에 "{T[k]}"')
                    break
        # R7b
        if D['sinceVals']:
            base_txt, alt_txt = {}, {}
            for tab in TABS:
                p.state(bid, tab)
                base_txt[tab] = p.regions()
            for tab in TABS:
                p.state(bid, tab, cond={'since': D['sinceVals'][0], 'surg': True, 'renewal': '갱신'})
                alt_txt[tab] = p.regions()
            diff = [tab for tab in TABS if base_txt[tab] != alt_txt[tab]]
            if diff:
                bad['R7b'].append(f'{nm}: 간편심사 조건만 바꿨는데 글이 달라진 화면 {diff}')
                detail.setdefault('r7b', {})[bid] = {tab: [base_txt[tab][:4000], alt_txt[tab][:4000]] for tab in diff}
        # R10
        B = (cv or {}).get('b', {}).get(bid)
        urows = []
        if B:
            for r in B['rows']:
                c0 = r[1][0] if r[1] else None
                if isinstance(c0, dict) and c0.get('u'):
                    urows.append((r[0], c0.get('w') or 0))
        if urows:
            p.state(bid, 'cover')
            p.ev("() => { const b = [...document.querySelectorAll('#th-act-btns button')].find(x => x.innerText.replace(/\\s+/g, ' ').trim() === App.t('actModeTable')); if (b) b.click(); }")
            p.wait(800)
            for sid, w in urows:
                got = p.ev("""(sid) => {
                  const tr = document.querySelector('#dm-body tr[data-pick="s:' + sid + '"]'); if (!tr) return null;
                  const td = tr.querySelector('td.k0') || tr.querySelectorAll('td')[0];
                  return td ? td.innerText.replace(/\\s+/g, ' ').trim() : null;
                }""", sid)
                want = p.ev("(w) => App.t('cvCellWaitTpl', { w })", w)
                if got is None:
                    bad['R10'].append(f'{nm} {sid}: 상세 표 보기에 담보 행 없음')
                elif want not in got:
                    bad['R10'].append(f'{nm} {sid}: 기준 종형 칸 "{got}", 기대 "{want}"')
            p.reset()
        info.append(f'R10 {nm}: 매핑 후보 없는 대기 급부가 해당될 수 있는 담보 행 {len(urows)}개')
    p.close()
    for k in items:
        fails['a-' + k] = len(bad[k])
        lines.append(f'(a) {k}: 실패 {len(bad[k])}')
        lines.extend('     ' + s for s in bad[k][:10])
        if len(bad[k]) > 10:
            lines.append(f'     ... 외 {len(bad[k]) - 10}건')
    lines.extend('     정보 ' + s for s in info)
    detail['a'] = bad
    return bad


# ---------- (b) R1 ----------
def capture_health(br, html, D, log, tag):
    p = Page(br, html, '1920x1080', log, tag)
    out = {}
    for b in [b for b in D['bases'] if not b['line']]:
        bid = b['id']
        for tab in TABS:
            p.state(bid, tab)
            rec = {'regions': p.regions(), 'acts': []}
            for bt in p.act_buttons():
                if bt['back']:
                    continue
                r = p.click_act(bt['i'])
                rec['acts'].append([bt['t'], r.get('modal'), r.get('help'), r.get('copy')])
                if r.get('modal') is None and r.get('help') is None and not r.get('copy'):
                    p.state(bid, tab)   # 창도 복사도 없던 버튼이면 상태를 다시 맞춘다
            out[f'{bid}|{tab}'] = rec
        p.state(bid, 'brief')
        p.open_cond()
        out[f'{bid}|cond'] = {'regions': p.text('#cond') or ''}
        p.reset()
        out[f'{bid}|peer'] = {'regions': p.open_peer() or ''}
    p.close()
    return out


def compare(cur, old, label):
    bad = []
    for k, v in cur.items():
        o = old.get(k)
        if o is None:
            bad.append(f'{label} {k}: 고치기 전 빌드에 없음')
            continue
        if v['regions'] != o['regions']:
            bad.append(f'{label} {k}: 화면 글 다름')
        for x, y in zip(v.get('acts', []), o.get('acts', [])):
            if x != y:
                bad.append(f'{label} {k}: 도구 "{x[0]}" 결과 다름')
        if len(v.get('acts', [])) != len(o.get('acts', [])):
            bad.append(f'{label} {k}: 도구 버튼 수 {len(v.get("acts", []))} 대 {len(o.get("acts", []))}')
    return bad


# ---------- (c) 해상도 ----------
def views(br, html, D, log, shots, tag):
    out = {}
    line_bases = [b for b in D['bases'] if b['line']]
    first_h = next((b for b in D['bases'] if not b['line']), None)
    T = D['t']
    for sz in SIZES:
        p = Page(br, html, sz, log, tag)
        for b in ([first_h] if first_h else []) + line_bases:
            for tab in TABS:
                p.state(b['id'], tab)
                v = p.ev(VIEW_JS)
                v['text'] = p.regions()
                out[f'{sz}|{b["id"]}|{tab}'] = v
                if shots and b['line'] and sz in SHOT_SIZES:
                    stem = f'{b["상품약칭"].split()[0]}_{tab}_{sz}'
                    p.shot(Path(shots) / f'{stem}.png')
                    (Path(shots) / f'{stem}.txt').write_text(v['text'], encoding='utf-8')
            p.state(b['id'], 'brief')
            p.open_cond()
            v = p.ev(VIEW_JS)
            v['text'] = p.text('#cond') or ''
            out[f'{sz}|{b["id"]}|cond'] = v
            if shots and b['line'] and sz in SHOT_SIZES:
                p.shot(Path(shots) / f'{b["상품약칭"].split()[0]}_cond_{sz}.png')
            p.reset()
            for tab, name in (('gate', T['actModeTable']), ('market', T['mkGroupRev'])):
                p.state(b['id'], tab)
                bs = [x for x in p.act_buttons() if x['t'] == name]
                if not bs:
                    continue
                p.ev("(i) => document.querySelectorAll('#th-act-btns button')[i].click()", bs[0]['i'])
                p.wait(500)
                v = p.ev(VIEW_JS)
                v['text'] = p.text('#data-modal') or ''
                out[f'{sz}|{b["id"]}|{tab}-modal'] = v
                if shots and b['line'] and sz in SHOT_SIZES:
                    p.shot(Path(shots) / f'{b["상품약칭"].split()[0]}_{tab}-modal_{sz}.png')
                p.reset()
        p.close()
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--html', required=True)
    ap.add_argument('--before')
    ap.add_argument('--off')
    ap.add_argument('--off-before')
    ap.add_argument('--out')
    ap.add_argument('--shots')
    ap.add_argument('--skip-b', action='store_true')
    ap.add_argument('--skip-c', action='store_true')
    a = ap.parse_args()
    if a.shots:
        Path(a.shots).mkdir(parents=True, exist_ok=True)

    log = {'errors': [], 'external': []}
    fails, lines, detail = {}, [], {}
    cv = read_cv(a.html)
    with sync_playwright() as pw:
        br = pw.chromium.launch()
        p0 = Page(br, a.html, '1920x1080', log, 'data')
        D = p0.ev(DATA_JS)
        p0.close()
        nl = sum(1 for b in D['bases'] if b['line'])
        lines.append(f'기준 종형 {len(D["bases"])}개(상해보험 {nl}, 건강보험 {len(D["bases"]) - nl})')
        if not nl:
            lines.append('(a) 상해보험 기준 종형이 없음(끈 빌드?): 실패로 센다')
            fails['a-none'] = 1
        else:
            check_line(br, a.html, D, cv, log, fails, lines, detail)

        # (b)
        pairs = []
        if a.before:
            pairs.append(('켠 빌드', a.html, a.before))
        if a.off and a.off_before:
            pairs.append(('끈 빌드', a.off, a.off_before))
        if a.skip_b or not pairs:
            lines.append('(b) R1: ' + ('--skip-b 라 건너뜀' if a.skip_b else '--before 나 --off/--off-before 가 없어 건너뜀'))
            fails['b'] = 0
        else:
            bad = []
            for label, cur_h, old_h in pairs:
                p1 = Page(br, cur_h, '1920x1080', log, label)
                Dc = p1.ev(DATA_JS)
                p1.close()
                cur = capture_health(br, cur_h, Dc, log, label)
                old = capture_health(br, old_h, Dc, log, label + ' 전')
                b1 = compare(cur, old, label)
                nacts = sum(len(v.get('acts', [])) for v in cur.values())
                lines.append(f'(b) R1 {label}: 건강보험 기준 종형 {sum(1 for b in Dc["bases"] if not b["line"])}개, 상태 {len(cur)}개, 도구 결과 {nacts}개 비교: 실패 {len(b1)}')
                lines.extend('     ' + s for s in b1[:12])
                bad += b1
                detail.setdefault('b', {})[label] = {'bad': b1, 'diff': {k: [cur[k]['regions'][:3000], old.get(k, {}).get('regions', '')[:3000]] for k in cur if cur[k]['regions'] != old.get(k, {}).get('regions')}}
            fails['b'] = len(bad)

        # (c)
        if a.skip_c or not nl:
            lines.append('(c) 해상도: 건너뜀')
            fails['c'] = 0
        else:
            res = views(br, a.html, D, log, a.shots, 'c')
            first_h = next((b['id'] for b in D['bases'] if not b['line']), '')
            bad = []
            for k, v in res.items():
                sz, bid, what = k.split('|')
                if bid == first_h:
                    continue
                prev = set(res.get(f'{sz}|{first_h}|{what}', {}).get('clipped', []))
                new = [c for c in v['clipped'] if c not in prev]
                if new:
                    bad.append(f'{k}: 잘린 패널 {new}')
                if v['hOver']:
                    bad.append(f'{k}: 가로 오버플로 {v["hOver"]}px')
                w = BAD_RE.findall(v.get('text') or '')
                if w:
                    bad.append(f'{k}: 화면 글에 {sorted(set(w))}')
            fails['c'] = len(bad)
            lines.append(f'(c) 네 해상도 상해보험 기준 종형 화면({sum(1 for k in res if k.split("|")[1] != first_h)}개 상태): 실패 {len(bad)}')
            lines.extend('     ' + s for s in bad[:12])
            detail['c'] = {'bad': bad, 'views': {k: {'clipped': v['clipped'], 'hOver': v['hOver']} for k, v in res.items()}}
        br.close()

    fails['console'] = len(log['errors']) + len(log['external'])
    lines.append(f"콘솔 오류 {len(log['errors'])}, 외부 요청 {len(log['external'])}: 실패 {fails['console']}")
    lines.extend('     ' + s for s in (log['errors'] + log['external'])[:8])
    total = sum(fails.values())
    for s in lines:
        print(s)
    print('항목별 실패: ' + ', '.join(f'{k} {v}' for k, v in fails.items()))
    if a.out:
        Path(a.out).write_text(json.dumps({'html': a.html, 'before': a.before, 'off': a.off, 'off_before': a.off_before,
                                           'fails': fails, 'lines': lines, 'detail': detail, 'log': log}, ensure_ascii=False, indent=1), encoding='utf-8')
        print(f'-> {a.out}')
    print(f'실패 {total}')
    return 1 if total else 0


if __name__ == '__main__':
    sys.exit(main())
```
