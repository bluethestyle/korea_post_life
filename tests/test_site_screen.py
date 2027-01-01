"""화면 비교 대상과 기본값(site/screen.py), 보장 범위 한정 종형(insights.coverage_scope)의 비교 범위, 기준 종형 차례(insights.order_bases),
등급별 대표 종형(lineup.pick_lineup)의 우리 종형 고르기. 자료는 손으로 지어낸 회사다(test_site_sales 의 Book). 공시 원문은 옮기지 않는다.
"""
import json
import re
from pathlib import Path

import pytest

from postlife import config
from postlife.site import compare
from postlife.site import console4 as C4
from postlife.site import extra_cover as XC
from postlife.site import insights as I
from postlife.site import lineup
from postlife.site import sales as S
from postlife.site import scope as SCOPE
from postlife.site import screen as SC
from postlife.site.model import Data, load
from postlife.site.relations import load_relations

from test_site_sales import E1, E5, EG, H1, HG, NAMES, REL, S1, Book, fill, row, std

RIVALS = len(config.SCREEN_ORGS) - 1       # 화면에 올린 타사 수(우체국을 뺀 회사 수)

E2, ET, EO = "EPOST_E2_aaaaaa", "EPOST_ET_aaaaaa", "EPOST_EO_aaaaaa"
EC, EB = "EPOST_EC_aaaaaa", "EPOST_EB_aaaaaa"
H0 = "HANWHALIFE_H0_bbbbbb"
ASK305 = (3, 0, 5, False, 3)
EXTRA = [
    (E2, "EPOST", "2종(간편가입325)", "간편심사", "3.2.5", (3, 2, 5, False, 6), "갱신", "표준형", "2026-06-17", [(20, 80)]),
    (ET, "EPOST", "단일", "일반심사", "일반", (None,) * 5, "비갱신", "표준형", "2025-04-03", [(15, 65)]),
    (EO, "EPOST", "2종(간편가입)", "간편심사", "3.2.5", (3, 2, 5, False, 6), "비갱신", "표준형", "2026-09-16", [(15, 70)]),
    (EC, "EPOST", "1종(간편가입)[암보장형]", "간편심사", "3.0.5", ASK305, "갱신", "표준형", "2025-04-03", [(30, 80)]),
    (EB, "EPOST", "1종(간편가입)[2대질병보장형]", "간편심사", "3.0.5", ASK305, "갱신", "표준형", "2025-04-03", [(30, 80)]),
    (H0, "HANWHALIFE", "간편가입형(0년)", "간편심사", "3.0.5", ASK305, "비갱신", "표준형", "2026-10-01", [(15, 80)]),
]
EOG, EOT, EXG = "EPOST_EOG_aaaaaa", "EPOST_EOT_aaaaaa", "EPOST_EXG_aaaaaa"
# 대표 종형만 쓰는 상품(하나로OK 흉내)의 관문전용 종형 둘과, 그 설정에 없는 우리 상품의 관문전용 종형 하나.
# EOG 는 주계약 가입나이 추출 오류(최저 가입나이 15세)를 흉내 내 대표 종형(EO, 15~70세)과 같은 나이로 둔다.
GATE_EXTRA = [
    (EOG, "EPOST", "2종(간편가입)[표준형, 종신]", "간편심사", "3.2.5", (3, 2, 5, False, 6), "비갱신", "표준형", "2026-09-16",
     [(15, 70)]),
    (EOT, "EPOST", "1종(일반가입)[표준형, 90,100세]", "일반심사", "일반", (None,) * 5, "비갱신", "표준형", "2026-09-16",
     [(15, 70)]),
    (EXG, "EPOST", "단일(간편가입)", "간편심사", "3.5.5", (3, 5, 5, False, 6), "비갱신", "표준형", "2026-09-16", [(15, 75)]),
]
PRODUCT = {E1: "EPOST_SIMPLE", E5: "EPOST_SIMPLE", EG: "EPOST_SIMPLE", E2: "EPOST_SIMPLE", ET: "EPOST_TOTAL",
           EO: "EPOST_HANAROOK_WHOLE", EC: "EPOST_MORESIMPLE_CANCER", EB: "EPOST_MORESIMPLE_2CI",
           EOG: "EPOST_HANAROOK_WHOLE", EOT: "EPOST_HANAROOK_TERM", EXG: "EPOST_GATE_TEST"}
TITLE = {"EPOST_SIMPLE": "무배당 우체국간편한건강보험(20년갱신형) 2606", "EPOST_TOTAL": "무배당 우체국통합건강보험 2504",
         "EPOST_HANAROOK_WHOLE": "무배당 우체국하나로OK보험 2609", "EPOST_HANAROOK_TERM": "무배당 우체국하나로OK보험 2609",
         "EPOST_GATE_TEST": "무배당 우체국시험보험 2609",
         "EPOST_MORESIMPLE_CANCER": "무배당 우체국더간편건강보험(갱신형) 2504",
         "EPOST_MORESIMPLE_2CI": "무배당 우체국더간편건강보험(갱신형) 2504"}


LIVING = "STD_CM_LIVING_T"         # 공통보장의 생활자금 담보(건강관리자금 흉내. 생존 시 지급)
LIVING_OTHER = "STD_CA_LIVING_T"   # 암보장의 생활자금 담보(공통보장이 아니므로 보장 범위를 정할 때 센다)


def make(extra=EXTRA, setting=None, wide_limited=False, gate=(), living=False, living_only=False, living_other=False) -> Data:
    """Book 에 화면 구성 변경을 흉내 낸 종형을 더한 자료. H0 과 gate 의 종형은 관문전용(인수기준만 수집)이다.
    living 이 참이면 범위 한정 종형 EC, EB 와 타사 종형에 공통보장의 생활자금 담보(LIVING)를 더한다(화면 범위를 사전 전체로 넓힌
    때의 더간편건강보험 2504 흉내). living_only 가 참이면 EC 는 암보장 담보 없이 LIVING 만 가진다. living_other 가 참이면 EB 에
    암보장의 생활자금 담보(LIVING_OTHER)를 더한다."""
    b = Book(extra=extra)
    fill(b)
    b.t["hum_표준담보사전"].append(std("STD_CV_X", "뇌심장보장", "뇌심장 시험", "진단"))
    b.t["hum_표준담보사전"].append(std(LIVING, "공통보장", "건강관리자금 시험", "생활자금"))
    b.t["hum_표준담보사전"].append(std(LIVING_OTHER, "암보장", "암 생활자금 시험", "생활자금"))
    for r in b.t["sys_상품종형"]:
        vid = r["종형ID"]
        if vid in PRODUCT:
            r["모상품ID"] = PRODUCT[vid]
            r["공시상품명"] = f"{TITLE[PRODUCT[vid]]} {r['종형명']}"
        if vid == H0 or vid in gate:
            r["비교역할구분"] = "관문전용"
    vids = {r["종형ID"] for r in b.t["sys_상품종형"]}
    if EC in vids and not living_only:
        b.ben(EC, "STD_CA_B"); b.ben(EC, "STD_CA_U")                      # 암보장만
        if wide_limited:
            b.ben(EC, "STD_CM_WIDE")                                      # 공통보장 담보가 있으면 종합형
    if EB in vids:
        b.ben(EB, "STD_BR_C"); b.ben(EB, "STD_HT_ONLY")                   # 뇌혈관보장, 심장보장만
    if E2 in vids:
        b.ben(E2, "STD_CA_B"); b.ben(E2, "STD_CM_WIDE")
    if EO in vids:
        b.ben(EO, "STD_CM_WIDE")
    b.peers("STD_CV_X")                                                   # 타사만 가진 뇌심장보장 담보
    if living or living_only:
        for v in (EC, EB):
            if v in vids:
                b.ben(v, LIVING)                                          # 범위 한정 종형이 가진 공통보장 생활자금 담보
        b.peers(LIVING)
    if living_other and EB in vids:
        b.ben(EB, LIVING_OTHER)
    if setting:
        b.t["hum_기준값"] = [row("hum_기준값", 기준키=k, 문자값=v) for k, v in setting.items()]
    return Data(b.t)


@pytest.fixture(scope="module")
def data():
    return make()


# ---------- 보장 범위 판정 ----------
def test_coverage_scope_by_bracket_and_majors(data):
    assert I.coverage_scope(data, EC) == ["암보장"]
    assert I.coverage_scope(data, EB) == ["뇌혈관보장", "심장보장", "뇌심장보장"]      # 둘 가운데 하나라도 있으면 뇌심장보장도
    assert I.coverage_scope(data, E1) is None                                       # 종형명에 [..보장형] 표기가 없으면 종합형
    assert I.coverage_scope(make(wide_limited=True), EC) is None                     # 공통보장 담보가 있으면 종합형
    bare = make(extra=[x for x in EXTRA if x[0] != EB])
    assert I.coverage_scope(bare, EC) == ["암보장"]


def test_living_support_in_common_cover_does_not_make_a_limited_variant_general():
    """공통보장의 생활자금 담보(건강관리자금 같은 생존, 납입 지원 급부)는 범위 한정 여부와 비교 범위를 정할 때 세지 않는다
    (insights.scope_neutral). 공통보장의 다른 담보는 지금처럼 종합형으로 만들고, 다른 대분류의 생활자금 담보는 그 대분류로 센다."""
    d = make(living=True)
    assert LIVING in I.Holding(d, EC).has and LIVING in I.Holding(d, EB).has
    assert I.scope_neutral(d.std[LIVING]) and I.SCOPE_NEUTRAL_TYPES == ("생활자금",)
    assert not I.scope_neutral(d.std["STD_CM_WIDE"]) and not I.scope_neutral(d.std[LIVING_OTHER])
    assert I.coverage_scope(d, EC) == ["암보장"]
    assert I.coverage_scope(d, EB) == ["뇌혈관보장", "심장보장", "뇌심장보장"]
    assert I.coverage_scope(d, E2) is None and I.coverage_scope(d, E1) is None     # 종합형은 그대로
    assert I.coverage_scope(make(living=True, wide_limited=True), EC) is None       # 공통보장의 입원 담보가 있으면 종합형
    # 생활자금 담보만 가진 범위 한정 종형은 가진 담보가 없는 것과 같다(종합형으로 둔다)
    only = make(living_only=True)
    assert I.Holding(only, EC).has == {LIVING} and I.coverage_scope(only, EC) is None
    # 다른 대분류(암보장)의 생활자금 담보는 센다: 2대질병보장형이 가지면 암보장도 범위에 든다
    other = make(living=True, living_other=True)
    assert I.coverage_scope(other, EB) == ["암보장", "뇌혈관보장", "심장보장", "뇌심장보장"]


def test_limited_base_with_living_support_keeps_its_label_rows_and_notes():
    """생활자금 담보를 더해도 범위 한정 종형의 전용표시, 보장범위, 범위안내, 담보 비교 행, 고객군 지도의 전용 상품 칸이 그대로이고,
    더한 담보는 비교 범위 밖 담보 수에만 들어간다."""
    plain, living = make(), make(living=True)
    out = {}
    for name, d in (("plain", plain), ("living", living)):
        analysis = I.analyze(d, REL)
        sales_obj = S.export(d, analysis, REL)
        out[name] = {"rows": {b["종형ID"]: b for b in sales_obj["기준종형"]}, "sales": sales_obj,
                     "cover": C4.build_cover(d, sales_obj, REL, analysis), "ctx": S._Ctx(d, analysis, REL),
                     "analysis": {r["종형ID"]: r for r in analysis["기준"]}}
    for base in (EC, EB):
        p, w = out["plain"]["rows"][base], out["living"]["rows"][base]
        assert w["전용표시"] == p["전용표시"] == "암, 2대질병 전용 상품" and w["보장범위"] == p["보장범위"]
        assert w["범위안내"] and "담보만 비교했습니다" in w["범위안내"]
        assert [r[0] for r in out["living"]["cover"]["b"][base]["rows"]] == [r[0] for r in out["plain"]["cover"]["b"][base]["rows"]]
        assert LIVING not in {x.get("표준담보ID") for x in out["living"]["analysis"][base]["시사점"]}
        np_, nw = S.scope_note(out["plain"]["ctx"], base)[1], S.scope_note(out["living"]["ctx"], base)[1]
        assert nw["범위밖수"] == np_["범위밖수"] + 1                                  # 더한 생활자금 담보 하나(공통보장)
    # 종합형 기준 종형은 생활자금 담보도 비교 범위에 둔다
    assert LIVING in {r[0] for r in out["living"]["cover"]["b"][E2]["rows"]}
    # 고객군 지도: 전용 상품만 가입 가능한 칸과 보조 줄이 그대로다
    cells = lambda o: [(i, j, c.get("우리전용만"), c["보조"]) for i, line in enumerate(o["sales"]["지도"]["전체"]["칸"])
                       for j, c in enumerate(line)]
    assert cells(out["living"]) == cells(out["plain"]) and any(c[2] for c in cells(out["living"]))


SNAPSHOT = Path(__file__).resolve().parents[1] / "data" / "snapshot"
# 더간편건강보험 2504 의 범위 한정 종형(판매 중): 1종과 2종의 [암보장형], [2대질병보장형]
MORESIMPLE_LIMITED = {"EPOST_P610196_feb381": ["암보장"], "EPOST_P610197_cd2c91": ["뇌혈관보장", "심장보장", "뇌심장보장"],
                      "EPOST_P610198_3819d8": ["암보장"], "EPOST_P610199_3501df": ["뇌혈관보장", "심장보장", "뇌심장보장"]}


@pytest.mark.skipif(not (SNAPSHOT / "meta.json").exists(), reason="실제 스냅샷(data/snapshot)이 없다")
@pytest.mark.parametrize("span", ["all", "dictionary"])
def test_moresimple_limited_variants_stay_limited_when_the_scope_is_widened(span):
    """주간 마감 자료를 사전 전체 범위로 읽어도(--scope all, 그리고 config 를 사전의 모든 대분류와 급부유형으로 넓힌 범위)
    더간편건강보험 2504 의 [암보장형], [2대질병보장형] 종형은 범위 한정 종형이고, 보장범위와 전용표시와 범위안내가 기본 범위와
    같은 뜻으로 나온다. 넓힌 범위에서는 이 종형들이 공통보장의 생활자금 담보(건강관리자금)를 가진다."""
    wide = load(SNAPSHOT, scope="all" if span == "all" else SCOPE.Scope(tuple(compare.GROUP_ORDER), SCOPE.TYPE_ORDER))
    narrow = load(SNAPSHOT)
    _, bases = I.base_variants(wide)
    assert set(MORESIMPLE_LIMITED) <= set(bases)
    hold = {v: I.Holding(wide, v) for v in MORESIMPLE_LIMITED}
    # 넓힌 범위에서 생기는 상황(공통보장의 생활자금 담보를 가진 범위 한정 종형)을 실제로 테스트하는지
    assert any(I.scope_neutral(wide.std[s]) for h in hold.values() for s in h.possible if s in wide.std)
    ctx = S._Ctx(wide, None, None)
    for vid, expected in MORESIMPLE_LIMITED.items():
        scope = I.coverage_scope(wide, vid, hold[vid])
        assert scope == expected == I.coverage_scope(narrow, vid), vid
        assert S.limited_label(wide, vid, scope) == "암, 2대질병 전용 상품"
        note = S.scope_note_text(ctx, vid)
        assert note and note.startswith(f"더간편건강보험 2504는 암, 2대질병 전용 상품이라 이 종형이 보장하는 {', '.join(expected)} 담보만"), vid
    # 기준 종형 차례에서 범위 한정 종형은 끝에 놓인다(보종에 비교 범위를 정한 상해보험 종형은 그 뒤). 상품으로 정한 범위 한정 종형
    # (screen.FOCUS_PRODUCTS. 온라인암보험, 온라인3대질병보험, 암케어보험 등)도 함께 놓이고, 종합형은 그 앞이다. 비교 범위를 따로 정한
    # 상품(FOCUS_SCOPES. 2026-12-23)은 그 상품을 적재한 주간 마감 자료에만 있다
    order = I.order_bases(wide, bases)
    health = [b for b in order if SC.line_scope(wide, b) is None]
    limited = set(MORESIMPLE_LIMITED) | {b for b in bases if SC.focus_name(wide, b)}
    loaded = {SC.product_of(wide, v) for v in wide.variants}
    assert set(SC.FOCUS_PRODUCTS) - loaded <= set(SC.FOCUS_SCOPES)
    assert {SC.product_of(wide, b) for b in limited - set(MORESIMPLE_LIMITED)} == set(SC.FOCUS_PRODUCTS) & loaded
    assert set(health[-len(limited):]) == limited and all(I.coverage_scope(wide, b) is None for b in health[:-len(limited)])
    assert order[len(health):] == [b for b in order if SC.line_scope(wide, b) is not None]


# ---------- 화면 비교에서 빼는 상품 ----------
def test_excluded_product_is_left_out_of_the_screen_only(data):
    assert ET in data.variants                                                      # 적재 자료에는 남는다
    vids, bases = I.base_variants(data)
    assert ET not in vids and ET not in bases
    assert ET not in S.targets(data) and ET not in S.gate_targets(data)
    out = S.export(data, I.analyze(data, REL), REL)
    assert ET not in [b["종형ID"] for b in out["기준종형"]] and ET not in out["기준별"]
    assert all(ET not in m["칸"][0][0]["관문흐름"]["종형"] for m in out["지도"].values())
    assert ET not in [r["종형ID"] for r in I.analyze(data, REL)["기준"]]
    assert ET not in C4.build_combo(data)["종형"]


def test_excluded_variant_is_treated_like_an_excluded_product(monkeypatch):
    """종형 단위 제외(EXCLUDED_VARIANTS)는 모상품ID 와 종형명이 모두 같은 종형만 빼고, 같은 상품의 다른 종형은 남긴다. 만든 화면 자료(기준 종형,
    담보 비교, 고객군 지도, 인수기준, 한도 표)는 그 종형의 상품을 따로 두고 제외 목록에 넣은 것과 글자까지 같다."""
    def build(alone=False):
        d = make()
        assert d.variants[E1]["모상품ID"] == d.variants[E2]["모상품ID"] and d.variants[E1]["종형명"] != d.variants[E2]["종형명"]
        if alone:
            d.variants[E1]["모상품ID"] = "EPOST_ALONE"
        rel = REL
        out = S.export(d, I.analyze(d, rel), rel)
        return d, {"sales": out, "cover": C4.build_cover(d, out, rel), "gate": C4.build_gate(d), "combo": C4.build_combo(d)}
    d, before = build()
    product, name = d.variants[E1]["모상품ID"], d.variants[E1]["종형명"]
    found = lambda out: [k for k, x in out.items() if E1 in json.dumps(x, ensure_ascii=False)]
    assert not SC.off_product(d, E1) and found(before) == ["sales", "cover", "gate", "combo"]
    # 모상품ID 와 종형명 가운데 하나만 같으면 빼지 않는다
    monkeypatch.setattr(SC, "EXCLUDED_VARIANTS", ((product, "없는 종형"), ("EPOST_OTHER", name)))
    assert not SC.off_product(d, E1) and not SC.excluded(d, E1)
    monkeypatch.setattr(SC, "EXCLUDED_VARIANTS", ((product, name),))
    d, after = build()
    assert E1 in d.variants and SC.off_product(d, E1) and SC.excluded(d, E1)                    # 적재 자료에는 남는다
    assert not SC.excluded(d, E2) and E2 in I.base_variants(d)[1]
    assert E1 not in I.base_variants(d)[0] and E1 not in S.targets(d) and E1 not in S.gate_targets(d)
    assert found(after) == []
    monkeypatch.setattr(SC, "EXCLUDED_VARIANTS", ())
    monkeypatch.setattr(SC, "EXCLUDED_PRODUCTS", SC.EXCLUDED_PRODUCTS + ("EPOST_ALONE",))
    assert build(alone=True)[1] == after


