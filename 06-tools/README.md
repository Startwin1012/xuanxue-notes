---
title: "百年推算引擎 · 06-tools"
type: "tooling"
created: "2026-12-21"
updated: "2026-12-21"
dependencies:
  - "iztro 2.5.8 (Node ESM, 本地 iztro/lib/index.js)"
  - "lunar_python 1.4.9 (Python 3.14)"
---

# 06-tools — 百年推算（2027–2126）数据生成引擎

本目录是 `07-forecast/` 全部 JSON 数据的**可复现来源**。三条脚本互相独立，输出都写到
`07-forecast/data/`。

## 依赖安装

```bash
# Python 侧（lunar_python；ruff 可选，仅做 lint/format）
python3 -m venv /tmp/xuanxue-venv
/tmp/xuanxue-venv/bin/pip install -r 04-tools/requirements.txt   # 若 sxtwl/pyswisseph 装不上可只装 lunar_python==1.4.9
/tmp/xuanxue-venv/bin/pip install lunar_python==1.4.9 ruff

# Node 侧（iztro 已随 minutes1125-star__ZIWEIDOUSHU 的 node_modules 就位，无需再装）
```

## 运行命令（在仓库根目录执行）

```bash
# 1) 紫微：100 流年 + 大限 + 2027 斗君流月 + 2027 高危日
node 06-tools/forecast_100y.mjs --out 07-forecast/data
#    约 1.5 分钟（逐日扫描 2027 全年的 horoscope，约 365×4 次调用）
#    自定义 iztro 路径：node 06-tools/forecast_100y.mjs --out 07-forecast/data --iztro /path/to/iztro/lib/index.js
#    或 export IZTRO_PATH=/path/to/iztro/lib/index.js

# 2) 八字：100 流年 + 大运 + 2027 节气 + 2027 流月
/tmp/xuanxue-venv/bin/python 06-tools/bazi_100y.py --out 07-forecast/data

# 3) 2027 通书黄历（宜忌，民俗）
/tmp/xuanxue-venv/bin/python 06-tools/huangli_year.py --out 07-forecast/data

# 校验
node --check 06-tools/forecast_100y.mjs
/tmp/xuanxue-venv/bin/ruff check 06-tools/ && /tmp/xuanxue-venv/bin/ruff format --check 06-tools/
/tmp/xuanxue-venv/bin/python -m py_compile 06-tools/bazi_100y.py 06-tools/huangli_year.py
```

`forecast_100y.mjs` 找 iztro 的顺序：`--iztro` → 环境变量 `IZTRO_PATH` → 仓库内 `node_modules/iztro/lib/index.js`
→ 同级 `../ziweidoushu-repos/minutes1125-star__ZIWEIDOUSHU/node_modules/iztro/lib/index.js`
→ 绝对路径 `/Users/startwin/Desktop/CC工作台/ziweidoushu-repos/minutes1125-star__ZIWEIDOUSHU/node_modules/iztro/lib/index.js`。

## 输出文件（`07-forecast/data/`）

| 文件 | 生成脚本 | 大小 | 内容 |
|---|---|---|---|
| `ziwei_yearly_2027_2126.json` | forecast_100y.mjs | ~377 KB | 100 个流年（2027 丁未 – 2126 丙戌） |
| `ziwei_decadal.json` | forecast_100y.mjs | 6 KB | 10 步大限（虚岁 23 丙寅 → 122 己巳） |
| `ziwei_monthly_2027.json` | forecast_100y.mjs | 11 KB | 2027 年 14 段斗君流月（首段跨 2026-12） |
| `ziwei_key_days_2027.json` | forecast_100y.mjs | 19 KB | 2027 高危月段 / 高危日 / 三重同忌日 |
| `bazi_yearly_2027_2126.json` | bazi_100y.py | 29 KB | 100 个流年干支 + 十神 + 冲合刑害 |
| `bazi_dayun.json` | bazi_100y.py | 10 KB | 大运 13 步 + 起运 + 两套排法 |
| `bazi_monthly_2027.json` | bazi_100y.py | 4.5 KB | 2027 年 12 个节气流月 |
| `solar_terms_2027.json` | bazi_100y.py | 3.4 KB | 2027 年 12 个「节」的精确北京时间 |
| `huangli_2027.json` | huangli_year.py | 92 KB | 2027 年 365 天宜忌（yi/ji 各留前 8 项） |

