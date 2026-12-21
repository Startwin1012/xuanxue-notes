# xuanxue-notes

个人玄学（八字 / 紫微斗数）学习与复盘资料库。

**不是确定性预测**，不替代职业规划、医疗、投资判断。婚姻 / 健康 / 投资类结论置信度封顶 Medium。

## 目录

| 目录 | 内容 |
|---|---|
| `01-bazi/` | 八字：四柱校验、藏干十神、格局、用神喜忌、岁运总表、方法论 |
| `02-ziwei/` | 紫微斗数：排盘校核、本命结构、大限流年框架 |
| `03-cross-method/` | 跨术数合参：三套口径（天纪 / 三合派 / 飞星四化）、分流点、证据分级 |
| `04-tools/` | 可复现的校验脚本（真太阳时、四柱、流月切换点） |
| `05-archive/` | 逐次事件复盘（时间点 → 命盘证据 → 事后验证）；含 2026-12-21 起点与剩余窗口 |
| `06-human-xuanxue/` | 人类玄学全景：中国 / 国外 / 现代科技玄学 / 实证检视 / 时间线（7 篇） |
| `06-tools/` | 百年推算生成引擎：iztro（紫微）+ lunar_python（八字）→ `07-forecast/data/` |
| `07-forecast/` | 个人百年推算 2027–2126：大限 / 大运 / 百年主表 / 2027 逐月 / 规避方案 / 关键日 / **可视化看板 `forecast_dashboard.html`** |
| `08-world-fortune/` | 世界百年推算（三元九运等，传统术数民俗文本视角，非政治预言） |
| `90-glossary/` | 术语表（含人类玄学通用术语、现代检验术语） |

## 工具链

本库只放**个人口径**与**校验方法**，排盘引擎复用已在本地浅克隆的开源项目：

- [iztro](https://github.com/SylarLong/iztro) — TS 紫微排盘库（MIT），官方 README 说明其数据来自 [iztro.com](https://iztro.com)
- [minutes1125-star/ZIWEIDOUSHU](https://github.com/minutes1125-star/ZIWEIDOUSHU) — 带验证器的 SKILL/CLI 包装
- [strawberrynine/ZiWeiDouShu-Master](https://github.com/strawberrynine/ZiWeiDouShu-Master) — 结构化分析框架，四化格式区分 `[SOURCE]` 与 `[FRAMEWORK]`
- [Renhuai123/nihai-tianji-corpus](https://github.com/Renhuai123/nihai-tianji-corpus) — 天纪（倪海厦）语料，每条带出处

古籍规范（四化表、安星法、起限法的流派差异）见 `03-cross-method/`，不在此重复抄录。

## 快速索引

| 我想… | 看这里 |
|---|---|
| **直接看可视化看板 / 点开就能看** | `07-forecast/forecast_dashboard.html`（单文件离线看板：逐日日历、高危流日、2027 逐月、百年条带、规避清单） |
| 复核出生时间对不对 | `01-bazi/README.md` §三 + `04-tools/` |
| 看未来几年大概走向 | `01-bazi/README.md` §四 + `02-ziwei/README.md` §四 |
| 看 2027–2126 百年推算总纲 | `07-forecast/README.md`（§一 大限 → §二 大运 → §三 百年主表 → §四 2027 逐月） |
| 遇到「忌 / 高危」怎么做 | `07-forecast/avoidance-playbook.md`（8 类清单，不花钱化解） |
| 查 2027 哪几个月 / 哪几天要留意 | `07-forecast/key-dates.md` |
| 查 2026 年 12 月剩余的日子（从今天到年底） | `05-archive/2026-12-21-起点与剩余窗口.md` + `05-archive/2026-12-window.md` |
| 了解人类有哪些玄学 / 占星到底准不准 | `06-human-xuanxue/README.md` → `survey.md`、`science-check.md` |
| 看世界层面的百年（三元九运等） | `08-world-fortune/README.md` |
| 数据怎么来的 / 自己重跑 | `06-tools/README.md` + `07-forecast/README.md` §六 |
| 为什么同一月份有三种干支说法 | `03-cross-method/README.md` §二 |
| 不识某个术语 | `90-glossary/README.md` |

## 溯源

本库每条时间结论都要求：**事件 → 触发条件 → 来源规则 → 置信度**。低置信度的部分明确标注，不静默覆盖。
