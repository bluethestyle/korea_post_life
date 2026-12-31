"""표준담보 관계 시드(data/seed/표준담보_관계.jsonl)와 덮임 네 갈래(site/relations.py)."""
import json
from pathlib import Path

import pytest

from postlife.site import relations as R

ROOT = Path(__file__).resolve().parents[1]
SEED = ROOT / "data" / "seed"
PROPOSAL = ROOT / "data" / "proposals" / "표준담보_관계_두판독.jsonl"
MOVED = ROOT / "data" / "proposals" / "표준담보_관계_이동후.jsonl"
ADDED_1215 = ROOT / "data" / "proposals" / "표준담보_관계_사전보완_20261215.jsonl"
ADDED_1223 = ROOT / "data" / "proposals" / "표준담보_관계_정위적방사선_20261223.jsonl"
ADDED_1224 = ROOT / "data" / "proposals" / "표준담보_관계_일반사망_20261224.jsonl"
ADDED_1228 = ROOT / "data" / "proposals" / "표준담보_관계_사전보완_20261228.jsonl"
ADDED_1229 = ROOT / "data" / "proposals" / "표준담보_관계_20개기관_20261229.jsonl"
ADDED_1230 = ROOT / "data" / "proposals" / "표준담보_관계_사전보완_20261230.jsonl"
ADDED_1230_2DX = ROOT / "data" / "proposals" / "표준담보_관계_2대질병진단_20261230.jsonl"


def read(path):
    return [json.loads(l) for l in Path(path).read_text(encoding="utf-8").splitlines() if l.strip()]


def before_1230(seed):
    """2026-12-30 사전 보완(권고로 정함, 실무자 미확인)과 2대질병 진단비(3행)로 끝에 더한 관계를 뺀 것."""
    added = [{k: r[k] for k in R.FIELDS} for r in read(ADDED_1230) + read(ADDED_1230_2DX)]
    assert len(added) == 14 + 3 and seed[-len(added):] == added
    return seed[:-len(added)]


def before_1229(seed):
    """2026-12-29 보완 6행(권고로 정함, 실무자 미확인) 앞의 관계 자료: 추가한 4행을 빼고, 포함에서 통합으로 바꾼 종별 수술비 2행을 되돌린 것."""
    seed = before_1230(seed)
    fixes = read(ADDED_1229)
    added = [{k: r[k] for k in R.FIELDS} for r in fixes if r["변경"] == "추가"]
    changed = {(r["넓은담보ID"], r["좁은담보ID"]) for r in fixes if r["변경"] == "종류 변경"}
    assert (len(added), len(changed)) == (4, 2) and seed[-4:] == added
    assert {r["관계"] for r in seed if (r["넓은담보ID"], r["좁은담보ID"]) in changed} == {R.UNION}
    return [{**r, "관계": R.INCLUDE} if (r["넓은담보ID"], r["좁은담보ID"]) in changed else r for r in seed[:-4]]


def rel(kind, wide, narrow):
    return {"관계": kind, "넓은담보ID": wide, "넓은담보": None, "좁은담보ID": narrow, "좁은담보": None}


