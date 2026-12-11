"""구글 시트 정본 읽기·쓰기.

규칙 (docs/planning.md 5.4)
- 쓸 때는 RAW, 읽을 때는 서식 없는 값으로 받는다.
- 행 단위로 호출하지 않고 탭 단위로 한꺼번에 처리한다.
- 상품 하나만 다시 추출할 때 그 종형의 행만 걷어내고 새 행을 합친다.
- 누적 탭은 다시 쓰지 않고 끝에 덧붙인다.
"""
from __future__ import annotations

import json
import os
import re
import time
from datetime import date, datetime, timedelta
from typing import Any, Callable, Iterable, Protocol

from .schema import TABS, Tab

Row = dict[str, Any]
SCOPES = ["https://www.googleapis.com/auth/spreadsheets"]
API = "https://sheets.googleapis.com/v4/spreadsheets"
RETRY_STATUS = {429, 500, 502, 503, 504}
RETRIES = 3
HUMAN_REVIEWED = {"승인", "수정", "오류"}   # 담당자가 손댄 매핑 행. 배치는 읽기만 한다.
_EPOCH = date(1899, 12, 30)                  # 시트 날짜 일련번호의 기준일
_LOOSE_DATE = re.compile(r"^(\d{4})\s*[-./]\s*(\d{1,2})\s*[-./]\s*(\d{1,2})\.?$")


class Backend(Protocol):
    def get(self, tabs: list[str]) -> dict[str, list[list[Any]]]: ...
    def overwrite(self, tab: str, values: list[list[Any]]) -> None: ...
    def append(self, tab: str, values: list[list[Any]]) -> None: ...
    def get_ranges(self, ranges: list[str]) -> list[list[list[Any]]]: ...
    def update_ranges(self, data: list[tuple[str, list[list[Any]]]]) -> dict: ...


class MemoryBackend:
    """시험용. 시트를 메모리에 흉내 낸다."""

    def __init__(self, data: dict[str, list[list[Any]]] | None = None):
        self.data = {name: [list(tab.header)] for name, tab in TABS.items()}
        for name, values in (data or {}).items():
            self.data[name] = [list(r) for r in values]
        self.calls: list[tuple[str, str]] = []

    def get(self, tabs: list[str]) -> dict[str, list[list[Any]]]:
        self.calls.append(("get", ",".join(tabs)))
        return {t: [list(r) for r in self.data[t]] for t in tabs}

    def overwrite(self, tab: str, values: list[list[Any]]) -> None:
        self.calls.append(("overwrite", tab))
        self.data[tab] = [list(r) for r in values]

    def append(self, tab: str, values: list[list[Any]]) -> None:
        self.calls.append(("append", tab))
        self.data[tab].extend(list(r) for r in values)

    def get_ranges(self, ranges: list[str]) -> list[list[list[Any]]]:
        """A1 범위마다 원시 값을 반환한다. 실제 API처럼 행 끝의 빈 셀과 범위 끝의 빈 행은 빼고, 중간의 빈 행은 []로 둔다."""
        self.calls.append(("get_ranges", ",".join(ranges)))
        out = []
        for rng in ranges:
            tab, r1, c1, r2, c2 = parse_a1(rng)
            grid = self.data[tab]
            rows = []
            for raw in grid[r1 - 1:(r2 if r2 else len(grid))]:
                cells = list(raw[c1 - 1:(c2 if c2 else len(raw))])
                while cells and cells[-1] in ("", None):
                    cells.pop()
                rows.append(cells)
            while rows and not rows[-1]:
                rows.pop()
            out.append(rows)
        return out

    def update_ranges(self, data: list[tuple[str, list[list[Any]]]]) -> dict:
        """A1 범위의 시작 셀부터 값을 그대로(RAW) 쓴다. 다른 셀은 건드리지 않는다."""
        self.calls.append(("update_ranges", ",".join(rng for rng, _ in data)))
        cells = 0
        for rng, values in data:
            tab, r1, c1, _, _ = parse_a1(rng)
            grid = self.data[tab]
            for i, row in enumerate(values):
                while len(grid) < r1 + i:
                    grid.append([])
                target = grid[r1 - 1 + i]
                while len(target) < c1 - 1 + len(row):
                    target.append("")
                for j, value in enumerate(row):
                    target[c1 - 1 + j] = value
                    cells += 1
        return {"totalUpdatedCells": cells}


