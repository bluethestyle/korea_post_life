"""대표 급부를 고르는 순서와 종별 수술비의 최고 종 금액, 금액 비교에서 빼는 담보.

한 종형의 한 표준담보에 급부가 여럿이면 그 가운데 하나를 대표로 골라 비교한다(compare.pick_rep). 순서는 표준담보 사전 확장안
6차 12.2절(2026-12-02 사용자 결정. local/backfill/dictionary_1202/확장안_v6.md, 참조 구현 tools_v6/rep_v6.py)이다. 2026-12-03 에
5차 보완(아래 "5차 보완" 절, 규칙 A1~A9 와 담보별 대표규칙 B)을 더했다.

순서
1. 지급 조건의 한정이 없는 행을 먼저. 한정이 적은 행 먼저, 정도 기준은 낮은 행 먼저(아래 "한정"). 병원 등급 한정 행끼리는
   덜 좁은 행 먼저: 상급종합병원(권역, 국립암센터, 암중점치료기관) 한정 행은 종합병원 한정 행이 같은 (종형, 담보)에 있으면 그 행 뒤로 간다
   (2026-12-02 3차 보완, 삼성화재 뇌혈관질환 주요치료비. 3차 보완은 병원 등급만 다른 행, 곧 급부명에서 병원 표기를 뗀 이름이 같은 행이
   있을 때만 보냈으나 5차 보완 A8 에서 이름 대조를 뺐다). 그다음 수술 담보에서는 치료비 특약의 행을 뒤로(5차 보완 A2)
2. 금액이 원인별로 다르면(질병 행의 가장 큰 금액과 재해 행의 가장 큰 금액이 다르면) 질병 행을 먼저. 금액은 환산 금액이고, 질병 행과
   재해 행 모두에 환산 금액이 없으면(가입 한도 자료가 없는 회사) 지급률(기준지급금액 ÷ 기준가입금액), 그것도 없으면 기준지급금액으로
   본다(3차 보완). 질병과 재해를 함께 적은 이름은 원인을 가리지 않는다(cause). 담보별 대표규칙이 질병우선이면 금액이 같아도 질병 행을 먼저,
   재해우선이면(창상봉합술 치료비, 2026-12-02 4차 보완) 금액과 관계없이 재해 행을 먼저
3. 주급부를 먼저. 그 앞에서 기준지급금액이 없는 행(차등지급 따위)을 있는 행 뒤로 보낸다(주급부여도. 5차 보완 A9)
4. 수술 담보의 종별 묶음(아래 "종별 수술")에서는 최고 종 행을 먼저. 묶음 안의 낮은 종 행은 금액이 같거나 몰라도 뒤로 간다
   (참조 구현은 금액이 없을 때만 종 숫자를 봤으나, 금액이 같은 종별 행에서도 최고 종 행을 고르게 고쳤다. 6차 검토 낮음-4).
   다른 묶음이나 정액 행과는 5의 금액으로 견준다(종 숫자로 정액 행보다 앞세우지 않는다)
5. 조건이 같으면 금액(가입 한도로 환산한 지급액)이 큰 행. 종별 배율이 지급횟수제한에 적힌 행은 최고 종 배율을 곱한 금액으로 본다
6. 그래도 같으면 기준지급금액(후보에 비율 급부가 있으면 지급률. 비율 급부와 금액 급부가 섞인 칸은 금액 급부도 기준지급금액 ÷
   기준가입금액 × 100 의 지급률로 환산해 지급률끼리 견주고, 지급률을 구할 수 없는 행은 뒤로. 3차 보완: 참조 구현은 섞인 칸에서 지급률
   숫자 100과 금액 200만 원을 같은 숫자로 견주었다), 면책기간이 큰 행, 감액이 있는 행, 체증형이 아닌 행(급부명이나 특약명에 '체증'이
   있는 행을 뒤로. 담보 이름에 '체증'이 있으면 보지 않음. 4차 보완: 삼성화재 '(체증형,수술시30%)암 수술비'가 '(' 때문에 이름 순서로
   앞서던 것. 한정으로 넣으면 다른 한정 행과 같은 순위가 되어 6차 행선지의 메리츠화재 암 주요치료비가 비급여 한정 행으로 가므로 이름 순서
   바로 앞에 둔다), 제외 표현이 적은 행(5차 보완 A6), 지급 일수 한도가 긴 행(5차 보완 A7), 이름 순서. 5차 보완 A1 부터는 후보가 모두
   금액 급부여도 기준지급금액 대신 지급률로 먼저 비교하고, 지급률이 같으면 기준지급금액이 큰 행이다
휴일과 평일처럼 지급사유가 겹치지 않게 나뉜 행은 '휴일'을 한정으로 보아 평일(기본 조건) 행이 대표가 된다.

한정(원시특약명, 원시급부명, 지급횟수제한을 공백을 뗀 뒤 본다)
- 지급 시작일: 'N일째', 'N일초과', 'N일이상입원', '(N일이상', ', N일이상'(5차 보완 A4), 입원일수 구간 '(N-M일)' (N ≥ 2)
- 병원 등급: 상급종합병원, 종합병원, 권역, 국립암센터, 암중점치료기관. 원시급부명과 지급횟수제한에서 본다. 원시특약명에서는
  질병군과 형태 이름(…중증생활습관병, 중증난치질환, …수술보장형)을 뗀 뒤 수술, 치료, 입원, 통원, 검사 담보에만 적용한다(사망, 진단,
  장해 급부에는 특약명의 병원 표기를 적용하지 않는다). 다만 '상급종합병원수술보장형'처럼 형태 이름 안의 병원 표기는 수술 담보의
  급부에 한정으로 본다(6차 검토 낮음-2)
- 정도: '중증' 2점, '중등도', '중등증' 1점. 백분율 기준('N%이상')은 숫자가 낮은 행 먼저. 원시특약명에서는 질병군 이름을 떼고 보고,
  '특정중증치료', '중증수술'처럼 치료나 수술의 이름인 '중증'은 정도로 보지 않는다(6차 검토 낮음-1). 담보 이름에 그 말이 있으면
  (중증치매 진단비 등) 모든 행이 같은 조건이라 보지 않는다
- 범위: 기타피부암, 갑상선암, 유사암, 소액암, 제자리암, 경계성종양, 대장점막내암만 주는 행(담보 자체가 소액암, 유사암 범위이면 보지
  않음. 6차 검토 낮음-3에서 뒤의 셋을 더함), 치아파절 제외, 휴일. 소액암 계열 표현마다 그 뒤에(괄호를 넘지 않고) '제외'나 '포함'이
  오면 한정이 아니다(4차 보완: 이름 어디든 '제외', '포함'이 있으면 한정이 아니라고 보던 것을 고쳤다. '원격전이포함 … (유사암제외) …
  특정소액암', '(요양병원제외)…(기타피부암, 갑상선암, …)'). 같은 괄호 안에 '암'이 따로 나열돼 있으면('(암·기타피부암·갑상선암)') 암
  전체와 함께 주는 표현이라 한정이 아니다
- 범위(암 종류, 3차 보완): 원시급부명이 암 가운데 일부 암만 주는 행(N대 특정암, 10대 주요암, 특정소화기암, 간담췌암, 개별 암 이름,
  전이암. CANCER_TYPE)과 암 종류별로 급부를 나눈 특약('26종 항암방사선및약물치료비')의 행. 암 전체를 다루는 담보(CANCER_IDS)에서만 보고,
  담보 이름에 암 종류를 정한 말('특정암', '주요암', '통합암', '소액암', '유사암', '고액암', 개별 암 이름, 전이암)이 있으면 보지 않는다. 그
  표현 뒤에(괄호를 넘지 않고) '제외'나 '포함'이 붙으면('유사암 제외', '특정암 및 소액암 포함') 한정이 아니다. 전이암(4차 보완, 현대해상
  '전이암수술' 등)은 전이암만 주는 행이고, '전이포함', '원격전이포함'처럼 전이암을 포함한다는 표현은 맞지 않는다. 소액암 계열과
  한곳(_cancer_scope)에서 보고, 제외, 포함 판정은 소액암 계열과 같은 함수(_only)를 쓴다
- 범위(병명, 2026-12-02 메인 세션 결정): 원시급부명에 담보 이름의 병명보다 좁은 병명만 있는 행(DISEASE_TREE: 뇌혈관질환 ⊃ 뇌졸중 ⊃
  뇌출혈, 뇌경색, 심장질환 ⊃ 허혈성심장질환 ⊃ 급성심근경색). 급부명에 담보의 병명도 있으면('뇌혈관질환통원(뇌졸중)') 한정이 아니고,
  담보 이름에 그 좁은 병명이 있으면 보지 않는다. 담보 이름의 '허혈성'만 적힌 표기는 허혈성심장질환으로 보고, 급부명에 담보 병명의 바로
  아래 병명이 표에 있는 대로 모두 적혀 있으면('뇌졸중' 담보의 '뇌출혈 및 뇌경색증') 한정이 아니다(3차 보완)
- 범위(비급여, 2026-12-02 메인 세션 결정, 실무자 확인 항목 "대표는 지급 조건이 가장 넓은 특약"): 비급여 치료만 주는 행. 담보 이름에
  '비급여'가 있으면 보지 않고, '비급여포함', '비급여1회이상포함', '급여·비급여', '급여/비급여', '급여 및 비급여'처럼 급여와 비급여를 모두
  주는 표현은 한정이 아니다. 급부명을 먼저 본다(3차 보완): 급부명에 '비급여'가 있으면 한정, 급부명이 '급여'로 시작하거나 '(급여)' 표기가
  있으면 특약명에 '비급여'가 있어도 한정이 아니고, 급부명에 급여, 비급여 표기가 없을 때만 특약명의 '비급여'를 본다. 특약명은 병원 등급처럼
  수술, 치료, 입원, 통원, 검사 담보에만 본다
- 범위(5차 보완 A3): 원시급부명의 특정재해, 특정뇌동맥, N대중대질환, 여성생식기, 고액치료비, 선별급여(SCOPE_MORE). 담보 이름에 같은
  표현이 있으면 보지 않는다
- 범위(요양병원, 5차 보완 A5): 원시급부명이나 원시특약명에 '요양병원'이 있고 그 뒤에(괄호, 쉼표, 빗금을 넘지 않고) '제외'가 오지 않는 행
  ('요양병원 제외', '요양병원입원 제외', '요양병원및의원제외'는 한정이 아님). 담보 이름에 '요양병원'이 있으면 보지 않는다
- 범위(두 번째 발생, 2026-12-14 보완 C2): 원시급부명에 '두번째', '2번째'처럼 둘째 이후의 발생을 적은 행(한화생명 뇌·심장질환 진단비의
  '뇌심 중 두번째 발생질환' 행). 담보 이름에 같은 표현이 있으면(삼성화재 '두 번째 급성심근경색증 진단비') 보지 않는다. '첫번째'는 한정이 아니다
- 범위(순환계질환, 2026-12-14 보완 C3): 원시급부명에 '순환계질환'이 있는 행. 담보 이름에 '뇌', '심장', '순환계', '혈관'이 있으면(뇌·심장질환
  담보, 뇌혈관질환 담보, 심장질환 담보) 순환계질환이 곧 담보의 범위라서 보지 않는다(교보생명 중환자실 입원일당의 '순환계질환
  중환자실입원보험금' 행)
- 범위(좁힌 교통상해와 자동차사고, 2026-12-15 보완 D1): 원시급부명에 '운전중'(자동차 운전 중), '고속도로', '뺑소니', '무면허'(특정 가해
  사고의 피해자), '자동차사고'(자동차사고 부상등급 조건 따위), '비운전자'(비운전자용)가 있는 행. 담보 이름에 같은 표현이 있으면 그 표현은
  보지 않는다(자동차사고 부상치료비, 자동차사고 상해 진단비 따위). 비용 담보(운전자 벌금 따위)에서는 보지 않는다. '운전자'(운전자용)는
  한정이 아니다(현대해상 '교통상해사망(운전자)'는 범위가 넓은 행)
- 범위(교통 한정, 2026-12-15 보완 D2): 원시급부명에 '교통상해', '교통재해', '교통사고'가 있는 행(뒤에 '외', '이외', '제외', '처리'가 붙으면
  아님). 담보 이름에 '교통', '자동차', '스쿨존'이 있으면 보지 않고, 비용 담보에서도 보지 않는다(현대해상 상해 후유장해 생활자금의 교통상해
  월지급형 행)
- 범위(병명 제외, 2026-12-22 보완 E1): 원시급부명이 담보 이름의 병명에서 그보다 좁은 병명(DISEASE_TREE)을 '제외'한 행('허혈성심장질환
  (급성심근경색증제외)', '뇌혈관질환(뇌졸중제외)'). 뇌와 심장을 함께 다루는 담보에서는 보지 않는다. 뇌경색증, 뇌혈관 협착증 진단비의
  '뇌졸중(뇌출혈제외)'는 담보 이름의 병명에서 뺀 표현이 아니라서 한정이 아니다
- 범위(다른 질병의 진단이 먼저 있어야 하는 행, 2026-12-24 보완 F1): 급부유형이 진단인 담보에서 원시급부명이 '진단 확정된 후'인 행
  ('암진단보험금(당뇨병(당화혈색소 6.5%이상)으로 진단 확정된 후)'). '진단 확정되지 않고'는 한정이 아니다. 담보 이름에 같은 표현이 있으면 보지 않는다
- 지급 횟수(최초 1회, 연간 1회, 1회당), 갱신형, 간편고지는 한정으로 보지 않는다

5차 보완(2026-12-03. 표준담보 매핑을 새 사전으로 옮긴 뒤 화면 8개사의 (회사, 담보) 대표 검토에서 나온 안. 규칙 이름은 REVISION5)
- A1 지급률: 환산 금액이 같거나 없으면 후보가 모두 금액 급부여도 지급률(기준지급금액 ÷ 기준가입금액)로 먼저 비교하고, 지급률이 같으면
  기준지급금액이 큰 행. 지급률을 구할 수 없는 행은 뒤로(한화생명 통합치료 특약 2,500/10,000 행이 전용 특약 100/100 행보다 앞서던 것)
- A2 치료비 특약: 수술 담보(급부유형 수술)에서 특약 이름에 '치료'가 있고 '수술'이 없는 특약(암주요치료비, 재해통합치료 따위)의 행을
  순서 1의 병원 등급 다음에서 뒤로. 같은 (종형, 담보)의 행이 모두 그런 특약이면 보지 않는다(현대해상 암 수술비, 소액암·유사암 수술비)
- A3 범위 한정 표현, A4 지급 시작일 ', N일이상', A5 요양병원 한정: 위 "한정"
- A6 제외 표현: 원시급부명과 원시특약명의 제외 표현(경증, N대, 특정, 백내장, 대장용종, 죽상경화증, 치아파절, 치아탈구, 전립선암 뒤에
  '제외')의 수가 적은 행을 이름 순서 바로 앞에서 먼저(KB라이프 '질병수술(백내장, 대장용종 및 경증질환제외)'보다 '질병수술특약').
  암 이름을 빼는 표현('전립선암 제외')은 원시급부명에서만 센다. 교보생명 소액암 특약 이름의 '(전립선암, 초기유방암, 대장점막내암 제외)'는
  다른 급부(갑상선암 따위)의 범위와 관계가 없다(2차 검토에서 갑상선암 진단비 대표가 '특정갑상선암' 급부로 바뀌던 것을 고쳤다)
- A7 지급 일수 한도: 'N일한도'(원시급부명, 원시특약명, 지급횟수제한)가 긴 행을 A6 다음, 이름 순서 바로 앞에서 먼저(KB라이프 질병
  입원일당의 10일한도 행보다 180일한도 행)
- A8 병원 등급: 위 순서 1
- A9 금액 없는 행: 위 순서 3. 지금 자료에서 기준지급금액이 없는 확정 급부는 모두 지급기준구분이 차등지급, 실손보상, 현물급부다(메리츠화재 간병인 사용 입원일당의 금액 없는 주급부 행보다 금액 있는 간병인지원 질병 행)
- B 담보별 대표규칙: 간병인 사용, 간호·간병통합서비스, 1인실, 2~3인실, 중환자실 입원일당에 질병우선(data/seed/표준담보_정의.jsonl).
  원인별 금액이 같아 이름 순서로 상해 행이 대표가 되던 것
- 규칙은 하나씩 넣어 8개사 화면의 (종형, 담보) 2,168건을 앞뒤로 비교했고, 묶음으로 157건의 대표가 바뀐다. 단독으로 넣으면 나빠지는
  안이 있어(A1 만 넣으면 한화생명 상해 수술비가 통합치료 특약 행으로, A8 만 넣으면 메리츠화재 1인실 입원일당이 수술입원일당 행으로)
  묶음으로만 쓴다. OFF 에 규칙 이름을 넣으면 그 규칙을 끈다(비교 스크립트와 확인용)
- 초기 버전 화면(site/v1)도 분석 화면과 같은 규칙으로 만든다(2~4차 보완 때와 같다). before_revision5 는 5차 보완 앞뒤를 비교하는
  스크립트와 테스트에만 쓴다

2026-12-14 보완(5차 보완 뒤 남은 건. 규칙 이름은 REVISION_1214. 8개사 화면의 (종형, 담보) 항목을 앞뒤로 비교해 넣었다)
- C1 종별 묶음과 정액 대표: 아래 "종별 수술"의 최고 종 금액을 알 수 없는 묶음이 있는 항목이라도 대표가 정액 행(종별 급부가 아니고
  기준지급금액이 있는 행)이면 그 정액으로 계산한다. 종별 표시(grade)는 붙이지 않고 Choice.mixed 를 참으로 두어, 같은 보장금액 비교와
  가입금액 기준 보장금액 비교의 알림에 "같은 담보에 최고 종 금액을 알 수 없는 종별 수술 급부가 있음"을 적는다(현대해상, 메리츠화재의
  질병 수술비와 상해 수술비). 대표가 그 묶음의 행이거나 다른 종별 묶음의 행이면 지금처럼 금액 비교에서 뺀다
- C2 두 번째 발생, C3 순환계질환: 위 "한정"의 범위
- C4 가입 한도 자료가 일부 행에만 있는 항목: 기준지급금액이 있는 행 가운데 환산 금액(가입 한도로 환산한 지급액)이 있는 행과 없는 행이
  섞여 있으면 환산 금액으로 비교하지 않고 지급률, 기준지급금액으로 넘어간다(순서 2와 순서 5 모두). 가입 한도 자료가 있는 특약의 행이 자료가
  없는 특약의 행을 무조건 앞서지 않게 하려는 것이다(교보생명은 2026-12-14 에 특약 450개 가운데 40개만 가입 한도를 적재했다)
- before_revision_1214 는 이 규칙들을 끄고 앞뒤를 비교하는 스크립트와 테스트에만 쓴다

2026-12-15 보완(타사 상해 상품 적재 뒤 사전 보완안 4.1절, 사용자 승인 "(나)". 규칙 이름은 REVISION_1215)
- 사고나 탑승 상태로 범위를 좁힌 교통상해, 자동차사고 급부를 범위가 넓은 교통재해 담보나 일반 담보에 매핑하고, 대표를 고를 때 범위가 넓은
  행 뒤로 보낸다. D1(좁힌 교통상해와 자동차사고), D2(교통 한정)는 위 "한정"의 범위다. 값이 같아 이름 순서로 비운전자용 행(메리츠화재 교통재해
  사망보험금, 교통재해 장해보험금)이나 교통상해 월지급형 행(현대해상 상해 후유장해 생활자금)이 대표가 되던 것도 고쳐진다
- 같은 종형에 범위가 넓은 행이 없으면(현대해상 1종의 교통재해 수술비, 교통재해 골절 진단비) 좁힌 행이 그대로 대표다
- before_revision_1215 는 이 규칙들을 끄고 앞뒤를 비교하는 스크립트와 테스트에만 쓴다

2026-12-22 보완(메리츠화재 개정 문서의 새 급부를 매핑한 뒤. 규칙 이름은 REVISION_1222)
- E1 병명 제외: 위 "한정"의 범위다. 좁은 병명을 뺀 범위의 담보가 사전에 없어 범위가 넓은 담보에 매핑한 행을 범위가 넓은 행 뒤로 보낸다
  (메리츠화재 통합간편건강보험의 '통합2대질환진단비Ⅱ(통합간편가입) 허혈성심장질환(급성심근경색증제외)진단비'가 값이 같은
  허혈성심장질환진단비Ⅱ보다 이름 순서로 앞서던 것)
- before_revision_1222 는 이 규칙을 끄고 앞뒤를 비교하는 스크립트와 테스트에만 쓴다

2026-12-24 보완(우체국 당뇨안심보험 2504 를 화면에 올리며. 규칙 이름은 REVISION_1224)
- F1 다른 질병의 진단이 먼저 있어야 하는 행: 위 "한정"의 범위다. 당뇨플러스 진단특약 넷은 같은 담보에 당뇨병 진단이 확정되지 않은 때의
  2,000만 원 행과 당뇨병 진단이 확정된 뒤의 4,000만 원 행이 있어, 금액이 큰 뒤의 행이 대표가 되던 것이다. 뒤의 행은 당뇨병 진단이 먼저
  있어야 받는 금액이라 타사 진단비와 비교할 값이 아니다. 치료 담보의 '진단 후 10년' 같은 표현은 그 병의 치료 기간이라 맞지 않게 했다
- before_revision_1224 는 이 규칙을 끄고 앞뒤를 비교하는 스크립트와 테스트에만 쓴다

종별 수술(급부유형이 수술인 담보만, 실무자 답 2026-12-02: 종별로 금액이 다른 것은 최고 종 기준)
- 종별 급부: 원시급부명에 '(N종)'처럼 한 종을 적은 행, 또는 '1~5종'처럼 범위를 적은 행. 같은 특약에서 종 표기만 다른 행을 한 묶음으로
  보고, 묶음의 최고 종 행의 금액을 최고 종 금액으로 본다.
- 종 범위가 1종부터인 행이 묶음에 혼자이면(삼성화재 '1~5종 수술비', '1~8종 수술비', 메리츠화재 '수술비(1-7종)') 한 행이 모든 종을
  준다. 지급횟수제한에 '8종 : 가입금액의 500%'처럼 최고 종의 배율이 적혀 있으면 그 배율을 곱한 금액이 최고 종 금액이고, 없으면
  최고 종 금액을 알 수 없다(삼성화재 1~5종은 '총 5개 세부보장'이라 세부보장 가입금액을 모른다).
- 최고 종 행의 금액이 비어 있으면(차등지급) 최고 종 금액을 알 수 없다.
- 항목(종형, 담보)에 최고 종 금액을 알 수 없는 종별 묶음이 하나라도 있고 대표가 종별 급부(그 묶음이나 다른 묶음의 행)이면 그 항목은
  "최고 종 금액을 알 수 없음"(TOP_UNKNOWN)이고 금액 비교(담보 비교표의 지급액, 같은 보장금액, 가입금액 기준 보장금액)에서 뺀다.
  같은 항목의 정액 행으로 대신 비교하지 않는다(한쪽은 최고 종 금액, 다른 쪽은 정액인 비교가 생기지 않게. 6차 검토 중간-2). 대표가
  정액 행이면 대표의 정액으로 계산하고 알림만 남긴다(2026-12-14 보완 C1, Choice.mixed). 대표가 정액이라 "한쪽은 최고 종 금액, 다른
  쪽은 정액" 비교가 생기지 않는다. 정액 행의 기준지급금액이 없으면(정액 행이 없으면) 지금처럼 뺀다.
- 대표가 종별 급부이고 최고 종 금액을 알면 그 칸은 "종별 차등(최고 종 기준)"(GRADED)이다. 정액 수술비(종별이 아닌 급부)와 최고 종
  금액을 비교하는 것은 실무자 답대로 허용하고 이 표시를 함께 싣는다.

금액 비교에서 빼는 담보(시트 열을 늘리지 않는다. 확장안 4차 13.3절)
- data/seed/표준담보_정의.jsonl 의 금액비교가 거짓인 담보. 이 파일에 없는 담보는 급부유형이 생활자금이나 비용이면 뺀다.
- 뺄 때 쓰는 지급 형태 이름(model.FORM_TEXT 의 값): 생활자금은 분할지급, 비용은 실손보상, 그 밖(구성이 섞인 차등 담보)은 차등지급.
"""
from __future__ import annotations

