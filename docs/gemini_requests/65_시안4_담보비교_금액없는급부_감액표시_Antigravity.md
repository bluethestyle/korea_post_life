# 요청 65. 담보 비교 탭에서 감액 값이 있는 금액 없는 급부의 감액 표시 (Antigravity 개발 에이전트용)

**요약**: 2026-12-14부터 금액 없는 급부(차등지급, 실손보상, 분할지급, 현물급부)에도 원문의 감액(예: 가입 뒤 1년 미만 50%)을 기록합니다. 자료 쪽(Claude 담당)은 감액 값이 있으면 비교 항목 글과 비교 결과에 이미 반영합니다. 화면 코드(`tab4.src.js`의 `redText`, `redShort`)는 금액 없는 급부이면 감액 값과 상관없이 "원문 확인"을 표시해, 상세 패널의 비교 항목은 "1년 50%"인데 같은 패널의 조건 표와 담보 비교표는 "원문 확인"으로 어긋납니다. 감액 값이 있는 금액 없는 급부는 금액 급부와 같은 글("1년 이내 50%", 짧은 글 "1년 50%")을 표시하도록 고칩니다. 지금 주간 마감 자료에는 감액 값이 있는 금액 없는 급부가 없어 화면에 보이는 것은 바뀌지 않습니다. 새 브랜치에서 고칩니다.

- 측정은 Claude 쪽 서버에서 Playwright(Chromium)로 했습니다. 점검 스크립트 `check65.py`의 전문은 부록 B에 있습니다.
- Claude 쪽에서 참고 수정안을 만들어 측정했습니다. diff 는 부록 A에 있습니다(`tab4.src.js` 추가 5행, 삭제 2행). 그대로 옮겨도 되고 더 나은 방법을 써도 됩니다.
- 코드 위치는 함수 이름으로 적습니다. 행 번호는 참고용이고, 어긋나면 함수 이름과 코드 문구로 찾습니다.
- 이 문서는 `tab4.src.js`만 고칩니다. `tab4.js`는 재조립(`gen_cover.py --assemble`)으로만 바꿉니다. 요청 64(가이드 그림 다시 찍기)와 고치는 파일이 겹치지 않아 순서와 상관없이 할 수 있습니다(4절의 "요청 64와의 관계").

## 사람이 할 일

Antigravity 앱 세션에 이 지시를 넣습니다.

> `git fetch origin` 뒤 `git switch -c antigravity/cover-nonmon-reduction origin/main` 으로 브랜치를 만들고 `docs/gemini_requests/65_시안4_담보비교_금액없는급부_감액표시_Antigravity.md` 를 읽어 0절의 시작 조건을 확인한 다음 2절을 고치고 `main` 으로 가는 PR 을 연다. 확인은 재조립(`gen_cover.py --assemble`), 재빌드, `check65.py` 세 번(고치기 전 빌드 `--fill`, 고친 빌드 `--before`, 고친 빌드 `--fill --before`), 용어 검사(`terms_check.py --built`), 끝내는 기준 4의 `git diff` 와 `git grep` 확인, 커밋 뒤 재조립과 재빌드의 `git status` 까지만 하고 `pytest` 전체, 분석 화면 `proto_src/console4/shoot.py` 9개 해상도 점검, `graph_check.py`, 가이드 그림 캡처, 감액이 채워진 주간 마감 자료로 만든 빌드의 측정은 생략한다(Claude 가 검수에서 실행한다). 끝나는 대로 바로 푸시하고 기록은 짧게 적는다. 한도가 다하면 거기까지 푸시하고 기록한다.

---

## 0. 출발 브랜치와 넘기는 방법

1. `git fetch origin` 뒤 `origin/main`에서 브랜치 `antigravity/cover-nonmon-reduction`을 만듭니다.
2. 시작 조건: `origin/main`의 화면 자료 규약(`proto_src/console4/API.md`)에 이번 화면 변경 요구 문단이 있고, `tab4.src.js`의 감액 두 함수가 아직 고쳐지지 않았어야 합니다. 아래 두 명령의 출력이 각각 `1`과 `2`인지 확인합니다. 다르면 작업을 시작하지 않고 그 사실을 사용자에게 알립니다.

   ```bash
   git show origin/main:proto_src/console4/API.md | grep -c "2026-12-14 에 더할 고칠 자리"
   git show origin/main:proto_src/console4/tab4.src.js | grep -c "if (b && effNonMonKind(b, sid)) return nonMonCopy('감액')"
   ```

3. `main`에 직접 푸시하지 않습니다. 끝나면 `main`으로 가는 PR을 엽니다.
4. 작업 중에 `origin/main`이 바뀌면 리베이스가 아니라 머지로 받습니다. `docs/antigravity_log.md`가 충돌하면 두 절을 모두 남기고, `tab4.js`는 `python proto_src/console4/gen_cover.py --assemble`로 재조립하고, `site/proto/console4.html`은 손으로 합치지 않고 `python proto_src/console4/build.py`로 재빌드합니다.
5. 고치기 전 빌드는 코드를 고치기 전에 `python proto_src/console4/build.py out/before.html`로 만들어 둡니다(5-3절).
6. 한도가 다하면 그때까지 고친 것을 커밋해 푸시하고, PR 글과 `docs/antigravity_log.md`에 어디까지 했는지 적습니다.

## 1. 배경

- **자료 규칙 변경(2026-12-14)**: 금액 없는 급부의 감액은 금액 급부와 같은 규칙으로 기록합니다(실무자 답 "감액을 적는다"). 그 전에 적재한 행은 감액이 비어 있고, 이 빈 값은 "감액 없음"이 아니라 아직 읽지 않았다는 뜻입니다. 자세한 규약은 `proto_src/console4/API.md`의 "금액 없는 급부" 절입니다.
- **자료 쪽(이미 반영)**: 비교 항목(`CV.b[기준종형ID].rows[k][2][상대].it`)의 감액 행은 금액 없는 쪽의 감액이 비어 있으면 "원문 확인"과 판정 보류이고, 감액 값이 있으면 금액 급부와 같은 글("1년 50%")과 비교 결과입니다. 금액 비교에서 빼는 담보(`CV.금액비교제외`)의 급부는 감액 값과 상관없이 "원문 확인"과 판정 보류입니다(`src/postlife/site/insights.py`의 `cut_unread`).
- **화면 쪽(이번에 고칠 것)**: `tab4.src.js`의 `redText`(73행), `redShort`(77행)는 `effNonMonKind(b, sid)`(금액 없는 급부이거나 금액 비교에서 빼는 담보)가 참이면 감액 값과 상관없이 `금액없음글.감액`("원문 확인")을 반환합니다. 이 두 함수는 담보 비교표의 셀(`compCell`), 상세 패널의 조건 표(`condTable`의 나란히 놓은 표, 접힌 표, 좁은 화면 표), 비교표 복사(`copyTable`)가 씁니다.
- **지금 자료**: 주간 마감 자료(`data/snapshot/sys_급부.jsonl`)의 금액 없는 급부 947행(현대해상 408, 메리츠화재 329, 삼성생명 167, 교보생명 39, 우체국 2, KB라이프생명 2)은 감액이 모두 비어 있습니다. 담보 비교 자료(`cover.json`)에서도 감액 값이 있는 금액 없는 급부가 0개라, 이번 수정으로 지금 화면에 보이는 글은 바뀌지 않습니다(5-4절 측정: 고치기 전 빌드와 표시 글이 모두 같음).
- **곧 들어올 자료**: 현대해상 급부 224행(차등지급)에 감액(12개월, 50%)이 채워진 자료가 적재될 예정입니다. Claude 쪽에서 그 행을 채운 주간 마감 자료로 화면 자료와 빌드를 만들어 측정했습니다(저장소에는 넣지 않았습니다).
  - 담보 비교 자료에서 감액 값이 있는 금액 없는 급부가 대표 급부인 셀이 29개(모두 현대해상, 기준 종형 10개에 걸친 담보 5개: 암 로봇수술비, 면역항암약물허가치료비, 항암양성자·중입자방사선치료비, 표적항암약물허가치료비, 심장질환 수술비)입니다.
  - 고치기 전 코드로 만든 빌드는 그 29개 셀이 담보 비교표와 비교표 복사에서 "원문 확인", 상세 패널 조건 표에서도 "원문 확인"이고, 같은 패널의 비교 항목은 "1년 50%"여서 6건이 어긋났습니다(예: 첫 번째 기준 종형 `EPOST_P500130_099c2b`의 표적항암약물허가치료비, 상대 현대해상 간편맞춤고지(3.5.5.5) 쪽 비교 항목 "1년 50%", 표시 "원문 확인").
  - 참고 수정안 빌드는 29개 셀이 "1년 50%"(상세 패널은 "1년 이내 50%")이고, 감액이 빈 금액 없는 급부(메리츠화재 45셀, 삼성생명 91셀, 현대해상 26셀, 교보생명 2셀)와 금액 비교에서 빼는 담보(97셀)는 "원문 확인" 그대로, 금액 급부(5,324셀)는 고치기 전과 같았습니다. 달라진 곳은 감액 값이 있는 금액 없는 급부가 든 행뿐입니다(담보 비교표 29행, 비교표 복사 29행, 상세 패널 58개 상태).
