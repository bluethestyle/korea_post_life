# 요청 60. 넓힌 범위에서 관계 그래프 생손보 비교 배치의 대분류 열 머리가 빠지는 것 고치기 (Antigravity 개발 에이전트용)

**한 줄 요약**: 화면 범위를 표준담보 사전 전체로 넓힌 빌드(이 문서의 "config로 넓힌 빌드")에서 점검 도구(`graph_check.py`)가 4건 실패합니다. 1280x600과 터치 1280x680의 관계 그래프 생손보 비교 배치에서, 기준 종형 `EPOST_P610198_3819d8`(더간편건강보험 2504의 2종 일반가입 [암보장형])의 뇌혈관보장 열 머리 이름표가 빠집니다(`spectrum_head_missing`). 화면 범위를 넓히기 전에 고칠 선행 작업입니다. 새 브랜치에서 고칩니다.

- 측정은 Claude 쪽 서버에서 Playwright(Chromium)로 했습니다. 비교 스크립트 `cmp60.py`의 전문은 5-2절에 있습니다.
- Claude 쪽에서 원인을 분석하고 `tab6.js`의 참고 수정안을 만들어 측정했습니다. diff 는 부록 A에 있습니다. 그대로 옮겨도 되고 더 나은 방법을 써도 됩니다.
- 코드 행 번호는 `origin/main`(`573a3e1`, 요청 58의 PR 머지 `429d826` 뒤) 기준입니다. 행이 어긋나면 함수 이름과 코드 문구로 찾습니다.
- 이 문서는 `tab6.js`만 고칩니다. 요청 59(`core.js`, `tab1.js`~`tab5.js`)와 고치는 파일이 겹치지 않으므로 순서는 상관없습니다. 겹치는 것은 빌드 산출물과 기록 파일뿐이라 나중에 머지되는 쪽이 `git merge origin/main` 뒤 재빌드합니다.

## 사람이 할 일

Antigravity 앱 세션에 이 지시를 넣습니다(시작 조건인 요청 58의 PR 머지는 충족됐습니다).

> `git fetch origin` 뒤 `git switch -c antigravity/spectrum-head-missing origin/main` 으로 브랜치를 만들고 `docs/gemini_requests/60_시안4_관계그래프_넓힌범위_대분류머리글누락_Antigravity.md` 를 읽어 0절의 시작 조건을 확인한 다음 2절을 고치고 `main` 으로 가는 PR 을 연다. 확인은 재빌드, config로 넓힌 빌드(부록 B의 패치를 임시로 적용해 만들고 바로 되돌린다)와 기본 범위 빌드의 `graph_check.py` 축소 실행(1280x600 과 터치 1280x680), 기본 범위 빌드의 `cmp60.py` 비교, 용어 검사, 커밋 뒤 재빌드의 `git status` 까지만 하고 `graph_check.py` 전체 실행, `--scope all` 빌드, 3개사 빌드, 결정성 재확인, `pytest` 전체는 생략한다(Claude 가 검수에서 실행한다). 부록 B의 패치는 커밋하지 않는다. 끝나는 대로 바로 푸시하고 기록은 짧게 적는다. 한도가 다하면 거기까지 푸시하고 기록한다.

---

## 0. 출발 브랜치와 넘기는 방법

1. `git fetch origin` 뒤 `origin/main`에서 브랜치 `antigravity/spectrum-head-missing`을 만듭니다.
2. 시작 조건: 요청 58의 PR 머지(`429d826`)가 `origin/main`에 들어 있어야 합니다. `git merge-base --is-ancestor 429d826 origin/main && echo ok`가 `ok`를 출력하는지 확인합니다. 출력이 없으면 시작하지 않고 기록에만 적습니다.
3. `main`에 직접 푸시하지 않습니다. 끝나면 `main`으로 가는 PR을 엽니다.
4. 작업 중에 `origin/main`이 바뀌면 리베이스가 아니라 머지로 받습니다. `docs/antigravity_log.md`가 충돌하면 두 절을 모두 남기고, `site/proto/console4.html`은 손으로 합치지 않고 `python proto_src/console4/build.py`로 재빌드합니다.
5. config로 넓힌 빌드의 고치기 전 값은 측정하지 않아도 됩니다. 5-4절의 "지금 값"(Claude 쪽 서버에서 측정)을 씁니다. 기본 범위 빌드의 고치기 전 결과는 `origin/main`의 화면 파일로 만들 수 있으므로 언제 측정해도 됩니다(5-3절).
6. 한도가 다하면 그때까지 고친 것을 커밋해 푸시하고, PR 글과 `docs/antigravity_log.md`에 어디까지 했는지 적습니다.

## 1. 배경과 원인

- 분석 화면은 지금 표준담보 범위를 좁혀서 보여 줍니다(`src/postlife/config.py`의 `SCREEN_GROUPS` 보장 대분류 다섯, `SCREEN_TYPES` 급부유형 다섯). 곧 표준담보 사전 전체로 넓힙니다. 넓히는 커밋은 Claude가 합니다.
- 이 문서의 빌드는 셋입니다.
  - **기본 범위 빌드**: 지금 배포 화면 `site/proto/console4.html`(표준담보 190개, 대분류 5개).
  - **config로 넓힌 빌드**: `SCREEN_GROUPS`, `SCREEN_TYPES`를 사전 전체로 바꾼 상태로 만든 빌드(표준담보 355개, 대분류 11개, 급부유형 10개). 화면 범위를 실제로 넓히면 배포 화면이 이 빌드가 됩니다. 부록 B의 패치를 임시로 적용해 `out/`에 만듭니다(5-1절).
  - **`--scope all` 빌드**: 요청 58의 "넓힌 범위" 미리보기 빌드(표준담보 415개, 대분류 14개. 급부가 이어지지 않은 담보도 남깁니다).
