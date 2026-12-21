"""百年推算 · 可视化看板生成器（单文件 HTML，离线可用）。

读取 07-forecast/data/*.json + appendix_data.json，生成 07-forecast/forecast_dashboard.html：
  - 今天 / 下一步卡片（固定为起点日 2026-12-21，页面顶部会注明）
  - 2026-12-21 → 2027-12-31 逐日日历：高危流日（红）/ 宽口径（橙）/ 高危月（黄）/ 流月换月（虚线）
  - 点任意一天 → 右侧详情（流日命宫、流日忌、流月、流年、黄历宜忌）
  - 2027 逐月表（[紫微·斗君] × [八字·节气]，带交节时刻）
  - 2027–2035 逐年卡片（预言 / 规避）
  - 百年：大限 × 大运双轨 + 100 年流年条带
  - 规避清单（8 类）
  - 性质声明（非科学预测）+ 数据溯源

口径见 07-forecast/README.md。本脚本不修改 data/，只读。

用法：
  python3 07-forecast/build_dashboard.py            # 写到 07-forecast/forecast_dashboard.html
  python3 07-forecast/build_dashboard.py --out X    # 指定输出
  python3 07-forecast/build_dashboard.py --check    # 只校验输入
  (可选) 2026-12-15..2027-01-10 的黄历宜忌：lunar_python 1.4.9 现算（见 --huangli-tmp）；
        没装 lunar_python 时该段黄历留空（不报错）。
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
APPENDIX = ROOT / "appendix_data.json"
OUT = ROOT / "forecast_dashboard.html"
START = dt.date(2026, 12, 21)
END = dt.date(2027, 12, 31)
JIE = "小寒 立春 惊蛰 清明 立夏 芒种 小暑 立秋 白露 寒露 立冬 大雪".split()
WD = "一二三四五六日"

# 2027–2035 逐年（文字与 07-forecast/README.md §3.2 同源；改文案请两边一起改）
# 字段：title 标题 / say 大白话一句 / p 依据（术语）/ a 规避
YEAR_TEXT: dict[int, dict[str, str]] = {
    2027: {
        "title": "沟通主题年",
        "say": "一整年要练的是「把话说清楚」，不是感情要散。钱这一块反而是稳的。",
        "p": "流年命宫落田宅（未）、流年化忌巨门落夫妻（寅）：话说不清、说重、说漏——全年主线是沟通（不是分离）。禄太阴、权天同双落财帛 → 「想得清楚 + 钱稳」与「关系里的沟通卡」并存。八字丁未：比肩透、未卯半合木、未戌刑、未午合化土。",
        "a": "7 月（丁未月 07-04–08-01）最敏感；7-07 / 7-17 / 7-27 三重同星日不谈分手、不定婚期、不见家长；10-11 月与 1-2 月为文书月（文昌忌→命宫）；8 月（天机忌→命宫）重大决定留 30 天；36 个高危流日把可推后的决定推后一天；6 月午午自刑作息加严。",
    },
    2028: {
        "title": "职业变化 + 判断易错",
        "say": "工作可能换赛道；今年脑子容易想岔，大决定别急，多找几个人问。",
        "p": "流年命宫入官禄（申：空宫 + 天钺 → 靠表达立身），流年化忌天机落命宫（辰）：机忌伤「思考 / 判断」，决策易错、失眠想多。八字戊申：伤官（输出 / 变动），与大运无冲合。",
        "a": "大决定（跳槽 / 转岗 / 读研 / 买房）留 30 天冷静期，找 3 个人（业内 + 外行 + 反对者）各聊 30 分钟；2027 年内备好作品集；不裸辞，先拿书面 offer；2028-01-26 正月初一才换戊申流年。",
    },
    2029: {
        "title": "文书 / 出行最紧的一年",
        "say": "今年最该抠的是「字」和「路」：合同逐字看，开车稳一点。",
        "p": "流年命宫入仆役（酉：廉贞破军陷 + 天姚 → 对外关系变动），流年化忌文曲落迁移（戌）——叠本命迁移忌（双曲忌）。八字己酉：食神、卯酉冲、酉戌害、酉酉自刑、己甲合化土。",
        "a": "合同、offer、离职证明、竞业条款逐字看；证件 / 合同 / 发票拍照存档；出行加严（不租不熟的车、夜路减半、事故走保险）；不签空白授权；2029-02-13 正月初一才换己酉流年。",
    },
    2030: {
        "title": "外出 / 迁移 + 财上钱要紧",
        "say": "出差、外派、换城市的机会变多；钱上是「正财年」，赚得到，但存住是关键。",
        "p": "流年命宫落迁移（戌：空宫 + 文曲本命忌），流年化忌天同落财帛（子）——防「懒散 + 被借走」；岁建落迁移、大耗落命宫。八字庚戌：正财透、卯戌合化火、庚甲冲、午戌半合火；大运换庚午（正财）。",
        "a": "收入到账先转存 30%、不用高杠杆；出差 / 外派 / 换城市概率升高 → 提前和家里对齐时间表；买房类大额决定过两晚、看两家；不替人担保；2030-02-03 正月初一换流年；2031 年起换丁丑大限（33–42 虚岁）。",
    },
    2031: {
        "title": "换大限 + 文昌忌落命宫",
        "say": "十年换了新阶段，主题从「关系」转到「产出、副业、带人」；今年文字活要格外细。",
        "p": "换大限（丁丑 33–42：命宫落子女 武曲禄 + 贪狼权，大限忌巨门落夫妻）。流年命宫落疾厄（亥：天府），流年化忌文昌落命宫（辰）。八字辛亥：偏财透、亥卯半合木、丙辛合化水。",
        "a": "先复盘 2021–2030 十年（写一页放 05-archive/）；写作 / 汇报 / 合同逐字复核；2031 起把「关系里的沟通」当十年长期课题；2031-01-23 正月初一换流年（大限按虚岁 33 在 2031 年切换，不挂正月初一）。",
    },
    2032: {
        "title": "水冲火：健康 / 作息年",
        "say": "这一年水火对冲最明显——不是「会生病」，是提醒你别熬夜、体检别省。",
        "p": "流年命宫落财帛（子：天同太阴），流年化忌武曲落子女（丑：合伙 / 副业 / 子女宫的钱）。八字壬子：正官透、子卯刑、壬丁合化木、子午冲、壬丙冲、大运子午冲——全年标签是「水火冲」。",
        "a": "年度体检不省；23:30 前睡、下午 2 点后不喝咖啡因；避免熬夜赶工、出差减量；合伙 / 副业账目月结；2032-02-11 正月初一换流年。",
    },
    2033: {
        "title": "子女宫 × 贪狼忌落子女（副业 / 合伙）",
        "say": "副业、合伙、带项目是主线，也是容易出岔子的地方：先把规则写成字。",
        "p": "流年命宫落子女（丑：武曲禄 + 贪狼权），流年化忌贪狼落子女（丑）——命宫与忌同宫，主题是子女宫（子女 / 合伙 / 副业 / 创作）；流羊也落子女。八字癸丑：七杀透、丑戌刑、丑酉半合金、癸丁冲、丑午害。",
        "a": "合伙 / 副业先写一页协议（出资比例、退出机制、分配）；账目分清、不替人担保；子女相关决定缓一缓、多听医生意见；2033-01-31 正月初一换流年。",
    },
    2034: {
        "title": "关系主题：太阳忌落夫妻 + 流年命宫落夫妻",
        "say": "这十年里「关系」两个字最重的一年：多听一句、慢一步，先弄懂对方再表态。",
        "p": "流年命宫落夫妻（寅），流年化忌太阳落夫妻（寅）——流年命宫、夫妻宫、大限忌（巨门）三线汇于夫妻宫，是 10 年里关系主题最强的一年；太阳忌主「看不到」型的误解。八字甲寅：正印透、甲己合化土、寅午半合火、甲庚冲。",
        "a": "一切关系决定慢（见家长、婚期、联名）——提前一周写下要问的问题；先复述对方意思再表达自己；大额出资写明赠予还是借款；2034-02-19 正月初一换流年。",
    },
    2035: {
        "title": "太阴忌落财帛 + 乙卯冲酉（日支）",
        "say": "冲年：适合主动求变，但钱上容易被「慢慢花掉」——应急金留足，别借钱给人。",
        "p": "流年命宫落兄弟（卯：天相陷 + 火星），流年化忌太阴落财帛（子：暗耗 / 女性人物）；八字乙卯：偏印透、卯戌合化火、卯酉冲（日支）、大运乙庚合化金 → 「冲」字当头。",
        "a": "钱：保留应急金、不借钱给人、不用高杠杆；冲日支 → 体检别省、关系多沟通；2035-02-08 正月初一换流年；2036 起进入「只留主题标签」的远期段。",
    },
}

# 「先看这里」大白话速览（数引自 data/*.json，文案由本文件维护）
PLAIN: dict[str, object] = {
    "life": [
        ("你是什么底子（结构级 · 置信度中）",
         "紫微命宫在辰：天机 + 天梁（化科）+ 文昌 + 铃星——脑子转得快、爱琢磨、想得多；"
         "八字日主丁火、身旺印重——火旺、有干劲，但容易上火、睡不深、事情想太多。"
         "喜金（财）和土（食伤）来泄火生金；缺的是水（官杀）——要补，但慢慢补（作息、多喝水），别猛补。"),
        ("最强的两处",
         "财帛宫（子）天同 + 太阴 + 左辅 + 天魁：进钱稳、能存住；子女宫（丑）武曲禄 + 贪狼权：副业、合伙、带项目、产出这条路最通。"),
        ("最容易卡的三处",
         "① 迁移宫（戌）文曲本命忌：出门、开车、合同、证件、文字最容易出小岔子；"
         "② 田宅宫（未）擎羊：钱不转存就留不住、家里事多；"
         "③ 仆役宫（酉）廉贞 + 破军：外人、合作方、下属最容易起口舌。"),
    ],
    "now": [
        ("现在在哪（2021–2030 · 丙寅大限 · 虚岁 23–32）",
         "大限命宫落夫妻宫 → 这十年主线是「关系、合作、对外表达」；大限忌廉贞落仆役 → 这十年的课题是「外面的人」。"
         "八字大运现在是辛未（偏财，2020–2029），2030 年换庚午（正财）——整个 2030 年代是「财」的主题。"),
        ("2026 年剩下的（到 2027-02-05 仍是丙午流年）",
         "大限忌 + 流年忌都是廉贞、同落仆役 = 双忌：11-26 那次车剐蹭就是这个窗口里的事。2027-02-06 正月初一起双忌退场，只剩大限忌。"),
        ("一句话",
         "关系与对外表达是这十年的主位；「外面的人」是这十年的长期课题——不是躲，是把话说在纸面上。"),
    ],
    "y2027": [
        ("2027 丁未年（实岁 28）",
         "「沟通年」：流年忌巨门落夫妻 → 话要讲清楚、别冷处理；钱上反而稳（禄权双落财帛）；字上要小心（文昌忌 1–2 月、10–11 月；文曲忌 9 月）。"),
        ("最要紧的三个日子",
         "7-07、7-17、7-27（三重同星日）：不谈分手、不定婚期、不见家长——只是「别在这三天做重大关系决定」，不是「所以会出事」。"),
        ("平时怎么过",
         "全年 36 个高危日（丁干日，约每 10 天 3 个）：把能推的决定推后一天即可，其余照常。7 月整月关系话题只聊不决；大决定留 30 天；作息加严（6 月午午自刑）。"),
    ],
    "ten": [
        ("往后十年方向（低置信度，只作主题词）",
         "2028 职业变化 + 判断易错 → 2029 文书 / 出行最紧 → 2030 外出 + 财上要紧 → 2031 换大限（丁丑，子女宫：产出、副业、带人）+ 文昌忌 → 2032 水火冲（作息）"
         " → 2033 子女宫 / 合伙 → 2034 关系主题最重（流年命宫、太阳忌、大限忌三线同落夫妻）→ 2035 冲日支 + 太阴忌落财帛。"),
        ("下一段大限（2031–2040 · 丁丑 · 子女宫）",
         "命宫落子女（武曲禄 + 贪狼权）= 产出 / 副业 / 带人；大限忌巨门落夫妻 = 「沟通」要练十年。八字大运庚午（正财，2030–2039）→「财 + 沟通」双轨。"),
    ],
    "century": [
        ("「忌」落在哪，其实有周期（低置信度）",
         "紫微流年命宫 12 年走一圈；流年化忌只落在 6 个宫：夫妻 20 年、命宫 20 年、财帛 20 年、子女 20 年、迁移 10 年、仆役 10 年。"
         "几类「年年有」：财帛忌每 5 年一次（2030、2035、2040…）；迁移忌 逢 9（2029、2039…）；命宫忌 逢 8 / 逢 1；夫妻忌 逢 7 / 逢 4；仆役忌 逢 6；子女忌 逢 2 / 逢 3。百年级里 2034 叠得最重（流年命宫、太阳忌、大限忌巨门全落夫妻）。"),
        ("八字这边（低置信度）",
         "流年十神 10 年一循环：比肩→伤官→食神→正财→偏财→正官→七杀→正印→偏印→劫财（2027 比肩起）。大运 10 年一柱，逆排 13 步（癸酉 2000 → 辛酉 2120–2129），和上面的紫微大限并排看。"),
        ("两条叠加",
         "12 年和 10 年的最小公倍数是 60 年（一个甲子）→ 2036 年后只留主题标签，不写逐年建议；80 岁后（2079 起）只留标签。"),
    ],
}

# 规避清单 8 类（与 avoidance-playbook.md 同源，摘要版）
PLAYBOOK: list[dict] = [
    {
        "k": "出行与车辆",
        "why": "大白话：出门、开车、路上最容易出小岔子，能省事就省事。依据：迁移宫（戌）文曲本命忌；田宅宫（未）擎羊。置信度：中。",
        "years": "2029（双曲忌）、2030（流年入迁移）、2039、2042、2049",
        "items": [
            "车险 / 三者险 / 不计免赔每次续保核对保额；行驶证、驾照有效期设日历提醒",
            "行车记录仪前后双录；停车只停有监控的正规停车场",
            "事故一律走保险报案，不现场现金私了（私了拉长「官符」线）",
            "不租不熟的车；夜路 / 跨城 / 恶劣天气能改高铁改高铁；连续驾驶 ≤2 小时停一次",
            "出差节奏：前一晚到、当天办事、当晚不赶第二站",
            "冬至日、高危流日不订大额出行；农历子月（大雪–小寒）车相关加严",
        ],
    },
    {
        "k": "文书合同与对外沟通",
        "why": "大白话：嘴上、纸上最容易吃亏——说出去的话、签下去的字都留个底。依据：迁移宫文曲本命忌 + 官禄空宫借太阳旺巨门庙（靠表达立身）+ 命宫文昌铃星（想得多、说得急）。置信度：中。",
        "years": "2027（巨门忌）、2029（双曲忌）、2031（文昌忌落命宫）、2036、2039、2041、2049",
        "items": [
            "一切对外决定（报价、承诺、交付时间）落成文字，确认后再做；口头先回「我晚点书面回你」",
            "合同签前三看：违约责任、付款节点、争议解决地；看不懂付费找律师",
            "发大段文字先列 3 条要点；汇报先写结论一句话",
            "不在情绪当场回消息：隔 30 分钟再回，先复述对方意思再表态",
            "转发 / 截图先看有没有别人隐私；工作群不发未经确认的内部数据",
            "电子签 / 授权书逐字看授权范围与期限，不签空白授权",
            "2029 / 2039 / 2049 文曲忌年：证件、合同、发票拍照存档",
        ],
    },
    {
        "k": "人际与合作",
        "why": "大白话：外人、合作方、下属最容易起口舌和钱上的糊涂账——写清楚、别担保。依据：仆役宫（酉）廉贞破军陷 + 天姚；大限 23–32 廉贞忌落仆役；2026 丙午流年再飞廉贞忌 = 双忌（2027-02-06 起退场，只剩大限忌）。置信度：中。",
        "years": "2027（比肩透）、2029（流年入仆役）、2036（廉贞忌）、2041、2046",
        "items": [
            "合伙 / 合投 / 共同署名先写协议（出资、退出、分配、争议）——一页纸也行",
            "账目分清：饭局当场结，合伙月底对账，不设模糊账",
            "不替任何人担保（签名、连带、挂名法人 / 股东）",
            "借钱两个选项：给得起的当送，给不起的不借；借出即写借条 + 还款日",
            "外包 / 兼职：交付标准 + 验收节点写进合同",
            "「来钱快」的入伙：先放 7 天，查工商 / 诉讼记录再说",
        ],
    },
    {
        "k": "财务与资产",
        "why": "大白话：赚钱不是问题，存住才是问题——进账先转走三成，别让「朋友介绍的稳赚」把钱带走。依据：财帛宫（子）天同旺太阴庙 + 左辅天魁（稳型）；田宅宫擎羊（留不住钱）→ 进账先转存。流年忌落财帛每 5 年一次（逢 5 乙干太阴忌、逢 0 庚干天同忌）：2030、2035、2040、2045、2050 … 直到 2125。置信度：中。",
        "years": "2029、2030、2035、2040、2045、2050（之后 2055…2125 每 5 年一次）",
        "items": [
            "收入到账先转存 30% 到「不动户」",
            "不用高杠杆；不碰两位数年化承诺的「稳赚」产品",
            "偏财（奖金 / 红包 / 稿酬）分成 3–6 个月花（习惯建议，非收益预测）",
            "副业 / 合伙收入走独立账户，每月 1 号对一次账",
            "大件（车、房、保单）至少看两家、过两晚、和一位外行朋友讲一遍再签",
            "不贷款炒股 / 币 / 期货；「代操盘」「带单」一律拒绝",
            "任何投资决策不以命理为准——本页不写收益预测",
        ],
    },
    {
        "k": "健康与作息",
        "why": "大白话：火旺水少 → 睡不深、容易上火——早睡和体检最管用。依据：疾厄宫（亥）天府得（稳但空库）；铃星在命（急）；八字火旺、水 0、金弱 → 睡眠浅、上火快。置信度：中（结构性，非医疗诊断）。",
        "years": "2027（合午）、2030、2032（冲午）、2038、2050",
        "items": [
            "每年一次年度体检；30 岁后按医嘱加项",
            "23:00 前手机离床，23:30 前睡；固定入睡时间比睡够 8 小时更重要",
            "每周 3 次 30 分钟有氧 + 2 次力量；心火旺时不做极限强度",
            "缓补水走生活方式：多喝白水、每天 6000 步、每周游泳或桑拿后补水",
            "饮酒减半；下午 2 点后不喝咖啡因",
            "胸闷、持续心悸、异常出血、长期失眠先看医生——不做「命理说没事」的判断",
        ],
    },
    {
        "k": "婚恋与家庭",
        "why": "大白话：这十年关系是主位——靠「说清楚」过，不靠「不说」。依据：夫妻宫（寅）太阳旺 + 巨门庙 + 右弼（说清楚）；大限 23–32 走夫妻宫；2027 巨门忌落夫妻。置信度：中。",
        "years": "2027（巨门忌）、2034（流年命宫 + 太阳忌落夫妻）、2037（巨门忌）、2044（太阳忌）",
        "items": [
            "当天的事当天讲开不隔夜；有分歧先复述对方意思 → 再说自己",
            "不谈分手、不定婚期、不见家长：流月 / 流日巨门忌落夫妻的日子（36 个高危日，含 7-07 / 7-17 / 7-27）",
            "见家长避开流月忌落夫妻的月份（4 月、7 月）；饭桌上不谈彩礼数字",
            "婚期 / 领证 / 联名买房：提前一周写下要问的问题；大额出资写明赠予还是借款",
            "合盘只作「沟通风格提示」，不作「合不合」的结论",
            "关系大波动先看外部因素（工作压力、作息、距离）；不冷战超过 24 小时",
        ],
    },
    {
        "k": "职场与职业变化",
        "why": "大白话：职业的样子是你自己定的，靠表达和研究立身——2027 年先把「能带走的东西」做出来。依据：官禄宫（申）空宫借太阳旺巨门庙 + 天钺（职业形状自定，靠表达与研究立身）；2028 流年入官禄 + 天机忌落命宫。置信度：低–中。",
        "years": "2028、2029、2030、2031（换大限）、2038",
        "items": [
            "2027 年内做出「能带走的东西」：作品集 / 项目复盘 / 可展示的成果",
            "2028 机忌落命：跳槽 / 转岗 / 读研 / 买房留 30 天冷静期，找 3 个人各聊 30 分钟",
            "2029 双曲忌：合同、offer、离职证明、竞业条款逐字看，不签口头「期权画饼」",
            "2030 流年入迁移：出差 / 外派 / 换城市概率升高，提前和家里对齐",
            "年底写一页复盘（做成 / 没做成 / 靠运气）放 05-archive/",
            "变动年前不裸辞：先拿书面 offer / 录取通知再提（通用建议）",
        ],
    },
    {
        "k": "「流年不利」怎么用（操作手册）",
        "why": "大白话：把它当提醒清单用，不是当预言用。依据：所有「不利」「高危」都是术数语境的主题标签，不是坏事的保证。",
        "years": "每年",
        "items": [
            "先当标签，后当清单：看到「忌」→ 执行 1–2 条准备动作；不做开光 / 摆件 / 付费符等「化解」消费",
            "遇到事 → 记 05-archive/ → 对照关键日表看是否在窗口内 → 写「是否命中」→ 按证据分级判断",
            "每季度回看一次：窗口命中率低于一半，该口径降一级（不能只记应验）",
            "不为了趋吉避凶改变正常决策：体检、看病、打官司、签合同、投资按事实与专业人士意见",
            "不把命盘给他人当依据；遇到死亡 / 寿数 / 重大疾病类断言当「待验证假说」，不作行动依据",
            "对「动」「冲」的年 / 月，可执行的只有三件事：文件别急签、大钱别急投、大事别急定",
        ],
    },
]

DECLARATION = [
    "这是基于中国传统术数（八字 / 紫微斗数）规则做的推演文本，不是科学预测，不替代医疗、投资、法律、职业判断。",
    "所有结论按 03-cross-method/README.md 的证据分级标注置信度（流年级以下一律低）；「预言」= 传统术数推演，不是对未来的保证。",
    "看结果请当作「这一年的主题标签 + 避坑清单」。不写寿数 / 死亡 / 重大疾病断言，不写具体投资收益，不做「必须花钱化解」类建议。",
    "科学界对传统术数做过对照研究，结论是「无实证支持」——本库把它当文化文本 + 自我复盘的仪式工具，详见 06-human-xuanxue/science-check.md。",
    "两种口径各自换月、不可混说：八字按十二「节」的交节时刻换；紫微流月按农历初一（斗君）换，流年按正月初一换。",
]

SOURCES = [
    ("07-forecast/data/ziwei_yearly_2027_2126.json", "100 流年：流年命宫、四化落宫、大限（iztro 2.5.8）"),
    ("07-forecast/data/ziwei_decadal.json", "大限 10 段（23–122 虚岁）"),
    ("07-forecast/data/ziwei_monthly_2027.json", "2027 逐月 [紫微·斗君]（14 段，首段 2026-12-09 起）"),
    ("07-forecast/data/ziwei_key_days_2027.json", "36 高危流日 / 182 宽口径 / 6 高危月段 / 3 三重同星日"),
    ("07-forecast/data/solar_terms_2027.json", "2027 十二「节」交节时刻（lunar_python 1.4.9）"),
    ("07-forecast/data/bazi_yearly_2027_2126.json", "100 流年：十神、与原局/大运冲合刑害"),
    ("07-forecast/data/bazi_dayun.json", "大运 13 步（逆排：癸酉 → …；起运 2000-12 前后）"),
    ("07-forecast/data/bazi_monthly_2027.json", "2027 八字节气月 12 段"),
    ("07-forecast/data/huangli_2027.json", "2027 黄历宜忌（民俗参考，最低一档）"),
    ("07-forecast/appendix_data.json", "2026-12-15 ~ 2027-01-10 逐日流日（命宫落宫 / 忌星落宫）+ 2026-12~2028-01 流月"),
]


def load(name: str) -> object:
    p = DATA / name
    if not p.exists():
        raise SystemExit(f"缺数据文件：{p}")
    with p.open(encoding="utf-8") as fh:
        return json.load(fh)


def iso(d: dt.date) -> str:
    return d.isoformat()


def week_head(x: dt.date) -> dt.date:
    return x - dt.timedelta(days=x.weekday())


def carry_huangli_for_window(window_daily: list[dict], tmp: Path | None) -> dict[str, dict]:
    """2026-12-15..2027-01-10 的黄历：2027 部分取 huangli_2027.json；2026 部分取 --huangli-tmp 或现算。"""
    hl = load("huangli_2027.json")
    out: dict[str, dict] = {}
    for d in hl["days"]:  # type: ignore[index]
        out[d["date"]] = {k: d[k] for k in ("yi", "ji", "chongShengXiao", "sha", "xiu", "xiuLuck")}
    if tmp and tmp.exists():
        out.update(json.loads(tmp.read_text(encoding="utf-8")))
    else:
        try:
            from lunar_python import Solar  # type: ignore

            for w in window_daily:
                if w["date"] in out:
                    continue
                y, m, d = (int(x) for x in w["date"].split("-"))
                l = Solar.fromYmdHms(y, m, d, 12, 0, 0).getLunar()
                out[w["date"]] = {
                    "yi": list(l.getDayYi())[:8],
                    "ji": list(l.getDayJi())[:8],
                    "chongShengXiao": l.getDayChongShengXiao(),
                    "sha": l.getDaySha(),
                    "xiu": l.getXiu(),
                    "xiuLuck": l.getXiuLuck(),
                }
        except Exception as exc:  # noqa: BLE001 — 缺 lunar_python 时该段黄历留空
            print(f"（未找到 lunar_python，2026-12 段黄历留空：{exc}）", file=sys.stderr)
    return out


def build() -> dict:
    zi = load("ziwei_yearly_2027_2126.json")
    bz = load("bazi_yearly_2027_2126.json")
    zdec = load("ziwei_decadal.json")
    zm = load("ziwei_monthly_2027.json")["months"]
    bm = load("bazi_monthly_2027.json")["months"]
    terms = load("solar_terms_2027.json")["terms"]
    kd = load("ziwei_key_days_2027.json")
    dayun = load("bazi_dayun.json")
    hl = load("huangli_2027.json")
    ap = json.loads(APPENDIX.read_text(encoding="utf-8"))

    hi = {d["date"]: d for d in kd["highRiskDays"]}
    tri = set(kd["tripleDays"])
    broad: dict[str, str] = {}
    for s in kd["broadDays"]:
        d, rest = s.split(" ", 1)
        broad[d] = rest
    win = {w["date"]: w for w in ap["window_daily"]}
    hl_all = carry_huangli_for_window(ap["window_daily"], TMP_HUANGLI)

    days: dict[str, dict] = {}
    cur = START
    while cur <= END:
        s = iso(cur)
        rec: dict = {"w": cur.weekday()}
        if s in hi:
            h = hi[s]
            rec.update({"risk": 3 if s in tri else 2, "gz": h["dayGanZhi"],
                        "dj": h["dailyJiStar"], "djp": h["dailyJiPalace"],
                        "mw": h["monthlyGanZhi"], "mj": h["monthlyJiStar"], "tri": bool(h["triplesAllJi"])})
        elif s in broad:
            rec.update({"risk": 1, "info": broad[s]})
        if s in win:
            w = win[s]
            rec.setdefault("gz", w["gz"])
            rec["w"] = dt.date.fromisoformat(s).weekday()
            rec["pal"] = w["dailyPalace"]
            rec["dpalBranch"] = w["dailyPalaceBranch"]
            rec["dj"] = w["dailyJi"]
            rec["djp"] = w["dailyJiPalace"]
            rec["mp"] = w["monthlyPalace"]
            rec["yj"] = w["yearlyJi"]
            rec["yjp"] = w["yearlyJiPalace"]
            rec.setdefault("mw", w["monthlyGz"])
            rec["lun"] = w["lunarDate"]
            rec["ygz"] = w["yearlyGz"]
            rec["inwin"] = True
        if s in hl_all:
            h = hl_all[s]
            rec["yi"] = h["yi"]
            rec["ji"] = h["ji"]
        if rec:
            days[s] = rec
        cur += dt.timedelta(days=1)

    # 逐月表（合并 [紫微·斗君] 与 [八字·节气]）
    month_rows = []
    for m in zm:
        st, en = m["approxStart"], m["approxEnd"]
        # 这一段内与它相交的八字月
        bs = [b for b in bm if not (b["endDate"] < st or b["startDate"] > en)]
        month_rows.append({
            "i": m["index"], "gz": m["stem"] + m["branch"], "start": st, "end": en,
            "pal": m["monthlyPalaceLabel"], "ji": m["mutagen"]["忌"], "jip": m["jiPalace"],
            "jie": m.get("jiIsYearlyJi", False),
            "bz": [{"gz": b["ganzhi"], "ten": b["tenGodOfStem"], "term": b["startTerm"],
                    "date": b["startDate"]} for b in bs],
        })
    term_by_name = {t["name"]: t["datetime"] for t in terms}

    yearly = []
    for z, b in zip(zi, bz, strict=False):
        yr = z["year"]
        yearly.append({
            "y": yr, "gz": z["ganzhi"], "age": z["age"],
            "pal": z["yearlyPalaceNatalName"], "jis": z["mutagen"]["忌"], "jip": z["jiPalace"],
            "lu": z["mutagen"]["禄"], "qp": z["quanPalace"],
            "ten": b["tenGodOfStem"], "rel": b.get("relations", []), "dy": b.get("dayun", ""),
            "dcl": z["decadal"].get("range"),
            "dclgz": (z["decadal"].get("rangeHeavenlyStem", "") or "") + (z["decadal"].get("rangeEarthlyBranch", "") or ""),
        })

    decadal = [{
        "i": d["stepIndex"], "r": d["range"], "gz": d["stem"] + d["branch"], "pal": d["palaceLabel"],
        "ji": d["mutagen"]["忌"], "jip": d["jiPalace"], "s": d["startYear"], "e": d["endYear"],
    } for d in zdec]
    dy = [{"gz": s["ganzhi"], "ten": s["tenGod"], "s": s["startYear"], "e": s["endYear"]} for s in dayun["steps"]]

    return {
        "start": iso(START), "end": iso(END), "days": days, "months": month_rows,
        "terms": term_by_name, "yearly": yearly, "decadal": decadal, "dayun": dy,
        "yearText": {str(k): v for k, v in YEAR_TEXT.items()}, "plain": PLAIN, "playbook": PLAYBOOK,
        "decl": DECLARATION, "sources": SOURCES,
        "meta": {
            "today": iso(START), "tz": "Asia/Shanghai（北京时间）",
            "hlDays": len(hl["days"]),
            "counts": {"hi": len(hi), "tri": len(tri), "broad": len(broad)},
            "highRisk": kd["highRiskDays"], "triple": sorted(tri),
            "hitSeg": kd["monthlyHitSegments"],
            "check": {"yearly": len(zi), "bazi": len(bz), "decadal": len(zdec), "months": len(zm),
                      "terms": len(terms), "dayun": len(dy), "hl": len(hl["days"])},
        },
    }


TMP_HUANGLI: Path | None = None


CSS = r"""
:root{--bg:#f6f4ef;--card:#fff;--ink:#1f2328;--mut:#6b6659;--line:#e4dfd3;--hi:#c0392b;--hi-bg:#fdecea;
--md:#d98a1c;--md-bg:#fdf3e0;--lo:#8a6d1f;--lo-bg:#fbf6df;--ok:#2f7d4f;--acc:#7a4b12;--acc2:#f3ead8}
*{box-sizing:border-box}html{scroll-behavior:smooth}
body{margin:0;font:14px/1.55 -apple-system,BlinkMacSystemFont,"PingFang SC","Hiragino Sans GB","Microsoft YaHei",sans-serif;color:var(--ink);background:var(--bg)}
a{color:var(--acc)}h1,h2,h3{line-height:1.3;margin:0 0 .4em}
.wrap{max-width:1180px;margin:0 auto;padding:0 20px}
header.top{background:linear-gradient(180deg,#2c2418,#3d3222);color:#f3ead8;padding:28px 0 22px}
header.top h1{font-size:26px;letter-spacing:.5px}
header.top p{margin:6px 0 0;color:#d9cfb8;font-size:13px}
.decl{background:#fff7e6;border:1px solid #e8d4a8;border-left:4px solid var(--acc);padding:10px 14px;border-radius:8px;margin-top:14px;color:#4a3a1c;font-size:12.5px}
.decl b{color:#7a4b12}
nav.tabs{position:sticky;top:0;z-index:20;background:rgba(246,244,239,.95);backdrop-filter:blur(6px);border-bottom:1px solid var(--line)}
nav.tabs .wrap{display:flex;gap:4px;overflow-x:auto;padding-top:8px;padding-bottom:0}
nav.tabs a{padding:8px 12px;border-radius:8px 8px 0 0;text-decoration:none;color:var(--mut);font-size:13px;white-space:nowrap}
nav.tabs a:hover{background:var(--acc2);color:var(--ink)}
section{padding:26px 0 8px;scroll-margin-top:64px}
h2{font-size:19px;border-left:4px solid var(--acc);padding-left:10px}
h2 small{font-weight:400;color:var(--mut);font-size:12.5px;margin-left:8px}
.sub{color:var(--mut);font-size:12.5px;margin:0 0 12px}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(250px,1fr));gap:12px}
.card{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:12px 14px}
.card h3{font-size:13px;color:var(--acc);margin:0 0 4px;letter-spacing:.5px}
.card .big{font-size:17px;font-weight:600;margin:2px 0}
.card .kv{font-size:12.5px;color:var(--mut)}
.card.hi{border-color:#f0b8b0;background:var(--hi-bg)}
.card.md{border-color:#f0d29a;background:var(--md-bg)}
.card.ok{border-color:#b9dcc4;background:#f0f8f2}
.legend{display:flex;flex-wrap:wrap;gap:14px;font-size:12.5px;color:var(--mut);margin:8px 0 14px}
.legend i{display:inline-block;width:14px;height:14px;border-radius:3px;vertical-align:-2px;margin-right:4px;border:1px solid rgba(0,0,0,.08)}
.cal-wrap{display:grid;grid-template-columns:1fr 330px;gap:16px;align-items:start}
.cal{display:grid;grid-template-columns:repeat(3,1fr);gap:14px}
@media(max-width:1500px){.cal{grid-template-columns:repeat(2,1fr)}}
@media(max-width:1100px){.cal-wrap{grid-template-columns:1fr}.panel{position:static;order:-1}.cal{grid-template-columns:repeat(3,1fr)}}
@media(max-width:820px){.cal{grid-template-columns:repeat(2,1fr)}}
@media(max-width:700px){.cal{grid-template-columns:1fr}}
.mo{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:10px 10px 8px}
.mo h3{font-size:13px;display:flex;justify-content:space-between;align-items:baseline;margin-bottom:2px}
.mo h3 em{font-style:normal;color:var(--mut);font-weight:400;font-size:11.5px}
.mo .tagline{font-size:11.5px;color:var(--mut);margin-bottom:6px;min-height:2.6em}
.mo.hit{border-color:#e6c36a;background:linear-gradient(180deg,#fffbf0,#fff)}
.week{display:grid;grid-template-columns:repeat(7,1fr);gap:3px;font-size:11px;color:var(--mut);text-align:center;margin-bottom:2px}
.grid{display:grid;grid-template-columns:repeat(7,1fr);gap:3px}
.d{position:relative;height:40px;border-radius:6px;border:1px solid var(--line);background:#fbfaf7;padding:2px 4px;cursor:pointer;font-size:10.5px;line-height:1.25;overflow:hidden;text-align:left}
.d:hover{border-color:var(--acc)}
.d .n{font-size:12.5px;font-weight:600;display:block}
.d .g{color:#8d8778;display:block;white-space:nowrap}
.d.r1{background:var(--lo-bg);border-color:#ead9a0}
.d.r2{background:var(--md-bg);border-color:#e6c088}
.d.r3{background:var(--hi-bg);border-color:#e39287}
.d.r3 .n{color:var(--hi)}
.d.today{outline:2px solid var(--acc);outline-offset:0}
.d.today::after{content:"今天";position:absolute;right:3px;top:2px;font-size:9px;color:#fff;background:var(--acc);padding:0 3px;border-radius:3px}
.d.sel{box-shadow:0 0 0 2px var(--acc) inset}
.d.out{opacity:.28;cursor:default}
.d.replace{border:1px dashed #c9a24a}
.d.eve{border-right:2px solid #c9a24a}
.panel{position:sticky;top:56px;background:var(--card);border:1px solid var(--line);border-radius:10px;padding:14px 16px;min-height:200px}
.panel h3{font-size:15px;margin:0 0 2px}
.panel .date{color:var(--mut);font-size:12px;margin-bottom:8px}
.panel dl{display:grid;grid-template-columns:86px 1fr;gap:6px 8px;margin:0;font-size:12.5px}
.panel dt{color:var(--mut)}.panel dd{margin:0}
.panel .risk{margin-top:10px;padding:8px 10px;border-radius:8px;font-size:12.5px}
.panel .risk.r3{background:var(--hi-bg);border:1px solid #e39287}
.panel .risk.r2{background:var(--md-bg);border:1px solid #e6c088}
.panel .risk.r1{background:var(--lo-bg);border:1px solid #ead9a0}
.pill{display:inline-block;padding:1px 7px;border-radius:999px;font-size:11px;background:var(--acc2);color:var(--acc);margin:2px 4px 2px 0}
.pill.yi{background:#e9f5ec;color:#2f6b45}.pill.ji{background:#fbecea;color:#9c3223}
.pill.warn{background:var(--hi-bg);color:var(--hi)}.pill.md{background:var(--md-bg);color:#8a5a12}
table.t{width:100%;border-collapse:collapse;background:var(--card);font-size:12.5px;border-radius:10px;overflow:hidden;box-shadow:0 0 0 1px var(--line)}
table.t th{background:#f3eee2;text-align:left;padding:7px 8px;font-weight:600;font-size:12px;color:#5a4b2b;white-space:nowrap}
table.t td{padding:6px 8px;border-top:1px solid var(--line);vertical-align:top}
table.t tr.hit td{background:#fffbf0}
.tbl-scroll{overflow-x:auto;border-radius:10px}
.years{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:12px}
.yr{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:12px 14px}
.yr h3{font-size:15px;margin:0 0 2px}.yr h3 span{font-weight:400;color:var(--mut);font-size:12px;margin-left:6px}
.yr .gz{color:var(--acc);font-weight:600}
.yr p{margin:6px 0 0;font-size:12.5px}
.yr .a{color:#5a4b2b;background:#fbf8f0;border-radius:6px;padding:6px 8px;margin-top:6px;font-size:12.5px}
.century{width:100%;border-collapse:separate;border-spacing:2px;table-layout:fixed;font-size:10.5px}
.century td{height:34px;border-radius:4px;background:#fbfaf7;border:1px solid var(--line);padding:1px 2px;text-align:center;line-height:1.15;cursor:pointer;vertical-align:top}
.century td b{display:block;font-size:11px}
.century td small{color:var(--mut);font-size:9.5px;display:block;white-space:nowrap;overflow:hidden}
.century td.far{opacity:.75}
.century td.cur{background:var(--acc2);border-color:var(--acc)}
.century td.jihit{background:#fff3e0}
.century td.sel{box-shadow:0 0 0 2px var(--acc) inset}
.cinfo{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:10px 14px;margin-top:10px;font-size:12.5px;min-height:64px}
.tl{display:block;font-size:12.5px}
.tl .ax{display:grid;grid-template-columns:96px 1fr;align-items:center;gap:0 12px;margin:7px 0}
.tl .nm{text-align:right;line-height:1.25}
.tl .nm b{display:block;color:var(--acc);font-size:12.5px}
.tl .nm span{color:var(--mut);font-size:11px}
.tl .bars{position:relative;height:30px;border-radius:6px;background:#f1ecdf;border:1px solid var(--line);overflow:hidden}
.tl .bars i{position:absolute;top:0;bottom:0;display:flex;align-items:center;justify-content:center;color:#3b2b12;font-style:normal;font-size:11.5px;font-weight:600;overflow:hidden;white-space:nowrap;border-right:1.5px solid #fff;border-left:1.5px solid #fff}
.tl .bars i.d1{background:#c9d6ef}.tl .bars i.d2{background:#f0d2ae}
.tl .bars i.on{box-shadow:inset 0 0 0 2px #b07a1a;background:#ffe2a8}
.tl .bars i .lb{padding:0 4px;overflow:hidden;text-overflow:ellipsis}
.tl .bars u.now{position:absolute;top:-1px;bottom:-1px;width:2px;background:#c0392b;z-index:3}
.tl .ticks{height:16px;margin-top:0}
.tl .tk{position:relative;height:16px;color:var(--mut);font-size:10.5px}
.tl .tk span{position:absolute;transform:translateX(-50%)}
.tl .tk span:first-child{transform:none}
.legend2{font-size:11.5px;color:var(--mut);margin-top:6px;line-height:1.9}
.legend2 .sw{display:inline-block;width:12px;height:10px;border-radius:2px;margin:0 4px 0 10px;vertical-align:middle}
.legend2 .sw.d1{background:#c9d6ef}.legend2 .sw.d2{background:#f0d2ae}.legend2 .sw.now{width:2px;background:#c0392b}
.pb{display:grid;grid-template-columns:repeat(auto-fit,minmax(330px,1fr));gap:12px}
.pb .card h3{font-size:14px;color:var(--ink)}
.pb .card .why{font-size:12px;color:var(--mut);margin:0 0 4px}
.pb .card .yrs{font-size:11.5px;color:#8a5a12;background:var(--lo-bg);border-radius:6px;padding:3px 6px;margin:4px 0 6px;display:inline-block}
.pb ol{margin:4px 0 0;padding-left:18px;font-size:12.5px}.pb li{margin:3px 0}
footer{margin:26px 0 40px;padding-top:14px;border-top:1px solid var(--line);color:var(--mut);font-size:12px}
.kbd{font-family:ui-monospace,Menlo,monospace;background:#efe9db;padding:0 4px;border-radius:3px;font-size:11.5px}
details.src{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:10px 14px}
details.src summary{cursor:pointer;font-weight:600}
.plain{display:grid;grid-template-columns:repeat(auto-fit,minmax(320px,1fr));gap:12px}
.plain .card h3{font-size:14px;color:var(--ink)}
.plain .it{margin:9px 0 0}.plain .it:first-of-type{margin-top:2px}
.plain .it b{display:block;font-size:12.5px;color:var(--acc);margin-bottom:1px}
.plain .it span{font-size:13.5px}
.yr .say{font-size:13.5px;color:var(--acc);font-weight:600;margin-top:4px}
.panel .saybox{margin-top:10px;padding:8px 10px;border-radius:8px;background:#f3f7fb;border:1px solid #d6e3ef;font-size:12px;line-height:1.6;color:#2b3a4a}
.panel .saybox>b{display:block;color:#2f5d86;margin-bottom:2px}
"""


JS = r"""
const D = __DATA__;
const DAYS = D.days, MONTHS = D.months;
const $ = (s, el=document) => el.querySelector(s);
const $$ = (s, el=document) => [...el.querySelectorAll(s)];
const WD = ['日','一','二','三','四','五','六'];
const pad = n => String(n).padStart(2,'0');
const dstr = s => { const [y,m,d] = s.split('-').map(Number); const dt = new Date(y, m-1, d); return `${m}月${d}日 周${WD[dt.getDay()]}`; };

// ---------- 顶部状态
$('#todayLabel').textContent = '起点日 ' + dstr(D.start) + '（页面固定；之后照此翻表）';

// ---------- 月份元信息（流月）
function monthOf(dateStr){
  // 紫微斗君月段（农历初一切换）
  for (const m of MONTHS) if (dateStr >= m.start && dateStr <= m.end) return m;
  return null;
}
// 找覆盖某日期的月份（按公历月分组，用 12-21 起）
function monthsRange(){
  const out = []; let cur = new Date(2026, 11, 21);
  const end = new Date(2027, 11, 31);
  while (cur <= end){
    const y = cur.getFullYear(), m = cur.getMonth();
    const first = new Date(y, m, 1), last = new Date(y, m+1, 0);
    const a = new Date(Math.max(first, new Date(2026,11,21))), b = new Date(Math.min(last, end));
    out.push({y, m, a, b});
    cur = new Date(y, m+1, 1);
  }
  return out;
}
// 某天落在哪段「紫微流月」
function zwMonthOn(dateStr){
  for (const m of MONTHS) if (dateStr >= m.start && dateStr <= m.end) return m;
  return null;
}
// 高危月段（从 key_days）
function hitSegOn(dateStr){
  for (const s of D.meta.hitSeg) if (dateStr >= s.startDate && dateStr <= s.endDate) return s;
  return null;
}
// 白话词典：宫位 / 星曜在这张盘里的意思（与本文件 PLAIN / PLAYBOOK 同口径）
const PAL_SAY = {
  '命宫':'你自己：想法、状态、身体', '兄弟':'同辈、兄弟姐妹、平级同事', '夫妻':'伴侣、亲密关系、合作对象',
  '子女':'子女、副业、合伙、带人、创作产出', '财帛':'钱、收入、现金流', '疾厄':'身体、作息、情绪消耗',
  '迁移':'出门、路上、环境变化、对外','仆役':'外人、朋友、合作方、下属', '官禄':'工作、事业、公开身份',
  '田宅':'家、房子、存款、家宅事', '福德':'内心、休息、精神享受', '父母':'长辈、上级、文凭'
};
const STAR_SAY = {
  '廉贞':'外界的人带来的口舌、合作摩擦', '天同':'懒散、心软、被借走', '太阴':'钱上的暗耗、慢慢流失',
  '巨门':'话说不清、说重、说漏（沟通）', '太阳':'看不到、被忽略的误解', '天机':'想岔、判断失误、想太多',
  '文昌':'合同、汇报、文字上的错漏', '文曲':'证件、文字、路上的小岔子', '武曲':'钱、正财、合伙出资',
  '贪狼':'欲望、冲动、副业与社交'
};
const themeOf = {
  '2027-01-08':'文书月：文昌忌→命宫',
  '2027-04-07':'关系敏感：太阳忌→夫妻',
  '2027-07-04':'全年最敏感：巨门忌→夫妻（三重同星 7-07/17/27）',
  '2027-08-02':'判断易错：天机忌→命宫',
  '2027-09-01':'文书出行加严：文曲忌→迁移（双曲忌）',
  '2027-10-29':'文书月再现：文昌忌→命宫'
};

// ---------- 日历
const calEl = $('#cal');
let sel = D.start;
function renderCal(){
  calEl.innerHTML = '';
  for (const mo of monthsRange()){
    const box = document.createElement('div'); box.className = 'mo';
    const head = document.createElement('h3');
    head.innerHTML = `<span>${mo.y} 年 ${mo.m+1} 月</span><em></em>`;
    box.appendChild(head);
    const tag = document.createElement('div'); tag.className='tagline';
    // 该格里流月概览：取 15 号（或首个有效日）的流月
    const mid = new Date(mo.y, mo.m, 15); const midS = `${mid.getFullYear()}-${pad(mid.getMonth()+1)}-${pad(mid.getDate())}`;
    const zw1 = zwMonthOn(midS);
    if (zw1) tag.innerHTML = `[紫微·斗君] ${zw1.gz} · 命宫落${zw1.pal} · 忌 ${zw1.ji}→${zw1.jip}` + (zw1.jie?' · <b>同流年忌</b>':'') ;
    box.appendChild(tag);
    const wk = document.createElement('div'); wk.className='week'; wk.innerHTML = WD.map(w=>`<span>${w}</span>`).join(''); box.appendChild(wk);
    const grid = document.createElement('div'); grid.className='grid';
    const first = new Date(mo.y, mo.m, 1); const lead = first.getDay();
    for (let i=0;i<lead;i++){ const b=document.createElement('div'); b.className='d out'; b.style.visibility='hidden'; grid.appendChild(b); }
    for (let d=1; d<=mo.b.getDate(); d++){
      const ds = `${mo.y}-${pad(mo.m+1)}-${pad(d)}`;
      const inRange = ds >= D.start && ds <= D.end;
      const c = document.createElement('div');
      c.className = 'd' + (inRange?'':' out') + ' wd' + new Date(mo.y,mo.m,d).getDay();
      if (!inRange){ c.innerHTML = `<span class="n">${d}</span>`; grid.appendChild(c); continue; }
      const r = DAYS[ds] || {};
      const risk = r.risk || 0;
      c.classList.add('r'+risk);
      if (ds === D.start) c.classList.add('today');
      if (ds === sel) c.classList.add('sel');
      // 换月线：紫微流月
      const zw = zwMonthOn(ds);
      if (zw && zw.start === ds && ds !== MONTHS[0].start){ c.classList.add('replace'); if (parseInt(ds.slice(8))>1) c.title='紫微流月换月'; }
      const label = risk===3?'三重':(risk===2?'高危':(risk===1?'宽':(r.gz||'')));
      c.innerHTML = `<span class="n">${d}</span><span class="g">${label}</span>`;
      c.title = `${ds} ${dstr(ds)}`;
      c.addEventListener('click', ()=>{ sel = ds; renderCal(); renderPanel(); if (window.matchMedia('(max-width:1100px)').matches) $('#panel').scrollIntoView({behavior:'smooth', block:'nearest'}); });
      grid.appendChild(c);
    }
    box.appendChild(grid);
    // 月底：本格内高危月段 / 主题
    const hits = [];
    for (const s of D.meta.hitSeg){
      const a = s.startDate, b = s.endDate;
      const lo = `${mo.y}-${pad(mo.m+1)}-01`, hiD = `${mo.y}-${pad(mo.m+1)}-31`;
      if (a <= hiD && b >= lo) hits.push(`<span class="pill md">${s.monthlyGanZhi} 月 ${s.monthlyJiStar}→${s.monthlyJiPalace}</span>`);
    }
    if (hits.length){ const h=document.createElement('div'); h.style.marginTop='6px'; h.innerHTML = hits.join(''); box.appendChild(h); }
    calEl.appendChild(box);
  }
}
function renderPanel(){
  const p = $('#panel'); const r = DAYS[sel] || {};
  const dt = new Date(...sel.split('-').map((x,i)=> i===1? Number(x)-1 : Number(x)));
  let html = `<h3>${sel.slice(0,4)}-${sel.slice(5,7)}-${sel.slice(8,10)} <span style="font-weight:400;color:var(--mut)">周${WD[dt.getDay()]}</span></h3>`;
  html += `<div class="date">${r.lun ? r.lun : ''}${r.gz ? ' · ' + r.gz + '日' : ''}${sel===D.start?' · <b>起点日 / 今天</b>':''}</div>`;
  const dl = [];
  const zw = zwMonthOn(sel);
  if (r.pal) dl.push(['流日命宫', `落本命 <b>${r.pal}(${r.dpalBranch||''})</b>`]);
  else if (sel > '2027-01-10') dl.push(['流日命宫', `<span style="color:var(--mut)">只录到 2027-01-10（appendix_data.json 窗口）；更远日期请看下面「流月 + 流年 + 黄历」</span>`]);
  if (r.dj) dl.push(['流日忌', `<b>${r.dj} → ${r.djp}</b>`]);
  if (zw) dl.push(['流月（斗君）', `${zw.gz} · 命宫落${zw.pal} · 忌 ${zw.ji}→${zw.jip}${zw.jie?'（同流年忌）':''}`]);
  if (r.ygz || (zw && zw.yearlyGzAtStart)) dl.push(['流年', `${r.ygz || zw.yearlyGzAtStart} ${sel < '2027-02-06' ? '（紫微仍属丙午流年，02-06 正月初一才换丁未）' : '（紫微丁未流年）'}${r.yj?` · 忌 ${r.yj}→${r.yjp}`:''}`]);
  if (r.yi) dl.push(['黄历 · 宜', r.yi.slice(0,6).map(x=>`<span class="pill yi">${x}</span>`).join('')]);
  if (r.ji) dl.push(['黄历 · 忌', r.ji.slice(0,6).map(x=>`<span class="pill ji">${x}</span>`).join('')]);
  html += '<dl>' + dl.map(([k,v])=>`<dt>${k}</dt><dd>${v}</dd>`).join('') + '</dl>';
  // 白话解释：这一天的几个术语是什么意思
  const pl = [];
  if (r.pal) pl.push(`<b>流日命宫</b> = 这天「日子的注意力」落回你命盘的哪一宫 → 落在 <b>${r.pal}</b>：${PAL_SAY[r.pal]||''}`);
  if (r.dj){
    const palName = String(r.djp||'').replace(/\(.*$/, '');
    pl.push(`<b>流日忌</b>（这天最容易卡的点）= <b>${r.dj} → ${r.djp || '?'}</b>：${STAR_SAY[r.dj]||''}${(palName && PAL_SAY[palName]) ? `（落在「${palName}」宫 = ${PAL_SAY[palName]}）` : ''}`);
  }
  if (zw) pl.push(`<b>流月（斗君）</b> = 这个农历月的底色：${zw.gz} 月，${zw.ji} 忌 → ${zw.jip}。${zw.jie?'与 2027 流年忌同星（巨门）→ 这个月关系、沟通的事更敏感。':''}`);
  if (r.ygz === '丙午' || (zw && zw.yearlyGzAtStart === '丙午' && sel < '2027-02-06')) pl.push('<b>流年</b> 丙午：直到 2027-02-05 仍是 2026 丙午流年（廉贞忌 → 仆役，和大限忌同宫 = 双忌），02-06 正月初一才换丁未。');
  if (r.yi || r.ji) pl.push('<b>黄历宜忌</b> = 民俗参考（最低一档），只用来摆日程；和上面紫微 / 八字冲突时，以「能推就推」为准。');
  if (pl.length) html += `<div class="saybox"><b>白话解释</b>${pl.map(x=>`<div>· ${x}</div>`).join('')}</div>`;
  // 风险声明
  if (r.risk === 3) html += `<div class="risk r3"><b>三重同星日</b>：流日忌 = 流月忌 = 流年忌 = 巨门 → 夫妻。不谈分手、不定婚期、不见家长；重大决定往后放。</div>`;
  else if (r.risk === 2) html += `<div class="risk r2"><b>高危流日</b>（丁干日）：流日忌 <b>${r.dj} → ${r.djp}</b>${r.tri?'':'，与流年忌巨门→夫妻同星'}。把可推的决定推后一天：文件别急签、大钱别急投、大事别急定。</div>`;
  else if (r.risk === 1) html += `<div class="risk r1"><b>宽口径</b>：流日忌 <b>${r.info||''}</b>（落命 / 迁 / 田 / 夫妻 四宫之一，与流年忌不一定同星）——只作提示，不升级。</div>`;
  const hs = hitSegOn(sel);
  if (hs) html += `<div class="risk r1" style="margin-top:8px"><b>高危月段（${hs.monthlyGanZhi}）：</b>${themeOf[hs.startDate]||''} · 条件：${hs.condition.join('、')}</div>`;
  if (sel >= '2026-12-21' && sel <= '2026-12-31') html += `<div class="risk r1" style="margin-top:8px">12 月剩余窗口（<a href="../05-archive/2026-12-21-起点与剩余窗口.md">起点与剩余窗口</a>）：今天起先看这 10 天；12-28 是本月双忌日。</div>`;
  p.innerHTML = html;
}

// ---------- 风险日列表（2027 36 高危）
function renderHighDays(){
  const tb = $('#highdays tbody'); tb.innerHTML = '';
  for (const h of D.meta.highRisk){
    const tr = document.createElement('tr'); if (h.triplesAllJi) tr.className='hit';
    tr.innerHTML = `<td><a href="#" data-d="${h.date}">${h.date}</a></td><td>${h.dayGanZhi}</td><td><b>${h.dailyJiStar} → ${h.dailyJiPalace}</b></td><td>${h.monthlyGanZhi} · ${h.monthlyJiStar}</td><td>${h.triplesAllJi?'<span class="pill warn">三重</span>':''}</td>`;
    tb.appendChild(tr);
  }
  $$('#highdays a').forEach(a=>a.addEventListener('click', e=>{ e.preventDefault(); sel=a.dataset.d; renderCal(); renderPanel(); $('#cal').scrollIntoView({behavior:'smooth'}); }));
}

// ---------- 逐月表
function renderMonths(){
  const tb = $('#months tbody'); tb.innerHTML = '';
  for (const m of MONTHS){
    const tr = document.createElement('tr'); if (m.jie) tr.className='hit';
    const bz = m.bz.map(b=>`${b.gz}（${b.term} ${D.terms[b.term]? D.terms[b.term].slice(11,19):b.date} 起）`).join(' → ');
    tr.innerHTML = `<td>${m.i}</td><td>${m.start} ~ ${m.end}</td><td>${m.gz} · 命宫落${m.pal}</td><td><b>${m.ji} → ${m.jip}</b>${m.jie?' <span class="pill warn">同流年忌</span>':''}</td><td>${bz}</td>`;
    tb.appendChild(tr);
  }
}

// ---------- 逐年卡片（2027–2035）
function renderYears(){
  const el = $('#years'); el.innerHTML = '';
  for (const y of D.yearly.filter(y=>y.y>=2027 && y.y<=2035)){
    const t = D.yearText[String(y.y)]; if (!t) continue;
    const c = document.createElement('div'); c.className='yr';
    c.innerHTML = `<h3><span class="gz">${y.y} ${y.gz}</span><span>实岁 ${y.age} · 流年命宫 ${y.pal} · 忌 ${y.jis}→${y.jip}</span></h3>
      <div style="font-size:13px;font-weight:600">${t.title}</div>
      <div class="say">大白话：${t.say||''}</div>
      <p>${t.p}</p><p class="a"><b>规避：</b>${t.a}</p>`;
    el.appendChild(c);
  }
}

// ---------- 大限 × 大运（两条同尺度的轴，2021–2126）
function renderDual(){
  const el = $('#dual'); el.innerHTML='';
  const yMin = 2021, yMax = 2126, span = yMax - yMin + 1;
  const pct = (s,e) => `left:${(Math.max(s,yMin)-yMin)/span*100}%;width:${(Math.min(e,yMax)-Math.max(s,yMin)+1)/span*100}%`;
  const axis = (tag, cls, segs, minLen) => {
    const row = document.createElement('div'); row.className='ax';
    const nm = document.createElement('div'); nm.className='nm'; nm.innerHTML = `<b>${tag}</b><span>${cls==='d1'?'紫微 · 大限':'八字 · 大运'}</span>`; row.appendChild(nm);
    const bar = document.createElement('div'); bar.className='bars'; row.appendChild(bar);
    for (const g of segs){
      if (g.e < yMin || g.s > yMax) continue;
      const seg = document.createElement('i'); seg.className = cls + (g.cur?' on':'');
      seg.style.cssText = pct(g.s, g.e); seg.title = g.t;
      if ((Math.min(g.e,yMax) - Math.max(g.s,yMin) + 1)/span*100 >= minLen){
        const lb = document.createElement('span'); lb.className='lb'; lb.textContent = g.short; seg.appendChild(lb);
      }
      if (g.cur){ const m = document.createElement('u'); m.className='now'; m.style.left = `${(2026-yMin)/span*100}%`; bar.appendChild(m); }
      bar.appendChild(seg);
    }
    el.appendChild(row);
  };
  const zw = D.decadal.map(d => ({s:d.s, e:Math.min(d.e,2126), cls:'', short:`${d.gz}·${d.ji}忌`,
    cur: d.s<=2026 && d.e>=2026,
    t:`${d.r[0]}–${d.r[1]} 虚岁 · ${d.s}–${d.e} · ${d.gz} · 命宫落${d.pal} · 忌 ${d.ji}→${d.jip}`}));
  axis('紫微大限', 'd1', zw, 6);
  const dy = D.dayun.map(x => ({s:x.s, e:x.e, cls:'', short:`${x.gz} ${x.ten}`,
    cur: x.s<=2026 && x.e>=2026,
    t:`八字大运 ${x.gz}（${x.ten}）· ${x.s}–${x.e} · 约 ${x.s-1999}–${x.e-1999} 岁（逆排）`}));
  axis('八字大运', 'd2', dy, 6);
  const ticks = document.createElement('div'); ticks.className='ax ticks';
  ticks.innerHTML = `<div class="nm"></div><div class="tk">${[2021,2030,2040,2050,2060,2070,2080,2090,2100,2110,2120,2126].map(y=>`<span style="left:${(y-yMin)/span*100}%">${y}</span>`).join('')}</div>`;
  el.appendChild(ticks);
  const lg = document.createElement('div'); lg.className='legend2';
  lg.innerHTML = `<i class="sw d1"></i>紫微大限（虚岁，iztro 起限） <i class="sw d2"></i>八字大运（逆排，出生后 1 年 1 月 20 天起运） <i class="sw now"></i>2026 现在 · <span id="dualsum"></span> 虚岁 123 起（2121–2126）iztro 无大限，只列八字大运。两轴起点不同、无「换限必动」之说——叠在一起看的是「哪套口径在同一段时间同时提示」。`;
  const cur = el.querySelector('#dualsum') || lg.querySelector('#dualsum');
  const cz = D.decadal.find(d=>d.s<=2026&&d.e>=2026), cy = D.dayun.find(x=>x.s<=2026&&x.e>=2026);
  lg.querySelector('#dualsum').textContent = `当前：${cz?cz.gz+' '+cz.ji+'→'+cz.jip:''} ｜ ${cy?cy.gz+' '+cy.ten:''}`;
  el.appendChild(lg);
}

// ---------- 百年流年条带
function renderCentury(){
  const el = $('#century'); el.innerHTML='';
  // 按 10 列 × 10 行：2027..2126
  for (let row=0; row<10; row++){
    const tr = document.createElement('tr');
    for (let col=0; col<10; col++){
      const y = 2027 + row*10 + col; const z = D.yearly.find(x=>x.y===y);
      const td = document.createElement('td');
      td.dataset.y = y;
      const hit = z && (z.jip.startsWith('命宫')||z.jip.startsWith('迁移')||z.jip.startsWith('田宅')||z.jip.startsWith('夫妻'));
      td.className = (hit?'jihit ':'') + (y>=2027&&y<=2035?'':'far') + (y===2027?' cur':'');
      td.innerHTML = `<b>${y % 100}</b><small>${z?(z.gz+'·'+z.jip.split('(')[0]):''}</small>`;
      td.title = z ? `${y} ${z.gz} · 命宫 ${z.pal} · 忌 ${z.jis}→${z.jip}` : '';
      td.addEventListener('click', ()=>{ renderYearInfo(y); $$('#century td').forEach(x=>x.classList.remove('sel')); td.classList.add('sel'); });
      tr.appendChild(td);
    }
    el.appendChild(tr);
  }
  renderYearInfo(2027);
}
function renderYearInfo(y){
  const z = D.yearly.find(x=>x.y===y); const info = $('#yearinfo'); if (!z){ info.textContent=''; return; }
  const t = D.yearText[String(y)];
  const rel = z.rel && z.rel.length ? ' · 冲合刑害：' + z.rel.join('、') : '';
  info.innerHTML = `<b>${y} ${z.gz}</b> · 实岁 ${z.age} · 大限 ${z.dcl? z.dcl[0]+'–'+z.dcl[1] : '—'}${z.dclgz?'（'+z.dclgz+'）':''} · 流年命宫 <b>${z.pal}</b> · 忌 <b>${z.jis}→${z.jip}</b> · 禄 ${z.lu}（${z.qp}）· 八字 ${z.ten}${z.dy?' · 大运 '+z.dy:''}${rel}` + (y>=2079 ? ' <span class="pill">80 岁后只留标签</span>' : '') + (t ? `<div style="margin-top:4px"><b>${t.title}</b>：${t.p}</div>` : '');
}

// ---------- 大白话速览（先看这里）
function renderPlain(){
  const order = [['life','你是个什么样的人（本命）'],['now','现在走到哪了'],['y2027','2027 年怎么过'],['ten','往后十年'],['century','一百年的规律']];
  const el = $('#plain'); el.innerHTML='';
  for (const [k, h] of order){
    const items = (D.plain||{})[k]; if (!items || !items.length) continue;
    const c = document.createElement('div'); c.className='card';
    c.innerHTML = `<h3>${h}</h3>` + items.map(([b,s])=>`<div class="it"><b>${b}</b><span>${s}</span></div>`).join('');
    el.appendChild(c);
  }
}

// ---------- 规避清单
function renderPlaybook(){
  const el = $('#playbook'); el.innerHTML='';
  D.playbook.forEach((p,i)=>{
    const c = document.createElement('div'); c.className='card';
    c.innerHTML = `<h3>${['一','二','三','四','五','六','七','八'][i]}、${p.k}</h3><p class="why">${p.why}</p><div class="yrs">加严年份：${p.years}</div><ol>${p.items.map(x=>`<li>${x}</li>`).join('')}</ol>`;
    el.appendChild(c);
  });
}

// ---------- 声明与溯源
function renderFoot(){
  $('#decl').innerHTML = D.decl.map(x=>`<div>· ${x}</div>`).join('');
  $('#sources').innerHTML = D.sources.map(([f,d])=>`<tr><td><code>${f}</code></td><td>${d}</td></tr>`).join('');
  $('#counts').textContent = `数据：${D.meta.check.yearly} 个流年、${D.meta.check.decadal} 步大限、${D.meta.check.months} 个斗君月段、${D.meta.check.terms} 个节气、${D.meta.check.dayun} 步大运、黄历 ${D.meta.check.hl} 天；高危流日 ${D.meta.counts.hi}（三重 ${D.meta.counts.tri}）、宽口径 ${D.meta.counts.broad}。`;
}

renderPlain(); renderCal(); renderPanel(); renderHighDays(); renderMonths(); renderYears(); renderDual(); renderCentury(); renderPlaybook(); renderFoot();
"""


def html() -> str:
    data = build()
    js = JS.replace("__DATA__", json.dumps(data, ensure_ascii=False, separators=(",", ":")))
    legend = """<div class="legend">
      <span><i style="background:#fdecea;border-color:#e39287"></i>三重同星日（流日忌=流月忌=流年忌）</span>
      <span><i style="background:#fdf3e0;border-color:#e6c088"></i>高危流日（丁干日：流日忌 巨门→夫妻）</span>
      <span><i style="background:#fbf6df;border-color:#ead9a0"></i>宽口径（流日忌落 命/迁/田/夫妻）</span>
      <span><i style="background:#fff;border:1px dashed #c9a24a"></i>紫微流月换月（农历初一）</span>
      <span><i style="background:#fff;border:2px solid #7a4b12"></i>起点日（今天）</span>
    </div>"""
    tmpl = """<!DOCTYPE html>
<html lang="zh-Hans">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>百年推算 · 看板（2026-12-21 起）</title>
<style>__CSS__</style>
</head>
<body>
<header class="top"><div class="wrap">
  <h1>百年推算 · 可视化看板</h1>
  <p>王帅 · 八字 己卯 甲戌 丁酉 丙午（丁火） · 紫微 命宫辰 天机天梁科 文昌 铃星 · <span id="todayLabel"></span></p>
  <div class="decl"><b>性质声明</b>：传统术数（八字 / 紫微斗数）推演文本，<b>不是科学预测</b>，不替代医疗、投资、法律、职业判断；置信度按 03-cross-method 分级（流年级以下一律低）。<b>不写寿数 / 重大疾病 / 投资收益，不做「必须花钱化解」类建议。</b>详见页面底部 § 性质声明。</div>
</div></header>
<nav class="tabs"><div class="wrap">
  <a href="#plain-sec">先看这里 · 大白话</a><a href="#today">今天 · 下一步</a><a href="#cal-sec">逐日日历</a><a href="#highdays-sec">高危流日</a><a href="#months-sec">2027 逐月</a>
  <a href="#years-sec">2027–2035</a><a href="#century-sec">百年</a><a href="#playbook-sec">规避清单</a><a href="#decl-sec">声明与溯源</a>
</div></nav>
<main class="wrap">

<section id="plain-sec">
  <h2>先看这里 · 大白话速览 <small>不懂术语也能看：五张卡把命盘、现在、2027、十年、百年讲完 · 括号里是置信度</small></h2>
  <div id="plain" class="plain"></div>
  <p class="sub" style="margin-top:10px">下面是全部明细：先看「今天要做什么」→ 逐日日历 → 2027 逐月 → 逐年 → 百年 → 规避清单。想查哪个术语，点日历里任意一天会有白话解释。</p>
</section>

<section id="today">
  <h2>今天要做什么 <small>起点日 2026-12-21（周一）· 全部为低置信度「主题标签 + 防呆清单」</small></h2>
  <div class="cards">
    <div class="card"><h3>今天 · 三盘</h3>
      <div class="big">流月 · 流日命宫同落夫妻</div>
      <div class="kv">流日己巳 · 命宫落夫妻(寅) · 流日忌 <b>文曲→迁移(戌)</b>（叠本命迁移忌）</div>
      <div class="kv">流年丙午（到 2027-02-05）· 命宫福德(午) · 忌 <b>廉贞→仆役(酉)</b>（与大限忌同宫 = 双忌）</div>
      <div class="kv">流月庚子（2026-12-09~2027-01-07）· 命宫夫妻(寅) · 忌 <b>天同→财帛(子)</b></div>
    </div>
    <div class="card ok"><h3>今天 · 一句话</h3>
      <div class="big">谈事可以；文字先过一遍</div>
      <div class="kv">三盘点「关系 / 对外表达」；流日忌文曲→迁移：消息 / 合同 / 朋友圈发前过一遍，出门路上慢一点。大限 + 流年廉贞双忌仍压仆役：这两周和合作方 / 供应商少起口舌。</div>
    </div>
    <div class="card md"><h3>下一步 · 12 月剩余</h3>
      <div class="big">12-28（丙子）是本月的双忌日</div>
      <div class="kv">12-22 冬至 04:50:14 → 不订当日机票、不安排远行；12-23 文书日逐字复核；<b>12-28</b> 流年忌 + 流日忌同落仆役 → 不担保、不起口舌、不签陌生合同；能推的签字推到 <b>01-09 后</b>。</div>
    </div>
    <div class="card"><h3>跨年 · 不是元旦换年</h3>
      <div class="big">换年看时刻，不看 1 月 1 日</div>
      <div class="kv">01-05 22:09:58 小寒 → 八字换辛丑月；<b>01-08</b> 腊月初一 → 紫微辛丑流月（文昌忌→命宫）+ 2027 首个高危日丁亥；02-04 09:46:18 立春 → 八字换丁未年；<b>02-06</b> 正月初一 → 紫微换丁未流年（田宅 · 巨门忌→夫妻）。</div>
    </div>
    <div class="card hi"><h3>2027 全年 · 三个重点</h3>
      <div class="big">7 月最敏感 · 三重同星 7-07 / 17 / 27</div>
      <div class="kv">2027 丁未 = 沟通年（流年命宫田宅、巨门忌→夫妻）。7 月丁未流月：流月忌 = 流年忌 = 巨门→夫妻。其他高危月：1–2 月 / 10–11 月（文昌忌→命宫 文书月）、4 月（太阳忌→夫妻）、8 月（天机忌→命宫）、9 月（文曲忌→迁移 双曲忌）。</div>
    </div>
    <div class="card"><h3>怎么用</h3>
      <div class="big">文件别急签 · 大钱别急投 · 大事别急定</div>
      <div class="kv">看到「忌 / 高危」→ 去「规避清单」执行 1–2 条；不做开光 / 摆件 / 付费符。体检、看病、投资按事实与专业人士意见。两种口径各自换月、不可混说。</div>
      <div class="kv">不懂术语？最上面「先看这里 · 大白话」五张卡讲完；点日历任意一天，右侧有「白话解释」把当天的星、宫翻成人话。</div>
    </div>
  </div>
</section>

<section id="cal-sec">
  <h2>逐日日历：2026-12-21 → 2027-12-31 <small>点任意一天看详情（流日命宫、流日忌、流月、流年、黄历宜忌）</small></h2>
  __LEGEND__
  <div class="cal-wrap">
    <div id="cal" class="cal"></div>
    <aside id="panel" class="panel"></aside>
  </div>
</section>

<section id="highdays-sec">
  <h2>2027 高危流日（36 天） <small>丁干日：流日忌 巨门 → 夫妻；★ 三重同星 7-07 / 7-17 / 7-27</small></h2>
  <div class="tbl-scroll"><table class="t" id="highdays"><thead><tr><th>日期</th><th>流日干支</th><th>流日忌 → 落宫</th><th>流月 · 流月忌</th><th></th></tr></thead><tbody></tbody></table></div>
  <p class="sub" style="margin-top:8px">「高危」= 流日忌星等于流年忌星（巨门）且落本命 命 / 迁 / 田 / 夫妻 四宫。宽口径（流日忌落这四宫，含不同星，182 天）在日历里用浅黄标出；完整表见 07-forecast/tables/key-days-2027.md。</p>
</section>

<section id="months-sec">
  <h2>2027 逐月：<span style="font-size:14px">[紫微·斗君] 流月 × [八字·节气] 月柱</span> <small>紫微农历初一切换；八字按交节时刻换（时刻前仍属前月）</small></h2>
  <p class="sub">怎么读：<b>「流月忌 → 落宫」</b>就是「这个月最容易卡的点」落到你命盘哪一宫；浅黄色行 = 高危月（流月忌 = 流年忌，或落命 / 迁 / 田 / 夫妻）。例：7 月 丁未月 巨门 → 夫妻 = 和流年忌同一颗星，全年最敏感；1–2 月、10–11 月 文昌 → 命宫 = 文书月，合同 / 汇报逐字看。</p>
  <div class="tbl-scroll"><table class="t" id="months"><thead><tr><th>#</th><th>紫微流月区间（斗君）</th><th>流月干支 · 命宫落本命宫</th><th>流月忌 → 落宫</th><th>八字月柱（节气 · 交节时刻）</th></tr></thead><tbody></tbody></table></div>
</section>

<section id="years-sec">
  <h2>2027–2035 逐年：预言 + 规避 <small>流年级，置信度：低；文字与 07-forecast/README.md §3.2 同源 · 每张卡先给一句「大白话」</small></h2>
  <div id="years" class="years"></div>
</section>

<section id="century-sec">
  <h2>百年：大限 × 大运双轨 <small>紫微大限 10 段（虚岁）+ 八字大运逆排（日历年）；2021 起 · 蓝条 = 紫微十年一段，橙条 = 八字十年一柱</small></h2>
  <p class="sub">怎么读：两条都是「十年一换」的底色——蓝条（紫微大限）看这十年哪一宫当主角、哪颗星化忌（大白话：这十年的主题 + 最容易卡的点）；橙条（八字大运）看这十年的十神（正财 / 偏财 = 钱；食神 / 伤官 = 输出；比肩 / 劫财 = 合作与竞争）。两条同时指向同一件事，才把它当「较稳的提示」（置信度可提到中）。</p>
  <div class="tl" id="dual"></div>
  <h2 style="margin-top:22px">百年流年条带：2027–2126 <small>点格子看该年（格内：年份后两位 + 干支 + 流年忌落宫；浅橙 = 流年忌落 命/迁/田/夫妻）</small></h2>
  <div class="tbl-scroll"><table class="century" id="century"></table></div>
  <div class="cinfo" id="yearinfo"></div>
  <p class="sub" style="margin-top:8px">2036 起只留主题标签；约 2079 年（实岁 80）起只留标签、不再写逐年建议。完整 100 行见 07-forecast/tables/yearly-100.md。</p>
  <div class="cinfo" style="margin-top:8px"><b>白话看这张表：</b>流年化忌（小角标里的星）只落在 6 个宫——<b>财帛</b>每 5 年一次（尾数 0 / 5：2030、2035、2040…），<b>迁移</b>逢 9（2029、2039…），<b>命宫</b>逢 8 / 逢 1，<b>夫妻</b>逢 7 / 逢 4（2034 最强），<b>仆役</b>逢 6（2036…），<b>子女</b>逢 2 / 逢 3。八字流年十神 10 年一循环（2027 比肩 → 2028 伤官 → …）。12 年 × 10 年 = 60 年一甲子 → 只给主题词，不给逐年建议。</div>
</section>

<section id="playbook-sec">
  <h2>规避清单（8 类） <small>与 07-forecast/avoidance-playbook.md 同源；每条 30 秒内可执行</small></h2>
  <div class="pb" id="playbook"></div>
</section>

<section id="decl-sec">
  <h2>性质声明与数据溯源</h2>
  <div class="decl" id="decl" style="margin-top:0"></div>
  <details class="src" style="margin-top:12px"><summary>数据文件（点开）</summary>
    <table class="t" style="margin-top:8px"><thead><tr><th>文件</th><th>内容</th></tr></thead><tbody id="sources"></tbody></table>
    <p class="sub" id="counts" style="margin-top:8px"></p>
    <p class="sub">生成：<code class="kbd">python3 07-forecast/build_dashboard.py</code> · 排盘：iztro 2.5.8（紫微）+ lunar_python 1.4.9（八字 / 黄历）· 看板为单文件，离线可用。</p>
  </details>
  <footer>相关：<a href="README.md">07-forecast/README.md</a>（百年总纲） · <a href="avoidance-playbook.md">avoidance-playbook.md</a>（规避清单全文） · <a href="key-dates.md">key-dates.md</a>（关键日） · <a href="../05-archive/2026-12-21-起点与剩余窗口.md">2026-12-21 起点与剩余窗口</a> · <a href="../08-world-fortune/README.md">08-world-fortune</a>（世界百年 · 民俗文本）。<br>本页不更新：起点日 2026-12-21 的窗口固定在这里，之后请照同法重跑脚本或看 05-archive/。</footer>
</section>

</main>
<script>
__JS__
</script>
</body>
</html>
"""
    page = tmpl.replace("__CSS__", CSS).replace("__LEGEND__", legend).replace("__JS__", js)
    return page


def check() -> bool:
    need = ["ziwei_yearly_2027_2126.json", "ziwei_decadal.json", "ziwei_monthly_2027.json",
            "ziwei_key_days_2027.json", "bazi_yearly_2027_2126.json", "bazi_dayun.json",
            "solar_terms_2027.json", "bazi_monthly_2027.json", "huangli_2027.json"]
    ok = True
    for n in need:
        p = DATA / n
        print(("OK  " if p.exists() else "MISS"), n)
        ok &= p.exists()
    print(("OK  " if APPENDIX.exists() else "MISS"), "appendix_data.json")
    return ok and APPENDIX.exists()


def main() -> None:
    global TMP_HUANGLI
    ap = argparse.ArgumentParser(description="百年推算可视化看板生成")
    ap.add_argument("--out", default=str(OUT))
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--huangli-tmp", default="", help="2026-12-15..2027-01-10 黄历 JSON（可选）")
    a = ap.parse_args()
    if a.huangli_tmp:
        TMP_HUANGLI = Path(a.huangli_tmp)
    if a.check:
        sys.exit(0 if check() else 1)
    if not check():
        sys.exit(1)
    page = html()
    Path(a.out).write_text(page, encoding="utf-8")
    print(f"已写入 {a.out}（{len(page.encode('utf-8')) // 1024} KB）")


if __name__ == "__main__":
    main()