import re
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import Any, Iterable

from ..std_notes import notes

MAIN_ROLE = "주급부"
GRADED = "종별 차등(최고 종 기준)"
TOP_UNKNOWN = "최고 종 금액을 알 수 없음"

# 대표규칙(표준담보_정의.jsonl). 최저기준은 기본 순서의 정도 기준(낮은 행 먼저)과 같고, 최고종은 수술 담보의 기본 순서와 같다.
# 재해우선은 질병우선의 반대다(칸에 질병 행과 재해 행이 모두 있으면 금액과 관계없이 재해 행 먼저. 상해가 주된 원인인 창상봉합술 치료비)
RULE_DEFAULT, RULE_DISEASE, RULE_LOWEST, RULE_TOP, RULE_INJURY = "기본", "질병우선", "최저기준", "최고종", "재해우선"
RULES = (RULE_DEFAULT, RULE_DISEASE, RULE_LOWEST, RULE_TOP, RULE_INJURY)

# 5차 보완(2026-12-03)의 규칙. 모듈 설명의 "5차 보완" 절과 번호가 같다
REVISION5 = {
    "A1": "환산 금액이 같거나 없으면 지급률, 지급률이 같으면 기준지급금액",
    "A2": "수술 담보에서 치료비 특약(이름에 '치료'만 있고 '수술'이 없음)의 행을 뒤로",
    "A3": "범위 한정 표현 추가(특정재해, 특정뇌동맥, N대중대질환, 여성생식기, 고액치료비, 선별급여)",
    "A4": "지급 시작일 표현 ', N일이상' 추가",
    "A5": "요양병원 한정 추가('요양병원 제외'는 한정이 아님)",
    "A6": "제외 표현이 적은 행을 이름 순서 바로 앞에서 먼저",
    "A7": "지급 일수 한도가 긴 행을 먼저",
    "A8": "상급종합병원 한정 행은 같은 (종형, 담보)에 종합병원 한정 행이 있으면 이름 대조 없이 뒤로",
    "A9": "기준지급금액이 없는 행을 있는 행 뒤로",
    "B": "간병인 사용, 간호·간병통합서비스, 1인실, 2~3인실, 중환자실 입원일당에 담보별 대표규칙 질병우선",
}
# 5차 보완 B 로 표준담보_정의.jsonl 에 질병우선 행을 더한 담보. B 를 끄면(OFF, before_revision5) 이 담보는 기본 규칙으로 본다(비교용)
REVISION5_DISEASE_FIRST = frozenset({"STD_CM_HOSP_CAREGIVER", "STD_CM_HOSP_NURSING_SVC", "STD_CM_HOSP_PRIVATE",
                                     "STD_CM_HOSP_SEMIPRIVATE", "STD_CM_HOSP_ICU"})
