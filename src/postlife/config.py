"""수집 대상, 요일별 계획, 모델 배정. docs/planning.md 2.2, 4.4, 6.1과 같아야 한다."""
from __future__ import annotations

from dataclasses import dataclass

# 모델 배정 (6.1)
MODEL_SEARCH = "gemini-2.5-flash-lite"       # 검색 그라운딩. 하루 20회
MODEL_EXTRACT = "gemini-3.5-flash-lite"      # 추출·분류·해설. 하루 500회
MODEL_EXTRACT_ALT = "gemini-3.1-flash-lite"  # 보조·재추출
MODEL_DECIDE = "gemini-decision-1"           # 판정 전용
MODEL_SUMMARY = "gemini-3.8-flash"           # 주간 요약 최종본, 추출이 두 번 어긋난 특약의 마지막 재추출. 하루 20회
EXTRACT_ESCALATIONS_PER_RUN = 12           # 한 번 실행에서 상위 모델로 다시 뽑는 횟수 상한 (하루 20회 가운데 주간 요약 몫을 남긴다)

# 분당 한도(6.1)에 맞춘 모델별 최소 호출 간격(초). 여유를 조금 둔다.
MIN_INTERVAL = {
    MODEL_SEARCH: 7.0,        # 분당 10회
    MODEL_EXTRACT: 4.5,       # 분당 15회
    MODEL_EXTRACT_ALT: 4.5,   # 분당 15회
    MODEL_DECIDE: 0.5,        # 분당 200회
    MODEL_SUMMARY: 13.0,      # 분당 5회
}

SEARCH_DAILY_LIMIT = 20
MAX_QUERIES_PER_RUN = 6    # 질의마다 최대 3회 시도해도 하루 검색 한도 안에 들어오는 수
SEARCH_LOOKBACK_DAYS = 14  # 요일별로 주 1회 도는 것을 감안해 2주를 훑고 중복은 병합한다

# 기관코드 → 기관명 (2.2). 동향 수집 대상 생명보험사
TREND_LIFE = {
    "SAMSUNGLIFE": "삼성생명",
    "HANWHALIFE": "한화생명",
    "KYOBO": "교보생명",
    "SHINHANLIFE": "신한라이프",
    "NHLIFE": "NH농협생명",
    "LINA": "라이나생명",
    "TONGYANG": "동양생명",
    "HEUNGKUKLIFE": "흥국생명",
    "KDBLIFE": "KDB생명",
}
# 정밀 비교에만 들어가는 생명보험사. 동향 수집 19곳(2.2) 밖이라 요일별 질의(DAILY_PLAN)와 소식의 귀속 대상
# (TREND_INSTITUTIONS)에는 들지 않는다. 기관 이름(INSTITUTIONS)과 업권(LIFE)을 풀 때만 쓴다(2026-11-23)
COMPARE_ONLY_LIFE = {
    "KBLIFE": "KB라이프생명",
    "MIRAEASSET": "미래에셋생명",
    "METLIFE": "메트라이프생명",
}
LIFE = {**TREND_LIFE, **COMPARE_ONLY_LIFE}
NONLIFE = {
    "SAMSUNGFIRE": "삼성화재",
    "DB": "DB손해보험",
    "HYUNDAI": "현대해상",
    "KB": "KB손해보험",
    "MERITZ": "메리츠화재",
    "HANWHAFIRE": "한화손해보험",
    "NHFIRE": "NH농협손해보험",
    "LOTTE": "롯데손해보험",
    "HEUNGKUKFIRE": "흥국화재",
}
POST = {"EPOST": "우체국보험"}
TREND_INSTITUTIONS = {**TREND_LIFE, **NONLIFE, **POST}   # 동향 수집 대상 19곳. 협회·공통 소식을 귀속시킬 수 있는 회사
INSTITUTIONS = {**LIFE, **NONLIFE, **POST}               # 기관코드 → 기관명. 정밀 비교에만 들어가는 회사까지

