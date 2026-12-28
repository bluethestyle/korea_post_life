"""상품요약서의 급부 표를 PDF에서 직접 읽어 특별약관 단위 조각으로 자른다.

"□ 보험금 지급사유 및 지급금액" 절이 "보장명 | 지급사유 | 지급금액" 표 하나로 이어지는 요약서가 있다.
담보 수백 개가 경계 표시 없이 이어져서, 글자로 풀면 어디서 담보가 바뀌는지 알 수 없다
(segment.rider_blocks가 ValueError를 낸다). 이런 문서는 표의 선을 읽어 행과 칸을 되살린 다음 자른다.

표는 이렇게 생겼다.

- 보장명 칸이 둘로 갈리기도 한다. 왼쪽 칸이 특별약관 이름, 오른쪽 칸이 세부보장 이름이다.
  왼쪽 칸은 세부보장 여러 행에 걸쳐 병합되어 있다. 갈리지 않은 행은 특별약관 하나에 세부보장이 하나다.
- 표는 쪽을 넘어 이어지고 쪽마다 머리행(보장명·지급사유·지급금액)이 다시 나온다.
  행 하나가 쪽 끝에서 잘려 이름과 지급사유가 두 쪽에 나뉘어 적히기도 한다.
- 지급금액 칸이 세부보장 여러 행에 걸쳐 병합되어 있기도 하다.
- 지급사유 칸 안에 작은 표(질병 목록 등)가 들어 있기도 하다.

이 파일은 두 부분이다. 앞부분은 PDF 없이 돌아간다(행 목록 → 조각, JSON 쓰기·읽기, 쪽 범위 찾기).
뒷부분만 pdfplumber를 쓴다(표의 선과 글자 읽기).

회사마다 다른 것(급부 절의 제목, 표 위 구분 줄의 꼴, 머리행의 말, 한 칸에 이어 적은 이름을 가르는 규칙, 머리행 없이
이어지는 표, 쪽을 넘는 병합 칸, 한 쪽에 두 단으로 실린 표, 양옆 테두리가 없는 표, 한 줄의 글자를 되돌아가 찍은 PDF,
지급금액 칸이 없는 2열 표, 가입 형태 둘을 묶어 적은 이름, 지급사유 첫 줄에 적은 세부보장 이름)은 Layout에 모았다. 함수마다 layout을 받고, 주지 않으면 삼성화재(SAMSUNGFIRE)다.
회사별 차이는 docs/table_layouts.md에 적었다.

수집 단계는 PDF를 받은 실행 안에서 글자 파일만 남기고 PDF는 버린다. 표 조각도 그 실행에서
write_riders로 JSON에 써 두면 추출 단계가 read_riders와 to_blocks로 읽는다.
"""
from __future__ import annotations

import io
import json
import re
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence

from .segment import Block

FORMAT = "급부표조각/1"

_HEAD_WORDS = ("보장명", "지급사유", "지급금액")
_SECTION_START = re.compile(r"^□\s*보험금\s*지급사유\s*및\s*지급금액\s*$")
_SECTION_END = re.compile(r"^□\s*보험금\s*지급제한\s*사항")
_LABEL = re.compile(r"^◆\s*(.+?)\s*$")                       # 표 위의 "◆ 기본계약", "◆ 선택계약"


@dataclass(frozen=True)
class Layout:
    """회사마다 다른 상품요약서 급부 표의 꼴.

    표 자체(보장명, 지급사유, 지급금액 머리행과 칸 병합, 쪽 넘김)는 회사가 달라도 같고, 다른 것은 아래뿐이다.
    기본값은 삼성화재의 꼴이고, 기본값으로 읽은 결과는 이 설정을 만들기 전과 글자 하나 다르지 않아야 한다.
    """
    name: str
    section_start: re.Pattern = _SECTION_START  # 급부 절의 시작 줄
    section_end: re.Pattern = _SECTION_END      # 급부 절 다음 절의 시작 줄
    section_title: str = "□ 보험금 지급사유 및 지급금액"   # 오류 글에 적을 절 제목
    label: re.Pattern = _LABEL                  # 표 위의 구분 줄. group(1)이 구분 글자다
    heading: re.Pattern | None = None           # 표 위의 "< … >" 줄. group(1)이 안의 글자다
    rider_word: str = ""                        # 구분 줄이나 "< … >" 줄에 이 말이 있으면 특약 하나의 세부 표를 여는 머리다
    slash_names: bool = False                   # 한 칸에 이어 적은 특약 이름을 "/"로 가른다(아니면 쉼표, split_names)
    nested: bool = False                        # 보장명 칸이 셋 이상으로 갈린 표에서 가운데 단의 이름을 세부보장 이름 앞에 잇는다
    notes: bool = False                         # 표 너비를 다 차지한 행("주1) …", "※ …")을 조각이 아닌 주석으로 뗀다
    headless: bool = False                      # 머리행 없이 앞 쪽 표가 이어지는 표를 칸 자리로 알아보고 읽는다
    trailing: bool = False                      # 쪽의 마지막 표 아래에 적힌 구분 줄과 머리 줄도 다음 쪽으로 넘긴다
    # 병합된 칸을 더 읽는다: 위 행과 병합된 지급사유 칸은 위 행의 글을 물려받고, 지급금액 칸까지 넓게 병합된 지급사유 칸
    # (지급사유 칸 안의 작은 표가 지급금액 자리까지 차지한 행)은 지급금액을 위 행에서 물려받지 않는다
    merged: bool = False
    main_label: str = ""                        # 이 구분의 조각에 주계약 표시를 단다. 비우면 표시를 달지 않는다
    common: str = "공통"                         # 형 구간이 있는 문서에서 형이 적히지 않은 특약 머리의 형
    name_heads: tuple[str, ...] = ("보장명",)    # 머리행에서 보장명 칸에 적히는 말. 이 가운데 하나와 지급사유, 지급금액이 있으면 급부 표다
    segment_line: re.Pattern | None = None      # 표 위에서 형 구간을 여는 줄. group(1)이 형이다("가. 간편심사형(…)" → "간편심사형")
    # 세부보장 이름 칸 없이 특약 이름 칸 하나가 지급사유 여러 행에 걸쳐 병합된 표. 쪽 첫 행의 이름 칸이 비어 있으면
    # 앞 행이 잘린 표시(_cut_tail)가 있을 때만 앞 행에 이어 붙이고, 나머지는 같은 특약의 다음 세부보장으로 읽는다
    unnamed_rows: bool = False
    inner_tables: bool = True                   # 지급사유 칸 안의 작은 표를 찾는다. False면 지급사유 칸 안의 선도 모두 행과 칸을 가르는 선이다
    close_frame: bool = False                   # 표의 세로선들이 함께 끝나는 자리에 가로선을 더한다(쪽을 넘는 병합 칸은 쪽 끝에 아래 선이 없다)
    # 주계약 조각의 특별약관 이름. 주계약 표의 이름 칸이 급부명(세부보장 이름)인 요약서는 표에 계약 이름이 없어 이 이름을 쓴다.
    # 세부보장 이름은 이름 칸의 글자 그대로다. 비우면 이름 칸의 글자가 특별약관 이름이다
    main_title: str = ""
    two_up: bool = False                        # 쪽 하나에 표가 두 단이다. 왼쪽 단을 위에서 아래로 읽고 오른쪽 단을 읽는다
    open_sides: bool = False                    # 표 양옆에 테두리가 없다. 가로선 끝 자리에 세로선을 더한다(_side_edges)
    # 맨 왼쪽의 좁은 칸에 묶음 이름("상해관련보장", "기본계약")을 한 글자씩 세로로 적은 표. 그 칸을 떼고, 그 글이
    # group_labels 가운데 하나면 그 행의 구분으로, 아니면 group_other를 구분으로 쓴다
    group_column: bool = False
    group_labels: tuple[str, ...] = ()
    group_other: str = ""
    doubled_names: bool = False                 # 한 칸에 줄만 바꿔 이어 적은 두 이름("가나진단", "가나진단(갱신형)")을 가른다
    # 지급사유 자리(지급사유 머리 아래) 너비를 다 차지한 가로선을 작은 표의 선이 아니라 행을 가르는 선으로 본다.
    # 지급사유 머리 아래가 이름 칸("2종(납입면제형)")과 지급사유 칸으로 갈린 표의 행 경계가 그런 선이다
    reason_rows: bool = False
    # 쪽 첫 행의 특약 이름 칸에 앞 쪽 특약 이름의 꼬리("갱신형)")만 적힌 행은 세부보장 이름 칸이 비어도 꼬리를 앞 특약 이름에
    # 잇고, 행은 그 특약의 다음 세부보장으로 본다(이름 칸 오른쪽 단은 위의 이름을 물려받는다)
    name_tails: bool = False
    dotted: bool = False                        # 세로 점선도 칸 경계로 읽는다(_border_edges)
    # 위 행과 병합된 지급사유 칸은 위 행이 쪽을 넘으며 이어 붙인 글 전체를 물려받는다(unnamed_rows도 같게 한다)
    shared_whole: bool = False
    cell_fills: bool = False                    # 머리행 칸 바탕색 사각형의 양 변도 칸 경계로 읽는다(_border_edges)
    # 이름에 남은 번호 매김("1. ", "5. ")을 뗀다. 숫자 뒤 마침표 다음에 빈칸이 있을 때만(spaced_names이면 빈칸이 없어도)
    numbered_names: bool = False
    # 지급금액 머리 아래가 여러 칸으로 갈린 표. 행마다 그 칸들의 글을 모두 지급금액으로 읽는다(_amount_parts). 여러 행에 걸쳐
    # 병합된 오른쪽 칸(감액, 한도)은 병합 범위의 행마다 붙이고, 칸 안의 작은 표(이름 칸과 산식 칸)는 두 칸을 다 읽는다
    amount_parts: bool = False
    # 지급사유 칸 왼쪽의 이름 칸들은 PDF에 적힌 빈칸 글자만 빈칸으로 읽는다. 좁은 이름 칸을 양끝 맞춤으로 채운 줄은 글자 사이가
    # 벌어져 있을 뿐 빈칸 글자가 없다("하 이 클"). 벌어진 자리에 빈칸을 넣으면 같은 이름이 줄 바꿈 자리에 따라 빈칸만 달리 읽힌다
    spaced_names: bool = False
    # 요약서 뒤쪽에 특약별 면책기간 표("최초계약과 부활(효력회복)계약의 면책기간" 칸)가 따로 있다. 급부 표의 지급사유는 이름 없는
    # "보장개시일 이후"만 적고 날수는 이 표에만 있다(현대해상). 적재의 기계 검사가 이 표를 칸 단위로 읽어 날수를 대조한다(wait_table)
    wait_table: bool = False
    # 지급사유 머리 아래가 세부보장 이름 열과 지급사유 열로 나뉘고 지급금액 셀은 병합된 표에서, 지급사유 열 너비에 꼭 맞고
    # 이름 열 경계의 세로선을 가로지르는 가로선을 세부보장 행을 나누는 선으로 본다(merged와 함께 쓴다). 끄면 그 선을 셀 안의
    # 작은 표의 선으로 보아 세부보장 여럿이 한 행으로 합쳐진다. 기존 상품의 추출 단위가 바뀌지 않게 이미 적재한 회사의 형식에는
    # 켜지 않고(KB손해보험 형식에는 처음부터 켰다), 대상 설정의 상품 항목에 "표읽기": ["세부보장행"]을 적은 상품에만 켠다(with_options, dump_tables.py --read-option)
    cover_rows: bool = False
    # cover_rows를 이 이름의 특약에만 적용한다(read_riders_of). 이미 적재한 상품의 요약서가 교체되며 새로 생긴 특약에만 세부보장 행을
    # 나누고, 기존 특약의 추출 단위와 급부ID는 그대로 두려는 설정이다. 대상 설정에는 {"보완": "세부보장행", "특약": [이름들]}로 적는다
    cover_rows_for: tuple[str, ...] = ()
    # 쪽이나 단의 첫 행을 새 세부보장으로 읽는 경우를 넓힌다. 특약 이름 셀이 쪽을 넘어 병합되어 이름 셀이 빈 첫 행도, 앞 행의
    # 지급사유가 문장으로 끝났고("경우", 닫는 괄호, 마침표) 이 행에 새 지급사유와 지급금액이 따로 있으면 앞 행에 합치지
    # 않는다(_new_row). 또 지급사유 셀만 위쪽에 글자 없는 얇은 행으로 나뉘고 이름 셀과 지급금액 셀은 다음 행까지 병합된 경우
    # 두 행을 한 행으로 읽는다(_fold_split_rows)
    page_rows: bool = False
    # 한 줄의 한글을 먼저 찍고 숫자, 괄호, 문장부호를 그 줄 왼쪽으로 되돌아가 나중에 찍는 PDF(KB손해보험). 같은 높이에 이어서 찍힌
    # 글자들을 왼쪽부터의 차례로 바로잡은 뒤 읽는다(_line_order). 끄면 되돌아가 찍힌 글자를 다른 줄로 보아 이름 끝에 "(5 )"처럼
    # 밀려 붙는다. PDF에 적힌 차례로 겹쳐 찍힌 줄을 가리는 다른 회사 형식에는 켜지 않는다
    line_order: bool = False
    # 특약마다(기본 이름과 【갱신계약】 이름도 따로) 행이 있고, 쪽을 넘는 행은 다음 쪽에 이름을 다시 적는 표(KB손해보험). 행을 읽은 다음
    # 특약으로 묶기 전에 _name_rows로 정리한다: 이름의 각주 표시를 떼고, 이름을 다시 적은 쪽 첫 행을 앞 쪽 행에 잇고, "아래 N개의
    # 세부보장별 지급사유에 따름" 행 뒤의 N개 행을 그 특약의 세부보장으로 옮긴다
    name_rows: bool = False
    # 지급사유 칸이 지급금액 자리까지 넓게 병합되고 그 안의 작은 표에 양옆 테두리가 없다. 작은 표를 찾을 때 바깥 표의 지급사유, 지급금액
    # 칸 경계를 빌리지 않고 작은 표의 가로선 끝 자리에 세로선을 더한다(_side_edges). 끄면 지급금액 칸 경계가 작은 표의 칸을 가른다
    open_inner: bool = False
    # 형 구간이 있는 요약서에서 대상 설정의 종형명이 형을 종 번호 뒤 괄호에 적는다("3종(간편심사형) 1형(…)"). 켜면 그 괄호 안의 글이 형과
    # 같은 종형도 그 형의 추출 단위와 잇는다(reader_rows.variants_for). 표 읽기에는 쓰지 않는다
    segment_in_kind: bool = False
    # 세부보장이 여럿인 특약의 이름 행(name_rows가 없애는 "아래 N개의 세부보장별 …" 행)은 지급금액 칸에 세부보장마다의 지급 횟수를 적는다.
    # 그 글을 그 특약의 주석으로 남긴다(table_notes). 추출 단위의 번호, 이름, 지급사유, 지급금액은 바뀌지 않는다
    head_amounts: bool = False
    # 표 밖의 면책 날수를 "이름 : 계약일로부터 … N일" 각주와 "(1) <특약명> 특별약관" 안내 항목으로 적는 요약서(KB손해보험). 기계 검사가
    # 대조할 "<이름> N일면책" 줄을 쪽 글자 뒤에 붙인다(with_wait_notes). 표 읽기에는 쓰지 않는다
    wait_notes: bool = False
    # 지급사유 칸과 지급금액 칸이 따로 없고 이름 칸과 내용 칸 둘뿐인 표(DB손해보험)의 내용 칸 머리말(빈칸을 뗀 글자). 적으면 표를
    # _content_tables로 읽는다. 내용 칸의 글은 모두 지급사유로 두고 지급금액은 비운다. 비우면 3열 표만 읽는다
    content_heads: tuple[str, ...] = ()
    # 2열 표의 행을 특약으로 묶기 전에 _content_rows로 정리한다: 쪽 끝에서 잘린 행을 이름과 내용에 이어 붙이고, "다음 N개의 세부보장으로
    # 구성" 목록이 있는 행을 세부보장마다 한 행으로 나눈다
    content_rows: bool = False
    # 이름 끝의 "(비갱신형/갱신형)"은 비갱신형 특약과 갱신형 특약 둘을 한 번에 적은 표시다. 이름은 원문 그대로 특별약관에 두고,
    # 특약명들에 표시를 뗀 이름과 "(갱신형)"으로 바꾼 이름을 적는다(split_renewal). 세부보장 이름 칸이 없으므로 세부보장이 하나인
    # 특약의 세부보장 이름은 표시를 뗀 이름이다
    renewal_pairs: bool = False
    # 표 밖의 면책 날수를 "이름, 이름 … 특별약관의 보장개시일은 계약일로부터 N일이 지난날의 다음날" 문단에 특약 이름을 늘어놓아 적는
    # 요약서(DB손해보험). 문단을 읽어 기계 검사용 날수로 쓴다(list_waits, with_wait_notes). 표 읽기에는 쓰지 않는다
    wait_lists: bool = False
    # 위 문단의 이름과 급부 표의 특약명이 다르게 적힌 특약: ((문단의 이름, 급부 표의 특약명), …). 같은 특약임을 문서에서 확인한 것만 적는다
    wait_list_names: tuple[tuple[str, str], ...] = ()
    # 이름 칸 첫머리의 "(갱신형/세만기형)"처럼 가입 형태 둘을 "/"로 묶은 표시(NH농협손해보험). 그 행은 특약 둘이다: 갱신형 종의
    # "갱신형 가나진단비"와 다른 종의 "가나진단비". 켜면 특약으로 묶은 다음 둘로 나누고(_split_paired), 세부보장의 적용범위에 원문의
    # 형태 이름("갱신형", "세만기형")을 둔다. 배치 나누기와 적재는 읽을단계(reader_rows.for_stages)로 한쪽만 고를 수 있다
    paired_names: re.Pattern | None = None
    # paired_names의 표시가 이름의 첫머리를 알려 주는 표에서, 쪽 첫 행의 이름 칸에 앞 쪽 이름의 뒷부분만 적힌 행("(355간편가입)")은
    # 지급금액이 적혀 있어도 앞 행에 잇는다(_name_rest). 잘린 지급금액 글은 문단을 가르지 않고 잇는다
    name_rests: bool = False
    # 이름 끝에 "(1종, 3종만 판매)"로 적은 적용 범위를 이름에서 떼어 특약의 적용범위에 둔다
    sold_only: bool = False
    # 지급금액 칸 안의 작은 표("1종 | 2종 | 3종" 아래 "1/30 | 1/10 | 1/6"). 오른쪽 테두리에 닿은 작은 표도 작은 표로 보고, 행이 둘인
    # 작은 표는 위 칸과 아래 칸을 짝지어 "· 1종: 1/30" 줄로 적는다
    amount_tables: bool = False
    # 같은 특약 이름이 다음 행에 또 나오고 그 세부보장 이름이 이미 읽은 것이면, 원문이 특약을 되풀이해 적은 것으로 보고 새 특약으로
    # 읽는다(행 만들기가 되풀이를 가린다. reader_rows.REPEAT). 끄면 세부보장이 두 벌인 특약 하나가 된다
    repeated_riders: bool = False
    # 이름 첫머리의 "갱신형" 뒤에 한 칸을 띄운다(_spaced_form). 이름 칸에서 "갱신형"만 첫 줄에 적은 행은 줄 끝에 빈칸 글자가 있는 행과
    # 없는 행이 섞여 있어, 그대로 이으면 같은 문서에서 "갱신형 가나"와 "갱신형가나"가 함께 나온다
    form_space: bool = False
    # 대상 설정의 종형명이 형을 맨 끝 괄호에 적는다("5종(가나형(325간편심사형))"). 켜면 끝 괄호의 글이 형과 같은 종형을 그 형의 추출 단위와
    # 잇는다(reader_rows.variants_for). 표 읽기에는 쓰지 않는다
    segment_at_end: bool = False
    # 표 밖의 면책 날수를 급부 표 아래의 "** 암보장개시일 : …" 풀이와 지급제한 절의 특약별 면책기간 표에 적는 요약서(NH농협손해보험).
    # 기계 검사에 줄 쪽 글자에 그 날수를 붙인다(with_wait_marks). 표 읽기에는 쓰지 않는다
    wait_marks: bool = False
    # 묶음 칸(group_column)의 이름을 한 글자씩 세로로가 아니라 줄마다 여러 글자로 적은 표("기본/계약", "상해/및/질병". 흥국화재). 칸의
    # 글을 빈칸 없이 이은 것이 그 행의 구분이다(group_labels, group_other를 쓰지 않는다)
    group_words: bool = False
    # 쪽 끝에서 잘린 행의 뒷부분에 이름이나 지급금액의 나머지도 적는 표(흥국화재). 쪽 첫 행의 지급금액이 비었으면 이름 칸에 낱말로 시작하는
    # 토막("다라비(마바형)")이 있어도 앞 행에 잇고, 지급금액이 있어도 이름이 앞 이름의 괄호 토막이면(_cut_name) 앞 행에 잇는다.
    # 표의 지급금액 칸이 행마다 따로 있어 병합된 지급금액 칸이 쪽을 넘는 일이 없는 문서에만 켠다. 지급금액의 나머지는 문단을 가르지 않고
    # 잇고, 쪽을 넘은 작은 표는 이름 칸이 빈 토막만 앞 행의 값에 잇는다(_append_reason의 rest)
    page_cuts: bool = False
    # 세부보장이 여럿인 특약이 세부보장 이름 칸 없이 지급사유 첫 줄에 세부보장 이름을 적고 다음 줄부터 "- "로 지급사유를 적는 표. 특약의
    # 모든 행이 그 형식일 때만 첫 줄을 세부보장 이름으로 옮긴다(_reason_heads)
    reason_heads: bool = False
    # 이름 칸 안에 특약 이름 아래로 "※보험가입금액 …" 풀이를 이어 적은 표. "※"로 시작하는 줄부터는 이름이 아니라 그 특약의 주석이다(table_notes)
    name_notes: bool = False
    # 이름 칸과 지급사유 칸은 하나이고 지급금액 칸만 위아래 둘로 갈린 행(변호사비용과 인지액). 둘째 지급금액을 앞 행의 지급금액에 문단을 갈라 잇는다
    split_amounts: bool = False
    # 지급사유, 지급금액 칸에서 칸 너비를 채우지 않고 끝난 줄(글쓴이가 줄을 바꾼 자리)과 다음 줄 사이를 한 칸 띄우고, 지급금액 칸의
    # "1종 : …", "10년이상 : …" 줄은 새 문단으로 둔다(_spaced_lines). 끄면 "가입금액의 50%3종 : …", "1일당7만원"처럼 붙는다
    short_lines: bool = False
    # 위에서 칸을 채우지 않은 줄로 보는 남은 너비(지급사유 칸, 지급금액 칸. pt). 칸 안쪽 여백이 넓은 표는 낱말 가운데서 바뀐 줄도 이만큼 남는다(한화손해보험)
    short_room: tuple[float, float] = (12, 12)
    # 이름 끝에 여는 괄호만 남은 이름("가나비(1일-120일)(")을 "()"로 닫지 않고 원문의 글자 그대로 둔다. 괄호 안에 있던 글자를 모르므로 이름을
    # 사람이 정해야 하고, 짝이 맞지 않는 이름이라야 행 만들기가 보류한다(reader_rows.broken_brackets)
    open_names: bool = False
    # 급부 표가 이름 없는 "보장개시일 이후"만 적고, 면책 날수는 특약 이름을 늘어놓은 문단(요약서 앞쪽의 문답과 지급제한 절)에 적는 요약서(흥국화재).
    # 기계 검사의 기준을 추출 단위에 붙인다(heungkukfire.with_rules). 표 읽기에는 쓰지 않는다
    start_lists: bool = False
    # 2열 표(content_heads)의 이름 셀이 내용 여러 행에 걸쳐 병합된 표(롯데손해보험). 내용 셀의 양 끝까지 그은 가로선을 금액표의 선이 아니라
    # 행을 나누는 선으로 보고, 이름 셀이 위 행과 병합된 행을 그 특약의 다음 세부보장으로 읽는다. 끄면 그 행들이 한 행으로 합쳐진다
    shared_names: bool = False
    # 내용이 이 표시로 시작하는 세부보장의 적용범위에 표시 안의 글(group(1))을 둔다("[간편심사형Ⅱ]", "[일반심사형]". 롯데손해보험). 한 특약의
    # 심사유형마다 행이 따로 있는 표다. 표시는 지급사유에도 남긴다. 배치 나누기와 적재는 읽을단계(reader_rows.for_stages)로 한쪽만 고를 수 있다
    form_rows: re.Pattern | None = None
    # 지급사유와 금액을 문장 하나에 이어 적는 2열 표. 쪽 끝에서 잘린 행을 금액 줄("●") 대신 지급을 정하는 말로 가린다(_cut_sentence).
    # 이름을 다시 적은 쪽 첫 행도 같은 특약으로 잇고, 새 문단을 여는 줄("∎", "⦁") 앞과 짧게 끝난 줄 뒤에서 문단을 나눈다(_marked, _short_ends)
    paid_sentence: bool = False
    # 특약 이름에서 "(비갱신형/갱신형)" 앞의 "특별약관"을 뗀다(3N5 간편맞춤 78쪽, 79쪽의 두 특약). 같은 표의 다른 특약은 이 말을 적지 않는다
    bare_names: bool = False
    # 내용 셀 하나에 가입금액이 따로인 세부보장 여럿을 적은 특약(요약서 앞쪽에 세부보장을 모두 함께 가입해야 하는 특약의 목록이 있다)을 세부보장마다
    # 나눈다(_own_covers). 이름은 셀의 제목 줄("가나(다라진단)보장")이나 금액표 첫 칸의 글자다. 끄면 세부보장 하나로 합쳐진다
    own_covers: bool = False
    # 셀에 없는 면책 날수를 지급제한 절에 두 단으로 늘어놓은 특약 목록과 그 아래 보장개시일 문단에 적는 요약서. 그 날수와 이 회사 표기를 기계 검사의
    # 기준으로 붙인다(lotteins.py). 표 읽기에는 쓰지 않는다
    column_lists: bool = False
    # 머리행에서 지급금액 칸에 적히는 말. 한화손해보험의 한 요약서는 "지급액"으로 적는다
    amount_heads: tuple[str, ...] = ("지급금액",)
    # 표의 행을 회사 모듈(hanwhafire.riders)이 특약으로 묶는다(한화손해보험). 이름 칸 하나에 간편고지형 이름과 일반고지형 이름을 함께 적고, 이름만
    # 적은 행 아래에 세부보장 행을 들여 적고, 지급금액이 조건마다 다른 특약은 조건 행을 따로 둔 표다. 끄면 group_riders로 묶는다
    form_names: bool = False
    # 지급사유 칸 안에 조건 칸을 들여 그린 표. 위쪽 행과 왼쪽 여백이 ㄱ자로 이어진 칸을 표 찾기가 조건 칸까지 덮은 큰 칸으로 읽는다. 켜면 다른 칸 안에
    # 든 글자를 큰 칸의 글에서 뺀다. 끄면 조건 칸의 글이 앞 행의 지급사유에도 들어간다(한화손해보험)
    boxed_cells: bool = False


# 삼성화재: "□ 보험금 지급사유 및 지급금액" 절, "◆ 기본계약" 구분, 쉼표로 이은 이름
SAMSUNGFIRE = Layout("samsungfire")

# 메리츠화재: "(1) 보험금지급사유 및 지급금액" 절. 구분 표시(❍)는 글자로 풀면 "m"이 된다("m 기본계약").
# 특약 하나의 세부보장을 따로 적은 표 위에는 "m 무배당 … 특별약관2610"이나 "< 무배당 … 특별약관2610(일반심사형) >"가,
# 형(심사 유형)마다 표를 따로 둔 요약서에는 형 구간 앞에 "< 무배당 메리츠 …(통합간편심사형) >"가 적혀 있다.
# 지급사유와 지급금액이 같은 특약은 이름을 "/"로 이어 한 칸에 적는다("가나 진단비/갱신형 가나 진단비").
MERITZ = Layout(
    "meritz",
    section_start=re.compile(r"^\(1\)\s*보험금\s*지급사유\s*및\s*지급금액\s*$"),
    section_end=re.compile(r"^\(2\)\s*보험금\s*지급제한\s*사항"),
    section_title="(1) 보험금지급사유 및 지급금액",
    label=re.compile(r"^[m❍○◆]\s+(.+?)\s*$"),
    heading=re.compile(r"^[<＜]\s*(.+?)\s*[>＞]$"),
    rider_word="특별약관",
    slash_names=True, nested=True, notes=True, headless=True, trailing=True, merged=True,
    main_label="기본계약",
)

# KB라이프생명: "2. 보험금 지급사유 및 보험금 지급제한 사유" 절(다음 절은 "3. 일반적인 보험금 지급제한 사유").
# 절 안에서 "가. 간편심사형(3.5.5), 간편심사형(3.3.5)", "나. 일반심사형" 줄이 형 구간을 열고, 구간마다 "1) 주계약",
# "2) 선택특약" 줄 아래에 표가 있다. 칸은 셋이고 머리행의 첫 칸이 "급부명"(주계약)이나 "특약명"(선택특약)이다.
# 주계약 표의 이름 칸은 급부명이라 주계약 조각의 특별약관 이름은 "주계약"으로 둔다(main_title. 세부보장 이름은 급부명).
# 세부보장 이름 칸이 없어 특약 이름 칸 하나가 지급사유 여러 행에 걸쳐 병합되고, 그 칸과 지급금액 칸이 쪽을 넘어 이어진다
# (쪽 끝에 그 칸들의 아래 선이 없다). 지급사유 칸 안의 가로선은 작은 표가 아니라 행을 가르는 선이다. "주요치료Plus" 특약은
# 지급사유 칸이 설명 칸과 치료 이름 칸으로 갈리고, 치료 이름 칸이 행마다 따로, 설명 칸과 지급금액 칸은 여러 행에 걸쳐 병합된다.
KBLIFE = Layout(
    "kblife",
    section_start=re.compile(r"^\d+\.\s*보험금\s*지급사유\s*및\s*보험금\s*지급제한\s*사유\s*$"),
    section_end=re.compile(r"^\d+\.\s*일반적인\s*보험금\s*지급제한\s*사유"),
    section_title="2. 보험금 지급사유 및 보험금 지급제한 사유",
    label=re.compile(r"^\d+\)\s*(주계약|\S*특약)\s*$"),
    segment_line=re.compile(r"^[가-하]\.\s*([가-힣]*심사형)(?![가-힣])"),
    name_heads=("특약명", "급부명"),
    nested=True, trailing=True, merged=True, unnamed_rows=True, inner_tables=False, close_frame=True,
    main_label="주계약", main_title="주계약",
)

# 현대해상: "2. 보험금 지급사유, 지급금액 및 지급제한사항" 절의 첫 소절(지급사유와 지급금액 표. 다음 소절은 "나. 보험금
# 지급제한 사항"). 쪽마다 표가 두 단(왼쪽, 오른쪽)으로 실리고 단마다 머리행("구 분 | 지 급 사 유 | 지 급 금 액")이 다시 나온다. 표 양옆에
# 테두리가 없다. 표 위에 "[기본계약]", "[의무부가 특약]", "[선택계약]" 줄이 있고, 맨 왼쪽 좁은 칸에 묶음 이름("상해관련보장",
# 간편심사 요약서는 "기본계약", "의무가입특약"도)을 세로로 적는다. 특약 이름 칸 하나에 이름 둘("가나진단", "가나진단(갱신형)")을
# 쉼표나 줄 바꿈으로 이어 적고 지급사유, 지급금액은 함께 쓴다. 이름 칸 오른쪽에 묶음(경증상해진단)이나 플랜((기본형)) 칸이 더 있다.
HYUNDAI = Layout(
    "hyundai",
    section_start=re.compile(r"^\d+\.\s*보험금\s*지급사유\s*,\s*지급금액\s*및\s*지급제한\s*사항"),
    section_end=re.compile(r"^(?:.*\s)?나\.\s*보험금\s*지급제한\s*사항"),
    section_title="2. 보험금 지급사유, 지급금액 및 지급제한사항",
    label=re.compile(r"^\[\s*([^\[\]]*(?:계약|특약))\s*\]\s*$"),
    name_heads=("구분",),
    nested=True, trailing=True, merged=True,
    main_label="기본계약",
    two_up=True, open_sides=True, group_column=True,
    group_labels=("기본계약", "의무가입특약", "의무부가특약"), group_other="선택계약",
    doubled_names=True, reason_rows=True, name_tails=True, dotted=True, shared_whole=True,
    cell_fills=True, numbered_names=True, amount_parts=True, spaced_names=True, wait_table=True, page_rows=True,
)