# ---------- 화면에는 대표 종형만 쓰는 상품 ----------
def test_representative_only_products_drop_their_gate_only_variants():
    d = make(extra=EXTRA + GATE_EXTRA, gate=(EOG, EOT, EXG))
    assert {EOG, EOT, EXG} <= set(d.variants)                                     # 적재 자료에는 남는다
    assert SC.excluded(d, EOG) and SC.excluded(d, EOT)                           # 대표 종형만 쓰는 상품의 관문전용 종형
    assert not SC.excluded(d, EO)                                                 # 같은 상품의 정밀비교 종형은 남는다
    assert not SC.excluded(d, EXG) and not SC.excluded(d, H0)                     # 설정에 없는 상품의 관문전용 종형
    vids, bases = I.base_variants(d)
    assert EO in vids and EO in bases and not {EOG, EOT} & set(vids)
    gate = S.gate_targets(d)
    assert EO in gate and EXG in gate and H0 in gate and not {EOG, EOT} & set(gate)
    assert not {EOG, EOT} & set(S.gate_targets(d, "비갱신")) and EXG in S.gate_targets(d, "비갱신")
    out = S.export(d, I.analyze(d, REL), REL)
    assert not {EOG, EOT} & set(out["종형"]) and not {EOG, EOT} & {b["종형ID"] for b in out["기준종형"]}
    seen: set[str] = set()
    for m in out["지도"].values():
        for line in m["칸"]:
            for c in line:
                seen |= set(c["관문흐름"]["종형"]) | {v for vs in c["열린종형"].values() for v in vs} | {c.get("대표")}
    assert not {EOG, EOT} & seen and {EO, EXG, H0} <= seen
    g = C4.build_gate(d)
    assert not {EOG, EOT} & set(g["종형"]) and {EO, EXG, H0} <= set(g["종형"])
    assert not {EOG, EOT} & set(C4.build_combo(d)["종형"])
    assert lineup.pick_lineup(d, lineup.company_codes(d))["3.2.5"][0] == E2


def test_representative_only_setting_lists_the_hanarook_products():
    # 든든한건강종신보험 2506 의 2종(표준형)도 1종과 환급유형만 다른 인수기준비교 종형이다(2026-12-24)
    assert SC.REPRESENTATIVE_ONLY_PRODUCTS == ("EPOST_HANAROOK_WHOLE", "EPOST_HANAROOK_TERM", "EPOST_HEALTHLIFE")
    assert SC.REPRESENTATIVE_ROLE == I.C.COMPARE_ROLE


# ---------- 기준 종형 차례 ----------
def test_base_order_puts_the_default_first_and_limited_last(data):
    ctx = S._Ctx(data, None, REL)
    assert ctx.bases[0] == E2                                                       # 화면 기본 상품의 3.2.5
    assert ctx.bases[1:4] == [E1, E5, EG]                                           # 같은 상품의 다른 종형
    assert ctx.bases[4] == EO                                                       # 다른 종합형 상품
    assert set(ctx.bases[5:]) == {EC, EB}                                           # 보장 범위 한정 상품이 끝
    assert len(ctx.bases) == len(set(ctx.bases)) == len(I.base_variants(data)[1])
    assert [b["종형ID"] for b in S.export(data, None, REL)["기준종형"]] == ctx.bases


def test_default_base_does_not_follow_the_weekly_setting():
    d = make(setting={"REP_WEEKLY_UW_2": "315"})
    assert S._Ctx(d, None, REL).bases[0] == E2                                      # 주간 변화 집계 값(315)과 묶지 않는다
    assert SC.default_base(d, [E1, E5]) == E1                                       # 기본 상품의 3.2.5 가 없으면 첫 종형
    no325 = make(extra=[x for x in EXTRA if x[0] != E2])
    assert S._Ctx(no325, None, REL).bases[0] == E1


def test_combo_follows_the_base_order(data):
    assert list(C4.build_combo(data)["종형"]) == S._Ctx(data, None, REL).bases      # 구성 예시도 기준 종형 차례


# ---------- 등급별 대표 종형 ----------
def test_pick_lineup_prefers_the_default_product_when_two_home_variants_share_a_grade(data):
    lu = lineup.pick_lineup(data, lineup.company_codes(data))
    assert lu["3.2.5"][0] == E2                                                     # EO(하나로OK 흉내)도 3.2.5
    assert lu["3.1.5"][0] == E1 and lu["3.5.5"][0] == E5
    assert SC.prefer_default_product(data, [EO]) == [EO]
    assert SC.prefer_default_product(data, [EO, E2]) == [E2]


# ---------- 보장 범위 한정 기준 종형의 비교 ----------
def test_limited_base_compares_only_inside_its_scope(data):
    analysis = I.analyze(data, REL)
    res = {r["종형ID"]: r for r in analysis["기준"]}
    for base in (EC, EB):
        scope = I.coverage_scope(data, base)
        assert res[base]["보장범위"] == scope
        for x in res[base]["시사점"]:
            sid = x.get("표준담보ID")
            if sid in data.std:
                assert data.std[sid]["보장대분류"] in scope, (base, sid)
        grid = S.journey(data, base, ctx=S._Ctx(data, analysis, REL))
        assert grid["행"] == [m for m in grid["행"] if m in scope] and grid["행"]
    wide = res[E2]
    assert wide["보장범위"] is None
    assert any(data.std[x["표준담보ID"]]["보장대분류"] == "공통보장" for x in wide["시사점"] if x.get("표준담보ID") in data.std)


def test_limited_base_cover_rows_stay_in_scope(data):
    analysis = I.analyze(data, REL)
    sales_obj = S.export(data, analysis, REL)
    cover = C4.build_cover(data, sales_obj, REL, analysis)
    for base in (EC, EB):
        scope = I.coverage_scope(data, base)
        majors = {data.std[r[0]]["보장대분류"] for r in cover["b"][base]["rows"]}
        assert majors and majors <= set(scope), (base, majors)
    assert "공통보장" in {data.std[r[0]]["보장대분류"] for r in cover["b"][E2]["rows"]}


def test_scope_note_and_labels(data):
    analysis = I.analyze(data, REL)
    out = S.export(data, analysis, REL)
    rows = {b["종형ID"]: b for b in out["기준종형"]}
    assert rows[EC]["상품약칭"] == "더간편건강보험 2504" and rows[E2]["상품약칭"] == "간편한건강보험 2606"
    assert rows[EC]["표시이름"] == "더간편건강보험 2504 1종(간편가입)[암보장형]"
    assert rows[EC]["전용표시"] == rows[EB]["전용표시"] == "암, 2대질병 전용 상품"   # 모상품ID 가 달라도 상품약칭으로 묶는다
    assert rows[EC]["보장범위"] == ["암보장"]
    assert "암보장 담보만 비교했습니다" in rows[EC]["범위안내"]
    assert "보장 범위 밖 담보" in rows[EC]["범위안내"]
    assert "인수기준만 수집" in rows[EC]["범위안내"] and "한화생명 간편가입형(0년)" in rows[EC]["범위안내"]
    assert rows[E2]["보장범위"] is None and rows[E2]["전용표시"] is None and rows[E2]["범위안내"] is None
    line = {x["줄"]: x for x in out["기준별"][EC]["브리핑"]}["라"]
    assert line["틀"][:3] == ["라_범위한정", "라_범위밖", "라_가까운유형"]
    assert line["문장"].startswith(rows[EC]["범위안내"])
    assert not any(t.startswith(("라_범위한정", "라_범위밖", "라_가까운유형"))
                   for t in {x["줄"]: x for x in out["기준별"][E2]["브리핑"]}["라"]["틀"])
    assert S.forbidden_in(rows[EC]["범위안내"]) == []


def test_limited_only_cells_match_the_landscape_count(data):
    out = S.export(data, I.analyze(data, REL), REL)
    for m in out["지도"].values():
        for line in m["칸"]:
            for c in line:
                for v in c.get("우리전용만") or []:
                    assert I.coverage_scope(data, v) is not None
    for base, b in out["기준별"].items():
        ga = {x["줄"]: x for x in b["브리핑"]}["가"]
        if "가_전용만" in ga["틀"]:
            assert ga["값"]["전용만칸수"] > 0


LIMITED_NOTE = "우체국은 암, 2대질병 전용 상품인 더간편건강보험 2504만 가입 가능"


def test_limited_only_cell_note_and_landscape_count(data):
    # 입원 3개월~1년 전: 우리 간편 가운데 3.0.5(EC, EB. 30~80세)만 질문을 넘는다. 두 종형 모두 보장 범위 한정이라
    # 그 칸은 전용 상품으로만 가입 가능하고, 보조 줄에 그 사실을 적는다
    out = S.export(data, I.analyze(data, REL), REL)
    m = out["지도"]["전체"]
    row = [r["이름"] for r in m["행"]].index("입원 3개월~1년 전")
    limited = [(j, c) for j, c in enumerate(m["칸"][row]) if c.get("우리전용만")]
    assert [m["열"][j]["lo"] for j, _ in limited] == [30, 71]                     # 30세 미만은 3.0.5 가입나이 밖
    for _, c in limited:
        assert sorted(c["우리전용만"]) == sorted([EC, EB]) and sorted(c["열린종형"]["EPOST"]) == sorted([EC, EB])
        assert c["보조"] == LIMITED_NOTE and c["닫힌사유"] == []
        assert S.forbidden_in(c["보조"]) == []
    # 전용 상품만 열린 칸이 아닌 칸의 보조는 일반심사 확인 줄이거나 비어 있다
    others = [c for line in m["칸"] for c in line if not c.get("우리전용만")]
    assert {c["보조"] for c in others} <= {"", S.GENERAL_NOTE}
    # 고객군과 시장 요약의 둘째 문장이 그 칸 수를 적는다
    ga = {x["줄"]: x for x in out["기준별"][E2]["브리핑"]}["가"]
    assert "가_전용만" in ga["틀"] and ga["값"]["전용만칸수"] == len(limited) == 2
    assert "2개 고객군에서 가입 가능한 우체국 간편심사 상품은 더간편건강보험 2504(암, 2대질병 전용 상품)뿐입니다." in ga["문장"]
    # 열린 우리 간편 종형 가운데 종합형이 있으면 전용 상품만이 아니다(EC 에 공통보장 담보를 더해 종합형으로 바꾸면 보조가 빈다)
    wide = make(wide_limited=True)
    wm = S.export(wide, I.analyze(wide, REL), REL)["지도"]["전체"]
    wrow = wm["칸"][[r["이름"] for r in wm["행"]].index("입원 3개월~1년 전")]
    opened = [c for c in wrow if c["열린종형"]["EPOST"]]
    assert opened and all(not c.get("우리전용만") and c["보조"] == "" for c in opened)


def test_product_short_names():
    d = make()
    assert S.product_short(d, E2) == "간편한건강보험 2606" and S.product_short(d, ET) == "통합건강보험 2504"
    for r in d.variants.values():                    # 공시상품명이 종형명으로 끝나지 않는 꼴(하나로OK보험 공시실 목록)
        if r["종형ID"] == EO:
            r["공시상품명"] = "무배당 우체국하나로OK보험(해약환급금50%지급형) 2609 2종(간편가입)(종신)"
            r["종형명"] = "2종(간편가입)[해약환급금50%지급형, 종신]"
    assert S.product_short(d, EO) == "하나로OK보험 2609"
    for r in d.variants.values():                    # 종 번호 뒤에 보장유형을 쉼표로 이어 적은 꼴(New건강클리닉보험 공시실 목록)
        if r["종형ID"] == EO:
            r["공시상품명"], r["종형명"] = "무배당 우체국New건강클리닉보험 2509 1종(20년갱신형), 일반형", "1종(20년갱신형)[일반형]"
    assert S.product_short(d, EO) == "New건강클리닉보험 2509"
    for r in d.variants.values():                    # 판매연월 뒤에 밑줄로 가입 대상 구분을 이어 적은 형식(암케어보험 공시실 목록)
        if r["종형ID"] == EO:
            r["공시상품명"] = "무배당 우체국암케어보험(20년갱신형) 2603_기본형 1종(일반가입)"
            r["종형명"] = "기본형 1종(일반가입)[20년갱신형]"
    assert S.product_short(d, EO) == "암케어보험 2603"
    d.variants[EO]["종형명"] = "1종(일반가입)[20년갱신형]"      # 종형명에 없는 구분이면 떼지 않는다
    assert S.product_short(d, EO) == "암케어보험 2603_기본형"


def test_products_loaded_before_their_mapping_stay_off_the_screen():
    """이중 추출 경로로 적재한 우체국 상품(대상 설정의 "추출방식" 표시)은 표준담보 매핑을 마치고 비교할 타사 상품을 정할 때까지
    화면 비교에서 뺀다(PENDING_MAPPING_PRODUCTS). 화면에 올린 상품은 보종 표(PRODUCT_LINES)에 있거나 건강보험 상품으로 확인한 것(아래
    health)이고, 같은 대상의 타사 상품이 없는 상품은 화면 비교 제외 목록(EXCLUDED_PRODUCTS)에 있다. 새 상품을 대상 설정에 더하면 이
    넷 가운데 하나에 더해야 한다.
    2026-12-14: 에버리치상해, 안전벨트, 나르미안전 두 종, 어깨동무 3종을 상해보험으로 올리고 만원의행복은 제외 목록으로 옮겼다.
    2026-12-22: New건강클리닉보험 2509(일반형, 실속형)는 매핑을 확정해 건강보험 기준 종형으로 올렸다.
    2026-12-23: 온라인 상품 7개(모상품ID 8개)는 매핑을 확정해, 종합건강보험과 암보험과 3대질병보험은 건강보험 기준 종형으로 올리고
    같은 종류의 타사 상품이 없는 정기보험, 치매간병보험, 어린이보험과 급부가 둘뿐인 입원수술보험은 제외 목록으로 옮겼다.
    같은 날 암케어보험, 암뇌심주요치료비보험, 뇌심케어보험(모상품ID 5개)도 매핑을 확정해, 암케어보험 기본형과 나머지 둘은 건강보험의
    보장 범위 한정 상품으로 올리고, 가입나이가 0~19세인 암케어보험 주니어형은 제외 목록으로 옮겼다.
    2026-12-24: 든든한건강종신보험, 당뇨안심보험, 내가만든희망보험(모상품ID 9개)도 매핑을 확정해, 든든한건강종신보험과 보장종목을 모두
    고른 내가만든희망보험은 종합형으로, 당뇨안심보험은 보장 범위 한정 상품으로 올리고, 내가만든희망보험의 나머지 여섯 판매형태는
    제외 목록으로 옮겼다.
    같은 날 간병비보험, 치매요양간병보험, 실속정기보험, New든든한자녀지킴이보험, 대한민국엄마보험, 치아보험(모상품ID 7개)도 매핑을 확정해,
    간병비보험은 1종(일반가입)만 보장 범위 한정 상품으로 올리고(2종은 종형 단위 제외 EXCLUDED_VARIANTS), 같은 종류의 타사 상품이 없는
    나머지 여섯은 제외 목록으로 옮겼다."""
    import json
    from pathlib import Path
    targets = json.loads((Path(__file__).resolve().parents[1] / "data/targets/epost.json").read_text(encoding="utf-8"))
    marked = {p["모상품ID"] for p in targets["상품"] if p.get("추출방식")}
    shown = {p for p in SC.PRODUCT_LINES if p.startswith("EPOST_")} - set(SC.EXCLUDED_PRODUCTS)
    health = {"EPOST_NEWCLINIC_GENERAL", "EPOST_NEWCLINIC_ECONOMY",           # 보종 표에 없으면 건강보험이다
              "EPOST_ONLINE_HEALTH", "EPOST_ONLINE_CANCER", "EPOST_ONLINE_3CI",
              "EPOST_CANCERCARE_BASIC", "EPOST_MAJORCARE", "EPOST_BRAINHEART_PLUS", "EPOST_BRAINHEART_BASIC",
              "EPOST_HEALTHLIFE", "EPOST_DIABETES", "EPOST_MYHOPE_ALL", "EPOST_CAREEXPENSE"}
    off = {"EPOST_HAPPY", "EPOST_ONLINE_TERM_BASIC", "EPOST_ONLINE_TERM_ACCIDENT", "EPOST_ONLINE_DEMENTIA", "EPOST_ONLINE_CHILD",
           "EPOST_ONLINE_HOSPSURG", "EPOST_CANCERCARE_JUNIOR",
           "EPOST_MYHOPE_DISEASE", "EPOST_MYHOPE_LIVING", "EPOST_MYHOPE_INJURY", "EPOST_MYHOPE_DISEASE_LIVING",
           "EPOST_MYHOPE_DISEASE_INJURY", "EPOST_MYHOPE_LIVING_INJURY",
           "EPOST_DEMENTIACARE", "EPOST_TERM_PURE", "EPOST_TERM_REFUND", "EPOST_NEWCHILD", "EPOST_MOM", "EPOST_DENTAL"}
    assert SC.PENDING_MAPPING_PRODUCTS == ("EPOST_SHOULDER_LIFE", "EPOST_SHOULDER_CANCER")
    assert shown == {"EPOST_EVERRICH", "EPOST_SAFETYBELT", "EPOST_NARUMI_GENERAL", "EPOST_NARUMI_BIKE", "EPOST_SHOULDER_INJURY"}
    assert marked == set(SC.PENDING_MAPPING_PRODUCTS) | shown | health | off
    assert set(SC.EXCLUDED_PRODUCTS) == off | {"EPOST_TOTAL"}
    # 종형 하나만 빼는 상품은 화면에 올린 상품이다(상품 전체를 빼면 EXCLUDED_PRODUCTS 에 적는다)
    assert SC.EXCLUDED_VARIANTS == (("EPOST_CAREEXPENSE", "2종(간편가입)"),) and {p for p, _ in SC.EXCLUDED_VARIANTS} <= health | shown
    # 보장 범위 한정 상품 표에는 화면에 올린 건강보험 상품만 있다(보종에 비교 범위를 정한 상품은 LINE_SCOPES 가 정한다)
    assert SC.FOCUS_PRODUCTS == {"EPOST_ONLINE_CANCER": "암", "EPOST_ONLINE_3CI": "3대질병", "EPOST_CANCERCARE_BASIC": "암",
                                 "EPOST_MAJORCARE": "3대질병", "EPOST_BRAINHEART_PLUS": "2대질병", "EPOST_BRAINHEART_BASIC": "2대질병",
                                 "EPOST_DIABETES": "당뇨", "EPOST_CAREEXPENSE": "간병"}
    assert set(SC.FOCUS_PRODUCTS) <= health
    # 비교 범위를 따로 정한 상품은 보장 범위 한정 상품이고, 범위에 공통보장이 없다. 같은 이름의 상품은 범위가 같다
    two = ("뇌혈관보장", "심장보장", "뇌심장보장")
    assert SC.FOCUS_SCOPES == {"EPOST_CANCERCARE_BASIC": ("암보장",), "EPOST_MAJORCARE": ("암보장", *two),
                               "EPOST_BRAINHEART_PLUS": two, "EPOST_BRAINHEART_BASIC": two, "EPOST_DIABETES": (),
                               "EPOST_CAREEXPENSE": ()}
    # 전체를 비교하는 대분류가 없는 상품만 비교할 표준담보를 정한다
    assert {p for p, scope in SC.FOCUS_SCOPES.items() if not scope} == set(SC.FOCUS_STDS) == {
        "EPOST_DIABETES", "EPOST_CAREEXPENSE"}
    assert list(SC.HELD_UNCOMPARED) == ["STD_DT_ADVANCE"] and not set(SC.HELD_UNCOMPARED) & set(SC.FOCUS_UNCOMPARED)
    assert set(SC.FOCUS_SCOPES) <= set(SC.FOCUS_PRODUCTS) and list(SC.FOCUS_UNCOMPARED) == ["STD_DS_ANY_50"]
    assert not health & (set(SC.PENDING_MAPPING_PRODUCTS) | set(SC.EXCLUDED_PRODUCTS) | set(SC.PRODUCT_LINES))
    assert not set(SC.PENDING_MAPPING_PRODUCTS) & set(SC.EXCLUDED_PRODUCTS)
    assert not set(SC.PENDING_MAPPING_PRODUCTS) & set(SC.PRODUCT_LINES)
    assert SC.DEFAULT_PRODUCT not in SC.PENDING_MAPPING_PRODUCTS and SC.DEFAULT_PRODUCT not in SC.PRODUCT_LINES

    class One:
        variants = {"v": {"모상품ID": "EPOST_SHOULDER_CANCER", "비교역할구분": "정밀비교"},
                    "w": {"모상품ID": "EPOST_SIMPLE", "비교역할구분": "정밀비교", "기관코드": "EPOST"},
                    "x": {"모상품ID": "EPOST_EVERRICH", "비교역할구분": "정밀비교", "기관코드": "EPOST"},
                    "y": {"모상품ID": "EPOST_HAPPY", "비교역할구분": "정밀비교"},
                    "z": {"모상품ID": "MERITZ_INJURY_SAFE", "비교역할구분": "정밀비교", "기관코드": "MERITZ"}}
        injury_bases = True
    assert SC.excluded(One, "v") and not SC.excluded(One, "w") and not SC.excluded(One, "x") and SC.excluded(One, "y")
    assert SC.line_of(One, "x") == SC.LINE_INJURY and SC.line_of(One, "w") == SC.LINE_HEALTH
    # 상해보험 기준 종형을 끄면 우체국 상해보험 상품만 빠지고 타사 상해보험 상품은 그대로다(비교 상대는 compare.peers 가 보종으로 거른다)
    One.injury_bases = False
    assert SC.excluded(One, "x") and not SC.excluded(One, "z") and not SC.excluded(One, "w")