# ---------- 시드 ----------
def test_seed_is_the_two_readings_with_ids_from_the_dictionary():
    dictionary = read(SEED / "hum_표준담보사전.jsonl")
    seed = read(R.RELATIONS_PATH)
    assert R.RELATIONS_PATH == SEED / "표준담보_관계.jsonl"
    # 두 판독 의견의 행 뒤에, 매핑 이동 뒤에만 성립하던 관계 2행(표준담보_관계_이동후.jsonl)을 붙였다(2026-12-03). 그 뒤에 2026-12-15
    # 사전 보완(사용자 승인)의 관계 14행(포함 6, 통합 8. 표준담보_관계_사전보완_20261215.jsonl)을, 2026-12-23 에
    # 공시 문서를 확인한 1행(항암방사선치료비 ⊃ 항암 정위적방사선치료비. 표준담보_관계_정위적방사선_20261223.jsonl)을, 2026-12-24 에
    # 사용자 결정으로 2행(일반사망보험금 ⊃ 상해사망보험금, 질병사망보험금. 표준담보_관계_일반사망_20261224.jsonl)을, 2026-12-28
    # 사전 보완(사용자 승인)의 12행(모두 포함. 표준담보_관계_사전보완_20261228.jsonl)을 붙였다. 2026-12-29 에는 4행을 더하고 2행의 관계를
    # 포함에서 통합으로 바꿨다(권고로 정함, 실무자 미확인. 표준담보_관계_20개기관_20261229.jsonl). 2026-12-30 사전 보완의 14행(포함 9, 통합 5.
    # 권고로 정함, 실무자 미확인. 표준담보_관계_사전보완_20261230.jsonl)과 2대질병 진단비의 3행(포함 1, 통합 2.
    # 표준담보_관계_2대질병진단_20261230.jsonl)을 그 뒤에 붙였다
    assert before_1229(seed) == (R.rows_from_names(read(PROPOSAL), dictionary) + R.rows_from_names(read(MOVED), dictionary)
                    + R.rows_from_names(read(ADDED_1215), dictionary) + R.rows_from_names(read(ADDED_1223), dictionary)
                    + R.rows_from_names(read(ADDED_1224), dictionary) + R.rows_from_names(read(ADDED_1228), dictionary))
    # 32행에 2026-12-02 사전 확장(6차 확정안)의 83행(포함 63, 통합 20)과 2026-12-03 의 2행(포함), 2026-12-15 의 14행, 2026-12-23 의 1행,
    # 2026-12-24 의 2행, 2026-12-28 의 12행, 2026-12-29 의 4행, 2026-12-30 의 14행과 3행을 더했다
    assert len(seed) == 32 + 83 + 2 + 14 + 1 + 2 + 12 + 4 + 14 + 3
    assert all(tuple(r) == R.FIELDS for r in seed)
    assert {r["관계"] for r in seed} == {"포함", "통합"}
    relations = R.load_relations()
    assert len(relations) == 167
    assert relations.check(dictionary) == []
    # 사전에서 쓰는 담보만 잇는다
    used = {r["표준담보ID"] for r in dictionary if r["사용여부"]}
    assert {r[k] for r in seed for k in ("넓은담보ID", "좁은담보ID")} <= used
    # 같은 관계, 같은 두 담보가 두 번 나오지 않는다(고리는 Relations 가 막는다)
    pairs = [(r["넓은담보ID"], r["좁은담보ID"]) for r in seed]
    assert len(pairs) == len(set(pairs)) and len({(b, a) for a, b in pairs} & set(pairs)) == 0


def test_relations_after_the_move_are_in_the_seed():
    """이동(종별 수술비의 원인별 행을 상해 수술비, 질병 수술비로 옮김) 뒤에만 성립하는 관계 둘(data/proposals/표준담보_관계_이동후.jsonl).
    2026-12-03 표준담보 매핑을 새 사전으로 옮긴 뒤 시드의 끝에 넣었다. 제안 파일은 출처와 이유를 남기려고 둔다."""
    dictionary = read(SEED / "hum_표준담보사전.jsonl")
    later = read(MOVED)
    assert [(r["넓은담보ID"], r["좁은담보ID"]) for r in later] == [("STD_CM_SURG_GRADE", "STD_CM_SURG_DISEASE"),
                                                                ("STD_CM_SURG_GRADE", "STD_CM_SURG_INJURY")]
    assert [{k: r[k] for k in ("관계", "넓은담보", "좁은담보")} for r in later] == \
        [{k: r[k] for k in ("관계", "넓은담보", "좁은담보")} for r in R.rows_from_names(later, dictionary)]
    # 2026-12-29 에 이 두 행의 관계를 통합으로 바꿨다. 바꾸기 전 행과 비교한다
    seed = before_1229(read(R.RELATIONS_PATH))
    tail = len(read(ADDED_1215)) + len(read(ADDED_1223)) + len(read(ADDED_1224)) + len(read(ADDED_1228))
    assert seed[-2 - tail:len(seed) - tail] == [{k: r[k] for k in R.FIELDS} for r in later]
    # 두 판독 의견의 행과 겹치지 않는다(고리와 겹침은 Relations 가 막는다)
    pairs = {(r["넓은담보ID"], r["좁은담보ID"]) for r in later}
    assert not (pairs & {(r["넓은담보ID"], r["좁은담보ID"]) for r in seed[:-2 - tail]})
    assert R.load_relations().check(dictionary) == []


