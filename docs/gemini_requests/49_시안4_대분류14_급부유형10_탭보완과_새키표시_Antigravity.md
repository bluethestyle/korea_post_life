# 요청 49. 분석 화면의 관계 그래프 밖 탭이 보장 대분류 14개와 급부유형 10개를 받게 하기와 새 자료 키 표시 (Antigravity 개발 에이전트용)

**요약**: 화면 범위를 넓히면(보장 대분류 14개, 급부유형 10개) 담보 비교 탭의 요약 바에서 작은 구간의 이름과 수치가 버튼 밖으로 나가고 마지막 구간이 잘리며 눈금이 이웃 구간과 겹치고, 상세 표 모달의 "치료 단계별 담보 현황" 그리드는 열 정의가 다섯으로 고정돼 레이아웃이 깨집니다. 이 둘을 고치고, 담보 비교 셀에 이미 들어와 있는 자료 키 `g`(종별 수술비 표시)와 `CV.금액비교제외`(금액으로 비교하지 않는 담보)를 표시하고, 영업 인사이트의 개정 검토 후보 목록을 접고, "치료 단계" 문구를 급부유형 기준으로 바꿉니다. 관계 그래프 탭은 이 문서의 범위가 아닙니다.

## 사람이 할 일

PR 20번(`antigravity/graph-fountain`)이 2026-12-04에 `main`에 머지됐으므로(`39e320f`) 이제 Antigravity에 이 지시를 넣습니다. 이 문서는 관계 그래프 파일(`tab6.js`, `tab6.css`)을 고치지 않으므로 PR 20번과 내용이 겹치지 않지만, 같은 `tab4.css`를 고치므로 차례를 지킵니다.

> `git fetch origin` 뒤 `git switch -c antigravity/dict-scope-tabs origin/main` 으로 브랜치를 만들고 `docs/gemini_requests/49_시안4_대분류14_급부유형10_탭보완과_새키표시_Antigravity.md` 를 읽어 3절의 번호 차례대로 고친 다음 main 으로 가는 PR 을 연다. 한도가 다하면 거기까지 푸시하고 기록한다.

---

## 0. 출발 브랜치와 넘기는 방법

1. 시작 전에 `origin/main`을 확인합니다.
   - PR 20번이 머지됐는지: `git branch -r --merged origin/main | grep graph-fountain`. 기본은 머지된 뒤에 시작하는 것입니다. 사용자가 먼저 시작하라고 한 경우에만 머지 전에 시작하고, 그때는 `tab6.js`, `tab6.css`를 고치지 않고, `tab4.css`의 보장금액 비교 표 규칙(`main` `22e62be` 기준 393~424행의 `.cv-amt-*` 규칙. 요청 50의 6번이 고정 열 배경을 고칩니다)도 고치지 않습니다. PR 글에 "PR 20 머지 전 출발"이라고 적습니다.
   - 자료 쪽 준비는 모두 `main`에 있습니다: `src/postlife/site/scope.py`, `scripts/export_app_data.py`와 `proto_src/graph/build_data.py`의 `--scope` 옵션, 화면 범위를 따르는 `치료여정.열`(기본 범위 다섯, 넓힌 범위 열). 없으면 시작하지 않고 기록에만 적습니다.
2. `origin/main`에서 브랜치 `antigravity/dict-scope-tabs`를 만듭니다. `main`에 직접 푸시하지 않습니다.
3. 끝나면 `main`으로 가는 PR을 엽니다. 작업 중에 `origin/main`이 바뀌면 리베이스가 아니라 머지로 받습니다. `tab4.js`와 `site/proto/console4.html`은 손으로 합치지 않고 다시 만듭니다(6절 1번).
4. 한도가 다하면 그때까지 고친 것을 커밋해 푸시하고, PR 글과 `docs/antigravity_log.md`에 어디까지 했는지와 남은 번호를 적습니다.
5. 이 문서의 행 번호는 `main` 커밋 `22e62be` 기준입니다. PR 20번 머지(`39e320f`)로 `tab4.css`는 396행 한 행이 바뀌고 412행 뒤에 세 행이 늘었습니다(413행부터는 이 문서의 번호에 3을 더한 자리). 함수 이름과 선택자로 찾습니다.

## 1. 배경과 읽을 자료

### 1-1. 무엇이 바뀌나

- 2026-12-03에 시트의 표준담보 사전이 416행(보장 대분류 14개, 급부유형 10개)이 됐고, 표준담보 매핑도 새 사전으로 옮겨졌습니다(주간 마감 자료 `data/snapshot`, 2026-12-03 10:32).
- 화면 자료는 화면 범위 설정(`src/postlife/config.py`의 `SCREEN_GROUPS`, `SCREEN_TYPES`, `src/postlife/site/scope.py`) 때문에 지금도 대분류 다섯(암보장, 뇌혈관보장, 심장보장, 뇌심장보장, 공통보장)과 급부유형 다섯(진단, 수술, 치료, 입원, 통원)만 포함합니다(`proto_src/console4/API.md`의 "화면에 싣는 범위" 절). 이 지시서와 관계 그래프 쪽 지시서(요청 48, PR 20번 머지 뒤 다시 냄)가 끝나면 Claude가 설정을 넓힙니다.
- 화면 자료의 형식(키와 값의 구조)은 바뀌지 않고 값의 개수만 늘어납니다. `S.기준별[ID].치료여정.열`은 이미 화면 범위의 급부유형을 따릅니다(기본 범위 5개, 넓힌 범위 10개). 그래서 넓힌 범위에서도 열에 없는 급부유형의 담보는 기준 종형 10개 모두 0건이고, 요약 바, 전체 요약의 담보 비교 막대, 인수기준 비교의 구성 예시 정렬에서 빠지는 담보는 없습니다.

측정(Claude 쪽 서버, `main` `22e62be`, 커밋된 `data/snapshot`, 기본 기준 종형 `EPOST_P500130_099c2b` 우체국 2종(간편가입325))

| 항목 | 기본 범위(지금 화면) | 넓힌 범위(`--scope all`) |
| --- | --- | --- |
| `D.groups`, `D.types` | 5, 5 | 14, 10 |
| 표준담보(`D.stds`) | 190 | 415 |
| 담보 비교 행, 기본 기준 종형 | 171 | 270 |
| 담보 비교 행, 가장 많은 기준 종형 | 182(`EPOST_P500132_e9ef50`) | 330(`EPOST_P400083_33bf47`) |
| 급부유형별 행, 기본 기준 종형 | 진단 41, 수술 44, 치료 61, 입원 17, 통원 8 | 진단 87, 수술 56, 치료 73, 입원 19, 통원 9, 검사 10, 장해 6, 사망 4, 생활자금 3, 비용 3 |
| 행이 있는 대분류, 기본 기준 종형 | 5 | 11(특정질병보장 46, 상해보장 24, 장해보장 6, 치매간병보장 4, 사망보장 4, 비용배상보장 3이 더해짐) |
| `치료여정` 행 x 열 | 5 x 5 | 14 x 10. 모든 회사가 0인 행 3개(어린이보장, 임신출산보장, 치아보장) |
| 영업 인사이트 개정 검토 후보(묶음, 담보), 기본 기준 종형 | 18, 75 | 31, 117 |
| 셀 키 `g` | 82셀(기준 종형 6개), 기본 기준 종형 14셀 | 128셀(기준 종형 10개), 기본 기준 종형 14셀 |
| `CV.금액비교제외` 담보(그중 기본 기준 종형의 행에 있는 것) | 1(1) | 19(8) |
| 빌드 크기 | 16,837,144바이트. 커밋된 `site/proto/console4.html`과 sha256이 같음 | 20,996,518바이트 |