# ---------- 상해보험 기준 종형 스위치 ----------
def test_injury_switch_defaults_on_and_follows_load(monkeypatch):
    """config.SCREEN_INJURY_BASES 는 기본 켬이다(2026-12-22: 상해보험 기준 종형을 구분하는 화면 코드를 머지해 공개 화면에 올렸다).
    load 의 injury 가 값을 정하고, Data 를 직접 만들면 config 값을 따른다. --injury-bases 는 on, off 만 받는다."""
    from postlife import config
    assert config.SCREEN_INJURY_BASES is True
    assert SC.parse_injury(None) is True and SC.parse_injury("on") is True and SC.parse_injury("OFF") is False
    with pytest.raises(ValueError):
        SC.parse_injury("yes")
    assert SC.injury_is_default(True) and not SC.injury_is_default(False)
    assert SC.injury_on(Data(Book().t)) is True
    monkeypatch.setattr(config, "SCREEN_INJURY_BASES", False)
    assert SC.parse_injury(None) is False and SC.parse_injury("on") is True
    assert SC.injury_on(Data(Book().t)) is False and SC.injury_is_default(False) and not SC.injury_is_default(True)


def test_injury_switch_refuses_committed_outputs(tmp_path):
    """기본과 다른 값인 끈 자료는 커밋되는 자리(proto_src/console4, proto_src/graph/graph.json)에 쓰지 않고 멈춘다(--orgs, --scope 와
    같은 규칙). 커밋되는 파일은 바뀌지 않는다."""
    import subprocess
    import sys
    root = Path(__file__).resolve().parents[1]
    files = [root / "proto_src" / "console4" / n for n in C4.FILES] + [root / "proto_src" / "graph" / "graph.json"]
    before = [p.read_bytes() for p in files]
    for cmd in (["scripts/export_app_data.py", "--injury-bases", "off"], ["proto_src/graph/build_data.py", "--injury-bases", "off"]):
        r = subprocess.run([sys.executable, *cmd], cwd=root, capture_output=True, text=True, timeout=120)
        assert r.returncode == 1 and "쓰지 않는다" in r.stdout, cmd
    assert [p.read_bytes() for p in files] == before


def test_committed_screen_data_has_injury_bases():
    """커밋된 화면 자료(sales.json, cover.json, graph.json)는 켠 상태다: 우체국 상해보험 상품 넷이 건강보험 기준 종형 뒤에 있고,
    화면이 처음 여는 기준 종형(목록의 첫 항목)은 건강보험 화면 기본 상품이다."""
    import json
    src = Path(__file__).resolve().parents[1] / "proto_src"
    sales, cover, graph = (json.loads((src / p).read_text(encoding="utf-8"))
                           for p in ("console4/sales.json", "console4/cover.json", "graph/graph.json"))
    bases = sales["기준종형"]
    injury = [b for b in bases if b["보종"] == SC.LINE_INJURY]
    names = {b["상품약칭"].rsplit(" ", 1)[0] for b in injury}                          # 뒤의 개정 연월(2504)은 뗀다
    assert names == {"어깨동무보험", "에버리치상해보험", "나르미안전보험", "안전벨트보험"}
    assert len(injury) == 4 and bases[-4:] == injury and all(b["보종"] == SC.LINE_HEALTH for b in bases[:-4])
    assert bases[0]["상품약칭"].startswith("간편한건강보험")
    ids = [b["종형ID"] for b in bases]
    assert set(sales["기준별"]) == set(cover["b"]) == set(ids) and graph["summary"]["기준종형"] == ids
    assert set(sales["보종표시"]) == {SC.LINE_INJURY}


def test_committed_screen_data_has_new_clinic_bases():
    """커밋된 화면 자료에 New건강클리닉보험 2509 네 종형이 건강보험 기준 종형으로 있다(2026-12-22). 보장 범위를 한정하지 않는
    종합형이라 하나로OK보험 뒤, 보장 범위 한정 종형(더간편건강보험)과 상해보험 기준 종형 앞에 오고, 요약이름으로 서로 구별된다."""
    import json
    src = Path(__file__).resolve().parents[1] / "proto_src" / "console4"
    sales, cover = (json.loads((src / p).read_text(encoding="utf-8")) for p in ("sales.json", "cover.json"))
    bases = sales["기준종형"]
    at = [i for i, b in enumerate(bases) if b["상품약칭"] == "New건강클리닉보험 2509"]
    new = [bases[i] for i in at]
    assert {b["요약이름"] for b in new} == {f"{k}[{f}]" for k in ("1종(20년갱신형)", "2종(비갱신형)") for f in ("일반형", "실속형")}
    assert len(new) == 4 and all(b["보종"] == SC.LINE_HEALTH and not b.get("보장범위") for b in new)
    assert at == list(range(at[0], at[0] + 4))
    # 온라인종합건강보험(2026-12-23)과 든든한건강종신보험, 내가만든희망보험(2026-12-24)도 종합형이라 네 종형과 더간편건강보험 사이에
    # 온다. 그 전 자료에는 없다
    wide = {"온라인종합건강보험", "든든한건강종신보험", "내가만든희망보험"}
    after = [b["상품약칭"].rsplit(" ", 1)[0] for b in bases[at[-1] + 1:]]
    assert bases[at[0] - 1]["상품약칭"].startswith("하나로OK보험")
    # 보장 범위 한정 상품으로 올린 암케어보험, 암뇌심주요치료비보험, 뇌심케어보험(2026-12-23), 당뇨안심보험, 간병비보험(2026-12-24)은
    # 종합형 뒤, 더간편건강보험 앞이다
    focus = {"암케어보험", "암뇌심주요치료비보험", "뇌심케어보험", "당뇨안심보험", "간병비보험"}
    assert [x for x in after if x not in wide | focus][0] == "더간편건강보험"
    assert max([after.index(x) for x in wide if x in after], default=-1) < min(after.index(x) for x in focus if x in after)
    # 비교할 담보를 정한 당뇨안심보험과 간병비보험의 보장범위는 빈 목록이다(None 이 아님)
    assert all((b.get("보장범위") is None) == (name in wide) for b, name in zip(bases[at[-1] + 1:], after))
    # 플러스적립금 알림은 1종(20년갱신형)에만 붙는다
    for b in new:
        cells = [cover["가입금액기준보장칸"][v["칸"][0]] for v in cover["b"][b["종형ID"]]["가입금액기준보장"].values()
                 if v["칸"][0] is not None]
        noted = {c["급부명"] for c in cells if any("플러스적립금" in n for n in c.get("알림", []))}
        assert bool(noted) == b["요약이름"].startswith("1종"), b["요약이름"]
        assert all(n.endswith("진단보험금") and n != "소액암진단보험금" for n in noted), noted


ONLINE_FROM = "2026-12-23T10:47:05+09:00"      # 온라인 상품의 매핑을 모두 확정한 주간 마감 자료


def test_committed_screen_data_has_online_bases():
    """커밋된 화면 자료에 온라인종합건강보험(종합형), 온라인암보험과 온라인3대질병보험(보장 범위 한정)이 건강보험 기준 종형으로 있고,
    화면 비교에서 뺀 온라인 상품은 없다(2026-12-23). 화면 자료를 그 주간 마감 자료로 다시 만들기 전에는 건너뛴다."""
    import json
    src = Path(__file__).resolve().parents[1] / "proto_src" / "console4"
    sales = json.loads((src / "sales.json").read_text(encoding="utf-8"))
    if sales["자료시각"] < ONLINE_FROM:
        pytest.skip("커밋된 화면 자료가 온라인 상품을 올리기 전 주간 마감 자료다")
    online = {b["상품약칭"]: b for b in sales["기준종형"] if b["상품약칭"].startswith("온라인")}
    assert {k: (b["보장범위"], b["전용표시"]) for k, b in online.items()} == {
        "온라인종합건강보험 2504": (None, None),
        "온라인암보험 2504": (["암보장"], "암 전용 상품"),
        "온라인3대질병보험 2504": (["암보장", "뇌혈관보장", "심장보장", "뇌심장보장"], "3대질병 전용 상품")}
    assert all(b["보종"] == SC.LINE_HEALTH and len(sales["기준별"][b["종형ID"]]["맞붙는종형"]) == RIVALS for b in online.values())
    # 화면 비교에서 뺀 온라인어린이보험만 가진 대분류(어린이보장)는 치료 단계표의 행으로 나오지 않는다
    assert all("어린이보장" not in x["치료여정"]["행"] for x in sales["기준별"].values())


def test_focus_product_without_a_bracket_is_limited(monkeypatch):
    """종형명이 "단일"이라 보장형 표기가 없는 상품도 screen.FOCUS_PRODUCTS 에 있으면 보장 범위 한정 종형이다. 비교 범위는 가진 담보의
    대분류로 정하고, 공통보장 담보를 가지면 표에 있어도 종합형이다. 표에 없는 종형의 결과는 바뀌지 않는다."""
    name = "TEST_FOCUS"
    single = (EC, "EPOST", "단일", *next(x for x in EXTRA if x[0] == EC)[3:])

    def build(**kw):
        d = make(extra=[single if x[0] == EC else x for x in EXTRA], **kw)
        d.variants[EC].update({"모상품ID": name, "공시상품명": "무배당 우체국시험암보험(갱신형) 2504"})
        return d
    plain = build()
    assert I.coverage_scope(plain, EC) is None and SC.focus_name(plain, EC) is None
    before = S.export(plain)
    monkeypatch.setattr(SC, "FOCUS_PRODUCTS", {name: "암"})
    d = build()
    assert I.coverage_scope(d, EC) == ["암보장"] and SC.focus_name(d, EC) == "암" and SC.focus_name(d, E1) is None
    assert I.coverage_scope(build(wide_limited=True), EC) is None
    assert S.limited_label(d, EC, ["암보장"]) == "암 전용 상품"
    out = S.export(d)
    entry = next(b for b in out["기준종형"] if b["종형ID"] == EC)
    assert entry["전용표시"] == "암 전용 상품" and entry["보장범위"] == ["암보장"]
    assert entry["범위안내"].startswith("시험암보험 2504는 암 전용 상품이라 이 종형이 보장하는 암보장 담보만 비교했습니다.")
    assert out["기준별"][EC]["치료여정"]["행"] == ["암보장"]
    cover = C4.build_cover(d, out, REL)
    assert {d.std[r[0]]["보장대분류"] for r in cover["b"][EC]["rows"]} == {"암보장"}
    # 다른 기준 종형의 포인트, 브리핑의 담보와 인사이트 줄, 치료 단계표는 그대로다
    for vid in before["기준별"]:
        if vid != EC:
            for key in ("맞붙는종형", "포인트", "분류집계", "치료여정", "보류요약"):
                assert out["기준별"][vid][key] == before["기준별"][vid][key], (vid, key)


def test_focus_scope_keeps_the_product_limited_and_compares_the_covers_it_holds(monkeypatch):
    """비교 범위를 따로 정한 보장 범위 한정 상품(screen.FOCUS_SCOPES)은 공통보장 담보를 가져도 그 범위로 한정하고, 범위 밖 대분류에서는
    가진 담보만 비교한다. 비교하지 않기로 한 담보(FOCUS_UNCOMPARED)는 비교 표와 인사이트에서 빠지고 범위 밖 담보로 세며,
    비교 범위 안내에 그 담보의 이름과 이유가 나온다. 다른 기준 종형의 결과는 바뀌지 않는다."""
    name, skipped = "TEST_FOCUS", "STD_DS_SKIP_T"
    kind = "기본형 1종(일반가입)[20년갱신형]"
    extra = [(EC, "EPOST", kind, *next(x for x in EXTRA if x[0] == EC)[3:]) if x[0] == EC else x for x in EXTRA]

    def build():
        b = Book(extra=extra)
        fill(b)
        b.t["hum_표준담보사전"].append(std(skipped, "장해보장", "합산 장해 시험", "장해"))
        for r in b.t["sys_상품종형"]:
            r["모상품ID"] = PRODUCT.get(r["종형ID"], r.get("모상품ID"))
            if r["종형ID"] == EC:
                r.update({"모상품ID": name, "공시상품명": "무배당 우체국시험암보험(20년갱신형) 2603_기본형 1종(일반가입)"})
        for sid in ("STD_CA_B", "STD_CM_WIDE", skipped):      # 암보장, 공통보장(타사도 가진 담보), 비교하지 않기로 한 담보
            b.ben(EC, sid)
        b.ben(E2, "STD_CM_WIDE")
        return Data(b.t)
    assert not I.FOCUS_KIND.search(kind)                      # 대괄호의 갱신유형은 보장형 표기가 아니다
    monkeypatch.setattr(SC, "FOCUS_PRODUCTS", {name: "암"})
    plain = build()
    assert I.coverage_scope(plain, EC) is None and I.focus_extras(plain, EC) == []       # 범위를 정하지 않으면 종합형이다
    before_analysis = I.analyze(plain, REL)
    before = S.export(plain, before_analysis, REL)
    monkeypatch.setattr(SC, "FOCUS_SCOPES", {name: ("암보장",)})
    monkeypatch.setattr(SC, "FOCUS_UNCOMPARED", {skipped: "타사가 나누어 보장하는 급부라"})
    d = build()
    scope = I.coverage_scope(d, EC)
    assert scope == ["암보장"] and I.focus_extras(d, EC) == ["STD_CM_WIDE"] and I.focus_extras(d, E2) == []
    assert I.focus_uncompared(d, EC) == [skipped] and I.focus_uncompared(d, E2) == []
    assert I.in_scope(d, EC, scope, "STD_CA_GAP") and I.in_scope(d, EC, scope, "STD_CM_WIDE")
    assert not I.in_scope(d, EC, scope, "STD_CM_D") and not I.in_scope(d, EC, scope, skipped)
    analysis = I.analyze(d, REL)
    out = S.export(d, analysis, REL)
    entry = next(b for b in out["기준종형"] if b["종형ID"] == EC)
    assert entry["전용표시"] == "암 전용 상품" and entry["보장범위"] == ["암보장"]
    assert entry["표시이름"] == f"시험암보험 2603 {kind}"
    assert entry["범위안내"].startswith(
        "시험암보험 2603은 암 전용 상품이라 암보장 담보와 이 종형이 보유한 그 밖의 담보 1개(넓은 입원)만 비교했습니다. "
        "이 종형이 보유한 합산 장해 시험은 타사가 나누어 보장하는 급부라 비교하지 않았습니다. 보장 범위 밖 담보 ")
    assert "장해보장 1개" in entry["범위안내"]
    # 치료 단계표는 정한 대분류와 비교하는 담보가 있는 대분류의 행만 두고, 범위 밖 대분류의 행에서는 우체국과 타사 모두 비교하는 담보만
    # 센다. 비교하지 않기로 한 담보의 대분류(장해보장)는 행이 되지 않는다
    grid = out["기준별"][EC]["치료여정"]
    assert grid["행"] == ["암보장", "공통보장"]
    assert all({s for ids in r["담보"]["공통보장"].values() for s in ids} <= {"STD_CM_WIDE"} for r in grid["종형"])
    mine = grid["종형"][0]
    assert mine["종형ID"] == EC and sum(mine["칸"]["공통보장"].values()) == 1
    assert mine["전체"] == len({s for s in I.Holding(d, EC).has if I.in_scope(d, EC, scope, s)})
    assert skipped in I.Holding(d, EC).has and mine["전체"] < len(I.Holding(d, EC).has)
    # 전체 요약의 보유 담보 문장은 그 수가 비교한 담보 가운데의 수라고 밝힌다. 다른 기준 종형의 문장에는 이 전제가 없다
    line = {x["줄"]: x for x in out["기준별"][EC]["브리핑"]}["라"]
    assert f"비교한 담보 가운데 확정 급부 기준 보유 담보는 우체국 {kind} {mine['전체']}개(" in line["문장"]
    assert line["값"]["보유수"] == mine["전체"] and "라_보유_비교담보" in line["틀"]
    for vid in out["기준별"]:
        if vid != EC:
            other = {x["줄"]: x for x in out["기준별"][vid]["브리핑"]}["라"]
            assert "라_보유_비교담보" not in other["틀"] and "비교한 담보 가운데" not in other["문장"], vid
    sids = {r[0] for r in C4.build_cover(d, out, REL, analysis)["b"][EC]["rows"]}
    assert "STD_CM_WIDE" in sids and {d.std[s]["보장대분류"] for s in sids - {"STD_CM_WIDE"}} == {"암보장"}
    found = lambda a: {x["표준담보ID"] for r in a["기준"] if r["종형ID"] == EC for x in r["시사점"] + r["뺀시사점"]}
    assert skipped in found(before_analysis) and skipped not in found(analysis)
    for vid in before["기준별"]:
        if vid != EC:
            for key in ("맞붙는종형", "포인트", "분류집계", "치료여정", "보류요약"):
                assert out["기준별"][vid][key] == before["기준별"][vid][key], (vid, key)


