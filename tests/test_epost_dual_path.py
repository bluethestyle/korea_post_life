"""우체국 이중 추출 경로: 대상 설정의 "추출방식": "이중 추출" 표시, 로컬 추출 단위(--pieces), 행 패키지, 제미나이 배치와의 경계.

지어낸 자료(test_load_reader_product.py, test_load_reader_conditions.py의 조각, 값, 대상 설정)를 쓴다. 담보와 상품 이름도
지어낸 것이다. 표시가 없는 종형(제미나이 배치로 적재한 기존 종형)은 관문전용이라도 다시 쓰지 않는다는 것을 시트 쓰기까지 본다.
끝의 두 시험은 커밋된 우체국 패키지(data/backfill_rows/epost_benefits.json)를 주간 마감 자료(data/snapshot)의 사본에 쓴다.
"""
import copy
import hashlib
import json
import sys
from datetime import datetime
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(HERE))

import load_reader_conditions as LC  # noqa: E402
import load_reader_product as L  # noqa: E402
import test_load_reader_conditions as TC  # noqa: E402
import test_load_reader_product as TP  # noqa: E402
from load_table_product import snapshot_store  # noqa: E402
from postlife import ids  # noqa: E402
from postlife.disclosure import epost  # noqa: E402
from postlife.extract import job  # noqa: E402
from postlife.extract import row_package as P  # noqa: E402
from postlife.extract import variants as VV  # noqa: E402
from postlife.snapshot import KST  # noqa: E402

ORG = "testorg"                 # 패키지의 회사 이름이자 값 파일 이름의 앞머리
CODE = TP.ORG                   # 대상 설정의 기관코드
NOW = datetime(2026, 12, 2, 18, 0, tzinfo=KST)
OLD_PRECISE, OLD_GATE, NEW_PRECISE, NEW_GATE = "Z1", "Z2", "Z3", "Z4"
TABS = ["sys_상품종형", "sys_특약", "sys_급부", "sys_가입조건", "sys_결합제약"]


def variant(code, name, gate=False):
    out = {"공시상품코드": code, "종형명": name, "심사유형": "일반심사", "간편고지약칭": "일반"}
    return {**out, "비교역할구분": "관문전용"} if gate else out


def product(parent, variants_, dual):
    out = {"모상품ID": parent, "개정연월": "2504", "비교역할구분": "정밀비교", "갱신유형": "비갱신", "갱신주기년": None,
           "환급유형": "표준형", "납입면제적용": False, "갱신형특약주기년": 20,
           "갱신형특약제외": [{"특약명": TP.BANNED, "근거": "지어낸 근거"}], "종형": variants_}
    return {**out, VV.EXTRACTION_KEY: VV.DUAL} if dual else out


def targets(marks=True):
    """기존 상품(표시 없음: 정밀비교 Z1, 관문전용 Z2)과 새 상품(표시 있음: 정밀비교 Z3, 관문전용 Z4)."""
    return {"기관코드": CODE, "공시목록URL": "https://example.invalid/list", "상품": [
        product("OLD", [variant(OLD_PRECISE, TP.PRECISE), variant(OLD_GATE, "나형 1종", gate=True)], False),
        product("NEW", [variant(NEW_PRECISE, TP.PRECISE), variant(NEW_GATE, "나형 2종", gate=True)], marks)]}


def vid(code, name):
    return ids.variant_id(CODE, code, name)


OLD_ID, OLD_GATE_ID = vid(OLD_PRECISE, TP.PRECISE), vid(OLD_GATE, "나형 1종")
NEW_ID, NEW_GATE_ID = vid(NEW_PRECISE, TP.PRECISE), vid(NEW_GATE, "나형 2종")


def entry(code, kind, digest, stem):
    return {"기관": CODE, "상품코드": code, "상품명": f"무배당 가나 상해보험({code})", "판매시작일": "2025-04-03",
            "판매종료일": None, "문서": kind, "쪽수": 10, "해시": digest, "저장이름": stem}