# 끈 5차 보완 규칙(REVISION5 의 열쇠). 화면 자료(분석 화면, 관계 그래프, 초기 버전 화면)는 빈 채로 만든다. 규칙마다 바뀌는 대표를 세는
# 비교 스크립트와 규칙을 끄면 실패하는지 보는 테스트에만 쓴다
OFF: set[str] = set()


def _on(code: str) -> bool:
    return code not in OFF


@contextmanager
def before_revision5():
    """with 블록 안에서 5차 보완 규칙(A1~A9, B)을 모두 끈다(앞뒤 비교와 테스트용). 블록을 나오면 원래 OFF 로 돌린다."""
    saved = set(OFF)
    OFF.update(REVISION5)
    try:
        yield
    finally:
        OFF.clear()
        OFF.update(saved)


# 2026-12-14 보완의 규칙. 모듈 설명의 "2026-12-14 보완" 절과 번호가 같다. OFF 에 열쇠를 넣으면 그 규칙을 끈다(비교 스크립트와 테스트용)
REVISION_1214 = {
    "C1": "대표가 정액 행이면 최고 종 금액을 알 수 없는 종별 묶음이 같은 항목에 있어도 정액으로 계산하고 알림만 남김",
    "C2": "범위 한정 표현 추가(두 번째 발생)",
    "C3": "범위 한정 표현 추가(순환계질환. 뇌, 심장, 순환계, 혈관 담보에서는 보지 않음)",
    "C4": "가입 한도 자료가 일부 행에만 있는 항목은 환산 금액으로 비교하지 않음",
}