# 제도 변화처럼 특정 회사에 속하지 않는 소식의 기관코드
COMMON = {
    "KLIA": "생명보험협회",
    "KNIA": "손해보험협회",
    "FSC": "금융위원회",
    "FSS": "금융감독원",
    "COMMON": "업계 공통",
}
ALL_ORGS = {**INSTITUTIONS, **COMMON}

# 화면에 올릴 회사(기관코드)와 그 차례. 시트와 사본(data/snapshot)에는 회사가 하나씩 더 들어오지만, 화면 자료(site/v1/index.html,
# proto_src/console4 의 자료, proto_src/graph/graph.json)는 이 목록의 회사만 싣는다(site/orgs.py 가 사본을 읽는 자리에서 거른다).
# 차례는 분석 화면의 회사 차례(d.json 의 orgs, 비교 요약지에 담는 타사를 고르는 차례)다. 우체국이 처음이다.
# 화면이 새 회사를 받을 준비가 되면 여기에 더한다. 시험용으로 다른 회사를 실어 보려면 화면 자료를 만드는 명령에 --orgs 를 준다.
# 2026-12-02: 8개사 화면 보완(PR 18)을 머지한 뒤 초기 적재 다섯 회사(메리츠화재, 삼성생명, KB라이프생명, 교보생명, 현대해상)를 더했다.
# 2026-12-29: 비교 대상 타사 19곳이 모두 적재되어 나머지 12곳을 한 번에 더했다(사용자 결정). 새 12곳은 기존 8개사 뒤에 생명보험사,
# 손해보험사 순으로 두고 그 안에서는 적재한 순서를 따른다. 뒤에 두면 비교 요약지의 기본 타사(앞에서부터 세 곳)가 그대로다
# (차례는 권고로 정함, 실무자 미확인).
SCREEN_ORGS = (
    "EPOST", "HANWHALIFE", "SAMSUNGFIRE", "MERITZ", "SAMSUNGLIFE", "KBLIFE", "KYOBO", "HYUNDAI",
    "NHLIFE", "SHINHANLIFE", "TONGYANG", "MIRAEASSET", "METLIFE", "HEUNGKUKLIFE",      # 생명보험사
    "KB", "DB", "NHFIRE", "HEUNGKUKFIRE", "LOTTE", "HANWHAFIRE",                       # 손해보험사
)

# 발표 사실 자료(presentation_animation/facts.json, scripts/export_presentation_facts.py)가 "화면에 올린 회사"로 세는 회사.
# 2026-12-07 사용자 결정으로 분석 화면과 같은 회사(SCREEN_ORGS), 최신 주간 마감 자료 기준으로 다시 생성한다(발표 영상을 다시 만들기
# 위해서다). 그 전에는 2026-11-26 기준의 세 회사(우체국, 한화생명, 삼성화재)로 고정했다. 덱(proto_src/deck)과 작품설명서
# (proto_src/form)는 다시 만들지 않고 2026-11-26 사실 자료의 고정 사본(proto_src/facts_frozen_20261126.json)을 읽는다.
# 2026-12-29 에 이 목록도 20개 기관이 됐지만 사실 자료는 8개사로 생성한 값 그대로 고정돼 있다(scripts/export_presentation_facts.py 의
# HELD). 고정을 풀고 다시 생성할 때 8개사로 낼지 20개 기관으로 낼지 사용자에게 확인한다.
SITE_ORGS = SCREEN_ORGS