- Claude 쪽 분석 에이전트가 `graph_check.py` 전체 실행(9개 해상도와 터치 조건)으로 측정한 결과, config로 넓힌 빌드는 2,052상태 가운데 아래 4건만 실패합니다. `--scope all` 빌드와 기본 범위 빌드는 실패가 없습니다.
  - `1280x600|matrix|EPOST_P610198_3819d8|lay_spectrum`, `1280x600|matrix|EPOST_P610198_3819d8|spectrum_iso`, `1280x680t|matrix|EPOST_P610198_3819d8|lay_spectrum`, `1280x680t|matrix|EPOST_P610198_3819d8|spectrum_iso`, 모두 `['spectrum_head_missing']`(`t`는 터치 조건, `lay_spectrum`은 생손보 비교 배치의 기본 시점, `spectrum_iso`는 같은 배치의 등각 시점).
- 검사의 뜻(`graph_check.py` 433~459행): 생손보 비교 배치에서 표시 중인 L2 담보 노드가 있는 보장 대분류마다 `DOMHEAD:<대분류>` 열 머리 이름표가 있어야 합니다. 하나라도 없으면 `spectrum_head_missing`입니다.

### 1-1. 원인 (Claude 쪽 분석)

- 빠지는 이름표는 뇌혈관보장 열 머리 하나입니다. 이 기준 종형에서 뇌혈관보장 열은 폭이 12.8px로 좁고, 열 머리 배치 순서(열 폭이 좁은 순서)에서 7번째입니다.
- 캔버스가 693x353(1280x600과 터치 1280x680)이라 전체 이름 띠를 건너뛰고(`denseSpecCols`, 5155행) 짧은 이름 띠도 건너뛰어(5164행의 조건) 작은 이름표 후보(60x18, 60x16)만 시도합니다. 먼저 배치된 이웃 열 머리 둘(위쪽 심장보장, 아래쪽 뇌심장보장)이 가까운 위치를 차지하고, 남는 먼 위치는 조작 바(HUD) 상자와 1.98px 겹쳐 후보가 하나도 남지 않습니다.
- `--scope all` 빌드는 L3 허브가 14개라 장면이 왼쪽으로 6.6px 옮겨져 1.16px 차이로 통과합니다. 기본 범위 빌드는 대분류가 5개라 이 조건이 생기지 않습니다.
- 관련 코드(`proto_src/console4/tab6.js`):
  - 조작 바 상자를 배치 장애물로 넣는 곳 4714~4715행, `pushLabel` 4717~4726행(후보를 차례로 시도해 처음 들어가는 위치에 바로 그림), `tryPlaceCanvasLabel` 4099~4110행.
  - `placeDomHeaderItem` 5028~5198행(열 머리 하나를 배치. 생손보 비교 배치에서는 전체 이름, 짧은 이름, 작은 이름표 순으로 후보 띠를 시도), 그 안의 `buildSpecBands` 5073~5141행(후보 띠 계산), `denseSpecCols` 5155행, 짧은 이름 띠를 건너뛰는 조건 5164행.
  - 열 머리 배치 순서 5200~5215행(`isSpecHubMode`, `spanOfSpecHead`로 열 폭이 좁은 순서로 정렬한 뒤 `placeDomHeaderItem(rh, true)`).

### 1-2. 참고 수정안 (부록 A, 추가 26행, 삭제 3행)

- 열 머리 배치 구간(5209~5214행)에서만 `pushLabel`의 그리기를 미뤄 둡니다(`deferredLabelDraws`). 배치와 기록(`placed`, `drawnLabels`, `drawnHeaders`)은 지금처럼 바로 하고, 그리기만 구간 끝에서 한 번에 합니다.
- 지금 순서로 배치한 뒤, 표시 중인 L2 담보가 있는 대분류의 열 머리 가운데 배치되지 않은 것(누락)이 있으면, 그 구간에서 늘어난 `placed`, `drawnLabels`, `drawnHeaders`를 되돌리고 빠진 열 머리를 맨 앞에 둔 순서로 한 번 더 배치합니다. 누락 수가 줄 때만 새 결과를 쓰고, 줄지 않으면 처음 결과를 다시 넣습니다.
- 누락이 없으면 배치와 그리는 순서가 지금과 같습니다. 그래서 기본 범위 빌드와 3개사 빌드는 바뀌지 않습니다(Claude 쪽 분석 에이전트가 재배치 실행 횟수를 세는 빌드로 두 빌드 모두 재배치가 한 번도 실행되지 않음을 확인).
- Claude 쪽 측정(전체 실행, 분석 에이전트): config로 넓힌 빌드 2,052상태 실패 4에서 0(달라진 값은 그 4개 상태의 `headers_count` 26에서 27, `label_count` 36에서 37), `--scope all` 빌드 2,052상태 실패 0에서 0(달라진 값 없음). 축소 실행 값은 5-4절에 있습니다.

## 2. 고칠 것

### 1번. config로 넓힌 빌드의 생손보 비교 배치에서 뇌혈관보장 열 머리가 빠짐

- 1280x600과 터치 1280x680에서 기준 종형 `EPOST_P610198_3819d8`의 생손보 비교 배치(기본 시점과 등각 시점)에 뇌혈관보장 열 머리 이름표가 표시되게 합니다. 구간을 한정한 재배치(참고 수정안)든 다른 방법이든 됩니다.
- 지킬 것:
  1. 글자 크기를 줄이지 않습니다. 새 색과 새 문구를 더하지 않습니다.
  2. 점검 도구의 기준값과 검사 코드를 바꾸지 않습니다.
  3. 표시하는 노드(담보, 허브, 회사)를 줄여서 맞추지 않습니다.
  4. 기본 범위 빌드와 3개사 빌드의 배치는 달라지지 않아야 합니다(누락이 없는 상태는 지금과 같은 결과).

### 2-1. 끝내는 기준

1~4는 Antigravity가 확인해 PR 글에 적고, 5는 Claude가 검수에서 합니다. 명령은 5-3절에 있습니다.