@contextmanager
def before_revision_1214():
    """with 블록 안에서 2026-12-14 보완 규칙(C1~C4)을 끈다(앞뒤 비교와 테스트용). 블록을 나오면 원래 OFF 로 돌린다."""
    saved = set(OFF)
    OFF.update(REVISION_1214)
    try:
        yield
    finally:
        OFF.clear()
        OFF.update(saved)


# 2026-12-15 보완의 규칙. 모듈 설명의 "2026-12-15 보완" 절과 번호가 같다. OFF 에 열쇠를 넣으면 그 규칙을 끈다(비교 스크립트와 테스트용)
REVISION_1215 = {
    "D1": "범위 한정 표현 추가(자동차 운전 중, 고속도로, 뺑소니와 무면허 가해 사고 피해, 자동차사고 조건, 비운전자용. 비용 담보 제외)",
    "D2": "범위 한정 표현 추가(교통 한정 행. 교통, 자동차, 스쿨존 담보와 비용 담보에서는 보지 않음)",
}


@contextmanager
def before_revision_1215():
    """with 블록 안에서 2026-12-15 보완 규칙(D1, D2)을 끈다(앞뒤 비교와 테스트용). 블록을 나오면 원래 OFF 로 돌린다."""
    saved = set(OFF)
    OFF.update(REVISION_1215)
    try:
        yield
    finally:
        OFF.clear()
        OFF.update(saved)


# 2026-12-22 보완의 규칙. 모듈 설명의 "2026-12-22 보완" 절과 번호가 같다. OFF 에 열쇠를 넣으면 그 규칙을 끈다(비교 스크립트와 테스트용)
REVISION_1222 = {
    "E1": "범위 한정 표현 추가(담보의 병명에서 그보다 좁은 병명을 제외한 행. 뇌와 심장을 함께 다루는 담보에서는 보지 않음)",
}


@contextmanager
def before_revision_1222():
    """with 블록 안에서 2026-12-22 보완 규칙(E1)을 끈다(앞뒤 비교와 테스트용). 블록을 나오면 원래 OFF 로 돌린다."""
    saved = set(OFF)
    OFF.update(REVISION_1222)
    try:
        yield
    finally:
        OFF.clear()
        OFF.update(saved)


# 2026-12-24 보완의 규칙. 모듈 설명의 "2026-12-24 보완" 절과 번호가 같다. OFF 에 열쇠를 넣으면 그 규칙을 끈다(비교 스크립트와 테스트용)
REVISION_1224 = {
    "F1": "범위 한정 표현 추가(진단 담보에서 다른 질병의 진단이 먼저 확정된 뒤에만 지급하는 행)",
}


@contextmanager
def before_revision_1224():
    """with 블록 안에서 2026-12-24 보완 규칙(F1)을 끈다(앞뒤 비교와 테스트용). 블록을 나오면 원래 OFF 로 돌린다."""
    saved = set(OFF)
    OFF.update(REVISION_1224)
    try:
        yield
    finally:
        OFF.clear()
        OFF.update(saved)


# 금액 비교에서 뺄 때의 지급 형태 이름(급부유형별, 그 밖은 차등지급)
NO_AMOUNT_TYPE_FORM = {"생활자금": "분할지급", "비용": "실손보상"}
NO_AMOUNT_OTHER_FORM = "차등지급"
EXCLUDED_TEXT = ("금액 비교를 하지 않는 담보입니다(생활자금과 비용 유형, 종류나 등급마다 금액이 다른 급부로 구성된 담보). 보유 여부는 "
                 "그대로 보고 금액과 감액은 비교하지 않습니다. 급부의 금액은 근거에 그대로 표시합니다.")

# 지급 시작일. ', N일이상'은 5차 보완(A4)에서 더했다(KB라이프 간병인 특약처럼 괄호 안의 둘째 조건으로 적은 시작일)
LATE = re.compile(r"([2-9]|\d{2,})일(째|초과|이상입원)|\(([2-9]|\d{2,})-\d+일|\(([2-9]|\d{2,})일이상")
LATE_COMMA = re.compile(r",([2-9]|\d{2,})일이상")
HOSP = re.compile(r"상급종합병원|종합병원|권역|국립암센터|암중점치료기관")
HOSP_WORD = re.compile(r"상급종합병원|종합병원(이상)?|권역|국립암센터|암중점치료기관")
HOSP_FORM = re.compile(r"(상급종합병원|종합병원)[가-힣]*수술보장형")
SEV2 = re.compile(r"중증")
SEV1 = re.compile(r"중등도|중등증")
PCT = re.compile(r"(\d+(?:\.\d+)?)%이상")
SMALL = re.compile(r"기타피부암|갑상선암|유사암|소액암|제자리암|경계성종양|대장점막내암")
NOT_ONLY = re.compile(r"제외|포함")
# 같은 괄호 안에 따로 나열된 '암'(암 전체). '(암·기타피부암·갑상선암)', '암 및 유사암'. '#'은 범위 표현이 있던 자리
BARE_CANCER = re.compile(r"(^|[·∙・,/#]|및|와|과|또는)암([·∙・,/#]|및|와|과|또는|$)")
OTHER_SCOPE = re.compile(r"치아파절제외|휴일")
# 치료 방법 한정: 세기조절 방사선치료만 주는 행은 방사선치료 전체를 다루는 담보에서 범위 한정이다(담보 이름에 그 말이 있으면 보지 않는다.
# 예: 항암 세기조절방사선치료비). 양성자, 중입자는 담보 이름과 얽혀 있어 넣지 않는다
METHOD_SCOPE = re.compile(r"세기조절")
# 범위 한정 표현(5차 보완 A3). 원시급부명에서 보고, 담보 이름에 같은 표현이 있으면 보지 않는다. 특정재해(교보생명 상해 수술비의
# '특정재해 급여수술'), 특정뇌동맥(뇌혈관질환 수술비의 '특정뇌동맥질환혈관색전수술'), N대중대질환(현대해상 응급실내원 진료비의
# '11대중대질환'), 여성생식기(교보생명 소액암 수술비의 '여성생식기제자리암'), 고액치료비, 선별급여
SCOPE_MORE = re.compile(r"특정재해|특정뇌동맥|\d+대중대질환|여성생식기|고액치료비|선별급여")
# 요양병원 한정(5차 보완 A5). '요양병원 제외', '요양병원입원 제외'처럼 뒤에(괄호, 쉼표, 빗금을 넘지 않고) '제외'가 오면 한정이 아니다.
# 원시급부명과 원시특약명에서 보고, 담보 이름에 '요양병원'이 있으면 보지 않는다
NURSING_HOME = re.compile(r"요양병원(?![^()|/,]*?제외)")
# 두 번째 발생(2026-12-14 보완 C2). 둘째 이후의 발생에만 주는 행(한화생명 '뇌심 중 두번째 발생질환'). 원시급부명에서 보고, 담보 이름에 같은
# 표현이 있으면(삼성화재 '두 번째 뇌출혈 진단비') 보지 않는다. '첫번째'는 맞지 않는다
NTH_ONSET = re.compile(r"(두|세|네|[2-9])번째")
# 순환계질환(2026-12-14 보완 C3). 원시급부명에서 보고, 담보 이름에 CIRCULATORY_COVER 가 있으면(뇌·심장질환, 뇌혈관질환, 심장질환 담보) 그
# 담보의 범위와 같아 보지 않는다. 지금 자료에서 맞는 담보는 교보생명 중환자실 입원일당뿐이다
CIRCULATORY = re.compile(r"순환계질환")
CIRCULATORY_COVER = re.compile(r"뇌|심장|순환계|혈관")
# 좁힌 교통상해와 자동차사고(2026-12-15 보완 D1). 원시급부명에서 보고, 담보 이름에 같은 표현이 있으면 그 표현은 보지 않는다. 비용 담보는 보지 않는다.
# '운전자'(운전자용)는 맞지 않는다('비운전자'만 맞음). 현대해상 1종 '교통상해사망(자동차운전중)', '교통상해사망(고속도로)', '음주・뺑소니・무면허・
# 약물(피해자)교통상해사망', '자동차사고주요치료비(상해MRI검사)', 메리츠화재 '비운전자용 교통상해사망'
AUTO_SCOPE = re.compile(r"운전중|고속도로|뺑소니|무면허|자동차사고|비운전자")
# 교통 한정(2026-12-15 보완 D2). 원시급부명에서 보고, 담보 이름에 TRAFFIC_COVER 가 있거나 비용 담보이면 보지 않는다. '교통재해외', '교통재해 제외',
# '교통사고처리지원금'은 맞지 않는다
TRAFFIC_ONLY = re.compile(r"교통(상해|재해|사고)(?!외|이외|제외|처리)")
TRAFFIC_COVER = re.compile(r"교통|자동차|스쿨존")
COST = "비용"
# 다른 질병의 진단이 먼저 확정돼야 하는 행(2026-12-24 보완 F1). 급부유형이 진단인 담보의 원시급부명에서 보고, 담보 이름에 같은 표현이 있으면
# 보지 않는다. '진단 확정되지 않고', '진단후 10년'은 맞지 않는다
PRIOR_DX = re.compile(r"진단확정(?:된|받은)후")
DIAGNOSIS = "진단"
# 제외 표현(5차 보완 A6): 경증, N대, 특정 질환이나 백내장, 대장용종, 죽상경화증, 치아파절, 치아탈구, 전립선암을 빼는 표현. 원시급부명과
# 원시특약명에서 그 수를 세어 적은 행을 이름 순서 바로 앞에서 앞세운다(한화생명 '(10대특정질환제외)', 현대해상 '(7대및경증질병제외)').
# 암 이름을 빼는 표현(전립선암 제외, EXCLUSION_CANCER)은 원시급부명에서만 센다. 교보생명 소액암 특약처럼 암 종류마다 급부를 나눈 특약의
# 이름에 적힌 '(전립선암, 초기유방암, 대장점막내암 제외)'는 그 특약에 그 암의 급부가 없다는 뜻이고, 갑상선암, 경계성종양 같은 다른 급부의
# 범위와는 관계가 없다(5차 보완 2차 검토: 교보생명 갑상선암 진단비 대표가 '갑상선암 진단보험금'에서 범위가 좁은 소액암진단특약의
# '특정갑상선암 진단보험금'으로 바뀌던 것)
EXCLUSION = re.compile(r"(경증|\d+대|특정|백내장|대장용종|죽상경화증|치아파절|치아탈구|전립선암)[^()|]*?제외")
EXCLUSION_CANCER = frozenset({"전립선암"})
# 지급 일수 한도(5차 보완 A7): 'N일한도'. 원시급부명, 원시특약명, 지급횟수제한에서 가장 긴 한도를 본다(KB라이프 '10일한도'와 '180일한도')
DAY_LIMIT = re.compile(r"(\d+)일한도")
# 수술 담보에서 뒤로 보내는 치료비 특약(5차 보완 A2): 특약 이름에 '치료'가 있고 '수술'이 없는 특약(암주요치료비, 재해통합치료 따위)
TREATMENT = "치료"
SMALL_IDS = re.compile(r"SMALL|PSEUDO|THYROID|SKIN|CA_DX_SITE|BREAST_EARLY|PROSTATE")
# 암 종류 한정(일부 암만 주는 행): N대 특정암, 특정소화기암, 간담췌암, 개별 암 이름, 전이암(4차 보완. '전이포함', '원격전이포함'처럼
# 전이암을 포함한다는 표현은 '전이암'이 아니라 맞지 않는다). 소액암 계열(SMALL)은 따로 본다
CANCER_TYPE = re.compile(
    r"\d+대(특정|주요|고액|중대)?암|특정(소화기|생식기|호흡기|고액|주요)?암|주요암|고액암|전이암"
    r"|(간담췌|(?<!부)위|간|폐|췌장|담낭|담도|담관|대장|결장|직장|식도|유방|자궁경부|자궁체부|자궁|난소|전립선|방광|신장|신우|요관|두경부"
    r"|구강|후두|인두|고환|혈액|소화기|생식기|비뇨기|호흡기|부인|남성|여성|소아|희귀)암|백혈병|림프종|골수종|육종")