# 보장 범위 한정 상품으로 올린 우체국 상품(2026-12-23): 공시상품코드 → (상품약칭, 전용표시, 보장범위, 범위 밖에 가진 담보)
TWO_DISEASE = ["뇌혈관보장", "심장보장", "뇌심장보장"]
CARE_EXTRA = {"STD_CM_EXAM_IMAGING", "STD_DT_CANCER"}
HEART_EXTRA = {"STD_SD_DX_BRAIN_HEART_TUMOR", "STD_SD_TX_CHRONIC_DRUG", "STD_IJ_DX_TRAUMATIC"}
FOCUS_BATCH = {
    **{c: ("암케어보험 2603", "암 전용 상품", ["암보장"], CARE_EXTRA) for c in ("P600169", "P600170", "P600172")},
    **{c: ("암뇌심주요치료비보험 2511", "3대질병 전용 상품", ["암보장", *TWO_DISEASE], {"STD_DT_INJURY"}) for c in ("P500113", "P500114")},
    **{c: ("뇌심케어보험 2506", "2대질병 전용 상품", TWO_DISEASE, HEART_EXTRA) for c in ("P600115", "P600116")},
}
JUNIOR_CODES = ("P600167", "P600168")


@pytest.fixture(scope="module")
def loaded_batch():
    """새 상품을 적재하고 매핑한 주간 마감 자료. 그 전 자료면 건너뛴다."""
    if not (SNAPSHOT / "meta.json").exists():
        pytest.skip("실제 스냅샷(data/snapshot)이 없다")
    d = load(SNAPSHOT)
    codes = {v.get("공시상품코드") for v in d.variants.values()}
    if not codes & {*FOCUS_BATCH, *JUNIOR_CODES}:
        pytest.skip("암케어보험, 암뇌심주요치료비보험, 뇌심케어보험을 적재하기 전 주간 마감 자료다")
    return d


def test_loaded_focus_batch_is_limited_and_junior_is_left_out(loaded_batch, monkeypatch):
    """암케어보험 기본형, 암뇌심주요치료비보험, 뇌심케어보험은 보장 범위 한정 기준 종형이고, 암케어보험 주니어형은 기준 종형, 고객군
    지도, 인수기준 비교 어디에도 없다. 고객군 지도의 나이 구간은 새 상품 때문에 나뉘지 않는다."""
    d = loaded_batch
    by_code = {d.variants[v]["공시상품코드"]: v for v in d.variants if d.variants[v]["기관코드"] == "EPOST"}
    vids, bases = I.base_variants(d)
    for code, (short, label, scope, extras) in FOCUS_BATCH.items():
        v = by_code[code]
        assert v in bases and SC.line_of(d, v) == SC.LINE_HEALTH, code
        got = I.coverage_scope(d, v)
        assert got == scope and S.limited_label(d, v, got) == label and S.product_short(d, v) == short, code
        assert set(I.focus_extras(d, v)) == extras, code
        assert len([p for p in compare.peers(d, v, vids) if p != v]) == RIVALS, code
    for code in JUNIOR_CODES:
        v = by_code[code]
        assert v not in vids and v not in S.targets(d) and v not in S.gate_targets(d), code
    columns = S.map_columns(d)
    batch = {SC.product_of(d, by_code[c]) for c in FOCUS_BATCH}
    assert batch <= set(SC.FOCUS_SCOPES)
    monkeypatch.setattr(SC, "EXCLUDED_PRODUCTS", SC.EXCLUDED_PRODUCTS + tuple(batch))
    assert S.map_columns(d) == columns


def test_focus_batch_scope_note_names_the_covers_left_out(loaded_batch):
    """비교에서 뺀 보유 담보(screen.FOCUS_UNCOMPARED)는 비교 범위 안내에 이름과 이유가 나온다. 합산 후유장해(50% 이상)는 암케어보험
    기본형과 뇌심케어보험의 후유장해보장특약에 있고, 암뇌심주요치료비보험에는 없어 그 문장이 나오지 않는다.
    이유에 적은 사실(타사의 담보는 상해, 질병 등 원인별 담보)이 비교하는 타사 종형의 자료와 맞는지도 본다. 같은 담보를 가진 타사는 없다.
    타사 모두가 원인별 담보로 보장한다고 적지 않으므로 장해보장 담보가 없는 타사와 합산 후유장해(80% 이상)를 가진 타사는 있어도 된다."""
    d = loaded_batch
    ctx = S._Ctx(d, None, load_relations(within=set(d.std)))
    by_code = {v["공시상품코드"]: vid for vid, v in d.variants.items() if v["기관코드"] == "EPOST"}
    sentence = ("이 종형이 보유한 합산 후유장해(50% 이상)는 원인을 구분하지 않고 보장하는 급부라 상해, 질병 등 원인별로 나눈 타사 담보와 "
                "보장 범위가 달라 비교하지 않았습니다.")
    peers = set()
    for code, (_, _, _, extras) in FOCUS_BATCH.items():
        v = by_code[code]
        ids, values = S.scope_note(ctx, v)
        note = S.scope_note_text(ctx, v)
        has = not code.startswith("P5001")
        assert I.focus_uncompared(d, v) == (["STD_DS_ANY_50"] if has else []), code
        assert ("라_범위한정_제외보유" in ids) == has == (sentence in note), code
        assert values["그밖수"] == len(extras) and "합산 후유장해" not in values["그밖담보"], code
        peers |= set(ctx.default_peers(v))
    assert len({d.variants[p]["기관코드"] for p in peers}) == RIVALS
    by_cause = 0
    for p in peers:
        disability = {s for s in I.Holding(d, p).possible if s in d.std and d.std[s]["보장대분류"] == "장해보장"}
        # 장애 진단비(STD_DS_DISABLED_REG. 2026-12-28 사전 보완)는 장애인 등록을 기준으로 주는 정액 진단비라 후유장해 지급률 담보가 아니다
        assert "STD_DS_ANY_50" not in disability, p
        assert all(s.startswith(("STD_DS_INJURY", "STD_DS_DISEASE", "STD_DS_CANCER", "STD_DS_LIVING", "STD_DS_DISABLED_REG"))
                   for s in disability - {"STD_DS_ANY_80"}), p
        by_cause += any(s.startswith(("STD_DS_INJURY", "STD_DS_DISEASE", "STD_DS_CANCER")) for s in disability)
    assert by_cause > len(peers) / 2


def test_focus_batch_counts_match_across_the_screen(loaded_batch):
    """새 보장 범위 한정 상품의 전체 요약 보유 담보 문장, 치료 단계표, 담보 비교 표, 비교 범위 안내가 같은 담보를 센다. 기대값은
    스냅샷의 급부와 확정 매핑에서 직접 센다(확정 매핑의 표준담보 가운데 정한 대분류의 담보와 범위 밖에 가진 비교 담보)."""
    d = loaded_batch
    rel = load_relations(within=set(d.std))
    by_code = {v["공시상품코드"]: vid for vid, v in d.variants.items() if v["기관코드"] == "EPOST"}
    held: dict[str, set[str]] = {}
    for bid in d.benefits:
        view = d.benefit_view(bid)
        if view["std"] in d.std:
            held.setdefault(d.riders[view["tid"]]["종형ID"], set()).add(view["std"])
    out = S.export(d, I.analyze(d, rel), rel)
    cover = C4.build_cover(d, out, rel)
    confirmed = lambda cell: isinstance(cell, dict) and bool(cell.get("i"))
    for code, (_, _, scope, extras) in FOCUS_BATCH.items():
        v = by_code[code]
        entry = out["기준별"][v]
        grid, line = entry["치료여정"], next(x for x in entry["브리핑"] if x["줄"] == "라")
        want = lambda vid: {s for s in held[vid] if d.std[s]["보장대분류"] in scope or s in extras}
        by_type = {t: sum(d.std[s]["급부유형"] == t for s in want(v)) for t in grid["열"]}
        # 비교하지 않는 보유 담보는 합산 후유장해뿐이고 범위 안내가 따로 알린다
        assert held[v] - want(v) == set(I.focus_uncompared(d, v)) and extras <= want(v), code
        # 문장
        split = ", ".join(f"{t} {n}" for t, n in by_type.items())
        kind = d.variants[v]["종형명"]
        assert f" 비교한 담보 가운데 확정 급부 기준 보유 담보는 우체국 {kind} {len(want(v))}개({split}), 타사 {RIVALS}개사의 " in line["문장"], code
        assert line["값"]["그밖수"] == len(extras) and [r["보유수"] for r in line["값"]["상대보유"]] == [
            len(want(p)) for p in entry["맞붙는종형"]], code
        # 치료 단계표: 정한 대분류와 그 밖에 비교하는 담보의 대분류가 행이고, 종형마다 같은 담보를 센다
        assert set(grid["행"]) == set(scope) | {d.std[s]["보장대분류"] for s in extras}, code
        for r in grid["종형"]:
            assert {s for m in r["담보"].values() for ids in m.values() for s in ids} == want(r["종형ID"]), (code, r["종형ID"])
            assert sum(r["합계"].values()) == r["전체"] == len(want(r["종형ID"])) and not r["기타"], (code, r["종형ID"])
        assert grid["종형"][0]["합계"] == by_type, code
        # 담보 비교 표: 확정 급부가 있는 칸
        table = cover["b"][v]
        for k, vid in enumerate(table["cols"]):
            assert {r[0] for r in table["rows"] if confirmed(r[1][k])} == want(vid), (code, vid)


def test_stereotactic_radiation_is_not_a_sole_strength_of_the_cancer_product(loaded_batch):
    """항암 정위적방사선치료비는 타사의 항암방사선치료비에 포함되므로 암케어보험 기본형의 단독 보유 강점으로 나오지 않는다(2026-12-23)."""
    d = loaded_batch
    rel = load_relations(within=set(d.std))
    care = [v for v in I.base_variants(d)[1] if SC.product_of(d, v) == "EPOST_CANCERCARE_BASIC"]
    assert len(care) == 3
    for b in I.analyze(d, rel, care)["기준"]:
        assert "STD_CA_TX_STEREO" in I.Holding(d, b["종형ID"]).has
        assert not [x for x in b["시사점"] if x["표준담보ID"] == "STD_CA_TX_STEREO" and x["유형"] == I.UNIQUE], b["종형ID"]


def test_committed_screen_data_has_the_focus_batch(loaded_batch):
    """커밋된 화면 자료에 새 보장 범위 한정 기준 종형 일곱이 종합형 뒤, 상해보험 앞에 있고 주니어형은 없다. 화면 자료를 그 상품을
    적재한 주간 마감 자료로 다시 만들기 전에는 건너뛴다."""
    import json
    src = Path(__file__).resolve().parents[1] / "proto_src" / "console4"
    sales, cover = (json.loads((src / p).read_text(encoding="utf-8")) for p in ("sales.json", "cover.json"))
    if sales["자료시각"] != loaded_batch.meta.get("snapshot_at"):
        pytest.skip("커밋된 화면 자료가 지금 주간 마감 자료로 만든 것이 아니다")
    code = {b["종형ID"]: loaded_batch.variants[b["종형ID"]]["공시상품코드"] for b in sales["기준종형"]}
    rows = {code[b["종형ID"]]: b for b in sales["기준종형"]}
    assert set(FOCUS_BATCH) <= set(rows) and not set(JUNIOR_CODES) & set(rows)
    for c, (short, label, scope, extras) in FOCUS_BATCH.items():
        assert (rows[c]["상품약칭"], rows[c]["전용표시"], rows[c]["보장범위"]) == (short, label, scope), c
        sids = {r[0] for r in cover["b"][rows[c]["종형ID"]]["rows"]}
        std_ = loaded_batch.std
        assert {s for s in sids if std_[s]["보장대분류"] not in scope} == extras, c
    # 암케어보험 기본형의 주계약 진단보험금에는 플러스적립금 알림이 붙는다
    care = cover["b"][rows["P600169"]["종형ID"]]["가입금액기준보장"]["STD_CA_DX_GENERAL"]
    assert SC.NOTE_PLUS_RESERVE_DX in cover["가입금액기준보장칸"][care["칸"][0]]["알림"]


def test_focus_product_with_named_covers_compares_them_and_the_covers_it_holds(monkeypatch):
    """비교할 표준담보를 정한 보장 범위 한정 상품(screen.FOCUS_STDS)은 같은 대분류의 다른 담보는 비교하지 않고, 정한 담보는 이 상품이
    갖지 않아도 비교한다. 그 밖에는 가진 담보만 비교한다. 안내의 관련 담보 수는 비교 표에 나오는 정한 담보의 수다."""
    name = "TEST_FOCUS"
    single = (EC, "EPOST", "단일", *next(x for x in EXTRA if x[0] == EC)[3:])

    def build():
        d = make(extra=[single if x[0] == EC else x for x in EXTRA], wide_limited=True)
        d.variants[EC].update({"모상품ID": name, "공시상품명": "무배당 우체국시험안심보험 2504"})
        return d
    before = S.export(build(), None, REL)
    monkeypatch.setattr(SC, "FOCUS_PRODUCTS", {name: "시험"})
    monkeypatch.setattr(SC, "FOCUS_SCOPES", {name: ()})
    monkeypatch.setattr(SC, "FOCUS_STDS", {name: ("STD_CA_B", "STD_CA_GAP")})       # 가진 담보 하나, 타사만 가진 담보 하나
    d = build()
    scope = I.coverage_scope(d, EC)
    assert scope == [] and I.focus_extras(d, EC) == ["STD_CA_U", "STD_CM_WIDE"]
    want = {"STD_CA_B", "STD_CA_GAP", "STD_CA_U", "STD_CM_WIDE"}
    assert {s for s in d.std if I.in_scope(d, EC, scope, s)} == want
    analysis = I.analyze(d, REL)
    out = S.export(d, analysis, REL)
    entry = next(b for b in out["기준종형"] if b["종형ID"] == EC)
    assert entry["전용표시"] == "시험 전용 상품" and entry["보장범위"] == [] and out["기준종형"].index(entry) > 4
    names = ", ".join(d.std[s]["표준담보명"] for s in ("STD_CA_U", "STD_CM_WIDE"))
    assert entry["범위안내"].startswith(
        f"시험안심보험 2504는 시험 전용 상품이라 시험 관련 담보 2개와 이 종형이 보유한 그 밖의 담보 2개({names})만 비교했습니다. 보장 범위 밖 담보 ")
    assert {r[0] for r in C4.build_cover(d, out, REL, analysis)["b"][EC]["rows"]} == want
    grid = out["기준별"][EC]["치료여정"]
    assert grid["행"] == ["암보장", "공통보장"] and grid["종형"][0]["전체"] == 3
    # 그 밖의 담보가 EXTRA_NAMES 개를 넘으면 이름 대신 보장대분류별 수를 적는다
    monkeypatch.setattr(S, "EXTRA_NAMES", 1)
    assert "그 밖의 담보 2개(암보장 1개, 공통보장 1개)만" in S.scope_note_text(S._Ctx(d, None, REL), EC)
    # 정한 담보 밖에 비교하는 담보가 없으면 그 밖의 담보를 적지 않는다
    monkeypatch.setattr(SC, "FOCUS_STDS", {name: tuple(sorted(want))})
    d = build()
    assert I.focus_extras(d, EC) == [] and S.scope_note_text(S._Ctx(d, None, REL), EC).startswith(
        "시험안심보험 2504는 시험 전용 상품이라 시험 관련 담보 4개만 비교했습니다. 보장 범위 밖 담보 ")
    for vid in before["기준별"]:
        if vid != EC:
            for key in ("맞붙는종형", "포인트", "분류집계", "치료여정", "보류요약"):
                assert out["기준별"][vid][key] == before["기준별"][vid][key], (vid, key)


def test_held_but_uncompared_cover_is_left_out_of_a_wide_base(monkeypatch):
    """가졌지만 비교하지 않는 담보(screen.HELD_UNCOMPARED)는 종합형에서도 비교 표, 시사점, 치료 단계표에서 빠지고, 비교 범위 안내에
    이름과 이유가 나온다. 그 담보를 갖지 않은 기준 종형은 바뀌지 않는다."""
    d = make()
    before_analysis = I.analyze(d, REL)
    before = S.export(d, before_analysis, REL)
    monkeypatch.setattr(SC, "HELD_UNCOMPARED", {"STD_CA_U": "타사가 나누어 보장하므로"})
    d = make()
    holders = [b for b in I.base_variants(d)[1] if "STD_CA_U" in I.Holding(d, b).possible]
    wide = [b for b in holders if I.coverage_scope(d, b) is None]
    assert wide and I.uncompared(d, wide[0]) == {"STD_CA_U": "타사가 나누어 보장하므로"} and I.uncompared(d, E2) == {}
    assert not I.in_scope(d, wide[0], None, "STD_CA_U") and I.in_scope(d, E2, None, "STD_CA_U")
    analysis = I.analyze(d, REL)
    out = S.export(d, analysis, REL)
    cover = C4.build_cover(d, out, REL, analysis)
    title = d.std["STD_CA_U"]["표준담보명"]
    for b in wide:
        assert "STD_CA_U" not in {r[0] for r in cover["b"][b]["rows"]}
        found = next(r for r in analysis["기준"] if r["종형ID"] == b)
        assert "STD_CA_U" not in {x["표준담보ID"] for x in found["시사점"] + found["뺀시사점"] + found["비교쌍목록"]}
        note = next(x for x in out["기준종형"] if x["종형ID"] == b)["범위안내"]
        assert note == f"이 종형이 보유한 {S.josa(title, '은')} 타사가 나누어 보장하므로 비교하지 않았습니다."
        line = next(x for x in out["기준별"][b]["브리핑"] if x["줄"] == "라")["문장"]
        held = len(I.Holding(d, b).has) - 1
        assert note in line and f"비교한 담보 가운데 확정 급부 기준 보유 담보는 우체국 {d.variants[b]['종형명']} {held}개(" in line
        assert out["기준별"][b]["치료여정"]["종형"][0]["전체"] == held
    for b in set(before["기준별"]) - set(holders):
        assert out["기준별"][b]["포인트"] == before["기준별"][b]["포인트"]
        assert out["기준별"][b]["치료여정"] == before["기준별"][b]["치료여정"], b