1. config로 넓힌 빌드(`out/console4_try.html`)의 `graph_check.py` 축소 실행 출력이 `상태 420개, 실패 0개`입니다. 지금 값은 `상태 420개, 실패 4개`와 1절의 네 행입니다.
2. 기본 범위 빌드(`site/proto/console4.html`)의 축소 실행이 `실패 0개`이고, 고치기 전 결과와 `cmp60.py`로 비교한 마지막 행이 `달라진 상태 0, 새 실패 0, 없어진 실패 0`입니다(소요 시간 `_ms`와 캔버스 높이 `H`만 달라진 상태는 세지 않습니다).
3. `python proto_src/console4/terms_check.py --built` 0건. 고친 내용을 커밋한 뒤 `python proto_src/console4/build.py`를 다시 실행해도 `git status`에 변경이 없습니다. `git diff origin/main --stat`에 4절의 수정 가능 파일만 있습니다(`src/`, `tests/`가 없어야 합니다).
4. `git diff origin/main -- proto_src/console4/tab6.js | grep -E '^\+' | grep -ciE 'font-size|fontSize|#[0-9a-f]{3,8}\b|rgba?\(|hsla?\('`의 출력이 0입니다(요청 58의 끝내는 기준 5와 같은 검사. 참고 수정안은 0). 0이 아니면 잡힌 행이 글자 크기나 색 값이 아닌 이유를 PR 글에 적습니다.
5. (Claude 검수) 네 빌드(기본 범위, 3개사, `--scope all`, config로 넓힌 빌드)의 `graph_check.py` 전체 실행 실패 0과 고치기 전과의 비교(config로 넓힌 빌드는 1절의 네 상태만 달라짐, 나머지 빌드는 달라진 상태 0), 결정성 재확인, `python -m pytest -q` 실패 0.

## 3. 알림 (고치지 않아도 됩니다)

고치지 않아도 되고, 의견이 있으면 PR 글의 "알림에 대한 의견"에 적습니다. 코드에 넣으려면 먼저 PR 글에 제안으로 적습니다(사용자와 정합니다).

1. **여유가 작은 다른 조건**: Claude 쪽 분석 에이전트가 열 머리별로 남는 빈 후보 수의 최솟값을 측정했습니다. config로 넓힌 빌드 1366x650의 비용배상보장 열 머리가 3(기준 종형 `EPOST_P500129_8dba92`, `EPOST_P500130_099c2b`, `EPOST_P500131_bac6c0`), `--scope all` 빌드 1366x650의 비용배상보장이 6입니다. 지금은 통과하지만 자료가 바뀌면 다시 빠질 수 있습니다.
2. **결정성의 0.5px 간헐 현상**: 기본 범위와 3개사 빌드의 전체 실행에서 다시 불러왔을 때 0.5px 차이(`determinism`)가 간헐적으로 나왔으나, 그 조건만 고치기 전과 참고 수정안 빌드에서 세 번씩 재실행하면 0회였습니다(Claude 쪽 분석). 이번 수정과 관계없는 기존 현상이고 이번 범위가 아닙니다. 축소 실행에서 이것이 나오면(상태가 421개가 되고 `<해상도>|determinism` 행이 실패로 나옵니다) 같은 명령을 한 번 더 실행하고, 두 결과를 PR 글에 적습니다.
3. **종형 구성 보기의 `+N` 배지와 담보 관계 곡선**: 담보 관계 곡선이 `+N` 배지 밑을 지나는 모양입니다. 배지의 채움색이 선 위에 그려져 숫자는 가려지지 않고, 배지를 옮기면 배지가 노드에서 멀어지고 표준담보 이름표가 2~3% 줄어 이번에는 고치지 않기로 했습니다. 고치지 않습니다.

## 4. 고치지 않을 것, 수정할 수 있는 파일과 금지 파일

- **고치지 않을 것**: 생손보 비교 배치의 노드 위치와 열 간격, 열 머리 후보 띠의 크기와 글자 크기, 다른 배치(교집합, 성좌)와 종형 구성 보기, 조작 바(HUD)의 위치와 크기, 3절의 알림 항목.
- **수정 가능**: `proto_src/console4/tab6.js`, 빌드 산출물 `site/proto/console4.html`(`python proto_src/console4/build.py`로만), 기록 `docs/antigravity_log.md`.
- **수정 금지**: 화면 자료(`proto_src/console4/*.json`, `proto_src/graph/graph.json`), 점검 도구(`graph_check.py`, `shoot.py`, `terms_check.py`)와 그 기준값, CSS 전부, `core.js`, `tab1.js`~`tab5.js`, `tab4.src.js`, `tpl.html`, `src/`(특히 `src/postlife/config.py`의 화면 범위 설정을 커밋하는 것), `scripts/`, `tests/`, `data/`, `docs/`(기록 파일 제외), `site/`의 다른 파일. 부록 B의 패치, 비교 스크립트, 측정 결과는 저장소 밖(`out/`, git 제외 폴더)에 두고 커밋하지 않습니다.

## 5. 확인 방법

### 5-1. 빌드

```bash
export PYTHONPATH=src
mkdir -p out
# 1. 기본 범위(배포 화면)
python proto_src/console4/build.py

# 2. config로 넓힌 빌드: 부록 B의 패치를 out/widen_scope.patch 로 저장한 뒤 임시로 적용해 자료를 만들고 바로 되돌린다
git apply out/widen_scope.patch
rm -rf out/console4_try && cp -r proto_src/console4 out/console4_try
python scripts/export_app_data.py --out out/console4_try
python proto_src/graph/build_data.py out/console4_try/graph.json
python proto_src/console4/build.py out/console4_try.html --src out/console4_try
git apply -R out/widen_scope.patch
git status --short            # src/ 와 tests/ 가 나오면 안 된다(out/ 은 git 제외라 나오지 않는다)

# 3. 화면 코드를 고칠 때마다(자료는 재생성하지 않는다)
cp proto_src/console4/tab6.js out/console4_try/tab6.js
python proto_src/console4/build.py out/console4_try.html --src out/console4_try
```

