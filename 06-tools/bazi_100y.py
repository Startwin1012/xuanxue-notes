"""八字百年推算引擎（lunar_python 1.4.9）。

用法（从本仓库根目录）:
    python3 06-tools/bazi_100y.py --out 07-forecast/data

输出:
    bazi_yearly_2027_2126.json   100 个流年干支 + 十神 + 与原局/大运地支的冲合刑害
    bazi_dayun.json              大运 + 起运 + 两套排法（经典逆排为主，任务书顺排备查）
    solar_terms_2027.json        2027 年 12 个「节」的精确北京时间（北京时间 = UTC+8，lunar_python
                                 节气时刻本身即北京时间）
    bazi_monthly_2027.json       2027 年 12 个八字流月（以节气「节」换月）

口径说明:
    - 四柱: 1999-10-12 11:49:58 真太阳时（呼和浩特经度+均时差校正）→ 己卯 甲戌 丁酉 丙午
    - 日主 丁火。
    - **大运方向（与任务书不一致，已核对）**: 年柱 己卯，年干「己」是阴干 → 阴年男命按经典口诀
      「阳男阴女顺排、阴男阳女逆排」应为【逆排】: 月柱甲戌 逆数 → 癸酉、壬申、辛未、庚午、己巳…
      lunar_python getYun(1)（文档: 1男 0女）实测正是逆排 癸酉…，起运取「出生 − 前一节寒露」。
      任务书写「阳年男命顺排：乙亥、丙子、丁丑…」把年干错当阳干；本脚本以经典逆排为
      `steps`（主口径），另存 `alternateForwardOrder`（任务书要求的顺排）供对照。
    - 大运起运: 逆排 → 出生 1999-10-12 11:49 减 前一节 寒露 1999-10-09 01:48:21
      = 3 天 10 时 00 分 39 秒 → 3 天=1 年、1 天=4 月、1 时辰=10 天 → 1 年 1 月 20 天
      （lunar_python getYun(1,1)= 1年1月20天 起运 2000-12-02; sect=2 分钟法同）。
    - 流年以立春为界: 用 lunar_python getYearInGanZhiExact()（立春交接时刻精确到秒）
"""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timedelta
from pathlib import Path

from lunar_python import Solar
from lunar_python.util import LunarUtil

BIRTH_DATE = (1999, 10, 12)
BIRTH_TIME = (11, 49, 0)  # 真太阳时 11:49:58 取分
DAY_MASTER = "丁"

STEMS = "甲乙丙丁戊己庚辛壬癸"
BRANCHES = "子丑寅卯辰巳午未申酉戌亥"

# 原局（己卯 甲戌 丁酉 丙午）
NATAL_STEMS = ["己", "甲", "丁", "丙"]
NATAL_BRANCHES = ["卯", "戌", "酉", "午"]
NATAL_PILLAR_NAMES = ["年柱", "月柱", "日柱", "时柱"]

BRANCH_ELEMENT = dict(LunarUtil.WU_XING_ZHI)
STEM_ELEMENT = dict(LunarUtil.WU_XING_GAN)


def ten_god(stem: str, day_master: str = DAY_MASTER) -> str:
    """以 day_master 为日主，求 stem 的十神。"""
    return LunarUtil.SHI_SHEN[day_master + stem]


