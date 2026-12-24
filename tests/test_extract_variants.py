import json
from pathlib import Path

from postlife.extract import variants as VV
from postlife.validate import check_rows

ROOT = Path(__file__).resolve().parents[1]
TARGETS = json.loads((ROOT / "data/targets/epost.json").read_text(encoding="utf-8"))


def entry(code, name, kind, digest, start="2026-06-17", end=None):
    return {"기관": "EPOST", "상품코드": code, "상품명": name, "판매시작일": start, "판매종료일": end,
            "문서": kind, "해시": digest, "저장이름": f"{kind}_{digest}", "쪽수": 40}


INDEX = (
    [entry(c, f"무배당 우체국간편한건강보험(20년갱신형) 2606 {n}", k, f"h26{k}")
     for c, n in (("P500129", "1종(간편가입315)"), ("P500130", "2종(간편가입325)"), ("P500131", "3종(간편가입355)"),
                  ("P500132", "4종(일반가입)")) for k in ("상품요약서", "사업방법서", "약관")]
    + [entry("P400069", "무배당 우체국통합건강보험 2504", k, f"h25{k}", "2025-04-03") for k in ("상품요약서", "사업방법서", "약관")]
    + [entry("P500108", "무배당 우체국간편건강보험(355)(20년갱신형) 2504", "상품요약서", "h355", "2025-04-03", "2026-06-16")]
)


def test_variant_rows_follow_schema_and_group_by_summary_file():
    variants, problems = VV.build(TARGETS, INDEX)
    # 수집 결과에 없는 상품은 만들지 않는다(INDEX에 없는 간편건강보험 2504 두 종, 더간편건강보험 2504 네 종, 하나로OK보험 2609 여덟 종)
    # 더간편건강보험은 보장형마다 상품 항목이 나뉘어 [암보장형] 두 종 다음에 [2대질병보장형] 두 종이 온다
    # 하나로OK보험은 주계약 보험기간(종신, 90세와 100세만기)과 환급유형(표준형, 50%지급형)마다 상품 항목이 나뉜다
    # 상해와 재해 상품(2026-12-02 등록: 에버리치상해, 안전벨트, 나르미안전 두 종, 어깨동무 세 종, 만원의행복)도 INDEX에 없다
    # New건강클리닉보험 2509 네 종(2026-12-22 등록)과 온라인 상품 7개의 여덟 종형(2026-12-23 등록)도 INDEX에 없다
    # 암케어보험 2603 다섯 종형, 암뇌심주요치료비보험 2511 두 종, 뇌심케어보험 2506 두 종(2026-12-23 등록)도 INDEX에 없다
    # 든든한건강종신보험 2506 두 종, 당뇨안심보험 2504, 내가만든희망보험 2504 일곱 판매형태(2026-12-24 등록)도 INDEX에 없다
    # 간병비보험 2504 두 종, 치매요양간병보험 2509 네 종형, 실속정기보험 2504 네 종형, New든든한자녀지킴이보험 2609 두 종, 대한민국엄마보험
    # 2504, 치아보험 2504(2026-12-24 등록)도 INDEX에 없다
    assert [p[:7] for p in problems] == ["P500109", "P500110", "P610196", "P610198", "P610197", "P610199",
                                         "P400084", "P400086", "P400083", "P400085", "P400088", "P400090", "P400087", "P400089",
                                         "P510059", "P500095", "P500101", "P500105", "P410061", "P610182", "P510060", "P510062",
                                         "P610200", "P610201", "P600157", "P600158",
                                         "P400070", "P400071", "P500107", "P600126", "P600137", "P600142", "P600150", "P710039",
                                         "P600167", "P600168", "P600169", "P600172", "P600170", "P500113", "P500114",
                                         "P600115", "P600116",
                                         "P400063", "P400064", "P400072",
                                         "P610185", "P610186", "P510063", "P610187", "P610188", "P610189", "P610190",
                                         "P400079", "P400080", "P600122", "P600124", "P600123", "P600125",
                                         "P400067", "P400068", "P410062", "P410063", "P710042", "P700015", "P600148", "P610184"]
    rows = [v.row for v in variants]
    assert check_rows("sys_상품종형", rows) == {}
    assert len({r["종형ID"] for r in rows}) == 6
    first = rows[0]
    assert first["개정판ID"] == "EPOST_SIMPLE_2606" and first["요약서해시"] == "h26상품요약서"
    assert (first["고지입원수술년수"], first["고지수술포함여부"], first["고지중대질병수"]) == (1, False, 6)
    groups = VV.by_summary(variants)
    assert sorted(len(g) for g in groups) == [1, 1, 4]              # 2606의 네 종은 요약서 하나를 함께 쓴다


