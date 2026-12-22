# 작업 지침 (Claude Code용)

보험상품 LENS ON(우체국보험 상품-영업 분석 앱). AI 도구·에이전트 활용 공모전 제출용이다. 공시 문서(상품요약서·사업방법서)에서 급부와 가입조건을 뽑아 Google Sheets(정본)에 쓰고, 그 스냅샷으로 오프라인 단일 HTML 화면을 만든다. 제출물은 발표 덱(`site/deck/`)과 데모인 분석 화면(`site/proto/console4.html`)이다. 1차 심사는 작품설명서 양식(A4 표) PDF 하나로만 하고(2026-11-26 변경), 후보로 뽑히면 덱과 데모로 시연 발표를 한다. 작품설명서는 `proto_src/form/`의 빌더로 만들고, 성명과 소속부서는 `local/submission/identity.json`(git 제외)에서 빌드할 때만 넣는다.

**수치 고정(2026-11-26 사용자 결정, 2026-12-07 범위 변경)**: 덱과 작품설명서의 수치는 2026-11-26 기준으로 고정했다. 덱(`proto_src/deck/`, `site/deck/`)과 작품설명서(`proto_src/form/`)는 저장소에서 다시 만들거나 내용을 고치지 않는다(2026-12-07 사용자 결정: Claude 앱에서 따로 만든다). 두 빌더는 2026-11-26 사실 자료의 고정 사본(`proto_src/facts_frozen_20261126.json`)을 읽으므로 다시 빌드해도 결과가 같다. 고정 사본은 고치지 않는다. 제출용 파일과 체크섬은 `local/submission/standalone/`(`FROZEN.txt`)에 있다.

**발표 사실 자료(2026-12-07 사용자 결정)**: 발표 사실 자료(`presentation_animation/facts.json`)는 발표 영상 클립을 다시 만들기 위해 분석 화면과 같은 8개사(`config.SITE_ORGS = SCREEN_ORGS`), 최신 주간 마감 자료 기준으로 다시 생성했다("팩트만 업데이트"). 영상 클립은 Antigravity가 이 파일로 다시 만든다(지시서는 Claude 채팅 앱에서 나온 것이라 저장소에 없을 수 있다). 화면 자료를 새 주간 마감 자료로 갱신할 때 사실 자료도 함께 다시 생성할지는 그때 사용자에게 확인한다(영상이 읽은 시점의 값과 달라지기 때문이다). 2026-12-10 에 분석 화면의 담보 범위를 넓힐 때 사용자가 사실 자료는 그대로 두기로 했다: 사실 자료는 넓히기 전 화면 자료로 2026-12-07 에 생성한 값으로 고정한다. `scripts/export_presentation_facts.py`의 `HELD`에 값이 있는 동안 `--check`는 비교하지 않고 0으로 끝나고, 기본 경로에는 `--force` 없이 쓰지 않는다. 영상 클립을 다시 만들 때 `HELD`를 `None`으로 바꾸고 다시 생성한다.