# 암 전체를 다루는 담보(암 진단, 수술, 치료, 입원, 통원, 검사, 사망, 장해). 담보 이름에 암 종류를 정한 말이 있으면 보지 않는다
CANCER_IDS = re.compile(r"^STD_(CA_|DT_CANCER|DS_CANCER)")
# 암 종류별로 급부를 나눈 특약('26종 항암방사선및약물치료비')
CANCER_SPLIT = re.compile(r"(?<![~\-\d])([2-9]|\d{2,})종항?암")
CANCER_COVER_WORD = re.compile(r"특정암|주요암|통합암|소액암|유사암|고액암|말기암")
# 특약명에서 정도, 병원 등급을 볼 때 떼는 질병군과 형태 이름
FORM_NAME = re.compile(r"(\d+대)?중증(생활습관병|난치성?질환자?)|희귀(질환)?[,·∙]?중증난치성?질환자?|[가-힣]*수술보장형")
# 치료나 수술의 이름인 '중증'(정도가 아니다)
SEV_NAME = re.compile(r"(특정)?중증(치료|수술)")
HOSP_TYPES = {"수술", "치료", "입원", "통원", "검사"}
STEP_UP = "체증"
SURGERY = "수술"

# 병명 포함 관계(넓은 병명 → 바로 아래의 좁은 병명). 범위 한정(병명)에 쓴다
DISEASE_TREE = {"뇌혈관질환": ("뇌졸중",), "뇌졸중": ("뇌출혈", "뇌경색"),
                "심장질환": ("허혈성심장질환",), "허혈성심장질환": ("급성심근경색",)}
BRAIN = {"뇌혈관질환", "뇌졸중", "뇌출혈", "뇌경색"}
# 긴 이름부터 찾아 '허혈성심장질환' 안의 '심장질환'을 따로 세지 않는다
# '특정심장질환', '류마티스심장질환'처럼 다른 병명 안의 '심장질환'은 세지 않는다
DISEASE = re.compile("|".join(
    ("(?<!특정)(?<!류마티스)" + x if x == "심장질환" else x)
    for x in sorted({k for k in DISEASE_TREE} | {x for v in DISEASE_TREE.values() for x in v}, key=len, reverse=True)))
ISCHEMIC = re.compile(r"허혈성(?!심장질환)")
# 병명 바로 뒤의 '제외'(2026-12-22 보완 E1). '급성심근경색증제외', '뇌졸중 제외'
DISEASE_EXCLUDED = re.compile("(" + DISEASE.pattern + r")증?제외")
# 급여와 비급여를 모두 주는 표현(비급여 한정이 아님). '비급여1회이상포함'처럼 '비급여' 뒤 몇 글자 안에 '포함'이 오는 형태도 같다
BOTH_PAY = re.compile(r"비급여[^()\[\]|]{0,6}?포함|급여[·∙・,/및와과]*비급여")
# 급부명의 급여 표기(비급여가 아닌 급여): '급여'로 시작하거나 '(급여)'
COVERED_ONLY = re.compile(r"^급여|\(급여\)")
NON_COVERED = "비급여"
# 질병과 재해를 함께 적은 이름(원인을 가리지 않음). '질병 또는 재해'도 같다
BOTH_CAUSE = re.compile(r"질병([·∙・,/및와과]|또는|혹은)*(재해|상해)|(재해|상해)([·∙・,/및와과]|또는|혹은)*질병")

GRADE_RANGE = re.compile(r"(\d+)\s*[~\-]\s*(\d+)\s*종")
GRADE_ONE = re.compile(r"(\d+)\s*종")
GRADE_TOKEN = re.compile(r"\(\s*\d+\s*[~\-]\s*\d+\s*종\s*\)|\d+\s*[~\-]\s*\d+\s*종|\(\s*\d+\s*종\s*\)|\d+\s*종")
# 지급횟수제한의 종별 배율: "1종, 2종, 5종 : 해당 세부보장의 가입금액의 100% 3종, 4종 : …의 150%"
GRADE_RATE = re.compile(r"((?:\d+\s*종\s*,?\s*)+):\s*[^:/]*?가입금액의\s*(\d+(?:\.\d+)?)\s*%")


def ns(text: Any) -> str:
    return re.sub(r"\s", "", str(text or ""))


# ---------- 담보별 시드(정의, 금액 비교, 대표규칙. std_notes.py) ----------
def rule_of(std: dict[str, Any] | None) -> str:
    if not std:
        return RULE_DEFAULT
    sid = std.get("표준담보ID")
    if sid in REVISION5_DISEASE_FIRST and not _on("B"):
        return RULE_DEFAULT
    return (notes().get(sid) or {}).get("대표규칙") or RULE_DEFAULT


def amount_compared(std: dict[str, Any] | None) -> bool:
    """이 담보를 금액으로 비교하는지. 정의 시드의 금액비교, 없으면 급부유형이 생활자금이나 비용이 아니면 참."""
    if not std:
        return True
    note = notes().get(std.get("표준담보ID"))
    if note is not None and "금액비교" in note:
        return bool(note["금액비교"])
    return std.get("급부유형") not in NO_AMOUNT_TYPE_FORM