- **저장소만으로 확인하는 방법**: Antigravity 쪽에서는 감액이 채워진 자료를 볼 수 없습니다. 그래서 `check65.py --fill`은 빌드에 내장된 담보 비교 자료(`const CV` 한 행)를 복사한 HTML에서 고쳐, 감액이 빈 금액 없는 급부의 절반(지금 자료에서 49개)에 감액 값("1년 50%", 또는 "3개월 10%, 1년 50%")을 채운 테스트용 HTML을 임시 폴더에 만들고 그것으로 점검합니다. 채운 급부에는 금액 비교에서 빼는 담보의 셀도 들어 있어(30셀), 그 셀이 값이 있어도 "원문 확인"인지 함께 봅니다. 자료의 비교 항목 글은 바꾸지 않으므로 `--fill`에서는 비교 항목과의 대조(항목 (e))를 건너뜁니다. 감액이 채워진 실제 자료로 만든 빌드의 측정은 Claude가 검수에서 합니다.

## 2. 고칠 것

### 2-1. 감액 표시 규칙

`tab4.src.js`의 `redText`, `redShort`가 "원문 확인"을 반환하는 조건을 다음처럼 바꿉니다.

| 급부 | 판별 | 고치기 전 | 고친 뒤 |
| --- | --- | --- | --- |
| 금액 비교에서 빼는 담보의 급부 | `noAmtKindOf(sid)` 참 | 원문 확인 | 원문 확인(감액 값이 있어도) |
| 금액 없는 급부, 감액 비어 있음 | `nonMonKind(b)` 참, `b.red` 빈 배열 | 원문 확인 | 원문 확인 |
| 금액 없는 급부, 감액 값 있음 | `nonMonKind(b)` 참, `b.red`(`CV.ben[i][7]`)에 값 | 원문 확인 | 금액 급부와 같은 글: `redText`는 "1년 이내 50%"(`cvRedWithinTpl`), `redShort`는 "1년 50%" |
| 금액 급부 | 둘 다 거짓 | 값이 있으면 같은 글, 비면 "감액 없음", "없음" | 바꾸지 않음 |

- 감액 값이 있는 경우의 글은 두 함수에 이미 있는 금액 급부의 분기(`red.map(...)`)를 그대로 씁니다. 새 문구 키, 새 CSS, 새 색을 추가하지 않습니다.
- 금액 비교에서 빼는 담보를 먼저 보는 것은 자료 쪽 규칙(`cut_unread`: 금액 없는 급부이면서, 금액 비교에서 빼는 담보이거나 감액이 빈 경우)과 어긋나는 셀이 없게 하기 위해서입니다. 이 순서를 바꾸면 비교 항목은 "원문 확인"인데 표시는 감액 글인 어긋남이 생깁니다.
- 금액 비교에서 빼는 담보는 대표 급부가 금액 급부여도 지금처럼 "원문 확인"을 표시합니다(기존 동작이고 이번에 바꾸지 않습니다). 이 행은 자료의 비교 항목이 비어 있어 자료와 화면이 어긋나지 않습니다(지금 자료에서 금액 비교에서 빼는 담보의 셀 97개 가운데 39개).
- 참고 수정안은 두 함수가 함께 쓰는 판별 함수 `redUnread(red, b, sid)`를 하나 추가하고, 두 함수의 첫 행의 조건만 바꿉니다(부록 A).
- `effNonMonKind`는 `baseText`(기준 가입금액 자리)가 계속 쓰므로 지우지 않습니다.

### 2-2. 조건 표의 요약(`condTable`)

- `condTable`의 `nonMonRedLbl`은 고치지 않아도 됩니다. 이 값은 요약 열의 같음 비교(`eqFn`)에서 "원문 확인"끼리를 같다고 보지 않게 하는 데만 쓰이고, 고친 뒤에는 "원문 확인"이 위 표의 "원문 확인" 조건에서만 나오므로 같은 조건을 따르게 됩니다. 감액 값이 있는 금액 없는 급부는 감액 글끼리 비교됩니다(예: 두 회사 모두 "1년 이내 50%"이면 같음).
- 참고 수정안도 `condTable`을 고치지 않았습니다. 테스트용 자료 빌드에서 요약 열이 바뀐 곳은 감액 값이 있는 금액 없는 급부가 든 행뿐이었습니다(5-4절 (f)).

### 2-3. 고치지 않는 화면

- 비교 항목 표(`rowEvidence`의 `cv-it` 표)는 자료의 글을 그대로 표시하므로 고치지 않습니다.
- 지급 자리(`payText`), 기준 가입금액 자리(`baseText`), 지급 형태(`formText`)는 바꾸지 않습니다.
- 다른 탭은 감액 글을 만들지 않습니다(`core.js`, `tab1.js`~`tab3.js`, `tab5.js`, `tab6.js`에 `금액없음글` 사용처 없음).

### 2-4. 끝내는 기준

1~5는 Antigravity가 확인해 PR 글에 적고, 6은 Claude가 검수에서 합니다. 명령은 5-3절에 있습니다.

1. `check65.py` 세 번의 결과가 5-4절과 같습니다.
   - 고친 빌드에 `--before out/before.html`: 마지막 행 `실패 0`, 종료 코드 0. (a) 행이 `A 해당 행 없음`이고 (f) 행이 `달라진 곳 0건`입니다(지금 자료에서는 화면이 고치기 전과 같아야 합니다).
   - 고친 빌드에 `--fill --before out/before.html`: 마지막 행 `실패 0`, 종료 코드 0.
   - 고치기 전 빌드에 `--fill`: 마지막 행이 `실패 0`이 아닙니다(지금 자료에서 `실패 341`. 점검 스크립트가 고치기 전 코드를 실패로 잡는지 보는 확인입니다).
   - 화면 자료가 5-4절 측정 때와 달라졌으면(셀 수가 다름) 숫자는 달라도 되고, 세 출력을 PR 글에 적습니다. `origin/main`의 화면 자료에 이미 감액 값이 있는 금액 없는 급부가 있으면 (a) 행의 A가 0보다 크고, 고친 빌드에 `--before`를 준 실행의 (f) 행에 허용한 달라진 곳이 나옵니다. 이때도 (b)~(e) 실패 0이어야 합니다.
2. `python proto_src/console4/terms_check.py --built`의 출력이 `원본 검사: console4 0건, graph 0건, 빌드 HTML 0건`입니다.
3. 고친 내용을 커밋한 뒤 `python proto_src/console4/gen_cover.py --assemble`과 `python proto_src/console4/build.py`를 다시 실행해도 `git status`에 변경이 없습니다.
4. 범위 확인:
   - `git diff origin/main --stat`에 4절의 수정 가능 파일만 있습니다.
   - `git diff origin/main -- proto_src/console4/tab4.src.js | grep -E '^\+' | grep -ciE 'font-size|fontSize|#[0-9a-f]{3,8}\b|rgba?\(|hsla?\('`의 출력이 0입니다(`grep -c`가 종료 코드 1을 내는 것은 정상입니다).
   - `git grep -n "effNonMonKind(b, sid)) return nonMonCopy('감액')" -- proto_src/console4/tab4.src.js`의 출력이 없습니다.
   - `git diff origin/main --stat -- proto_src/console4/core.js 'proto_src/console4/*.css' proto_src/console4/tpl.html proto_src/console4/terms_check.py 'proto_src/console4/*.json'`의 출력이 없습니다.
5. 기록(6절)과 PR 글을 적었습니다.
6. (Claude 검수) 감액이 채워진 주간 마감 자료로 만든 빌드에서 `check65.py`(고치기 전 코드 빌드와 고친 코드 빌드), `python -m pytest -q` 전체(낮은 높이와 터치 조건의 잘림 테스트 포함), 분석 화면 `proto_src/console4/shoot.py` 9개 해상도 점검, `graph_check.py`.

## 3. 알림 (고치지 않아도 됩니다)

고치지 않아도 되고, 의견이 있으면 PR 글의 "알림에 대한 의견"에 적습니다. 코드에 넣으려면 먼저 PR 글에 제안으로 적습니다(사용자와 정합니다).

1. **감액 예외**: 자료의 비교 항목은 어느 한쪽에 감액 예외(`CV.ben[i][9]`)가 있으면 감액을 판정 보류로 둡니다(사유 "감액이 일부 경우에만 적용"). 화면의 감액 글은 지금처럼 예외 여부를 따로 적지 않습니다. 테스트용 자료의 현대해상 셀도 비교 항목이 "1년 50%"와 판정 보류였습니다.
2. **자료가 들어온 뒤의 화면**: 현대해상 자료가 적재되면 담보 비교표의 일부 셀이 "원문 확인"에서 "1년 50%"로 바뀝니다. 그때 가이드 그림을 다시 찍을지는 자료 갱신 작업에서 Claude가 정합니다.
3. **"감액 없음"과 빈 값**: 금액 급부의 빈 감액은 지금처럼 "감액 없음", "없음"입니다. 금액 없는 급부의 빈 감액만 "원문 확인"입니다(규약대로입니다).

## 4. 고치지 않을 것, 수정할 수 있는 파일과 금지 파일

