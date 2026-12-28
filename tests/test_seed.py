"""시트에 넣은 기초 자료 초안(data/seed)이 열 정의와 맞는지 확인한다."""
import itertools
import json
from pathlib import Path

from postlife import config
from postlife.site.compare import GROUP_ORDER
from postlife.validate import DICTIONARY_UNIT_MAX, DICTIONARY_UNIT_STEPS, check_rows, dictionary_unit_problem

SEED = Path(__file__).resolve().parents[1] / "data" / "seed"

# 비교 기준 단위(만원). 진단 1,000, 수술 100, 입원과 통원 1(기획 3.3). 치료비는 100이고, 허가치료비(표적, 면역, 양성자)와
# 주요치료비는 1,000이다(docs/progress.md "구현하면서 정한 것" 11번). 항암호르몬약물허가치료비는 확장안 9절 10번대로 100이다.
UNITS = {"진단": 1000.0, "수술": 100.0, "입원": 1.0, "통원": 1.0}
TREATMENT_HIGH = ("주요치료비", "표적항암약물허가치료비", "면역항암약물허가치료비", "항암양성자·중입자방사선치료비")
# 확장안(docs/proposals/표준담보사전_확장안.md) 13절 2번이 정한 예외: 1일 1회 정액으로 주는 일당 꼴만 담아 1만 원
UNIT_EXCEPTIONS = {"STD_CV_TX_REHAB": 1.0}
# ID 규칙 STD_대분류_유형_세부의 대분류 머리. 공통보장 뒤의 아홉은 2026-12-02 사전 확장에서 더했다
ID_HEAD = {"암보장": "STD_CA_", "뇌혈관보장": "STD_BR_", "심장보장": "STD_HT_", "뇌심장보장": "STD_CV_", "공통보장": "STD_CM_",
           "특정질병보장": "STD_SD_", "치매간병보장": "STD_DM_", "상해보장": "STD_IJ_", "장해보장": "STD_DS_", "사망보장": "STD_DT_",
           "어린이보장": "STD_KD_", "임신출산보장": "STD_MT_", "치아보장": "STD_DN_", "비용배상보장": "STD_CL_"}
# 2026-12-02 사전 확장 전의 87행(ID와 값을 바꾸지 않는다). 확장한 담보는 88행째부터다. 2026-12-15 사전 보완(사용자 승인)의 17행은
# 확장 구역 안에서 같은 대분류, 중분류의 이웃 담보 뒤에 넣었다(시트에는 사전 동기화가 끝에 붙인다. 주간 마감 자료는 ID 차례다).
# 2026-12-22 사전 보완(사용자 승인)의 2행과 2026-12-28 사전 보완(사용자 승인)의 29행도 같은 방식이다
OLD_ROWS = 87
NEW_ROWS = 329 + 17 + 2 + 29
# 정의 시드에서 대표선정이나 정의를 적은 기존 87행의 담보: 2026-12-02~03 의 8개와 2026-12-15 정의 보완의 중환자실 치료비
OLD_NOTES = 9


def load(tab):
    return [json.loads(l) for l in (SEED / f"{tab}.jsonl").read_text(encoding="utf-8").splitlines() if l]


def test_seed_rows_follow_schema():
    for tab in ("hum_표준담보사전", "hum_표준질병군", "hum_기준값"):
        assert check_rows(tab, load(tab)) == {}, tab


def expected_unit(row):
    if row["표준담보ID"] in UNIT_EXCEPTIONS:
        return UNIT_EXCEPTIONS[row["표준담보ID"]]
    if row["급부유형"] == "치료":
        return 1000.0 if row["표준담보명"].endswith(TREATMENT_HIGH) else 100.0
    return UNITS[row["급부유형"]]