def no_amount_form(std: dict[str, Any] | None) -> str | None:
    """금액 비교에서 빼는 담보면 그 지급 형태 이름(분할지급, 실손보상, 차등지급), 아니면 None."""
    if amount_compared(std):
        return None
    return NO_AMOUNT_TYPE_FORM.get(std.get("급부유형"), NO_AMOUNT_OTHER_FORM)


# ---------- 한정 ----------
def _only(pattern: re.Pattern, text: str) -> bool:
    """text 에 pattern 의 표현이 있고, 그 가운데 하나라도 그 범위만 주는 표현인지. 뒤에(괄호를 넘지 않고) '제외'나 '포함'이 붙으면
    ('유사암 제외', '특정암 및 소액암 포함') 그 범위를 빼거나 더하는 표현이고, 같은 괄호 안에 '암'이 따로 나열돼 있으면('(암·기타피부암·
    갑상선암)') 암 전체와 함께 주는 표현이라 한정이 아니다."""
    for m in pattern.finditer(text):
        tail = re.split(r"[()\[\]|]", text[m.end():], maxsplit=1)[0]
        head = re.split(r"[()\[\]|]", text[:m.start()])[-1]
        if not NOT_ONLY.search(tail) and not BARE_CANCER.search(head + "#" + tail):
            return True
    return False


def _small_scope(name: str, rider: str) -> bool:
    """소액암 계열만 주는 행인지(공백을 뗀 이름). 급부명에 소액암 계열 표현이 있으면 급부명으로, 없으면 특약명으로 본다. 표현마다 그 뒤에
    '제외'나 '포함'이 오는지로 본다(4차 보완: 이름 어디든 '제외', '포함'이 있으면 한정이 아니라고 보던 것을 고쳤다. 메리츠화재
    '원격전이포함 4기 통합암진단비(유사암제외) … 특정소액암', 현대해상 '…(요양병원제외)…(기타피부암, 갑상선암, 제자리암 및 경계성종양)')."""
    if SMALL.search(name):
        return _only(SMALL, name)
    return _only(SMALL, rider)


def _cancer_type_scope(name: str, rider: str, sid: str, sname: str) -> bool:
    """원시급부명이 암 가운데 일부 암만 주는 행인지(공백을 뗀 이름). 암 전체를 다루는 담보(CANCER_IDS, 담보 이름에 암 종류를 정한 말이
    없음)에서만 본다. 뒤에(괄호를 넘지 않고) '제외'나 '포함'이 붙은 암 종류('10대주요암 제외', '특정암 및 소액암 포함')는 보지 않는다
    (_only). 암 종류별로 급부를 나눈 특약('26종 항암방사선및약물치료비')의 행은 급부마다 암 종류 하나를 주므로 모두 암 종류 한정이다.
    소액암 계열 이름은 _small_scope 가 본다(CANCER_TYPE 은 소액암 계열 이름 안에서 맞지 않아 따로 떼지 않는다. 4차 보완에서 효과가 없는
    떼기를 지움)."""
    if not CANCER_IDS.search(sid) or CANCER_TYPE.search(sname) or CANCER_COVER_WORD.search(sname):
        return False
    if CANCER_SPLIT.search(rider):
        return True
    return _only(CANCER_TYPE, name)


def _cancer_scope(name: str, rider: str, sid: str, sname: str) -> bool:
    """범위 한정(암): 소액암 계열만 주는 행(담보 자체가 소액암, 유사암 범위이면 보지 않음)과 암 종류 한정 행."""
    small_cov = bool(SMALL_IDS.search(sid) or SMALL.search(sname))
    return (_small_scope(name, rider) and not small_cov) or _cancer_type_scope(name, rider, sid, sname)


def _narrower(term: str) -> set[str]:
    out: set[str] = set()
    for x in DISEASE_TREE.get(term, ()):
        out |= {x} | _narrower(x)
    return out


def _cover_diseases(sname: str) -> set[str]:
    """담보 이름(공백을 뗀 것)의 병명. 병명이 없거나 뇌와 심장을 함께 다루는 담보이면 빈 집합이다."""
    # 담보 이름의 '허혈성'만 적힌 표기는 허혈성심장질환으로 본다('심장질환 혈전용해치료비(허혈성, 특정심장질환 포함)')
    sname = ISCHEMIC.sub("허혈성심장질환", sname)
    cov = set(DISEASE.findall(sname))
    rest = DISEASE.sub("", sname)
    brain = bool(cov & BRAIN) or "뇌" in rest
    heart = bool(cov - BRAIN) or "심장" in rest or "심뇌" in sname
    return set() if brain and heart else cov


def _disease_excluded(name: str, sname: str) -> bool:
    """원시급부명이 담보 이름의 병명에서 그보다 좁은 병명을 뺀 행인지(공백을 뗀 이름, 2026-12-22 보완 E1). 급부명에 담보의 병명이 있고
    ('허혈성심장질환(급성심근경색증제외)'), 뺀 병명이 담보의 병명 아래에 있을 때만 참이다."""
    cov = _cover_diseases(sname)
    if not cov & set(DISEASE.findall(name)):
        return False
    below = set().union(*(_narrower(c) for c in cov)) - cov
    return any(m.group(1) in below for m in DISEASE_EXCLUDED.finditer(name))


def _disease_scope(name: str, sname: str) -> bool:
    """원시급부명에 담보 이름의 병명보다 좁은 병명만 있는지(공백을 뗀 이름). 뇌와 심장을 함께 다루는 담보('뇌·심장질환 …',
    '심뇌혈관 …')에서는 보지 않는다(뇌 행과 심장 행이 각각 담보의 일부라서)."""
    cov = _cover_diseases(sname)
    if not cov:
        return False
    own = set(DISEASE.findall(name))
    if not own or own & cov:
        return False
    # 담보 병명의 바로 아래 병명이 표에 있는 대로 모두 적혀 있으면 한정이 아니다(뇌졸중 담보의 '뇌출혈 및 뇌경색증'). 바로 아래 병명이
    # 하나뿐인 관계(뇌혈관질환 ⊃ 뇌졸중)는 표가 그 병명의 전부가 아니라서 보지 않는다
    if any(len(DISEASE_TREE.get(c, ())) >= 2 and set(DISEASE_TREE[c]) <= own for c in cov):
        return False
    below = set().union(*(_narrower(c) for c in cov)) - cov
    return bool(own & below)


def _non_covered_scope(name: str, rider: str, sname: str, rider_ok: bool) -> bool:
    """비급여 치료만 주는 행인지(공백을 뗀 이름). 담보 이름에 '비급여'가 있으면 보지 않는다. 급부명을 먼저 본다: 급부명에
    '비급여'가 있으면 한정, 급부명에 급여 표기('급여'로 시작, '(급여)')나 급여와 비급여를 모두 주는 표현이 있으면 한정이 아니고, 급부명에
    급여, 비급여 표기가 없을 때만 특약명의 '비급여'를 본다(rider_ok: 수술, 치료, 입원, 통원, 검사 담보)."""
    if NON_COVERED in sname:
        return False
    own = BOTH_PAY.sub("", name)
    if NON_COVERED in own:
        return True
    # 급부명에 급여 표기가 있으면 특약명에 '비급여'가 있어도 비급여 한정이 아니다('비급여집중' 특약의 '급여특정PSMAPET검사')
    if COVERED_ONLY.search(own) or NON_COVERED in name:
        return False
    return rider_ok and NON_COVERED in BOTH_PAY.sub("", rider)


def flags(name: Any, rider: Any, limit: Any, std: dict[str, Any] | None = None) -> tuple[list[str], int, float]:
    """(한정 목록, 정도 점수, 백분율 기준). 한정은 지급 시작일, 병원 등급, 범위, 정도."""
    rn, bn, lim = ns(rider), ns(name), ns(limit)
    own = bn + "|" + lim
    core = FORM_NAME.sub("", rn)
    sid = str((std or {}).get("표준담보ID") or "")
    sname = ns((std or {}).get("표준담보명"))
    ctype = (std or {}).get("급부유형")
    out: list[str] = []
    if LATE.search(rn + "|" + own) or (_on("A4") and LATE_COMMA.search(rn + "|" + own)):
        out.append("지급 시작일")
    rider_hosp = std is None or ctype in HOSP_TYPES
    if HOSP.search(own) or (rider_hosp and HOSP.search(core)) or (ctype == SURGERY and HOSP_FORM.search(rn)):
        out.append("병원 등급")
    method = bool(METHOD_SCOPE.search(rn + "|" + bn)) and not METHOD_SCOPE.search(sname)
    more = _on("A3") and bool(SCOPE_MORE.search(bn)) and not SCOPE_MORE.search(sname)
    nursing = _on("A5") and bool(NURSING_HOME.search(bn + "|" + rn)) and "요양병원" not in sname
    nth = _on("C2") and bool(NTH_ONSET.search(bn)) and not NTH_ONSET.search(sname)
    circ = _on("C3") and bool(CIRCULATORY.search(bn)) and not CIRCULATORY_COVER.search(sname)
    auto = (_on("D1") and ctype != COST
            and any(m.group(0) not in sname for m in AUTO_SCOPE.finditer(bn)))
    traffic = _on("D2") and ctype != COST and bool(TRAFFIC_ONLY.search(bn)) and not TRAFFIC_COVER.search(sname)
    excluded = _on("E1") and _disease_excluded(bn, sname)
    prior = _on("F1") and ctype == DIAGNOSIS and bool(PRIOR_DX.search(bn)) and not PRIOR_DX.search(sname)
    if (_cancer_scope(bn, rn, sid, sname) or OTHER_SCOPE.search(rn + "|" + own) or _disease_scope(bn, sname)
            or _non_covered_scope(bn, rn, sname, rider_hosp) or method or more or nursing or nth or circ or auto or traffic
            or excluded or prior):
        out.append("범위")
    text = SEV_NAME.sub("", own + "|" + core)
    sev = 0
    if SEV2.search(text) and not SEV2.search(sname):
        sev = 2
    elif SEV1.search(text) and not SEV1.search(sname):
        sev = 1
    found = PCT.findall(text)
    pct = max(float(x) for x in found) if found else 0.0
    if sev or pct:
        out.append("정도")
    return out, sev, pct