- **고치지 않을 것**: 2-3절의 화면, 문구 키, 자료의 비교 항목과 비교 결과, 3절의 알림 항목.
- **수정 가능**: `proto_src/console4/tab4.src.js`, 재조립 결과 `proto_src/console4/tab4.js`(`python proto_src/console4/gen_cover.py --assemble`로만), 빌드 산출물 `site/proto/console4.html`(`python proto_src/console4/build.py`로만), 기록 `docs/antigravity_log.md`.
- **수정 금지**: 화면 자료(`proto_src/console4/*.json`), `tab4.src.js` 밖의 JS 전부(`core.js`, `tab1.js`~`tab3.js`, `tab5.js`, `tab6.js`), CSS 전부(`style.css`, `tab*.css`), `tpl.html`, 점검 도구(`graph_check.py`, `proto_src/console4/shoot.py`, `terms_check.py`와 `ALLOWED_PHRASES`)와 그 기준값, `proto_src/console4/API.md`(Claude가 머지 때 필요하면 고칩니다), 가이드 그림(`docs/guide_assets/`)과 `site/guide/index.html`, `docs/실무활용_가이드.md`, `src/`, `scripts/`, `tests/`, `data/`, `docs/`(기록 파일 제외), `site/`의 다른 파일. 점검 스크립트, 고치기 전 빌드, 측정 결과는 저장소 밖(`out/`, git 제외 폴더)에 두고 커밋하지 않습니다.
- **요청 64와의 관계**: 요청 64(가이드 그림 다시 찍기)는 `docs/guide_assets/`와 `site/guide/index.html`만 바꾸고, 이 문서는 `tab4.src.js`, `tab4.js`, `site/proto/console4.html`만 바꿔 파일이 겹치지 않습니다. 어느 쪽을 먼저 해도 됩니다. 이 문서의 수정은 지금 자료에서 화면에 보이는 글을 바꾸지 않으므로(5-4절 (f) `달라진 곳 0건`, (g) 잘린 패널 0), 이 문서를 머지한 뒤에 가이드 그림을 다시 찍을 필요가 없습니다. 요청 64를 먼저 머지했어도 그대로 둡니다.

## 5. 확인 방법

명령은 bash 기준입니다. PowerShell에서는 `export PYTHONPATH=src` 대신 `$env:PYTHONPATH='src'`, `mkdir -p out` 대신 `New-Item -ItemType Directory -Force out`을 씁니다.

### 5-1. 재조립과 빌드

```bash
export PYTHONPATH=src
mkdir -p out
python proto_src/console4/gen_cover.py --assemble   # tab4.src.js 를 고쳤으면 먼저 tab4.js 를 재조립한다
python proto_src/console4/build.py
```

- 고치기 전에 실행하면 `git status`에 변경이 없어야 합니다.
- `tab4.src.js`만 고치고 재조립을 빠뜨리면 빌드가 "tab4.js 가 cover.json 과 tab4.src.js 를 합친 것과 다르다"로 멈춥니다.

### 5-2. 스크립트 준비

- 부록 B의 전문을 `out/check65.py`로 저장합니다. Playwright(Chromium)만 쓰고, 외부 요청 없이 로컬 HTML을 `file://`로 엽니다. 저장소 루트에서 실행합니다.
- 항목 (a)~(h)의 내용은 스크립트 첫머리의 설명에 있습니다. 항목마다 `(x) …: 실패 N` 한 행을 출력하고 실패가 있으면 그 아래에 상태를 적습니다. 그 뒤에 `A 셀 표시 예` 행, 결과 파일 경로 행(`-> …`, `--out`을 줄 때)이 나오고, 마지막 행이 `실패 N`입니다. 실패가 있으면 종료 코드 1입니다.
- 분류: A 금액 없는 급부이고 감액 값 있음, B 금액 없는 급부이고 감액 비어 있음, C 금액 비교에서 빼는 담보, D 금액 급부. 셀마다 대표 급부(`r`, 없으면 `i[0]`)로 나눕니다.
- `--fill`은 임시 폴더(운영체제의 임시 폴더)에 테스트용 HTML을 만들고 끝나면 지웁니다. 저장소에는 아무것도 쓰지 않습니다.

### 5-3. 실행 예

```bash
export PYTHONPATH=src
mkdir -p out
git show origin/main:proto_src/console4/API.md | grep -c "2026-12-14 에 더할 고칠 자리"                                  # 1
git show origin/main:proto_src/console4/tab4.src.js | grep -c "if (b && effNonMonKind(b, sid)) return nonMonCopy('감액')"   # 2

# 코드를 고치기 전에 고치기 전 빌드를 만든다(origin/main 의 화면 파일과 같은 바이트)
python proto_src/console4/build.py out/before.html
python out/check65.py out/before.html --fill --out out/c65_before_fill.json                                # 고치기 전: 마지막 행 실패 341

# 2-1 을 고친 뒤
python proto_src/console4/gen_cover.py --assemble
python proto_src/console4/build.py
python out/check65.py site/proto/console4.html --before out/before.html --out out/c65_after.json            # 마지막 행 실패 0
python out/check65.py site/proto/console4.html --fill --before out/before.html --out out/c65_fill.json      # 마지막 행 실패 0
python proto_src/console4/terms_check.py --built

# 끝내는 기준 4
git diff origin/main --stat
git diff origin/main -- proto_src/console4/tab4.src.js | grep -E '^\+' | grep -ciE 'font-size|fontSize|#[0-9a-f]{3,8}\b|rgba?\(|hsla?\('
git grep -n "effNonMonKind(b, sid)) return nonMonCopy('감액')" -- proto_src/console4/tab4.src.js
git diff origin/main --stat -- proto_src/console4/core.js 'proto_src/console4/*.css' proto_src/console4/tpl.html proto_src/console4/terms_check.py 'proto_src/console4/*.json'

# 커밋한 뒤
python proto_src/console4/gen_cover.py --assemble && python proto_src/console4/build.py && git status --short   # 변경 없음
```

- `check65.py`는 Claude 쪽 서버에서 한 빌드만 주면 약 1분 30초, `--before`를 함께 주면 약 2분 30초 걸렸습니다(1920x1080에서 기준 종형 10개의 상세 표 보기 모달, 비교표 복사, 상세 패널 570개 상태를 열고, 네 해상도에서 세 상태를 엽니다).

### 5-4. 지금 값

Claude 쪽 서버에서 2026-12-14에 이 문서의 명령으로 측정했습니다. 화면 자료는 자료 시각 2026-12-14 12:33의 주간 마감 자료입니다. "고치기 전"은 그 자료로 고치기 전 코드를 빌드한 화면(19,268,246바이트, sha256 앞 16글자 `11f31d8d5cd369e1`), "참고 수정안"은 부록 A를 적용해 재조립하고 빌드한 화면(19,268,700바이트, `7677813840ca04a7`. 주석을 바꾸면 값이 달라집니다)입니다.

고치기 전 빌드, `--fill`:

