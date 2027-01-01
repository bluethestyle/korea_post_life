"""발표 영상의 사실 자료(presentation_animation/facts.json)와 그것을 만드는 스크립트(scripts/export_presentation_facts.py).

- 커밋된 facts.json 은 같은 사본, 같은 화면 자료, 같은 문서로 다시 만든 것과 바이트까지 같아야 한다. 주간 사본이 들어와 사본이
  더 새것이면(화면 자료나 facts.json 을 아직 다시 만들지 않았으면) 그 비교만 건너뛰고 다시 만들라고 알린다.
- 문서에서 옮긴 항목은 문서 경로가 있고, 그 절에 근거 문구가 글자 그대로 있어야 한다.
"""
from __future__ import annotations

import importlib.util
import json
import re
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
SNAPSHOT = ROOT / "data" / "snapshot"
FACTS = ROOT / "presentation_animation" / "facts.json"
SALES = ROOT / "proto_src" / "console4" / "sales.json"

spec = importlib.util.spec_from_file_location("export_presentation_facts", ROOT / "scripts" / "export_presentation_facts.py")
epf = importlib.util.module_from_spec(spec)
spec.loader.exec_module(epf)

REGEN = "python scripts/export_app_data.py 다음 python scripts/export_presentation_facts.py 로 다시 만든다"


def _committed() -> dict:
    return json.loads(FACTS.read_text(encoding="utf-8"))


def _snapshot_at() -> str:
    return json.loads((SNAPSHOT / "meta.json").read_text(encoding="utf-8"))["snapshot_at"]


# 요청서 수는 docs/gemini_requests 에 요청서를 하나 더할 때마다 바뀐다. 사본과 화면 자료가 그대로인데 요청서를 더했다고
# 사실 자료 전체를 다시 생성하게 하지 않도록, 커밋된 사실 자료와 다시 만든 것의 비교에서는 이 두 항목을 뺀다
# (값은 사실 자료를 다시 생성할 때 함께 갱신된다. 2026-12-07 까지는 사실 자료를 고정해 이 비교를 건너뛰었다).
VOLATILE_KEYS = ("request_doc_count", "request_docs_by_recipient")


def _stable(text: str) -> dict:
    data = json.loads(text)
    for key in VOLATILE_KEYS:
        assert key in data["facts"], key
        del data["facts"][key]
    return data


def _check_pending_case(facts: dict) -> None:
    """검수 대기 첫 비교 건(example_pending_case)이 암 수술비 예와 맞는다. 검수 대기로 뺀 비교 건이 없는 자료에서는 열쇠를 그대로 두고
    값은 모두 null, scope_note 만 "해당하는 비교 건이 없음"이며 설명 글이 없다는 것을 밝힌다."""
    case = facts["example_pending_case"]["value"]
    cancer = facts["example_cancer_surgery"]["value"]
    assert tuple(case) == epf.PENDING_CASE_KEYS
    if case["scope_note"] == epf.PENDING_CASE_NONE:
        assert {k for k, v in case.items() if v is not None} == {"scope_note"}
        assert "검수 대기로 뺀 비교 건이 없어" in facts["example_pending_case"]["label"]
        assert not any(p["excluded"] for p in cancer["pairs"].values())
        return
    assert all(case[k] is not None for k in case if k != "doc_page")
    if case["is_cancer_surgery"]:
        assert cancer["pairs"][case["org"]]["excluded"] is True and case["scope_note"] == ""
        assert case["doc_page"] == cancer["orgs"][case["org"]]["doc_page"]
    else:
        assert case["scope_note"] == "다른 담보의 예"
        assert not any(p["excluded"] for p in cancer["pairs"].values())


@pytest.mark.skipif(not (SNAPSHOT / "meta.json").exists(), reason="실제 사본(data/snapshot)이 없다")
def test_committed_facts_match_regenerated():
    if epf.HELD:
        pytest.skip(f"사실 자료 고정 중: {epf.HELD}")
    t = _snapshot_at()
    screen_t = json.loads(SALES.read_text(encoding="utf-8")).get("자료시각")
    committed_t = _committed().get("snapshot_at")
    if screen_t != t or committed_t != t:
        pytest.skip(f"사본({t})과 화면 자료({screen_t}), 사실 자료({committed_t})의 시각이 다르다. {REGEN}")
    assert _stable(FACTS.read_text(encoding="utf-8")) == _stable(epf.render(epf.build(ROOT))), f"facts.json 이 사본과 다르다. {REGEN}"


