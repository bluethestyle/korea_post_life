"""대상 설정의 제외특약(종형 항목), 특약명바로잡기와 표읽기(상품 항목)를 급부 적재(scripts/load_reader_product.py)가 쓰는 길.

한 요약서에 여러 종이 함께 있고 종 전용 특약을 이름 끝의 표시로만 구분하는 상품(현대해상 마음플러스상해), 요약서 표의 특약 이름이
원문부터 오류가 있는 상품(메리츠화재 상해안심보험)을 본떴다. 추출 단위, 검증 결과 파일, 담보 이름은 모두 지어낸 것이다.
"""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import load_reader_product as L  # noqa: E402
from postlife.extract import reader_rows as RR  # noqa: E402
from postlife.extract import tables  # noqa: E402

ORG = "TESTORG"
PRECISE, GATE = "1종(가형)", "3종(나형)"


def cover(name, reason, amount="가입금액"):
    return {"보장명": name, "지급사유": reason, "지급금액": amount, "쪽": 10, "적용범위": ""}


def piece(title, covers, label="선택계약", names=None):
    out = {"특별약관": title, "구분": label, "적용범위": "", "첫쪽": 10, "끝쪽": 10, "형": "", "세부보장": covers}
    if names:
        out["특약명들"] = names
    return out


PIECES = {"형식": RR.PIECES_FORMAT, "출처": {"문서": "test_Z1_상품요약서"}, "조각": [
    piece("기본계약(가나부상(가형))", [cover("기본계약(가나부상(가형))", "가나 사고로 부상한 경우")], label="기본계약"),   # R001
    piece("기본계약(가나부상(나형))", [cover("기본계약(가나부상(나형))", "가나 사고로 부상한 경우")], label="기본계약"),   # R002 나형 전용
    piece("다라 진단", [cover("다라 진단", "다라로 진단확정시")], label="의무부가 계약"),                               # R003
    piece("다라 진단", [cover("다라 진단", "다라로 진단확정시")], label="의무부가 계약"),                               # R004 나형 쪽 같은 이름
    piece("마바 사망(나형)", [cover("마바 사망(나형)", "마바 사고로 사망한 경우")]),                                    # R005 나형 전용
    piece("사아MRI/CT검사비(연간1회한)", [cover("사아MRI/CT검사비(연간1회한)", "사아 검사를 받은 경우")],
          names=["사아MRI", "CT검사비(연간1회한)"]),                                                                     # R006 이름 안의 "/"
    piece("갱신형 자차치료비(가포함)", [cover("갱신형 자차치료비(가포함)", "자차(가포함) 치료시")]),                      # R007
    piece("갱신형 자차치료비(가포함)", [cover("갱신형 자차치료비(가포함)", "자차(가제외) 치료시")]),                      # R008 원문 오기
    piece("카타내원비(1-2등급)", [cover("카타내원비(1등급)", "1등급 내원시"), cover("카타내원비(2등급)", "2등급 내원시")]),  # R009
]}


def views():
    return RR.load_pieces(PIECES)


def test_drop_riders_by_name_and_by_occurrence():
    kept, gone = L.drop_riders(views(), [{"특약명": "기본계약(가나부상(나형))"}, {"특약명": "마바 사망 (나형)"},
                                         {"특약명": "다라 진단", "몇째": 2}])
    assert [p.number for p in kept] == ["R001", "R003", "R006", "R007", "R008", "R009"]
    assert gone == ["R002-1", "R004-1", "R005-1"]
    # 몇째를 적지 않으면 같은 이름 모두
    kept, _ = L.drop_riders(views(), [{"특약명": "다라 진단"}])
    assert "R003" not in [p.number for p in kept] and "R004" not in [p.number for p in kept]


@pytest.mark.parametrize("entry", [{"특약명": "없는 특약"}, {"특약명": "다라 진단", "몇째": 3}])
def test_drop_riders_stops_on_names_not_in_the_summary(entry):
    with pytest.raises(ValueError, match="제외특약"):
        L.drop_riders(views(), [entry])


RENAMES = [
    {"요약서특약명": "사아MRI/CT검사비(연간1회한)", "특약명": "갱신형 사아MRI/CT검사비(연간1회한)"},
    {"요약서특약명": "갱신형 자차치료비(가포함)", "몇째": 2, "특약명": "갱신형 자차치료비(가제외)"},
    {"요약서특약명": "카타내원비(1-2등급)", "특약명": "갱신형 카타내원비(1-2등급)"},
]