class RestBackend:
    """서비스 계정으로 Sheets API를 호출한다."""

    def __init__(self, spreadsheet_id: str, session: Any, sleep: Callable[[float], None] = time.sleep):
        self.spreadsheet_id = spreadsheet_id
        self.session = session
        self.sleep = sleep

    @classmethod
    def from_env(cls) -> "RestBackend":
        from google.auth.transport.requests import AuthorizedSession
        from google.oauth2 import service_account

        info = json.loads(os.environ["GOOGLE_SERVICE_ACCOUNT_JSON"])
        creds = service_account.Credentials.from_service_account_info(info, scopes=SCOPES)
        return cls(os.environ["SPREADSHEET_ID"], AuthorizedSession(creds))

    def _url(self, suffix: str) -> str:
        return f"{API}/{self.spreadsheet_id}/{suffix}"

    def _request(self, method: str, suffix: str, **kwargs: Any) -> dict:
        """429와 5xx는 간격을 늘려 가며 다시 시도한다."""
        for attempt in range(RETRIES + 1):
            resp = getattr(self.session, method)(self._url(suffix), **kwargs)
            if resp.status_code < 400:
                return resp.json()
            if resp.status_code not in RETRY_STATUS or attempt == RETRIES:
                raise RuntimeError(f"Sheets API {resp.status_code}: {resp.text[:500]}")
            self.sleep(5 * 2 ** attempt)
        raise AssertionError("도달하지 않음")

    def get(self, tabs: list[str]) -> dict[str, list[list[Any]]]:
        params = [("ranges", f"'{t}'") for t in tabs]
        params += [("valueRenderOption", "UNFORMATTED_VALUE"), ("majorDimension", "ROWS")]
        body = self._request("get", "values:batchGet", params=params)
        ranges = body.get("valueRanges", [])
        return {t: vr.get("values", []) for t, vr in zip(tabs, ranges)}

    def overwrite(self, tab: str, values: list[list[Any]]) -> None:
        """새 값을 먼저 쓰고, 그 아래 남은 행만 지운다.

        먼저 비우고 쓰면 쓰기가 실패했을 때 머리행과 기존 자료가 사라진다.
        """
        self._request(
            "post",
            "values:batchUpdate",
            json={"valueInputOption": "RAW", "data": [{"range": f"'{tab}'!A1", "values": values}]},
        )
        last = _column_letter(max(len(r) for r in values))
        try:
            self._request(
                "post", "values:batchClear", json={"ranges": [f"'{tab}'!A{len(values) + 1}:{last}"]}
            )
        except RuntimeError as e:
            # 새 값이 시트의 마지막 행까지 찼으면 그 아래는 격자 밖이라 지울 것이 없다
            if "exceeds grid limits" not in str(e):
                raise RuntimeError(f"{tab}: 새 값은 썼지만 그 아래에 남은 옛 행을 지우지 못했습니다. 다시 실행해 지워야 합니다 ({e})") from e

    def append(self, tab: str, values: list[list[Any]]) -> None:
        self._request(
            "post",
            f"values/'{tab}'!A1:append",
            params={"valueInputOption": "RAW", "insertDataOption": "INSERT_ROWS"},
            json={"values": values},
        )

    def get_ranges(self, ranges: list[str]) -> list[list[list[Any]]]:
        """A1 범위마다 원시 값(get과 같은 UNFORMATTED_VALUE, ROWS)을 요청 하나로 읽는다. 탭 전체는 "'탭'"으로 준다.
        API는 범위 끝의 빈 행과 행 끝의 빈 셀을 빼고 반환하지만 중간의 빈 행은 []로 두므로 행 위치가 유지된다."""
        params = [("ranges", r) for r in ranges]
        params += [("valueRenderOption", "UNFORMATTED_VALUE"), ("majorDimension", "ROWS")]
        body = self._request("get", "values:batchGet", params=params)
        got = body.get("valueRanges", [])
        if len(got) != len(ranges):
            raise RuntimeError(f"Sheets API: 범위 {len(ranges)}개를 요청했는데 {len(got)}개가 왔습니다")
        return [vr.get("values", []) for vr in got]

    def update_ranges(self, data: list[tuple[str, list[list[Any]]]]) -> dict:
        """(A1 범위, 값) 목록을 values:batchUpdate(RAW) 요청 하나로 쓴다. 범위 밖의 셀은 건드리지 않는다."""
        return self._request(
            "post",
            "values:batchUpdate",
            json={"valueInputOption": "RAW", "data": [{"range": rng, "values": values} for rng, values in data]},
        )