def test_held_facts_are_neither_compared_nor_overwritten(monkeypatch, capsys):
    """고정 중이면 기본 경로의 사실 자료는 --check 가 비교하지 않고 0 으로 끝나고, --force 없이는 다시 쓰지 않는다."""
    monkeypatch.setattr(epf, "HELD", "테스트용 고정")
    before = FACTS.read_bytes()
    monkeypatch.setattr("sys.argv", ["export_presentation_facts.py", "--check"])
    assert epf.main() == 0
    assert "비교하지 않음" in capsys.readouterr().out
    monkeypatch.setattr("sys.argv", ["export_presentation_facts.py"])
    assert epf.main() == 1
    assert "쓰지 않음" in capsys.readouterr().err
    assert FACTS.read_bytes() == before


@pytest.mark.skipif(not (SNAPSHOT / "meta.json").exists(), reason="실제 사본(data/snapshot)이 없다")
def test_held_facts_can_still_be_written_elsewhere(tmp_path, monkeypatch):
    """고정 중이어도 --out 으로 다른 경로를 주면 지금 화면 자료로 만든 사실 자료를 쓴다(달라진 값을 미리 볼 때 쓴다)."""
    if json.loads(SALES.read_text(encoding="utf-8")).get("자료시각") != _snapshot_at():
        pytest.skip(f"화면 자료가 사본과 다른 시각이다. {REGEN}")
    monkeypatch.setattr(epf, "HELD", "테스트용 고정")
    out = tmp_path / "facts.json"
    monkeypatch.setattr("sys.argv", ["export_presentation_facts.py", "--out", str(out)])
    assert epf.main() == 0
    facts = json.loads(out.read_text(encoding="utf-8"))["facts"]
    assert facts
    # 검수 대기 예는 지금 화면 자료의 처음 여는 기준 종형에 검수 대기로 뺀 비교 건이 있는지와 맞는다
    cover = json.loads((ROOT / epf.COVER).read_text(encoding="utf-8"))
    rows = cover["b"][facts["default_base_variant"]["value"]["id"]]["rows"]
    excluded = {(r[0], vid) for r in rows for vid, p in r[2].items() if p.get("x")}
    case = facts["example_pending_case"]["value"]
    _check_pending_case(facts)
    assert (case["standard_coverage_id"] is not None) == bool(excluded)
    assert not excluded or case["standard_coverage_id"] in {sid for sid, _ in excluded}


@pytest.mark.skipif(not (SNAPSHOT / "meta.json").exists(), reason="실제 사본(data/snapshot)이 없다")
def test_same_inputs_give_same_bytes():
    if json.loads(SALES.read_text(encoding="utf-8")).get("자료시각") != _snapshot_at():
        pytest.skip(f"화면 자료가 사본과 다른 시각이다. {REGEN}")
    assert epf.render(epf.build(ROOT)) == epf.render(epf.build(ROOT))


def _example_inputs(variants: list[tuple[str, str, str, str, str | None, int]]):
    """개정 전후 예시(revision_example)에 넣는 가상 자료. variants 는 (종형ID, 모상품ID, 개정판ID, 적용시작일, 판매종료일, 지급액)."""
    tables = {"sys_상품종형": [], "sys_급부": []}
    riders = {}
    for variant_id, product, revision, start, end, pay in variants:
        tables["sys_상품종형"].append({"종형ID": variant_id, "기관코드": "EPOST", "모상품ID": product, "개정판ID": revision,
                                   "공시상품명": f"가상 상품 {variant_id}", "적용시작일": start, "판매종료일": end})
        rider_id = f"R_{variant_id}"
        riders[rider_id] = {"특약ID": rider_id, "종형ID": variant_id, "특약계보키": epf.EXAMPLE_LINEAGE,
                            "원시특약명": f"가상 특약 {revision}"}
        tables["sys_급부"].append({"특약ID": rider_id, "급부역할": "주급부", "원시급부명": "가상 급부", "기준가입금액만원": 1000,
                                 "기준지급금액만원": pay, "면책기간일수": 90, "감액개월1": 12, "감액지급률1": 0.5,
                                 "감액개월2": None, "감액지급률2": None, "근거문서종류": "요약서", "근거문서쪽수": 1})
    return tables, SimpleNamespace(rider=riders)


