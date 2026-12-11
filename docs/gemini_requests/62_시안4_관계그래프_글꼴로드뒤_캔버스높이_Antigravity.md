# 요청 62. 관계 그래프에서 웹폰트가 늦게 로드되면 캔버스 높이가 작은 채로 남는 것 고치기 (Antigravity 개발 에이전트용)

**요약**: 분석 화면 관계 그래프 탭의 첫 렌더가 웹폰트 로드보다 먼저 일어나면, 캔버스 위 조작 바(`#gr-cam-bar`)가 대체 글꼴 폭 때문에 두 행으로 접힌 상태에서 캔버스 높이가 계산됩니다. 웹폰트가 도착해 조작 바가 한 행으로 돌아와도 캔버스 높이를 다시 계산하지 않아, 캔버스가 29px(1920x1080에서는 15px) 작은 채로 남고 그 아래에 빈 영역이 생깁니다. `tab6.js`의 `rerenderNet` 끝에 있는 폰트 로드 완료 처리가 다시 그리기만 하고 크기를 다시 계산하지 않는 것이 원인입니다. 새 브랜치에서 고칩니다.

- 측정은 Claude 쪽 서버에서 Playwright(Chromium)로 했습니다. 점검 스크립트 `check62.py`의 전문은 부록 B에 있습니다.
- Claude 쪽에서 원인을 분석하고 `tab6.js`의 참고 수정안을 만들어 측정했습니다. diff 는 부록 A에 있습니다(추가 5행, 삭제 2행). 그대로 옮겨도 되고 더 나은 방법을 써도 됩니다.
- 코드 행 번호는 `origin/main`(`d1a2edd`, 분석 화면의 담보 범위를 표준담보 사전 전체로 넓힌 커밋) 기준입니다. 행이 어긋나면 함수 이름과 코드 문구로 찾습니다.
- 이 문서는 `tab6.js`만 고칩니다.

## 사람이 할 일

Antigravity 앱 세션에 이 지시를 넣습니다.

> `git fetch origin` 뒤 `git switch -c antigravity/graph-font-resize origin/main` 으로 브랜치를 만들고 `docs/gemini_requests/62_시안4_관계그래프_글꼴로드뒤_캔버스높이_Antigravity.md` 를 읽어 0절의 시작 조건을 확인한 다음 2절을 고치고 `main` 으로 가는 PR 을 연다. 확인은 재빌드, `check62.py`(고치기 전 빌드와 고친 빌드), 기본 빌드의 `graph_check.py` 축소 실행(1280x600 과 터치 1280x680)과 `cmp60.py` 비교, 용어 검사, 커밋 뒤 재빌드의 `git status` 까지만 하고 `graph_check.py` 전체 실행, 결정성 재확인, `pytest` 전체는 생략한다(Claude 가 검수에서 실행한다). 끝나는 대로 바로 푸시하고 기록은 짧게 적는다. 한도가 다하면 거기까지 푸시하고 기록한다.

---

## 0. 출발 브랜치와 넘기는 방법

1. `git fetch origin` 뒤 `origin/main`에서 브랜치 `antigravity/graph-font-resize`를 만듭니다.
2. 시작 조건: 담보 범위를 넓힌 커밋(`d1a2edd`)이 `origin/main`에 들어 있어야 합니다. `git merge-base --is-ancestor d1a2edd origin/main && echo ok`가 `ok`를 출력하는지 확인합니다. 출력이 없으면 작업을 시작하지 않고 그 사실을 사용자에게 알립니다.
3. `main`에 직접 푸시하지 않습니다. 끝나면 `main`으로 가는 PR을 엽니다.
4. 작업 중에 `origin/main`이 바뀌면 리베이스가 아니라 머지로 받습니다. `docs/antigravity_log.md`가 충돌하면 두 절을 모두 남기고, `site/proto/console4.html`은 손으로 합치지 않고 `python proto_src/console4/build.py`로 재빌드합니다.
5. 고치기 전 결과는 `origin/main`의 화면 파일로 만들 수 있으므로 언제 측정해도 됩니다(5-3절).
6. 한도가 다하면 그때까지 고친 것을 커밋해 푸시하고, PR 글과 `docs/antigravity_log.md`에 어디까지 했는지 적습니다.

## 1. 배경과 원인