def test_rename_riders_replaces_names_and_matching_cover_names():
    out = {p.number: p for p in L.rename_riders(views(), RENAMES)}
    assert out["R006"].names == ("갱신형 사아MRI/CT검사비(연간1회한)",)
    assert [c.name for c in out["R006"].covers] == ["갱신형 사아MRI/CT검사비(연간1회한)"]
    assert out["R007"].title == "갱신형 자차치료비(가포함)"                 # 첫째는 그대로
    assert out["R008"].names == ("갱신형 자차치료비(가제외)",)
    assert [c.name for c in out["R009"].covers] == ["카타내원비(1등급)", "카타내원비(2등급)"]   # 세부보장 이름은 그대로
    assert out["R009"].title == "갱신형 카타내원비(1-2등급)"
    # 번호와 지급사유는 그대로다(조각 지문은 원래 추출 단위로 맞춘다)
    assert [c.number for c in out["R009"].covers] == ["R009-1", "R009-2"]
    with pytest.raises(ValueError, match="특약명바로잡기"):
        L.rename_riders(views(), [{"요약서특약명": "없는 특약", "특약명": "가"}])


def test_renamed_riders_get_renewal_and_distinct_ids():
    mine = L.rename_riders(views(), RENAMES)
    built = RR.build_rows("VID", mine, {}, L.renewal_years(mine, 20, []), {})
    riders = {r["원시특약명"]: r for r in built.riders}
    for name in ("갱신형 사아MRI/CT검사비(연간1회한)", "갱신형 자차치료비(가제외)", "갱신형 카타내원비(1-2등급)"):
        assert riders[name]["갱신여부"] is True and riders[name]["갱신주기년"] == 20
    assert "사아MRI" not in riders and "CT검사비(연간1회한)" not in riders
    ids = [r["특약ID"] for r in built.riders]
    assert len(ids) == len(set(ids))


def reading(**values):
    return RR.stored_value({**RR.DEFAULTS, "쪽": 10, "꼴": RR.RATIO, "지급률": 100, **values})


def line(number):
    p, c = RR.covers_by_number(views())[number]
    return {"번호": number, "쪽": c.page, "특약명": p.title, "급부명": c.name, "형": p.segment,
            "조각지문": RR.cover_fingerprint(p, c), "sonnet": reading(), "opus": reading(), "판정": "확정", "판정값": None}


def targets(precise_extra=None, product_extra=None):
    return {"기관코드": ORG, "공시목록URL": "https://example.invalid/list", "상품": [
        {"모상품ID": "GANA", "개정연월": "2612", "비교역할구분": "정밀비교", "갱신유형": "비갱신", "갱신주기년": None,
         "환급유형": "표준형", "납입면제적용": False, "갱신형특약주기년": 20, **(product_extra or {}),
         "종형": [{"공시상품코드": "Z1", "종형명": PRECISE, "심사유형": "일반심사", "간편고지약칭": "일반", **(precise_extra or {})},
                  {"공시상품코드": "Z1", "종형명": GATE, "심사유형": "일반심사", "간편고지약칭": "일반",
                   "비교역할구분": "인수기준비교"}]}]}


INDEX = [{"기관": ORG, "상품코드": "Z1", "상품명": "무배당 가나 상해보험", "판매시작일": "2026-12-01", "판매종료일": None,
          "문서": kind, "쪽수": 30, "해시": digest, "저장이름": f"test_Z1_{kind}"}
         for kind, digest in (("상품요약서", "h1"), ("사업방법서", "m1"))]


@pytest.fixture
def setup(tmp_path, monkeypatch):
    folder = tmp_path / "out"
    folder.mkdir()
    for e in INDEX:
        (folder / f"{e['저장이름']}.pdf").write_bytes(b"%PDF-1.4 test")
    seen = []

    def fake(pdf, layout):
        seen.append(layout)
        return views(), {}

    monkeypatch.setattr(L, "read_pieces", fake)
    path = tmp_path / "values.jsonl"
    numbers = [c.number for p in views() for c in p.covers]
    path.write_text("".join(json.dumps(line(n), ensure_ascii=False) + "\n" for n in numbers), encoding="utf-8")
    return folder, {"Z1": path}, seen


