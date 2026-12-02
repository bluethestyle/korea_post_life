"""타사 특약 가입조건과 결합 제약: 이중 추출로 판정을 마친 값 파일에서 시트 행을 만든다.

같은 보장금액 기준 비교(지급액을 맞췄을 때 필요한 가입금액, 가입 한도, 함께 가입해야 하는 특약)를 타사까지 하려고, 사업방법서의
특약 가입나이 표와 특약 사이의 가입 조건(결합 제약)을 두 판독자(sonnet, opus)가 따로 읽고 코드가 대조한 뒤 메인 세션이 판정한다
(판독 지시문 docs/backfill_rider_conditions_guide.md, 판독 검사와 대조 src/postlife/extract/reader_rider_conditions.py,
scripts/compare_rider_conditions.py). 이 모듈은 판정이 끝난 값 파일로 행을 만든다. 원문 글자는 쓰지 않는다.

값 파일(data/crosscheck/<회사>_<상품>_rider_conditions_2reader.jsonl, ..._rider_constraints_2reader.jsonl)
- 가입나이: 특약 하나가 한 줄. 열쇠는 특약계보키. 줄의 값은 {묶음, 근거쪽, 주석표시, 종제외, 줄: [{성별, 보험기간, 납입기간, 최저나이,
  최고나이}], 한도}이고, 일감의 종구분에 적용되지 않는 줄은 대조할 때 이미 뺐다.
- 결합제약: 항목(번호) 하나가 한 줄. 값은 판독 파일의 항목 꼴({쪽, 유형, 기준, 기준결합, 대상, 대상결합, 수치, 수치표기, 단위, 기간동일,
  종구분, 성별, 근거낱말})이고 판정값에 근거표시(20자 이하)나 제외(사유)가 붙을 수 있다.
- 두 파일 모두 줄마다 일감, 공시상품코드, 사업방법서해시, 종구분, 종형ID(그 사업방법서를 함께 쓰는 종형 목록)를 싣는다. 행은 종형마다
  만든다. 판정은 확정(두 판독이 같음. 첫 판독자 값), 판독자 이름(그 값), 수정(판정값)이고, 그 밖(비었거나 검토 대기)은 쓰지 않는다.
- 이름, 숫자, 허용값, 20자 이하 낱말만 싣는다(plain_problems가 기계로 본다). 원문 문장과 판정 사유는 싣지 않는다.

행 규칙(설계: docs/backfill_rider_conditions_guide.md 6절)
- sys_가입조건: 특약 줄마다 ids.condition_id(종형ID, 보험기간, 납입기간, 특약ID, 성별, "최저-최고"). 주계약 줄은 만들지 않는다(주계약
  가입조건은 scripts/load_reader_conditions.py나 job._run_main이 쓴다). 종제외(종 한정) 특약은 행을 만들지 않는다. 결합 제약의
  성별한정 항목은 그 특약 행의 성별로 넣는다.
- sys_결합제약(2026-12-02 스키마): 선행가입(기준이 "하나이상"이면 제약묶음키), 동시가입은 두 방향 의무부가(받는 쪽이 "하나이상"
  묶음이면 방향마다 제약묶음키), 배타선택은 나열한 특약 짝마다 두 방향, 최대연동(기준 하나), 동일금액(의무부가 두 방향과 최대연동 1.0
  두 방향), 합산비율한도는 합산연동(비율, 제약묶음키), 종한정(일감의 종이 그 종에 들지 않을 때)과 가입불가는 가입불가(기준특약ID는
  주계약). 제약ID는 ids.constraint_id(종형ID, 기준특약ID, 대상특약ID, 제약유형). 근거문구는 "사업방법서 N쪽 <번호>"(MARK)이고
  판정값의 근거표시가 있으면 뒤에 붙인다. 제약묶음키는 "<일감><번호>"(동시가입은 뒤에 ">" 또는 "<").
- sys_특약 금액 열: 금액고정, 최저금액, 최고금액, 가입단위 항목(단위 만원)이 기존 특약 행의 최소가입금액만원, 최대가입금액만원,
  가입단위만원을 채운다. 특약ID와 다른 칸은 바꾸지 않는다.
- 같은 기준, 대상, 유형의 행이 서로 다른 내용(묶음키, 수치)으로 두 번 나오면 제약ID가 겹친다(제약ID에 묶음키가 들지 않는다. ids.py를
  고치지 않는다). 그런 행은 모두 만들지 않고 보류로 남긴다. 내용까지 같으면 하나만 남긴다. 조건행ID도 같다.
- 지금 스키마로 담기지 않는 것(기간동일, 기간연동, 세부보장 단위 조건, 이름을 잇지 못한 항목 따위)은 보류 목록에 남긴다.
"""
from __future__ import annotations