- 분석 화면(`site/proto/console4.html`, 원본 `proto_src/console4/`)은 웹폰트(PLKo, PLNum)를 HTML 안에 base64로 포함하고 `font-display: block`으로 선언합니다. 관계 그래프 탭의 첫 렌더가 웹폰트 로드보다 먼저 일어나는 경우가 있습니다(Claude 쪽에서 여러 페이지를 동시에 여는 부하 재현과 웹폰트 응답을 늦춘 재현으로 확인).
- 그때는 대체 글꼴 폭으로 조작 바(`#gr-cam-bar`)가 두 행으로 접혀 높이가 36px에서 65px로 늘어납니다(1920x1080에서는 56px에서 71px). `rerenderNet`이 이 상태에서 `netArea`로 캔버스 높이를 계산해 캔버스 영역(`#gr-net`)의 높이로 고정합니다.
- 웹폰트가 도착하면 조작 바는 한 행으로 돌아오지만 캔버스 높이는 그대로라, 캔버스가 1366x768과 1366x650에서 29px, 1920x1080에서 15px 작고 그 아래에 빈 영역이 생깁니다. 창 크기 변경, 종형이나 조건 변경, 전체 화면 전환처럼 다시 렌더하는 일이 있을 때까지 유지됩니다.
- Claude 쪽 조사에서는 화면을 열면 처음 선택되는 기본 종형에서만 남았습니다. 다른 종형으로 바꾸면 다시 렌더하면서 높이를 다시 계산하기 때문입니다.
- 점검 도구(`graph_check.py`)로 측정할 때 이 종형의 보기 조합에서 캔버스 높이가 실행마다 한 상태씩 29px 작게 나와 이름표 수가 1~2개 달라지는 원인이 이것이었습니다(Claude 쪽 조사).

### 1-1. 원인 (Claude 쪽 분석)

관련 코드(`proto_src/console4/tab6.js`, `origin/main` `d1a2edd` 기준):

- `netArea` 6685~6706행: 가로 화면에서는 `#z-center`의 아래 끝에서 캔버스 영역의 위 끝을 빼서 높이를 계산합니다. 캔버스 영역 위에 있는 조작 바의 높이가 바뀌면 이 값이 바뀝니다.
- `rerenderNet` 6759~6820행: 6780행에서 `netArea`를 부르고 6788행에서 `host.style.height`로 고정한 뒤, 6794~6795행에서 캔버스 크기를 정합니다.
- 폰트 로드 완료 처리 6812~6819행(지금 코드):

```js
    if (document.fonts && document.fonts.status !== 'loaded') {
      document.fonts.ready.then(() => {
        if (App.state.tab === 'graph' && state.preset === 'cover') {
          lineMetrics = null;
          drawTensorFrame(performance.now());
        }
      });
    }
```

- 이 처리는 글자 높이 값(`lineMetrics`)만 비우고 다시 그리므로 캔버스 크기를 다시 계산하지 않습니다.
- 이 처리에는 한 번만 등록되게 하는 보호가 없어, 웹폰트가 도착하기 전에 `rerenderNet`이 여러 번 실행되면 그 횟수만큼 등록됩니다. Claude 쪽에서 웹폰트 응답을 6초 늦추고 도착 전에 같은 종형으로 `App.set`과 창 크기 변경 이벤트를 실행했을 때 고치기 전 빌드에서 2번 등록됐습니다(참고 수정안 빌드에서는 1번).

### 1-2. 참고 수정안 (부록 A, 추가 5행, 삭제 2행)