화면 측정(같은 두 빌드, 9가지 조건(3절 첫머리). 표에는 1920x1080, 1366x768, 1280x600, 터치 1024x1366, 380x800을 주로 적었고, 다른 조건에서 값이 다른 것만 따로 적음. 측정 스크립트는 6-3의 `check49.py`)

| 항목 | 기본 범위 | 넓힌 범위 |
| --- | --- | --- |
| 요약 바: 구간 이름과 수치가 자기 버튼 밖으로 나간 것 | 1600x900에서 1개, 터치 1024x1366에서 "통원 0/8"의 수치 1개(7px). 다른 조건 0 | 1920x1080에서 통원부터 비용까지 6구간, 1366x768과 1280x600에서 입원부터 비용까지 7구간, 터치 1024x1366에서 입원부터 비용까지 7구간 |
| 요약 바: 오버플로를 숨기는 상위 요소에 가려진 글자 | 1600x900에서 1px. 다른 조건 0 | 마지막 구간 "비용 0/3"의 수치가 1920x1080 23px, 1366x768 26px, 1280x600 30px, 터치 1024x1366 15px 잘림 |
| 요약 바: 이웃 구간과 겹친 글자와 링 | 0 | 1366x768 5건(예: "검사 0/10"의 수치와 장해 구간의 링), 터치 1024x1366에서 "0/3"과 "비용" 겹침 |
| 요약 바: 자기 구간 버튼 밖으로 나간 눈금 | 1600x900 14개, 터치 1024x1366 26개(이웃 구간 눈금과 겹침 14개). 다른 조건 0 | 1920x1080 98, 1366x768 103, 1280x600 113, 터치 1024x1366 147(전체 270개 가운데) |
| 상세 영역 페이지 수(진단, 수술, 치료) | 1920x1080 1, 1, 2 / 1366x768 2, 2, 2 / 1280x600 2, 2, 2 / 터치 1024x1366 2, 3, 3 | 1920x1080 2, 2, 2 / 1366x768 4, 3, 3 / 1280x600 3, 3, 3 / 터치 1024x1366 5, 4, 4 |
| 페이지를 끝까지 넘겨 도달한 막대 | 171/171 | 270/270, 330행 종형 330/330 |
| 같은 페이지 안에서 보이는 이름이 같은 막대 쌍, 대분류 머리 잘림 | 0, 0 | 0, 0 |
| 상세 표 모달 "치료 단계별 담보 현황" 그리드 | 그리드 열 7, 머리 셀 7 | 그리드 열 7(`tab4.css` 155행 고정)인데 머리 셀 12. 머리가 두 행으로 나뉘고 대분류 행이 열과 어긋남(1366x768, 1920x1080에서 캡처로 확인) |
| 같은 표의 "표 복사" | 머리 8셀, 모든 행 8셀 | 머리 13셀, "기타(주요 단계 밖)" 행 8개가 8셀 |
| 영업 인사이트 문서 높이, 380x800 / 터치 1024x1366 | 30,376px / 16,513px | 39,005px / 20,649px |
| 전체 요약의 담보 비교 막대 | 5개 | 10개. 1920x1080에서 SVG 459px, 들어갈 자리 462px. 겹침과 잘림 없음 |
| 탭 6개의 가로 오버플로, 잘린 패널, 콘솔 오류, 외부 요청(5조건) | 0 | 0 |

- 상세 표 모달의 "상세 표 보기" 버튼은 터치 1024x1366과 380x800에서 숨겨져 있습니다(지금 화면도 같음). 그리드는 폭 1280 이상의 조건에서 측정합니다.
- 380x800의 담보 비교 막대 행 아래 설명(`.cvh-sub`)은 기본 범위에서도 말줄임으로 표시됩니다. 이번 범위가 아닙니다(5절).

### 1-2. 테스트 빌드 둘

| 이름 | 무엇 | 만드는 법 |
| --- | --- | --- |
| 기본 | 커밋된 자료와 화면 범위. 화면이 바뀌면 안 되는 기준(달라져도 되는 곳은 4절) | `python proto_src/console4/build.py` |
| 넓힌 범위 | 커밋된 자료에 `--scope all`(대분류 14, 급부유형 10, 표준담보 415) | 아래 명령 |

저장소 루트에서 실행합니다. 저장소 안의 파일만 씁니다.

```bash
mkdir -p out
# 0. 고치기 전 비교용(처음 한 번만). 기본 범위는 커밋된 화면, 넓힌 범위는 고치기 전 코드로 만든다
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

- 고치기 전에 1번 명령만 실행하면 `git status`가 깨끗해야 합니다(Claude 쪽에서 같은 명령의 결과가 커밋된 화면과 sha256까지 같았습니다).
- 넓힌 범위 자료는 `out/`(git 제외 폴더)에만 쓰고 커밋하지 않습니다. 화면 범위를 넓히는 것은 Claude가 설정으로 하는 일이고, 그 전에 커밋되는 자리에 넓힌 자료가 들어가면 배포 화면이 바뀝니다. 그래서 `--scope all`로 커밋되는 자리에 쓰려 하면 스크립트가 멈춥니다: `export_app_data.py`에 `--out`을 주지 않으면(`proto_src/console4`) 종료 코드 1, `build_data.py`에 출력 경로를 주지 않으면(`proto_src/graph/graph.json`) 종료 코드 1. `build.py`는 막지 않으므로 넓힌 범위의 출력 경로(`out/console4_wide.html`)를 꼭 줍니다.
- `export_app_data.py`는 손으로 쓴 코드(`tab4.src.js` 등)를 `--out` 폴더가 아니라 `proto_src/console4`에서 읽어 `tab4.js`를 만듭니다. 복사한 폴더의 원본을 고치지 말고 `proto_src/console4`를 고친 뒤 2번을 다시 실행합니다.
- 기본 기준 종형 말고도 담보가 가장 많은 종형(`EPOST_P400083_33bf47`, 넓힌 범위 330행)에서 확인합니다(`check49.py --base`).

### 1-3. 읽을 자료

- `proto_src/console4/API.md`: "담보 비교의 치료 단계와 보장 분야", "금액 없는 급부", "대표 급부 순서, 종별 수술비, 금액 비교를 하지 않는 담보", "화면에 싣는 범위" 절.
- `docs/proposals/용어_대조표.md`의 항목 14(치료 단계별 담보 현황), 항목 153(보장 대분류), 항목 195~202(급부유형과 다섯 급부유형 이름은 그대로). 항목 14의 확정안은 이 지시서의 문구 변경(7절)이 머지될 때 Claude가 함께 고칩니다.

## 2. 남은 고정 전제 (관계 그래프 밖)

넓힌 범위 빌드에서 측정과 코드로 확인한 것만 적었습니다. "바꾼 뒤" 열은 기록에 채웁니다.

| 파일 | 행(`22e62be`) | 지금 | 번호 |
| --- | --- | --- | --- |
| `tab4.src.js` | 913 `tickW`, 919~940 `ovSegsHTML`, 440 `positionOvBracket` | 구간 폭이 `--seg-n: max(4, 행 수)` 비례와 `flex`로 정해지고, 눈금 폭(`tickW`)과 간격은 화면 폭으로만 정해짐. 구간 10개에서 작은 구간의 머리와 큰 구간의 눈금이 버튼 밖으로 나감 | 3절 1번 |
| `tab4.css` | 11~24, 129~147 | `.cv-ov-segs` 한 행 `inline-flex`, `.cv-ov-sh` `nowrap`, `.cv-ov-ticks` 간격 3px(1000~1599px 2px, 999px 이하 1px) | 3절 1번 |
| `tab4.src.js` | 932 | 접근성 이름 "`{유형}` 단계 보기 (`{보유}`/`{전체}`)"가 코드에 직접 적혀 있음 | 3절 1번, 7절 |
| `tab4.css` | 155 | `.cvj` 그리드 `minmax(156px,1.1fr) repeat(5,minmax(108px,1fr)) minmax(112px,1fr)`, `min-width:860px` | 3절 2번 |
| `tab4.css` | 466 | 인쇄 `#print-root .cvj` 그리드 `110px repeat(6,minmax(0,1fr))`(열 다섯과 합계) | 3절 2번 |
| `tab4.src.js` | 1692~1747 `journeyHTML` | 모든 회사가 0인 대분류 행도 그대로 그림. 1718행 "단계 합계", 1737행 "보장 대분류와 치료 단계마다 표준담보를 집계합니다"가 코드에 직접 적혀 있음 | 3절 2번, 7절 |
| `tab4.src.js` | 2224~2232 `copyJourney` | 2230행 기타 행이 빈 셀 다섯(`'', '', '', '', ''`)을 직접 적음. 넓힌 범위에서 머리 13셀, 기타 행 8셀 | 3절 2번 |
| `tab4.src.js` | 50~88(`nonMonKind`, `payText`, `baseText`, `redText`, `redShort`, `formText`), 1179 `condTable`(1187~1193, 1245~1258), 1947 `compCell`, 2239 `copyTable`(2255) | 금액 없는 급부(`CV.지급기준`)만 지급 형태 이름으로 표시. 셀 키 `g`와 `CV.금액비교제외`는 읽지 않음. 예: 기본 범위에서 질병 수술비의 현대해상 셀(`g` = "최고 종 금액을 알 수 없음")과 그 밖의 급여 특정시술 치료비의 메리츠화재 셀(`금액비교제외` = 차등지급)이 다른 셀과 같은 지급 표기로 보임 | 3절 3번 |
| `tab5.js` | 139~160 `revHTML` | 개정 검토 후보 묶음의 담보를 모두 펼쳐 그림 | 3절 4번 |
| `core.js` | 191, 192, 706, 709, 712, 718, 768, 777 | 문구 표 `COPY`의 "치료 단계" 문구. 검사, 장해, 사망, 생활자금, 비용은 치료 단계가 아님 | 7절 |