- 고치기 전에 1번 명령만 실행하면 `git status`에 변경이 없어야 합니다.
- 2번은 한 번만 하면 됩니다. 패치는 `src/postlife/config.py`, `src/postlife/site/scope.py`, `tests/test_site_scope.py`를 바꾸므로 적용한 채로 커밋하지 않습니다. `git apply -R`를 잊었으면 `git checkout -- src tests`로 되돌립니다. 범위를 실제로 넓히는 커밋은 Claude가 합니다.
- 2번의 `export_app_data.py`(`--out`)와 `build_data.py`(첫 인자)의 출력 경로를 꼭 줍니다. 패치를 적용한 상태에서는 넓힌 범위가 기본 범위로 취급되므로, `--scope all` 때와 달리 출력 경로를 빠뜨려도 멈추지 않고 커밋되는 위치(`proto_src/console4/`의 `*.json`, `tab3.js`, `tab4.js`와 `proto_src/graph/graph.json`)에 씁니다(코드를 읽어 확인했고 실행해 보지는 않았습니다). 그랬다면 그 파일들을 `git checkout --`으로 되돌립니다.
- Claude 쪽 서버에서 2번(패치 적용부터 되돌리기까지)은 28초 걸렸고, 되돌린 뒤 `git status --short`는 비어 있었습니다. 만든 `out/console4_try.html`은 표준담보 355개, 대분류 11개, 급부유형 10개입니다(`export_app_data.py`는 첫 행에 설정된 화면 범위인 대분류 14개와 급부유형 10개를 출력하지만, 화면 자료 `d.json`의 대분류는 11개입니다). 3번 재빌드는 몇 초면 됩니다.

### 5-2. 비교 스크립트 `cmp60.py`

아래 전문을 `out/cmp60.py`로 저장합니다. 표준 라이브러리만 씁니다.

```python
"""요청 60 비교. graph_check.py 결과 JSON 두 개(고치기 전, 고친 뒤)를 받아 같은 (해상도, 보기, 상태)의 측정값과 실패 목록을 비교한다.
저장소 밖 폴더(out/)에 두고 실행한다(스크립트와 출력은 커밋하지 않는다). 표준 라이브러리만 쓴다.

쓰기: python out/cmp60.py <고치기 전 결과 JSON> <고친 뒤 결과 JSON> [--show 40]
  비교 대상 상태: sizes.<해상도>.states.<키>.layout, sizes.<해상도>.view_matrix.<키>.layout, sizes.<해상도>.callout.<키>
  (상태 이름은 graph_check.py 의 summary_fails 키와 같다. 예: 1280x600|matrix|EPOST_P610198_3819d8|lay_spectrum)
  소요 시간(_ms 로 끝나는 키)과 캔버스 높이 H 는 실행마다 흔들릴 수 있어 "달라진 상태"에 넣지 않고 따로 센다.
  실패는 summary_fails 의 (상태, 실패 이름)으로 비교한다. 새 실패는 고친 뒤에만 있는 실패 이름이 하나라도 있는 상태,
  없어진 실패는 고치기 전에만 있던 실패 이름이 하나라도 있는 상태다.
  마지막 행: "달라진 상태 N, 새 실패 N, 없어진 실패 N"
"""
import json
import sys

VOLATILE = ('H',)


def states(res):
    out = {}
    for size, r in res.get('sizes', {}).items():
        for key, it in (r.get('states') or {}).items():
            out[f'{size}|{key}'] = it.get('layout') or {}
        for key, it in (r.get('view_matrix') or {}).items():
            out[f'{size}|matrix|{key}'] = it.get('layout') or {}
        for key, it in (r.get('callout') or {}).items():
            out[f'{size}|call|{key}'] = it or {}
    return out


def volatile(k):
    return k.endswith('_ms') or k in VOLATILE


def main(argv):
    show = 40
    if '--show' in argv:
        i = argv.index('--show'); show = int(argv[i + 1]); argv = argv[:i] + argv[i + 2:]
    a, b = (json.load(open(p, encoding='utf-8')) for p in argv[:2])
    SA, SB = states(a), states(b)
    changed, vol, lines = [], 0, []
    for k in sorted(set(SA) | set(SB)):
        if k not in SA or k not in SB:
            changed.append(k); lines.append(f'  {k}: 한쪽에만 있음({"고친 뒤" if k in SB else "고치기 전"})'); continue
        la, lb = SA[k], SB[k]
        diff = [f for f in sorted(set(la) | set(lb)) if la.get(f) != lb.get(f)]
        stable = [f for f in diff if not volatile(f)]
        if stable:
            changed.append(k)
            lines.append(f'  {k}: ' + ', '.join(f'{f} {la.get(f)} -> {lb.get(f)}' for f in stable))
        elif diff:
            vol += 1
    fa, fb = a.get('summary_fails', {}), b.get('summary_fails', {})
    new = {k: sorted(set(v) - set(fa.get(k, []))) for k, v in fb.items()}
    gone = {k: sorted(set(v) - set(fb.get(k, []))) for k, v in fa.items()}
    new = {k: v for k, v in new.items() if v}
    gone = {k: v for k, v in gone.items() if v}
    print(f"상태 수 {a.get('summary_states')} -> {b.get('summary_states')}, 실패 {len(fa)} -> {len(fb)}")
    print(f'측정값이 달라진 상태 {len(changed)}' + (f'(앞 {show}개)' if len(changed) > show else ''))
    print('\n'.join(lines[:show]) if lines else '  없음')
    print(f'소요 시간(_ms)이나 캔버스 높이(H)만 달라진 상태 {vol}(달라진 상태에 넣지 않음)')
    for name, d in (('새 실패', new), ('없어진 실패', gone)):
        print(f'{name} {len(d)}')
        for k, v in d.items():
            print(f'  {k} {v}')
    print(f'달라진 상태 {len(changed)}, 새 실패 {len(new)}, 없어진 실패 {len(gone)}')


if __name__ == '__main__':
    main(sys.argv[1:])
```