- 폰트 로드 완료 처리의 `drawTensorFrame(performance.now())`를 `rerenderGraph(false)`로 바꿉니다. `rerenderGraph`(7578행)는 같은 모듈의 함수 선언이라 이 위치에서 부를 수 있고, 관계 그래프 기본 보기(`state.preset === 'cover'`)에서는 `rerenderNet`을 다시 실행해 `netArea`로 높이를 다시 계산하고 캔버스 크기와 레이아웃(`rebuildTensor`)을 다시 계산한 뒤 그립니다. 창 크기 변경 때 실행되는 처리(10187행 이후의 `App.on('resize', ...)`)와 같은 함수입니다.
- 한 행 교체만으로도 결과는 같지만, 위처럼 등록이 여러 번 쌓이면 웹폰트 도착 뒤 전체 렌더가 그 횟수만큼 반복됩니다. 그래서 `tensor.fontWait` 표시로 대기 중인 처리가 하나만 있게 했습니다. 표시는 처리 안에서 `rerenderGraph` 부르기 전에 내리므로, 다시 렌더할 때 글꼴이 아직 로드 중이면 한 번 더 등록되고, 로드가 끝난 상태이면 등록되지 않습니다(`document.fonts.status`가 `loaded`). 반복 등록이 계속되는 경우는 없습니다.
- 다시 렌더할 때 장면이 같으면 `rebuildTensor(false)`가 되어 장면 전환 애니메이션을 시작하지 않습니다. 창 크기 변경 때와 같은 함수를 실행하므로 선택, 시점 같은 보기 상태도 창 크기 변경 때와 같게 처리됩니다.
- 첫 렌더 때 웹폰트가 이미 로드된 경우에는 이 처리가 등록되지 않으므로 동작이 지금과 같습니다.

## 2. 고칠 것

### 1번. 웹폰트가 늦게 로드되면 관계 그래프 캔버스 높이가 작은 채로 남음

- 웹폰트가 도착한 뒤 관계 그래프 캔버스 높이가 웹폰트가 먼저 로드된 정상 실행의 높이와 같아지게 합니다. 참고 수정안이든 다른 방법이든 됩니다.
- 지킬 것:
  1. 조작 바의 문구, 글자 크기, 행 바꿈 규칙과 CSS를 바꾸지 않습니다.
  2. 점검 도구의 기준값과 검사 코드를 바꾸지 않습니다.
  3. 웹폰트가 먼저 로드된 실행의 배치는 달라지지 않아야 합니다(5-3절의 비교가 달라진 상태 0).
  4. 글꼴 로드를 기다리게 해서 첫 렌더를 늦추지 않습니다.

### 2-1. 끝내는 기준

1~4는 Antigravity가 확인해 PR 글에 적고, 5는 Claude가 검수에서 합니다. 명령은 5-3절에 있습니다.

1. `check62.py`를 고친 빌드(`site/proto/console4.html`)에 실행한 마지막 두 행이 `재현된 해상도 3/3`, `실패 0`입니다. 고치기 전 빌드(`out/base_before.html`)는 `재현된 해상도 3/3`, `실패 3`입니다(5-4절의 지금 값). 고치기 전 빌드에서 `재현된 해상도`가 3/3이 아니면 `--delay 5000`으로 다시 실행하고, 그래도 재현되지 않으면 두 출력을 PR 글에 적습니다(이 경우 고친 빌드의 `실패 0`만으로는 확인할 수 없으므로 Claude가 검수에서 측정합니다).
2. 고친 빌드의 `graph_check.py` 축소 실행 출력 첫 행이 `상태 420개, 실패 0개`이고, 고치기 전 결과와 `cmp60.py`로 비교한 마지막 행이 `달라진 상태 0, 새 실패 0, 없어진 실패 0`입니다(기준은 이 한 행입니다. 그 위의 `소요 시간(_ms)이나 캔버스 높이(H)만 달라진 상태` 행의 수는 실행마다 다르므로 보지 않습니다). 5-3절의 캔버스 높이 비교 명령의 출력이 `캔버스 높이 H 가 다른 상태 0`입니다(0이 아니면 그 수와 상태 이름을 PR 글에 적습니다).
3. `python proto_src/console4/terms_check.py --built` 0건. 고친 내용을 커밋한 뒤 `python proto_src/console4/build.py`를 다시 실행해도 `git status`에 변경이 없습니다. `git diff origin/main --stat`에 4절의 수정 가능 파일만 있습니다(`src/`, `tests/`가 없어야 합니다).
4. `git diff origin/main -- proto_src/console4/tab6.js | grep -E '^\+' | grep -ciE 'font-size|fontSize|#[0-9a-f]{3,8}\b|rgba?\(|hsla?\('`의 출력이 0입니다(참고 수정안은 0). 출력이 0이면 정상이고, 이때 `grep -c`가 일치하는 행이 없어 종료 코드 1을 내는 것도 정상입니다. 0이 아니면 잡힌 행이 글자 크기나 색 값이 아닌 이유를 PR 글에 적습니다.
5. (Claude 검수) `graph_check.py` 전체 실행 실패 0과 고치기 전과의 비교, 결정성 재확인, `check62.py` 반복 실행, `python -m pytest -q` 실패 0.