초안(2026-12-02)에 있었으나 지금 자료에서는 고칠 필요가 없어 뺀 것:

- `tab4.src.js` 8행 `STEPS`, `core.js` 1552행 `coverStageStacks`, `tab3.js` 15행 `TYPE_ORDER`: 모두 `치료여정.열`을 읽는데, 열이 화면 범위의 급부유형 전부를 포함하게 돼 빠지는 담보가 없습니다(기준 종형 10개 모두 0건).
- `tab4.src.js` 360행 `domainOrderOf`의 다섯 이름 대체값: 자료가 `치료여정.행`을 늘 주므로(넓힌 범위 14개) 쓰이지 않습니다.
- `tab4.src.js` 385행 `measureZoomLayout`와 막대 이름 `.cvp-lbl`: 넓힌 범위에서도 모든 막대가 페이지로 도달하고(270/270, 330/330), 같은 페이지 안 보이는 이름이 같은 쌍과 대분류 머리 잘림이 0입니다.
- `tab1.js` 132행 `coverPillarsSVG`: 막대 10개가 들어갈 자리 안에 그려지고 막대 이름 글자가 없어 겹칠 것이 없습니다.
- `tab4.src.js` 2264행 `concl`: 문장 안의 급부유형 나열이 10개가 돼도 문단으로 개행되고 오버플로가 없습니다.

## 3. 고칠 것 (번호 차례대로)

화면의 기준 해상도는 1920x1080, 1600x900, 1366x768, 1280x800이고, 낮은 높이 1280x600, 1366x650, 터치 1280x680, 터치 1024x1366, 터치 380x800(이하 "9가지 조건")도 봅니다. 터치 조건은 `has_touch=True, is_mobile=True`로 엽니다.

모든 번호에 공통으로 지킬 것:

- 글자 크기를 줄여서 맞추지 않습니다. 새 색을 들이지 않습니다.
- 급부유형과 대분류의 이름, 차례, 수치는 자료 값 그대로 씁니다. 화면에서 다시 세거나 묶지 않습니다.
- 기본 범위 화면은 4절에 적은 곳 말고는 바뀌지 않아야 합니다.

### 1번. 담보 비교 요약 바의 구간 배치

- **자리**: `tab4.src.js` 913행 `tickW`, 919~940행 `ovSegsHTML`, 440행 `positionOvBracket`, `tab4.css`의 `.cv-ov-*`(11~24행, 129~147행).
- **현상**: 1-1의 측정 표 "요약 바" 네 행. 구간이 10개가 되면 행이 3~10개인 구간의 버튼 폭(1366x768에서 53~67px)이 머리 폭(링, 이름, 수치 72~98px)보다 좁고, 행이 많은 구간의 눈금 영역(1366x768 진단 520px)이 버튼 폭(305px)보다 넓습니다.
- **보일 것(값)**:
  1. 각 구간 버튼의 폭은 "머리 폭"과 "눈금 영역 폭" 가운데 큰 값 이상입니다. 머리(`.cv-ov-sh`의 링, 이름, 수치)의 구성과 글자 크기는 지금 그대로 둡니다.
  2. "한 행에 들어간다"는 모든 구간 버튼이 1의 폭을 지키고 구간 사이 간격(지금 값: 1000px 이상 14px, 999px 이하 5px)을 더해 요약 바(`#cv-ov-strip`)의 폭 안에 놓이는 것입니다. 한 행에 들어가고 지금 배치가 1을 이미 지키면 지금 배치를 그대로 씁니다(기본 범위의 1920x1080, 1366x768, 1280x800, 1280x600, 1366x650, 터치 1280x680이 여기에 해당하고, 결과가 바뀌면 안 됩니다).
  3. 한 행에 들어가지 않으면 눈금을 먼저 줄입니다. 눈금 폭을 지금 값(`tickW`: 1600px 이상 6px, 1000px 이상 4px, 480px 미만 2px, 그 밖 3px)에서 3px, 2px 차례로 줄이고, 줄일 때 눈금 간격은 1px로 합니다. 2px보다 작게 하지 않습니다.
  4. 눈금 폭 2px, 간격 1px에서도 한 행에 들어가지 않으면 구간을 두 행으로 배치합니다. 첫 행은 앞에서부터 `ceil(구간 수 / 2)`개(넓힌 범위에서는 진단, 수술, 치료, 입원, 통원), 둘째 행은 나머지입니다. 두 행에서도 1번과 3번의 규칙을 행마다 지킵니다. 선택 표시(`#cv-ov-brk`)는 선택한 구간이 있는 행의 아래에 놓습니다.
  5. 719px 이하의 두 행 그리드(`tab4.css` 321행 `repeat(5,minmax(0,1fr))`, 눈금 숨김)는 지금 그대로 둡니다. 380x800에서 넓힌 범위의 10구간이 다섯씩 두 행으로 겹침 없이 나오는 것을 확인했습니다.
  6. 접근성 이름은 새 문구 키 `cvOvSegAriaTpl`(7절)로 바꿉니다.