### 5-3. 실행 예

```bash
export PYTHONPATH=src
Q="--sizes 1280x600 --touch-sizes 1280x680 --no-alt --no-stage4 --no-call"
# 끝내는 기준 1: config로 넓힌 빌드(5-1절 3번으로 재빌드한 뒤)
python proto_src/console4/graph_check.py --html out/console4_try.html --out out/g60_try_after.json $Q
# 끝내는 기준 2: 기본 범위 빌드의 고치기 전(origin/main 의 화면 파일)과 고친 뒤
git show origin/main:site/proto/console4.html > out/base_before.html
python proto_src/console4/graph_check.py --html out/base_before.html --out out/g60_base_before.json $Q
python proto_src/console4/graph_check.py --html site/proto/console4.html --out out/g60_base_after.json $Q
python out/cmp60.py out/g60_base_before.json out/g60_base_after.json
# config로 넓힌 빌드의 고치기 전 결과가 있으면(필수 아님) 같은 방법으로 비교한다
# python out/cmp60.py out/g60_try_before.json out/g60_try_after.json
```

- 축소 실행은 Claude 쪽 서버에서 config로 넓힌 빌드가 약 4분(236~238초), 기본 범위 빌드가 약 3분(181~182초) 걸렸습니다(두 실행을 동시에 실행). 출력 첫 행이 `상태 N개, 실패 N개 -> <결과 파일>`이고, 실패가 있으면 그 아래에 상태마다 한 행씩 나옵니다.
- `cmp60.py`의 마지막 행이 `달라진 상태 N, 새 실패 N, 없어진 실패 N`입니다. 달라진 상태가 있으면 그 위에 상태별로 달라진 측정값이 나옵니다.

### 5-4. 지금 값

Claude 쪽 서버에서 이 문서의 명령 그대로 측정했습니다(2026-12-10, `origin/main` `573a3e1`, 두 축소 실행을 동시에 실행). 고치기 전 config로 넓힌 빌드의 결과는 Claude 쪽에서 앞서 같은 명령으로 측정한 결과와 `cmp60.py`로 비교해 달라진 상태 0이었습니다.

| 빌드 | 고치기 전 | 참고 수정안 적용 뒤 |
| --- | --- | --- |
| config로 넓힌 빌드, 축소 실행 | `상태 420개, 실패 4개`(1절의 네 행), 236초 | `상태 420개, 실패 0개`, 238초 |
| 기본 범위 빌드, 축소 실행 | `상태 420개, 실패 0개`, 182초 | `상태 420개, 실패 0개`, 181초 |

고치기 전 config로 넓힌 빌드의 축소 실행 출력:

```text
상태 420개, 실패 4개 -> out/g60_try_before.json
  1280x600|matrix|EPOST_P610198_3819d8|lay_spectrum ['spectrum_head_missing']
  1280x600|matrix|EPOST_P610198_3819d8|spectrum_iso ['spectrum_head_missing']
  1280x680t|matrix|EPOST_P610198_3819d8|lay_spectrum ['spectrum_head_missing']
  1280x680t|matrix|EPOST_P610198_3819d8|spectrum_iso ['spectrum_head_missing']
```

참고 수정안 적용 뒤 `python out/cmp60.py out/g60_try_before.json out/g60_try_after.json`(config로 넓힌 빌드):

```text
상태 수 420 -> 420, 실패 4 -> 0
측정값이 달라진 상태 4
  1280x600|matrix|EPOST_P610198_3819d8|lay_spectrum: headers_count 26 -> 27, label_count 36 -> 37, spectrum_head_missing 1 -> 0
  1280x600|matrix|EPOST_P610198_3819d8|spectrum_iso: headers_count 26 -> 27, label_count 36 -> 37, spectrum_head_missing 1 -> 0
  1280x680t|matrix|EPOST_P610198_3819d8|lay_spectrum: headers_count 26 -> 27, label_count 36 -> 37, spectrum_head_missing 1 -> 0
  1280x680t|matrix|EPOST_P610198_3819d8|spectrum_iso: headers_count 26 -> 27, label_count 36 -> 37, spectrum_head_missing 1 -> 0
소요 시간(_ms)이나 캔버스 높이(H)만 달라진 상태 416(달라진 상태에 넣지 않음)
새 실패 0
없어진 실패 4
  (1절의 네 행. 여기서는 생략)
달라진 상태 4, 새 실패 0, 없어진 실패 4
```

참고 수정안 적용 뒤 `python out/cmp60.py out/g60_base_before.json out/g60_base_after.json`(기본 범위 빌드)의 마지막 행은 `달라진 상태 0, 새 실패 0, 없어진 실패 0`이었습니다(소요 시간만 달라진 상태 419. 캔버스 높이 `H`가 달라진 상태는 이번 측정의 두 비교 모두 0).

참고 수정안 빌드의 다른 확인: 용어 검사 `원본 검사: console4 0건, graph 0건, 빌드 HTML 0건`, 끝내는 기준 4의 `grep` 출력 0, `git diff origin/main --stat`은 `proto_src/console4/tab6.js`와 `site/proto/console4.html` 두 파일(각 29행 변경). 화면 파일의 sha256 앞 16자리는 참고값입니다: 고치기 전 기본 범위 `5229ab7e9b372fd5`, 고치기 전 config로 넓힌 빌드 `7346673109ada8c9`, 참고 수정안의 기본 범위 `4bd2a8244453c071`, 참고 수정안의 config로 넓힌 빌드 `facaac5476a9075c`(주석 문구를 바꾸면 값이 달라집니다).

### 5-5. 확인 명령