import collections
import json
import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Iterable, Mapping, Sequence

from .. import ids

READERS = ("sonnet", "opus")
CONFIRMED, NEEDS_JUDGE, WAITING = "확정", "판정필요", "검토 대기"
FIX = "수정"
AGE, CONSTRAINT = "가입나이", "결합제약"
TASK_FORMAT = "특약가입조건일감/1"
READING_FORMAT = "특약가입조건판독/1"
SEXES = ("구분없음", "남자", "여자")
TYPES = ("선행가입", "동시가입", "배타선택", "최대연동", "동일금액", "합산비율한도", "금액고정", "최저금액", "최고금액",
         "가입단위", "성별한정", "종한정", "기간연동", "기타")
JOINS = ("", "하나", "하나이상", "모두", "합계")
MAIN_NAME = "주계약"            # 결합 제약 판독에서 주계약(기본계약)을 가리키는 이름
MARK = "사업방법서"              # 이 경로가 쓰는 결합 제약 행의 근거문구 머리. "사업방법서 116쪽 (26)" 꼴
_MARK_TEXT = re.compile(rf"^{MARK} \d+쪽 ")
CONDITION_TAB, CONSTRAINT_TAB, RIDER_TAB = "sys_가입조건", "sys_결합제약", "sys_특약"
AMOUNT_KEY = "sys_특약_금액"      # 패키지에서 sys_특약 금액 열 채움을 담는 열쇠
AMOUNT_COLUMNS = ("최소가입금액만원", "최대가입금액만원", "가입단위만원")
WORD_LIMIT = 20                  # 값 파일에 싣는 낱말의 최대 글자 수
NAME_LIMIT = 150                 # 특약 이름 칸의 최대 글자 수(이름이 아닌 문장이 이름 칸에 들어간 것을 잡는다)

# 이름 맞춤에만 쓰는 느슨한 키. ID를 만들 때는 쓰지 않는다(ids.rider_lineage_key가 정본).
# ids._ODD_DOTS가 모으지 않는 "∙"(U+2219)도 여기서는 "·"로 모은다. 시트의 "∙" 이름과 사업방법서의 "·" 이름을 잇기 위해서다
_DOTS = re.compile("[·∙ㆍᆞ•‧・･⋅]")
_WS = re.compile(r"\s+")
# 표가 글자로 풀리며 이름 줄에 끼어드는 칸 글자(기간, 나이, 납입주기, 종 구분). 이름을 찾을 때만 지운다
_CELLS = re.compile(
    r"\d+\s*년\s*전기납|\d+\s*년납|\d+\s*세만기|전기납|월납|(?:만\s*)?\d+\s*세\s*[~∼]\s*\d+\s*세|"
    r"\d(?:,\d)*\s*종|기본\s*계약|선택\s*계약|기본|계약|선택|주\s*\d+\)"
)


def fold(text: str) -> str:
    text = unicodedata.normalize("NFKC", str(text))
    return _WS.sub("", _DOTS.sub("·", text)).lower()


def page_key(text: str) -> str:
    """쪽 글자에서 이름을 찾을 때 쓰는 키. 칸 글자를 지우고 빈칸, 가운뎃점을 모은다."""
    return fold(_CELLS.sub(" ", text.replace("·", " ·")))


def name_key(name: str) -> str:
    return fold(_CELLS.sub(" ", name))


def serves(line_kind: str | None, task_kind: str | None) -> bool:
    """줄이나 항목의 종구분이 일감의 종에 적용되는가. 빈 값은 모든 종, "3,7종"은 7종에 적용된다."""
    nums = lambda t: {int(x) for x in re.findall(r"\d+", t or "")}       # noqa: E731
    return not line_kind or bool(nums(line_kind) & nums(task_kind))


# ---------------------------------------------------------------------------
# 이름 잇기
# ---------------------------------------------------------------------------