- **끝내는 기준**(`check49.py`의 `strip`, `pages`):
  1. 기본 빌드와 넓힌 범위 빌드, 9가지 조건, 기본 기준 종형과 `EPOST_P400083_33bf47`: `spill` 0, `cut` 0, `tickOut` 0, `textOv` 0.
  2. 같은 조건에서 구간 분모의 합(`den`) = 담보 비교 행 수(`rows`). 넓힌 범위 기본 기준 종형 270, `EPOST_P400083_33bf47` 330.
  3. 같은 조건에서 `pages`의 `reach` = 담보 비교 행 수, `amb` 0, `headClip` 0(지금 값을 유지).
  4. 기본 빌드에서 고치기 전에 이미 네 값이 0인 조건(1920x1080, 1366x768, 1280x800, 1280x600, 1366x650, 터치 1280x680, 380x800)은 요약 바 캡처가 고치기 전(`out/base_before.html`)과 픽셀까지 같습니다. 1600x900(눈금 14개)과 터치 1024x1366(눈금 26개)은 지금 결함이 고쳐지므로 달라져도 됩니다.
  5. 9가지 조건, 탭 6개의 가로 오버플로 0px, 잘린 패널 0.

### 2번. 상세 표 모달의 급부유형별 담보 현황 그리드(지금 제목 "치료 단계별 담보 현황")

- **자리**: `tab4.src.js` 1692행 `journeyHTML`, 2224행 `copyJourney`, `tab4.css` 154~155행(`.cvj-w`, `.cvj`), 466행(인쇄. PR 20번 머지 뒤에는 469행).
- **현상**: 넓힌 범위에서 그리드 열은 7인데 머리 셀이 12라 머리가 두 행으로 나뉘고, 대분류 이름 셀이 일곱째 열에 놓이는 등 모든 행이 열과 어긋납니다. 표 복사는 머리 13셀, 기타 행 8셀입니다.
- **보일 것(값)**:
  1. 열 수 N은 `치료여정.열`의 길이입니다. 그리드는 `minmax(156px,1.1fr) repeat(N,minmax(108px,1fr)) minmax(112px,1fr)`, 최소 폭은 N이 5 이하이면 지금 값 860px, N이 5보다 크면 `156 + 108N + 112 + 4(N + 1)`px(N = 10이면 1,392px)입니다. N은 CSS 변수(예: `--cvj-n`)로 넘깁니다.
  2. 최소 폭이 모달보다 넓으면 지금처럼 `.cvj-w` 안에서 가로로 스크롤합니다(페이지는 스크롤되지 않음). 이때 첫 열(대분류 이름과 회사 이름표, `.cvj-g`와 머리의 첫 셀)은 왼쪽에 고정하고, 배경은 담보 비교표의 고정 열과 같은 `--cv-sticky-bg`(불투명)를 씁니다.
  3. 모든 회사의 모든 열 값이 0인 대분류 행은 처음에 접습니다. 접은 행은 표의 맨 아래(합계 행 위)에 펼치기 행 하나로 모으고, 문구는 새 키 `cvJourneyZeroRowsTpl`(7절)입니다. 펼치기 방식은 기존 `details.zr-det`와 같게 합니다. 넓힌 범위 기본 기준 종형에서는 3행(어린이보장, 임신출산보장, 치아보장)이 접히고, 기본 범위에는 이런 행이 없어 펼치기 행도 나오지 않습니다.
  4. 인쇄(`#print-root .cvj`)는 `110px repeat(N + 1, minmax(0,1fr))`입니다(N = 5이면 지금과 같음). 인쇄에서는 접은 행도 모두 보입니다.
  5. 표 복사: 머리는 지금처럼 `보장 대분류, 종형, 열 N개, 합계`이고, 모든 행의 셀 수가 머리와 같습니다(기타 행의 빈 셀은 N개). 접은 행도 복사에 포함합니다. "단계 합계"와 "기타(주요 단계 밖)"는 7절의 문구 키로 바꿉니다.
  6. 셀 값은 자료(`S.기준별[ID].치료여정.종형[i].칸[행][열]`, `합계`, `전체`, `기타`) 그대로입니다.
- **끝내는 기준**(`check49.py`의 `journey`):
  1. 넓힌 범위 빌드, 폭 1280 이상의 일곱 조건: `gridCols` = N + 2 = 12, `headsOnFirstRow` = `heads` = 12, 모달 밖 `pageOverX` 0.
  2. 같은 조건에서 `copyBadRows` 0. 기본 빌드도 0(지금 0).
  3. 넓힌 범위 1366x768에서 `.cvj-w`를 가로로 끝까지 스크롤한 캡처에서 첫 열이 보이고 그 뒤 글자가 비치지 않습니다. 고정 첫 열 배경의 `getComputedStyle(...).backgroundColor` 알파가 1입니다(밝은 테마, 다크 모드).
  4. 넓힌 범위 기본 기준 종형에서 처음에 보이는 대분류 행 11, 펼친 뒤 14. 기준 종형 10개 모두 화면 셀 값이 자료와 같습니다(스크립트 대조 결과를 기록에 적음).
  5. 기본 빌드에서 그리드 캡처(1920x1080, 1366x768)가 고치기 전과 같습니다. 다른 곳은 7절의 문구 변경뿐입니다.

### 3번. 새 자료 키 표시: 셀의 `g`와 `CV.금액비교제외`

- **읽을 자료**: `API.md`의 "대표 급부 순서, 종별 수술비, 금액 비교를 하지 않는 담보" 절.
  - `CV.b[기준종형ID].rows[k][1][열].g`: "종별 차등(최고 종 기준)"(대표가 종별 급부이고 최고 종 금액으로 비교함) 또는 "최고 종 금액을 알 수 없음"(그 셀을 금액 비교에서 뺌). 커밋된 자료에 이미 있습니다: 기준 종형 6개, 82셀. 기본 기준 종형은 14셀입니다.

    | 담보 | 종별 차등(최고 종 기준) | 최고 종 금액을 알 수 없음 |
    | --- | --- | --- |
    | 질병 수술비(`STD_CM_SURG_DISEASE`) | 우체국 | 현대해상, 메리츠화재, 삼성화재 |
    | 여성 생애주기 주요수술비(종별)(`STD_CM_SURG_FEMALE`) |  | 현대해상 |
    | 종별 수술비(최고 종 기준)(`STD_CM_SURG_GRADE`) | 한화생명, KB라이프생명 | 메리츠화재 |
    | 상해 수술비(`STD_CM_SURG_INJURY`) | 우체국, 한화생명, 삼성생명 | 현대해상, 메리츠화재, 삼성화재 |

  - `CV.금액비교제외` = `{표준담보ID: 지급 형태 이름}`(분할지급, 실손보상, 차등지급), `CV.금액비교제외글` = 설명 글. 기본 범위에 1개(그 밖의 급여 특정시술 치료비 `STD_CM_TX_PROCEDURE`, 차등지급. 기본 기준 종형에서는 메리츠화재만 보유), 넓힌 범위에 19개입니다. 넓힌 범위 기본 기준 종형의 행에 있는 것은 8개입니다: 암 생활자금(분할지급), 보험료 납입지원금, 통합생활지원비(월간 한도), 그 밖의 급여 특정시술 치료비, 골절 진단비(종류, 부위, 등급별 차등), 일상생활중 배상책임, 법률비용(소송), 가전제품 수리비용.