**제출 뒤(2026-12-01 사용자 결정)**: 미뤄 둔 데이터 적재와 정제를 다시 한다. 덱과 작품설명서의 수치는 2026-11-26 기준 그대로 두고, 분석 화면을 새 자료로 갱신한다("덱은 놔두고 화면은 갱신"). 발표 사실 자료는 2026-12-07에 다시 생성했다(위 "발표 사실 자료"). 가격 비교는 가입금액 1,000만 원 기준 보장금액 비교로 하고 보험료 비교는 화면에 넣지 않는다(2026-12-02 실무자 의견, 아래 "구조에서 꼭 알 것"). 분석 화면은 2026-12-02부터 8개사(우체국, 한화생명, 삼성화재, 메리츠화재, 삼성생명, KB라이프생명, 교보생명, 현대해상)를 싣는다(`config.SCREEN_ORGS`. 발표 사실 자료가 세는 `SITE_ORGS`도 2026-12-07부터 같은 8개사다). 분석 화면의 담보 범위는 2026-12-10부터 표준담보 사전 전체다(`config.SCREEN_GROUPS` 대분류 14개, `config.SCREEN_TYPES` 급부유형 10개. 화면 자료에는 화면에 올린 회사의 급부가 매핑된 담보만 포함해 표준담보 375개, 대분류 11개, 급부유형 10개다(2026-12-22 18:18 주간 마감 자료. 2026-12-15 사전 보완으로 사전에 담보 17개를, 2026-12-22 에 메리츠화재 개정 문서의 새 급부를 매핑하며 담보 2개를 더해 사전은 435행이다. 2026-12-15 11:36 자료부터 2026-12-22 16:06 자료까지는 373개, 2026-12-11 담당자 결정 6건 반영 뒤부터 2026-12-14 18:15 자료까지는 356개, 그 전에는 355개). 넓히기 전에는 190개, 5개, 5개). 우체국 상해와 재해 상품은 담보 매핑을 확정한 뒤 따로 올리기로 했고(2026-12-10 사용자 결정), 2026-12-14 에 비교할 타사 상해 상품 셋(메리츠화재 상해안심보험2610, 현대해상 마음플러스상해종합보험 1종 정밀비교와 2종, 3종 인수기준비교, 교보생명 교보일잘러케어보험)을 적재하고 자료 쪽 준비를 마쳤다. 2026-12-22 에 상해보험 기준 종형을 골랐을 때 화면을 보종에 맞게 표시하는 수정(Antigravity 지시서 66번, PR 37)을 머지하고 `config.SCREEN_INJURY_BASES` 를 켜서 기준 종형이 10개에서 14개가 됐다(건강보험 10개와 상해보험 4개). 같은 날 우체국 New건강클리닉보험 2509 네 종형(1종(20년갱신형)과 2종(비갱신형)의 실속형, 일반형. 모두 일반심사)을 적재해 기준 종형으로 올렸고, 메리츠화재 두 상품(알파Plus보장보험2610, 통합간편건강보험(세만기형)2610)을 2026-12-14 에 교체된 공시 문서로 갱신했다. 이어 New건강클리닉보험 네 종형의 주계약 가입한도 12셀을 채우고(2026-12-22 16:06 주간 마감 자료) 메리츠화재 새 급부의 매핑 검수 대기 28행을 담당자 결정으로 확정한 자료(2026-12-22 18:18 주간 마감 자료)로 만든 화면의 기준 종형은 18개다(건강보험 14개와 상해보험 4개. 처음 여는 기준 종형은 그대로 간편한건강보험 2606 2종(간편가입325)). 스위치를 끄면 건강보험 14개다. 끈 상태에서도 비교 상대 선정의 보종 인식(`compare.peers`)은 늘 적용된다.

처음 이어받을 때는 `docs/handoff.md`를 먼저 읽는다. 설계는 `docs/planning.md`, 지금까지 한 일과 결정 이유는 `docs/progress.md`에 있다.

## 사용자와 일하는 방식

- 답변과 문서는 항상 한국어. 번역투("~됨" 식 압축, 직역 용어)를 쓰지 않고 실무에서 쓰는 말로 쓴다.
- 묻지 말고 끝까지 진행하고, 사용자가 직접 해야 할 일만 따로 알린다.
- 조사한 수치·사실에는 출처를 단다.
- 묻지 않은 문서·스키마를 임의로 고치지 않는다. 스키마(`src/postlife/schema.py`, `docs/planning.md`) 변경은 사용자 승인 후에만 한다.
- 담당자 탭(`hum_담보매핑`, `hum_표준담보사전`, `hum_기준값`, `hum_표준질병군`)의 값은 사용자가 정한다. 자동 확정 기준을 바꾸거나 사전에 줄을 더하는 일은 사용자 말이 있어야 한다.
- 하지 않은 일을 한 것처럼 말하지 않는다. 뒤에서 돌리겠다고 했으면 실제로 돌린다.
- 위임할 수 있는 일은 제미나이에 적극적으로 위임한다(교차 확인을 겸한다). 서브에이전트는 꼭 필요할 때만 쓴다. 최종 관리자는 Claude다: 위임 결과는 원문과 대조하고, 서브에이전트 결과는 시험·재현으로 확인한 뒤에만 커밋한다. 자세한 기준은 아래 "제미나이와 서브에이전트 운용".

## 용어 (2026-11-24 사용자 지시)

대화, 문서, 지시문, 화면 문구, 발표 자료에는 보험 실무 용어와 IT 현장 용어를 쓴다. 직역체와 세션 중에 지어낸 우리말 조어를 쓰지 않는다. 사용자가 "갈래", "누를 차례" 같은 말을 짚어 "이상한 용어를 너무 많이 쓴다"고 했고, 화면의 용어도 모두 실무 용어로 바꾸기로 했다.

- 보험 용어는 공시 문서, 약관, 감독 규정, 영업 현장에서 쓰는 말을 따른다. 예: 인수기준, 간편심사, 일반심사, 계약 전 알릴 의무(고지사항), 면책기간, 감액기간, 보장개시일, 가입한도, 가입연령, 담보, 특약, 주계약, 갱신형, 당사, 타사, 우위, 열위.
- IT 용어는 통용되는 말을 그대로 쓴다. 예: 브랜치, 머지, 커밋, 푸시, 빌드, 테스트, 리뷰, 배포, 스냅샷, 필터, 버튼, 탭, 패널, 호버, 클릭, 선택, 애니메이션, 트랜지션, 레이아웃, 해상도, 오버플로.
- 화면 용어의 확정안은 `docs/proposals/용어_대조표.md`를 따른다. 표에 없는 말이 필요하면 지어내지 말고 실무 용어를 찾아 쓰고, 확신이 없으면 사용자에게 묻는다.
- 실무자와 심사위원이 읽는 글(화면 문구, 사용검증 안내문, 제출 설명 문서, 발표 자료)부터 고친다. 내부 기록은 새로 쓰는 것부터 지킨다.