INDEX = [entry(OLD_PRECISE, "상품요약서", "h_old", "old_summary"), entry(OLD_GATE, "상품요약서", "h_old", "old_summary"),
         entry(NEW_PRECISE, "상품요약서", "h_new", "new_summary"), entry(NEW_GATE, "상품요약서", "h_new", "new_summary")]


def pieces_folder(tmp_path, codes_stems, source=None):
    """<코드>_pieces.json과 <코드>_pagetext.json. 조각은 test_load_reader_product.py의 조각이고 출처만 바꾼다."""
    folder = tmp_path / "pieces"
    folder.mkdir(parents=True, exist_ok=True)
    for code, stem in codes_stems.items():
        data = {**copy.deepcopy(TP.PIECES), "출처": source or {"문서": stem}}
        (folder / f"{code}_pieces.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        (folder / f"{code}_pagetext.json").write_text(json.dumps({"10": "지어낸 쪽 글자"}, ensure_ascii=False),
                                                     encoding="utf-8")
    return folder


def values_file(folder, code):
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{ORG}_{code}_benefits_2reader.jsonl"
    path.write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in TP.VALUES), encoding="utf-8")
    return path


@pytest.fixture
def bench(tmp_path, monkeypatch):
    """임시 저장소(data/targets, data/crosscheck), 문서 폴더(PDF 없음), 추출 단위 폴더."""
    def no_pdf(pdf, layout):
        raise AssertionError(f"--pieces를 주면 PDF에서 표를 읽지 않는다: {pdf}")
    monkeypatch.setattr(L, "read_pieces", no_pdf)
    repo = tmp_path / "repo"
    target_file = repo / "data" / "targets" / f"{ORG}.json"
    target_file.parent.mkdir(parents=True)
    target_file.write_text(json.dumps(targets(), ensure_ascii=False), encoding="utf-8")
    docs = tmp_path / "out"
    docs.mkdir()
    (docs / "index.json").write_text(json.dumps(INDEX, ensure_ascii=False), encoding="utf-8")
    crosscheck = repo / "data" / "crosscheck"
    values = {OLD_PRECISE: values_file(crosscheck, OLD_PRECISE), NEW_PRECISE: values_file(crosscheck, NEW_PRECISE)}
    pieces = pieces_folder(tmp_path, {OLD_PRECISE: "old_summary", NEW_PRECISE: "new_summary"})
    return repo, target_file, docs, values, pieces


def old_sheet(docs, values, pieces):
    """제미나이 배치로 적재한 상태를 본뜬 시트: 표시가 없는 상품의 종형, 특약, 급부. 다시 쓰면 드러나게 값을 바꿔 둔다
    (종형 행의 공시상품명, 문서로는 나오지 않는 급부 한 행)."""
    unmarked = {**targets(), "상품": targets()["상품"][:1]}
    built = L.build(unmarked, INDEX, docs, {OLD_PRECISE: values[OLD_PRECISE]}, pieces_dir=pieces)
    assert built.done == {OLD_ID} and built.gate_done == {OLD_GATE_ID}
    rows = {t: copy.deepcopy(built.rows[t]) for t in job.BENEFIT_TABS}
    for r in rows["sys_상품종형"]:
        r["공시상품명"] = "옛 상품명(배치가 쓴 값)"
    extra = {**rows["sys_급부"][0], "급부ID": rows["sys_급부"][0]["급부ID"] + "x", "원시급부명": "배치만 쓴 급부"}
    rows["sys_급부"].append(extra)
    return rows


def ordered(rows):
    """시트 쓰기는 탭을 기본키 차례로 다시 쓴다(sheets_io.merge_replace). 행의 차례가 아니라 행의 값을 비교한다."""
    return sorted(json.dumps(r, ensure_ascii=False, sort_keys=True, default=str) for r in rows)


# ---------------------------------------------------------------- 대상 설정의 표시


