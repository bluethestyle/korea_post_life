"""보험료 값 파일의 특약 연결, 행 만들기, 행 패키지(src/postlife/extract/premium_rows.py). 합성 자료만 쓴다(공시 원문 없음).
마지막 테스트는 커밋된 패키지가 저장소의 대응표와 값 파일에 맞는지 본다(로컬 자료 없이 통과)."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from postlife import ids
from postlife.extract import premium_rows as PR
from postlife.extract import row_package as P
from postlife.validate import check_rows

ROOT = Path(__file__).resolve().parents[1]


def variant(vid: str, code: str, name: str) -> dict:
    return {"종형ID": vid, "공시상품코드": code, "종형명": name}


def rider(vid: str, name: str, kind: str = "선택특약") -> dict:
    return {"특약ID": ids.rider_id(vid, name), "종형ID": vid, "특약계보키": ids.rider_lineage_key(name), "원시특약명": name,
            "담보구분": kind, "갱신여부": False}


def line(code: str, vname: str, name: str, age: int = 50, sex: str = "남", premium: int = 1000, base: float = 1000,
         kind: str | None = None, term: str = "20년만기", pay: str = "전기납") -> dict:
    return {"공시상품코드": code, "종형명": vname, "특약명": name, "유형": kind, "가입나이": age, "성별": sex,
            "보험기간구분": term, "납입기간구분": pay, "기준가입금액만원": base, "월납보험료원": premium,
            "출처": "가상 상품 안내장 3쪽", "비고": ""}


V1 = variant("X_A_111111", "A", "1종(간편가입315)")
V2 = variant("X_B_222222", "B", "단일")
V3 = variant("X_B_333333", "B", "단일")          # 공시상품코드와 종형명이 V2 와 같은 종형(여럿)
RIDERS = [rider(V1["종형ID"], "주계약", "주계약"), rider(V1["종형ID"], "무배당 암진단특약(20년갱신형) 2606"),
          rider(V1["종형ID"], "무배당 재해치료특약Ⅱ 2504"), rider(V1["종형ID"], "무배당 소액암진단특약 LH(무해약환급금형)"),
          rider(V2["종형ID"], "주계약", "주계약")]
NAME_MAP = {
    "종형": [{"회사": "epost", "공시상품코드": "A", "종형명": "1종(간편315)", "종형ID": V1["종형ID"], "근거": "표기만 다름"},
             {"회사": "epost", "공시상품코드": "Z", "종형명": "3종", "종형ID": None, "사유": "스냅샷에 종형 없음"}],
    "특약": [{"회사": "epost", "공시상품코드": "A", "종형명": "1종(간편315)", "특약명": "[진단] 소액암진단특약L(무해약환급금형)",
              "원시특약명": "무배당 소액암진단특약 LH(무해약환급금형)", "근거": "L형", "비고": "L형을 LH 특약에 붙임"},
             {"회사": "epost", "공시상품코드": "A", "종형명": "1종(간편315)", "특약명": "(무)건강특약N", "유형": "적립액지급형",
              "원시특약명": None, "사유": "대응 특약 없음"},
             {"회사": "epost", "공시상품코드": "A", "종형명": "1종(간편315)", "특약명": "없는이름특약",
              "원시특약명": "무배당 없는특약", "근거": "틀린 대응"},
             {"회사": "kyobo", "공시상품코드": "A", "종형명": "1종(간편315)", "특약명": "주계약", "원시특약명": None, "사유": "다른 회사"}],
}


@pytest.fixture()
def linker(tmp_path) -> PR.Linker:
    path = tmp_path / "map.json"
    path.write_text(json.dumps(NAME_MAP, ensure_ascii=False), encoding="utf-8")
    return PR.Linker(PR.load_name_map(path, "epost"), [V1, V2, V3], RIDERS)


def tid_of(name: str, vid: str = V1["종형ID"]) -> str:
    return ids.rider_id(vid, name)


def test_clean_name_strips_screen_tag_tail_word_and_variant_name():
    assert PR.clean_name("[진단] 암진단특약L(무해약환급금형)") == "암진단특약L(무해약환급금형)"
    assert PR.clean_name("뇌졸중진단(갱신형)담보") == "뇌졸중진단(갱신형)"
    assert PR.clean_name("(무)건강클리닉특약N(비갱신형) 2609 1종(일반가입)", "1종(일반가입)") == "(무)건강클리닉특약N(비갱신형) 2609"
    assert PR.clean_name("1종(일반가입)", "1종(일반가입)") == "1종(일반가입)"      # 이름 전체를 떼지는 않는다


def test_link_rules_exact_normalized_and_map(linker):
    exact = linker.link(line("A", "1종(간편315)", "주계약"))
    assert (exact.특약ID, exact.방법) == (tid_of("주계약"), PR.HOW_EXACT)
    # 배당 표기, 개정 연월 띄어쓰기, 로마 숫자(Ⅱ와 II)는 특약계보키가 같아 정규화 일치다
    norm = linker.link(line("A", "1종(간편315)", "(무)재해치료특약II 2504"))
    assert (norm.특약ID, norm.방법) == (tid_of("무배당 재해치료특약Ⅱ 2504"), PR.HOW_NORM)
    tail = linker.link(line("A", "1종(간편315)", "(무)암진단특약(20년갱신형)2606 1종(간편315)"))
    assert tail.특약ID == tid_of("무배당 암진단특약(20년갱신형) 2606")
    mapped = linker.link(line("A", "1종(간편315)", "[진단] 소액암진단특약L(무해약환급금형)"))
    assert (mapped.특약ID, mapped.방법, mapped.비고) == (tid_of("무배당 소액암진단특약 LH(무해약환급금형)"), PR.HOW_MAP,
                                                     "L형을 LH 특약에 붙임")


def test_link_does_not_guess(linker):
    # 이름이 비슷해도 특약계보키가 다르면 잇지 않는다
    got = linker.link(line("A", "1종(간편315)", "(무)암진단특약(10년갱신형) 2606"))
    assert got.특약ID is None and got.분류 == PR.R_NO_RIDER
    # 대응표에 없는 종형명은 글자 그대로 같은 종형만 찾는다
    assert linker.link(line("A", "1종(간편가입)", "주계약")).분류 == PR.R_NO_VARIANT
    # 공시상품코드와 종형명이 같은 종형이 여럿이면 잇지 않는다
    assert linker.link(line("B", "단일", "주계약")).분류 == PR.R_MANY_VARIANTS
    # 대응표의 종형ID 가 null 이면 대응표의 사유로 뺀다
    got = linker.link(line("Z", "3종", "주계약"))
    assert got.분류 == PR.R_MAP and "스냅샷에 종형 없음" in got.사유
    # 대응표의 원시특약명이 스냅샷에 없으면 잇지 않는다
    assert linker.link(line("A", "1종(간편315)", "없는이름특약")).분류 == PR.R_MAP_RIDER


def test_map_entry_with_kind_only_matches_that_kind(linker):
    paid = linker.link(line("A", "1종(간편315)", "(무)건강특약N", kind="적립액지급형"))
    assert paid.분류 == PR.R_MAP and "대응 특약 없음" in paid.사유
    other = linker.link(line("A", "1종(간편315)", "(무)건강특약N", kind="적립액미지급형"))
    assert other.분류 == PR.R_NO_RIDER                  # 유형이 다르면 대응표의 줄이 아니다


def test_name_map_is_per_company_and_rejects_repeats(tmp_path):
    path = tmp_path / "map.json"
    path.write_text(json.dumps(NAME_MAP, ensure_ascii=False), encoding="utf-8")
    assert len(PR.load_name_map(path, "kyobo").riders) == 1
    twice = {"종형": NAME_MAP["종형"] * 2, "특약": []}
    path.write_text(json.dumps(twice, ensure_ascii=False), encoding="utf-8")
    with pytest.raises(ValueError):
        PR.load_name_map(path, "epost")


def test_build_rows_pass_schema_and_use_premium_id(linker):
    lines = [line("A", "1종(간편315)", "주계약", age=40, sex="여", premium=15800, base=1000)]
    built = PR.build("kyobo", lines, linker)
    row = built.rows[0]
    assert row == {"보험료행ID": ids.premium_id(tid_of("주계약"), 40, "F", "20년만기", "전기납", "계산기"),
                   "특약ID": tid_of("주계약"), "가입나이": 40, "성별": "F", "보험기간구분": "20년만기", "납입기간구분": "전기납",
                   "기준가입금액만원": 1000, "월납보험료원": 15800, "출처구분": "계산기"}
    assert check_rows(PR.TAB, built.rows) == {}
    assert PR.build("epost", lines, linker).rows[0]["출처구분"] == "안내장"


def test_build_duplicates_and_bad_lines(linker):
    a = line("A", "1종(간편315)", "주계약", premium=1000)
    same = line("A", "1종(간편315)", "주계약", premium=1000)            # 같은 조건, 같은 값: 한 번만
    b = line("A", "1종(간편315)", "(무)재해치료특약II 2504", premium=500)
    b2 = line("A", "1종(간편315)", "무배당 재해치료특약Ⅱ 2504", premium=600)   # 같은 조건, 다른 값: 둘 다 뺀다
    bad = line("A", "1종(간편315)", "주계약", age=60, premium=0)
    built = PR.build("epost", [a, same, b, b2, bad], linker)
    assert [r["월납보험료원"] for r in built.rows] == [1000]
    kinds = {x["줄"]: x["분류"] for x in built.excluded}
    assert kinds == {2: PR.R_DUP_SAME, 3: PR.R_DUP_DIFF, 4: PR.R_DUP_DIFF, 5: PR.R_BAD}
    assert [x["줄"] for x in built.links] == [1]


def test_line_problems_checks_columns_and_values():
    good = line("A", "1종", "주계약")
    assert PR.line_problems(good) == []
    assert PR.line_problems({**good, "성별": "M"})
    assert PR.line_problems({**good, "월납보험료원": None})
    assert PR.line_problems({k: v for k, v in good.items() if k != "유형"})


def make_repo(tmp_path: Path, lines: list[dict]) -> Path:
    root = tmp_path / "repo"
    (root / "data" / "crosscheck").mkdir(parents=True)
    (root / PR.NAME_MAP).write_text(json.dumps(NAME_MAP, ensure_ascii=False), encoding="utf-8")
    (root / PR.VALUE_FILES["epost"]).write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in lines), encoding="utf-8")
    return root


def built_package(root: Path) -> dict:
    lk = PR.Linker(PR.load_name_map(root / PR.NAME_MAP, "epost"), [V1, V2, V3], RIDERS)
    lines = PR.read_values(root / PR.VALUE_FILES["epost"])
    return PR.package_of("epost", PR.build("epost", lines, lk), len(lines), root, "2026-12-02T14:18:31+09:00")


LINES = [line("A", "1종(간편315)", "주계약", age=a, sex=s, premium=1000 + a) for a in (40, 50) for s in ("남", "여")] + \
        [line("A", "1종(간편315)", "없는특약"), line("A", "1종(간편315)", "(무)건강특약N", kind="적립액지급형")]


def test_package_round_trip_is_byte_stable(tmp_path):
    root = make_repo(tmp_path, LINES)
    pkg = built_package(root)
    path = PR.default_path(root, "epost")
    PR.write(path, pkg)
    first = path.read_bytes()
    assert PR.read(path, "epost", root) == json.loads(first)
    PR.write(path, built_package(root))
    assert path.read_bytes() == first
    assert pkg["행수"] == {PR.TAB: 4, "제외": 2, "값파일줄": 6}
    assert pkg["특약"] == [tid_of("주계약")] and pkg["대상설정"]["경로"] == PR.NAME_MAP


@pytest.mark.parametrize("tamper", ["value_file", "name_map", "row", "count", "org", "line_number"])
def test_package_read_rejects_changes(tmp_path, tamper):
    root = make_repo(tmp_path, LINES)
    path = PR.default_path(root, "epost")
    pkg = built_package(root)
    if tamper == "value_file":
        with (root / PR.VALUE_FILES["epost"]).open("a", encoding="utf-8") as f:
            f.write(json.dumps(line("A", "1종(간편315)", "주계약", age=70), ensure_ascii=False) + "\n")
    elif tamper == "name_map":
        (root / PR.NAME_MAP).write_text(json.dumps({**NAME_MAP, "설명": "바뀜"}, ensure_ascii=False), encoding="utf-8")
    elif tamper == "row":
        PR.rows_of(pkg)[0]["월납보험료원"] += 10                      # 손으로 고친 값
    elif tamper == "count":
        pkg["행수"][PR.TAB] += 1
    elif tamper == "org":
        pkg["회사"] = "kyobo"
    elif tamper == "line_number":
        pkg["연결"][0]["줄"] = pkg["연결"][1]["줄"]
    PR.write(path, pkg)
    with pytest.raises(P.PackageError):
        PR.read(path, "epost", root)


def test_merge_replaces_only_package_riders():
    other = {"보험료행ID": "Y_P1", "특약ID": "Y_T1", "가입나이": 50, "성별": "M", "보험기간구분": "종신", "납입기간구분": "20년납",
             "기준가입금액만원": 1000, "월납보험료원": 1, "출처구분": "계산기"}
    old = {**other, "보험료행ID": "X_P0", "특약ID": "X_T1"}
    new = {**other, "보험료행ID": "X_P1", "특약ID": "X_T1", "월납보험료원": 2}
    merged, removed = PR.merge([other, old], [new], ["X_T1"])
    assert merged == [new, other] and removed == [old]
    again, _ = PR.merge(merged, [new], ["X_T1"])
    assert again == merged
    with pytest.raises(ValueError):
        PR.merge([other], [{**new, "보험료행ID": "Y_P1"}], ["X_T1"])


@pytest.mark.parametrize("org", PR.ORGS)
def test_committed_packages_match_value_files(org):
    """커밋된 행 패키지가 저장소의 대응표와 값 파일(해시, 줄 번호, 값, 보험료행ID)에 맞는다. 로컬 자료가 없어도 통과한다."""
    path = PR.default_path(ROOT, org)
    pkg = PR.read(path, org, ROOT)
    lines = PR.read_values(ROOT / PR.VALUE_FILES[org])
    assert pkg["행수"]["값파일줄"] == len(lines) == len(pkg["연결"]) + len(pkg["제외"])
    assert path.read_text(encoding="utf-8") == PR.dumps(pkg), "패키지는 premium_rows.dumps 로 쓴 형식이어야 한다"
    assert {r["출처구분"] for r in PR.rows_of(pkg)} == {PR.SOURCE_KIND[org]}


def test_committed_value_files_carry_names_and_numbers_only():
    """값 파일은 정해 둔 열만 있고, 비고는 정해 둔 문구(scripts/dev/make_premium_values.py)만 쓴다."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("make_premium_values", ROOT / "scripts" / "dev" / "make_premium_values.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    for org in PR.ORGS:
        for i, x in enumerate(PR.read_values(ROOT / PR.VALUE_FILES[org]), 1):
            assert PR.line_problems(x) == [], (org, i)
            assert all(p in mod.ALLOWED_NOTES for p in filter(None, x["비고"].split("; "))), (org, i)
            assert any(f.match(x["출처"]) for f in mod.SOURCE_FORMS), (org, i)