def load_aliases(paths: Iterable[Path]) -> dict[str, str]:
    """별칭 파일들 → {사업방법서 표기: 시트 원시특약명}. 같은 특약을 문서끼리 다르게 적은 것만 PDF로 확인해 적는다.
    파일 꼴: {"별칭": {"<사업방법서 표기>": "<시트 원시특약명>"}, "근거": {"<사업방법서 표기>": ["<20자 이하 낱말>", ...]}}"""
    out: dict[str, str] = {}
    for p in paths:
        d = json.loads(Path(p).read_text(encoding="utf-8"))
        out.update(d.get("별칭") or {})
    return out


class Linker:
    """원문 이름 → 그 종형의 시트 특약 행. 계보키가 같으면 '계보키', 가운뎃점과 빈칸만 다르면 '느슨', 별칭 파일에 적힌 표기면 '별칭'.
    잇지 못하면 None. 특약ID를 새로 만들지 않는다."""

    def __init__(self, riders: Sequence[Mapping[str, Any]], aliases: Mapping[str, str] | None = None):
        self.by_key = {r["특약계보키"]: r for r in riders}
        self.by_fold: dict[str, list[Mapping[str, Any]]] = {}
        for r in riders:
            self.by_fold.setdefault(fold(ids.strip_dividend(r["원시특약명"])), []).append(r)
        mains = [r for r in riders if r.get("담보구분") == "주계약"]
        self.main = mains[0] if len(mains) == 1 else None      # 결합 제약의 "주계약"이 가리키는 시트 행
        self.aliases = {fold(ids.strip_dividend(k)): fold(ids.strip_dividend(v)) for k, v in (aliases or {}).items()}

    def link(self, name: str) -> tuple[Mapping[str, Any] | None, str]:
        r = self.by_key.get(ids.rider_lineage_key(name))
        if r:
            return r, "계보키"
        hit = self.by_fold.get(fold(ids.strip_dividend(name)), [])
        if len(hit) == 1:
            return hit[0], "느슨"
        alias = self.aliases.get(fold(ids.strip_dividend(name)))
        if alias and len(self.by_fold.get(alias, [])) == 1:
            return self.by_fold[alias][0], "별칭"
        return None, "여럿" if hit else "못이음"

    def link_rider(self, name: str) -> Mapping[str, Any] | None:
        """결합 제약 행을 만들 때 쓰는 잇기. "주계약"은 그 종형의 담보구분 주계약 행이다(삼성화재는 이름이 "상해 사망")."""
        if name == MAIN_NAME:
            return self.main
        return self.link(name)[0]


def linkers(riders: Iterable[Mapping[str, Any]], aliases: Mapping[str, str] | None = None) -> Callable[[str], Linker]:
    """종형ID → Linker. 시트(또는 사본)의 sys_특약 행에서 만든다."""
    by_variant: dict[str, list[Mapping[str, Any]]] = collections.defaultdict(list)
    for r in riders:
        by_variant[r["종형ID"]].append(r)
    cache: dict[str, Linker] = {}

    def of(vid: str) -> Linker:
        if vid not in cache:
            cache[vid] = Linker(by_variant.get(vid, []), aliases)
        return cache[vid]
    return of


# ---------------------------------------------------------------------------
# 값 파일
# ---------------------------------------------------------------------------

def read_lines(path: Path) -> list[dict[str, Any]]:
    return [json.loads(x) for x in Path(path).read_text(encoding="utf-8").splitlines() if x.strip()]


def final_value(line: Mapping[str, Any], readers: Sequence[str] = READERS) -> dict[str, Any] | None:
    """판정이 끝난 값. 확정이면 값이 있는 첫 판독자의 값, 판독자 이름이면 그 값, 수정이면 판정값. 그 밖은 None."""
    verdict = line.get("판정")
    if verdict == CONFIRMED:
        return next((line[n] for n in readers if isinstance(line.get(n), dict)), None)
    if verdict in readers:
        return line.get(verdict) if isinstance(line.get(verdict), dict) else None
    if verdict == FIX:
        return line.get("판정값") if isinstance(line.get("판정값"), dict) else None
    return None


_NAME_KEYS = ("원시특약명", "기준", "대상")
_ID_KEYS = ("종형ID", "특약계보키", "공시상품코드", "사업방법서해시")
_ID_TEXT = re.compile(r"^[A-Za-z0-9_]{1,60}$")


