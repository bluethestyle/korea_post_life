"""화면과 문장에 적는 종형 이름(표시 종형명).

공시 종형명을 그대로 적으면 같은 말이 두 번 나오고 길어서 유형 코드 말고는 구분되지 않는 회사가 있다(2026-12-02 8개사 시험 빌드).
  현대해상 "1종(표준형(간편맞춤고지)) 2형(납입면제미적용형) 간편맞춤고지(3.2.2.5)"   → "간편맞춤고지(3.2.2.5)"
  메리츠화재 "통합간편심사형 2형(해약환급금미지급형(납입후50%)) 1종(보험료 납입면제 미적용형) 325간편심사형" → "325간편심사형"
규칙(short_kind): 종형명을 괄호 밖의 띄어쓰기로 나눈 낱말이 둘 이상이고, 마지막 낱말에 간편심사 유형 표기(숫자 셋 이상을 이은
"3.2.2.5", "325", "3.10.5")와 글자 이름이 함께 있으며, 그 글자 이름이 앞 낱말의 글자와 네 글자 이상 겹치면(같은 이름의 반복)
마지막 낱말만 쓴다. 같은 회사의 다른 종형과 이름이 겹치게 되면 줄이지 않는다(kind_name).
줄이지 않는 경우: "7종(해약환급금 미지급형) 355·5"(마지막 낱말에 글자 이름이 없다), "간편가입형(1년)"(낱말이 하나),
"3종 2형(간편고지형 3.5.5)"(앞 낱말과 겹치는 글자가 없다). 우체국, 한화생명, 삼성화재의 종형명은 하나도 줄지 않는다(시험).
공시 종형명(sys_상품종형.종형명)은 바꾸지 않는다. 이 이름은 화면 자료를 만들 때만 쓴다.

종 구분이 없는 상품의 종형명은 "단일"이라 문장에 "우체국 단일"처럼 적으면 어느 상품인지 알 수 없다. 영업 인사이트 문장과 사유 글에
적는 이름(phrase_kind)은 이런 종형만 상품 이름(single_name: 공시상품명에서 "무배당", 괄호 안 글, 회사명 머리를 뗀 것)으로 적는다
(2026-12-14 상해보험 기준 종형을 올리며 더함. 우체국 에버리치상해보험, 안전벨트보험과 교보생명, 메리츠화재 상해 상품이 "단일"이다).
종형명이 고른 보장종목 이름뿐인 상품(우체국 내가만든희망보험 2504의 "질병·생활·상해")도 종형명만 적으면 담보의 원인처럼 읽히므로 상품
이름 뒤 괄호에 종형명을 적는다("내가만든희망보험 2504(질병·생활·상해)". 2026-12-24).

종형명이 대괄호로 적은 선택 사항뿐인 종형(미래에셋생명 M-케어 건강보험 일반심사의 "[기본형] [특약유형S]")은 심사 유형이 드러나지 않아
앞에 심사 유형을 적는다("일반심사형 [기본형] [특약유형S]". option_only). 같은 회사의 간편심사 종형은 공시 종형명이
"간편고지형(2) [기본형] [특약유형S]"처럼 심사 유형을 앞에 적으므로 같은 형식이 된다(2026-12-29 권고로 정함, 실무자 미확인).
"""
from __future__ import annotations

import re
from .model import Data

CODE = re.compile(r"\d(?:[.·]?\d){2,}")       # 간편심사 유형 표기(3.2.2.5, 325, 3.10.5, 355·5)
OVERLAP = 4                                     # 앞 낱말과 이만큼 겹치면 같은 이름의 반복으로 본다
_OPEN, _CLOSE = "([", ")]"


def words(name: str) -> list[str]:
    """괄호(소괄호와 대괄호) 밖의 띄어쓰기로 나눈 낱말."""
    out, cur, depth = [], [], 0
    for ch in name:
        if ch in _OPEN:
            depth += 1
        elif ch in _CLOSE:
            depth = max(0, depth - 1)
        if ch.isspace() and depth == 0:
            if cur:
                out.append("".join(cur))
            cur = []
            continue
        cur.append(ch)
    if cur:
        out.append("".join(cur))
    return out


def _letters(word: str) -> str:
    """낱말에서 숫자, 괄호, 문장 부호, 띄어쓰기를 뺀 글자."""
    return re.sub(r"[\d\s.·,()\[\]%/]", "", word)