- **자리**: 상세 패널의 회사별 조건 표(`condTable`, 1187~1193행의 우체국 항목과 1245~1258행의 회사별 행), 상세 표 모달의 담보 비교표 셀(`compCell`, 1947행), "비교표 복사"(`copyTable`, 2255행). 모두 `payText`, `baseText`, `redText`, `redShort`, `formText`(50~88행)를 거칩니다.
- **보일 것(값)**:
  1. `g`가 "종별 차등(최고 종 기준)"인 셀: 지급 금액은 지금 그대로입니다. 상세 패널 조건 표의 지급 형태 값 뒤에 `g` 글을 중립 태그(`ui.tag`)로 붙이고, 모달 담보 비교표 셀은 셀의 `title`에 `g` 글을 더합니다(이미 `title`이 있으면 ", "로 이어 붙임).
  2. `g`가 "최고 종 금액을 알 수 없음"인 셀: 지급 자리(상세 패널의 지급 값, 모달 셀의 `.pv`, 복사의 지급 셀)에 금액 대신 `g` 글을 씁니다. 같은 셀의 다른 급부 금액으로 대신하지 않습니다. 면책, 감액, 지급 형태는 지금 그대로입니다.
  3. `CV.금액비교제외`에 든 담보의 모든 회사 셀: 금액 없는 급부(지금 `nonMonKind`가 하는 것)와 같은 표기로 합니다. 지급과 지급 형태 자리에 지급 형태 이름(`CV.금액비교제외[표준담보ID]`), 기준 가입금액 자리에 `nonMonCopy('기준')`, 감액 자리에 `nonMonCopy('감액')`을 씁니다. 이 담보를 선택했을 때 상세 패널의 회사별 조건 표 바로 위에 `CV.금액비교제외글`을 `.note` 한 문단으로 보입니다. 근거 목록(`evidenceList`)의 급부명과 원문 금액은 지금처럼 보여도 됩니다.
  4. 글은 자료 값을 그대로 씁니다. 비교 결과(우위, 열위)와 그 색, 보장금액 비교 구역(요청 45)의 표기는 바꾸지 않습니다.
- **끝내는 기준**:
  1. 기본 빌드, `g`가 있는 82셀 전부(기준 종형 6개): 상세 패널과 모달 담보 비교표에서 1, 2의 표기가 자료와 같습니다(스크립트 대조 결과를 기록에 적음). "최고 종 금액을 알 수 없음" 셀의 지급 자리에 금액 표기("만원", "억원", "가입금액의")가 나오지 않습니다.
  2. 기본 빌드의 그 밖의 급여 특정시술 치료비, 넓힌 범위 기본 기준 종형의 8개 담보: 보유한 회사 셀마다 지급 자리에 지급 형태 이름이 보이고, 선택하면 상세 패널에 `CV.금액비교제외글`이 한 번 보입니다.
  3. "비교표 복사"의 지급 셀이 모달 셀의 `.pv` 글자와 같습니다.
  4. 기본 빌드에서 `g`가 없는 셀과 `금액비교제외`가 아닌 담보의 표기는 고치기 전과 같습니다.

### 4번. 영업 인사이트의 개정 검토 후보 목록 접기

- **자리**: `tab5.js` 139~160행 `revHTML`.
- **현상**: 넓힌 범위에서 개정 검토 후보가 31묶음 117담보(기본 범위 18묶음 75담보)로 늘어, 380x800 문서 높이가 39,005px(기본 범위 30,376px), 터치 1024x1366이 20,649px(16,513px)입니다. 잘림과 오버플로는 없습니다.
- **보일 것(값)**: 묶음의 담보(`.ins-rl > li`)가 5개를 넘으면 처음 5개만 보이고, 나머지는 같은 목록 끝의 `details.zr-det` 안에 둡니다. 요약 문구는 새 키 `insRevMoreTpl`(7절)입니다. 묶음 머리의 "담보 n" 태그와 개수는 자료 그대로 둡니다. 접힌 담보가 선택된 상태로 그릴 때는 펼친 상태로 그립니다. 복사(`ins-copy-rev`)와 인쇄는 접은 담보를 포함합니다.
- **끝내는 기준**(`check49.py`의 `ins`):
  1. 기본 기준 종형, 처음 보이는 담보 수(`shown`): 기본 빌드 50(전체 75), 넓힌 범위 84(전체 117). 묶음마다 보이는 담보 5개 이하.
  2. 모두 펼치면 `shown` = `all`(75, 117).
  3. 380x800과 터치 1024x1366의 영업 인사이트 문서 높이를 기본 빌드와 넓힌 범위 빌드 모두 고치기 전과 후로 기록에 적습니다(상한은 두지 않음).
  4. 9가지 조건에서 잘린 패널 0, 가로 오버플로 0.

## 4. 기본 범위 화면에서 달라져도 되는 곳

기본 빌드(`python proto_src/console4/build.py`)에서 아래 말고는 고치기 전(`out/base_before.html`)과 같아야 합니다. 비교는 1920x1080과 1366x768의 탭 6개 DOM 글자와 캡처로 합니다.

1. 담보 비교 요약 바: 1600x900과 터치 1024x1366의 구간 폭과 눈금 배치(3절 1번). 다른 조건은 바뀌지 않음.
2. 담보 비교 요약 바의 접근성 이름(7절 `cvOvSegAriaTpl`).
3. 급부유형별 담보 현황 그리드와 상세 표 모달의 제목, 설명, 합계 행 이름, 표 복사의 행 이름(7절의 문구). 그리드의 열과 값은 그대로.
4. `g`가 있는 82셀의 표기와 `title`, 그 밖의 급여 특정시술 치료비의 셀 표기와 상세 패널 설명 문단, 비교표 복사의 해당 셀(3절 3번).
5. 영업 인사이트 개정 검토 후보에서 5개를 넘는 묶음의 접기(기본 기준 종형 5묶음, 25담보가 접힘).

전체 요약, 고객군과 시장, 인수기준 비교, 관계 그래프 탭과 담보 비교의 상세 영역, 상세 패널의 다른 항목, 보장금액 비교 구역은 바뀌지 않아야 합니다.

## 5. 고치지 않을 것

- 관계 그래프 탭(`tab6.js`, `tab6.css`)과 점검 도구 `graph_check.py`. 기본 빌드의 `graph_check.py`는 지금 상태 280개 가운데 실패 1개(종형 구성 단계의 항목 3개: "KB라이프에는 있고 우체국에는 없는 담보입니다"의 "KB"를 기관코드로 읽는 오탐 2건과 한화생명 종형 구성의 선 교차 336)입니다. 오탐 수정은 관계 그래프 쪽 지시서(요청 48을 다시 낼 때)에 넣으므로 이 문서에서는 고치지 않습니다.
- 화면 자료와 그 키, 계산 코드(`src/postlife/`). 치료여정의 열과 행, 대분류와 급부유형의 차례, 개정 검토 후보의 분류, 비교 결과는 자료 쪽이 정합니다. 필요한 값이 없으면 PR 글의 "데이터 요청"에 적습니다.
- 2절 아래에 적은 "고칠 필요가 없어 뺀 것"(상세 영역의 페이지 나눔, 전체 요약의 막대, 인수기준 비교의 구성 예시 정렬 등). 회귀가 없는지만 확인합니다(6절).
- 380x800의 담보 비교 막대 행 설명(`.cvh-sub`) 말줄임과 "상세 표 보기" 버튼이 터치 1024x1366과 380x800에서 숨겨지는 것(지금 화면부터 있는 현상).
- 지금의 비교 결과(칩, 막대, `쌍판정`, `판정요약`)와 그 색, 범례, 보장금액 비교 구역(요청 45)의 표기.
- 덱(`proto_src/deck/`, `site/deck/`), 작품설명서(`proto_src/form/`).