def plain_problems(line: Mapping[str, Any], where: str = "") -> list[str]:
    """값 파일 한 줄에 원문 문장이 들어가지 않았는지 기계로 본다. 특약 이름 칸(원시특약명, 기준, 대상)의 글자는 이름이라 길어도 되지만
    NAME_LIMIT를 넘으면 안 되고, ID 칸(종형ID, 특약계보키, 공시상품코드, 사업방법서해시)은 영문, 숫자, 밑줄만, 그 밖의 글자는 모두
    WORD_LIMIT 이하여야 한다. 판정사유와 모름 이유 칸은 싣지 않는다."""
    out: list[str] = []

    def walk(value: Any, path: str, slot: str) -> None:
        if isinstance(value, dict):
            for k, v in value.items():
                if k in ("판정사유", "이유"):
                    out.append(f"{where}{path}.{k}: 사유 문장 칸은 값 파일에 싣지 않음")
                    continue
                walk(v, f"{path}.{k}", "이름" if k in _NAME_KEYS else "ID" if k in _ID_KEYS else "")
        elif isinstance(value, list):
            for i, v in enumerate(value):
                walk(v, f"{path}[{i}]", slot)
        elif isinstance(value, str):
            if slot == "ID":
                if not _ID_TEXT.match(value):
                    out.append(f"{where}{path}: ID 칸에 영문, 숫자, 밑줄 밖의 글자")
                return
            limit = NAME_LIMIT if slot == "이름" else WORD_LIMIT
            if len(value) > limit:
                out.append(f"{where}{path}: {len(value)}자(한도 {limit}자)")
    walk(dict(line), "", "")
    return out


# ---------------------------------------------------------------------------
# 행 만들기
# ---------------------------------------------------------------------------

@dataclass
class Built:
    rows: dict[str, list[dict[str, Any]]] = field(default_factory=lambda: {CONDITION_TAB: [], CONSTRAINT_TAB: [], AMOUNT_KEY: []})
    held: list[dict[str, Any]] = field(default_factory=list)     # 행을 만들지 않은(또는 일부 조건만 담은) 항목. 종형마다 한 줄
    notes: list[str] = field(default_factory=list)


def _hold(out: Built, vid: str, line: Mapping[str, Any], kind: str, why: str, **extra: Any) -> None:
    out.held.append({"종형ID": vid, "일감": line.get("일감"),
                     "열쇠": line.get("특약계보키") or line.get("번호") or line.get("원시특약명"),
                     "보류유형": kind, "까닭": why, **extra})


def _hold_kind(kind: str, multi_b: bool, multi_t: bool) -> str:
    """스키마로 담기지 않아 보류하는 항목의 구분."""
    if kind in ("선행가입", "동시가입", "최대연동", "동일금액") and (multi_b or multi_t):
        return "하나이상묶음"
    return {"합산비율한도": "합산비율한도", "가입단위": "가입단위", "종한정": "종한정", "기간연동": "기간연동"}.get(kind, "기타")


def sex_limits(constraint_lines: Iterable[Mapping[str, Any]], linker_of: Callable[[str], Linker],
               readers: Sequence[str] = READERS) -> dict[tuple[str, str], str]:
    """판정이 끝난 성별한정 항목 → {(종형ID, 특약계보키): "M"|"F"}. 일감의 종에 적용되지 않는 항목은 뺀다."""
    out: dict[tuple[str, str], str] = {}
    for line in constraint_lines:
        value = final_value(line, readers)
        if not value or value.get("제외") or value.get("유형") != "성별한정" or not serves(value.get("종구분"), line.get("종구분")):
            continue
        sex = {"여자": "F", "남자": "M"}.get(value.get("성별") or "")
        if not sex:
            continue
        for vid in line["종형ID"]:
            lk = linker_of(vid)
            for n in value.get("대상") or []:
                r, _ = lk.link(n)
                if r:
                    out[(vid, r["특약계보키"])] = sex
    return out