INJURY_CODES = ("P510059", "P500095", "P500101", "P500105", "P410061", "P610182", "P510060", "P510062")
NEWCLINIC_CODES = ("P610200", "P610201", "P600157", "P600158")      # New건강클리닉보험 2509(2026-12-22 적재)
# 온라인 상품 7개 2504(2026-12-23 적재)
ONLINE_CODES = ("P400070", "P400071", "P500107", "P600126", "P600137", "P600142", "P600150", "P710039")
# 암케어보험 2603, 암뇌심주요치료비보험(20년갱신형) 2511, 뇌심케어보험 2506(2026-12-23 적재)
CANCERCARE_CODES = ("P600167", "P600168", "P600169", "P600170", "P600172")
MAJORCARE_CODES, BRAINHEART_CODES = ("P500113", "P500114"), ("P600115", "P600116")
# 든든한건강종신보험 2506, 당뇨안심보험 2504, 내가만든희망보험 2504(2026-12-24 적재)
HEALTHLIFE_CODES, DIABETES_CODES = ("P400063", "P400064"), ("P400072",)
MYHOPE_CODES = ("P510063", "P610185", "P610186", "P610187", "P610188", "P610189", "P610190")
# 간병비보험 2504, 치매요양간병보험 2509, 실속정기보험 2504, New든든한자녀지킴이보험 2609, 대한민국엄마보험 2504, 치아보험(갱신형) 2504.
# 아직 적재하지 않아 스냅샷에 없다
CAREEXPENSE_CODES, DEMENTIACARE_CODES = ("P400079", "P400080"), ("P600122", "P600123", "P600124", "P600125")
TERM_CODES, NEWCHILD_CODES = ("P400067", "P400068", "P410062", "P410063"), ("P700015", "P710042")
MOM_CODES, DENTAL_CODES = ("P600148",), ("P610184",)
NOT_LOADED_CODES = CAREEXPENSE_CODES + DEMENTIACARE_CODES + TERM_CODES + NEWCHILD_CODES + MOM_CODES + DENTAL_CODES