def _overlap(a: str, b: str) -> int:
    """두 글자열에 함께 든 가장 긴 연속 글자의 길이."""
    best = 0
    for i in range(len(a)):
        for j in range(i + best + 1, len(a) + 1):
            if a[i:j] in b:
                best = j - i
            else:
                break
    return best


def short_kind(name: str) -> str | None:
    """반복을 뺀 짧은 종형명(마지막 낱말). 규칙에 맞지 않으면 None."""
    ws = words(str(name or ""))
    if len(ws) < 2:
        return None
    last = ws[-1]
    letters = _letters(last)
    if not CODE.search(last) or len(letters) < 2:
        return None
    if not any(_overlap(letters, _letters(w)) >= OVERLAP for w in ws[:-1]):
        return None
    return last


def option_only(name: str) -> bool:
    """종형명이 대괄호로 적은 선택 사항뿐인지("[기본형] [특약유형S]"). 대괄호 밖에 글자가 있으면("1종(일반가입)[순수형]") 거짓이다."""
    ws = words(str(name or ""))
    return bool(ws) and all(re.fullmatch(r"(?:\[[^\[\]]*\])+", w) for w in ws)


SINGLE_KIND = "단일"
EPOST_HEAD = "우체국"                 # 우체국 상품명 앞의 회사명 머리("우체국안전벨트보험")


def single_name(data: Data, vid: str) -> str:
    """종 구분이 없는 상품의 이름: 공시상품명에서 "무배당"과 괄호 안 글을 빼고, 회사명이나 그 앞부분과 같은 낱말("메리츠")과
    우체국 상품명 앞의 "우체국"을 뗀 것. "무배당 에버리치상해보험 2504" → "에버리치상해보험 2504",
    "교보일잘러케어보험(무배당)" → "교보일잘러케어보험", "무배당 메리츠 상해안심보험2610" → "상해안심보험2610"."""
    v = data.variants.get(vid) or {}
    product = re.sub(r"\([^()]*\)", "", str(v.get("공시상품명") or ""))
    org = str(data.org_name(v.get("기관코드")) or "")
    out = []
    for w in product.split():
        if w == "무배당" or (org and org.startswith(w)):
            continue
        if v.get("기관코드") == "EPOST" and w.startswith(EPOST_HEAD) and len(w) > len(EPOST_HEAD):
            w = w[len(EPOST_HEAD):]
        out.append(w)
    return " ".join(out) or str(v.get("공시상품명") or vid)


# 보장종목 이름만 가운뎃점으로 이은 종형명("질병", "질병·생활", "질병·생활·상해")
COVER_KIND = re.compile(r"(?:질병|생활|상해)(?:·(?:질병|생활|상해))*")


def names_product(data: Data, vid: str) -> bool:
    """문장에 적는 종형 이름(phrase_kind)에 상품 이름이 들어 있는지(종형명이 "단일"이거나 보장종목 이름뿐인 종형)."""
    kind = str((data.variants.get(vid) or {}).get("종형명") or "").strip()
    return kind == SINGLE_KIND or COVER_KIND.fullmatch(kind) is not None


def phrase_kind(data: Data, vid: str) -> str:
    """문장과 사유 글에 적는 종형 이름. 종형명이 "단일"이면 상품 이름(single_name), 보장종목 이름뿐이면 "상품 이름(종형명)", 아니면
    kind_name 이다."""
    v = data.variants.get(vid) or {}
    kind = str(v.get("종형명") or "").strip()
    if kind == SINGLE_KIND:
        return single_name(data, vid)
    if COVER_KIND.fullmatch(kind):
        return f"{single_name(data, vid)}({kind})"
    return kind_name(data, vid)


def kind_name(data: Data, vid: str) -> str:
    """화면과 문장에 적는 종형 이름. 반복이 없으면 공시 종형명 그대로다(대괄호로 적은 선택 사항뿐이면 앞에 심사 유형을 적는다.
    option_only). 줄인 이름이 같은 회사의 다른 종형의 이름(줄인 것이든 아니든)과 같으면 줄이지 않는다."""
    v = data.variants.get(vid) or {}
    raw = str(v.get("종형명") or vid)
    short = short_kind(raw)
    if short is None:
        return f"{v['심사유형']}형 {raw}" if v.get("심사유형") and option_only(raw) else raw
    org = v.get("기관코드")
    for other, x in data.variants.items():
        if other == vid or x.get("기관코드") != org:
            continue
        name = str(x.get("종형명") or other)
        if short in (name, short_kind(name)):
            return raw
    return short
