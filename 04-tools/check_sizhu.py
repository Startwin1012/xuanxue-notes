"""四柱与流月切换点校核（八字口径：以节气定月）。

用法：
  # 四柱（时间按真太阳时直接取干支）
  python3 check_sizhu.py --date 1999-10-12 --time 11:49

  # 流月切换点（列出指定月份内的节气边界，用于确认流月干支）
  python3 check_sizhu.py --month-boundaries 2026-11 2026-12
"""

from __future__ import annotations

import argparse
from datetime import datetime, timedelta

from lunar_python import Solar

# 十二「节」：只有这 12 个节气换月柱，其余为中气
JIE_NAMES = [
    "小寒",
    "立春",
    "惊蛰",
    "清明",
    "立夏",
    "芒种",
    "小暑",
    "立秋",
    "白露",
    "寒露",
    "立冬",
    "大雪",
]


def print_sizhu(date: str, time: str) -> None:
    hour, minute = (int(part) for part in time.split(":"))
    year, month, day = (int(part) for part in date.split("-"))
    lunar = Solar.fromYmdHms(year, month, day, hour, minute, 0).getLunar()
    print(f"农历   : {lunar.toString()}")
    print(
        "四柱   : "
        f"{lunar.getYearInGanZhi()} {lunar.getMonthInGanZhiExact()} "
        f"{lunar.getDayInGanZhiExact()} {lunar.getTimeInGanZhi()}"
    )


def print_month_boundaries(months: list[str]) -> None:
    for item in months:
        year, month = (int(part) for part in item.split("-"))
        cursor = datetime(year, month, 1, 0, 0)
        end = datetime(year + (month == 12), month % 12 + 1, 1, 0, 0)
        seen: set[str] = set()
        while cursor < end:
            jieqi = (
                Solar.fromYmd(cursor.year, cursor.month, cursor.day)
                .getLunar()
                .getPrevJieQi(True)
            )
            name = jieqi.getName()
            moment = jieqi.getSolar()
            key = f"{name}{moment.toYmdHms()}"
            if name in JIE_NAMES and key not in seen:
                seen.add(key)
                lunar = Solar.fromYmdHms(
                    moment.getYear(),
                    moment.getMonth(),
                    moment.getDay(),
                    moment.getHour(),
                    moment.getMinute(),
                    moment.getSecond(),
                ).getLunar()
                print(
                    f"{moment.toYmdHms()}  {name}  → 月柱 "
                    f"{lunar.getMonthInGanZhiExact()}（{moment.toYmd()} 起换月）"
                )
            cursor += timedelta(days=1)


def main() -> None:
    parser = argparse.ArgumentParser(description="四柱 / 流月边界")
    parser.add_argument("--date")
    parser.add_argument("--time")
    parser.add_argument("--month-boundaries", nargs="+", metavar="YYYY-MM")
    args = parser.parse_args()

    if args.month_boundaries:
        print_month_boundaries(args.month_boundaries)
        return
    if not args.date or not args.time:
        parser.error("需要 --date 与 --time，或 --month-boundaries")
    print_sizhu(args.date, args.time)


if __name__ == "__main__":
    main()