def _column_letter(n: int) -> str:
    """1 → A, 26 → Z, 27 → AA."""
    out = ""
    while n > 0:
        n, rem = divmod(n - 1, 26)
        out = chr(65 + rem) + out
    return out


def _column_number(letters: str) -> int:
    """A → 1, Z → 26, AA → 27. _column_letter의 역."""
    n = 0
    for ch in letters:
        n = n * 26 + ord(ch) - 64
    return n


def a1_cell(tab: str, row: int, col: int) -> str:
    """시트 행 번호와 열 번호(둘 다 1부터)로 셀 하나의 A1 주소를 만든다. 탭 이름은 기존 요청처럼 작은따옴표로 감싼다."""
    if row < 1 or col < 1:
        raise ValueError(f"행 번호와 열 번호는 1 이상이어야 합니다: 행 {row}, 열 {col}")
    return f"'{tab}'!{_column_letter(col)}{row}"


_A1 = re.compile(r"'(?P<tab>[^']+)'(?:!(?P<c1>[A-Z]*)(?P<r1>[0-9]*)(?::(?P<c2>[A-Z]*)(?P<r2>[0-9]*))?)?")


def parse_a1(rng: str) -> tuple[str, int, int, int | None, int | None]:
    """범위 "'탭'!B3:D5"를 (탭, 시작 행, 시작 열, 끝 행, 끝 열)로 나눈다. 빠진 시작은 1, 빠진 끝은 None(끝까지)이다.
    끝 셀을 적지 않은 셀 하나("'탭'!B3")는 끝이 시작과 같다. 메모리 백엔드가 범위를 해석할 때 쓴다."""
    m = _A1.fullmatch(rng)
    if not m:
        raise ValueError(f"A1 범위로 읽을 수 없습니다: {rng!r}")
    c1, r1 = m.group("c1") or "", m.group("r1") or ""
    if m.group("c2") is None and m.group("r2") is None:
        single = bool(c1 and r1)
        c2 = c1 if single else ""
        r2 = r1 if single else ""
    else:
        c2, r2 = m.group("c2") or "", m.group("r2") or ""
    return (m.group("tab"), int(r1) if r1 else 1, _column_number(c1) if c1 else 1,
            int(r2) if r2 else None, _column_number(c2) if c2 else None)


def _to_cell(value: Any) -> Any:
    return "" if value is None else value


def _from_cell(value: Any, kind: str = "str") -> Any:
    """시트에서 읽은 값을 열 정의의 자료형에 맞춘다.

    담당자가 화면에서 직접 고친 칸은 시트가 날짜·숫자로 바꿔 저장한다.
    날짜는 일련번호로, 숫자처럼 보이는 문자열은 숫자로 돌아오므로 여기서 되돌린다.
    """
    if value == "" or value is None:
        return None
    number = isinstance(value, (int, float)) and not isinstance(value, bool)
    if kind == "date":
        if number:
            return (_EPOCH + timedelta(days=int(value))).isoformat()
        m = _LOOSE_DATE.match(str(value).strip())
        if m:
            return f"{int(m.group(1)):04d}-{int(m.group(2)):02d}-{int(m.group(3)):02d}"
    elif kind == "datetime":
        if number:
            moment = datetime(1899, 12, 30) + timedelta(days=float(value))
            return moment.replace(microsecond=0).isoformat() + "+09:00"
    elif kind == "str":
        if isinstance(value, bool):
            return "TRUE" if value else "FALSE"
        if number:
            return str(int(value)) if float(value).is_integer() else str(value)
    elif kind == "int":
        if isinstance(value, float) and value.is_integer():
            return int(value)
    elif kind == "bool":
        if isinstance(value, str) and value.strip().upper() in ("TRUE", "FALSE"):
            return value.strip().upper() == "TRUE"
    return value


def rows_to_values(tab: Tab, rows: Iterable[Row]) -> list[list[Any]]:
    rows = list(rows)       # 제너레이터로 받아도 아래에서 두 번 훑을 수 있게 한다
    unknown = {k for r in rows for k in r} - set(tab.header) if rows else set()
    if unknown:
        raise ValueError(f"{tab.name}: 정의되지 않은 열 {sorted(unknown)}")
    return [[_to_cell(r.get(c)) for c in tab.header] for r in rows]


