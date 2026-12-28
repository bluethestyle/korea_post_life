"""생명보험사 상품요약서의 급부 표를 특약 단위 조각으로 자른다.

손해보험사 요약서(tables.py)는 "보장명 | 지급사유 | 지급금액" 표 하나가 쪽을 넘어 이어진다. 생명보험사 요약서는 대부분
꼴이 다르다. 급부 절이 "가. 주계약", "나. 선택특약" 같은 소절로 나뉘고, 특약마다 기준 줄("[기준 : 특약보험가입금액 1,000만원]")과
작은 표 하나, 그 아래 "㈜ 1. …" 풀이 문단이 따로 있다. 작은 표는 이렇게 생겼다(삼성생명).

- 주계약 표는 "급부명 | 지급사유 | 지급금액"이다. 급부명 칸이 세부보장 이름이다.
- 특약 표는 "특약명 | 지급사유 | 지급금액"이다. 특약명 칸은 세부보장 여러 행에 걸쳐 병합되어 있고, 세부보장 이름은
  지급사유 칸 첫머리의 "□ 이름" 줄이다. "□ 이름"만 적힌 행은 묶음 이름이고, 그 아래 행들은 그 이름을 물려받거나
  "- 하위 이름" 줄로 하위 보장을 적는다.
- 지급금액 칸 아래에 "1년이내 | 1년초과", "90일이내 | 1년이내 | 1년초과" 같은 하위 칸이 있다. 하위 칸끼리 옆으로,
  위아래 행끼리 병합되어 있기도 하다.
- 지급사유 칸 첫머리의 "[1종,2종]", 특약명 끝의 "[1,2,3종]"은 그 줄이나 특약이 걸리는 종이다(적용범위로 뗀다).
- 표가 쪽을 넘으면 다음 쪽 표는 머리행이 없고, 특약명 칸이 빠진 채 지급사유 칸부터 시작하기도 한다.

조각의 꼴은 tables.py와 같다(tables.Rider, tables.write_riders). 그래서 scripts/split_pieces.py와 reader_rows가 그대로 읽는다.
값(지급률, 감액, 면책)은 읽지 않는다. 조각과 이름의 뼈대만 낸다.

이 파일은 두 부분이다. 앞부분(pieces)은 PDF 없이 돌아간다. 쪽마다 읽은 "표 밖 글 줄"(Text)과 "표"(Table)의 차례를 받아
조각과 주석을 만든다. 뒷부분(read_events)만 pdfplumber로 표의 선과 글자를 읽는다. 회사마다 다른 것은 LifeLayout에 모았다.
"""
from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field, replace
from functools import partial
from pathlib import Path
from typing import Any, Iterable, Sequence

from . import reader_rows as RR
from . import tables as T

FORMAT = T.FORMAT
UNLABELED = "하위 칸"         # 머리 없는 지급금액 하위 칸의 머리 앞말(LifeLayout.unlabeled의 기본값)


@dataclass(frozen=True)
class Part:
    """급부 절 안의 소절. "가. 주계약", "나. 선택특약"."""
    pattern: re.Pattern         # 소절 제목 줄
    label: str                  # 조각의 구분. 주계약은 "기본계약"이어야 뒤 단계가 담보구분을 주계약으로 적는다
    main: bool                  # 주계약 표의 소절인가(조각의 "주계약" 칸). 고르는 플랜의 소절은 아니다
    rider: str = ""             # 이 소절 표의 특약 이름(급부명 표처럼 특약명 칸이 없는 표). 비우면 하위 제목 줄이 정한다
    named: bool = False         # 제목 줄 자체가 특약 이름이다(교보생명의 "-. 무배당 …특약"). pattern의 group(1)이 이름이다


@dataclass(frozen=True)
class LifeLayout:
    """회사마다 다른 생명보험사 요약서 급부 절의 꼴."""
    name: str
    section_start: re.Pattern               # 급부 절의 시작 줄
    section_end: re.Pattern                 # 급부 절 다음 절의 시작 줄
    section_title: str
    parts: tuple[Part, ...]
    sub_head: re.Pattern | None = None      # 소절 안 하위 제목 줄(특약 이름). group(1)이 이름이다. 예: "① 플러스사망보장플랜"
    rider_words: tuple[str, ...] = ("특약명",)      # 머리행의 이 말 칸은 특약 이름 칸이다
    cover_words: tuple[str, ...] = ("급부명",)      # 머리행의 이 말 칸은 세부보장 이름 칸이다
    reason_word: str = "지급사유"
    amount_word: str = "지급금액"           # 머리행에서 이 말이 든 칸("연간 한도별 지급금액 (…기준)"도 된다)
    cover_mark: re.Pattern = re.compile(r"^□\s*")           # 지급사유 칸에서 세부보장 이름을 여는 표시
    sub_mark: re.Pattern = re.compile(r"^[-–]\s*")          # 묶음 이름 아래 하위 보장 이름을 여는 표시
    base: re.Pattern = re.compile(r"^[\[(（][^\[\]()（）]*(?:기준|가입금액)[^\[\]()（）]*[\])）]$")   # 표 위 기준 줄
    note_start: re.Pattern = re.compile(r"^(?:㈜|주\s*\d*\s*\)|※)")        # 표 아래 풀이 문단의 첫 줄
    footer: re.Pattern = re.compile(r"^-\s*\d+\s*-$")      # 쪽 번호 줄
    top_margin: float = 0.0                 # 이보다 위에 찍힌 표 밖 글자는 읽지 않는다(병합된 칸의 글자가 쪽 위로 넘어가 가려진 것)
    unlabeled: str = UNLABELED               # 머리 없이 세로선으로만 갈린 지급금액 하위 칸의 머리("하위 칸 1", "하위 칸 2")
    amount_more: tuple[str, ...] = ()        # 머리행에서 지급금액 칸으로 보는 다른 말("지급내용", "지급액")
    variant: re.Pattern | None = None        # 한 특약 안에서 계약 단계를 가르는 줄("■ 최초계약"). group(1)을 세부보장의 적용범위로 둔다
    head_tail: re.Pattern | None = None      # 이름 제목 줄(Part.named)이 두 줄로 갈렸을 때 둘째 줄의 형식("(무해약환급금형)")
    repeat_head: bool = False                # 쪽마다 머리행이 다시 나온다. 머리행 아래 첫 행이 앞 쪽 행의 잘린 뒷부분일 수 있다
    row_labels: bool = False                 # 머리 없는 지급금액 하위 칸 둘 가운데 왼쪽 칸이 행마다 기간을 적은 칸이다("…부터 …까지")
    name_cols: bool = False                  # 이름 칸이 세로선으로 다시 갈리면 맨 오른쪽 칸만 세부보장 이름으로 읽는다
    label_col: bool = False                  # 지급사유 칸과 지급금액 칸 사이에 머리 있는 칸("재해골절 등급")이 더 있으면 행마다 금액과 짝짓는다
    # 아래는 NH농협생명 형식을 읽으려고 더한 값이다. 다른 회사는 꺼져 있다
    two_up: bool = False                     # 가로가 세로보다 긴 쪽은 책자 두 쪽을 한 쪽에 모아 찍은 것이다. 왼쪽 단을 다 읽고 오른쪽 단을 읽는다
    kind: re.Pattern | None = None           # 특약 안에서 종을 가르는 줄("-1종(갱신형)(기본형)"). group(1)은 추출 단위의 형, group(2)는 적용범위가 된다
    reason_split: bool = False               # 지급사유 칸 일부 행이 "종이나 형 칸 | 지급사유 칸"으로 갈린다. 왼쪽 칸을 그 행의 적용범위로 읽는다
    item_word: str = ""                      # 지급금액 머리 아래 첫 칸이 이 머리("치료항목")이면 항목마다 금액을 짝짓는다
    headless_cut: bool = False               # 머리행 없이 이어진 표의 첫 행도 앞 쪽 행의 잘린 뒷부분인지 본다(repeat_head와 함께 쓴다)
    line_ends: bool = False                  # 줄 끝 빈칸과 짧게 끝난 줄을 낱말 사이로 읽는다(지급사유, 지급금액, 풀이 문단). 이름 칸은 그대로다
    amount_cells: bool = False               # 지급사유 한 행에 지급금액 칸이 위아래로 여럿이면 칸마다 줄을 나눠 적는다
    note_starts: bool = False                # 면책 날수를 특약마다 풀이 문단이 정한다. 기계 검사가 보장개시일 이름과 날수의 짝으로 대조한다(nhlife.py)
    # 아래는 동양생명 형식을 읽으려고 더한 값이다. 다른 회사는 꺼져 있다
    wide_rows: bool = False                  # 표 왼쪽부터 오른쪽까지 칸 하나인 행("※ 가나병: …")은 급부가 아니라 그 특약의 주석이다
    free_labels: bool = False                # row_labels의 왼쪽 칸에 기간의 말이 없어도("암", "기타피부암 또는 갑상선암") 금액과 짝짓는다
    nested_head: tuple[str, str] = ("", "")  # 지급금액 칸 안에 든 작은 표의 머리("세부보장급부명", "해당지급금액"). 행마다 이름과 금액을 짝짓는다
    reason_head: tuple[str, str] = ("", "")  # 지급사유 칸 안에 든 작은 표의 머리("구분", "세부사항"). 행마다 "구분: 글" 문단으로 적는다
    item_heads: tuple[str, ...] = ()         # 급부명, 지급사유 칸 없이 치료항목마다 한 행인 표의 머리 네 칸(구분, 항목 이름, 지급방식, 지급금액)
    note_box: re.Pattern | None = None       # 풀이 문단 사이에 낀 상자("보험금 지급 예시")의 첫 줄. 글은 풀이 문단으로 읽고 못 읽은 표로 세지 않는다
    inner_heads: bool = False                # 표 가운데에 머리행을 다시 적은 행은 건너뛴다
    side_col: bool = False                   # 이름 칸과 지급사유 칸 사이에 머리 있는 칸("신체부위")이 더 있으면 지급사유 앞에 "머리: 글"로 적는다
    sub_heads: bool = True                   # 지급금액 머리 아래에 기간을 적은 하위 칸 머리 행이 있을 수 있다. 없는 형식에서 끄면 첫 행의 "…경과월수"를 머리로 읽지 않는다
    edge_slack: float = 0.0                  # 가로선 끝이 칸 경계에서 이만큼 모자라도 행 경계로 본다. 0이면 _SNAP
    spaced_ends: bool = False                # line_ends일 때 PDF에 적힌 줄 끝 빈칸만 낱말 사이로 읽고, 줄이 짧게 끝났는지는 보지 않는다
    lead_text: bool = False                  # 특약 제목과 표 사이, 표와 표 사이의 "주)"가 아닌 글도 그 특약의 주석으로 남긴다
    bare_heads: bool = False                 # 표 없이 문장만 있는 특약 제목을 따로 본 행에 남긴다(추출 단위는 만들지 않는다)
    lowest_base: bool = False                # 기준 가입금액마다 표가 되풀이되는 특약에서 가장 낮은 기준의 적용범위를 "최저 기준(…)"으로 적는다
    one_scope: re.Pattern | None = None      # 이 적용범위("남성형", "여성형")끼리 이름과 글이 모두 같은 세부보장은 하나로 적고 적용범위를 이어 적는다
    simple_only: re.Pattern | None = None    # 간편심사형으로 가입할 때만 걸리는 풀이 항목의 첫머리. 주계약 제목에 "간편"이 없는 요약서에서는 뺀다
    note_waits: bool = False                 # 면책 날수와 표에 없는 감액을 특약마다 풀이 문단에서 읽어 기계 검사에 쓴다(dongyang.py)
    # 아래는 메트라이프생명 형식을 읽으려고 더한 값이다. 다른 회사는 꺼져 있다
    amount_heads: re.Pattern | None = None   # 지급금액 머리 아래 하위 칸 머리로 보는 다른 말("제 1 보험기간 (전환나이 전)")
    row_heads: re.Pattern | None = None      # 머리 없는 하위 칸 둘 가운데 왼쪽 칸이 행마다 이 말("1 종 수술")이면 오른쪽 칸의 금액과 짝짓는다
    reason_shared: bool = False              # 지급사유 칸이 "세부보장마다 다른 칸 | 세부보장 여럿에 걸친 칸"으로 갈린다. 오른쪽 칸의 글을 세부보장마다 붙인다
    glyphs: tuple[tuple[str, str], ...] = ()     # 글꼴에만 있는 글자(사용자 정의 영역)와 쪽에 보이는 글자의 짝
    name_clause: re.Pattern | None = None    # 세부보장 이름 끝에 붙은 약관 조항 번호("(제5조)"). 이름에서 뗀다(급부ID의 재료라 조항 번호가 바뀌면 ID가 달라진다)
    house_rules: bool = False                # 풀이 문단의 면책 날수와 기준 줄의 금액을 기계 검사의 기준으로 붙인다(metlife.py)
    # 아래는 미래에셋생명 형식을 읽으려고 더한 값이다. 다른 회사는 꺼져 있다
    page_text: bool = False                  # PDF 본문이 그림이라 글자를 뽑을 수 없다. 따로 확정한 쪽별 글자로 읽는다(miraeasset.py)
    cover_head: re.Pattern | None = None     # 표 위에 세부보장 이름을 적은 줄("◈ 가나보험금"). group(1)이 이름이다(page_text와 함께 쓴다)
    first_contract: bool = False             # 갱신형 표의 지급금액 칸이 최초계약과 갱신계약으로 나뉘면 최초계약 칸만 읽는다(page_text와 함께 쓴다)
    accident_notes: bool = False             # 면책 날수와 재해 예외를 이 회사의 풀이 문단 문장으로 읽는다(miraeasset.attach). note_starts와 같은 자리에서 쓴다
    # 아래는 신한라이프 형식을 읽으려고 더한 값이다. 다른 회사는 꺼져 있다
    cell_fills: bool = False                 # 표의 선이 칸마다 칠한 바탕색 사각형뿐이다. 사각형의 네 변을 선으로 본다(_fill_grids)
    reason_more: tuple[str, ...] = ()        # 머리행에서 지급사유 칸으로 보는 다른 말("보험료납입면제사유")
    line_spaces: bool = False                # 빈칸을 PDF에 적힌 그대로 읽는다. 줄 끝 빈칸은 낱말 사이이고, 글자 사이가 벌어진 자리는 빈칸이 아니다
    title_spaces: bool = False               # 이름 제목 줄이 여러 줄로 갈렸을 때 줄 끝 빈칸을 살려 잇고, 괄호가 닫힐 때까지 셋째 줄도 잇는다
    screens: tuple[str, ...] = ()            # 심사유형 이름. "가. 간편심사형" 줄이나 지급사유 칸 왼쪽 칸의 심사유형을 추출 단위의 형으로 둔다
    screen_only: re.Pattern | None = None    # 지급금액 칸에서 한 심사유형에만 걸리는 단서("(다만, “간편심사형”에 한하여 …)"). group(1)이 심사유형이다
    cover_line: re.Pattern | None = None     # 한 특약 안에서 보장계약을 가르는 줄("[가나 보장계약]"). 추출 단위의 주석으로 남긴다
    lead_notes: bool = False                 # 제목 줄과 첫 표 사이의 "※" 문단도 주석으로 읽는다
    shared_note: re.Pattern | None = None    # 풀이 문단의 첫 줄. 앞 심사유형의 표에 이 문단이 없으면 뒤 심사유형의 표 아래 문단을 함께 단다
    name_groups: bool = False                # 이름 칸이 세로선으로 다시 갈린 행은 "왼쪽 칸 오른쪽 칸"을 세부보장 이름으로 읽는다
    plain_words: re.Pattern | None = None    # 이름 점검에서 문장의 말로 보지 않는 말("미지급형"). 점검 결과에만 쓴다
    label_spans: bool = False                # 지급금액 칸 왼쪽의 구분 칸("치료행위", "7만원 이상인 경우")을 높이가 겹치는 금액 칸과 짝짓는다
    start_names: bool = False                # note_starts와 같은 일을 하되 신한라이프의 보장개시일 표기로 읽는다(shinhanlife.py)
    # 아래는 흥국생명 형식을 읽으려고 더한 값이다. 다른 회사는 꺼져 있다
    section_kind: re.Pattern | None = None   # 급부 절 전체를 갱신형과 비갱신형으로 가르는 줄("[갱신형]"). group(1)은 다음 이런 줄까지 추출 단위의 형이 된다
    scope_lines: tuple[re.Pattern, ...] = () # 특약 안에서 표를 가르는 줄들. 첫째는 계약 단계("[최초계약]"), 나머지는 가입 유형과 종이다. 겹친 것을 함께 적용범위로 적는다
    merged_labels: bool = False              # row_labels인 표에서 기간 칸과 금액 칸을 가로질러 병합된 칸은 기간 없이 적는다. 끄면 병합된 칸의 글도 칸 자리에서 둘로 갈린다
    reason_cases: bool = False               # 지급사유 칸이 "여러 행에 걸친 칸 | 행마다 다른 칸"으로 갈린 행은 오른쪽 칸("재해를 원인으로 사망시")을 같은 높이의 금액과 짝짓는다
    struck: bool = False                     # 가로줄을 그어 지운 글자는 읽지 않는다(특약 제목에서 고친 글자가 남아 있다)
    drift: bool = False                      # 머리행 없이 이어진 표가 다른 단에 놓여 칸 자리가 통째로 옆으로 옮겨졌을 수 있다. 너비가 같으면 옮겨 맞춘다
    detail_heads: tuple[str, str] = ("", "")     # "이름 | 지급사유" 행 아래에 "세부보장(종) | 지급금액" 표가 붙은 표의 아래쪽 머리. 그 행마다 세부보장 하나다
    title_opens: bool = False                # 이름 제목 줄마다 새 추출 단위를 연다. 요약서가 같은 특약을 두 번 적은 것을 한 추출 단위로 합치지 않는다
    note_resumes: re.Pattern | None = None   # 풀이 문단 가운데에 표가 끼어 갈린 특약: 표 앞에 나온 "주) 1. …"과, 표 뒤에서 "주)" 없이 이 번호로 이어지는 줄을 읽는다
    wide_cuts: re.Pattern | None = None      # 표 너비 전체가 칸 하나인 행 가운데 이 글로 시작하는 것(감액 단서)은 주석으로 남기고, 그 표의 세부보장마다 지급금액 끝에도 적는다
    counted_starts: bool = False             # 흥국생명의 기계 검사 기준(heungkuklife.with_rules): 풀이 문단의 면책 날수, 표마다의 기준 가입금액, 구간의 갱신 여부

    @property
    def keeps_ends(self) -> bool:
        """줄 끝 빈칸을 남겨 낱말 사이로 읽는 형식인가."""
        return self.line_ends or self.line_spaces


# 삼성생명: "2. 보험금 지급사유" ~ "3. 일반적인 보험금 지급제한사항". "가. 주계약"(급부명 표), "나. 플러스보장플랜"(주계약의
# 플랜. "① 플러스사망보장플랜"마다 급부명 표), "나. 선택특약"(특약명 표).
# 플러스보장플랜 소절의 플랜 셋은 계약할 때 그 가운데 하나만 고른다(New플러스원 사업방법서 15항 가). 주계약 표에 늘 붙는
# 급부가 아니므로 구분을 기본계약으로 두지 않는다. 구분이 기본계약이 아니면 행 만들기가 플랜 이름의 특약(담보구분 선택특약)으로
# 만든다. 그래서 종형마다 담보구분이 주계약인 특약 행은 "주계약" 하나다(화면의 가입 관문과 가입조건 적재가 그 행을 찾는다).
PLAN_LABEL = "플러스보장플랜"
SAMSUNGLIFE = LifeLayout(
    "samsunglife",
    section_start=re.compile(r"^\d+\.\s*보험금\s*지급사유\s*$"),
    section_end=re.compile(r"^\d+\.\s*일반적인\s*보험금\s*지급제한"),
    section_title="2. 보험금 지급사유",
    parts=(
        Part(re.compile(r"^[가-하]\.\s*주계약\s*$"), "기본계약", True, "주계약"),
        Part(re.compile(r"^[가-하]\.\s*플러스보장플랜\s*$"), PLAN_LABEL, False),
        Part(re.compile(r"^[가-하]\.\s*선택특약\s*$"), "선택특약", False),
    ),
    sub_head=re.compile(r"^[①-⑳]\s*(\S.*?플랜)\s*$"),
    top_margin=50.0,
)