# 화면에 싣는 표준담보의 범위: 보장대분류(SCREEN_GROUPS)와 급부유형(SCREEN_TYPES)에 모두 드는 표준담보만 화면 자료에 싣는다.
# SCREEN_ORGS 와 같은 성격이다. 표준담보 사전(2026-12-02 확장)의 대분류 14개(validate.DICTIONARY_GROUPS)와 급부유형 10개
# (site/scope.py 의 TYPE_ORDER)를 모두 싣는다. 넓히기 전에는 대분류 다섯(암보장, 뇌혈관보장, 심장보장, 뇌심장보장, 공통보장)과
# 급부유형 다섯(진단, 수술, 치료, 입원, 통원)이었고, 화면 코드(proto_src/console4 의 탭 코드와 관계 그래프)는 사전 전체 범위로 만든
# 미리보기 화면(--scope all)으로 검수한 뒤 넓혔다.
# 사전에 새 대분류나 급부유형이 생기면 여기에 더하기 전까지는 화면에 싣지 않는다: 범위 밖 담보는 사전에서 빼고, 그 담보에 매핑된
# 급부는 대상외 급부와 같이 다룬다(src/postlife/site/scope.py 가 스냅샷을 읽는 자리에서 거른다). 범위 안이라도 화면에 올린 회사의
# 급부가 확정 매핑이나 대기 추천으로 하나도 이어지지 않은 담보는 함께 뺀다(사전을 시트에서 먼저 넓혀도 매핑이 없는 새 담보 때문에
# 화면 자료가 달라지지 않게 한다. 2026-12-02 결정. 그래서 사전 전체를 범위로 두어도 --scope all 보다 담보가 적다). 치료 단계표의
# 열은 SCREEN_TYPES 를 따른다. 차례는 의미가 없다(화면의 차례는 compare.GROUP_ORDER 와 lineup.TYPES 가 정한다).
# 화면 자료를 만드는 명령의 --scope all 은 이 범위와 급부가 없는 담보 규칙을 쓰지 않은 화면을 저장소 밖에 만든다
# (scripts/dev/make_preview_snapshot.py 로 사전과 매핑을 넓힌 스냅샷 복사본을 만들 수 있다. proto_src/console4/API.md 의
# "화면에 싣는 범위").
SCREEN_GROUPS = ("암보장", "뇌혈관보장", "심장보장", "뇌심장보장", "공통보장", "특정질병보장", "치매간병보장", "상해보장", "장해보장",
                 "사망보장", "어린이보장", "임신출산보장", "치아보장", "비용배상보장")
SCREEN_TYPES = ("진단", "수술", "치료", "입원", "통원", "검사", "장해", "사망", "생활자금", "비용")

# 우체국 상해보험 상품(src/postlife/site/screen.py 의 PRODUCT_LINES 에서 보종이 상해보험인 우체국 상품)을 기준 종형으로 화면에 올릴지.
# 2026-12-22 에 켰다: 상해보험 기준 종형을 고르면 인수기준 비교 탭, 고객군과 시장 탭, 전체 요약, 비교 요약지가 보종에 맞는 내용을
# 보이도록 고친 화면 코드(PR 37, 지시서 66번)를 머지했다. 그 전에는 화면 코드가 보종을 구분하지 않아 꺼 두었다(2026-12-14 결정).
# 끄면 우체국 상해보험 상품을 화면 비교에서 빼고(screen.excluded) 기준 종형은 건강보험 종형만 남는다. 비교 상대를 고를 때 보종을
# 맞추는 규칙(compare.peers)은 켜고 끄는 것과 관계없이 늘 적용한다.
# 건강보험 기준 종형만 있는 화면은 SCREEN_ORGS, SCREEN_GROUPS 와 같은 방식으로 화면 자료를 만드는 명령에 --injury-bases off 를 주어
# 저장소 밖에 만든다(기본과 다른 값의 자료는 커밋되는 자리에 쓰지 않는다. proto_src/console4/API.md 의 "상해보험 기준 종형과 보종").
SCREEN_INJURY_BASES = True

# 분석 화면 자료(cover.json)에 같은 보장금액 기준 월 보험료(같은보장금액보험료)를 실을지. 2026-12-02 실무자 의견("보험료 비교는 빼고
# 보장금액으로 비교")으로 끈다. 계산(src/postlife/site/premium.py)과 적재 경로(scripts/load_premiums.py)는 보관한다
SCREEN_PREMIUM = False