# KB손해보험: "나. 보험금 지급사유, 지급금액 및 지급제한사항" 절의 첫 소절 "1) 보험금 지급사유 및 지급금액"(다음 소절은 "2) 보험금
# 지급제한 사항"). 표 위에 "□ 기본계약", "□ 의무부가 계약", "◇ 상해 관련 특별약관(자세한 사항은 …)" 줄이 구분을 적고, 간편심사와
# 일반심사를 함께 실은 요약서는 "[1종][3종] 간편심사형" 줄이 형 구간을 연다. 쪽마다 머리행이 다시 나온다. 기본 이름과 【갱신계약】
# 이름은 이름 칸만 따로이고 지급사유, 지급금액 칸은 병합되어 있다(갱신계약 행은 이름 칸에만 글자가 있어 notes를 켜면 주석 행으로 빠진다).
# 한 줄의 한글을 먼저 찍고 숫자, 괄호, 문장부호를 되돌아가 찍는 PDF다(line_order). 세부보장이 여럿인 특약은 "아래 N개의 세부보장별 …"
# 행 아래에 세부보장마다 행이 따로 있다(name_rows). 통합치료비 특약의 지급사유 칸 안에 금액표가 지급금액 자리까지 걸쳐 있다(open_inner).
KBINSURE = Layout(
    "kbinsure",
    section_start=re.compile(r"^1\)\s*보험금\s*지급사유\s*및\s*지급금액\s*$"),
    section_end=re.compile(r"^2\)\s*보험금\s*지급제한\s*사항"),
    section_title="1) 보험금 지급사유 및 지급금액",
    label=re.compile(r"^[□◇]\s*(.+?)\s*(?:\(자세한 사항은.*)?$"),
    segment_line=re.compile(r"^(?:\[\d+종\]\s*)+([가-힣]+심사형)(?![가-힣])"),
    nested=True, trailing=True, merged=True,
    main_label="기본계약",
    cover_rows=True, line_order=True, name_rows=True, open_inner=True, segment_in_kind=True,
    head_amounts=True, wait_notes=True,
)

# DB손해보험: "2. 보험금 지급사유 및 지급제한 사항" 절의 첫 소절(다음 소절은 "2) 보험금 지급제한 사항"이나 "(2) …"). 표가 2열이다.
# 머리행은 "구분 | 보장(보상)내용"(참좋은행복더블플러스)이나 "담보명 | 보험금의 종류 및 지급사유"(나에게맞춘간편)이고 쪽마다 다시
# 나온다. 내용 칸에 지급사유("▶")와 지급금액("●")을 차례로 적는다(content_heads). 표 위에 "□ 보통약관", "■ 특별약관(상해 관련)"
# 줄이 구분을 적는다. 종이나 간편고지 유형에 따른 구간은 없다. 쪽 끝에서 잘린 행의 이름은 앞 쪽, 뒤 쪽, 두 쪽에 나뉘어 적힌다.
# 내용 칸 안의 금액표는 양옆 테두리가 없고 칸이 여러 행에 걸쳐 병합되어 있다(_grids).
DBINS = Layout(
    "dbins",
    # 쪽 글자의 빈칸 일부가 NUL로 풀린다(PDF의 글자 표에 없는 고정폭 빈칸)
    section_start=re.compile(r"^2\.[\s\0]*보험금[\s\0]*지급사유[\s\0]*및[\s\0]*지급제한[\s\0]*사항[\s\0]*$"),
    section_end=re.compile(r"^\(?2\)[\s\0]*보험금[\s\0]*지급제한[\s\0]*사항"),
    section_title="2. 보험금 지급사유 및 지급제한 사항",
    label=re.compile(r"^[□■]\s*((?:보통|특별)약관.*?)\s*$"),
    name_heads=("구분", "담보명"),
    main_label="보통약관",
    content_heads=("보장(보상)내용", "보험금의종류및지급사유"), content_rows=True, renewal_pairs=True, wait_lists=True,
    # 나에게맞춘간편 요약서 120쪽 문단은 "(유사암제외)"를 빼고 적었다. 통합암진단비Ⅱ로 시작하는 특약은 표에 이것 하나뿐이다(45쪽)
    wait_list_names=(("통합암진단비Ⅱ(맞춤간편고지)(비갱신형/갱신형)", "통합암진단비Ⅱ(유사암제외)(맞춤간편고지)(비갱신형/갱신형)"),),
)

# NH농협손해보험: "◆ 보험금 지급사유 및 지급제한 사항" 아래 "1. 보험금 지급사유 및 지급금액" 절(다음 절은 "2. 보험금 지급제한 사항").
# "가. 기본계약", "나. 선택계약"(간편심사 요약서는 "가)", "나)"), "3) 상해관련 보장 특별약관" 줄이 구분을 적고 줄마다 새 표가 시작한다
# (원문에 끝 글자가 빠진 "7) 기타 특별약"도 있다). 간편심사 요약서는 "[ 1종(…(355간편심사형)) ]", "[ 2종(갱신형(355간편심사형)) ]" 두 줄이
# 형 구간을 연다. 이름 칸은 "(갱신형/세만기형)"이나 "(비갱신형/갱신형)"으로 시작해 갱신형 종의 특약과 다른 종의 특약을 함께 적는다
# (paired_names). 쪽을 넘는 행은 다음 쪽에 이름의 뒷부분만 적고(name_rests), 점선으로 그은 표는 다음 쪽에 머리행이 없다(headless).
NHFIRE = Layout(
    "nhfire",
    section_start=re.compile(r"^1\.\s*보험금\s*지급사유\s*및\s*지급금액\s*$"),
    section_end=re.compile(r"^2\.\s*보험금\s*지급제한\s*사항"),
    section_title="1. 보험금 지급사유 및 지급금액",
    label=re.compile(r"^(?:[가-하][.)]|\d+\))\s*(기본계약|선택계약|[^()]*특별약관?)\s*$"),
    segment_line=re.compile(r"^\[\s*\d+종\(.*\((\d+간편심사형)\)\)\s*\]$"),
    nested=True, headless=True, trailing=True, merged=True,
    main_label="기본계약",
    paired_names=re.compile(r"^\(\s*((?:비?갱신|세만기)형)\s*/\s*((?:비?갱신|세만기)형)\s*\)\s*"),
    name_rests=True, sold_only=True, amount_tables=True, repeated_riders=True,
    form_space=True, segment_at_end=True, wait_marks=True,
)

# 흥국화재: "가. 보험금 지급사유 및 지급금액" 절(다음 절은 "나. 보험금 지급제한 사항"). The건강한4565 요약서는 "(1) 기본계약",
# "(3) 상해" 줄마다 새 표가 시작하는 3열 표이고, 든든한3N5 요약서는 "1) 통합간편가입형", "2) 일반심사형" 줄이 형 구간을 열고 구간마다 표
# 하나가 이어진다(표 왼쪽의 좁은 칸에 "기본계약", "상해", "질병" 묶음 이름. group_words). 쪽마다 머리행("구 분 | 지급사유 | 지급금액")이
# 다시 나오고, 쪽 끝에서 잘린 행은 다음 쪽에 이름, 지급사유, 지급금액의 나머지만 적는다(page_cuts). 플래티넘 건강 리셋월렛 특약은 세부보장
# 이름을 지급사유 첫 줄에(reason_heads), 보험가입금액 풀이를 이름 칸에(name_notes) 적는다. 간병인사용 입원지원비의 금액표는 지급사유
# 칸에서 지급금액 자리까지 걸쳐 있다(open_inner).
HEUNGKUKFIRE = Layout(
    "heungkukfire",
    section_start=re.compile(r"^가\.\s*보험금\s*지급사유\s*및\s*지급금액\s*$"),
    section_end=re.compile(r"^나\.\s*보험금\s*지급제한\s*사항"),
    section_title="가. 보험금 지급사유 및 지급금액",
    label=re.compile(r"^\(\d+\)\s*([가-힣][가-힣 ]*?)\s*$"),
    segment_line=re.compile(r"^\d+\)\s*([가-힣]+(?:가입|심사)형)\s*$"),
    name_heads=("구분",),
    nested=True, trailing=True, merged=True,
    main_label="기본계약",
    group_column=True, group_words=True, open_inner=True, page_rows=True,
    page_cuts=True, reason_heads=True, name_notes=True, split_amounts=True, short_lines=True, open_names=True,
    spaced_names=True, doubled_names=True, start_lists=True,
)

# 롯데손해보험: 2번 절(지급사유, 지급금액, 지급제한) 아래 지급사유 소절(제목은 아래 LOTTEINS의 규칙. 다음 소절은 "□ 보험금 지급제한 사항").
# 절 표시 □가 글자로 풀리면 U+F000이 되고, 더끌림 포맨 요약서는 빈칸이 모두 NUL로 풀린다. 표가 2열이다: "구분 | 지급사유 및 지급금액"
# (3N5 간편맞춤은 "보장명 | 지급사유 및 지급금액"과 섞여 있다). "◦ 보통약관", "◦ 상해 관련 특별약관" 줄이 구분을 적는다. 3N5 간편맞춤의
# 특약은 이름 셀 하나에 "[간편심사형Ⅱ]" 행과 "[일반심사형]" 행이 따로 있다(shared_names, form_rows). 금액표에는 양옆 테두리가 있다. 이름 끝의
# "(비갱신형/갱신형)"은 두 특약을 한 번에 적은 표시다(renewal_pairs. 사업방법서는 "… 특별약관"과 "… 특별약관(갱신형)"으로 따로 적는다).
LOTTEINS = Layout(
    "lotteins",
    section_start=re.compile(r"^[□\uf000][\s\0]*보험금[\s\0]*지급사유[\s\0]*및[\s\0]*지급금액[\s\0]*$"),
    section_end=re.compile(r"^[□\uf000][\s\0]*보험금[\s\0]*지급제한[\s\0]*사항"),
    label=re.compile(r"^◦\s*(보통약관|(?:.*\s)?특별약관)\s*$"),
    name_heads=("구분", "보장명"),
    main_label="보통약관",
    content_heads=("지급사유및지급금액",), content_rows=True, renewal_pairs=True,
    shared_names=True, form_rows=re.compile(r"^\[\s*([가-힣]+심사형[ⅠⅡⅢ]?)\s*\]"), paid_sentence=True, bare_names=True,
    own_covers=True, column_lists=True,
)

# 한화손해보험: "나-1. 보험금 지급사유 및 지급금액" 절(다음 절은 "나-2. 보험금 지급제한 사항"). 표 하나가 쪽마다 머리행을 다시 적으며 이어지는 3열
# 표다. 머리행은 한아름종합이 "구 분 | 지급사유 | 지급액", 3N5 더간편이 "보 장 | 지급 사유 | 지급 금액"이고, 비용손해 특약의 네 쪽(한아름종합
# 103~106쪽)에는 머리행이 없다(headless). "■ 보통약관", "■ 상해관련 특별약관", "2) 특별약관" 줄이 구분을 적는다. 형 구간은 없다: 3N5 더간편은 간편고지형
# 이름("가나진단비(간편)")과 일반고지형 이름("가나진단비")을 이름 칸 하나에 함께 적거나 행을 따로 둔다. 특약으로 묶는 규칙은 hanwhafire.py에
# 있다. 지급사유 칸 안에 선으로 나뉜 것은 작은 표가 아니라 세부보장 행과 조건 행이다(inner_tables를 끈다). 각주 표시("주1)")는 위첨자다(line_order).
HANWHAFIRE = Layout(
    "hanwhafire",
    section_start=re.compile(r"^나-1\.\s*보험금\s*지급사유\s*및\s*지급금액\s*$"),
    section_end=re.compile(r"^나-2\.\s*보험금\s*지급제한\s*사항"),
    section_title="나-1. 보험금 지급사유 및 지급금액",
    label=re.compile(r"^(?:■|\d+\))\s*((?:\(독립특별약관\)\s*)?[^()]*(?:\([^()]*\)[^()]*)*(?:보통|특별)약관(?:\d{4})?)\s*$"),
    name_heads=("구분", "보장"), amount_heads=("지급액", "지급금액"),
    headless=True, trailing=True, merged=True, inner_tables=False,
    main_label="보통약관",
    line_order=True, spaced_names=True, short_lines=True, short_room=(17, 20), form_names=True, boxed_cells=True,
)

LAYOUTS = {layout.name: layout for layout in (SAMSUNGFIRE, MERITZ, KBLIFE, HYUNDAI, KBINSURE, DBINS, NHFIRE, HEUNGKUKFIRE,
                                              LOTTEINS, HANWHAFIRE)}
# 대상 설정의 상품 항목 "표읽기"에 적는 값 → 그 상품의 요약서에만 켜는 Layout 설정(with_options)
READ_OPTIONS = {"세부보장행": "cover_rows"}


def with_options(layout: Any, options: Iterable[str | Mapping[str, Any]] | None) -> Any:
    """대상 설정의 상품 항목 "표읽기"에 적은 보완을 켠 표 형식. 적은 것이 없으면 layout 그대로다. 모르는 값이면 ValueError.

    값이 이름("세부보장행")이면 요약서 전체에, {"보완": "세부보장행", "특약": [이름들]}이면 그 특약에만 켠다(cover_rows_for).
    같은 보완에 특약을 적은 항목이 여럿이면 특약 목록을 적은 순서대로 합친다(중복은 한 번). 요약서 전체에 켠 항목과 특약을 적은
    항목이 함께 있으면 특약 목록이 쓰이지 않으므로(read_riders_of) ValueError."""
    flags: dict[str, Any] = {}
    for option in options or ():
        name = option.get("보완") if isinstance(option, Mapping) else option
        if name not in READ_OPTIONS:
            raise ValueError(f"표읽기에 모르는 값: {name} (가능한 값: {', '.join(READ_OPTIONS)})")
        if not isinstance(option, Mapping):
            flags[READ_OPTIONS[name]] = True
        elif option.get("특약"):
            key = READ_OPTIONS[name] + "_for"
            flags[key] = tuple(dict.fromkeys((*flags.get(key, ()), *option["특약"])))
        else:
            raise ValueError(f"표읽기의 {name}에 특약 이름이 없음")
    for name, key in READ_OPTIONS.items():
        if key in flags and key + "_for" in flags:
            raise ValueError(f"표읽기의 {name}을 요약서 전체에 켠 항목과 특약을 골라 켠 항목이 함께 있음: {', '.join(flags[key + '_for'])}")
    return replace(layout, **flags) if flags else layout


_ONLY = re.compile(r"\s*[*＊※]\s*([^*＊※]*?에\s*한함)\s*")       # 이름 칸에 붙은 "*7종에 한함"
_SOLD = re.compile(r"\s*\(\s*(\d+\s*종(?:\s*,\s*\d+\s*종)*\s*만\s*판매)\s*\)\s*$")     # 이름 끝의 "(1종, 3종만 판매)". Layout.sold_only
# 종 번호. "7종", 그리고 번호를 이어 적은 "1, 2, 3종", "1~3종"
_VARIANT = re.compile(r"(?<!\d)(\d+(?:\s*(?:[,·ㆍ/~∼-]|및)\s*\d+)*)\s*종")
_VARIANT_STEP = re.compile(r"([~∼-])?\s*(\d+)")
# 칸 안에서 새 문단을 여는 줄. 이런 줄 앞에서는 줄을 잇지 않는다
_PARAGRAPH = re.compile(r"^(?:[※▷▶◆■□●○·∙ㆍ•*＊]|[-–]\s|주\s*\d*\)|\d+[.)]\s|\(\d+\)|[①-⑳])")
_INNER = re.compile(r"^· ([^:\n]*): (.*)$")                   # 칸 안의 작은 표를 풀어 적은 줄
_DOTS = re.compile(r"[·∙ㆍ•‧・]")
_TAGS = re.compile(r"^(?:\[[^\[\]]*\])+")                     # 이름 앞의 "[갱신형][간편]", "[건강]"
_NUMBERED = re.compile(r"(?<![\d.])\d{1,2}\.\s+")                # 이름 칸에 남은 번호 매김("4. 가나수술5. (다라)"). Layout.numbered_names
# Layout.spaced_names인 표의 번호 매김. 번호 뒤가 빈칸 글자 없이 벌어져 있을 뿐이라 빈칸 없이도 뗀다("7.5%"처럼 숫자가 이어지면 그대로 둔다)
_NUMBERED_TIGHT = re.compile(r"(?<![\d.])\d{1,2}\.(?![\d.])\s*")


def squash(text: str | None) -> str:
    """빈칸과 줄바꿈을 없애고 가운뎃점 모양을 하나로 맞춘다. 글자 대조에 쓴다."""
    return _DOTS.sub("·", re.sub(r"\s+", "", text or ""))


def name_key(name: str) -> str:
    """담보 이름을 서로 맞춰 볼 수 있게 줄인다.

    같은 담보가 가입 화면이나 정답셋에는 "[건강]암 진단비(유사암 제외)"로, 급부 표에는 "암 진단비(유사암 제외),"로
    적힌다. 앞의 대괄호 표시, 빈칸, 가운뎃점 모양, 끝의 쉼표 차이를 없앤다.
    """
    return _TAGS.sub("", squash(name)).rstrip(",")


# ---------------------------------------------------------------------------
# 표의 행 → 특별약관 조각 (PDF 없이 돌아가는 부분)
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class PageTable:
    """한 쪽에서 읽은 표 하나.

    rows는 행마다 칸의 글자를 왼쪽부터 담은 목록이다. 칸 값의 뜻은 pdfplumber의 Table.extract()와 같다.
    None은 옆이나 위 칸과 병합되어 따로 칸이 없는 자리, ""는 칸은 있는데 글자가 없는 자리다.
    칸 안의 줄바꿈은 "\\n"이고, 낱말이 끝나는 자리에서 줄이 바뀌었으면 줄 끝에 빈칸이 남아 있다.
    """
    page: int
    rows: Sequence[Sequence[str | None]]
    label: str = ""             # 표 바로 위에 적힌 구분. 예: "기본계약", "선택계약"
    open_end: bool = False      # 마지막 행의 지급사유가 문장 가운데서 끊겼는가(다음 쪽 첫 행으로 이어진다)
    segment: str = ""           # 형 구간. 예: "통합간편심사형". 형마다 표를 따로 둔 요약서에만 있다
    heading: str = ""           # 특약 하나의 세부 표이면 그 특약 이름(표 위 머리 줄). 행은 모두 이 특약의 세부보장이다
    head: tuple[int, int, int] | None = None    # (머리행 수, 지급사유 칸 번호, 지급금액 칸 번호). 머리행 없이 이어진 표만 적는다
    part: int = 0               # 쪽 안의 단(Layout.two_up. 0 왼쪽, 1 오른쪽). 왼쪽 단의 표가 같은 쪽 오른쪽 단으로 이어진다
    labels: tuple[str, ...] = ()    # 행마다의 구분(Layout.group_column). 비어 있으면 모든 행이 label이다


@dataclass(frozen=True)
class Line:
    """표의 한 행을 역할별로 읽은 것. 칸 값은 PageTable과 같은 뜻이다."""
    page: int
    rider: str | None           # 보장명 왼쪽 칸(특별약관 이름)
    cover: str | None           # 보장명 오른쪽 칸(세부보장 이름). 칸이 갈리지 않았으면 None
    reason: str | None
    amount: str | None
    label: str = ""
    top: bool = False           # 그 표에서 머리행 바로 다음 행인가
    cut: bool = False           # 쪽 끝에서 잘린 행인가
    # Layout.nested일 때 보장명 칸들(특약 칸 오른쪽, 특약 머리가 있는 표는 맨 왼쪽부터)의 글자.
    # None은 위 행과 병합되어 위의 이름을 물려받는 자리, ""는 이름이 없는 자리다. cover는 이 가운데 마지막 이름이다
    levels: tuple[str | None, ...] = ()
    segment: str = ""
    heading: str = ""
    remark: bool = False        # 특약 전체에 붙는 "※" 설명 행. 그 특약의 세부보장마다 지급사유 끝에 붙인다
    shared: bool = False        # 지급사유 칸이 위 행과 병합되어 위 행의 글을 물려받았다(Layout.merged)
    part: int = 0               # 쪽 안의 단(PageTable.part)
    last: int = 0               # 다음 쪽 행을 이은 행(_join_repeated)이 끝나는 쪽. 0이면 page와 같다


@dataclass(frozen=True)
class Cover:
    """세부보장 한 줄."""
    name: str
    reason: str
    amount: str
    page: int                   # 이 줄이 시작하는 쪽
    only: str = ""              # 이름 칸에 붙은 적용 범위. 예: "7종에 한함"


@dataclass(frozen=True)
class Rider:
    """특별약관 하나와 그 세부보장들."""
    title: str
    covers: tuple[Cover, ...]
    first_page: int
    last_page: int
    label: str = ""             # "기본계약", "선택계약"
    only: str = ""              # 특별약관 이름 칸에 붙은 적용 범위
    segment: str = ""           # 형 구간(형마다 표를 따로 둔 요약서만). 형이 적히지 않은 특약 머리의 표는 Layout.common
    main: bool | None = None    # 주계약(기본계약)인가. Layout.main_label이 없는 회사는 None
    parts: tuple[str, ...] = () # 이름 칸에 적힌 특약 이름들. 비어 있으면 title을 쉼표 규칙(split_names)으로 가른다

    @property
    def text(self) -> str:
        """모델이 읽을 글. 세부보장마다 보장명·지급사유·지급금액을 적는다."""
        head = [f"특별약관: {self.title}"]
        if self.label:
            head.append(f"구분: {self.label}")
        if self.segment:
            head.append(f"형: {self.segment}")
        if self.main is not None:
            head.append(f"주계약: {'예' if self.main else '아니오'}")
        if self.only:
            head.append(f"적용 범위: {self.only}")
        head.append(f"세부보장 {len(self.covers)}개")
        parts = ["\n".join(head)]
        for i, c in enumerate(self.covers, 1):
            rows = [f"[{i}] 보장명: {c.name}"]
            if c.only:
                rows.append(f"적용 범위: {c.only}")
            rows += [f"지급사유: {c.reason}", f"지급금액: {c.amount}"]
            parts.append("\n".join(rows))
        return "\n\n".join(parts)

    @property
    def names(self) -> tuple[str, ...]:
        """이름 칸에 적힌 특별약관 이름들. 지급사유가 같은 특별약관 여럿을 한 행에 쉼표로("/"로 잇는 회사도 있다) 이어 적은 표가 있다."""
        return self.parts or split_names(self.title)

    def to_block(self) -> Block:
        return Block(self.title, self.text, self.first_page, self.last_page)


def join_name(cell: str | None) -> str:
    """여러 줄에 갈린 이름을 한 줄로 잇는다.

    좁은 칸에서는 "[갱신\\n형][간편]\\n암 다빈치\\n로봇 수술\\n비"처럼 낱말 가운데서 줄이 바뀐다.
    줄 끝에 빈칸이 남아 있으면 낱말 사이에서 바뀐 것이므로 한 칸 띄우고, 없으면 붙여 쓴다.
    이름 앞 대괄호 표시에 붙은 빈칸과 끝에 남은 쉼표는 뗀다(표에 "암 진단비(유사암 제외),"로 적힌 행이 있다).
    """
    out = ""
    for line in (cell or "").split("\n"):
        if line.strip():
            out += line.lstrip()
    out = re.sub(r"\s+", " ", out).strip().rstrip(",").strip()
    return re.sub(r"^(?:\[[^\[\]]*\]\s*)+", lambda m: re.sub(r"\s+", "", m.group()), out)


def join_text(cell: str | None) -> str:
    """지급사유·지급금액 칸의 글을 문단 단위로 잇는다.

    칸 너비 때문에 바뀐 줄은 잇고("…급성심근경\\n색증으로" → "…급성심근경색증으로"),
    "※", "-", "▷"처럼 새 문단을 여는 줄과 빈 줄 다음 줄은 줄을 바꾼 채로 둔다.
    """
    paragraphs: list[str] = []
    fresh = True
    for line in (cell or "").split("\n"):
        if not line.strip():
            fresh = True
            continue
        if fresh or not paragraphs or _PARAGRAPH.match(line.strip()):
            paragraphs.append(line.lstrip())
        else:
            paragraphs[-1] += line.lstrip()
        fresh = False
    return "\n".join(re.sub(r"[ \t]+", " ", p).strip() for p in paragraphs)


def split_names(title: str) -> tuple[str, ...]:
    """한 칸에 이어 적힌 이름을 가른다.

    "가 치료비(연간1회한), 가 치료비(연간1회한)(기가입자용)"처럼 괄호 밖의 쉼표에서 가른다. 쉼표 앞이 닫는 괄호로
    끝날 때만 가른다("위·십이지장, 대장 양성종양 진단비"는 이름 하나다). 쉼표 없이 "…(1년50%) [갱신형]…"처럼
    닫는 괄호 뒤에 대괄호 표시가 새로 시작해도 가른다.
    """
    names: list[str] = []
    depth, start = 0, 0
    for i, ch in enumerate(title):
        if ch in "([":
            if ch == "[" and depth == 0 and title[start:i].rstrip().endswith(")"):
                names.append(title[start:i])
                start = i
            depth += 1
        elif ch in ")]":
            depth = max(depth - 1, 0)
        elif ch == "," and depth == 0 and title[start:i].rstrip().endswith(")"):
            names.append(title[start:i])
            start = i + 1
    names.append(title[start:])
    return tuple(n.strip() for n in names if n.strip())


def tidy_slash(name: str) -> str:
    """"/"로 이은 이름에서 "/" 앞뒤 빈칸을 없앤다. "가나 진단비/ 갱신형 가나 진단비" → "가나 진단비/갱신형 가나 진단비"."""
    return re.sub(r"\s*/\s*", "/", name)


def split_slash(title: str) -> tuple[str, ...]:
    """괄호 밖의 "/"에서 이름을 가른다. "가나 사망/갱신형 가나 사망" → 둘, "(다라용/마바용)가나 사망"은 하나."""
    names: list[str] = []
    depth, start = 0, 0
    for i, ch in enumerate(title):
        if ch in "([":
            depth += 1
        elif ch in ")]":
            depth = max(depth - 1, 0)
        elif ch == "/" and depth == 0:
            names.append(title[start:i])
            start = i + 1
    names.append(title[start:])
    return tuple(n.strip() for n in names if n.strip())