### ziwei_yearly_2027_2126.json 字段

```
year, age(周岁=year-1999), nominalAgeIztro(iztro 虚岁), ganzhi, stem, branch,
yearlyPalaceIndex(0..11 = 寅..丑), yearlyPalaceName(如「田宅(未) · 流年命宫」),
yearlyPalaceBranch, yearlyPalaceNatalName,
mutagen{禄,权,科,忌}, luoPalace/quanPalace/kePalace/jiPalace（四化落宫，如「夫妻(寅)」）,
suiqian12{星名: {palaceIndex,palace,branch,label}}, jiangqian12{...},
yearlyStars{流禄/流羊/流陀/流昌/流曲/流马/流魁/流钺/流鸾/流喜/年解 → 落宫},
decadal{range, rangeHeavenlyStem, rangeEarthlyBranch, palaceIndex, palaceName, name, mutagen{禄,权,科,忌}, beyondTable?},
sampleDate("YYYY-06-15"), note
```

注意：**iztro「流年」以农历正月初一切换**（约公历 2 月上旬），不是 1 月 1 日也不是立春。
例：2026-12-31 与 2027-01-15 仍是 丙午流年；2027-02-06（正月初一）才进 丁未流年。
`sampleDate` 固定取当年 6-15，必然落在当年农历年内。

### ziwei_decadal.json

按 `palaces[i].decadal.range`（iztro 虚岁）排；虚岁 N ↔ 日历年 `1999+N-1`；
`mutagen` 取该大限起始年 `horoscope(startYear).decadal.mutagen`。
10 步：丙寅 23–32（2021–2030）→ 丁丑 33–42（2031–2040）→ … → 己巳 113–122（2111–2120）。
虚岁 >122 的 2121–2126，`ziwei_yearly` 中 `decadal` 沿用己巳并标 `beyondTable: true`（外推）。

### ziwei_monthly_2027.json

逐日扫描 2027-01-01..12-31 的 `horoscope(date,1).monthly` 干支切换点；斗君 = 农历每月初一切换。
2027 内实际 14 段：首段 庚子（2026-12-09 起，跨年）… 末段 癸丑（2027-12-28 起）。
每段：`approxStart, approxEnd, stem, branch, monthlyPalaceIndex, monthlyPalaceLabel, mutagen, luoPalace…jiPalace, jiIsYearlyJi, mainTheme, scope`。

### ziwei_key_days_2027.json

- `monthlyHitSegments`：流月忌==流年忌（巨门），或流月忌落本命 命宫(辰)/迁移(戌)/田宅(未)/夫妻(寅) 的**月段**（6 段）。
- `highRiskDays`（36 天）：流日忌星==流年忌星（巨门）且落上述四宫的日期。
- `tripleDays`（3 天）：流日忌==流月忌==流年忌（2027-07-07 / 07-17 / 07-27）。
- `broadDays`（182 天，宽口径）：流日忌落上述四宫（不分星）。

注意：2027-01-01..02-05 仍属 丙午 流年（流年忌=廉贞），`yearJiStar` 字段取 `2027-06-15` 的
丁未年忌=巨门；`highRiskDays` 里逐行带 `yearlyJiStar` 以区分。

### bazi_yearly_2027_2126.json

以**立春**为年界（`getYearInGanZhiExact()`）。字段：`year, ganzhi, stem, branch, stemElement,
branchElement, tenGodOfStem(相对日主丁火), branchTenGod(藏干十神), relations[], dayun`。
relations 示例：`年柱卯未半合木`、`月柱戌未刑`、`时柱午未合化土`、`年柱卯酉冲`、`月柱酉戌害`、
`日柱酉酉自刑`、`月柱干甲己合化土`、`时柱干丙辛合化水`、`大运午戌半合火`。

### bazi_dayun.json — ⚠ 方向与任务书不一致（已核对）