## 3. 알림 (고치지 않아도 됩니다)

고치지 않아도 되고, 의견이 있으면 PR 글의 "알림에 대한 의견"에 적습니다. 코드에 넣으려면 먼저 PR 글에 제안으로 적습니다(사용자와 정합니다).

1. **실제 화면에서 생기는 빈도**: Claude 쪽에서는 웹폰트 응답을 일부러 늦춘 재현과 여러 페이지를 동시에 여는 부하 재현에서만 측정했습니다. 사무용 PC나 GitHub Pages에서 화면을 열 때 얼마나 자주 생기는지는 측정하지 않았습니다.
2. **점검 도구의 결정성 0.5px 간헐 현상과의 관계**: 요청 60의 알림 2에 적은 결정성(`determinism`) 0.5px 간헐 실패가 이 현상과 관계있는지는 확인하지 않았습니다. 축소 실행에서 이것이 나오면(상태가 421개가 되고 `<해상도>|determinism` 행이 실패로 나옵니다) 같은 명령을 한 번 더 실행하고, 두 결과를 PR 글에 적습니다.
3. **다른 탭의 폰트 로드 처리**: `core.js`, `tab2.js`, `tab4.js`에도 `document.fonts.ready` 처리가 있습니다. 이번 범위가 아니므로 고치지 않습니다.

## 4. 고치지 않을 것, 수정할 수 있는 파일과 금지 파일

- **고치지 않을 것**: 조작 바(`#gr-cam-bar`)의 구성과 문구, 행 바꿈, 캔버스 높이 계산(`netArea`), 웹폰트 선언(`font-display` 포함)과 글꼴 파일, 다른 탭, 3절의 알림 항목.
- **수정 가능**: `proto_src/console4/tab6.js`, 빌드 산출물 `site/proto/console4.html`(`python proto_src/console4/build.py`로만), 기록 `docs/antigravity_log.md`.
- **수정 금지**: `tab6.js` 밖의 JS 전부(`core.js`, `tab1.js`~`tab5.js`, `tab4.src.js` 등), CSS 전부, `tpl.html`, 화면 자료(`proto_src/console4/*.json`, `proto_src/graph/graph.json`), 점검 도구(`graph_check.py`, `shoot.py`, `terms_check.py`)와 그 기준값, `src/`, `scripts/`, `tests/`, `data/`, `docs/`(기록 파일 제외), `site/`의 다른 파일. 점검 스크립트, 비교 스크립트, 측정 결과는 저장소 밖(`out/`, git 제외 폴더)에 두고 커밋하지 않습니다.

## 5. 확인 방법

### 5-1. 빌드

```bash
export PYTHONPATH=src
mkdir -p out
python proto_src/console4/build.py
```

- 고치기 전에 실행하면 `git status`에 변경이 없어야 합니다. Claude 쪽 서버에서 `origin/main` 그대로 재빌드한 결과는 커밋된 화면 파일과 같았고, 참고 수정안을 적용해 두 번 재빌드한 결과도 서로 같았습니다.

### 5-2. 스크립트 준비

- 부록 B의 전문을 `out/check62.py`로 저장합니다. Playwright만 씁니다(점검 도구와 같은 환경).
- 비교 스크립트 `cmp60.py`는 요청 60 지시서(`docs/gemini_requests/60_시안4_관계그래프_넓힌범위_대분류머리글누락_Antigravity.md`) 5-2절의 전문을 `out/cmp60.py`로 저장해 씁니다. 요청 60 작업 때 만든 `out/cmp60.py`가 있으면 그대로 씁니다.
- `check62.py`는 해상도마다 화면을 두 번 엽니다. 한 번은 HTML 그대로 열어 웹폰트 로드가 끝난 뒤의 캔버스 높이(기준 H)를 측정하고, 한 번은 HTML 안의 base64 글꼴을 가상의 주소(`http://fontdelay.test/fontN.woff2`)로 바꾼 임시 HTML을 열고 그 응답을 `--delay` 밀리초(기본 2500) 늦춰, 첫 렌더 높이와 웹폰트 도착 뒤 높이를 측정합니다. 임시 HTML은 시스템 임시 폴더에 쓰고 끝나면 지웁니다. 웹폰트 도착 뒤에는 창 크기 변경이나 종형 변경을 하지 않습니다.
- 출력은 해상도마다 한 행(`기준 H`, `첫 렌더 H`와 그때의 조작 바 높이, `글꼴 도착 뒤 H`, `재현 예/아니오`, `통과/실패`)이고, 마지막 두 행이 `재현된 해상도 N/3`, `실패 N`입니다. `재현 아니오`는 첫 렌더 때 이미 웹폰트가 적용되어 이 점검으로 확인할 수 없다는 뜻입니다.