def test_stereotactic_radiation_is_covered_by_general_radiation():
    """항암 정위적방사선치료는 항암방사선치료 가운데 하나다(2026-12-23 공시 문서 확인). 항암방사선치료비나 그것을 부분으로 둔 통합 담보를
    가진 종형은 정위적방사선 담보가 따로 없어도 그 치료를 보장하는 것으로 보고, 거꾸로는 덮지 않는다."""
    r = R.load_relations()
    for held in ("STD_CA_TX_RADIO", "STD_CA_TX_CHEMORADIO"):
        assert r.cover("STD_CA_TX_STEREO", {held}) == R.Cover(R.BROADER, (held,))
    assert r.cover("STD_CA_TX_STEREO", {"STD_CA_TX_PARTICLE", "STD_CA_TX_RADIO_TARGET"}).kind == R.NONE
    back = r.cover("STD_CA_TX_RADIO", {"STD_CA_TX_STEREO"})
    assert (back.kind, back.narrower) == (R.NONE, ("STD_CA_TX_STEREO",))


def test_general_death_covers_every_cause_of_death():
    """원인을 가리지 않는 일반사망보험금은 상해사망과 질병사망, 그 아래 담보(교통재해, 교통재해 외 재해, 3대질병, 2대질병, 암 사망)를 모두 덮는다
    (2026-12-24 사용자 결정). 원인별 사망 담보는 일반사망을 덮지 않는다(상해사망과 질병사망을 모두 가져도 포함 관계라 덮지 않고 좁은 담보로
    적는다)."""
    r = R.load_relations()
    below = {"STD_DT_INJURY", "STD_DT_INJURY_TRAFFIC", "STD_DT_INJURY_NONTRAFFIC", "STD_DT_DISEASE", "STD_DT_DISEASE3", "STD_DT_CANCER",
             "STD_DT_DISEASE2"}
    assert r.descendants("STD_DT_GENERAL") == below and r.ancestors("STD_DT_GENERAL") == set()
    for sid in below:
        assert r.cover(sid, {"STD_DT_GENERAL"}) == R.Cover(R.BROADER, ("STD_DT_GENERAL",)), sid
    back = r.cover("STD_DT_GENERAL", {"STD_DT_INJURY", "STD_DT_DISEASE"})
    assert (back.kind, back.narrower) == (R.NONE, ("STD_DT_DISEASE", "STD_DT_INJURY"))