def test_dictionary_size_and_units():
    rows = load("hum_표준담보사전")
    # 2026-12-02 사전 확장(재해와 상해, 사망, 장해까지 전 담보): 87행에서 416행. 그 전의 상한 100개(확장안 9절 3번)는 이 결정으로 풀었다.
    # 2026-12-15 사전 보완(타사 상해 상품 적재 뒤 사전 보완안, 사용자 승인)으로 17행을 더해 433행,
    # 2026-12-22 사전 보완(메리츠화재 개정 문서의 새 급부, 사용자 승인)으로 2행을 더해 435행,
    # 2026-12-28 사전 보완(새로 적재한 회사들의 검수 대기 행, 사용자 승인)으로 29행을 더해 464행
    assert len(rows) == OLD_ROWS + NEW_ROWS == 464
    old = rows[:OLD_ROWS]
    wrong = {r["표준담보ID"]: r["비교기준단위만원"] for r in old if r["비교기준단위만원"] != expected_unit(r)}
    assert wrong == {}
    assert all(r["급부유형"] == "치료" for r in old if r["표준담보ID"] in UNIT_EXCEPTIONS)
    # 1, 10, 100, 1,000 가운데 하나이고 급부유형의 상한을 넘지 않는다(확장안 6차 4.3절). 정의는 셀 수정 도구와 같은 것을 쓴다
    assert set(DICTIONARY_UNIT_STEPS) == {1.0, 10.0, 100.0, 1000.0} and set(DICTIONARY_UNIT_MAX) == {r["급부유형"] for r in rows}
    problems = {r["표준담보ID"]: dictionary_unit_problem(r["급부유형"], r["비교기준단위만원"]) for r in rows}
    assert {sid: why for sid, why in problems.items() if why} == {}


def test_expansion_keeps_the_old_rows():
    """기존 87행은 주간 마감 자료(시트)의 사전과 ID와 값이 같고 시드의 앞에 그대로 있다. 새 행은 뒤에 붙였다.
    시트에 새 행을 올린 뒤에도(주간 마감 자료가 416행) 기존 87행의 비교는 그대로 성립한다."""
    rows = load("hum_표준담보사전")
    snapshot = SEED.parent / "snapshot" / "hum_표준담보사전.jsonl"
    if snapshot.exists():
        sheet = {r["표준담보ID"]: r for r in (json.loads(l) for l in snapshot.read_text(encoding="utf-8").splitlines() if l)}
        old = {r["표준담보ID"]: r for r in rows[:OLD_ROWS]}
        assert set(old) <= set(sheet)
        assert [sid for sid in old if sheet[sid] != old[sid]] == []
    ids = [r["표준담보ID"] for r in rows]
    assert len(ids) == len(set(ids))
    assert sum(1 for r in rows if r["사용여부"] is False) == 1      # 쓰지 않는 담보는 심혈관질환 진단비 하나


def test_definition_seed_matches_the_dictionary():
    """담보 정의 시드(data/seed/표준담보_정의.jsonl, 시트에 올리지 않음): 새 담보 377개(2026-12-02 의 329개, 2026-12-15 의 17개,
    2026-12-22 의 2개, 2026-12-28 의 29개)와 기존 담보 9개(대표선정을 적은 질병 수술비, 상해 수술비, 2026-12-02 4차 보완에서 재해우선을 준 창상봉합술 치료비, 2026-12-03 5차
    보완에서 질병우선을 준 입원일당 다섯: 중환자실, 간호·간병통합서비스, 간병인 사용, 1인실, 2~3인실. 2026-12-15 정의 보완에서 정의를
    적은 중환자실 치료비)."""
    from postlife import std_notes
    from postlife.site import rep
    rows = load("hum_표준담보사전")
    by_id = {r["표준담보ID"]: r for r in rows}
    notes = std_notes.read()
    assert [tuple(n) for n in notes] == [std_notes.FIELDS] * len(notes)
    ids = [n["표준담보ID"] for n in notes]
    assert len(ids) == len(set(ids)) == NEW_ROWS + OLD_NOTES
    rules = {n["표준담보ID"]: n["대표규칙"] for n in notes}
    assert rules["STD_CM_TX_SUTURE"] == rep.RULE_INJURY
    disease_first = ("STD_CM_HOSP_ICU", "STD_CM_HOSP_NURSING_SVC", "STD_CM_HOSP_CAREGIVER", "STD_CM_HOSP_PRIVATE",
                     "STD_CM_HOSP_SEMIPRIVATE")
    assert [rules[s] for s in disease_first] == [rep.RULE_DISEASE] * 5
    # 기존 담보의 행은 시드 앞에 모여 있다(새 담보의 행은 그 뒤)
    old_ids = {r["표준담보ID"] for r in rows[:OLD_ROWS]}
    assert [i for i in ids if i in old_ids] == ids[:OLD_NOTES]
    assert set(r["표준담보ID"] for r in rows[OLD_ROWS:]) <= set(ids)
    assert [n["표준담보ID"] for n in notes if n["표준담보명"] != by_id[n["표준담보ID"]]["표준담보명"]] == []
    assert {n["대표규칙"] for n in notes} <= set(rep.RULES)
    assert all(isinstance(n["금액비교"], bool) and n["정의"].strip() for n in notes)
    # 정의는 우리가 쓴 글이다. 따옴표로 원문을 길게 옮긴 곳이 없다(따옴표 안은 상품이나 급부 이름만)
    import re
    quoted = [q for n in notes for q in re.findall(r"[\'\"“‘「]([^\'\"”’」]+)[\'\"”’」]", n["정의"])]
    assert [q for q in quoted if len(q) > 30] == []