# 교보생명: "▶ 보험금 지급사유 및 보험급부별 보험금 지급제한 사유" ~ "▶ 일반적인 보험금 지급 제한 사유". 소절이 없고 특약마다
# 제목 줄이 있다. 간편심사 요약서는 "-. 무배당 …특약(간편N)", 일반심사 요약서는 "2 무배당 …특약(갱신형)"(차례 번호와 빈칸)이다.
# 첫 제목 줄 "…(무배당) 주계약"이 주계약이다. 표 머리는 "급부명 | 지급사유 | 지급금액"(이름 칸 말은 급부명, 구분, 급부명칭.
# 지급금액 칸 말은 지급금액, 지급내용, 지급액)이고 이름 칸이 세부보장 이름이다. 표 아래 "(주)" 다음 줄부터 풀이 문단이다.
# 한 특약 안에서 "■ 보장형 계약", "■ 연장전환형 계약", "■ 최초계약", "■ 갱신계약" 줄이 표를 가른다. 쪽을 넘는 표는 다음 쪽에
# 머리행을 다시 적는다.
# 재해상해 요약서(교보일잘러케어보험)는 제목 줄이 "1. 주계약", "2. 상품명(무배당) …특약Ⅱ"처럼 차례 번호 뒤에 마침표가 있다.
# 풀이 문단의 "1. …" 줄과 헷갈리지 않게, 마침표 형식은 줄 전체가 "주계약"인 줄과 무배당이 들고 "특약"(뒤에 로마 숫자 하나까지)으로
# 끝나는 줄만 본다. 기존 두 패턴 뒤에 두어, 기존 요약서의 줄은 먼저 기존 패턴이 가른다.
_KYOBO_HEAD = r"^(?:-\.\s*|\d{1,3}\s*(?![\d.)%,\s]))"    # "-. 이름", "2 이름", "47이름"(빈칸이 빠진 줄도 있다)
_KYOBO_DOT = r"^\d{1,3}\.\s*"                              # "1. 이름"(마침표 형식)
KYOBO = LifeLayout(
    "kyobo",
    section_start=re.compile(r"^▶\s*보험금\s*지급사유\s*및\s*보험급부별\s*보험금\s*지급제한\s*사유\s*$"),
    section_end=re.compile(r"^▶\s*일반적인\s*보험금\s*지급\s*제한\s*사유"),
    section_title="▶ 보험금 지급사유 및 보험급부별 보험금 지급제한 사유",
    parts=(
        Part(re.compile(_KYOBO_HEAD + r"\S.*\s주계약\s*$"), "기본계약", True, "주계약"),
        # 일반심사 요약서의 "번호 이름" 형식은 풀이 문단의 줄과 헷갈리지 않게 특약 표시 말이 있고 문장의 말이 없을 때만 본다
        Part(re.compile(_KYOBO_HEAD + r"(?!.*(?:니다|경우|하여|에는|\s:))(?=.*(?:특약|무배당))(\S.*?)\s*$"), "선택특약", False,
             named=True),
        Part(re.compile(_KYOBO_DOT + r"주계약\s*$"), "기본계약", True, "주계약"),
        Part(re.compile(_KYOBO_DOT + r"(?!.*(?:니다|경우|하여|에는|\s:))(?=.*무배당)(\S.*?특약[ⅠⅡⅢⅣⅤⅥⅦⅧⅨⅩ]?)\s*$"),
             "선택특약", False, named=True),
    ),
    cover_words=("급부명", "구분", "급부명칭"),
    amount_more=("지급내용", "지급액"),
    note_start=re.compile(r"^(?:\(주\)|㈜|※)"),
    variant=re.compile(r"^■\s*(\S.*?)\s*$"),
    head_tail=re.compile(r"^(?:[^\s()]{0,12}\))?(?:\([^()]{1,20}\))*$"),
    repeat_head=True,
    row_labels=True,
    name_cols=True,
    label_col=True,
)

# NH농협생명: "나. 보험금 지급사유 및 보험급부별 보험금 지급제한 사유" ~ "4. 일반적인 보험금 지급제한 사유". 소절이 없고 특약마다
# 제목 줄("■ 가나특약(갱신형,비갱신형,무배당)_W")이 있다. 첫 제목 줄 "■ 주 계 약"이 주계약이다. 표 머리는 "급부명 | 지급사유 |
# 지급금액"(이름 칸 말은 급부명, 구분)이고 이름 칸이 세부보장 이름이다. 표 아래 "주) 1. …"이 풀이 문단이다.
# 한 특약 안에서 "-1종(갱신형)", "-2종(비갱신형)(체증형)" 줄이 종마다 표와 풀이 문단을 가른다. 종은 추출 단위의 형으로 두어 특약
# 이름이 같은 두 추출 단위로 나눈다(풀이 문단이 종마다 다르다). 그 아래 "▪ 1형(일반가입형)", "• 12회 확정지급형" 줄은 세부보장의
# 적용범위다. 적용범위에는 종과 형의 번호를 떼고 괄호 안의 이름만 둔다. 백세팔팔 요약서의 표 안 형 번호(2형, 3형)가 상품 구성의
# 형 번호(1형, 2형)와 달라 번호로 이으면 틀린다.
# 백세팔팔 요약서는 가로로 긴 쪽 하나에 책자 두 쪽이 있다. 쪽 글자로 풀면 두 단의 줄이 한 줄로 이어지므로 급부 절 끝 제목은 줄
# 가운데 있어도 찾는다.
NHLIFE = LifeLayout(
    "nhlife",
    section_start=re.compile(r"^나\.\s*보험금\s*지급사유\s*및\s*보험급부별\s*보험금\s*지급제한\s*사유"),
    section_end=re.compile(r"^(?:.*\s)?\d+\.\s*일반적인\s*보험금\s*지급제한\s*사유\s*$"),
    section_title="나. 보험금 지급사유 및 보험급부별 보험금 지급제한 사유",
    parts=(
        Part(re.compile(r"^■\s*주\s*계\s*약\s*$"), "기본계약", True, "주계약"),
        Part(re.compile(r"^■\s*(\S.*?)\s*$"), "선택특약", False, named=True),
    ),
    cover_words=("급부명", "구분"),
    variant=re.compile(r"^[•▪∙]\s*(\S.*?)\s*$"),
    repeat_head=True,
    two_up=True,
    kind=re.compile(r"^[-–]\s*(\d+종\s*\([^()]+\))\s*((?:\([^()]+\))*)\s*$"),
    reason_split=True,
    item_word="치료항목",
    headless_cut=True,
    line_ends=True,
    amount_cells=True,
    note_starts=True,
)

# 동양생명: "나. 보험금 지급사유"(간편심사 요약서는 "나. 보험금 지급사유 및 보험급부별 보험금 지급제한 사유") ~ "다. 보험금 지급제한
# 사유". 소절이 없고 특약마다 제목 줄("■ 무배당가나특약A(L1)")이 있다. 첫 제목 줄 "■ 무배당…보험"이 주계약이다. 표 머리는
# "급부명 | 지급사유 | 지급금액"(이름 칸 말은 급부명, 구분)이고 이름 칸이 세부보장 이름이다. 표 아래 "주) 1. …"이 풀이 문단이다.
# 같은 특약이 "(L1)"(피보험자 사망 시 계약자적립액 미지급형)과 "(L2)"(지급형)로 두 번 나온다. 이름의 일부이므로 떼지 않는다.
# "1. 1형(간병인사용)", "가. 남성형", "2. 총납입보험료형(암)" 줄은 그 아래 세부보장의 적용범위다. 번호는 뗀다(적용범위의 숫자를 뒤 단계가
# 종 번호로 읽는다). "1. 암수술비" 같은 번호 줄은 급부 이름을 되풀이한 것이라 적용범위가 아니다.
# 통합치료비 특약은 "구분 | 치료항목 | 치료항목별 지급방식 | 치료항목별 지급금액 | 치료항목별 대상질병" 표가 기준 가입금액마다
# 되풀이된다. 치료항목 하나를 세부보장 하나로 두고 기준 줄의 글을 적용범위("기준(특약 보험가입금액 5,000만원)")로 적는다. 괄호 안의
# 숫자는 종 번호로 읽히지 않는다(reader_rows.scope_kinds). 특약마다 가장 낮은 기준이 다르므로(암 5,000만원, 순환계 2,000만원) 그 특약의
# 가장 낮은 기준은 "최저 기준(…)"으로 적어 읽을단계로 하나만 고를 수 있게 한다. 통합암과 통합전이암 진단특약의 남성형 표와 여성형 표는
# 급부명, 지급사유, 지급금액이 같은 세부보장을 되풀이하므로 하나로 적는다(적용범위 "남성형/여성형").
# 통합치료비 특약의 풀이 문단에는 일반심사 상품의 요약서에도 "간편심사형 가입시" 1년 이내 50% 항목이 적혀 있다. 일반심사 요약서에서는 뺀다.
DONGYANG = LifeLayout(
    "dongyang",
    section_start=re.compile(r"^나\.\s*보험금\s*지급사유(?:\s*및\s*보험급부별\s*보험금\s*지급제한\s*사유)?\s*$"),
    section_end=re.compile(r"^다\.\s*보험금\s*지급제한\s*사유\s*$"),
    section_title="나. 보험금 지급사유",
    parts=(
        Part(re.compile(r"^■\s*(?!.*특약)\S.*보험\s*$"), "기본계약", True, "주계약"),
        Part(re.compile(r"^■\s*(\S.*?)\s*$"), "선택특약", False, named=True),
    ),
    cover_words=("급부명", "구분"),
    variant=re.compile(r"^(?:\d+\.\s*\d+형\((?=.*\)\s*$)|\d+\.\s*(?=\S*보험료형\([^()]*\)\s*$)|[가-하]\.\s*(?=[남여]성형\s*$))"
                       r"((?<=형\().+(?=\)\s*$)|\S+)\)?\s*$"),
    repeat_head=True,
    row_labels=True,
    headless_cut=True,
    line_ends=True,
    amount_cells=True,
    wide_rows=True,
    free_labels=True,
    inner_heads=True,
    side_col=True,
    sub_heads=False,
    edge_slack=3.0,
    spaced_ends=True,
    lead_text=True,
    nested_head=("세부보장급부명", "해당지급금액"),
    reason_head=("구분", "세부사항"),
    item_heads=("구분", "치료항목", "치료항목별지급방식", "치료항목별지급금액"),
    note_box=re.compile(r"^(?:\(세부보장\)|보험금\s*(?:\([^()]*\)\s*)?지급\s*예시|\(마취관리기본)"),
    bare_heads=True,
    lowest_base=True,
    one_scope=re.compile(r"^[남여]성형$"),
    simple_only=re.compile(r"^\s*\d+\.\s*간편심사형\s*가입\s*시(?![가-힣])"),
    note_waits=True,
)

# 메트라이프생명: "2. 보험금 지급사유" ~ "3. 보험금 지급제한 사유". 소절이 없고 특약마다 제목 줄("□ 무배당 가나특약(갱신형)")이 있다.
# 첫 제목 줄은 상품 이름("□ 무배당 가나종합보장보험(무해약환급금형)")이고 이것이 주계약이다. 제목 줄에 특약이라는 말이 있는지로 가른다.
# 기준 줄은 괄호 없이 "기준 : 특약보험가입금액 <금액>"으로 적기도 하고 괄호로 묶기도 한다. 표 머리는 "구분 | 지급사유 | 지급금액"이고
# 구분 칸이 세부보장 이름이다. 표 아래 "주) 1. …"(빈칸 없는 "주)1."도 있다)이 풀이 문단이다.
# 표가 없는 제도성 특약과 지급제한 안내("□ 보험 당사자간에 의한 …")도 제목 줄이 □ 로 시작하지만 표가 없어 추출 단위가 되지 않는다.
METLIFE = LifeLayout(
    "metlife",
    section_start=re.compile(r"^2\.\s*보험금\s*지급사유\s*$"),
    section_end=re.compile(r"^3\.\s*보험금\s*지급제한\s*사유\s*$"),
    section_title="2. 보험금 지급사유",
    parts=(
        Part(re.compile(r"^□\s*무배당\s(?!.*특약).*보험\s*(?:\([^()]*\)\s*)*$"), "기본계약", True, "주계약"),
        Part(re.compile(r"^□\s*(\S.*?)\s*$"), "선택특약", False, named=True),
    ),
    cover_words=("구분",),
    amount_more=("지급액",),
    base=re.compile(r"^[(\[]?\s*기준\s*:"),
    repeat_head=True,
    item_word="수술종류",
    headless_cut=True,
    line_ends=True,
    amount_cells=True,
    amount_heads=re.compile(r"제\s*\d+\s*보험기간"),
    row_heads=re.compile(r"^\d\s*종\s*수술$"),
    reason_shared=True,
    glyphs=(("\uf000", '"'),),
    name_clause=re.compile(r"\s*\(\s*제\s*\d+\s*조\s*(?:제?\s*\d+\s*항\s*)?\)$"),
    house_rules=True,
)

# 미래에셋생명: "② 보험금 지급사유 및 보험급부별 보험금 지급제한 사유" ~ "③ 일반적인 보험금 지급제한 사유". 소절이 없고 특약마다 제목
# 줄("□ 가나특약(갱신형) 무배당")이 있다. 첫 제목 줄 "□ 주계약"이 주계약이다. 표에 이름 칸이 없고 표 위의 "◈ 가나보험금" 줄이 세부보장
# 이름이다. 표 아래 "(주) 1. …"이나 "㈜ 1. …"이 풀이 문단이다. 한 특약 안에서 "[보장형 계약]", "[연장형 계약]" 줄이 표를 가른다.
# 본문 글자가 모두 그림이라 PDF에서 글자를 뽑지 못한다. 표와 글 줄은 확정한 쪽별 글자에서 읽는다(miraeasset.read_events).
MIRAEASSET = LifeLayout(
    "miraeasset",
    section_start=re.compile(r"^②\s*보험금\s*지급사유\s*및\s*보험급부별\s*보험금\s*지급제한\s*사유\s*$"),
    section_end=re.compile(r"^③\s*일반적인\s*보험금\s*지급제한\s*사유\s*$"),
    section_title="② 보험금 지급사유 및 보험급부별 보험금 지급제한 사유",
    parts=(
        Part(re.compile(r"^□\s*주계약\s*$"), "기본계약", True, "주계약"),
        Part(re.compile(r"^□\s*(\S.*?)\s*$"), "선택특약", False, named=True),
    ),
    base=re.compile(r"(?!)"),               # 기준 가입금액 줄이 없다(지급금액이 가입금액의 비율이나 금액으로 적혀 있다)
    note_start=re.compile(r"^(?:\(주\)|㈜)"),
    footer=re.compile(r"^M-케어 .*상품요약서\s*\|?\s*\d+$"),
    variant=re.compile(r"^\[((?:보장형|연장형) 계약)\]$"),
    head_tail=re.compile(r"^배당$"),        # 쪽 끝에서 "… 무"와 "배당"으로 갈린 제목
    page_text=True,
    cover_head=re.compile(r"^◈\s*(\S.*?)\s*$"),
    first_contract=True,
    accident_notes=True,
)

# 신한라이프: "2. 보험금 지급내용" ~ "3. 제도성 특약"(그 뒤가 "3. 보험금 지급제한 사유"). "1. 주계약" 아래 표 하나, "2. 특약" 아래 특약마다
# 제목 줄("∘ (간편)가나특약D(무배당, 해약환급금 미지급형)")이 있다. 표 머리는 "구분 | 지급사유 | 지급금액"이고 구분 칸이 세부보장 이름이다.
# 표의 칸은 선이 아니라 칸마다 칠한 바탕색 사각형이다. 표 맨 아래 너비 전체를 쓰는 "※ 1년 미만 : …" 칸은 표가 아니라 주석이다.
# 한 요약서가 일반심사형과 간편심사형을 함께 다룬다. 특약 안에서 "가. 간편심사형", "나. 일반심사형"(또는 "① 간편심사형") 줄이 표를
# 가르면 심사유형을 추출 단위의 형으로 두어 특약 이름이 같은 두 추출 단위로 나눈다. 지급사유 칸 왼쪽의 심사유형 칸도 같게 다룬다. 표는 하나인데
# 지급금액 칸에 "(다만, “간편심사형”에 한하여 … 50%를 지급함)"처럼 한 심사유형에만 걸리는 감액이 있는 특약(주계약 포함)도 심사유형마다 나누고,
# 걸리지 않는 심사유형의 추출 단위에서는 그 단서를 뺀다(screen_only). 심사유형에 따라 다른 것이 없는 특약은 형을 비운다(두 심사유형에 다
# 든다). 보장계약마다 심사유형 줄이 되풀이되어도 추출 단위는 심사유형마다 하나다.
# "[보장형 계약]", "□ 연장형 계약"은 계약 단계라 적용범위가 된다. "가. 가나 보장계약", "[가나 보장계약]", "①가나암(전이포함)" 줄은 표마다
# 붙은 보장계약 이름이라 그 자리의 주석으로만 남긴다(세부보장 이름은 표의 구분 칸에 있다).
# 사망보험금 지급 방식 같은 제도성 특약 셋("3. 제도성 특약")은 급부가 아니라 지급 절차라 읽지 않는다.
SHINHANLIFE = LifeLayout(
    "shinhanlife",
    section_start=re.compile(r"^2\.\s*보험금\s*지급내용\s*$"),
    section_end=re.compile(r"^3\.\s*(?:제도성\s*특약|보험금\s*지급제한\s*사유)\s*$"),
    section_title="2. 보험금 지급내용",
    parts=(
        Part(re.compile(r"^1\.\s*주계약\s*$"), "기본계약", True, "주계약"),
        Part(re.compile(r"^∘\s*(\S.*?)\s*$"), "선택특약", False, named=True),
        Part(re.compile(r"^2\.\s*특약\s*$"), "선택특약", False),
    ),
    cover_words=("구분", "보험종목"),
    reason_more=("보험료납입면제사유",),
    amount_more=("보험료납입면제금액",),
    base=re.compile(r"(?!)"),               # 표 위 기준 줄이 없다
    note_start=re.compile(r"^(?:주\s*\d*\s*\)|※)"),
    footer=re.compile(r"^(?:상품요약서\s*\d+|\d+\s*신한\s*\(간편가입\)\S*보험\s.*)$"),
    variant=re.compile(r"^(?:□\s*|\[\s*)((?:보장형|연장형)\s*계약)\s*\]?\s*$"),
    repeat_head=True,
    label_col=True,
    cell_fills=True,
    line_spaces=True,
    title_spaces=True,
    screens=("간편심사형", "일반심사형"),
    screen_only=re.compile(r"\s*\(\s*다만,\s*[“\"]?((?:간편|일반)심사형)[”\"]?에\s*한하여[^()]*\)"),
    cover_line=re.compile(r"^(?:\[[^\[\]]*보장계약\]|[가-하]\.\s*\S.*(?:보장계약|수술급여금|\(요양병원\s*제외\))|[①-⑳]\s*\S.*\(전이포함\))\s*$"),
    lead_notes=True,
    shared_note=re.compile(r"^주\s*\d*\s*\)"),
    name_groups=True,
    plain_words=re.compile(r"미지급형"),
    label_spans=True,
    start_names=True,
)

