"""data/snapshot의 사본으로 초기 버전의 판단 화면(site/v1/index.html, 공개 주소 /v1/)을 만든다.

지금 시연하는 분석 화면은 proto_src/console4/ 에서 만든다. 루트 site/index.html 은 분석 화면, 발표 덱, 관계 그래프 화면,
이 초기 버전으로 가는 안내 화면이고 손으로 쓴 파일이다.

    python scripts/build_site.py
    python scripts/build_site.py --snapshot data/snapshot --out site/v1/index.html
    python scripts/build_site.py --previous <지난주 사본 폴더>
    python scripts/build_site.py --orgs all --out out/site_all.html      # 사본의 모든 회사를 실은 시험용 화면
    python scripts/build_site.py --scope all --out out/site_scope_all.html   # 사전의 모든 표준담보를 실은 시험용 화면

만든 파일은 하나뿐이고, 인터넷 없이 파일을 바로 열어도 동작한다.
화면에는 config.SCREEN_ORGS의 회사만 싣는다(src/postlife/site/orgs.py가 사본을 읽는 자리에서 거른다). --orgs로 바꿀 수 있지만
(all 또는 EPOST,HANWHALIFE,SAMSUNGFIRE,MERITZ처럼 쉼표로 잇는다) 기본과 다른 묶음은 site/ 아래에 쓰지 않는다(공개 배포되고
커밋되는 화면이다). 시험용 화면은 out/ 처럼 저장소에 올리지 않는 곳에 쓴다.
표준담보도 화면에 싣는 범위(config.SCREEN_GROUPS, config.SCREEN_TYPES) 안의 것만 싣는다(src/postlife/site/scope.py). --scope all 은
사전의 모든 담보를 싣고, 회사와 같은 규칙으로 site/ 아래에 쓰지 않는다.

--previous를 주면 화면 1에 대표 조건에서 우열 표시가 바뀐 표준담보를 싣는다(주지 않으면 그 묶음은 비교하지 않았다고 적는다).
해설 글(data/site_text/commentary.json)에서 검사에 걸려 버린 글은 "경고:"로 적는다.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from postlife.site import orgs as site_orgs  # noqa: E402
from postlife.site import scope as site_scope  # noqa: E402
from postlife.site.build import build_site  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="사본 자료로 판단 화면 HTML을 만든다")
    parser.add_argument("--snapshot", type=Path, default=ROOT / "data" / "snapshot")
    parser.add_argument("--out", type=Path, default=ROOT / "site" / "v1" / "index.html")
    parser.add_argument("--previous", type=Path, default=None, help="지난주 사본 폴더(data/snapshot과 같은 꼴)")
    site_orgs.add_argument(parser)
    site_scope.add_argument(parser)
    args = parser.parse_args()
    try:
        picked = site_orgs.parse(args.orgs)
        span = site_scope.parse(args.scope)
    except ValueError as e:
        parser.error(str(e))
    site = (ROOT / "site").resolve()
    out = args.out.resolve()
    if not site_orgs.is_default(picked) and (out == site or site in out.parents):
        print(f"기본과 다른 회사 묶음({site_orgs.describe(picked)})의 화면은 site/ 아래에 쓰지 않는다: {args.out}. "
              "--out out/site_test.html 처럼 저장소 밖이나 out/ 에 쓴다")
        return 1
    if not site_scope.is_default(span) and (out == site or site in out.parents):
        print(f"기본과 다른 화면 범위({site_scope.describe(span)})의 화면은 site/ 아래에 쓰지 않는다: {args.out}. "
              "--out out/site_test.html 처럼 저장소 밖이나 out/ 에 쓴다")
        return 1
    info = build_site(args.snapshot, args.out, previous_dir=args.previous, orgs=picked, scope=span)
    print(f"만든 파일: {info['out']} ({info['bytes'] / 1024:.0f} KB)")
    print(f"화면에 올린 회사: {site_orgs.describe(picked)}")
    print(f"화면에 싣는 범위: {site_scope.describe(span)}")
    print(f"자료 기준 시각: {info['snapshot_at']} · 종형 {info['variants']}개 · 급부 {info['benefits']}줄 · 작업 기록 {info['logs']}건")
    if info["previous_at"]:
        print(f"지난주 사본: {args.previous} (자료 기준 시각 {info['previous_at']})")
    else:
        print("지난주 사본: 없음 (대표 조건의 우열 변화는 비교하지 않음)")
    for warning in info["warnings"]:
        print(f"경고: {warning}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
