"""간편고지약칭이 네 자리인 간편심사 유형(현대해상 간편맞춤고지의 "3.2.5.5")의 해석과 세 자리 유형과의 대응.

해석(2026-12-02 실무자 답으로 확인): 네 자리 "3.N.M.5"는 "최근 3개월 소견, N년 이내 입원, M년 이내 수술, 5년 이내 중대질병"이다.
둘째 자리가 입원, 셋째 자리가 수술의 고지 기간이다. 종형 표에는 입원과 수술을 합친 고지 기간 열(고지입원수술년수) 하나와 수술 포함
여부 열(고지수술포함여부)만 있어, 네 자리 유형은 그 열이 비거나 한 값으로 줄어 있다. 열을 더하지 않고 약칭에서 읽는다(해석으로 채운 값).

대응: 입원 고지 기간(N)이 0보다 큰 네 자리 유형은 입원 고지 기간이 같은 세 자리 유형 "3.N.5"(소견 개월과 중대질병 년수는 그대로)와
대응하는 유형으로 놓고 비교한다(인수기준 비교, 등급별 대표 고르기, 담보 비교의 대응 종형 고르기). 수술 고지 기간의 차이는 따로 적는다
(실무자 답: "비교하되 차이점 명시 필요"). 입원 고지 기간이 0인 네 자리 유형("3.0.5.5")은 대응하는 세 자리 유형이 없어 따로 둔다.
세 자리 유형과 일반심사는 그대로다(이 모듈은 네 자리 유형만 바꾼다).
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

SIMPLE = "간편심사"
FOUR_PART = re.compile(r"(\d+)\.(\d+)\.(\d+)\.(\d+)")
BASIS = "간편고지약칭 네 자리(필요소견 개월, 입원 년수, 수술 년수, 중대질병 년수)를 해석한 값"


@dataclass(frozen=True)
class Four:
    """네 자리 간편고지약칭의 해석."""
    months: int          # 최근 소견 개월
    hosp: int            # 입원 고지 기간(년)
    surgery: int         # 수술 고지 기간(년). 0이면 수술을 고지하지 않는다
    major: int           # 중대질병 고지 기간(년)


def four_part(variant: dict[str, Any]) -> Four | None:
    """간편심사 종형의 간편고지약칭이 네 자리이면 그 해석, 아니면 None."""
    if variant.get("심사유형") != SIMPLE:
        return None
    m = FOUR_PART.fullmatch(str(variant.get("간편고지약칭") or "").strip())
    return Four(*(int(x) for x in m.groups())) if m else None


def matched_short(variant: dict[str, Any]) -> str | None:
    """네 자리 유형이 대응하는 세 자리 간편고지약칭("3.N.5"). 네 자리가 아니거나 입원 고지 기간이 0이면 None."""
    f = four_part(variant)
    if f is None or f.hosp <= 0:
        return None
    return f"{f.months}.{f.hosp}.{f.major}"


def grade(variant: dict[str, Any]) -> Any:
    """비교에 쓰는 간편고지약칭: 대응하는 세 자리 유형이 있으면 그것, 아니면 종형 표의 값 그대로."""
    return matched_short(variant) or variant.get("간편고지약칭")


def periods(variant: dict[str, Any]) -> tuple[int, int] | None:
    """네 자리 유형의 (입원 고지 기간, 수술 고지 기간). 네 자리가 아니면 None(종형 표의 열을 그대로 쓴다)."""
    f = four_part(variant)
    return None if f is None else (f.hosp, f.surgery)


def period_phrase(hosp: int, surgery: int) -> str | None:
    """입원과 수술 고지 기간을 적는 말: "2년 이내의 입원과 5년 이내의 수술". 둘 다 0이면 None."""
    parts = []
    if hosp > 0:
        parts.append(f"{hosp}년 이내의 입원")
    if surgery > 0:
        parts.append(f"{surgery}년 이내의 수술")
    return "과 ".join(parts) if parts else None


def _josa_eun(word: str) -> str:
    last = word.rstrip()[-1:]
    has = bool(last) and "가" <= last <= "힣" and (ord(last) - 0xAC00) % 28 != 0
    return word + ("은" if has else "는")


def diff_text(org: str, f: Four, home_org: str, home_surgery: set[Any]) -> str:
    """네 자리 유형(타사)과 대응하는 당사 세 자리 유형의 수술 고지 차이 문장.

    home_surgery 는 대응하는 당사 종형들의 고지수술포함여부 값 모음(참이면 입원과 같은 기간의 수술도 고지, 거짓이면 입원만 고지)이다.
    예: "현대해상은 2년 이내 입원과 함께 5년 이내 수술도 고지합니다. 우체국은 2년 이내 입원만 고지합니다." """
    if f.surgery > 0:
        first = f"{_josa_eun(org)} {f.hosp}년 이내 입원과 함께 {f.surgery}년 이내 수술도 고지합니다."
    else:
        first = f"{_josa_eun(org)} {f.hosp}년 이내 입원만 고지하고 수술은 고지하지 않습니다."
    if home_surgery == {False}:
        second = f"{_josa_eun(home_org)} {f.hosp}년 이내 입원만 고지합니다."
    elif home_surgery == {True}:
        second = f"{_josa_eun(home_org)} {f.hosp}년 이내 입원과 수술을 고지합니다."
    elif None in home_surgery:
        second = f"{home_org}의 수술 고지 여부는 자료가 없습니다."
    else:
        second = f"{_josa_eun(home_org)} 종형에 따라 수술 고지 여부가 다릅니다."
    return f"{first} {second}"


def surgery_differs(f: Four, home_surgery: set[Any]) -> bool | None:
    """수술 고지 기간이 당사와 다른지. 당사 값을 모르거나 종형마다 다르면 None."""
    if len(home_surgery) != 1 or None in home_surgery:
        return None
    home = f.hosp if True in home_surgery else 0
    return home != f.surgery