def test_dictionary_supplement_1228_relations():
    """2026-12-28 사전 보완의 관계: 장기요양 진단비는 등급 범위가 넓은 쪽이 좁은 쪽을 차례로 덮고, 원인을 가리지 않는 지원금과 합산 후유장해는
    치매 한정, 원인별 담보를 덮는다. 거꾸로는 덮지 않는다. 3대질병 진단비(통합)는 관계를 두지 않아 각 질병의 진단비를 덮지도, 각 질병의 진단비로
    덮이지도 않는다(뇌와 심장의 범위가 좁은 급부가 들어와도 부분 담보 전체를 가진 것으로 계산하지 않는다)."""
    r = R.load_relations()
    chain = ["STD_DM_DX_LTC_1TO4", "STD_DM_DX_LTC_1TO3", "STD_DM_DX_LTC_SEVERE", "STD_DM_DX_LTC_1"]
    for i, wide in enumerate(chain):
        for narrow in chain[i + 1:]:
            assert r.cover(narrow, {wide}) == R.Cover(R.BROADER, (wide,)), (wide, narrow)
            assert r.cover(wide, {narrow}).kind == R.NONE, (wide, narrow)
    pairs = [("STD_CA_TX_CHEMO", "STD_CA_TX_CART"), ("STD_SD_DX_PNEUMONIA_ALL", "STD_SD_DX_PNEUMONIA_SEVERE"),
             ("STD_SD_DX_LUNG_EARLY", "STD_SD_DX_LUNG"), ("STD_DM_SVC_FACILITY_ANY", "STD_DM_SVC_FACILITY"),
             ("STD_DM_SVC_HOME_ANY", "STD_DM_SVC_HOME"), ("STD_DM_SVC_DAYNIGHT_ANY", "STD_DM_SVC_DAYNIGHT"),
             ("STD_DS_ANY_50", "STD_DS_INJURY_80"), ("STD_DS_ANY_80", "STD_DS_DISEASE_80")]
    for wide, narrow in pairs:
        assert r.cover(narrow, {wide}).kind == R.BROADER and r.cover(wide, {narrow}).kind == R.NONE, (wide, narrow)
    major3 = "STD_CM_DX_MAJOR3"
    assert major3 not in r.up and major3 not in r.down
    parts = {"STD_CA_DX_GENERAL", "STD_BR_DX_CEREBRO", "STD_HT_DX_IHD"}
    assert r.cover(major3, parts).kind == R.NONE and all(r.cover(s, {major3}).kind == R.NONE for s in parts)


def test_relations_1229_hospital_and_graded_surgery_are_covered_by_their_parts():
    """2026-12-29 보완(권고로 정함, 실무자 미확인): 뇌·심장질환 입원일당은 뇌혈관질환, 심장질환 입원일당의 통합 담보이고, 종별 수술비는 질병,
    상해 수술비의 통합 담보다. 둘을 모두 가지면 덮고, 하나만 가지면 일부만 덮은 것으로 적는다. 거꾸로는 통합 담보가 부분 담보를 덮는다."""
    r = R.load_relations()
    for whole, parts in (("STD_CV_HOSP", ("STD_BR_HOSP", "STD_HT_HOSP")),
                         ("STD_CM_SURG_GRADE", ("STD_CM_SURG_DISEASE", "STD_CM_SURG_INJURY"))):
        c = r.cover(whole, parts)
        assert (c.kind, set(c.via), c.partial) == (R.PARTS, set(parts), False), whole
        half = r.cover(whole, parts[:1])
        assert (half.kind, half.partial, half.missing) == (R.PARTS, True, parts[1:]), whole
        assert all(r.cover(p, {whole}) == R.Cover(R.BROADER, (whole,)) for p in parts)
    # 2대질병 입원일당(뇌출혈, 급성심근경색증)은 뇌혈관질환과 심장질환 입원일당을 모두 가지면 부분 담보로 덮인다
    c = r.cover("STD_CV_HOSP_2DX", {"STD_BR_HOSP", "STD_HT_HOSP"})
    assert (c.kind, c.partial) == (R.PARTS, False)


def test_relations_1229_arrhythmia_and_tiered_burn():
    """2026-12-29 보완(권고로 정함, 실무자 미확인): 특정심장질환 진단비(통합)는 부정맥 진단비를, 화상 진단비(정도와 부위별 차등)는 화상 진단비를
    덮는다. 거꾸로는 덮지 않고 좁은 담보로 적는다. 심장질환 수술비는 허혈성심장질환 수술비로 덮이지 않는다(범위가 넓다)."""
    r = R.load_relations()
    for wide, narrow in (("STD_HT_DX_SPECIFIC", "STD_HT_DX_ARRHYTHMIA"), ("STD_IJ_DX_BURN_TIER", "STD_IJ_DX_BURN")):
        assert r.cover(narrow, {wide}) == R.Cover(R.BROADER, (wide,))
        back = r.cover(wide, {narrow})
        assert (back.kind, back.narrower) == (R.NONE, (narrow,))
    back = r.cover("STD_HT_SURG", {"STD_HT_SURG_IHD"})
    assert (back.kind, back.narrower) == (R.NONE, ("STD_HT_SURG_IHD",))