# 흥국생명: "② 보험금 지급사유"(다사랑통합보험은 "② 보험금 지급사유 예시") ~ "◦ 치료비선지급서비스특약에 관한 사항". "가. 주계약", "나. 선택특약"
# 소절 아래 특약마다 제목 줄("- (무)가나특약(갱신형)Ⅱ")이 있다. 빼기표나 "(무)"가 빠진 제목 줄이 하나씩 있어 둘 가운데 하나만 있어도 제목으로 보되, 줄
# 전체가 특약 이름일 때만 본다. 표 머리는 "급여명 | 지급사유 | 지급금액"이고 급여명 칸이 세부보장 이름이다. 표 아래 "주) 1. …"이 풀이 문단이다.
# 가로로 긴 쪽 하나에 인쇄 쪽 둘이 나란히 있다(two_up). 쪽 글자로 풀면 두 단의 줄이 한 줄로 이어지므로 급부 절 시작과 끝 제목은 줄 가운데
# 있어도 찾는다.
# 다사랑통합보험 요약서는 급부 절을 "[갱신형]"과 "[비갱신형]"으로 나누어 특약을 두 번 적는다. 두 구간에 같은 이름의 특약이 있으므로 구간을 추출 단위의
# 형으로 둔다. 특약 안에서는 "[최초계약]", "[갱신계약]" 줄과 가입 유형 줄("[고급형]", "[연간 4천만원 한도형]"), 종 줄("1종(가나)", "- 1종(가나)",
# "[1종(가나)]", "{1종}")이 표를 가르고 서로 겹친다. 적용범위에 "최초계약", "최초계약(1종[가나])", "유형(고급형, 1종)"으로 적는다. 단계 밖의 글을 소괄호에
# 넣고 그 안의 소괄호를 대괄호로 바꾸는 것은 뒤 단계가 소괄호 밖의 숫자를 종 번호로 읽기 때문이다(reader_rows.scope_kinds).
# 표의 마지막 행이 너비 전체 한 칸인 감액 단서("다만, …")는 그 표의 세부보장 모두에 걸리므로 지급금액 끝에도 적는다(wide_cuts). 표가 다음 쪽으로 밀리면서
# 풀이 문단의 첫 항목이 표 앞에, 나머지가 표 뒤에 놓인 특약이 하나 있다(note_resumes. 다사랑통합보험 2026-11-02 판매분 75~76쪽).
HEUNGKUKLIFE = LifeLayout(
    "heungkuklife",
    section_start=re.compile(r"^(?:.*\s)?②\s*보험금\s*지급사유(?:\s*예시)?\s*$"),
    section_end=re.compile(r"^(?:.*\s)?◦\s*치료비선지급서비스특약에\s*관한\s*사항(?:\s.*)?$"),
    section_title="② 보험금 지급사유",
    parts=(
        Part(re.compile(r"^가\.\s*주계약\s*$"), "기본계약", True, "주계약"),
        Part(re.compile(r"^나\.\s*선택특약\s*$"), "선택특약", False),
        Part(re.compile(r"^(?:-\s*|(?=\(무\)))(\S.*특약(?:\([^()]*\)|[SVⅠ-Ⅹ\s])*)$"), "선택특약", False, named=True),
    ),
    cover_words=("급여명",),
    note_start=re.compile(r"^(?:주\s*\d*\s*\)|※)"),
    repeat_head=True,
    row_labels=True,
    two_up=True,
    headless_cut=True,
    line_ends=True,
    amount_cells=True,
    wide_rows=True,
    free_labels=True,
    name_clause=re.compile(r"\s*\(\s*제\s*\d+\s*조\s*(?:제?\s*\d+\s*항\s*)?\)$"),
    merged_labels=True,
    reason_cases=True,
    struck=True,
    drift=True,
    detail_heads=("세부보장(종)", "지급금액"),
    section_kind=re.compile(r"^\[(갱신형|비갱신형)\]$"),
    scope_lines=(
        re.compile(r"^\[((?:최초|갱신)계약)\]$"),
        re.compile(r"^\[([^\[\]]*형)\]$"),
        re.compile(r"^(?:-\s*)?[\[{]?(\d+종\s*(?:\((?:[^()]|\([^()]*\))*\))?)[\]}]?$"),
    ),
    title_opens=True,
    note_resumes=re.compile(r"^\d{1,2}\.\s"),
    wide_cuts=re.compile(r"^다만\s*,"),
    counted_starts=True,
)

LAYOUTS = {layout.name: layout for layout in (SAMSUNGLIFE, KYOBO, NHLIFE, DONGYANG, METLIFE, MIRAEASSET, SHINHANLIFE, HEUNGKUKLIFE)}

# 종 표시. "[1종,2종]", "[1,2종]", "[3종]", "[1, 2, 3종]"
_SCOPE_BODY = r"(?:\d+\s*종?\s*[,·/~]\s*)*\d+\s*종"
_SCOPE_LINE = re.compile(rf"^\[\s*({_SCOPE_BODY})\s*\]$")
_SCOPE_HEAD = re.compile(rf"^\[\s*({_SCOPE_BODY})\s*\]\s*")
_SCOPE_TAIL = re.compile(rf"\s*\[\s*({_SCOPE_BODY})\s*\]\s*$")
# 하위 보장 이름으로 보지 않는 말(지급사유 문장의 말). reader_rows.name_problem의 표시에 문장 끝말을 더했다
_SENTENCE = re.compile(r"지급|경우|되고|되었|확정시|로써|한하여|피보험자|하였|받은|받는|하는|된\s|때")
_QUOTE_START = re.compile(r"^[\"“”「『'‘]")
_ENDINGS = re.compile(r"(?:보험금|급여금|지원금)")
_SPACES = re.compile(r"\s+")


def scope_text(found: str) -> str:
    """종 표시의 글자에서 빈칸을 뗀다. "1종, 2종" → "1종,2종"."""
    return _SPACES.sub("", found)


_SCREEN_LINE = re.compile(r"^(?:[가-하]\.|[①-⑳])\s*(\S+)$")      # 심사유형 줄(LifeLayout.screens). "가. 간편심사형", "② 일반심사형"
_UPRIGHT = str.maketrans({"︵": "(", "︶": ")", "⁀": "(", "‿": ")", "︹": "[", "︺": "]"})      # 세로쓰기 괄호
_NUMBERED_SCOPE = re.compile(r"^\(?\s*\d+\s*[종형]\s*\(?\s*([^()]+?)\s*\)*$")


def scope_name(text: str) -> str:
    """종이나 형 표시에서 번호를 떼고 이름만 남긴다(LifeLayout.kind를 쓰는 형식).

    "1종(갱신형)" → "갱신형", "3형(가나간편가입형Ⅱ)" → "가나간편가입형Ⅱ", 세로로 한 글자씩 적은 "⁀2형간편가입형Ⅱ‿" → "간편가입형Ⅱ".
    번호가 없는 글("12회 확정지급형")은 양 끝 괄호만 떼고 그대로 둔다."""
    flat = _SPACES.sub(" ", (text or "").translate(_UPRIGHT)).strip()
    m = _NUMBERED_SCOPE.match(flat)
    if m:
        return m.group(1)
    return flat[1:-1].strip() if flat[:1] == "(" and flat[-1:] == ")" else flat


def base_scope(line: str) -> str:
    """기준 줄의 글을 적용범위로 적은 것. "[기준: 특약 보험가입금액 5,000만원]" → "기준(특약 보험가입금액 5,000만원)"."""
    return "기준(" + re.sub(r"^기준\s*[:：]?\s*", "", _SPACES.sub(" ", line).strip().strip("[]()（）").strip()) + ")"


_BASE_MONEY = re.compile(r"(\d[\d,]*)\s*(억|만)\s*원")
LOWEST = "최저 "


def base_manwon(scope: str) -> int | None:
    """기준 가입금액을 적은 적용범위("기준(특약 보험가입금액 1억원)")의 금액(만 원). 금액이 하나가 아니면 None."""
    found = _BASE_MONEY.findall(scope) if scope.removeprefix(LOWEST).startswith("기준(") else []
    return int(found[0][0].replace(",", "")) * (10000 if found[0][1] == "억" else 1) if len(found) == 1 else None


_SQUARE = str.maketrans("()", "[]")


def scope_label(scopes: Sequence[tuple[int, str]]) -> str:
    """겹친 구분 줄(LifeLayout.scope_lines)의 (차례, 글)들을 적용범위 하나로 적는다. 차례 0은 계약 단계다.

    단계만 있으면 "최초계약", 단계와 종이면 "최초계약(1종[가나])", 단계가 없으면 "유형(고급형, 1종)"이다."""
    stage = next((text for k, text in scopes if k == 0), "")
    rest = ", ".join(text.translate(_SQUARE) for k, text in scopes if k)
    return f"{stage or '유형'}({rest})" if rest else stage


def clean_name(text: str) -> tuple[str, str]:
    """이름 칸의 글자를 (이름, 적용범위)로 다듬는다.

    줄을 잇고(tables.join_name), 끝의 종 표시("[1,2,3종]")를 떼어 적용범위로 두고, 빈칸을 하나로 줄이고,
    괄호가 하나 빠진 것을 맞춘다(tables.mend_brackets).
    """
    name = T.join_name(text)
    only = ""
    m = _SCOPE_TAIL.search(name)
    if m:
        name, only = name[:m.start()], scope_text(m.group(1))
    name = _SPACES.sub(" ", name).strip()
    return T.mend_brackets(name), only


# ---------------------------------------------------------------------------
# 쪽에서 읽은 것 → 조각 (PDF 없이 돌아가는 부분)
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Text:
    """표 밖에 적힌 글 한 줄."""
    page: int
    text: str


@dataclass(frozen=True)
class Row:
    """작은 표의 한 행. 지급사유 칸 하나가 한 행이다.

    name은 이름 칸(특약명 칸이나 급부명 칸)의 글이다. None은 위 행과 같은 칸(병합)이거나 이름 칸이 없는 표다.
    reason은 지급사유 칸의 글(줄마다 "\\n")이다. amounts는 지급금액 하위 칸별 (머리, 글)이다. 하위 칸이 없으면 머리는 "".
    옆으로 병합된 하위 칸은 머리를 ", "로 이어 한 번만 적는다.
    """
    page: int
    name: str | None
    reason: str
    amounts: tuple[tuple[str, str], ...] = ()
    only: str = ""              # 지급사유 칸 왼쪽의 종이나 형 칸(LifeLayout.reason_split)의 글
    pairs: bool = False         # 지급금액이 작은 표(LifeLayout.nested_head)의 (이름, 금액)들이다. 쪽을 넘겨 이을 때 이름을 이어 붙이지 않는다
    wide: str = ""              # 표 너비 전체가 칸 하나인 행(LifeLayout.wide_rows)의 글. 세부보장이 아니다
    last: int = 0               # 쪽을 넘어 이어진 행이 끝나는 쪽(miraeasset.py). 0이면 page와 같다


@dataclass(frozen=True)
class Table:
    """작은 표 하나. mode는 이름 칸의 뜻("특약" 또는 "급부")이다."""
    page: int
    rows: tuple[Row, ...]
    mode: str = "특약"
    headless: bool = False      # 머리행 없이 앞 쪽 표에서 이어진 표
    head: str = ""              # 지급금액 머리 칸에 "지급금액" 말고 더 적힌 글. 예: "연간 한도별 지급금액 (5,000만원 기준)"
    items: bool = False         # 치료항목마다 한 행인 표(LifeLayout.item_heads)다. 기준 줄의 글이 세부보장의 적용범위가 된다


@dataclass
class Result:
    riders: list[T.Rider]
    notes: list[dict[str, Any]]
    issues: list[dict[str, Any]] = field(default_factory=list)     # 이름 깨짐 점검(check_names)
    events: list[dict[str, Any]] = field(default_factory=list)     # 조각 만들기에서 따로 본 행(쪽, 이유)


_SPACED_NEXT = re.compile(r"^[\[\-–:※□·]")
_SPACED_PREV = re.compile(r"(?:\]|원|%)$")


def join_amount(text: str, line_ends: bool = False, as_is: bool = False) -> str:
    """지급금액 칸의 줄을 한 줄로 잇는다.

    좁은 칸이라 낱말 가운데서 줄이 바뀐다("연간 1회 한" / "도)"). 그래서 붙여 쓰되, 다음 줄이 종 표시나 항목 표시
    ("[3종]", "- …", ": 7만원")로 시작하거나 앞 줄이 "]", "원", "%"로 끝나면 빈칸 하나를 둔다
    ("[1종,2종] 1,000만원 [3종] 500만원", "1종 5만원 2종 10만원"). "500만" / "원"처럼 단위가 갈린 것은 붙인다.
    line_ends(LifeLayout.keeps_ends)이면 빈칸으로 끝난 줄 뒤에도 빈칸을 둔다. as_is(LifeLayout.line_spaces)이면 "5%" / "를 지급함"처럼
    줄 끝에 빈칸이 없고 한글로 이어지는 줄은 붙인다.
    """
    out = ""
    gap = False                 # 앞 줄 끝에 빈칸이 있었는가(line_ends)
    for raw in (text or "").split("\n"):
        line = raw.strip()
        if not line:
            continue
        if out and (gap or _SPACED_NEXT.match(line) or (_SPACED_PREV.search(out) and not (as_is and "가" <= line[0] <= "힣"))):
            out += " "
        out += line
        gap = line_ends and raw[-1:].isspace()
    return _SPACES.sub(" ", out).strip()


def amount_text(amounts: Sequence[tuple[str, str]], line_ends: bool = False, as_is: bool = False) -> str:
    """하위 칸별 지급금액을 한 글로 잇는다. 머리가 있으면 "머리: 글" 줄로 적고, 글이 빈 칸은 뺀다."""
    out = []
    for head, text in amounts:
        text = join_amount(text, line_ends, as_is)
        if not text:
            continue
        out.append(f"{head}: {text}" if head else text)
    return "\n".join(out)


# 세부보장 이름이 줄 끝에서 갈린 꼴. "…보장보험" / "금", "…(종합병원이상)보" / "험금[…]", "…치료보장" / "보험금"
_WRAP_ALONE = re.compile(r"^(?:보험금|급여금|지원금|험금|금)(?:\[[^\[\]]*\]|\([^()]*\))*$")
_WRAP_PAIRS = ((re.compile(r"보$"), re.compile(r"^험금")), (re.compile(r"(?:보험|급여|지원)$"), re.compile(r"^금")))


_TAG_LINE = re.compile(r"^\((?!단\s*[,，])[^()]*\)")      # 이름 뒤에 붙는 괄호 토막 줄. "(단, …)"은 지급사유다
_OPEN_PART = re.compile(r"_[^_()\[\]]*$")                   # "…보험금_주요순"처럼 "_" 뒤 토막이 괄호로 닫히지 않음


def _wrapped(name: str, line: str) -> bool:
    """다음 줄이 앞 줄 세부보장 이름의 뒷토막인가.

    - "금", "보험금", "험금[…]"처럼 이름 끝말이 갈린 줄
    - "(수술)보험금(…)", "(연간복합치료횟수1회이상)"처럼 괄호로 시작하는 짧은 토막(문장의 말이 없을 때)
    - 앞 줄이 "…보험금_주요순"처럼 "_" 뒤 토막이 끝나지 않은 채 끝났을 때 이어지는 줄(문장의 말이 없을 때)
    """
    if _WRAP_ALONE.match(line):
        return True
    if any(a.search(name) and b.match(line) for a, b in _WRAP_PAIRS):
        return True
    if _SENTENCE.search(line) or len(line) > 40:
        return False
    if _TAG_LINE.match(line) and T._unclosed(line) == 0:
        return True
    return bool(_OPEN_PART.search(name))


def _name_lines(lines: list[str]) -> tuple[str, list[str]]:
    """첫 줄부터 이름을 읽는다. 괄호가 닫히지 않은 동안, 또는 다음 줄이 이름의 뒷토막("금", "험금[…]")이면
    다음 줄(두 줄까지)을 잇는다. (이름 글, 나머지 줄)."""
    taken = [lines[0]]
    i = 1
    while i < len(lines) and i <= 2:
        joined = T.join_name("\n".join(taken))
        if T._unclosed(joined) <= 0 and not _wrapped(joined, lines[i]):
            break
        taken.append(lines[i])
        i += 1
    return "\n".join(taken), lines[i:]


_REASON_END = re.compile(r"(?:경우|때|[)）.]|니다|한함|한도)$")
_LABEL_END = re.compile(r"(?:까지|이후|이전|이내|초과|미만|이상|경과)$")
_FREE_LABEL_END = re.compile(_LABEL_END.pattern + r"|(?:시|암)$")       # LifeLayout.free_labels의 구분 칸("… 최초 진단확정 시", "기타피부암 또는 갑상선암")


def _row_cut(prev: Row, row: Row) -> bool:
    """row(다음 쪽 머리행 아래 첫 행)가 prev(앞 쪽 마지막 행)의 잘린 뒷부분인가. 표가 쪽마다 머리행을 다시 적는 요약서에 쓴다.

    - row의 지급사유가 비었거나 "("로 시작한다(앞 문장의 단서. 지급금액만 넘어온 행도 여기다)
    - prev의 지급사유나 지급금액이 괄호가 열린 채 끝났다
    - prev의 지급사유가 문장 끝("경우", "때", 닫는 괄호, 마침표, "한함", "한도")으로 끝나지 않았다
    """
    reason = row.reason.strip()
    if not reason or reason.startswith(("(", "（")):
        return True
    if T._unclosed(prev.reason) > 0 or any(T._unclosed(text) > 0 for _, text in prev.amounts):
        return True
    return not _REASON_END.search(_SPACES.sub("", prev.reason))


_SIDE = re.compile(r"^([^\n:]+): ([^\n]*)\n\n")            # 지급사유 앞에 적은 이름 칸 옆 칸("신체부위: 가 / 나". LifeLayout.side_col)


def _merge_reason(first: str, second: str) -> str:
    """쪽 끝에서 잘린 지급사유 두 토막을 줄로 잇는다. 두 토막이 모두 같은 머리의 옆 칸(_SIDE)으로 시작하면 그 목록끼리 잇는다."""
    a, b = _SIDE.match(first), _SIDE.match(second)
    if a and b and a.group(1) == b.group(1):
        return f"{a.group(1)}: {a.group(2)} / {b.group(2)}\n\n" + "\n".join(x for x in (first[a.end():], second[b.end():]) if x.strip())
    return "\n".join(x for x in (first, second) if x.strip())


_NEW_PERIOD = re.compile(r"^(?:최초계약의\s*)?계약일")       # 지급금액 칸이 기간마다 갈린 행에서 새 칸이 시작하는 글


def _merge_rows(prev: Row, row: Row, items: bool = False, free: bool = False) -> Row:
    """쪽 끝에서 잘린 행(prev)과 다음 쪽의 뒷토막(row)을 한 행으로 잇는다.

    이름 칸과 지급사유 칸은 줄을 이어 붙인다. 지급금액은 하위 칸 머리가 같은 칸끼리 글을 잇는다. 행마다 기간을 적는 하위 칸
    (LifeLayout.row_labels)은 앞 기간 글이 기간 끝말("까지", "이후" 따위)로 끝나지 않았을 때만 두 토막을 한 칸으로 잇고, 아니면
    새 기간 칸으로 더한다. 쪽은 앞 행의 쪽이다. items(LifeLayout.item_word가 있는 형식)이면 머리가 치료 항목 이름이라 잇지 않고 더한다.
    free(LifeLayout.free_labels)이면 머리가 빈 토막을 앞 칸 금액의 뒷부분으로 잇고, 앞 머리가 끝났는지를 _FREE_LABEL_END로 본다. 머리가
    없는 칸끼리는 뒤 토막이 새 기간("계약일로부터 …")으로 시작하고 앞 칸의 괄호가 닫혀 있으면 갈린 칸이 아니라 다음 칸으로 본다.
    """
    name = prev.name
    if (row.name or "").strip():
        name = "\n".join(x for x in (prev.name, row.name) if x)
    items = items or row.pairs
    amounts = list(prev.amounts)
    rest = list(row.amounts)
    if amounts and rest:
        (h1, t1), (h2, t2) = amounts[-1], rest[0]
        if free and not h1 and not h2 and _NEW_PERIOD.match(t2.strip()) and T._unclosed(t1) == 0:
            pass
        elif h1 == h2 or (free and not h2):
            amounts[-1] = (h1, f"{t1}\n{t2}")
            rest = rest[1:]
        elif h1 and h2 and not items and not (_FREE_LABEL_END if free else _LABEL_END).search(h1):
            amounts[-1] = (h1 + h2, f"{t1}\n{t2}")
            rest = rest[1:]
    return Row(prev.page, name, _merge_reason(prev.reason, row.reason), tuple(amounts + rest),
               prev.only or row.only, prev.pairs or row.pairs)


