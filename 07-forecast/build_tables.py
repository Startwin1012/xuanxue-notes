"""百年推算（2027–2126）表格生成脚本。

读取 `07-forecast/data/*.json`（由 06-tools/forecast_100y.mjs、06-tools/bazi_100y.py 产出），
输出 markdown 表到 stdout 或 07-forecast/tables/：

  1. yearly-100.md          百年详表（100 行，2027–2126 每年一行，紫微 + 八字）
  2. yearly-2027-2035.md    近 9 年版（带八字列）
  3. yearly-2036-2126.md    远期主题表（只紫微：流年命宫 + 流年忌）
  4. decadal.md             大限 10 段总纲
  5. decadal-vs-dayun.md    紫微大限 × 八字大运 双轨对照
  6. monthly-2027.md        2027 丁未年逐月（[八字·节气] × [紫微·斗君] 两列并行）
  7. bazi-monthly-2027.md   2027 八字节气月 12 段
  8. key-days-2027.md       2027 高危流日（来自 ziwei_key_days_2027.json）
  9. huangli-2027.md        黄历 12 类吉日（可选；huangli_2027.json 存在才输出，仅作民俗参考）
 10. huangli-days-2027.md   全年 365 天黄历原始表（同上，附录用）

用法：
  python3 07-forecast/build_tables.py --check     # 看 data/ 里有哪些文件
  python3 07-forecast/build_tables.py             # 打印到 stdout
  python3 07-forecast/build_tables.py --write     # 写入 07-forecast/tables/*.md
  python3 07-forecast/build_tables.py --data DIR  # 指定数据目录

口径：流年命宫/四化以 predictor 的 ziwei_yearly_2027_2126.json 为准（iztro 默认
正月初一换流年、流月按斗君）；八字一律 [八字·节气]。
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DEFAULT_DATA = ROOT / "data"

REQUIRED = [
    "ziwei_yearly_2027_2126.json",
    "ziwei_decadal.json",
    "ziwei_monthly_2027.json",
    "bazi_yearly_2027_2126.json",
    "bazi_dayun.json",
    "solar_terms_2027.json",
]
OPTIONAL = ["ziwei_key_days_2027.json", "huangli_2027.json"]
JIE_NAMES = "小寒 立春 惊蛰 清明 立夏 芒种 小暑 立秋 白露 寒露 立冬 大雪".split()
DASH = "—"
REL_FIELDS = ("relations", "relationToNatal", "relationToOrganicChart", "clashes", "chonghe", "relation",
              "interaction", "interactions", "hits", "notes", "summary")


def load_json(path: Path) -> object | None:
    if not path.exists():
        return None
    with path.open(encoding="utf-8") as fh:
        return json.load(fh)


def as_rows(data: object) -> list[dict]:
    """顶层可能是 list / {list: [...]} / {2027: {...}}；统一成 list[dict]。"""
    if data is None:
        return []
    if isinstance(data, list):
        return [r for r in data if isinstance(r, dict)]
    if isinstance(data, dict):
        for key in ("data", "items", "rows", "list", "years", "months", "days", "keyDays"):
            if isinstance(data.get(key), list):
                return [r for r in data[key] if isinstance(r, dict)]
        vals = list(data.values())
        if vals and all(isinstance(v, dict) for v in vals):
            out = []
            for k, v in data.items():
                if str(k).lstrip("-").isdigit():
                    v = {**v, "year": int(k)}
                out.append(v)
            return out
    return []


def pick(obj: object, *names: str, default: object = DASH) -> object:
    if isinstance(obj, dict):
        for n in names:
            if n in obj and obj[n] not in (None, "", [], {}):
                return obj[n]
    return default


def find_by_year(rows: list[dict], year: int) -> dict:
    for r in rows:
        y = pick(r, "year", "solarYear", default=None)
        if y is not None and str(y)[:4].lstrip("-").isdigit() and int(str(y)[:4]) == year:
            return r
    return {}



def _dayun_rows(dayun: object) -> list[dict]:
    """bazi_dayun.json：可能是 list，或 {dayun|list|items|steps: [...]}，或 {2020: {...}}。
    predictor 的 bazi_dayun.json 顶层 {"steps": 主口径, "alternateForwardOrder": {"steps": 顺排备查}}。"""
    if dayun is None:
        return []
    if isinstance(dayun, dict):
        for key in ("dayun", "daYun", "list", "items", "steps", "rows", "data"):
            if isinstance(dayun.get(key), list):
                return [r for r in dayun[key] if isinstance(r, dict)]
        vals = list(dayun.values())
        if vals and all(isinstance(v, dict) for v in vals):
            return vals
        return []
    return as_rows(dayun)


def _dayun_rows_alt(dayun: object) -> list[dict]:
    """顺排备查列（alternateForwardOrder.steps），没有就返回 []。"""
    if isinstance(dayun, dict):
        alt = dayun.get("alternateForwardOrder")
        if isinstance(alt, dict) and isinstance(alt.get("steps"), list):
            return [r for r in alt["steps"] if isinstance(r, dict)]
    return []


def _dayun_gz(d: dict) -> str:
    gz = pick(d, "gz", "ganzhi", "干支", default=None)
    if gz:
        return str(gz)
    return str(pick(d, "stem", "gan", "天干", default="")) + str(pick(d, "branch", "zhi", "地支", default=""))


def _dayun_years(d: dict) -> tuple[str, str]:
    sy = pick(d, "startYear", "start", "startDate", "起运年", default=None)
    ey = pick(d, "endYear", "end", "endDate", "止运年", default=None)
    if sy is None or ey is None:
        return DASH, DASH
    return str(sy)[:4], str(ey)[:4]


def table_decadal_dayun(zdec: list[dict], bdayun: object) -> str:
    """紫微大限 × 八字大运 双轨对照（按日历年交集配对）。
    predictor bazi_dayun.json: {"steps":[主口径 逆排 癸酉…], "alternateForwardOrder":{"steps":[顺排 乙亥…]}}
    主口径 = 经典「阳男阴女顺排、阴男阳女逆排」→ 己年男命逆排；顺排列放最后一列备查。"""
    dy = _dayun_rows(bdayun)
    dy = sorted([d for d in dy if _dayun_years(d)[0] != DASH], key=lambda d: _dayun_years(d)[0])
    alt = sorted([d for d in _dayun_rows_alt(bdayun) if _dayun_years(d)[0] != DASH], key=lambda d: _dayun_years(d)[0])
    has_alt = bool(alt)
    head = ("| 紫微大限（虚岁 / 日历年） | 大限干·落宫·忌宫 | 八字大运（日历年） | 大运干支 · 十神 | 大运与原局 |"
            + (" 顺排备查（不作主口径） |" if has_alt else ""))
    lines = [head, "|---|---|---|---|---|" + ("---|" if has_alt else "")]
    for d in sorted(zdec, key=lambda x: pick(x, "range", default=[0])[0]):
        rng = pick(d, "range", default=[0, 0])
        zs, ze = str(pick(d, "startYear", default="")), str(pick(d, "endYear", default=""))
        mut = pick(d, "mutagen", default={})
        stem = pick(d, "heavenStem", "stem", default="")
        br = pick(d, "branch", default="")
        if stem in ("", DASH) and br in ("", DASH):
            continue  # 虚岁 >122 无大限（占位行）
        zdesc = (f"{stem}{br} · "
                 f"{pick(d, 'palaceLabel', 'palaceName', default=DASH)} · 忌{mut.get('忌', DASH)}→{pick(d, 'jiPalace', default=DASH)}"
                 if isinstance(mut, dict) else DASH)
        hit = [x for x in dy if not (str(_dayun_years(x)[1]) < zs or str(_dayun_years(x)[0]) > ze)]
        if not hit:
            lines.append(f"| {rng[0]}–{rng[1]} · {zs}–{ze} | {zdesc} | {DASH} | {DASH} | {DASH} |" + (f" {DASH} |" if has_alt else ""))
            continue
        for x in hit:
            ys, ye = _dayun_years(x)
            god = pick(x, "tenGod", "shiShen", "十神", "god", default=DASH)
            rel = x.get("relationToOrganicChart", x.get("relations")) if isinstance(x, dict) else None
            rel_t = " ".join(str(v) for v in rel) if isinstance(rel, list) else str(rel or DASH)
            alt_t = ""
            if has_alt:
                ah = [a for a in alt if not (str(_dayun_years(a)[1]) < zs or str(_dayun_years(a)[0]) > ze)]
                alt_t = " / ".join(f"{_dayun_gz(a)}（{_dayun_years(a)[0]}–{_dayun_years(a)[1]}）" for a in ah) or DASH
                alt_t = f" {alt_t} |"
            lines.append(f"| {rng[0]}–{rng[1]} · {zs}–{ze} | {zdesc} | {ys}–{ye} | {_dayun_gz(x)} · {god} | {rel_t} |{alt_t}")
    return "\n".join(lines)


# ---------------------------------------------------------------- 流年 100 行
def zi_row(z: dict) -> tuple[str, str, str]:
    """返回 (干支, 流年命宫落本命宫, 化忌星→落宫)。"""
    gz = str(pick(z, "ganzhi", "gz", "流年干支", default=DASH))
    palace = str(pick(z, "yearlyPalaceName", "yearlyPalaceNatalName", "流年命宫", default=DASH))
    palace = palace.replace(" · 流年命宫", "")
    if palace and "(" not in palace and "（" not in palace:
        branch = str(pick(z, "yearlyPalaceBranch", default=""))
        if branch:
            palace = f"{palace}({branch})"
    mut = pick(z, "mutagen", default={})
    if isinstance(mut, dict):
        ji_star = str(mut.get("忌", DASH))
    elif isinstance(mut, list) and len(mut) >= 4:
        ji_star = str(mut[3])
    else:
        ji_star = str(pick(z, "ji", "化忌", default=DASH))
    ji_palace = str(pick(z, "jiPalace", "化忌落宫", default=DASH))
    if isinstance(mut, dict):
        ji_palace = ji_palace if ji_palace != DASH else str(mut.get("jiPalaceLabel", DASH))
    return gz, palace, f"{ji_star} → {ji_palace}"


def _rel_text(b: dict) -> str:
    """取八字流年/大运与命局的冲合刑害文本（predictor bazi_100y.py 的字段：relations）。"""
    rel = None
    for k in REL_FIELDS:
        if isinstance(b, dict) and k in b and b[k]:
            rel = b[k]
            break
    if rel is None:
        return DASH
    if isinstance(rel, list):
        return " ".join(str(x) for x in rel) or DASH
    if isinstance(rel, dict):
        return " ".join(f"{k}:{v}" for k, v in rel.items() if v) or DASH
    return str(rel) or DASH


def rel_cell(b: dict) -> str:
    """冲合刑害列：空列表/缺失时显示「（无冲合）」，避免出现裸的 —。"""
    t = _rel_text(b) if isinstance(b, dict) else DASH
    return t if t and t != DASH else "（无冲合）"


def bazi_cell(b: dict) -> str:
    """八字列（100 行表）：十神（干）/支主气十神 + 冲合刑害。"""
    god = pick(b, "tenGodOfStem", "tenGod", "shiShen", "十神", "stemTenGod", default=DASH)
    zhi_gods = b.get("branchTenGod") if isinstance(b, dict) else None
    zhi_main = f"{god}/{zhi_gods[0]}" if isinstance(zhi_gods, list) and zhi_gods else str(god)
    return f"{zhi_main}；{rel_cell(b)}"


def _dc_name(dc: object) -> str:
    """大限列：优先 干支（如 丙寅）；虚岁 >122 时 iztro 给的是 "jia子" 占位 → 显示 —。"""
    if not isinstance(dc, dict):
        return DASH
    gz = str(dc.get("rangeHeavenlyStem", dc.get("heavenStem", dc.get("stem", "")))).strip()
    br = str(dc.get("rangeEarthlyBranch", dc.get("branch", ""))).strip()
    if gz or br:
        if gz in ("None", "null") or br in ("None", "null"):
            return DASH
        return gz + br
    name = str(dc.get("name", "")).replace("大限", "").strip()
    if not name or name.isascii():  # "jia子" 之类的 iztro 占位
        return DASH
    return name


def table_yearly(zi: list[dict], ba: list[dict]) -> str:
    lines = [
        "| 年份 | 干支 | 实岁 | 流年命宫 → 本命宫 | 流年化忌星 → 落宫 | 八字十神；冲合 | 大限 |",
        "|---|---|---|---|---|---|---|",
    ]
    for year in range(2027, 2127):
        z = find_by_year(zi, year)
        b = find_by_year(ba, year)
        gz, palace, ji = zi_row(z)
        age = str(year - 1999)
        dc = pick(z, "decadal", default={})
        dc_name = _dc_name(dc)
        if isinstance(dc, dict) and dc.get("beyondTable"):  # 虚岁 >122：predictor 沿用最后一步大限外推，只标「超出表」
            dc_name = DASH
        lines.append(f"| {year} | {gz} | {age} | {palace} | {ji} | {bazi_cell(b)} | {dc_name} |")
    return "\n".join(lines)


# ---------------------------------------------------------------- 大限
def table_decadal(zdec: list[dict], ba_dayun: object) -> str:
    lines = [
        "| 虚岁 | 日历年 | 大限 | 落宫 | 大限四化（禄/权/科/忌） | 忌落宫 |",
        "|---|---|---|---|---|---|",
    ]
    for d in sorted(zdec, key=lambda x: pick(x, "range", default=[0])[0]):
        rng = pick(d, "range", default=[0, 0])
        gz = str(pick(d, "heavenStem", "stem", default="")) + str(pick(d, "branch", default=""))
        mut = pick(d, "mutagen", default={})
        mut_text = " / ".join(f"{k}{mut.get(k, DASH)}" for k in ("禄", "权", "科", "忌"))
        lines.append(
            f"| {rng[0]}–{rng[1]} | {pick(d, 'startYear')}–{pick(d, 'endYear')} | {gz} | "
            f"{pick(d, 'palaceLabel', 'palaceName')} | {mut_text} | {pick(d, 'jiPalace')} |"
        )
    return "\n".join(lines)


# ---------------------------------------------------------------- 2027 逐月
BAZI_MONTH_GZ = [
    "丙寅", "戊寅", "庚寅", "壬寅", "甲寅",
    "丁卯", "己卯", "辛卯", "癸卯", "乙卯",
    "戊辰", "庚辰", "壬辰", "甲辰", "丙辰",
    "己巳", "辛巳", "癸巳", "乙巳", "丁巳",
    "庚午", "壬午", "甲午", "丙午", "戊午",
    "辛未", "癸未", "乙未", "丁未", "己未",
    "壬申", "甲申", "丙申", "戊申", "庚申",
    "癸酉", "乙酉", "丁酉", "己酉", "辛酉",
    "甲戌", "丙戌", "戊戌", "庚戌", "壬戌",
    "乙亥", "丁亥", "己亥", "辛亥", "癸亥",
    "丙子", "戊子", "庚子", "壬子", "甲子",
    "丁丑", "己丑", "辛丑", "癸丑", "乙丑",
]


def bazi_month_gz(year: int, month: int, day: int) -> str:
    """八宇月柱：五虎遁年干起寅 + 按节气换月（用 lunar_python 的精确月柱，无依赖时退回查表）。"""
    try:
        sys.path.insert(0, "/tmp/pydeps")
        from lunar_python import Solar  # type: ignore

        return Solar.fromYmd(year, month, day).getLunar().getMonthInGanZhiExact()  # type: ignore[no-any-return]
    except Exception:  # noqa: BLE001
        # 无 lunar_python：按已知 2027 节表查（不猜）
        return FALLBACK_2027.get(f"{year}-{month:02d}-{day:02d}", DASH)


FALLBACK_2027 = {
    "2027-01-01": "庚子",
    "2027-01-06": "辛丑",
    "2027-02-05": "壬寅",
    "2027-03-07": "癸卯",
    "2027-04-06": "甲辰",
    "2027-05-07": "乙巳",
    "2027-06-07": "丙午",
    "2027-07-08": "丁未",
    "2027-08-09": "戊申",
    "2027-09-09": "己酉",
    "2027-10-09": "庚戌",
    "2027-11-08": "辛亥",
    "2027-12-08": "壬子",
}


def jie_2027(terms: object) -> list[tuple[str, str, str]]:
    """从 solar_terms_2027.json 取 2027 年 12 个「节」→ [(日期, 节气名, 入月柱) ...]。
    predictor 的格式：{"year":2027,"terms":[{name, datetime, date, entersMonthPillar, ...}]}"""
    rows = []
    if isinstance(terms, list):
        rows = [r for r in terms if isinstance(r, dict)]
    elif isinstance(terms, dict):
        for key in ("terms", "solarTerms", "items", "jie"):
            if isinstance(terms.get(key), list):
                rows = terms[key]
                break
        if not rows:
            rows = [{"name": k, **v} for k, v in terms.items() if isinstance(v, dict)]
    out = []
    for r in rows:
        name = str(pick(r, "name", "term", "节气", default=""))
        at = str(pick(r, "datetime", "at", "time", "solarTime", "moment", "date", default=""))
        gz = str(pick(r, "entersMonthPillar", "gz", "monthGz", "月柱", "baziMonthGz", default=""))
        if name in JIE_NAMES and at.startswith("2027"):
            out.append((at[:10], name, gz))
    return sorted(out)


def table_monthly_2027(zm_raw: object, terms: object) -> str:
    """2027 逐月：紫微斗君月（12 段，农历初一切换）与八字节气月（节换月）两列并行。"""
    months = zm_raw["months"] if isinstance(zm_raw, dict) and isinstance(zm_raw.get("months"), list) else as_rows(zm_raw)
    months = [m for m in months if str(pick(m, "approxEnd", "end", default="")) >= "2027-01-01"]
    jie = jie_2027(terms)
    lines = [
        "| # | [紫微·斗君] 区间（农历初一切换） | [紫微·斗君] 月干支 · 命宫落本命宫 | 流月忌 → 落宫 | [八字·节气] 该段起日所在月 → 段内换月 |",
        "|---|---|---|---|---|",
    ]
    for i, m in enumerate(months[:12], 1):
        start = str(pick(m, "approxStart", "start"))
        end = str(pick(m, "approxEnd", "end"))
        end_display = "2027-12-31" if end >= "2028-01-01" else end
        gz = str(pick(m, "stem", default="")) + str(pick(m, "branch", default=""))
        if gz in ("", DASH):
            gz = str(pick(m, "ganzhi", "gz"))
        mut = pick(m, "mutagen", default={})
        ji = f"{mut.get('忌', DASH)} → {pick(m, 'jiPalace', default=DASH)}" if isinstance(mut, dict) else DASH
        y, mo, dd = (int(x) for x in start.split("-"))
        cur = bazi_month_gz(y, mo, dd)
        if cur == DASH and jie:
            prev_j = [j for j in jie if j[0] <= start]
            cur = prev_j[-1][2] if prev_j and prev_j[-1][2] else DASH
        within = [f"{n} {d[5:]} 起 {g}" for d, n, g in jie if start <= d <= end_display]
        bazi_text = f"{cur}" + ("｜段内换月：" + "；".join(within) if within else "")
        lines.append(
            f"| {i} | {start} ~ {end_display} | {gz} · {pick(m, 'monthlyPalaceLabel', 'monthlyPalace', default=DASH)} | {ji} | {bazi_text} |"
        )
    return "\n".join(lines)


def table_bazi_monthly_2027(bm_raw: object) -> str:
    """bazi_monthly_2027.json（若存在）→ 八字节气月 12 段。"""
    if not bm_raw:
        return "（bazi_monthly_2027.json 未生成）"
    rows = bm_raw.get("months", []) if isinstance(bm_raw, dict) else as_rows(bm_raw)
    lines = [
        "| # | 起（节） | 止 | [八字·节气] 月干支 | 干十神 / 支藏干十神 | 与原局冲合 |",
        "|---|---|---|---|---|---|",
    ]
    for r in rows:
        gz = str(pick(r, "ganzhi", "gz", default=DASH))
        zhi_gods = r.get("branchTenGod") if isinstance(r, dict) else None
        gods = f"{pick(r, 'tenGodOfStem', 'tenGod', '十神', default=DASH)}/" + ("·".join(zhi_gods) if isinstance(zhi_gods, list) else DASH)
        rel = _rel_text(r) or "（无冲合刑害）"
        lines.append(
            f"| {pick(r, 'index', default='')} | {pick(r, 'startTerm', default='')} {pick(r, 'startDate', default='')} | {pick(r, 'endDate', default='')} | {gz} | {gods} | {rel} |"
        )
    return "\n".join(lines)


def _huangli_list(v: object) -> str:
    if isinstance(v, list):
        return "、".join(str(x) for x in v if str(x).strip()) or DASH
    return str(v or DASH)


# 黄历「12 类吉日」：类别 → (在 yi 里命中的关键词, 挑选时需避开 ji 里的词, 一句话说明)
HUANGLI_CATEGORIES: list[tuple[str, tuple[str, ...], tuple[str, ...], str]] = [
    ("婚嫁", ("嫁娶",), ("嫁娶",), "嫁娶"),
    ("订婚", ("订盟", "纳采"), ("订盟", "纳采"), "订盟 / 纳采"),
    ("开市", ("开市",), ("开市",), "开市（开店 / 开业类仪式）"),
    ("交易 · 立券", ("交易", "立券"), ("交易", "立券"), "交易 / 立券（签约类民俗说法；不替代法律意见）"),
    ("出行", ("出行",), ("出行",), "出行（长途 / 远门类）"),
    ("入宅 · 移徙", ("入宅", "移徙"), ("入宅", "移徙"), "入宅 / 移徙（搬家）"),
    ("动土 · 修造", ("动土", "修造"), ("动土", "修造"), "动土 / 修造 / 上梁（装修、施工）"),
    ("安床", ("安床",), ("安床",), "安床"),
    ("祈福 · 祭祀", ("祈福", "祭祀"), ("祈福", "祭祀"), "祈福 / 祭祀（仪式类）"),
    ("求医 · 治病", ("求医", "治病"), ("求医", "治病"), "求医 / 治病（择期就诊；不舒服请直接去医院，不择日）"),
    ("会亲友", ("会亲友",), ("会亲友",), "会亲友（聚会 / 拜访）"),
    ("求嗣", ("求嗣",), ("求嗣",), "求嗣"),
]
HUANGLI_PICK_N = 3  # 每类挑 3 个日期（宜里有该词、且忌里不含同一个词）


def _huangli_days(hl: object) -> tuple[list[dict], dict]:
    rows: list[dict] = []
    meta: dict = {}
    if isinstance(hl, list):
        rows = [r for r in hl if isinstance(r, dict)]
    elif isinstance(hl, dict):
        meta = {k: v for k, v in hl.items() if not isinstance(v, list)}
        for key in ("days", "items", "rows", "data", "list"):
            if isinstance(hl.get(key), list):
                rows = [r for r in hl[key] if isinstance(r, dict)]
                break
    rows = sorted(rows, key=lambda r: str(pick(r, "date", "日期", default="")))
    return rows, meta


def table_huangli_2027(hl: object) -> str:
    """可选 huangli_2027.json（predictor 的 lunar_python 通书宜忌）→ 12 类吉日，每类 3 个日期。
    仅作民俗参考。文件缺失返回空字符串（文档里该节不出现）。"""
    rows, meta = _huangli_days(hl)
    if not rows:
        return ""
    # 从 3 月起挑（1–2 月已被 2027 逐月表覆盖，而且避免凑数都集中在年初）
    pool = [r for r in rows if str(r.get("date", "")) >= "2027-03-01"]
    # 质量排序：jiTotal 少（忌项少）→ 星宿吉 → 日期先后；平分秋色时按日期
    def rank(r: dict) -> tuple[int, int, str]:
        return (int(r.get("jiTotal", 99)), 0 if r.get("xiuLuck") == "吉" else 1, str(r.get("date", "")))

    ranked = sorted(pool, key=rank)
    out: list[list[str]] = []
    for name, yi_kws, ji_kws, _desc in HUANGLI_CATEGORIES:
        hits = [r for r in ranked if any(k in (r.get("yi") or []) for k in yi_kws) and not any(k in (r.get("ji") or []) for k in ji_kws)]
        picked: list[str] = []
        seen_months: set[str] = set()
        for r in hits:  # 先保证每月最多 1 个，避免全挤在同一个月
            m = str(r["date"])[:7]
            if m in seen_months:
                continue
            seen_months.add(m)
            picked.append(r["date"])
            if len(picked) >= HUANGLI_PICK_N:
                break
        for r in hits:  # 不够 3 个再放宽
            if len(picked) >= HUANGLI_PICK_N:
                break
            if r["date"] not in picked:
                picked.append(r["date"])
        picked.sort()  # 按月分散挑完后按日期先后显示
        out.append([name, " / ".join(yi_kws), "、".join(picked) or DASH, str(len(hits))])

    lines = [
        "| # | 类别 | 黄历关键词（yi） | 2027 年吉日（前 3，按月分散） | 全年宜中含该词的天数 |",
        "|---|---|---|---|---|",
    ]
    for i, (name, kws, dates, cnt) in enumerate(out, 1):
        lines.append(f"| {i} | {name} | {kws} | {dates} | {cnt}（≥） |")
    lines.append("")
    lines.append("> 黄历宜忌属民俗参考（置信度最低一档），不参与本库置信度分级，不构成行动依据；"
                 "「全年宜中含该词的天数」按 `yi` 摘录（每条最多 8 项，`itemCap`）计数，是下限。")
    if meta.get("disclaimer"):
        lines.append(f"> 数据源自述：{meta['disclaimer']}")
    return "\n".join(lines)


def table_huangli_days(hl: object) -> str:
    """全年 365 行原始黄历表（附录用，量大的话只在 tables/ 里）。"""
    rows, _meta = _huangli_days(hl)
    if not rows:
        return ""
    lines = [
        "| 日期 | 干支 | 宜（摘要，最多 8） | 忌（摘要，最多 8） | 忌项数 | 冲生肖 | 煞方 | 星宿 | 宿吉凶 |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for r in rows:
        lines.append(
            f"| {r.get('date', DASH)} | {r.get('ganzhi', DASH)} | {_huangli_list(r.get('yi'))} | {_huangli_list(r.get('ji'))} | "
            f"{r.get('jiTotal', DASH)} | {r.get('chongShengXiao', DASH)} | {r.get('sha', DASH)} | {r.get('xiu', DASH)} | {r.get('xiuLuck', DASH)} |"
        )
    lines.append("")
    lines.append("> 黄历宜忌属民俗参考，不参与本库置信度分级，不构成行动依据。")
    return "\n".join(lines)


def bazi_list_cell(b: dict) -> str:
    """2027–2035 逐年版八字列：十神/支主气 + 冲合刑害。"""
    return bazi_cell(b)


def table_yearly_short(zi: list[dict], ba: list[dict]) -> str:
    """2027–2035 逐年版（带八字列）。"""
    lines = [
        "| 年份 | 干支 | 实岁 | 紫微·流年命宫落本命宫 | 紫微·流年忌 → 落宫 | 八字·十神/冲合 | 八字·大运 | 大限 |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for year in range(2027, 2036):
        z = find_by_year(zi, year)
        b = find_by_year(ba, year)
        gz, palace, ji = zi_row(z)
        byun = str(pick(b, "dayun", "大运", default=DASH))
        lines.append(
            f"| {year} | {gz} | {year - 1999} | {palace} | {ji} | {bazi_list_cell(b)} | {byun} | {_dc_name(pick(z, 'decadal', default={}))} |"
        )
    return "\n".join(lines)


def table_2036_2126(zi: list[dict]) -> str:
    """2036–2126 只留主题表：年份 | 干支 | 实岁 | 流年命宫 | 流年忌 → 落宫（紫微层）。"""
    lines = [
        "| 年份 | 干支 | 实岁 | 流年命宫 → 本命宫 | 流年忌 → 落宫 |",
        "|---|---|---|---|---|",
    ]
    for year in range(2036, 2127):
        z = find_by_year(zi, year)
        gz, palace, ji = zi_row(z)
        lines.append(f"| {year} | {gz} | {year - 1999} | {palace} | {ji} |")
    return "\n".join(lines)


def table_key_days(kd: object) -> str:
    if not kd:
        return "（ziwei_key_days_2027.json 未生成）"
    rows = []
    if isinstance(kd, dict):
        for key in ("highRiskDays", "high_risk_days", "days", "items"):
            if isinstance(kd.get(key), list):
                rows = kd[key]
                break
    elif isinstance(kd, list):
        rows = kd
    lines = [
        "| 日期 | 流日干支 | 流日忌星 → 落宫 | 流月干支 · 流月忌 | 是否三重同星 |",
        "|---|---|---|---|---|",
    ]
    for r in rows:
        lines.append(
            f"| {pick(r, 'date', '日期')} | {pick(r, 'dayGanZhi', 'gz')} | "
            f"{pick(r, 'dailyJiStar')} → {pick(r, 'dailyJiPalaceNatal', 'dailyJiPalace')} | "
            f"{pick(r, 'monthlyGanZhi')} · {pick(r, 'monthlyJiStar')} | "
            f"{'是' if r.get('triplesAllJi') else '否'} |"
        )
    return "\n".join(lines)


def check(data_dir: Path) -> bool:
    ok = True
    print(f"数据目录: {data_dir}")
    for name in REQUIRED:
        p = data_dir / name
        print(f"  [必需] {name}: {'OK' if p.exists() else '缺失'}{f' ({p.stat().st_size} B)' if p.exists() else ''}")
        ok = ok and p.exists()
    for name in OPTIONAL:
        p = data_dir / name
        print(f"  [可选] {name}: {'OK' if p.exists() else '（缺失）'}{f' ({p.stat().st_size} B)' if p.exists() else ''}")
    return ok


def main() -> None:
    parser = argparse.ArgumentParser(description="百年推算表格生成")
    parser.add_argument("--data", default=str(DEFAULT_DATA))
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    data_dir = Path(args.data)
    ok = check(data_dir)
    if args.check:
        sys.exit(0 if ok else 1)
    zi = as_rows(load_json(data_dir / "ziwei_yearly_2027_2126.json"))
    ba = as_rows(load_json(data_dir / "bazi_yearly_2027_2126.json"))
    zdec = as_rows(load_json(data_dir / "ziwei_decadal.json"))
    zm = load_json(data_dir / "ziwei_monthly_2027.json")
    terms = load_json(data_dir / "solar_terms_2027.json")
    kd = load_json(data_dir / "ziwei_key_days_2027.json")
    hl = load_json(data_dir / "huangli_2027.json")

    year_ok = bool(zi) and bool(ba)
    pieces = {
        "yearly-100.md": table_yearly(zi, ba) if year_ok else "（缺 ziwei_yearly / bazi_yearly）",
        "yearly-2027-2035.md": table_yearly_short(zi, ba) if (zi and ba) else "（缺 ziwei_yearly / bazi_yearly）",
        "yearly-2036-2126.md": table_2036_2126(zi) if zi else "（缺 ziwei_yearly）",
        "decadal.md": table_decadal(zdec, None) if zdec else "（缺 ziwei_decadal）",
        "decadal-vs-dayun.md": table_decadal_dayun(zdec, load_json(data_dir / "bazi_dayun.json")) if zdec else "（缺 ziwei_decadal）",
        "monthly-2027.md": table_monthly_2027(zm, terms) if zm else "（缺 ziwei_monthly_2027）",
        "bazi-monthly-2027.md": table_bazi_monthly_2027(load_json(data_dir / "bazi_monthly_2027.json")),
        "key-days-2027.md": table_key_days(kd),
    }
    huangli = table_huangli_2027(hl)
    huangli_days = table_huangli_days(hl)
    if huangli:
        pieces["huangli-2027.md"] = huangli
        pieces["huangli-days-2027.md"] = huangli_days
    else:
        print("（huangli_2027.json 缺失或为空 → 跳过 huangli-2027.md / huangli-days-2027.md，黄历表留空）", file=sys.stderr)
    if args.write:
        out_dir = ROOT / "tables"
        out_dir.mkdir(exist_ok=True)
        for name, text in pieces.items():
            (out_dir / name).write_text(text + "\n", encoding="utf-8")
        if not huangli:
            for name in ("huangli-2027.md", "huangli-days-2027.md"):
                stale = out_dir / name
                if stale.exists():
                    stale.unlink()
        print(f"已写入 {out_dir}/{{{','.join(pieces)}}}")
    else:
        for name, text in pieces.items():
            print(f"<!-- {name} -->")
            print(text)
            print()
    if not ok:
        print("缺少必需数据文件，以上缺项显示为空表；等数据产出后重跑。", file=sys.stderr)


if __name__ == "__main__":
    main()