내부에서 쓰던 말과 바꿔 쓸 말

| 쓰지 않는 말 | 쓸 말 |
| --- | --- |
| 갈래, 꼴 | 유형, 구분, 형식, 구조 |
| 누를 차례, 걸음 | 조작 순서, 시연 순서, 단계 |
| 가리킴, 누름, 고름 | 호버, 클릭, 선택 |
| 문지르기, 조준 표식 | 드래그 탐색, 포커스 표시 |
| 기둥, 고리, 전체 띠, 확대 구역, 읽기 영역 | 막대, 링 차트, 요약 바, 상세 영역, 상세 패널 |
| 거르개, 단추, 창 크기, 넘침 | 필터, 버튼, 해상도, 오버플로 |
| 움직임, 이어짐 | 애니메이션, 화면 전환의 연속성 |
| 자리 표시, 뼈대, 틀 | 플레이스홀더, 레이아웃, 프레임 |
| 관문, 관문전용 | 인수기준, 인수기준만 수집 |
| 열림, 닫힘 | 가입 가능, 가입 제한 |
| 우리, 상대, 나음, 못함 | 당사(우체국), 타사, 우위, 열위 |
| 고지 유형 | 간편심사 유형(3.N.5), 고지사항 |
| 판독, 두 판독, 견줌 | 추출, 이중 추출, 교차 검증 |
| 조각, 묶음, 값 파일, 읽을 종 | 추출 단위, 배치, 검증 결과 파일, 추출 대상 종형 |
| 사본, 정본 | 스냅샷, 마스터 데이터(구글 시트 원본). 실무자와 심사위원이 읽는 글(덱, README, 제출 설명 문서, 화면)에서는 스냅샷 대신 "주간 마감 자료"라고 쓰고 첫 등장에 "매주 일요일에 그 시점의 자료를 통째로 보관한 것"이라고 푼다(2026-11-25 사용자 결정. 실무자가 스냅샷이라는 말이 이해되지 않는다고 했다). 개발자용 문서와 코드에서는 스냅샷을 그대로 쓴다 |
| 가지, 합치다, 올리다 | 브랜치, 머지, 푸시 |
| 시험, 돌리다, 띄우다 | 테스트, 실행 |
| 생성물, 다시 만들다 | 빌드 산출물, 재빌드 |
| 되돌림, 틀린 값 | 회귀(리그레션), 오류 |
| 검토 대기 | 검수 대기 |
| 줄, 칸, 쌍 | 행(건), 항목(셀), 비교 건 |
| 재다, 잰 값, 재지 않았다 | 측정하다, 측정값, 측정하지 않았다 |
| 말이 다르다(용어의 뜻) | 용어가 다르다 |
| 견주다 | 비교하다, 대조하다 |
| 싣다, 실리다(기록이나 표시의 뜻) | 기록하다, 포함하다, 표시하다 |
| 얹다, 박다, 걷어내다, 먹히다 | 추가하다, 고정하다, 제거하다, 적용되다 |
| 판(버전의 뜻), 판올림 | 버전, 버전 업 |
| 창(기간의 뜻), 몫, 갈무리 | 기간, 담당, 캡처 또는 정리 |
| 채점 | 확률 산정. 정답셋과 비교하는 일은 정답 대조 |
| 판정 모델, 판정 전용 모델 | 확률 산정 모델 |
| 판정(화면의 우위, 열위) | 비교 결과 |
| 판정(자료를 확정과 검수 대기로 나누는 일) | 검증 |
| 인수 판정 | 인수 심사 결과 |
| 응대 화법 | 비교 요약지(2026-11-27 사용자 확정, `docs/proposals/용어_대조표.md`에 기록) |

Antigravity 최종 작업 기준 (2026-11-30 사용자 지시)

사용자가 PC의 Antigravity로 `main`에 직접 푸시한 화면, 덱, 문구는 의도된 것이다. 이전 기준으로 되돌리지 않고, 나머지(영상, 문서, 캡처)를 그 버전에 맞춘다. 검수에서 표현이 어색해 보여도 고치지 않고 사용자에게 알리기만 한다. 화면이 잘리거나 동작하지 않는 결함은 사용자에게 알리고 지시를 받아 고친다.