# 规范写法（按古籍习惯顺序），键为 frozenset
BRANCH_CLASH_NAME = {
    frozenset(("子", "午")): "子午冲",
    frozenset(("丑", "未")): "丑未冲",
    frozenset(("寅", "申")): "寅申冲",
    frozenset(("卯", "酉")): "卯酉冲",
    frozenset(("辰", "戌")): "辰戌冲",
    frozenset(("巳", "亥")): "巳亥冲",
}
BRANCH_SIX_HE_NAME = {
    frozenset(("子", "丑")): "子丑合化土",
    frozenset(("寅", "亥")): "寅亥合化木",
    frozenset(("卯", "戌")): "卯戌合化火",
    frozenset(("辰", "酉")): "辰酉合化金",
    frozenset(("巳", "申")): "巳申合化水",
    frozenset(("午", "未")): "午未合化土",
}
BRANCH_XING_NAME = {
    frozenset(("子", "卯")): "子卯刑",
    frozenset(("寅", "巳")): "寅巳刑",
    frozenset(("巳", "申")): "巳申刑",
    frozenset(("申", "寅")): "申寅刑",
    frozenset(("丑", "戌")): "丑戌刑",
    frozenset(("戌", "未")): "戌未刑",
    frozenset(("未", "丑")): "未丑刑",
}
BRANCH_HAI_NAME = {
    frozenset(("子", "未")): "子未害",
    frozenset(("丑", "午")): "丑午害",
    frozenset(("寅", "巳")): "寅巳害",
    frozenset(("卯", "辰")): "卯辰害",
    frozenset(("申", "亥")): "申亥害",
    frozenset(("酉", "戌")): "酉戌害",
}
BRANCH_HALF_HE_NAME = {
    frozenset(("申", "子")): "申子半合水",
    frozenset(("子", "辰")): "子辰半合水",
    frozenset(("亥", "卯")): "亥卯半合木",
    frozenset(("卯", "未")): "卯未半合木",
    frozenset(("寅", "午")): "寅午半合火",
    frozenset(("午", "戌")): "午戌半合火",
    frozenset(("巳", "酉")): "巳酉半合金",
    frozenset(("酉", "丑")): "酉丑半合金",
}
STEM_HE_NAME = {
    frozenset(("甲", "己")): "甲己合化土",
    frozenset(("乙", "庚")): "乙庚合化金",
    frozenset(("丙", "辛")): "丙辛合化水",
    frozenset(("丁", "壬")): "丁壬合化木",
    frozenset(("戊", "癸")): "戊癸合化火",
}
STEM_CLASH_NAME = {
    frozenset(("甲", "庚")): "甲庚冲",
    frozenset(("乙", "辛")): "乙辛冲",
    frozenset(("丙", "壬")): "丙壬冲",
    frozenset(("丁", "癸")): "丁癸冲",
}
SELF_XING_BRANCHES = "辰午酉亥"


def relations_between(
    a_branch: str, b_branch: str, a_stem: str | None = None, b_stem: str | None = None
) -> list[str]:
    """两支（及可选两干）之间的冲/合/刑/害/半合关系，返回规范中文名列表。"""
    out: list[str] = []
    pair = frozenset((a_branch, b_branch))
    if (
        a_branch
        and b_branch
        and a_branch == b_branch
        and a_branch in SELF_XING_BRANCHES
    ):
        out.append(f"{a_branch}{b_branch}自刑")
    elif a_branch and b_branch:
        for name_map in (
            BRANCH_CLASH_NAME,
            BRANCH_SIX_HE_NAME,
            BRANCH_XING_NAME,
            BRANCH_HAI_NAME,
            BRANCH_HALF_HE_NAME,
        ):
            if pair in name_map:
                out.append(name_map[pair])
    if a_stem and b_stem:
        spair = frozenset((a_stem, b_stem))
        if spair in STEM_HE_NAME:
            out.append(STEM_HE_NAME[spair])
        elif spair in STEM_CLASH_NAME:
            out.append(STEM_CLASH_NAME[spair])
    return out


def load_birth() -> Solar:
    return Solar.fromYmdHms(*BIRTH_DATE, *BIRTH_TIME)


def _relations_to_natal(stem: str, branch: str) -> list[str]:
    """一柱干支 与 原局四柱 的冲合刑害（逐个原局柱比对，带柱名标注）。"""
    out: list[str] = []
    for i, (ns, nb) in enumerate(zip(NATAL_STEMS, NATAL_BRANCHES)):
        for rel in relations_between(branch, nb):
            out.append(f"{NATAL_PILLAR_NAMES[i]}{rel}")
        for rel in relations_between("", "", stem, ns):
            out.append(f"{NATAL_PILLAR_NAMES[i]}干{rel}")
    return out


def _dayun_steps(yun: object) -> list[dict]:
    steps = []
    # getDaYun() 默认只给 10 步（到 2089）；取 14 步覆盖到 2129，保证 2126 年前都有大运
    for dy in yun.getDaYun(14):
        gz = dy.getGanZhi()
        if not gz:
            continue
        steps.append(
            {
                "stem": gz[0],
                "branch": gz[1],
                "ganzhi": gz,
                "tenGod": ten_god(gz[0]),
                "branchTenGod": [ten_god(h) for h in LunarUtil.ZHI_HIDE_GAN[gz[1]]],
                "startYear": dy.getStartYear(),
                "endYear": dy.getEndYear(),
                "startAge": dy.getStartAge(),
                "endAge": dy.getEndAge(),
                "relationToOrganicChart": _relations_to_natal(gz[0], gz[1]),
            }
        )
    return steps