def age_rows(lines: Iterable[Mapping[str, Any]], linker_of: Callable[[str], Linker],
             limits: Mapping[tuple[str, str], str] | None = None, readers: Sequence[str] = READERS,
             out: Built | None = None) -> Built:
    """가입나이 값 파일의 줄 → sys_가입조건 특약 행. 종형마다 이름을 다시 잇는다(종형마다 특약ID가 다르다)."""
    out = out or Built()
    limits = limits or {}
    for line in lines:
        value = final_value(line, readers)
        for vid in line["종형ID"]:
            if value is None:
                _hold(out, vid, line, "판정", f"판정이 끝나지 않음(판정 '{line.get('판정') or ''}')")
                continue
            if value.get("제외"):
                _hold(out, vid, line, "판정제외", str(value["제외"]))
                continue
            lk = linker_of(vid)
            r = lk.by_key.get(line.get("특약계보키") or "")
            if r is None:
                r, _ = lk.link(line.get("원시특약명") or "")
            if r is None:
                _hold(out, vid, line, "이름잇기", "시트의 그 종형 특약과 잇지 못함")
                continue
            if value.get("종제외"):
                _hold(out, vid, line, "종한정", "일감의 종에는 가입할 수 없다고 주석에 적힘(결합 제약 가입불가로 담음)")
                continue
            if r.get("담보구분") == "주계약":
                continue        # 주계약 가입나이는 주계약 가입조건 적재가 쓴다
            if value.get("한도"):
                _hold(out, vid, line, "나이구간한도", "가입금액 한도는 행으로 만들지 않음(나이 구간 나누기 미지원). 가입나이 행만 만듦")
            limit = limits.get((vid, r["특약계보키"]))
            for x in value.get("줄") or []:
                if not serves(x.get("종구분"), line.get("종구분")):
                    continue
                sex = {"남자": "M", "여자": "F"}.get(x.get("성별") or "", "")
                if limit and sex and sex != limit:
                    _hold(out, vid, line, "성별한정충돌", "표의 성별 줄이 성별한정과 다름", 성별=sex)
                    continue
                sex = sex or limit or ""
                term, pay = ids.normalize(x["보험기간"]), ids.normalize(x["납입기간"])
                out.rows[CONDITION_TAB].append({
                    "조건행ID": ids.condition_id(vid, term, pay, r["특약ID"], sex, f"{x['최저나이']}-{x['최고나이']}"),
                    "종형ID": vid, "특약ID": r["특약ID"], "보험기간구분": term, "납입기간구분": pay, "성별": sex or None,
                    "최저가입나이": x["최저나이"], "최고가입나이": x["최고나이"], "구간최대가입금액만원": None})
    return out


def group_key(line: Mapping[str, Any]) -> str:
    return f"{line.get('일감')}{line.get('번호')}"


def evidence(line: Mapping[str, Any], value: Mapping[str, Any]) -> str:
    """결합 제약 행의 근거문구: "사업방법서 116쪽 (26)"과 판정값의 근거표시."""
    text = f"{MARK} {value.get('쪽')}쪽 {line.get('번호')}"
    mark = value.get("근거표시")
    return f"{text}: {mark}" if mark else text


def constraint_rows(lines: Iterable[Mapping[str, Any]], linker_of: Callable[[str], Linker],
                    readers: Sequence[str] = READERS, out: Built | None = None) -> Built:
    """결합제약 값 파일의 줄 → sys_결합제약 행과 sys_특약 금액 열 채움."""
    out = out or Built()
    for line in lines:
        value = final_value(line, readers)
        for vid in line["종형ID"]:
            if value is None:
                _hold(out, vid, line, "판정", f"판정이 끝나지 않음(판정 '{line.get('판정') or ''}')")
                continue
            if value.get("제외") or value.get("제약아님"):
                _hold(out, vid, line, "판정제외", str(value.get("제외") or "제약아님"))
                continue
            _item(out, vid, line, value, linker_of(vid))
    return out


