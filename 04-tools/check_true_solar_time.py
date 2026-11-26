"""真太阳时校核：北京时 → 真太阳时，并判断时辰。

真太阳时 = 北京时 + 经度修正 + 均时差
  经度修正 = (出生经度 - 120°) × 4 分钟
  均时差   = 太阳赤经与平太阳黄经的偏差（用 Swiss Ephemeris 算）

用法：
  python3 check_true_solar_time.py --date 1999-10-12 --time 12:10 \
      --lon 111.66 --lat 40.83 --offset 8
"""

from __future__ import annotations

import argparse
import math
from datetime import datetime, timedelta

import swisseph as swe

SHICHEN = ["子", "丑", "寅", "卯", "辰", "巳", "午", "未", "申", "酉", "戌", "亥"]
HALF_CIRCLE = 180


def true_solar_time(
    local: datetime, lon: float, utc_offset_hours: float
) -> tuple[datetime, float, float]:
    utc = local - timedelta(hours=utc_offset_hours)
    jd = swe.julday(
        utc.year,
        utc.month,
        utc.day,
        utc.hour + utc.minute / 60 + utc.second / 3600,
    )
    sun_lon = swe.calc_ut(jd, swe.SUN)[0][0]
    eps = math.radians(swe.calc_ut(jd, swe.ECL_NUT)[0][0])
    lam = math.radians(sun_lon)
    ra = math.degrees(math.atan2(math.cos(eps) * math.sin(lam), math.cos(lam))) % 360
    days_since_j2000 = jd - 2451545.0
    mean_lon = (280.460 + 0.9856474 * days_since_j2000) % 360
    eot_deg = (mean_lon - ra + HALF_CIRCLE) % 360 - HALF_CIRCLE
    eot_min = eot_deg * 4
    lon_min = (lon - 120) * 4
    return local + timedelta(minutes=lon_min + eot_min), lon_min, eot_min


def shichen_index(moment: datetime) -> int:
    """子时 23:00–01:00 归子（早子时），其余按 2 小时一档。"""
    hour = moment.hour
    return ((hour + 1) % 24) // 2


def shichen_window(index: int) -> tuple[int, int]:
    start = (index * 2 - 1) % 24
    return start, (start + 2) % 24


def main() -> None:
    parser = argparse.ArgumentParser(description="北京时 → 真太阳时")
    parser.add_argument("--date", required=True, help="YYYY-MM-DD")
    parser.add_argument("--time", required=True, help="HH:MM")
    parser.add_argument("--lon", required=True, type=float, help="出生地经度，东经为正")
    parser.add_argument("--lat", required=True, type=float, help="出生地纬度（记录用）")
    parser.add_argument(
        "--offset", default=8.0, type=float, help="出生时区（北京时 8）"
    )
    args = parser.parse_args()

    local = datetime.strptime(f"{args.date} {args.time}", "%Y-%m-%d %H:%M")
    solar, lon_min, eot_min = true_solar_time(local, args.lon, args.offset)
    idx = shichen_index(solar)
    start, end = shichen_window(idx)

    margin_start = (
        solar - solar.replace(hour=start, minute=0, second=0)
    ).total_seconds() / 60
    margin_end = 120 - margin_start

    print(f"北京时      : {local:%Y-%m-%d %H:%M}")
    print(f"经度修正    : {lon_min:+.2f} 分（经度 {args.lon}°）")
    print(f"均时差      : {eot_min:+.2f} 分")
    print(f"真太阳时    : {solar:%Y-%m-%d %H:%M:%S}")
    print(f"时辰        : {SHICHEN[idx]}时（{start:02d}:00–{end:02d}:00）")
    print(f"边界余量    : 起 {margin_start:.1f} 分 / 终 {margin_end:.1f} 分")
    if min(margin_start, margin_end) < 30:
        print("警告        : 距时辰边界 < 30 分，换口径可能改时辰，结论需附敏感性说明")


if __name__ == "__main__":
    main()