def test_dictionary_supplement_1230_relations():
    """2026-12-30 사전 보완(권고로 정함, 실무자 미확인)의 관계: 넓은 담보가 좁은 담보를 덮고 거꾸로는 덮지 않는다. 3대질병 통원일당과 첫 암과 재진단암
    통합형은 부분 담보를 모두 가지면 덮인다. 뇌혈관질환과 허혈성심장질환을 뺀 순환계질환 담보는 뇌·심장질환 담보와 관계를 두지 않는다."""
    r = R.load_relations()
    pairs = [("STD_HT_TX_CIRC_OTHER", "STD_HT_TX_THROMBOLYSIS_CIRC"), ("STD_CM_HOSP_MAJOR3", "STD_CA_HOSP"),
             ("STD_CM_HOSP_MAJOR3", "STD_BR_HOSP"), ("STD_CM_HOSP_MAJOR3", "STD_HT_HOSP_AMI"),
             ("STD_BR_DX_STROKE_SECOND", "STD_BR_DX_SECOND"), ("STD_DT_DISEASE3", "STD_DT_DISEASE2"),
             ("STD_HT_TX_ARRHYTHMIA", "STD_HT_SURG_ABLATION"), ("STD_CA_DX_STAGE4_PLUS", "STD_CA_DX_STAGE4"),
             ("STD_DM_DX_DLTC_COG", "STD_DM_DX_LTC_COG")]
    for wide, narrow in pairs:
        assert r.cover(narrow, {wide}) == R.Cover(R.BROADER, (wide,)), (wide, narrow)
        assert r.cover(wide, {narrow}).kind == R.NONE, (wide, narrow)
    for whole, parts in (("STD_CM_OUT_MAJOR3", ("STD_CA_OUT", "STD_BR_OUT_STROKE", "STD_HT_OUT_AMI")),
                         ("STD_CA_DX_GENERAL_RECUR", ("STD_CA_DX_GENERAL", "STD_CA_DX_RECUR"))):
        c = r.cover(whole, parts)
        assert (c.kind, set(c.via), c.partial) == (R.PARTS, set(parts), False), whole
        assert r.cover(whole, parts[:1]).partial is True
        assert all(r.cover(p, {whole}) == R.Cover(R.BROADER, (whole,)) for p in parts)
    for alone in ("STD_CM_DX_MAJOR_PLUS", "STD_HT_DX_CIRC_OTHER", "STD_HT_SURG_CIRC_OTHER"):
        assert alone not in r.up and alone not in r.down
    assert r.cover("STD_HT_TX_CIRC_OTHER", {"STD_CV_TX_MAJOR"}).kind == R.NONE


def test_two_disease_diagnosis_1230_relations():
    """2026-12-30 2대질병 진단비(권고로 정함, 실무자 미확인): 뇌·심장질환 진단비가 덮고, 뇌출혈과 급성심근경색증의 진단비를 모두 가지면 부분 담보로
    덮인다. 2대질병 진단비만 가진 종형은 뇌·심장질환 진단비를 덮지 않는다."""
    r = R.load_relations()
    two, parts = "STD_CV_DX_2DX", ("STD_BR_DX_HEMORRHAGE", "STD_HT_DX_AMI")
    assert r.cover(two, {"STD_CV_DX"}) == R.Cover(R.BROADER, ("STD_CV_DX",))
    c = r.cover(two, parts)
    assert (c.kind, set(c.via), c.partial) == (R.PARTS, set(parts), False)
    assert r.cover(two, parts[:1]).partial is True
    assert all(r.cover(p, {two}) == R.Cover(R.BROADER, (two,)) for p in parts)
    assert r.cover("STD_CV_DX", {two}).kind == R.NONE


