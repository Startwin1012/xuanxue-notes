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
| `05-archive/` | 逐次事件复盘（时间点 → 命盘证据 → 事后验证） |
| `90-glossary/` | 术语表 |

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
| 复核出生时间对不对 | `01-bazi/README.md` §三 + `04-tools/` |
| 看未来几年大概走向 | `01-bazi/README.md` §四 + `02-ziwei/README.md` §四 |
| 查 2026 年 12 月的具体日子 | `05-archive/2026-12-window.md` |
| 为什么同一月份有三种干支说法 | `03-cross-method/README.md` §二 |
| 不识某个术语 | `90-glossary/README.md` |

## 溯源

本库每条时间结论都要求：**事件 → 触发条件 → 来源规则 → 置信度**。低置信度的部分明确标注，不静默覆盖。
