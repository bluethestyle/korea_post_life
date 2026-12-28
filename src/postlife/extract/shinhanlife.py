"""신한라이프 요약서의 기계 검사 규칙. LifeLayout.start_names가 켜진 형식만 쓴다(nhlife.with_starts가 추출 단위에 PieceView.shinhan을 켠다).

면책 날수의 근거(defined_starts)

이 회사도 NH농협생명처럼 표 안에 면책 날수를 적지 않고 특약의 풀이 문단이나 표 앞 문단에서 보장개시일의 이름과 날수를 정한다. 적는 형식이
달라 읽는 규칙을 따로 둔다.

- 이름을 따옴표로 묶는다(“가나보장개시일”). 대상 둘을 따옴표로 따로 묶고 보장개시일을 뒤에 한 번만 적기도 하고(“가나” 및 “다라 마바” 보장개시일),
  이름 안에 대괄호가 있기도 하다(“가나[다]라마보장개시일”).
- 계약일 바로 뒤에 부활한 날을 대괄호로 함께 적는다. 갱신형 특약은 "최초계약의 계약일부터"로 적는다.
- "N일이 지난날의 다음 날"이 대부분이고 한 특약만 "N일이 되는 날의 다음날"로 적는다(요약서 427쪽). 둘 다 N일로 읽는다.
- 연장형 계약의 보장개시일(전환일)과 부활한 계약의 날수(부활일부터 센 날수)는 읽지 않는다. 계약일부터 세는 문장만 본다.

찾은 이름과 날수는 PieceView.starts에 붙고, 기계 검사(reader_rows._check_defined_wait)가 판독 값의 이름과 날수를 이 짝과 대조한다. 이름
없는 "보장개시일 이후"인 세부보장에 같은 특약의 다른 날수를 적은 값은 그 이름이 지급사유에 없어 통과하지 않는다. 풀이 문단에 날수가 없는
특약(443쪽, 446쪽)은 빈 튜플이라 어떤 날수도 통과하지 않는다.

지급금액 칸의 표기(reader_rows의 숫자 검사와 빠진 값 표시가 부른다)

- 비율을 "1.0%"로 적은 칸이 있다(percent_in). 기본 검사는 "1%"와 "1.0%"를 다른 글자로 본다.
- 대상이나 간병인 사용금액마다 비율이 다른 칸은 비율마다 감액 뒤 비율을 따로 적는다("1% … 0.5%", "0.6% … 0.3%"). 금액 없는 급부의 감액은
  보험금에 대한 비율(50%)로 적는데 그 숫자가 칸에 없으므로 짝을 계산해 확인한다(paired_cut).
- "1일 1회에 한함"은 한도 칸에 적지 않는 말이다(without_daily).
- 감액이 "N년 미만에 재해 이외의 원인으로" 생긴 지급사유에만 걸리는 칸이 많다(CUT_OTHER_CAUSE).
"""
from __future__ import annotations

import re
from typing import Any, Mapping, Sequence

from . import table_rules

_OPEN, _CLOSE = "[“\"]", "[”\"]"
_START = re.compile(
    "(?:"
    rf"{_OPEN}(?P<one>[가-힣]+(?: [가-힣]+)*){_CLOSE}\s*및\s*{_OPEN}(?P<two>[가-힣]+(?: [가-힣]+)*){_CLOSE}\s*보장개시일"
    rf"|{_OPEN}(?P<quoted>[가-힣]+(?:\[[가-힣]+\][가-힣]*)?보장개시일){_CLOSE}"
    r"|(?<![가-힣”\"\]])(?P<bare>[가-힣]*[가-힣](?<!의)보장개시일)"
    r")\s*(?:은|이란)\s*(?:최초계약의\s*)?(?:보험)?계약일\s*(?:\[부활\(효력회복\)일\]\s*)?부터\s*"
    r"그\s*날을\s*포함하여\s*(?P<n>\d+)\s*(?P<unit>일|개월|년)이\s*(?:지난|되는)\s*날의\s*다음\s*날")


def defined_starts(notes: Sequence[str]) -> tuple[tuple[str, int], ...]:
    """풀이 문단들이 정한 (보장개시일 이름, 계약일부터의 날수). 한 이름에 날수가 둘 이상이면 넣지 않는다.

    대상 둘을 함께 정한 문장은 원문대로 이은 이름("가나 및 다라 마바 보장개시일") 하나로 넣는다. 지급사유도 같은 표기로 가리킨다."""
    found: dict[str, set[int]] = {}
    for note in notes:
        for m in _START.finditer(note or ""):
            name = m["quoted"] or m["bare"] or f"{m['one']} 및 {m['two']} 보장개시일"
            found.setdefault(name, set()).add(table_rules._days(int(m["n"]), m["unit"]))
    return tuple(sorted((name, next(iter(days))) for name, days in found.items() if len(days) == 1))


_PERCENT = re.compile(r"(?<![\d.])(\d+(?:\.\d+)?)\s*%")
_CUT_PAIR = re.compile(r"가입금액의(?P<full>\d+(?:\.\d+)?)%\(다만,[^()]*?계약일부터(?P<n>\d+)(?P<unit>년|개월|일)미만에[^()%]*가입금액의"
                       r"(?P<cut>\d+(?:\.\d+)?)%[”“\"]?를지급함\)")
_DAILY = re.compile(r"1일1회(?:에한함)?")
CUT_OTHER_CAUSE = re.compile(r"미만에재해이외의원인으로")        # 빈칸을 뗀 지급금액 칸에서


def percent_in(value: float, texts: Sequence[str]) -> bool:
    """그 비율이 글자에 있는가. "1.0%"와 1을 같은 값으로 본다."""
    return any(float(x) == float(value) for t in texts for x in _PERCENT.findall(t or ""))


def paired_cut(c: Mapping[str, Any], amount: str) -> bool:
    """감액 항목(보험금에 대한 비율)이 지급금액 칸의 비율마다 적힌 감액 뒤 비율과 맞는가.

    칸의 모든 비율이 "가입금액의 A%(다만, … 계약일부터 N년 미만에 … 가입금액의 B%를 지급함)" 짝이고, 짝마다 기간이 감액 항목의 기간과 같고
    B÷A가 감액 항목의 비율일 때만 참이다. 짝을 이루지 않은 비율이 하나라도 남으면(일부 대상만 감액) 거짓이다."""
    if c.get("값기준") != "보험금":
        return False
    flat = re.sub(r"\s", "", amount or "")
    pairs = list(_CUT_PAIR.finditer(flat))
    return bool(pairs) and not _PERCENT.search(_CUT_PAIR.sub("", flat)) and all(
        (int(m["n"]), m["unit"]) == (c.get("기간"), c.get("단위"))
        and abs(float(m["cut"]) / float(m["full"]) * 100 - float(c["값"])) < 0.01 for m in pairs)


def without_daily(flat: str) -> str:
    """빈칸을 뗀 글에서 "1일 1회(에 한함)"를 뗀 글. 한도를 가리키는 다른 말("연간 20회에 한함")은 남는다."""
    return _DAILY.sub("", flat)