1. `python proto_src/console4/build.py`. 고친 내용을 커밋한 뒤 다시 실행해도 `git status`에 변경이 없어야 합니다.
2. 5-3절의 축소 실행 두 빌드와 `cmp60.py`: 2-1절의 끝내는 기준 1과 2.
3. `python proto_src/console4/terms_check.py --built`: 0건.
4. 2-1절의 끝내는 기준 3의 `git diff origin/main --stat`과 끝내는 기준 4의 `grep`.
5. `graph_check.py` 전체 실행(네 빌드), `--scope all` 빌드, 3개사 빌드, 결정성 재확인, `python -m pytest -q`는 생략합니다(Claude가 검수에서 실행합니다).

## 6. 기록과 PR 글

- `docs/antigravity_log.md` 맨 아래에 "2026-12-XX 요청 60: 넓힌 범위 생손보 비교 배치의 대분류 열 머리 누락" 절을 추가합니다. 이전 절은 지우지 않습니다. 짧게 적습니다.
  - 고친 방법, 고친 파일, 부록 A의 참고 수정안과 다르게 한 것과 이유.
  - 축소 실행 두 빌드의 `상태 N개, 실패 N개` 행과 실패 목록, 기본 범위 빌드 `cmp60.py`의 마지막 행.
  - 용어 검사 결과, 끝내는 기준 4의 `grep` 결과, 커밋한 뒤 재빌드한 `git status`, 부록 B의 패치를 되돌린 뒤의 `git status --short`.
- PR 글에는 위 요약, config로 넓힌 빌드 1280x600에서 기준 종형 `EPOST_P610198_3819d8`의 생손보 비교 배치를 고친 뒤 찍은 캡처(뇌혈관보장 열 머리가 보이는 것), 3절의 "알림에 대한 의견"을 적습니다.

## 부록 A. 참고 수정안 diff

`origin/main`(`573a3e1`)에서 `git apply --check`로 적용되는 것을 확인했습니다. 저장소 루트에서 `git apply`로 적용할 수 있습니다.

```diff
diff --git a/proto_src/console4/tab6.js b/proto_src/console4/tab6.js
index f2e3f20..21a390c 100644
--- a/proto_src/console4/tab6.js
+++ b/proto_src/console4/tab6.js
@@ -4714,10 +4714,13 @@
     const hudGuardBox = measureHudCanvasBox(W, H);
     if (hudGuardBox) placed.push([hudGuardBox[0], hudGuardBox[1] + 0.8, hudGuardBox[2], hudGuardBox[3]]);
 
+    // 생손보 비교 열 머리를 다시 배치할 수 있게, 그 구간에서는 그리기를 미뤘다가 배치가 끝난 뒤 한 번에 그린다
+    let deferredLabelDraws = null;
     const pushLabel = (type, forId, lines, cands, ownKey, styleOpts = {}, headerMeta = null, marginX = 6, marginY = 4) => {
       const b = tryPlaceCanvasLabel(placed, nodeObs, W, H, cands, ownKey, marginX, marginY, leaderSegs);
       if (!b) return null;
-      drawAnimusLabel(ctx, b, lines, th, styleOpts);
+      if (deferredLabelDraws) deferredLabelDraws.push([b, lines, styleOpts]);
+      else drawAnimusLabel(ctx, b, lines, th, styleOpts);
       const rec = { type, for: forId, text: lines.join(' | '), box: b.map(f1), fs: NET_FS };
       if (headerMeta) Object.assign(rec, headerMeta);
       drawnLabels.push(rec);
@@ -5206,12 +5209,32 @@
         const sxs = ns.map(n => n.sx);
         return (nsKeep.length ? 0 : 1e5) + (Math.max(...sxs) - Math.min(...sxs));
       };
-      lay.domRimHeaders.slice().sort((a, b) => {
+      const specOrder = lay.domRimHeaders.slice().sort((a, b) => {
         const sa = spanOfSpecHead(a), sb = spanOfSpecHead(b);
         if (Math.abs(sa - sb) > 4) return sa - sb;
         const midC = ((a.nCols || lay.domRimHeaders.length) - 1) * 0.5;
         return Math.abs((a.colIdx ?? a.row) - midC) - Math.abs((b.colIdx ?? b.row) - midC) || a.row - b.row;
-      }).forEach(rh => placeDomHeaderItem(rh, true));
+      });
+      // 표시 중인 L2 담보가 있는 대분류의 열 머리만 누락으로 센다
+      const hasKeepL2 = rh => lay.l2.some(n => n.dom === rh.dom && (fc.mode === 'none' || fc.keepL2.has(n.si)));
+      const p0 = placed.length, d0 = drawnLabels.length, h0 = drawnHeaders.length;
+      deferredLabelDraws = [];
+      const runSpecOrder = ord => ord.filter(rh => !placeDomHeaderItem(rh, true) && hasKeepL2(rh));
+      const missed1 = runSpecOrder(specOrder);
+      if (missed1.length) {
+        // 이웃 열 머리가 먼저 배치되어 빠진 열 머리가 있으면, 빠진 열 머리를 앞에 두고 한 번 더 배치해 누락이 줄 때만 쓴다
+        const first = { placed: placed.splice(p0), drawn: drawnLabels.splice(d0), heads: drawnHeaders.splice(h0), draws: deferredLabelDraws };
+        deferredLabelDraws = [];
+        const missed2 = runSpecOrder(missed1.concat(specOrder.filter(rh => !missed1.includes(rh))));
+        if (missed2.length >= missed1.length) {
+          placed.splice(p0); drawnLabels.splice(d0); drawnHeaders.splice(h0);
+          placed.push(...first.placed); drawnLabels.push(...first.drawn); drawnHeaders.push(...first.heads);
+          deferredLabelDraws = first.draws;
+        }
+      }
+      const specDraws = deferredLabelDraws;
+      deferredLabelDraws = null;
+      specDraws.forEach(([b, lines, opts]) => drawAnimusLabel(ctx, b, lines, th, opts));
     }
 
     // 6.2b L3 허브 및 계보 노드 라벨(축 보조 표기보다 먼저 배치해 허브 누락 방지 + 좁은 공간 1줄 대분류명 축약)
```

