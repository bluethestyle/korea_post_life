"""추출 워크플로(.github/workflows/extract.yml)의 회사 분기. 두 모델의 검증 결과 파일로 적재하는 회사(초기 적재)는 org 선택지,
rows_in을 받는 회사 목록, 적재 스크립트 분기에 모두 있어야 하고, 적재 스크립트의 --org 선택지와 대상 설정이 있어야 한다."""
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import load_reader_product as L  # noqa: E402
from postlife.disclosure import sources  # noqa: E402

yaml = pytest.importorskip("yaml")
WORKFLOW = ROOT / ".github/workflows/extract.yml"


def run_script() -> str:
    data = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    steps = data["jobs"]["extract"]["steps"]
    return next(s["run"] for s in steps if s.get("name") == "추출·검증·기록")


def org_options() -> list[str]:
    data = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    on = data.get("on", data.get(True))           # PyYAML은 on을 참값으로 읽는다
    return on["workflow_dispatch"]["inputs"]["org"]["options"]


def reader_orgs(script: str) -> set[str]:
    line = next(x for x in script.splitlines() if x.strip().startswith("elif") and "meritz" in x)
    return set(re.findall(r'"\$INPUT_ORG" = "(\w+)"', line))


def rows_in_orgs(script: str) -> set[str]:
    line = next(x for x in script.splitlines() if re.match(r"\s*[\w|]+\)\s*;;", x))
    return set(line.strip().split(")")[0].split("|"))


def test_workflow_parses_and_reader_orgs_are_consistent():
    script = run_script()
    readers = reader_orgs(script)
    assert {"meritz", "samsunglife", "kblife", "kyobo", "hyundai", "kbinsure", "dbins", "nhlife", "nhfire", "shinhanlife", "dongyang", "miraeasset", "metlife", "heungkuklife", "heungkukfire", "lotteins", "hanwhafire"} <= readers
    assert rows_in_orgs(script) == readers
    assert readers <= set(org_options())
    for org in readers:
        assert org in L.ORGS                         # 두 적재 스크립트의 --org 선택지
        assert (ROOT / "data" / "targets" / f"{org}.json").exists()


def test_reader_branch_runs_both_loaders_with_the_org_targets():
    script = run_script()
    assert 'scripts/load_reader_product.py "${benefits_src[@]}" --org "$INPUT_ORG" --targets "data/targets/$INPUT_ORG.json"' in script
    assert 'scripts/load_reader_conditions.py "${conditions_src[@]}" --org "$INPUT_ORG" --targets "data/targets/$INPUT_ORG.json"' in script


def test_epost_takes_the_reader_branch_only_with_rows_in():
    """우체국은 rows_in을 켰을 때만 두 모델 경로(행 패키지)이고, 끄면 지금까지와 같은 제미나이 배치(extract_product.py)다.
    두 모델 경로의 epost는 표 읽기 형식이 없어 추출 단위 폴더로만 패키지를 만든다(L.PIECES_ONLY)."""
    script = run_script()
    line = next(x for x in script.splitlines() if x.strip().startswith("elif") and "meritz" in x)
    assert '{ [ "$INPUT_ORG" = "epost" ] && [ "$INPUT_ROWS_IN" = "true" ]; }' in line
    assert 'python scripts/extract_product.py --docs out --targets "data/targets/$INPUT_ORG.json"' in script
    assert "epost" in L.PIECES_ONLY and "epost" not in L.LAYOUTS


def test_miraeasset_runs_only_with_rows_in():
    """본문이 그림인 요약서라 러너에서 추출 단위를 만들 수 없다. rows_in을 끄면 문서로 적재하지 않고 멈춘다."""
    script = run_script()
    head, tail = script.split('elif [ "$INPUT_ORG" = "miraeasset" ]; then', 1)
    assert 'if [ "$INPUT_ROWS_IN" = "true" ]; then' in head and "exit 1" in tail.split("else", 1)[0]
    assert L.needs_pieces("miraeasset") and L.needs_pieces("epost") and not L.needs_pieces("nhlife") and not L.needs_pieces("kbinsure")


def test_hanwhafire_runs_only_with_rows_in():
    """이 회사는 접속 모듈이 없어 러너가 공시 문서를 받을 수 없다. rows_in을 끄면 문서로 적재하지 않고 멈추고, 수집 연결도 없다."""
    script = run_script()
    head, tail = script.split('elif [ "$INPUT_ORG" = "hanwhafire" ]; then', 1)
    assert 'if [ "$INPUT_ROWS_IN" = "true" ]; then' in head and "exit 1" in tail.split("else", 1)[0]
    assert "hanwhafire" not in (ROOT / ".github/workflows/fetch-disclosure.yml").read_text(encoding="utf-8")
    assert "hanwhafire" not in sources.SOURCES