```text
(a) 자료 분류(셀): A 98, B 95, C 97, D 5324 / 채운 급부 49개 / C 가운데 감액 값이 있는 금액 없는 급부 30
(b) 상세 표 보기 모달 담보 비교표 감액 셀(A 98, B 95, C 97, D 5324): 실패 98
     EPOST_P500130_099c2b STD_CA_EXAM 열7 A: 표시 "원문 확인", 기대 "1년 50%"
     EPOST_P500130_099c2b STD_CA_SURG_ROBOT 열2 A: 표시 "원문 확인", 기대 "3개월 10%, 1년 50%"
     EPOST_P500130_099c2b STD_CA_TX_IMMUNO 열2 A: 표시 "원문 확인", 기대 "1년 50%"
     EPOST_P500130_099c2b STD_CA_TX_PAIN 열7 A: 표시 "원문 확인", 기대 "3개월 10%, 1년 50%"
     EPOST_P500130_099c2b STD_CA_TX_REHAB 열7 A: 표시 "원문 확인", 기대 "1년 50%"
     EPOST_P500130_099c2b STD_CA_OUT_LODGING 열2 A: 표시 "원문 확인", 기대 "3개월 10%, 1년 50%"
     EPOST_P500130_099c2b STD_CV_TX_ECMO 열7 A: 표시 "원문 확인", 기대 "1년 50%"
     EPOST_P500130_099c2b STD_CV_TX_INTEGRATED 열5 A: 표시 "원문 확인", 기대 "3개월 10%, 1년 50%"
     EPOST_P500130_099c2b STD_CV_TX_VENT 열7 A: 표시 "원문 확인", 기대 "1년 50%"
     EPOST_P500130_099c2b STD_CM_SURG_ANESTHESIA 열2 A: 표시 "원문 확인", 기대 "1년 50%"
     EPOST_P500130_099c2b STD_CM_SURG_GRADE 열5 A: 표시 "원문 확인", 기대 "3개월 10%, 1년 50%"
     EPOST_P500130_099c2b STD_CM_HOSP_CAREGIVER 열7 A: 표시 "원문 확인", 기대 "1년 50%"
(c) 상세 패널 조건 표 감액(상태 570개, 표 {'all:fold': 285, 'nonlife:side': 285}, 셀 A 145, B 148, C 182, D 705): 실패 145
     EPOST_P500130_099c2b|all|STD_CA_EXAM 열7 A: 표시 "원문 확인", 기대 "1년 이내 50%"
     EPOST_P500130_099c2b|all|STD_CA_SURG_ROBOT 열2 A: 표시 "원문 확인", 기대 "3개월 이내 10%, 1년 이내 50%"
     EPOST_P500130_099c2b|all|STD_CA_TX_IMMUNO 열2 A: 표시 "원문 확인", 기대 "1년 이내 50%"
     EPOST_P500130_099c2b|all|STD_CA_TX_PAIN 열7 A: 표시 "원문 확인", 기대 "3개월 이내 10%, 1년 이내 50%"
     EPOST_P500130_099c2b|all|STD_CA_TX_REHAB 열7 A: 표시 "원문 확인", 기대 "1년 이내 50%"
     EPOST_P500130_099c2b|all|STD_CA_OUT_LODGING 열2 A: 표시 "원문 확인", 기대 "3개월 이내 10%, 1년 이내 50%"
     EPOST_P500130_099c2b|all|STD_CV_TX_ECMO 열7 A: 표시 "원문 확인", 기대 "1년 이내 50%"
     EPOST_P500130_099c2b|all|STD_CV_TX_INTEGRATED 열5 A: 표시 "원문 확인", 기대 "3개월 이내 10%, 1년 이내 50%"
     EPOST_P500130_099c2b|all|STD_CV_TX_VENT 열7 A: 표시 "원문 확인", 기대 "1년 이내 50%"
     EPOST_P500130_099c2b|all|STD_CM_SURG_ANESTHESIA 열2 A: 표시 "원문 확인", 기대 "1년 이내 50%"
     EPOST_P500130_099c2b|all|STD_CM_SURG_GRADE 열5 A: 표시 "원문 확인", 기대 "3개월 이내 10%, 1년 이내 50%"
     EPOST_P500130_099c2b|all|STD_CM_HOSP_CAREGIVER 열7 A: 표시 "원문 확인", 기대 "1년 이내 50%"
(d) 비교표 복사 감액 열(A 98, B 95, C 97, D 5324): 실패 98
     EPOST_P500130_099c2b STD_CA_EXAM 열7 A: 복사 "원문 확인", 기대 "1년 50%"
     EPOST_P500130_099c2b STD_CA_SURG_ROBOT 열2 A: 복사 "원문 확인", 기대 "3개월 10%, 1년 50%"
     EPOST_P500130_099c2b STD_CA_TX_IMMUNO 열2 A: 복사 "원문 확인", 기대 "1년 50%"
     EPOST_P500130_099c2b STD_CA_TX_PAIN 열7 A: 복사 "원문 확인", 기대 "3개월 10%, 1년 50%"
     EPOST_P500130_099c2b STD_CA_TX_REHAB 열7 A: 복사 "원문 확인", 기대 "1년 50%"
     EPOST_P500130_099c2b STD_CA_OUT_LODGING 열2 A: 복사 "원문 확인", 기대 "3개월 10%, 1년 50%"
     EPOST_P500130_099c2b STD_CV_TX_ECMO 열7 A: 복사 "원문 확인", 기대 "1년 50%"
     EPOST_P500130_099c2b STD_CV_TX_INTEGRATED 열5 A: 복사 "원문 확인", 기대 "3개월 10%, 1년 50%"
     EPOST_P500130_099c2b STD_CV_TX_VENT 열7 A: 복사 "원문 확인", 기대 "1년 50%"
     EPOST_P500130_099c2b STD_CM_SURG_ANESTHESIA 열2 A: 복사 "원문 확인", 기대 "1년 50%"
     EPOST_P500130_099c2b STD_CM_SURG_GRADE 열5 A: 복사 "원문 확인", 기대 "3개월 10%, 1년 50%"
     EPOST_P500130_099c2b STD_CM_HOSP_CAREGIVER 열7 A: 복사 "원문 확인", 기대 "1년 50%"
(e) 자료의 비교 항목 글과 표시: --fill 이라 건너뜀
(f) 고치기 전 빌드와 비교: --before 가 없어 건너뜀
(g) 네 해상도 잘린 패널과 가로 오버플로(12개 상태): 실패 0
(h) 콘솔 오류 0, 외부 요청 0: 실패 0
A 셀 표시 예: STD_CA_EXAM 열7 "원문 확인", STD_CA_SURG_ROBOT 열2 "원문 확인", STD_CA_TX_IMMUNO 열2 "원문 확인"
실패 341
```

참고 수정안 빌드, `--before out/before.html`:

```text
(a) 자료 분류(셀): A 0, B 193, C 97, D 5324 / A 해당 행 없음 / C 가운데 감액 값이 있는 금액 없는 급부 0
(b) 상세 표 보기 모달 담보 비교표 감액 셀(A 0, B 193, C 97, D 5324): 실패 0
(c) 상세 패널 조건 표 감액(상태 570개, 표 {'all:fold': 285, 'nonlife:side': 285}, 셀 A 0, B 293, C 182, D 705): 실패 0
(d) 비교표 복사 감액 열(A 0, B 193, C 97, D 5324): 실패 0
(e) 자료의 비교 항목 글과 담보 비교표 표시(A, B, C 셀 18건): 실패 0
(f) 고치기 전 빌드와 표시 글 비교(A 셀이 든 행의 달라진 곳 0건은 허용): 실패 0
(g) 네 해상도 잘린 패널과 가로 오버플로(12개 상태): 실패 0
(h) 콘솔 오류 0, 외부 요청 0: 실패 0
A 셀 표시 예: 해당 행 없음
실패 0
```

참고 수정안 빌드, `--fill --before out/before.html`:

```text
(a) 자료 분류(셀): A 98, B 95, C 97, D 5324 / 채운 급부 49개 / C 가운데 감액 값이 있는 금액 없는 급부 30
(b) 상세 표 보기 모달 담보 비교표 감액 셀(A 98, B 95, C 97, D 5324): 실패 0
(c) 상세 패널 조건 표 감액(상태 570개, 표 {'all:fold': 285, 'nonlife:side': 285}, 셀 A 145, B 148, C 182, D 705): 실패 0
(d) 비교표 복사 감액 열(A 98, B 95, C 97, D 5324): 실패 0
(e) 자료의 비교 항목 글과 표시: --fill 이라 건너뜀
(f) 고치기 전 빌드와 표시 글 비교(A 셀이 든 행의 달라진 곳 341건은 허용): 실패 0
(g) 네 해상도 잘린 패널과 가로 오버플로(12개 상태): 실패 0
(h) 콘솔 오류 0, 외부 요청 0: 실패 0
A 셀 표시 예: STD_CA_EXAM 열7 "1년 50%", STD_CA_SURG_ROBOT 열2 "3개월 10%, 1년 50%", STD_CA_TX_IMMUNO 열2 "1년 50%"
실패 0
```

감액이 채워진 주간 마감 자료(현대해상 급부 224행)로 만든 빌드(Claude 쪽에서만 측정, 저장소에 넣지 않음). 고치기 전 코드 빌드(`--before` 없이)와 참고 수정안 빌드(`--before` 고치기 전 코드 빌드):