def test_relations_within_the_data_dictionary():
    """화면 자료는 자료의 사전(주간 마감 자료)에 있는 담보의 관계만 쓴다(시드 사전이 시트보다 앞설 때)."""
    seed = read(R.RELATIONS_PATH)
    old = {r["표준담보ID"] for r in read(SEED / "hum_표준담보사전.jsonl")[:87]}
    within = R.load_relations(within=old)
    # 기존 87행 사이의 관계는 처음 32행과 2026-12-03 에 더한 2행(종별 수술비 ⊃ 질병 수술비, 상해 수술비. 세 담보 모두 기존 87행)이다
    assert len(within) == 32 + 2 and all(r["넓은담보ID"] in old and r["좁은담보ID"] in old for r in within.rows)
    assert len(R.load_relations()) == len(seed)


def test_name_not_in_dictionary_stops():
    dictionary = [{"표준담보ID": "STD_A", "표준담보명": "가"}]
    with pytest.raises(R.RelationError, match="사전에 없는 표준담보명: 나"):
        R.rows_from_names([{"관계": "포함", "넓은담보": "가", "좁은담보": "나"}], dictionary)
    with pytest.raises(R.RelationError, match="포함이나 통합"):
        R.rows_from_names([{"관계": "겹침", "넓은담보": "가", "좁은담보": "가"}], dictionary)


def test_loop_and_bad_rows_stop():
    with pytest.raises(R.RelationError, match="고리"):
        R.Relations([rel("포함", "A", "B"), rel("포함", "B", "C"), rel("통합", "C", "A")])
    with pytest.raises(R.RelationError):
        R.Relations([rel("포함", "A", "A")])
    with pytest.raises(R.RelationError):
        R.Relations([rel("겹침", "A", "B")])


def test_check_reports_ids_and_names_that_do_not_match_the_dictionary():
    relations = R.Relations([{"관계": "포함", "넓은담보ID": "STD_A", "넓은담보": "가", "좁은담보ID": "STD_X", "좁은담보": "엑스"},
                             {"관계": "포함", "넓은담보ID": "STD_A", "넓은담보": "다른 이름", "좁은담보ID": "STD_B", "좁은담보": "나"}])
    problems = relations.check([{"표준담보ID": "STD_A", "표준담보명": "가"}, {"표준담보ID": "STD_B", "표준담보명": "나"}])
    assert problems == ["STD_X: 사전에 없음", "STD_A: 줄의 이름 '다른 이름', 사전의 이름 '가'"]


# ---------- 따라가기 ----------
def test_include_is_followed_through_skipped_steps():
    # 뇌혈관질환 ⊃ 뇌졸중 ⊃ 뇌출혈 꼴
    r = R.Relations([rel("포함", "CEREBRO", "STROKE"), rel("포함", "STROKE", "HEMO")])
    assert r.ancestors("HEMO") == {"STROKE", "CEREBRO"}
    assert r.descendants("CEREBRO") == {"STROKE", "HEMO"}
    c = r.cover("HEMO", {"CEREBRO"})
    assert (c.kind, c.via) == (R.BROADER, ("CEREBRO",))
    assert c.held


def test_seed_chain_from_brain_heart_down_to_hemorrhage():
    dictionary = {r["표준담보명"]: r["표준담보ID"] for r in read(SEED / "hum_표준담보사전.jsonl")}
    r = R.load_relations()
    hemo, top = dictionary["뇌출혈 진단비"], dictionary["뇌·심장질환 진단비"]
    assert r.cover(hemo, {top}).kind == R.BROADER
    assert {dictionary[n] for n in ("뇌졸중 진단비", "뇌혈관질환 진단비", "뇌·심장질환 진단비")} <= r.ancestors(hemo)
    # 통합 담보를 부분 담보 둘로 채운다
    union = dictionary["항암방사선·약물치료비(통합)"]
    parts = {dictionary["항암방사선치료비"], dictionary["항암약물치료비"]}
    c = r.cover(union, parts)
    assert (c.kind, c.partial, set(c.via)) == (R.PARTS, False, parts)
    # 통합 담보를 가지면 부분 담보의 좁은 담보(표적항암약물허가치료비)까지 덮는다
    assert r.cover(dictionary["표적항암약물허가치료비"], {union}).kind == R.BROADER