def test_the_mark_splits_targets_and_leaves_variant_rows_alone():
    marked, plain = targets(), targets(marks=False)
    assert [p["모상품ID"] for p in VV.for_dual(marked)["상품"]] == ["NEW"]
    assert [p["모상품ID"] for p in VV.for_batch(marked)["상품"]] == ["OLD"]
    # 표시가 하나도 없는 대상 설정(초기 적재 회사)은 두 길 모두 그대로다
    assert VV.for_dual(plain) is plain and VV.for_batch(plain) is plain
    # 표시는 종형 행의 값과 종형ID, 종형계보키를 바꾸지 않는다
    with_mark, _ = VV.build(marked, INDEX)
    without, _ = VV.build(plain, INDEX)
    assert [v.row for v in with_mark] == [v.row for v in without]
    bad = targets()
    bad["상품"][1][VV.EXTRACTION_KEY] = "이중추출"
    with pytest.raises(ValueError, match="추출방식"):
        VV.for_dual(bad)


def test_the_real_epost_targets_mark_only_the_new_variants_and_keep_their_rows():
    data = json.loads((ROOT / "data/targets/epost.json").read_text(encoding="utf-8"))
    dual = VV.for_dual(data)
    assert sorted(VV.codes_of(dual)) == sorted(["P510059", "P500095", "P500101", "P500105", "P410061", "P610182",
                                                "P510060", "P510062",
                                                "P610200", "P610201", "P600157", "P600158",      # New건강클리닉보험 2509
                                                "P400070", "P400071", "P500107", "P600126", "P600137", "P600142",
                                                "P600150", "P710039",      # 온라인 상품 7개 2504(2026-12-23 등록)
                                                # 암케어보험 2603, 암뇌심주요치료비보험(20년갱신형) 2511, 뇌심케어보험 2506(2026-12-23 등록)
                                                "P600167", "P600168", "P600169", "P600170", "P600172", "P500113", "P500114",
                                                "P600115", "P600116",
                                                # 든든한건강종신보험 2506, 당뇨안심보험 2504, 내가만든희망보험 2504(2026-12-24 등록)
                                                "P400063", "P400064", "P400072", "P510063", "P610185", "P610186", "P610187",
                                                "P610188", "P610189", "P610190",
                                                # 간병비보험 2504, 치매요양간병보험 2509, 실속정기보험 2504, New든든한자녀지킴이보험 2609,
                                                # 대한민국엄마보험 2504, 치아보험(갱신형) 2504(2026-12-24 등록)
                                                "P400079", "P400080", "P600122", "P600123", "P600124", "P600125", "P400067",
                                                "P400068", "P410062", "P410063", "P700015", "P710042", "P600148", "P610184"])
    assert len(VV.variant_ids(VV.for_batch(data))) == 20
    plain = {**data, "상품": [{k: v for k, v in p.items() if k != VV.EXTRACTION_KEY} for p in data["상품"]]}
    index = [{"기관": "EPOST", "상품코드": c, "상품명": f"무배당 가나보험 {c}", "문서": "상품요약서", "해시": f"h{c}",
              "저장이름": f"s{c}", "판매시작일": "2025-04-03", "판매종료일": None} for c in VV.codes_of(data)]
    assert [v.row for v in VV.build(data, index)[0]] == [v.row for v in VV.build(plain, index)[0]]


def test_the_gemini_batch_does_not_see_marked_products(monkeypatch):
    seen = []
    real = VV.build

    def spy(t, index):
        seen.append(sorted(VV.codes_of(t)))
        return real(t, index)
    monkeypatch.setattr(VV, "build", spy)
    report = job.run(None, TP.store_with(), targets(), INDEX, lambda stem: None, NOW, dry_run=True,
                     read_thresholds=False, parts=("급부",))
    assert seen == [[OLD_PRECISE, OLD_GATE]]
    # 표시가 있는 상품은 주의에도 나오지 않는다(요약서 글자 파일이 없다는 주의는 기존 상품에만)
    assert report.notes and all(NEW_PRECISE not in n and NEW_GATE not in n for n in report.notes)


# ---------------------------------------------------------------- 추출 단위 폴더와 행 만들기