## 부록 B. 넓히기용 패치 (5-1절 2번에서 임시로 적용하고 커밋하지 않음)

`out/widen_scope.patch`로 저장합니다. `origin/main`(`573a3e1`)에서 `git apply --check`로 적용되는 것을 확인했습니다. Claude 쪽에서 화면 범위를 넓히는 작업용으로 만든 패치이며, 이 작업에서는 config로 넓힌 빌드를 만드는 데만 씁니다.

```diff
diff --git a/src/postlife/config.py b/src/postlife/config.py
index 7ba4e81..c34e556 100644
--- a/src/postlife/config.py
+++ b/src/postlife/config.py
@@ -83,18 +83,21 @@ SCREEN_ORGS = ("EPOST", "HANWHALIFE", "SAMSUNGFIRE", "MERITZ", "SAMSUNGLIFE", "K
 SITE_ORGS = SCREEN_ORGS
 
 # 화면에 싣는 표준담보의 범위: 보장대분류(SCREEN_GROUPS)와 급부유형(SCREEN_TYPES)에 모두 드는 표준담보만 화면 자료에 싣는다.
-# SCREEN_ORGS 와 같은 성격이다. 표준담보 사전은 2026-12-02 확장으로 대분류 14개, 급부유형 10개가 되지만(data/seed), 화면 코드
-# (proto_src/console4 의 탭 코드와 관계 그래프)는 아직 대분류 다섯과 급부유형 다섯을 전제로 한다(관계 그래프의 대분류 필터와 허브,
-# 담보 비교의 급부유형 막대 줄, 치료 단계표). 그래서 시트와 스냅샷에 사전과 매핑이 먼저 들어와도 화면은 지금 범위만 보이게 한다.
-# 범위 밖 담보는 사전에서 빼고, 그 담보에 매핑된 급부는 대상외 급부와 같이 다룬다(src/postlife/site/scope.py 가 스냅샷을 읽는
-# 자리에서 거른다). 범위 안이라도 화면에 올린 회사의 급부가 확정 매핑이나 대기 추천으로 하나도 이어지지 않은 담보는 함께 뺀다
-# (사전을 시트에서 먼저 넓혀도 매핑이 없는 새 담보 때문에 화면 자료가 달라지지 않게 한다. 2026-12-02 결정). 치료 단계표의 열은
-# SCREEN_TYPES 를 따른다. 차례는 의미가 없다(화면의 차례는 compare.GROUP_ORDER 와 lineup.TYPES 가 정한다).
-# 넓히는 방법: 화면 코드가 새 대분류나 급부유형을 받을 준비가 되면 여기에 더하고 화면 자료를 다시 만든다. 그 전에 넓힌 화면을
-# 미리 만들어 보려면 화면 자료를 만드는 명령에 --scope all 을 주고 저장소 밖에 쓴다(scripts/dev/make_preview_snapshot.py 로
-# 사전과 매핑을 넓힌 스냅샷 복사본을 만들 수 있다. proto_src/console4/API.md 의 "화면에 싣는 범위").
-SCREEN_GROUPS = ("암보장", "뇌혈관보장", "심장보장", "뇌심장보장", "공통보장")
-SCREEN_TYPES = ("진단", "수술", "치료", "입원", "통원")
+# SCREEN_ORGS 와 같은 성격이다. 표준담보 사전(2026-12-02 확장)의 대분류 14개(validate.DICTIONARY_GROUPS)와 급부유형 10개
+# (site/scope.py 의 TYPE_ORDER)를 모두 싣는다. 넓히기 전에는 대분류 다섯(암보장, 뇌혈관보장, 심장보장, 뇌심장보장, 공통보장)과
+# 급부유형 다섯(진단, 수술, 치료, 입원, 통원)이었고, 화면 코드(proto_src/console4 의 탭 코드와 관계 그래프)는 사전 전체 범위로 만든
+# 미리보기 화면(--scope all)으로 검수한 뒤 넓혔다.
+# 사전에 새 대분류나 급부유형이 생기면 여기에 더하기 전까지는 화면에 싣지 않는다: 범위 밖 담보는 사전에서 빼고, 그 담보에 매핑된
+# 급부는 대상외 급부와 같이 다룬다(src/postlife/site/scope.py 가 스냅샷을 읽는 자리에서 거른다). 범위 안이라도 화면에 올린 회사의
+# 급부가 확정 매핑이나 대기 추천으로 하나도 이어지지 않은 담보는 함께 뺀다(사전을 시트에서 먼저 넓혀도 매핑이 없는 새 담보 때문에
+# 화면 자료가 달라지지 않게 한다. 2026-12-02 결정. 그래서 사전 전체를 범위로 두어도 --scope all 보다 담보가 적다). 치료 단계표의
+# 열은 SCREEN_TYPES 를 따른다. 차례는 의미가 없다(화면의 차례는 compare.GROUP_ORDER 와 lineup.TYPES 가 정한다).
+# 화면 자료를 만드는 명령의 --scope all 은 이 범위와 급부가 없는 담보 규칙을 쓰지 않은 화면을 저장소 밖에 만든다
+# (scripts/dev/make_preview_snapshot.py 로 사전과 매핑을 넓힌 스냅샷 복사본을 만들 수 있다. proto_src/console4/API.md 의
+# "화면에 싣는 범위").
+SCREEN_GROUPS = ("암보장", "뇌혈관보장", "심장보장", "뇌심장보장", "공통보장", "특정질병보장", "치매간병보장", "상해보장", "장해보장",
+                 "사망보장", "어린이보장", "임신출산보장", "치아보장", "비용배상보장")
+SCREEN_TYPES = ("진단", "수술", "치료", "입원", "통원", "검사", "장해", "사망", "생활자금", "비용")
 
 # 분석 화면 자료(cover.json)에 같은 보장금액 기준 월 보험료(같은보장금액보험료)를 실을지. 2026-12-02 실무자 의견("보험료 비교는 빼고
 # 보장금액으로 비교")으로 끈다. 계산(src/postlife/site/premium.py)과 적재 경로(scripts/load_premiums.py)는 보관한다
diff --git a/src/postlife/site/scope.py b/src/postlife/site/scope.py
index 7c08ac4..ee72340 100644
--- a/src/postlife/site/scope.py
+++ b/src/postlife/site/scope.py
@@ -1,11 +1,10 @@
 """화면에 싣는 표준담보의 범위(보장대분류와 급부유형)로 스냅샷을 거른다.
 
-표준담보 사전은 2026-12-02 확장으로 대분류 14개, 급부유형 10개가 되지만, 화면 코드(proto_src/console4 의 탭 코드, 관계 그래프)는
-아직 대분류 다섯(암보장, 뇌혈관보장, 심장보장, 뇌심장보장, 공통보장)과 급부유형 다섯(진단, 수술, 치료, 입원, 통원)을 전제로 한다.
-화면이 새 대분류와 급부유형을 받을 준비가 될 때까지 화면 자료에는 config.SCREEN_GROUPS 와 config.SCREEN_TYPES 에 모두 드는
-표준담보만 싣는다. 회사 거르기(site/orgs.py)와 같은 자리, 곧 스냅샷을 읽은 직후에 거른다(site/model.py 의 load,
-proto_src/graph/build_data.py 의 build). 그래서 분석 화면 자료(scripts/export_app_data.py), 관계 그래프 자료, 초기 버전 화면
-(scripts/build_site.py)이 모두 같은 범위를 쓴다.
+화면 자료에는 config.SCREEN_GROUPS 와 config.SCREEN_TYPES 에 모두 드는 표준담보만 싣는다. 지금 화면 범위는 표준담보 사전
+(2026-12-02 확장)의 대분류 14개와 급부유형 10개 전부다(넓히기 전에는 대분류 다섯과 급부유형 다섯이었다). 사전에 새 대분류나
+급부유형이 생기면 config 에 더하기 전까지는 아래 규칙으로 화면에서 빠진다. 회사 거르기(site/orgs.py)와 같은 자리, 곧 스냅샷을
+읽은 직후에 거른다(site/model.py 의 load, proto_src/graph/build_data.py 의 build). 그래서 분석 화면 자료
+(scripts/export_app_data.py), 관계 그래프 자료, 초기 버전 화면(scripts/build_site.py)이 모두 같은 범위를 쓴다.
 
 거르는 것
 - hum_표준담보사전: 대분류나 급부유형이 범위 밖인 행을 뺀다. 사전이 바뀌면 그 담보의 관계(data/seed/표준담보_관계.jsonl)도
@@ -92,8 +91,9 @@ def screen_types(scope: Any = None) -> tuple[str, ...]:
 
 def add_argument(parser: argparse.ArgumentParser) -> None:
     parser.add_argument("--scope", default=None, choices=(SCREEN, ALL),
-                        help="화면에 싣는 표준담보의 범위. screen(기본)은 config.SCREEN_GROUPS 와 config.SCREEN_TYPES 에 드는 담보만, "
-                             "all 은 사전의 모든 담보(넓힌 화면을 미리 만들어 볼 때. 커밋되는 자리에는 쓰지 않는다)")
+                        help="화면에 싣는 표준담보의 범위. screen(기본)은 config.SCREEN_GROUPS 와 config.SCREEN_TYPES 에 드는 담보 가운데 "
+                             "급부가 이어진 담보만, all 은 사전의 모든 담보(급부가 없는 담보도 남긴다. 미리보기용이라 커밋되는 "
+                             "자리에는 쓰지 않는다)")
 
 
 def out_of_scope(tables: dict[str, list[dict[str, Any]]], scope: Any = None) -> set[str]:
diff --git a/tests/test_site_scope.py b/tests/test_site_scope.py
index 965e13c..f98ed89 100644
--- a/tests/test_site_scope.py
+++ b/tests/test_site_scope.py
@@ -104,11 +104,15 @@ def tables() -> dict[str, list[dict]]:
     return out
 
 
-def test_settings_are_the_five_groups_and_five_types():
-    assert config.SCREEN_GROUPS == ("암보장", "뇌혈관보장", "심장보장", "뇌심장보장", "공통보장")
-    assert config.SCREEN_TYPES == ("진단", "수술", "치료", "입원", "통원")
-    # 화면 범위는 화면의 대분류 차례와 급부유형 차례의 앞쪽 다섯이다(차례를 따로 정하지 않는다)
-    assert set(config.SCREEN_GROUPS) == set(compare.GROUP_ORDER[:5]) and set(config.SCREEN_TYPES) == set(lineup.TYPES[:5])
+def test_settings_are_the_whole_dictionary():
+    """화면 범위는 표준담보 사전 전체다: 대분류 14개(검증 허용값, 화면의 대분류 차례)와 급부유형 10개(검증 허용값, 화면의 급부유형
+    차례). 차례를 따로 정하지 않는다."""
+    assert set(config.SCREEN_GROUPS) == set(compare.GROUP_ORDER) == ALLOWED[("hum_표준담보사전", "보장대분류")]
+    assert set(config.SCREEN_TYPES) == set(lineup.TYPES) == ALLOWED[("hum_표준담보사전", "급부유형")]
+    assert len(config.SCREEN_GROUPS) == len(set(config.SCREEN_GROUPS)) == 14
+    assert len(config.SCREEN_TYPES) == len(set(config.SCREEN_TYPES)) == 10
+    # 범위 밖 담보를 거르는 테스트가 쓰는 FIVE 는 넓히기 전의 화면 범위이고, 지금 범위의 일부다
+    assert set(FIVE.groups) < set(config.SCREEN_GROUPS) and set(FIVE.types) < set(config.SCREEN_TYPES)
 
 
 def test_parse_and_default():
```
