"""간편고지약칭 네 자리 유형(현대해상 간편맞춤고지 "3.2.5.5")의 해석과 세 자리 유형과의 대응(site/notice.py), 그리고 그 해석을 쓰는
인수기준 판정(sales.question_step), 고지 유형 집계의 대응 열쇠(sales.notice_groups), 차이 문장(sales.notice_reading), 담보 비교의
대응 종형 고르기(compare._uw_key, compare.peers)와 등급별 대표 고르기(lineup.pick_lineup). 지어낸 작은 사본으로 본다."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from postlife.schema import TABS
from postlife.site import compare as C
from postlife.site import notice as NT
from postlife.site import sales as SA
from postlife.site.model import Data

SNAPSHOT = Path(__file__).resolve().parents[1] / "data" / "snapshot"
REAL = pytest.mark.skipif(not (SNAPSHOT / "meta.json").exists(), reason="실제 사본(data/snapshot)이 없다")


def real_variants() -> list[dict]:
    return [json.loads(x) for x in (SNAPSHOT / "sys_상품종형.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]


def row(tab, **values):
    out = {c.name: None for c in TABS[tab].columns}
    assert not set(values) - set(out), set(values) - set(out)
    out.update(values)
    return out


def variant(vid, org, short, hosp=None, surgery=None, role="관문전용"):
    return row("sys_상품종형", 종형ID=vid, 기관코드=org, 공시상품명="시험보험", 종형명=f"간편({short})", 비교역할구분=role,
               심사유형="간편심사", 간편고지약칭=short, 적용시작일="2026-01-01", 고지최근소견개월=3, 고지입원수술년수=hosp,
               고지수술포함여부=surgery, 고지중대질병년수=5)


def book(*extra) -> Data:
    rows = [variant("EPOST_A", "EPOST", "3.2.5", 2, False, role="정밀비교"),
            variant("EPOST_B", "EPOST", "3.5.5", 5, False, role="정밀비교"),
            variant("HYUNDAI_A", "HYUNDAI", "3.2.5.5"),
            variant("HYUNDAI_B", "HYUNDAI", "3.0.5.5", 5),
            variant("HYUNDAI_C", "HYUNDAI", "3.3.5.5"),
            variant("HYUNDAI_D", "HYUNDAI", "3.5.0.5", 5, False),
            *extra]
    return Data({"sys_상품종형": rows})


def test_four_part_reading_and_matched_short():
    v = variant("H", "HYUNDAI", "3.2.5.5")
    assert NT.four_part(v) == NT.Four(3, 2, 5, 5) and NT.periods(v) == (2, 5)
    assert NT.matched_short(v) == "3.2.5" and NT.grade(v) == "3.2.5"
    assert NT.matched_short(variant("H", "HYUNDAI", "3.0.5.5")) is None            # 입원 고지 기간 0: 대응 없음
    assert NT.grade(variant("H", "HYUNDAI", "3.0.5.5")) == "3.0.5.5"
    three = variant("E", "EPOST", "3.2.5", 2, False)
    assert NT.four_part(three) is None and NT.periods(three) is None and NT.grade(three) == "3.2.5"
    assert NT.four_part({**v, "심사유형": "일반심사"}) is None
    assert NT.period_phrase(2, 5) == "2년 이내의 입원과 5년 이내의 수술"
    assert NT.period_phrase(5, 0) == "5년 이내의 입원" and NT.period_phrase(0, 5) == "5년 이내의 수술"
    assert NT.period_phrase(0, 0) is None


def test_question_step_uses_hospital_and_surgery_periods_separately():
    """네 자리 유형: 입원 이력은 입원 기간, 수술만 이력은 수술 기간으로 본다. 종형 표의 열이 비어도 자료 없음(미확인)이 되지 않는다."""
    v = variant("H", "HYUNDAI", "3.2.5.5")             # 고지입원수술년수가 빈 종형
    P = SA.Profile
    assert SA.question_step(v, P(since=1)) == (SA.STEP_PERIOD, SA.Q_HIT)              # 1년 전 입원: 2년 이내 입원에 해당
    assert SA.question_step(v, P(since=3)) == (SA.STEP_PERIOD, SA.Q_NONE)             # 3년 전 입원: 해당 없음
    assert SA.question_step(v, P(since=3, surgery_only=True)) == (SA.STEP_SURGERY, SA.Q_HIT)   # 3년 전 수술: 5년 이내 수술
    assert SA.question_step(v, P(since=5, surgery_only=True)) == (SA.STEP_PERIOD, SA.Q_NONE)
    assert SA.question_step(v, P()) == (None, SA.Q_NONE)
    no_surgery = variant("H", "HYUNDAI", "3.5.0.5", 5, False)
    assert SA.question_step(no_surgery, P(since=1, surgery_only=True)) == (SA.STEP_SURGERY, SA.Q_NONE)
    assert SA.question_step(no_surgery, P(since=1)) == (SA.STEP_PERIOD, SA.Q_HIT)
    no_hosp = variant("H", "HYUNDAI", "3.0.5.5", 5)
    assert SA.question_step(no_hosp, P(since=1)) == (SA.STEP_PERIOD, SA.Q_NONE)
    # 세 자리 유형은 그대로(열이 비면 자료 없음)
    assert SA.question_step(variant("K", "KYOBO", "3.2.5"), P(since=1)) == (SA.STEP_PERIOD, SA.Q_NODATA)


def test_matched_key_and_difference_sentence():
    data = book()
    assert SA.notice_key(data, "HYUNDAI_A") == "3·2·5·5"                 # 열쇠는 그대로(화면이 네 자리 열쇠로 행을 접는다)
    assert SA.matched_key(data, "HYUNDAI_A") == "3·2·5"
    assert SA.matched_key(data, "HYUNDAI_B") is None                     # 입원 고지 기간 0
    assert SA.matched_key(data, "HYUNDAI_C") is None                     # 당사에 3·3·5 유형이 없다
    r = SA.notice_reading(data, "HYUNDAI_A")
    assert r["입원년수"] == 2 and r["수술년수"] == 5 and r["대응열쇠"] == "3·2·5" and r["수술고지차이"] is True
    assert r["차이글"] == "현대해상은 2년 이내 입원과 함께 5년 이내 수술도 고지합니다. 우체국은 2년 이내 입원만 고지합니다."
    d = SA.notice_reading(data, "HYUNDAI_D")
    assert d["대응열쇠"] == "3·5·5" and d["수술고지차이"] is False and "수술은 고지하지 않습니다" in d["차이글"]
    c = SA.notice_reading(data, "HYUNDAI_C")
    assert c["대응열쇠"] is None and c["차이글"] is None and c["수술고지차이"] is None
    assert SA.notice_reading(data, "EPOST_A") is None


def test_notice_groups_add_matched_key_only_on_four_part_rows():
    data = book()
    groups = {g["열쇠"]: g for g in SA.notice_groups(data, "EPOST_A", [])}
    assert groups["3·2·5·5"]["대응열쇠"] == "3·2·5" and groups["3·2·5·5"]["대응기준"] is True
    assert groups["3·5·0·5"]["대응열쇠"] == "3·5·5" and groups["3·5·0·5"]["대응기준"] is False
    assert groups["3·0·5·5"]["대응열쇠"] is None
    assert "대응열쇠" not in groups["3·2·5"] and "대응열쇠" not in groups["3·5·5"]
    attrs = SA.notice_attributes(data)
    assert attrs["3·2·5·5"]["고지해석"]["대응열쇠"] == "3·2·5"
    assert all("고지해석" not in v for k, v in attrs.items() if len(k.split("·")) == 3)


def test_peer_and_lineup_matching_use_the_matched_grade():
    """담보 비교의 대응 종형 고르기: 네 자리 유형 정밀비교 종형도 대응하는 세 자리 유형과 같은 등급으로 고른다."""
    data = book(variant("HYUNDAI_P", "HYUNDAI", "3.2.5.5", role="정밀비교"),
                variant("HYUNDAI_Q", "HYUNDAI", "3.5.5", 5, True, role="정밀비교"))
    assert C._uw_key(data.variants["HYUNDAI_P"]) == C._uw_key(data.variants["EPOST_A"])
    vids = ["EPOST_A", "HYUNDAI_Q", "HYUNDAI_P"]
    assert C.peers(data, "EPOST_A", vids) == ["EPOST_A", "HYUNDAI_P"]
    assert C.peers(data, "EPOST_B", ["EPOST_B", "HYUNDAI_Q", "HYUNDAI_P"]) == ["EPOST_B", "HYUNDAI_Q"]


def test_gate_point_sentence_writes_hospital_and_surgery_periods_apart():
    """관문 포인트(G2)에서 네 자리 유형 종형의 고지 기간은 입원과 수술을 따로 적는다(G1_상대_기간_따로)."""
    data = book()
    text = SA._period_part(data, "HYUNDAI_A")
    assert text.endswith("2년 이내의 입원과 5년 이내의 수술을 고지 대상으로 합니다.")
    assert SA._period_part(data, "HYUNDAI_D").endswith("5년 이내의 입원을 고지 대상으로 합니다.")
    grouped = SA._period_groups(data, ["HYUNDAI_A", "HYUNDAI_D", "EPOST_A"])
    assert "2년 이내의 입원과 5년 이내의 수술을 고지 대상으로 합니다." in grouped
    assert "2년 이내의 입원을 고지 대상으로 합니다." in grouped


# ---------- 중대질병 이름의 표기 ----------
def test_disease_key_joins_only_the_confirmed_spellings():
    assert NT.disease_key("간경화") == NT.disease_key("간경화증") == "간경화증"
    assert NT.disease_key("뇌졸중") == NT.disease_key(" 뇌졸중증 ") == "뇌졸중증"
    # 범위가 다를 수 있는 이름은 묶지 않는다
    for a, b in (("특정뇌혈관질환", "뇌졸중증"), ("급성심근경색증", "심근경색"), ("제자리암", "암"),
                 ("투석중인 만성신부전증", "투석중인 만성신장질환")):
        assert NT.disease_key(a) != NT.disease_key(b), (a, b)
    # 비교에 쓰는 이름은 다시 바뀌지 않는다
    assert all(NT.disease_key(v) == v for v in NT.DISEASE_ALIASES.values())


def test_disease_split_reads_the_wider_name():
    """넓은 이름(특정뇌혈관질환)이 포함하는 질병은 다른 쪽만의 질병이 아니고, 넓은 이름은 따로 돌려준다. 표기가 달라도(뇌졸중) 같다."""
    assert NT.disease_split(["암", "뇌졸중"], ["암", "특정뇌혈관질환"]) == ([], [])
    assert NT.disease_split(["암", "특정뇌혈관질환", "치매"], ["암", "뇌졸중"]) == (["치매"], [("특정뇌혈관질환", ["뇌졸중"])])
    assert NT.disease_split(["특정뇌혈관질환"], ["암"]) == (["특정뇌혈관질환"], [])
    assert NT.disease_split(["특정뇌혈관질환"], ["특정뇌혈관질환", "뇌졸중증"]) == ([], [])
    # 포함 관계의 이름은 모두 비교에 쓰는 이름이다
    assert all(NT.disease_key(n) == n for k, parts in NT.DISEASE_PARTS.items() for n in (k, *parts))


@REAL
def test_real_disease_lists_have_no_unreviewed_name():
    """스냅샷의 고지중대질병목록에 새 이름이 들어오면 멈춘다. 이미 있는 질병의 다른 표기인지 고지 문항으로 확인하고, 같은 질병이면
    notice.DISEASE_ALIASES 에, 아니면 이 목록에 더한다."""
    reviewed = {"암", "협심증", "심근경색", "심장판막증", "간경화증", "뇌졸중증", "특정뇌혈관질환", "투석중인 만성신장질환", "투석중인 만성신부전증",
                "제자리암", "급성심근경색증", "치매", "경도이상의 인지기능장애", "알츠하이머", "파킨슨병", "외상성 뇌손상"}
    data = Data({"sys_상품종형": real_variants()})
    seen = {n for v in data.variants.values() for n in SA.disease_names(v) or []}
    assert seen - set(NT.DISEASE_ALIASES) <= reviewed, seen - set(NT.DISEASE_ALIASES) - reviewed


@REAL
def test_real_pairs_never_name_the_same_disease_on_both_sides():
    """우체국 간편심사 종형과 타사 간편심사 종형의 모든 쌍에서 한쪽만 고지 대상으로 하는 질병에 같은 질병이 양쪽에 나오지 않고, 질병 수의
    차이가 한쪽만 고지하는 질병 수의 차이와 같다. 한쪽의 넓은 질병(특정뇌혈관질환)이 포함하는 질병을 다른 쪽만의 질병으로 적지 않는다."""
    data = Data({"sys_상품종형": real_variants()})
    simple = [v for v, x in data.variants.items() if x.get("심사유형") == NT.SIMPLE and SA.disease_names(x)]
    ours = [v for v in simple if data.variants[v]["기관코드"] == "EPOST"]
    named = wider = 0
    for b in ours:
        for p in simple:
            diff = None if data.variants[p]["기관코드"] == "EPOST" else SA.scope_diff(data, b, p)
            if diff is None or "질병차이" not in diff[1]:
                continue
            named += 1
            values = diff[1]
            left, right = ({NT.disease_key(n) for n in values.get(k, [])} for k in ("우리만질병", "상대만질병"))
            assert not left & right, (b, p, left & right)
            assert values["우리수"] - values["상대수"] == len(left) - len(right), (b, p)
            asked = {NT.disease_key(n) for n in SA.disease_names(data.variants[p])}
            assert not left & {x for k in asked for x in NT.DISEASE_PARTS.get(k, ())}, (b, p, left)
            if "특정뇌혈관질환" in asked and "뇌졸중증" in {NT.disease_key(n) for n in SA.disease_names(data.variants[b])}:
                wider += 1
                assert "특정뇌혈관질환" not in right and values["상대넓은질병"] == ["특정뇌혈관질환"], (b, p)
                assert "우체국만 고지 대상으로 하는 질병: 뇌졸중증" not in values["질병차이"], (b, p)
    assert named and wider
