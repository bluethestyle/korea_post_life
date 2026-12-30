"""분석 화면을 8개사로 넓히기 위한 자료와 계산 쪽의 규칙(2026-12-02)과, 20개 기관으로 넓힌 회사 목록(2026-12-29).

- 표시 종형명(site/names.py): 같은 이름이 반복되는 종형명만 줄이고, 처음 세 회사의 종형명은 하나도 줄지 않는다.
- 고지 유형 열쇠(sales.notice_key): 간편고지약칭이 네 자리인 유형은 그 표기로 한 유형, 정하지 못하면 "미확인"(용어 대조표 91번).
- 회사 짧은 이름(lineup.SHORT), 간편 청약 제한 주석(sales.notes), 긴 종형 목록의 요약(sales.kinds_by_org),
  비교 요약지에 기본으로 담는 타사(sales.summary_peers), 관계 그래프 종형 노드 이름(graph build_data.type_label).
playwright, Pillow, pdfplumber 없이 돈다.
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

from postlife import config
from postlife.site import compare as C
from postlife.site import insights as I
from postlife.site import lineup
from postlife.site import names as N
from postlife.site import sales as SA
from postlife.site.model import Data, load
from postlife.site.relations import Relations

ROOT = Path(__file__).resolve().parents[1]
SNAPSHOT = ROOT / "data" / "snapshot"
REAL = pytest.mark.skipif(not (SNAPSHOT / "meta.json").exists(), reason="실제 사본(data/snapshot)이 없다")
THREE = ("EPOST", "HANWHALIFE", "SAMSUNGFIRE")

HY = "1종(표준형(간편맞춤고지)) 2형(납입면제미적용형) 간편맞춤고지({})"
ME = "통합간편심사형 2형(해약환급금미지급형(납입후50%)) 1종(보험료 납입면제 미적용형) {}간편심사형"


def variant(vid: str, org: str, name: str, **kw) -> dict:
    row = {"종형ID": vid, "기관코드": org, "종형명": name, "공시상품명": kw.pop("product", "상품"), "심사유형": "간편심사",
           "간편고지약칭": "3.2.5", "고지최근소견개월": 3, "고지입원수술년수": 2, "고지중대질병년수": 5,
           "비교역할구분": "정밀비교", "판매종료일": None, "적용시작일": "2026-11-01"}
    row.update(kw)
    return row


def data_of(*rows: dict) -> Data:
    return Data({"sys_상품종형": list(rows)}, {"snapshot_at": "2026-12-02T10:00:00+09:00"})


# ---------- 표시 종형명 ----------
def test_short_kind_drops_only_repeated_names():
    assert N.short_kind(HY.format("3.2.2.5")) == "간편맞춤고지(3.2.2.5)"
    assert N.short_kind(ME.format("325")) == "325간편심사형"
    assert N.short_kind(ME.format("3.10.5")) == "3.10.5간편심사형"
    assert N.short_kind("355입원,수술고지간편심사형 2형(해약환급금미지급형(납입후50%)) 1종(보험료 납입면제 미적용형) "
                        "355입원고지간편심사형") == "355입원고지간편심사형"
    # 줄이지 않는 것: 마지막 낱말에 글자 이름이 없다, 낱말이 하나, 앞 낱말과 겹치는 글자가 없다, 유형 표기가 없다
    for name in ("7종(해약환급금 미지급형) 355·5", "간편가입형(1년)", "3종 2형(간편고지형 3.5.5)",
                 "3종 1형[간편고지형(유해약환급금형) 3.10.5]", "1종(일반가입)[해약환급금50%지급형, 종신]",
                 "간편심사형(3.5.5)(해약환급금 미지급형)(계약자적립액 미지급형)(납입면제미적용형)", "일반심사형 1종(보험료 납입면제 미적용형)",
                 "1종(일반형)", "무해약환급금형/325", "단일", ""):
        assert N.short_kind(name) is None, name
    assert N.words("1종(보험료 납입면제 미적용형) 325간편심사형") == ["1종(보험료 납입면제 미적용형)", "325간편심사형"]


def test_kind_name_keeps_the_full_name_when_the_short_one_would_clash():
    d = data_of(variant("H1", "HYUNDAI", HY.format("3.2.2.5")), variant("H2", "HYUNDAI", HY.format("3.5.5.5")),
                variant("X1", "MERITZ", ME.format("325")), variant("X2", "MERITZ", "325간편심사형"),
                variant("K1", "KYOBO", "간편맞춤고지(3.2.2.5)"))
    assert N.kind_name(d, "H1") == "간편맞춤고지(3.2.2.5)" and N.kind_name(d, "H2") == "간편맞춤고지(3.5.5.5)"
    assert N.kind_name(d, "X1") == ME.format("325")          # 같은 회사에 이미 그 이름의 종형이 있다
    assert N.kind_name(d, "K1") == "간편맞춤고지(3.2.2.5)"   # 다른 회사의 이름과는 겹쳐도 된다(회사 이름이 앞에 붙는다)
    assert SA._peer_name(d, "H1") == "현대해상 간편맞춤고지(3.2.2.5)"
    assert SA._variant_info(d, "H1")["종형명"] == "간편맞춤고지(3.2.2.5)"


def test_kind_name_of_options_only_starts_with_the_underwriting_type():
    """종형명이 대괄호로 적은 선택 사항뿐이면 심사 유형을 앞에 적는다. 공시 종형명은 그대로다."""
    plain = "[기본형] [특약유형S]"
    d = data_of(variant("M1", "MIRAEASSET", plain, 심사유형="일반심사", 간편고지약칭="일반", product="M-시험 건강보험 무배당"),
                variant("M2", "MIRAEASSET", f"간편고지형(2) {plain}"), variant("M3", "MIRAEASSET", "[기본형]", 심사유형=None),
                variant("E1", "EPOST", "1종(일반가입)[순수형]", 심사유형="일반심사"))
    assert N.kind_name(d, "M1") == N.phrase_kind(d, "M1") == f"일반심사형 {plain}" and d.variants["M1"]["종형명"] == plain
    assert SA._peer_name(d, "M1") == f"미래에셋생명 일반심사형 {plain}"
    assert SA.full_name(d, "M1") == f"미래에셋생명 M-시험 건강보험 무배당 일반심사형 {plain}"
    assert N.kind_name(d, "M2") == f"간편고지형(2) {plain}" and N.kind_name(d, "M3") == "[기본형]"
    assert N.kind_name(d, "E1") == "1종(일반가입)[순수형]"
    assert [N.option_only(x) for x in (plain, "[기본형][특약유형S]", "기본형 [특약유형S]", "", "단일")] == [True, True, False, False, False]


@REAL
def test_real_names_of_the_first_three_companies_do_not_change():
    rows = [json.loads(x) for x in (SNAPSHOT / "sys_상품종형.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
    d = Data({"sys_상품종형": rows})
    for r in rows:
        name = N.kind_name(d, r["종형ID"])
        if r["기관코드"] in THREE:
            assert name == r["종형명"], r["종형ID"]
        assert name.count("간편맞춤고지") <= 1, (r["종형ID"], name)
    # 같은 회사 안에서 표시 이름이 겹치지 않는다
    seen = {}
    for r in rows:
        key = (r["기관코드"], N.kind_name(d, r["종형ID"]))
        assert seen.setdefault(key, r["종형ID"]) == r["종형ID"] or r["종형명"] == d.variants[seen[key]]["종형명"], key


# ---------- 고지 유형 열쇠 ----------
def test_notice_key_four_part_codes_and_unknown():
    d = data_of(
        variant("A", "HYUNDAI", "a", 간편고지약칭="3.2.5.5", 고지입원수술년수=None),
        variant("B", "HYUNDAI", "b", 간편고지약칭="3.5.0.5", 고지입원수술년수=5),
        variant("C", "HYUNDAI", "c", 간편고지약칭="3.2.5"),
        variant("D", "MERITZ", "d", 간편고지약칭="3.5.5(수술)", 고지입원수술년수=None),
        variant("E", "MERITZ", "e", 심사유형="일반심사", 간편고지약칭="일반"),
        variant("F", "KYOBO", "f", 심사유형=None))
    keys = {v: SA.notice_key(d, v) for v in "ABCDEF"}
    assert keys == {"A": "3·2·5·5", "B": "3·5·0·5", "C": "3·2·5", "D": "미확인", "E": "일반심사", "F": "미확인"}
    assert SA.NOTICE_UNKNOWN == "미확인"
    order = sorted(set(keys.values()), key=SA._notice_order)
    assert order == ["3·2·5", "3·2·5·5", "3·5·0·5", "일반심사", "미확인"]


@REAL
def test_real_notice_keys_have_no_unknown_on_every_company():
    data = load(SNAPSHOT, "all")
    keys = {v: SA.notice_key(data, v) for v in data.variants}
    assert "모름" not in keys.values() and SA.NOTICE_UNKNOWN not in keys.values()
    for v, k in keys.items():
        short = str(data.variants[v].get("간편고지약칭") or "")
        if SA.FOUR_PART.fullmatch(short):
            assert k == short.replace(".", "·"), v


# ---------- 회사 짧은 이름 ----------
def test_short_names_are_set_for_every_loaded_company():
    """시트에 적재한 20개 기관의 짧은 이름을 모두 정해 둔다. 줄이는 이름은 우체국보험과, 이름에 생명보험사임이 드러나는 둘뿐이다."""
    names = {**config.LIFE, **config.NONLIFE, "EPOST": config.INSTITUTIONS["EPOST"]}
    assert len(lineup.SHORT) == 20 and set(lineup.SHORT) <= set(names)
    assert {k: v for k, v in lineup.SHORT.items() if v != names[k]} == {"EPOST": "우체국", "KBLIFE": "KB라이프", "METLIFE": "메트라이프"}


@REAL
def test_every_company_in_the_snapshot_has_a_short_name():
    rows = [json.loads(x) for x in (SNAPSHOT / "sys_상품종형.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
    assert {r["기관코드"] for r in rows} <= set(lineup.SHORT)


def test_short_names_of_the_eight_companies():
    assert {k: lineup.SHORT[k] for k in THREE} == {"EPOST": "우체국", "HANWHALIFE": "한화생명", "SAMSUNGFIRE": "삼성화재"}
    for code in ("MERITZ", "SAMSUNGLIFE", "KBLIFE", "KYOBO", "HYUNDAI"):
        assert lineup.SHORT[code] and len(lineup.SHORT[code]) <= len(config.INSTITUTIONS[code]), code
    assert len(set(lineup.SHORT.values())) == len(lineup.SHORT)


# ---------- 간편 청약 제한 주석 ----------
def test_simple_rule_note_names_only_the_companies_with_a_source():
    three = data_of(*(variant(f"{c}_1", c, "x") for c in THREE))
    assert SA.notes(three) == [dict(x) for x in SA.NOTES]          # 세 회사면 글과 출처가 지금 그대로다
    more = data_of(*(variant(f"{c}_1", c, "x") for c in (*THREE, "HYUNDAI", "KYOBO", "SAMSUNGLIFE")))
    by = {x["열쇠"]: x for x in SA.notes(more)}
    rule = by[SA.SIMPLE_RULE_KEY]
    base = next(x for x in SA.NOTES if x["열쇠"] == SA.SIMPLE_RULE_KEY)
    assert rule["글"].startswith(base["글"] + " ")
    scope = rule["글"][len(base["글"]) + 1:]
    assert scope.startswith("사업방법서에서 이 규정을 확인한 회사는 우체국보험, 한화생명, 삼성화재, 현대해상이고, ")
    assert "교보생명" in scope and "삼성생명" in scope and scope.endswith("사업방법서에서는 같은 규정을 확인하지 못했습니다.")
    assert SA.SIMPLE_RULE_SOURCES["HYUNDAI"] in rule["출처"]
    assert "교보" not in rule["출처"] and "삼성생명" not in rule["출처"]
    assert rule["출처"].endswith(SA.SIMPLE_RULE_TAIL)
    assert {k: v for k, v in by.items() if k != SA.SIMPLE_RULE_KEY} == {x["열쇠"]: x for x in SA.NOTES if x["열쇠"] != SA.SIMPLE_RULE_KEY}
    # 화면의 회사가 모두 규정을 확인한 회사면 글은 그대로이고 출처만 늘어난다
    sure = data_of(*(variant(f"{c}_1", c, "x") for c in (*THREE, "MERITZ")))
    rule = next(x for x in SA.notes(sure) if x["열쇠"] == SA.SIMPLE_RULE_KEY)
    assert rule["글"] == base["글"] and SA.SIMPLE_RULE_SOURCES["MERITZ"] in rule["출처"]
    for x in SA.notes(more):
        assert not [w for w in SA.FORBIDDEN if w in x["글"]], x["열쇠"]


def _rule_text(*codes: str) -> tuple[str, str]:
    base = next(x for x in SA.NOTES if x["열쇠"] == SA.SIMPLE_RULE_KEY)
    rule = next(x for x in SA.notes(data_of(*(variant(f"{c}_1", c, "x") for c in codes))) if x["열쇠"] == SA.SIMPLE_RULE_KEY)
    assert rule["글"].startswith(base["글"] + " ")
    return rule["글"][len(base["글"]) + 1:], rule["출처"]


def test_simple_rule_note_counts_the_other_companies_when_there_are_many():
    """규정을 확인한 회사가 아닌 회사가 넷 이상이면 이름 대신 수를 적고, 재심사나 안내 규정을 확인한 회사와 확인하지 못한 회사를 나눠 적는다."""
    known, guided = tuple(SA.SIMPLE_RULE_SOURCES), SA.SIMPLE_RULE_GUIDED
    assert {"DB", "KB", "NHFIRE", "HEUNGKUKFIRE"} <= set(known) and not set(known) & set(guided)
    assert {"HANWHAFIRE", "METLIFE", "SHINHANLIFE", "TONGYANG", "LOTTE", "KYOBO", "SAMSUNGLIFE"} <= set(guided)
    assert set(known) | set(guided) == set(lineup.SHORT)          # 적재한 20개 기관을 모두 나누어 두었다
    text, source = _rule_text(*known, *guided)
    first, rest = text.split("입니다. ")
    assert all(config.INSTITUTIONS[c] in first for c in known)
    assert rest == (f"그 밖의 {len(guided)}개사의 사업방법서에는 일반심사 상품에 가입한 뒤 간편심사 상품을 추가로 청약하는 고객을 재심사하거나 "
                    "일반심사 상품으로 안내하는 규정이 있습니다.")
    assert all(SA.SIMPLE_RULE_SOURCES[c] in source for c in known) and "확인하지 못했습니다" not in text
    # 표에 없는 회사가 섞이면 확인하지 못한 회사의 수를 따로 적고, 모두 표에 없으면 확인하지 못했다고만 적는다
    mixed, _ = _rule_text("EPOST", *guided[:3], "LINA", "KDBLIFE")
    assert "그 밖의 5개사 가운데 3개사의 사업방법서에는 " in mixed
    assert mixed.endswith("2개사의 사업방법서에서는 관련 규정을 확인하지 못했습니다.")
    none, _ = _rule_text("EPOST", "LINA", "KDBLIFE", "SYNLIFE01", "SYNLIFE02")
    assert none.endswith("그 밖의 4개사의 사업방법서에서는 같은 규정을 확인하지 못했습니다.")
    for t in (text, mixed, none):
        assert not [w for w in SA.FORBIDDEN if w in t]


# ---------- 긴 종형 목록의 요약 ----------
def test_kinds_by_type_counts_the_simple_types():
    d = data_of(*(variant(f"HYUNDAI_{i}", "HYUNDAI", f"종형{i}", 간편고지약칭=g)
                  for i, g in enumerate(("3.5.5.5", "3.2.5", "3.5.5", "3.2.5", "3.10.5"))))
    vids = list(d.variants)
    assert SA.kinds_by_type(d, vids[:3]) == SA.and_join(SA._peer_name(d, v) for v in vids[:3])
    assert SA.kinds_by_type(d, vids) == "3.2.5 유형 2개, 3.5.5 유형 2개, 3.10.5 유형 1개"


def test_kinds_by_org_summarises_long_lists_by_company():
    d = data_of(variant("HANWHALIFE_1", "HANWHALIFE", "간편가입형(0년)"),
                *(variant(f"HYUNDAI_{i}", "HYUNDAI", HY.format(f"3.{i}.{i}.5")) for i in range(1, 4)),
                variant("KYOBO_1", "KYOBO", "무해약환급금형/305"))
    three = ["HANWHALIFE_1", "HYUNDAI_1", "KYOBO_1"]
    assert SA.kinds_by_org(d, three) == SA.and_join(SA._peer_name(d, v) for v in three)
    every = ["KYOBO_1", "HYUNDAI_1", "HYUNDAI_2", "HANWHALIFE_1", "HYUNDAI_3"]
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(config, "SCREEN_ORGS", ("EPOST", "HANWHALIFE", "KYOBO", "HYUNDAI"))
        assert SA.kinds_by_org(d, every) == "한화생명 1개, 교보생명 1개, 현대해상 3개, 모두 5개"


def _near_note(*rows: dict):
    """기준 종형(3.5.5 유형)의 비교 범위 안내 가운데 가까운 유형 문장의 값과 문장. 문장이 없으면 (None, 전체 안내)."""
    d = data_of(variant("EPOST_B", "EPOST", "2종(간편가입355)", 간편고지약칭="3.5.5"), *rows)
    ctx = SA._Ctx(d, None, Relations([]))
    note = SA.scope_note(ctx, "EPOST_B")
    if note is None or "라_가까운유형" not in note[0]:
        return None, SA.scope_note_text(ctx, "EPOST_B")
    return note[1], SA.render("라_가까운유형", note[1])


def test_near_type_note_counts_only_companies_compared_with_another_type():
    gate = {"비교역할구분": "인수기준비교", "간편고지약칭": "3.5.5"}
    # 한화생명과 교보생명은 3.5.5 유형의 인수기준만 수집해 다른 유형과 비교하고, 삼성생명(3.5.5)과 현대해상(3.5.5.5, 대응 유형 3.5.5)은
    # 같은 유형의 정밀비교 종형이 있어 그 종형과 비교한다. 메리츠화재는 담보를 비교할 종형이 없다
    other = [variant("HANWHALIFE_G", "HANWHALIFE", "간편가입형(5년)", **gate),
             variant("HANWHALIFE_P", "HANWHALIFE", "간편가입형(2년)", 간편고지약칭="3.2.5"),
             *(variant(f"KYOBO_G{i}", "KYOBO", f"무해약환급금형/355-{i}", **gate) for i in range(3)),
             variant("KYOBO_P", "KYOBO", "무해약환급금형/325", 간편고지약칭="3.2.5")]
    same = [variant("SAMSUNGLIFE_G", "SAMSUNGLIFE", "3종 1형(3.5.5)", **gate),
            variant("SAMSUNGLIFE_P", "SAMSUNGLIFE", "3종 2형(3.5.5)", 간편고지약칭="3.5.5"),
            *(variant(f"HYUNDAI_G{i}", "HYUNDAI", f"간편맞춤고지(3.5.5)-{i}", **gate) for i in range(5)),
            variant("HYUNDAI_P", "HYUNDAI", "간편맞춤고지(3.5.5.5)", 간편고지약칭="3.5.5.5")]
    alone = [variant("MERITZ_G", "MERITZ", "355간편심사형", **gate)]
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(config, "SCREEN_ORGS", ("EPOST", "HANWHALIFE", "MERITZ", "SAMSUNGLIFE", "KYOBO", "HYUNDAI"))
        values, text = _near_note(*other, *same, *alone)
        assert values["관문만종형"] == "한화생명 1개, 교보생명 3개, 모두 4개"
        assert values["가까운종형"].count("한화생명") == values["가까운종형"].count("교보생명") == 1
        assert not [w for w in ("삼성생명", "현대해상", "메리츠화재") if w in text]
        # 다른 유형과 비교한 회사가 없으면 셀 종형이 없으므로 문장을 내지 않는다
        values, text = _near_note(*same, *alone)
        assert values is None and "인수기준만 수집" not in (text or "")


# ---------- 비교 요약지에 담는 타사 ----------
def test_summary_peers_prefer_the_same_simple_type_in_screen_order():
    rows = [variant("EPOST_B", "EPOST", "2종(간편가입325)", 간편고지약칭="3.2.5"),
            variant("HYUNDAI_P", "HYUNDAI", "p", 간편고지약칭="3.5.5"),
            variant("KBLIFE_P", "KBLIFE", "p", 간편고지약칭="3.5.5"),
            variant("KYOBO_P", "KYOBO", "p", 간편고지약칭="3.2.5"),
            variant("MERITZ_P", "MERITZ", "p", 간편고지약칭="3.2.5"),
            variant("SAMSUNGFIRE_P", "SAMSUNGFIRE", "p", 간편고지약칭="3.2.5"),
            variant("HANWHALIFE_P", "HANWHALIFE", "p", 간편고지약칭="3.2.5")]
    d = data_of(*rows)
    peers = [r["종형ID"] for r in rows[1:]]
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(config, "SCREEN_ORGS", ("EPOST", "HANWHALIFE", "SAMSUNGFIRE", "MERITZ", "SAMSUNGLIFE", "KBLIFE", "KYOBO",
                                           "HYUNDAI"))
        assert SA.summary_peers(d, "EPOST_B", peers) == ["HANWHALIFE", "SAMSUNGFIRE", "MERITZ"]
        # 같은 유형이 한 곳뿐이면 화면 차례로 둘째 회사를 채운다
        assert SA.summary_peers(d, "EPOST_B", ["HYUNDAI_P", "KBLIFE_P", "KYOBO_P"]) == ["KBLIFE", "KYOBO"]
        # 같은 유형이 없으면 화면 차례로 두 곳
        assert SA.summary_peers(d, "EPOST_B", ["HYUNDAI_P", "KBLIFE_P"]) == ["KBLIFE", "HYUNDAI"]
        assert SA.summary_peers(d, "EPOST_B", ["HYUNDAI_P"]) == ["HYUNDAI"] and SA.summary_peers(d, "EPOST_B", []) == []
    # 세 회사면 두 타사가 모두 들어간다
    assert SA.summary_peers(d, "EPOST_B", ["SAMSUNGFIRE_P", "HANWHALIFE_P"]) == ["HANWHALIFE", "SAMSUNGFIRE"]


# ---------- 화면에 올린 회사와 차례 ----------
def test_screen_orgs_are_the_twenty_institutions_in_the_agreed_order():
    """화면에 올린 회사는 우체국과 타사 19곳이다(2026-12-29). 기존 8개사가 앞에 그대로 있고, 그 뒤에 생명보험사, 손해보험사가 온다."""
    orgs = config.SCREEN_ORGS
    assert len(orgs) == len(set(orgs)) == 20 and set(orgs) <= set(config.INSTITUTIONS)
    assert orgs[:8] == ("EPOST", "HANWHALIFE", "SAMSUNGFIRE", "MERITZ", "SAMSUNGLIFE", "KBLIFE", "KYOBO", "HYUNDAI")
    assert set(orgs[8:14]) <= set(config.LIFE) and set(orgs[14:]) <= set(config.NONLIFE)
    assert all(o in lineup.SHORT for o in orgs)


def test_screen_order_follows_the_agreed_company_order():
    """화면 자료의 종형 차례(Data.screen_order)는 config.SCREEN_ORGS 의 회사 차례이고, 회사 안의 차례는 variant_order 와 같다.
    목록에 없는 회사는 기관코드 차례로 뒤에 둔다. 비교 종형(insights.base_variants, compare.peers)도 이 차례다."""
    d = data_of(variant("Z1", "ZZNEW", "z"), variant("A1", "AANEW", "a"), variant("D1", "DB", "d"), variant("K1", "KB", "k"),
                variant("H1", "HANWHALIFE", "h", 적용시작일="2026-01-01"), variant("H2", "HANWHALIFE", "h2"),
                variant("S1", "SAMSUNGFIRE", "s"), variant("E1", "EPOST", "e"))
    assert d.screen_order == ["E1", "H2", "H1", "S1", "K1", "D1", "A1", "Z1"]
    assert d.variant_order == ["E1", "A1", "D1", "H2", "H1", "K1", "S1", "Z1"]
    vids, bases = I.base_variants(d)
    assert vids == d.screen_order and bases == ["E1"]
    assert SA.gate_targets(d) == d.screen_order
    orgs = [d.variants[v]["기관코드"] for v in C.peers(d, "E1", vids)]
    assert orgs == ["EPOST", "HANWHALIFE", "SAMSUNGFIRE", "KB", "DB", "AANEW", "ZZNEW"] == lineup.company_codes(d)


@REAL
def test_loaded_companies_are_all_on_the_screen_and_the_default_summary_peers_stay():
    """주간 마감 자료의 회사가 모두 화면에 있고, 처음 여는 기준 종형과 비교 요약지에 기본으로 담는 타사 셋은 8개사 화면과 같다."""
    rows = [json.loads(x) for x in (SNAPSHOT / "sys_상품종형.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
    assert {r["기관코드"] for r in rows} == set(config.SCREEN_ORGS)
    sales = json.loads((ROOT / "proto_src" / "console4" / "sales.json").read_text(encoding="utf-8"))
    first = sales["기준종형"][0]
    assert first["표시이름"] == "간편한건강보험 2606 2종(간편가입325)"
    assert sales["기준별"][first["종형ID"]]["요약지타사"] == ["HANWHALIFE", "SAMSUNGFIRE", "MERITZ"]


# ---------- 관계 그래프 종형 노드 이름 ----------
def _graph():
    spec = importlib.util.spec_from_file_location("graph_build_data_8", ROOT / "proto_src" / "graph" / "build_data.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_type_label_does_not_repeat_a_type_name_inside_the_product():
    G = _graph()
    v = {"공시상품명": "무배당현대해상퍼펙트플러스종합보험(세만기형)(Hi2610) 1종(일반형), 2종(납입면제형)", "종형명": "1종(일반형)"}
    assert G.type_label(v) == v["공시상품명"]
    w = {"공시상품명": "(무)현대해상내삶엔(3N)맞춤간편건강보험(세만기형)(Hi2607) 1종(표준형)(간편맞춤고지)",
         "종형명": HY.format("3.2.2.5")}
    assert G.type_label(w, "간편맞춤고지(3.2.2.5)") == w["공시상품명"] + " 간편맞춤고지(3.2.2.5)"
    assert G.type_label(w) == w["공시상품명"] + " " + w["종형명"]          # 표시 이름을 주지 않으면 공시 종형명
