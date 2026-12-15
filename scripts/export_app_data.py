"""사본으로 시안 4(proto_src/console4)가 읽는 화면 자료를 한 번에 다시 만든다(src/postlife/site/console4.py).

쓰기: python scripts/export_app_data.py [--snapshot data/snapshot] [--out proto_src/console4]
      그다음 python proto_src/console4/build.py 로 한 파일(site/proto/console4.html)로 합친다.

만드는 파일(모두 같은 사본, 같은 자료 시각)
- sales.json   영업 인사이트(sales.export)
- combo.json, gate.json   가입 관문 탭의 구성 예시와 관문 나무. 줄인 꼴을 tab3.js 의 자료 줄(9번 줄의 두 표식 사이)에 넣는다
- cover.json   담보 비교 탭과 관계 그림의 자료. tab4.js = "const CV = " + cover.json + ";" + tab4.src.js
- d.json       const D (lineup.export, 간편 세 등급 x 화면에 올린 회사의 비교 자료)
- tab3.js, tab4.js   위 자료를 실은 탭 코드. 손으로 쓴 코드(tab3.js 의 표식 밖, tab4.src.js)는 proto_src/console4 에서 읽고 고치지 않는다

--out 을 다른 폴더로 주면 거기에 일곱 파일을 쓰고 proto_src/console4 는 건드리지 않는다(견주어 볼 때).
화면에는 config.SCREEN_ORGS 의 회사만 싣는다(src/postlife/site/orgs.py 가 사본을 읽는 자리에서 거른다). --orgs 로 바꾼다
(all 은 사본의 모든 회사, EPOST,HANWHALIFE,SAMSUNGFIRE,MERITZ 처럼 쉼표로 이으면 그 회사들). 기본과 다른 묶음은
proto_src/console4 에 쓰지 않는다(커밋되는 자료다). 시험용 자료는 --out out/console4_all 처럼 다른 폴더에 쓰고,
합칠 때는 python proto_src/console4/build.py out/console4_all.html --src <그 폴더> 로 합친다(손으로 쓴 코드도 그 폴더에 있어야
하므로 proto_src/console4 를 그 폴더에 먼저 복사한다. scripts/dev/build_console4_synthetic.py 의 작업 폴더와 같은 방식).
표준담보도 화면에 싣는 범위(config.SCREEN_GROUPS, config.SCREEN_TYPES) 안의 것만 싣는다(src/postlife/site/scope.py). --scope all 은
사전의 모든 담보를 싣고(넓힌 화면을 미리 만들어 볼 때), 회사와 같은 규칙으로 proto_src/console4 에 쓰지 않는다.
우체국 상해보험 상품을 기준 종형으로 올릴지는 config.SCREEN_INJURY_BASES(기본 끔)이고 --injury-bases on 으로 켠 자료를 만든다
(src/postlife/site/screen.py 의 injury_on). 기본과 다른 값도 회사와 같은 규칙으로 proto_src/console4 에 쓰지 않는다.
모델 호출, 시트 쓰기는 하지 않는다. 사본은 읽기만 한다.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from postlife.site import console4  # noqa: E402
from postlife.site import orgs as site_orgs  # noqa: E402
from postlife.site import scope as site_scope  # noqa: E402
from postlife.site import screen as site_screen  # noqa: E402
from postlife.site.model import load  # noqa: E402

SRC = ROOT / "proto_src" / "console4"


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--snapshot", type=Path, default=ROOT / "data" / "snapshot", help="사본 폴더")
    p.add_argument("--out", type=Path, default=SRC, help="쓸 폴더(기본 proto_src/console4)")
    site_orgs.add_argument(p)
    site_scope.add_argument(p)
    site_screen.add_injury_argument(p)
    args = p.parse_args()
    try:
        picked = site_orgs.parse(args.orgs)
        span = site_scope.parse(args.scope)
        injury = site_screen.parse_injury(args.injury_bases)
    except ValueError as e:
        p.error(str(e))
    if not site_orgs.is_default(picked) and args.out.resolve() == SRC.resolve():
        print(f"기본과 다른 회사 묶음({site_orgs.describe(picked)})의 자료는 proto_src/console4 에 쓰지 않는다(커밋되는 자료다). "
              "--out out/console4_test 처럼 다른 폴더를 준다")
        return 1
    if not site_scope.is_default(span) and args.out.resolve() == SRC.resolve():
        print(f"기본과 다른 화면 범위({site_scope.describe(span)})의 자료는 proto_src/console4 에 쓰지 않는다(커밋되는 자료다). "
              "--out out/console4_test 처럼 다른 폴더를 준다")
        return 1

    if not site_screen.injury_is_default(injury) and args.out.resolve() == SRC.resolve():
        print(f"기본과 다른 기준 종형 설정({site_screen.describe_injury(injury)})의 자료는 proto_src/console4 에 쓰지 않는다"
              "(커밋되는 자료다). --out out/console4_test 처럼 다른 폴더를 준다")
        return 1

    data = load(args.snapshot, picked, span, injury)
    texts = console4.export_texts(data, SRC)
    before = {n: (args.out / n).read_text(encoding="utf-8") if (args.out / n).exists() else None for n in console4.FILES}
    console4.write_texts(texts, args.out)
    for name in console4.FILES:
        size = len(texts[name].encode("utf-8"))
        state = "새 파일" if before[name] is None else ("같음" if before[name] == texts[name] else "바뀜")
        print(f"{args.out / name}: {size:,}바이트 ({state})")
    sales = json.loads(texts["sales.json"])
    d = json.loads(texts["d.json"])
    print(f"화면에 올린 회사: {site_orgs.describe(picked)}")
    print(f"화면에 싣는 범위: {site_scope.describe(span)}")
    print(f"기준 종형 설정: {site_screen.describe_injury(injury)}")
    print(f"자료 시각 {data.meta.get('snapshot_at')}, 기준 종형 {len(sales['기준종형'])}개, 포인트 {len(sales['포인트'])}개, "
          f"D 종형 {len(d['variants'])}개")
    if args.out.resolve() == SRC.resolve():
        print("다음: python proto_src/console4/build.py")
    return 0


if __name__ == "__main__":
    sys.exit(main())