def test_local_pieces_make_rows_only_for_marked_variants(bench):
    repo, target_file, docs, values, pieces = bench
    built = L.build(targets(), INDEX, docs, values, pieces_dir=pieces)
    assert built.done == {NEW_ID} and built.gate_done == {NEW_GATE_ID}
    assert {r["종형ID"] for r in built.rows["sys_상품종형"]} == {NEW_ID, NEW_GATE_ID}
    assert {r["종형ID"] for r in built.rows["sys_특약"]} == {NEW_ID}
    assert built.rows["sys_급부"] and not built.clashes
    # 표시를 지우면 두 모델 경로가 기존 관문전용 종형까지 다시 쓰게 된다(표시가 지키는 것)
    everything = L.build(targets(marks=False), INDEX, docs, values, pieces_dir=pieces)
    assert OLD_GATE_ID in everything.gate_done and OLD_ID in everything.done


def test_pieces_from_another_summary_are_refused(bench, tmp_path):
    repo, target_file, docs, values, _ = bench
    other = pieces_folder(tmp_path / "x", {NEW_PRECISE: "다른 요약서"})
    built = L.build(targets(), INDEX, docs, values, pieces_dir=other)
    assert built.done == set() and any("출처 문서" in n for n in built.notes)
    # 출처에 해시가 있으면 저장이름이 달라도 해시로 맞춘다(받는 길마다 저장이름이 다르다)
    hashed = pieces_folder(tmp_path / "x", {NEW_PRECISE: "다른 요약서"}, source={"문서": "다른 이름", "해시": "h_new"})
    assert L.build(targets(), INDEX, docs, values, pieces_dir=hashed).done == {NEW_ID}
    (hashed / f"{NEW_PRECISE}_pagetext.json").unlink()
    built = L.build(targets(), INDEX, docs, values, pieces_dir=hashed)
    assert built.done == set() and any("쪽 글자 파일" in n for n in built.notes)


@pytest.mark.parametrize("argv, message", [
    (["--docs", "out", "--org", "epost"], "--pieces"),
    (["--rows-in", "p.json", "--org", "epost", "--pieces", "x"], "--rows-in"),
])
def test_epost_needs_a_pieces_folder(argv, message, capsys):
    with pytest.raises(SystemExit):
        L.parse(argv)
    assert message in capsys.readouterr().err
    with pytest.raises(SystemExit):
        LC.parse(argv)


# ---------------------------------------------------------------- 행 패키지와 시트 쓰기


def make_package(repo, target_file, docs, values, pieces):
    index = L.scoped_index(targets(), INDEX)
    built = L.build(targets(), index, docs, values, pieces_dir=pieces)
    package = L.package_of(built, ORG, target_file, [p for c, p in values.items() if c in VV.codes_of(VV.for_dual(targets()))],
                           index, repo)
    path = P.default_path(repo, ORG, P.BENEFITS)
    P.write(path, package)
    return path, package


@pytest.mark.parametrize("dry_run", [True, False])
def test_package_rows_never_touch_unmarked_variants_even_gate_only_ones(bench, dry_run):
    repo, target_file, docs, values, pieces = bench
    path, package = make_package(repo, target_file, docs, values, pieces)
    assert package["정밀비교종형"] == [NEW_ID] and package["관문전용종형"] == [NEW_GATE_ID]
    assert {d["상품코드"] for d in package["문서"]} == {NEW_PRECISE, NEW_GATE}      # 문서 목록도 표시가 있는 상품만
    assert [v["경로"] for v in package["값파일"]] == [f"data/crosscheck/{ORG}_{NEW_PRECISE}_benefits_2reader.jsonl"]

    store = TP.store_with(old_sheet(docs, values, pieces))
    before = store.read(TABS)
    report = L.finish(store, L.read_package(path, ORG, target_file, repo), NOW, dry_run=dry_run)
    after = store.read(TABS)
    assert report.written is (not dry_run) and not report.errors and not report.clashes
    assert report.dropped == {"sys_특약": 0, "sys_급부": 0}
    old = {OLD_ID, OLD_GATE_ID}
    owners = {r["특약ID"]: r["종형ID"] for r in before["sys_특약"]}
    for tab in TABS:
        kept = [r for r in after[tab] if (r.get("종형ID") or owners.get(r.get("특약ID"))) in old]
        assert ordered(kept) == ordered([r for r in before[tab] if (r.get("종형ID") or owners.get(r.get("특약ID"))) in old]), tab
    assert any(r["원시급부명"] == "배치만 쓴 급부" for r in after["sys_급부"])
    if not dry_run:
        assert {r["종형ID"] for r in after["sys_상품종형"]} == old | {NEW_ID, NEW_GATE_ID}
        assert len(after["sys_급부"]) == len(before["sys_급부"]) + len(package["행"]["sys_급부"])