def calc_dayun() -> dict:
    """大运: 经典口径 己卯阴年男命 → 逆排（月柱甲戌逆数: 癸酉、壬申…）。

    lunar_python 1.4.9: getYun(1)（文档 1=男）→ 逆排 癸酉…；
    同时给出任务书要求的顺排（乙亥、丙子…）作为 alternateForwardOrder 备查。
    """
    solar = load_birth()
    lunar = solar.getLunar()
    ec = lunar.getEightChar()
    yun = ec.getYun(1, 1)  # 1=男 → 阴年男命逆排（经典口诀）
    yun_min = ec.getYun(1, 2)
    yun_fwd = ec.getYun(0, 1)  # 任务书口径（顺排）
    next_jie = lunar.getNextJie()
    prev_jie = lunar.getPrevJie()
    prv = prev_jie.getSolar()
    t_prev = datetime(
        prv.getYear(),
        prv.getMonth(),
        prv.getDay(),
        prv.getHour(),
        prv.getMinute(),
        prv.getSecond(),
    )
    t_birth = datetime(*BIRTH_DATE, *BIRTH_TIME)
    delta_days = (t_birth - t_prev).total_seconds() / 86400.0  # 逆排: 出生 − 前一节
    years_float = delta_days / 3.0
    whole_years = int(years_float)
    remainder_months = (years_float - whole_years) * 12
    whole_months = int(remainder_months)
    remainder_days = (remainder_months - whole_months) * 30
    whole_days = int(remainder_days)

    return {
        "direction": "逆排（阴年男命: 年干己 = 阴干 → 阴男逆排）",
        "method": (
            "经典口诀「阳男阴女顺排、阴男阳女逆排」: 己卯年获年干己为阴干 → 男命逆排，"
            "从月柱甲戌逆数得 癸酉、壬申、辛未、庚午、己巳…；lunar_python getYun(1) 实测一致。"
            "起运: 出生 − 前一节（寒露 1999-10-09 01:48:21）= 3天10时 → 3天=1年、1天=4月、"
            "1时辰=10天 → 1年1月20天 起运（≈2000-12-02）。"
            "⚠ 任务书原写「阳年男命顺排 乙亥、丙子…」把年干己误当阳干；顺排列另存 alternateForwardOrder 备查。"
        ),
        "birth": "1999-10-12 11:49:58 真太阳时 己卯 甲戌 丁酉 丙午（乾造，日主丁火）",
        "prevJie": {
            "name": prev_jie.getName(),
            "datetime": prev_jie.getSolar().toYmdHms(),
        },
        "nextJie": {
            "name": next_jie.getName(),
            "datetime": next_jie.getSolar().toYmdHms(),
        },
        "daysFromPrevJie": round(delta_days, 4),
        "qiyun": {
            "years": whole_years,
            "months": whole_months,
            "days": whole_days,
            "text": f"出生后 {whole_years}年{whole_months}月{whole_days}天 起运（按 3天=1年 折算，逆排取前一节）",
            "lunar_python_getYun_sect1": {
                "years": yun.getStartYear(),
                "months": yun.getStartMonth(),
                "days": yun.getStartDay(),
                "hours": yun.getStartHour(),
                "startSolar": yun.getStartSolar().toYmdHms(),
            },
            "lunar_python_getYun_sect2": {
                "years": yun_min.getStartYear(),
                "months": yun_min.getStartMonth(),
                "days": yun_min.getStartDay(),
                "hours": yun_min.getStartHour(),
                "startSolar": yun_min.getStartSolar().toYmdHms(),
            },
        },
        "steps": _dayun_steps(yun),
        "alternateForwardOrder": {
            "note": "任务书所写「顺排」口径（lunar_python getYun(0,1)）: 乙亥、丙子… 仅备查，不作主口径",
            "qiyun": {
                "years": yun_fwd.getStartYear(),
                "months": yun_fwd.getStartMonth(),
                "days": yun_fwd.getStartDay(),
                "startSolar": yun_fwd.getStartSolar().toYmdHms(),
            },
            "steps": _dayun_steps(yun_fwd),
        },
    }