def _item(out: Built, vid: str, line: Mapping[str, Any], it: Mapping[str, Any], lk: Linker) -> None:
    kind = it.get("유형")
    base = [lk.link_rider(n) for n in it.get("기준") or []]
    tgt = [lk.link_rider(n) for n in it.get("대상") or []]
    if any(x is None for x in base + tgt):
        _hold(out, vid, line, "이름잇기", "이름을 잇지 못함", 유형=kind)
        return
    text = evidence(line, it)
    rows = out.rows[CONSTRAINT_TAB]

    def put(b: Mapping[str, Any], t: Mapping[str, Any], k: str, num: Any = None, unit: str | None = None,
            key: str | None = None) -> None:
        rows.append({"제약ID": ids.constraint_id(vid, b["특약ID"], t["특약ID"], k), "종형ID": vid,
                     "기준특약ID": b["특약ID"], "대상특약ID": t["특약ID"], "제약유형": k,
                     "제약수치": num, "제약단위": unit, "근거문구": text, "제약묶음키": key})

    if kind in ("종한정", "가입불가"):
        # 종한정: 종구분에 적힌 종에서만 가입한다. 일감의 종이 거기 없으면 그 종형에서는 가입불가
        if kind == "종한정" and serves(it.get("종구분"), line.get("종구분")):
            return
        if lk.main is None:
            _hold(out, vid, line, "이름잇기", "주계약 행을 찾지 못함", 유형=kind)
            return
        for t in tgt:
            put(lk.main, t, "가입불가")
        return
    if not serves(it.get("종구분"), line.get("종구분")):
        _hold(out, vid, line, "다른종에만적용", "항목이 일감의 종에는 적용되지 않음", 유형=kind)
        return
    or_b = len(base) > 1 and it.get("기준결합") in ("하나이상", "합계")
    or_t = len(tgt) > 1 and it.get("대상결합") in ("하나이상", "합계")
    group = group_key(line)

    def hold(why: str, hk: str | None = None) -> None:
        _hold(out, vid, line, hk or _hold_kind(kind, or_b, or_t), why, 유형=kind)

    if it.get("기간동일") and kind in ("선행가입", "동시가입", "동일금액"):
        hold("동일한 보험기간 및 납입기간 조건은 담을 열이 없음(행은 만듦)", "기간동일")
    if kind == "선행가입":
        # 기준이 "하나이상" 묶음이면 같은 대상, 같은 묶음키의 행 가운데 하나만 충족하면 된다
        for b in base:
            for t in tgt:
                put(b, t, "선행가입", key=group if or_b else None)
    elif kind == "동시가입":
        # 두 방향 의무부가. 받는 쪽이 "하나이상" 묶음이면 방향마다 묶음키를 따로 둔다(planning.md sys_결합제약)
        for b in base:
            for t in tgt:
                put(b, t, "의무부가", key=f"{group}>" if or_t else None)
        for t in tgt:
            for b in base:
                put(t, b, "의무부가", key=f"{group}<" if or_b else None)
    elif kind in ("합산비율한도", "합산연동"):
        if it.get("수치") is None or it.get("단위") not in ("비율", None, ""):
            hold("합산 비율 수치가 없음", "합산비율한도")
        else:
            for b in base:
                for t in tgt:
                    put(b, t, "합산연동", float(it["수치"]), "비율", key=group)
    elif kind == "배타선택":
        members = base + tgt
        for x in members:
            for y in members:
                if x is not y and x["특약ID"] != y["특약ID"]:
                    put(x, y, "배타선택")
    elif kind == "최대연동" and not or_b:
        unit = it.get("단위") or None
        if it.get("수치") is not None and unit is None:
            hold("수치는 있는데 단위가 없음")
            return
        for b in base:
            for t in tgt:
                put(b, t, "최대연동", it.get("수치"), unit)
    elif kind == "동일금액" and not or_b and not or_t:
        for b in base:
            for t in tgt:
                put(b, t, "의무부가")
                put(t, b, "의무부가")
                put(b, t, "최대연동", 1.0, "비율")
                put(t, b, "최대연동", 1.0, "비율")
    elif kind in ("금액고정", "최저금액", "최고금액") and it.get("단위") == "만원" and it.get("수치") is not None:
        for t in tgt:
            lo = float(it["수치"]) if kind in ("금액고정", "최저금액") else None
            hi = float(it["수치"]) if kind in ("금액고정", "최고금액") else None
            out.rows[AMOUNT_KEY].append({"종형ID": vid, "특약ID": t["특약ID"], "최소가입금액만원": lo,
                                         "최대가입금액만원": hi, "가입단위만원": None, "근거": text})
    elif kind == "가입단위" and it.get("단위") == "만원" and it.get("수치") is not None:
        for t in tgt:
            out.rows[AMOUNT_KEY].append({"종형ID": vid, "특약ID": t["특약ID"], "최소가입금액만원": None,
                                         "최대가입금액만원": None, "가입단위만원": float(it["수치"]), "근거": text})
    elif kind == "성별한정":
        pass            # 가입나이 행의 성별로 넣는다(sex_limits)
    else:
        hold("지금 스키마로 담기지 않음")