def _merge_spans(prev: Row, row: Row) -> Row:
    """쪽 끝에서 잘린 행과 뒷토막을 잇는다(LifeLayout.label_spans). 뒷토막의 구분 칸 글은 앞 토막의 마지막 구분에 붙인다("치료행위 가나, 다라복합"과
    "치료행위 치료" → "치료행위 가나, 다라복합치료"). 뒷토막에 금액 글이 있으면 앞 금액에 잇는다."""
    amounts = list(prev.amounts)
    for head, text in row.amounts:
        if not amounts:
            amounts.append((head, text))
            continue
        last, value = amounts[-1]
        tail = head.split()
        if last.split()[:1] == tail[:1]:
            tail = tail[1:]                 # 머리행의 구분 칸 머리("치료행위")는 두 토막에 다 있다
        amounts[-1] = (last + " ".join(tail), "\n".join(x for x in (value, text) if x.strip()))
    return Row(prev.page, prev.name, "\n".join(x for x in (prev.reason, row.reason) if x.strip()), tuple(amounts), prev.only)


@dataclass
class _Cover:
    name: str
    reason: list[str]           # 문단들(join_text를 거친 글)
    amount: str
    page: int
    only: str = ""


def _paragraph(lines: Sequence[str]) -> str:
    return T.join_text("\n".join(lines))


@dataclass
class _Rider:
    title: str
    only: str
    label: str
    main: bool
    covers: list[_Cover] = field(default_factory=list)
    last_page: int = 0
    segment: str = ""           # 종 줄(LifeLayout.kind)의 종이나 심사유형(LifeLayout.screens). 추출 단위의 형이 된다
    given: int = 0              # 제목 아래 공통 줄(_Builder.common) 가운데 이미 주석으로 단 수


class _Builder:
    """쪽 순서로 글 줄과 표를 받아 조각을 만든다."""

    def __init__(self, layout: LifeLayout):
        self.layout = layout
        self.riders: list[_Rider] = []
        self.current: _Rider | None = None
        self.part: Part | None = None
        self.sub = ""               # 하위 제목 줄의 특약 이름
        self.base: list[tuple[int, str]] = []      # 다음 표의 특약에 걸 기준 줄
        self.group = ""             # 묶음 이름("□ 이름"만 적힌 행)
        self.pure = False           # 마지막 "□ 이름"이 묶음 행이었는가(하위 보장 이름을 읽는다)
        self.after_table = False    # 마지막에 본 것이 표인가(그 아래 글이 풀이 문단이다)
        self.table_riders: list[_Rider] = []      # 마지막 표에서 다룬 특약들
        self.note: list[str] | None = None
        self.note_page = 0
        self._pending: list[tuple[_Rider, int, str]] = []     # (특약, 쪽, 글). 특약 이름이 다 정해진 뒤 머리를 단다
        self.events: list[dict[str, Any]] = []
        self.held: tuple[str, str, Row, str] | None = None     # 지급금액이 빈 묶음 행(이름, 지급사유, 행, 적용범위)
        self.held_used = False
        self.ended = False          # 급부 절 다음 절의 제목 줄을 보았다. 그 뒤는 읽지 않는다
        self.variant = ""           # 특약 안의 계약 단계 줄("■ 최초계약")의 이름. 세부보장의 적용범위가 된다
        self.segment = ""           # 특약 안의 종 줄("-1종(갱신형)")의 종. 추출 단위의 형이 된다
        self.section = ""           # 급부 절을 가르는 줄(LifeLayout.section_kind)의 글. 특약이 바뀌어도 이어진다
        self.scopes: list[tuple[int, str]] = []    # 지금 특약 안에서 겹친 구분 줄들(LifeLayout.scope_lines)의 (차례, 글)
        self.heading_open = False   # 바로 앞 줄이 이름 제목 줄(Part.named)이다. 다음 줄이 그 뒷토막일 수 있다
        self.lead: list[tuple[int, str]] = []      # 표와 기준 줄 밖의 글(LifeLayout.lead_text)
        self.bare = ""              # 아직 표가 나오지 않은 이름 제목 줄(LifeLayout.bare_heads)
        self.bare_page = 0
        self.product = ""           # 주계약 제목 줄. 상품 이름에 "간편"이 있는가를 본다(LifeLayout.simple_only)
        self._last_row: tuple[Row, str] | None = None     # (마지막 급부명 표 행, 그 행을 읽기 전의 묶음 이름). repeat_head에서만
        self._run: list[_Cover] = []                       # 표 밖 글 없이 이어진 표들에서 만든 세부보장(LifeLayout.wide_cuts가 걸리는 범위)
        # 아래는 LifeLayout.screens에서만 쓴다
        self.units: dict[str, _Rider] = {}                # 지금 제목 아래의 추출 단위(심사유형 → 추출 단위)
        self.common: list[tuple[int, str]] = []           # 지금 제목 아래의 공통 줄(표 앞 문단, 단계 줄, 보장계약 줄). 추출 단위마다 단다
        self.leading = False                               # 읽는 중인 문단이 표 앞 문단인가
        self.sharing: list[_Rider] = []                    # 풀이 문단 없이 끝난 앞 심사유형의 추출 단위. 다음 풀이 문단을 함께 단다
        self.noted = False                                 # 지금 심사유형 줄 아래에서 풀이 문단(shared_note)을 보았는가

    # -- 표 밖 글 --------------------------------------------------------
    def _title(self) -> str:
        part = self.part
        return self.sub or (part.rider if part is not None else "")

    def _heading_tail(self, t: str) -> bool:
        """이름 제목 줄 바로 다음 줄이 그 제목의 뒷토막인가. 괄호가 닫히지 않았거나, 다음 줄이 괄호 토막("(무해약환급금형)")이다."""
        lay = self.layout
        if lay.base.match(t) or lay.note_start.match(t) or (lay.variant is not None and lay.variant.match(t)):
            return False
        if lay.kind is not None and lay.kind.match(t):
            return False
        return T._unclosed(self.sub) > 0 or bool(lay.head_tail is not None and lay.head_tail.match(t))

    def text(self, line: Text) -> None:
        t = line.text.strip()
        if self.ended or not t or self.layout.footer.match(t):
            return
        self._last_row = None       # 표 밖 글이 나왔으면 앞 표는 끝났다
        self._run = []
        if self.heading_open:
            self.heading_open = False
            if self._heading_tail(t):
                if self.layout.title_spaces:
                    self.sub = _SPACES.sub(" ", self.sub + line.text.lstrip())       # 줄 끝 빈칸이 낱말 사이다("해약환급금 " / "미지급형)")
                    self.heading_open = T._unclosed(self.sub) > 0
                    self.sub = self.sub if self.heading_open else self.sub.strip()
                    return
                self.sub = _SPACES.sub(" ", self.sub + t).strip()
                self.bare = self.sub if self.bare else ""
                return
        if self.layout.section_end.match(t):
            self._close_note()
            self._close_lead(True)
            self._close_bare()
            self.ended = True
            return
        if self.layout.section_kind is not None and (m := self.layout.section_kind.match(t)):
            self._close_note()
            self.section, self.part, self.after_table = m.group(1), None, False
            return
        part = next((p for p in self.layout.parts if p.pattern.match(t)), None)
        if part is not None:
            self._close_note()
            self._close_lead(True)
            self._close_bare()
            self.part, self.sub, self.base = part, "", []
            if part.main:
                self.product = t
            if part.named:
                self.sub = _SPACES.sub(" ", part.pattern.match(t).group(1)).strip()
                self.heading_open = True
                if self.layout.bare_heads:
                    self.bare, self.bare_page = self.sub, line.page
                if self.layout.title_spaces and line.text[-1:].isspace() and T._unclosed(self.sub) > 0:
                    self.sub += " "
                if self.layout.title_opens:
                    self.current = None
            self.variant, self.segment, self.scopes = "", self.section, []
            self.after_table = False
            self.units, self.common, self.sharing, self.noted = {}, [], [], False
            return
        if self.layout.screens and self.part is not None and self._screen_line(line, t):
            return
        if self.layout.kind is not None and self.part is not None:
            m = self.layout.kind.match(t)
            if m:
                self._close_note()
                self.segment, self.variant = _SPACES.sub("", m.group(1)), scope_name(m.group(2))
                self.base = [(line.page, t)]        # 종 줄을 그 추출 단위의 주석으로도 남긴다
                self.after_table = False
                return
        if (self.layout.variant is not None or self.layout.scope_lines) and self.part is not None:
            scope = self._scope_line(t)
            if scope is not None:
                self._close_note()
                self._close_lead()
                self.variant = scope
                cur = self.current
                if (cur is not None and cur.covers and cur.title == self._title() and cur.label == self.part.label
                        and cur.segment == self.segment):
                    # 같은 특약의 다음 단계. 이 줄과 그 아래 "※" 문단을 그 특약의 주석으로 단다
                    self._pending.append((cur, line.page, t))
                    self.table_riders, self.after_table = [cur], True
                else:
                    self.base.append((line.page, t))
                    self.after_table = False
                return
        if self.layout.sub_head is not None:
            m = self.layout.sub_head.match(t)
            if m and self.part is not None:
                self._close_note()
                self.sub, self.base = _SPACES.sub(" ", m.group(1)).strip(), []
                self.after_table = False
                return
        if self.layout.base.match(t):
            self._close_note()
            self._close_lead()
            self.base.append((line.page, t))
            self.after_table = False
            return
        if self.note is not None and self.layout.shared_note is not None and self.layout.shared_note.match(t):
            self._close_note()          # "※" 문단 아래 "주)" 문단은 따로 단다. 앞 심사유형의 추출 단위에도 달 수 있다
        if self.note is not None:
            self.note.append(line.text if self.layout.keeps_ends else t)
            return
        if self.layout.note_resumes is not None and self._resumed(t):
            self.note, self.note_page = [line.text if self.layout.keeps_ends else t], line.page
            return
        self.leading = (self.layout.lead_notes and not self.after_table and self.part is not None and self.part.named)
        if (self.after_table or self.leading) and self.layout.note_start.match(t):
            self._close_lead(True)
            self.note, self.note_page = [line.text if self.layout.keeps_ends else t], line.page
            return
        if self.layout.lead_text and self.part is not None:
            self.lead.append((line.page, line.text if self.layout.line_ends else t))

    def _resumed(self, t: str) -> bool:
        """표가 끼어 갈린 풀이 문단의 줄인가(LifeLayout.note_resumes). 표 뒤에서 번호로 이어지는 줄이거나, 같은 특약의 둘째 표부터 그 기준 줄과
        표 사이에 나온 풀이 문단의 첫 줄이다. 앞의 것은 바로 앞 표의 특약에, 뒤의 것도 같은 특약에 단다(table_riders가 그 특약이다)."""
        assert self.layout.note_resumes is not None
        if self.after_table:
            return bool(self.layout.note_resumes.match(t))
        cur = self.current
        return bool(self.base and cur is not None and cur in self.table_riders and cur.title == self._title() and self.layout.note_start.match(t))

    def _scope_line(self, t: str) -> str | None:
        """계약 단계나 유형을 가르는 줄이면 그 아래 세부보장의 적용범위, 아니면 None.

        구분 줄이 여러 종류인 형식(LifeLayout.scope_lines)은 겹친 줄을 차례로 쌓는다. 같은 종류의 줄이 다시 나오면 그 줄과 그 뒤에 쌓인 것을 빼고
        새로 쌓는다("[최초계약]", "1종", "2종", "[갱신계약]", "1종" → 최초계약 1종, 최초계약 2종, 갱신계약, 갱신계약 1종)."""
        lay = self.layout
        for k, pattern in enumerate(lay.scope_lines):
            if m := pattern.match(t):
                at = next((i for i, (kind, _) in enumerate(self.scopes) if kind == k), len(self.scopes))
                self.scopes = self.scopes[:at] + [(k, _SPACES.sub(" ", m.group(1)).strip())]
                return scope_label(self.scopes)
        if lay.variant is None or not (m := lay.variant.match(t)):
            return None
        return m.group(1) if lay.kind is None else scope_name(m.group(1))

    def _close_note(self) -> None:
        if self.note:
            text = T.join_text("\n".join(self.note))
            if self.leading:
                self.common.append((self.note_page, text))
            else:
                riders = self.table_riders
                if self.layout.shared_note is not None and self.layout.shared_note.match(self.note[0].strip()):
                    riders = [r for r in self.sharing if r not in riders] + riders
                    self.noted = True
                for r in riders:
                    self._pending.append((r, self.note_page, text))
        self.note = None

    def _close_lead(self, back: bool = False) -> None:
        """모아 둔 표 밖 글(LifeLayout.lead_text)을 기준 줄처럼 다음 표의 특약에 건다. back이면 바로 앞 표의 특약에 단다. 앞 표가 없으면
        (문장만 있는 특약) 버리고, 그 특약은 _close_bare가 따로 본 행에 남긴다."""
        lead, self.lead = self.lead, []
        text = T.join_text("\n".join(t for _, t in lead))
        if not text:
            return
        if back:
            self._pending += [(r, lead[0][0], text) for r in self.table_riders if self.after_table]
        else:
            self.base.append((lead[0][0], text))

    def _close_bare(self) -> None:
        """표가 나오지 않은 채 끝난 특약 제목을 따로 본 행에 남긴다(LifeLayout.bare_heads)."""
        if self.bare:
            self.events.append({"쪽": self.bare_page, "이유": f"표 없이 문장만 있는 특약이라 추출 단위를 만들지 않음: {self.bare}"})
        self.bare = ""

    def _wide(self, row: Row) -> None:
        """표 너비 전체가 칸 하나인 행. 그 표의 특약에 주석으로 단다. 특약의 첫 세부보장이 아직 없으면 기준 줄처럼 다음 특약을 기다린다."""
        cur, part = self.current, self.part
        assert part is not None
        text = T.join_text(row.wide)
        if cur is not None and cur.covers and (cur.title, cur.label, cur.segment) == (self._title(), part.label, self.segment):
            self._pending.append((cur, row.page, text))
        else:
            self.base.append((row.page, text))

    def _screen_line(self, line: Text, t: str) -> bool:
        """심사유형 줄("가. 간편심사형", "① 일반심사형"), 계약 단계 줄, 보장계약 줄을 읽는다(LifeLayout.screens). 그런 줄이 아니면 거짓.

        심사유형은 추출 단위의 형이 된다. 계약 단계는 세부보장의 적용범위가 되고, 단계 줄과 보장계약 줄은 그 특약의 추출 단위마다 주석으로
        단다. 보장계약이나 단계가 바뀌면 심사유형은 비운다(그 아래에 심사유형 줄이 다시 나온다)."""
        lay = self.layout
        m = _SCREEN_LINE.match(t)
        if m and m.group(1) in lay.screens:
            self._close_note()
            self.sharing = [r for r in self.table_riders if r.segment] if self.segment and not self.noted else []
            self.segment, self.noted, self.after_table = m.group(1), False, False
            return True
        stage = lay.variant.match(t) if lay.variant is not None else None
        if stage is None and (lay.cover_line is None or not lay.cover_line.match(t)):
            return False
        self._close_note()
        if stage is not None:
            self.variant = _SPACES.sub(" ", stage.group(1))
        self.common.append((line.page, t))
        self.segment, self.sharing, self.noted, self.after_table = "", [], False, False
        return True

    # -- 표 ----------------------------------------------------------------
    def table(self, table: Table) -> None:
        self._close_note()
        self._close_lead()
        self.bare = ""
        if self.ended:
            return
        if self.part is None:
            self.events.append({"쪽": table.page, "이유": "소절 제목(주계약, 선택특약) 앞의 표라 읽지 않음"})
            return
        self.table_riders = []
        if table.head and not table.headless:
            self.base.append((table.page, table.head))
        if table.items:
            self._last_row = None               # 치료항목 표의 행은 쪽 끝에서 잘리지 않는다
            if self.base:
                self.variant = base_scope(self.base[-1][1])
        for row in table.rows:
            if row.wide:
                self._wide(row)
        for i, row in enumerate(r for r in table.rows if not r.wide):
            if table.mode == "급부":
                self._cover_row(table, i, row)
            else:
                self._rider_row(table, i, row)
        if self.layout.wide_cuts is not None:
            for text in (T.join_text(r.wide) for r in table.rows if r.wide):
                if self.layout.wide_cuts.match(text):
                    for c in self._run:
                        c.amount = "\n".join(x for x in (c.amount, text) if x)
        self.after_table = True

    def _start(self, title: str, only: str, page: int) -> _Rider:
        self._flush_group()
        part = self.part
        assert part is not None
        r = _Rider(title, only, part.label, part.main, last_page=page, segment=self.segment)
        self.riders.append(r)
        for p, text in self.base:
            self._pending.append((r, p, text))
        self.base = []
        self.current = r
        self.group, self.pure = "", False
        return r

    def _unit(self, title: str, row: Row) -> Row:
        """LifeLayout.screens인 형식에서 이 행을 담을 추출 단위를 고른다. 같은 제목 아래 같은 심사유형의 추출 단위가 있으면 이어 쓰고 없으면 새로 연다.
        지급사유 칸 왼쪽의 심사유형 칸(Row.only)은 그 행의 심사유형이다. 심사유형을 뗀 행을 돌려준다."""
        title, segment, inner = title.strip(), self.segment, _SPACES.sub("", row.only)
        if inner in self.layout.screens:
            segment, row = inner, replace(row, only="")
        group = self.group
        unit = self.units.get(segment)
        if unit is None:
            unit = self._start(title, "", row.page)
            unit.segment = segment
            self.units[segment] = unit
        self.current = unit
        self.group = group              # 이름 칸이 병합된 둘째 행은 심사유형이 달라도 앞 행의 이름을 물려받는다
        for page, text in self.common[unit.given:]:
            self._pending.append((unit, page, text))
        unit.given = len(self.common)
        return row

    def _amount(self, row: Row) -> str:
        return amount_text(row.amounts, self.layout.keeps_ends, self.layout.line_spaces)

    def _touch(self, r: _Rider, page: int) -> None:
        r.last_page = max(r.last_page, page)
        if r not in self.table_riders:
            self.table_riders.append(r)

    def _add(self, r: _Rider, name: str, reason: list[str], row: Row, only: str = "") -> None:
        paragraphs = [_paragraph(reason)] if reason else []
        if self.held is not None:
            paragraphs = [self.held[1]] + paragraphs        # 묶음 행의 지급사유(그 아래 세부보장 모두에 걸리는 조건)
            self.held_used = True
        r.covers.append(_Cover(name, [p for p in paragraphs if p], self._amount(row), row.page, only))
        self._run.append(r.covers[-1])
        self._touch(r, max(row.page, row.last))

    def _flush_group(self) -> None:
        """지급사유가 있는데 지급금액이 빈 묶음 행 가운데, 이름을 물려받는 행이 뒤따르지 않은 것은 세부보장 하나로 남긴다."""
        held, self.held = self.held, None
        if held is not None and not self.held_used and self.current is not None:
            name, reason, row, only = held[0], held[1], held[2], held[3]
            self.current.covers.append(_Cover(name, [reason], self._amount(row), row.page, only))
            self._touch(self.current, row.page)
        self.held_used = False

    def _continuation(self, table: Table, i: int, row: Row, lines: list[str]) -> bool:
        """머리행 없이 이어진 표의 첫 행이 앞 쪽 마지막 행의 잘린 뒷부분인가. 이름 칸과 지급금액이 비었고, 지급사유가
        세부보장 이름이나 종 표시, 대상 표시("[")로 시작하지 않는다."""
        if not (table.headless and i == 0 and self.current is not None and self.current.covers):
            return False
        if (row.name or "").strip() or self._amount(row):
            return False
        first = lines[0] if lines else ""
        return bool(first) and not (self.layout.cover_mark.match(first) or self.layout.sub_mark.match(first)
                                    or first.startswith("["))

    def _scope(self, lines: list[str]) -> tuple[str, list[str]]:
        """지급사유 첫머리의 종 표시 줄("[1종,2종]")을 뗀다."""
        if lines:
            m = _SCOPE_LINE.match(lines[0].strip())
            if m:
                return scope_text(m.group(1)), lines[1:]
        return "", lines

    def _rider_for(self, table: Table, i: int, row: Row) -> _Rider:
        """이 행의 특약. 이름 칸에 새 이름이 적혀 있으면 새 특약을 연다.

        - 머리행이 있는 표는 새 특약의 표다. 첫 행의 이름 칸이 비었으면(병합된 이름 칸의 글자가 다음 쪽에 찍힌 경우)
          이름 없는 특약을 열고, 이어진 표에서 이름이 나오면 그 이름을 단다.
        - 이름이 묶는 중인 특약과 같으면(이어진 표나 머리행을 되풀이한 표) 그 특약이 이어진다.
        """
        name = (row.name or "").strip()
        title, only = clean_name(row.name or "") if name else ("", "")
        current = self.current
        same = current is not None and bool(title) and T.name_key(title) == T.name_key(current.title)
        if i == 0 and not table.headless and not same:
            return self._start(title, only, row.page)
        if not title or same:
            return current if current is not None else self._start("", "", row.page)
        assert current is not None
        if not current.title:
            current.title, current.only = title, only       # 이름 칸이 뒤에서야 나온 특약
            return current
        if table.headless:
            self.events.append({"쪽": row.page, "이유": f"이어진 표에서 특약 이름이 바뀜: {title}"})
        return self._start(title, only, row.page)

    def _rider_row(self, table: Table, i: int, row: Row) -> None:
        lines = [l.strip() for l in row.reason.split("\n") if l.strip()]
        if self._continuation(table, i, row, lines):
            r = self.current
            assert r is not None
            r.covers[-1].reason.append(_paragraph(lines))
            self._touch(r, row.page)
            self.events.append({"쪽": row.page, "이유": "앞 쪽에서 잘린 행의 뒷부분을 앞 세부보장에 이음"})
            return
        r = self._rider_for(table, i, row)
        if not lines:
            if self._amount(row) and r.covers:
                last = r.covers[-1]
                last.amount = "\n".join(x for x in (last.amount, self._amount(row)) if x)
                self._touch(r, row.page)
                self.events.append({"쪽": row.page, "이유": "지급사유 없이 지급금액만 있는 행을 앞 세부보장에 이음"})
            return
        only, lines = self._scope(lines)
        if lines and self.layout.cover_mark.match(lines[0]):
            self._flush_group()
            head, rest = _name_lines([self.layout.cover_mark.sub("", lines[0])] + lines[1:])
            m = _SCOPE_HEAD.match(head.strip())
            if m:
                only = only or scope_text(m.group(1))
                head = head.strip()[m.end():]
            cover, _ = clean_name(head)
            if not rest:
                self.group, self.pure = cover, True       # "□ 이름"만 적힌 묶음 행
                if self._amount(row):
                    self.events.append({"쪽": row.page, "이유": f"묶음 행에 지급금액이 있음(세부보장으로 보지 않음): {cover}"})
                return
            if not self._amount(row):
                # 지급금액이 빈 "□ 이름 + 지급사유" 행. 아래 행들이 이름을 물려받으면 이 지급사유는 그 행들 모두의 조건이다
                self.group, self.pure = cover, True
                self.held, self.held_used = (cover, _paragraph(rest), row, only), False
                return
            self.group, self.pure = cover, False
            self._add(r, cover, rest, row, only)
            return
        if self.pure and lines and self.layout.sub_mark.match(lines[0]):
            head, rest = _name_lines([self.layout.sub_mark.sub("", lines[0])] + lines[1:])
            sub, _ = clean_name(head)
            if sub and not _SENTENCE.search(sub) and not _QUOTE_START.match(sub) and len(sub) <= 60:
                self._add(r, f"{self.group} {sub}", rest, row, only)
                return
        self._add(r, self.group, lines, row, only)

    def _cover_row(self, table: Table, i: int, row: Row) -> None:
        part = self.part
        assert part is not None
        title = self.sub or part.rider
        lines = self._reason_lines(row)
        # 줄 끝 빈칸이 그대로 적힌 형식(spaced_ends)은 문장 가운데서 잘린 두 토막을 문단으로 나누지 않고 아래 _cut에서 한 문장으로 잇는다
        if self._continuation(table, i, row, lines) and not (self.layout.spaced_ends and self._cut(table, i, row)):
            r = self.current
            assert r is not None
            r.covers[-1].reason.append(_paragraph(lines))
            self._touch(r, row.page)
            self.events.append({"쪽": row.page, "이유": "앞 쪽에서 잘린 행의 뒷부분을 앞 세부보장에 이음"})
            return
        if self.layout.screens and self._cut(table, i, row):
            # 행이 쪽 끝에서 잘려 다음 쪽 머리행 아래로 이어졌다. 구분 칸의 글("혈전복합" / "치료")도 잘려 있다
            prev, group = self._last_row
            self.current.covers.pop()
            self.group = group
            self.events.append({"쪽": row.page, "이유": "앞 쪽 끝에서 잘린 행을 다음 쪽 첫 행과 이어 세부보장 하나로 읽음"})
            row = _merge_spans(prev, row)
            lines = self._reason_lines(row)
            self._touch(self.current, table.page)
        elif self.layout.screens:
            row = self._unit(title, row)
        elif (self.current is None or self.current.title != title or self.current.label != part.label
                or self.current.segment != self.segment):
            self._start(title, "", row.page)
        elif self.base:
            # 같은 특약의 다음 표("■ 연장전환형 계약" 아래 표) 위 기준 줄은 그 특약에 단다
            for p, text in self.base:
                self._pending.append((self.current, p, text))
            self.base = []
        elif self._cut(table, i, row):
            # 앞 쪽 마지막 행이 쪽 끝에서 잘렸다. 그 행으로 만든 세부보장을 빼고 두 토막을 이은 행으로 다시 만든다
            prev, group = self._last_row
            self.current.covers.pop()
            self.group = group
            self._touch(self.current, row.page)
            self.events.append({"쪽": row.page, "이유": "앞 쪽 끝에서 잘린 행을 다음 쪽 첫 행과 이어 세부보장 하나로 읽음"})
            row = _merge_rows(prev, row, bool(self.layout.item_word), self.layout.free_labels)
            lines = self._reason_lines(row)
        r = self.current
        assert r is not None
        if not lines and not self._amount(row):
            return
        if self.layout.repeat_head and not table.items:
            self._last_row = (row, self.group)
        only, lines = self._scope(lines)
        if (row.name or "").strip():
            name, name_only = clean_name(row.name or "")
            if self.layout.name_clause is not None and (plain := self.layout.name_clause.sub("", name)) and plain != name:
                self.events.append({"쪽": row.page, "이유": f"이름 끝의 약관 조항 번호를 떼고 {plain!r}로 적음"})
                name = plain
            self.group = name
            only = only or name_only
        if row.only:
            self.events.append({"쪽": row.page, "이유": f"지급사유 칸 왼쪽의 표시 {row.only!r}를 적용범위 {scope_name(row.only)!r}로 적음"})
        self._add(r, self.group, lines, row, only or scope_name(row.only) or self.variant)

    def _reason_lines(self, row: Row) -> list[str]:
        """지급사유 칸의 줄들. line_ends이면 줄 끝 빈칸을 남긴다(tables.join_text가 낱말 사이로 읽는다). "머리: 글"로 적은 칸
        (LifeLayout.item_heads, side_col, reason_head) 사이의 빈 줄은 남겨 줄마다 문단이 되게 한다."""
        if (self.layout.item_heads or self.layout.side_col or self.layout.reason_head[0]) and "\n\n" in row.reason:
            return row.reason.strip("\n").split("\n")
        return [l.lstrip() if self.layout.keeps_ends else l.strip() for l in row.reason.split("\n") if l.strip()]

    def _cut(self, table: Table, i: int, row: Row) -> bool:
        """쪽마다 머리행을 다시 적는 요약서(LifeLayout.repeat_head)에서 머리행 아래 첫 행이 앞 쪽 마지막 행의 잘린 뒷부분인가.
        앞 표 뒤에 표 밖 글(풀이 문단, 제목, 기준 줄)이 없었을 때만 보고, 표시는 _row_cut이 정한다. 머리행 없이 이어진 표는
        LifeLayout.headless_cut일 때만 본다."""
        if not (self.layout.repeat_head and i == 0 and self._last_row is not None):
            return False
        if table.headless and not self.layout.headless_cut:
            return False
        cur = self.current
        if cur is None or not cur.covers:
            return False
        if self.layout.side_col and not (row.name or "").strip() and not self._amount(row):
            return True         # 지급사유 앞의 칸("신체부위") 목록만 다음 쪽으로 넘어온 행
        return _row_cut(self._last_row[0], row)

    # -- 마무리 ------------------------------------------------------------
    def _drop_simple_only(self) -> None:
        """풀이 문단에서 간편심사형으로 가입할 때만 걸리는 항목(LifeLayout.simple_only)을 뺀다. 뺀 항목은 따로 본 행에 남긴다."""
        assert self.layout.simple_only is not None
        for i, (r, page, text) in enumerate(self._pending):
            lines = text.split("\n")
            left = [x for x in lines if not self.layout.simple_only.match(x)]
            if len(left) < len(lines):
                self._pending[i] = (r, page, "\n".join(left))
                self.events.append({"쪽": page, "이유": f"일반심사 상품의 요약서라 간편심사형 가입 시의 풀이 항목 {len(lines) - len(left)}개를 뺌: {r.title}"})

    def _merge_scopes(self, r: _Rider) -> None:
        """적용범위만 다르고(LifeLayout.one_scope) 이름, 지급사유, 지급금액이 빈칸을 빼고 같은 세부보장을 하나로 적는다."""
        assert self.layout.one_scope is not None
        seen: dict[tuple[str, ...], _Cover] = {}
        covers = []
        for c in r.covers:
            key = (T.squash(c.name), T.squash("\n".join(c.reason)), T.squash(c.amount))
            first = seen.get(key) if self.layout.one_scope.match(c.only) else None
            if first is not None and c.only not in first.only.split("/"):
                first.only += f"/{c.only}"
                self.events.append({"쪽": c.page, "이유": f"적용범위만 다른 같은 세부보장이라 {first.page}쪽의 것과 하나로 적음({first.only}): {c.name}"})
                continue
            if self.layout.one_scope.match(c.only):
                seen[key] = c
            covers.append(c)
        r.covers = covers

    @staticmethod
    def _mark_lowest(r: _Rider) -> None:
        """기준 가입금액이 둘 이상인 특약의 가장 낮은 기준에 표시를 붙인다(LifeLayout.lowest_base)."""
        amounts = {c.only: m for c in r.covers if (m := base_manwon(c.only)) is not None}
        if len(set(amounts.values())) < 2:
            return
        low = min(amounts.values())
        for c in r.covers:
            if amounts.get(c.only) == low:
                c.only = LOWEST + c.only

    def _split_screens(self) -> None:
        """한 표에 한 심사유형에만 걸리는 단서가 있는 추출 단위를 심사유형마다 하나씩으로 나눈다(LifeLayout.screen_only).

        걸리지 않는 심사유형의 추출 단위에서는 그 단서를 지급금액에서 뺀다. 남은 글자와 주석은 그대로다."""
        only = self.layout.screen_only
        if only is None:
            return
        copies: dict[int, list[_Rider]] = {}
        out: list[_Rider] = []
        for r in self.riders:
            if r.segment or not any(only.search(c.amount) for c in r.covers):
                out.append(r)
                continue
            mine = []
            for screen in self.layout.screens:
                def keep(m: re.Match, screen: str = screen) -> str:
                    return m.group(0) if m.group(1) == screen else ""
                mine.append(replace(r, segment=screen, covers=[
                    replace(c, amount="\n".join(only.sub(keep, line).strip() for line in c.amount.split("\n"))) for c in r.covers]))
            copies[id(r)] = mine
            out += mine
            self.events.append({"쪽": r.covers[0].page, "이유": f"한 표에 한 심사유형에만 걸리는 단서가 있어 심사유형마다 추출 단위를 나눔: {r.title}"})
        self._pending = [(k, page, text) for r, page, text in self._pending for k in copies.get(id(r), [r])]
        self.riders = out

    def finish(self) -> Result:
        self._close_note()
        self._close_lead(True)
        self._close_bare()
        self._flush_group()
        self._split_screens()
        riders: list[T.Rider] = []
        kept: dict[int, T.Rider] = {}
        if self.layout.simple_only is not None and self.product and "간편" not in self.product:
            self._drop_simple_only()
        for r in self.riders:
            if not r.covers:
                continue
            if self.layout.one_scope is not None:
                self._merge_scopes(r)
            if self.layout.lowest_base:
                self._mark_lowest(r)
            covers = tuple(T.Cover(c.name or r.title, "\n".join(c.reason), c.amount, c.page, c.only)
                           for c in r.covers)
            if not r.title:
                self.events.append({"쪽": covers[0].page, "이유": f"특약 이름 칸을 읽지 못해 첫 세부보장 이름을 제목으로 씀: {covers[0].name}"})
            title = r.title or covers[0].name
            covers = tuple(c if c.name else T.Cover(title, c.reason, c.amount, c.page, c.only) for c in covers)
            rider = T.Rider(title, covers, covers[0].page, max(r.last_page, covers[-1].page), r.label, r.only,
                            r.segment, r.main)
            riders.append(rider)
            kept[id(r)] = rider
        notes = [{"쪽": page, "형": r.segment, "특약머리": kept[id(r)].title, "글": text}
                 for r, page, text in self._pending if id(r) in kept and text]
        return Result(riders, notes, check_names(riders, self.layout.plain_words), self.events)