### 5-3. 실행 예

```bash
export PYTHONPATH=src
# 끝내는 기준 1: 고치기 전(origin/main 의 화면 파일)과 고친 뒤
git show origin/main:site/proto/console4.html > out/base_before.html
python out/check62.py out/base_before.html
python out/check62.py site/proto/console4.html

# 끝내는 기준 2: 축소 실행과 비교
Q="--sizes 1280x600 --touch-sizes 1280x680 --no-alt --no-stage4 --no-call"
python proto_src/console4/graph_check.py --html out/base_before.html --out out/g62_before.json $Q
python proto_src/console4/graph_check.py --html site/proto/console4.html --out out/g62_after.json $Q
python out/cmp60.py out/g62_before.json out/g62_after.json
# cmp60.py 는 캔버스 높이 H 만 달라진 상태를 소요 시간과 함께 따로 세므로, H 가 다른 상태 수를 따로 확인한다
python -c "import json,sys; sys.path.insert(0,'out'); import cmp60; a=cmp60.states(json.load(open('out/g62_before.json',encoding='utf-8'))); b=cmp60.states(json.load(open('out/g62_after.json',encoding='utf-8'))); d=[k for k in a if k in b and a[k].get('H')!=b[k].get('H')]; print('캔버스 높이 H 가 다른 상태', len(d)); print('\n'.join(d[:20]))"
```

- `check62.py`는 Claude 쪽 서버에서 한 번에 약 24초 걸렸습니다.
- 축소 실행의 출력 첫 행이 `상태 N개, 실패 N개 -> <결과 파일>`이고, 실패가 있으면 그 아래에 상태마다 한 행씩 나옵니다. 두 축소 실행은 동시에 실행해도 됩니다.

### 5-4. 지금 값

Claude 쪽 서버에서 이 문서의 명령 그대로 측정했습니다(2026-12-11, `origin/main` `d1a2edd`).

`check62.py`, 고치기 전 빌드(세 번 실행해 세 번 모두 같은 출력):

```text
글꼴 4개를 지연 주소로 바꿈, 지연 2500ms
1366x768 기준 H 436(조작 바 36px), 첫 렌더 H 407(조작 바 65px, 글꼴 loading), 글꼴 도착 뒤 H 407(조작 바 36px), 재현 예, 실패
1366x650 기준 H 388(조작 바 36px), 첫 렌더 H 359(조작 바 65px, 글꼴 loading), 글꼴 도착 뒤 H 359(조작 바 36px), 재현 예, 실패
1920x1080 기준 H 727(조작 바 56px), 첫 렌더 H 712(조작 바 71px, 글꼴 loading), 글꼴 도착 뒤 H 712(조작 바 56px), 재현 예, 실패
재현된 해상도 3/3
실패 3
```

`check62.py`, 참고 수정안 빌드(세 번 실행해 세 번 모두 같은 출력):

```text
글꼴 4개를 지연 주소로 바꿈, 지연 2500ms
1366x768 기준 H 436(조작 바 36px), 첫 렌더 H 407(조작 바 65px, 글꼴 loading), 글꼴 도착 뒤 H 436(조작 바 36px), 재현 예, 통과
1366x650 기준 H 388(조작 바 36px), 첫 렌더 H 359(조작 바 65px, 글꼴 loading), 글꼴 도착 뒤 H 388(조작 바 36px), 재현 예, 통과
1920x1080 기준 H 727(조작 바 56px), 첫 렌더 H 712(조작 바 71px, 글꼴 loading), 글꼴 도착 뒤 H 727(조작 바 56px), 재현 예, 통과
재현된 해상도 3/3
실패 0
```