# 2026-12-24 에 화면에 올린 우체국 상품: 공시상품코드 → (표시이름, 요약이름, 전용표시, 보장범위, 비교하지 않는 보유 담보)
BATCH3 = {
    "P400063": ("든든한건강종신보험 2506 1종(해약환급금 50%지급형)", "1종(해약환급금 50%지급형)", None, None, {"STD_DT_ADVANCE"}),
    "P610190": ("내가만든희망보험 2504 질병·생활·상해", "내가만든희망보험 2504(질병·생활·상해)", None, None, set()),
    "P400072": ("당뇨안심보험 2504 단일", "당뇨안심보험 2504", "당뇨 전용 상품", [], {"STD_DS_ANY_50"}),
}
BATCH3_OFF = ("P400064", "P610185", "P610186", "P510063", "P610187", "P610188", "P610189")


@pytest.fixture(scope="module")
def batch3():
    """세 상품을 적재하고 매핑한 주간 마감 자료와, 급부와 확정 매핑에서 직접 센 종형별 표준담보. 그 전 자료면 건너뛴다."""
    if not (SNAPSHOT / "meta.json").exists():
        pytest.skip("실제 스냅샷(data/snapshot)이 없다")
    d = load(SNAPSHOT)
    by_code = {v["공시상품코드"]: vid for vid, v in d.variants.items() if v["기관코드"] == "EPOST"}
    if not set(BATCH3) & set(by_code):
        pytest.skip("든든한건강종신보험, 당뇨안심보험, 내가만든희망보험을 적재하기 전 주간 마감 자료다")
    held: dict[str, set[str]] = {}
    for bid in d.benefits:
        view = d.benefit_view(bid)
        if view["std"] in d.std:
            held.setdefault(d.riders[view["tid"]]["종형ID"], set()).add(view["std"])
    return d, by_code, held


def test_loaded_batch3_bases_and_the_variants_left_out(batch3, monkeypatch):
    """세 상품에서 기준 종형은 셋이다. 든든한건강종신보험 2종(표준형)과 내가만든희망보험의 나머지 여섯 판매형태는 기준 종형, 고객군 지도,
    인수기준 비교 어디에도 없고, 빼도 되는 근거(인수기준과 급부가 올린 종형에 모두 있음)가 자료와 맞는다."""
    d, by_code, held = batch3
    vids, bases = I.base_variants(d)
    for code in BATCH3:
        assert by_code[code] in bases and len([p for p in compare.peers(d, by_code[code], vids) if p != by_code[code]]) == RIVALS, code
    for code in BATCH3_OFF:
        v = by_code[code]
        assert v not in vids and v not in S.targets(d) and v not in S.gate_targets(d), code
    keys = ("최저가입나이", "최고가입나이", "납입기간구분", "보험기간구분", "구간최대가입금액만원")
    terms = lambda v: sorted(tuple(str(r.get(k)) for k in keys) for r in d.condition_rows(d.main_rider(v)))
    assert terms(by_code["P400063"]) == terms(by_code["P400064"]) and terms(by_code["P400063"])
    whole = by_code["P610190"]
    names = lambda v: {(d.benefits[b]["원시급부명"], d.benefits[b]["기준지급금액만원"]) for t in d.riders_of[v] for b in d.benefits_of[t]}
    for code in BATCH3_OFF[1:]:
        assert terms(by_code[code]) == terms(whole) and names(by_code[code]) < names(whole) and held[by_code[code]] < held[whole], code
    columns = S.map_columns(d)
    monkeypatch.setattr(SC, "EXCLUDED_PRODUCTS", SC.EXCLUDED_PRODUCTS + ("EPOST_HEALTHLIFE", "EPOST_DIABETES", "EPOST_MYHOPE_ALL"))
    assert S.map_columns(d) == columns                       # 고객군 지도의 나이 구간은 새 상품 때문에 나뉘지 않는다


def check_counts(d, by_code, held, table_of):
    """기준 종형(table_of 의 공시상품코드)마다 전체 요약 보유 담보 문장, 치료 단계표, 담보 비교 표, 비교 범위 안내가 같은 담보를 세는지 본다.
    기대값은 스냅샷의 급부와 확정 매핑에서 직접 센 held 다. 만든 화면 자료(sales)를 돌려준다."""
    rel = load_relations(within=set(d.std))
    out = S.export(d, I.analyze(d, rel), rel)
    cover = C4.build_cover(d, out, rel)
    rows = {b["종형ID"]: b for b in out["기준종형"]}
    confirmed = lambda cell: isinstance(cell, dict) and bool(cell.get("i"))
    for code, (title, short, label, scope, skipped) in table_of.items():
        v = by_code[code]
        entry, base = out["기준별"][v], rows[v]
        assert (base["표시이름"], base["요약이름"], base["전용표시"], base["보장범위"]) == (title, short, label, scope), code
        assert set(I.uncompared(d, v)) == skipped <= held[v], code
        named = set(SC.focus_stds(d, v))
        limit = None if scope is None else (held[v] - skipped) | named       # 한정 상품이 비교하는 담보
        want = lambda vid: held[vid] - skipped if limit is None else held[vid] & limit
        grid, line = entry["치료여정"], next(x for x in entry["브리핑"] if x["줄"] == "라")
        by_type = {t: sum(d.std[s]["급부유형"] == t for s in want(v)) for t in grid["열"]}
        split = ", ".join(f"{t} {n}" for t, n in by_type.items())
        assert f"확정 급부 기준 보유 담보는 우체국 {short} {len(want(v))}개({split}), 타사 {RIVALS}개사의 " in line["문장"], code
        # 보유 담보를 모두 비교하지 않는 종형(보장 범위 한정 상품이거나 비교하지 않는 보유 담보가 있음)의 문장에는 전제가 붙는다
        assert ("비교한 담보 가운데" in line["문장"]) == (scope is not None or bool(skipped)), code
        assert [r["보유수"] for r in line["값"]["상대보유"]] == [len(want(p)) for p in entry["맞붙는종형"]], code
        for r in grid["종형"]:
            got = {s for m in r["담보"].values() for ids in m.values() for s in ids}
            assert got == want(r["종형ID"]) and r["전체"] == len(got) and not r["기타"], (code, r["종형ID"])
        table = cover["b"][v]
        for k, vid in enumerate(table["cols"]):
            assert {r[0] for r in table["rows"] if confirmed(r[1][k])} == want(vid), (code, vid)
        for s in skipped:                                                        # 비교하지 않는 보유 담보는 안내에 이름이 나온다
            assert d.std[s]["표준담보명"] in base["범위안내"], code
        if named:
            seen = {r[0] for r in table["rows"]}
            assert line["값"]["관련수"] == len(seen & named) and line["값"]["그밖수"] == len(want(v) - named), code
            assert seen == (seen & named) | want(v), code
        assert not [p for p in entry["포인트"] if out["포인트"][p]["표준담보ID"] in skipped], code
    return out


def test_batch3_counts_match_across_the_screen(batch3):
    """새 기준 종형 셋의 전체 요약 보유 담보 문장, 치료 단계표, 담보 비교 표, 비교 범위 안내가 같은 담보를 센다. 기대값은 스냅샷의 급부와
    확정 매핑에서 직접 센다."""
    d, by_code, held = batch3
    out = check_counts(d, by_code, held, BATCH3)
    assert {b["종형ID"]: b for b in out["기준종형"]}[by_code["P610190"]]["범위안내"] is None


def test_committed_screen_data_has_batch3(batch3):
    """커밋된 화면 자료의 기준 종형에 셋이 있고 뺀 종형은 없다. 대표 급부와 알림이 화면의 금액 비교에 그대로 나온다. 화면 자료를 이
    상품들을 적재한 주간 마감 자료로 재생성하기 전에는 건너뛴다."""
    import json
    d, by_code, _ = batch3
    src = Path(__file__).resolve().parents[1] / "proto_src" / "console4"
    sales, cover = (json.loads((src / p).read_text(encoding="utf-8")) for p in ("sales.json", "cover.json"))
    if sales["자료시각"] != d.meta.get("snapshot_at"):
        pytest.skip("커밋된 화면 자료가 지금 주간 마감 자료로 만든 것이 아니다")
    rows = {b["종형ID"]: b for b in sales["기준종형"]}
    gate = json.loads((src / "gate.json").read_text(encoding="utf-8"))["종형"]
    for code, (title, short, label, scope, _skipped) in BATCH3.items():
        b = rows[by_code[code]]
        assert (b["표시이름"], b["요약이름"], b["전용표시"], b["보장범위"]) == (title, short, label, scope), code
    assert not {by_code[c] for c in BATCH3_OFF} & (set(rows) | set(gate))

    def cell(code, sid):
        return cover["가입금액기준보장칸"][cover["b"][by_code[code]]["가입금액기준보장"][sid]["칸"][0]]
    assert {SC.NOTE_PLUS_RESERVE, SC.NOTE_ADVANCE_CUT} <= set(cell("P400063", "STD_DT_GENERAL")["알림"])
    cancer = cell("P400072", "STD_CA_DX_GENERAL")
    assert cancer["지급액"] == 2000 and SC.NOTE_DM_TWICE in cancer["알림"]
    assert SC.NOTE_DM_STEPS in cell("P400072", "STD_SD_DX_DIABETES")["알림"]


def test_batch3_reasons_for_left_out_covers_match_the_peers(batch3):
    """3대질병 진단 선지급금을 비교하지 않는 이유에 적은 사실: 비교하는 타사에는 같은 담보가 없고, 암, 뇌혈관질환, 심장질환을 질병별 진단비로
    보장한다. 어느 진단비를 가졌는지는 회사마다 달라 이유에 적지 않는다(셋을 모두 가지지 않은 타사도 있을 수 있다)."""
    d, by_code, held = batch3
    ctx = S._Ctx(d, None, load_relations(within=set(d.std)))
    peers = ctx.default_peers(by_code["P400063"])
    assert len(peers) == RIVALS
    for p in peers:
        assert "STD_DT_ADVANCE" not in held[p]
        assert held[p] & {"STD_CA_DX_GENERAL", "STD_HT_DX_IHD", "STD_BR_DX_STROKE", "STD_BR_DX_CEREBRO"}, p


