"""선행가입의 기준 특약이 "가 또는 나"로 묶인 문장을 결합 제약 행으로 싣는지(Target.either, conditions.build_rows).

사업방법서는 한 특약을 갱신형과 비갱신형으로 나눠 팔면서 "다라특약은 가나특약(갱신형) 또는 가나특약N(비갱신형)에 가입하는 경우에 한하여
부가"라고 적고, 모델은 기준 이름을 문장 그대로 한 이름으로 옮긴다. 기준 특약마다 한 행을 만들고 제약묶음키로 묶어야 화면 계산이
"둘 중 하나"로 읽는다. 특약명과 문장은 지어낸 것이다.
"""
from postlife import ids
from postlife.extract import conditions as C
from postlife.site import combo
from postlife.validate import check_rows

RENEW = "무배당 가나특약(20년갱신형) 2609"
PLAIN = "무배당 가나특약N(비갱신형) 2609"
THIRD = "무배당 마바특약 2609"
CARE = "무배당 다라특약(20년갱신형) 2609"
EITHER = f"{RENEW} 또는 {PLAIN}"


def _target(names=(RENEW, PLAIN, THIRD, CARE), vid: str = "V0") -> C.Target:
    main = {"특약ID": ids.rider_id(vid, "주계약"), "종형ID": vid, "특약계보키": ids.rider_lineage_key("주계약"),
            "담보구분": "주계약", "원시특약명": "주계약"}
    return C.target_of(vid, "1종(일반가입)", [main] + [
        {"특약ID": ids.rider_id(vid, n), "종형ID": vid, "특약계보키": ids.rider_lineage_key(n), "담보구분": "선택특약", "원시특약명": n}
        for n in names])


def _rule(base: str, target: str = CARE, kind: str = "선행가입", value: str = "") -> C.ConstraintItem:
    return C.ConstraintItem(base, [target], kind, value, "지어낸 근거")


def _rid(name: str) -> str:
    return ids.rider_id("V0", name)


def _bases(built: C.Built) -> set[str]:
    return {c["기준특약ID"] for c in built.constraints}


def test_either_base_makes_one_grouped_row_per_rider():
    built = C.build_rows([_target()], [], [], [_rule(EITHER)])
    assert check_rows("sys_결합제약", built.constraints) == {} and built.notes == []
    assert _bases(built) == {_rid(RENEW), _rid(PLAIN)} and {c["대상특약ID"] for c in built.constraints} == {_rid(CARE)}
    keys = {c["제약묶음키"] for c in built.constraints}
    assert len(keys) == 1 and None not in keys
    # 제약ID는 묶음과 상관없이 전과 같은 규칙이고, 두 행 모두 그 항목에서 온 것으로 적는다
    assert {c["제약ID"] for c in built.constraints} == {ids.constraint_id("V0", b, _rid(CARE), "선행가입") for b in _bases(built)}
    assert all(built.origin[c["제약ID"]] == [_rule(EITHER).key] for c in built.constraints)


def test_screen_calculation_needs_only_one_of_the_bases():
    order = ["주계약", RENEW, PLAIN, THIRD, CARE]
    built = C.build_rows([_target()], [], [], [_rule(EITHER)])
    vm = {"main": _rid("주계약"), "rules": [
        {"type": c["제약유형"], "base": c["기준특약ID"], "target": c["대상특약ID"], "num": c["제약수치"], "unit": c["제약단위"],
         "text": c["근거문구"], "group": c["제약묶음키"]} for c in built.constraints],
        "riders": [{"tid": _rid(n), "min": 500.0, "max": 1000.0, "ok": [True], "lim": [1000.0]} for n in order]}

    def care(*names: str) -> dict:
        rows = combo.evaluate(vm, 0, {_rid(n): 1000.0 for n in (*names, CARE)})["rows"]
        return next(r for r in rows if r["tid"] == _rid(CARE))

    assert care(RENEW)["on"] and care(PLAIN)["on"] and care(RENEW, PLAIN)["on"]
    assert not care()["on"] and not care(THIRD)["on"] and [r["code"] for r in care()["reasons"]] == ["needAny"]


def test_same_condition_from_two_documents_is_written_once():
    """사업방법서와 요약서가 같은 조건을 표기와 순서만 달리 적어도 묶음키가 같아 행이 늘지 않는다."""
    again = "(무)가나특약N(비갱신형) 혹은 (무)가나특약(20년갱신형)"
    built = C.build_rows([_target()], [], [], [_rule(EITHER), _rule(again)])
    assert len(built.constraints) == 2 and built.notes == []


def test_three_names_with_commas():
    built = C.build_rows([_target()], [], [], [_rule(f"{RENEW}, {PLAIN} 또는 {THIRD}")])
    assert _bases(built) == {_rid(RENEW), _rid(PLAIN), _rid(THIRD)} and len({c["제약묶음키"] for c in built.constraints}) == 1


def test_unknown_member_leaves_no_row():
    """하나라도 특약 목록에 없으면 행을 만들지 않는다. 찾은 것만 쓰면 그 특약에 반드시 가입해야 하는 조건이 된다."""
    for base in (f"{RENEW} 또는 무배당 없는특약 2609", f"{RENEW} 또는 주계약"):
        built = C.build_rows([_target()], [], [], [_rule(base)])
        assert built.constraints == [] and built.notes == [f"'{base}'은(는) 뽑아 둔 특약 목록에 없어 건너뜀"]


def test_conflicting_groups_are_not_mixed():
    """같은 기준과 대상의 행은 제약ID가 같아 묶음 둘에 적을 수 없다. 일부만 적으면 뜻이 바뀌므로 뒤의 항목을 통째로 뺀다."""
    for first, second in ((EITHER, f"{RENEW} 또는 {THIRD}"), (EITHER, RENEW), (RENEW, EITHER)):
        alone = C.build_rows([_target()], [], [], [_rule(first)])
        built = C.build_rows([_target()], [], [], [_rule(first), _rule(second)])
        assert built.constraints == alone.constraints and len(built.notes) == 1 and "묶음이" in built.notes[0]
    built = C.build_rows([_target()], [], [], [_rule(f"{RENEW} 또는 {CARE}")])
    assert built.constraints == [] and len(built.notes) == 1


def test_only_prerequisites_and_only_when_the_whole_name_is_unknown():
    # 묶음키를 쓸 수 없는 유형은 지금처럼 행을 만들지 않고 알린다
    built = C.build_rows([_target()], [], [], [_rule(EITHER, kind="최대연동", value="보험가입금액 이내")])
    assert built.constraints == [] and len(built.notes) == 1
    # "또는"이 이름의 일부인 특약은 그 특약 하나다
    odd = "무배당 질병 또는 재해특약 2609"
    built = C.build_rows([_target((RENEW, odd, CARE))], [], [], [_rule(odd), _rule(RENEW)])
    assert _bases(built) == {_rid(odd), _rid(RENEW)} and {c["제약묶음키"] for c in built.constraints} == {None}