def pieces(items: Iterable[Text | Table], layout: LifeLayout = SAMSUNGLIFE) -> Result:
    """쪽 순서로 읽은 표 밖 글 줄과 표에서 조각과 주석을 만든다."""
    b = _Builder(layout)
    for item in items:
        if isinstance(item, Table):
            b.table(item)
        else:
            b.text(item)
    return b.finish()


# ---------------------------------------------------------------------------
# 이름 점검
# ---------------------------------------------------------------------------

def name_faults(name: str) -> list[str]:
    """이름 하나의 깨짐. 괄호가 안 닫힘, 두 이름이 붙음, 이름에 문장이 섞임."""
    out = []
    if T._unclosed(name) != 0 or T._unopened(name):
        out.append("괄호가 안 닫힘")
    if name.count("□") or len(_ENDINGS.findall(re.sub(r"\[[^\[\]]*\]|\([^()]*\)", "", name))) >= 2:
        out.append("두 이름이 붙음")
    if re.search(r"지급|경우|되고|되었|확정시|로써|한하여|피보험자", name):
        out.append("이름에 문장이 섞임")
    return out


def check_names(riders: Sequence[T.Rider], plain: re.Pattern | None = None) -> list[dict[str, Any]]:
    """특약 이름과 세부보장 이름의 깨짐을 모은다. 세부보장 이름은 reader_rows.name_problem(뒤 단계가 행을 보류하는 검사)도 본다.

    묶음 이름과 하위 이름을 빈칸 하나로 이은 세부보장 이름("통합가나진단보험금 가나 진단보험금")은 끝말("보험금")이 둘인 것이
    정상이다. 그래서 빈칸이 든 이름은 끝말 수로는 붙은 이름으로 세지 않는다("□"가 들어 있으면 센다).
    """
    out: list[dict[str, Any]] = []
    for i, r in enumerate(riders, 1):
        for fault in name_faults(plain.sub("", r.title) if plain is not None else r.title):
            out.append({"번호": f"R{i:03d}", "쪽": r.first_page, "이름": r.title, "문제": f"특약 이름: {fault}"})
        for j, c in enumerate(r.covers, 1):
            faults = name_faults(c.name)
            if " " in c.name and "두 이름이 붙음" in faults and not c.name.count("□"):
                faults.remove("두 이름이 붙음")
            problem = RR.name_problem(RR.CoverView(RR.number(i, j), c.name, c.reason, c.amount, c.page, c.only))
            if problem:
                faults.append(problem)
            for fault in faults:
                out.append({"번호": RR.number(i, j), "쪽": c.page, "이름": c.name, "문제": fault})
    return out


def amount_kind(text: str) -> str:
    """지급금액 글의 어림 꼴. 가입금액 비율(%, 가입금액, 지급률), 금액(만원, 원), 그 밖."""
    flat = _SPACES.sub("", text)
    if re.search(r"%|가입금액|지급률|약정보험료", flat):
        return "비율"
    if re.search(r"\d\s*(?:만|원|万)", flat):
        return "금액"
    return "그 밖"


def stats(result: Result) -> dict[str, Any]:
    """조각 수, 세부보장 수, 주계약 조각, 이름이 같은 세부보장 묶음 수, 지급금액 꼴의 분포, 이름 깨짐 수."""
    riders = result.riders
    same_groups = same_lines = 0
    for r in riders:
        counts = Counter(T.squash(c.name) for c in r.covers)
        dup = [n for n in counts.values() if n > 1]
        same_groups += len(dup)
        same_lines += sum(dup)
    kinds = Counter(amount_kind(c.amount) for r in riders for c in r.covers)
    faults = Counter(i["문제"].split(":")[0] if i["문제"].startswith("보류") else i["문제"] for i in result.issues)
    return {
        "조각": len(riders),
        "세부보장": sum(len(r.covers) for r in riders),
        "주계약 조각": [r.title for r in riders if r.main],
        "주계약 세부보장": sum(len(r.covers) for r in riders if r.main),
        "종 표시가 붙은 조각": sum(1 for r in riders if r.only),
        "종 표시가 붙은 세부보장": sum(1 for r in riders for c in r.covers if c.only),
        "이름같은 묶음": same_groups,
        "이름같은 줄": same_lines,
        "머리 없는 하위 칸 세부보장": sum(1 for r in riders for c in r.covers if f"{UNLABELED} 1:" in c.amount),
        "지급금액 꼴": dict(sorted(kinds.items())),
        "이름 깨짐": dict(sorted(faults.items())),
        "주석": len(result.notes),
        "기준 줄": dict(sorted(Counter(_SPACES.sub("", n["글"]) for n in result.notes
                                    if n["글"][:1] in "[(（" and "기준" in n["글"] and not n["글"].startswith("(주)")).items())),
        "같은 제목 조각": sorted(t for t, n in Counter(r.title for r in riders).items() if n > 1),
    }


# ---------------------------------------------------------------------------
# PDF에서 읽기 (pdfplumber를 쓰는 부분)
# ---------------------------------------------------------------------------

_SNAP = T._SNAP
_LABEL = re.compile(r"이내|초과|경과|기간\s*중|확정\s*시|이후|이전|미만|이상")
_MONEY = re.compile(r"\d[\d,.]*\s*(?:만|원|万|%)")
_ROW_LABEL = re.compile(_LABEL.pattern + r"|까지|부터")


@dataclass(frozen=True)
class _Columns:
    """작은 표의 칸 자리."""
    left: float                 # 이름 칸 왼쪽(표 왼쪽)
    reason: float               # 지급사유 칸 왼쪽
    subs: tuple[float, ...]     # 지급금액 하위 칸의 왼쪽들과 표 오른쪽
    labels: tuple[str, ...]     # 하위 칸 머리. 하위 칸이 하나면 ("",)
    mode: str                   # "특약" 또는 "급부"
    head: str = ""              # 지급금액 머리 칸의 덧글
    pair: bool = False          # 첫 하위 칸이 머리 있는 구분 칸("재해골절 등급")이다. 행마다 그 칸의 글과 금액 칸을 짝짓는다
    items: bool = False         # 첫 하위 칸이 치료 항목 칸(LifeLayout.item_word)이다. 항목마다 오른쪽 칸들의 금액을 짝짓는다
    side: tuple[float, str] | None = None      # 이름 칸과 지급사유 칸 사이의 칸(LifeLayout.side_col)의 (왼쪽, 머리)

    @property
    def right(self) -> float:
        return self.subs[-1]


def _chars_in(chars: list[dict], x0: float, x1: float, y0: float, y1: float) -> list[dict]:
    return [c for c in chars if x0 <= c["at"][0] < x1 and y0 <= c["at"][1] < y1]


def _lines_in(chars: list[dict], x0: float, x1: float, y0: float, y1: float, gaps: bool = True) -> list[str]:
    """칸의 줄들. gaps가 거짓이면 글자 사이가 벌어진 자리를 빈칸으로 보지 않고 PDF에 적힌 빈칸만 읽는다(LifeLayout.line_spaces)."""
    return [l.text for l in T._text_lines(_chars_in(chars, x0, x1, y0, y1), gaps)]


def _cell_words(chars: list[dict], row: Any) -> list[tuple[Sequence[float], str]]:
    return [(cell, T.squash("".join(c["text"] for c in T._within(chars, cell)))) for cell in row.cells if cell is not None]