# ---------- 덮임 네 갈래 ----------
@pytest.fixture()
def rels():
    return R.Relations([
        rel("통합", "U", "P1"), rel("통합", "U", "P2"), rel("통합", "U", "P3"),   # U = P1 + P2 + P3
        rel("포함", "W", "P1"),                                                  # P1은 W에도 든다
        rel("포함", "U", "S"),                                                   # U는 통합 담보이면서 S를 포함한다
        rel("포함", "BIG", "SMALL"),
    ])


def test_same(rels):
    c = rels.cover("U", {"U", "P1"})
    assert (c.kind, c.via, c.partial) == (R.SAME, ("U",), False)


def test_broader_through_include_or_union(rels):
    assert rels.cover("SMALL", {"BIG"}).kind == R.BROADER
    assert rels.cover("P2", {"U"}).via == ("U",)                       # 통합 담보를 가지면 부분 담보를 덮는다
    assert rels.cover("S", {"U"}).kind == R.BROADER                   # 같은 담보가 포함의 넓은 담보이기도 하다
    assert rels.cover("P1", {"W"}).via == ("W",)


def test_parts_all_or_some(rels):
    c = rels.cover("U", {"P1", "P2", "P3"})
    assert (c.kind, c.partial, c.missing) == (R.PARTS, False, ())
    # 부분 담보 하나(P1)는 그것을 포함하는 W로 덮인다
    c = rels.cover("U", {"W", "P2", "P3"})
    assert (c.kind, c.partial, set(c.via)) == (R.PARTS, False, {"W", "P2", "P3"})
    c = rels.cover("U", {"P2"})
    assert (c.kind, c.partial, c.missing, c.via) == (R.PARTS, True, ("P1", "P3"), ("P2",))
    assert c.held


def test_none_keeps_narrower_held(rels):
    c = rels.cover("BIG", {"SMALL"})
    assert (c.kind, c.narrower) == (R.NONE, ("SMALL",))
    assert not c.held
    # 포함 쪽 좁은 담보(S)만 있으면 통합 담보 U를 덮지 못한다
    c = rels.cover("U", {"S"})
    assert (c.kind, c.narrower) == (R.NONE, ("S",))
    assert rels.cover("X", set()).kind == R.NONE


# ---------- 부분 담보를 모두 가진 통합 담보와 위쪽의 넓은 담보 ----------
@pytest.fixture()
def above():
    return R.Relations([
        rel("포함", "TOP", "U"), rel("통합", "ALL", "U"),        # U의 위쪽 담보는 TOP(포함)과 ALL(통합)
        rel("통합", "U", "P1"), rel("통합", "U", "P2"),
        rel("통합", "P2", "Q1"), rel("통합", "P2", "Q2"),        # P2도 통합 담보다
        rel("포함", "W", "P1"),                                  # W는 P1만 포함하고 U의 위쪽 담보가 아니다
        rel("포함", "U", "S"),
    ])


@pytest.mark.parametrize("top", ["TOP", "ALL"])
@pytest.mark.parametrize("parts", [("P1", "P2"), ("P1", "Q1", "Q2"), ("P2", "W"), ("Q1", "Q2", "W")])
def test_all_parts_come_before_the_broader_coverage(above, top, parts):
    """통합 담보의 부분 담보를 모두 가지면 위쪽 담보를 함께 가져도 부분 담보로 덮는다(via에 위쪽 담보를 적지 않는다). 부분 담보는 그 아래
    부분 담보를 모두 가지거나, 통합 담보의 위쪽이 아닌 넓은 담보로 덮여도 된다. 위쪽 담보가 없을 때의 결과와 같다."""
    c = above.cover("U", {top, *parts})
    assert (c.kind, c.via, c.partial, c.missing) == (R.PARTS, tuple(sorted(parts)), False, ())
    assert c == above.cover("U", set(parts))


@pytest.mark.parametrize("some", [("P1",), ("P2",), ("W",), ("P1", "Q1"), ("S",)])
def test_some_parts_with_the_broader_coverage_stay_broader(above, some):
    assert above.cover("U", {"TOP", *some}) == R.Cover(R.BROADER, ("TOP",))