- 덱과 영상은 "의사결정 모델", "지식그래프", "기준 데이터(구글 시트)", "고의 오류"를 쓴다(2026-11-27 Antigravity 개편).
- 버전은 원격 main이 기준이다(2026-12-02 사용자 지시). 작업을 시작하거나 푸시하기 전에 원격을 받아 그 위에 올리고, 원격에 먼저 올라온 Antigravity 커밋을 로컬 상태로 되돌리지 않는다.
- 실무 활용 가이드(`docs/실무활용_가이드.md`, `site/guide/index.html`)는 Antigravity가 만들었지만, 자료와 화면이 바뀌면 Claude가 내용을 맞춰 계속 갱신한다(2026-12-02 사용자 지시: "가이드는 지금 우리 작업과 맞춰서 계속 업데이트").
- 화면, 작품설명서, 공개 문서는 "확률 산정 모델", "관계 그래프", "모의 테스트"를 그대로 쓴다.

문장 표현 (2026-11-25 사용자 지시)

AI가 쓴 티가 나는 표현을 실무 보고서와 업무 화면에서 쓰는 표현으로 바꾼다. 사용자가 "재다"를 "측정하다"로 바꾸라고 하며, 다른 프로젝트 지침의 교체표를 이 프로젝트의 덱, 화면, 문서에도 적용하라고 했다. 위 표의 아래쪽 일곱 행이 그 표에서 가져온 것이다.

- 물리 동작을 나타내는 동사를 추상적인 관계에 옮겨 쓰지 않는다(닿는다, 열린다, 붙는다, 밟는다, 민다, 가른다 등). 기준을 세우다, 시간이 걸리다, 표본을 뽑다, 규칙에 걸리다, 건을 넘기다 같은 업계 관용은 쓴다.
- 의인화하지 않고 동작을 사실대로 적는다("모델이 스스로 판단한다"가 아니라 "모델이 확률을 산출한다").
- 사전에는 있으나 실무 문서에서 쓰지 않는 우리말과 세션 중에 만든 말은 실무 용어로 바꾼다.

## 절대 하지 말 것

- 이 저장소는 공개 저장소다. API 키, 서비스 계정 키, OAuth 비밀값, 스프레드시트 ID, 사용자 실명을 파일·커밋·문서 어디에도 쓰지 않는다. 키는 환경변수(`GEMINI_API_KEY`, `GOOGLE_SERVICE_ACCOUNT_JSON`, `SPREADSHEET_ID`)로만 넘긴다.
- 공시 문서 원본(PDF)과 원문 글자 파일을 커밋하지 않는다. 프로젝트 폴더의 `local/`(gitignore 대상)에 두고, `git add -f`로 올리지 않는다. 시험 자료에도 원문을 옮기지 않는다.
- 이미 시트에 있는 ID(종형ID·특약ID·특약계보키·급부ID·조건행ID·제약ID)를 바꾸는 수정을 하지 않는다. `hum_담보매핑`이 급부ID로 이어져 있다. `src/postlife/ids.py`를 고치면 `data/snapshot/` 전 행에서 전후 ID가 같은지 확인한다.
- 시험 출력을 `| head`·`| tail`로 가린 채 커밋하지 않는다. 통과 수를 눈으로 확인하고 커밋한다.

## 제미나이와 서브에이전트 운용

아끼는 대상은 메인 세션이 쓰는 최상위 모델(Fable)의 사용량이다. 주간 한도 전체는 넉넉하지만 최상위 모델 한도가 빠듯하다. 그래서 메인 세션은 지휘와 검수에 쓰고, 넘길지 망설여지는 일은 제미나이에, 리포에서 실행이 필요한 구현과 점검은 모델을 낮춰 지정한 서브에이전트에 넘긴다. 메인 세션이 큰 파일을 직접 읽거나 긴 글을 직접 쓰는 일을 줄인다.

역할 나눔

| 누가 | 맡는 일 |
| --- | --- |
| Claude (메인 세션) | 작업 순서와 범위 결정, 구현, 시험과 재현으로 하는 최종 검수, 커밋 |
| 제미나이 (구독 패널, `gemini-sub` 스킬) | 웹 검색으로 하는 자료 조사와 수집, 의견 제시(설계안과 구성안, 코드 검토), 단순 작업(문서 대조, 정답셋 만들기, 표 구조화, 글 초안) |
| 서브에이전트 (모델 명시) | 제미나이가 할 수 없는 일: 리포를 고치는 구현과 수정, 시험과 스크립트 실행, 화면 점검 |
| Antigravity (사용자 PC의 Gemini 에이전트) | 화면의 구현과 개선, 브라우저로 하는 화면 점검. 가지와 PR로 넘긴다 |

제미나이에 넘길 때