def test_revision_example_takes_only_the_example_product():
    """같은 특약계보의 주급부가 다른 모상품에 있어도 예시는 정해 둔 모상품의 두 개정판만 묶는다(2026-12-27. 하나로OK보험에
    표적항암 암 행을 추가한 뒤 개정판이 셋으로 집계되어 사실 자료 생성이 멈췄다)."""
    own = [("V1", epf.EXAMPLE_PRODUCT, f"{epf.EXAMPLE_PRODUCT}_2504", "2025-04-03", "2026-06-16", 1000),
           ("V2", epf.EXAMPLE_PRODUCT, f"{epf.EXAMPLE_PRODUCT}_2606", "2026-06-17", None, 2000)]
    other = [("V3", "EPOST_OTHER", "EPOST_OTHER_2609", "2026-09-01", None, 2000)]
    got = epf.revision_example(*_example_inputs(own + other))
    assert [r["revision_id"] for r in got["revisions"]] == [f"{epf.EXAMPLE_PRODUCT}_2504", f"{epf.EXAMPLE_PRODUCT}_2606"]
    assert [r["pay_manwon"] for r in got["revisions"]] == [1000, 2000]
    assert got == epf.revision_example(*_example_inputs(own)), "다른 모상품의 행이 예시 값을 바꾼다"


def test_revision_example_stops_unless_two_revisions_of_the_example_product():
    """정해 둔 모상품의 개정판이 둘이 아니면 멈춘다(다른 모상품의 개정판으로 둘을 채우지 않는다)."""
    one = [("V1", epf.EXAMPLE_PRODUCT, f"{epf.EXAMPLE_PRODUCT}_2504", "2025-04-03", None, 1000),
           ("V3", "EPOST_OTHER", "EPOST_OTHER_2609", "2026-09-01", None, 2000)]
    with pytest.raises(epf.FactsError, match="개정판이 둘이 아니다"):
        epf.revision_example(*_example_inputs(one))


def test_document_sources_exist_and_quotes_are_in_their_section():
    docs = [(k, f["source"]) for k, f in _committed()["facts"].items() if f["source"]["kind"] == "document"]
    assert docs, "문서에서 옮긴 항목이 없다"
    for key, src in docs:
        path = ROOT / src["path"]
        assert path.exists(), f"{key}: 문서 {src['path']} 가 없다"
        assert src["quotes"], f"{key}: 근거 문구가 없다"
        assert epf.missing_quotes(ROOT, src["path"], src["section"], tuple(src["quotes"])) == [], \
            f"{key}: {src['path']} '{src['section']}' 절에 근거 문구가 없다"


def test_every_fact_has_value_label_as_of_and_source():
    data = _committed()
    assert data["format"] == epf.FORMAT
    for key, f in data["facts"].items():
        assert re.fullmatch(r"[a-z][a-z0-9_]*", key), key
        assert {"value", "label", "as_of", "source"} <= set(f), key
        assert f["label"] and re.fullmatch(r"\d{4}-\d{2}-\d{2}", f["as_of"]), key
        kind = f["source"]["kind"]
        assert kind in {"snapshot", "config", "schema", "seed", "code", "screen_data", "document", "manual", "repo", "derived"}, key
        if kind in {"snapshot", "config", "schema", "seed", "code", "screen_data", "repo"}:
            assert (ROOT / f["source"]["file"]).exists(), f"{key}: {f['source']['file']} 가 없다"
        if kind == "manual":
            assert f.get("note"), f"{key}: 손으로 적은 값은 다시 세는 방법을 note 에 적는다"
        if kind == "derived":
            assert f["source"]["from"] and set(f["source"]["from"]) <= set(data["facts"]), f"{key}: 계산의 바탕 열쇠가 없다"