def _label(lines: Sequence[str]) -> str:
    """하위 칸 머리 글. 첫 줄 뒤는 빈칸 하나, 그 뒤 줄은 붙여 쓴다(좁은 칸이라 낱말 가운데서 줄이 바뀐다).
    "1년이내" / "최초 암진단확" / "정시" → "1년이내 최초 암진단확정시"."""
    lines = [l.strip() for l in lines if l.strip()]
    return (lines[0] + (" " + "".join(lines[1:]) if lines[1:] else "")) if lines else ""


def _header(t: Any, chars: list[dict], v: list[dict], layout: LifeLayout,
            part: Part | None, h: Sequence[dict] = ()) -> tuple[_Columns, float, float] | None:
    """머리행이 있는 표이면 (칸 자리, 본문 시작 높이, 지급금액 본문 시작 높이)."""
    rows = list(t.rows)
    for k, row in enumerate(rows[:2]):
        words = _cell_words(chars, row)
        reason = next((c for c, w in words if w == layout.reason_word or w in layout.reason_more), None)
        amount = next(((c, w) for c, w in words if layout.amount_word in w or any(a in w for a in layout.amount_more)),
                      None)
        if reason is None or amount is None or not reason[0] < amount[0][0]:
            continue
        mode = ""
        for c, w in words:
            if w in layout.rider_words:
                mode = "특약"
            elif w in layout.cover_words:
                mode = "급부"
        if not mode:
            mode = "급부" if part is not None and part.main and part.rider else "특약"
        acell, aword = amount
        head = ""
        if aword != layout.amount_word and aword not in layout.amount_more:
            head = " ".join(_lines_in(chars, acell[0], acell[2], acell[1], acell[3]))
        body_top = reason[3]
        if layout.item_word:
            found = _item_columns(t, rows[k + 1:k + 2], chars, acell, layout.item_word)
            if found is not None:
                subs, names, low = found
                return _Columns(t.bbox[0], reason[0], subs, names, mode, head, False, True), body_top, low
        if layout.label_spans:
            return _span_columns(t, words, chars, v, reason, acell, mode, head), body_top, max(acell[3], reason[3])
        # 지급금액 머리 아래의 하위 칸 머리 행들(1년이내 | 1년초과)
        subs_rows: list[list[Sequence[float]]] = []
        for row2 in rows[k + 1:k + 4] if layout.sub_heads else ():
            cells = [c for c in t.cells if abs(c[1] - row2.bbox[1]) <= _SNAP and c[0] >= acell[0] - _SNAP]
            texts = [" ".join(_lines_in(chars, c[0], c[2], c[1], c[3])) for c in cells]
            named = [_LABEL.search(x) or (layout.amount_heads is not None and layout.amount_heads.search(x)) for x in texts]
            if not cells or not all(x and ok and not _MONEY.search(x) for x, ok in zip(texts, named)):
                break
            subs_rows.append(cells)
        if subs_rows:
            xs = sorted({round(c[0], 1) for cells in subs_rows for c in cells})
            subs = tuple(xs) + (t.bbox[2],)
            labels = []
            for a, b in zip(subs, subs[1:]):
                parts = [_label(_lines_in(chars, c[0], c[2], c[1], c[3])) for cells in subs_rows for c in cells
                         if abs(c[0] - a) <= _SNAP or (c[0] < a - _SNAP and c[2] > b - _SNAP)]
                labels.append(_SPACES.sub(" ", " ".join(parts)).strip())
            amount_top = max(c[3] for c in subs_rows[-1])
        else:
            amount_top = acell[3]
            if layout.wide_rows and len(rows) > k + 1 and _is_wide(v, (rows[k + 1].bbox[1] + rows[k + 1].bbox[3]) / 2, t.bbox,
                                                               reason[0], acell[0]):
                amount_top = rows[k + 1].bbox[3]        # 머리행 바로 아래가 표 너비 전체인 행이면 하위 칸 세로선은 그 아래에서 시작한다
            # 하위 칸 머리 없이 세로선만 있는 표. 머리 대신 칸 차례를 적는다
            inner = sorted({round(e["x0"], 1) for e in v if acell[0] + 2 * _SNAP < e["x0"] < t.bbox[2] - 2 * _SNAP
                            and e["top"] <= amount_top + 2 * _SNAP and e["bottom"] > amount_top + 5})
            if inner and _nested_amounts(chars, h, v, (acell[0], t.bbox[2], amount_top, t.bbox[3]), layout) is not None:
                inner = []
            subs = (acell[0], *inner, t.bbox[2])
            labels = [""] if not inner else [f"{layout.unlabeled} {n}" for n in range(1, len(subs))]
            middle = _middle_cell(words, reason, acell) if layout.label_col and not inner else None
            if middle is not None:
                # 지급사유 칸과 지급금액 칸 사이의 구분 칸("재해골절 등급"). 지급사유 칸은 그 칸 왼쪽에서 끝난다
                cell = middle
                text = _label(_lines_in(chars, cell[0], cell[2], cell[1], cell[3]))
                return (_Columns(t.bbox[0], reason[0], (cell[0], acell[0], t.bbox[2]), (text, ""), mode, head, True),
                        body_top, max(amount_top, cell[3]))
        side = None
        if layout.side_col:
            name = next((c for c, w in words if w in layout.cover_words), None)
            between = [(c, w) for c, w in words if name is not None and c[0] >= name[2] - _SNAP and c[2] <= reason[0] + _SNAP and w]
            side = (between[0][0][0], between[0][1]) if len(between) == 1 else None
        return _Columns(t.bbox[0], reason[0], subs, tuple(labels), mode, head, side=side), body_top, amount_top
    return None


def _split_amount(t: Any, chars: list[dict], h: list[dict], v: list[dict], cols: _Columns, layout: LifeLayout) -> _Columns:
    """머리행 없이 이어진 표의 지급금액 칸이 세로선으로 갈렸는지 그 표의 선으로 다시 본다(LifeLayout.free_labels). 앞 쪽에는 머리행만 있고
    본문이 다음 쪽에서 시작하면 앞 표에서 물려받은 칸 자리에 하위 칸이 없다. 지급금액 칸 안의 작은 표(nested_head)의 세로선은 하위 칸이 아니다."""
    top = t.bbox[1]
    if t.rows and _is_wide(v, (t.rows[0].bbox[1] + t.rows[0].bbox[3]) / 2, t.bbox, cols.reason, cols.subs[0]):
        top = t.rows[0].bbox[3]
    inner = sorted({round(e["x0"], 1) for e in v if cols.subs[0] + 2 * _SNAP < e["x0"] < t.bbox[2] - 2 * _SNAP
                    and e["top"] <= top + 2 * _SNAP and e["bottom"] > top + 5})
    if inner and _nested_amounts(chars, h, v, (cols.subs[0], t.bbox[2], top, t.bbox[3]), layout) is not None:
        inner = []
    labels = tuple(f"{layout.unlabeled} {n}" for n in range(1, len(inner) + 2)) if inner else ("",)
    return replace(cols, subs=(cols.subs[0], *inner, t.bbox[2]), labels=labels)


def _is_wide(v: list[dict], y: float, box: Sequence[float], *inner: float) -> bool:
    """높이 y에서 표(box)가 칸 하나인가. 왼쪽 끝과 오른쪽 끝에만 세로선이 있고 안쪽 칸 경계(inner)에는 없다."""
    return _has_v(v, box[0], y) and not any(_has_v(v, x, y) for x in inner)


_ITEM_GROUP_END = re.compile(r"(?:치료|검사)\)$")      # 치료항목 표의 구분 칸이 끝난 글("가나 통합치료 (주요치료)")


def _item_table(t: Any, chars: list[dict], h: list[dict], v: list[dict], layout: LifeLayout, page: int,
                state: dict[str, Any]) -> Table | None:
    """치료항목마다 한 행인 표(LifeLayout.item_heads)를 읽는다. 머리가 다르면 None.

    항목 이름이 세부보장 이름이고 지급금액 칸이 지급금액이다. 나머지 칸(구분, 지급방식, 대상질병)은 지급사유에 "머리: 글" 줄로 적는다.
    여러 행에 걸쳐 병합된 칸은 행마다 되풀이한다. 병합된 칸이 쪽 경계에서 갈리면 글자도 두 쪽으로 갈리거나 한쪽에만 찍힌다. 두 쪽의
    토막을 이은 글을 양쪽 행에 모두 적고, 고친 앞 쪽 표는 state["items"]["swap"]에 (옛 표, 새 표)로 남겨 read_events가 바꿔 넣는다.
    """
    rows = list(t.rows)
    heads = sorted((c for c in rows[0].cells if c is not None), key=lambda c: c[0]) if rows else []
    texts = [" ".join(l.strip() for l in _lines_in(chars, c[0], c[2], c[1], c[3])) for c in heads]
    n = len(layout.item_heads)
    if not n or tuple(T.squash(x) for x in texts[:n]) != layout.item_heads:
        return None
    xs = [c[0] for c in heads] + [t.bbox[2]]
    top, bottom = max(c[3] for c in heads), t.bbox[3]
    columns = [[(band, T.join_text("\n".join(_spaced_lines(layout)(chars, xs[k], xs[k + 1], *band))).replace("\n", " "))
                for band in _spans(h, xs[k], xs[k + 1], top, bottom)] for k in range(len(heads))]
    before = state.get("items") or {}
    swap = None
    if (before.get("page") == page - 1 and before["heads"] == texts and before["last"]
            and not any(c["at"][1] < t.bbox[1] - _SNAP for c in chars if c["text"].strip())):
        if _join_cut_cells(before["columns"], columns):
            swap = (before["table"], _item_rows(page - 1, texts, before["columns"]))
    table = _item_rows(page, texts, columns)
    state["items"] = {"page": page, "heads": texts, "columns": columns, "table": table, "swap": swap,
                      "last": not any(c["at"][1] > t.bbox[3] + _SNAP for c in chars if c["text"].strip())}
    return table


def _join_cut_cells(before: list[list[Any]], columns: list[list[Any]]) -> bool:
    """앞 쪽 마지막 칸과 이 쪽 첫 칸이 쪽 경계에서 갈린 칸 하나이면 두 토막을 이은 글을 양쪽에 적는다. 앞 쪽 칸이 바뀌었으면 참.

    구분 칸은 한쪽이 비었거나 앞 토막이 "(…치료)", "(…검사)"로 끝나지 않으면 갈린 것이다. 구분이 이어질 때만 다른 칸도 본다: 한쪽이
    비었거나, 앞 토막이 쉼표로 끝나거나, 뒤 토막이 여는 괄호로 시작한다. 항목 이름과 지급금액 칸은 비었을 때만 본다(항목 이름은 보지 않는다).
    """
    changed = False
    for k, (old, new) in enumerate(zip(before, columns)):
        if k == 1 or not old or not new:
            continue
        (band1, a), (band2, b) = old[-1], new[0]
        if k == 0:
            cut = not a or not b or not _ITEM_GROUP_END.search(a)
            if not cut:
                return False
        else:
            cut = not a or not b or (k != 3 and (a.endswith(",") or b.startswith("(")))
        if cut:
            text = " ".join(x for x in (a, b) if x)
            old[-1], new[0] = (band1, text), (band2, text)
            changed = changed or text != a
    return changed


def _item_rows(page: int, texts: Sequence[str], columns: list[list[Any]]) -> Table:
    """치료항목 표의 칸들을 항목마다 한 행으로 편다. columns는 열마다 ((위, 아래), 글)들이다."""
    def at(k: int, y: float) -> str:
        return next((text for (a, b), text in columns[k] if a - _SNAP <= y <= b + _SNAP), "")

    out = []
    for (a, b), name in columns[1]:
        y = (a + b) / 2
        # 줄마다 문단으로 남도록 빈 줄을 끼운다(tables.join_text는 빈 줄 다음에서만 줄을 바꾼다)
        reason = "\n\n".join(f"{texts[k]}: {at(k, y)}" for k in range(len(texts)) if k not in (1, 3) and at(k, y))
        out.append(Row(page, name, reason, (("", at(3, y)),)))
    return Table(page, tuple(out), "급부", items=True)


def _nested(chars: list[dict], h: Sequence[dict], v: list[dict], box: tuple[float, float, float, float], heads: tuple[str, str],
            layout: LifeLayout) -> tuple[str, list[tuple[str, str]], str] | None:
    """칸(box: 왼쪽, 오른쪽, 위, 아래) 안의 두 열짜리 작은 표를 (표 위의 글, (왼쪽 글, 오른쪽 글)들, 표 아래의 글)로 읽는다. 없으면 None.

    작은 표는 칸 너비보다 짧은 가로선들과 그 사이의 세로선 하나로 알아본다(바깥 세로선은 없는 표가 있다). 머리행(heads)은 뺀다. 작은 표가
    쪽 경계에서 잘리면 세로선이 칸의 위나 아래 끝까지 이어지고, 다음 쪽 토막에는 머리행이 없다.
    """
    if not heads[0]:
        return None
    x0, x1, y0, y1 = box
    edge = 2 * _SNAP
    lines = [e for e in h if x0 + edge < e["x0"] and e["x1"] < x1 - edge and y0 - _SNAP <= e["top"] <= y1 + _SNAP]
    if not lines:
        return None
    left, right = min(e["x0"] for e in lines), max(e["x1"] for e in lines)
    middles = [e for e in v if left + edge < e["x0"] < right - edge and e["top"] >= y0 - edge and e["bottom"] <= y1 + edge]
    if len({round(e["x0"]) for e in middles}) != 1:
        return None
    middle = middles[0]["x0"]
    top = min(e["top"] for e in middles + lines)
    bottom = max([e["bottom"] for e in middles] + [e["top"] for e in lines])
    top, bottom = y0 if top <= y0 + edge else top, y1 if bottom >= y1 - edge else bottom
    lines_in = _spaced_lines(layout)
    rows = [tuple(T.join_text("\n".join(lines_in(chars, a, b, *band))).replace("\n", " ")
                  for a, b in ((x0, middle), (middle, x1))) for band in _spans(h, left, middle, top, bottom, layout.edge_slack)]
    if rows and tuple(T.squash(x) for x in rows[0]) == heads:
        rows = rows[1:]
    above, below = ("\n".join(lines_in(chars, x0, x1, *band)) for band in ((y0, top), (bottom, y1)))
    return above, [(name, text) for name, text in rows if name or text], below


def _nested_amounts(chars: list[dict], h: Sequence[dict], v: list[dict], box: tuple[float, float, float, float],
                    layout: LifeLayout) -> list[tuple[str, str]] | None:
    """지급금액 칸 안의 작은 표(LifeLayout.nested_head)를 (이름, 금액)들로 읽는다. 없으면 None. 작은 표 밖의 글("(다만, …)")은 머리 없이
    덧붙인다."""
    found = _nested(chars, h, v, box, layout.nested_head, layout)
    if found is None:
        return None
    above, pairs, below = found
    return pairs + [("", x) for x in (above, below) if x.strip()]


def _item_columns(t: Any, rows: Sequence[Any], chars: list[dict], amount: Sequence[float],
                  word: str) -> tuple[tuple[float, ...], tuple[str, ...], float] | None:
    """지급금액 머리 바로 아래 행이 "치료항목 | 연간 가나 한도형 | …"이면 (하위 칸 왼쪽들과 표 오른쪽, 하위 칸 머리들, 그 행의 아래 높이)."""
    if not rows:
        return None
    cells = sorted((c for c in rows[0].cells if c is not None and c[0] >= amount[0] - _SNAP), key=lambda c: c[0])
    texts = [" ".join(l.strip() for l in _lines_in(chars, c[0], c[2], c[1], c[3])) for c in cells]
    if len(cells) < 2 or T.squash(texts[0]) != word:
        return None
    return tuple(c[0] for c in cells) + (t.bbox[2],), tuple(texts), max(c[3] for c in cells)


def _span_columns(t: Any, words: Sequence[tuple[Sequence[float], str]], chars: list[dict], v: list[dict], reason: Sequence[float],
                  amount: Sequence[float], mode: str, head: str) -> _Columns:
    """LifeLayout.label_spans인 형식의 칸 자리. 구분 칸은 머리행에 머리가 있거나("치료행위") 지급금액 칸 안에서 머리 없이 갈린다."""
    middle = _middle_cell(words, reason, amount)
    if middle is not None:
        text = _label(_lines_in(chars, middle[0], middle[2], middle[1], middle[3]))
        return _Columns(t.bbox[0], reason[0], (middle[0], amount[0], t.bbox[2]), (text, ""), mode, head, True)
    inner = sorted({round(e["x0"], 1) for e in v if amount[0] + 2 * _SNAP < e["x0"] < t.bbox[2] - 2 * _SNAP
                    and e["bottom"] > amount[3] + 5 and e["top"] < t.bbox[3] - 5})
    return _Columns(t.bbox[0], reason[0], (amount[0], *inner, t.bbox[2]), ("",) * (len(inner) + 1), mode, head)


def _middle_cell(words: Sequence[tuple[Sequence[float], str]], reason: Sequence[float],
                 amount: Sequence[float]) -> Sequence[float] | None:
    """머리행에서 지급사유 칸과 지급금액 칸 사이에 글이 있는 칸이 꼭 하나면 그 칸. 둘 이상이거나 없으면 None."""
    found = [c for c, w in words if w and c[0] >= reason[2] - _SNAP and c[2] <= amount[0] + _SNAP]
    return found[0] if len(found) == 1 else None


def _continued(t: Any, v: list[dict], prev: _Columns | None) -> _Columns | None:
    """머리행 없이 앞 표에서 이어진 표이면 앞 표의 칸 자리. 표 오른쪽이 같고, 왼쪽이 앞 표의 왼쪽이나 지급사유 칸
    왼쪽이고, 지급금액 칸 왼쪽 자리에 세로선이 있어야 한다."""
    if prev is None or abs(t.bbox[2] - prev.right) > 3:
        return None
    if abs(t.bbox[0] - prev.left) > 3 and abs(t.bbox[0] - prev.reason) > 3:
        return None
    if not any(abs(e["x0"] - prev.subs[0]) <= _SNAP and e["top"] < t.bbox[3] and e["bottom"] > t.bbox[1] for e in v):
        return None
    return prev


def _drifted(t: Any, v: list[dict], prev: _Columns | None) -> _Columns | None:
    """머리행 없이 다음 단으로 이어진 표의 칸 자리(LifeLayout.drift). 표 너비가 앞 표와 같을 때 앞 표의 칸 자리를 옆으로 옮기고, 지급사유와
    지급금액 칸의 왼쪽을 그 표의 세로선에 맞춘다. 두 칸 가운데 하나라도 가까운 세로선이 없으면 None."""
    if prev is None or prev.side is not None or abs((t.bbox[2] - t.bbox[0]) - (prev.right - prev.left)) > 6:
        return None
    move = t.bbox[0] - prev.left
    inside = [e["x0"] for e in v if e["top"] < t.bbox[3] - _SNAP and e["bottom"] > t.bbox[1] + _SNAP and t.bbox[0] + 6 < e["x0"] < t.bbox[2] - 6]
    found = []
    for x in (prev.reason, prev.subs[0]):
        near = min(inside, key=lambda at: abs(at - x - move), default=None)
        if near is None or abs(near - x - move) > 6:
            return None
        found.append(near)
    return replace(prev, left=t.bbox[0], reason=found[0], subs=(found[1], *(x + move for x in prev.subs[1:-1]), t.bbox[2]))