def test_broader_coverage_alone_does_not_count_as_all_parts(above):
    """위쪽 담보는 부분 담보도 모두 포함하지만, 그것만으로 부분 담보를 모두 가진 것으로 세지 않는다."""
    assert above.cover("P1", {"TOP"}).kind == above.cover("P2", {"TOP"}).kind == R.BROADER
    assert above.cover("U", {"TOP"}) == R.Cover(R.BROADER, ("TOP",))
    assert above.cover("U", {"TOP", "ALL"}) == R.Cover(R.BROADER, ("ALL", "TOP"))
    # 같은 담보를 가지면 부분 담보와 위쪽 담보가 있어도 같은 담보다
    assert above.cover("U", {"U", "TOP", "P1", "P2"}) == R.Cover(R.SAME, ("U",))


def test_without_the_broader_coverage_nothing_changes(above):
    assert above.cover("U", {"U"}) == R.Cover(R.SAME, ("U",))
    assert above.cover("U", {"P1", "P2"}) == R.Cover(R.PARTS, ("P1", "P2"), narrower=("P1", "P2"))
    assert above.cover("U", {"P1"}) == R.Cover(R.PARTS, ("P1",), partial=True, missing=("P2",), narrower=("P1",))
    assert above.cover("U", {"S"}) == R.Cover(R.NONE, narrower=("S",))
    assert above.cover("U", set()) == R.Cover(R.NONE)


def test_seed_injury_death_with_general_death_and_all_parts():
    """일반사망과 상해사망의 부분 담보(교통재해 사망, 교통재해 외 재해 사망)를 모두 가진 종형은 상해사망보험금을 부분 담보로 덮는다."""
    parts = {r["좁은담보ID"] for r in read(R.RELATIONS_PATH) if r["관계"] == "통합" and r["넓은담보ID"] == "STD_DT_INJURY"}
    assert len(parts) >= 2
    r = R.load_relations()
    c = r.cover("STD_DT_INJURY", {"STD_DT_GENERAL"} | parts)
    assert (c.kind, set(c.via), c.partial, c.missing) == (R.PARTS, parts, False, ())
    assert r.cover("STD_DT_INJURY", {"STD_DT_GENERAL"}) == R.Cover(R.BROADER, ("STD_DT_GENERAL",))
    for p in parts:
        assert r.cover("STD_DT_INJURY", {"STD_DT_GENERAL"} | (parts - {p})) == R.Cover(R.BROADER, ("STD_DT_GENERAL",))


def test_missing_file_means_no_relations(tmp_path):
    r = R.load_relations(tmp_path / "없음.jsonl")
    assert len(r) == 0
    assert r.cover("A", {"B"}).kind == R.NONE


def test_relations_added_1215():
    """2026-12-15 사전 보완(사용자 승인)의 관계 14행: 새 담보가 한쪽에 있고(그래서 시트 반영 전 주간 마감 자료에서는 화면 자료와 관계
    그래프에 나오지 않는다), 확신 값은 판독 안 함이다. 교통재해 후유장해는 기존 상해 후유장해 구성(지급률형 ⊃ 50% 이상 ⊃ 80% 이상)을
    따른다."""
    from test_seed import ADDED_1215 as NEW
    rows = read(ADDED_1215)
    assert len(rows) == 14 and {r["확신_gemini"] for r in rows} == {r["확신_claude"] for r in rows} == {"판독 안 함"}
    assert all(r["넓은담보ID"] in NEW or r["좁은담보ID"] in NEW for r in rows)
    assert sum(r["관계"] == "포함" for r in rows) == 6 and sum(r["관계"] == "통합" for r in rows) == 8
    r = R.load_relations()
    assert r.ancestors("STD_DS_INJURY_TRAFFIC_80") >= {"STD_DS_INJURY_TRAFFIC_50", "STD_DS_INJURY_TRAFFIC", "STD_DS_INJURY_80",
                                                      "STD_DS_INJURY_50"}
    assert r.cover("STD_CA_HOSP", {"STD_CA_HOSP_OUT_INTEGRATED"}).kind == R.BROADER