# 상급종합병원 급부끼리 짝지어 비교하는 규칙(insights 의 S3)을 화면 자료에 적용할지. 2026-12-31 에 끈 상태로 둔다(권고로 정함, 실무자 미확인): 그렇게 비교한
# 건은 비교쌍 기록의 새 키 rp 에 비교한 두 급부를 담는데, 화면 코드가 아직 rp 를 읽지 않아 셀의 대표 급부와 비교 항목의 값이 서로 다른 급부에서 나온 것으로
# 보인다. 화면 코드가 rp 를 읽게 된 뒤에 켠다. 끄면 짝지을 급부가 있는 비교 건은 대표 급부의 보장 범위 한정이 달라 비교하지 않은 판정 보류로 남는다
# (단순 비교 불가의 보장 범위 상이로 분류하지 않는다. proto_src/console4/API.md 의 "보장 범위 한정 규칙")
SCREEN_TOP_HOSPITAL_PAIRS = False

# 모으는 소식 일곱 가지 (2.2). 값은 판정 모델에 주는 설명이다.
CATEGORIES = {
    "배타적사용권": "생명보험협회나 손해보험협회 신상품심의위원회에서 배타적 사용권을 신청했거나 받았다는 소식",
    "신담보출시": "새 보험상품, 새 특약, 새 담보를 출시했다는 소식",
    "상품개정": "기존 상품의 보장 내용, 보험료, 가입나이, 특약 구성을 바꿨다는 소식",
    "판매중지": "상품이나 특약의 판매를 중단하거나 절판한다는 소식",
    "간편고지완화": "유병자·간편심사 상품의 고지 항목이나 인수 기준을 완화했다는 소식",
    "한도한시상향": "가입금액 한도를 기간을 정해 높였거나 다시 낮췄다는 소식",
    "제도변화": "금융당국 규제, 감독규정, 표준약관, 질병분류 개정처럼 여러 회사에 영향을 주는 제도 소식",
}
NOT_APPLICABLE = "해당없음"
EXCLUDED_TOPICS = "자동차보험, 퇴직연금, 변액보험, 인사, 실적, 사회공헌, 경품 행사, 광고 모델, 주가"
# 사람의 건강·생명 보장과 무관한 종목. 기획 2.2의 제외 목록에는 없지만 첫 수집에서 섞여 들어와 뺀다.
EXCLUDED_LINES = "반려동물(펫)보험, 여행자보험, 화재·배상책임보험"

TOPIC_PRODUCT = ("배타적사용권", "신담보출시", "상품개정")
TOPIC_UNDERWRITING = ("판매중지", "간편고지완화", "한도한시상향")
TOPIC_ALL = TOPIC_PRODUCT + TOPIC_UNDERWRITING


@dataclass(frozen=True)
class Query:
    orgs: tuple[str, ...]      # 기관코드
    topics: tuple[str, ...]    # 분류유형
    focus: str = ""            # 공통 질의에 덧붙이는 초점
    any_org: bool = False      # 참이면 소식을 19개 기관 가운데 실제 회사에 귀속시킨다


def _pairs(orgs: tuple[str, ...]) -> list[Query]:
    return [Query(orgs, TOPIC_PRODUCT), Query(orgs, TOPIC_UNDERWRITING)]


def _each(codes: list[str]) -> list[Query]:
    return [q for c in codes for q in _pairs((c,))]


# 요일(월=0)별 검색 질의 (4.4). 일요일은 실패 건 재수집과 주간 마감에 쓴다.
DAILY_PLAN: dict[int, list[Query]] = {
    0: _each(["SAMSUNGLIFE", "HANWHALIFE", "KYOBO"]),
    1: _each(["SAMSUNGFIRE", "DB", "KB"]),
    2: _each(["HYUNDAI", "MERITZ", "HANWHAFIRE"]),
    3: _pairs(("SHINHANLIFE", "NHLIFE"))
    + _pairs(("LINA", "TONGYANG"))
    + _pairs(("HEUNGKUKLIFE", "KDBLIFE")),
    4: _pairs(("NHFIRE", "LOTTE"))
    + [Query(("HEUNGKUKFIRE",), TOPIC_ALL)]
    + _pairs(("EPOST",)),
    5: [
        Query(("KLIA",), ("배타적사용권",), "생명보험협회 신상품심의위원회의 배타적 사용권 부여 결과", any_org=True),
        Query(("KNIA",), ("배타적사용권",), "손해보험협회 신상품심의위원회의 배타적 사용권 부여 결과", any_org=True),
        Query(("FSC", "FSS"), ("제도변화",), "건강보험·제3보험 상품, 간편심사보험, 보장 한도에 관한 금융당국의 규제·감독 방침"),
        Query(("COMMON",), ("제도변화",), "보험 표준약관 개정과 한국표준질병사인분류(KCD) 개정이 보험 상품에 주는 영향"),
        Query(("COMMON",), ("판매중지", "한도한시상향"), "보험업계 전반의 절판 마케팅과 가입 한도 경쟁", any_org=True),
    ],
    6: [],
}