def _detail_table(t: Any, chars: list[dict], h: list[dict], v: list[dict], layout: LifeLayout, page: int) -> Table | None:
    """"이름 | 지급사유" 행 아래에 "세부보장(종) | 지급금액" 표가 붙은 표(LifeLayout.detail_heads)를 읽는다. 그런 표가 아니면 None.

    위쪽 표에는 지급금액 칸이 없고 지급사유 하나가 아래쪽 행 모두에 걸린다. 아래쪽 행마다 세부보장 하나로 적는다. 이름은 "위쪽 이름 아래쪽 글"이고
    지급사유는 행마다 되풀이한다. 지급금액 머리 아래에 기간 머리("1년 미만 | 1년 이후")가 있으면 금액의 머리로 적는다."""
    if not layout.detail_heads[0] or len(t.rows) < 4:
        return None
    top = _cell_words(chars, t.rows[0])
    reason = next((c for c, w in top if w == layout.reason_word), None)
    name = next((c for c, w in top if w in layout.cover_words), None)
    if reason is None or name is None or any(layout.amount_word in w for _, w in top):
        return None
    heads = [(k, [c for c, w in words if w == layout.detail_heads[0]], [c for c, w in words if w == layout.detail_heads[1]])
             for k, words in ((k, _cell_words(chars, row)) for k, row in enumerate(t.rows))]
    found = next(((d[0], a[0]) for _, d, a in heads if d and a), None)
    if found is None:
        return None
    detail, amount = found
    lines_in = _spaced_lines(layout)
    title = "\n".join(_lines_in(chars, name[0], name[2], name[3], detail[1]))
    text = "\n".join(lines_in(chars, reason[0], reason[2], reason[3], detail[1]))
    split = amount[0]
    inner = sorted({round(e["x0"], 1) for e in v if split + 2 * _SNAP < e["x0"] < t.bbox[2] - 2 * _SNAP
                    and e["bottom"] > amount[3] and e["top"] < t.bbox[3]})
    xs = (split, *inner, t.bbox[2])
    labels = [" ".join(_lines_in(chars, a, b, amount[3], detail[3])) for a, b in zip(xs, xs[1:])]
    if inner and not all(labels):
        labels = [f"{layout.unlabeled} {n}" for n in range(1, len(xs))]
    rows = []
    for band in _spans(h, t.bbox[0], split, detail[3], t.bbox[3]):
        mid = (band[0] + band[1]) / 2
        amounts, k = [], 0
        while k < len(xs) - 1:
            stop = k + 1
            while stop < len(xs) - 1 and not _has_v(v, xs[stop], mid):
                stop += 1
            whole = k == 0 and stop == len(xs) - 1        # 기간에 따라 갈리지 않은 행
            amounts.append(("" if whole else ", ".join(labels[k:stop]), "\n".join(lines_in(chars, xs[k], xs[stop], *band))))
            k = stop
        item = T.join_name("\n".join(_lines_in(chars, t.bbox[0], split, *band)))
        rows.append(Row(page, f"{title} \n{item}", text, tuple(amounts)))
    return Table(page, tuple(rows), "급부")


def _spans(h: list[dict], xa: float, xb: float, top: float, bottom: float, slack: float = 0.0) -> list[tuple[float, float]]:
    """칸 하나(xa~xb)의 위아래 경계로 나눈 구간들. 칸 너비를 다 가로지르는 가로선만 경계로 본다. slack은 LifeLayout.edge_slack이다."""
    slack = slack or _SNAP
    ys = [top, bottom] + [e["top"] for e in h if e["x0"] <= xa + slack and e["x1"] >= xb - slack
                          and top - _SNAP <= e["top"] <= bottom + _SNAP]
    cuts: list[float] = []
    for y in sorted(ys):
        if not cuts or y - cuts[-1] > _SNAP:
            cuts.append(y)
    return [(a, b) for a, b in zip(cuts, cuts[1:]) if b - a > 2]


def _has_v(v: list[dict], x: float, y: float) -> bool:
    return any(abs(e["x0"] - x) <= _SNAP and e["top"] - _SNAP <= y <= e["bottom"] + _SNAP for e in v)


def _row_label_amounts(chars: list[dict], cols: _Columns, subs: list[list[tuple[float, float]]],
                       band: tuple[float, float], mid: float, period: bool = True,
                       head: str | None = None, words: re.Pattern = _ROW_LABEL,
                       v: list[dict] | None = None) -> list[tuple[str, str]] | None:
    """지급금액 칸이 "기간 칸 | 금액 칸"으로 갈리고 기간 칸이 위아래로 여러 칸인 행(교보생명의 체증형 특약)의 (기간, 금액)들.
    기간 칸마다 그 높이에 있는 금액 칸의 글을 짝짓는다. 기간 칸에 기간의 말이 없거나 금액이 섞였으면 None(보통 하위 칸으로 읽는다).

    period가 거짓이면 왼쪽 칸이 머리행에 머리가 있는 구분 칸이다(_Columns.pair. "재해골절 등급" 아래 "1급", "2급"). 칸 글에
    기간의 말을 보지 않고, 짝의 머리는 "구분 칸 머리 칸 글"("재해골절 등급 1급")이다. head를 주면(LifeLayout.free_labels) 구분 칸 머리 대신 쓰고,
    구분 칸이 비어도(쪽 끝에서 잘린 칸의 뒷부분) 금액을 읽는다. words는 기간의 말 대신 볼 말이다(LifeLayout.row_heads).
    v를 주면(LifeLayout.merged_labels) 두 칸 사이에 세로선이 없는 칸은 병합된 칸으로 보아 머리 없이 적고, 구분 칸 안에서 바뀐 줄은 낱말 사이로 띄운다."""
    out = []
    for cell in subs[0]:
        cmid = (cell[0] + cell[1]) / 2
        if not (band[0] <= cmid < band[1] or cell[0] <= mid < cell[1]):
            continue
        if v is not None and not _has_v(v, cols.subs[1], cmid):
            out.append(("", "\n".join(_worded_lines(chars, cols.subs[0], cols.subs[2], *cell))))
            continue
        label = T.join_name(("\n" if v is None else " \n").join(_lines_in(chars, cols.subs[0], cols.subs[1], cell[0], cell[1])))
        if (not label and head is None) or _MONEY.search(label) or (period and not words.search(label)):
            return None
        if not period:
            label = f"{cols.labels[0] if head is None else head} {label}".strip()
        values = ["\n".join(_lines_in(chars, cols.subs[1], cols.subs[2], c[0], c[1])) for c in subs[1]
                  if cell[0] - _SNAP <= (c[0] + c[1]) / 2 <= cell[1] + _SNAP]
        out.append((label, "\n".join(values)))
    return out or None


_UNIT_CELL = re.compile(r"^【[^】]*】$")       # 금액 칸들 위에 가로로 걸친 지급단위 칸("【입원일수 1일당】")


def _span_amounts(chars: list[dict], cols: _Columns, h: list[dict], v: list[dict], band: tuple[float, float],
                  name: tuple[float, float], top: float, bottom: float) -> list[tuple[str, str]]:
    """지급사유 한 행(band)의 (구분, 금액)들(LifeLayout.label_spans). 하위 칸은 둘이다(구분 칸 | 금액 칸).

    구분 칸마다 그 가운데 높이를 덮는 금액 칸을 짝짓는다. 금액 칸 하나가 구분 칸 여럿에 걸치면 구분을 ", "로 이어 한 번만 적고, 구분 칸 하나
    옆에 금액 칸이 여럿이면 금액을 이어 적는다. 두 칸을 가로질러 병합된 칸은 구분 없이 적는다. 그 칸이 "【입원일수 1일당】"처럼
    지급단위뿐이면 같은 이름 칸(name)의 아래 행에도 걸리므로 그 행마다 되풀이한다."""
    left, split, right = cols.subs[0], cols.subs[1], cols.subs[2]
    mid = (band[0] + band[1]) / 2
    values = [c for c in _spans(h, split, right, top, bottom) if _has_v(v, split, (c[0] + c[1]) / 2)]
    out: list[tuple[list[str], tuple[float, float] | None, str]] = []
    for cell in _spans(h, left, split, top, bottom):
        at = (cell[0] + cell[1]) / 2
        mine = band[0] <= at < band[1] or cell[0] <= mid < cell[1]
        if not _has_v(v, split, at):
            text = "\n".join(_lines_in(chars, left, right, *cell, gaps=False))
            above = name[0] - _SNAP <= at < band[0] and _UNIT_CELL.match(text.strip()) is not None
            if text and (mine or above):
                out.append(([], None, text))
            continue
        if not mine:
            continue
        label = " ".join(T.join_name("\n".join(_lines_in(chars, left, split, *cell, gaps=False))).split())
        value = next((c for c in values if c[0] <= at < c[1]), None)
        if value is not None and out and out[-1][1] == value:
            out[-1][0].append(label)            # 앞 구분 칸과 금액 칸이 같다
            continue
        cells = [value] if value is not None else [c for c in values if cell[0] <= (c[0] + c[1]) / 2 < cell[1]]
        out.append(([label], value, "\n".join(x for c in cells for x in _lines_in(chars, split, right, *c, gaps=False))))
    return [(f"{cols.labels[0]} {', '.join(labels)}".strip() if labels else "", text) for labels, _, text in out]


def _grouped_name(chars: list[dict], cols: _Columns, h: list[dict], v: list[dict], x: float, mid: float,
                  top: float, bottom: float) -> str | None:
    """이름 칸이 세로선(x)으로 갈린 행이면 "왼쪽 칸 오른쪽 칸" 이름, 갈리지 않은 행이면 None(LifeLayout.name_groups)."""
    if not _has_v(v, x, mid):
        return None
    parts = []
    for a, b in ((cols.left, x), (x, cols.reason)):
        cell = next((c for c in _spans(h, a, b, top, bottom) if c[0] <= mid < c[1]), None)
        parts.append(T.join_name("\n".join(_lines_in(chars, a, b, *cell, gaps=False))) if cell else "")
    return " ".join(p for p in parts if p)


def _rows(t: Any, chars: list[dict], h: list[dict], v: list[dict], cols: _Columns, body_top: float,
          amount_top: float, page: int, row_labels: bool = False, name_cols: bool = False,
          layout: LifeLayout | None = None) -> list[Row]:
    top, bottom = t.bbox[1], t.bbox[3]
    has_name = abs(t.bbox[0] - cols.left) <= 3
    slack = layout.edge_slack if layout is not None else 0.0
    bands = [b for b in _spans(h, cols.reason, cols.subs[0], top, bottom, slack) if b[0] >= body_top - _SNAP]
    name_right = cols.reason if cols.side is None else cols.side[0]
    name_left = cols.left
    if has_name and name_cols:
        # 이름 칸이 세로선으로 다시 갈린 표(교보생명 "급부명칭" 아래 묶음 칸 | 급부 칸). 맨 오른쪽 칸이 세부보장 이름이다.
        # 왼쪽 묶음 칸("급여 수술보험금")은 오른쪽 이름들을 묶는 말이라 읽지 않는다
        inner = sorted({round(e["x0"], 1) for e in v if cols.left + 2 * _SNAP < e["x0"] < cols.reason - 2 * _SNAP
                        and e["bottom"] > body_top + 5 and e["top"] < bottom - 5})
        if inner:
            name_left = inner[-1]
    group_x: float | None = None        # 이름 칸을 "묶음 이름 | 하위 이름"으로 가르는 세로선(LifeLayout.name_groups)
    if has_name and layout is not None and layout.name_groups:
        inner = sorted({round(e["x0"], 1) for e in v if cols.left + 2 * _SNAP < e["x0"] < cols.reason - 2 * _SNAP
                        and e["bottom"] > body_top + 5 and e["top"] < bottom - 5})
        group_x = inner[0] if len(inner) == 1 else None
    if has_name:
        names = [b for b in _spans(h, name_left, name_right, top, bottom, slack) if b[1] > body_top + _SNAP]
        names = [(max(a, body_top), b) for a, b in names]
    else:
        names = [(top, bottom)]
    subs = [[b for b in _spans(h, a, z, top, bottom, slack) if b[0] >= amount_top - _SNAP]
            for a, z in zip(cols.subs, cols.subs[1:])]
    as_is = layout is not None and layout.line_spaces
    lines_in = _spaced_lines(layout)
    scopes: dict[tuple[float, float], tuple[float, tuple[float, float] | None]] = {}      # 갈린 행 → (지급사유 칸 왼쪽, 종이나 형 칸)
    others: dict[tuple[float, float], list[tuple[float, float]]] = {}      # 지급사유 칸 하나에 심사유형 칸이 여럿인 행 → 둘째 칸부터
    if layout is not None and (layout.reason_split or layout.screens):
        whole, bands = bands, []
        for band in whole:
            split = _split_reason(h, v, cols, band)
            if split is None:
                bands.append(band)
                continue
            x, lefts, rights = split
            for sub in rights:
                at = (sub[0] + sub[1]) / 2
                scopes[sub] = (x, next((c for c in lefts if c[0] - _SNAP <= at <= c[1] + _SNAP), None))
                if layout.screens:
                    held = [c for c in lefts if sub[0] - _SNAP <= (c[0] + c[1]) / 2 <= sub[1] + _SNAP]
                    if len(held) > 1:
                        scopes[sub], others[sub] = (x, held[0]), held[1:]
                bands.append(sub)
    shared: dict[tuple[float, float], tuple[float, tuple[float, float]]] = {}      # 갈린 행 → (세로선 자리, 여러 행에 걸친 오른쪽 칸)
    if layout is not None and layout.reason_shared:
        whole, bands = bands, []
        for band in whole:
            split = _split_reason(h, v, cols, band)
            if split is None or len(split[2]) != 1 or len(split[1]) < 2:
                bands.append(band)
                continue
            for sub in split[1]:
                shared[sub] = (split[0], split[2][0])
                bands.append(sub)
    cases: dict[tuple[float, float], tuple[float, list[tuple[float, float]]]] = {}      # 갈린 행 → (세로선 자리, 행마다 다른 오른쪽 칸들)
    if layout is not None and layout.reason_cases:
        # 오른쪽 칸 사이의 가로선은 지급사유 칸을 다 가로지르지 않아 bands를 가르지 않는다
        for band in bands:
            split = _split_reason(h, v, cols, band)
            if split is not None and len(split[1]) == 1 and len(split[2]) > 1:
                cases[band] = (split[0], split[2])
    out = []
    last_name: tuple[float, float] | None = None
    for band in bands:
        mid = (band[0] + band[1]) / 2
        if layout is not None and layout.wide_rows and _is_wide(v, mid, t.bbox, cols.reason, cols.subs[0]):
            out.append(Row(page, None, "", wide="\n".join(lines_in(chars, t.bbox[0], cols.right, *band))))
            continue
        reason_left, scope_cell = scopes.get(band, (cols.reason, None))
        if band in shared:
            x, cell = shared[band]
            halves = ((reason_left, x, band), (x, cols.subs[0], cell))
            reason = " \n".join("\n".join(lines_in(chars, a, b, *c)) for a, b, c in halves)
        elif band in cases:
            reason = "\n".join(lines_in(chars, reason_left, cases[band][0], *band))
        else:
            reason = "\n".join(lines_in(chars, reason_left, cols.subs[0], band[0], band[1]))
        inside = _nested(chars, h, v, (reason_left, cols.subs[0], *band), layout.reason_head, layout) if layout is not None else None
        if inside is not None:
            # 줄마다 문단으로 남도록 빈 줄을 끼운다(tables.join_text는 빈 줄 다음에서만 줄을 바꾼다)
            above, pairs_in, below = inside
            reason = "\n\n".join(x for x in (above, *(f"{name}: {text}" for name, text in pairs_in), below) if x.strip())
        only = "".join(l.strip() for l in _lines_in(chars, cols.reason, reason_left, *scope_cell)) if scope_cell else ""
        if layout is not None and layout.inner_heads and T.squash(reason) == layout.reason_word:
            continue
        if cols.side is not None:
            # 줄마다 문단으로 남도록 빈 줄을 끼운다(tables.join_text는 빈 줄 다음에서만 줄을 바꾼다)
            cells = [T.join_name("\n".join(_lines_in(chars, cols.side[0], cols.reason, *c)))
                     for c in _spans(h, cols.side[0], cols.reason, *band, slack)]
            reason = f"{cols.side[1]}: {' / '.join(c for c in cells if c)}\n\n{reason}"
        name_band = next((b for b in names if b[0] - _SNAP <= mid <= b[1] + _SNAP), None)
        name: str | None = None
        if name_band is not None and name_band != last_name:
            name = "\n".join((lines_in if as_is else _lines_in)(chars, name_left, name_right, name_band[0], name_band[1]))
            if as_is:
                name = re.sub(r"(?m)(^|\s)및$", r"\1및 ", name)      # "및"으로 끝난 줄은 낱말 사이에서 바뀐 것이다. 줄 끝 빈칸이 빠진 곳이 있다
            last_name = name_band
        if group_x is not None:
            name = _grouped_name(chars, cols, h, v, group_x, mid, top, bottom) or name
        amounts: list[tuple[str, str]] = []
        pairs = False
        k = 0
        if band in cases and len(subs) == 1:
            for case in cases[band][1]:
                label = T.join_name(" \n".join(_lines_in(chars, cases[band][0], cols.subs[0], *case)))
                values = [c for c in subs[0] if case[0] - _SNAP <= (c[0] + c[1]) / 2 <= case[1] + _SNAP]
                amounts.append((label, "\n".join(x for c in values for x in lines_in(chars, cols.subs[0], cols.right, *c))))
            k = len(subs)
        elif layout is not None and layout.label_spans and len(subs) == 2:
            amounts, k = _span_amounts(chars, cols, h, v, band, name_band or band, top, bottom), len(subs)
        elif cols.items:
            amounts, k = _item_amounts(chars, cols, h, v, band), len(subs)
        elif cols.pair and len(subs) == 2:
            # 지급사유 칸과 지급금액 칸 사이의 구분 칸(LifeLayout.label_col). 구분 칸마다 같은 높이의 금액을 짝짓는다
            paired = _row_label_amounts(chars, cols, subs, band, mid, period=False)
            if paired:
                amounts, k = paired, len(subs)
        elif row_labels and len(subs) == 2 and not any(_LABEL.search(x) for x in cols.labels):
            # 머리행에 하위 칸 머리가 없는 표(머리가 있으면 _LABEL의 말이 든다)
            free = layout is not None and layout.free_labels
            paired = _row_label_amounts(chars, cols, subs, band, mid, period=not free, head="" if free else None,
                                        v=v if layout is not None and layout.merged_labels else None)
            if paired:
                amounts, k = paired, len(subs)
        elif (layout is not None and layout.row_heads is not None and len(subs) == 2
              and not any(_LABEL.search(x) for x in cols.labels)):
            # 머리 없는 하위 칸 둘에 행마다 "수술 종류 | 금액"을 적은 표
            paired = _row_label_amounts(chars, cols, subs, band, mid, words=layout.row_heads)
            if paired:
                amounts, k = paired, len(subs)
        while k < len(subs):
            texts = []
            end = k + 1
            for cell in subs[k]:
                cmid = (cell[0] + cell[1]) / 2
                if not (band[0] <= cmid < band[1] or cell[0] <= mid < cell[1]):
                    continue
                if k > 0 and not _has_v(v, cols.subs[k], cmid):
                    continue            # 왼쪽 하위 칸과 옆으로 병합된 칸. 왼쪽에서 읽었다
                stop = k + 1
                while stop < len(subs) and not _has_v(v, cols.subs[stop], cmid):
                    stop += 1           # 오른쪽 하위 칸과 옆으로 병합된 칸
                end = max(end, stop)
                nested = _nested_amounts(chars, h, v, (cols.subs[k], cols.subs[stop], *cell), layout) if layout is not None else None
                if nested is not None:
                    amounts += nested
                    pairs = True
                    continue
                texts.append("\n".join(lines_in(chars, cols.subs[k], cols.subs[stop], cell[0], cell[1])))
            if texts:
                label = ", ".join(x for x in cols.labels[k:end] if x)
                apart = layout is not None and layout.amount_cells
                amounts += [(label, x) for x in texts] if apart else [(label, "\n".join(texts))]
            k = end
        out.append(Row(page, name, reason, tuple(amounts), only, pairs))
        for cell in others.get(band, ()):
            only = "".join(l.strip() for l in _lines_in(chars, cols.reason, reason_left, *cell))
            out.append(Row(page, None, reason, tuple(amounts), only))
    return out


_INDENT = 0.9        # 줄 끝에 남은 자리가 글자 너비의 이 배수보다 넓으면 다음 글자가 들어갈 자리가 있는데 줄을 바꾼 것으로 본다
_UNIT_LINE = re.compile(r"^(?:만\s*원|원|만|%)")       # 앞 줄 숫자의 단위로 시작하는 줄("700" / "만원"). 숫자에 붙여 읽는다
_CASE_LINE = re.compile(r"경우$")                       # 조건을 다 적은 줄("… 미만인 경우" / "사용일수 1일당"). 자리를 꽉 채웠어도 낱말이 끝났다
_PARTICLE = re.compile(r"^(?:에|의|로|를|가|도|만|이)")
_WORD_LINE = re.compile(r"^(?:및|또는|연간)\s")          # 앞말에 붙여 쓰지 않는 낱말로 시작하는 줄("혈전제거술" / "및 …"). 앞줄이 칸을 꽉 채웠어도 띄운다