def test_dictionary_groups_ids_and_names():
    rows = load("hum_표준담보사전")
    # 화면 3은 GROUP_ORDER 순서로 대분류를 보인다. 뇌심장보장은 심장보장 다음이다(확장안 9절 2번)
    assert {r["보장대분류"] for r in rows} <= set(GROUP_ORDER)
    assert GROUP_ORDER.index("뇌심장보장") == GROUP_ORDER.index("심장보장") + 1
    assert len(GROUP_ORDER) == 14 and set(GROUP_ORDER) == set(ID_HEAD)
    # 기존 87행은 앞의 다섯 대분류 차례로, 확장 구역(2026-12-02 의 329행, 2026-12-15 의 17행, 2026-12-22 의 2행, 2026-12-28 의 29행)은
    # 14개 대분류 차례로 묶여 있다
    assert [k for k, _ in itertools.groupby(r["보장대분류"] for r in rows[:OLD_ROWS])] == GROUP_ORDER[:5]
    assert [k for k, _ in itertools.groupby(r["보장대분류"] for r in rows[OLD_ROWS:])] == GROUP_ORDER
    assert [r["표준담보ID"] for r in rows if not r["표준담보ID"].startswith(ID_HEAD[r["보장대분류"]])] == []
    # 판정 문항은 표준담보명을 선택지 이름으로 쓰므로 이름이 겹치면 답을 사전 행으로 되돌릴 수 없다
    names = [r["표준담보명"] for r in rows]
    assert len(names) == len(set(names))
    # 심혈관질환 진단비는 이름을 두고 쓰지 않는다(확장안 9절 15번)
    assert {r["표준담보ID"]: r["사용여부"] for r in rows}["STD_HT_DX_CARDIO"] is False


def test_thresholds_used_by_code_exist_in_seed():
    keys = {r["기준키"] for r in load("hum_기준값") if r["기준분류"] == "판정구간"}
    assert set(config.DEFAULT_THRESHOLDS) <= keys


def test_disease_ranges_are_ordered():
    for r in load("hum_표준질병군"):
        assert r["시작코드"] <= r["끝코드"]


# 2026-12-15 사전 보완(타사 상해 상품 세 개를 적재한 뒤의 사전 보완안, 사용자 승인)으로 더한 담보 17개
ADDED_1215 = ("STD_DS_INJURY_TRAFFIC_50", "STD_DS_INJURY_TRAFFIC_80", "STD_DS_INJURY_ARM_HAND", "STD_IJ_TX_KOREAN_MED",
              "STD_IJ_TX_KOREAN_MED_AUTO", "STD_IJ_DX_AUTO_WEEKS", "STD_IJ_TX_DENTAL", "STD_IJ_DX_PTSD", "STD_CM_TX_CRITICAL4",
              "STD_SD_DX_EPICONDYLITIS", "STD_SD_DX_CRPS", "STD_CM_SURG_EYE_ALL", "STD_CM_SURG_VDT", "STD_CA_TX_MULTI_SMALL",
              "STD_CA_DX_RECUR_SMALL", "STD_CM_TX_CARTILAGE", "STD_CA_HOSP_OUT_INTEGRATED")