- 패널의 제미나이는 git 제외 파일(`local/`)을 읽지 못하고, 스크립트 실행, 파일 내려받기, 리포 수정을 못 한다. 원문이 필요하면 필요한 쪽만 질문 파일에 스크립트로 붙인다. 질문 파일은 리포 밖 임시 폴더에 쓴다.
- 답이 짧고 기계로 뽑아 쓸 수 있는 꼴이 되게 질문을 짠다: 번호를 붙여 "빠짐없이, 순서대로, 표 하나만", 자료에 없으면 "확인 필요". 한 번에 한 주제만 넘긴다(`docs/handoff.md` 6절의 요령).
- 답은 그대로 믿지 않는다. 근거 문구와 숫자가 원문의 그 쪽에 있는지 기계로 대조하고, 코드 지적은 재현되는 것만 고친다.
- 최종 검수자는 Claude다. 제미나이의 지적과 제안은 Claude가 직접 확인해(실행해 재현, 해당 코드나 원문을 직접 읽음, 공식 출처를 직접 조회) 동의한 것만 반영한다. 확인하지 못한 것은 반영하지 않고 "미확인"으로 남기고, 동의하지 않는 것은 이유를 적고 기각한다. 보고에는 건별로 동의한 근거를 적는다.
- 질문마다 사용자가 패널에 직접 입력해야 답이 온다. 다음 질문 파일을 미리 만들어 두어 기다리는 시간을 줄인다.

Antigravity와 일할 때 (2026-11-23 결정)

- 화면의 구현과 개선은 Antigravity가 하고, Claude는 자료와 계산과 문장, 화면이 읽는 자료의 규약, PR 검수와 병합을 맡는다. 숫자, 판정, 문장은 Claude 쪽 계산에서 나오고 화면은 자료 파일에서 읽기만 한다.
- Claude는 원격 서버에, Antigravity는 사용자의 PC에 있다. 둘 사이의 길은 GitHub 저장소뿐이다. Antigravity는 `local/`을 볼 수 없으므로 화면 일에 필요한 원본은 저장소 안(`proto_src/`)에 둔다.
- 일감은 `docs/gemini_requests/`에 번호를 붙인 지시문으로 쓴다(끝내는 기준, 고칠 수 있는 파일, 고치면 안 되는 파일). 사용자가 붙여 넣어야 시작되므로 하나씩 맡길 수 있게 나눈다.
- Antigravity는 `main`에 올리지 않고 `antigravity/<주제>` 가지를 푸시해 PR을 연다. 기록은 `docs/antigravity_log.md`에 쓴다.
- PR은 재현으로 검수한다: 합친 파일이 원본에서 그대로 나오는가, 자료 파일을 손으로 고치지 않았는가, 주장한 수정이 실제로 됐는가, 되돌린 것이 없는가, 화면에 새로 들어온 글의 숫자와 주장이 자료와 맞는가.

서브에이전트를 띄울 때

- 모델과 추론 강도(effort)를 항상 함께 명시한다(Agent 도구, Workflow의 agent() 모두). 모델을 지정하지 않으면 메인 모델을 물려받아 가장 비싸게 실행되고, 추론 강도를 지정하지 않으면 세션의 강도를 물려받아 단순한 점검도 높은 강도로 실행된다.

| 역할 | 모델 | 추론 강도 | 맡는 일 |
| --- | --- | --- | --- |
| 수행 | opus | high | 코드 구현과 수정, 설계 문서와 요청서 초안, 깊이 읽어야 하는 코드 분석, 원문을 대조하는 판정 |
| 점검 | sonnet | medium | 규격과 정합성 검증, 지적에 대한 반박 검증, 원문 대조가 필요한 검증, 화면 측정, 자료 조사, 실행과 테스트 확인 |
| 기계 점검 | haiku | low | 결과를 기계로 검증할 수 있는 일(건수 재집계, 문자열 잔존 검사, 파일 존재와 바이트 비교, 수치 일치, 목록 만들기) |