def hospital_tier(name: Any, rider: Any, limit: Any, std: dict[str, Any] | None = None) -> int:
    """병원 등급 한정의 정도. 0: 병원 등급 한정 없음, 1: 종합병원(종합병원 이상) 한정, 2: 상급종합병원, 권역, 국립암센터,
    암중점치료기관 한정(종합병원보다 좁음). 병원 표기를 보는 곳은 flags 의 병원 등급과 같다."""
    rn, own = ns(rider), ns(name) + "|" + ns(limit)
    ctype = (std or {}).get("급부유형")
    parts = [own]
    if std is None or ctype in HOSP_TYPES:
        parts.append(FORM_NAME.sub("", rn))
    if ctype == SURGERY:
        parts += [m.group(0) for m in HOSP_FORM.finditer(rn)]
    text = "|".join(parts)
    if not HOSP.search(text):
        return 0
    return 1 if "종합병원" in text.replace("상급종합병원", "") else 2


def _without_hospital(name: Any) -> str:
    """급부명에서 병원 등급 표기를 뗀 이름(공백을 떼고, 질병과 재해를 함께 적은 표현은 하나로 맞춤). 병원 등급만 다른 행을 찾는 데 쓴다."""
    return BOTH_CAUSE.sub("질병재해", HOSP_WORD.sub("", ns(name)))


def cause(name: Any, rider: Any) -> str:
    """재해, 질병, 미상. 질병과 재해를 함께 적은 이름('질병재해', '질병·재해', '질병 및 재해', '재해질병')은 원인을 가리지 않는
    것으로 보아 떼고 본다(급부명에 원인이 따로 적혀 있으면 그것을 따른다)."""
    s = BOTH_CAUSE.sub("", ns(rider) + "|" + ns(name))
    if re.search(r"재해|상해", s):
        return "재해"
    if "질병" in s:
        return "질병"
    return "미상"


# ---------- 종별 수술 ----------
@dataclass(frozen=True)
class Grade:
    n: int                  # 이 행의 종(범위 행은 범위의 끝)
    lo: int                 # 범위 행의 시작(한 종 행은 n)
    span: bool              # 범위로 적은 행('1~5종 수술비')
    family: str             # 같은 특약에서 종 표기만 다른 행의 묶음 열쇠


def grade_of(name: Any, tid: Any = "") -> Grade | None:
    s = ns(name)
    ranges = [(int(a), int(b)) for a, b in GRADE_RANGE.findall(s)]
    rest = GRADE_RANGE.sub("", s)
    ones = [int(x) for x in GRADE_ONE.findall(rest)]
    family = f"{tid}|{GRADE_TOKEN.sub('', s)}"
    if ones:
        return Grade(ones[-1], ones[-1], False, family)
    if ranges:
        lo, hi = ranges[-1]
        return Grade(hi, lo, True, family)
    return None


def grade_rates(limit: Any) -> dict[int, float]:
    """지급횟수제한에 적힌 종별 배율 {종: 가입금액 대비 %}."""
    out: dict[int, float] = {}
    for grades, pct in GRADE_RATE.findall(str(limit or "")):
        for g in GRADE_ONE.findall(grades):
            out[int(g)] = float(pct)
    return out


@dataclass
class Choice:
    index: int | None                       # cands 안의 "i"
    flags: tuple[str, ...] = ()             # 대표의 한정
    grade: str | None = None                # GRADED, TOP_UNKNOWN, None
    factor: float = 1.0                     # 대표 금액에 곱할 배율(종별 배율이 지급횟수제한에 적힌 행)
    by_cause: bool = False                  # 순서 2(질병 행 먼저)를 썼는지
    unknown: list[int] = field(default_factory=list)    # 최고 종 금액을 알 수 없는 묶음의 행("i")
    # 대표가 정액 행이라 그 정액으로 계산하지만 같은 항목에 최고 종 금액을 알 수 없는 종별 묶음이 있음(2026-12-14 보완 C1. grade 는 None)
    mixed: bool = False


def _grades(cands: list[dict[str, Any]]) -> tuple[dict[int, Grade], dict[int, float], list[int]]:
    """(행 번호 → 종, 행 번호 → 배율, 최고 종 금액을 알 수 없는 묶음의 행 번호)."""
    grades = {k: g for k, c in enumerate(cands) if (g := grade_of(c.get("name"), c.get("tid", ""))) is not None}
    families: dict[str, list[int]] = {}
    for k, g in grades.items():
        families.setdefault(g.family, []).append(k)
    factor: dict[int, float] = {}
    unknown: list[int] = []
    for members in families.values():
        top_n = max(grades[k].n for k in members)
        tops = [k for k in members if grades[k].n == top_n]
        known = False
        for k in tops:
            c, g = cands[k], grades[k]
            if c.get("pay") is None:
                continue
            if g.span and g.lo <= 1 and len(members) == 1:
                rate = grade_rates(c.get("limit")).get(g.n)
                if rate is None:
                    continue
                factor[k] = rate / 100.0
            known = True
        if not known:
            unknown += members
    return grades, factor, unknown


# ---------- 고르기 ----------
def rate(c: dict[str, Any]) -> float | None:
    """지급률(%): 기준지급금액 ÷ 기준가입금액 × 100. 기준가입금액이 없거나 0이면 None."""
    pay, base = c.get("pay"), c.get("base")
    return pay / base * 100 if pay is not None and base else None


def _amounts_differ_by_cause(cands: list[dict[str, Any]], info: list[tuple]) -> bool:
    """순서 2: 질병 행의 가장 큰 금액과 재해 행의 가장 큰 금액이 다른지. 금액은 환산 금액, 질병 행과 재해 행 모두에 환산 금액이 없으면
    지급률, 그것도 없으면 기준지급금액으로 본다(가입 한도 자료가 없는 회사에서도 순서 2를 쓴다)."""
    measures = (lambda k, eff: eff, lambda k, eff: rate(cands[k]), lambda k, eff: cands[k].get("pay"))
    for m in measures:
        disease = [v for k, *_, why, eff in info if why == "질병" and (v := m(k, eff)) is not None]
        injury = [v for k, *_, why, eff in info if why == "재해" and (v := m(k, eff)) is not None]
        if disease and injury:
            return max(disease) != max(injury)
    return False