def test_dictionary_additions_1215():
    """2026-12-15 사전 보완: 새 담보 17개는 확장 구역(88행째부터)에 있고 정의가 있다. 금액 비교를 하지 않는 담보는 한방치료 둘,
    진단 주수별 자동차사고 진단비, 암 입통원일당(통합)이다. 기존 담보의 정의 보완(상해사망과 상해 후유장해의 일반상해 문장, 권역외상센터의
    중등증 이상 외상, 범위를 좁힌 교통상해 행)이 들어 있다."""
    from postlife import std_notes
    rows = load("hum_표준담보사전")
    ids = [r["표준담보ID"] for r in rows]
    assert set(ADDED_1215) <= set(ids[OLD_ROWS:]) and len(set(ADDED_1215)) == 17
    notes = {n["표준담보ID"]: n for n in std_notes.read()}
    assert all(notes[s]["출처"].startswith("사전 보완안(2026-12-14 제안, 2026-12-15 승인)") for s in ADDED_1215)
    assert sorted(s for s in ADDED_1215 if not notes[s]["금액비교"]) == sorted(
        ["STD_IJ_TX_KOREAN_MED", "STD_IJ_TX_KOREAN_MED_AUTO", "STD_IJ_DX_AUTO_WEEKS", "STD_CA_HOSP_OUT_INTEGRATED"])
    assert "범위를 원문으로 확인하기 전까지 대기로 둔다" not in notes["STD_DT_INJURY"]["정의"] + notes["STD_DS_INJURY"]["정의"]
    assert "교통상해를 빼지 않은 상해 전체임을 확인하면 여기에 넣는다" in notes["STD_DT_INJURY"]["정의"]
    assert "중등증 이상 외상" in notes["STD_IJ_TX_TRAUMA_CENTER"]["정의"]
    for sid in ("STD_DT_INJURY_TRAFFIC", "STD_IJ_HOSP_TRAFFIC", "STD_IJ_SURG_TRAFFIC", "STD_IJ_DX_FRACTURE_TRAFFIC",
                "STD_CM_EXAM_IMAGING", "STD_CM_TX_ICU", "STD_CM_TX_REHAB"):
        assert "정의 보완(2026-12-15 사전 보완안)" in notes[sid]["출처"], sid


# 2026-12-22 사전 보완(메리츠화재 개정 문서의 새 급부, 사용자 승인)으로 더한 담보 2개
ADDED_1222 = ("STD_CM_TX_HOSP_DISEASE_ANNUAL", "STD_CM_TX_HOSP_INJURY_ANNUAL")


def test_dictionary_additions_1222():
    """2026-12-22 사전 보완: 입원일수에 비례하지 않는 연간 정액 입원치료비라 급부유형은 입원(1일당 금액)이 아니라 치료다. 질병, 상해 구분과
    병원 등급마다 가입금액의 3~100%라서 금액 비교를 하지 않고, 비교 단위는 가장 낮은 3%에서도 필요 가입금액이 5천만 원 이하인 가장 큰
    값(100만 원)이다."""
    from postlife import std_notes
    by_id = {r["표준담보ID"]: r for r in load("hum_표준담보사전")[OLD_ROWS:]}
    notes = {n["표준담보ID"]: n for n in std_notes.read()}
    for sid, name in zip(ADDED_1222, ("질병 입원치료비(연간 정액)", "상해 입원치료비(연간 정액)")):
        assert by_id[sid] == {"표준담보ID": sid, "보장대분류": "공통보장", "보장중분류": "치료비", "표준담보명": name, "급부유형": "치료",
                              "비교기준단위만원": 100.0, "사용여부": True}
        assert notes[sid]["금액비교"] is False and notes[sid]["출처"] == "사전 보완(2026-12-22 사용자 승인)"
    assert max(u for u in DICTIONARY_UNIT_STEPS if u / 0.03 <= 5000) == 100.0


# 2026-12-28 사전 보완(새로 적재한 회사들의 검수 대기 행, 사용자 승인)으로 더한 담보 29개
ADDED_1228 = ("STD_CA_TX_CART", "STD_CM_DX_MAJOR3", "STD_CM_HOSP_WARD45", "STD_SD_DX_PNEUMONIA_ALL", "STD_SD_DX_LUNG_EARLY",
              "STD_SD_DX_ASTHMA", "STD_SD_DX_CATARACT", "STD_SD_DX_RETINA", "STD_SD_DX_MENTAL", "STD_SD_DX_VARICOSE",
              "STD_SD_DX_BENIGN_SITE", "STD_SD_DX_APNEA", "STD_SD_DX_CNS_INFLAM", "STD_SD_DX_HEMIPLEGIA", "STD_SD_TX_LKL_MAJOR",
              "STD_SD_TX_OBESITY", "STD_SD_HOSP_MENTAL", "STD_SD_OUT_MENTAL", "STD_DM_DX_LTC_1TO3", "STD_DM_DX_LTC_1",
              "STD_DM_SVC_FACILITY_ANY", "STD_DM_SVC_HOME_ANY", "STD_DM_SVC_DAYNIGHT_ANY", "STD_DM_TX_INTEGRATED", "STD_IJ_DX_TOOTH",
              "STD_IJ_DX_EYE", "STD_DS_DISABLED_REG", "STD_DS_ANY_80", "STD_DS_LIVING_DISEASE")