- 모델은 버전을 적지 않고 별칭(`opus`, `sonnet`, `haiku`)으로 지정해 항상 그 계열의 최신 모델을 쓴다(2026-12-22 사용자 지시). 별칭이 어느 버전으로 실행되는지는 Claude Code 버전이 정하므로(Claude Code 문서의 모델 설정 버전 이력), 새 모델이 나오면 Claude Code(편집기 확장과 CLI)를 그 모델을 지원하는 버전으로 올린다. 세션에서 처음 서브에이전트를 띄운 뒤 실행 기록의 모델 ID를 확인하고, 최신 모델이 아니면 사용자에게 Claude Code 버전 업을 알린다. 2026-12-22 기준 최신은 Opus 5.6(`claude-opus-5-6`), Sonnet 5.6(`claude-sonnet-5-6`), Haiku 5.5(`claude-haiku-5-5`)이고, 별칭이 이 모델로 실행되려면 Claude Code 2.1.354 이상이어야 한다.
- 이중 추출처럼 서로 다른 두 모델이 따로 읽어야 하는 일은 sonnet과 opus를 medium으로 실행한다.
- 기계 점검에 해당하는 단계를 sonnet에 맡기지 않는다. 워크플로를 쓸 때 단계마다 위 표의 어느 역할인지 먼저 정하고 모델과 강도를 적는다. 2026-11-24 점검에서 하루 274개 에이전트 가운데 haiku가 0개였고, 워크플로 22개 가운데 17개가 추론 강도를 지정하지 않았다.
- 값이 정해진 기계적 수정은 에이전트 없이 직접 한다. 작은 점검 여럿은 호출 하나로 모은다(호출 하나의 바닥 비용이 크다).
- 메인 세션은 결정, 최종 검수, 사용자와의 대화에 쓴다. 긴 문서(Antigravity 요청서, 검토 문서, 진행 기록)는 메인 세션이 직접 쓰지 않고 초안을 opus에 맡긴 뒤 검수한다. 큰 결과물(워크플로 결과, 긴 로그, 스크린샷 여러 장)은 통째로 읽지 않고 요약 스크립트로 필요한 부분만 읽거나 점검 에이전트에게 확인을 맡긴다. 사용자가 기다리고 있어 급할 때도 초안 위임을 건너뛰지 않는다.
- 점검은 확실한 결함만 보고하게 한다. 코드 결함은 실행 근거(실패하는 시험, 재현 명령과 출력)가 붙은 것만 받는다.
- 수정과 재시도는 새 에이전트에 맡기고, 원래 지시와 추가 지시와 직전 보고를 함께 적는다. 같은 파일을 두 에이전트가 동시에 고치지 않게 범위를 나눈다.
- 에이전트의 완료 보고를 그대로 옮기지 않는다. diff와 산출 파일을 직접 열어 확인하고, 커밋 전 전체 시험은 메인 세션이 돌린다.
- 같은 지시문으로 다섯 이상 띄울 때는 한 건을 먼저 끝까지 돌려 본다. 중단 뒤에는 디스크의 산출물을 다시 판정해 끝난 것은 건너뛴다.

## 자주 쓰는 명령