## 6. 수정할 수 있는 파일과 금지 파일, 확인 방법

### 6-1. 파일

- 수정 가능:
  - `proto_src/console4/tab4.src.js`(고친 뒤 `python proto_src/console4/gen_cover.py --assemble`로 `tab4.js`를 다시 조립), `tab4.css`(PR 20번 머지 전이면 보장금액 비교 표 규칙 제외)
  - `tab5.js`, `tab5.css`(3절 4번)
  - `core.js`: 문구 표 `COPY`의 `gr`로 시작하지 않는 키(7절의 키만)
  - `style.css`(`details.zr-det`를 그대로 쓸 수 없을 때만)
  - 빌드 산출물 `site/proto/console4.html`(`python proto_src/console4/build.py`로만), `proto_src/console4/tab4.js`(`gen_cover.py --assemble`로만), 기록 `docs/antigravity_log.md`
- 수정 금지: `tab6.js`, `tab6.css`, `graph_check.py`, `shoot.py`, `terms_check.py`, `tab1.js`, `tab2.js`, `tab3.js`(2절에서 뺀 것), 화면 자료(`proto_src/console4/*.json`, `tab3.js`의 자료 행), `src/`, `scripts/`, `proto_src/graph/`, `proto_src/deck/`, `proto_src/form/`, `tests/`, `data/`, `docs/`(기록 파일 제외), `presentation_animation/`, `site/`의 다른 파일. 측정 스크립트가 더 필요하면 저장소 밖에 두고 결과만 기록합니다.

### 6-2. 확인 명령

1. `python proto_src/console4/gen_cover.py --assemble`, `python proto_src/console4/build.py`. 다시 빌드해도 `git status`가 깨끗해야 합니다.
2. 1-2의 2번 명령으로 넓힌 범위 빌드를 만들고 아래 3번으로 측정합니다.
3. `check49.py`(6-3)를 저장소 밖 임시 폴더에 두고 저장소 루트에서 실행합니다.

```bash
python <임시 폴더>/check49.py out/base_before.html out/c49_base_before.json
python <임시 폴더>/check49.py site/proto/console4.html out/c49_base_after.json
python <임시 폴더>/check49.py out/console4_wide_before.html out/c49_wide_before.json
python <임시 폴더>/check49.py out/console4_wide.html out/c49_wide_after.json
python <임시 폴더>/check49.py out/console4_wide.html out/c49_wide_big.json 1920x1080,1366x768,1024x1366t --base EPOST_P400083_33bf47
```

4. `python proto_src/console4/terms_check.py --built`: 0건.
5. `python proto_src/console4/graph_check.py`(기본 빌드): 실패 항목이 고치기 전과 같습니다(지금 상태 280개, 실패 1개, 항목 3개. 5절). 관계 그래프가 바뀌지 않았는지 보는 것입니다.
6. `python proto_src/console4/shoot.py <폴더>`: 콘솔 오류 0, 외부 요청 0.
7. `python -m pytest -q`: 실패 0. 통과 수를 기록에 적습니다.
8. 4절의 비교: 기본 빌드의 1920x1080, 1366x768에서 탭 6개의 DOM 글자와 캡처를 고치기 전과 비교해 달라진 곳이 4절의 목록 안에 있는지 확인하고, 달라진 곳의 목록을 기록에 적습니다.

### 6-3. 측정 스크립트 `check49.py`

Playwright(Chromium)가 필요합니다. Claude 쪽에서 이 스크립트로 고치기 전 두 빌드를 측정해 1-1의 측정 표와 같은 값이 나오는 것을 확인했습니다(아래 출력 예).