def calc_yearly(start_year: int = 2027, end_year: int = 2126) -> list[dict]:
    """流年表: 以立春为界（getYearInGanZhiExact）。"""
    rows = []
    for year in range(start_year, end_year + 1):
        # 用 6-15 的中气点取该年立春后干支（必在立春后）
        lunar = Solar.fromYmd(year, 6, 15).getLunar()
        gz = lunar.getYearInGanZhiExact()
        stem, branch = gz[0], gz[1]
        # 该年所处大运（按 dayun startYear/endYear 查）
        dayun_info = _which_dayun(year)
        rels = _relations_to_natal(stem, branch)
        if dayun_info and dayun_info.get("branch"):
            for rel in relations_between(branch, dayun_info["branch"]):
                rels.append(f"大运{rel}")
            for rel in relations_between("", "", stem, dayun_info["stem"]):
                rels.append(f"大运干{rel}")
        rows.append(
            {
                "year": year,
                "ganzhi": gz,
                "stem": stem,
                "branch": branch,
                "stemElement": STEM_ELEMENT[stem],
                "branchElement": BRANCH_ELEMENT[branch],
                "tenGodOfStem": ten_god(stem),
                "branchTenGod": [ten_god(h) for h in LunarUtil.ZHI_HIDE_GAN[branch]],
                "relations": rels,
                "dayun": dayun_info.get("ganzhi") if dayun_info else None,
            }
        )
    return rows


_DAYUN_CACHE: list[dict] | None = None


def _which_dayun(year: int) -> dict | None:
    global _DAYUN_CACHE
    if _DAYUN_CACHE is None:
        _DAYUN_CACHE = calc_dayun()["steps"]
    for st in _DAYUN_CACHE:
        if st["startYear"] <= year <= st["endYear"]:
            return st
    return _DAYUN_CACHE[-1] if _DAYUN_CACHE else None