PLANNED_CALLS = {0: 6, 1: 6, 2: 6, 3: 6, 4: 5, 5: 5, 6: 0}

# 판정 구간 기본값. 정답셋으로 맞추기 전의 임시값이며 hum_기준값의 판정구간 행이 있으면 그 값을 쓴다.
DEFAULT_THRESHOLDS = {
    "기사선별_통과": 0.70,
    "기사선별_보류": 0.40,
    "중복판정_동일": 0.70,
}

# ---------- 모델별 호출 설정 ----------
# 여기에 없는 모델은 예전과 같은 요청과 재시도를 쓴다(gemini.py의 기본값).
# 상위 모델 값은 2026-11-19에 Gemini API 공식 문서(ai.google.dev가 넘겨 주는 aistudio.google.com/docs)를 보고 정했다.
# 근거 문서: models/gemini-3.8-flash, whats-new-gemini-3.8, thinking(generateContent판), api-reference/generate-content,
# api-errors(generateContent판), troubleshooting.

# generationConfig에 덮어쓸 값. None이면 그 항목을 요청에서 뺀다.
GENERATION = {
    MODEL_SUMMARY: {
        # 문서의 출력 상한은 65,536이고, 사고 토큰도 이 상한 안에 든다("including thought tokens").
        # 예전 8,192는 기본 사고(medium)와 답 JSON이 나눠 써서 JSON이 중간에 끊긴 적이 있다.
        # 65,536이 아니라 절반으로 둔 것은, 답이 끝없이 이어질 때 아래 대기 시간보다 먼저 MAX_TOKENS로 끝나기를 바란 판단이다
        # (이 모델의 출력 속도는 문서로 확인하지 못했다).
        "maxOutputTokens": 32768,
        # 3.8은 low, medium(기본), high만 받는다. minimal은 오류이고 사고를 끌 수 없다.
        # low는 문서에서 "Fewest tokens, lowest latency". 11-19 실행의 상위 모델 실패 8건 중 5건이 시간 초과였다.
        # low와 medium의 추출 품질 차이는 확인하지 못했다. scripts/dev/try_upper_model.py --level 로 견줘 볼 수 있다.
        "thinkingConfig": {"thinkingLevel": "low"},
        # 3.6 Flash 이후 모델은 temperature를 "silently ignored"하고, 문서는 요청에서 지우라고 한다.
        "temperature": None,
    },
}

# 응답이 토큰 상한에 걸려 잘렸다고 보는 finishReason. MAX_TOKENS는 API 참조에 있는 값이다.
# CONTINUATION("per-request token limit"에 닿아 이어 받아야 함)은 문서가 Gemini 4를 두고 설명한 값인데,
# 3.8에서 오는지 확인하지 못해 같이 잘림으로 본다.
TRUNCATED_FINISH = ("MAX_TOKENS", "CONTINUATION")