def split_doubled(title: str) -> tuple[str, ...]:
    """한 칸에 이어 적은 이름들을 가른다(Layout.doubled_names). 쉼표로 가른 다음(split_names), 이름이 앞부분을 그대로
    되풀이하면 되풀이가 시작하는 자리에서 가른다. "가나진단다라가나진단다라(갱신형)" → "가나진단다라", "가나진단다라(갱신형)".

    줄만 바꿔 이어 적은 두 이름은 글자로 풀면 붙어 버린다. 둘째 이름은 첫째 이름에 "(갱신형)" 같은 표시를 더한 형태라
    첫째 이름이 그대로 두 번 나온다. 빈칸은 비교하지 않는다(글자 사이를 벌려 맞춘 칸은 두 이름의 빈칸 자리가 다르다).
    되풀이되는 앞부분은 네 글자 이상이고, 가장 짧은 앞부분에서 가른다. 원문에서 닫는 괄호가 빠진 이름도 그대로 되풀이되므로
    괄호가 하나 열린 앞부분까지 가르고, 가른 이름마다 괄호 짝을 맞춘다(mend_brackets). 괄호 안이라 split_names가 가르지 않은
    쉼표("가나(다라,가나(다라)(갱신형)")와 두 이름 사이에 적힌 "/"("가나진단/ 가나진단(갱신형)")는 앞 이름의 끝으로 보고 뗀다.
    """
    out: list[str] = []
    for name in split_names(title):
        rest, pieces = name, []
        while True:
            at = [i for i, ch in enumerate(rest) if not ch.isspace()]
            bare = "".join(rest[i] for i in at)
            cut = next((at[k] for k in range(4, len(bare) // 2 + 1)
                        if bare[k:].startswith(bare[:k].rstrip(",/")) and _unclosed(bare[:k]) in (0, 1)), None)
            if cut is None:
                break
            pieces.append(rest[:cut].strip().rstrip(",/").strip())
            rest = rest[cut:]
        pieces.append(rest.strip())
        out += [mend_brackets(p) for p in pieces] if len(pieces) > 1 else pieces
    return tuple(n for n in out if n)


_RENEWAL_PAIR = re.compile(r"\(\s*비갱신형\s*/\s*갱신형\s*\)(?:\s*특별약관)?$")


def split_renewal(title: str) -> tuple[str, ...]:
    """이름 끝의 "(비갱신형/갱신형)"을 두 특약 이름으로 푼다(Layout.renewal_pairs). 표시 뒤에 붙은 "특별약관"은 뗀다. 표시가 없으면 빈 묶음이다.

    "가나진단비(다라고지)(비갱신형/갱신형)" → "가나진단비(다라고지)", "가나진단비(다라고지)(갱신형)". 사업방법서가 두 특약을 따로 적는 이름이다.
    """
    found = _RENEWAL_PAIR.search(title)
    if not found:
        return ()
    name = title[:found.start()].rstrip()
    return name, name + "(갱신형)"


_RENEWAL_MARK = re.compile(r"\[갱신형\]|(?<!비)갱신형")      # reader_rows.is_renewal의 기준에서 【갱신계약】만 뺀 것(빈칸을 지운 글자에서 찾음)


def plain_name(names: Sequence[str]) -> str:
    """한 칸에 함께 적힌 비갱신형과 갱신형 이름 가운데 세부보장 이름으로 쓸 이름(Layout.doubled_names).

    원문에 적힌 차례와 관계없이 갱신형 표시가 없는 이름을 쓴다("가나진단(갱신형)", "가나진단" → "가나진단"). 이 이름이 급부 이름이
    되고 급부ID의 재료가 되므로, 갱신형 이름이 먼저 적힌 행도 비갱신형 이름이 먼저 적힌 행과 같은 이름을 내야 한다.
    모두 갱신형이거나 모두 갱신형이 아니면 첫 이름이다.
    """
    plain = [n for n in names if not _RENEWAL_MARK.search(squash(n))]
    return plain[0] if plain and len(plain) < len(names) else names[0]


def first_doubled(name: str) -> str:
    """한 칸에 이어 적은 두 이름("가나진단", "가나진단(갱신형)")이면 그 가운데 갱신형 표시가 없는 이름(plain_name),
    아니면 이름 그대로(Layout.doubled_names).

    세부보장 이름 칸에도 비갱신형과 갱신형의 세부보장 이름을 함께 적은 행이 있다. 세부보장 이름은 하나여야 하므로(급부 이름이
    된다) 이름 하나만 쓴다. 두 이름은 가장 짧은 이름이 나머지 이름의 앞부분일 때 같은 이름의 두 표기로 본다. 갱신형 이름이 먼저
    적혀도("가나진단(갱신형), 가나진단") 같다. 쉼표로 이은 다른 이름들("1종(가나), 2종(다라)")은 앞부분이 같지 않으므로 그대로 둔다.
    """
    parts = split_doubled(name)
    if len(parts) < 2:
        return name
    keys = [squash(p) for p in parts]
    head = min(keys, key=len).rstrip(")")
    return plain_name(parts) if all(k.startswith(head) for k in keys) else name


def mend_brackets(name: str) -> str:
    """원문에서 소괄호 하나가 빠진 이름의 짝을 맞춘다. 빠진 자리가 분명한 두 경우만 고친다.

    - 마지막 괄호 묶음이 닫히지 않은 채 이름이 끝나면 끝에서 닫는다. "가나 치료비(1년감액" → "가나 치료비(1년감액)"
    - 여는 괄호 없이 닫는 괄호가 나오고 그 앞에 닫힌 괄호 묶음이 있으면, 그 묶음 바로 뒤에서 연다.
      "가나 수술비(다라 제외) 마바 제외)(1년50%)" → "가나 수술비(다라 제외) (마바 제외)(1년50%)"
    가운데 묶음이 닫히지 않았거나, 앞에 괄호 묶음이 없거나, 앞 묶음과 닫는 괄호 사이에 글자가 없는 것처럼
    자리를 정할 수 없으면 그대로 둔다.
    대괄호 표시("[갱신형]")는 건드리지 않는다. 쪽을 넘어 갈린 이름은 다 이은 다음에 쓴다(이을 토막이 남은 이름을 닫으면 안 된다).
    """
    out, opened, after = name, [], None        # 열린 "("의 자리들, 마지막으로 닫힌 묶음 바로 뒤 자리
    i = 0
    while i < len(out):
        if out[i] == "(":
            opened.append(i)
        elif out[i] == ")":
            if opened:
                opened.pop()
            elif after is not None and out[after:i].strip():
                at = after + len(out[after:i]) - len(out[after:i].lstrip())
                out = out[:at] + "(" + out[at:]
                i += 1
            else:
                return name
            if not opened:
                after = i + 1
        i += 1
    if len(opened) == 1 and opened[0] == out.rfind("("):
        out += ")"
    return out


def _mend_filled(name: str) -> str:
    """mend_brackets와 같되 여는 괄호로 끝나는 이름은 그대로 둔다(Layout.open_names)."""
    return name if name.rstrip().endswith("(") else mend_brackets(name)


def split_only(name: str) -> tuple[str, str]:
    """이름에 붙은 적용 범위 표시를 뗀다. "보험료 납입면제대상 *7종에 한함" → ("보험료 납입면제대상", "7종에 한함")."""
    m = _ONLY.search(name)
    if not m:
        return name, ""
    return (name[:m.start()] + " " + name[m.end():]).strip(), re.sub(r"\s+", " ", m.group(1)).strip()


def _head_words(layout: Layout) -> tuple[str, ...]:
    """머리행에 적히는 말. 보장명 칸의 말(Layout.name_heads)과 지급사유, 지급금액."""
    return (*layout.name_heads, _HEAD_WORDS[1], *layout.amount_heads)


def _columns(rows: Sequence[Sequence[str | None]], layout: Layout = SAMSUNGFIRE) -> tuple[int, int, int] | None:
    """머리행을 읽어 (머리행 수, 지급사유 칸 번호, 지급금액 칸 번호)를 알아낸다. 급부 표의 머리행이 없으면 None.

    머리행은 병합 때문에 두세 행으로 갈려 읽히기도 한다. 글자가 머리말뿐인 행을 위에서부터 머리행으로 본다.
    """
    words = _head_words(layout)
    reason = amount = None
    count = 0
    for i, row in enumerate(rows[:4]):
        cells = [squash(c) for c in row]
        if any(c and c not in words for c in cells):
            break
        count = i + 1
        for j, c in enumerate(cells):
            if c == "지급사유":
                reason = j
            elif c in layout.amount_heads:
                amount = j
    if reason is None or amount is None or not 0 < reason < amount:
        return None
    return count, reason, amount


def _first(cells: Sequence[str | None]) -> str | None:
    """병합으로 빈 자리(None)를 건너뛰고 처음 나오는 칸. 글자가 있는 칸을 먼저 고른다."""
    filled = [c for c in cells if c is not None]
    return next((c for c in filled if c.strip()), filled[0] if filled else None)


def is_note_row(row: Sequence[str | None]) -> bool:
    """표 너비를 다 차지한 행인가. 맨 왼쪽 칸에만 글자가 있고 나머지는 모두 병합된 자리(None)다. "주1) …", "※ …" 같은 주석이다.

    지급금액 자리는 ""일 수 있다(Layout.merged가 넓게 병합된 칸 오른쪽의 지급금액 자리를 ""로 둔다).
    """
    return (len(row) >= 3 and bool((row[0] or "").strip()) and all(c is None for c in row[1:-1])
            and row[-1] in (None, ""))


def _levels(cells: Sequence[str | None], top: bool, blank: bool) -> tuple[str | None, ...]:
    """보장명 칸들을 단별로 읽는다. 위 행과 병합된 자리는 None(위의 이름을 물려받는다), 이름이 없는 자리는 "".

    None은 위 행과 병합된 자리일 수도, 왼쪽 칸과 병합된 자리일 수도 있다. 왼쪽 칸이 모두 비어 있을 때만 위 행과
    병합된 것으로 본다(왼쪽에 이름이 있으면 그 이름 칸이 옆으로 넓게 병합된 것이다). 표의 첫 행에서 빈 칸("")은
    앞 쪽에서 병합된 칸이 쪽을 넘어온 자리라 마찬가지로 물려받는다. blank는 이 칸들 왼쪽(특약 칸)이 비었는가.
    """
    out: list[str | None] = []
    for c in cells:
        if c is not None and c.strip():
            out.append(c)
            blank = False
        elif c is None or top:
            out.append(None if blank else "")
        else:
            out.append("")
    return tuple(out)


def _remark(cells: Sequence[str | None]) -> str | None:
    """특약 칸이 병합된(비거나 None) 행에서 처음 적힌 칸이 "※"로 시작하고 그 뒤로 적힌 칸이 없으면 그 글.

    세부보장 행들 아래에 "※ 가나보장개시일은 …"처럼 그 특약 전체에 붙는 설명을 적은 행이다(Layout.merged).
    """
    if (cells[0] or "").strip():
        return None
    filled = [c for c in cells[1:] if c is not None and c.strip()]
    return filled[0] if len(filled) == 1 and filled[0].strip().startswith("※") else None


def table_lines(table: PageTable, layout: Layout = SAMSUNGFIRE) -> list[Line]:
    """표 하나의 행을 역할별로 읽는다. 머리행은 건너뛴다. 급부 표가 아닌 표(머리행이 다른 표)는 빈 목록.

    보장명 칸은 지급사유 칸 왼쪽의 칸 전부다. 맨 왼쪽이 특별약관 이름이고, 나머지 가운데 글자가 있는 칸이
    세부보장 이름이다(쪽에 따라 세로선 자리가 달라 보장명 칸이 셋으로 읽히는 표가 있다).

    Layout.nested이면 가운데 칸들을 단별로 levels에 담는다(특약 > 묶음 > 세부보장처럼 보장명 칸이 셋인 표).
    특약 머리가 있는 표(heading)는 맨 왼쪽 칸도 특약 이름이 아니라 세부보장 이름의 단이다.
    Layout.merged이면 지급사유 머리 아래 칸이 여럿으로 갈린 표에서 글이 가장 많은 칸만 지급사유로 읽고, 나머지 칸
    ("특정소액암" 같은 세부보장 이름, "자가용운전자형", "4주미만 진단시" 같은 조건)은 세부보장 이름의 단으로 levels 끝에 붙인다.
    Layout.notes이면 표 너비를 다 차지한 주석 행 가운데 "※"로 시작하는 행은 그 특약에 붙는 설명(remark)으로,
    나머지("주1) …")는 건너뛴다(table_notes가 따로 모은다).
    """
    found = table.head or _columns(table.rows, layout)
    if found is None:
        return []
    count, reason, amount = found
    lines = []
    body = [list(row) + [None] * (amount + 1 - len(row)) for row in table.rows[count:]]
    skip = _fold_split_rows(body, reason, amount) if layout.page_rows else set()
    if layout.name_rows and amount - reason > 2:
        body, amount = _two_reason_cells(body, reason, amount)
    first = next((k for k in range(len(body)) if k not in skip), 0)
    said: dict[int, str] = {}           # 지급사유 칸에 마지막으로 적힌 글. Layout.merged
    main = _main_reason(body, reason, amount)
    for i, row in enumerate(body):
        if i in skip:
            continue
        top = i == first
        label = table.labels[count + i] if table.labels else table.label
        if layout.notes and is_note_row(row):
            if (row[0] or "").strip().startswith("※"):
                lines.append(Line(table.page, None, None, row[0], "", label, top, False,
                                  segment=table.segment, heading=table.heading, remark=True, part=table.part))
            continue
        if layout.merged and row[amount] == "" and _remark(row[:amount]) is not None:
            lines.append(Line(table.page, None, None, _remark(row[:amount]), "", label, top, False,
                              segment=table.segment, heading=table.heading, remark=True, part=table.part))
            continue
        texts = [c for c in row[reason:amount] if c is not None]
        extra: tuple[str | None, ...] = ()
        if layout.merged:
            texts, extra = _reason_cells(row[reason:amount], main - reason, said, top)
        rider, cover, levels = row[0], _first(row[1:reason]) if reason > 1 else None, ()
        if layout.nested:
            if table.heading:
                rider, levels = None, _levels(row[:reason], top, True)
            else:
                tail = layout.name_tails and top and _unopened(row[0])     # 앞 쪽 특약 이름의 꼬리만 적힌 칸
                levels = _levels(row[1:reason], top, (not (row[0] or "").strip() and (row[0] is None or top)) or tail)
            levels += extra
            cover = next((c for c in reversed(levels) if c), None)
        lines.append(Line(
            page=table.page,
            rider=rider,
            cover=cover,
            reason="\n".join(texts) if texts else None,
            amount=_first(row[amount:]),
            label=label,
            top=top,
            cut=table.open_end and i == len(body) - 1,
            levels=levels,
            segment=table.segment,
            heading=table.heading,
            shared=layout.merged and not top and bool(texts) and all(c is None for c in row[reason:main + 1]),
            part=table.part,
        ))
    return lines


def _fold_split_rows(body: list[list[str | None]], reason: int, amount: int) -> set[int]:
    """지급사유 셀만 글자 없는 얇은 행과 그 아래 행으로 나뉜 두 행을 아래 행 하나로 합치고, 건너뛸 위 행 번호들을 돌려준다(Layout.page_rows).

    위 행은 지급사유 셀에 글자가 없고 이름 셀도 비었으며 지급금액 셀에만 글이 있다. 아래 행은 지급사유 셀에만 글이 있고
    나머지 셀은 모두 위 행과 병합되어(None) 있다. 그대로 읽으면 위 행이 지급사유 없는 행이 되어 앞 행의 지급금액에 합쳐지고
    아래 행은 합쳐진 금액을 물려받는다. 합친 행은 위 행의 이름 셀과 지급금액 셀, 아래 행의 지급사유 셀이다(body를 고친다).
    """
    skip: set[int] = set()
    for i in range(len(body) - 1):
        upper, lower = body[i], body[i + 1]
        if i in skip or len(upper) != len(lower):
            continue
        empty = all(c is None or not c.strip() for c in upper[:amount])
        spanned = all(c is None for c in lower[:reason]) and all(c is None for c in lower[amount:])
        if (empty and any(c is not None for c in upper[reason:amount]) and (upper[amount] or "").strip()
                and spanned and any((c or "").strip() for c in lower[reason:amount])):
            body[i + 1] = upper[:reason] + lower[reason:amount] + upper[amount:]
            skip.add(i)
    return skip


def _two_reason_cells(body: Sequence[list[str | None]], reason: int, amount: int) -> tuple[list[list[str | None]], int]:
    """지급사유 머리 아래 칸을 (세부보장 이름, 지급사유) 둘로 맞춘 행들과 새 지급금액 칸 번호(Layout.name_rows).

    이름과 지급사유를 가르는 세로선의 자리가 행 묶음마다 다르면 칸이 셋 이상으로 읽히고 지급사유가 행마다 다른 칸에 든다.
    행마다 적힌 칸이 둘이면 앞이 이름, 뒤가 지급사유이고, 하나면 갈리지 않은 지급사유 칸이다(왼쪽이 위 행과 병합된 자리면 지급사유만
    따로 적은 행). 적힌 칸이 셋 이상인 행이 있으면 맞추지 않고 그대로 돌려준다.
    """
    out = []
    for row in body:
        cells = row[reason:amount]
        texts = [c for c in cells if c is not None]
        if len(texts) > 2:
            return list(body), amount
        if len(texts) == 2:
            pair: list[str | None] = texts
        elif texts:
            pair = [None, texts[0]] if cells[0] is None else [texts[0], None]
        else:
            pair = [None, None]
        out.append(row[:reason] + pair + row[amount:])
    return out, reason + 2


def _main_reason(body: Sequence[Sequence[str | None]], reason: int, amount: int) -> int:
    """지급사유 머리 아래 칸이 여럿으로 갈린 표에서 지급사유 글이 든 칸의 번호. 글이 가장 많은 칸이다.

    지급사유 칸들이 모두 따로 있는 행(옆으로 병합되지 않은 행)의 글만 센다. 옆으로 넓게 병합된 칸의 글은 맨 왼쪽 칸
    번호로 읽히기 때문이다. 그런 행이 없으면 모든 행의 글을 센다.
    """
    if amount - reason < 2 or not body:
        return reason
    split = [r for r in body if all(c is not None for c in r[reason:amount])] or list(body)
    return max(range(reason, amount), key=lambda j: (sum(len(r[j] or "") for r in split), -j))


def _reason_cells(cells: Sequence[str | None], main: int, said: dict[int, str],
                  top: bool) -> tuple[list[str], tuple[str | None, ...]]:
    """지급사유 머리 아래 칸들을 (지급사유 글, 세부보장 이름의 단들)로 읽는다(Layout.merged).

    main은 지급사유 글이 든 칸(표에서 글이 가장 많은 칸)이다. 나머지 칸은 이름의 단이다. 칸이 하나뿐이면 그 칸이 지급사유다.
    - 위 행과 병합된 칸(None, 왼쪽 칸들도 모두 None)은 지급사유이면 위 행의 글을 물려받고(said), 이름이면 None(물려받음)이다.
    - 왼쪽 칸에 글이 있는데 None인 자리는 왼쪽 칸이 옆으로 넓게 병합된 자리다. 지급사유 칸이 그렇게 비었으면
      지급사유 칸까지 덮은 왼쪽 칸의 글이 지급사유다(그 칸은 이름의 단에서 뺀다).
    """
    names: list[str | None] = []
    text: str | None = None
    blank, wide = True, None
    for j, c in enumerate(cells):
        vertical = c is None and blank and not top
        if j == main:
            if c is not None:
                text = said[main] = c
            elif vertical and main in said:
                text = said[main]
            elif not vertical:
                wide = max((k for k in range(j) if cells[k] is not None), default=None)
            names.append("")
        elif c is not None:
            names.append(c if c.strip() else "")
        else:
            names.append(None if vertical or (top and blank) else "")
        if c is not None:
            blank = False
    if wide is not None:
        text, names[wide] = cells[wide], ""
        said[main] = text or ""
    names = [v for k, v in enumerate(names) if k != main]
    return ([text] if text is not None else []), tuple(names)


def table_notes(tables: Iterable[PageTable], layout: Layout = SAMSUNGFIRE) -> list[dict[str, Any]]:
    """급부 표 안의 주석 행(표 너비를 다 차지한 "주1) …")을 쪽, 형, 특약 머리와 함께 모은다. Layout.notes인 회사만.

    "※"로 시작하는 행은 바로 위 특약의 세부보장에 붙이므로(table_lines의 remark) 여기에 넣지 않는다.
    Layout.head_amounts이면 표 너비를 다 차지한 행 대신 세부보장이 여럿인 특약의 이름 행에 적힌 지급금액 글을 모은다. 특약머리가
    그 특약의 이름이라 그 특약에만 걸린다(reader_rows.note_owners). Layout.name_notes이면 이름 칸에 적힌 "※" 풀이를 모은다.
    """
    out: list[dict[str, Any]] = []
    if layout.head_amounts:
        heads: list[Line] = []
        _name_rows((line for table in tables for line in table_lines(table, layout)), heads)
        return [{"쪽": h.page, "형": h.segment, "특약머리": mend_brackets(split_only(join_name(h.rider))[0]), "글": join_text(h.amount)}
                for h in heads if (h.amount or "").strip()]
    if layout.name_notes:
        group_riders((line for table in tables for line in table_lines(table, layout)), layout, out)
        return out
    if not layout.notes:
        return out
    for table in tables:
        found = table.head or _columns(table.rows, layout)
        if found is None:
            continue
        for row in table.rows[found[0]:]:
            if is_note_row(row) and not (row[0] or "").strip().startswith("※"):
                out.append({"쪽": table.page, "형": table.segment, "특약머리": table.heading, "글": join_text(row[0])})
    return out


def _unclosed(text: str | None) -> int:
    text = text or ""
    return text.count("(") + text.count("[") - text.count(")") - text.count("]")


def _unopened(text: str | None) -> bool:
    """여는 괄호 없이 닫는 괄호가 먼저 나오는가. 앞 쪽에서 잘려 넘어온 이름 토막이 그렇다("년50%)")."""
    depth = 0
    for ch in text or "":
        depth += ch in "(["
        depth -= ch in ")]"
        if depth < 0:
            return True
    return False


def _cut_tail(prev: Line, line: Line) -> bool:
    """특약 이름 칸이 빈 쪽 첫 행이 앞 쪽 마지막 행의 잘린 뒷부분인가(Layout.unnamed_rows).

    세부보장 이름 칸이 없는 표에서는 이름 칸이 빈 쪽 첫 행이 대개 같은 특약의 다음 행이다(병합된 특약 이름 칸이 쪽을 넘었다).
    아래 표시가 있을 때만 잘린 행으로 본다.
    - 앞 행의 지급사유 마지막 줄이 칸 너비를 꽉 채웠고(표를 읽을 때 알아낸다) 닫는 괄호나 마침표로 끝나지 않았다.
      "(최초 1회한)"처럼 괄호로 끝난 한 줄짜리 지급사유는 칸을 꽉 채워도 문장이 끝난 것이다.
    - 이 행의 지급사유가 비었거나 "("로 시작한다(앞 문장에 붙는 단서).
    - 이 행의 지급금액이 "("로 시작하거나 여는 괄호 없이 닫는 괄호가 나온다(금액 글의 뒷부분).
    - 앞 행의 지급사유나 지급금액이 괄호가 열린 채 끝났다.
    """
    reason, amount = (line.reason or "").strip(), (line.amount or "").strip()
    cut = prev.cut and not (prev.reason or "").rstrip().endswith((")", "."))
    return (cut or not reason or reason.startswith("(") or amount.startswith("(") or _unopened(amount)
            or _unclosed(prev.reason) > 0 or _unclosed(prev.amount) > 0)


def _new_row(prev: Line, line: Line) -> bool:
    """이름 셀이 빈 쪽 첫 행이 앞 행의 뒷부분이 아니라 같은 특약의 새 세부보장인가(Layout.page_rows).

    특약 이름 셀이 여러 세부보장 행에 걸쳐 병합되어 쪽을 넘으면 다음 쪽 첫 행은 이름 셀이 비어 있다. 아래가 모두 맞으면 새 행이다.
    - 앞 행의 지급사유가 문장으로 끝났다("경우", 닫는 괄호, 마침표로 끝나고 괄호가 열린 채 끝나지 않았다).
    - 이 행에 지급사유가 있고 "("나 문단 표시로 시작하지 않는다(앞 문장에 이어지는 단서나 추가 설명 행이 아니다).
    - 이 행의 지급금액이 "("로 시작하지 않고 여는 괄호 없이 닫는 괄호가 나오지 않는다(금액 글의 뒷부분이 아니다).
    앞 행의 지급금액 셀이 괄호가 열린 채 끝났으면 잘린 행으로 본다.
    """
    reason, amount = (line.reason or "").strip(), (line.amount or "").strip()
    ended = (prev.reason or "").rstrip().endswith(("경우", ")", "."))
    return (ended and bool(reason) and not reason.startswith("(") and not _PARAGRAPH.match(reason)
            and not amount.startswith("(") and not _unopened(amount)
            and _unclosed(prev.reason) <= 0 and _unclosed(prev.amount) <= 0)


def _name_rest(title: str, cell: str | None, lead: re.Pattern) -> bool:
    """쪽 첫 행의 이름 칸에 앞 쪽 이름(title)의 뒷부분만 적혀 있는가(Layout.name_rests).

    특약 이름은 가입 형태 표시(lead, Layout.paired_names)나 낱말로 시작한다. 앞 쪽에 표시만 적혔거나("(비갱신형/갱신형)") 앞 이름의
    괄호가 열린 채 끝났거나, 이 칸이 표시가 아닌 괄호 토막("(355간편가입)")이나 여는 괄호 없이 닫는 토막("연간1회한)")이면 뒷부분이다.
    """
    before, rest = squash(title), squash(cell)
    if not rest or lead.match(rest):
        return False
    return bool(rest.startswith("(") or _unopened(rest) or _unclosed(before) > 0 or lead.fullmatch(before))


def _cut_name(title: str, cell: str | None) -> bool:
    """쪽 첫 행의 이름 칸이 앞 쪽 이름(title)의 괄호 토막인가(Layout.page_cuts). 괄호로 시작하거나("(가나형)"), 여는 괄호 없이 닫거나,
    앞 이름의 괄호가 열린 채 끝났다. 특약 이름은 괄호로 시작하지 않는다."""
    rest = squash(cell)
    return bool(rest) and (rest.startswith("(") or _unopened(rest) or _unclosed(title) > 0)


def _continues(prev: Line | None, line: Line, unnamed: bool = False, fresh: bool = False,
               rest: bool = False, cuts: bool = False) -> bool:
    """쪽 첫 행이 앞 쪽 마지막 행에서 이어지는 행인가(행 하나가 쪽 끝에서 잘린 경우).

    잘린 행의 뒷부분은 지급금액 칸이 비어 있다(금액은 앞 쪽에 적힌다). 지급금액 칸이 빈 쪽 첫 행 가운데
    - 이름 칸이 모두 비었거나,
    - 앞 행의 지급사유가 문장 가운데서 끊겼거나(표를 읽을 때 알아낸다),
    - 지급사유가 없거나 "※"처럼 덧붙이는 줄로 시작하거나,
    - 이름의 괄호가 앞 행에서 열린 채 끝났거나 이 행에서 닫히기만 하면
    이어지는 행으로 본다. 나머지는 병합된 지급금액 칸이 쪽을 넘어온 새 세부보장이다.
    unnamed(Layout.unnamed_rows)이면 특약 이름 칸이 빈 행은 _cut_tail로 가린다.
    fresh(Layout.page_rows)이면 이름 셀이 비고 지급금액이 있는 행도 _new_row이면 새 세부보장으로 본다.
    rest는 이름 칸에 앞 쪽 이름의 뒷부분만 적힌 행인가(_name_rest, _cut_name). 그러면 지급금액이 있어도 이어지는 행이다.
    cuts(Layout.page_cuts)이면 지급금액이 빈 쪽 첫 행은 이름 칸의 글자와 관계없이 이어지는 행이다.
    """
    if prev is None or not line.top or (prev.page, prev.part) == (line.page, line.part) or prev.label != line.label:
        return False
    if rest or (cuts and not (line.amount or "").strip()):
        return True
    named = bool((line.rider or "").strip() or (line.cover or "").strip())
    if unnamed and not (line.rider or "").strip():
        return _cut_tail(prev, line)
    if (line.amount or "").strip():
        return not named and not (fresh and _new_row(prev, line))
    if not named or prev.cut:
        return True
    reason = (line.reason or "").strip()
    if not reason or _PARAGRAPH.match(reason):
        return True
    return (_unclosed(prev.rider) > 0 or _unclosed(prev.cover) > 0
            or _unopened(line.rider) or _unopened(line.cover))


def _name_tail(prev: Line | None, line: Line, bare: bool = False) -> bool:
    """쪽 첫 행의 특별약관 칸이 앞 쪽 특별약관 이름의 꼬리이고, 행 자체는 새 세부보장인가.

    특별약관 칸은 세부보장 여러 행에 걸쳐 병합되어 있어서, 이름이 길면 칸이 쪽을 넘으며 이름이 두 쪽에 갈린다.
    그런데 앞 쪽 마지막 세부보장 행이 거기서 끝났으면 다음 쪽 첫 행은 이름과 금액이 따로 적힌 새 세부보장이다.
    이름 꼬리는 여는 괄호 없이 닫는 괄호가 먼저 나오는 토막이다("50%)"). 새 특별약관의 이름은 그렇게 시작하지 않는다.
    _continues가 이어지는 행으로 보지 않은 행에만 쓴다(세부보장 칸이 있는 행만). bare(Layout.name_tails)이면 세부보장 칸이
    비어 위 행의 이름을 물려받는 행도 본다.
    """
    return (prev is not None and line.top and (prev.page, prev.part) != (line.page, line.part) and prev.label == line.label
            and (bare or bool((line.cover or "").strip())) and _unopened(line.rider))


_NAME_MARK = re.compile(r"주\s*\d+\s*\)")                       # 이름에 달린 각주 표시("가나진단비주1)")
_COVERS_BELOW = re.compile(r"^아래(\d+)개의세부보장별지급사유에따름$")     # 빈칸을 뗀 지급사유
_BULLET_NAME = re.compile(r"^•\s*([^:]+?)\s*:")                  # 지급사유 첫머리에 적은 세부보장 이름("• 가나입원일당: …")
_SERIES = re.compile(r"[ⅠⅡⅢⅣⅤⅥⅦⅧⅨⅩ]")


def _name_rows(lines: Iterable[Line], heads: list[Line] | None = None) -> list[Line]:
    """특약마다 이름 행이 있는 표의 행을 정리한다(Layout.name_rows). 이름과 지급사유의 글자는 바꾸지 않고 행의 역할만 바꾼다.

    1. 이름에 달린 각주 표시("주1)")를 뗀다. 각주 번호는 쪽 구성에 따라 바뀌는 표시이고 특약 이름이 아니다.
    2. 쪽 첫 행의 이름이 앞 쪽 마지막 행(지급사유 칸을 함께 쓰는 행 포함)의 이름과 같으면 앞 행에 잇는다(_join_repeated).
    3. 이름 칸이 갈린 행들의 오른쪽 이름이 모두 왼쪽 이름에 순번(Ⅰ, Ⅱ …)을 붙인 것이면 왼쪽은 묶음 이름이고 오른쪽이 특약 이름이다(_split_series).
    4. 지급사유가 "아래 N개의 세부보장별 지급사유에 따름"인 행 다음의 N개 행을 그 특약의 세부보장으로 옮긴다(_fold_below).
    5. 이름 칸이 한 단인 행의 지급사유가 "• 이름: …"으로 시작하면 그 이름이 세부보장 이름이다.
    쪽마다 이름을 다시 적으므로 이름이 적힌 첫 행은 앞 쪽 행의 뒷부분으로 보지 않는다(top을 끈다).
    heads를 주면 4에서 없앤 특약 이름 행을 담는다(table_notes가 그 행의 지급금액 글을 쓴다).
    """
    def clean(name: str | None) -> str | None:
        return _NAME_MARK.sub("", name) if name else name

    rows = [replace(l, rider=clean(l.rider), cover=clean(l.cover), levels=tuple(clean(v) for v in l.levels)) for l in lines]
    rows = [replace(l, top=False) if (l.rider or "").strip() else l for l in _join_repeated(rows)]
    out = []
    for line in _fold_below(_split_series(rows), heads):
        found = None if (line.cover or "").strip() else _BULLET_NAME.match(join_text(line.reason))
        out.append(replace(line, cover=found.group(1), levels=(found.group(1),)) if found else line)
    return out


def _reason_runs(rows: Sequence[Line]) -> list[list[Line]]:
    """지급사유 칸 하나를 함께 쓰는 이름 행들(기본 이름 행과 【갱신계약】 이름 행)의 묶음. 이름이 없는 행은 혼자 묶음 하나다."""
    runs: list[list[Line]] = []
    for line in rows:
        named = bool((line.rider or "").strip())
        if named and line.shared and runs and (runs[-1][0].rider or "").strip() and runs[-1][-1].page == line.page:
            runs[-1].append(line)
        else:
            runs.append([line])
    return runs


def _join_repeated(rows: Sequence[Line]) -> list[Line]:
    """이름을 다시 적은 쪽 첫 행들을 앞 쪽 마지막 행들에 잇는다. 같은 이름끼리 지급사유와 지급금액을 줄을 바꿔 잇는다."""
    runs: list[list[Line]] = []
    page = 0                    # 마지막으로 읽은 행의 쪽. 이은 행은 앞 쪽 번호를 그대로 둔다
    for run in _reason_runs(rows):
        first = run[0]
        before = {_title_key(l.rider or ""): k for k, l in enumerate(runs[-1])} if runs else {}
        keys = [_title_key(l.rider or "") for l in run]
        if (first.top and keys[0] and page != first.page and all(k in before for k in keys)
                and (runs[-1][0].label, runs[-1][0].segment) == (first.label, first.segment)):
            for key, line in zip(keys, run):
                prev = runs[-1][before[key]]
                reason = "\n".join(t for t in (prev.reason, line.reason) if t)
                amount = "\n".join(t for t in (prev.amount, line.amount) if t) if line.amount else prev.amount
                runs[-1][before[key]] = replace(prev, reason=reason, amount=amount, last=line.page)
        else:
            runs.append(list(run))
        page = first.page
    return [line for run in runs for line in run]


def _fold_below(rows: Sequence[Line], dropped: list[Line] | None = None) -> list[Line]:
    """지급사유가 "아래 N개의 세부보장별 지급사유에 따름"인 특약 행을 없애고 그다음 N개 행을 그 특약의 세부보장으로 옮긴다.

    특약 행과 세부보장 행은 기본 이름과 【갱신계약】 이름이 한 쌍이므로 차례가 같은 이름끼리 맞춘다. 세부보장이 오른쪽 이름 칸에
    적힌 표는 그 행들이 그대로 특약의 세부보장이다. 행 수나 이름 수가 맞지 않으면 옮기지 않고 그대로 둔다(지급사유 글로 알아볼 수 있다).
    세부보장 이름 앞의 번호 매김은 그 행의 순번과 같을 때만 뗀다("9.3대가나진단비"는 아홉째 행이면 "3대가나진단비").
    dropped를 주면 없앤 특약 행을 담는다. 지급금액 칸을 위 이름 행과 함께 쓰는 행은 위 행의 글을 물려받는다.
    """
    def bare(name: str | None, order: int) -> str:
        return re.sub(rf"^\s*{order}\.\s*", "", name or "")

    runs, out, i = _reason_runs(rows), [], 0
    while i < len(runs):
        heads = runs[i]
        found = _COVERS_BELOW.match(squash(heads[0].reason)) if (heads[0].rider or "").strip() else None
        count = int(found.group(1)) if found else 0
        below = runs[i + 1:i + 1 + count]
        alike = len(below) == count and all((r[0].label, r[0].segment) == (heads[0].label, heads[0].segment) for r in below)
        i += 1
        folded = i
        if found and alike and all((r[0].rider or "").strip() and len(r) == len(heads) for r in below):
            for k, head in enumerate(heads):
                for n, run in enumerate(below):
                    name = bare(run[k].rider, n + 1)
                    out.append(replace(run[k], rider=head.rider if n == 0 else None, cover=name, levels=(name,),
                                       amount=run[0].amount if run[k].amount is None else run[k].amount, top=False, shared=False))
            i += count
        elif found and alike and len(heads) == 1 and all(not (r[0].rider or "").strip() and (r[0].cover or "").strip() for r in below):
            for n, (line,) in enumerate(below):
                name = bare(line.cover, n + 1)
                out.append(replace(line, rider=heads[0].rider if n == 0 else line.rider, cover=name,
                                   levels=tuple(name if v == line.cover else v for v in line.levels), top=False))
            i += count
        else:
            out += heads
        if i > folded and dropped is not None:
            dropped += [replace(h, amount=heads[0].amount) if h.amount is None else h for h in heads]
    return out


def _split_series(rows: Sequence[Line]) -> list[Line]:
    """이름 칸의 왼쪽이 특약 이름이 아니라 묶음 이름인 행들. 오른쪽 이름이 모두 왼쪽 이름에 순번(Ⅰ, Ⅱ …)을 붙인 것이면 오른쪽이 특약 이름이다.

    오른쪽 칸 하나에 기본 이름과 【갱신계약】 이름을 줄만 바꿔 적은 행은 이름마다 행을 만든다. 왼쪽 이름의 괄호 표시("(간편가입)")와
    【갱신계약】은 비교하지 않는다.
    """
    out: list[Line] = []
    i = 0
    while i < len(rows):
        end = i + 1
        while end < len(rows) and not (rows[end].rider or "").strip() and (rows[end].cover or "").strip():
            end += 1
        run = rows[i:end]
        stem = re.split(r"[(【]", squash(rows[i].rider))[0]
        covers = [join_name(l.cover) for l in run]
        if stem and len(run) > 1 and all(squash(c).startswith(stem) and _SERIES.match(squash(c)[len(stem):]) for c in covers):
            for line, cover in zip(run, covers):
                for name in split_doubled(cover):
                    out.append(replace(line, rider=name, cover=None, levels=(), top=False, shared=False))
        else:
            out += run
        i = end
    return out


_COVER_COUNT = re.compile(r"^[ㅇ○]?\s*※?\s*이\s*특별약관은\s*다음\s*(\d+)\s*개의\s*세부보장으로\s*구성되어\s*있음")
_LIST_ITEM = re.compile(r"^-\s*\.?\s*(?=\S)")                       # 세부보장 목록의 줄("- 가나진단비", "-. 가나진단비")
_BY_SEX = re.compile(r"^\((?:남성|여성)의\s*경우\)")               # 목록의 한 줄에 성별로 나눠 적은 이름의 둘째 줄
_COVER_HEAD = re.compile(r"^<\s*세부보장\s*:?\s*(.+?)\s*>\s*$|^▶\s*(.+?)\s*$")      # 세부보장마다 내용을 여는 줄
_ONLY_GROUPS = re.compile(r"^(?:\((?:[^()]|\([^()]*\))*\))+$")      # 괄호 묶음만으로 된 이름 토막("(다라고지)(비갱신형/갱신형)")


_PLAIN_PAIR = re.compile(r"\s*특별약관\s*(?=\(\s*비갱신형\s*/\s*갱신형\s*\)\s*$)")       # Layout.bare_names


def _content_rows(lines: Iterable[Line], layout: Layout | None = None) -> list[Line]:
    """2열 표의 행을 정리한다(Layout.content_rows). 글자는 바꾸지 않는다.

    1. 쪽 첫 행이 앞 쪽 마지막 행의 잘린 뒷부분이면(_cut_row) 이름과 내용을 앞 행에 잇는다. 지급금액 칸이 없으므로
       _continues의 규칙(지급금액이 빈 행)을 쓸 수 없다.
    2. "다음 N개의 세부보장으로 구성" 목록이 있는 행은 세부보장마다 한 행으로 나눈다(_listed_covers). 목록 없이 지급사유와 금액을 두 번
       따로 적은 행(사망과 후유장해, 관혈수술과 비관혈수술)은 문단마다 한 행으로 나눈다(_paid_paragraphs).
    이은 다음에는 모든 행이 새 특약의 행이므로 top과 cut을 끈다.
    Layout.paid_sentence이면 1을 _join_pages로 한다.
    """
    sentence = layout is not None and layout.paid_sentence
    rows: list[Line] = _join_pages(lines, layout) if sentence else []
    page = 0
    for line in () if sentence else lines:
        if rows and line.top and page != line.page and rows[-1].label == line.label and _cut_row(rows[-1], line):
            prev = rows[-1]
            rows[-1] = replace(prev, rider="\n".join(t for t in (prev.rider, line.rider) if (t or "").strip()),
                               reason=f"{prev.reason or ''}\n{line.reason or ''}", last=line.page)
        else:
            rows.append(line)
        page = line.page
    if layout is not None and layout.bare_names:
        rows = [replace(line, rider=_PLAIN_PAIR.sub("", line.rider)) if line.rider else line for line in rows]
    out: list[Line] = []
    for line in rows:
        line = replace(line, top=False, cut=False)
        covers = _listed_covers(line.reason or "") or _paid_paragraphs(line.rider or "", line.reason or "")
        if covers:
            out += [replace(line, rider=line.rider if k == 0 else None, cover=name, reason=_marked(text, sentence))
                    for k, (name, text) in enumerate(covers)]
        else:
            out.append(replace(line, reason=_marked(line.reason or "", sentence)))
    return out


def _marked(text: str, sentence: bool = False) -> str:
    """"<보장개시일>", "[통합보장 가입금액 …]"처럼 꺾쇠나 대괄호로 시작하는 줄 앞에 빈 줄을 두어 새 문단으로 읽히게 한다(join_text).

    sentence(Layout.paid_sentence)이면 "∎ 가입 후 …", "⦁ 지급금액 : …" 줄 앞과 "[간편심사형Ⅱ]", "<가나진단비 특별약관>" 줄 뒤에도 빈 줄을 둔다.
    """
    if sentence:
        text = re.sub(r"\n(?=\s*[∎⦁])", "\n\n", text)
        text = re.sub(r"(?m)^(\s*(?:\[[^\[\]]*심사형[^\[\]]*\]|[<〈][^<>〈〉]*[>〉])\s*)\n", r"\1\n\n", text)
        return re.sub(r"\n(?=\s*(?:[<〈]|\[[^\[\]]*심사형))", "\n\n", text)
    return re.sub(r"\n(?=\s*[<\[])", "\n\n", text)


def _join_pages(lines: Iterable[Line], layout: Layout) -> list[Line]:
    """쪽 첫 행이 앞 쪽 특약에서 이어지면 앞 행에 잇는다(Layout.paid_sentence). 이름은 특약의 이름 행에, 내용은 마지막 행에 붙인다.

    이름 셀이 심사유형 행 둘에 걸쳐 병합된 특약이 쪽을 넘으면 다음 쪽에 이름을 다시 적거나 이름 셀을 비워 둔다. 그런 첫 행의 내용이 심사유형
    표시(Layout.form_rows)로 시작하면 잘린 행이 아니라 그 특약의 다음 세부보장이다.
    """
    rows: list[Line] = []
    named = page = 0
    for line in lines:
        if rows and line.top and page != line.page and rows[-1].label == line.label:
            head, prev = rows[named], rows[-1]
            again = bool((line.rider or "").strip()) and squash(line.rider) == squash(head.rider)
            if again or _cut_sentence(head.rider, prev.reason, line):
                if (line.rider or "").strip() and not again:
                    rows[named] = head = replace(head, rider=f"{head.rider or ''}\n{line.rider}")
                if layout.form_rows is not None and layout.form_rows.match((line.reason or "").strip()):
                    rows.append(replace(line, rider=None))
                else:
                    rows[-1] = replace(rows[-1], reason=f"{prev.reason or ''}\n{line.reason or ''}", last=line.page)
                page = line.page
                continue
        if (line.rider or "").strip():
            named = len(rows)
        rows.append(line)
        page = line.page
    return rows


def _cut_sentence(name: str | None, text: str | None, line: Line) -> bool:
    """쪽 첫 행이 앞 쪽 마지막 행의 잘린 뒷부분인가(Layout.paid_sentence). name과 text는 앞 행의 특약 이름과 내용이다.

    이름 셀이 비었거나, 이름이 괄호 묶음뿐이거나, 앞 이름에서 열린 괄호가 이 행에서 닫히면 잘린 행이다(_cut_row와 같다). 이름이 낱말
    사이에서 갈려 이름만으로 알 수 없는 행("가나라다인조혈관" / "치환수술비")은 앞 행의 내용에 지급을 정하는 말("지급", "보상")이 아직 없는
    것으로 알아본다.
    """
    rest = squash(line.rider)
    if not rest or _ONLY_GROUPS.match(rest) or _unopened(rest) or _unclosed(name) > 0:
        return True
    return not re.search(r"지급|보상", squash(text))


def _cut_row(prev: Line, line: Line) -> bool:
    """쪽 첫 행이 앞 쪽 마지막 행의 잘린 뒷부분인가. 아래 가운데 하나면 잘린 행이다.

    - 이름 칸이 비었다(이름은 앞 쪽에 다 적혔다).
    - 이름이 괄호 묶음뿐이거나("(다라고지)(비갱신형/갱신형)"), 앞 이름이 괄호가 열린 채 끝났거나, 여는 괄호 없이 닫는 괄호가 나온다.
    - 앞 행의 내용에 금액 줄("●")이 아직 없고, 이 행의 내용이 지급사유("▶")나 세부보장 목록으로 시작하지 않는다.
      이름이 낱말 사이에서 갈려 이름만으로는 알 수 없는 행이다("가나암및" / "다라암주요치료비…").
    """
    name, text = squash(line.rider), (line.reason or "").strip()
    if not name or _ONLY_GROUPS.match(name) or _unopened(name) or _unclosed(prev.rider) > 0:
        return True
    return "●" not in (prev.reason or "") and not text.startswith("▶") and not _COVER_COUNT.match(text)


def _listed_covers(text: str) -> list[tuple[str, str]]:
    """세부보장 목록이 있는 내용을 [(세부보장 이름, 내용)]으로 나눈다. 목록이 없으면 빈 목록.

    이름은 목록에 적힌 글자 그대로다(제목 줄의 글자가 달라도 목록을 따른다. 괄호 하나가 빠진 이름만 금액표의 같은 이름을 보고
    채운다. _listed_name). 목록 다음에 세부보장마다 제목 줄이 있으면(_cover_heads)
    제목 줄 다음부터 다음 제목 줄까지가 그 세부보장의 내용이다. 첫 제목 줄 앞의 글은 모두에 붙이고, 제목 줄을 찾지 못한 이름의 내용은
    비운다(원문에 그 세부보장의 설명이 없다). 제목 줄이 없어도 세부보장마다 "▶" 문단이 따로 있으면 제 문단만 둔다(_own_paragraphs).
    그 밖에는 지급사유와 금액표를 함께 쓰는 세부보장이므로 목록 뒤의 글 전체를 세부보장마다 똑같이 둔다. 목록에 이름이 둘 이상 없으면 나누지 않는다.
    """
    lines = text.split("\n")
    start = next((i for i, l in enumerate(lines) if l.strip()), 0)
    if not lines or not _COVER_COUNT.match(lines[start].strip()):
        return []
    names: list[str] = []
    end = start + 1
    for end in range(start + 1, len(lines) + 1):
        line = lines[end].strip() if end < len(lines) else "▶"
        if not line:
            continue
        item = _LIST_ITEM.match(line)
        if item:
            names.append(lines[end].strip("\n").lstrip()[item.end():])
        elif names and _BY_SEX.match(line):
            names.append(lines[end].lstrip())
        elif names and not re.match(r"^(?:[▶●※<①]|· )", line):
            names[-1] += lines[end].lstrip()
        else:
            break
    if len(names) < 2:
        return []
    names = [re.sub(r"\s+", " ", n).strip() for n in names]
    body = lines[end:]
    names = [_listed_name(n, body) for n in names]
    heads = _cover_heads(names, body)
    if not heads:
        own = _own_paragraphs(names, body)
        return [(n, "\n".join(own[k] if own else body)) for k, n in enumerate(names)]
    starts = sorted(at for at, _ in heads.values())
    common = [l for l in body[:starts[0]] if l.strip()]
    out = []
    for k, name in enumerate(names):
        text: list[str] = []
        if k in heads:
            at, after = heads[k]
            stop = next((s for s in starts if s > at), len(body))
            text = common + [re.sub(r"^\s*:\s*", "", l) if n == 0 else l for n, l in enumerate(body[after:stop])]
        out.append((name, "\n".join(text)))
    return out


def _cover_heads(names: Sequence[str], body: Sequence[str]) -> dict[int, tuple[int, int]]:
    """{목록의 이름 순번: (제목 줄 번호, 그다음 줄 번호)}. 제목 줄이 없거나 이름과 짝지을 수 없는 제목 줄이 있으면 빈 dict.

    제목 줄은 "<세부보장 : 가나진단비>"이거나, 이름과 글자가 같은 "▶ 가나진단비" 줄, 다음 줄이 ":"로 시작하는 "▶ …" 줄이다(세 줄까지 갈린 것도 잇는다).
    글자가 같은 것부터 짝짓고(적힌 차례가 목록과 다른 문서가 있다), 남은 제목 줄은 괄호 묶음 차이가 가장 작은 이름과 짝짓는다. 가장 가까운
    이름이 둘이면 짝짓지 않는다. 원문의 제목 줄에는 괄호 묶음 하나가 빠지거나 더 적힌 것, 다른 세부보장의 이름을 되풀이한 것이 있다.
    """
    keys = [squash(n) for n in names]
    found: list[tuple[str, int, int]] = []
    i = 0
    while i < len(body):
        size = 1
        for size in (1, 2, 3):
            head = _COVER_HEAD.match("".join(l.strip() for l in body[i:i + size]))
            if not head:
                continue
            key = squash(head.group(1) or head.group(2))
            following = body[i + size].strip() if i + size < len(body) else ""
            if head.group(1) or key in keys or following.startswith(":"):
                found.append((key, i, i + size))
                break
        else:
            size = 1
        i += size
    out: dict[int, tuple[int, int]] = {}
    left = []
    for key, at, after in found:
        k = next((k for k, n in enumerate(keys) if n == key and k not in out), None)
        if k is None:
            left.append((key, at, after))
        else:
            out[k] = (at, after)
    for key, at, after in left:
        rest = sorted((len(_name_groups(key) ^ _name_groups(keys[k])), k) for k in range(len(keys)) if k not in out)
        if not rest or (len(rest) > 1 and rest[0][0] == rest[1][0]):
            return {}
        out[rest[0][1]] = (at, after)
    return out


def _paid_paragraphs(name: str, text: str) -> list[tuple[str, str]]:
    """세부보장 목록 없이 "▶ 지급사유"와 "● 금액"을 둘 이상 따로 적은 내용을 [(특약 이름, 문단)]으로 나눈다. 아니면 빈 목록.

    이름은 모두 특약 이름이다. 새 이름을 짓지 않는다. 한 특약 안에 이름이 같은 세부보장이 여럿인 줄이 되므로, 판독자가 줄마다 대상("사망",
    "관혈수술")을 적고 급부명은 "특약명(대상)"이 된다(docs/backfill_reader_guide.md 4.11절).
    문단마다 "▶ 피보험자"로 시작하고 금액 줄("●")이 있을 때만 나눈다. 한도나 지급 규칙만 적은 "▶" 문단이 있으면 한 급부의 설명이다.
    """
    lines = text.split("\n")
    starts = [i for i, l in enumerate(lines) if l.lstrip().startswith("▶")]
    if len(starts) < 2 or any(l.strip() for l in lines[:starts[0]]):
        return []
    parts = ["\n".join(lines[a:b]) for a, b in zip(starts, [*starts[1:], len(lines)])]
    if not all(squash(p).startswith("▶피보험자") and "●" in p for p in parts):
        return []
    clean = _RENEWAL_PAIR.sub("", join_name(name)).rstrip()
    return [(clean, p) for p in parts]


def _own_paragraphs(names: Sequence[str], body: Sequence[str]) -> list[list[str]]:
    """제목 줄 없이 세부보장마다 "▶" 문단(지급사유와 금액표)이 따로 있는 글을 이름 순서대로 가른 것. 가를 수 없으면 빈 목록.

    문단 수와 이름 수가 같고, 이름마다 다른 이름에 없는 괄호 묶음이 하나뿐이고("가나비(다라병)"의 "다라병"), 문단마다 그 낱말이 꼭 하나씩
    서로 다르게 들어 있을 때만 가른다. 하나라도 어긋나면 어느 문단이 어느 세부보장의 것인지 글자로 정할 수 없다.
    첫 문단 앞의 글은 모두에 붙인다.
    """
    starts = [i for i, l in enumerate(body) if l.lstrip().startswith("▶")]
    if len(starts) != len(names):
        return []
    groups = [_name_groups(squash(n)) for n in names]
    words = [g - set().union(*(o for o in groups if o is not g)) for g in groups]
    if any(len(w) != 1 for w in words):
        return []
    keys = [next(iter(w)).strip("()") for w in words]
    common = [l for l in body[:starts[0]] if l.strip()]
    found: dict[int, list[str]] = {}
    for a, b in zip(starts, [*starts[1:], len(body)]):
        text = squash("\n".join(body[a:b]))
        mine = [k for k, key in enumerate(keys) if key in text]
        if len(mine) != 1 or mine[0] in found:
            return []
        found[mine[0]] = common + list(body[a:b])
    return [found[k] for k in range(len(names))]


def _listed_name(name: str, body: Sequence[str]) -> str:
    """목록에서 괄호 하나가 빠진 이름("가나비다라제외)(마바)")을, 금액표의 이름 칸에 괄호만 다른 이름이 있으면 그 괄호대로 채운 것.

    금액표에서 찾지 못하거나 짝이 맞는 이름이면 그대로 둔다(그런 이름은 행을 만들 때 보류된다. reader_rows.name_problem).
    """
    if not _unclosed(name) and not _unopened(name):
        return name
    bare = re.sub(r"[()]", "", squash(name))
    for line in body:
        label = squash(line.lstrip("· ").split(":", 1)[0]) if line.startswith("· ") else ""
        if not label or re.sub(r"[()]", "", label) != bare or _unclosed(label) or _unopened(label):
            continue
        letters, out = [c for c in name if c not in "()"], ""
        for ch in label:
            while ch not in "()" and letters and letters[0].isspace():
                out += letters.pop(0)               # 목록에 있던 낱말 사이의 빈칸은 그대로 둔다
            out += ch if ch in "()" else letters.pop(0)
        return out
    return name


def _name_groups(name: str) -> set[str]:
    """이름의 괄호 묶음들과 나머지 글자. "가나비(다라)(마바)" → {"가나비", "(다라)", "(마바)"}."""
    groups = re.findall(r"\((?:[^()]|\([^()]*\))*\)", name)
    return {re.sub(r"\((?:[^()]|\([^()]*\))*\)", "", name), *groups}


def _append_reason(parts: list[str], more: str, rest: bool = False) -> None:
    """이어지는 행의 지급사유를 붙인다. 칸 안의 작은 표가 쪽 끝에서 잘렸으면 두 토막을 한 줄로 합친다.

    rest(Layout.page_cuts)이면 이어지는 작은 표의 첫 줄에 이름 칸이 비어 값만 있을 때("· 다라의 75%") 앞 줄의 값에 잇고, 이름 칸이 있으면
    새 행이므로 합치지 않는다(작은 표가 머리행까지만 앞 쪽에 있거나 행 사이에서 쪽이 바뀌었다)."""
    before = _INNER.match(parts[-1].rstrip("\n").split("\n")[-1]) if parts else None
    lines = more.lstrip("\n").split("\n")
    after = _INNER.match(lines[0])
    if rest:
        if before and not after and lines[0].startswith("· "):
            parts[-1] = parts[-1].rstrip("\n") + " " + "\n".join([lines[0][2:]] + lines[1:])
        else:
            parts.append(more)
    elif before and after:
        kept = parts[-1].rstrip("\n").split("\n")[:-1]
        merged = f"· {before.group(1)}{after.group(1)}: {before.group(2)}{after.group(2)}"
        parts[-1] = "\n".join(kept + [merged] + lines[1:])
    else:
        parts.append(more)


class _Open:
    """묶는 중인 특별약관. 쪽을 넘어 갈린 토막을 모아 두었다가 닫을 때 잇는다."""

    def __init__(self, label: str, name: str | None = None, layout: Layout = SAMSUNGFIRE,
                 segment: str = "", heading: str = ""):
        self.label = label
        self.name: list[str] = [name] if name else []
        self.rows: list[dict[str, Any]] = []
        self.last_page = 0
        self.layout = layout
        self.segment = segment
        self.heading = heading
        self.levels: dict[int, str] = {}        # 단별로 마지막에 적힌 이름. 병합된 자리가 물려받는다(Layout.nested)

    @property
    def title(self) -> str:
        return split_only(join_name("\n".join(self.name)))[0]

    def add(self, name: str | None, reason: str | None, amount: list[str], page: int,
            around: tuple[Sequence[str], Sequence[str]] = ((), ())) -> None:
        self.rows.append({"name": [name] if name and name.strip() else [], "reason": [reason or ""],
                          "amount": amount, "page": page, "prefix": list(around[0]), "suffix": list(around[1])})

    def around(self, levels: Sequence[str | None]) -> tuple[list[str], list[str]]:
        """세부보장 이름 앞뒤에 이을 다른 단의 이름들. 병합된 자리(None)는 위 행에서 물려받고, 적힌 자리는 기억해 둔다.

        마지막으로 이름이 적힌 단이 세부보장 이름이고(Line.cover), 그보다 왼쪽 단들은 앞에, 오른쪽 단들(위 행에서
        물려받은 조건 칸)은 뒤에 붙는다. 적힌 이름이 없는 행(세부보장 칸까지 위 행과 병합된 행)은 물려받은 이름 전부가 앞에 붙는다.
        """
        resolved = []
        for k, value in enumerate(levels):
            if value is None:
                value = self.levels.get(k, "")
            else:
                self.levels = {j: v for j, v in self.levels.items() if j < k}
                self.levels[k] = value
            resolved.append(value)
        leaf = max((k for k, v in enumerate(levels) if v), default=len(levels))
        return [v for v in resolved[:leaf] if v.strip()], [v for v in resolved[leaf + 1:] if v.strip()]

    def take_note(self) -> str:
        """이름 칸에서 특약 이름 아래에 적은 "※" 풀이를 떼어 돌려준다(Layout.name_notes). 두 쪽에 갈린 풀이는 이어서 뗀다."""
        name, *note = _NAME_NOTE.split("\n".join(self.name), maxsplit=1)
        self.name = [name]
        return join_text(note[0]) if note else ""

    def _tidy(self, name: str) -> str:
        name = tidy_slash(name) if self.layout.slash_names else name
        if self.layout.numbered_names:
            numbered = _NUMBERED_TIGHT if self.layout.spaced_names else _NUMBERED
            name = re.sub(r"\s+", " ", numbered.sub("", name)).strip()
        return name

    def close(self) -> Rider:
        """다 모은 토막을 이어 추출 단위를 만든다. 원문에서 괄호가 빠진 이름은 여기서 짝을 맞춘다(mend_brackets).

        Layout.doubled_names이면 이름 칸에 적힌 두 이름을 특약명들로 가르고, 세부보장 이름 칸이 없는 행의 세부보장 이름은
        특약명들을 이은 제목이 아니라 갱신형 표시가 없는 특약 이름으로 둔다(plain_name. 원문에 적힌 차례와 관계없다).
        세부보장 이름 칸에 적힌 두 이름도 그 가운데 하나만 쓴다(first_doubled).
        """
        title, only = split_only(join_name("\n".join(self.name)))
        mend = _mend_filled if self.layout.open_names else mend_brackets
        title = mend(self._tidy(title))
        doubled = split_doubled(title) if self.layout.doubled_names else ()
        if len(doubled) > 1:
            title = ", ".join(doubled)      # 원문은 줄만 바꿔 이었다. 쉼표 하나와 빈칸으로 잇는다
        pair = split_renewal(title) if self.layout.renewal_pairs else ()
        first = plain_name(doubled) if len(doubled) > 1 else pair[0] if pair else title
        single = first_doubled if self.layout.doubled_names else (lambda n: n)
        covers = []
        for row in self.rows:
            name, cover_only = split_only(join_name("\n".join(row["name"])))
            name = single(mend(self._tidy(name)))
            if row["prefix"] or row["suffix"]:
                tidy = [single(mend_brackets(self._tidy(join_name(p)))) for p in row["prefix"]]
                tidy += [name] + [single(mend_brackets(self._tidy(join_name(p)))) for p in row["suffix"]]
                name = " ".join(p for p in tidy if p)
            covers.append(Cover(name or first, join_text("\n".join(row["reason"])),
                                join_text("\n".join(row["amount"])), row["page"], cover_only))
        title = title or covers[0].name
        # 구분 표시의 빈칸은 비교하지 않는다(현대해상 마음플러스상해 요약서는 "[기본 계약]"으로 적는다)
        main = squash(self.label) == squash(self.layout.main_label) if self.layout.main_label else None
        if main and self.layout.main_title:
            title = self.layout.main_title          # 이름 칸은 급부명이다. 세부보장 이름으로만 쓴다
        parts = split_slash(title) if self.layout.slash_names else pair or doubled
        return Rider(title, tuple(covers), covers[0].page, max(self.last_page, covers[-1].page), self.label, only,
                     self.segment, main, parts)


def _merged_run(rows: Sequence[dict[str, Any]], key: str) -> list[dict[str, Any]]:
    """끝에서부터 마지막 행과 같은 값(지급사유나 지급금액)이 이어지는 행들. 병합된 칸 하나를 함께 쓰는 행들이다."""
    run = [rows[-1]]
    for row in reversed(rows[:-1]):
        if row[key] != rows[-1][key]:
            break
        run.append(row)
    return run


def _join_cut(current: _Open, line: Line) -> None:
    """쪽 끝에서 잘린 행의 뒷부분을 잇는다(Layout.unnamed_rows).

    지급사유 칸과 지급금액 칸은 여러 행에 걸쳐 병합되어 있기도 하다. 잘린 글의 뒷부분은 그 칸을 함께 쓰는 행 모두에 잇는다.
    지급금액 글은 문단을 가르지 않고 앞 글에 바로 잇는다(금액 글 하나가 쪽 끝에서 잘린 것이다).
    세부보장 이름 단(지급사유 칸이 갈려 생긴 치료 이름 칸)에 새 이름이 적혀 있으면 그 병합 칸들을 함께 쓰는 새 세부보장이다.
    """
    rows = current.rows
    last = rows[-1]
    reason, amount, cover = (line.reason or "").strip(), (line.amount or "").strip(), (line.cover or "").strip()
    by_reason, by_amount = _merged_run(rows, "reason"), _merged_run(rows, "amount")
    if reason:
        for row in by_reason:
            _append_reason(row["reason"], line.reason)
    if amount:
        for row in by_amount:
            row["amount"] = row["amount"] + [line.amount] if "".join(row["amount"]).strip() else [line.amount]
    if cover and line.levels and not _unopened(cover):
        current.add(line.cover, None, list(last["amount"]), line.page, current.around(line.levels))
        rows[-1]["reason"] = list(last["reason"])
    elif cover:
        last["name"].append(line.cover)


_NAME_NOTE = re.compile(r"\n\s*(?=※)")
_HEAD_LINE = re.compile(r"\s*[-–]\s")                          # 세부보장 이름 다음의 첫 지급사유 줄("- 가나로 …")
_AMOUNT_LABEL = re.compile(r"(?![(※:])[^:(]{1,14}:")            # 지급금액 칸에서 조건을 여는 줄("1종 : 가입금액", "10년이상 : …")


def _reason_heads(rows: Sequence[dict[str, Any]]) -> None:
    """지급사유 첫 줄에 적은 세부보장 이름을 이름으로 옮긴다(Layout.reason_heads. rows를 고친다).

    특약의 행이 둘 이상이고, 모든 행에 이름이 없고 지급사유가 문장이 아닌 줄(이름) 다음 "- "로 시작하는 줄로 이어질 때만 옮긴다.
    """
    found = []
    for row in rows:
        lines = "\n".join(row["reason"]).lstrip("\n").split("\n")
        at = next((i for i, l in enumerate(lines) if _HEAD_LINE.match(l)), 0)
        head = join_name("\n".join(lines[:at]))
        if row["name"] or not head or len(head) > 80 or re.search(r"경우|보장개시일|진단확정|지급", head):
            return
        found.append((head, "\n".join(lines[at:])))
    if len(found) > 1:
        for row, (head, text) in zip(rows, found):
            row["name"], row["reason"] = [head], [text]


def group_riders(lines: Iterable[Line], layout: Layout = SAMSUNGFIRE, notes: list[dict[str, Any]] | None = None) -> list[Rider]:
    """역할별로 읽은 행을 특별약관 단위로 묶는다.

    - 보장명 왼쪽 칸에 글자가 있으면 새 특별약관이다. 다만 세부보장이 딸린 행에 앞의 특별약관과 같은 이름이
      다시 적혀 있으면(쪽이 바뀐 뒤 이름을 되풀이한 표) 앞의 특별약관이 이어지는 것으로 본다.
    - 왼쪽 칸이 비고(병합 또는 쪽 넘김) 오른쪽 칸에 이름이 있으면 앞 특별약관의 다음 세부보장이다.
    - 쪽 끝에서 잘린 행의 뒷부분(_continues)은 앞 행에 칸별로 이어 붙인다. 이름 토막은 이름에, 지급사유는 지급사유에.
    - 쪽 첫 행의 왼쪽 칸이 앞 특별약관 이름의 꼬리이면(_name_tail, 병합된 칸이 쪽을 넘으며 이름이 갈린 경우)
      꼬리는 특별약관 이름에 잇고, 행은 그 특별약관의 다음 세부보장으로 본다.
    - 지급금액 칸이 병합되어 비었으면(None) 위 행의 값을 물려받는다. 특별약관이 이어지는 쪽 첫 행의
      지급금액 칸이 비었으면 병합된 칸이 쪽을 넘어온 것이므로 마찬가지로 물려받는다.
    - 구분, 형 구간, 특약 머리가 바뀌면 묶던 특별약관을 닫는다. 특약 머리가 있는 표의 행은 모두 그 특약의 세부보장이다.
    - Layout.nested이면 보장명 칸의 다른 단 이름(_Open.around)을 세부보장 이름 앞뒤에 빈칸 하나를 두고 잇는다.
    notes를 주면 이름 칸에서 뗀 풀이(Layout.name_notes)를 주석 형식으로 담는다.
    """
    riders: list[Rider] = []
    current: _Open | None = None
    prev: Line | None = None
    last_amount: list[str] = []             # 바로 앞 행의 지급금액 칸

    def close() -> None:
        nonlocal current
        if current is not None and current.rows:
            note = current.take_note() if layout.name_notes else ""
            if layout.reason_heads:
                _reason_heads(current.rows)
            riders.append(current.close())
            if note and notes is not None:
                done = riders[-1]
                notes.append({"쪽": done.first_page, "형": done.segment, "특약머리": done.title, "글": note})
        current = None

    def start(name: str | None) -> _Open:
        return _Open(line.label, name, layout, line.segment, line.heading)

    for line in lines:
        if line.remark:
            if current is not None and current.label == line.label and current.heading == line.heading:
                for row in current.rows:
                    row["reason"].append("\n" + (line.reason or ""))      # 빈 줄을 두어 새 문단으로 붙인다
            continue
        rider, cover = (line.rider or "").strip(), (line.cover or "").strip()
        reason, amount = (line.reason or "").strip(), (line.amount or "").strip()
        if not (rider or cover or reason or amount):
            continue
        if current is not None and (current.label != line.label or current.segment != line.segment
                                    or current.heading != line.heading):
            close()

        rest = (layout.name_rests and layout.paired_names is not None and current is not None
                and _name_rest(join_name("\n".join(current.name)), line.rider, layout.paired_names))
        if layout.page_cuts and current is not None:
            rest = _cut_name(join_name("\n".join(current.name)), line.rider)
        if (layout.split_amounts and current is not None and line.shared and amount and not rider and not cover
                and prev is not None and prev.page == line.page):
            current.rows[-1]["amount"] += ["", line.amount]
            prev = line
            continue
        if current is not None and _continues(prev, line, layout.unnamed_rows, layout.page_rows, rest, layout.page_cuts):
            last = current.rows[-1]
            if rider and _title_key(rider) != name_key(current.title):
                current.name.append(line.rider)
            if layout.unnamed_rows:
                _join_cut(current, line)
            else:
                if cover:
                    last["name"].append(line.cover)
                if reason:
                    _append_reason(last["reason"], line.reason, layout.page_cuts)
                if amount and layout.page_cuts:
                    gap = [""] if _AMOUNT_LABEL.match(amount) else []
                    last["amount"] = [a for a in last["amount"] if a.strip()] + gap + [line.amount]
                elif amount and layout.name_rests:
                    last["amount"] = [a for a in last["amount"] if a.strip()] + [line.amount]
                elif amount and not "".join(last["amount"]).strip():
                    last["amount"] = [line.amount]
                elif amount:
                    last["amount"] += ["", line.amount]         # 두 쪽에 다 금액이 적힌 경우. 문단을 갈라 둘 다 남긴다
        else:
            same = current is not None and rider and _title_key(rider) == name_key(current.title)
            if same and layout.repeated_riders and cover and squash(cover) in {squash("".join(r["name"])) for r in current.rows}:
                same = False                        # 이미 읽은 세부보장이 또 나온다. 원문이 특약을 되풀이해 적었다
            if current is not None and _name_tail(prev, line, layout.name_tails):
                current.name.append(line.rider)     # 이름 꼬리는 앞 특별약관 이름에 잇고, 행은 그 특별약관의 다음 세부보장이다
            elif rider and not (same and cover):
                close()
                current = start(line.rider)
            elif current is None:
                # 특약 머리가 있는 표는 머리가 특별약관 이름이다. 그 밖에는 범위가 특별약관 가운데서 시작한 경우라
                # 첫 세부보장 이름을 제목으로 쓴다
                current = start(line.heading or None)
            inherited = line.amount is None or (not amount and line.top and bool(current.rows))
            # 병합된 지급사유 칸이 쪽을 넘었으면 표 하나 안에서 물려받은 글은 뒷부분뿐이다. 앞 행이 이어 붙인 글 전체를 물려받는다
            above = (list(current.rows[-1]["reason"]) if (layout.unnamed_rows or layout.shared_whole) and line.shared
                     and current.rows else None)
            current.add(line.cover, line.reason, list(last_amount) if inherited else [line.amount or ""], line.page,
                        current.around(line.levels) if line.levels else ((), ()))
            if above is not None:
                current.rows[-1]["reason"] = above
        last_amount = current.rows[-1]["amount"]
        current.last_page = max(current.last_page, line.page, line.last)
        prev = line
    close()
    return riders


def _title_key(cell: str) -> str:
    """특별약관 이름 칸의 글자를 묶는 중인 특별약관의 제목과 견줄 수 있게 줄인다. 제목처럼 "*7종에 한함"을 떼고 견준다."""
    return name_key(split_only(join_name(cell))[0])


def riders_from_tables(tables: Iterable[PageTable], layout: Layout = SAMSUNGFIRE) -> list[Rider]:
    """쪽 순서로 읽은 표들을 특별약관 조각으로 바꾼다. 급부 표가 아닌 표는 건너뛴다."""
    if layout.form_names:
        from . import hanwhafire        # 이 파일의 이름을 쓰는 모듈이라 여기서 불러온다

        return hanwhafire.riders(tables, layout)
    lines: Iterable[Line] = (line for table in tables for line in table_lines(table, layout))
    if layout.content_rows:
        lines = _content_rows(lines, layout)
    riders = group_riders(_name_rows(lines) if layout.name_rows else lines, layout)
    if layout.form_rows is not None:
        riders = [_scoped_forms(r, layout.form_rows) for r in riders]
    if layout.own_covers:
        riders = [replace(r, covers=tuple(part for c in r.covers for part in _own_covers(c))) for r in riders]
    if layout.sold_only:
        riders = [_split_sold(r) for r in riders]
    if layout.form_space:
        riders = [_spaced_form(r) for r in riders]
    return [part for r in riders for part in _split_paired(r, layout.paired_names)] if layout.paired_names else riders


def _renamed(rider: Rider, title: str, **changes: Any) -> Rider:
    """특약 이름을 바꾼 특약. 세부보장 이름 칸이 없어 특약 이름을 쓰던 세부보장의 이름도 바꾼다."""
    covers = tuple(replace(c, name=title) if c.name == rider.title else c for c in changes.pop("covers", rider.covers))
    return replace(rider, title=title, covers=covers, **changes)


def _scoped_forms(rider: Rider, forms: re.Pattern) -> Rider:
    """심사유형 표시로 시작하는 세부보장의 적용범위에 그 심사유형을 둔다(Layout.form_rows)."""
    found = [(c, forms.match(c.reason)) for c in rider.covers]
    return replace(rider, covers=tuple(replace(c, only=m.group(1)) if m else c for c, m in found))


# 롯데손해보험의 세부보장 나누기(Layout.own_covers). 나누는 특약은 요약서가 "세부보장"이라고 부르거나 금액표의 이름이 모두 "…보장"인 것이다. 가입금액
# 하나에 항목마다 비율만 다른 금액표(암과 유사암, 관혈과 비관혈)와 종마다 가입금액이 따로인 1~5종, 1~8종 수술비의 금액표는 나누지 않는다
_COVER_TITLE = re.compile(r"^[^·※∎⦁\s][^:]*보장$")          # 셀 안의 제목 줄. 금액표의 줄("· 이름: 값")과 풀이 줄은 아니다
_COVER_LABEL = re.compile(r"보장(?:\([^()]*\))?$")           # 금액표 첫 칸의 이름이 "…보장"이나 "…보장(다라포함)"으로 끝난다
_OWN_SUM = "보험가입금액"                                     # 이 말이 있는 금액표의 줄이 금액 줄이고, 없는 줄은 머리행이다


def _own_covers(cover: Cover) -> list[Cover]:
    """내용 셀 하나에 적힌 세부보장들을 하나씩 나눈다(Layout.own_covers). 나눌 것이 없으면 받은 그대로 하나다. 글자는 바꾸지 않는다.

    1. 제목 줄이 둘 이상이면 제목 줄마다 나눈다. 다음 제목 줄까지의 글이 그 세부보장의 내용이고, 이름이 제목과 같은 금액표의 줄은 그 이름의
       세부보장으로 옮긴다(표 하나를 함께 쓰는 특약). 첫 제목 줄 앞의 글("[간편심사형Ⅱ]")은 모두에 붙인다.
    2. 제목 줄이 없으면 금액표의 이름마다 나눈다. 지급사유와 풀이는 모두에 붙이고, 금액표는 제 이름의 줄과 그 표의 머리행만 둔다. 이름이 같은 줄
       여럿(횟수나 암 구분이 다른 줄)은 한 세부보장이다.
    """
    lines = cover.reason.split("\n")
    heads = [i for i, line in enumerate(lines) if _COVER_TITLE.match(line)]
    if len(heads) > 1:
        names = [lines[i] for i in heads]
        parts = [lines[i + 1:end] for i, end in zip(heads, [*heads[1:], len(lines)])]
        whole = [line for part in parts for line in part]
        moved = {squash(name): _table_rows(whole, name) for name in names}
        shared = {line for rows in moved.values() for line in rows}
        return [replace(cover, name=name, reason="\n".join([*lines[:heads[0]], *(x for x in part if x not in shared), *moved[squash(name)]]))
                for name, part in zip(names, parts)]
    rows = [m for m in map(_INNER.match, lines) if m and _OWN_SUM in m.group(2)]
    names = list(dict.fromkeys(m.group(1) for m in rows))
    if len(names) < 2 or not ("세부보장" in squash(cover.reason) or all(map(_COVER_LABEL.search, names))):
        return [cover]
    out = []
    for name in names:
        mine = _table_rows(lines, name)
        first = next(i for i, line in enumerate(lines) if _INNER.match(line))
        kept = [line for line in lines if not _INNER.match(line)]
        at = sum(1 for line in lines[:first] if not _INNER.match(line))
        out.append(replace(cover, name=name, reason="\n".join([*kept[:at], *mine, *kept[at:]])))
    return out


def _table_rows(lines: Sequence[str], name: str) -> list[str]:
    """금액표들에서 첫 칸이 name인 금액 줄과, 그 줄이 든 표의 머리행. 표는 이어진 "· 이름: 값" 줄이고 머리행 다음부터 금액 줄이다."""
    out: list[str] = []
    head: list[str] = []
    paid = True                 # 앞 줄이 금액 줄이거나 표 밖의 글이면 다음 머리행이 새 표를 연다
    for line in lines:
        m = _INNER.match(line)
        if not m:
            paid = True
        elif _OWN_SUM in m.group(2):
            paid = True
            if squash(m.group(1)) == squash(name):
                out += [*head, line]
                head = []
        else:
            head = [line] if paid else [*head, line]
            paid = False
    return out


def _split_sold(rider: Rider) -> Rider:
    """이름 끝의 "(1종, 3종만 판매)"를 떼어 적용범위에 둔다(Layout.sold_only)."""
    m = _SOLD.search(rider.title)
    if not m:
        return rider
    return _renamed(rider, rider.title[:m.start()], only=re.sub(r"\s+", " ", m.group(1)))


def _spaced_form(rider: Rider) -> Rider:
    """이름 첫머리의 "갱신형"과 이어지는 이름 사이를 한 칸 띄운다(Layout.form_space). "갱신형가나진단비" → "갱신형 가나진단비"."""
    title = re.sub(r"^갱신형(?=\S)", "갱신형 ", rider.title)
    return rider if title == rider.title else _renamed(rider, title)


def _split_paired(rider: Rider, paired: re.Pattern) -> list[Rider]:
    """이름 첫머리에 가입 형태 둘을 묶어 적은 특약("(갱신형/세만기형) 가나진단비")을 형태마다 하나씩 둘로 나눈다(Layout.paired_names).

    갱신형의 이름은 "갱신형 가나진단비", 다른 형태(비갱신형, 세만기형)의 이름은 "가나진단비"다. 같은 요약서의 가입나이 표와
    사업방법서가 두 특약을 이렇게 적는다. 세부보장의 적용범위에 원문의 형태 이름을 둔다. 차례는 원문의 차례다. 어느 종이 어느
    형태인지는 여기서 정하지 않는다(대상 설정의 읽을단계). 표시가 없는 이름은 그대로다.
    """
    m = paired.match(rider.title)
    if not m:
        return [rider]
    rest = rider.title[m.end():]
    out = []
    for form in m.groups():
        title = f"{form} {rest}" if form == "갱신형" else rest
        out.append(_renamed(rider, title, covers=tuple(replace(c, only=form) for c in rider.covers)))
    return out


def applies_to(only: str, variant_name: str) -> bool:
    """적용 범위 표시가 이 종에 해당하는가. 표시가 없으면 모든 종에 해당한다.

    "7종에 한함"은 "7종(납입면제형)"에 해당하고 "8종(일반형)"에는 해당하지 않는다.
    종 번호가 없는 표시는 가릴 수 없으므로 해당하는 것으로 둔다.
    """
    wanted = variant_numbers(only)
    return not wanted or bool(wanted & variant_numbers(variant_name))


def variant_numbers(text: str) -> set[int]:
    """글에 적힌 종 번호들. "7종" → {7}, "1, 2, 3종" → {1, 2, 3}, "1~3종" → {1, 2, 3}, "6종, 7종 및 8종" → {6, 7, 8}."""
    out: set[int] = set()
    for run in _VARIANT.findall(text):
        last = None
        for sign, digits in _VARIANT_STEP.findall(run):
            n = int(digits)
            # "1~3"은 사이의 번호까지. 앞뒤가 뒤집혔거나 터무니없이 넓으면 범위로 보지 않고 적힌 번호만 넣는다
            out |= set(range(last, n + 1)) if sign and last is not None and 0 < n - last <= 30 else {n}
            last = n
    return out


def for_variant(riders: Iterable[Rider], variant_name: str) -> list[Rider]:
    """한 요약서가 여러 종을 함께 다룰 때, 이 종에 해당하는 특별약관과 세부보장만 남긴다."""
    out = []
    for r in riders:
        if not applies_to(r.only, variant_name):
            continue
        covers = tuple(c for c in r.covers if applies_to(c.only, variant_name))
        if covers:
            out.append(r if len(covers) == len(r.covers) else replace(r, covers=covers))
    return out


def to_blocks(riders: Iterable[Rider], max_covers: int | None = None) -> list[Block]:
    """특별약관 조각을 추출 단계가 쓰는 Block으로 바꾼다.

    max_covers를 주면 세부보장이 그보다 많은 특별약관을 여러 Block으로 나눈다. 나뉜 Block은 제목이 같고,
    쪽 범위는 그 Block에 든 세부보장의 것이다.
    """
    blocks = []
    for r in riders:
        if not max_covers or len(r.covers) <= max_covers:
            blocks.append(r.to_block())
            continue
        for i in range(0, len(r.covers), max_covers):
            part = r.covers[i:i + max_covers]
            rest = r.covers[i + max_covers:]
            last = rest[0].page if rest else r.last_page        # 다음 세부보장이 시작하는 쪽까지 이어질 수 있다
            blocks.append(replace(r, covers=part, first_page=part[0].page, last_page=max(part[-1].page, last)).to_block())
    return blocks


# ---------------------------------------------------------------------------
# JSON 쓰기·읽기
# ---------------------------------------------------------------------------

def _piece(r: Rider) -> dict[str, Any]:
    out: dict[str, Any] = {"특별약관": r.title, "구분": r.label, "적용범위": r.only, "첫쪽": r.first_page, "끝쪽": r.last_page}
    # 회사에 따라 생기는 값은 있을 때만 적는다(삼성화재 조각 파일의 꼴은 그대로다)
    if r.segment:
        out["형"] = r.segment
    if r.main is not None:
        out["주계약"] = r.main
    if r.parts:
        out["특약명들"] = list(r.parts)
    out["세부보장"] = [{"보장명": c.name, "지급사유": c.reason, "지급금액": c.amount, "쪽": c.page, "적용범위": c.only}
                   for c in r.covers]
    return out


def riders_to_json(riders: Iterable[Rider], source: dict[str, Any] | None = None,
                   notes: Sequence[dict[str, Any]] = ()) -> dict[str, Any]:
    """조각 목록을 JSON으로 쓸 수 있는 dict로 바꾼다. source에는 문서 이름·쪽 범위처럼 출처를 적는다.

    notes는 표 안의 주석 행(table_notes)이다. 있을 때만 "주석"으로 적는다. 조각으로 읽을 때는 쓰지 않는다.
    """
    out: dict[str, Any] = {"형식": FORMAT, "출처": dict(source or {})}
    if notes:
        out["주석"] = list(notes)
    out["조각"] = [_piece(r) for r in riders]
    return out


def riders_from_json(data: dict[str, Any]) -> list[Rider]:
    if not isinstance(data, dict) or data.get("형식") != FORMAT:
        raise ValueError("급부 표 조각 파일이 아닙니다")
    return [Rider(
        title=r["특별약관"],
        covers=tuple(Cover(c["보장명"], c["지급사유"], c["지급금액"], int(c["쪽"]), c.get("적용범위", ""))
                     for c in r["세부보장"]),
        first_page=int(r["첫쪽"]), last_page=int(r["끝쪽"]), label=r.get("구분", ""), only=r.get("적용범위", ""),
        segment=r.get("형", ""), main=r.get("주계약"), parts=tuple(r.get("특약명들", ())),
    ) for r in data["조각"]]


def write_riders(path: Path | str, riders: Iterable[Rider], source: dict[str, Any] | None = None,
                 notes: Sequence[dict[str, Any]] = ()) -> None:
    """조각 목록을 JSON 파일로 쓴다."""
    Path(path).write_text(json.dumps(riders_to_json(riders, source, notes), ensure_ascii=False, indent=1), encoding="utf-8")


def read_riders(path: Path | str) -> list[Rider]:
    """write_riders로 쓴 파일을 읽는다."""
    return riders_from_json(json.loads(Path(path).read_text(encoding="utf-8")))


# ---------------------------------------------------------------------------
# 급부 표가 있는 쪽 범위 찾기
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class PageRange:
    first_page: int             # "□ 보험금 지급사유 및 지급금액"이 적힌 쪽
    last_page: int              # "□ 보험금 지급제한사항"이 적힌 쪽. 표가 그 쪽 위쪽까지 이어질 수 있어 포함한다


def benefit_ranges(pages: dict[int, str], layout: Layout = SAMSUNGFIRE) -> list[PageRange]:
    """쪽별 글자에서 급부 표가 있는 쪽 범위를 모두 찾는다. 종 구간마다 절이 따로 있는 요약서는 여러 개가 나온다.

    pages는 segment.pages_from_text나 page_texts가 돌려주는 {쪽 번호: 글자}다. 절 제목의 꼴은 layout이 정한다.
    """
    ranges: list[PageRange] = []
    start: int | None = None
    for n in sorted(pages):
        for line in pages[n].split("\n"):
            line = line.strip()
            if layout.section_start.match(line):
                if start is not None:
                    ranges.append(PageRange(start, n))
                start = n
            elif start is not None and layout.section_end.match(line):
                ranges.append(PageRange(start, n))
                start = None
    if start is not None:
        ranges.append(PageRange(start, max(pages)))
    return ranges


def benefit_pages(pages: dict[int, str], section: str | None = None, layout: Layout = SAMSUNGFIRE) -> PageRange:
    """급부 표의 쪽 범위 하나를 고른다.

    section은 종 구간의 제목 줄이다(예: "나. 8종(일반형)"). 주면 그 줄이 적힌 쪽부터 찾아 처음 시작하는 급부 절을
    고른다. 안 주면 급부 절이 하나일 때만 돌려주고, 여럿이면 어느 구간인지 정하라고 ValueError를 낸다.
    """
    ranges = benefit_ranges(pages, layout)
    if not ranges:
        raise ValueError(f"'{layout.section_title}' 절을 찾지 못했습니다")
    if section is None:
        if len(ranges) > 1:
            found = ", ".join(f"{r.first_page}~{r.last_page}쪽" for r in ranges)
            raise ValueError(f"급부 절이 {len(ranges)}곳입니다({found}). 구간 제목(section)을 정해 주세요")
        return ranges[0]
    wanted = squash(section)
    at = next((n for n in sorted(pages) if any(squash(l) == wanted for l in pages[n].split("\n"))), None)
    if at is None:
        raise ValueError(f"구간 제목 {section!r}을(를) 찾지 못했습니다")
    for r in ranges:
        if r.first_page >= at:
            return r
    raise ValueError(f"구간 제목 {section!r} 뒤에 급부 절이 없습니다")


# ---------------------------------------------------------------------------
# PDF에서 표 읽기 (pdfplumber를 쓰는 부분)
# ---------------------------------------------------------------------------

_THIN = 2.0          # 이보다 가는 사각형은 표의 선이다. 굵은 사각형은 칸 바탕색이나 글자 줄의 배경이다
_SNAP = 1.5          # 같은 선, 같은 자리로 볼 좌표 차이


def _open(source: Path | str | bytes):
    import pdfplumber

    return pdfplumber.open(io.BytesIO(source) if isinstance(source, (bytes, bytearray)) else str(source))


def page_texts(source: Path | str | bytes) -> dict[int, str]:
    """PDF의 쪽별 글자. 글자 파일이 없을 때 benefit_ranges에 넣는다."""
    with _open(source) as pdf:
        return {i: page.extract_text() or "" for i, page in enumerate(pdf.pages, 1)}


def page_subset(pdf: Path, numbers: Iterable[int]) -> dict[int, str]:
    """PDF에서 고른 쪽의 글자만(page_texts와 같은 추출). 사업방법서나 약관처럼 쪽이 많은 문서를 다 풀지 않으려고 쓴다."""
    import pdfplumber

    with pdfplumber.open(pdf) as f:
        return {n: f.pages[n - 1].extract_text() or "" for n in sorted(set(numbers)) if 0 < n <= len(f.pages)}


def _edge(x0: float, top: float, x1: float, bottom: float) -> dict[str, Any]:
    return {"x0": x0, "x1": x1, "top": top, "bottom": bottom, "width": x1 - x0, "height": bottom - top,
            "orientation": "h" if top == bottom else "v", "object_type": "rect_edge"}


def _border_edges(page: Any, dotted: bool = False, fills: bool = False) -> tuple[list[dict], list[dict]]:
    """표의 선만 골라 (가로선, 세로선)으로 돌려준다.

    이 문서들은 표의 선을 가는 채움 사각형으로 그린다. 굵은 채움 사각형(머리행 바탕색, 글자 줄의 흰 배경)까지
    선으로 치면 글자 줄마다 행이 갈린다. 가는 것만 선으로 보고, 테두리를 그은 사각형은 네 변을 선으로 본다.
    한 줄 위에서 칸마다 토막 난 선은 이어 붙인다.
    dotted(Layout.dotted)이면 점선의 점(가로세로 모두 짧은 선 토막)을 더 긴 쪽의 방향으로 본다. 세로 점선의 점은 높이만
    조금 있어 그대로 두면 가로선 토막으로 읽혀 버려진다.
    fills(Layout.cell_fills)이면 높이가 25pt 이하인 바탕색 사각형(머리행 칸의 바탕)의 왼쪽, 오른쪽 변도 세로선으로 본다.
    머리행 칸 사이에 선 없이 바탕색만 칸마다 칠한 표가 있다.
    """
    raw: list[tuple[str, float, float, float]] = []            # (방향, 선이 놓인 좌표, 시작, 끝)
    for r in page.rects:
        w, h = r["x1"] - r["x0"], r["bottom"] - r["top"]
        if min(w, h) <= _THIN:
            if w >= h:
                raw.append(("h", (r["top"] + r["bottom"]) / 2, r["x0"], r["x1"]))
            else:
                raw.append(("v", (r["x0"] + r["x1"]) / 2, r["top"], r["bottom"]))
        elif r.get("stroke") and r.get("linewidth"):
            raw += [("h", r["top"], r["x0"], r["x1"]), ("h", r["bottom"], r["x0"], r["x1"]),
                    ("v", r["x0"], r["top"], r["bottom"]), ("v", r["x1"], r["top"], r["bottom"])]
        elif fills and r.get("fill") and h <= 25 and w >= 10:
            raw += [("v", r["x0"], r["top"], r["bottom"]), ("v", r["x1"], r["top"], r["bottom"])]
    for l in page.lines:
        if dotted and abs(l["x0"] - l["x1"]) < abs(l["top"] - l["bottom"]) <= _SNAP:
            raw.append(("v", (l["x0"] + l["x1"]) / 2, l["top"], l["bottom"]))
        elif abs(l["top"] - l["bottom"]) <= _SNAP:
            raw.append(("h", (l["top"] + l["bottom"]) / 2, l["x0"], l["x1"]))
        elif abs(l["x0"] - l["x1"]) <= _SNAP:
            raw.append(("v", (l["x0"] + l["x1"]) / 2, l["top"], l["bottom"]))

    def joined(kind: str) -> list[tuple[float, float, float]]:
        groups: list[list[tuple[float, float, float]]] = []     # 놓인 좌표가 같은 토막끼리
        for at, a, b in sorted((at, a, b) for k, at, a, b in raw if k == kind):
            if groups and at - groups[-1][0][0] <= _SNAP:
                groups[-1].append((at, a, b))
            else:
                groups.append([(at, a, b)])
        out: list[list[float]] = []
        for group in groups:
            line: list[float] | None = None
            for _, a, b in sorted(group, key=lambda p: p[1]):
                if line is not None and a <= line[2] + _SNAP:
                    line[2] = max(line[2], b)
                else:
                    line = [group[0][0], a, b]
                    out.append(line)
        return [(at, a, b) for at, a, b in out if b - a >= 3]

    return ([_edge(a, at, b, at) for at, a, b in joined("h")],
            [_edge(at, a, at, b) for at, a, b in joined("v")])


def _frame_caps(v: list[dict]) -> list[dict]:
    """세로선들이 함께 시작하거나 끝나는 높이에 그 세로선들을 잇는 가로선(Layout.close_frame).

    쪽을 넘어 이어지는 병합 칸(특약 이름 칸, 지급금액 칸)은 쪽 끝에 아래 선이 그어져 있지 않다. 그대로 두면 칸이 닫히지
    않아 표를 찾을 때 그 칸의 글자를 잃는다. 같은 높이에서 끝나는 세로선들이 쪽의 세로선 전체 너비의 대부분을 덮을 때만
    (표 테두리가 끝나는 자리) 가로선을 더한다. 이미 선이 있는 자리에 더해도 표는 달라지지 않는다.
    """
    if len(v) < 2:
        return []
    width = max(e["x0"] for e in v) - min(e["x0"] for e in v)
    out = []
    for key in ("top", "bottom"):
        groups: list[list[tuple[float, float]]] = []
        for y, x in sorted((e[key], e["x0"]) for e in v):
            if groups and y - groups[-1][0][0] <= _SNAP:
                groups[-1].append((y, x))
            else:
                groups.append([(y, x)])
        for group in groups:
            xs = [x for _, x in group]
            if len(group) >= 2 and max(xs) - min(xs) >= 0.9 * width:
                out.append(_edge(min(xs), group[0][0], max(xs), group[0][0]))
    return out


def _side_edges(h: list[dict], v: list[dict], ends: bool = False) -> list[dict]:
    """표 양옆에 테두리가 없는 표의 왼쪽, 오른쪽 세로선(Layout.open_sides).

    행을 가르는 가로선은 표 양 끝까지 그어져 있다. 끝 자리가 같은 가로선 둘 사이를 두 선이 걸친 너비 안의 세로선(칸 경계)이
    다 덮고 있으면 두 선은 한 표의 행이므로, 끝 자리에 두 선을 잇는 세로선을 더한다(지급금액 칸만 가르는 점선처럼 한쪽 선이
    짧아도 긴 선의 너비 안에서 찾는다). 표와 표 사이(앞 표의 아래 선과 다음 표의 위 선 사이)는 칸 경계가 덮지 않아
    잇지 않는다. 이미 선이 있는 자리에 더해도 표는 달라지지 않는다.
    ends(Layout.open_inner)이면 두 선의 끝 자리에 놓인 세로선도 덮은 것으로 본다. 가운데 칸이 여러 행에 걸쳐 병합된 행의 가로선은
    그 칸 양옆에서 끊겨, 왼쪽 토막의 너비 안에는 세로선이 없고 끝 자리에만 있다.
    """
    out = []
    room = -_SNAP if ends else _SNAP
    for key in ("x0", "x1"):
        groups: list[list[dict]] = []
        for e in sorted(h, key=lambda e: (e[key], e["top"])):
            if groups and abs(e[key] - groups[-1][-1][key]) <= 2 * _SNAP:
                groups[-1].append(e)
            else:
                groups.append([e])
        for group in groups:
            group.sort(key=lambda e: e["top"])
            for a, b in zip(group, group[1:]):
                if b["top"] - a["top"] <= _SNAP:
                    continue
                left, right = min(a["x0"], b["x0"]) + room, max(a["x1"], b["x1"]) - room
                if any(left < e["x0"] < right and e["top"] <= a["top"] + _SNAP and e["bottom"] >= b["top"] - _SNAP
                       for e in v):
                    # 끝 자리가 조금씩 어긋난 두 선(머리행 선이 1~2pt 짧다)은 두 자리에 다 세운다. 표를 찾을 때 한 자리로 모인다
                    out += [_edge(x, a["top"], x, b["top"]) for x in sorted({a[key], b[key]})]
    return out


def _find(page: Any, h: list[dict], v: list[dict]) -> list[Any]:
    if len(h) < 2 or len(v) < 2:
        return []
    return page.find_tables({"vertical_strategy": "explicit", "horizontal_strategy": "explicit",
                             "explicit_vertical_lines": v, "explicit_horizontal_lines": h,
                             "snap_tolerance": _SNAP, "join_tolerance": _SNAP, "intersection_tolerance": 2})


def _within(chars: list[dict], bbox: Sequence[float]) -> list[dict]:
    """이 상자에 든 글자. 글자의 자리("at")가 상자 안에 있는가로 가린다."""
    return [c for c in chars if bbox[0] <= c["at"][0] < bbox[2] and bbox[1] <= c["at"][1] < bbox[3]]


def _numbered(chars: list[dict], frame: Sequence[float] | None = None) -> list[dict]:
    """글자마다 PDF에 적힌 차례("n")와 칸을 가릴 때 쓸 자리("at")를 붙인다.

    자리는 글자의 가운데다. 다만 줄 끝에 매달린 빈칸과 쉼표·마침표는 바로 앞 글자의 자리를 물려받는다.
    꽉 찬 줄의 끝 빈칸과 문장부호는 칸 경계 밖에 놓이기도 해서, 제 자리로 칸을 고르면 옆 칸으로 가거나 빠진다.
    빈칸이 빠지면 낱말 사이에서 바뀐 줄까지 붙여 쓰게 된다.

    frame(표의 테두리 상자)을 주면 표 왼쪽이나 오른쪽 테두리에 걸쳐 찍힌 글자의 자리를 테두리 안쪽으로 옮긴다.
    가운데 맞춘 이름이 칸보다 넓으면 줄 첫 글자나 끝 글자가 표 바깥 테두리를 넘어 찍힌다(넘은 부분은 잘려 보이지 않는다).
    글자의 가운데가 테두리 밖이라도 글자가 테두리에 걸쳐 있으면 맨 바깥 칸의 글자다. 테두리에 닿지 않은 표 밖 글자는 그대로 둔다.
    """
    out = []
    prev: dict | None = None
    for n, c in enumerate(chars):
        at = ((c["x0"] + c["x1"]) / 2, (c["top"] + c["bottom"]) / 2)
        if frame is not None and frame[1] <= at[1] < frame[3]:
            if at[0] < frame[0] < c["x1"]:
                at = (frame[0], at[1])
            elif c["x0"] < frame[2] <= at[0]:
                at = (frame[2] - _SNAP, at[1])
        hanging = c["text"].isspace() or c["text"] in ",."
        if hanging and prev is not None and abs(c["top"] - prev["top"]) <= 3 and c["x0"] >= prev["x0"]:
            at = prev["at"]
        c = {**c, "n": n, "at": at}
        if not c["text"].isspace():
            prev = c
        out.append(c)
    return out


def _line_order(chars: list[dict]) -> list[dict]:
    """같은 높이에 이어서 찍힌 글자들을 왼쪽부터의 차례로 다시 늘어놓은 목록(Layout.line_order).

    한 줄의 한글을 먼저 찍고("가나일이상") 숫자와 괄호를 왼쪽으로 되돌아가 빈 자리에 찍는("(", "1", ")") PDF가 있다. 글자의 차례로
    줄을 가르는 _text_lines와 앞 글자를 따라가는 _numbered가 제대로 읽도록 차례를 바로잡는다.
    되돌아가 찍은 글자가 앞서 찍은 글자와 같은 자리면(칸 높이에 가려진 글이 겹쳐 찍힌 것) 다른 줄이므로 섞지 않고 새로 시작한다.
    글자 상자는 옆 글자와 맞물려 찍히므로 왼쪽 끝이 좁은 글자 너비의 절반보다 가까울 때 같은 자리로 본다. 빈칸 글자는 따지지 않는다.
    줄의 글자 바로 뒤에 이어 찍은 작은 글자(위첨자 각주 "주1)")는 높이를 그 줄에 맞춘 사본으로 바꿔 줄 안의 제자리에서 읽히게 한다.
    """
    out: list[dict] = []
    group: list[dict] = []

    def same_place(c: dict) -> bool:
        return not c["text"].isspace() and any(
            not o["text"].isspace() and abs(c["x0"] - o["x0"]) < 0.5 * min(c["x1"] - c["x0"], o["x1"] - o["x0"]) for o in group)

    def raised(c: dict) -> bool:
        tall, small = group[0]["bottom"] - group[0]["top"], c["bottom"] - c["top"]
        return (small < 0.8 * tall and c["top"] < group[0]["bottom"] and c["bottom"] > group[0]["top"]
                and any(abs(c["x0"] - o["x1"]) <= 3 for o in group))

    for c in chars:
        if group and raised(c):
            c = {**c, "top": group[0]["top"], "bottom": group[0]["bottom"]}
        if group and (abs(c["top"] - group[0]["top"]) > _SNAP or same_place(c)):
            out += sorted(group, key=lambda g: g["x0"])
            group = []
        group.append(c)
    return out + sorted(group, key=lambda g: g["x0"])


@dataclass(frozen=True)
class _TextLine:
    top: float
    text: str               # 낱말 사이에서 끝난 줄은 끝에 빈칸이 남아 있다
    right: float            # 글자가 끝나는 오른쪽 좌표
    first: int              # 첫 글자와 끝 글자의 차례
    last: int
    shared: bool            # 같은 높이에 다른 줄이 겹쳐 찍혀 있는가
    left: float = 0.0       # 글자가 시작하는 왼쪽 좌표


def _text_lines(chars: list[dict], gaps: bool = True) -> list[_TextLine]:
    """글자들을 줄로 묶는다.

    같은 높이의 글자를 한 줄로 보되, 적힌 차례대로 따라가다 왼쪽으로 되돌아가면 다른 줄로 가른다.
    칸 높이에 가려 보이지 않는 글자가 아랫줄과 같은 자리에 찍혀 있는 곳이 있어서다. 가르지 않으면 두 줄의 글자가 섞인다.
    gaps이면 글자 사이가 2.5pt보다 벌어진 자리에 빈칸을 넣는다. 아니면 PDF에 적힌 빈칸 글자만 빈칸이다(Layout.spaced_names).
    """
    levels: list[list[dict]] = []
    for c in sorted(chars, key=lambda c: ((c["top"] + c["bottom"]) / 2, c["x0"])):
        mid = (c["top"] + c["bottom"]) / 2
        if levels and abs(mid - (levels[-1][0]["top"] + levels[-1][0]["bottom"]) / 2) <= 3:
            levels[-1].append(c)
        else:
            levels.append([c])
    out = []
    for level in levels:
        runs: list[list[dict]] = []
        for c in sorted(level, key=lambda c: c["n"]):
            if runs and c["x0"] >= runs[-1][-1]["x0"] - 1:
                runs[-1].append(c)
            else:
                runs.append([c])
        for run in runs:
            ordered = sorted(run, key=lambda c: c["x0"])
            text = ""
            for before, c in zip([None] + ordered[:-1], ordered):
                if gaps and before is not None and c["x0"] - before["x1"] > 2.5 and not text.endswith(" "):
                    text += " "
                text += c["text"]
            body = re.sub(r"\s+", " ", text).strip()
            if body:
                out.append(_TextLine(level[0]["top"], body + (" " if text[-1:].isspace() else ""),
                                     max(c["x1"] for c in run if not c["text"].isspace()),
                                     run[0]["n"], run[-1]["n"], len(runs) > 1,
                                     min(c["x0"] for c in run if not c["text"].isspace())))
    return sorted(out, key=lambda l: (l.top, l.first))


def _spaced_lines(lines: Sequence[_TextLine], cell: Sequence[float], amount: bool, room: float = 12) -> list[_TextLine]:
    """칸 너비를 채우지 않고 끝난 줄 뒤에 빈칸을 남긴다(Layout.short_lines). 글자가 하나 더 들어갈 자리(12pt)가 남았는데 줄이 바뀌었으면 낱말
    가운데가 아니라 글쓴이가 줄을 바꾼 자리다. 다음 줄이 "("로 시작하면 붙여 쓴다(원문의 다른 줄에서도 괄호는 앞말에 붙는다).

    칸의 마지막 줄 뒤의 빈칸은 행이 쪽을 넘을 때만 쓰인다(쪽을 넘지 않으면 이름과 글을 만들 때 떨어진다).
    amount(지급금액 칸)는 글을 오른쪽에 맞춘 칸이 있어 양쪽 여백을 함께 보고, 조건을 여는 줄("2종 : …", ": …"이 이어지는 줄) 앞에 빈 줄을 두어
    문단을 가른다. 앞 줄이 칸을 꽉 채운 줄("치료횟" / "수 3회이상 : …")이면 낱말 가운데이므로 가르지 않는다.
    room(Layout.short_room)은 글자가 하나 더 들어갈 자리의 너비다.
    """
    out: list[_TextLine] = []
    for i, line in enumerate(lines):
        text = line.text
        if not text.endswith(" "):
            left = max(line.left - cell[0], 0) if amount else 0
            if cell[2] - line.right + left >= room and not (i + 1 < len(lines) and lines[i + 1].text.startswith("(")):
                text += " "
        if amount and out:
            before = out[-1].text
            opens = _AMOUNT_LABEL.match(text) or (i + 1 < len(lines) and lines[i + 1].text.lstrip().startswith(":"))
            if opens and (before.endswith(" ") or re.search(r"(?:원|%|금액)$", before)):
                text = "\n" + text
        out.append(replace(line, text=text))
    return out


def _cell_text(chars: list[dict], inner: list[Any], gaps: bool = True, paired: bool = False,
               frame: tuple[Sequence[float], bool, float] | None = None) -> str:
    """칸 하나의 글자. 칸 안에 작은 표가 있으면 그 자리에 "· 왼쪽 칸: 오른쪽 칸" 줄로 풀어 넣는다.

    작은 표의 마지막 칸에서 넘쳐 가려진 글자(바깥 글과 겹쳐 찍힌 줄)는 그 칸의 글 끝에 붙인다.
    gaps가 거짓이면 작은 표 밖의 글은 PDF에 적힌 빈칸 글자만 빈칸으로 읽는다(_text_lines).
    paired(Layout.amount_tables)이면 행이 둘이고 두 행의 칸 수가 같은 작은 표는 같은 열의 위 칸과 아래 칸을 "· 위 칸: 아래 칸"으로 적는다.
    frame(Layout.short_lines. 칸 상자, 지급금액 칸인가, 남은 너비의 기준)을 주면 칸을 채우지 않은 줄 뒤에 빈칸을 남긴다(_spaced_lines).
    """
    loose = _text_lines([c for c in chars if not any(_within([c], t.bbox) for t in inner)], gaps)
    if frame is not None:
        loose = _spaced_lines(loose, *frame)
    pieces: list[tuple[float, int, str]] = []
    for t in inner:
        rows = []
        for row in t.rows:
            cells = [_within(chars, cell) for cell in row.cells if cell is not None]
            rows.append([(max((c["n"] for c in cell), default=-1), [l.text for l in _text_lines(cell)]) for cell in cells])
        if rows and rows[-1]:
            end, texts = rows[-1][-1]
            spill = next((l for l in loose if l.shared and 0 < l.first - end <= 3), None)
            if spill is not None:
                texts.append(spill.text)
                loose.remove(spill)
        lines = []
        table = [[join_text("\n".join(texts)).replace("\n", " ") for _, texts in row] for row in rows]
        if paired and len(table) == 2 and len(table[0]) == len(table[1]) > 1 and all(c for row in table for c in row):
            table = [list(pair) for pair in zip(*table)]
        for cells in table:
            cells = [c for c in cells if c]
            if len(cells) > 1:
                lines.append(f"· {cells[0].replace(' ', '')}: {' '.join(cells[1:])}")
            elif cells:
                lines.append(f"· {cells[0]}")
        if lines:
            first = min((c["n"] for c in _within(chars, t.bbox)), default=0)
            pieces.append((t.bbox[1], first, "\n" + "\n".join(lines) + "\n"))      # 앞뒤 빈 줄로 문단을 끊는다
    pieces += [(l.top, l.first, l.text) for l in loose]
    return "\n".join(text for _, _, text in sorted(pieces))


def _header(table: Any, chars: list[dict], layout: Layout = SAMSUNGFIRE) -> tuple[float, float] | None:
    """급부 표이면 (지급사유 칸의 왼쪽 좌표, 지급금액 칸의 왼쪽 좌표), 아니면 None.

    머리행에 보장명 칸의 말(Layout.name_heads 가운데 하나), 지급사유, 지급금액이 모두 있어야 한다.
    """
    words = _head_words(layout)
    found: dict[str, float] = {}
    for row in table.rows[:4]:
        for cell in row.cells:
            if cell is None:
                continue
            word = squash("".join(c["text"] for c in _within(chars, cell)))
            if word in words:
                found.setdefault("지급금액" if word in layout.amount_heads else word, cell[0])
    if (any(w in found for w in layout.name_heads) and all(w in found for w in _HEAD_WORDS[1:])
            and found["지급사유"] < found["지급금액"]):
        return found["지급사유"], found["지급금액"]
    return None


@dataclass
class _Marks:
    """표 위에 적힌 표시들. 쪽을 넘어 다음 표로 이어진다."""
    label: str = ""             # 구분("기본계약", "선택계약")
    segment: str = ""           # 지금 표들의 형
    product: str = ""           # 마지막으로 본 형 구간 머리의 형
    segments: list[str] = field(default_factory=list)       # 이 문서에서 본 형들
    heading: str = ""           # 특약 머리. 비어 있으면 보통 표다
    # 마지막으로 읽은 급부 표의 (지급사유 칸 왼쪽, 지급금액 칸 왼쪽, 표 왼쪽, 표 오른쪽). 머리행 없이 이어진 표를 알아볼 때 쓴다
    frame: tuple[float, float, float, float] | None = None
    group: str = ""             # 마지막으로 읽은 묶음 칸의 글(Layout.group_column). 쪽 첫 행의 빈 묶음 칸이 물려받는다


def _marks(page: Any, top: float, floor: float, span: tuple[float, float] | None = None) -> list[str]:
    """표 바로 위(앞 표의 아래부터)에 적힌 줄들. span(왼쪽, 오른쪽)을 주면 그 단 안의 글자만 읽는다(Layout.two_up)."""
    if top - floor < 3:
        return []
    left, right = span or (page.bbox[0], page.bbox[2])
    text = page.crop((left, max(floor, page.bbox[1]), right, top)).extract_text() or ""
    return text.split("\n")


def _group_rows(table: Any, rows: list[list[str | None]], marks: _Marks,
                layout: Layout) -> tuple[list[list[str | None]], tuple[str, ...]]:
    """맨 왼쪽의 묶음 칸(Layout.group_column)을 떼고 행마다 구분을 정한다. 묶음 칸이 없는 표는 칸을 그대로 두고, 구분은
    표 위 구분 줄의 구분(없으면 Layout.group_other)이다.

    묶음 칸은 너비가 25pt보다 좁고, 글이 있으면 줄마다 한 글자다(세로쓰기). 묶음 이름이 Layout.group_labels 가운데 하나
    (한쪽이 다른 쪽의 앞부분이면 같다고 본다. 병합된 칸이 쪽을 넘으면 이름이 잘려 찍힌다)면 그것이 구분이고, 다른 이름이면
    Layout.group_other, 이름이 없으면 표 위 구분 줄의 구분이다. Layout.group_words이면 줄마다 여러 글자여도 되고 이은 글이 구분이다.
    위 행과 병합된 칸(None)과 쪽 첫 행의 빈 칸은 앞의 이름을 물려받는다.
    """
    found = _columns(rows, layout)
    count = found[0] if found else 0
    body = [(cells, i) for i, cells in enumerate(table.rows[count:], count)
            if cells.cells and cells.cells[0] is not None]
    plain = (rows, (marks.label or layout.group_other,) * len(rows))
    if not body or len(rows[0]) < 4:
        return plain
    for cells, i in body:
        x0, _, x1, _ = cells.cells[0]
        lines = [l.strip() for l in (rows[i][0] or "").split("\n") if l.strip()]
        if x1 - x0 >= 25 or (any(len(l) > 1 for l in lines) and not layout.group_words):
            return plain
    labels: list[str] = [marks.label] * count
    for row in rows[count:]:
        text = squash(row[0])
        if text:
            marks.group = text
        group = marks.group
        if layout.group_words:
            labels.append(group or marks.label)
            continue
        known = next((l for l in layout.group_labels if len(group) >= 2
                      and (squash(l).startswith(group) or group.startswith(squash(l)))), None)
        labels.append(known or (layout.group_other if group else marks.label))
    return [row[1:] for row in rows], tuple(labels)


def _rider_heading(text: str, marks: _Marks, layout: Layout) -> None:
    """특약 머리. 형 구간이 있는 문서에서는 머리의 "(…형)"으로 형을 고르고, 형이 적히지 않았으면 Layout.common이다."""
    marks.heading = text
    if marks.segments:
        key = squash(text)
        marks.segment = next((s for s in marks.segments if f"({squash(s)})" in key), layout.common)
    else:
        marks.segment = marks.product


def _read_marks(lines: Iterable[str], marks: _Marks, layout: Layout) -> None:
    """표 위 줄들을 차례로 읽어 구분, 형, 특약 머리를 바꾼다.

    - 구분 줄(삼성화재 "◆ 기본계약", 메리츠화재 "m 기본계약")은 구분을 바꾸고 특약 머리를 끝낸다.
      구분 줄에 Layout.rider_word("특별약관")가 있으면 구분이 아니라 특약 머리다("m 무배당 … 특별약관2610").
    - "< … >" 줄은 Layout.rider_word가 있으면 특약 머리, 없으면 형 구간 머리다. 형은 끝 괄호 안 글자다
      ("< 무배당 가나보험(다라형) >" → "다라형"). 두 줄로 갈려 적혔으면 ">"가 나올 때까지 잇는다.
    - Layout.segment_line에 맞는 줄(KB라이프생명 "가. 간편심사형(3.5.5), 간편심사형(3.3.5)")은 형 구간을 열고
      구분과 특약 머리를 비운다. 형은 group(1)이다("간편심사형").
    """
    buffer = ""
    for raw in lines:
        line = raw.strip()
        found = layout.segment_line.match(line) if layout.segment_line is not None else None
        if found:
            # 형 구간 줄("가. 간편심사형(3.5.5), 간편심사형(3.3.5)"). 구분과 특약 머리는 새 구간에서 다시 적힌다
            marks.product = marks.segment = found.group(1)
            if marks.product not in marks.segments:
                marks.segments.append(marks.product)
            marks.label = marks.heading = ""
            continue
        if layout.heading is not None and (buffer or line[:1] in "<＜"):
            buffer = f"{buffer} {line}".strip()
            if not buffer.endswith((">", "＞")) and len(buffer) < 300:
                continue
            line, buffer = buffer, ""
            m = layout.heading.match(line)
            if m:
                text = re.sub(r"\s+", " ", m.group(1))
                if layout.rider_word and layout.rider_word in text:
                    _rider_heading(text, marks, layout)
                else:
                    found = re.search(r"\(([^()]*)\)\s*$", text)
                    marks.product = marks.segment = found.group(1) if found else text
                    if marks.product not in marks.segments:
                        marks.segments.append(marks.product)
                    marks.heading = ""
                continue
        m = layout.label.match(line)
        if m:
            text = re.sub(r"\s+", " ", m.group(1))
            if layout.rider_word and layout.rider_word in text:
                _rider_heading(text, marks, layout)
            else:
                marks.label, marks.heading, marks.segment = text, "", marks.product


def _column_numbers(table: Any, columns: tuple[float, float]) -> tuple[int, int] | None:
    """칸 자리(지급사유 칸 왼쪽, 지급금액 칸 왼쪽)로 찾은 (지급사유 칸 번호, 지급금액 칸 번호)."""
    def number(x: float) -> int | None:
        return min((j for row in table.rows for j, cell in enumerate(row.cells)
                    if cell is not None and abs(cell[0] - x) <= 2 * _SNAP), default=None)
    reason, amount = number(columns[0]), number(columns[1])
    return (reason, amount) if reason is not None and amount is not None and 0 < reason < amount else None


def _continued(table: Any, marks: _Marks, layout: Layout) -> tuple[float, float] | None:
    """머리행 없이 앞 쪽 급부 표가 이어지는 표이면 (지급사유 칸 왼쪽, 지급금액 칸 왼쪽). Layout.headless인 회사만.

    표의 양 끝과 지급사유, 지급금액 칸의 자리가 마지막으로 읽은 급부 표와 같으면 이어지는 표로 본다.
    양 끝은 같은데 열 위치가 다르면, 열이 꼭 셋(보장명, 지급사유, 지급금액)뿐인 표이고 두 열 경계가 앞 표의 위치에서
    _DRIFT 안에 있을 때만 이어지는 표로 보고 이 표의 열 위치를 쓴다(_three_columns). 지급사유 셀 안에 큰 금액표가 든 특약
    하나가 쪽 전체를 차지하면 그 쪽만 세로선 위치가 달라진다(메리츠화재 상해안심보험의 통합치료비).
    """
    if not layout.headless or marks.frame is None:
        return None
    reason_left, amount_left, left, right = marks.frame
    if abs(table.bbox[0] - left) > 3 or abs(table.bbox[2] - right) > 3:
        return None
    if _column_numbers(table, (reason_left, amount_left)):
        return reason_left, amount_left
    return _three_columns(table, reason_left, amount_left)


_DRIFT = 20.0       # 머리행 없이 이어지는 열 셋뿐인 표에서 열 경계가 앞 표의 위치와 어긋나도 되는 폭(pt)


def _three_columns(table: Any, reason_left: float, amount_left: float) -> tuple[float, float] | None:
    """모든 행이 셀 셋으로만 된 표에서 둘째, 셋째 열의 왼쪽 위치가 각각 reason_left, amount_left에서 _DRIFT 안이면 그 위치."""
    lefts = {round(c[0], 1) for c in table.cells}
    if len(lefts) != 3 or any(len(row.cells) != 3 or any(c is None for c in row.cells) for row in table.rows):
        return None
    _, reason, amount = sorted(lefts)
    if abs(reason - reason_left) > _DRIFT or abs(amount - amount_left) > _DRIFT:
        return None
    return reason, amount


def _open_end(table: Any, chars: list[dict], columns: tuple[float, float], inner: list[Any]) -> bool:
    """표의 마지막 행에서 지급사유의 마지막 줄이 칸 너비를 꽉 채웠는가. 그렇다면 문장이 다음 쪽으로 이어진다.

    낱말 가운데서 바뀐 줄은 칸 너비를 꽉 채워 오른쪽 끝이 가지런하고, 문단이 끝나는 줄은 대개 그보다 짧다.
    지급사유 칸의 줄들에서 가장 흔한 오른쪽 끝을 꽉 찬 줄의 끝으로 본다(그런 줄이 둘도 없으면 판단하지 않는다).
    """
    reason_left, amount_left = columns
    rights: list[float] = []
    last = None
    rows = table.rows
    for i, row in enumerate(rows):
        for cell in row.cells:
            if cell is None or not reason_left - _SNAP <= cell[0] < amount_left - _SNAP:
                continue
            lines = _text_lines([c for c in _within(chars, cell) if not any(_within([c], t.bbox) for t in inner)])
            rights += [l.right for l in lines]
            if i == len(rows) - 1:
                last = lines[-1].right if lines else None
    counts: dict[int, int] = {}
    for right in rights:
        counts[round(right)] = counts.get(round(right), 0) + 1
    if last is None or not counts:
        return False
    margin = max(counts, key=lambda k: (counts[k], k))
    return counts[margin] >= 2 and last >= margin - _SNAP


def _covering(table: Any, i: int, j: int) -> tuple[float, float, float, float] | None:
    """i행 j칸 자리(병합되어 칸이 없는 자리)를 덮은 칸. 같은 행의 왼쪽 칸이거나 위 행에서 내려온 칸이다."""
    lefts = [r.cells[j][0] for r in table.rows if j < len(r.cells) and r.cells[j] is not None]
    if not lefts:
        return None
    x, y = lefts[0] + 2 * _SNAP, table.rows[i].bbox[1] + _SNAP
    return next((c for c in table.cells if c[0] <= x < c[2] and c[1] <= y < c[3]), None)


def _amount_parts(table: Any, i: int, cells: list[str | None], amount: int,
                  texts: dict[tuple, str]) -> list[str | None]:
    """지급금액 머리 아래가 여러 칸으로 갈린 행의 그 칸들을 지급금액 칸 하나로 모은다(Layout.amount_parts).

    지급금액 칸 오른쪽에 감액("1년미만 50%")이나 한도("연간 총 지급금액 … 한도") 칸이 여러 행에 걸쳐 병합되어 있거나,
    지급금액 칸 안이 이름 칸과 산식 칸으로 갈린 표가 있다. 칸마다 글을 왼쪽부터 빈 줄을 두고 잇는다(문단이 갈린다).
    위 행에서 병합되어 내려온 칸은 그 칸의 글(texts)을 쓰고, 같은 행의 왼쪽 칸이 옆으로 넓게 병합된 자리는 건너뛴다.
    지급금액 자리가 모두 위 행에서 내려온 행은 그대로 둔다(지급금액을 위 행에서 물려받는다). 모은 다음 오른쪽 칸들은 None이다.
    """
    if len(cells) <= amount + 1:
        return cells
    top = table.rows[i].bbox[1]
    parts: list[str] = []
    own = False
    seen: set[tuple] = set()
    for j in range(amount, len(cells)):
        if cells[j] is not None:
            parts.append(cells[j] or "")
            own = True
            continue
        cover = _covering(table, i, j)
        if cover is not None and cover not in seen and cover[1] < top - _SNAP:
            seen.add(cover)
            parts.append(texts.get(cover, ""))
    if not own:
        return cells
    return cells[:amount] + ["\n\n".join(p for p in parts if p.strip())] + [None] * (len(cells) - amount - 1)


def _column_of(bbox: Sequence[float], page_bbox: Sequence[float], two_up: bool) -> int:
    """표가 쪽의 어느 단에 있는가(Layout.two_up). 표의 가운데가 쪽 가운데보다 왼쪽이면 0, 아니면 1. 두 단이 아니면 0."""
    return int(two_up and (bbox[0] + bbox[2]) / 2 >= (page_bbox[0] + page_bbox[2]) / 2)


def _page_tables(page: Any, number: int, marks: _Marks, layout: Layout = SAMSUNGFIRE,
                 misses: list[dict[str, Any]] | None = None) -> list[PageTable]:
    """한 쪽의 급부 표들. marks(표 위 표시)는 이 쪽에서 본 것으로 바꿔 다음 쪽으로 넘긴다.

    misses를 주면 급부 표로 읽지 못한 표(머리행이 없고 앞 표와 칸 자리도 다른 표)를 쪽 번호와 함께 적는다.
    Layout.two_up이면 쪽을 왼쪽 단과 오른쪽 단으로 나눠 단마다 위에서 아래로 읽는다(표의 가운데가 쪽 가운데의 어느 쪽인가로 가른다).
    """
    if layout.content_heads:
        return _content_tables(page, number, marks, layout, misses)
    h, v = _border_edges(page, layout.dotted, layout.cell_fills)
    if layout.close_frame:
        h = h + _frame_caps(v)
    if layout.open_sides:
        v = v + _side_edges(h, v)
    written = _line_order(page.chars) if layout.line_order else page.chars
    chars = _numbered(written)
    found = _find(page, h, v)
    mid = (page.bbox[0] + page.bbox[2]) / 2
    parts = (0, 1) if layout.two_up else (0,)

    def side(t: Any) -> int:
        return _column_of(t.bbox, page.bbox, layout.two_up)

    def span(part: int) -> tuple[float, float] | None:
        if not layout.two_up:
            return None
        return (page.bbox[0], mid) if part == 0 else (mid, page.bbox[2])

    heads = [(t, columns) for t in found for columns in [_header(t, chars, layout) or _continued(t, marks, layout)] if columns]
    if not heads:
        if layout.trailing:
            for part in parts:
                _read_marks(_marks(page, page.bbox[3], page.bbox[1], span(part)), marks, layout)
        return []

    def splits(e: dict, reason_left: float, amount_left: float) -> bool:
        """지급사유 칸을 세로로 갈라 칸을 하나 더 만드는 선인가(Layout.merged). 위아래 끝이 모두 행을 가르는 가로선
        (지급사유 칸 왼쪽 경계나 그 왼쪽에서 시작해 지급금액 칸까지 뻗는 선)에 닿는다. 작은 표의 세로선은 작은 표의
        가로선에 닿는다."""
        rows = [o["top"] for o in h if o["x0"] <= reason_left + _SNAP and o["x1"] >= amount_left - _SNAP]
        return (any(abs(e["top"] - y) <= _SNAP for y in rows) and any(abs(e["bottom"] - y) <= _SNAP for y in rows))

    def crosses_split(e: dict, reason_left: float, amount_left: float) -> bool:
        """지급사유 열 너비에 꼭 맞는 가로선이 지급사유 열을 나누는 세로선(splits)을 위아래 끝이 아닌 가운데서 가로지르는가
        (Layout.cover_rows). 지급사유 머리 아래가 세부보장 이름 열과 지급사유 열로 나뉘고 지급금액 셀은 여러 행에 걸쳐 병합된
        표에서 세부보장 행을 나누는 선이다."""
        if abs(e["x0"] - reason_left) > _SNAP or abs(e["x1"] - amount_left) > _SNAP:
            return False
        y = e["top"]
        return any(o["orientation"] == "v" and e["x0"] < o["x0"] < e["x1"] and o["top"] < y - _SNAP
                   and o["bottom"] > y + _SNAP and splits(o, reason_left, amount_left) for o in v)

    def nested(e: dict) -> bool:
        """지급사유 칸 안에 든 작은 표의 선인가. 그대로 두면 바깥 표의 행이 그 선에서 갈린다.

        행을 가르는 가로선은 보장명 칸이나 지급금액 칸까지 뻗는다. 지급사유 칸 안에서 시작하고 끝나는 가로선과
        지급사유 칸 안쪽의 세로선은 작은 표의 것이다.
        """
        for t, (reason_left, amount_left) in heads:
            if e["bottom"] < t.bbox[1] - _SNAP or e["top"] > t.bbox[3] + _SNAP:
                continue
            if e["orientation"] == "h" and e["x0"] >= reason_left - _SNAP and e["x1"] <= amount_left + _SNAP:
                # 지급사유 머리 아래가 이름 칸과 지급사유 칸으로 갈린 표에서 지급사유 자리 너비를 다 차지한 가로선은 행을 가른다
                if layout.cover_rows and crosses_split(e, reason_left, amount_left):
                    return False
                return not (layout.reason_rows and abs(e["x0"] - reason_left) <= _SNAP
                            and abs(e["x1"] - amount_left) <= _SNAP)
            if e["orientation"] == "v" and reason_left + _SNAP < e["x0"] < amount_left - _SNAP:
                return not (layout.merged and splits(e, reason_left, amount_left))
            # 지급금액 자리까지 차지한 작은 표(Layout.merged): 지급사유 칸 안쪽에서 시작해 표 오른쪽 테두리에 닿지 않는
            # 가로선, 지급사유 칸 안쪽부터 오른쪽 테두리 사이에 있는 세로선(지급금액 칸 경계는 빼고)
            # (Layout.open_inner인 작은 표는 오른쪽 테두리에 바짝 붙어 끝난다. 표 상자의 자리는 같은 쪽 다른 표의 선과 모이며 1pt쯤 어긋난다)
            right = t.bbox[2] - (0.5 if layout.open_inner else _SNAP)
            if layout.merged and e["orientation"] == "h" and reason_left + _SNAP < e["x0"] and e["x1"] < right:
                return True
            if (layout.merged and e["orientation"] == "v" and reason_left + _SNAP < e["x0"] < right
                    and (layout.open_inner or abs(e["x0"] - amount_left) > _SNAP)):
                # Layout.open_inner이면 지급금액 칸 경계와 같은 자리의 세로선도 행의 가로선에 닿지 않으면 작은 표의 선이다
                return not splits(e, reason_left, amount_left)
            # 지급금액 칸 안쪽에서 시작해 오른쪽 테두리에 닿은 가로선. 행을 가르는 선은 지급금액 칸 왼쪽 경계에서 시작하거나 그 왼쪽에서 온다
            if layout.amount_tables and e["orientation"] == "h" and e["x0"] > amount_left + _SNAP:
                return True
        return False

    inner_h, inner_v = ([e for e in h if nested(e)], [e for e in v if nested(e)]) if layout.inner_tables else ([], [])
    outer = found if misses is not None else [t for t, _ in heads]     # 읽지 못한 표를 적을 때는 다른 표도 훑는다
    inner: list[Any] = []
    if inner_h or inner_v:
        outer_h = [e for e in h if not nested(e)]
        outer = _find(page, outer_h, [e for e in v if not nested(e)])
        # 작은 표는 바깥 표와 선을 같이 쓰기도 한다. 지급사유 칸 너비를 다 차지하면 양옆 선을,
        # 쪽 끝에서 잘리면 바깥 행의 위아래 선을 같이 쓴다. 그 선을 보태서 작은 표를 찾는다
        sides, caps = [], []
        for t, (reason_left, amount_left) in heads:
            if not layout.open_inner:
                ends = (reason_left, amount_left, t.bbox[2]) if layout.amount_tables else (reason_left, amount_left)
                sides += [_edge(x, t.bbox[1], x, t.bbox[3]) for x in ends]
            for e in inner_v:
                caps += [_edge(reason_left, o["top"], amount_left, o["top"]) for o in outer_h
                         if o["x0"] - _SNAP <= e["x0"] <= o["x1"] + _SNAP and t.bbox[1] - _SNAP <= o["top"] <= t.bbox[3] + _SNAP
                         and min(abs(o["top"] - e["top"]), abs(o["top"] - e["bottom"])) <= _SNAP]
        if layout.open_inner:
            sides = _side_edges(inner_h, inner_v, ends=True)
        inner = _find(page, inner_h + caps, inner_v + sides)

    tables = []
    for part in parts:
        floor = page.bbox[1]
        for t in sorted((t for t in outer if side(t) == part), key=lambda t: t.bbox[1]):
            columns, head = _header(t, chars, layout), None
            numbers = _column_numbers(t, columns) if columns else None
            if columns is None:
                columns = _continued(t, marks, layout)
                numbers = _column_numbers(t, columns) if columns else None
                if numbers is None:
                    if misses is not None and _within(chars, t.bbox):
                        misses.append({"쪽": number, "이유": f"머리행이 없고 앞 급부 표와 칸 자리가 다른 표(위쪽 {t.bbox[1]:.0f}pt)"})
                    continue
                head = (0, *numbers)
            _read_marks(_marks(page, t.bbox[1], floor, span(part)), marks, layout)
            floor = t.bbox[3]
            mine = _within(_numbered(written, t.bbox), t.bbox)       # 테두리에 걸친 글자까지 이 표의 글자로 본다
            open_end = _open_end(t, mine, columns, inner)
            rows = []
            texts: dict[tuple, str] = {}        # 칸 자리마다 읽은 글. 병합되어 아래 행까지 덮은 칸을 Layout.amount_parts가 찾는다
            for i, row in enumerate(t.rows):
                cells: list[str | None] = []
                for cell in row.cells:
                    if cell is None:
                        cells.append(None)
                        continue
                    small = [s for s in inner if cell[0] <= (s.bbox[0] + s.bbox[2]) / 2 < cell[2]
                             and cell[1] <= (s.bbox[1] + s.bbox[3]) / 2 < cell[3]]
                    named = layout.spaced_names and cell[2] <= columns[0] + _SNAP      # 지급사유 칸 왼쪽의 이름 칸
                    paired = layout.amount_tables and cell[0] >= columns[1] - _SNAP
                    paid = cell[0] >= columns[1] - _SNAP
                    frame = (cell, paid, layout.short_room[paid]) if layout.short_lines and cell[0] >= columns[0] - _SNAP else None
                    held = _within(mine, cell)
                    if layout.boxed_cells:
                        boxed = [c for c in t.cells if c != cell and cell[0] <= c[0] and cell[1] <= c[1] and c[2] <= cell[2] and c[3] <= cell[3]]
                        held = [c for c in held if not any(_within([c], b) for b in boxed)]
                    cells.append(_cell_text(held, small, not named, paired, frame))
                    texts[cell] = cells[-1]
                if layout.merged and numbers and numbers[1] < len(cells) and cells[numbers[1]] is None and any(
                        c is not None and c[0] < columns[1] - _SNAP < columns[1] + _SNAP < c[2] for c in row.cells[:numbers[1]]):
                    cells[numbers[1]] = ""      # 지급사유 칸이 지급금액 자리까지 넓게 병합된 행. 위 행의 지급금액을 물려받지 않는다
                if layout.amount_parts and numbers:
                    cells = _amount_parts(t, i, cells, numbers[1], texts)
                rows.append(cells)
            labels: tuple[str, ...] = ()
            if layout.group_column:
                rows, labels = _group_rows(t, rows, marks, layout)
            tables.append(PageTable(number, rows, marks.label, open_end, marks.segment, marks.heading, head,
                                    part=part, labels=labels))
            marks.frame = (columns[0], columns[1], t.bbox[0], t.bbox[2])
        if layout.trailing:
            _read_marks(_marks(page, page.bbox[3], floor, span(part)), marks, layout)
    return tables


# 2열 표의 글자 바꾸기: PDF의 글자 표에 없는 빈칸(NUL)은 빈칸으로, 전각 숫자와 부호(U+FF01~U+FF5E)는 반각으로
_CONTENT_CHARS = {0: " ", **{n: chr(n - 0xFEE0) for n in range(0xFF01, 0xFF5F)}}


def _content_tables(page: Any, number: int, marks: _Marks, layout: Layout,
                    misses: list[dict[str, Any]] | None = None) -> list[PageTable]:
    """한 쪽의 2열 급부 표들(Layout.content_heads). 행마다 [이름, 내용, ""]으로 담는다(지급금액 칸이 없어 비운다).

    내용 칸 안에 든 선은 모두 금액표의 선이므로 바깥 표를 찾을 때 빼고, 금액표는 _grids로 읽어 "· 왼쪽 칸: 나머지 칸" 줄로 풀어 넣는다.
    머리행 없이 이어지는 표는 양 끝과 내용 칸의 자리가 앞 표와 같을 때만 읽는다.
    PDF의 글자 표에 없는 글자(NUL)는 빈칸으로 읽는다(기호 "▶", "●" 뒤와 낱말 사이의 고정폭 빈칸이다).
    전각 숫자와 부호("１년미만", "50％")는 반각으로 읽는다. 기계 검사는 반각 "%"와 숫자만 찾으므로, 그대로 두면 바르게 읽은 감액이 원문에 없는
    값으로 걸린다.
    크기가 1pt보다 작아 보이지 않는 글자는 버린다. 금액 칸 앞에 숨은 "1"이 "50만원"을 "150만원"으로 바꾼다.
    """
    h, v = _border_edges(page)
    written = [{**c, "text": c["text"].translate(_CONTENT_CHARS)} for c in page.chars if c["bottom"] - c["top"] >= 1.0]
    chars = _numbered(written)

    def columns(t: Any) -> tuple[int, float] | None:
        """(머리행 수, 내용 칸의 왼쪽 자리)."""
        found: dict[str, float] = {}
        for cell in t.rows[0].cells:
            if cell is not None:
                found.setdefault(squash("".join(c["text"] for c in _within(chars, cell))), cell[0])
        content = next((found[w] for w in layout.content_heads if w in found), None)
        if content is not None and any(w in found for w in layout.name_heads):
            return 1, content
        if marks.frame is not None:
            left, _, x0, x1 = marks.frame
            if (abs(t.bbox[0] - x0) <= 3 and abs(t.bbox[2] - x1) <= 3
                    and any(c is not None and abs(c[0] - left) <= 2 * _SNAP for r in t.rows for c in r.cells)):
                return 0, left
        return None

    heads = [(t, found[1]) for t in _find(page, h, v) for found in [columns(t)] if found]

    def inside(e: dict) -> bool:
        """내용 칸에 든 선인가. 금액표가 표의 오른쪽 테두리를 몇 pt 넘기도 한다(테두리 자리의 세로선은 표의 선이다)."""
        for t, left in heads:
            right = t.bbox[2]
            if e["bottom"] < t.bbox[1] - _SNAP or e["top"] > t.bbox[3] + _SNAP or e["x1"] > right + 10:
                continue
            if layout.shared_names and e["orientation"] == "h" and abs(e["x0"] - left) <= _SNAP and abs(e["x1"] - right) <= _SNAP:
                return False            # 이름 셀이 병합된 특약의 행을 나누는 선
            if e["x0"] >= left - _SNAP if e["orientation"] == "h" else e["x0"] > left + _SNAP and abs(e["x0"] - right) > _SNAP:
                return True
        return False

    outer = _find(page, [e for e in h if not inside(e)], [e for e in v if not inside(e)])
    borders = [e["top"] for e in h if not inside(e)]

    def lining(e: dict) -> bool:
        """내용 칸의 테두리 바로 안쪽에 겹줄로 그은 선인가. 금액표의 선이 아니라 칸 테두리의 둘째 줄이다."""
        for t, left in heads:
            if t.bbox[1] - _SNAP <= e["top"] <= t.bbox[3] + _SNAP:
                if e["orientation"] == "v":
                    return e["x0"] - left <= 4.0
                return e["x1"] - e["x0"] >= 0.97 * (t.bbox[2] - left) - 4.0 and any(abs(e["top"] - y) <= 4.0 for y in borders)
        return False

    small = [e for e in h + v if inside(e) and not lining(e)]
    grids = _grids([e for e in small if e["orientation"] == "h"], [e for e in small if e["orientation"] == "v"], chars,
                   _shaded_edges(page))
    out: list[PageTable] = []
    floor = page.bbox[1]
    for t in sorted(outer, key=lambda t: t.bbox[1]):
        found = columns(t)
        if found is None:
            if misses is not None and _within(chars, t.bbox):
                misses.append({"쪽": number, "이유": f"머리행이 없고 앞 급부 표와 칸 자리가 다른 표(위쪽 {t.bbox[1]:.0f}pt)"})
            continue
        _read_marks((l.replace("\x00", " ") for l in _marks(page, t.bbox[1], floor)), marks, layout)
        floor = t.bbox[3]
        mine = _within(_numbered(written, t.bbox), t.bbox)
        rows = []
        for row in t.rows:
            cells = [c for c in row.cells if c is not None]
            if layout.shared_names and len(cells) == 1 and abs(cells[0][0] - found[1]) <= 2 * _SNAP:
                cells = [None, cells[0]]        # 이름 셀이 위 행과 병합된 행
            if len(cells) != 2:
                if misses is not None:
                    misses.append({"쪽": number, "이유": f"칸이 둘이 아닌 행(위쪽 {row.bbox[1]:.0f}pt)"})
                continue
            held = [g for g in grids if cells[1][1] <= (g.bbox[1] + g.bbox[3]) / 2 < cells[1][3]]
            rows.append([_cell_text(_within(mine, cells[0]), []) if cells[0] is not None else None,
                         _grid_text(_within(mine, cells[1]), held, cells[1] if layout.paid_sentence else None), ""])
        out.append(PageTable(number, rows, marks.label, head=(found[0], 1, 2)))
        marks.frame = (found[1], t.bbox[2], t.bbox[0], t.bbox[2])
    _read_marks((l.replace("\x00", " ") for l in _marks(page, page.bbox[3], floor)), marks, layout)
    return out


def _shaded_edges(page: Any) -> list[dict]:
    """회색으로 칠한 금액표 머리 칸의 네 변. 머리 칸 사이와 머리행 아래에 선 없이 바탕색만 칸마다 칠한 표가 있다.

    회색만 본다. 글자 뒤에 칠한 형광색 표시와 표 전체 머리행의 하늘색은 칸이 아니다.
    """
    out = []
    for r in page.rects:
        color = r.get("non_stroking_color")
        shade = {round(float(c), 3) for c in (color if isinstance(color, (list, tuple)) else [color]) if isinstance(c, (int, float))}
        if not r.get("fill") or min(r["x1"] - r["x0"], r["bottom"] - r["top"]) < 8 or len(shade) != 1 or not 0.5 < min(shade) < 0.95:
            continue
        out += [_edge(r["x0"], r["top"], r["x1"], r["top"]), _edge(r["x0"], r["bottom"], r["x1"], r["bottom"]),
                _edge(r["x0"], r["top"], r["x0"], r["bottom"]), _edge(r["x1"], r["top"], r["x1"], r["bottom"])]
    return out


@dataclass(frozen=True)
class _Grid:
    """내용 칸 안의 금액표 하나. rows는 행마다 칸 상자 묶음의 번호이고, 병합된 칸은 걸친 행마다 같은 번호다."""
    bbox: tuple[float, float, float, float]
    rows: tuple[tuple[int, ...], ...]
    cells: tuple[tuple[tuple[float, float, float, float], ...], ...]    # 번호마다의 작은 상자들
    boxed: tuple[frozenset[int], ...] = ()      # 오른쪽 칸 안에 제 왼쪽 테두리를 따로 두른 작은 표가 걸친 행들


def _bands(values: Iterable[float], room: float) -> list[float]:
    """가까운 좌표를 하나로 모은 자리들."""
    out: list[list[float]] = []
    for x in sorted(values):
        if out and x - out[-1][-1] <= room:
            out[-1].append(x)
        else:
            out.append([x])
    return [sum(g) / len(g) for g in out]


def _grids(h: Sequence[dict], v: Sequence[dict], chars: Sequence[dict], shaded: Sequence[dict] = ()) -> list[_Grid]:
    """양옆 테두리가 없고 칸이 여러 행에 걸쳐 병합된 금액표들(Layout.content_heads).

    선이 만나는 자리로 칸을 찾으면(_find) 맨 왼쪽과 오른쪽 칸, 가로선에 닿지 않는 짧은 세로선의 칸을 잃는다. 여기서는 세로선과 가로선의
    자리로 바둑판을 만들고, 이웃한 두 칸 사이를 절반 넘게 막는 선이 없으면 한 칸으로 합친다.
    세로선 없이 양 끝이 같은 가로선 둘 이상으로만 된 표는 한 칸짜리 표(한도 금액)다. 하나만 떨어진 가로선은 바로 아래 표의 머리행 윗선이다.
    shaded(_shaded_edges)는 표를 찾을 때는 쓰지 않고, 찾은 표 안에서 머리 칸을 가를 때만 쓴다.
    """
    reach = 4.0
    parent = list(range(len(h) + len(v)))

    def root(i: int) -> int:
        while parent[i] != i:
            i = parent[i]
        return i

    for i, a in enumerate(h):
        for j, b in enumerate(v, len(h)):
            if a["x0"] - reach <= b["x0"] <= a["x1"] + reach and b["top"] - 6 <= a["top"] <= b["bottom"] + 6:
                parent[root(i)] = root(j)
    groups: dict[int, list[dict]] = {}
    for i, e in enumerate([*h, *v]):
        groups.setdefault(root(i), []).append(e)

    def box(edges: Sequence[dict]) -> tuple[float, float, float, float]:
        return (min(e["x0"] for e in edges), min(e["top"] for e in edges), max(e["x1"] for e in edges), max(e["bottom"] for e in edges))

    blocks = sorted((g for g in groups.values() if any(e["orientation"] == "v" for e in g)), key=lambda g: box(g)[1])
    loose = [g for g in groups.values() if all(e["orientation"] == "h" for e in g)]
    merged: list[list[dict]] = []
    for g in blocks:
        if merged:
            a, b = box(merged[-1]), box(g)
            between = [c for c in chars if not c["text"].isspace() and a[3] < c["at"][1] < b[1] and min(a[0], b[0]) <= c["at"][0] <= max(a[2], b[2])]
            if b[1] <= a[3] or (b[1] - a[3] <= 12 and not between):
                merged[-1] = merged[-1] + g
                continue
        merged.append(g)
    for g in merged:            # 세로선에 닿지 않고 표 안에 떠 있는 짧은 가로선(가운데 칸들만 가르는 선)
        b = box(g)
        g += [e for more in loose for e in more if b[1] - reach <= e["top"] <= b[3] + reach
              and b[0] - reach <= e["x0"] and e["x1"] <= b[2] + reach]
    single: list[list[dict]] = []
    for e in sorted((e for g in loose for e in g if not any(e is k for m in merged for k in m)), key=lambda e: e["top"]):
        last = single[-1][-1] if single else None
        if last and abs(last["x0"] - e["x0"]) <= reach and abs(last["x1"] - e["x1"]) <= reach and e["top"] - last["top"] <= 40:
            single[-1].append(e)
        else:
            single.append([e])
    loose = [g for g in single if len(g) == 1]
    for g in merged:
        b = box(g)
        above = [e for e, in loose if 0 < b[1] - e["top"] <= 25 and abs(e["x0"] - b[0]) <= 6 and abs(e["x1"] - b[2]) <= 6]
        g += above[-1:]
    out = []
    for g in merged + [g for g in single if len(g) > 1]:
        b = box(g)
        across, down = [e for e in g if e["orientation"] == "h"], [e for e in g if e["orientation"] == "v"]
        xs = _bands([b[0], b[2], *(e["x0"] for e in down)], reach)
        ys = _bands([b[1], b[3], *(e["top"] for e in across)], 2.5)
        inner = [e for e in shaded if b[1] - reach <= e["top"] and e["bottom"] <= b[3] + reach
                 and b[0] - 2 * reach <= e["x0"] and e["x1"] <= b[2] + 2 * reach]
        # 선과 가까이 겹친 머리 칸의 아랫변은 그 선이 이미 가른다. 선이 없는 자리의 아랫변만 행을 더 가른다
        ys = sorted(ys + [y for y in _bands([e["top"] for e in inner if e["orientation"] == "h"], 2.5)
                          if all(abs(y - at) > 6 for at in ys)])
        out.append(_grid(xs, ys, across + [e for e in inner if e["orientation"] == "h"], down, b,
                         [e for e in inner if e["orientation"] == "v"]))
    return out


def _grid(xs: Sequence[float], ys: Sequence[float], across: Sequence[dict], down: Sequence[dict],
          bbox: tuple[float, float, float, float], sides: Sequence[dict] = ()) -> _Grid:
    """바둑판의 이웃 칸을 막는 선이 없으면 합친 금액표. sides는 머리 칸 바탕색의 양 변이다(칸은 가르지만 작은 표의 테두리로 보지 않는다)."""
    wide, tall = len(xs) - 1, len(ys) - 1
    parent = list(range(wide * tall))

    def root(i: int) -> int:
        while parent[i] != i:
            i = parent[i]
        return i

    def blocked(edges: Iterable[tuple[float, float, float]], at: float, a: float, b: float) -> bool:
        """at 자리의 선들이 a~b를 절반 넘게 덮는가."""
        cover = sum(max(0.0, min(b, end) - max(a, start)) for where, start, end in edges if abs(where - at) <= 4.0)
        return cover >= 0.5 * (b - a)

    walls = [(e["x0"], e["top"], e["bottom"]) for e in [*down, *sides]]
    floors = [(e["top"], e["x0"], e["x1"]) for e in across]
    for i in range(tall):
        for j in range(wide):
            if j + 1 < wide and not blocked(walls, xs[j + 1], ys[i], ys[i + 1]):
                parent[root(i * wide + j)] = root(i * wide + j + 1)
            if i + 1 < tall and not blocked(floors, ys[i + 1], xs[j], xs[j + 1]):
                parent[root(i * wide + j)] = root((i + 1) * wide + j)
    boxed = []
    for a in down:
        for b in down:
            top, bottom = max(a["top"], b["top"]), min(a["bottom"], b["bottom"])
            if _SNAP < b["x0"] - a["x0"] <= 4.0 and bottom - top >= 40 and b["bottom"] - b["top"] <= a["bottom"] - a["top"]:
                boxed.append(frozenset(i for i in range(tall) if top - 2.5 <= ys[i] and ys[i + 1] <= bottom + 2.5))
    number: dict[int, int] = {}
    cells: list[list[tuple[float, float, float, float]]] = []
    rows = []
    for i in range(tall):
        row: list[int] = []
        for j in range(wide):
            k = number.setdefault(root(i * wide + j), len(number))
            if k == len(cells):
                cells.append([])
            cells[k].append((xs[j], ys[i], xs[j + 1], ys[i + 1]))
            if k not in row:
                row.append(k)
        rows.append(tuple(row))
    return _Grid(bbox, tuple(rows), tuple(tuple(c) for c in cells), tuple(boxed))


def _grid_rows(grid: _Grid, texts: Sequence[str]) -> list[list[str]]:
    """금액표의 행마다 적을 칸의 글들. 글이 없는 칸은 빼고, 다른 행의 칸 일부만 되풀이하는 행(안쪽 표의 여백)은 뺀다.

    오른쪽 칸 하나에 경과기간별 작은 표가 따로 들어 있으면(제 왼쪽 테두리가 있거나, 빈 여백에 둘러싸였거나, 왼쪽 이름 칸 둘의 경계를 가로질러 놓인 칸이 있다) 그
    작은 표는 걸친 이름들에 함께 걸린다. 그런 이름들은 " / "로 이어 한 이름으로 적는다. 행마다 짝지으면 이름마다 일부 기간의 금액만 적힌 것처럼 읽힌다.
    """
    spans = {k: {i for i, row in enumerate(grid.rows) if k in row} for row in grid.rows for k in row}
    joined = {row[0]: {row[0]} for row in grid.rows}
    for k, rows in spans.items():
        crossed = [a for a in joined if a != k and spans[a] & rows]
        if any(spans[a] - rows and rows - spans[a] for a in crossed):
            whole = set().union(*(joined[a] for a in crossed))
            for a in whole:
                joined[a] = whole
    around = [rows for k, rows in spans.items() if k not in joined and not texts[k]
              and any(texts[j] and spans[j] < rows for j in spans if j not in joined)]      # 작은 표를 둘러싼 빈 칸(오른쪽 병합 칸의 여백)
    for rows in [*grid.boxed, *around]:
        whole = set().union(*(joined[a] for a in joined if spans[a] & rows))
        for a in whole:
            joined[a] = whole
    rows = []
    for row in grid.rows:
        names = [texts[k] for k in sorted(joined[row[0]], key=lambda k: min(spans[k])) if texts[k]]
        keys = [k for k in (tuple(sorted(joined[row[0]])), *row[1:]) if (names if isinstance(k, tuple) else texts[k])]
        rows.append((set(keys), [" / ".join(names)] * bool(names) + [texts[k] for k in row[1:] if texts[k]]))
    return [cells for keys, cells in rows if cells and not any(keys < other for other, _ in rows)]


def _short_ends(lines: Sequence[_TextLine], box: Sequence[float]) -> list[_TextLine]:
    """오른쪽이 셀 너비의 4분의 1 넘게 빈 줄 뒤에 빈 줄을 둔다(Layout.paid_sentence). 양쪽을 맞춰 채운 글에서 그런 줄은 문단의 끝이다.

    세부보장 제목("가나진단보장")이나 "지급 (1회한)"으로 끝난 문단 다음에 표시 없이 새 문단이 시작하는 셀이 있다.
    """
    room = (box[2] - box[0]) / 4
    return [replace(l, text=l.text + "\n") if box[2] - l.right > room else l for l in lines]


def _grid_text(chars: list[dict], grids: Sequence[_Grid], box: Sequence[float] | None = None) -> str:
    """내용 칸의 글. 금액표는 그 자리에 행마다 "· 왼쪽 칸: 나머지 칸" 줄로 풀어 넣는다. 병합된 칸의 글은 걸친 행마다 다시 적는다.

    box(내용 셀의 자리)를 주면 짧게 끝난 줄에서 문단을 나눈다(_short_ends)."""
    def held(c: dict, box: Sequence[float]) -> bool:
        return box[0] <= c["at"][0] < box[2] and box[1] <= c["at"][1] < box[3]

    pieces: list[tuple[float, int, str]] = []
    for g in grids:
        texts = [join_text("\n".join(l.text for l in _text_lines([c for c in chars if any(held(c, b) for b in cell)]))).replace("\n", " ")
                 for cell in g.cells]
        lines: list[str] = []
        for cells in _grid_rows(g, texts):
            line = f"· {cells[0].replace(' ', '')}: {' '.join(cells[1:])}" if len(cells) > 1 else f"· {cells[0]}"
            if line not in lines[-1:]:
                lines.append(line)
        if lines:
            first = min((c["n"] for c in chars if held(c, g.bbox)), default=0)
            pieces.append((g.bbox[1], first, "\n" + "\n".join(lines) + "\n"))
    loose = _text_lines([c for c in chars if not any(held(c, g.bbox) for g in grids)])
    pieces += [(l.top, l.first, l.text) for l in (loose if box is None else _short_ends(loose, box))]
    return "\n".join(text for _, _, text in sorted(pieces))


def read_tables(source: Path | str | bytes, first_page: int, last_page: int, layout: Layout = SAMSUNGFIRE,
                misses: list[dict[str, Any]] | None = None) -> list[PageTable]:
    """PDF의 쪽 범위(양 끝 포함)에서 급부 표를 읽는다. 머리행이 보장명·지급사유·지급금액인 표만 고른다.

    Layout.headless인 회사는 머리행 없이 앞 쪽 표가 이어지는 표도 읽는다. misses를 주면 급부 표를 하나도 찾지 못한 쪽과
    읽지 못한 표를 {"쪽", "이유"}로 적는다.
    """
    tables: list[PageTable] = []
    marks = _Marks()
    with _open(source) as pdf:
        for number in range(max(first_page, 1), min(last_page, len(pdf.pages)) + 1):
            page = pdf.pages[number - 1]
            found = _page_tables(page, number, marks, layout, misses)
            if misses is not None and not found:
                misses.append({"쪽": number, "이유": "급부 표를 찾지 못함"})
            tables += found
            page.flush_cache()
    return tables


def read_riders_of(source: Path | str | bytes, first_page: int, last_page: int, layout: Layout,
                   misses: list[dict[str, Any]] | None = None) -> tuple[list[PageTable], list[Rider]]:
    """쪽 범위의 급부 표와 특약 조각. Layout.cover_rows_for가 있으면 cover_rows를 켜고 한 번 더 읽어 그 이름의 특약만 바꾼다.
    두 읽기의 특약 이름과 순서가 다르거나(번호가 어긋난다) 이름을 찾지 못하면 ValueError."""
    read = read_tables(source, first_page, last_page, layout, misses)
    riders = riders_from_tables(read, layout)
    if not layout.cover_rows_for or layout.cover_rows:
        return read, riders
    rows = replace(layout, cover_rows=True, cover_rows_for=())
    return read, swap_riders(riders, riders_from_tables(read_tables(source, first_page, last_page, rows), rows),
                             layout.cover_rows_for)


def swap_riders(riders: Sequence[Rider], other: Sequence[Rider], names: Iterable[str]) -> list[Rider]:
    """riders 가운데 이름(빈칸 무시)이 names에 있는 특약을 같은 순번의 other로 바꾼 목록."""
    if [r.title for r in riders] != [r.title for r in other]:
        raise ValueError("표읽기: 보완을 켜고 읽은 특약의 이름이나 순서가 달라 특약 하나만 바꿀 수 없음")
    wanted = {squash(n) for n in names}
    missing = wanted - {squash(r.title) for r in riders}
    if missing:
        raise ValueError(f"표읽기의 특약이 요약서에 없음: {', '.join(sorted(missing))}")
    return [b if squash(a.title) in wanted else a for a, b in zip(riders, other)]


def riders_from_pdf(source: Path | str | bytes, first_page: int | None = None, last_page: int | None = None,
                    section: str | None = None, pages: dict[int, str] | None = None,
                    layout: Layout = SAMSUNGFIRE) -> list[Rider]:
    """PDF(경로 또는 bytes)에서 급부 표를 읽어 특별약관 조각으로 돌려준다.

    쪽 범위를 주지 않으면 절 제목으로 찾는다. pages(쪽별 글자)를 주면 그것으로, 안 주면 PDF에서 글자를 풀어 찾는다.
    한 요약서에 급부 절이 여러 곳이면 section에 구간 제목을 준다(benefit_pages 참고).
    """
    if first_page is None or last_page is None:
        found = benefit_pages(pages if pages is not None else page_texts(source), section, layout)
        first_page, last_page = first_page or found.first_page, last_page or found.last_page
    return riders_from_tables(read_tables(source, first_page, last_page, layout), layout)


def rider_blocks_from_pdf(source: Path | str | bytes, first_page: int | None = None, last_page: int | None = None,
                          section: str | None = None, pages: dict[int, str] | None = None,
                          variant: str | None = None, max_covers: int | None = None,
                          layout: Layout = SAMSUNGFIRE) -> list[Block]:
    """PDF의 급부 표를 특별약관 단위 Block으로 돌려준다. segment.rider_blocks와 같은 자리에 쓴다.

    variant에 종 이름(예: "8종(일반형)")을 주면 "*7종에 한함"처럼 다른 종에만 해당하는 줄을 뺀다.
    """
    riders = riders_from_pdf(source, first_page, last_page, section, pages, layout)
    if variant:
        riders = for_variant(riders, variant)
    return to_blocks(riders, max_covers)


# ---------------------------------------------------------------------------
# 특약별 면책기간 표(Layout.wait_table)
# ---------------------------------------------------------------------------
# 현대해상 요약서는 "나. 보험금 지급제한 사항" 뒤에 "구 분 | 최초계약과 부활(효력회복)계약의 면책기간 | 보험금 감액기간 및
# 감액지급" 표를 싣는다. 급부 표의 지급사유는 이름 없는 "보장개시일 이후"만 적고, 특약마다 면책 날수는 이 표에만 있다.
# 표는 쪽마다 두 단이고, 특약 이름 칸 하나에 이름 여럿을 쉼표나 줄 바꿈으로 이어 적는다. 이름 칸과 면책기간 칸 사이에
# 대상 칸(암(유사암 제외), 유사암 따위)이나 세부보장 칸이 더 있는 행이 있고, 그러면 면책기간 칸이 대상마다 갈린다.
# 병합된 칸은 쪽이나 단을 넘어 이어진다(이어지는 표에는 머리행이 없고 면책기간 칸이 비어 있다).

_WAIT_HEAD = "면책기간"
_WAIT_VALUE = re.compile(r"(\d+)(?:(일)(?:면책)?|(개월|년)면책)")     # "90일", "90일면책", "1년면책". 날 단위 없는 "5년"은 읽지 않는다
_CONTINUE_TOP = 120     # 머리행 없이 이어지는 표는 단의 맨 위(쪽 위에서 이만큼 안)에서 시작한다
_NAME_SEPS = re.compile(r"(,|/|\n)")


@dataclass(frozen=True)
class WaitRow:
    """면책기간 표의 한 칸(특약 이름 칸 하나와 그 옆 면책기간 칸 하나).

    names_text는 특약 이름 칸의 글자(쪽이나 단을 넘어 이어진 칸은 줄을 바꿔 이어 붙인 것), detail은 이름 칸과 면책기간 칸
    사이 칸의 글자(대상이나 세부보장. 없으면 ""), wait는 면책기간 칸의 글자다. days는 wait를 줄마다 읽은 날수("-"는 0)이고,
    읽지 못한 줄이 있으면 None이다. cut과 half는 면책기간 칸 오른쪽의 "보험금 감액기간" 칸과 "50% 감액지급" 칸의 글자다
    (병합된 칸은 걸치는 행마다 같은 글자. 없으면 "").
    """
    page: int
    part: int
    names_text: str
    detail: str
    wait: str
    days: tuple[int, ...] | None
    cut: str = ""
    half: str = ""

    @property
    def cut_period(self) -> tuple[int, str] | tuple[()] | None:
        """감액기간 칸과 50% 감액지급 칸을 읽은 감액(wait_cut_text)."""
        return wait_cut_text(self.cut, self.half)


_CUT_PERIOD = re.compile(r"(?:최초계약일?부터)?(\d+)(년|개월)미만")
_MARK_YES = ("○", "◯", "O", "o", "〇")
_MARK_NO = ("X", "x", "×", "-", "–", "−")


def wait_cut_text(cut: str, half: str) -> tuple[int, str] | tuple[()] | None:
    """면책기간 표의 감액 두 칸을 읽는다. 감액기간 칸이 "최초계약일부터 1년미만"(또는 "1년 미만")이고 50% 감액지급 칸이 "○"면
    (1, "년")처럼 (기간, 단위), 감액기간 칸이 "-"이고 50% 감액지급 칸이 "X"나 "-"면 감액 없음(()), 그 밖의 꼴이나 두 칸이 서로
    맞지 않으면(기간은 있는데 "X") None."""
    flat_cut, flat_half = squash(cut), squash(half)
    if flat_cut in ("-", "–", "−") and flat_half in _MARK_NO:
        return ()
    m = _CUT_PERIOD.fullmatch(flat_cut)
    if m and flat_half in _MARK_YES:
        return int(m.group(1)), m.group(2)
    return None


def wait_days_text(text: str) -> tuple[int, ...] | None:
    """면책기간 칸의 글자를 줄마다 날수로. "90일면책", "90일 면책", "1년면책", "10일면책" → 날수, "-" → 0. 빈 줄은 건너뛴다.
    "5년 90일면책"처럼 꼴을 읽지 못한 줄이 하나라도 있으면 None."""
    out: list[int] = []
    # 좁은 칸에서 "90일"과 "면책"이 두 줄로 갈린 것은 한 줄로 잇는다
    for line in re.sub(r"\n\s*면\s*책", "면책", text or "").split("\n"):
        flat = squash(line)
        if not flat:
            continue
        if flat in ("-", "–", "−"):
            out.append(0)
            continue
        m = _WAIT_VALUE.fullmatch(flat)
        if not m:
            return None
        n, unit = int(m.group(1)), m.group(2) or m.group(3)
        out.append(n * 365 if unit == "년" else n * 30 if unit == "개월" else n)
    return tuple(out)


@dataclass
class _WaitGroup:
    page: int
    part: int
    names: list[str]
    rows: list[tuple[str, str, str, str]]   # (대상 칸 글자, 면책기간 칸 글자, 감액기간 칸 글자, 50% 감액지급 칸 글자)


def _overlap(a: Sequence[float], b: Sequence[float]) -> float:
    return min(a[3], b[3]) - max(a[1], b[1])


# (쪽, 단, 표 상자, [(칸 상자, 칸 글자)], 표 위 글자). 표 위 글자는 같은 단에서 앞 표의 아래(없으면 쪽 위)부터 이 표의 위까지의 글자
WaitCells = tuple[int, int, Sequence[float], Sequence[tuple[Sequence[float], str]], str]


def _wait_subrows(band: Sequence[float], wbox: Sequence[float], wtext: str,
                  details: Sequence[tuple[Sequence[float], str]],
                  rights: Sequence[tuple[Sequence[float], str]]) -> list[tuple[str, str, str, str]]:
    """면책기간 칸 하나의 (대상 칸 글자, 면책기간 칸 글자, 감액기간 칸 글자, 50% 감액지급 칸 글자) 행들.

    감액 두 칸은 면책기간 칸과 위아래로 겹치는 오른쪽 칸을 왼쪽 열부터 읽는다(감액기간 열, 50% 감액지급 열). 감액 칸이
    여러 면책기간 칸에 걸쳐 병합되어 있으면 그 칸마다 같은 글자를 짝짓는다. 거꾸로 면책기간 칸 하나가 감액기간 칸 여럿에
    걸쳐 병합되어 있으면(간편맞춤고지 형별 작은 표: "00형, 05형 …"과 "그 외 종형"이 면책은 같고 감액만 다르다) 감액기간 칸마다
    행을 나누고, 대상 칸도 그 감액기간 칸과 겹치는 것만 짝짓는다.
    """
    side = sorted((c for c in rights if _overlap(wbox, c[0]) > _SNAP), key=lambda c: (c[0][0], c[0][1]))
    columns: list[list[tuple[Sequence[float], str]]] = []
    for c in side:
        if columns and c[0][0] - columns[-1][0][0][0] <= 2 * _SNAP:
            columns[-1].append(c)
        else:
            columns.append([c])
    if len(columns) > 2:
        # 감액 비율 칸이 여럿인 표(가입금액 10%, 50%, 100% 지급)는 50% 감액지급 꼴이 아니다. 감액 칸을 읽지 못한 것으로 둔다
        return [(" ".join(squash(d[1]) for d in sorted((d for d in details if _overlap(band, d[0]) > _SNAP),
                                                        key=lambda d: (d[0][0], d[0][1]))),
                 wtext, "?", "?")]
    cut_cells = columns[0] if columns else []
    bands = [band] if len(cut_cells) <= 1 else \
        [(0, max(band[1], c[0][1]), 0, min(band[3], c[0][3])) for c in cut_cells]

    def text_in(cells: Sequence[tuple[Sequence[float], str]], area: Sequence[float]) -> str:
        return "\n".join(t for b, t in cells if _overlap(area, b) > _SNAP)

    out = []
    for sub in bands:
        found = sorted((d for d in details if _overlap(sub, d[0]) > _SNAP), key=lambda d: (d[0][0], d[0][1]))
        cut = text_in(cut_cells, sub) if len(cut_cells) > 1 else (cut_cells[0][1] if cut_cells else "")
        half = text_in(columns[1], sub) if len(columns) > 1 else ""
        out.append((" ".join(squash(d[1]) for d in found), wtext, cut, half))
    return out


def wait_rows_from_cells(tables: Iterable[WaitCells]) -> list[WaitRow]:
    """면책기간 표의 칸들을 행으로 읽는다(PDF 없이 돌아가는 부분).

    tables: 읽는 차례(쪽, 단, 위에서 아래)대로 WaitCells. 상자는 (x0, top, x1, bottom).
    - 머리행에 "면책기간" 칸이 있는 표: 그 칸의 왼쪽 끝이 면책기간 칸 자리다. 표의 왼쪽 끝에서 시작하는 칸이 특약 이름 칸,
      그 사이에서 시작하는 칸이 대상 칸이다. 머리행 아래의 칸만 읽는다.
    - 머리행이 없고 같은 단에서 머리행 표 뒤에 오는 표: 머리행의 면책기간 칸과 같은 자리(쪽 위 좌표)의 칸이 면책기간 칸이고,
      머리행 표의 왼쪽 끝에서 시작하는 칸이 이름 칸이다. 이름 칸이 없는 행은 이름을 표 위에 가로로 적은 꼴이라(이름 줄 아래에
      간편맞춤고지 형별 작은 표가 오는 행) 표 위 글자를 이름으로 쓴다.
    - 머리행이 없는 단의 첫 표이고 단의 맨 위(_CONTINUE_TOP)에서 시작하는 표: 앞 머리행의 면책기간 칸과 같은 자리(표 왼쪽
      끝에서 같은 거리)에 칸이 있으면 이어지는 표로 본다.
      맨 위 이름 칸 옆의 면책기간 칸이 모두 비어 있으면 앞 칸이 이어진 것이라 앞 특약 이름 칸에 글자를 잇는다.
    그 밖의 표는 읽지 않는다. 면책기간 칸 하나마다 그 칸과 위아래로 겹치는 이름 칸, 대상 칸의 글자를 짝짓는다.
    """
    groups: list[_WaitGroup] = []
    offset: float | None = None        # 마지막 머리행에서 면책기간 칸이 표 왼쪽 끝에서 떨어진 거리
    here: tuple[int, int, float, float] | None = None   # 마지막으로 읽은 표의 (쪽, 단, 이름 칸 x, 면책기간 칸 x)
    seen_parts: set[tuple[int, int]] = set()
    for page, part, box, cells, above in tables:
        first_in_part = (page, part) not in seen_parts
        seen_parts.add((page, part))
        head = next((c for c in cells if _wait_head_cell(c[1])), None) if _wait_head(cells) else None
        continued = False
        if head is not None:
            offset = head[0][0] - box[0]
            body = [c for c in cells if c[0][1] >= head[0][3] - _SNAP]
            name_x, wait_x = box[0], head[0][0]
        elif here is not None and here[:2] == (page, part):
            body = list(cells)
            name_x, wait_x = here[2], here[3]
        elif offset is not None and first_in_part and box[1] <= _CONTINUE_TOP:
            body = list(cells)
            name_x, wait_x = box[0], box[0] + offset
            continued = True
        else:
            continue
        waits = sorted((c for c in body if abs(c[0][0] - wait_x) <= 2 * _SNAP), key=lambda c: c[0][1])
        if head is not None:
            here = (page, part, name_x, wait_x)      # 머리행만 있는 표 아래에 본문 표가 따로 오기도 한다
        if not waits:
            if continued:
                offset = None
            continue
        here = (page, part, name_x, wait_x)
        names = sorted((c for c in body if abs(c[0][0] - name_x) <= 2 * _SNAP and squash(c[1])), key=lambda c: c[0][1])
        details = [c for c in body if name_x + 2 * _SNAP < c[0][0] < wait_x - 2 * _SNAP]
        rights = [c for c in body if c[0][0] > wait_x + 2 * _SNAP]      # 감액기간 칸, 50% 감액지급 칸
        loose = [w for w in waits if not any(_overlap(n[0], w[0]) > _SNAP for n in names)]
        if loose and squash(above) and head is None and not continued:
            names = sorted(names + [((name_x, min(w[0][1] for w in loose), wait_x, max(w[0][3] for w in loose)), above)],
                           key=lambda c: c[0][1])
        for i, (nbox, ntext) in enumerate(names):
            mine = [w for w in waits if _overlap(nbox, w[0]) > _SNAP]
            if continued and i == 0 and groups and all(not squash(w[1]) for w in mine):
                groups[-1].names.append(ntext)
                continue
            rows = []
            for wbox, wtext in mine:
                band = (0, max(nbox[1], wbox[1]), 0, min(nbox[3], wbox[3]))
                rows.extend(_wait_subrows(band, wbox, wtext, details, rights))
            groups.append(_WaitGroup(page, part, [ntext], rows))
    out = []
    for g in groups:
        text = "\n".join(g.names)
        for detail, wait, cut, half in g.rows:
            out.append(WaitRow(g.page, g.part, text, detail, wait, wait_days_text(wait), cut, half))
    return out


def _wait_page_tables(pdf: Any, number: int) -> list[WaitCells]:
    page = pdf.pages[number - 1]
    h, v = _border_edges(page)
    v = v + _side_edges(h, v)
    mid = (page.bbox[0] + page.bbox[2]) / 2
    found = sorted(_find(page, h, v), key=lambda t: (_column_of(t.bbox, page.bbox, True), t.bbox[1]))
    tables = []
    floor = {0: page.bbox[1], 1: page.bbox[1]}
    for t in found:
        part = _column_of(t.bbox, page.bbox, True)
        left, right = (page.bbox[0], mid) if part == 0 else (mid, page.bbox[2])
        above = ""
        if t.bbox[1] - floor[part] > 2 * _SNAP:
            above = page.crop((left, floor[part], right, t.bbox[1])).extract_text() or ""
        floor[part] = max(floor[part], t.bbox[3])
        cells = [(tuple(c), page.crop(c).extract_text() or "") for row in t.rows for c in row.cells if c]
        tables.append((number, part, tuple(t.bbox), cells, above))
    page.flush_cache()
    return tables


_HEAD_CELL = 40         # 머리 칸 글자 수 한도. 급부 표의 지급사유 칸에도 "면책기간", "감액기간"이 나온다


def _wait_head_cell(text: str) -> bool:
    flat = squash(text)
    return _WAIT_HEAD in flat and len(flat) <= _HEAD_CELL


def _wait_head(cells: Sequence[tuple[Sequence[float], str]]) -> bool:
    """면책기간 표의 머리행이 있는 표인가: 짧은 칸 하나에 "면책기간", 다른 짧은 칸에 "감액기간"이 있다."""
    flat = [squash(text) for _, text in cells]
    return (any(_wait_head_cell(t) for t in flat)
            and any("감액기간" in t and len(t) <= _HEAD_CELL and _WAIT_HEAD not in t for t in flat))


def wait_table(source: Path | str | bytes, pages: dict[int, str] | None = None) -> list[WaitRow]:
    """요약서 PDF에서 특약별 면책기간 표(Layout.wait_table)를 읽는다.

    쪽 글자(pages)에 "면책기"나 "부활(효력"이 든 쪽에서 머리행("면책기간" 칸과 "감액" 칸)이 있는 표를 찾고, 머리행이 있는
    첫 쪽부터 마지막 쪽의 다음 쪽까지 읽는다(머리행 없이 이어지는 쪽이 사이에 있다. 두 단 쪽 글자는 왼쪽 단과 오른쪽 단의 줄이
    섞여 머리 글자가 갈리기도 한다). 표 양옆에 테두리가 없어(Layout.open_sides) 가로선 끝 자리에 세로선을 더해 칸을 찾는다.
    쪽을 두 단으로 나눠 단마다 위에서 아래로 읽는다. 칸의 글자는 칸 상자로 자른 글자(pdfplumber crop)다.
    """
    texts = pages if pages is not None else page_texts(source)
    candidates = sorted(p for p, t in texts.items() if "면책기" in squash(t) or "부활(효력" in squash(t))
    found: dict[int, list[WaitCells]] = {}
    with _open(source) as pdf:
        heads = []
        for number in candidates:
            if 0 < number <= len(pdf.pages):
                found[number] = _wait_page_tables(pdf, number)
                if any(_wait_head(t[3]) for t in found[number]):
                    heads.append(number)
        if not heads:
            return []
        for number in range(heads[0], min(heads[-1] + 1, len(pdf.pages)) + 1):
            if number not in found:
                found[number] = _wait_page_tables(pdf, number)
        ordered = [t for number in range(heads[0], min(heads[-1] + 1, len(pdf.pages)) + 1) for t in found[number]]
    return wait_rows_from_cells(ordered)


def name_tokens(text: str) -> tuple[list[str], list[str]]:
    """특약 이름 칸의 글자를 쉼표, 빗금, 줄 바꿈마다 자른 토막(빈칸을 뗀 글)과 토막 사이의 구분("," "/" "\\n").
    이름 안의 쉼표와 줄 바꿈 자리에서도 자르므로 이름 하나가 이어진 토막 여럿일 수 있다(wait_name_spans가 다시 잇는다).
    토막 사이에 구분이 여럿이면(쉼표 뒤 줄 바꿈) 쉼표나 빗금을 남긴다."""
    parts = _NAME_SEPS.split(text or "")
    tokens: list[str] = []
    seps: list[str] = []
    pending = ""
    for i, part in enumerate(parts):
        if i % 2:
            if pending not in (",", "/"):
                pending = part
            continue
        flat = squash(part)
        if not flat:
            continue
        if tokens:
            seps.append(pending or "\n")
        tokens.append(flat)
        pending = ""
    return tokens, seps


def _top_groups(flat: str) -> tuple[str, list[str]] | None:
    """이름을 괄호 밖 글자와 맨 바깥 괄호 묶음들로 가른다. 괄호 짝이 맞지 않으면 None."""
    stem, groups, depth, start = "", [], 0, 0
    for i, ch in enumerate(flat):
        if ch == "(":
            if depth == 0:
                start = i
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth < 0:
                return None
            if depth == 0:
                groups.append(flat[start:i + 1])
        elif depth == 0:
            stem += ch
    return (stem, groups) if depth == 0 else None


def wait_name_key(name: str) -> str:
    """면책기간 표의 이름과 급부 표의 특약 이름을 맞춰 보는 열쇠.

    빈칸과 줄 바꿈을 없애고(squash. 가운뎃점 모양도 맞춘다), 전각 괄호를 반각으로 바꾸고, 끝의 쉼표를 뗀다. 괄호 짝이 맞는
    이름은 괄호 밖 글자 뒤에 맨 바깥 괄호 묶음을 차례와 상관없이(정렬해) 붙인다. 면책기간 표는 같은 특약의 괄호 묶음 차례를
    급부 표와 다르게 적기도 한다("가나(간편)(연간1회한)"와 "가나(연간1회한)(간편)").
    """
    flat = squash(name).replace("（", "(").replace("）", ")").rstrip(",")
    split = _top_groups(flat)
    if split is None or not split[1]:
        return flat
    stem, groups = split
    return stem + "".join(sorted(groups))


_ATOM_SPLIT = re.compile(r"[(),]")


def _top_comma(text: str) -> bool:
    """괄호 밖에 쉼표가 있는가(이름 둘을 이은 글인가)."""
    depth = 0
    for ch in text:
        if ch in "(（":
            depth += 1
        elif ch in ")）":
            depth -= 1
        elif ch == "," and depth <= 0:
            return True
    return False


def wait_name_atoms(name: str) -> str:
    """괄호 구조가 다른 이름을 맞춰 보는 열쇠: 괄호와 쉼표로 자른 낱말들을 정렬해 이은 글.

    면책기간 표는 같은 특약의 괄호 묶음을 다르게 싸기도 하고("가나(상급종합병원(국립암센터포함),세기조절)치료"와
    "가나(세기조절)치료(상급종합병원(국립암센터포함))"), 급부 표 쪽 이름에 원문 괄호가 빠지기도 한다
    ("가나(상급종합병원(국립암센터포함)(치료당)"). 낱말과 그 수가 모두 같으면 같은 이름으로 본다.
    """
    flat = squash(name).replace("（", "(").replace("）", ")").rstrip(",")
    return "|".join(sorted(x for x in _ATOM_SPLIT.split(flat) if x))


def wait_name_spans(text: str, names: Iterable[str], most: int = 8,
                    atoms: bool = True) -> dict[str, list[tuple[int, int]]]:
    """특약 이름 칸의 글자에서 찾은 names의 이름과 그 토막 범위(시작, 끝+1. name_tokens의 토막 순번).

    이어진 토막을 구분과 함께 이어 붙여(줄 바꿈은 빈 글, 쉼표와 빗금은 그 글자) 이름의 열쇠(wait_name_key)와 같으면 그 이름이다.
    atoms가 참이면 열쇠가 맞지 않는 토막 이음도 괄호 구조만 다른 이름(wait_name_atoms가 같음)이면 그 이름으로 본다. 단 names
    안에서 그 열쇠를 가진 이름이 하나뿐이고 이어 붙인 글의 괄호가 닫혀 있을 때만이다.
    줄 바꿈 자리는 이름 사이일 수도, 이름 가운데일 수도 있다. 이름 첫머리는 칸의 첫 토막이거나, 앞 구분이 쉼표나 빗금이거나,
    앞 구분이 줄 바꿈이고 이 토막이 괄호로 시작하지 않으며 앞 토막이 ")"로 끝나거나 앞 토막 안의 괄호가 닫혀 있는 자리다
    ("가나진단" 다음 줄의 "다라진단"). 이름 끝은 칸의 끝 토막이거나,
    뒤 구분이 쉼표나 빗금이거나, 뒤 구분이 줄 바꿈이고 이어 붙인 글의 괄호가 닫혀 있으며 뒤 토막이 괄호로 시작하지 않는
    자리다(이름 뒤 줄의 "(갱신형)"은 이름이 이어진 것이다).
    """
    tokens, seps = name_tokens(text)
    names = list(names)
    keys = {wait_name_key(n): n for n in names if wait_name_key(n)}
    loose: dict[str, str | None] = {}
    if atoms:
        for n in dict.fromkeys(names):
            a = wait_name_atoms(n)
            if a:
                loose[a] = n if a not in loose else None      # 같은 열쇠의 이름이 둘 이상이면 쓰지 않는다
    out: dict[str, list[tuple[int, int]]] = {}

    def closed(s: str) -> bool:
        return s.count("(") == s.count(")")

    for i in range(len(tokens)):
        if i and seps[i - 1] == "\n" and (tokens[i].startswith(("(", ")"))
                                          or not (tokens[i - 1].endswith(")") or closed(tokens[i - 1]))):
            continue
        joined = ""
        for j in range(i, min(len(tokens), i + most)):
            joined += ("" if j == i or seps[j - 1] == "\n" else seps[j - 1]) + tokens[j]
            if j + 1 < len(tokens) and seps[j] == "\n" and (tokens[j + 1].startswith(("(", ")")) or not closed(joined)):
                continue
            key = wait_name_key(joined)
            if key in keys:
                out.setdefault(keys[key], []).append((i, j + 1))
            elif atoms and closed(joined) and not _top_comma(joined) and loose.get(wait_name_atoms(joined)):
                out.setdefault(loose[wait_name_atoms(joined)], []).append((i, j + 1))
    return out


def wait_lines(rows: Iterable[WaitRow], names: Iterable[str]) -> dict[int, str]:
    """면책기간 표에서 names의 이름마다 "<이름> <N>일면책" 줄을 쪽별로 만든다(면책이 있는 날수만, 같은 줄은 한 번).

    두 단으로 실린 표를 쪽 글자로 풀면 왼쪽 단과 오른쪽 단의 줄이 섞이고 이름이 여러 줄로 갈려, 이름 바로 옆의 날수를 찾는
    기계 검사(reader_rows.wait_days_on_page)가 표를 읽지 못한다. 적재가 이 줄을 그 쪽 글자 뒤에 붙여 기계 검사에 준다.
    감액기간 칸과 50% 감액지급 칸에 감액이 있는 행(WaitRow.cut_period)은 "<이름> 감액기간 <N>년미만 50%감액지급" 줄도
    만든다(reader_rows.wait_cuts_on_pages가 감액의 숫자를 이 줄에서 대조한다).
    """
    names = list(dict.fromkeys(names))
    out: dict[int, list[str]] = {}
    for row in rows:
        cut = row.cut_period
        if not row.days and not cut:
            continue
        for name in wait_name_spans(row.names_text, names):
            for d in sorted(set(row.days or ())):
                line = f"{name} {d}일면책"     # 날수 바로 뒤에 다음 줄 첫 글자("전이암…")가 붙어 "전"으로 읽히지 않게 한다
                if d and line not in out.setdefault(row.page, []):
                    out[row.page].append(line)
            if cut:
                line = f"{name} {WAIT_CUT_WORD} {cut[0]}{cut[1]}미만 50%감액지급"
                if line not in out.setdefault(row.page, []):
                    out[row.page].append(line)
    return {p: "\n".join(lines) for p, lines in out.items() if lines}


WAIT_CUT_WORD = "감액기간"


# ---------------------------------------------------------------------------
# 표 밖의 면책 각주와 특약별 안내(Layout.wait_notes)
# ---------------------------------------------------------------------------
# KB손해보험 요약서는 면책 날수를 급부 표 밖에 두 가지로도 적는다. 하나는 "주6) 가나에 대한 보장개시일 : 계약일로부터 … 1년이 지난날의
# 다음날"처럼 쌍점으로 이은 각주이고, 하나는 요약서 앞쪽의 "(1) 가나진단비, 가나진단비【갱신계약】 특별약관" 제목 아래에 면책기간의
# 날수만 적은 안내다. 둘 다 이름 바로 옆이나 "은/는" 뒤에 날수가 오지 않아 기계 검사(reader_rows.wait_days_on_page)가 읽지 못한다.

_FOOT_MARK = re.compile(r"^\s*(?:주\s*\)\s*)?(?:주\s*\d+\s*\)|\d+\.(?!\d))")
_FOOT_WAIT = re.compile(r"^(?:주\))?(?:주\d+\)|\d+\.)([^:：]{0,60}보장개시일)([:：]|은|는)"
                        r"계약일(?:로)?부터그날을포함하여(\d+)(일|개월|년)이지난날의다음날")
_GUIDE_MARK = re.compile(r"^\s*(?:\(\d+\)|[①-⑳□■◇◆])")
_GUIDE_NEXT = re.compile(r"^\s*\(\d+\)")
_GUIDE_HEAD = re.compile(r"^\(\d+\)(.+)특별약관$")
_GUIDE_ITEM = re.compile(r"^\s*\d+\)")
_GUIDE_WAIT = re.compile(r"^\d+\)[^:：]*보장의(\d+)(일|개월|년)면책기간적용$")
_GUIDE_SAME = re.compile(r"【갱신계약】|\(간편가입\)")       # 안내 제목에서 한 특약의 이름들이 서로 다를 수 있는 표시
_GUIDE_HEAD_LINES = 4       # 안내 제목이 걸칠 수 있는 줄 수


def _days_of(n: str, unit: str) -> int:
    return int(n) * {"일": 1, "개월": 30, "년": 365}[unit]


class NotedPage(str):
    """각주와 안내의 날수 줄을 붙인 쪽 글자(with_wait_notes). 글자로는 그 줄까지 든 글이다.

    기계 검사(reader_rows.wait_days_on_page)는 이 형이면 각주와 안내의 날수를 이름 전체가 같을 때만 받는다. 줄인 이름("산정특례대상
    보장개시일")이 이름 끝만 같은 다른 각주의 날수로 읽히지 않게 하려는 것이다.
    """
    starts: tuple[tuple[str, int], ...]         # 계약일부터 세는 보장개시일 각주의 (이름, 날수). "은/는"으로 이은 각주도 넣는다
    riders: tuple[tuple[str, int], ...]         # 특약별 안내의 (특약명, 날수)

    @classmethod
    def of(cls, body: str, starts: Iterable[tuple[str, int]], riders: Iterable[tuple[str, int]], lines: Iterable[str]) -> "NotedPage":
        out = cls("\n".join([body, *lines]))
        out.starts, out.riders = tuple(starts), tuple(riders)
        return out


def _foot_waits(lines: Sequence[str]) -> list[tuple[str, int, bool]]:
    """각주의 (보장개시일 이름, 날수, 쌍점으로 이었는가). 계약일부터 세는 각주만이다. 앞선 진단일부터 세는 각주("첫 번째 재가나암 : …")는
    받지 않는다."""
    out = []
    for i, line in enumerate(lines):
        if not _FOOT_MARK.match(line):
            continue
        more = lines[i + 1] if i + 1 < len(lines) and not _FOOT_MARK.match(lines[i + 1]) else ""
        found = _FOOT_WAIT.match(re.sub(r"\s", "", line + more))
        if found:
            out.append((found.group(1), _days_of(found.group(3), found.group(4)), found.group(2) in ":："))
    return out


def _until(mark: re.Pattern[str], lines: Sequence[str]) -> tuple[list[str], bool]:
    """mark로 시작하는 줄 전까지의 줄(빈칸을 뗀 글)과, 그 줄이 있었는가."""
    out = []
    for line in lines:
        if mark.match(line):
            return out, True
        out.append(re.sub(r"\s", "", line))
    return out, False


def _outer_commas(text: str) -> list[str]:
    """괄호 밖의 쉼표로 가른 토막."""
    out, depth = [""], 0
    for ch in text:
        depth += ch in "([【"
        depth -= ch in ")]】"
        if ch == "," and depth <= 0:
            out.append("")
        else:
            out[-1] += ch
    return [x for x in out if x]


def guide_waits(text: str, following: str = "") -> list[tuple[str, int]]:
    """쪽 하나의 "(1) <특약명>, <특약명>【갱신계약】 특별약관" 안내의 (특약명, 날수). 이름은 빈칸을 뗀 글이다. following은 다음 쪽의 글자다.

    제목의 이름들이 【갱신계약】과 (간편가입) 표시만 다른 한 특약이고, 그 안내의 구간(다음 제목 전까지. 쪽을 넘으면 다음 쪽의 첫 제목
    전까지)에 "… 보장의 N일 면책기간 적용" 항목이 하나뿐이고 "면책"이라는 말이 그 항목에만 있을 때만 받는다. 다른 어순의 날수("면책기간은
    1년")나 면책기간을 두지 않는다는 문구처럼 읽지 못한 면책 언급이 더 있으면 어느 날수인지 알 수 없어 받지 않는다. 날수 항목이 다음 쪽에 있는
    안내는 읽지 않는다.
    """
    lines, out = text.split("\n"), []
    for i, line in enumerate(lines):
        if not _GUIDE_NEXT.match(line):
            continue
        head, k = re.sub(r"\s", "", line), i + 1
        while not head.endswith("특별약관") and k < min(i + _GUIDE_HEAD_LINES, len(lines)) \
                and not _GUIDE_MARK.match(lines[k]) and not _GUIDE_ITEM.match(lines[k]):
            head, k = head + re.sub(r"\s", "", lines[k]), k + 1
        found = _GUIDE_HEAD.match(head)
        names = _outer_commas(found.group(1)) if found else []
        if len({_GUIDE_SAME.sub("", n) for n in names}) != 1:
            continue
        # 날수 항목은 머리 부호 전까지에서만 찾고, 면책 언급은 "①" 같은 세부 항목을 지나 다음 "(번호)" 제목까지 센다
        waits = [m for m in map(_GUIDE_WAIT.match, _until(_GUIDE_MARK, lines[k:])[0]) if m]
        span, ended = _until(_GUIDE_NEXT, lines[k:])
        rest = [] if ended else _until(_GUIDE_NEXT, following.split("\n"))[0]
        if len(waits) == 1 and "".join(span + rest).count("면책") == 1:
            out += [(n, _days_of(*waits[0].groups())) for n in names]
    return out


_LIST_OPEN = re.compile(r"^\s*(?:[○◯●※-]|[①-⑳]|\(\d+\)|\d\)|단\s*,)")                     # 새 문단을 여는 줄
_LIST_MID = re.compile(r"다\.\s*단,\s*[^\s]")                                               # 앞 문장 끝에 이어 적은 "단,"
_FROM_CONTRACT = r"계약(?:\(부활\(효력회복\)\))?일(?:로)?부터(?:그날을포함하여)?(\d+)(일|개월|년)이지난날의다음날"
_LIST_WAIT = re.compile(r"(?:특별약관)?의보장개시일은" + _FROM_CONTRACT)
_LIST_ABOVE = re.compile(r"^-위특별약관중암에대하여는" + _FROM_CONTRACT)                         # 바로 위 문단의 특약들에 걸리는 줄
_LIST_LEAD = re.compile(r"^(?:.*다\.단,|단,|[○◯])")
_LIST_PAGES = 3             # 문단 하나가 걸칠 수 있는 쪽 수


def list_waits(pages: Mapping[int, str]) -> list[tuple[str, int, tuple[int, ...]]]:
    """특약 이름을 쉼표로 늘어놓고 끝에 "… 특별약관의 보장개시일은 계약일로부터 N일이 지난날의 다음날"을 적은 문단의
    (특약명, 날수, 문단이 걸친 쪽들). 이름은 빈칸을 뗀 글이다(Layout.wait_lists. DB손해보험).

    - 문단은 "단,"이나 "○"에서 시작한다. 앞 문장 끝에 이어 적은 "…봅니다. 단, 가나진단비, …"도 "단,"부터 센다. 문단이 쪽을 넘으면 다음
      쪽의 첫 줄부터 잇는다.
    - 이름을 늘어놓은 문단 바로 아래의 "- 위 특별약관 중 암에 대하여는 계약일로부터 N일 …" 줄은 그 문단의 특약들에 걸린다.
    - 계약일부터 세는 날수만 받는다. 앞선 진단확정일부터 세는 보장개시일(재진단암)은 날수로 돌려주지 않는다.
    - "가나의 누수사고에 대한 보장개시일은 …"처럼 이름 뒤에 말이 더 붙은 것은 그 말까지 이름에 남아 어느 특약과도 같지 않다.
    """
    lines = [(n, l) for n in sorted(pages) for l in (pages[n] or "").replace("\x00", " ").split("\n")
             if l.strip() and not re.fullmatch(r"\s*-?\s*\d+\s*-?\s*", l)]
    starts = [i for i, (_, l) in enumerate(lines) if _LIST_OPEN.match(l) or _LIST_MID.search(l)]
    blocks: list[tuple[str, list[tuple[int, int]]]] = []         # (빈칸 뗀 글, [(이 줄까지의 글자 수, 쪽)])
    for i, end in zip(starts, [*starts[1:], len(lines)]):
        flat, spans = "", []
        for n, l in lines[i:end]:
            if n < lines[i][0] + _LIST_PAGES:
                flat += re.sub(r"\s", "", l)
                spans.append((len(flat), n))
        blocks.append((flat, spans))
    out = []
    for (flat, spans), (below, tail) in zip(blocks, [*blocks[1:], ("", [])]):
        lead, found, above = _LIST_LEAD.match(flat), _LIST_WAIT.search(flat), _LIST_ABOVE.match(below)
        if not lead or (not found and not above):
            continue
        if found:
            text, last = flat[lead.end():found.start()], next(n for end, n in spans if end >= found.end())
        else:
            found = above
            text, last = flat[lead.end():], next(n for end, n in tail if end >= above.end())
        if "보장개시일은" in text:              # 앞선 진단확정일부터 세는 문장이 먼저 나온다. 날수가 어느 이름의 것인지 정할 수 없다
            continue
        days = _days_of(found.group(1), found.group(2))
        out += [(name, days, tuple(range(spans[0][1], last + 1))) for name in _outer_commas(text)]
    return out


def _with_wait_lists(pages: Mapping[int, str], names: Iterable[str], layout: Any) -> dict[int, str]:
    """list_waits의 날수를 추출 단위의 특약명(names)과 짝지어, 그 문단이 걸친 쪽의 글자를 NotedPage로 바꾼 쪽 글자.

    문단의 이름이 "(비갱신형/갱신형)"으로 끝나면 두 이름으로 푼다(split_renewal). 빈칸만 빼고 같은 특약이나 Layout.wait_list_names에 적은
    짝만 짝짓고, 한 이름의 날수가 문단마다 다르면 받지 않는다.
    PDF의 글자 표에 없는 빈칸(NUL)은 모든 쪽에서 빈칸으로 바꾼다(보장개시일 이름과 쪽 글자를 대조할 때 어긋나지 않게).
    """
    known = {re.sub(r"\s", "", n) for n in names}
    pairs = {re.sub(r"\s", "", a): re.sub(r"\s", "", b) for a, b in layout.wait_list_names}
    found: dict[str, dict[int, set[int]]] = {}
    for listed, days, on in list_waits(pages):
        listed = pairs.get(listed, listed)
        for name in split_renewal(listed) or (listed,):
            if name in known:
                found.setdefault(name, {}).setdefault(days, set()).update(on)
    riders: dict[int, list[tuple[str, int]]] = {}
    for name, by_days in found.items():
        if len(by_days) == 1:
            for days, on in by_days.items():
                for n in on:
                    riders.setdefault(n, []).append((name, days))
    out = {}
    for n, text in pages.items():
        text = (text or "").replace("\x00", " ")
        mine = riders.get(n, [])
        out[n] = NotedPage.of(text, (), mine, [f"{a} {d}일면책" for a, d in mine]) if mine else text
    return out


def with_wait_notes(pages: Mapping[int, str], names: Iterable[str], layout: Any) -> dict[int, str]:
    """쌍점 각주와 특약별 안내의 면책 날수를 "<이름> N일면책" 줄로 그 쪽 글자 뒤에 붙인 쪽 글자(Layout.wait_notes. 다른 형식은 그대로).

    적재(scripts/load_reader_product.py)와 교차 검증(scripts/compare_readers.py)이 기계 검사에 주기 전에 쓴다. 이름은 빈칸을 떼어 적는다.
    names는 추출 단위의 특약 이름들이고, 안내의 특약명이 이 가운데 하나와 빈칸만 빼고 같을 때만 줄을 만든다. 각주나 안내가 있는 쪽은
    NotedPage로 돌려주어, 기계 검사가 이름 전체가 같은 날수만 받게 한다. 특약 이름을 늘어놓은 문단에 날수를 적는 형식(Layout.wait_lists.
    DB손해보험)은 _with_wait_lists가 같은 모양으로 붙인다.
    """
    if getattr(layout, "wait_lists", False):
        return _with_wait_lists(pages, names, layout)
    if not getattr(layout, "wait_notes", False):
        return dict(pages)
    known = {re.sub(r"\s", "", n) for n in names}
    out = {}
    for page, text in pages.items():
        foot = _foot_waits((text or "").split("\n"))
        riders = [(n, d) for n, d in guide_waits(text or "", pages.get(page + 1) or "") if n in known]
        added = dict.fromkeys(f"{n} {d}일면책" for n, d in [(n, d) for n, d, colon in foot if colon] + riders)
        out[page] = NotedPage.of(text, [x[:2] for x in foot], riders, added) if foot or riders else text
    return out


# ---------------------------------------------------------------------------
# 표 아래 풀이와 특약별 면책기간 표(Layout.wait_marks. NH농협손해보험)
# ---------------------------------------------------------------------------
# 급부 표의 지급사유는 "암보장개시일 이후"나 이름 없는 "보장개시일 이후"만 적고, 날수는 급부 표 아래의 "** 암보장개시일 : …" 풀이와
# 지급제한 절의 "이 상품의 보장별 보험금 감액지급 및 면책기간" 표에 있다. 표는 쪽마다 머리행이 다시 나오고, 쪽을 넘는 면책기간 칸은 다음
# 쪽에서 비어 있다. 간편심사 요약서의 표는 특약 이름을 "(비갱신형/갱신형)가나진단비(간편가입)"처럼 형태 표시를 묶고 유형 숫자를 떼어 적는다.

_STAR_WAIT = re.compile(r"^\*{1,2}(암보장개시일)[:：]암\([^()]*제외\)의경우계약일을포함하여(\d+)(일|개월|년)이지난날의다음날로하")
_PAIR_MARK = re.compile(r"\(\s*비갱신형\s*/\s*갱신형\s*\)")
_SIMPLE_TAG = re.compile(r"\(\s*\d{3}\s*간편가입\s*\)")


class ExactPage(NotedPage):
    """표 아래 풀이나 특약별 면책기간 표가 있는 쪽 글자(with_wait_marks). 기계 검사(reader_rows.wait_days_on_page)는 이 쪽에서 코드가
    칸 단위로 읽은 날수(starts, riders)만 받고, 쪽 글자에서 이름 옆의 날수를 찾지 않는다. 병합된 면책기간 칸은 글자로 풀면 다른 특약의
    이름 옆에 놓이기 때문이다. 보장개시일 이름은 그 세부보장의 글자에 있을 때만 근거로 본다(reader_rows._check_wait)."""
    exact = True


def star_waits(text: str) -> list[tuple[str, int]]:
    """급부 표 아래의 "** 암보장개시일 : 암(… 제외)의 경우 계약일을 포함하여 N일이 지난날의 다음날로 하며, …" 풀이의 (이름, 날수)."""
    lines, out = text.split("\n"), []
    for i, line in enumerate(lines):
        found = _STAR_WAIT.match(re.sub(r"\s", "", line + (lines[i + 1] if i + 1 < len(lines) else "")))
        if found:
            out.append((found.group(1), _days_of(found.group(2), found.group(3))))
    return out


def fill_continued(rows: Sequence[WaitRow]) -> list[WaitRow]:
    """쪽을 넘는 면책기간 칸을 채운다. 쪽의 첫 행부터 이어지는, 면책기간 칸과 대상 칸이 모두 빈 행은 바로 앞 쪽 마지막 이름 칸의 행들(대상마다
    하나)을 물려받는다. 이 표는 면책이 없으면 "-"를 적으므로 빈 칸은 앞 쪽의 칸이 이어진 것이다. 쪽 가운데의 빈 칸은 채우지 않는다."""
    out: list[WaitRow] = []
    last: list[WaitRow] = []            # 앞 행의 이름 칸이 가진 행들
    carried: list[WaitRow] = []         # 이 쪽 위쪽의 빈 행이 물려받을 행들
    page = None
    for row in rows:
        if row.page != page:
            carried = last if page is not None and row.page == page + 1 else []
            page = row.page
        if carried and not squash(row.wait) and not squash(row.detail):
            made = [replace(r, page=row.page, part=row.part, names_text=row.names_text) for r in carried]
        else:
            carried, made = [], [row]
        same = bool(last) and (last[0].page, last[0].names_text) == (row.page, row.names_text)
        last = last + made if same else made
        out += made
    return out


WAIT_PAIR_KEY = "면책표특약명짝"    # 대상 설정의 상품 항목: [{"요약서특약명", "면책표특약명", "근거"}]


def wait_pairs(product: Mapping[str, Any]) -> dict[str, str]:
    """대상 설정 상품 항목의 면책표특약명짝: {급부 표의 특약명: 특약별 면책기간 표의 특약명}. 적재와 교차 검증이 함께 쓴다."""
    return {x["요약서특약명"]: x["면책표특약명"] for x in product.get(WAIT_PAIR_KEY) or []}


def marked_waits(rows: Iterable[WaitRow], units: Iterable[tuple[str, int]], pairs: Mapping[str, str] | None = None) -> dict[int, list[tuple[str, int]]]:
    """면책기간 표에서 쪽마다 (특약 이름, 날수)를 찾는다. units는 추출 단위의 (특약 이름, 세부보장 수)다.

    - 표의 "(비갱신형/갱신형)가나"는 "가나"와 "갱신형 가나" 둘이고, "(간편가입)"은 "(325간편가입)"처럼 유형 숫자가 있는 이름과 같다.
    - pairs는 두 표가 이름을 다르게 적은 특약의 {급부 표의 이름: 면책기간 표의 이름}(대상 설정의 면책표특약명짝)이다.
    - 대상 칸이 있는 행(암과 유사암의 날수가 다름)은 세부보장이 하나인 특약만 받는다. 세부보장이 대상마다 나뉜 특약은 이름으로 어느
      세부보장의 날수인지 알 수 없다(그 세부보장의 날수는 급부 표 아래 풀이에서 대조한다).
    - 한 이름에 0이 아닌 날수가 둘 이상이면 기계 검사가 받지 않는다. 감액기간 칸은 읽지 않는다.
    """
    renamed = {squash(a): b for a, b in (pairs or {}).items()}
    named: dict[str, list[tuple[str, int]]] = {}
    for name, covers in units:
        named.setdefault(squash(_SIMPLE_TAG.sub("(간편가입)", renamed.get(squash(name), name))), []).append((name, covers))
    out: dict[int, list[tuple[str, int]]] = {}
    for row in rows:
        days = sorted({d for d in row.days or () if d})
        texts = [_PAIR_MARK.sub(mark, row.names_text) for mark in ("", "갱신형")] if _PAIR_MARK.search(row.names_text) else [row.names_text]
        for text in texts if days else ():
            for key in wait_name_spans(text, named, atoms=False):
                for name, covers in named[key]:
                    if covers > 1 and squash(row.detail):
                        continue
                    found = out.setdefault(row.page, [])
                    found += [(name, d) for d in days if (name, d) not in found]
    return out


def with_wait_marks(pdf: Path | str | bytes | None, pages: Mapping[int, str], pieces: Iterable[Any], layout: Any,
                    pairs: Mapping[str, str] | None = None) -> dict[int, str]:
    """급부 표 아래 풀이와 특약별 면책기간 표의 날수를 붙인 쪽 글자(Layout.wait_marks. 다른 형식은 그대로).

    적재(scripts/load_reader_product.py)와 교차 검증(scripts/compare_readers.py)이 기계 검사에 주기 전에 쓴다. pieces는 추출 단위
    (reader_rows.PieceView)들이다. pdf가 None이면 표를 읽지 않고 풀이만 붙인다. 표의 특약 이름이 있는 쪽이 근거 쪽이다(면책기간 칸이
    앞 쪽에서 이어져도 이름이 적힌 쪽). pairs의 급부 표 이름이 추출 단위에 없으면 ValueError다."""
    if not getattr(layout, "wait_marks", False):
        return dict(pages)
    units = [(n, len(p.covers)) for p in pieces for n in (p.names or (p.title,))]
    missing = {squash(a) for a in pairs or {}} - {squash(n) for n, _ in units}
    if missing:
        raise ValueError(f"면책표특약명짝의 이름이 추출 단위에 없음: {', '.join(sorted(missing))}")
    rows = fill_continued(wait_table(pdf, dict(pages))) if pdf is not None else []
    riders = marked_waits(rows, units, pairs)
    tables = {r.page for r in rows}
    out = {}
    for page, text in pages.items():
        starts = star_waits(text or "")
        mine = [(re.sub(r"\s", "", n), d) for n, d in riders.get(page, ())]
        added = dict.fromkeys(f"{n} {d}일면책" for n, d in starts + mine)
        out[page] = ExactPage.of(text, starts, mine, added) if starts or page in tables else text
    return out