```text
(a) 자료 분류(셀): A 29, B 164, C 97, D 5324 / C 가운데 감액 값이 있는 금액 없는 급부 0
(b) 상세 표 보기 모달 담보 비교표 감액 셀(A 29, B 164, C 97, D 5324): 실패 29
     EPOST_P500130_099c2b STD_CA_SURG_ROBOT 열2 A: 표시 "원문 확인", 기대 "1년 50%"
     EPOST_P500130_099c2b STD_CA_TX_IMMUNO 열2 A: 표시 "원문 확인", 기대 "1년 50%"
     EPOST_P500130_099c2b STD_CA_TX_PARTICLE 열2 A: 표시 "원문 확인", 기대 "1년 50%"
     EPOST_P500130_099c2b STD_CA_TX_TARGET 열2 A: 표시 "원문 확인", 기대 "1년 50%"
     EPOST_P500129_8dba92 STD_CA_SURG_ROBOT 열2 A: 표시 "원문 확인", 기대 "1년 50%"
     EPOST_P500129_8dba92 STD_CA_TX_IMMUNO 열2 A: 표시 "원문 확인", 기대 "1년 50%"
     EPOST_P500129_8dba92 STD_CA_TX_PARTICLE 열2 A: 표시 "원문 확인", 기대 "1년 50%"
     EPOST_P500129_8dba92 STD_CA_TX_TARGET 열2 A: 표시 "원문 확인", 기대 "1년 50%"
     EPOST_P500131_bac6c0 STD_CA_SURG_ROBOT 열2 A: 표시 "원문 확인", 기대 "1년 50%"
     EPOST_P500131_bac6c0 STD_CA_TX_IMMUNO 열2 A: 표시 "원문 확인", 기대 "1년 50%"
     EPOST_P500131_bac6c0 STD_CA_TX_PARTICLE 열2 A: 표시 "원문 확인", 기대 "1년 50%"
     EPOST_P500131_bac6c0 STD_CA_TX_TARGET 열2 A: 표시 "원문 확인", 기대 "1년 50%"
(c) 상세 패널 조건 표 감액(상태 570개, 표 {'all:fold': 285, 'nonlife:side': 285}, 셀 A 58, B 235, C 182, D 705): 실패 58
     EPOST_P500130_099c2b|all|STD_CA_SURG_ROBOT 열2 A: 표시 "원문 확인", 기대 "1년 이내 50%"
     EPOST_P500130_099c2b|all|STD_CA_TX_IMMUNO 열2 A: 표시 "원문 확인", 기대 "1년 이내 50%"
     EPOST_P500130_099c2b|all|STD_CA_TX_PARTICLE 열2 A: 표시 "원문 확인", 기대 "1년 이내 50%"
     EPOST_P500130_099c2b|all|STD_CA_TX_TARGET 열2 A: 표시 "원문 확인", 기대 "1년 이내 50%"
     EPOST_P500130_099c2b|nonlife|STD_CA_SURG_ROBOT 열2 A: 표시 "원문 확인", 기대 "1년 이내 50%"
     EPOST_P500130_099c2b|nonlife|STD_CA_TX_IMMUNO 열2 A: 표시 "원문 확인", 기대 "1년 이내 50%"
     EPOST_P500130_099c2b|nonlife|STD_CA_TX_PARTICLE 열2 A: 표시 "원문 확인", 기대 "1년 이내 50%"
     EPOST_P500130_099c2b|nonlife|STD_CA_TX_TARGET 열2 A: 표시 "원문 확인", 기대 "1년 이내 50%"
     EPOST_P500129_8dba92|all|STD_CA_SURG_ROBOT 열2 A: 표시 "원문 확인", 기대 "1년 이내 50%"
     EPOST_P500129_8dba92|all|STD_CA_TX_IMMUNO 열2 A: 표시 "원문 확인", 기대 "1년 이내 50%"
     EPOST_P500129_8dba92|all|STD_CA_TX_PARTICLE 열2 A: 표시 "원문 확인", 기대 "1년 이내 50%"
     EPOST_P500129_8dba92|all|STD_CA_TX_TARGET 열2 A: 표시 "원문 확인", 기대 "1년 이내 50%"
(d) 비교표 복사 감액 열(A 29, B 164, C 97, D 5324): 실패 29
     EPOST_P500130_099c2b STD_CA_SURG_ROBOT 열2 A: 복사 "원문 확인", 기대 "1년 50%"
     EPOST_P500130_099c2b STD_CA_TX_IMMUNO 열2 A: 복사 "원문 확인", 기대 "1년 50%"
     EPOST_P500130_099c2b STD_CA_TX_PARTICLE 열2 A: 복사 "원문 확인", 기대 "1년 50%"
     EPOST_P500130_099c2b STD_CA_TX_TARGET 열2 A: 복사 "원문 확인", 기대 "1년 50%"
     EPOST_P500129_8dba92 STD_CA_SURG_ROBOT 열2 A: 복사 "원문 확인", 기대 "1년 50%"
     EPOST_P500129_8dba92 STD_CA_TX_IMMUNO 열2 A: 복사 "원문 확인", 기대 "1년 50%"
     EPOST_P500129_8dba92 STD_CA_TX_PARTICLE 열2 A: 복사 "원문 확인", 기대 "1년 50%"
     EPOST_P500129_8dba92 STD_CA_TX_TARGET 열2 A: 복사 "원문 확인", 기대 "1년 50%"
     EPOST_P500131_bac6c0 STD_CA_SURG_ROBOT 열2 A: 복사 "원문 확인", 기대 "1년 50%"
     EPOST_P500131_bac6c0 STD_CA_TX_IMMUNO 열2 A: 복사 "원문 확인", 기대 "1년 50%"
     EPOST_P500131_bac6c0 STD_CA_TX_PARTICLE 열2 A: 복사 "원문 확인", 기대 "1년 50%"
     EPOST_P500131_bac6c0 STD_CA_TX_TARGET 열2 A: 복사 "원문 확인", 기대 "1년 50%"
(e) 자료의 비교 항목 글과 담보 비교표 표시(A, B, C 셀 18건): 실패 6
     EPOST_P500130_099c2b STD_CA_TX_TARGET 상대 HYUNDAI_11F0_f6ca67 상대 쪽 A: 비교 항목 "1년 50%", 표시 "원문 확인"
     EPOST_P500129_8dba92 STD_CA_TX_TARGET 상대 HYUNDAI_11F0_f6ca67 상대 쪽 A: 비교 항목 "1년 50%", 표시 "원문 확인"
     EPOST_P500131_bac6c0 STD_CA_TX_TARGET 상대 HYUNDAI_11F0_f6ca67 상대 쪽 A: 비교 항목 "1년 50%", 표시 "원문 확인"
     EPOST_P500132_e9ef50 STD_HT_SURG 상대 HYUNDAI_131A_4be193 상대 쪽 A: 비교 항목 "1년 50%", 표시 "원문 확인"
     EPOST_P400083_33bf47 STD_HT_SURG 상대 HYUNDAI_131A_4be193 상대 쪽 A: 비교 항목 "1년 50%", 표시 "원문 확인"
     EPOST_P400085_e0a7cd STD_CA_TX_TARGET 상대 HYUNDAI_11F0_f6ca67 상대 쪽 A: 비교 항목 "1년 50%", 표시 "원문 확인"
(f) 고치기 전 빌드와 비교: --before 가 없어 건너뜀
(g) 네 해상도 잘린 패널과 가로 오버플로(12개 상태): 실패 0
(h) 콘솔 오류 0, 외부 요청 0: 실패 0
A 셀 표시 예: STD_CA_SURG_ROBOT 열2 "원문 확인", STD_CA_TX_IMMUNO 열2 "원문 확인", STD_CA_TX_PARTICLE 열2 "원문 확인"
실패 122
```

```text
(a) 자료 분류(셀): A 29, B 164, C 97, D 5324 / C 가운데 감액 값이 있는 금액 없는 급부 0
(b) 상세 표 보기 모달 담보 비교표 감액 셀(A 29, B 164, C 97, D 5324): 실패 0
(c) 상세 패널 조건 표 감액(상태 570개, 표 {'all:fold': 285, 'nonlife:side': 285}, 셀 A 58, B 235, C 182, D 705): 실패 0
(d) 비교표 복사 감액 열(A 29, B 164, C 97, D 5324): 실패 0
(e) 자료의 비교 항목 글과 담보 비교표 표시(A, B, C 셀 18건): 실패 0
(f) 고치기 전 빌드와 표시 글 비교(A 셀이 든 행의 달라진 곳 116건은 허용): 실패 0
(g) 네 해상도 잘린 패널과 가로 오버플로(12개 상태): 실패 0
(h) 콘솔 오류 0, 외부 요청 0: 실패 0
A 셀 표시 예: STD_CA_SURG_ROBOT 열2 "1년 50%", STD_CA_TX_IMMUNO 열2 "1년 50%", STD_CA_TX_PARTICLE 열2 "1년 50%"
실패 0
```

- 용어 검사(`terms_check.py --built`), 참고 수정안: `원본 검사: console4 0건, graph 0건, 빌드 HTML 0건`.
- 관련 테스트 파일(`tests/test_console4_build.py`, `tests/test_console4_data.py`), 참고 수정안을 적용한 작업 폴더: `50 passed, 1 skipped`(건너뛴 1건은 "사본에 화면에 올린 회사 밖의 회사가 없다").

### 5-5. 확인 명령

1. `python proto_src/console4/gen_cover.py --assemble`, `python proto_src/console4/build.py`. 고친 내용을 커밋한 뒤 다시 실행해도 `git status`에 변경이 없어야 합니다.
2. 5-3절의 `check65.py` 세 번: 2-4절의 끝내는 기준 1.
3. `python proto_src/console4/terms_check.py --built`: 끝내는 기준 2.
4. 5-3절의 `git diff`와 `git grep`: 끝내는 기준 4.
5. `python -m pytest -q` 전체, 분석 화면 `proto_src/console4/shoot.py` 9개 해상도 점검, `graph_check.py`, 감액이 채워진 자료의 빌드 측정, 가이드 그림 캡처는 생략합니다(Claude가 검수에서 실행합니다. 가이드 그림은 4절의 이유로 다시 찍지 않습니다).

## 6. 기록과 PR 글

- `docs/antigravity_log.md` 맨 아래에 "2026-12-XX 요청 65: 담보 비교 금액 없는 급부 감액 표시" 절을 추가합니다. 이전 절은 지우지 않습니다. 짧게 적습니다.
  - 고친 방법, 고친 파일, 부록 A의 참고 수정안과 다르게 한 것과 이유.
  - `check65.py` 세 번의 항목 행 (a)~(h)와 마지막 행.
  - 용어 검사 결과, 끝내는 기준 4의 명령 출력, 커밋한 뒤 재조립과 재빌드의 `git status`.
- PR 글에는 위 요약과 3절의 "알림에 대한 의견"을 적습니다. 지금 자료에서는 화면이 바뀌지 않으므로 캡처는 넣지 않아도 됩니다.

## 부록 A. 참고 수정안 diff

`tab4.src.js`가 이 문서를 쓸 때의 `origin/main`과 같은 상태에서 `git apply --check`로 적용되는 것을 확인했습니다. 저장소 루트에서 `git apply`로 적용할 수 있습니다. 적용한 뒤 `python proto_src/console4/gen_cover.py --assemble`과 `python proto_src/console4/build.py`를 실행하면 5-4절의 "참고 수정안" 값이 나옵니다(화면 자료가 같을 때). 줄바꿈(CRLF, LF) 차이로 `git apply`가 실패하면 2-1절대로 손으로 고칩니다. 재조립 결과 `tab4.js`와 빌드 산출물은 넣지 않았습니다.

