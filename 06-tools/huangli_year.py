"""2027 年通书黄历（宜忌）表 — lunar_python 1.4.9。

用法（从本仓库根目录）:
    python3 06-tools/huangli_year.py --out 07-forecast/data

输出:
    huangli_2027.json  2027-01-01..2027-12-31 每天:
        date, ganzhi(日柱), yi[前 8], ji[前 8], jiTotal(原始条数), chong, chongShengXiao,
        sha, xiu, xiuLuck

声明: 通书宜忌属民俗，非科学。仅用于「关键日宜忌表」的文本生成，不作行为依据。
"""

from __future__ import annotations

import argparse
import json
from datetime import date, timedelta
from pathlib import Path

from lunar_python import Solar

YEAR = 2027
MAX_ITEMS = 8


def day_row(d: date) -> dict:
    solar = Solar.fromYmd(d.year, d.month, d.day)
    lunar = solar.getLunar()
    yi_all = lunar.getDayYi()
    ji_all = lunar.getDayJi()
    return {
        "date": d.isoformat(),
        "ganzhi": lunar.getDayInGanZhi(),
        "yi": yi_all[:MAX_ITEMS],
        "ji": ji_all[:MAX_ITEMS],
        "jiTotal": len(ji_all),
        "chong": lunar.getDayChong(),
        "chongShengXiao": lunar.getDayChongShengXiao(),
        "sha": lunar.getDaySha(),
        "xiu": lunar.getXiu(),
        "xiuLuck": lunar.getXiuLuck(),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="2027 年通书黄历宜忌")
    parser.add_argument(
        "--out",
        default=str(Path(__file__).resolve().parent.parent / "07-forecast" / "data"),
    )
    args = parser.parse_args()
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    days = []
    cur = date(YEAR, 1, 1)
    end = date(YEAR, 12, 31)
    while cur <= end:
        days.append(day_row(cur))
        cur += timedelta(days=1)

    payload = {
        "year": YEAR,
        "disclaimer": "通书宜忌属民俗，非科学；仅作「关键日宜忌表」文本参考，不构成行为建议。",
        "source": "lunar_python 1.4.9 Lunar.getDayYi()/getDayJi()/getDayChong()/getDaySha()",
        "itemCap": MAX_ITEMS,
        "dayCount": len(days),
        "days": days,
    }
    p = out_dir / "huangli_2027.json"
    p.write_text(
        json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8"
    )
    size = p.stat().st_size
    print(f"wrote {p} ({size} bytes, {len(days)} days)")
    # 自检
    first = days[0]
    print(
        f"self-check 2027-01-01: {first['ganzhi']} chong={first['chong']} "
        f"sha={first['sha']} yi={first['yi'][:3]} ji={first['ji'][:3]}"
    )
    assert first["date"] == "2027-01-01"
    assert days[-1]["date"] == "2027-12-31"
    print("self-check PASS")


if __name__ == "__main__":
    main()