```bash
# 시스템 파이썬에 pip이 없는 PC에서는: uv venv --python 3.12 .venv && uv pip install --python .venv/bin/python -r requirements.txt pdfplumber playwright
python3 -m pytest -q                         # 전체 시험
python3 scripts/fetch_disclosure.py --org samsungfire --out <폴더>   # 삼성화재 문서와 급부 표 조각 받기 (--list-only는 목록만)
# 주간 마감 자료가 바뀌면 아래 넷과 build_site.py 를 이 순서로 실행한다(분석 화면이 관계 그래프 자료를 내장하므로 graph.json 을 console4/build.py 보다 먼저 만든다)
python3 scripts/export_app_data.py           # data/snapshot → proto_src/console4 의 화면 자료
python3 proto_src/graph/build_data.py        # data/snapshot → proto_src/graph/graph.json (관계 그래프 자료)
python3 proto_src/console4/build.py          # proto_src/console4 → site/proto/console4.html (분석 화면)
python3 proto_src/graph/build.py             # proto_src/graph → site/proto/graph2.html (관계 그래프 화면)
# 상해보험 기준 종형은 기본으로 켜져 있다. 건강보험 기준 종형만 있는 화면은 export_app_data.py 와 graph/build_data.py 에 --injury-bases off 를 주어 저장소 밖(out/ 등)에만 만든다. 커밋되는 자리에는 쓰지 않고 멈춘다. 명령은 proto_src/console4/API.md 의 "상해보험 기준 종형과 보종"
python3 proto_src/console4/shoot.py <사진 폴더>   # 분석 화면 여러 해상도 점검 (playwright)
python3 scripts/export_presentation_facts.py # 발표 사실 자료 presentation_animation/facts.json (8개사, 2026-12-07 주간 마감 자료와 넓히기 전 화면 범위 기준으로 고정 중. --check 는 쓰지 않고 비교만 하는데 고정 중에는 비교하지 않고 0으로 끝난다. 다시 쓰려면 --force)
python3 proto_src/deck/build.py --out site/deck/index.html --used proto_src/deck/facts_used.json --strict   # 발표 덱 (2026-11-26 사실 자료의 고정 사본 proto_src/facts_frozen_20261126.json 을 읽는다)
python3 proto_src/deck/tools/standalone.py --check   # 영상까지 넣은 단일 파일 덱과 분석 화면 복사 → local/submission/standalone/ (커밋하지 않음)
python3 proto_src/form/shoot.py              # 작품설명서에 넣는 화면 캡처 다시 찍기
python3 proto_src/form/build.py --strict --identity local/submission/identity.json --out local/submission/작품설명서.pdf --html local/submission/작품설명서.html --preview local/submission/preview   # 작품설명서 PDF (결과는 local/ 에만)
python3 proto_src/form/build.py --strict --content proto_src/form/content_v2.json --identity local/submission/identity.json --out local/submission/작품설명서_v2.pdf --html local/submission/작품설명서_v2.html --preview local/submission/preview_v2   # 작품설명서 버전 2(4쪽, 평가기준 표시 없음)
python3 proto_src/form/export_docx.py --identity local/submission/identity.json --out local/submission/작품설명서.docx   # 편집용 Word 파일(python-docx 필요: uv pip install --python .venv/bin/python python-docx. 결과는 local/ 에만. 버전 2는 --content proto_src/form/content_v2.json --out local/submission/작품설명서_v2.docx)
python3 scripts/build_site.py                # data/snapshot → site/v1/index.html (초기 버전 판단 화면)
python3 scripts/dev/check_site_browser.py site/v1/index.html <사진 폴더>   # 초기 버전 380px, 1280px 화면 점검 (playwright)
python3 scripts/score_goldset.py --result <상품명에 든 글자>=<결과 JSON> [--gold data/goldset/hanwha_goldset.jsonl] [--numbers 101-114] [--area 가입조건]   # 정답 대조 (--result는 필수, 기본은 우체국 정답셋의 보장금액 영역)
python3 scripts/compare_table_rules.py <표 조각.json> --against data/crosscheck/<파일>.jsonl   # 삼성화재 규칙 추출 대조

# 배치는 GitHub Actions에서 돈다 (시트 쓰기 포함)
gh api -X POST repos/bluethestyle/korea_post_life/actions/workflows/extract.yml/dispatches \
  -f ref=main -f 'inputs[org]=hanwha'                     # 급부+가입조건
gh api -X POST .../workflows/extract.yml/dispatches -f ref=main -f 'inputs[org]=epost' -f 'inputs[parts]=급부'
gh api -X POST .../workflows/map.yml/dispatches -f ref=main -F 'inputs[prune]=true'
# 초기 적재 회사(meritz, samsunglife, kblife, kyobo, hyundai)는 행 패키지(data/backfill_rows/)를 커밋한 뒤 rows_in 으로 적재한다. 먼저 dry_run=true 로 본다
# 행 패키지 적재(epost 의 이중 추출 상품 포함)는 그 패키지에 든 종형의 종형, 특약, 급부 행을 다시 쓰므로, 적재한 뒤 셀 수정 두 파일(data/decisions/cell_fixes_20261214_pay.jsonl, cell_fixes_20261214_role.jsonl)을 아래 apply-cell-fixes.yml 로 다시 실행한다(이미 새 값인 셀은 건너뛴다)
gh api -X POST .../workflows/extract.yml/dispatches -f ref=main -f 'inputs[org]=kyobo' -F 'inputs[rows_in]=true' -F 'inputs[dry_run]=true'
# 두 모델의 매핑 의견 반영(dry_run 기본 true). hold_low_confidence 는 의견이 같아도 확신이 낮으면 대기로 둔다
gh api -X POST .../workflows/apply-opinion.yml/dispatches -f ref=main -f 'inputs[opinion]=data/crosscheck/<회사>_mapping_opinion_2reader.jsonl' -f 'inputs[products]=<기관코드>' -f 'inputs[readers]=opus sonnet' -F 'inputs[dry_run]=true' -F 'inputs[hold_low_confidence]=true'
# 담당자가 정한 매핑 값(승인, 수정, 대상외 확정) 반영. 결정 파일은 data/decisions/ 에 커밋해 둔다(형식과 규칙은 그 폴더의 README). 대기 행의 세 셀만 쓰고 작업 로그는 쓰지 않는다. 먼저 dry_run=true 로 대상 행과 주소 대조 결과를 본다
gh workflow run apply-decisions.yml --ref main -f decisions=data/decisions/<파일>.jsonl -f dry_run=true
# 시스템 탭(sys_급부, sys_특약, sys_상품종형)과 표준담보 사전(비교기준단위만원만. 사용자가 정한 값)에 이미 있는 행의 일부 셀 수정(허용된 열만. 결정 파일 cell_fixes_<날짜>.jsonl 의 기존값과 시트 값이 같을 때만 쓴다). 형식과 규칙은 data/decisions/README.md. 먼저 dry_run=true
gh workflow run apply-cell-fixes.yml --ref main -f decisions=data/decisions/<파일>.jsonl -f dry_run=true
gh workflow run weekly-close.yml --ref main    # 적재 뒤 주간 마감 자료(data/snapshot)를 수동으로 갱신(봇이 main 에 커밋하므로 끝나면 git pull)
gh run list --limit 5 ; gh run view <id> --log ; gh run download <id> -n <artifact> -D <폴더>
```

## 구조에서 꼭 알 것