def values_to_rows(tab: Tab, values: list[list[Any]]) -> list[Row]:
    if not values:
        return []
    header = [str(h) for h in values[0]]
    if header != tab.header:
        raise ValueError(f"{tab.name}: 머리행이 정의와 다릅니다. 시트={header}")
    rows = []
    for raw in values[1:]:
        if not any(v != "" for v in raw[:len(header)]):     # 머리글 밖 칸에 적힌 메모는 행으로 치지 않는다
            continue
        padded = list(raw) + [""] * (len(header) - len(raw))
        rows.append({c.name: _from_cell(v, c.type) for c, v in zip(tab.columns, padded)})
    return rows


def merge_replace(
    existing: dict[str, list[Row]], new: dict[str, list[Row]], variant_ids: set[str],
    only: list[str] | None = None,
) -> dict[str, list[Row]]:
    """지정한 종형의 기존 행만 걷어내고 새 행을 합친다.

    하위 탭에는 종형ID 열이 없으므로 종형ID → 특약ID → 급부ID 사슬로 찾는다.
    사슬이 끊긴 행도 걷어낸다. 특약 탭까지 쓰고 급부 탭에서 실패한 뒤 다시 돌리면, 특약 탭에서 이미 사라진 옛 특약의
    급부는 사슬로 찾을 수 없다. 특약ID와 급부ID는 "종형ID_T…"로 시작하므로 그 머리글자로도 찾는다.
    existing에는 replace 탭 전체가 들어 있어야 한다.
    only를 주면 그 탭만 바꾼 결과를 돌려준다. 가입조건만 다시 뽑을 때 급부 탭을 건드리지 않기 위함이다.
    """
    replace_tabs = [n for n, t in TABS.items() if t.mode == "replace"]
    missing = [n for n in replace_tabs if n not in existing]
    if missing:
        raise ValueError(f"기존 데이터에 빠진 탭: {missing}")

    old_riders = {r["특약ID"] for r in existing["sys_특약"] if r["종형ID"] in variant_ids}
    old_benefits = {r["급부ID"] for r in existing["sys_급부"] if r["특약ID"] in old_riders}
    owned = {"종형ID": variant_ids, "특약ID": old_riders, "급부ID": old_benefits}
    heads = tuple(f"{v}_T" for v in variant_ids)

    def mine(tab: Tab, row: Row) -> bool:
        parent = row[tab.parent]
        return parent in owned[tab.parent] or (tab.parent != "종형ID" and str(parent).startswith(heads))

    merged: dict[str, list[Row]] = {}
    for name in (only or replace_tabs):
        tab = TABS[name]
        kept = _without_repeats(tab, [r for r in existing[name] if not mine(tab, r)])
        added = list(new.get(name, []))
        keys = [r[tab.key] for r in kept + added]
        dup = {k for k in keys if keys.count(k) > 1}
        if dup:
            raise ValueError(f"{name}: 기본키 중복 {sorted(dup)[:5]}")
        merged[name] = sorted(kept + added, key=lambda r: str(r[tab.key]))
    return merged


def _without_repeats(tab: Tab, rows: list[Row]) -> list[Row]:
    """내용까지 같은 행이 두 번 있으면 하나만 남긴다.

    탭을 줄여 쓴 뒤 그 아래 옛 행을 지우지 못하면 다른 종형의 같은 행이 꼬리에 한 번 더 남는다. 그대로 두면
    다음 실행이 기본키 중복으로 멈춘다. ID만 같고 내용이 다른 행은 남겨 두어 중복 검사에 걸리게 한다.
    """
    seen: dict[Any, Row] = {}
    out = []
    for row in rows:
        if row[tab.key] in seen and seen[row[tab.key]] == row:
            continue
        seen.setdefault(row[tab.key], row)
        out.append(row)
    return out


def merge_mapping(existing: list[Row], proposed: list[Row]) -> list[Row]:
    """hum_담보매핑에 배치의 새 추천을 합친다 (docs/planning.md 5.4).

    - 담당자가 손댄 행(검토상태가 승인·수정·오류)은 그대로 둔다.
    - 그 밖의 행은 새 추천으로 바꾸되 담당자메모는 지키고, 새 급부는 추가한다.
    - 이번에 추천이 오지 않은 기존 행은 지우지 않는다.
    """
    tab = TABS["hum_담보매핑"]
    keys = [r[tab.key] for r in proposed]
    dup = {k for k in keys if keys.count(k) > 1}
    if dup:
        raise ValueError(f"hum_담보매핑: 추천에 급부ID 중복 {sorted(dup)[:5]}")
    merged = {r[tab.key]: dict(r) for r in existing}
    for new in proposed:
        old = merged.get(new[tab.key])
        if old is not None and old.get("검토상태") in HUMAN_REVIEWED:
            continue
        row = dict(new)
        if old is not None and old.get("담당자메모"):
            row["담당자메모"] = old["담당자메모"]
        merged[new[tab.key]] = row
    return sorted(merged.values(), key=lambda r: str(r[tab.key]))