def choose(cands: list[dict[str, Any]], std: dict[str, Any] | None = None) -> Choice:
    """cands: [{"i", "role", "val", "pay", "base", "ratio", "wait", "red", "name"} + 있으면 "rider"(원시특약명), "limit"(지급횟수제한),
    "tid"(특약ID)]. std 는 표준담보 사전 행(없으면 급부유형을 모르는 것으로 보고 특약명의 병원 표기를 적용하고 종 규칙도 쓴다)."""
    if not cands:
        return Choice(None)
    rule = rule_of(std)
    surgery = std is None or std.get("급부유형") == SURGERY
    grades, factor, unknown = _grades(cands) if surgery else ({}, {}, [])
    info = []
    tier: dict[int, int] = {}
    for k, c in enumerate(cands):
        f, sev, pct = flags(c.get("name"), c.get("rider"), c.get("limit"), std)
        val = c.get("val")
        eff = None if val is None else val * factor.get(k, 1.0)
        info.append((k, f, sev, pct, cause(c.get("name"), c.get("rider")), eff))
        tier[k] = hospital_tier(c.get("name"), c.get("rider"), c.get("limit"), std) if "병원 등급" in f else 0
    # 2026-12-14 보완 C4: 기준지급금액이 있는 행 가운데 환산 금액이 있는 행과 없는 행이 섞인 항목(가입 한도 자료가 일부 특약에만 있음)은
    # 환산 금액을 모두 비워 순서 2와 순서 5가 지급률, 기준지급금액으로 넘어가게 한다
    if _on("C4"):
        paid = [x[5] for x in info if cands[x[0]].get("pay") is not None]
        if any(e is None for e in paid) and any(e is not None for e in paid):
            info = [x[:5] + (None,) for x in info]
    # 순서 1의 병원 등급 한정 행끼리: 상급종합병원(권역 등) 한정 행은 같은 (종형, 담보)에 종합병원 한정 행이 있으면 그 행 뒤로 간다. 3차 보완은 병원
    # 등급만 다른 행(급부명에서 병원 표기를 뗀 이름이 같은 행)이 있을 때만 보냈으나, 5차 보완(A8)에서 이름 대조를 뺐다(한화생명, 메리츠화재
    # 1인실 입원일당처럼 원인이나 일수 표기가 달라 이름이 맞지 않던 것). 다른 급부의 종합병원 행(수술입원일당 따위)이 앞서는 것은 질병우선,
    # 기준지급금액이 없는 행 뒤로(A9) 같은 다른 순서가 막는다
    wide = {_without_hospital(cands[k].get("name")) for k, t in tier.items() if t == 1}
    narrow = {k for k, t in tier.items() if t == 2}
    if _on("A8"):
        if not wide:
            narrow = set()
    elif not any(_without_hospital(cands[k].get("name")) in wide for k in narrow):
        narrow = set()
    # 수술 담보에서 치료비 특약의 행을 뒤로(5차 보완 A2. 현대해상 암 수술비의 '암주요치료비' 특약 수술 행, 한화생명 상해 수술비의
    # '재해통합치료' 특약 행). 같은 (종형, 담보)의 행이 모두 치료비 특약이면 보지 않는다
    treatment: set[int] = set()
    if _on("A2") and (std or {}).get("급부유형") == SURGERY:
        treatment = {k for k, c in enumerate(cands) if TREATMENT in ns(c.get("rider")) and SURGERY not in ns(c.get("rider"))}
        if len(treatment) == len(cands):
            treatment = set()
    # 기준지급금액이 없는 행을 있는 행 뒤로(5차 보완 A9. 주급부여도 금액 없는 행이 대표가 되지 않게). 같은 (종형, 담보)의 행이 모두 없으면 보지 않는다.
    # 지금 자료에서 기준지급금액이 없는 확정 급부는 모두 지급기준구분이 차등지급, 실손보상, 현물급부인 급부다. 그런 행보다 같은 담보의 금액
    # 급부를 대표로 하고, 금액 급부가 한정 따위로 뒤에 있을 때만 그 행이 대표가 되어 금액은 같은 담보의 금액 급부로 계산한다
    # (same_benefit.NOTE_ALT_REP)
    no_pay: set[int] = set()
    if _on("A9"):
        no_pay = {k for k, c in enumerate(cands) if c.get("pay") is None}
        if len(no_pay) == len(cands):
            no_pay = set()
    # 순서 2에서 뒤로 보내는 원인: 기본과 질병우선은 재해 행, 재해우선은 질병 행
    late_cause = "질병" if rule == RULE_INJURY else "재해"
    if rule in (RULE_DISEASE, RULE_INJURY):
        by_cause = any(x[4] == "질병" for x in info) and any(x[4] == "재해" for x in info)
    else:
        by_cause = _amounts_differ_by_cause(cands, info)
    # 후보에 비율 급부가 있으면 지급률(기준지급금액 ÷ 기준가입금액 × 100)로 견준다. 비율 급부와 금액 급부가 섞인 칸은 금액 급부도 지급률로
    # 환산해 지급률끼리 견주고(지급률 숫자 100과 금액 200만 원을 같은 숫자로 견주지 않는다. 교보생명 스텐트삽입수술비: 특정스텐트삽입수술특약LH
    # 의 100% 행이 4대중증생활습관병 특약의 200/1,000 = 20% 행보다 앞), 지급률을 구할 수 없는 행(기준가입금액이 없거나 0)은 뒤로 둔다.
    # 후보가 모두 금액 급부이면 기준지급금액으로 비교한다.
    # 5차 보완(A1): 후보가 모두 금액 급부여도 지급률로 먼저 비교하고 지급률이 같으면 기준지급금액으로 비교한다(환산 금액이 같거나 없는 건.
    # 한화생명 뇌·심장질환 혈전제거술 치료비에서 통합치료 특약의 500/5,000 = 10% 행이 전용 특약의 100/100 = 100% 행보다 앞서던 것)
    by_rate = any(c.get("ratio") for c in cands)

    def second(c: dict[str, Any]) -> tuple[int, float, float]:
        pay = c.get("pay")
        if _on("A1"):
            r = rate(c)
            return (0, -r, -(pay or 0)) if r is not None else (1, 0.0, -(pay or 0))
        if not by_rate:
            return 0, -(pay or 0), 0.0
        r = rate(c)
        return (0, -r, 0.0) if r is not None else (1, 0.0, 0.0)

    def exclusions(c: dict[str, Any]) -> int:
        """제외 표현의 수(5차 보완 A6). 적은 행이 앞(KB라이프 '질병수술(백내장, 대장용종 및 경증질환제외)'보다 '질병수술특약').
        원시특약명에서는 암 이름을 빼는 표현(EXCLUSION_CANCER)을 세지 않는다(교보생명 소액암 특약의 '(전립선암, …제외)')."""
        if not _on("A6"):
            return 0
        return (len(EXCLUSION.findall(ns(c.get("name"))))
                + sum(1 for m in EXCLUSION.finditer(ns(c.get("rider"))) if m.group(1) not in EXCLUSION_CANCER))

    def day_limit(c: dict[str, Any]) -> int:
        """가장 긴 지급 일수 한도의 음수(5차 보완 A7). 한도가 긴 행이 앞이고, 한도 표기가 없는 행은 0."""
        if not _on("A7"):
            return 0
        found = DAY_LIMIT.findall(ns(c.get("name")) + "|" + ns(c.get("rider")) + "|" + ns(c.get("limit")))
        return -max(int(x) for x in found) if found else 0

    # 체증형 행(급부명이나 특약명에 '체증')은 이름 순서 앞에서 체증형이 아닌 행 뒤로 둔다(4차 보완. 삼성화재 '(체증형,수술시30%)암 수술비'가
    # '(' 때문에 이름 순서로 앞서던 것). 담보 이름에 '체증'이 있으면 보지 않는다
    sname = ns((std or {}).get("표준담보명"))
    step_up = set() if STEP_UP in sname else {
        k for k, c in enumerate(cands) if STEP_UP in ns(c.get("name")) + "|" + ns(c.get("rider"))}

    top_of: dict[str, int] = {}
    for g in grades.values():
        top_of[g.family] = max(top_of.get(g.family, 0), g.n)

    def key(x: tuple) -> tuple:
        k, f, sev, pct, why, eff = x
        c = cands[k]
        nlim = len([n for n in f if n != "정도"]) + (1 if sev else 0)
        g = grades.get(k)
        # 종별 묶음에서 최고 종이 아닌 행은 같은 한정의 다른 행보다 뒤(묶음 안에서는 최고 종 행이 대표. 금액이 같거나 몰라도. 6차 검토
        # 낮음-4). 다른 묶음이나 정액 행과는 금액으로 견준다
        below_top = 1 if (g is not None and g.n < top_of[g.family]) else 0
        # 병원 등급 한정 행끼리는 덜 좁은 행 먼저(종합병원 한정 행이 상급종합병원 한정 행보다 앞). 한정 없는 행은 nlim 으로 이미 앞이다
        return (nlim, sev, pct, 1 if k in narrow else 0, 1 if k in treatment else 0, 1 if (by_cause and why == late_cause) else 0,
                1 if k in no_pay else 0, 0 if c.get("role") == MAIN_ROLE else 1,
                below_top, -(eff if eff is not None else -1.0), second(c),
                -(c.get("wait") or 0), 0 if c.get("red") else 1, 1 if k in step_up else 0, exclusions(c), day_limit(c),
                str(c.get("name")))

    best = sorted(info, key=key)[0]
    k = best[0]
    # 2026-12-14 보완 C1: 대표가 정액 행(종별 급부가 아니고 기준지급금액이 있음)이면 최고 종 금액을 알 수 없는 묶음이 같은 항목에 있어도
    # 대표의 정액으로 계산한다(mixed). 대표가 종별 급부(그 묶음이나 다른 묶음의 행)이면 지금처럼 그 항목을 금액 비교에서 뺀다
    mixed = bool(unknown) and _on("C1") and k not in grades and cands[k].get("pay") is not None
    if unknown and not mixed:
        status = TOP_UNKNOWN
    elif k in grades:
        status = GRADED
    else:
        status = None
    return Choice(cands[k]["i"], tuple(best[1]), status, factor.get(k, 1.0), by_cause,
                  [cands[j]["i"] for j in unknown], mixed)


def pick(cands: list[dict[str, Any]], std: dict[str, Any] | None = None) -> int | None:
    return choose(cands, std).index


def legacy_pick(cands: Iterable[dict[str, Any]]) -> int | None:
    """2026-12-02 전의 대표 규칙(주급부 가운데 금액이 큰 행, 같으면 기준지급금액, 면책이 긴 행, 감액이 있는 행, 이름 순서).
    가입 구성 예시의 지급액 묶음(combo.payouts)이 쓴다. 초기 버전 화면의 calc.js pickRep 과 규칙이 같아야 한다."""
    cands = list(cands)
    if not cands:
        return None
    pool = [c for c in cands if c.get("role") == MAIN_ROLE] or cands
    by_rate = any(c.get("ratio") for c in pool)

    def second(c: dict[str, Any]) -> float:
        pay = c.get("pay")
        if not by_rate:
            return pay or 0
        return pay / c["base"] if pay is not None and c.get("base") else 0

    best = sorted(pool, key=lambda c: (-(c["val"] if c.get("val") is not None else -1.0), -second(c),
                                       -(c.get("wait") or 0), 0 if c.get("red") else 1, str(c.get("name"))))[0]
    return best["i"]