def test_build_leaves_out_excluded_riders_renames_and_reads_with_the_option(setup):
    folder, values, seen = setup
    excluded = [{"특약명": "기본계약(가나부상(나형))", "근거": "지어냄"}, {"특약명": "다라 진단", "몇째": 2, "근거": "지어냄"},
                {"특약명": "마바 사망(나형)", "근거": "지어냄"}]
    report = L.build(targets({"제외특약": excluded}, {"특약명바로잡기": RENAMES, "표읽기": ["세부보장행"]}),
                     INDEX, folder, values, layout=tables.MERITZ)
    assert seen and seen[0].cover_rows and not tables.MERITZ.cover_rows
    riders = [r["원시특약명"] for r in report.rows["sys_특약"]]
    assert "기본계약(가나부상(나형))" not in riders and "마바 사망(나형)" not in riders
    assert riders.count("다라 진단") == 1
    assert [r["원시특약명"] for r in report.rows["sys_특약"] if r["담보구분"] == "주계약"] == ["기본계약(가나부상(가형))"]
    assert "갱신형 자차치료비(가제외)" in riders and "갱신형 사아MRI/CT검사비(연간1회한)" in riders
    [group] = report.groups
    assert group.out_of_variant == ["R002-1", "R004-1", "R005-1"]
    assert not set(group.out_of_variant) & set(group.used)
    assert not report.clashes
    assert any("제외특약으로 뺀 추출 단위 3건, 세부보장 3건" in n for n in report.notes)
    assert any("특약명바로잡기로 이름을 바꾼 추출 단위 3건" in n for n in report.notes)
    assert "제외특약으로 뺀 세부보장: 3건" in L.markdown(report)


def test_a_rider_dropped_from_one_variant_is_not_renamed_there(setup):
    """특약명바로잡기는 상품에, 제외특약은 종형에 적는다. 이름을 바로잡을 특약이 이 종형에서 빠지면 그 항목만 쓰지 않는다."""
    import load_reader_conditions as LC
    from postlife.extract import variants

    folder, values, _ = setup
    excluded = [{"특약명": "카타내원비(1-2등급)", "근거": "지어냄"}]
    setting = targets({"제외특약": excluded}, {"특약명바로잡기": RENAMES})
    report = L.build(setting, INDEX, folder, values, layout=tables.MERITZ)
    riders = [r["원시특약명"] for r in report.rows["sys_특약"]]
    assert not any("카타내원비" in n for n in riders) and "갱신형 자차치료비(가제외)" in riders
    assert any("특약명바로잡기로 이름을 바꾼 추출 단위 2건" in n for n in report.notes)
    found, _ = variants.build(setting, INDEX)
    precise = next(v for v in found if v.row["종형명"] == PRECISE)
    assert len(LC.Summaries(folder, setting, tables.MERITZ).mains(precise)) == 2      # 가입조건 적재도 멈추지 않는다
    # 하나만 뺀 제외특약("몇째")과 다른 특약의 제외특약은 바로잡기를 그대로 둔다. 어디에도 없는 이름은 전과 같이 멈춘다
    for entry in ({"특약명": "카타내원비(1-2등급)", "몇째": 1}, {"특약명": "마바 사망(나형)"}):
        assert L.renames_for({"특약명바로잡기": RENAMES}, [entry]) == RENAMES
    with pytest.raises(ValueError, match="특약명바로잡기"):
        L.build(targets({"제외특약": excluded}, {"특약명바로잡기": [{"요약서특약명": "없는 특약", "특약명": "가"}]}),
                INDEX, folder, values, layout=tables.MERITZ)


def test_build_without_the_new_keys_is_unchanged(setup):
    folder, values, seen = setup
    report = L.build(targets(), INDEX, folder, values, layout=tables.MERITZ)
    assert seen == [tables.MERITZ]          # 표읽기가 없으면 회사 형식 그대로 읽는다
    [group] = report.groups
    assert group.out_of_variant == []
    assert not any("제외특약" in n or "특약명바로잡기" in n for n in report.notes)
    assert "제외특약" not in L.markdown(report)
    assert "사아MRI" in [r["원시특약명"] for r in report.rows["sys_특약"]]


def test_condition_loading_uses_the_same_pieces_for_the_main_contract(setup):
    """가입조건 적재(load_reader_conditions.Summaries)의 주계약 행도 제외특약과 표읽기를 같게 쓴다."""
    import load_reader_conditions as LC
    from postlife.extract import variants

    folder, _, seen = setup
    excluded = [{"특약명": "기본계약(가나부상(나형))", "근거": "지어냄"}]
    found, _ = variants.build(targets({"제외특약": excluded}, {"표읽기": ["세부보장행"]}), INDEX)
    precise = next(v for v in found if v.row["종형명"] == PRECISE)
    summaries = LC.Summaries(folder, targets({"제외특약": excluded}, {"표읽기": ["세부보장행"]}), tables.MERITZ)
    assert [r["원시특약명"] for r in summaries.mains(precise)] == ["기본계약(가나부상(가형))"]
    assert seen and seen[-1].cover_rows
    # 제외특약이 없으면 두 기본계약이 모두 주계약 행이다(이 보완 전과 같다)
    plain = LC.Summaries(folder, targets(), tables.MERITZ)
    found, _ = variants.build(targets(), INDEX)
    precise = next(v for v in found if v.row["종형명"] == PRECISE)
    assert len(plain.mains(precise)) == 2 and seen[-1] is tables.MERITZ