def test_dictionary_additions_1228():
    """2026-12-28 사전 보완: 새 담보 29개는 확장 구역에 있고 정의가 있다. 금액 비교를 하지 않는 담보는 묶은 질병이나 장애, 치료 항목, 지급 주기가
    급부마다 다른 여섯이다. 관계로 이어진 담보는 비교 단위가 같다(장기요양 진단비, 치매 한정 지원금, 폐렴, 만성폐질환, 카티와 항암약물치료, 합산 후유장해).
    심장병 합병증 담보는 약관 분류표를 확인한 뒤 정하기로 해 더하지 않았다."""
    from postlife import std_notes
    from postlife.site import relations, rep
    rows = load("hum_표준담보사전")
    by_id = {r["표준담보ID"]: r for r in rows}
    assert set(ADDED_1228) <= {r["표준담보ID"] for r in rows[OLD_ROWS:]} and len(set(ADDED_1228)) == 29
    assert "STD_HT_DX_OTHER" not in by_id
    assert all(by_id[s]["사용여부"] is True for s in ADDED_1228)
    notes = {n["표준담보ID"]: n for n in std_notes.read()}
    assert {notes[s]["출처"] for s in ADDED_1228} == {"사전 보완(2026-12-28 사용자 승인)"}
    assert sorted(s for s in ADDED_1228 if not notes[s]["금액비교"]) == sorted(
        ["STD_CM_DX_MAJOR3", "STD_DS_DISABLED_REG", "STD_SD_TX_LKL_MAJOR", "STD_SD_TX_OBESITY", "STD_DM_TX_INTEGRATED",
         "STD_DS_LIVING_DISEASE"])
    assert [s for s in ADDED_1228 if notes[s]["대표규칙"] != rep.RULE_DEFAULT] == ["STD_CM_HOSP_WARD45"]
    assert notes["STD_CM_HOSP_WARD45"]["대표규칙"] == rep.RULE_DISEASE
    linked = [r for r in relations.load_relations().rows if {r["넓은담보ID"], r["좁은담보ID"]} & set(ADDED_1228)]
    assert len(linked) == 12
    assert [r for r in linked if by_id[r["넓은담보ID"]]["비교기준단위만원"] != by_id[r["좁은담보ID"]]["비교기준단위만원"]] == []


def test_definitions_1228_boundaries():
    """2026-12-28 정의 보완 16개: 새 담보와의 경계를 기존 담보 쪽에도 적고, 인지지원등급만 주는 급부는 치매 담보에 둔다(치매 환자에게만 나오는
    등급). 특정전염병 치료비는 지급사유를 확인해 법정감염병 진단비에 넣는다."""
    from postlife import std_notes
    notes = {n["표준담보ID"]: n for n in std_notes.read()}
    fixed = {sid for sid, n in notes.items() if n["출처"].endswith("정의 보완(2026-12-28 사전 보완)")}
    assert fixed == {"STD_DS_LIVING", "STD_SD_DX_INFECTION", "STD_SD_DX_PNEUMONIA", "STD_SD_DX_LUNG", "STD_DM_DX_LTC", "STD_DM_SVC_FACILITY",
                     "STD_DM_SVC_HOME", "STD_DM_SVC_DAYNIGHT", "STD_DS_ANY_50", "STD_CM_HOSP_MAJOR", "STD_IJ_DX_FRACTURE",
                     "STD_CM_TX_INTEGRATED", "STD_SD_DX_DIABETES_COMP", "STD_SD_SURG_BARIATRIC", "STD_SD_SURG_LKL", "STD_IJ_DX_BURN_SEVERE"}
    for kind in ("FACILITY", "HOME", "DAYNIGHT"):
        assert "인지지원등급만 주는 급부도 넣는다" in notes[f"STD_DM_SVC_{kind}"]["정의"]
        assert "인지지원등급만 주면 치매 장기요양" in notes[f"STD_DM_SVC_{kind}_ANY"]["정의"]
    major3 = notes["STD_CM_DX_MAJOR3"]["정의"]
    assert "6대질병" not in major3 and "뇌와 심장의 범위가 좁은 급부는 구성을 확인한 뒤 정한다" in major3