def calc_solar_terms(year: int = 2027) -> dict:
    """该年 12 个「节」的精确时刻（北京时间 UTC+8，lunar_python 原生输出）。"""
    jie_names = [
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
    from lunar_python import Lunar

    tab = Lunar.fromYmd(year, 6, 1).getJieQiTable()
    terms = []
    for name in jie_names:
        s = tab[name]
        dt = datetime(
            s.getYear(),
            s.getMonth(),
            s.getDay(),
            s.getHour(),
            s.getMinute(),
            s.getSecond(),
        )
        # 该节起进入的月柱（用节气时刻后 1 分钟取 monthInGanZhiExact）
        after = dt + timedelta(minutes=1)
        lun = Solar.fromYmdHms(
            after.year, after.month, after.day, after.hour, after.minute, after.second
        ).getLunar()
        before = dt - timedelta(minutes=1)
        lun_before = Solar.fromYmdHms(
            before.year,
            before.month,
            before.day,
            before.hour,
            before.minute,
            before.second,
        ).getLunar()
        terms.append(
            {
                "name": name,
                "datetime": s.toYmdHms(),
                "date": s.toYmd(),
                "time": f"{s.getHour():02d}:{s.getMinute():02d}:{s.getSecond():02d}",
                "timezone": "Asia/Shanghai (UTC+8, 北京时间)",
                "entersMonthPillar": lun.getMonthInGanZhiExact(),
                "prevMonthPillar": lun_before.getMonthInGanZhiExact(),
                "entersYearPillar": lun.getYearInGanZhiExact(),
            }
        )
    terms.sort(key=lambda t: t["datetime"])
    return {
        "year": year,
        "note": (
            "八字流月以十二「节」换月（非中气）：data 中 2027 年 12 月依次为 "
            "辛丑→壬寅→癸卯→甲辰→乙巳→丙午→丁未→戊申→己酉→庚戌→辛亥→壬子"
        ),
        "terms": terms,
    }


def calc_monthly_2027(year: int = 2027) -> dict:
    """2027 年八字流月（以节气「节」换月），给出每段起止日期。"""
    terms = calc_solar_terms(year)["terms"]
    # 起始：小寒（1 月）之前属 2026 年 12 月 大雪月（庚子）
    prev_lun = Solar.fromYmd(year, 1, 1).getLunar()
    rows = []
    for i, t in enumerate(terms):
        start = t["date"]
        end = (
            (
                datetime.strptime(terms[i + 1]["date"], "%Y-%m-%d") - timedelta(days=1)
            ).strftime("%Y-%m-%d")
            if i + 1 < len(terms)
            else f"{year}-12-31"
        )
        gz = t["entersMonthPillar"]
        rows.append(
            {
                "index": i + 1,
                "startTerm": t["name"],
                "startDate": start,
                "endDate": end,
                "ganzhi": gz,
                "stem": gz[0],
                "branch": gz[1],
                "tenGodOfStem": ten_god(gz[0]),
                "branchTenGod": [ten_god(h) for h in LunarUtil.ZHI_HIDE_GAN[gz[1]]],
                "relationToNatal": _relations_to_natal(gz[0], gz[1]),
            }
        )
    return {
        "year": year,
        "jan1MonthPillar": prev_lun.getMonthInGanZhiExact(),
        "note": "流月按节气「节」切换（小寒起辛丑，立春起壬寅…）；首段前 1–5 日属庚子月（2026 大雪起）",
        "months": rows,
    }


def self_check(yearly: list[dict]) -> list[dict]:
    """自检：四柱、2027 丁未、2028 戊申…十神、大运首柱（经典逆排 癸酉）。"""
    solar = load_birth()
    ec = solar.getLunar().getEightChar()
    bazi = f"{ec.getYear()} {ec.getMonth()} {ec.getDay()} {ec.getTime()}"
    checks = [
        {
            "name": "四柱",
            "got": bazi,
            "want": "己卯 甲戌 丁酉 丙午",
            "pass": bazi == "己卯 甲戌 丁酉 丙午",
        },
    ]
    by_year = {r["year"]: r for r in yearly}
    expect = {
        2027: ("丁未", "比肩"),
        2028: ("戊申", "伤官"),
        2029: ("己酉", "食神"),
        2030: ("庚戌", "正财"),
        2031: ("辛亥", "偏财"),
    }
    for y, (gz, tg) in expect.items():
        r = by_year[y]
        checks.append(
            {
                "name": f"{y} 流年",
                "got": f"{r['ganzhi']} {r['tenGodOfStem']}",
                "want": f"{gz} {tg}",
                "pass": r["ganzhi"] == gz and r["tenGodOfStem"] == tg,
            }
        )
    dy = calc_dayun()
    first = dy["steps"][0]
    checks.append(
        {
            "name": "大运首柱（经典逆排）",
            "got": first["ganzhi"],
            "want": "癸酉",
            "pass": first["ganzhi"] == "癸酉",
        }
    )
    want_rev = ["癸酉", "壬申", "辛未", "庚午"]
    checks.append(
        {
            "name": "大运第1–4柱（经典逆排）",
            "got": "/".join(s["ganzhi"] for s in dy["steps"][:4]),
            "want": "/".join(want_rev),
            "pass": [s["ganzhi"] for s in dy["steps"][:4]] == want_rev,
        }
    )
    fwd = dy["alternateForwardOrder"]["steps"]
    checks.append(
        {
            "name": "备查顺排列首柱（任务书口径）",
            "got": fwd[0]["ganzhi"],
            "want": "乙亥",
            "pass": fwd[0]["ganzhi"] == "乙亥",
        }
    )
    return checks


def main() -> None:
    parser = argparse.ArgumentParser(description="八字百年推算")
    parser.add_argument(
        "--out",
        default=str(Path(__file__).resolve().parent.parent / "07-forecast" / "data"),
    )
    args = parser.parse_args()
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    yearly = calc_yearly()
    dayun = calc_dayun()
    terms = calc_solar_terms(2027)
    monthly = calc_monthly_2027(2027)
    checks = self_check(yearly)

    def write(name: str, obj: object, pretty: bool = True) -> None:
        p = out_dir / name
        p.write_text(
            json.dumps(obj, ensure_ascii=False, indent=1 if pretty else None),
            encoding="utf-8",
        )
        print(f"wrote {p}")

    write("bazi_yearly_2027_2126.json", yearly, pretty=False)
    write("bazi_dayun.json", dayun)
    write("solar_terms_2027.json", terms)
    write("bazi_monthly_2027.json", monthly)

    print("self-check:")
    for c in checks:
        print(
            f"  {'PASS' if c['pass'] else 'FAIL'} {c['name']}: got[{c['got']}] want[{c['want']}]"
        )
    print(f"yearly rows: {len(yearly)}; dayun steps: {len(dayun['steps'])}")
    print(f"qiyun: {dayun['qiyun']['text']}")
    print(f"2027 terms: {len(terms['terms'])}; monthly: {len(monthly['months'])}")


if __name__ == "__main__":
    main()