def _worded_lines(chars: list[dict], x0: float, x1: float, y0: float, y1: float) -> list[str]:
    """칸의 줄들. 빈칸 없이 끝났어도 자리를 남기고 바뀐 줄은 끝에 빈칸을 붙인다(LifeLayout.line_ends).

    칸을 꽉 채운 줄은 낱말 가운데서도 바뀌지만("계약일부" / "터"), 자리가 남았는데 바뀐 줄은 글쓴이가 나눈 것이라
    ("입원일수" / "1일당 1만원") 낱말 사이다. 줄의 절반 넘게 왼쪽 끝이 같으면(왼쪽 맞춤, 양끝 맞춤) 가장 긴 줄의 오른쪽 끝까지 남은 자리를,
    다르면(가운데 맞춤) 칸 양옆에 남은 자리 가운데 좁은 쪽을 본다. 다음 줄이 단위("만원")로 시작하면 붙인다. 칸을 꽉 채운 줄은 남은 자리로
    낱말 끝인지 알 수 없으므로, 다음 줄이 앞말에 붙여 쓰지 않는 낱말("및", "또는", "연간")로 시작할 때만 띄운다."""
    mine = _chars_in(chars, x0, x1, y0, y1)
    lines = T._text_lines(mine)
    if not lines:
        return []
    shown = [[c for c in mine if line.first <= c["n"] <= line.last and not c["text"].isspace()] for line in lines]
    size = max(c["x1"] - c["x0"] for run in shown for c in run)
    lefts = [min(c["x0"] for c in run) for run in shown]
    far = max(line.right for line in lines)
    centered = 2 * sum(x - min(lefts) <= 0.15 * size for x in lefts) <= len(lefts)
    out = []
    for k, line in enumerate(lines):
        text = line.text
        after = lines[k + 1].text if k + 1 < len(lines) else ""
        if not text[-1:].isspace() and not _UNIT_LINE.match(after):
            room = min(lefts[k] - x0, x1 - line.right) if centered else far - line.right
            if (room > _INDENT * size or (_CASE_LINE.search(text) and not _PARTICLE.match(after))
                    or _WORD_LINE.match(after)):
                text += " "
        out.append(text)
    return out


def _spaced_lines(layout: LifeLayout | None) -> Any:
    """지급사유와 지급금액 칸의 줄을 읽는 함수(LifeLayout.line_spaces, line_ends, spaced_ends)."""
    if layout is not None and layout.line_spaces:
        return partial(_lines_in, gaps=False)
    return _worded_lines if layout is not None and layout.line_ends and not layout.spaced_ends else _lines_in


def _split_reason(h: list[dict], v: list[dict], cols: _Columns, band: tuple[float, float]) -> tuple[
        float, list[tuple[float, float]], list[tuple[float, float]]] | None:
    """지급사유 칸의 이 행이 세로선 하나로 갈렸으면 (세로선 자리, 왼쪽 칸의 구간들, 오른쪽 칸의 구간들)(LifeLayout.reason_split)."""
    inner = sorted({round(e["x0"], 1) for e in v if cols.reason + 2 * _SNAP < e["x0"] < cols.subs[0] - 2 * _SNAP
                    and e["top"] <= band[0] + 2 * _SNAP and e["bottom"] >= band[1] - 2 * _SNAP})
    if len(inner) != 1:
        return None
    x = inner[0]
    return x, _spans(h, cols.reason, x, *band), _spans(h, x, cols.subs[0], *band)


def _item_amounts(chars: list[dict], cols: _Columns, h: list[dict], v: list[dict],
                  band: tuple[float, float]) -> list[tuple[str, str]]:
    """치료 항목마다 (항목 이름, 금액 글). 한도형 칸마다 금액이 다르면 "연간 가나 한도형 700만원, …"으로 적고, 칸을 가로질러
    적힌 글("(연간1회한)")은 그 뒤에 그대로 붙인다."""
    out = []
    left, right = cols.subs[1], cols.subs[-1]
    for item in _spans(h, cols.subs[0], left, *band):
        name = T.join_text("\n".join(_worded_lines(chars, cols.subs[0], left, *item))).replace("\n", " ")
        parts = []
        for sub in _spans(h, left, right, *item):
            mid = (sub[0] + sub[1]) / 2
            cells = []
            k = 1
            while k < len(cols.subs) - 1:
                stop = k + 1
                while stop < len(cols.subs) - 1 and not _has_v(v, cols.subs[stop], mid):
                    stop += 1
                text = join_amount("\n".join(_worded_lines(chars, cols.subs[k], cols.subs[stop], *sub)), True)
                if text:
                    cells.append((", ".join(cols.labels[k:stop]), text))
                k = stop
            if len(cells) > 1:
                parts.append(", ".join(f"{head} {text}" for head, text in cells))
            elif cells:
                parts.append(cells[0][1])
        if name or parts:
            out.append((name, " ".join(parts)))
    return out


def _tone(color: Any) -> float:
    """채움색의 밝기(0 검정 ~ 1 흰색). 색이 없으면 0."""
    parts = [float(x) for x in color] if isinstance(color, (list, tuple)) else [float(color)] if color is not None else []
    return sum(parts) / len(parts) if parts else 0.0


_BLACK, _HEAD = 0.05, 0.7       # 채움색의 밝기. 이보다 어두우면 쪽 번호 상자, 머리행 바탕은 이보다 어둡고 본문 칸 바탕은 밝다


def _fill_grids(rects: Sequence[dict]) -> tuple[list[tuple[list[dict], list[dict]]], list[dict]]:
    """칸마다 칠한 바탕색 사각형의 네 변(LifeLayout.cell_fills). (표마다 (가로선, 세로선), 위에 머리행이 없는 칸들).

    머리행 사각형들(같은 높이에 놓인 어두운 바탕)마다 그 아래 다음 머리행까지의 칸이 표 하나다. 한 쪽의 두 표는 칸 경계가 3pt쯤 어긋나기도 해서
    표를 따로 찾는다. 검은 사각형(쪽 번호 상자)은 표가 아니다. 머리행 아래에서 표 너비 전체를 차지하는 칸("※ 1년 미만 : …")은 급부 행이
    아니라 주석이라 빼고, 그 글자는 표 밖 글로 읽는다. 머리행 없이 놓인 칸은 읽지 않고 못 읽은 곳에 적는다."""
    cells = [r for r in rects if r.get("fill") and _tone(r.get("non_stroking_color")) > _BLACK
             and min(r["x1"] - r["x0"], r["bottom"] - r["top"]) > 2 * _SNAP]
    heads: list[list[dict]] = []
    for r in sorted((r for r in cells if _tone(r.get("non_stroking_color")) < _HEAD), key=lambda r: r["top"]):
        if heads and abs(r["top"] - heads[-1][0]["top"]) <= _SNAP:
            heads[-1].append(r)
        else:
            heads.append([r])
    grids = [list(g) for g in heads]
    orphans = []
    for r in cells:
        if _tone(r.get("non_stroking_color")) < _HEAD:
            continue
        k = max((k for k, g in enumerate(heads) if g[0]["bottom"] <= r["top"] + _SNAP), default=None)
        if k is None:
            orphans.append(r)
            continue
        marks = sorted({x for c in heads[k] for x in (c["x0"], c["x1"])})
        if r["x0"] <= marks[0] + 6 and r["x1"] >= marks[-1] - 6:
            continue
        # 본문 칸의 옆 변이 머리행 칸과 3pt쯤 어긋난 표가 있다. 머리행 칸의 자리로 맞춘다
        near = {key: min(marks, key=lambda m: abs(m - r[key])) for key in ("x0", "x1")}
        grids[k].append({**r, **{key: m for key, m in near.items() if abs(m - r[key]) <= 4}})
    out = []
    for grid in grids:
        h = [T._edge(r["x0"], y, r["x1"], y) for r in grid for y in (r["top"], r["bottom"])]
        v = [T._edge(x, r["top"], x, r["bottom"]) for r in grid for x in (r["x0"], r["x1"])]
        out.append((_joined(h, "top", "x0", "x1"), _joined(v, "x0", "top", "bottom")))
    return out, orphans


def _joined(edges: Sequence[dict], at: str, start: str, end: str) -> list[dict]:
    """같은 자리에 놓여 맞닿은 선 토막을 이어 한 선으로 만든다."""
    groups: list[list[dict]] = []
    for e in sorted(edges, key=lambda e: e[at]):
        if groups and e[at] - groups[-1][0][at] <= _SNAP:
            groups[-1].append(e)
        else:
            groups.append([e])
    out = []
    for group in groups:
        run: list[float] | None = None
        for e in sorted(group, key=lambda e: e[start]):
            if run is not None and e[start] <= run[1] + _SNAP:
                run[1] = max(run[1], e[end])
                continue
            run = [e[start], e[end]]
            out.append((group[0][at], run))
    return [T._edge(a, y, b, y) if at == "top" else T._edge(y, a, y, b) for y, (a, b) in out]


def _level_marks(chars: list[dict]) -> list[dict]:
    """본문 글자 옆에 작게 올려 적은 표시("주1)", "※")의 높이를 본문 줄에 맞춘다(LifeLayout.cell_fills). 그대로 두면 다른 줄로 읽혀 낱말 가운데에 낀다."""
    out = []
    body: dict | None = None
    for c in chars:
        size = c["bottom"] - c["top"]
        if (body is not None and not c["text"].isspace() and size < 0.8 * (body["bottom"] - body["top"])
                and c["x0"] >= body["x0"] and body["top"] - 3 <= (c["top"] + c["bottom"]) / 2 <= body["bottom"]):
            out.append({**c, "top": body["top"], "bottom": body["bottom"]})
            continue
        if not c["text"].isspace():
            body = c
        out.append(c)
    return out


def _unstruck(page: Any) -> list[dict]:
    """가로줄을 그어 지운 글자를 뺀 쪽의 글자(LifeLayout.struck). 글자 높이의 가운데를 지나고 길이의 절반 넘게 글자가 놓인 200pt 미만의 가는 선만
    지운 줄로 본다. 표의 가로선과 밑줄은 글자의 위나 아래 끝에 있다. 지운 자리가 빈칸으로 읽히지 않게 바로 앞 글자의 너비를 그 자리까지 늘린다."""
    marks = [(r["x0"], r["x1"], (r["top"] + r["bottom"]) / 2) for r in [*page.rects, *page.lines] if r["bottom"] - r["top"] < 2]
    gone: set[int] = set()
    for x0, x1, y in marks:
        if x1 - x0 >= 200:
            continue
        hit = [c for c in page.chars if x0 - 1 <= (c["x0"] + c["x1"]) / 2 <= x1 + 1 and not c["text"].isspace()
               and 0.3 < (y - c["top"]) / max(c["bottom"] - c["top"], 0.1) < 0.7]
        if sum(c["x1"] - c["x0"] for c in hit) > 0.6 * (x1 - x0):
            gone.update(id(c) for c in hit)
    out: list[dict] = []
    for c in page.chars:
        if id(c) not in gone:
            out.append(c)
        elif out and abs(out[-1]["top"] - c["top"]) <= 1 and out[-1]["x1"] <= c["x1"]:
            out[-1] = {**out[-1], "x1": c["x1"]}
    return out


def _views(page: Any, layout: LifeLayout) -> list[Any]:
    """읽을 차례대로 나눈 쪽. 두 단 요약서(LifeLayout.two_up)의 가로로 긴 쪽은 왼쪽 단과 오른쪽 단, 아니면 쪽 그대로다."""
    if not layout.two_up or page.width <= page.height:
        return [page]
    x0, top, x1, bottom = page.bbox
    middle = (x0 + x1) / 2
    return [page.crop((x0, top, middle, bottom)), page.crop((middle, top, x1, bottom))]


def page_items(page: Any, number: int, layout: LifeLayout, state: dict[str, Any],
               misses: list[dict[str, Any]]) -> list[Text | Table]:
    """한 쪽의 표 밖 글 줄과 표를 위에서부터 차례로 돌려준다. state는 쪽을 넘어 이어지는 것(앞 표의 칸 자리, 소절)."""
    if layout.glyphs:
        shown = dict(layout.glyphs)
        for c in page.chars:
            c["text"] = shown.get(c["text"], c["text"])
    grids, orphans = _fill_grids(page.rects) if layout.cell_fills else ([T._border_edges(page)], [])
    if orphans:
        misses.append({"쪽": number, "이유": f"머리행이 없는 칸 {len(orphans)}개(위쪽 {min(r['top'] for r in orphans):.0f}pt)"})
    raw = _level_marks(page.chars) if layout.cell_fills else _unstruck(page) if layout.struck else page.chars
    chars = T._numbered(raw)
    found = sorted(((t, h, v) for h, v in grids for t in T._find(page, h, v)), key=lambda x: (x[0].bbox[1], x[0].bbox[0]))
    placed: list[tuple[float, int, Text | Table]] = []
    regions: list[tuple[float, float, float, float]] = []
    boxes: list[tuple[float, float, float, float]] = []         # 읽은 표와 풀이 상자. 그 안에 든 작은 표는 따로 읽지 않는다
    for t, h, v in found:
        if (layout.nested_head[0] or layout.note_box is not None) and any(
                b[0] - 3 <= t.bbox[0] and t.bbox[2] <= b[2] + 3 and b[1] - 3 <= t.bbox[1] and t.bbox[3] <= b[3] + 3 for b in boxes):
            continue
        if layout.item_heads:
            items = _item_table(t, chars, h, v, layout, number, state)
            if items is not None:
                boxes.append(t.bbox)
                placed.append((t.bbox[1], 1, items))
                regions.append((t.bbox[0] - _SNAP, t.bbox[1] - _SNAP, t.bbox[2] + _SNAP, t.bbox[3] + _SNAP))
                state["cols"] = None
                continue
        if layout.note_box is not None:
            first = _lines_in(chars, t.bbox[0], t.bbox[2], t.bbox[1], t.bbox[3])[:1]
            if first and layout.note_box.match(first[0].strip()):
                boxes.append(t.bbox)
                continue
        detailed = _detail_table(t, chars, h, v, layout, number)
        if detailed is not None:
            placed.append((t.bbox[1], 1, detailed))
            regions.append((t.bbox[0] - _SNAP, t.bbox[1] - _SNAP, t.bbox[2] + _SNAP, t.bbox[3] + _SNAP))
            state["cols"] = None
            continue
        got = _header(t, chars, v, layout, state.get("part"), h)
        headless = got is None
        if got is None:
            cols = _continued(t, v, state.get("cols"))
            if cols is None and layout.drift:
                cols = _drifted(t, v, state.get("cols"))
            if cols is not None and layout.free_labels:
                cols = _split_amount(t, chars, h, v, cols, layout)
            if cols is None:
                if _chars_in(chars, *t.bbox[0::2], *t.bbox[1::2]):
                    misses.append({"쪽": number, "이유": f"머리행이 없고 앞 급부 표와 칸 자리가 다른 표(위쪽 {t.bbox[1]:.0f}pt)"})
                continue
            body_top = amount_top = t.bbox[1]
        else:
            cols, body_top, amount_top = got
        state["cols"] = cols
        boxes.append(t.bbox)
        mine = _chars_in(T._numbered(raw, t.bbox), min(cols.left, t.bbox[0]), t.bbox[2] + _SNAP,
                         t.bbox[1], t.bbox[3])
        rows = _rows(t, mine, h, v, cols, body_top, amount_top, number, layout.row_labels, layout.name_cols, layout)
        placed.append((t.bbox[1], 1, Table(number, tuple(rows), cols.mode, headless, "" if headless else cols.head)))
        regions.append((min(cols.left, t.bbox[0]) - _SNAP, t.bbox[1] - _SNAP, t.bbox[2] + _SNAP, t.bbox[3] + _SNAP))
    loose = [c for c in chars if not any(r[0] <= c["at"][0] < r[2] and r[1] <= c["at"][1] < r[3] for r in regions)]
    for line in T._text_lines(loose, not layout.line_spaces):
        if line.top < layout.top_margin:
            continue
        placed.append((line.top, 0, Text(number, line.text if layout.keeps_ends else line.text.strip())))
        part = next((p for p in layout.parts if p.pattern.match(line.text.strip())), None)
        if part is not None:
            state["part"] = part
    placed.sort(key=lambda x: (x[0], x[1]))
    # state["part"]는 머리행에 이름 칸의 말(특약명, 급부명)이 없는 표의 이름 칸 뜻을 정할 때만 쓴다. 표를 먼저 읽으므로
    # 이 쪽에서 본 소절 제목은 다음 쪽 표부터 쓰인다
    return [item for _, _, item in placed]


def read_events(source: Path | str | bytes, first_page: int, last_page: int, layout: LifeLayout = SAMSUNGLIFE,
                misses: list[dict[str, Any]] | None = None) -> list[Text | Table]:
    """PDF의 쪽 범위(양 끝 포함)에서 표 밖 글 줄과 작은 표를 차례로 읽는다.

    misses를 주면 읽지 못한 표와 표가 없는 쪽을 {"쪽", "이유"}로 적는다. 표가 없는 쪽은 그 쪽에 무엇이 있는지 이유에 적는다.
    """
    misses = misses if misses is not None else []
    items: list[Text | Table] = []
    state: dict[str, Any] = {}
    with T._open(source) as pdf:
        for number in range(max(first_page, 1), min(last_page, len(pdf.pages)) + 1):
            page = pdf.pages[number - 1]
            got = [x for view in _views(page, layout) for x in page_items(view, number, layout, state, misses)]
            if not any(isinstance(x, Table) for x in got):
                texts = [x.text for x in got if isinstance(x, Text)]
                if any(layout.section_end.match(x) for x in texts):
                    why = "급부 표 없음(풀이 문단 끝과 다음 절이 시작하는 쪽)"
                elif texts:
                    why = "급부 표 없음(앞 표의 풀이 문단이 이어지는 쪽)"
                else:
                    why = "급부 표도 글도 없음"
                misses.append({"쪽": number, "이유": why})
            swap = (state.get("items") or {}).pop("swap", None)
            if swap is not None:
                items = [swap[1] if x is swap[0] else x for x in items]
            items += got
            page.flush_cache()
    return items


def section_range(pages: dict[int, str], layout: LifeLayout = SAMSUNGLIFE) -> T.PageRange:
    """쪽별 글자에서 급부 절의 쪽 범위. 절이 하나여야 한다."""
    proxy = T.Layout(layout.name, section_start=layout.section_start, section_end=layout.section_end,
                     section_title=layout.section_title)
    return T.benefit_pages(pages, layout=proxy)


def read_pdf(source: Path | str | bytes, layout: LifeLayout = SAMSUNGLIFE, first_page: int | None = None,
             last_page: int | None = None, pages: dict[int, str] | None = None) -> tuple[Result, dict[str, Any]]:
    """PDF에서 급부 절을 찾아 조각을 만든다. (결과, 출처). 출처에는 쪽 범위, 꼴, 못 읽은 곳을 적는다.

    본문이 그림인 형식(LifeLayout.page_text)은 확정한 쪽별 글자(pages)로 읽는다. pages가 없으면 ValueError."""
    if layout.page_text and pages is None:
        raise ValueError(f"{layout.name} 요약서는 본문이 그림이라 PDF에서 글자를 뽑을 수 없습니다. 확정한 쪽별 글자(pages)를 주세요")
    if first_page is None or last_page is None:
        found = section_range(pages if pages is not None else T.page_texts(source), layout)
        first_page, last_page = first_page or found.first_page, last_page or found.last_page
    misses: list[dict[str, Any]] = []
    if layout.page_text:
        from . import miraeasset

        events = miraeasset.read_events(pages, first_page, last_page, layout, misses)
    else:
        events = read_events(source, first_page, last_page, layout, misses)
    result = pieces(events, layout)
    source_info = {"쪽": [first_page, last_page], "구간": "", "종": "", "꼴": layout.name, "못 읽은 곳": misses}
    return result, source_info