축소 실행(두 빌드를 동시에 실행): 고치기 전 `상태 420개, 실패 0개`, 참고 수정안 `상태 420개, 실패 0개`. `python out/cmp60.py out/g62_before.json out/g62_after.json`:

```text
상태 수 420 -> 420, 실패 0 -> 0
측정값이 달라진 상태 0
  없음
소요 시간(_ms)이나 캔버스 높이(H)만 달라진 상태 N(달라진 상태에 넣지 않음)
새 실패 0
없어진 실패 0
달라진 상태 0, 새 실패 0, 없어진 실패 0
```

`소요 시간(_ms)이나 캔버스 높이(H)만 달라진 상태` 행의 수(위에서 N)는 실행마다 다르므로 비교하지 않습니다. 끝내는 기준은 마지막 행 `달라진 상태 0, 새 실패 0, 없어진 실패 0` 한 행입니다.

캔버스 높이 비교 명령의 출력은 `캔버스 높이 H 가 다른 상태 0`이었습니다(두 빌드 모두 420상태의 H 가 353).

참고 수정안 빌드의 다른 확인: 용어 검사 `원본 검사: console4 0건, graph 0건, 빌드 HTML 0건`, 끝내는 기준 4의 `grep` 출력 0, `git diff origin/main --stat`은 `proto_src/console4/tab6.js`와 `site/proto/console4.html` 두 파일(각 추가 5행, 삭제 2행). 화면 파일의 sha256 앞 16글자는 참고값입니다: 고치기 전 `8cf034f417f9de1a`, 참고 수정안 `7cb930dc4a2c43e9`(주석 문구를 바꾸면 값이 달라집니다).

### 5-5. 확인 명령

1. `python proto_src/console4/build.py`. 고친 내용을 커밋한 뒤 다시 실행해도 `git status`에 변경이 없어야 합니다.
2. 5-3절의 `check62.py` 두 빌드: 2-1절의 끝내는 기준 1.
3. 5-3절의 축소 실행 두 빌드와 `cmp60.py`, 캔버스 높이 비교 명령: 2-1절의 끝내는 기준 2.
4. `python proto_src/console4/terms_check.py --built`: 0건.
5. 2-1절의 끝내는 기준 3의 `git diff origin/main --stat`과 끝내는 기준 4의 `grep`.
6. `graph_check.py` 전체 실행, 결정성 재확인, `python -m pytest -q`는 생략합니다(Claude가 검수에서 실행합니다).

## 6. 기록과 PR 글

- `docs/antigravity_log.md` 맨 아래에 "2026-12-XX 요청 62: 관계 그래프 웹폰트 로드 뒤 캔버스 높이" 절을 추가합니다. 이전 절은 지우지 않습니다. 짧게 적습니다.
  - 고친 방법, 고친 파일, 부록 A의 참고 수정안과 다르게 한 것과 이유.
  - `check62.py` 두 빌드의 마지막 두 행, 축소 실행의 `상태 N개, 실패 N개` 행, `cmp60.py`의 마지막 행, 캔버스 높이 비교 명령의 출력.
  - 용어 검사 결과, 끝내는 기준 4의 `grep` 결과, 커밋한 뒤 재빌드한 `git status`.
- PR 글에는 위 요약과 3절의 "알림에 대한 의견"을 적습니다.

## 부록 A. 참고 수정안 diff

`origin/main`(`d1a2edd`)에서 `git apply --check`로 적용되는 것을 확인했습니다. 저장소 루트에서 `git apply`로 적용할 수 있습니다. 적용한 뒤 `python proto_src/console4/build.py`로 재빌드합니다.

```diff
diff --git a/proto_src/console4/tab6.js b/proto_src/console4/tab6.js
index 66c1dc8..12476fd 100644
--- a/proto_src/console4/tab6.js
+++ b/proto_src/console4/tab6.js
@@ -6809,11 +6809,14 @@
     syncLeftActive();
     const hadPrevScene = !!(tensor.lay && tensor.lay.sc.sig !== sceneOf(g, c).sig);
     rebuildTensor(hadPrevScene);
-    if (document.fonts && document.fonts.status !== 'loaded') {
+    if (document.fonts && document.fonts.status !== 'loaded' && !tensor.fontWait) {
+      tensor.fontWait = true;
       document.fonts.ready.then(() => {
+        tensor.fontWait = false;
         if (App.state.tab === 'graph' && state.preset === 'cover') {
           lineMetrics = null;
-          drawTensorFrame(performance.now());
+          // 웹폰트가 도착하면 조작 바의 행 수가 바뀔 수 있어 캔버스 크기부터 다시 계산한다.
+          rerenderGraph(false);
         }
       });
     }
```