```python
"""요청 49 측정. 저장소 밖 임시 폴더에 두고 실행한다(스크립트와 출력은 커밋하지 않는다).
쓰기: python check49.py <HTML> <결과 JSON> [조건,...] [--base 종형ID]
조건 끝의 t 는 터치(has_touch, is_mobile). 생략하면 1920x1080,1600x900,1366x768,1280x800,1280x600,1366x650,1280x680t,1024x1366t,380x800t.
조건마다 측정하는 것
  view    : 탭 6개의 가로 오버플로(px), 잘린 패널(tests/test_console4_build.py 와 같은 계산식), 문서 높이
  strip   : 담보 비교 요약 바의 구간마다 이름과 수치가 자기 버튼 밖으로 나간 수(spill), 오버플로를 숨기는 상위 요소에 가려진 px(cut),
            자기 버튼 밖 눈금 수(tickOut), 이웃 구간의 이름, 수치, 링 상자 겹침(textOv), 구간 분모 합과 담보 비교 행 수
  pages   : 구간마다 페이지 수, 페이지를 끝까지 넘겨 본 막대 수(reach), 같은 페이지 안 보이는 이름이 같은 막대 쌍(amb), 대분류 머리 잘림
  journey : 상세 표 모달의 급부유형별 담보 현황 그리드의 열 수와 머리 셀 수, 같은 행(top)에 놓인 머리 셀 수, 표 복사의 머리와 행 셀 수 불일치 행
  ins     : 영업 인사이트 개정 검토 후보의 묶음 수, 처음 보이는 담보 수, 펼친 뒤 담보 수
  errs    : 콘솔 오류, 외부 요청
"""
import json, sys
from pathlib import Path
from playwright.sync_api import sync_playwright

args = [a for a in sys.argv[1:]]
base = None
if '--base' in args:
    i = args.index('--base'); base = args[i + 1]; del args[i:i + 2]
HTML, OUT = args[0], args[1]
SIZES = (args[2] if len(args) > 2 else '1920x1080,1600x900,1366x768,1280x800,1280x600,1366x650,1280x680t,1024x1366t,380x800t').split(',')

VIEW = """() => { const de = document.documentElement; const clipped = [];
  for (const el of document.querySelectorAll('body *')) { const s = getComputedStyle(el);
    if (s.display === 'none' || s.visibility === 'hidden' || el.closest('#print-root,.bg')) continue;
    if ((s.overflowY === 'hidden' || s.overflowY === 'clip') && el.clientHeight > 60 && el.getBoundingClientRect().width >= 40 && el.scrollHeight - el.clientHeight > 6)
      clipped.push((el.id || String(el.className.baseVal ?? el.className).split(' ')[0]) + ' ' + el.clientHeight + '<' + el.scrollHeight); }
  return {overX: de.scrollWidth - innerWidth, clipped, docH: Math.max(de.scrollHeight, document.body.scrollHeight)}; }"""
STRIP = """() => { const segs = [...document.querySelectorAll('#cv-ov-segs .cv-ov-seg')];
  const box = e => e.getBoundingClientRect();
  const ov = (a, b) => Math.min(a.right, b.right) - Math.max(a.left, b.left) > 0.5 && Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top) > 0.5;
  let spill = 0, cut = 0, tickOut = 0, textOv = 0, den = 0;
  segs.forEach((g, i) => { const gb = box(g);
    den += Number(((g.querySelector('.cv-ov-cnt') || {}).textContent || '0/0').split('/')[1].replace(/,/g, ''));
    g.querySelectorAll('.cv-ov-nm,.cv-ov-cnt').forEach(e => { const r = box(e);
      if (r.right > gb.right + 0.5 || r.left < gb.left - 0.5) spill++;
      let vis = [r.left, r.right];
      for (let p = e.parentElement; p; p = p.parentElement) if (getComputedStyle(p).overflowX !== 'visible') { const q = box(p); vis = [Math.max(vis[0], q.left), Math.min(vis[1], q.right)]; }
      cut += Math.max(0, Math.round(r.right - vis[1])) + Math.max(0, Math.round(vis[0] - r.left)); });
    g.querySelectorAll('.cv-tick').forEach(t => { const r = box(t); if (r.width > 0 && (r.right > gb.right + 0.5 || r.left < gb.left - 0.5)) tickOut++; });
    segs.slice(i + 1).forEach(h => g.querySelectorAll('.cv-ov-nm,.cv-ov-cnt,.cv-ov-ring').forEach(a => h.querySelectorAll('.cv-ov-nm,.cv-ov-cnt,.cv-ov-ring').forEach(b => { if (ov(box(a), box(b))) textOv++; }))); });
  return {segs: segs.length, spill, cut, tickOut, textOv, den, rows: App.cover && App.cover.rawB ? App.cover.rawB(App.state.base).rows.length : null}; }"""
PAGE = """() => { const cv = document.createElement('canvas').getContext('2d'); const labs = [];
  for (const sl of document.querySelectorAll('#cv-pillar-stage .cvp-slot')) { const l = sl.querySelector('.cvp-lbl'); if (!l) continue;
    const cs = getComputedStyle(l); cv.font = `${cs.fontStyle} ${cs.fontWeight} ${cs.fontSize} ${cs.fontFamily}`;
    const txt = l.textContent.trim(); let vis = txt;
    if (l.scrollWidth > l.clientWidth + 0.5) { let acc = ''; for (const ch of txt) { if (cv.measureText(acc + ch + '…').width > l.clientWidth) break; acc += ch; } vis = acc + '…'; }
    labs.push([sl.dataset.sid, vis]); }
  const heads = [...document.querySelectorAll('#cv-pillar-stage .cv-dom-brk')];
  const headClip = heads.filter(h => [h, ...h.querySelectorAll('*')].some(e => e.scrollWidth > e.clientWidth + 0.5 && getComputedStyle(e).overflowX !== 'visible')).length;
  const ind = (document.querySelector('.cv-page-ind') || {}).textContent || '1/1';
  return {labs, headClip, heads: heads.length, ind: ind.trim()}; }"""
JOURNEY = """() => { const g = document.querySelector('.cvj'); if (!g) return null;
  const hs = [...g.querySelectorAll('.cvj-h')]; const top0 = hs.length ? Math.round(hs[0].getBoundingClientRect().top) : 0;
  const sc = g.closest('.cvj-w');
  return {gridCols: getComputedStyle(g).gridTemplateColumns.split(' ').length, heads: hs.length,
          headsOnFirstRow: hs.filter(h => Math.round(h.getBoundingClientRect().top) === top0).length,
          rows: g.querySelectorAll('.cvj-g').length, scrollX: sc ? sc.scrollWidth - sc.clientWidth : null}; }"""
INS = """() => { const gs = [...document.querySelectorAll('.ins-rg')]; const vis = e => !!(e.offsetWidth || e.offsetHeight || e.getClientRects().length);
  return {groups: gs.length, shown: gs.reduce((a, g) => a + [...g.querySelectorAll('.ins-rl > li')].filter(vis).length, 0),
          all: gs.reduce((a, g) => a + g.querySelectorAll('.ins-rl > li').length, 0)}; }"""

res = {}
with sync_playwright() as p:
    br = p.chromium.launch()
    for sz in SIZES:
        touch = sz.endswith('t'); w, h = map(int, sz.rstrip('t').split('x'))
        ctx = br.new_context(viewport={'width': w, 'height': h}, has_touch=touch, is_mobile=touch); pg = ctx.new_page()
        errs, reqs = [], []
        pg.on('console', lambda m: errs.append(m.text[:120]) if m.type == 'error' else None)
        pg.on('pageerror', lambda e: errs.append(str(e)[:120]))
        pg.on('request', lambda r: reqs.append(r.url[:100]) if not r.url.startswith(('file:', 'data:', 'blob:', 'about:')) else None)
        pg.goto(Path(HTML).resolve().as_uri()); pg.wait_for_timeout(1200)
        pg.evaluate("() => App.set({ motion: 'off' })")
        if base:
            pg.evaluate("b => App.set({ base: b })", base); pg.wait_for_timeout(500)
        r = {'view': {}}
        for tab in ('brief', 'market', 'gate', 'cover', 'insight', 'graph'):
            pg.evaluate("t => App.go(t)", tab); pg.wait_for_timeout(1500 if tab == 'graph' else 800)
            r['view'][tab] = pg.evaluate(VIEW)
            if tab == 'insight':
                r['ins'] = pg.evaluate(INS)
        pg.evaluate("() => App.go('cover')"); pg.wait_for_timeout(800)
        r['strip'] = pg.evaluate(STRIP)
        pages, reach, amb, headClip = {}, set(), 0, 0
        for st in pg.evaluate("() => [...document.querySelectorAll('#cv-ov-segs .cv-ov-seg')].map(s => s.dataset.cvStep)"):
            pg.evaluate("s => document.querySelector(`#cv-ov-segs .cv-ov-seg[data-cv-step=\"${s}\"]`).click()", st); pg.wait_for_timeout(450)
            for _ in range(40):
                if pg.evaluate(PAGE)['ind'].startswith('1/'): break
                pg.evaluate("() => document.querySelector('.cv-pager button').click()"); pg.wait_for_timeout(200)
            n = int(pg.evaluate(PAGE)['ind'].split('/')[1])
            for i in range(n):
                q = pg.evaluate(PAGE); headClip += q['headClip']
                seen = {}
                for sid, v in q['labs']:
                    reach.add(sid); seen.setdefault(v, set()).add(sid)
                amb += sum(len(s) * (len(s) - 1) // 2 for s in seen.values())
                if i < n - 1:
                    pg.evaluate("() => { const b = document.querySelectorAll('.cv-pager button'); b[b.length - 1].click(); }"); pg.wait_for_timeout(220)
            pages[st] = n
        r['pages'] = {'pages': pages, 'reach': len(reach), 'amb': amb, 'headClip': headClip}
        cap = []
        pg.evaluate("() => { window.__cap = []; App.copyRows = (h, rows) => window.__cap.push([h.length, rows.map(x => x.length)]); }")
        if pg.evaluate("() => { const b = document.getElementById('cv-btn-tbl'); return !!(b && b.offsetWidth); }"):
            pg.evaluate("() => document.getElementById('cv-btn-tbl').click()"); pg.wait_for_timeout(1500)
            r['journey'] = pg.evaluate(JOURNEY)
            pg.evaluate("() => { const b = document.querySelector('[data-act=\"cv-copy-journey\"]'); b && b.click(); }"); pg.wait_for_timeout(200)
            cap = pg.evaluate("() => window.__cap")
            if cap:
                r['journey']['copyBadRows'] = sum(1 for x in cap[0][1] if x != cap[0][0])
            r['journey']['pageOverX'] = pg.evaluate("() => document.documentElement.scrollWidth - innerWidth")
        r['errs'] = {'console': errs, 'external': sorted(set(reqs))}
        res[sz] = r
        v = r['view']
        print(sz, 'overX', {k: x['overX'] for k, x in v.items()}, 'clipped', sum(len(x['clipped']) for x in v.values()),
              'strip', {k: r['strip'][k] for k in ('spill', 'cut', 'tickOut', 'textOv', 'den', 'rows')},
              'pages', r['pages'], 'journey', r.get('journey'), 'ins', r['ins'], 'errs', len(errs) + len(reqs))
        ctx.close()
    br.close()
Path(OUT).write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding='utf-8')
```

고치기 전 출력(Claude 쪽, 2026-12-03. 첫 행은 넓힌 범위 빌드 1366x768, 둘째는 기본 빌드 1600x900):

```
1366x768 overX {'brief': 0, 'market': 0, 'gate': 0, 'cover': 0, 'insight': 0, 'graph': 0} clipped 0 strip {'spill': 12, 'cut': 27, 'tickOut': 103, 'textOv': 5, 'den': 270, 'rows': 270} pages {'pages': {'진단': 4, '수술': 3, '치료': 3, '입원': 1, '통원': 1, '검사': 1, '장해': 1, '사망': 1, '생활자금': 1, '비용': 1}, 'reach': 270, 'amb': 0, 'headClip': 0} journey {'gridCols': 7, 'heads': 12, 'headsOnFirstRow': 7, 'rows': 15, 'scrollX': 0, 'copyBadRows': 8, 'pageOverX': 0} ins {'groups': 31, 'shown': 117, 'all': 117} errs 0
1600x900 overX {'brief': 0, 'market': 0, 'gate': 0, 'cover': 0, 'insight': 0, 'graph': 0} clipped 0 strip {'spill': 1, 'cut': 1, 'tickOut': 14, 'textOv': 0, 'den': 171, 'rows': 171} pages {'pages': {'진단': 2, '수술': 2, '치료': 2, '입원': 1, '통원': 1}, 'reach': 171, 'amb': 0, 'headClip': 0} journey {'gridCols': 7, 'heads': 7, 'headsOnFirstRow': 7, 'rows': 6, 'scrollX': 0, 'copyBadRows': 0, 'pageOverX': 0} ins {'groups': 18, 'shown': 75, 'all': 75} errs 0
```

## 7. 화면 문구

- 새 문구와 바꾼 문구는 `docs/proposals/용어_대조표.md`를 따릅니다. 급부유형과 대분류 이름은 자료 값 그대로 씁니다.
- 아래 표의 바꿀 문구는 Claude가 정한 값입니다. 한 글자도 바꾸지 않고 씁니다. 대조표에 없는 말이 더 필요하면 지어내지 말고 PR 글의 "문구 요청"에 적습니다.
- 급부유형이 다섯(진단, 수술, 치료, 입원, 통원)뿐인 기본 범위에서도 같은 문구를 씁니다.

| 키(위치) | 지금 | 바꿀 문구 |
| --- | --- | --- |
| `termJourneyTitle`(core.js 191), `cvJourneyTitle`(706) | 치료 단계별 담보 현황 | 급부유형별 담보 현황 |
| `termJourneyBody`(192) | 암, 뇌혈관, 심장 등 보장 대분류와 치료 단계가 만나는 셀마다 ... | 암, 뇌혈관, 심장 등 보장 대분류와 급부유형이 만나는 셀마다 회사별 표준담보 수를 비교한 표입니다. 보장 공백이나 담보 수 차이를 한눈에 확인하는 용도이며, 구체적인 조건 우열은 아래 담보 비교표에서 확인합니다. |
| `cvJourneyEtcTpl`(709) | 기타(5대 주요 단계 외 급부유형)는 {etc}입니다. 각 표준담보는 하나의 치료 단계에만 분류하며, ... | 기타(표의 열에 없는 급부유형)는 {etc}입니다. 각 표준담보는 하나의 급부유형에만 분류하며, 회사별 담보 수는 동일 담보가 중복되므로 합산하지 않습니다. |
| `cvJourneyNote`(712) | ... 셀을 클릭하면 해당 단계의 담보 목록이 ... | 막대 길이는 각 셀의 담보 수 비율(합계 행은 합계끼리 비교)을 나타냅니다. 셀을 클릭하면 해당 급부유형의 담보 목록이 아래 상세 패널에 표시되며, 조건 우열은 아래 담보 비교표에서 확인합니다. |
| `cvJourneyKicker`(718) | 치료 단계별 담보 현황, 기준 종형 | 급부유형별 담보 현황, 기준 종형 |
| `cvCopyJourneyTitle`(768) | 치료 단계별 담보 현황(표준담보 수) | 급부유형별 담보 현황(표준담보 수) |
| `cvModalTitle`(777) | `치료 단계별 담보 현황, ${TERM.noCompare}, 담보 비교표` | `급부유형별 담보 현황, ${TERM.noCompare}, 담보 비교표` |
| 새 키 `cvJourneyScopeNote`(tab4.src.js 1737의 직접 적힌 글) | 보장 대분류와 치료 단계마다 표준담보를 집계합니다 | 보장 대분류와 급부유형마다 표준담보를 집계합니다 |
| 새 키 `cvJourneyTypeSum`(tab4.src.js 1718, 2229) | 단계 합계 | 급부유형 합계 |
| 새 키 `cvJourneyEtcRow`(tab4.src.js 2230) | 기타(주요 단계 밖) | 기타(표의 열에 없는 급부유형) |
| 새 키 `cvOvSegAriaTpl`(tab4.src.js 932) | `{유형} 단계 보기 ({보유}/{전체})` | {type} 담보 보기 ({ours}/{total}) |
| 새 키 `cvJourneyZeroRowsTpl`(3절 2번) | 없음 | 모든 회사 0개인 보장 대분류 {n}개 |
| 새 키 `insRevMoreTpl`(3절 4번) | 없음 | 그 밖의 담보 {n}개 |

## 8. 기록과 PR 글

- `docs/antigravity_log.md` 맨 아래에 "2026-12-0X 요청 49: 보장 대분류 14개와 급부유형 10개를 받는 탭 보완과 새 키 표시" 절을 더합니다. 이전 절은 지우지 않습니다.
  - 2절 표의 "바꾼 뒤" 열.
  - 번호마다 고친 방법, 고친 파일, 끝내는 기준마다의 측정값(기본 빌드와 넓힌 범위 빌드, 고치기 전과 후). 1번은 조건별 `spill`, `cut`, `tickOut`, `textOv`, `den`과 `rows`, 두 행 배치가 쓰인 조건. 2번은 조건별 `gridCols`, `headsOnFirstRow`, `copyBadRows`, 접힌 행 수. 3번은 자료 대조 결과(셀 수와 불일치 수). 4번은 `shown`, `all`, 문서 높이.
  - 4절의 비교 결과(달라진 곳의 목록).
  - 6-2의 확인 결과(빌드, `graph_check.py`의 상태 수와 실패 항목, 용어 검사, `shoot.py`, 테스트 통과 수).
- PR 글에는 위 요약, 기본 빌드의 고치기 전과 후 캡처(1920x1080, 1366x768의 담보 비교 탭, 상세 표 모달), 넓힌 범위 빌드의 요약 바(1920x1080, 1366x768, 1280x600, 터치 1024x1366), 급부유형별 담보 현황 그리드(1366x768, 가로 스크롤 전과 끝), 영업 인사이트 캡처, 이 문서와 다르게 한 것과 이유, "데이터 요청"과 "문구 요청"(있으면)을 적습니다.