def test_deck_example_facts_agree_with_the_count_keys():
    """발표 덱이 쓰는 예(암 수술비, 6개월 전 입원, 관계 그래프)가 같은 자료의 다른 열쇠와 어긋나지 않는다."""
    facts = {k: f["value"] for k, f in _committed()["facts"].items()}
    nodes = facts["graph_nodes_by_kind"]
    assert nodes["급부"] == facts["benefit_count_site"]
    # 2026-12-02 사전 확장 뒤 화면과 관계 그래프는 화면 범위(config.SCREEN_GROUPS, SCREEN_TYPES)의 담보만 보인다
    assert 0 < nodes["표준담보"] <= facts["standard_coverage_in_use"]
    assert 0 < facts["graph_edges_by_kind"]["담보 관계"] <= facts["coverage_relation_count"]
    assert 0 < facts["graph_edges_by_kind"]["매핑"] <= facts["mapping_status_site"]["자동확정"]
    rel = facts["coverage_relation_examples"]
    assert {k: sum(len(g["narrow"]) for g in v) for k, v in rel.items()} == facts["coverage_relations_by_kind"]
    cancer = facts["example_cancer_surgery"]
    assert list(cancer["orgs"]) == facts["site_orgs"]
    assert cancer["missing_treatment_both_peers"]["count"] == len(cancer["missing_treatment_both_peers"]["names"])
    assert facts["example_cancer_surgery_names"] == {o: v["benefit"] for o, v in cancer["orgs"].items()}
    gate = facts["example_gate_6months"]
    assert gate["age"] == facts["reference_condition"]["age"]
    assert set(gate["cell"]["orgs"]) == set(facts["site_orgs"])
    routes = facts["mapping_auto_confirm_by_route"]
    for scope in routes.values():
        assert scope["decision_model"] + scope["cross_check"] == scope["total"]
    assert routes["site"]["total"] == facts["mapping_status_site"]["자동확정"]
    assert sum(facts["sales_insight_by_category_display"].values()) == facts["sales_insight_count"]
    assert set(facts["sales_insight_category_names"]) == set(facts["sales_insight_categories"])
    assert sum(facts["commits_by_date"].values()) == facts["commit_count"]
    assert sum(facts["commits_by_author"].values()) == facts["commit_count"]
    assert facts["project_days"]["days"] == len(facts["commits_by_date"])


def test_gate_card_org_text_marks_limited_only_cells():
    # 덱 8장 시연 카드는 상태 이름과 회사별 글을 나란히 쓴다. 전용 상품으로만 가입 가능한 칸은 우체국 글이 전용 표시다
    sales = {"기준종형": [{"종형ID": "EPOST_C", "전용표시": "암, 2대질병 전용 상품"}, {"종형ID": "EPOST_W", "전용표시": None}]}
    cell = {"회사": {"EPOST": "열림", "HANWHALIFE": "열림", "SAMSUNGFIRE": "심사로 확인"}}
    plain = epf.gate_org_texts(sales, cell)
    assert plain == {"EPOST": "가입 가능", "HANWHALIFE": "가입 가능", "SAMSUNGFIRE": "일반심사 대상"}
    limited = epf.gate_org_texts(sales, {**cell, "우리전용만": ["EPOST_C"]})
    assert limited == {**plain, "EPOST": "암, 2대질병 전용 상품만"}
    with pytest.raises(epf.FactsError, match="전용표시"):
        epf.gate_org_texts(sales, {**cell, "우리전용만": ["EPOST_W"]})
    # 지금 사실 자료: 카드의 우체국 행이 같은 말을 두 번 쓰지 않는다(상태 이름은 가입 가능, 가입 제한)
    gate = json.loads(FACTS.read_text(encoding="utf-8"))["facts"]["example_gate_6months"]["value"]["cell"]
    name = "가입 가능" if gate["states"]["EPOST"] == "open" else "가입 제한"
    assert gate["orgs"]["EPOST"] != name


def test_no_local_paths_or_secrets():
    text = FACTS.read_text(encoding="utf-8")
    for bad in ("/home/", "/data/projects", "/tmp/", ":\\\\", "local/", "SPREADSHEET", "GEMINI_API_KEY", "SERVICE_ACCOUNT"):
        assert bad not in text, bad