class SheetStore:
    def __init__(self, backend: Backend):
        self.backend = backend

    def read(self, tabs: list[str] | None = None) -> dict[str, list[Row]]:
        names = tabs or list(TABS)
        raw = self.backend.get(names)
        return {n: values_to_rows(TABS[n], raw.get(n, [])) for n in names}

    def write_tab(self, name: str, rows: list[Row]) -> None:
        tab = TABS[name]
        self.backend.overwrite(name, [tab.header] + rows_to_values(tab, rows))

    def append(self, name: str, rows: list[Row]) -> None:
        tab = TABS[name]
        if tab.mode != "append":
            raise ValueError(f"{name}은 덧붙이는 탭이 아닙니다")
        if rows:
            self.backend.append(name, rows_to_values(tab, rows))

    def replace_variants(self, new: dict[str, list[Row]], variant_ids: set[str], only: list[str] | None = None) -> None:
        """지정한 종형을 다시 추출한 결과로 바꾼다. 다른 상품의 행은 그대로 둔다. only를 주면 그 탭만 바꾼다."""
        replace_tabs = [n for n, t in TABS.items() if t.mode == "replace"]
        merged = merge_replace(self.read(replace_tabs), new, variant_ids, only)
        for name in merged:
            self.write_tab(name, merged[name])

    def upsert_mapping(self, proposed: list[Row]) -> None:
        """담보 매핑 추천을 반영한다. 담당자가 확정한 행은 건드리지 않는다."""
        existing = self.read(["hum_담보매핑"])["hum_담보매핑"]
        self.write_tab("hum_담보매핑", merge_mapping(existing, proposed))

    def read_values(self, name: str) -> list[list[Any]]:
        """탭의 원시 값을 머리글 행부터 그대로 반환한다. 자료형을 바꾸지 않고 빈 행도 위치 그대로 둔다(목록의 i번째가
        시트 i+1행). 셀 단위로 쓸 행 번호를 찾을 때 쓴다."""
        if name not in TABS:
            raise ValueError(f"정의되지 않은 탭: {name}")
        return self.backend.get_ranges([f"'{name}'"])[0]

    def read_row_values(self, name: str, numbers: list[int]) -> dict[int, list[Any]]:
        """시트 행 번호마다 그 행을 A1 범위("'탭'!A5:J5", 머리글 폭)로 요청 하나에 읽어 {행 번호: 원시 값}으로 반환한다.
        탭 전체 읽기의 순번과 관계없이 행 번호로 직접 읽으므로, 셀 단위로 쓰기 전후에 그 행이 맞는 행인지 대조할 때 쓴다.
        행 끝의 빈 셀은 빠지고, 모두 빈 행은 []다."""
        if name not in TABS:
            raise ValueError(f"정의되지 않은 탭: {name}")
        numbers = sorted(set(numbers))
        if not numbers:
            return {}
        last = _column_letter(len(TABS[name].header))
        got = self.backend.get_ranges([f"'{name}'!A{n}:{last}{n}" for n in numbers])
        out: dict[int, list[Any]] = {}
        for n, rows in zip(numbers, got):
            if len(rows) > 1:
                raise RuntimeError(f"{name}: {n}행 하나를 읽었는데 {len(rows)}개 행이 왔습니다")
            out[n] = list(rows[0]) if rows else []
        return out

    def write_cells(self, name: str, cells: list[tuple[int, int, Any]]) -> dict:
        """(시트 행 번호, 열 번호, 값) 목록의 셀만 요청 하나로 쓴다(RAW). None은 빈 문자열로 쓴다. 다른 셀은 그대로 둔다."""
        if name not in TABS:
            raise ValueError(f"정의되지 않은 탭: {name}")
        if not cells:
            return {}
        return self.backend.update_ranges([(a1_cell(name, row, col), [[_to_cell(value)]]) for row, col, value in cells])