## 부록 B. 점검 스크립트 `check62.py`

`out/check62.py`로 저장합니다(커밋하지 않습니다).

```python
"""요청 62 점검. 웹폰트가 늦게 도착할 때 관계 그래프 캔버스 높이가 정상 실행과 같아지는지 본다.
저장소 밖 폴더(out/)에 두고 실행한다(스크립트와 출력은 커밋하지 않는다). Playwright(Chromium)가 필요하다.

쓰기: python out/check62.py <빌드된 화면 HTML> [--sizes 1366x768,1366x650,1920x1080] [--delay 2500]

해상도마다 두 번 연다.
  1. 정상 실행: HTML 을 그대로 열고(글꼴은 HTML 안의 base64) 글꼴 로드가 끝난 뒤 창 크기 변경 이벤트로 한 번 더 렌더해
     캔버스 높이(기준 H)를 측정한다.
  2. 글꼴 지연 실행: HTML 안의 base64 글꼴(url(data:font/woff2;base64,...))을 http://fontdelay.test/fontN.woff2 로 바꾼
     임시 HTML 을 열고, 그 주소의 응답을 --delay 밀리초 늦춘다. 첫 렌더에서 캔버스 영역(#gr-net)에 처음 지정된 높이와
     그때의 조작 바 높이, 글꼴 상태를 기록하고, 글꼴 도착 뒤의 높이를 측정한다. 글꼴 도착 뒤에는 창 크기 변경이나 종형 변경 같은 조작을 하지 않는다.
     (page.goto 는 load 이벤트까지 기다리고 load 는 글꼴 응답까지 기다리므로, 첫 렌더 값은 MutationObserver 기록에서 읽는다.)
판정: 글꼴 도착 뒤 H 가 기준 H 와 다르면 실패.
"재현"은 첫 렌더 H 가 기준 H 와 달랐다는 뜻이다(조작 바가 대체 글꼴 폭으로 두 행이 된 상태).
재현되지 않은 해상도는 이 점검으로 판정할 수 없으므로 --delay 를 늘려 다시 실행한다.
마지막 행: "실패 N"
"""
import argparse
import asyncio
import base64
import re
import shutil
import sys
import tempfile
from pathlib import Path

from playwright.async_api import async_playwright

FONT_RE = re.compile(r'url\(\s*["\']?data:font/woff2;base64,([A-Za-z0-9+/=]+)["\']?\s*\)')

WAIT_JS = """() => { const bl = document.getElementById('boot-loader');
  const blDone = !bl || bl.hidden || getComputedStyle(bl).pointerEvents === 'none' || getComputedStyle(bl).display === 'none';
  const cv = document.getElementById('gr-tensor-canvas');
  const d = window.App && App.graphDebugState ? App.graphDebugState() : null;
  return !!(blDone && cv && d && d.ready && !d.morphing && !d.camTweening); }"""

MEASURE_JS = """() => { const d = App.graphDebugState(); const bar = document.getElementById('gr-cam-bar');
  return { H: d.H, bar: bar ? Math.round(bar.getBoundingClientRect().height) : null,
           fonts: document.fonts ? document.fonts.status : 'none', base: App.state.base }; }"""

INIT_JS = """try { localStorage.setItem('postlife-c4-motion', 'off'); } catch (e) {}
new MutationObserver(ms => { for (const m of ms) if (m.target.id === 'gr-net') { const b = document.getElementById('gr-cam-bar');
  (window.__c62 = window.__c62 || []).push({ H: parseInt(m.target.style.height, 10), bar: b ? Math.round(b.getBoundingClientRect().height) : null,
    fonts: document.fonts ? document.fonts.status : 'none' }); break; } })
  .observe(document, { subtree: true, attributes: true, attributeFilter: ['style'] });"""


async def wait_tensor(pg):
    await pg.wait_for_function(WAIT_JS, timeout=15000)
    await pg.wait_for_timeout(120)


async def wait_fonts(pg):
    await pg.wait_for_function("() => !document.fonts || document.fonts.status === 'loaded'", timeout=30000)
    await pg.wait_for_timeout(500)
    await wait_tensor(pg)


async def normal_run(br, url, vw, vh):
    ctx = await br.new_context(viewport={'width': vw, 'height': vh})
    await ctx.add_init_script(INIT_JS)
    pg = await ctx.new_page()
    try:
        await pg.goto(url)
        await wait_tensor(pg)
        await wait_fonts(pg)
        raw = await pg.evaluate(MEASURE_JS)
        await pg.evaluate("() => window.dispatchEvent(new Event('resize'))")
        await pg.wait_for_timeout(600)
        await wait_tensor(pg)
        ref = await pg.evaluate(MEASURE_JS)
        return raw, ref
    finally:
        await ctx.close()


async def slow_run(br, url, fonts, delay, vw, vh):
    ctx = await br.new_context(viewport={'width': vw, 'height': vh})
    await ctx.add_init_script(INIT_JS)

    async def handle(route):
        await asyncio.sleep(delay / 1000)
        m = re.search(r'/font(\d+)\.woff2$', route.request.url)
        if not m or int(m.group(1)) >= len(fonts):
            await route.abort()
            return
        idx = int(m.group(1))
        await route.fulfill(status=200, body=fonts[idx],
                            headers={'Content-Type': 'font/woff2', 'Access-Control-Allow-Origin': '*'})

    await ctx.route('http://fontdelay.test/**', handle)
    pg = await ctx.new_page()
    try:
        await pg.goto(url)
        await wait_tensor(pg)
        log = await pg.evaluate('() => window.__c62 || []')
        pre = log[0] if log else await pg.evaluate(MEASURE_JS)
        await wait_fonts(pg)
        post = await pg.evaluate(MEASURE_JS)
        return pre, post
    finally:
        await ctx.close()


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('html')
    ap.add_argument('--sizes', default='1366x768,1366x650,1920x1080')
    ap.add_argument('--delay', type=int, default=2500, help='글꼴 응답을 늦추는 시간(밀리초)')
    args = ap.parse_args()

    src = Path(args.html).resolve()
    text = src.read_text(encoding='utf-8')
    fonts = []

    def repl(m):
        fonts.append(base64.b64decode(m.group(1)))
        return f'url(http://fontdelay.test/font{len(fonts) - 1}.woff2)'

    slow_text = FONT_RE.sub(repl, text)
    if not fonts:
        print('HTML 안에서 base64 글꼴(url(data:font/woff2;base64,...))을 찾지 못했습니다.')
        print('실패 1')
        return 1
    tmp = Path(tempfile.mkdtemp(prefix='check62_'))
    slow = tmp / 'slowfont.html'
    slow.write_text(slow_text, encoding='utf-8')
    print(f'글꼴 {len(fonts)}개를 지연 주소로 바꿈, 지연 {args.delay}ms')

    fail = 0
    repro = 0
    sizes = [tuple(map(int, s.split('x'))) for s in args.sizes.split(',') if s]
    try:
        async with async_playwright() as p:
            br = await p.chromium.launch()
            for vw, vh in sizes:
                raw, ref = await normal_run(br, src.as_uri() + '#t=graph', vw, vh)
                pre, post = await slow_run(br, slow.as_uri() + '#t=graph', fonts, args.delay, vw, vh)
                hit = pre['H'] != ref['H']
                bad = post['H'] != ref['H']
                repro += hit
                fail += bad
                note = '' if raw['H'] == ref['H'] else f' (정상 실행의 첫 측정 {raw["H"]})'
                print(f'{vw}x{vh} 기준 H {ref["H"]}(조작 바 {ref["bar"]}px){note}, '
                      f'첫 렌더 H {pre["H"]}(조작 바 {pre["bar"]}px, 글꼴 {pre["fonts"]}), '
                      f'글꼴 도착 뒤 H {post["H"]}(조작 바 {post["bar"]}px), '
                      f'재현 {"예" if hit else "아니오"}, {"실패" if bad else "통과"}')
            await br.close()
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print(f'재현된 해상도 {repro}/{len(sizes)}')
    print(f'실패 {fail}')
    return 1 if fail else 0


if __name__ == '__main__':
    sys.exit(asyncio.run(main()))
```