```diff
diff --git a/proto_src/console4/tab4.src.js b/proto_src/console4/tab4.src.js
index 0c6633b..42b99f9 100644
--- a/proto_src/console4/tab4.src.js
+++ b/proto_src/console4/tab4.src.js
@@ -70,12 +70,15 @@ const baseText = (b, sid) => {
 };
 const waitText = w => `${N(w || 0)}일`;
 const monthsText = m => (m % 12 === 0 ? `${m / 12}년` : `${m}개월`);
+// 감액을 "원문 확인"으로 두는 급부: 금액 비교에서 빼는 담보의 급부, 감액이 빈 금액 없는 급부(빈 값은 "감액 없음"이 아니라 아직 읽지 않은 값일 수 있다).
+// 감액 값이 있는 금액 없는 급부는 금액 급부와 같은 글을 쓴다(2026-12-14, 자료의 비교 항목 글과 같은 규칙)
+const redUnread = (red, b, sid) => !!(b && (noAmtKindOf(sid) || (nonMonKind(b) && !(red && red.length))));
 const redText = (red, b, sid) => {
-  if (b && effNonMonKind(b, sid)) return nonMonCopy('감액') || '원문 확인';
+  if (redUnread(red, b, sid)) return nonMonCopy('감액') || '원문 확인';
   return red && red.length ? red.map(([m, r]) => t('cvRedWithinTpl', { period: monthsText(m), rate: N(Math.round(r * 1000) / 10) })).join(', ') : '감액 없음';
 };
 const redShort = (red, b, sid) => {
-  if (b && effNonMonKind(b, sid)) return nonMonCopy('감액') || '원문 확인';
+  if (redUnread(red, b, sid)) return nonMonCopy('감액') || '원문 확인';
   return red && red.length ? red.map(([m, r]) => `${monthsText(m)} ${N(Math.round(r * 1000) / 10)}%`).join(', ') : '없음';
 };
 const tagsStr = b => {
```

## 부록 B. 점검 스크립트 `check65.py`

`out/check65.py`로 저장합니다(커밋하지 않습니다).