def _settle(out: Built) -> None:
    """같은 ID의 행: 내용까지 같으면 하나만 남기고, 내용이 다르면 모두 빼고 보류로 남긴다(ids.py를 고치지 않는다)."""
    for tab, key in ((CONDITION_TAB, "조건행ID"), (CONSTRAINT_TAB, "제약ID")):
        groups: dict[str, list[dict[str, Any]]] = collections.defaultdict(list)
        for r in out.rows[tab]:
            groups[r[key]].append(r)
        kept = []
        for rid, rows in groups.items():
            # 근거문구만 다른 행(두 항목이 같은 제약을 말함)은 하나로 모으고 근거문구를 잇는다
            distinct = {json.dumps({k: v for k, v in r.items() if k != "근거문구"}, ensure_ascii=False, sort_keys=True)
                        for r in rows}
            if len(distinct) == 1:
                texts = list(dict.fromkeys(r["근거문구"] for r in rows if r.get("근거문구")))
                kept.append({**rows[0], **({"근거문구": "; ".join(texts)} if texts else {})})
                continue
            r = rows[0]
            out.held.append({"종형ID": r["종형ID"], "일감": None, "열쇠": rid, "보류유형": "ID겹침",
                             "까닭": f"{tab}: 같은 ID의 행이 서로 다른 내용으로 {len(rows)}번 필요함(묶음이나 수치가 다름)",
                             "내용": [{k: x.get(k) for k in ("기준특약ID", "대상특약ID", "제약유형", "제약수치", "제약묶음키",
                                                              "특약ID", "보험기간구분", "납입기간구분", "성별")
                                       if k in x} for x in rows]})
        out.rows[tab] = sorted(kept, key=lambda r: (r["종형ID"], r[key]))
    # 금액 열: 특약마다 칸을 모은다. 같은 칸에 다른 값이 오면 그 특약의 채움을 빼고 보류
    merged: dict[str, dict[str, Any]] = {}
    clash: set[str] = set()
    for r in out.rows[AMOUNT_KEY]:
        m = merged.setdefault(r["특약ID"], {"종형ID": r["종형ID"], "특약ID": r["특약ID"], **{c: None for c in AMOUNT_COLUMNS},
                                            "근거": []})
        for c in AMOUNT_COLUMNS:
            if r.get(c) is None:
                continue
            if m[c] is not None and m[c] != r[c]:
                clash.add(r["특약ID"])
            m[c] = r[c]
        m["근거"] = sorted(set(m["근거"]) | {r["근거"]})
    for rid in sorted(clash):
        out.held.append({"종형ID": merged[rid]["종형ID"], "일감": None, "열쇠": rid, "보류유형": "금액겹침",
                         "까닭": "같은 특약의 같은 금액 칸에 다른 값이 둘 이상 나옴"})
    out.rows[AMOUNT_KEY] = sorted((m for k, m in merged.items() if k not in clash), key=lambda m: m["특약ID"])


def build(condition_lines: Sequence[Mapping[str, Any]], constraint_lines: Sequence[Mapping[str, Any]],
          linker_of: Callable[[str], Linker], readers: Sequence[str] = READERS) -> Built:
    """값 파일 두 종류의 줄로 행을 만든다. 결합 제약의 성별한정을 먼저 모아 가입나이 행의 성별에 넣는다."""
    out = Built()
    limits = sex_limits(constraint_lines, linker_of, readers)
    age_rows(condition_lines, linker_of, limits, readers, out)
    constraint_rows(constraint_lines, linker_of, readers, out)
    _settle(out)
    return out


def held_summary(held: Iterable[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """종형마다 한 줄인 보류 목록을 (일감, 열쇠, 보류유형, 까닭)마다 한 줄로 줄이고 종형 수를 센다."""
    groups: dict[tuple, dict[str, Any]] = {}
    for h in held:
        key = (str(h.get("일감")), str(h.get("열쇠")), str(h.get("보류유형")), str(h.get("까닭")), str(h.get("유형", "")))
        g = groups.setdefault(key, {"일감": h.get("일감"), "열쇠": h.get("열쇠"), "보류유형": h.get("보류유형"),
                                    "까닭": h.get("까닭"), **({"유형": h["유형"]} if h.get("유형") else {}), "종형수": 0})
        g["종형수"] += 1
    return sorted(groups.values(), key=lambda g: (str(g["일감"]), str(g["열쇠"]), str(g["보류유형"])))


def is_marked(row: Mapping[str, Any]) -> bool:
    """이 경로가 쓴 결합 제약 행인가(근거문구가 "사업방법서 N쪽 "으로 시작)."""
    return bool(_MARK_TEXT.match(str(row.get("근거문구") or "")))
