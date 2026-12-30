"""판매종료일(2026-12-29): 자료 기준일에 판매가 끝난 타사 종형은 담보 비교에서도 빠지고(insights.base_variants), 화면 자료의 종형 판매종료일은
판매가 끝난 종형에만 값이 있다(Data.ended_on). 끝을 미리 적어 둔 판매 중 종형은 판매 종료로 표시하지 않는다."""
from __future__ import annotations

import importlib.util
import json
import shutil
from pathlib import Path

import pytest

from postlife.site import build as V1
from postlife.site import compare as C
from postlife.site import insights as I
from postlife.site import sales as S
from postlife.site.model import Data, load

ROOT = Path(__file__).resolve().parents[1]
SNAPSHOT = ROOT / "data" / "snapshot"
REAL = pytest.mark.skipif(not (SNAPSHOT / "meta.json").exists(), reason="실제 스냅샷(data/snapshot)이 없다")
ON_SALE, OVER = "2027-01-03", "2027-01-04"         # 판매하는 마지막 날과 그다음 날


def _graph():
    spec = importlib.util.spec_from_file_location("graph_build_data_sale_end", ROOT / "proto_src" / "graph" / "build_data.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def variant(vid: str, org: str, end: str | None = None) -> dict:
    return {"종형ID": vid, "기관코드": org, "종형명": "일반형", "공시상품명": f"{org} 상품", "심사유형": "일반심사", "간편고지약칭": "일반",
            "비교역할구분": "정밀비교", "판매종료일": end, "적용시작일": "2026-04-01", "개정판ID": f"R_{vid}"}


def data_on(day: str) -> Data:
    rows = [variant("EPOST_1", "EPOST"), variant("EPOST_2", "EPOST", "2026-06-16"), variant("NHFIRE_1", "NHFIRE", ON_SALE),
            variant("KYOBO_1", "KYOBO")]
    return Data({"sys_상품종형": rows}, {"snapshot_at": f"{day}T09:00:00+09:00"})


def test_ended_rival_is_left_out_of_the_cover_comparison():
    before, after = data_on(ON_SALE), data_on(OVER)
    assert set(I.base_variants(before)[0]) == {"EPOST_1", "NHFIRE_1", "KYOBO_1"}
    assert set(I.base_variants(after)[0]) == {"EPOST_1", "KYOBO_1"}
    assert I.base_variants(before)[1] == I.base_variants(after)[1] == ["EPOST_1"]
    assert "NHFIRE_1" in C.peers(before, "EPOST_1", I.base_variants(before)[0])
    assert "NHFIRE_1" not in C.peers(after, "EPOST_1", I.base_variants(after)[0])
    # 인수기준 비교(sales._selling)와 같은 종형이다
    for d in (before, after):
        assert set(I.base_variants(d)[0]) == set(S.targets(d))


def test_sale_end_is_exported_only_for_ended_variants():
    before, after = data_on(ON_SALE), data_on(OVER)
    assert before.ended_on("NHFIRE_1") is None and after.ended_on("NHFIRE_1") == ON_SALE
    assert before.ended_on("KYOBO_1") is None and before.ended_on("EPOST_2") == "2026-06-16"
    assert S._variant_info(before, "NHFIRE_1")["판매종료일"] is None
    assert S._variant_info(after, "NHFIRE_1")["판매종료일"] == ON_SALE
    # 초기 버전 화면은 end 가 있는 종형을 판매가 끝난 종형으로 접어 둔다
    assert V1.variant_view(before, "NHFIRE_1")["end"] is None and V1.variant_view(after, "NHFIRE_1")["end"] == ON_SALE


@pytest.fixture(scope="module")
def after_sale_end(tmp_path_factory):
    """자료 기준일만 2027-01-04 로 바꾼 스냅샷."""
    snap = tmp_path_factory.mktemp("sale_end") / "snapshot"
    shutil.copytree(SNAPSHOT, snap)
    meta = json.loads((snap / "meta.json").read_text(encoding="utf-8"))
    meta["snapshot_at"] = f"{OVER}T09:00:00+09:00"
    (snap / "meta.json").write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")
    return snap


@REAL
def test_real_rival_is_left_out_after_its_last_day(after_sale_end):
    """20개 기관 자료에서 2027-01-03 에 판매가 끝나는 타사 종형은 2027-01-04 자료의 담보 비교와 인수기준 비교 모두에서 빠진다."""
    now, later = load(SNAPSHOT, "all"), load(after_sale_end, "all")
    ending = {v for v, x in now.variants.items() if x["기관코드"] != "EPOST" and str(x.get("판매종료일") or "")[:10] == ON_SALE}
    if not ending or now.today > ON_SALE:
        pytest.skip("2027-01-03 에 판매가 끝나는 타사 종형이 판매 중인 자료가 아니다")
    assert ending <= set(I.base_variants(now)[0]) and not ending & set(I.base_variants(later)[0])
    assert set(I.base_variants(now)[0]) - set(I.base_variants(later)[0]) == {
        v for v in I.base_variants(now)[0] if later.ended(v)}
    assert not ending & set(S.gate_targets(later))
    for b in I.base_variants(later)[1]:
        assert not ending & set(C.peers(later, b, I.base_variants(later)[0])), b


@REAL
def test_graph_nodes_carry_the_sale_end_only_after_it(after_sale_end):
    G = _graph()
    for snap in (SNAPSHOT, after_sale_end):
        d = load(snap, "all")
        out = G.build(snap, "all")[0]
        ended = {v for v in d.variants if d.ended(v)}
        assert {v for v, x in out["summary"]["종형"].items() if "판매종료일" in x} == ended
        key = str(out["keys"].index("판매종료일"))
        with_end = {n[0] for n in out["nodes"] if key in {str(k) for k in n[4]}}
        assert with_end == ended