def test_injury_products_get_own_lineage_keys_and_leave_existing_ids_alone():
    """상해와 재해 상품 여덟 종형(2026-12-02 등록)은 종형계보키가 서로, 그리고 기존 종형과 겹치지 않는다.

    나르미안전의 두 종과 어깨동무의 세 종은 심사유형, 간편고지약칭, 갱신유형, 환급유형이 같아 모상품ID를 종마다 나눴다.
    새 종형ID는 스냅샷의 종형ID와 겹치지 않고, 기존 종형의 종형ID는 스냅샷에 그대로 있다. 상품명은 지어낸 것이다.
    """
    codes = {v["공시상품코드"] for p in TARGETS["상품"] for v in p["종형"]}
    index = [entry(c, f"무배당 가나보험 2504 {c}", "상품요약서", f"h{c}", "2025-04-03") for c in codes]
    variants, problems = VV.build(TARGETS, index)
    assert problems == []
    rows = {v.row["공시상품코드"]: v.row for v in variants}
    new = [rows[c] for c in INJURY_CODES]
    assert check_rows("sys_상품종형", new) == {}
    assert {r["심사유형"] for r in new} == {"일반심사"} and {r["간편고지약칭"] for r in new} == {"일반"}
    assert [r["비교역할구분"] for r in new].count("관문전용") == 1 and rows["P500105"]["비교역할구분"] == "관문전용"
    keys = [r["종형계보키"] for r in new]
    assert len(set(keys)) == 8 and not set(keys) & {r["종형계보키"] for c, r in rows.items() if c not in INJURY_CODES}
    snapshot = [json.loads(line) for line in
                (ROOT / "data/snapshot/sys_상품종형.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
    by_id = {r["종형ID"]: r for r in snapshot}
    for r in new:
        had = by_id.get(r["종형ID"])
        # 적재 전에는 스냅샷에 없고, 적재 뒤에는 스냅샷의 행이 여기서 만든 행과 같은 계보, 같은 모상품이다
        assert had is None or (had["종형계보키"], had["모상품ID"]) == (r["종형계보키"], r["모상품ID"]), r["공시상품코드"]
    assert not set(keys) & {r["종형계보키"] for r in snapshot if r["종형ID"] not in {x["종형ID"] for x in new}}
    old = [rows[c] for c in codes if c not in INJURY_CODES + NOT_LOADED_CODES]
    assert all(r["종형ID"] in by_id for r in old)                   # 기존 종형의 종형ID는 그대로다


def test_newclinic_four_variants_get_separate_lineage_keys():
    """New건강클리닉보험 2509의 네 종형은 한 요약서를 함께 쓰고, 종형계보키가 서로, 그리고 다른 종형과 겹치지 않는다.

    보장유형(일반형, 실속형)은 계보키에 없어 모상품ID로 나누고, 1종(20년갱신형)과 2종(비갱신형)은 갱신유형으로 나뉜다.
    상품명은 지어낸 것이다.
    """
    codes = sorted({v["공시상품코드"] for p in TARGETS["상품"] for v in p["종형"]})
    index = [entry(c, f"무배당 가나보험 {c}", "상품요약서", "hnew" if c in NEWCLINIC_CODES else f"h{c}") for c in codes]
    variants, problems = VV.build(TARGETS, index)
    assert problems == []
    mine = [v for v in variants if v.row["공시상품코드"] in NEWCLINIC_CODES]
    assert len(mine) == 4 and check_rows("sys_상품종형", [v.row for v in mine]) == {}
    keys = {v.row["종형계보키"] for v in mine}
    assert len(keys) == 4 and not keys & {v.row["종형계보키"] for v in variants if v not in mine}
    assert [len(g) for g in VV.by_summary(mine)] == [4]
    assert {v.row["공시상품코드"]: (v.row["갱신유형"], v.row["갱신주기년"], v.row["납입면제적용"]) for v in mine} == {
        "P610200": ("갱신", 20, False), "P610201": ("갱신", 20, False),
        "P600157": ("비갱신", None, True), "P600158": ("비갱신", None, True)}


def test_online_products_get_separate_lineage_keys():
    """온라인 상품 7개의 여덟 종형은 종형계보키가 서로, 그리고 다른 종형과 겹치지 않는다.

    정기보험의 1종(기본형)과 2종(재해보장형)은 심사유형, 간편고지약칭, 갱신유형, 환급유형이 같아 모상품ID를 종마다 나눴다. 나머지 여섯은
    종형명이 모두 "단일"이라 종형ID의 뒤쪽이 같고 공시상품코드로 구분된다. 종형ID는 적재한 뒤에 바꾸지 않으므로 값으로 확인한다.
    상품명은 지어낸 것이다.
    """
    codes = sorted({v["공시상품코드"] for p in TARGETS["상품"] for v in p["종형"]})
    index = [entry(c, f"무배당 가나보험 {c}", "상품요약서", f"h{c}") for c in codes]
    variants, problems = VV.build(TARGETS, index)
    assert problems == []
    mine = [v for v in variants if v.row["공시상품코드"] in ONLINE_CODES]
    assert len(mine) == 8 and check_rows("sys_상품종형", [v.row for v in mine]) == {}
    keys = {v.row["종형계보키"] for v in mine}
    assert len(keys) == 8 and not keys & {v.row["종형계보키"] for v in variants if v not in mine}
    assert [v.row["종형ID"] for v in mine] == [
        "EPOST_P400070_643cd0", "EPOST_P400071_0c0a4a", "EPOST_P500107_00c863", "EPOST_P600126_00c863",
        "EPOST_P600137_00c863", "EPOST_P600142_00c863", "EPOST_P600150_00c863", "EPOST_P710039_00c863"]
    assert {(v.row["심사유형"], v.row["비교역할구분"], v.row["환급유형"], v.row["납입면제적용"]) for v in mine} == {
        ("일반심사", "정밀비교", "표준형", True)}
    assert {v.row["공시상품코드"]: v.row["갱신주기년"] for v in mine if v.row["갱신유형"] == "갱신"} == {"P500107": 10}


def test_cancercare_majorcare_brainheart_variants_get_separate_lineage_keys():
    """암케어보험 2603의 다섯 종형, 암뇌심주요치료비보험 2511의 두 종, 뇌심케어보험 2506의 두 종은 상품마다 요약서 하나를 함께 쓰고,
    종형계보키가 서로, 그리고 다른 종형과 겹치지 않는다.

    암케어보험은 주니어형과 기본형을, 뇌심케어보험은 급부 구성이 다른 1종과 2종을 모상품ID로 나눴다. 나머지 구분(갱신형과 비갱신형,
    일반심사와 간편심사)은 계보키의 갱신유형, 심사유형, 간편고지약칭으로 나뉜다. 종형ID는 적재한 뒤에 바꾸지 않으므로 값으로 확인한다.
    상품명은 지어낸 것이다.
    """
    groups = (CANCERCARE_CODES, MAJORCARE_CODES, BRAINHEART_CODES)
    summary = {c: f"h{g[0]}" for g in groups for c in g}
    codes = sorted({v["공시상품코드"] for p in TARGETS["상품"] for v in p["종형"]})
    index = [entry(c, f"무배당 가나보험 {c}", "상품요약서", summary.get(c, f"h{c}")) for c in codes]
    variants, problems = VV.build(TARGETS, index)
    assert problems == []
    mine = [v for v in variants if v.row["공시상품코드"] in summary]
    assert len(mine) == 9 and check_rows("sys_상품종형", [v.row for v in mine]) == {}
    keys = {v.row["종형계보키"] for v in mine}
    assert len(keys) == 9 and not keys & {v.row["종형계보키"] for v in variants if v not in mine}
    assert sorted(len(g) for g in VV.by_summary(mine)) == [2, 2, 5]
    assert {v.row["종형ID"] for v in mine} == {
        "EPOST_P600167_3240e6", "EPOST_P600168_6d6f59", "EPOST_P600169_50e65b", "EPOST_P600170_b4fc75", "EPOST_P600172_367318",
        "EPOST_P500113_4b1873", "EPOST_P500114_083b47", "EPOST_P600115_ce6cae", "EPOST_P600116_56881e"}
    assert {v.row["공시상품코드"]: (v.row["모상품ID"], v.row["간편고지약칭"], v.row["갱신유형"], v.row["갱신주기년"], v.row["납입면제적용"])
            for v in mine} == {
        "P600167": ("EPOST_CANCERCARE_JUNIOR", "일반", "갱신", 20, True), "P600168": ("EPOST_CANCERCARE_JUNIOR", "일반", "비갱신", None, True),
        "P600169": ("EPOST_CANCERCARE_BASIC", "일반", "갱신", 20, True), "P600170": ("EPOST_CANCERCARE_BASIC", "일반", "비갱신", None, True),
        "P600172": ("EPOST_CANCERCARE_BASIC", "3.2.5", "갱신", 20, True),
        "P500113": ("EPOST_MAJORCARE", "일반", "갱신", 20, False), "P500114": ("EPOST_MAJORCARE", "3.2.5", "갱신", 20, False),
        "P600115": ("EPOST_BRAINHEART_PLUS", "일반", "비갱신", None, True), "P600116": ("EPOST_BRAINHEART_BASIC", "일반", "비갱신", None, True)}
    assert {v.row["비교역할구분"] for v in mine} == {"정밀비교"}


def test_healthlife_diabetes_myhope_variants_get_separate_lineage_keys():
    """든든한건강종신보험 2506의 두 종, 당뇨안심보험 2504, 내가만든희망보험 2504의 일곱 판매형태는 상품마다 요약서 하나를 함께 쓰고,
    종형계보키가 서로, 그리고 다른 종형과 겹치지 않는다.

    든든한건강종신보험은 환급유형으로 두 종이 나뉘어 모상품ID가 하나이고, 급부가 같은 표준형은 인수기준만 비교한다. 내가만든희망보험은
    판매형태마다 급부 구성이 다르고 계보키의 다른 항목이 모두 같아 모상품ID를 나눴다. 판매형태마다 고른 보장종목의 급부만 읽도록 종형에
    읽을종을 적는다. 종형ID는 적재한 뒤에 바꾸지 않으므로 값으로 확인한다. 상품명은 지어낸 것이다.
    """
    groups = (HEALTHLIFE_CODES, DIABETES_CODES, MYHOPE_CODES)
    summary = {c: f"h{g[0]}" for g in groups for c in g}
    codes = sorted({v["공시상품코드"] for p in TARGETS["상품"] for v in p["종형"]})
    index = [entry(c, f"무배당 가나보험 {c}", "상품요약서", summary.get(c, f"h{c}")) for c in codes]
    variants, problems = VV.build(TARGETS, index)
    assert problems == []
    mine = [v for v in variants if v.row["공시상품코드"] in summary]
    assert len(mine) == 10 and check_rows("sys_상품종형", [v.row for v in mine]) == {}
    keys = {v.row["종형계보키"] for v in mine}
    assert len(keys) == 10 and not keys & {v.row["종형계보키"] for v in variants if v not in mine}
    assert sorted(len(g) for g in VV.by_summary(mine)) == [1, 2, 7]
    assert {v.row["종형ID"] for v in mine} == {
        "EPOST_P400063_7e9e6b", "EPOST_P400064_ea2096", "EPOST_P400072_00c863", "EPOST_P510063_20ae9b", "EPOST_P610185_a0fb3b",
        "EPOST_P610186_6a739e", "EPOST_P610187_6e4b58", "EPOST_P610188_66005c", "EPOST_P610189_fa645c", "EPOST_P610190_2a0f8c"}
    half = "해약환급금 50%지급형(납입기간중 50%)"
    assert {v.row["공시상품코드"]: (v.row["모상품ID"], v.row["비교역할구분"], v.row["환급유형"]) for v in mine} == {
        "P400063": ("EPOST_HEALTHLIFE", "정밀비교", half), "P400064": ("EPOST_HEALTHLIFE", "인수기준비교", "표준형"),
        "P400072": ("EPOST_DIABETES", "정밀비교", "표준형"),
        "P510063": ("EPOST_MYHOPE_INJURY", "정밀비교", "표준형"), "P610185": ("EPOST_MYHOPE_DISEASE", "정밀비교", "표준형"),
        "P610186": ("EPOST_MYHOPE_LIVING", "정밀비교", "표준형"), "P610187": ("EPOST_MYHOPE_DISEASE_LIVING", "정밀비교", "표준형"),
        "P610188": ("EPOST_MYHOPE_DISEASE_INJURY", "정밀비교", "표준형"), "P610189": ("EPOST_MYHOPE_LIVING_INJURY", "정밀비교", "표준형"),
        "P610190": ("EPOST_MYHOPE_ALL", "정밀비교", "표준형")}
    assert {(v.row["심사유형"], v.row["간편고지약칭"], v.row["갱신유형"], v.row["갱신주기년"], v.row["납입면제적용"]) for v in mine} == {
        ("일반심사", "일반", "비갱신", None, True)}
    kinds = {v["공시상품코드"]: v["읽을종"] for p in TARGETS["상품"] for v in p["종형"] if v.get("읽을종")}
    assert kinds == {"P610185": "1종", "P610186": "2종", "P510063": "3종", "P610187": "4종", "P610188": "5종", "P610189": "6종",
                     "P610190": "7종"}


def test_care_dementia_term_child_mom_dental_variants_get_separate_lineage_keys():
    """간병비보험, 치매요양간병보험, 실속정기보험, New든든한자녀지킴이보험, 대한민국엄마보험, 치아보험의 열네 종형은 상품마다 요약서 하나를
    함께 쓰고, 종형계보키가 서로, 그리고 다른 종형과 겹치지 않는다.

    실속정기보험의 순수형과 환급형은 계보키의 다른 항목이 모두 같아 모상품ID를 나눴다. 치매요양간병보험의 표준형과 실속정기보험의 환급형은
    급부가 짝이 되는 종형과 같아 인수기준만 비교한다. 1종에만 부가하는 특약은 실속정기보험 2종의 제외특약으로, 2종에만 부가하는 특약은
    자녀지킴이보험 1종의 제외특약으로 적는다. 종형ID는 적재한 뒤에 바꾸지 않으므로 값으로 확인한다. 상품명은 지어낸 것이다.
    """
    groups = (CAREEXPENSE_CODES, DEMENTIACARE_CODES, TERM_CODES, NEWCHILD_CODES, MOM_CODES, DENTAL_CODES)
    summary = {c: f"h{g[0]}" for g in groups for c in g}
    codes = sorted({v["공시상품코드"] for p in TARGETS["상품"] for v in p["종형"]})
    index = [entry(c, f"무배당 가나보험 {c}", "상품요약서", summary.get(c, f"h{c}")) for c in codes]
    variants, problems = VV.build(TARGETS, index)
    assert problems == []
    mine = [v for v in variants if v.row["공시상품코드"] in summary]
    assert len(mine) == 14 and check_rows("sys_상품종형", [v.row for v in mine]) == {}
    keys = {v.row["종형계보키"] for v in mine}
    assert len(keys) == 14 and not keys & {v.row["종형계보키"] for v in variants if v not in mine}
    assert sorted(len(g) for g in VV.by_summary(mine)) == [1, 1, 2, 2, 4, 4]
    assert {v.row["종형ID"] for v in mine} == {
        "EPOST_P400079_4b1873", "EPOST_P400080_083b47", "EPOST_P600122_487fd9", "EPOST_P600124_22f6ee", "EPOST_P600123_f37b2c",
        "EPOST_P600125_d287e5", "EPOST_P400067_63b4ff", "EPOST_P400068_4aaa6c", "EPOST_P410062_0338ab", "EPOST_P410063_d4605e",
        "EPOST_P710042_2d9d72", "EPOST_P700015_3534ce", "EPOST_P600148_00c863", "EPOST_P610184_00c863"}
    unpaid = "해약환급금 미지급형(납입기간중 0%, 납입기간후 50%)"
    assert {v.row["공시상품코드"]: (v.row["모상품ID"], v.row["비교역할구분"], v.row["환급유형"], v.row["간편고지약칭"],
                               v.row["갱신유형"], v.row["갱신주기년"]) for v in mine} == {
        "P400079": ("EPOST_CAREEXPENSE", "정밀비교", "표준형", "일반", "비갱신", None),
        "P400080": ("EPOST_CAREEXPENSE", "정밀비교", "표준형", "3.2.5", "비갱신", None),
        "P600122": ("EPOST_DEMENTIACARE", "정밀비교", unpaid, "일반", "비갱신", None),
        "P600124": ("EPOST_DEMENTIACARE", "정밀비교", unpaid, "3.0.5", "비갱신", None),
        "P600123": ("EPOST_DEMENTIACARE", "인수기준비교", "표준형", "일반", "비갱신", None),
        "P600125": ("EPOST_DEMENTIACARE", "인수기준비교", "표준형", "3.0.5", "비갱신", None),
        "P400067": ("EPOST_TERM_PURE", "정밀비교", "표준형", "일반", "비갱신", None),
        "P400068": ("EPOST_TERM_PURE", "정밀비교", "표준형", "3.2.5", "비갱신", None),
        "P410062": ("EPOST_TERM_REFUND", "인수기준비교", "표준형", "일반", "비갱신", None),
        "P410063": ("EPOST_TERM_REFUND", "인수기준비교", "표준형", "3.2.5", "비갱신", None),
        "P710042": ("EPOST_NEWCHILD", "정밀비교", "표준형", "일반", "갱신", 20),
        "P700015": ("EPOST_NEWCHILD", "정밀비교", "표준형", "일반", "비갱신", None),
        "P600148": ("EPOST_MOM", "정밀비교", "표준형", "일반", "비갱신", None),
        "P610184": ("EPOST_DENTAL", "정밀비교", "표준형", "일반", "갱신", 10)}
    assert {v.row["공시상품코드"] for v in mine if v.row["납입면제적용"]} == {*TERM_CODES, *NEWCHILD_CODES}
    left_out = {v["공시상품코드"]: len(v["제외특약"]) for p in TARGETS["상품"] for v in p["종형"]
                if v["공시상품코드"] in summary and v.get("제외특약")}
    assert left_out == {"P400068": 3, "P410063": 3, "P710042": 3}


def test_hanarook_eight_variants_get_separate_lineage_keys():
    """우체국하나로OK보험 2609의 여덟 종형은 한 요약서를 함께 쓰고, 종형계보키가 모두 다르다.

    계보키에 보험기간이 없어 종신과 90세, 100세만기를 모상품ID로 나눴다. 같은 가입유형과 환급유형의 두 보험기간이 한 계보로 묶이지 않는다.
    상품명은 지어낸 것이다(상품코드와 종형명만 대상 설정에서 찾는 데 쓴다).
    """
    codes = [f"P4000{n}" for n in range(83, 91)]
    index = [entry(c, f"무배당 가나보험 2609 {c}", k, f"hok{k}", "2026-09-16") for c in codes for k in ("상품요약서", "사업방법서")]
    variants, problems = VV.build(TARGETS, index)
    mine = [v for v in variants if v.row["공시상품코드"] in codes]
    assert len(mine) == 8 and check_rows("sys_상품종형", [v.row for v in mine]) == {}
    assert len({v.row["종형계보키"] for v in mine}) == 8 and len({v.row["종형ID"] for v in mine}) == 8
    assert {v.row["모상품ID"] for v in mine} == {"EPOST_HANAROOK_WHOLE", "EPOST_HANAROOK_TERM"}
    assert [len(g) for g in VV.by_summary(mine)] == [8]
    simple = [v.row for v in mine if v.row["심사유형"] == "간편심사"]
    assert len(simple) == 4 and {r["간편고지약칭"] for r in simple} == {"3.2.5"}
    assert {(r["고지입원수술년수"], r["고지수술포함여부"], r["고지중대질병수"], r["고지소견범위"]) for r in simple} == {(2, False, 6, "서면")}
    # 정밀비교는 종신 해약환급금 50%지급형의 1종과 2종 둘이다(급부 표가 종형마다 갈리지 않아 대표 둘만 둔다).
    # 간편 3.2.5 등급에 우체국 정밀비교 종형이 둘이 된다. 등급별 대표 고르기(site/lineup.pick_lineup)는 화면 기본 상품
    # (site/screen.DEFAULT_PRODUCT, 간편한건강보험)의 종형을 고른다(tests/test_site_screen.py)
    assert [v.row["공시상품코드"] for v in mine if v.row["비교역할구분"] == "정밀비교"] == ["P400083", "P400085"]


def test_previous_revision_links_to_current_by_lineage_key():
    variants, _ = VV.build(TARGETS, INDEX)
    keys = {v.row["공시상품코드"]: v.row["종형계보키"] for v in variants}
    assert keys["P500108"] == keys["P500131"]                         # 개정 전 355 ↔ 개정 후 3종(355)
    assert keys["P500108"] != keys["P500129"]


ORGS = ("epost", "hanwha", "samsungfire")


def real_targets(org):
    return json.loads((ROOT / f"data/targets/{org}.json").read_text(encoding="utf-8"))


def test_disclosure_scope_columns_ride_on_variant_rows():
    """고지중대질병목록, 고지소견범위가 종형 행에 실리고, 다른 열과 종형ID는 그대로다."""
    variants, _ = VV.build(TARGETS, INDEX)
    rows = {v.row["공시상품코드"]: v.row for v in variants}
    assert rows["P500129"]["고지중대질병목록"] == "암, 협심증, 심근경색, 심장판막증, 간경화증, 뇌졸중증"
    assert rows["P500129"]["고지소견범위"] == "서면"
    assert rows["P500132"]["고지중대질병목록"] is None and rows["P500132"]["고지소견범위"] is None   # 일반심사는 비운다
    assert check_rows("sys_상품종형", list(rows.values())) == {}
    # 설정에서 두 값을 지워도 종형ID와 다른 열은 같다
    plain = json.loads(json.dumps(TARGETS))
    for product in plain["상품"]:
        for v in product["종형"]:
            v.pop("고지중대질병목록", None)
            v.pop("고지소견범위", None)
    again = {v.row["공시상품코드"]: v.row for v in VV.build(plain, INDEX)[0]}
    assert again.keys() == rows.keys()
    for code, row in rows.items():
        assert again[code] == {**row, "고지중대질병목록": None, "고지소견범위": None}, code


def test_attributes_match_the_rows_build_makes():
    for org in ORGS:
        targets = real_targets(org)
        attrs = VV.attributes(targets)
        codes = {v["공시상품코드"] for p in targets["상품"] for v in p["종형"]}
        index = [{"기관": targets["기관코드"], "상품코드": c, "상품명": "시험", "판매시작일": "2026-01-01", "판매종료일": None,
                  "문서": "상품요약서", "해시": f"h{c}", "저장이름": c, "쪽수": 1} for c in codes]
        found, problems = VV.build(targets, index)
        assert problems == [] and len(found) == len(attrs), org
        for v in found:
            assert attrs[v.id] == {k: v.row[k] for k in VV.OPTIONAL}, v.id


def test_real_targets_fill_both_columns_for_every_simple_variant():
    """간편심사 종형은 두 열이 모두 있고, 질병 수가 고지중대질병수와 같다. 일반심사 종형은 비어 있다."""
    seen = {}
    for org in ORGS:
        for product in real_targets(org)["상품"]:
            for v in product["종형"]:
                names, scope = v.get("고지중대질병목록"), v.get("고지소견범위")
                if v["심사유형"] == "간편심사":
                    assert names and scope in ("서면", "서면과 진료기록부"), v["종형명"]
                    assert len(names.split(", ")) == v["고지중대질병수"] and "(" not in names, v["종형명"]
                    seen.setdefault(org, set()).add((names, scope))
                else:
                    assert names is None and scope is None, v["종형명"]
    assert seen == {
        "epost": {("암, 협심증, 심근경색, 심장판막증, 간경화증, 뇌졸중증", "서면"),
                  # 더간편건강보험 2504(3.0.5)는 보장형마다 질문 2의 질병이 다르다(사업방법서 별첨2)
                  ("암, 제자리암, 간경화", "서면"), ("뇌졸중증, 급성심근경색증, 협심증", "서면"),
                  # 간병비보험 2504와 실속정기보험 2504의 2종은 질문 3이 암만 묻고, 치매요양간병보험 2509의 2종은 질문 3의 질병이 일곱이다
                  ("암", "서면"),
                  ("치매, 경도이상의 인지기능장애, 알츠하이머, 파킨슨병, 외상성 뇌손상, 뇌졸중증, 심근경색", "서면")},
        "hanwha": {("암, 협심증, 심근경색, 뇌졸중증, 간경화증, 심장판막증, 투석중인 만성신장질환", "서면과 진료기록부")},
        "samsungfire": {("암, 협심증, 심근경색, 뇌졸중증, 심장판막증", "서면과 진료기록부")},
    }