**己卯年，年干「己」为阴干 → 阴年男命按经典口诀应逆排**（阳男阴女顺排、阴男阳女逆排）：
癸酉 → 壬申 → 辛未 → 庚午 → 己巳 → 戊辰 → 丁卯 → 丙寅 → 乙丑 → 甲子 → 癸亥 → 壬戌 → 辛酉。
lunar_python `getYun(1)`（文档 1=男）实测与此一致。

任务书写的「阳年男命顺排：乙亥、丙子、丁丑…」把年干己错当阳干；本脚本以经典逆排为 `steps`
（主口径），另把顺排列（`getYun(0)`）存进 `alternateForwardOrder` 供对照。

起运：逆排取「出生 − 前一节寒露(1999-10-09 01:48:21)」= 3 天 10 时 → **1 年 1 月 20 天**，
lunar_python 给出起运日 2000-12-02。`qiyun` 里 sect1/sect2 两套都给。
顺排（备查）起运 = 至下一节立冬 26 天 17 时 → 8 年 10 月 20 天（sect1）/ 25 天 17 时（sect2）。

每步字段：`stem, branch, ganzhi, tenGod, branchTenGod[], startYear, endYear, startAge, endAge,
relationToOrganicChart[]`。大运向 lunar_python 取 14 步（覆盖到 2129，保证 2126 年前都有大运）；其中 1 步无干支（出生至起运前的「小运」占位）被跳过，实际写出 **13 步**（癸酉 2000 → 辛酉 2120–2129）。

### solar_terms_2027.json / bazi_monthly_2027.json

2027 年 12 个「节」（小寒→大雪）的精确北京时间（lunar_python 原生即北京时间 UTC+8）；
每节带 `entersMonthPillar`（该节起进入的月柱）。bazi_monthly 按「节」换月列 12 个月段。
首段前 1 月 1–4 日仍属庚子月（2026 大雪起）。

### huangli_2027.json

`days[]` 每天：`date, ganzhi, yi[], ji[], jiTotal, chong, chongShengXiao, sha, xiu, xiuLuck`。
**通书宜忌属民俗，非科学**；仅用于「关键日宜忌表」的文本参考。

## 口径备注（实测 iztro 2.5.8）

- `palaces[i]`：index 0..11 对应 **寅..丑**；`palaces[i].name` 是本命宫名。
- `horoscope(date, 1).<scope>.index` 即该 scope 命宫所在的 `palaces` 下标。
  例：2026-11-26 `yearly.index=4` → `palaces[4]` = 福德(午)。
- `yearly.palaceNames[i]` = 「以该 scope 命宫为命宫时，第 i 宫（palaces[i]）的 scope 宫名」；
  `yearly.palaceNames[yearly.index]` 恒为「命宫」。
- `mutagen` 数组固定顺序 `[禄, 权, 科, 忌]`。
- `yearly.yearlyDecStar.suiqian12/jiangqian12` 是长度 12 的数组，按 `palaces` 下标（寅..丑）排列。
- `horoscope().decadal` 无 `range` 字段，需从 `palaces[i].decadal.range` 取。
- 流月 = 斗君 = 农历每月初一 切换（不是节气）；流年 = 农历正月初一 切换（不是立春）。
- 大限 = 按虚岁（`age.nominalAge`，农历正月初一 跳岁）切换；虚岁 >122 时 `decadal.index=-1`。

## 自检（脚本运行时的 PASS/FAIL 打印）

- 紫微 2026–2030 已知点（对照 `02-ziwei/README.md` §四 / `05-archive/2026-12-window.md`）：
  2026 丙午→福德(午) 同/机/昌/廉忌；2027 丁未→田宅(未) 阴/同/机/巨忌；2028 戊申→官禄(申) 贪/阴/右/机忌；
  2029 己酉→仆役(酉) 武/贪/梁/曲忌；2030 庚戌→迁移(戌) 阳/武/阴/同忌。**全部 PASS。**
- 八字：四柱 己卯 甲戌 丁酉 丙午；2027 丁未 比肩、2028 戊申 伤官、2029 己酉 食神、
  2030 庚戌 正财、2031 辛亥 偏财；大运首柱 癸酉（经典逆排）/ 备查顺排首柱 乙亥。