def test_missing_quote_stops_the_build(tmp_path, monkeypatch):
    doc = tmp_path / "docs" / "x.md"
    doc.parent.mkdir()
    doc.write_text("# 제목\n\n## 1. 가\n\n값은 3입니다.\n\n## 2. 나\n\n값은 4입니다.\n", encoding="utf-8")
    ok = ("k", 3, "값", "2026-11-23", "docs/x.md", "1. 가", ("값은 3입니다.",), None)
    monkeypatch.setattr(epf, "DOC_FACTS", [ok])
    assert epf.doc_facts(tmp_path)["k"]["value"] == 3
    # 다른 절에만 있는 문구는 근거가 되지 않는다
    monkeypatch.setattr(epf, "DOC_FACTS", [("k", 4, "값", "2026-11-23", "docs/x.md", "1. 가", ("값은 4입니다.",), None)])
    with pytest.raises(epf.FactsError, match="근거 문구가 없다"):
        epf.doc_facts(tmp_path)
    monkeypatch.setattr(epf, "DOC_FACTS", [("k", 3, "값", "2026-11-23", "docs/x.md", "3. 다", ("값은 3입니다.",), None)])
    with pytest.raises(epf.FactsError, match="절 제목"):
        epf.doc_facts(tmp_path)


def test_segment_map_grid_counts_match_the_count_keys():
    """칸마다의 값(segment_map_grid)을 센 수가 브리핑에서 옮긴 칸 수 열쇠와 같아야 한다(영상의 지도 그림과 푸터가 어긋나지 않게)."""
    from postlife.site.sales import GENERAL_NOTE, LABELS

    facts = _committed()["facts"]
    grid = facts["segment_map_grid"]["value"]
    assert [r["row"] for r in grid] == facts["segment_map_rows"]["value"]
    for r in grid:
        assert [c["column"] for c in r["cells"]] == facts["segment_map_columns"]["value"], r["row"]
    cells = [c for r in grid for c in r["cells"]]
    labels = facts["segment_map_labels"]["value"]
    assert set(labels) == set(LABELS.values())
    assert {c["label"] for c in cells} <= set(labels)

    def count(label: str) -> int:
        return sum(1 for c in cells if c["label"] == label)

    only_open, both_open, only_closed, all_closed, no_data = LABELS.values()
    assert len(cells) == facts["segment_map_cell_count"]["value"]
    assert count(both_open) == facts["segment_map_open_together_cells"]["value"]
    assert count(only_open) == facts["segment_map_ours_only_open_cells"]["value"]
    closed_general = sum(1 for c in cells if c["label"] == only_closed and c["sub"] == GENERAL_NOTE)
    assert closed_general == facts["segment_map_ours_closed_cells"]["value"]
    assert sum(1 for c in cells if c["gate_only"]) == facts["segment_map_gate_only_cells"]["value"]
    base = facts["briefing_by_base_variant"]["value"][facts["default_base_variant"]["value"]["name"]]["segment_map"]
    assert count(all_closed) == base["all_closed"]
    assert count(no_data) == base["no_data"]


def test_relation_covered_reads_only_cells_without_held_or_pending_benefits():
    sales = {"기준종형": [{"종형ID": "B"}], "표준담보": {k: {"이름": f"{k} 이름"} for k in ("A", "C", "D", "E", "W")}}
    cover = {"b": {"B": {"cols": ["B", "P"], "rows": [
        ["A", [{"c": ["넓은 담보", ["W"], False]}, 0], {}],                                     # 관계 담보로만 덮음
        ["C", [{"r": 0, "i": [0], "n": 1, "c": ["넓은 담보", ["W"], False]}, 0], {}],           # 확정 급부가 있으면 세지 않음
        ["D", [{"r": None, "i": [], "n": 0, "w": 1, "c": ["부분 담보", ["W"], True]}, 0], {}],  # 매핑 대기가 있으면 세지 않음
        ["E", [0, {"r": 1, "i": [1], "n": 1}], {}],                                             # 없음
    ]}}}
    value = epf.cover_facts(sales, cover, "2026-11-23")["relation_covered_coverages"]["value"]
    assert value == {"count": 1, "items": [{"id": "A", "name": "A 이름", "kind": "넓은 담보", "via": ["W 이름"], "partial": False}]}
    cover["b"]["B"]["cols"] = ["P", "B"]
    with pytest.raises(epf.FactsError, match="첫 열"):
        epf.cover_facts(sales, cover, "2026-11-23")