# 추출 응답이 출력 상한에서 잘렸을 때, 다음 모델로 넘기기 전에 같은 모델로 한 번 더 요청할 출력 상한.
# 상위 모델의 maxOutputTokens(위 GENERATION)와 같은 값이다. 잘린 요청의 출력 상한이 이 값 이상이면 다시 요청하지 않는다.
# 2026-11-25 우체국하나로OK보험 2609 시험 추출에서 가입나이 절(주계약과 특약 18개, 납입기간과 성별 구분)의 답이
# 기본 상한 8,192에서 두 추출 모델 모두 잘렸고, 상위 모델(하루 20회)만 끝까지 답했다.
# 추출 모델이 이 값을 받아들이는지는 문서로 확인하지 못했다. 받아들이지 않아 오류가 나면 지금처럼 다음 모델로 넘어간다.
TRUNCATION_RETRY_MAX_OUTPUT_TOKENS = 32768

# 응답 대기 시간(초). 없으면 90초.
# 상위 모델은 240초에서 끊은 일이 11-19 실행에서 5건 있었고, 그때마다 한 번 더 불러 240초를 두 번 기다렸다.
# 이제 시간 초과 뒤 되풀이하지 않으므로(아래 TIMEOUT_RETRIES), 예전 최악의 경우(240초 두 번)와 같은 480초를 한 번에 기다린다.
# 실행 전체의 최악 시간은 예전과 같다(EXTRACT_ESCALATIONS_PER_RUN 12회 × 480초). 504 오류에 대한 문서 권고도
# "Set a larger 'timeout'"이다.
TIMEOUT = {MODEL_SUMMARY: 480.0}

# 시간 초과나 연결 끊김으로 응답을 받지 못했을 때 같은 호출을 다시 하는 횟수. 없으면 1(첫 시도에서만 한 번 더).
# 상위 모델은 서버가 끝까지 처리해 하루 한도(20회)를 쓰는 것으로 보여(사용량 화면에 호출과 토큰이 잡힘) 되풀이하지 않는다.
TIMEOUT_RETRIES = {MODEL_SUMMARY: 0}

# 재시도 대기(초). 숫자 하나면 그 값의 1배, 2배, ... 를 max_retries번 기다린다(없으면 8초씩 늘림).
# 목록이면 그 간격대로 목록 길이만큼만 다시 부른다.
# 상위 모델: 문서는 503(UNAVAILABLE)에 지수적으로 늘리는 대기를 권하고, 공식 SDK의 최대 대기가 60초다.
# 지금 쓰던 30초, 60초가 그 안에 있어 그대로 둔다. 11-19의 503 세 건은 이 간격으로도 모두 실패했는데,
# 더 오래 기다릴 근거는 문서에 없고, 남은 상위 모델 횟수는 다음 특약에서 다시 쓰인다.
RETRY_WAIT = {MODEL_SUMMARY: (30.0, 60.0)}

# 분당 토큰 한도가 빠듯한 모델. 최근 60초 동안 보낸 입력 토큰(글자 수로 어림)이 이 값을 넘지 않게 호출 전에 기다린다.
# 판정 모델의 한도는 분당 5만 토큰이다. 호출 간격(MIN_INTERVAL)만으로는 못 지킨다: 2026-11-19 사용량 화면에서
# 분당 호출은 14회(한도 200회)인데 분당 토큰 최고값이 79.98K였다. 실패 기록은 없었지만 한도를 넘긴 채 다시 시도로
# 넘어간 것일 수 있어 한도에 여유 10%를 두고 지킨다.
TOKENS_PER_MINUTE = {MODEL_DECIDE: 45_000}
# 요청 본문의 글자 하나를 토큰 몇 개로 어림할지. 한글이 섞인 JSON 본문의 실제 비율은 재 보지 못해 넉넉하게 1로 둔다.
TOKENS_PER_CHAR = 1.0

# 다시 시도할 HTTP 상태. 없으면 gemini.RETRY_STATUS(429, 500, 502, 503, 504).
# 상위 모델은 504를 빼었다. 문서상 504는 서버가 정한 시간 안에 처리를 못 끝낸 것("unable to finish processing
# within the deadline")이라 같은 요청을 되풀이하면 시간과 한도만 더 쓴다.
RETRY_STATUS = {MODEL_SUMMARY: (429, 500, 502, 503)}
