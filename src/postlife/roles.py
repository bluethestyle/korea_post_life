"""상품 종형의 비교역할구분(sys_상품종형) 값과 판별을 한 곳에 모은다.

- 정밀비교: 급부와 가입조건을 모두 모아 담보 비교에 쓰는 종형.
- 인수기준비교: 인수기준(고지 질문과 주계약 가입나이, 가입한도)만 모은 종형. 급부를 뽑지 않고 담보 비교와 대표 종형에 쓰지 않는다.
  옛 값 "관문전용"을 실무 용어에 맞게 바꾼 값이다(2026-11-24 사용자 승인, docs/progress.md 의 같은 날 오후 기록).
- 직전개정시연: 판매를 마친 직전 개정 상품. 개정 전후 비교에만 쓴다.

새 값과 옛 값은 같은 뜻이다. 코드는 두 값을 모두 받고(is_gate_only), 허용 값 집합(validate.ALLOWED)에도 둘 다 둔다.
옛 값을 빼지 않는 까닭: 대상 설정(data/targets/*.json)과 행 패키지(data/backfill_rows/*)에 옛 값이 남아 있고, 행 패키지는 대상
설정의 sha256 을 대조하므로 대상 설정의 값만 고치면 패키지를 모두 다시 만들어야 한다.

다시 적재할 때: 행 패키지 적재(extract.yml rows_in)와 제미나이 배치의 종형 행 쓰기(job.run)는 대상 설정에서 만든 종형 행으로
시트의 sys_상품종형 행을 통째로 바꾸므로, 시트의 값이 옛 값으로 돌아간다. 쓰는 길에서 값을 바꾸지 않고, 다시 적재한 뒤에 값
이전 결정 파일(data/decisions/cell_fixes_20261214_role.jsonl)을 apply-cell-fixes 로 다시 실행한다(이미 새 값인 셀은 건너뛴다).
값이 돌아가 있는 동안에도 화면 자료는 같은 결과를 낸다(두 값을 같은 뜻으로 받으므로).
"""
from __future__ import annotations

from typing import Any

PRECISE = "정밀비교"
GATE = "인수기준비교"          # 인수기준만 모은 종형의 새 값
GATE_LEGACY = "관문전용"       # 같은 뜻의 옛 값. 대상 설정과 행 패키지, 옛 주간 마감 자료에 남아 있다
PREVIOUS = "직전개정시연"
GATE_VALUES: tuple[str, ...] = (GATE, GATE_LEGACY)
ALLOWED: frozenset[str] = frozenset({PRECISE, GATE, GATE_LEGACY, PREVIOUS})


def is_gate_only(role: Any) -> bool:
    """인수기준만 모은 종형의 값인지(새 값과 옛 값 모두 참)."""
    return role in GATE_VALUES


def normalize(role: Any) -> Any:
    """옛 값을 새 값으로 바꾼다. 다른 값은 그대로 둔다. 값을 비교하는 검사에서 두 값을 같은 값으로 볼 때 쓴다."""
    return GATE if role == GATE_LEGACY else role


def as_legacy(role: Any) -> Any:
    """새 값을 옛 값으로 바꾼다. 다른 값은 그대로 둔다. 옛 값을 열쇠로 고정한 자료(발표 사실 자료의 비교역할구분별 집계)가
    시트의 값을 옮긴 뒤에도 같은 열쇠로 세게 할 때 쓴다."""
    return GATE_LEGACY if role == GATE else role