def _pending_inputs(excluded: list[tuple[str, str]]):
    """검수 대기 예에 넣는 가상 자료. excluded 는 검수 대기로 뺀 (표준담보ID, 타사 종형ID). 칸의 차례(M, S)는 회사 차례(S, M)와 다르다."""
    orgs = {"B": ("EPOST", "우체국"), "M": ("MERITZ", "가상 메리츠"), "S": ("SAMSUNGFIRE", "가상 삼성")}
    stds = ("STD_X", epf.EXAMPLE_STD, "STD_Y")
    sales = {"기준종형": [{"종형ID": "B"}], "표준담보": {s: {"이름": f"{s} 이름"} for s in stds},
             "종형": {v: {"기관코드": o, "회사": name, "종형명": f"{v} 종형"} for v, (o, name) in orgs.items()}}
    ben, rows = [], []
    for s in stds:
        cells: list = [0]
        for v in ("M", "S"):
            cells.append({"r": len(ben), "i": [len(ben)], "n": 1})
            ben.append([f"{s} {v} 급부", *[None] * 9, "요약서", 10 + len(ben)])
        rows.append([s, cells, {v: {"it": [], **({"x": 1} if (s, v) in excluded else {})} for v in ("M", "S")}])
    return sales, {"b": {"B": {"cols": ["B", "M", "S"], "rows": rows}}, "ben": ben}


def test_pending_case_takes_cancer_surgery_first_then_row_and_org_order():
    def case(*excluded):
        return epf.pending_case(*_pending_inputs(list(excluded)), "2026-12-31")["value"]
    cancer = epf.EXAMPLE_STD
    assert case(("STD_X", "M"), (cancer, "M"), (cancer, "S")) == {
        "standard_coverage": f"{cancer} 이름", "standard_coverage_id": cancer, "org": "SAMSUNGFIRE", "org_name": "가상 삼성",
        "variant": "S 종형", "benefit": f"{cancer} S 급부", "doc_kind": "요약서", "doc_page": 13, "is_cancer_surgery": True, "scope_note": ""}
    other = case(("STD_Y", "S"), ("STD_X", "M"))
    assert (other["standard_coverage_id"], other["org"], other["is_cancer_surgery"], other["scope_note"]) == \
        ("STD_X", "MERITZ", False, "다른 담보의 예")


def test_pending_case_without_excluded_pairs_is_an_explicit_none():
    """검수 대기로 뺀 비교 건이 없어도 멈추지 않는다(2026-12-31 자료에서 처음 여는 기준 종형의 검수 대기가 0건이 되어 생성이 멈췄다)."""
    got = epf.pending_case(*_pending_inputs([]), "2026-12-31")
    some = epf.pending_case(*_pending_inputs([("STD_X", "M")]), "2026-12-31")
    assert got["value"] == {**dict.fromkeys(some["value"]), "scope_note": "해당하는 비교 건이 없음"}
    assert list(got["value"]) == list(some["value"]) and got["source"] == some["source"]
    assert "없어" in got["label"] and "없어" not in some["label"]


def test_deck_v5_facts_follow_schema_workflow_and_screen_data():
    """덱 1부와 3부가 쓰는 항목: 시트 탭의 담당 구분, 배포 조건, 검수 대기 첫 비교 건이 근거 파일과 맞는다."""
    import sys
    sys.path.insert(0, str(ROOT / "src"))
    from postlife import schema

    facts = _committed()["facts"]
    tabs = facts["sheet_tabs_by_owner"]["value"]
    assert tabs["sys"] + tabs["hum"] == len(schema.TABS) == facts["sheet_tab_count"]["value"]
    assert ["hum_" + n for n in tabs["hum_names"]] == [t for t in schema.TABS if t.startswith("hum_")]
    deploy = facts["pages_deploy_trigger"]["value"]
    pages = (ROOT / ".github" / "workflows" / "pages.yml").read_text(encoding="utf-8")
    assert deploy["branches"] == ["main"] and "site/**" in deploy["paths"] and deploy["manual"] is True
    assert deploy["rebuilds_screen"] is False and "build.py" not in pages
    _check_pending_case(facts)