- 모델은 글자만 옮기고, 숫자는 코드가 읽는다. 원문 대조(코드) → 확률 산정 모델 → 확정(0.75 이상)/검토/재추출(0.40 미만). 재추출은 보조 모델, 그다음 상위 모델. 그래도 안 되면 제외(시트에 쓰지 않음).
- Gemini 무료 한도: 추출 `gemini-3.5-flash-lite` 하루 500회, 상위 `gemini-3.8-flash` 하루 20회, 확률 산정 `gemini-decision-1`. 하루 한도는 **한국 시간 17시**에 풀린다. 배치를 돌리기 전에 로컬 시험 호출로 상위 모델 한도를 쓰지 않는다.
- 시트 쓰기는 RAW, 머리글이 스키마와 글자 그대로 같아야 한다. 열을 더할 때는 `scripts/add_column.py`.
- 회사별 문서 꼴이 다르다. 우체국·한화는 모델 추출(`extract/benefits.py`, `pipeline.py`), 삼성화재는 PDF 표를 읽어(`extract/tables.py`) 문구 규칙으로 뽑는다(`extract/table_rules.py`). 회사별 주의점은 `docs/handoff.md`.
- 초기 적재 회사는 로컬 문서로 만든 행 패키지로 적재한다(Actions 러너에서 공시실 접속이 막히거나 목록이 바뀌어도 되게). 패키지를 만들 때 `load_reader_product.py --rows-out`, 적재 전에 원문 표본 대조와 Actions 모의 실행을 하고, 적재 뒤에는 주간 마감 자료를 갱신해 기존 행이 없어지거나 바뀌지 않았는지 본다. 메리츠화재는 2026-12-02 에 공시 목록에서 대상 상품(2610)의 서류 경로가 사라져 Actions 문서 수집이 실패했으나, 2026-12-22 에 확인했을 때 서류 경로가 다시 올라와 있었고 같은 날 2026-12-01 판매 문서로 개정을 반영했다(Actions 문서 수집이 지금 성공하는지는 확인하지 않았다).
- 분석 화면의 비교 결과(우위, 열위)는 면책기간, 감액, 지급 형태로만 산출하고 지급액은 반영하지 않는다. 가입금액의 뜻이 회사마다 달라(우체국은 특약 가입금액에 급부별 비율이 붙고, 손해보험은 가입금액이 곧 지급액) 가입금액 단위만 맞춘 환산 지급액은 상품 구조 차이를 보여 줄 뿐이다. 가격 비교는 가입금액 1,000만 원 기준 보장금액 비교가 주된 방식이다(2026-12-02 실무자 의견: 진단비와 수술비는 보험가입금액 1,000만 원 기준, 입원일당은 1일당 금액. `src/postlife/site/amount_basis.py`, 화면 자료 `가입금액기준보장`). 지급액을 맞춘 뒤 필요한 가입금액과 조건을 비교하는 같은 보장금액 기준 비교(`same_benefit.py`)는 보조 정보다. 보험료 비교는 화면에 넣지 않는다(`config.SCREEN_PREMIUM` 거짓). 보험료 적재분과 적재 경로(`scripts/load_premiums.py`, `premium.yml`)는 보관만 한다.
- 화면은 오프라인 단독 HTML이고 GitHub Pages(`https://bluethestyle.github.io/korea_post_life/`)에 배포한다. 시연하는 분석 화면은 `site/proto/console4.html`(원본 `proto_src/console4/`, 화면 구현은 Antigravity), 발표 덱은 `site/deck/index.html`(원본 `proto_src/deck/`, 영상은 `site/deck/media/`), 관계 그래프 화면은 `site/proto/graph2.html`(원본 `proto_src/graph/`)이다. 루트 `site/index.html`은 이 화면들로 가는 안내 화면(손으로 쓴 파일)이고, 처음 만든 판단 화면은 초기 버전으로 `site/v1/index.html`에 있다. 외부 요청이 없어야 하고, 잘리거나 겹치는 글자가 없어야 한다. 고친 뒤에는 브라우저 점검을 돌린다.
- 분석 화면은 폭 1280px 이상에서 화면 높이(`100dvh`)에 맞춘 고정 레이아웃이라 페이지 스크롤이 없고 패널 안에서 스크롤한다. 높이가 낮거나(폭 1280~1599px는 720px 미만, 1600px 이상은 760px 미만) 터치 기기이면 전체 높이의 하한만 확보하고 페이지를 스크롤한다(2026-11-30, 태블릿에서 아래가 잘리고 스크롤이 없던 결함 수정). 화면을 고친 뒤에는 표준 해상도뿐 아니라 낮은 높이(1280x600, 1366x650)와 터치 기기 조건에서도 잘린 패널이 없는지 본다(`tests/test_console4_build.py`의 화면 높이 테스트).

## 커밋

한국어로, 무엇을 왜 바꿨는지 적는다. 생성물(`data/snapshot/*`, `site/v1/index.html`, `site/proto/console4.html`, `site/proto/graph2.html`, `site/deck/index.html`)이 충돌하면 손으로 합치지 말고 다시 만든다.