```python
"""요청 65 점검: 담보 비교 탭의 감액 표시가 규칙대로인지 본다.

규칙(proto_src/console4/API.md 의 "금액 없는 급부" 절 끝 문단)
  - 금액 비교에서 빼는 담보(CV.금액비교제외)의 급부: "원문 확인"(CV.금액없음글.감액)
  - 금액 없는 급부(CV.지급기준)이고 감액(CV.ben[i][7])이 비어 있음: "원문 확인"
  - 금액 없는 급부이고 감액 값이 있음: 금액 급부와 같은 글(긴 글 "1년 이내 50%", 짧은 글 "1년 50%")
  - 금액 급부: 지금과 같음(값이 있으면 같은 글, 비어 있으면 "감액 없음", 짧은 글 "없음")

저장소 밖 폴더(out/)에 두고 저장소 루트에서 실행한다(스크립트와 결과는 커밋하지 않는다).
Playwright(Chromium)만 필요하고, 외부 요청 없이 로컬 HTML 을 file:// 로 연다.

쓰기:
  python out/check65.py site/proto/console4.html --before out/before.html --out out/c65_after.json
  python out/check65.py site/proto/console4.html --fill --before out/before.html --out out/c65_fill.json

  <빌드 HTML>        점검할 빌드
  --before <HTML>    고치기 전 빌드. 주면 같은 상태를 두 빌드에서 만들어 표시 글을 비교한다. 감액 값이 있는 금액 없는 급부가
                     든 담보 행만 달라도 되고, 다른 행이 달라지면 실패다
  --fill             빌드에 내장된 담보 비교 자료(const CV 한 행)를 복사한 HTML 에서 고쳐, 감액이 빈 금액 없는 급부의 절반에
                     감액 값(1년 50%, 또는 3개월 10%와 1년 50%)을 채운 테스트용 HTML 을 임시 폴더에 만들고 그것으로 점검한다.
                     --before 도 같은 방법으로 채운다. 지금 자료처럼 감액 값이 있는 금액 없는 급부가 하나도 없을 때
                     값이 있는 경우의 표시를 저장소만으로 확인하는 방법이다(자료의 비교 항목 글은 고치지 않으므로 (e)는 건너뛴다)
  --out <JSON>       측정 결과를 JSON 으로 저장

자료 분류(담보 비교 자료의 셀마다 대표 급부로 나눈다. 화면은 대표 급부의 감액만 표시한다)
  A 금액 없는 급부, 감액 값 있음   B 금액 없는 급부, 감액 비어 있음   C 금액 비교에서 빼는 담보   D 금액 급부

항목(항목마다 실패 수를 센다. 마지막 행이 "실패 N" 이고 실패가 있으면 종료 코드 1):
  (a) 자료 분류 건수(정보. C 가운데 감액 값이 있는 금액 없는 급부의 셀 수도 적는다). A 가 0 이면 "해당 행 없음"으로 적고 (b)~(d)의 A 기대값 확인은 0건으로 통과한다
  (b) 상세 표 보기 모달의 담보 비교표(비교 타사 전체, 기준 종형 10개): 셀마다 감액 표시(.rv)가 분류별 기대 글(짧은 글)과 같다
  (c) 상세 패널의 조건 표(A, B, C 셀이 있는 담보 행 전부와 D 만 있는 행 앞 3개, 기준 종형 10개, 비교 타사 전체(접힌 표)와
      손해보험사(나란히 놓은 표)): 회사마다 감액 글이 분류별 기대 글(긴 글)과 같다
  (d) 비교표 복사(App.copyRows 로 넘기는 행, 비교 타사 전체): 회사마다 감액 열이 기대 글(짧은 글)과 같다
  (e) 자료의 비교 항목(it 의 감액 행) 글과 담보 비교표의 감액 표시가 A, B, C 셀에서 같은 값을 말한다("감액 없음"은 "없음"으로 본다).
      --fill 에서는 건너뛴다
  (f) --before 를 주면 (b)의 행 글, (c)의 상세 패널 글, (d)의 복사 행이 고치기 전 빌드와 같다(A 셀이 든 행은 달라도 된다)
  (g) 네 해상도(1920x1080, 1366x768, 1280x600, 터치 1280x680)에서 담보 비교 탭 첫 화면, 상세 표 보기 모달, 상세 패널(A 셀이
      있으면 그 행, 없으면 B 셀 행)을 열고 잘린 패널(tests/test_console4_build.py 의 _VIEW_JS 와 같은 식)과 페이지 가로
      오버플로가 없다. --before 를 주면 고치기 전 빌드에 없던 잘린 패널만 실패로 센다
  (h) 콘솔 오류(pageerror, console error)와 외부 요청이 0 이다
"""
import argparse
import json
import math
import re
import shutil
import sys
import tempfile
from pathlib import Path

from playwright.sync_api import sync_playwright

SIZES = ['1920x1080', '1366x768', '1280x600', '1280x680t']
CV_RE = re.compile(r'^const CV = (\{.*\});$', re.M)
SCOPES = [('all', '전체'), ('nonlife', '손해보험사')]

TABLE_JS = r"""() => {
  const root = document.querySelector('#dm-body #cover-table') || document.querySelector('#dm-body');
  if (!root) return null;
  return [...root.querySelectorAll('tr.pick[data-pick^="s:"]')].map(tr => {
    const cells = {};
    tr.querySelectorAll('td.cv-c').forEach(td => {
      const m = String(td.className).match(/\bk(\d+)\b/); const rv = td.querySelector('.rv');
      if (m && rv) cells[m[1]] = rv.textContent.trim();
    });
    return { sid: tr.dataset.pick.slice(2), cells, text: tr.textContent.replace(/\s+/g, ' ').trim() };
  });
}"""

EV_JS = r"""(baseId) => {
  const body = document.getElementById('ev-body');
  if (!body) return null;
  const S = App.S;
  const cols = App.cover.peerCols(baseId);
  const byTitle = {};
  cols.forEach((v, k) => { byTitle[(S['종형'][v] || {})['이름'] || v] = String(k); });
  const red = {}; let layout = 'none';
  const fold = body.querySelector('table.cv-ct-fold');
  const norm = e => e.textContent.replace(/\s+/g, ' ').trim();
  if (fold) {
    layout = 'fold';
    fold.querySelectorAll('.cv-ours-kv').forEach(kv => { const s = kv.querySelector('span'); const b = kv.querySelector('b'); if (s && b && norm(s) === '감액') red['0'] = norm(b); });
    body.querySelectorAll('.cv-vg-list table.cv-ct tr').forEach(tr => {
      const th = tr.querySelector('th[title]'); const tds = tr.querySelectorAll('td');
      if (!th || tds.length < 5) return;
      const k = byTitle[th.getAttribute('title')]; if (k != null) red[k] = norm(tds[2]);
    });
  } else {
    const tbl = [...body.querySelectorAll('table.cv-ct')].find(t => !t.classList.contains('cv-ct-mob') && !t.closest('.cv-vg-list'));
    if (tbl) {
      layout = 'side';
      const heads = [...tbl.querySelectorAll('tr:first-child th[scope="col"]')].slice(1).map(th => byTitle[th.getAttribute('title')]);
      const row = [...tbl.querySelectorAll('tr')].find(tr => { const th = tr.querySelector('th[scope="row"]'); return th && norm(th) === '감액'; });
      if (row) [...row.querySelectorAll('td')].forEach((td, j) => { if (j < heads.length && heads[j] != null && !td.classList.contains('sm')) red[heads[j]] = norm(td); });
    }
  }
  return { layout, red, text: body.textContent.replace(/\s+/g, ' ').trim() };
}"""

COPY_JS = r"""() => {
  let cap = null;
  const orig = App.copyRows;
  App.copyRows = (head, rows) => { cap = { head, rows }; };
  try { const b = document.querySelector('[data-act="cv-copy-table"]'); if (b) b.click(); } finally { App.copyRows = orig; }
  return cap;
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


# ---------- 자료 ----------
def read_cv(html_text):
    m = CV_RE.search(html_text)
    if not m:
        sys.exit('빌드 HTML 에서 const CV 한 행을 찾지 못했다')
    return json.loads(m.group(1))


def rep_of(c):
    if not isinstance(c, dict) or not c.get('i'):
        return None
    return c['r'] if c.get('r') is not None else c['i'][0]


def classify(cv, sid, i):
    if sid in (cv.get('금액비교제외') or {}):
        return 'C'
    if str(i) in (cv.get('지급기준') or {}):
        return 'A' if cv['ben'][i][7] else 'B'
    return 'D'


def fill_cv(cv):
    """대표로 쓰이는 금액 없는 급부 가운데 감액이 빈 것의 절반에 감액 값을 채운다. 금액 비교에서 빼는 담보의 셀도 대상에 넣어
    그 셀은 값이 있어도 "원문 확인"인지 본다. 고친 급부 번호를 반환한다."""
    nm = cv.get('지급기준') or {}
    used = set()
    for B in cv['b'].values():
        for r in B['rows']:
            for c in r[1]:
                i = rep_of(c)
                if i is not None and str(i) in nm and not cv['ben'][i][7]:
                    used.add(i)
    picked = []
    for pos, i in enumerate(sorted(used)):
        if pos % 2:
            continue
        cv['ben'][i][7] = [[12, 0.5]] if pos % 4 == 0 else [[3, 0.1], [12, 0.5]]
        picked.append(i)
    return picked


def write_filled(src, dst):
    text = Path(src).read_text(encoding='utf-8')
    cv = read_cv(text)
    picked = fill_cv(cv)
    line = json.dumps(cv, ensure_ascii=True, separators=(',', ':')).replace('<', '\\u003c').replace('>', '\\u003e').replace('&', '\\u0026')
    m = CV_RE.search(text)
    Path(dst).write_text(text[:m.start(1)] + line + text[m.end(1):], encoding='utf-8')
    return picked


def num_text(v):
    s = f'{v:,.2f}'.rstrip('0').rstrip('.')
    return s


def months_text(m):
    m = int(m) if float(m) == int(m) else m
    return f'{m // 12}년' if isinstance(m, int) and m % 12 == 0 else f'{num_text(m)}개월'


def rate_text(r):
    return num_text(math.floor(r * 1000 + 0.5) / 10)


def expected(cv, sid, i, long_tpl):
    """(분류, 긴 글, 짧은 글)."""
    cls = classify(cv, sid, i)
    src = (cv.get('금액없음글') or {}).get('감액') or '원문 확인'
    if cls in ('B', 'C'):
        return cls, src, src
    red = cv['ben'][i][7] or []
    if not red:
        return cls, '감액 없음', '없음'
    lng = ', '.join(long_tpl.replace('\x01', months_text(m)).replace('\x02', rate_text(r)) for m, r in red)
    sht = ', '.join(f'{months_text(m)} {rate_text(r)}%' for m, r in red)
    return cls, lng, sht


def plan(cv):
    """기준 종형마다 (셀 분류, 상세 패널을 열 담보 행)."""
    out = {}
    for bid, B in cv['b'].items():
        cells, pick, plain = {}, [], []
        for r in B['rows']:
            sid = r[0]
            kinds = set()
            for k, c in enumerate(r[1]):
                i = rep_of(c)
                if i is None:
                    continue
                cls = classify(cv, sid, i)
                cells[(sid, k)] = (i, cls)
                kinds.add(cls)
            if kinds & {'A', 'B', 'C'}:
                pick.append(sid)
            elif kinds and len(plain) < 3:
                plain.append(sid)
        out[bid] = {'cells': cells, 'pick': pick + plain, 'cols': B['cols'], 'rows': [r[0] for r in B['rows']]}
    return out


# ---------- 화면 ----------
class Page:
    def __init__(self, br, html, sz, log):
        touch = sz.endswith('t')
        w, h = map(int, sz.rstrip('t').split('x'))
        self.ctx = br.new_context(viewport={'width': w, 'height': h}, has_touch=touch, is_mobile=touch)
        self.pg = pg = self.ctx.new_page()
        pg.on('pageerror', lambda e: log['errors'].append(f'{sz} pageerror {str(e)[:160]}'))
        pg.on('console', lambda m: m.type == 'error' and log['errors'].append(f'{sz} console {m.text[:160]}'))
        pg.on('request', lambda r: r.url.split(':', 1)[0] not in ('file', 'data', 'blob', 'about') and log['external'].append(r.url[:120]))
        pg.goto(Path(html).resolve().as_uri())
        pg.wait_for_timeout(1500)
        pg.evaluate("App.set({ motion: 'off' })")
        pg.evaluate("App.set({ tab: 'cover', motion: 'off' })")
        pg.wait_for_timeout(600)

    def wait(self, ms):
        self.pg.wait_for_timeout(ms)

    def state(self, base, scope):
        self.pg.evaluate("([b, s]) => { App.unselect && App.unselect({ restoreFocus: false, animate: false }); App.set({ base: b, peerScope: s }); }", [base, scope])
        self.wait(250)

    def open_modal(self):
        self.pg.evaluate("() => { const b = document.getElementById('cv-btn-tbl'); if (b) b.click(); }")
        self.pg.wait_for_selector('#dm-body tr.pick', timeout=15000)
        self.wait(200)

    def close_modal(self):
        self.pg.evaluate("() => App.closeModal(false, true)")
        self.wait(200)

    def select(self, sid):
        self.pg.evaluate("(k) => App.select(k, { animate: false, push: false, reveal: false })", 's:' + sid)
        self.wait(60)

    def close(self):
        self.ctx.close()


def measure(br, html, cv, pl, long_tpl, log):
    """1920x1080 에서 (b), (c), (d)의 표시 글을 모은다."""
    p = Page(br, html, '1920x1080', log)
    res = {'table': {}, 'ev': {}, 'copy': {}}
    for bid in pl:
        p.state(bid, 'all')
        p.open_modal()
        res['table'][bid] = p.pg.evaluate(TABLE_JS)
        p.close_modal()
        cap = p.pg.evaluate(COPY_JS)
        res['copy'][bid] = cap
        for scope, _ in SCOPES:
            p.state(bid, scope)
            for sid in pl[bid]['pick']:
                p.select(sid)
                res['ev'][f'{bid}|{scope}|{sid}'] = p.pg.evaluate(EV_JS, bid)
    p.close()
    return res


def views(br, html, pl, log):
    out = {}
    first = next(iter(pl))
    pickrow = None
    for bid, x in pl.items():
        for (sid, k), (i, cls) in x['cells'].items():
            if cls == 'A':
                pickrow = (bid, sid)
                break
        if pickrow:
            break
    if not pickrow:
        for bid, x in pl.items():
            b_rows = [sid for (sid, k), (i, cls) in x['cells'].items() if cls == 'B']
            if b_rows:
                pickrow = (bid, b_rows[0])
                break
    for sz in SIZES:
        p = Page(br, html, sz, log)
        p.state(first, 'all')
        out[f'{sz} 첫 화면'] = p.pg.evaluate(VIEW_JS)
        p.open_modal()
        out[f'{sz} 상세 표 보기'] = p.pg.evaluate(VIEW_JS)
        p.close_modal()
        if pickrow:
            p.state(pickrow[0], 'all')
            p.select(pickrow[1])
            p.wait(300)
            out[f'{sz} 상세 패널 {pickrow[1]}'] = p.pg.evaluate(VIEW_JS)
        p.close()
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('html')
    ap.add_argument('--before')
    ap.add_argument('--fill', action='store_true')
    ap.add_argument('--out')
    a = ap.parse_args()

    tmp = None
    html, before = a.html, a.before
    filled = []
    if a.fill:
        tmp = Path(tempfile.mkdtemp(prefix='check65_'))
        filled = write_filled(a.html, tmp / 'fill_after.html')
        html = str(tmp / 'fill_after.html')
        if before:
            filled_b = write_filled(a.before, tmp / 'fill_before.html')
            before = str(tmp / 'fill_before.html')
            if filled_b != filled:
                print('경고: 두 빌드의 담보 비교 자료가 달라 채운 급부가 다르다')
    cv = read_cv(Path(html).read_text(encoding='utf-8'))
    pl = plan(cv)
    if before:
        cvb = read_cv(Path(before).read_text(encoding='utf-8'))
        if json.dumps(cvb, sort_keys=True) != json.dumps(cv, sort_keys=True):
            print('경고: 두 빌드의 담보 비교 자료(const CV)가 다르다. (f)의 비교는 자료 차이도 포함한다')

    log = {'errors': [], 'external': []}
    fails = {}
    lines = []
    result = {'html': a.html, 'before': a.before, 'fill': a.fill, 'filled_ben': filled}

    with sync_playwright() as pw:
        br = pw.chromium.launch()
        p0 = Page(br, html, '1920x1080', log)
        long_tpl = p0.pg.evaluate("() => App.t('cvRedWithinTpl', { period: '\\u0001', rate: '\\u0002' })")
        p0.close()
        exp = {bid: {key: expected(cv, key[0], i, long_tpl) for key, (i, cls) in x['cells'].items()} for bid, x in pl.items()}
        cnt = {c: sum(1 for x in exp.values() for v in x.values() if v[0] == c) for c in 'ABCD'}
        cnt_cv = sum(1 for x in pl.values() for (sid, k), (i, cls) in x['cells'].items()
                     if cls == 'C' and str(i) in (cv.get('지급기준') or {}) and cv['ben'][i][7])
        result['classes'] = cnt
        result['c_with_red'] = cnt_cv

        cur = measure(br, html, cv, pl, long_tpl, log)
        old = measure(br, before, cv, pl, long_tpl, log) if before else None
        result['views'] = views(br, html, pl, log)
        result['views_before'] = views(br, before, pl, log) if before else None
        br.close()

    # (a)
    lines.append(f"(a) 자료 분류(셀): A {cnt['A']}, B {cnt['B']}, C {cnt['C']}, D {cnt['D']}" + (' / A 해당 행 없음' if cnt['A'] == 0 else '') + (f' / 채운 급부 {len(filled)}개' if a.fill else '') + f' / C 가운데 감액 값이 있는 금액 없는 급부 {cnt_cv}')

    # (b)
    bad = []
    seen = {c: 0 for c in 'ABCD'}
    for bid, rows in cur['table'].items():
        for row in rows or []:
            for k, got in row['cells'].items():
                e = exp[bid].get((row['sid'], int(k)))
                if not e:
                    continue
                seen[e[0]] += 1
                if got != e[2]:
                    bad.append(f'{bid} {row["sid"]} 열{k} {e[0]}: 표시 "{got}", 기대 "{e[2]}"')
    fails['b'] = len(bad)
    lines.append(f"(b) 상세 표 보기 모달 담보 비교표 감액 셀(A {seen['A']}, B {seen['B']}, C {seen['C']}, D {seen['D']}): 실패 {len(bad)}")
    lines += ['     ' + s for s in bad[:12]]
    result['b_bad'] = bad

    # (c)
    bad = []
    seen = {c: 0 for c in 'ABCD'}
    layouts = {}
    for key, ev in cur['ev'].items():
        bid, scope, sid = key.split('|')
        if not ev:
            bad.append(f'{key}: 상세 패널 없음')
            continue
        layouts[f'{scope}:{ev["layout"]}'] = layouts.get(f'{scope}:{ev["layout"]}', 0) + 1
        for k, got in ev['red'].items():
            e = exp[bid].get((sid, int(k)))
            if not e:
                continue
            seen[e[0]] += 1
            if got != e[1]:
                bad.append(f'{key} 열{k} {e[0]}: 표시 "{got}", 기대 "{e[1]}"')
    fails['c'] = len(bad)
    nrows = len(cur['ev'])
    lines.append(f"(c) 상세 패널 조건 표 감액(상태 {nrows}개, 표 {layouts}, 셀 A {seen['A']}, B {seen['B']}, C {seen['C']}, D {seen['D']}): 실패 {len(bad)}")
    lines += ['     ' + s for s in bad[:12]]
    result['c_bad'] = bad

    # (d)
    bad = []
    seen = {c: 0 for c in 'ABCD'}
    for bid, cap in cur['copy'].items():
        if not cap:
            bad.append(f'{bid}: 복사 행을 받지 못함')
            continue
        rows = pl[bid]['rows']
        ncol = len(pl[bid]['cols'])
        if len(cap['rows']) != len(rows):
            bad.append(f'{bid}: 복사 행 {len(cap["rows"])}개, 자료 행 {len(rows)}개')
            continue
        for sid, out in zip(rows, cap['rows']):
            for k in range(ncol):
                e = exp[bid].get((sid, k))
                if not e:
                    continue
                seen[e[0]] += 1
                got = out[3 + 3 * k + 2]
                if got != e[2]:
                    bad.append(f'{bid} {sid} 열{k} {e[0]}: 복사 "{got}", 기대 "{e[2]}"')
    fails['d'] = len(bad)
    lines.append(f"(d) 비교표 복사 감액 열(A {seen['A']}, B {seen['B']}, C {seen['C']}, D {seen['D']}): 실패 {len(bad)}")
    lines += ['     ' + s for s in bad[:12]]

    # (e)
    if a.fill:
        lines.append('(e) 자료의 비교 항목 글과 표시: --fill 이라 건너뜀')
        fails['e'] = 0
    else:
        bad = []
        n = 0
        disp = {bid: {row['sid']: row['cells'] for row in (rows or [])} for bid, rows in cur['table'].items()}
        for bid, B in cv['b'].items():
            cols = B['cols']
            for r in B['rows']:
                sid, prs = r[0], r[2] or {}
                for k in range(1, len(cols)):
                    q = prs.get(cols[k]) or {}
                    it = [x for x in (q.get('it') or []) if x[0] == '감액']
                    if not it:
                        continue
                    for side, kk in ((1, 0), (2, k)):
                        e = exp[bid].get((sid, kk))
                        if not e or e[0] == 'D':
                            continue
                        n += 1
                        want = '없음' if it[0][side] == '감액 없음' else it[0][side]
                        got = disp.get(bid, {}).get(sid, {}).get(str(kk))
                        if got != want:
                            bad.append(f'{bid} {sid} 상대 {cols[k]} {"기준" if side == 1 else "상대"} 쪽 {e[0]}: 비교 항목 "{it[0][side]}", 표시 "{got}"')
        fails['e'] = len(bad)
        lines.append(f'(e) 자료의 비교 항목 글과 담보 비교표 표시(A, B, C 셀 {n}건): 실패 {len(bad)}')
        lines += ['     ' + s for s in bad[:12]]
        result['e_bad'] = bad

    # (f)
    if old is None:
        lines.append('(f) 고치기 전 빌드와 비교: --before 가 없어 건너뜀')
        fails['f'] = 0
    else:
        bad, allowed = [], 0
        def has_a(bid, sid):
            return any(v[0] == 'A' for (s, k), v in exp[bid].items() if s == sid)
        for bid in pl:
            o = {r['sid']: r['text'] for r in (old['table'].get(bid) or [])}
            for r in cur['table'].get(bid) or []:
                if o.get(r['sid']) != r['text']:
                    if has_a(bid, r['sid']):
                        allowed += 1
                    else:
                        bad.append(f'표 {bid} {r["sid"]}')
            oc, cc = old['copy'].get(bid), cur['copy'].get(bid)
            if oc and cc:
                for sid, x, y in zip(pl[bid]['rows'], oc['rows'], cc['rows']):
                    if x != y:
                        if has_a(bid, sid):
                            allowed += 1
                        else:
                            bad.append(f'복사 {bid} {sid}')
                if oc['head'] != cc['head']:
                    bad.append(f'복사 머리 {bid}')
        for key, ev in cur['ev'].items():
            bid, scope, sid = key.split('|')
            oe = old['ev'].get(key)
            if (oe or {}).get('text') != (ev or {}).get('text'):
                if has_a(bid, sid):
                    allowed += 1
                else:
                    bad.append(f'상세 패널 {key}')
        fails['f'] = len(bad)
        lines.append(f'(f) 고치기 전 빌드와 표시 글 비교(A 셀이 든 행의 달라진 곳 {allowed}건은 허용): 실패 {len(bad)}')
        lines += ['     ' + s for s in bad[:12]]
        result['f_bad'] = bad
        result['f_allowed'] = allowed

    # (g)
    bad = []
    for key, v in result['views'].items():
        prev = set((result['views_before'] or {}).get(key, {}).get('clipped', [])) if result['views_before'] else set()
        new = [c for c in v['clipped'] if c not in prev]
        if new:
            bad.append(f'{key}: 잘린 패널 {new}')
        if v['hOver']:
            bad.append(f'{key}: 가로 오버플로 {v["hOver"]}px')
    fails['g'] = len(bad)
    lines.append(f'(g) 네 해상도 잘린 패널과 가로 오버플로({len(result["views"])}개 상태): 실패 {len(bad)}')
    lines += ['     ' + s for s in bad[:12]]

    # (h)
    fails['h'] = len(log['errors']) + len(log['external'])
    lines.append(f"(h) 콘솔 오류 {len(log['errors'])}, 외부 요청 {len(log['external'])}: 실패 {fails['h']}")
    lines += ['     ' + s for s in (log['errors'] + log['external'])[:8]]

    # A 셀의 표시 예
    ex = []
    for bid, rows in cur['table'].items():
        for row in rows or []:
            for k, got in row['cells'].items():
                e = exp[bid].get((row['sid'], int(k)))
                if e and e[0] == 'A' and len(ex) < 3:
                    ex.append(f'{row["sid"]} 열{k} "{got}"')
    lines.append('A 셀 표시 예: ' + (', '.join(ex) if ex else '해당 행 없음'))

    total = sum(fails.values())
    for s in lines:
        print(s)
    if a.out:
        result['lines'] = lines
        result['fails'] = fails
        result['measure'] = {'table': cur['table'], 'ev': cur['ev']}
        Path(a.out).write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding='utf-8')
        print(f'-> {a.out}')
    print(f'실패 {total}')
    if tmp:
        shutil.rmtree(tmp, ignore_errors=True)
    return 1 if total else 0


if __name__ == '__main__':
    sys.exit(main())
```