def test_care_product_compares_every_long_term_care_cover_not_limited_to_dementia():
    """간병비보험의 비교 담보(screen.FOCUS_STDS)는 사전의 치매간병보장 담보 가운데 치매로 한정하지 않은 장기요양 담보를 모두 담는다. 사전에 그런
    담보를 더하면 이 테스트가 알려 준다."""
    if not (SNAPSHOT / "hum_표준담보사전.jsonl").exists():
        pytest.skip("실제 스냅샷(data/snapshot)이 없다")
    rows = [json.loads(x) for x in (SNAPSHOT / "hum_표준담보사전.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
    want = {r["표준담보ID"] for r in rows if r["보장대분류"] == "치매간병보장" and "치매" not in r["표준담보명"]}
    care = SC.FOCUS_STDS["EPOST_CAREEXPENSE"]
    assert want and {s for s in care if s.startswith("STD_DM_")} == want and len(set(care)) == len(care)
    assert set(care) <= {r["표준담보ID"] for r in rows}


def test_diabetes_product_representative_does_not_need_a_diabetes_diagnosis(batch3):
    """당뇨플러스 진단특약 넷의 대표 급부는 당뇨병 진단이 확정되지 않은 때의 2,000만 원 행이다(rep.REVISION_1224 의 F1). 규칙을 끄면 당뇨병
    진단이 확정된 뒤에만 받는 4,000만 원 행이 대표가 된다. 다른 종형의 대표 급부는 바뀌지 않는다."""
    from postlife.site import rep as REP
    d, by_code, held = batch3
    v = by_code["P400072"]
    four = {"STD_CA_DX_GENERAL", "STD_BR_DX_HEMORRHAGE", "STD_HT_DX_AMI", "STD_SD_DX_KIDNEY_END"}
    now = {(x, s): I.Holding(d, x).rep(s) for x in held for s in held[x]}
    with REP.before_revision_1224():
        old = {(x, s): I.Holding(d, x).rep(s) for x in held for s in held[x]}
    changed = {k for k in now if (now[k] or {}).get("id") != (old[k] or {}).get("id")}
    assert changed == {(v, s) for s in four}
    assert {now[v, s]["pay"] for s in four} == {2000} and {old[v, s]["pay"] for s in four} == {4000}
    assert all("확정되지 않고" in now[v, s]["name"] and now[v, s]["red"] for s in four)


def test_general_death_covers_the_deaths_by_cause_on_the_screen(batch3):
    """일반사망보험금을 가진 종신보험(든든한건강종신보험, 하나로OK보험 두 종형)에서 원인별 사망 담보는 개정 검토 후보가 아니라 관련 담보 안내이고,
    문장이 일반사망보험금을 근거로 든다. 하나로OK보험의 상해사망보험금만은 그 부분 담보(교통재해 사망, 교통재해 외 재해 사망)를 모두 가져서
    일반사망보험금이 아니라 부분 담보 둘을 근거로 든다(relations.Relations.cover 의 순서). 타사가 일반사망보험금만 가지면 암케어보험의
    암 사망보험금은 "상대에 없음"이 아니라 관련 담보로 보장한 것이다(2026-12-24 사용자 결정. data/proposals/표준담보_관계_일반사망_20261224.jsonl)."""
    d, by_code, held = batch3
    rel = load_relations(within=set(d.std))
    out = S.export(d, I.analyze(d, rel), rel)
    cover = C4.build_cover(d, out, rel)
    gaps = {"P400063": {"STD_DT_DISEASE", "STD_DT_INJURY", "STD_DT_INJURY_TRAFFIC"}, "P400083": {"STD_DT_DISEASE", "STD_DT_INJURY"},
            "P400085": {"STD_DT_DISEASE", "STD_DT_INJURY"}}
    for code, want in gaps.items():
        assert "STD_DT_GENERAL" in held[by_code[code]] and not want & held[by_code[code]], code
        points = [out["포인트"][x] for x in out["기준별"][by_code[code]]["포인트"]]
        found = {p["표준담보ID"]: p for p in points if p["표준담보ID"] in want}
        assert set(found) == want and {p["분류"] for p in found.values()} == {"관련 담보 안내"}, code
        row = {r[0]: r[1][0] for r in cover["b"][by_code[code]]["rows"]}
        for sid, p in found.items():
            parts = code != "P400063" and sid == "STD_DT_INJURY"
            via = ["STD_DT_INJURY_NONTRAFFIC", "STD_DT_INJURY_TRAFFIC"] if parts else ["STD_DT_GENERAL"]
            name = "교통재해 외 재해 사망보험금과 교통재해 사망보험금" if parts else "일반사망보험금"
            assert f"에 없습니다. {name}의 지급사유에 해당하면 그 담보로 지급됩니다" in p["문장"], (code, sid)
            assert row[sid] == {"c": ["부분 담보" if parts else "넓은 담보", via, False]}, (code, sid)
            own = {e["급부ID"] for e in p["근거"] if e["종형ID"] == by_code[code]}
            assert {d.benefit_view(b)["std"] for b in own} == set(via), (code, sid)
    care = [v for v in I.base_variants(d)[1] if SC.product_of(d, v) == "EPOST_CANCERCARE_BASIC"]
    seen = 0
    for v in care:
        table = cover["b"][v]
        for p, pair in zip(table["cols"][1:], table["쌍판정"]["STD_DT_CANCER"]):
            if "STD_DT_GENERAL" in held[p] and "STD_DT_CANCER" not in held[p]:
                seen += 1
                assert pair[0] == "관계 담보로 덮음", (v, p)
    assert len(care) == 3 and seen


# 2026-12-24 두 번째 적재분(간병비보험 등 여섯 상품): 공시상품코드 → (표시이름, 요약이름, 전용표시, 보장범위, 비교하지 않는 보유 담보)
BATCH4 = {
    "P400079": ("간병비보험 2504 1종(일반가입)", "1종(일반가입)", "간병 전용 상품", [], set()),
}
CARE_SIMPLE = "P400080"      # 간병비보험 2종(간편가입). 종형 단위로 뺀다(screen.EXCLUDED_VARIANTS)
BATCH4_OFF = (CARE_SIMPLE, "P600122", "P600123", "P600124", "P600125", "P400067", "P400068", "P410062", "P410063", "P710042", "P700015",
              "P600148", "P610184")


@pytest.fixture(scope="module")
def batch4():
    """여섯 상품을 적재하고 매핑한 주간 마감 자료와, 급부와 확정 매핑에서 직접 센 종형별 표준담보. 그 전 자료면 건너뛴다."""
    if not (SNAPSHOT / "meta.json").exists():
        pytest.skip("실제 스냅샷(data/snapshot)이 없다")
    d = load(SNAPSHOT)
    by_code = {v["공시상품코드"]: vid for vid, v in d.variants.items() if v["기관코드"] == "EPOST"}
    if not set(BATCH4) & set(by_code):
        pytest.skip("간병비보험 등 여섯 상품을 적재하기 전 주간 마감 자료다")
    held: dict[str, set[str]] = {}
    for bid in d.benefits:
        view = d.benefit_view(bid)
        if view["std"] in d.std:
            held.setdefault(d.riders[view["tid"]]["종형ID"], set()).add(view["std"])
    return d, by_code, held


def test_loaded_batch4_bases_and_the_products_left_out(batch4):
    """여섯 상품에서 기준 종형은 간병비보험 1종(일반가입) 하나다. 2종(간편가입)과 나머지 다섯 상품의 종형은 기준 종형, 고객군 지도, 인수기준
    비교 어디에도 없고, 빼는 이유(screen.EXCLUDED_PRODUCTS, EXCLUDED_VARIANTS 의 설명)가 자료와 맞는다."""
    d, by_code, held = batch4
    vids, bases = I.base_variants(d)
    rivals = lambda v: [p for p in compare.peers(d, v, vids + [v]) if p != v]
    for code in BATCH4:
        assert by_code[code] in bases and len(rivals(by_code[code])) == RIVALS, code
        # 간병인 사용 입원일당은 메트라이프생명만 갖지 않는다. 간호·간병통합서비스 입원일당은 메트라이프생명과 NH농협생명만 갖지 않는다.
        # 교보생명은 2026-12-31 에 입원간병인사용특약의 급부를 더해 두 담보를 갖게 됐다
        for sid, without in (("STD_CM_HOSP_CAREGIVER", {"METLIFE"}), ("STD_CM_HOSP_NURSING_SVC", {"METLIFE", "NHLIFE"})):
            assert sid in held[by_code[code]], (code, sid)
            assert {d.variants[p]["기관코드"] for p in rivals(by_code[code]) if sid not in held[p]} == without, (code, sid)
    for code in BATCH4_OFF:
        v = by_code[code]
        assert v not in vids and v not in S.targets(d) and v not in S.gate_targets(d), code
    # 종형 단위 제외 규칙이 가리키는 종형은 간병비보험 2종 하나다
    assert [v for v, x in d.variants.items() if (x["모상품ID"], x["종형명"]) in SC.EXCLUDED_VARIANTS] == [by_code[CARE_SIMPLE]]
    # 치매요양간병보험: 담보가 모두 치매간병보장이고 같은 담보를 가진 타사가 여덟과 다섯이다. 가진 곳도 담보 16개 가운데 일부(많아야 다섯)만 같다
    # 2026-12-31 에 급부를 더해 메트라이프생명(장기간병특약의 중증치매)과 삼성생명(간편 상품의 치매 검사비, 약제치료비)이 늘었다
    for code, orgs in (("P600122", {"HYUNDAI", "MERITZ", "SAMSUNGLIFE", "DB", "HEUNGKUKLIFE", "MIRAEASSET", "SHINHANLIFE", "METLIFE"}),
                       ("P600124", {"HYUNDAI", "HEUNGKUKFIRE", "HEUNGKUKLIFE", "KB", "SAMSUNGLIFE"})):
        v = by_code[code]
        assert {d.std[s]["보장대분류"] for s in held[v]} == {"치매간병보장"} and len(held[v]) == 16, code
        assert {d.variants[p]["기관코드"] for p in rivals(v) if held[v] & held[p]} == orgs, code
        assert max(len(held[v] & held[p]) for p in rivals(v)) == 5, code
    # 임신출산보장, 어린이보장 담보를 가진 타사 종형이 없다. 치아보장은 2026-12-31 에 플러스치아보장플랜의 급부를 더한 삼성생명 한 종형이 담보 다섯을
    # 갖고, 그 밖의 타사에는 없다. 같은 종류의 상품이 아니라 치아보험은 계속 뺀다. 올려도 겹치는 담보 비교는 5건이다
    theirs = {(d.variants[v]["기관코드"], s) for v, sids in held.items() if d.variants[v]["기관코드"] != "EPOST" for s in sids
              if d.std[s]["보장대분류"] in ("치아보장", "임신출산보장", "어린이보장")}
    assert theirs == {("SAMSUNGLIFE", f"STD_DN_TX_{x}") for x in ("IMPLANT", "BRIDGE", "DENTURE", "CROWN", "FILLING")}
    overlap = lambda code: sum(len(held[by_code[code]] & held[p]) for p in rivals(by_code[code]))
    assert (len(held[by_code["P610184"]]), overlap("P610184")) == (11, 5) and (overlap("P600122"), overlap("P600124")) == (23, 14)
    # New든든한자녀지킴이보험은 0~15세, 대한민국엄마보험은 0세만 가입하고, 맞붙는 타사는 하나를 빼고 15세 이상만 가입한다
    assert {S.age_span(d, by_code[c], "M") for c in ("P710042", "P700015")} == {(0, 15)} and S.age_span(d, by_code["P600148"], "M") == (0, 0)
    for code in ("P710042", "P700015", "P600148"):
        assert sorted(S.age_span(d, p, "M")[0] >= 15 for p in rivals(by_code[code])) == [False] + [True] * (RIVALS - 1), code
    # 실속정기보험 2종(간편가입)의 담보는 둘뿐이다
    assert held[by_code["P400068"]] == {"STD_DT_GENERAL", "STD_DS_ANY_50"}


def test_care_product_leaves_the_customer_map_and_the_disclosure_notes_unchanged(batch4, monkeypatch):
    """간병비보험 1종(일반가입)을 올려도 고객군 지도의 나이 구간, 셀마다의 상태와 우리 대표 종형과 가입이 제한되는 사유, 고지 차이 문장, 다른 기준
    종형의 우체국 간편심사 유형별 종형 수가 이 상품을 뺀 화면과 같다. 2종(간편가입)까지 올리면 모두 바뀐다(종형 단위로 빼는 이유)."""
    d, by_code, _ = batch4
    rel = load_relations(within=set(d.std))
    care = {by_code["P400079"], by_code[CARE_SIMPLE]}

    def view():
        out = S.export(d, I.analyze(d, rel), rel)
        maps = {k: ([(c["lo"], c["hi"]) for c in m["열"]],
                    [[{**{x: c[x] for x in c if x != "관문흐름"},
                       "흐름": {v: x for v, x in c["관문흐름"]["종형"].items() if v not in care}} for c in line] for line in m["칸"]])
                for k, m in out["지도"].items()}
        counts = {v: list(numbers(x)) for v, x in out["기준별"].items() if v not in care}
        return maps, out["고지유형속성"], counts

    def numbers(x):
        """기준 종형 자료에 든 우체국 종형 수(우리종형수)를 간편심사 유형과 함께. 일반심사의 수는 1종만큼 늘어나므로 뺀다."""
        if isinstance(x, dict) and "우리종형수" in x and x["열쇠"] != "일반심사":
            yield x["열쇠"], x["우리종형수"]
        for v in x.values() if isinstance(x, dict) else x if isinstance(x, list) else ():
            yield from numbers(v)
    maps, traits, counts = view()
    monkeypatch.setattr(SC, "EXCLUDED_PRODUCTS", SC.EXCLUDED_PRODUCTS + ("EPOST_CAREEXPENSE",))
    assert view() == (maps, traits, counts) and any(counts.values())
    monkeypatch.undo()
    monkeypatch.setattr(SC, "EXCLUDED_VARIANTS", ())
    wide, other, more = view()
    assert maps["전체"][0] == [(15, 19), (20, 29), (30, 66), (67, 80)]
    assert wide["전체"][0] == [(15, 19), (20, 29), (30, 66), (67, 70), (71, 80)]
    assert maps["비갱신"][0] == [(15, 19), (20, 66), (67, 70), (71, 80)]
    assert wide["비갱신"][0] == [(15, 19), (20, 29), (30, 66), (67, 70), (71, 80)]
    # 전체 지도에서 앞의 세 나이 구간은 나뉘지 않지만, 나이로만 가입이 제한되던 고객군의 사유에 고지항목이 더해진다
    pairs = [(x["닫힌사유"], y["닫힌사유"]) for a, b in zip(maps["전체"][1], wide["전체"][1]) for x, y in zip(a[:3], b[:3])]
    assert {(tuple(x), tuple(y)) for x, y in pairs if x != y} == {(("나이",), ("나이", "고지항목"))}
    assert [k for k in traits if traits[k] != other[k]] == ["3·2·5·5"] and counts != more
    text = lambda x: x["3·2·5·5"]["고지해석"]["차이글"]
    assert text(traits).endswith("우체국은 2년 이내 입원만 고지합니다.") and text(other).endswith("우체국은 종형에 따라 수술 고지 여부가 다릅니다.")


def test_batch4_counts_match_across_the_screen(batch4):
    """간병비보험 1종의 전체 요약 보유 담보 문장, 치료 단계표, 담보 비교 표, 비교 범위 안내가 같은 담보를 센다. 장기요양(1~5등급) 진단비는
    DB손해보험도 가져 단독 보유 담보가 아니다. 간병인 미사용 입원일당도 그 담보로 매핑한 급부를 가진 타사는 없지만, 삼성화재, KB손해보험,
    한화손해보험의 간병인지원 입원일당 급부가 함께 보장해(data/seed/급부_함께보장담보.jsonl) 단독 보유 담보가 아니다. 좁은 담보를 적는 꼬리 문장은 단독 보유
    담보에만 붙으므로 지금 화면에는 없다(그 문장은 아래 테스트가 두 회사 자료로 본다)."""
    d, by_code, held = batch4
    out = check_counts(d, by_code, held, BATCH4)
    care = by_code["P400079"]
    peers = out["기준별"][care]["맞붙는종형"]
    assert {d.variants[p]["기관코드"] for p in peers if "STD_DM_DX_LTC" in held[p]} == {"DB"}
    assert not [p for p in out["기준별"][care]["포인트"] if out["포인트"][p]["표준담보ID"] == "STD_DM_DX_LTC" and out["포인트"][p]["세부"] == "A1"]
    sid = "STD_CM_HOSP_NOCAREGIVER"
    assert sid in held[care] and not any(sid in held[p] for p in peers)
    assert {d.variants[p]["기관코드"] for p in peers if sid in XC.of(d, p)} == {"SAMSUNGFIRE", "KB", "HANWHAFIRE"}
    assert not [p for p in out["기준별"][care]["포인트"] if out["포인트"][p]["표준담보ID"] == sid]
    assert not [x for x, p in out["포인트"].items() if p["세부"] == "A1" and "이보다 좁은" in p["문장"]]


def test_sole_cover_of_the_care_product_names_the_narrower_covers_of_a_peer(batch4):
    """타사가 더 좁은 담보를 가진 단독 보유 담보의 문장에는 그 담보를 적고, 다른 기준 종형의 문장에는 그 꼬리 문장이 없다. 20개 기관의 자료에는
    그런 단독 보유 담보가 없어(장기요양(1~5등급) 진단비를 DB손해보험도 가진다), 우체국과 삼성생명만 올린 자료로 확인한다."""
    _, by_code, _ = batch4
    d = load(SNAPSHOT, ("EPOST", "SAMSUNGLIFE"))
    rel = load_relations(within=set(d.std))
    out = S.export(d, I.analyze(d, rel), rel)
    care = by_code["P400079"]
    points = {x: out["포인트"][x] for x in out["기준별"][care]["포인트"]}
    found = [x for x, p in points.items() if p["표준담보ID"] == "STD_DM_DX_LTC"]
    assert len(found) == 1 and points[found[0]]["세부"] == "A1"
    assert points[found[0]]["문장"].endswith("삼성생명에는 이보다 좁은 장기요양(1~4등급) 진단비가 있습니다.")
    assert [x for x, p in out["포인트"].items() if p["세부"] == "A1" and "이보다 좁은" in p["문장"]] == found
    # 좁은 담보를 가진 타사가 없는 단독 보유 담보(간병인 미사용 입원일당)에는 그 꼬리 문장이 없고 입원 담보의 주의 문장으로 끝난다
    (alone,) = [p for p in points.values() if p["표준담보ID"] == "STD_CM_HOSP_NOCAREGIVER"]
    assert alone["세부"] == "A1" and alone["문장"].endswith(S.TEMPLATES["A1_주의"])


def test_care_product_pay_forms_make_no_verdict_from_unread_text(batch4):
    """간병비보험의 지급횟수제한 문구는 모두 읽히거나 비어 있고(사망보험금), 감액예외 글은 모두 재해 예외로 읽힌다
    (2026-12-31 보완 R3. 그 전에는 읽지 못해 감액이 판정 보류였다)."""
    d, by_code, held = batch4
    for code in BATCH4:
        h = I.Holding(d, by_code[code])
        for sid in held[by_code[code]]:
            r = h.rep(sid)
            kinds = {t.kind for t in I.pay_tags(r["limit"])}
            assert I.UNREAD not in kinds and (kinds or d.std[sid]["급부유형"] == "사망"), (code, sid)
            assert I.cut_case(r) == (I.CUT_INJURY if r.get("exc") else None), (code, sid)
            with I.before_revision_1231():
                assert I.cut_exception(r) == bool(r.get("exc")), (code, sid)
        # 알림(NOTE_CAREGIVER_HOURS)에 적은 네 금액이 급부의 금액이고, 대표 급부는 요양병원 외 8시간 이상이다
        use = {(("요양병원 제외" in b["name"]), ("8시간 이상" in b["name"])): b["pay"] for b in h.confirmed["STD_CM_HOSP_CAREGIVER"]}
        assert use == {(True, True): 6, (True, False): 3, (False, True): 2, (False, False): 1}, code
        assert h.rep("STD_CM_HOSP_CAREGIVER")["pay"] == 6, code


def test_committed_screen_data_has_batch4(batch4):
    """커밋된 화면 자료의 기준 종형에 간병비보험 1종이 있고, 뺀 종형은 화면 자료 어디에도 없다. 급부 알림이 화면의 금액 비교에 나온다.
    화면 자료를 이 상품들을 적재한 주간 마감 자료로 재생성하기 전에는 건너뛴다."""
    d, by_code, held = batch4
    src = Path(__file__).resolve().parents[1] / "proto_src" / "console4"
    sales, cover = (json.loads((src / p).read_text(encoding="utf-8")) for p in ("sales.json", "cover.json"))
    if sales["자료시각"] != d.meta.get("snapshot_at"):
        pytest.skip("커밋된 화면 자료가 지금 주간 마감 자료로 만든 것이 아니다")
    rows = {b["종형ID"]: b for b in sales["기준종형"]}
    gate = json.loads((src / "gate.json").read_text(encoding="utf-8"))["종형"]
    for code, (title, short, label, scope, _skipped) in BATCH4.items():
        b = rows[by_code[code]]
        assert (b["표시이름"], b["요약이름"], b["전용표시"], b["보장범위"]) == (title, short, label, scope) and by_code[code] in gate, code
        cell = cover["가입금액기준보장칸"][cover["b"][by_code[code]]["가입금액기준보장"]["STD_CM_HOSP_CAREGIVER"]["칸"][0]]
        assert cell["1일당"] == 6 and SC.NOTE_CAREGIVER_HOURS in cell["알림"], code
    assert not {by_code[c] for c in BATCH4_OFF} & (set(rows) | set(gate))
    # 화면이 읽는 자료 파일에 뺀 종형의 공시상품코드가 없다(관계 그래프 자료 graph.json 은 적재 자료 전체를 싣는다)
    for f in ("sales.json", "cover.json", "gate.json", "combo.json", "d.json", "tab3.js", "tab4.js"):
        text = (src / f).read_text(encoding="utf-8")
        assert not [c for c in BATCH4_OFF if c in text], f
    # 화면 비교에서 뺀 상품만 가진 대분류(임신출산보장, 어린이보장)는 비교 표와 치료 단계표에 나오지 않는다
    off = {"임신출산보장", "어린이보장"}
    assert not off & {m for x in sales["기준별"].values() for m in x["치료여정"]["행"]}
    assert not off & {d.std[r[0]]["보장대분류"] for x in cover["b"].values() for r in x["rows"]}
    # 치아보장은 2026-12-31 에 삼성생명 건강보험 한 종형의 치아 특약 급부를 더해 비교에 쓰는 종형도 갖게 됐다(담보 다섯, 우체국은 화면
    # 비교에서 뺀 상품만 가짐). 다른 타사가 치아보장 담보를 갖게 되면 아래 회사와 담보를 자료에 맞춘다
    compared = {v for x in cover["b"].values() for v in x["cols"]}
    teeth = {v: sids for v in compared if (sids := {s for s in held.get(v, ()) if d.std[s]["보장대분류"] == "치아보장"})}
    assert [d.variants[v]["기관코드"] for v in teeth] == ["SAMSUNGLIFE"]
    (owner, owned), = teeth.items()
    assert owned == {f"STD_DN_TX_{x}" for x in ("CROWN", "FILLING", "BRIDGE", "DENTURE", "IMPLANT")}
    # 비교 표: 그 종형이 비교 상대인 종합형 건강보험 기준 종형에만 담보 다섯이 나오고, 모두 우체국에 없고 삼성생명만 가진 담보다
    general = {v for v, b in rows.items() if b["보종"] == "건강보험" and b["보장범위"] is None and b["전용표시"] is None}
    shown = {v for v, x in cover["b"].items() if any(d.std[r[0]]["보장대분류"] == "치아보장" for r in x["rows"])}
    assert shown == {v for v in general if owner in cover["b"][v]["cols"][1:]} and len(shown) == 9
    for v in shown:
        x = cover["b"][v]
        lines = {r[0]: r[1] for r in x["rows"] if d.std[r[0]]["보장대분류"] == "치아보장"}
        assert set(lines) == owned, v
        for sid, cells in lines.items():
            assert [c for c, cell in zip(x["cols"], cells, strict=True) if cell] == [owner], (v, sid)
            assert x["보유기관코드"][sid] == ["SAMSUNGLIFE"] and x["판정기관코드"][sid] == {"우체국에 없음": ["SAMSUNGLIFE"]}, (v, sid)
    # 치료 단계표: 치아보장 행은 비교 표에 치아보장이 나오는 기준 종형 9개에만 있다. 그 종형이 비교 상대가 아닌 종합형 4개(처음 여는 기준
    # 종형과 같은 간편심사 종형)와 보장 범위 한정 종형, 상해보험에는 없다. 행마다 우체국 기준 종형은 0개이고 가진 종형은 그 삼성생명
    # 종형뿐이다
    journeys = {v: x["치료여정"]["종형"] for v, x in sales["기준별"].items() if "치아보장" in x["치료여정"]["행"]}
    assert set(journeys) == shown and sales["기준종형"][0]["종형ID"] in general - shown and len(general - shown) == 4
    for v, kinds in journeys.items():
        count = {k["종형ID"]: sum(k["칸"]["치아보장"].values()) for k in kinds}
        assert list(count) == cover["b"][v]["cols"] and count[v] == 0, v
        assert {k: n for k, n in count.items() if n} == {owner: len(owned)}, v
    # 기준 종형 32개 모두: 치료 단계표에 모두 0인 행이 없고, 행의 대분류는 비교 표에서 확정 급부가 하나라도 있는
    # 담보의 대분류와 같으며 차례는 보장 분야의 차례(compare.GROUP_ORDER)다
    assert len(sales["기준별"]) == 32
    for v, x in sales["기준별"].items():
        grid = x["치료여정"]
        assert not [m for m in grid["행"] if not any(n for k in grid["종형"] for n in k["칸"][m].values())], v
        sure = {d.std[r[0]]["보장대분류"] for r in cover["b"][v]["rows"] if any(c and c.get("n") for c in r[1])}
        assert grid["행"] == [m for m in compare.GROUP_ORDER if m in sure], v


def test_phrase_kind_of_a_cover_combination_names_the_product():
    """종형명이 보장종목 이름뿐이면 문장에 적는 이름은 "상품 이름(종형명)"이고, 기준 종형 메뉴의 이름은 공시 종형명 그대로다."""
    from postlife.site import names as N
    d = make()
    d.variants[EO].update({"공시상품명": "무배당 내가만든시험보험 2504 (질병·생활)", "종형명": "질병·생활"})
    assert N.phrase_kind(d, EO) == "내가만든시험보험 2504(질병·생활)" and N.kind_name(d, EO) == "질병·생활"
    assert N.names_product(d, EO) and N.names_product(d, ET) and not N.names_product(d, E2)
    assert S.base_display(d, EO) == "내가만든시험보험 2504(질병·생활)" and S.product_short(d, EO) == "내가만든시험보험 2504"
    assert S.full_name(d, EO) == f"{d.org_name('EPOST')} 무배당 내가만든시험보험 2504 (질병·생활)"


def test_full_name_of_a_single_variant_product_is_the_product_name():
    """종형명이 "단일"이면 전체이름은 회사와 공시상품명뿐이다. 상품명 가운데에 괄호가 있어도 상품 이름이 두 번 나오지 않는다."""
    d = make()
    d.variants[ET].update({"공시상품명": "무배당 우체국시험건강보험(갱신형) 2504"})
    assert S.full_name(d, ET) == f"{d.org_name('EPOST')} 무배당 우체국시험건강보험(갱신형) 2504"


def test_journey_leaves_out_majors_only_excluded_products_have():
    """화면 비교에서 뺀 상품만 가진 대분류는 치료 단계표의 행이 되지 않는다(모두 0인 행이 생기지 않게). 비교에 쓰는 종형이 하나라도
    가지면 행이 된다."""
    def build(owner):
        b = Book(extra=EXTRA)
        fill(b)
        b.t["hum_표준담보사전"].append(std("STD_KD_T", "어린이보장", "선천이상 시험", "수술"))
        for r in b.t["sys_상품종형"]:
            r["모상품ID"] = PRODUCT.get(r["종형ID"], r.get("모상품ID"))
        b.ben(owner, "STD_KD_T")
        return Data(b.t)
    assert "어린이보장" not in S.journey(build(ET), E1, None, None, REL)["행"]      # ET 는 화면 비교에서 뺀 상품(EPOST_TOTAL)
    assert "어린이보장" in S.journey(build(H1), E1, None, None, REL)["행"]


def test_journey_leaves_out_majors_nobody_in_the_grid_has():
    """비교에 쓰는 종형이 가진 대분류라도 그 표의 종형(기준 종형과 비교 상대)이 모두 갖지 않았으면 그 기준 종형의 행이 되지 않는다.
    가진 종형이 비교 상대에 있는 표에는 행이 있고, 남은 행의 차례와 칸, 합계는 같다. 매핑 검수 대기만 있는 담보는 칸에서 세지 않으므로
    행도 만들지 않는다."""
    def build(owner, **kw):
        b = Book(extra=EXTRA)
        fill(b)
        b.t["hum_표준담보사전"].append(std("STD_KD_T", "어린이보장", "선천이상 시험", "수술"))
        for r in b.t["sys_상품종형"]:
            r["모상품ID"] = PRODUCT.get(r["종형ID"], r.get("모상품ID"))
        b.ben(owner, "STD_KD_T", **kw)
        return Data(b.t)
    d = build(H1)
    with_owner, without = (S.journey(d, E1, peers, None, REL) for peers in ([H1, S1], [S1]))
    assert "어린이보장" in with_owner["행"] and "어린이보장" not in without["행"]
    assert without["행"] == [m for m in with_owner["행"] if m in without["행"]] and "암보장" in without["행"]
    for a, b in ((with_owner["종형"][0], without["종형"][0]), (with_owner["종형"][2], without["종형"][1])):
        assert {m: a["칸"][m] for m in without["행"]} == b["칸"] and {m: a["담보"][m] for m in without["행"]} == b["담보"]
        assert (a["종형ID"], a["합계"], a["전체"], a["기타"]) == (b["종형ID"], b["합계"], b["전체"], b["기타"])
    assert "어린이보장" in S.journey(build(E1), E1, [S1], None, REL)["행"]      # 기준 종형만 가져도 행이 된다
    assert "어린이보장" not in S.journey(build(H1, state="대기"), E1, [H1, S1], None, REL)["행"]


# ---------- 보종(건강보험, 상해보험) ----------
EI, EN = "EPOST_EI_aaaaaa", "EPOST_EN_aaaaaa"              # 우체국 상해보험 종형(종 구분 없는 상품, 1종)
HI, SI = "HANWHALIFE_HI_bbbbbb", "SAMSUNGFIRE_SI_cccccc"   # 타사 상해보험 종형
GENERAL = (None,) * 5
INJURY_EXTRA = [
    (EI, "EPOST", "단일", "일반심사", "일반", GENERAL, "비갱신", "표준형", "2025-04-03", [(15, 70)]),
    (EN, "EPOST", "1종(일반형)", "일반심사", "일반", GENERAL, "비갱신", "표준형", "2025-04-03", [(19, 60)]),
    # HI 는 갱신유형이 우체국 4종(일반가입) EG 와 같아, 보종을 보지 않으면 EG 의 한화생명 짝으로 HG 대신 뽑힌다
    (HI, "HANWHALIFE", "단일", "일반심사", "일반", GENERAL, "갱신", "표준형", "2026-10-01", [(15, 80)]),
    (SI, "SAMSUNGFIRE", "1종(운전자용)", "일반심사", "일반", GENERAL, "비갱신", "표준형", "2026-07-01", []),
]
INJURY_PRODUCT = {EI: "TEST_INJ_E", EN: "TEST_INJ_E2", HI: "TEST_INJ_H", SI: "TEST_INJ_S"}
INJURY_TITLE = {EI: "무배당 우체국시험상해보험 2504", EN: "무배당 시험안전보험 2504 1종(일반형)",
                HI: "한화생명 시험상해보험(무배당)", SI: "무배당 시험화재 운전자상해보험 1종(운전자용)"}
INJ = {"STD_IJ_T": ("상해보장", "골절 시험", "진단"), "STD_IJ_GAP": ("상해보장", "상해 빈자리 시험", "진단"),
       "STD_DT_T": ("사망보장", "재해 사망 시험", "사망"), "STD_CL_T": ("비용배상보장", "운전자 비용 시험", "비용"),
       "STD_CM_INJ_T": ("공통보장", "상해 입원 시험", "입원"), "STD_CM_ER_T": ("공통보장", "응급실 시험", "통원"),
       "STD_IJ_ER_T": ("상해보장", "교통재해 응급실 시험", "통원"), "STD_CM_REHAB_T": ("공통보장", "재활 시험", "치료"),
       "STD_SD_T": ("특정질병보장", "관절 질환 시험", "진단"), "STD_DS_T": ("장해보장", "교통재해 장해 시험", "장해"),
       "STD_DS_GAP": ("장해보장", "상해 후유장해 시험", "장해")}


@pytest.fixture
def lines(monkeypatch):
    """보종 표를 지어낸 상품으로 바꾼다."""
    monkeypatch.setattr(SC, "PRODUCT_LINES", {p: SC.LINE_INJURY for p in INJURY_PRODUCT.values()})


def make_lines(injury: bool = True, on: bool = True) -> Data:
    """test_site_sales 의 Book(건강보험 종형)에 상해보험 종형 넷과 그 급부를 더한 자료. injury 가 거짓이면 더하지 않은 같은 자료다
    (건강보험 쪽 결과가 그대로인지 비교할 때 쓴다). 건강보험 급부는 fill 이 먼저 만들어 두 자료의 급부ID 가 같다. on 은 상해보험 기준
    종형 스위치(Data.injury_bases)다."""
    b = Book(extra=INJURY_EXTRA if injury else ())
    fill(b)
    if not injury:
        d = Data(b.t)
        d.injury_bases = on
        return d
    b.t["hum_표준담보사전"] += [std(sid, *v) for sid, v in INJ.items()]
    for r in b.t["sys_상품종형"]:
        if r["종형ID"] in INJURY_PRODUCT:
            r["모상품ID"] = INJURY_PRODUCT[r["종형ID"]]
            r["공시상품명"] = INJURY_TITLE[r["종형ID"]]
    for sid in ("STD_IJ_T", "STD_DT_T", "STD_CM_INJ_T", "STD_SD_T"):
        b.ben(EI, sid)                            # STD_SD_T: 우체국 상해 상품이 가진 범위 밖 담보(앞세울 강점으로 나오면 안 된다)
    b.ben(EN, "STD_IJ_ER_T"); b.ben(EN, "STD_DT_T")
    for v in (HI, SI):
        for sid in ("STD_IJ_T", "STD_IJ_GAP", "STD_CM_INJ_T", "STD_CM_ER_T", "STD_CM_REHAB_T", "STD_SD_T", "STD_CL_T",
                    "STD_DS_T", "STD_DS_GAP"):
            b.ben(v, sid)
    b.ben(HI, "STD_CA_GAP")                       # 상해 상품의 암 담보(비교 범위 밖)
    d = Data(b.t)
    d.injury_bases = on
    return d


def test_line_of_reads_the_product_table(lines):
    d = make_lines()
    assert [SC.line_of(d, v) for v in (EI, EN, HI, SI)] == [SC.LINE_INJURY] * 4
    assert SC.line_of(d, E1) == SC.LINE_HEALTH and SC.line_of(d, HG) == SC.LINE_HEALTH   # 표에 없는 상품은 건강보험
    assert SC.line_scope(d, E1) is None and SC.line_scope(d, EI) == SC.LINE_SCOPES[SC.LINE_INJURY]
    # 2026-12-14 결정: 상해보장, 장해보장, 사망보장과 공통보장 전체. 비용배상보장은 우체국이 팔 수 없는 보장이라 넣지 않는다
    assert set(SC.LINE_SCOPES[SC.LINE_INJURY]) == {"공통보장", "상해보장", "장해보장", "사망보장"}


def test_peers_stay_inside_the_line(lines):
    d = make_lines()
    vids, bases = I.base_variants(d)
    assert {EI, EN} <= set(bases) and {HI, SI} <= set(vids)
    assert compare.peers(d, EI, vids) == [EI, HI, SI]                            # 상해보험 기준 종형은 타사 상해보험 종형과
    assert compare.peers(d, EG, vids) == compare.peers(make_lines(False), EG, I.base_variants(make_lines(False))[0])
    assert not {HI, SI} & set(compare.peers(d, EG, vids))                        # HI 는 갱신유형이 같아도 뽑히지 않는다
    assert HG in compare.peers(d, EG, vids)
    # 고객군 지도와 인수기준 비교는 건강보험 종형만 쓴다
    assert not {EI, EN, HI, SI} & set(S.gate_targets(d)) and not {EI, EN, HI, SI} & set(S.targets(d))


def test_switch_off_keeps_injury_bases_off_and_peers_inside_the_line(lines):
    """끈 상태: 우체국 상해보험 종형은 기준 종형도 비교 상대 종형도 아니고, 타사 상해보험 종형은 비교 상대 종형에 남지만 보종이 달라 건강보험
    기준 종형의 짝이 되지 않는다. 건강보험 기준 종형의 결과는 켠 상태와 같다."""
    off, on = make_lines(on=False), make_lines()
    vids, bases = I.base_variants(off)
    assert not {EI, EN} & set(vids) and {HI, SI} <= set(vids)
    assert set(bases) == set(I.base_variants(on)[1]) - {EI, EN}
    assert not {HI, SI} & set(compare.peers(off, EG, vids))
    ra = {r["종형ID"]: r for r in I.analyze(off, REL)["기준"]}
    rb = {r["종형ID"]: r for r in I.analyze(on, REL)["기준"]}
    assert set(ra) == set(rb) - {EI, EN}
    for base in ra:
        assert ra[base] == rb[base], base
    sa, sb = S.export(off, None, REL), S.export(on, None, REL)
    assert [b["종형ID"] for b in sa["기준종형"]] == [b["종형ID"] for b in sb["기준종형"] if b["종형ID"] not in (EI, EN)]
    assert not {EI, EN} & set(sa["기준별"]) and sa["지도"] == sb["지도"]


def test_injury_scope_uses_majors_only(lines):
    """상해보험 기준 종형의 비교 범위는 대분류로만 정한다: 공통보장은 이름과 관계없이 모두 들고, 비용배상보장과 특정질병보장은 빠진다."""
    d = make_lines()
    scope = I.coverage_scope(d, EI)
    assert scope == [m for m in compare.GROUP_ORDER if m in SC.LINE_SCOPES[SC.LINE_INJURY]]
    assert I.coverage_scope(d, E1) is None                                       # 건강보험 종합형은 그대로
    inside = {sid: I.in_scope(d, EI, scope, sid) for sid in INJ}
    assert inside == {"STD_IJ_T": True, "STD_IJ_GAP": True, "STD_DT_T": True, "STD_CL_T": False, "STD_CM_INJ_T": True,
                      "STD_CM_ER_T": True, "STD_IJ_ER_T": True, "STD_CM_REHAB_T": True, "STD_SD_T": False,
                      "STD_DS_T": True, "STD_DS_GAP": True}
    assert I.in_scope(d, E1, None, "STD_SD_T") and not I.in_scope(d, EI, scope, "STD_CA_GAP")
    assert not hasattr(I, "line_common") and not hasattr(SC, "LINE_COMMON_WORDS")      # 이름 규칙은 쓰지 않는다


def test_injury_base_compares_only_injury_cover(lines):
    d = make_lines()
    res = {r["종형ID"]: r for r in I.analyze(d, REL)["기준"]}
    ei = res[EI]
    assert [p["종형ID"] for p in ei["맞붙는종형"]] == [HI, SI] and ei["보장범위"] == I.coverage_scope(d, EI)
    gaps = {x["표준담보ID"] for x in ei["시사점"] if x["유형"] == I.GAP}
    assert {"STD_IJ_GAP", "STD_CM_REHAB_T", "STD_DS_GAP"} <= gaps                 # 두 회사가 가진 상해, 공통보장, 장해 담보
    every = {x["표준담보ID"] for x in ei["시사점"] + ei["뺀시사점"]}
    assert not {"STD_SD_T", "STD_CL_T", "STD_CA_GAP"} & every                     # 범위 밖 담보는 빈자리도, 고유(앞세울 강점)도 아니다
    assert not {x["표준담보ID"] for x in ei["시사점"] if x["유형"] == I.UNIQUE} & {"STD_SD_T"}
    assert {p["표준담보ID"] for p in ei["비교쌍목록"]} <= {s for s in INJ if I.in_scope(d, EI, ei["보장범위"], s)}
    sales_obj = S.export(d, None, REL)
    cover = C4.build_cover(d, sales_obj, REL)
    rows = [r[0] for r in cover["b"][EI]["rows"]]
    assert {"STD_IJ_GAP", "STD_CM_REHAB_T"} <= set(rows) and not {"STD_SD_T", "STD_CL_T", "STD_CA_GAP"} & set(rows)
    row = next(b for b in sales_obj["기준종형"] if b["종형ID"] == EI)
    assert row["전용표시"] == "상해보험 상품" and row["이름"] == "단일" and row["상품약칭"] == "시험상해보험 2504"
    assert row["범위안내"].startswith("시험상해보험 2504는 상해보험 상품이라 타사 상해보험 상품과만 비교했고, 비교한 담보는 "
                                  "상해보장, 장해보장, 사망보장과 공통보장 담보입니다.")
    assert "보장 범위 밖 담보 3개(암보장 1개, 특정질병보장 1개, 비용배상보장 1개)" in row["범위안내"]
    # 기준 종형 차례: 건강보험 종형 뒤에 상해보험 종형
    order = [b["종형ID"] for b in sales_obj["기준종형"]]
    assert set(order[-2:]) == {EI, EN} and all(SC.line_scope(d, b) is None for b in order[:-2])
    # 치료 여정 격자의 행도 비교 범위다
    grid = sales_obj["기준별"][EI]["치료여정"]
    assert set(grid["행"]) <= set(SC.LINE_SCOPES[SC.LINE_INJURY])
    held = {s for r in grid["종형"] for per in r["담보"].values() for xs in per.values() for s in xs}
    assert not {"STD_SD_T", "STD_CL_T"} & held and {"STD_IJ_GAP", "STD_CM_REHAB_T"} <= held


def test_injury_briefing_drops_the_simple_underwriting_sentences(lines):
    """상해보험 기준 종형의 브리핑 (가)는 고객군 지도(건강보험 간편심사 기준) 문장 대신 비교 대상이 아니라는 문장이고, (나)는 그
    보종 상품의 개정이 없으면 시장 동향 문장만 적는다. 다섯 줄의 차례와 열쇠, (가)의 값은 그대로다. 건강보험 기준 종형은 그대로다."""
    d = make_lines()
    sales_obj = S.export(d, None, REL)
    brief = {x["줄"]: x for x in sales_obj["기준별"][EI]["브리핑"]}
    assert list(brief) == ["가", "나", "다", "라", "마"]
    health = {x["줄"]: x for x in sales_obj["기준별"][E1]["브리핑"]}
    assert brief["가"]["틀"] == ["가_보종"] and brief["가"]["문장"] == (
        "시험상해보험 2504는 일반심사 상해보험 상품이라 간편심사 고객군 비교 대상이 아닙니다(고객군별 가입 가능 현황은 우체국 건강보험 "
        "간편심사 상품 기준).")
    assert set(health["가"]["값"]) <= set(brief["가"]["값"]) and brief["가"]["갈곳"] == health["가"]["갈곳"]
    assert "고객군 가운데" in health["가"]["문장"] and health["가"]["틀"] != ["가_보종"]
    assert "개정" not in brief["나"]["문장"] and brief["나"]["문장"] and brief["나"]["틀"][0].startswith("나_소식")
    assert set(health["나"]["값"]) == set(brief["나"]["값"])
    plain = S.export(make_lines(False), None, REL)
    assert {x["줄"]: x for x in plain["기준별"][E1]["브리핑"]} == health


def with_loose(name: str) -> Data:
    """make_lines 의 자료에서 EN 에 매핑 후보 담보 없는 매핑 검수 대기 급부(name)를 더하고, EI 에 같은 이름 "시험교통장해"의 확정
    급부(장해보장)를 둔 자료(나르미안전보험 1종의 교통재해장해보험금 흉내)."""
    b = Book(extra=INJURY_EXTRA)
    fill(b)
    b.t["hum_표준담보사전"] += [std(sid, *v) for sid, v in INJ.items()]
    for r in b.t["sys_상품종형"]:
        if r["종형ID"] in INJURY_PRODUCT:
            r["모상품ID"] = INJURY_PRODUCT[r["종형ID"]]
            r["공시상품명"] = INJURY_TITLE[r["종형ID"]]
    for sid in ("STD_IJ_T", "STD_DT_T", "STD_CM_INJ_T", "STD_SD_T"):
        b.ben(EI, sid)
    b.ben(EI, "STD_DS_T", name="시험교통장해")                         # 같은 이름의 확정 급부(장해보장)
    b.ben(EN, "STD_IJ_ER_T"); b.ben(EN, "STD_DT_T")
    b.ben(EN, None, state="대기", name=name)                             # 매핑 후보 담보 없는 대기 급부
    for v in (HI, SI):
        for sid in ("STD_IJ_T", "STD_IJ_GAP", "STD_CM_INJ_T", "STD_CM_ER_T", "STD_CM_REHAB_T", "STD_SD_T", "STD_CL_T",
                    "STD_DS_T", "STD_DS_GAP"):
            b.ben(v, sid)
    d = Data(b.t)
    d.injury_bases = True
    return d


def test_loose_waiting_benefit_is_not_called_missing(lines):
    """기준 종형에 매핑 후보 담보가 없는 매핑 검수 대기 급부가 있으면, 같은 이름의 다른 급부가 확정된 담보와 대분류, 중분류가 같은
    담보의 미보유(빈자리)를 단정하지 않고 뺀 시사점으로 세며, 비교 범위 안내에 그 사실을 적는다. 같은 이름의 확정 급부가 없으면
    해당될 수 있는 담보를 정하지 못하므로 모든 미보유를 뺀다."""
    d0 = make_lines()
    gaps0 = {x["표준담보ID"] for x in {r["종형ID"]: r for r in I.analyze(d0, REL)["기준"]}[EN]["시사점"] if x["유형"] == I.GAP}
    assert {"STD_DS_T", "STD_DS_GAP", "STD_IJ_GAP"} <= gaps0

    d = with_loose("시험교통장해")
    assert [g["분류"] for g in I.loose_groups(d, I.Holding(d, EN))] == [[("장해보장", "장해시험")]]
    res = {r["종형ID"]: r for r in I.analyze(d, REL)["기준"]}[EN]
    gaps = {x["표준담보ID"] for x in res["시사점"] if x["유형"] == I.GAP}
    held = {x["표준담보ID"] for x in res["뺀시사점"] if any("매핑 후보 담보 없음" in r for r in x["사유"])}
    assert held == {"STD_DS_T", "STD_DS_GAP"} and not held & gaps and "STD_IJ_GAP" in gaps
    assert res["추천없는대기급부"][EN] == 1
    note = S.scope_note_text(S._Ctx(d, None, REL), EN)
    assert note.endswith("시험안전보험 2504 1종(일반형)의 시험교통장해는 표준담보 매핑이 검수 대기이고 매핑 후보 담보도 없어, "
                         "장해보장의 장해시험 담보는 미보유로 보지 않았습니다.")
    # 같은 이름의 확정 급부가 없으면 분류를 정하지 못해 미보유를 모두 뺀다
    d = with_loose("처음 보는 급부")
    res = {r["종형ID"]: r for r in I.analyze(d, REL)["기준"]}[EN]
    assert not [x for x in res["시사점"] if x["유형"] == I.GAP]
    assert "해당될 수 있는 담보를 정하지 못했으므로" in S.scope_note_text(S._Ctx(d, None, REL), EN)
    # 맞붙는 종형의 매핑 후보 없는 대기 급부는 빼는 데 쓰지 않는다(지금 규칙 그대로)
    assert I.loose_groups(d, I.Holding(d, HI)) == []


def test_health_bases_are_unchanged_by_injury_products(lines):
    """상해보험 종형을 더해도 건강보험 기준 종형의 비교 상대, 영업 인사이트, 담보 비교 행, 고객군 지도, 관문 나무가 그대로다."""
    with_inj, plain = make_lines(), make_lines(False)
    a, b = I.analyze(with_inj, REL), I.analyze(plain, REL)
    ra, rb = {r["종형ID"]: r for r in a["기준"]}, {r["종형ID"]: r for r in b["기준"]}
    assert set(rb) <= set(ra) and set(ra) - set(rb) == {EI, EN}
    for base in rb:
        assert ra[base] == rb[base], base
    sa, sb = S.export(with_inj, a, REL), S.export(plain, b, REL)
    assert sa["지도"] == sb["지도"] and sa["고지유형속성"] == sb["고지유형속성"] and sa["주석"] == sb["주석"]
    ca, cb = C4.build_cover(with_inj, sa, REL, a), C4.build_cover(plain, sb, REL, b)
    for base in rb:
        assert [r[0] for r in ca["b"][base]["rows"]] == [r[0] for r in cb["b"][base]["rows"]], base
        assert ca["b"][base]["판정요약"] == cb["b"][base]["판정요약"], base
    assert C4.build_gate(with_inj)["종형"] == C4.build_gate(plain)["종형"]


def test_single_variant_names_in_sentences(lines):
    """종형명이 "단일"인 종형은 문장과 사유 글에 상품 이름으로 적는다(기준 종형 메뉴의 이름은 "단일" 그대로)."""
    from postlife.site import names as N
    d = make_lines()
    assert N.kind_name(d, EI) == "단일" and N.phrase_kind(d, EI) == "시험상해보험 2504"
    assert N.phrase_kind(d, HI) == "시험상해보험"                                  # 회사명 낱말과 괄호 안 글을 뗀다
    assert N.phrase_kind(d, EN) == "1종(일반형)" and N.phrase_kind(d, E1) == N.kind_name(d, E1)
    assert S._kind_name(d, EI) == "시험상해보험 2504" and I.variant_label(d, HI) == "한화생명 시험상해보험"


def test_benefit_notes_reach_the_amount_cells(lines, monkeypatch):
    """상품과 담보로 정한 알림(screen.BENEFIT_NOTES)은 같은 보장금액 칸과 가입금액 기준 보장금액 칸의 알림에 붙는다."""
    from postlife.site import amount_basis as AB
    from postlife.site import same_benefit as SB
    whole = {k for k in SC.BENEFIT_NOTES if len(k) == 2}
    # 온라인암보험은 구좌로 정한 가입한도를 금액으로 환산했다는 알림이 네 담보 모두에 있다(2026-12-23)
    unit = {k for k in whole if k[0] == "EPOST_ONLINE_CANCER"}
    assert {k[1] for k in unit} == {"STD_CA_DX_GENERAL", "STD_CA_DX_HIGH", "STD_CA_DX_PSEUDO", "STD_CA_TX_CHEMORADIO"}
    assert {SC.BENEFIT_NOTES[k] for k in unit} == {SC.NOTE_CANCER_UNIT} and "구좌" in SC.NOTE_CANCER_UNIT
    # 암케어보험 기본형의 주계약 진단보험금에는 플러스적립금 알림이 갱신형과 비갱신형 모두에 있다(2026-12-23)
    care = ("EPOST_CANCERCARE_BASIC", "STD_CA_DX_GENERAL")
    assert SC.BENEFIT_NOTES[care] == SC.NOTE_PLUS_RESERVE_DX
    # 든든한건강종신보험의 사망보험금은 알림이 둘이고, 당뇨안심보험은 당뇨병 진단 뒤의 금액과 당화혈색소 기준별 급부를 알린다(2026-12-24)
    life = ("EPOST_HEALTHLIFE", "STD_DT_GENERAL")
    assert SC.BENEFIT_NOTES[life] == (SC.NOTE_PLUS_RESERVE, SC.NOTE_ADVANCE_CUT)
    diabetes = {k for k in whole if k[0] == "EPOST_DIABETES"}
    assert {k[1] for k in diabetes if SC.BENEFIT_NOTES[k] == SC.NOTE_DM_TWICE} == {
        "STD_CA_DX_GENERAL", "STD_BR_DX_HEMORRHAGE", "STD_HT_DX_AMI", "STD_SD_DX_KIDNEY_END"}
    assert {k[1]: SC.BENEFIT_NOTES[k] for k in diabetes if SC.BENEFIT_NOTES[k] != SC.NOTE_DM_TWICE} == {
        "STD_SD_DX_DIABETES": SC.NOTE_DM_STEPS}
    # 간병비보험은 간병인 사용 시간과 요양병원 여부에 따른 금액을 알린다(2026-12-24)
    nursing = {("EPOST_CAREEXPENSE", "STD_CM_HOSP_CAREGIVER"): SC.NOTE_CAREGIVER_HOURS}
    assert {k: SC.BENEFIT_NOTES[k] for k in whole if k[0] == "EPOST_CAREEXPENSE"} == nursing
    assert whole - unit - {care, life} - diabetes - set(nursing) == {
        ("EPOST_EVERRICH", "STD_DT_INJURY_TRAFFIC"), ("EPOST_EVERRICH", "STD_DT_INJURY_NONTRAFFIC")}
    # New건강클리닉보험은 1종(20년갱신형)에만 있다. 실속형에는 뇌출혈과 급성심근경색증 진단보험금이 없다
    part = {p: {k[1] for k in SC.BENEFIT_NOTES if len(k) == 3 and k[0] == p and k[2] == "갱신"}
            for p in ("EPOST_NEWCLINIC_GENERAL", "EPOST_NEWCLINIC_ECONOMY")}
    assert len(SC.BENEFIT_NOTES) == len(whole) + sum(map(len, part.values())) and len(part["EPOST_NEWCLINIC_ECONOMY"]) == 6
    assert part["EPOST_NEWCLINIC_GENERAL"] - part["EPOST_NEWCLINIC_ECONOMY"] == {"STD_BR_DX_HEMORRHAGE", "STD_HT_DX_AMI"}
    assert part["EPOST_NEWCLINIC_ECONOMY"] < part["EPOST_NEWCLINIC_GENERAL"] and "STD_CA_DX_PSEUDO" not in part["EPOST_NEWCLINIC_GENERAL"]
    assert all("플러스적립금" in t for k, t in SC.BENEFIT_NOTES.items() if k not in unit | diabetes | set(nursing) | {life})
    monkeypatch.setattr(SC, "BENEFIT_NOTES", {("TEST_INJ_E", "STD_DT_T"): "알림 시험"})
    d = make_lines()
    h = I.Holding(d, EI)
    cond = SB.default_cond(d)
    assert "알림 시험" in AB.compute(d, h, "STD_DT_T", cond)["알림"]
    assert "알림 시험" in SB.compute(d, h, "STD_DT_T", cond)["알림"]
    assert "알림 시험" not in AB.compute(d, h, "STD_IJ_T", cond)["알림"]
    assert SC.benefit_notes(d, EN, "STD_DT_T") == []
    # 갱신유형까지 적은 알림은 그 갱신유형의 종형에만 붙는다(EI 는 비갱신)
    monkeypatch.setattr(SC, "BENEFIT_NOTES", {("TEST_INJ_E", "STD_DT_T", "갱신"): "갱신 알림"})
    assert SC.benefit_notes(d, EI, "STD_DT_T") == []
    monkeypatch.setattr(SC, "BENEFIT_NOTES", {("TEST_INJ_E", "STD_DT_T", "비갱신"): "비갱신 알림"})
    assert SC.benefit_notes(d, EI, "STD_DT_T") == ["비갱신 알림"]
    # 알림이 둘이면 적은 차례대로 붙는다
    monkeypatch.setattr(SC, "BENEFIT_NOTES", {("TEST_INJ_E", "STD_DT_T"): ("첫 알림", "둘째 알림")})
    assert SC.benefit_notes(d, EI, "STD_DT_T") == ["첫 알림", "둘째 알림"]


# ---------- 상해보험 기준 종형의 화면 표시 자료(2026-12-15, 지시서 66. API.md "상해보험 기준 종형과 보종") ----------
def _strip_line_keys(obj: dict) -> dict:
    """export 결과에서 지시서 66 에 더한 열쇠(기준종형[].보종, 요약이름, 기준별[].보종안내, 보종표시)를 뺀 사본."""
    import copy
    out = copy.deepcopy(obj)
    out.pop("보종표시", None)
    for b in out["기준종형"]:
        b.pop("보종", None); b.pop("요약이름", None)
    for b in out["기준별"].values():
        b.pop("보종안내", None)
    return out


def test_line_keys_in_both_switch_states(lines):
    """기준 종형마다 보종과 요약이름이 있고, 보종안내는 상해보험 기준 종형에만, 보종표시는 상해보험 기준 종형이 있을 때만 있다.
    끈 상태는 새 열쇠를 빼면 지시서 66 앞과 같은 자료이고, 켠 상태의 건강보험 기준 종형 값은 끈 상태와 같다."""
    off, on = S.export(make_lines(on=False), None, REL), S.export(make_lines(), None, REL)
    for obj in (off, on):
        for b in obj["기준종형"]:
            assert b["보종"] == (SC.LINE_INJURY if b["종형ID"] in (EI, EN) else SC.LINE_HEALTH), b["종형ID"]
            # 요약이름: 종형명이 "단일"이면 상품 이름, 아니면 이름 그대로(건강보험 기준 종형의 표시는 바뀌지 않는다)
            assert b["요약이름"] == ("시험상해보험 2504" if b["종형ID"] == EI else b["이름"]), b["종형ID"]
            assert b["요약이름"] == obj["종형"][b["종형ID"]]["종형명"]
        health = [b["종형ID"] for b in obj["기준종형"] if b["보종"] == SC.LINE_HEALTH]
        assert health and not any("보종안내" in obj["기준별"][v] for v in health)
    assert off["보종표시"] == {} and not {EI, EN} & set(off["기준별"])
    assert set(on["보종표시"]) == {SC.LINE_INJURY} and all("보종안내" in on["기준별"][v] for v in (EI, EN))
    shown = on["보종표시"][SC.LINE_INJURY]
    assert shown == {
        "해당없음": "해당 없음",
        "해당없음설명": "상해보험 상품은 간편심사 고객군과 인수기준 비교 대상이 아닙니다.",
        "인수기준차이설명": "상해보험 상품이라 해당 없음",
        "조건안내": "상해보험 상품에는 간편심사 고객군 조건(최종 입원 또는 수술 시점, 이력 구분)과 갱신 유형 필터를 적용하지 "
                "않습니다. 나이와 성별은 가입나이와 가입한도에 적용합니다.",
        "요약지타사안내": "요약지에 포함한 타사: {names}(비교 타사 {n}개사 가운데 {m}개사. 상해보험 상품을 비교한 타사를 화면의 "
                    "회사 차례로 포함했고, 비교 타사 선택에서 변경할 수 있습니다)"}
    # 켠 상태의 건강보험 기준 종형과 전체 값은 끈 상태와 같다(새 열쇠를 빼고, 상해보험 기준 종형을 빼면)
    a, b = _strip_line_keys(off), _strip_line_keys(on)
    b["기준종형"] = [x for x in b["기준종형"] if x["종형ID"] not in (EI, EN)]
    for v in (EI, EN):
        b["기준별"].pop(v)
    assert a["기준종형"] == b["기준종형"] and a["기준별"] == b["기준별"] and a["지도"] == b["지도"]


def test_line_notice_sentences(lines):
    """보종안내: 인수기준 비교 탭, 고객군별 가입 가능 현황, 개정 내역 구역에 보일 문장. 가입나이와 한도는 브리핑 (다)의 값 그대로다."""
    on = S.export(make_lines(), None, REL)
    ei, en = on["기준별"][EI]["보종안내"], on["기준별"][EN]["보종안내"]
    gate = {x["줄"]: x for x in on["기준별"][EI]["브리핑"]}["다"]
    assert ei["보종"] == SC.LINE_INJURY and ei["개정짝수"] == 0
    # 지어낸 자료의 대표 조건에는 나이가 없어 가입나이 문장은 보종_인수_나이만이다(실제 자료는 보종_인수_나이. API.md)
    assert ei["틀"][1] == S._LINE_AGE[gate["틀"][0]] == "보종_인수_나이만"
    assert ei["인수기준"] == ("시험상해보험 2504는 일반심사 상해보험 상품이라 간편심사 고지항목별 인수기준 비교 대상이 아닙니다(인수기준 "
                          f"비교는 우체국 건강보험 간편심사 상품 기준). 가입나이는 {gate['값']['우리최저']}~{gate['값']['우리최고']}세입니다.")
    assert S.render("보종_인수_나이", {"우리최저": 15, "우리최고": 70, "나이": 50, "주계약한도만원": "1,000"}) == (
        "가입나이는 15~70세이고 50세 기준 주계약 가입한도는 1,000만원입니다.")
    assert ei["고객군현황"] == ("시험상해보험 2504는 일반심사 상해보험 상품이라 간편심사 고객군 비교 대상이 아닙니다. 고객군별 가입 "
                           "가능 현황은 우체국 건강보험 간편심사 상품 기준입니다.")
    assert ei["개정내역"] == "우체국 상해보험 상품의 직전 개정 대비 변경 내역은 수집된 자료에 없습니다."
    assert ei["틀"][0] == "보종_인수기준" and ei["틀"][2:] == ["보종_고객군현황", "보종_개정내역_없음"]
    assert en["인수기준"].startswith("시험안전보험 2504는 일반심사 상해보험 상품이라")
    # 빈 문장, 조사 오류, 건강보험 상품 이름, 대조표에서 바꾼 말이 없다
    from test_display_names import OLD
    texts = [ei["인수기준"], ei["고객군현황"], ei["개정내역"], en["인수기준"], *on["보종표시"][SC.LINE_INJURY].values(),
             {x["줄"]: x for x in on["기준별"][EI]["브리핑"]}["가"]["문장"]]
    for t in texts:
        assert t and not re.search(r"(은는|는은|이가|가이|을를|를을)(?=\s|$)", t), t
        assert "간편한건강보험" not in t and "더간편건강보험" not in t, t
        assert not OLD.search(t), t
        assert not S.forbidden_in(t), t


def test_line_notice_age_sentence_follows_the_gate_line():
    """(다)의 가입나이 틀마다 인수기준 비교 탭 안내의 가입나이 문장 틀이 하나씩 있다."""
    assert set(S._LINE_AGE) == {"다_나이", "다_나이_나이밖", "다_나이_한도모름", "다_나이_나이없음", "다_나이없음"}
    assert all(t in S.TEMPLATES for t in S._LINE_AGE.values())


def test_combo_leaves_out_injury_bases(lines):
    """구성 예시(combo.json 과 tab3.js 의 구성.V)에는 상해보험 기준 종형이 없다. 건강보험 기준 종형은 끈 상태와 같다."""
    off, on = C4.build_combo(make_lines(on=False)), C4.build_combo(make_lines())
    assert not {EI, EN} & set(on["종형"]) and on["종형"] == off["종형"]
    on_sales = S.export(make_lines(), None, REL)
    assert list(on["종형"]) == [b["종형ID"] for b in on_sales["기준종형"] if b["보종"] == SC.LINE_HEALTH]
    assert list(C4.compact_combo(on)["V"]) == list(on["종형"])


def test_loose_waiting_cell_is_pending_not_missing(lines):
    """기준 종형의 매핑 후보 담보 없는 대기 급부가 해당될 수 있는 담보의 기준 종형 칸은 매핑 검수 대기(w, 그 가운데 그런 급부 수 u)이고,
    상대가 가진 담보의 쌍판정은 우체국에 없음이 아니라 검토 대기다. 상대도 갖지 않은 담보는 둘 다 없음 그대로다."""
    d = with_loose("시험교통장해")
    sales_obj = S.export(d, None, REL)
    cover = C4.build_cover(d, sales_obj, REL)
    b = cover["b"][EN]
    rows = {r[0]: r for r in b["rows"]}
    loose = {x for g in I.loose_groups(d, I.Holding(d, EN)) for x in g["담보"]}
    hit = [sid for sid in rows if sid in loose]
    assert set(hit) == {"STD_DS_GAP", "STD_DS_T"}
    for sid in hit:
        cell = rows[sid][1][0]
        assert cell == {"r": None, "i": [], "n": 0, "w": 1, "u": 1}, sid
        assert all(v is None or v[0] == C4.PENDING_KEY for v in b["쌍판정"][sid]), sid
        assert any(v and v[0] == C4.PENDING_KEY for v in b["쌍판정"][sid]), sid
        assert all(v is None or v[1] == [f"{I.variant_label(d, EN)} {I.PENDING_MAPPING} 1건"] for v in b["쌍판정"][sid])
    # 대기 급부가 없는 같은 자료와 견주면 바뀐 것은 그 담보의 우체국 칸과 판정뿐이고, 우체국에 없음은 그만큼 줄어든다
    plain = make_lines()
    c0 = C4.build_cover(plain, S.export(plain, None, REL), REL)["b"][EN]
    none = C4.VERDICT_NAME[C4.NONE_KEY]
    before = sum(per.get(none, 0) for per in c0["판정요약"].values())
    after = sum(per.get(none, 0) for per in b["판정요약"].values())
    moved = sum(1 for sid in hit for v in b["쌍판정"][sid] if v and v[0] == C4.PENDING_KEY)
    assert before - after == moved > 0
    both = C4.BOTH_NONE
    assert sum(per.get(both, 0) for per in c0["판정요약"].values()) == sum(per.get(both, 0) for per in b["판정요약"].values())
    # 건강보험 기준 종형과 상대 칸에는 u 가 없다
    assert not any(isinstance(c, dict) and "u" in c for vid, x in cover["b"].items() for r in x["rows"]
                   for k, c in enumerate(r[1]) if vid != EN or k > 0)
