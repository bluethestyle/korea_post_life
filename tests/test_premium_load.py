"""보험료 적재 스크립트(scripts/load_premiums.py)의 쓰는 범위, 멱등성, 멈추는 조건과 Actions 워크플로(premium.yml). 시트는 메모리로 흉내 낸다."""
from __future__ import annotations

import importlib.util
import json
import sys
from datetime import datetime
from pathlib import Path

import pytest

from postlife.extract import premium_rows as PR
from postlife.schema import TABS
from postlife.sheets_io import MemoryBackend, SheetStore, rows_to_values
from postlife.snapshot import KST

ROOT = Path(__file__).resolve().parents[1]
NOW = datetime(2026, 12, 2, 18, 0, tzinfo=KST)


def load_script():
    spec = importlib.util.spec_from_file_location("load_premiums_for_test", ROOT / "scripts" / "load_premiums.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod            # dataclass 가 모듈을 찾는다
    spec.loader.exec_module(mod)
    return mod


L = load_script()


def premium_row(rid: str, tid: str, age: int = 50, premium: int = 1000) -> dict:
    return {"보험료행ID": rid, "특약ID": tid, "가입나이": age, "성별": "M", "보험기간구분": "20년만기", "납입기간구분": "전기납",
            "기준가입금액만원": 1000, "월납보험료원": premium, "출처구분": "계산기"}


def rider_row(tid: str, vid: str) -> dict:
    return {"특약ID": tid, "종형ID": vid, "특약계보키": tid[-12:], "담보구분": "선택특약", "원시특약명": tid, "갱신여부": False}


def store_with(riders: list[dict], premiums: list[dict]) -> SheetStore:
    data = {"sys_특약": riders, "sys_보험료예시": premiums}
    return SheetStore(MemoryBackend({n: [TABS[n].header] + rows_to_values(TABS[n], rows) for n, rows in data.items()}))


def package(rows: list[dict]) -> dict:
    return {"회사": "kyobo", "행": {PR.TAB: rows}, "특약": sorted({r["특약ID"] for r in rows}), "제외": [],
            "값파일": [{"경로": PR.VALUE_FILES["kyobo"]}]}


OTHER = premium_row("OTHER_V_Tx_P1", "OTHER_V_Tx", premium=7)        # 다른 회사 특약의 행
OLD = premium_row("K_V_T1_POLD", "K_V_T1", age=40)                 # 패키지 특약의 옛 행(이번에 빠짐)
NEW = [premium_row("K_V_T1_P50", "K_V_T1"), premium_row("K_V_T2_P50", "K_V_T2", premium=300)]


def test_finish_writes_only_package_riders_and_is_idempotent():
    store = store_with([rider_row("K_V_T1", "K_V"), rider_row("K_V_T2", "K_V"), rider_row("OTHER_V_Tx", "OTHER_V")], [OTHER, OLD])
    before = {n: [list(r) for r in v] for n, v in store.backend.data.items() if n != "sys_작업로그"}
    report = L.finish(store, package(NEW), NOW)
    assert report.written and report.replaced == 1 and report.kept == 1
    tab = store.read([PR.TAB])[PR.TAB]
    assert sorted(r["보험료행ID"] for r in tab) == sorted([OTHER["보험료행ID"]] + [r["보험료행ID"] for r in NEW])
    assert [r for r in tab if r["특약ID"] == "OTHER_V_Tx"] == [OTHER]
    # 다른 탭(작업 기록 말고)은 그대로다
    after = {n: v for n, v in store.backend.data.items() if n not in ("sys_작업로그", PR.TAB)}
    assert after == {n: v for n, v in before.items() if n != PR.TAB}
    writes = [c for c in store.backend.calls if c[0] in ("overwrite", "append")]
    assert writes == [("overwrite", PR.TAB), ("append", "sys_작업로그")]
    first = [list(r) for r in store.backend.data[PR.TAB]]
    again = L.finish(store, package(NEW), NOW)
    assert again.written and store.backend.data[PR.TAB] == first, "같은 패키지를 두 번 써도 탭이 같아야 한다"
    assert len(store.backend.data["sys_작업로그"]) == 1 + 2 * len(report.logs)


def test_finish_stops_when_riders_are_missing_or_rows_are_bad():
    store = store_with([rider_row("K_V_T1", "K_V")], [OTHER])
    report = L.finish(store, package(NEW), NOW)
    assert not report.written and report.missing_riders == ["K_V_T2"]
    assert store.read([PR.TAB])[PR.TAB] == [OTHER]
    store = store_with([rider_row("K_V_T1", "K_V"), rider_row("K_V_T2", "K_V")], [])
    bad = L.finish(store, package([{**NEW[0], "성별": "남"}, NEW[1]]), NOW)
    assert not bad.written and bad.errors
    dry = L.finish(store, package(NEW), NOW, dry_run=True)
    assert not dry.written and len(dry.merged) == 2 and store.read([PR.TAB])[PR.TAB] == []


def test_snapshot_out_refuses_repository_snapshot(tmp_path):
    with pytest.raises(SystemExit):
        L.write_snapshot_tab(ROOT / "data" / "snapshot", [])
    (tmp_path / "meta.json").write_text(json.dumps({"row_counts": {PR.TAB: 0}}), encoding="utf-8")
    L.write_snapshot_tab(tmp_path, NEW)
    assert json.loads((tmp_path / "meta.json").read_text(encoding="utf-8"))["row_counts"][PR.TAB] == 2
    assert len((tmp_path / f"{PR.TAB}.jsonl").read_text(encoding="utf-8").splitlines()) == 2


@pytest.mark.skipif(not (ROOT / "data" / "snapshot" / "meta.json").exists(), reason="스냅샷이 없다")
@pytest.mark.parametrize("org", PR.ORGS)
def test_committed_package_fits_snapshot(org, tmp_path):
    """커밋된 패키지를 스냅샷에 맞춰 보면(쓰지 않음) 모든 특약이 스냅샷에 있고 형식 오류가 없다. 가상 스냅샷에 두 번 써도 같다."""
    snap = ROOT / "data" / "snapshot"
    pkg = PR.read(PR.default_path(ROOT, org), org, ROOT)
    report = L.finish(L.snapshot_store(snap), pkg, NOW, dry_run=True)
    assert report.missing_riders == [] and report.errors == {} and len(report.merged) == len(PR.rows_of(pkg)) + report.kept
    rebuilt = L.prepare(org, L.snapshot_store(snap), ROOT)
    for key in ("행", "연결", "제외", "특약", "행수"):
        assert rebuilt[key] == pkg[key], f"스냅샷으로 다시 만든 패키지의 {key}가 커밋된 것과 다르다(스냅샷의 특약이 바뀜. 패키지를 다시 만든다)"


def test_main_rejects_mixed_options():
    with pytest.raises(SystemExit):
        L.parse(["--org", "epost", "--rows-in", "a.json", "--rows-out", "b.json"])
    with pytest.raises(SystemExit):
        L.parse(["--org", "epost", "--snapshot-out", "x"])
    with pytest.raises(SystemExit):
        L.parse(["--org", "samsungfire", "--rows-in", "a.json"])


def test_premium_workflow_inputs_and_command():
    """CI 에 yaml 꾸러미가 없어 글자로 본다."""
    text = (ROOT / ".github" / "workflows" / "premium.yml").read_text(encoding="utf-8")
    assert f"options: [{', '.join(PR.ORGS)}]" in text
    dry = text.split("dry_run:", 1)[1].split("permissions:", 1)[0]
    assert "type: boolean" in dry and "default: true" in dry
    assert "GOOGLE_SERVICE_ACCOUNT_JSON: ${{ secrets.GOOGLE_SERVICE_ACCOUNT_JSON }}" in text
    assert "SPREADSHEET_ID: ${{ secrets.SPREADSHEET_ID }}" in text
    assert 'python scripts/load_premiums.py --org="$INPUT_ORG" --rows-in="data/backfill_rows/${INPUT_ORG}_premiums.json"' in text
    assert 'if [ "$INPUT_DRY_RUN" = "true" ]; then args+=(--dry-run); fi' in text
    assert "uses: actions/upload-artifact@v4" in text and "group: extract" in text