def test_a_package_with_rows_of_an_unmarked_variant_is_refused(bench):
    repo, target_file, docs, values, pieces = bench
    path, package = make_package(repo, target_file, docs, values, pieces)
    sneaked = old_sheet(docs, values, pieces)["sys_상품종형"]
    data = json.loads(path.read_text(encoding="utf-8"))
    data["행"]["sys_상품종형"] += sneaked
    data["관문전용종형"].append(OLD_GATE_ID)
    data["행수"]["sys_상품종형"] += len(sneaked)
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    with pytest.raises(P.PackageError, match="이중 추출 대상이 아닌 종형"):
        L.read_package(path, ORG, target_file, repo)


def test_condition_prepare_with_pieces_sees_only_marked_variants(tmp_path, monkeypatch):
    """가입조건 적재도 표시가 있는 상품만 다루고, 정밀비교 종형의 주계약 후보를 추출 단위 폴더에서 만든다."""
    monkeypatch.setattr(L, "read_pieces", lambda pdf, layout: pytest.fail("PDF를 읽지 않는다"))
    monkeypatch.setattr(LC, "read_pages", lambda docs, stem, wanted: {n: TC.PAGES[n] for n in wanted if n in TC.PAGES})
    data = TC.targets()
    data["상품"][0][VV.EXTRACTION_KEY] = VV.DUAL
    old = {**copy.deepcopy(data["상품"][0]), "모상품ID": "OLD", "종형": [variant("Z9", "나형 9종", gate=True)]}
    del old[VV.EXTRACTION_KEY]
    data["상품"].insert(0, old)
    index = TC.INDEX + [TC.entry("Z9", "상품요약서", "h9"), TC.entry("Z9", "사업방법서", "m9")]
    folder = tmp_path / "pieces"
    folder.mkdir()
    (folder / "Z1_pieces.json").write_text(json.dumps(TC.PIECES, ensure_ascii=False), encoding="utf-8")
    (folder / "Z1_pagetext.json").write_text("{}", encoding="utf-8")
    values = TC.values_file(tmp_path, TC.both())
    prepared = LC.prepare(data, index, tmp_path, values, pieces_dir=folder)
    assert [r.종형ID for r in prepared.ready] == [TC.VID, TC.GATE_VID]
    store = TC.store_with()
    report = LC.finish(store, prepared, TC.NOW)
    assert report.written and [r["특약ID"] for r in report.new_mains] == [TC.MAIN_ID, TC.GATE_MAIN_ID]
    assert ids.variant_id(TC.ORG, "Z9", "나형 9종") not in {r["종형ID"] for r in TC.read(store)["sys_상품종형"]}


# ---------------------------------------------------------------- 공시 문서 받기(--dual)


