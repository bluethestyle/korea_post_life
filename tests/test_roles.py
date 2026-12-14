"""비교역할구분의 새 값(인수기준비교)과 옛 값(관문전용)을 같은 뜻으로 받는지(src/postlife/roles.py).

- 판별(roles.is_gate_only)과 그 판별을 쓰는 곳(extract.variants.Variant.gate_only, site.sales.gate_only)이 두 값에 같은 답을 낸다.
- 검증(validate)의 허용 값 집합에 두 값이 모두 있고, 두 값의 형식 검사 결과가 같다.
화면 자료 계산(인수기준 비교 대상 선별, 영업 인사이트, 인수기준 비교 탭 자료 gate.json)이 두 값에 같은 결과를 내는지는 test_site_sales.py, 관계 그래프는
test_graph_data.py, 배치의 인수기준 부분은 test_extract_gate.py, 값 이전 결정 파일의 계획은 test_apply_cell_fixes.py 가 본다.
"""
from __future__ import annotations

import pytest

from postlife import roles
from postlife.extract import variants as VV
from postlife.site import sales as S
from postlife.validate import ALLOWED, check_row

from test_validate import variant


def test_values_and_their_meaning():
    assert roles.GATE == "인수기준비교" and roles.GATE_LEGACY == "관문전용"
    assert roles.ALLOWED == {"정밀비교", "인수기준비교", "관문전용", "직전개정시연"}
    assert roles.GATE_VALUES == (roles.GATE, roles.GATE_LEGACY)


@pytest.mark.parametrize("role, gate", [("인수기준비교", True), ("관문전용", True), ("정밀비교", False),
                                        ("직전개정시연", False), (None, False), ("", False), ("인수기준", False)])
def test_is_gate_only(role, gate):
    assert roles.is_gate_only(role) is gate
    assert VV.Variant(row={"비교역할구분": role}, summary=None).gate_only is gate


def test_normalize_and_as_legacy_only_touch_the_gate_values():
    assert roles.normalize("관문전용") == roles.normalize("인수기준비교") == "인수기준비교"
    assert roles.as_legacy("관문전용") == roles.as_legacy("인수기준비교") == "관문전용"
    for other in ("정밀비교", "직전개정시연", None, ""):
        assert roles.normalize(other) == other and roles.as_legacy(other) == other


def test_sales_gate_only_reads_both_values():
    class D:
        variants = {"A": {"비교역할구분": "관문전용"}, "B": {"비교역할구분": "인수기준비교"}, "C": {"비교역할구분": "정밀비교"}}
    assert [S.gate_only(D, v) for v in "ABC"] == [True, True, False]
    assert S.GATE_ROLE == VV.GATE_ROLE == roles.GATE_LEGACY      # 기존 이름은 옛 값으로 남긴다(기존 테스트와 자료가 쓴다)


def test_validate_allows_both_values_and_checks_them_the_same_way():
    assert ALLOWED[("sys_상품종형", "비교역할구분")] == set(roles.ALLOWED)
    for role in roles.GATE_VALUES:
        # 인수기준만 모은 종형은 환급유형과 요약서해시를 비워도 된다(정밀비교 종형만 필요)
        assert check_row("sys_상품종형", variant(비교역할구분=role, 환급유형=None, 요약서해시=None)) == []
        assert check_row("sys_상품종형", variant(비교역할구분=role)) == []
    assert any("허용값이 아님" in p for p in check_row("sys_상품종형", variant(비교역할구분="인수기준")))