def load_fetch():
    import importlib.util
    spec = importlib.util.spec_from_file_location("fetch_disclosure_dual", ROOT / "scripts/fetch_disclosure.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


SELLING = [epost.Product("P510059", "무배당 에버리치상해보험 2504", "2025-04-03", None),
           epost.Product("P200074", "무배당 어깨동무연금보험 2504", "2025-04-03", None),     # 이름만 비슷한 상품
           epost.Product("P410061", "무배당 어깨동무보험 2504 1종(생활보장형)", "2025-04-03", None),
           epost.Product("P400069", "무배당 우체국통합건강보험 2504", "2025-04-03", None)]


def fake_epost(monkeypatch, fd):
    asked, pauses = [], []

    def list_documents(s, code, on):
        asked.append(code)
        return [epost.Document(code, "상품요약서", f"yoyak_{code}.pdf", f"/dat_docs/04/yoyak_{code}.pdf", "2025-04-01")]
    monkeypatch.setattr(epost, "list_products", lambda s, selling=True: SELLING if selling else [])
    monkeypatch.setattr(epost, "list_documents", list_documents)
    monkeypatch.setattr(epost, "download", lambda s, doc: b"%PDF-1.7\n" + doc.path.encode())
    monkeypatch.setattr(fd, "pdf_pages", lambda data: ["첫 쪽"])
    monkeypatch.setattr(fd, "session", lambda: object())
    monkeypatch.setattr(fd, "pause", pauses.append)
    return asked, pauses


def test_dual_fetch_picks_marked_codes_by_code_and_waits_between_requests(monkeypatch, tmp_path):
    fd = load_fetch()
    asked, pauses = fake_epost(monkeypatch, fd)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(sys, "argv", ["fetch_disclosure.py", "--org", "epost", "--dual", "--out", "out",
                                      "--targets", str(ROOT / "data/targets/epost.json")])
    assert fd.main() == 1            # 판매 목록에 없는 표시 상품(여섯 코드)이 있어 실패로 끝난다
    assert asked == ["P410061", "P510059"]                  # 어깨동무연금보험과 표시 없는 상품은 받지 않는다
    assert len(pauses) == 4 and min(pauses) >= 1            # 서류 목록 둘, 내려받기 둘
    index = json.loads((tmp_path / "out/index.json").read_text(encoding="utf-8"))
    data = b"%PDF-1.7\n/dat_docs/04/yoyak_P510059.pdf"
    assert index[1] == {"기관": "EPOST", "상품코드": "P510059", "상품명": "무배당 에버리치상해보험 2504",
                        "판매시작일": "2025-04-03", "판매종료일": None, "문서": "상품요약서", "파일": "yoyak_P510059.pdf",
                        "등록일": "2025-04-01", "쪽수": 1, "해시": hashlib.sha256(data).hexdigest()[:16],
                        "저장이름": "yoyak_P510059", "sha256": hashlib.sha256(data).hexdigest()}


def test_plain_epost_fetch_still_skips_the_new_products(monkeypatch, tmp_path):
    fd = load_fetch()
    asked, _ = fake_epost(monkeypatch, fd)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(sys, "argv", ["fetch_disclosure.py", "--org", "epost", "--out", "out"])
    assert fd.main() == 0
    assert asked == ["P400069"]


# ---------------------------------------------------------------- 커밋된 우체국 패키지


EPOST_PACKAGE = ROOT / "data/backfill_rows/epost_benefits.json"
EPOST_TARGETS = ROOT / "data/targets/epost.json"


@pytest.mark.parametrize("dry_run", [True, False])
def test_committed_epost_package_keeps_every_existing_epost_row(dry_run):
    """주간 마감 자료의 사본(메모리)에 커밋된 우체국 패키지를 쓴다. 제미나이 배치로 적재한 종형의 종형, 특약, 급부 행은
    ID와 값이 그대로이고, 시트에서 빠지는 행이 없다. 다른 회사의 행도 그대로다."""
    targets_ = json.loads(EPOST_TARGETS.read_text(encoding="utf-8"))
    old = VV.variant_ids(VV.for_batch(targets_))
    store = snapshot_store(ROOT / "data/snapshot")
    before = store.read(TABS)
    report = L.finish(store, L.read_package(EPOST_PACKAGE, "epost", EPOST_TARGETS), NOW, dry_run=dry_run)
    after = store.read(TABS)
    assert not report.errors and not report.clashes and report.written is (not dry_run)
    assert report.dropped == {"sys_특약": 0, "sys_급부": 0}
    assert not (report.done | report.gate_done) & old
    new = report.done | report.gate_done
    owners = {r["특약ID"]: r["종형ID"] for r in before["sys_특약"] + after["sys_특약"]}

    def mine(rows):
        return [r for r in rows if (r.get("종형ID") or owners.get(r.get("특약ID"))) not in new]
    for tab in TABS:
        assert ordered(mine(after[tab])) == ordered(mine(before[tab])), tab
    assert sum(1 for r in before["sys_상품종형"] if r["종형ID"] in old) == len(old) == 20
