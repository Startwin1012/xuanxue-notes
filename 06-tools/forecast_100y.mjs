#!/usr/bin/env node
/**
 * 紫微百年推算引擎（iztro 2.5.8）
 *
 * 用法（从本仓库根目录）:
 *   node 06-tools/forecast_100y.mjs --out 07-forecast/data
 * 可选: --iztro <iztro/lib/index.js 绝对路径>
 *       默认按 IZTRO_PATH 环境变量 → 同级 ziweidoushu-repos 候选路径 → 本地 node_modules 查找
 *
 * 输出（--out 目录, 默认 07-forecast/data）:
 *   ziwei_yearly_2027_2126.json   100 个流年（2027–2126）
 *   ziwei_decadal.json            大限（虚岁 23 起，至 122 岁）
 *   ziwei_monthly_2027.json       2027 年 12 个斗君流月（逐日扫描切换点）
 *   ziwei_key_days_2027.json      2027 年高危月 / 高危日
 *
 * 口径备注（实测 iztro 2.5.8）:
 *   - 本命宫 index 0..11 = 寅..丑；palaces[i].name 为 本命宫名
 *   - horoscope(date, 1).<scope>.index 即该 scope 命宫所在的 palaces 下标
 *     （例如 2026-11-26 yearly.index=4 → palaces[4] = 福德(午)）
 *   - horizon「流年」在 iztro 中按农历正月初一换年（不是 1 月 1 日也不是立春）:
 *     2026-12-31 / 2027-01-15 仍是 丙午; 2027-02-06 正月初一 起 丁未
 *   - 流月按 斗君 = 农历每月初一 切换（实测 2027-01-08 起 辛丑, 2027-02-06 起 壬寅）
 *   - 大限按 iztro 虚岁（palaces[i].decadal.range）: 虚岁 33 起 丁丑（2031 年，虚岁 33 = 日历年 1999+33-1）
 *   - mutagen 数组固定顺序 [禄, 权, 科, 忌]
 *   - 流年岁前/将前十二神 yearlyDecStar 数组按 寅..丑（palaces 下标）排列
 */

import { existsSync, mkdirSync, writeFileSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const REPO_ROOT = path.resolve(__dirname, '..');

const BIRTH_SOLAR = '1999-10-12';
const BIRTH_TIME_INDEX = 6; // 午时（真太阳时 11:49:58）
const BIRTH_YEAR = 1999;
const GENDER = '男';

const MUTAGEN_KEYS = ['lu', 'quan', 'ke', 'ji'];
const MUTAGEN_ZH = ['禄', '权', '科', '忌'];

// 十天干四化（禄/权/科/忌）—— iztro data/heavenlyStems.js 默认表（天纪/中州通行），
// 仅用于虚岁 >122 时 iztro decadal.index=-1 的大限干支四化回查
const STEM_MUTAGEN = {
  甲: ['廉贞', '破军', '武曲', '太阳'],
  乙: ['天机', '天梁', '紫微', '太阴'],
  丙: ['天同', '天机', '文昌', '廉贞'],
  丁: ['太阴', '天同', '天机', '巨门'],
  戊: ['贪狼', '太阴', '右弼', '天机'],
  己: ['武曲', '贪狼', '天梁', '文曲'],
  庚: ['太阳', '武曲', '太阴', '天同'],
  辛: ['巨门', '太阳', '文曲', '文昌'],
  壬: ['天梁', '紫微', '左辅', '武曲'],
  癸: ['破军', '巨门', '太阴', '贪狼'],
};

function mutagenForStem(ctx, stem) {
  const table = STEM_MUTAGEN[stem];
  if (!table) throw new Error(`未知天干: ${stem}`);
  return table;
}

function parseArgs(argv) {
  const args = { out: path.join(REPO_ROOT, '07-forecast', 'data'), iztro: null };
  for (let i = 0; i < argv.length; i += 1) {
    if (argv[i] === '--out') args.out = path.resolve(argv[i + 1]);
    else if (argv[i] === '--iztro') args.iztro = argv[i + 1];
  }
  return args;
}

function resolveIztro(customPath) {
  const candidates = [];
  if (customPath) candidates.push(customPath);
  if (process.env.IZTRO_PATH) candidates.push(process.env.IZTRO_PATH);
  candidates.push(
    path.join(REPO_ROOT, 'node_modules', 'iztro', 'lib', 'index.js'),
    path.join(
      REPO_ROOT,
      '..',
      'ziweidoushu-repos',
      'minutes1125-star__ZIWEIDOUSHU',
      'node_modules',
      'iztro',
      'lib',
      'index.js',
    ),
    path.join(
      '/Users/startwin/Desktop/CC工作台/ziweidoushu-repos',
      'minutes1125-star__ZIWEIDOUSHU',
      'node_modules',
      'iztro',
      'lib',
      'index.js',
    ),
  );
  const hit = candidates.find((p) => existsSync(p));
  if (!hit) {
    throw new Error(
      '找不到 iztro/lib/index.js，请用 --iztro 指定，或设置 IZTRO_PATH 环境变量',
    );
  }
  return hit;
}

async function loadIztro(customPath) {
  const resolved = resolveIztro(customPath);
  const mod = await import(pathToFileURL(resolved).href);
  if (!mod.astro) throw new Error(`iztro 模块无 astro 导出: ${resolved}`);
  return { astro: mod.astro, resolved };
}

const pad2 = (n) => String(n).padStart(2, '0');
const fmtDate = (d) =>
  `${d.getUTCFullYear()}-${pad2(d.getUTCMonth() + 1)}-${pad2(d.getUTCDate())}`;
const addDays = (ymd, n) => {
  const [y, m, d] = ymd.split('-').map(Number);
  return fmtDate(new Date(Date.UTC(y, m - 1, d + n)));
};
const eachDay = (startYmd, endYmd, fn) => {
  let cur = startYmd;
  while (cur <= endYmd) {
    fn(cur);
    cur = addDays(cur, 1);
  }
};

function buildContext(astrolabe) {
  const palaces = astrolabe.palaces;
  const starLoc = {};
  palaces.forEach((p) => {
    [...p.majorStars, ...p.minorStars].forEach((s) => {
      starLoc[s.name] = p.index;
    });
  });
  const byName = {};
  palaces.forEach((p) => {
    byName[p.name] = p;
  });
  return { astrolabe, palaces, starLoc, byName };
}

function palaceShort(p) {
  // 「命宫(辰)」；命宫身宫同宫时仍写作 命宫
  return `${p.name}(${p.earthlyBranch})`;
}

function mutagenLanded(ctx, mutagenArray) {
  const out = {};
  for (let i = 0; i < 4; i += 1) {
    const star = mutagenArray[i];
    const loc = ctx.starLoc[star];
    const p = loc === undefined ? null : ctx.palaces[loc];
    out[MUTAGEN_ZH[i]] = star;
    out[`${MUTAGEN_KEYS[i]}Star`] = star;
    out[`${MUTAGEN_KEYS[i]}PalaceIndex`] = loc === undefined ? null : loc;
    out[`${MUTAGEN_KEYS[i]}Palace`] = p ? p.name : null;
    out[`${MUTAGEN_KEYS[i]}PalaceBranch`] = p ? p.earthlyBranch : null;
    out[`${MUTAGEN_KEYS[i]}PalaceLabel`] = p ? palaceShort(p) : null;
  }
  return out;
}

function decStarToObject(ctx, namesArray) {
  const obj = {};
  for (let i = 0; i < 12; i += 1) {
    const name = namesArray[i];
    if (!name) continue;
    const p = ctx.palaces[i];
    obj[name] = { palaceIndex: i, palace: p.name, branch: p.earthlyBranch, label: palaceShort(p) };
  }
  return obj;
}

function yearlyStarsToObject(ctx, starsPerPalace) {
  const obj = {};
  starsPerPalace.forEach((arr, i) => {
    const p = ctx.palaces[i];
    arr.forEach((s) => {
      obj[s.name] = {
        palaceIndex: i,
        palace: p.name,
        branch: p.earthlyBranch,
        label: palaceShort(p),
        type: s.type || null,
      };
    });
  });
  return obj;
}

function inspectDate(ctx, ymd, timeIndex = 1) {
  const h = ctx.astrolabe.horoscope(ymd, timeIndex);
  const y = h.yearly;
  const m = h.monthly;
  const d = h.daily;
  const dc = h.decadal;
  const yearlyPalace = ctx.palaces[y.index];
  const monthlyPalace = ctx.palaces[m.index];
  const dailyPalace = ctx.palaces[d.index];
  return {
    ymd,
    lunarDate: h.lunarDate,
    decadalIndex: dc.index,
    decadalStem: dc.heavenlyStem,
    decadalBranch: dc.earthlyBranch,
    decadalMutagen: dc.mutagen,
    yearlyStem: y.heavenlyStem,
    yearlyBranch: y.earthlyBranch,
    yearlyIndex: y.index,
    yearlyPalaceName: yearlyPalace.name,
    yearlyPalaceBranch: yearlyPalace.earthlyBranch,
    yearlyMutagen: y.mutagen,
    yearlyDecStar: y.yearlyDecStar,
    yearlyStars: y.stars,
    monthlyStem: m.heavenlyStem,
    monthlyBranch: m.earthlyBranch,
    monthlyIndex: m.index,
    monthlyPalaceName: monthlyPalace.name,
    monthlyPalaceBranch: monthlyPalace.earthlyBranch,
    monthlyMutagen: m.mutagen,
    monthlyStars: m.stars,
    dailyStem: d.heavenlyStem,
    dailyBranch: d.earthlyBranch,
    dailyIndex: d.index,
    dailyPalaceName: dailyPalace.name,
    dailyPalaceBranch: dailyPalace.earthlyBranch,
    dailyMutagen: d.mutagen,
    dailyStars: d.stars,
    nominalAge: h.age ? h.age.nominalAge : null,
  };
}

function buildYearly(ctx, startYear, endYear) {
  const out = [];
  for (let year = startYear; year <= endYear; year += 1) {
    const ymd = `${year}-06-15`;
    const h = ctx.astrolabe.horoscope(ymd, 1);
    const y = h.yearly;
    const dc = h.decadal;
    const nominalAge = h.age ? h.age.nominalAge : null;
    // horoscope.decadal 无 range；iztro 在虚岁 >122 时 decadal.index = -1（宫干为 jia子 占位），
    // 故按 nominalAge 反查本命 palaces[i].decadal.range 取该年大限（与 iztro 一致口径）
    const dcPalace = nominalAge === null
      ? null
      : ctx.palaces.find(
        (p) => nominalAge >= p.decadal.range[0] && nominalAge <= p.decadal.range[1],
      );
    const dcIndex = dcPalace ? dcPalace.index : dc.index;
    const dcNatal = dcIndex >= 0 ? ctx.palaces[dcIndex] : null;
    const dcStem = dcNatal ? dcNatal.decadal.heavenlyStem : dc.heavenlyStem;
    const dcBranch = dcNatal ? dcNatal.decadal.earthlyBranch : dc.earthlyBranch;
    const dcMutagen = dcNatal ? mutagenForStem(ctx, dcStem) : dc.mutagen;
    // iztro 虚岁 >122（日历年 2121+）已超出大限表（palaces 里的 range 最大 113–122）:
    // 沿用最后一步大限 己巳（虚岁 113–122），字段 decadalBeyondTable=true 标注为外推
    let dcFinal = {
      dcNatal,
      stem: dcStem,
      branch: dcBranch,
      mutagen: dcMutagen,
      index: dcIndex,
      beyondTable: false,
    };
    if (!dcFinal.dcNatal) {
      const last = ctx.palaces.find((p) => p.decadal.range[1] === 122);
      const ls = last.decadal.heavenlyStem;
      dcFinal = {
        dcNatal: last,
        stem: ls,
        branch: last.decadal.earthlyBranch,
        mutagen: mutagenForStem(ctx, ls),
        index: last.index,
        beyondTable: true,
      };
    }
    const yp = ctx.palaces[y.index];
    const mut = mutagenLanded(ctx, y.mutagen);
    out.push({
      year,
      age: year - BIRTH_YEAR, // 周岁（日历年）
      nominalAgeIztro: h.age ? h.age.nominalAge : null,
      ganzhi: y.heavenlyStem + y.earthlyBranch,
      stem: y.heavenlyStem,
      branch: y.earthlyBranch,
      yearlyPalaceIndex: y.index,
      yearlyPalaceName: `${palaceShort(yp)} · 流年命宫`,
      yearlyPalaceBranch: yp.earthlyBranch,
      yearlyPalaceNatalName: yp.name,
      mutagen: { 禄: mut.禄, 权: mut.权, 科: mut.科, 忌: mut.忌 },
      luoPalace: mut.luPalaceLabel,
      quanPalace: mut.quanPalaceLabel,
      kePalace: mut.kePalaceLabel,
      jiPalace: mut.jiPalaceLabel,
      suiqian12: decStarToObject(ctx, y.yearlyDecStar.suiqian12),
      jiangqian12: decStarToObject(ctx, y.yearlyDecStar.jiangqian12),
      yearlyStars: yearlyStarsToObject(ctx, y.stars),
      decadal: {
        range: [dcFinal.dcNatal.decadal.range[0], dcFinal.dcNatal.decadal.range[1]],
        rangeHeavenlyStem: dcFinal.stem,
        rangeEarthlyBranch: dcFinal.branch,
        palaceIndex: dcFinal.index,
        palaceName: `${palaceShort(dcFinal.dcNatal)}`,
        name: `${palaceShort(dcFinal.dcNatal)} ${dcFinal.stem}${dcFinal.branch} 大限`,
        mutagen: {
          禄: dcFinal.mutagen[0],
          权: dcFinal.mutagen[1],
          科: dcFinal.mutagen[2],
          忌: dcFinal.mutagen[3],
        },
        beyondTable: dcFinal.beyondTable,
        note: dcFinal.beyondTable
          ? '虚岁 >122，超出 iztro 大限表（表止 113–122 己巳），沿用最后一步大限外推'
          : undefined,
      },
      sampleDate: ymd,
      note: 'iztro 流年以农历正月初一切换（约公历 2 月上旬），非 1 月 1 日',
    });
  }
  return out;
}

function buildDecadal(ctx) {
  const out = [];
  // 取覆盖 2027-2126 的大限：虚岁 23（丙寅，2021 起）到 虚岁 122（己巳，2119 起）
  const steps = ctx.palaces
    .filter((p) => p.decadal.range[1] >= 23)
    .sort((a, b) => a.decadal.range[0] - b.decadal.range[0]);
  for (const p of steps) {
    const [lo, hi] = p.decadal.range;
    const startYear = BIRTH_YEAR + lo - 1; // iztro 虚岁：虚岁 33 ↔ 2031
    const endYear = BIRTH_YEAR + hi - 1;
    // 用该大限起始年的 6-15 调用 horoscope 取该大限的四化（iztro 返回 decadal.mutagen）
    const h = ctx.astrolabe.horoscope(`${startYear}-06-15`, 1);
    const dc = h.decadal;
    const mut = mutagenLanded(ctx, dc.mutagen);
    const stepIndex = ctx.palaces.findIndex(
      (q) => q.decadal.range[0] === lo && q.decadal.range[1] === hi,
    );
    out.push({
      range: [lo, hi],
      stepIndex,
      heavenStem: p.decadal.heavenlyStem,
      stem: p.decadal.heavenlyStem,
      branch: p.decadal.earthlyBranch,
      palaceIndex: stepIndex,
      palaceName: p.name,
      palaceBranch: p.earthlyBranch,
      palaceLabel: palaceShort(p),
      mutagen: { 禄: mut.禄, 权: mut.权, 科: mut.科, 忌: mut.忌 },
      luoPalace: mut.luPalaceLabel,
      quanPalace: mut.quanPalaceLabel,
      kePalace: mut.kePalaceLabel,
      jiPalace: mut.jiPalaceLabel,
      startYear,
      endYear,
      note:
        'iztro 大限按虚岁（palace.decadal.range）切换，虚岁 N ↔ 日历年 1999+N-1；'
        + '大限四化取 horoscope(startYear).decadal.mutagen',
    });
  }
  return out;
}

function buildMonthly2027(ctx) {
  // 逐日扫描 2027-01-01..2027-12-31 的流月干支切换点
  const segments = [];
  let prevKey = null;
  eachDay('2027-01-01', '2027-12-31', (ymd) => {
    const x = inspectDate(ctx, ymd, 1);
    const key = [
      x.monthlyStem + x.monthlyBranch,
      x.monthlyIndex,
      x.yearlyStem + x.yearlyBranch,
    ].join('|');
    if (key !== prevKey) {
      segments.push({ start: ymd, sample: x });
      prevKey = key;
    }
  });
  // 为了给第一个流月确定 true 起点，再往前扫 2026-12-15..2026-12-31
  let preStart = null;
  let prePrevKey = null;
  eachDay('2026-12-01', '2026-12-31', (ymd) => {
    const x = inspectDate(ctx, ymd, 1);
    const key = [
      x.monthlyStem + x.monthlyBranch,
      x.monthlyIndex,
      x.yearlyStem + x.yearlyBranch,
    ].join('|');
    if (key !== prePrevKey) preStart = ymd; // 记录最后一次切换（即 12 月内的起点）
    prePrevKey = key;
  });
  // 判断 2027-01-01 时流月是否跨 2026：若 12-31 与 1-1 同月，则起点为 preStart
  const jan1 = segments[0].sample;
  const dec31 = inspectDate(ctx, '2026-12-31', 1);
  const crosses2026 =
    dec31.monthlyStem + dec31.monthlyBranch === jan1.monthlyStem + jan1.monthlyBranch;
  const starts = segments.map((s) => s.start);
  if (crosses2026) starts[0] = preStart;

  const months = segments.map((s, i) => {
    const from = starts[i];
    const to = i + 1 < starts.length ? addDays(starts[i + 1], -1) : '2027-12-31';
    const x = s.sample;
    const mut = mutagenLanded(ctx, x.monthlyMutagen);
    const yp = ctx.palaces[x.yearlyIndex];
    return {
      index: i + 1,
      approxStart: from,
      approxEnd: to,
      stem: x.monthlyStem,
      branch: x.monthlyBranch,
      monthlyPalaceIndex: x.monthlyIndex,
      monthlyPalaceLabel: palaceShort(ctx.palaces[x.monthlyIndex]),
      mutagen: { 禄: mut.禄, 权: mut.权, 科: mut.科, 忌: mut.忌 },
      luoPalace: mut.luPalaceLabel,
      quanPalace: mut.quanPalaceLabel,
      kePalace: mut.kePalaceLabel,
      jiPalace: mut.jiPalaceLabel,
      yearlyStem: x.yearlyStem,
      yearlyBranch: x.yearlyBranch,
      yearlyPalace: `${palaceShort(yp)} · 流年命宫`,
      jiIsYearlyJi: mut.忌 === ctx.astrolabe.horoscope(from, 1).yearly.mutagen[3],
      mainTheme: buildMonthlyTheme(ctx, x, mut, yp),
      scope: '紫微·斗君（农历每月初一切换，iztro monthly）',
    };
  });
  return {
    year: 2027,
    scopeNote:
      '流月按 iztro monthly（斗君）逐日扫描得切换点；2027-01-01 起首月跨 2026-12 年尾（丙午年辛丑月）',
    months,
  };
}

function buildMonthlyTheme(ctx, x, mut, yp) {
  const parts = [];
  parts.push(`流月命宫落${palaceShort(ctx.palaces[x.monthlyIndex])}`);
  parts.push(`月忌 ${mut.忌}→${mut.jiPalaceLabel}`);
  if (mut.禄) parts.push(`月禄 ${mut.禄}→${mut.luPalaceLabel}`);
  parts.push(`（流年 ${x.yearlyStem}${x.yearlyBranch}·流年命宫${palaceShort(yp)}）`);
  return parts.join('；');
}

function buildKeyDays2027(ctx) {
  const YEAR = 2027;
  const yearJiStar = ctx.astrolabe.horoscope(`${YEAR}-06-15`, 1).yearly.mutagen[3]; // 2027 丁未 → 巨门
  const WATCH = ['命宫', '迁移', '田宅', '夫妻'];
  const watchIdx = new Set(WATCH.map((n) => ctx.byName[n].index));
  const jiPalaceOf = (mutArr) => {
    const loc = ctx.starLoc[mutArr[3]];
    return loc === undefined ? -1 : loc;
  };

  // --- 流月级：流月忌 == 流年忌 或 流月忌落 命/迁/田/夫妻 ---
  const monthlyHits = [];
  // 用 monthly 扫描得到的同一天序列
  eachDay('2027-01-01', '2027-12-31', (ymd) => {
    const x = inspectDate(ctx, ymd, 1);
    const locM = jiPalaceOf(x.monthlyMutagen);
    const sameAsYear = x.monthlyMutagen[3] === yearJiStar;
    const inWatch = watchIdx.has(locM);
    if (sameAsYear || inWatch) {
      const p = ctx.palaces[locM];
      monthlyHits.push({
        date: ymd,
        monthlyGanZhi: x.monthlyStem + x.monthlyBranch,
        yearlyGanZhi: x.yearlyStem + x.yearlyBranch,
        monthlyJiStar: x.monthlyMutagen[3],
        monthlyJiPalace: palaceShort(p),
        yearlyJiStar: x.yearlyMutagen[3],
        condition: [
          sameAsYear ? '流月忌=流年忌' : null,
          inWatch ? `流月忌落${p.name}` : null,
        ].filter(Boolean),
      });
    }
  });
  // 折叠为月段（月内同条件连续日期）
  const monthlySegments = [];
  for (const hit of monthlyHits) {
    const last = monthlySegments[monthlySegments.length - 1];
    const prevDay = addDays(hit.date, -1);
    if (last && last.lastDate === prevDay && last.monthlyGanZhi === hit.monthlyGanZhi) {
      last.endDate = hit.date;
      last.lastDate = hit.date;
      last.days += 1;
    } else {
      monthlySegments.push({
        startDate: hit.date,
        endDate: hit.date,
        lastDate: hit.date,
        days: 1,
        monthlyGanZhi: hit.monthlyGanZhi,
        yearlyGanZhi: hit.yearlyGanZhi,
        monthlyJiStar: hit.monthlyJiStar,
        monthlyJiPalace: hit.monthlyJiPalace,
        yearlyJiStar: hit.yearlyJiStar,
        condition: hit.condition,
      });
    }
  }
  monthlySegments.forEach((s) => delete s.lastDate);

  // --- 流日级：流日忌 == 流年忌（巨门）且落 命/迁/田/夫妻 → 高危日 ---
  //     另记录「流日忌落 命/迁/田/夫妻」的全部日期（宽口径，供文档节选）
  const highRiskDays = [];
  const broadDays = [];
  eachDay('2027-01-01', '2027-12-31', (ymd) => {
    const x = inspectDate(ctx, ymd, 1);
    const locD = jiPalaceOf(x.dailyMutagen);
    if (!watchIdx.has(locD)) return;
    const p = ctx.palaces[locD];
    const sameAsYear = x.dailyMutagen[3] === yearJiStar;
    const row = {
      date: ymd,
      dayGanZhi: x.dailyStem + x.dailyBranch,
      dailyJiStar: x.dailyMutagen[3],
      dailyJiPalace: palaceShort(p),
      dailyJiPalaceNatal: p.name,
      yearlyJiStar: x.yearlyMutagen[3],
      sameAsYearlyJi: sameAsYear,
      monthlyGanZhi: x.monthlyStem + x.monthlyBranch,
      monthlyJiStar: x.monthlyMutagen[3],
      triplesAllJi: sameAsYear && x.monthlyMutagen[3] === yearJiStar,
    };
    broadDays.push(row);
    if (sameAsYear) highRiskDays.push(row);
  });

  const tripleDays = highRiskDays.filter((r) => r.triplesAllJi).map((r) => r.date);

  return {
    year: YEAR,
    yearlyGanZhi: '丁未',
    yearJiStar,
    watchPalaces: WATCH.map((n) => palaceShort(ctx.byName[n])),
    criteria: {
      monthly: '流月忌星 == 流年忌星（巨门），或流月忌落本命 命宫(辰)/迁移(戌)/田宅(未)/夫妻(寅)',
      dailyHighRisk:
        '流日忌星 == 流年忌星（巨门）且流日忌落本命 命宫(辰)/迁移(戌)/田宅(未)/夫妻(寅)',
      dailyBroad:
        '流日忌落本命 命宫(辰)/迁移(戌)/田宅(未)/夫妻(寅)（宽口径，含不同星）',
      triple: '流日忌 == 流月忌 == 流年忌（三重同星）',
    },
    monthlyHitSegments: monthlySegments,
    highRiskDays,
    highRiskDayCount: highRiskDays.length,
    tripleDays,
    broadDayCount: broadDays.length,
    broadDays: broadDays.map((r) => `${r.date} ${r.dailyJiStar}→${r.dailyJiPalaceNatal}`),
    scopeNote:
      '紫微·斗君流月 + iztro 流日（horoscope(date,1).daily）；流年以农历正月初一切换：2027-01-01..2027-02-05 仍属丙午年流年',
  };
}

function selfCheck(ctx, yearly) {
  // 旧文已知点（02-ziwei/README.md §四、05-archive/2026-12-window.md）
  const known = [
    { year: 2026, ganzhi: '丙午', palace: '福德', ji: '廉贞', mut: ['天同', '天机', '文昌', '廉贞'] },
    { year: 2027, ganzhi: '丁未', palace: '田宅', ji: '巨门', mut: ['太阴', '天同', '天机', '巨门'] },
    { year: 2028, ganzhi: '戊申', palace: '官禄', ji: '天机', mut: ['贪狼', '太阴', '右弼', '天机'] },
    { year: 2029, ganzhi: '己酉', palace: '仆役', ji: '文曲', mut: ['武曲', '贪狼', '天梁', '文曲'] },
    { year: 2030, ganzhi: '庚戌', palace: '迁移', ji: '天同', mut: ['太阳', '武曲', '太阴', '天同'] },
  ];
  const results = [];
  for (const k of known) {
    const h = ctx.astrolabe.horoscope(`${k.year}-06-15`, 1);
    const y = h.yearly;
    const yp = ctx.palaces[y.index];
    const mut = y.mutagen;
    const jiLoc = ctx.starLoc[mut[3]];
    const jiP = ctx.palaces[jiLoc];
    const pass =
      y.heavenlyStem + y.earthlyBranch === k.ganzhi &&
      yp.name === k.palace &&
      mut[3] === k.ji &&
      mut.join('/') === k.mut.join('/');
    results.push({
      year: k.year,
      got: `${y.heavenlyStem}${y.earthlyBranch} 流年命宫=${palaceShort(yp)} `
        + `四化=${mut.join('/')} 忌落=${palaceShort(jiP)}`,
      expected: `${k.ganzhi} 流年命宫=${k.palace} 四化=${k.mut.join('/')} 忌=${k.ji}`,
      pass,
    });
  }
  return results;
}

async function main() {
  const argv = process.argv.slice(2);
  if (argv.includes('--help') || argv.includes('-h')) {
    console.log('node 06-tools/forecast_100y.mjs --out 07-forecast/data [--iztro <path>]');
    return;
  }
  const args = parseArgs(argv);
  const { astro, resolved } = await loadIztro(args.iztro);
  const astrolabe = astro.bySolar(BIRTH_SOLAR, BIRTH_TIME_INDEX, GENDER, true, 'zh-CN');
  const ctx = buildContext(astrolabe);
  mkdirSync(args.out, { recursive: true });

  const yearly = buildYearly(ctx, 2027, 2126);
  const decadal = buildDecadal(ctx);
  const monthly = buildMonthly2027(ctx);
  const keyDays = buildKeyDays2027(ctx);
  const checks = selfCheck(ctx, yearly);

  // 年度表 100 行体积大，用紧凑序列化；其余小文件缩进便于人读
  const write = (name, obj, pretty = true) => {
    const p = path.join(args.out, name);
    writeFileSync(p, pretty ? JSON.stringify(obj, null, 1) : JSON.stringify(obj), 'utf8');
    console.log(`wrote ${p}`);
  };
  write('ziwei_yearly_2027_2126.json', yearly, false);
  write('ziwei_decadal.json', decadal);
  write('ziwei_monthly_2027.json', monthly);
  write('ziwei_key_days_2027.json', keyDays);

  console.log(`iztro: ${resolved}`);
  console.log('self-check 2026–2030 known points:');
  for (const c of checks) {
    console.log(`  ${c.pass ? 'PASS' : 'FAIL'} ${c.year} got[${c.got}] want[${c.expected}]`);
  }
  console.log(`yearly rows: ${yearly.length}; decadal steps: ${decadal.length}`);
  console.log(`monthly 2027 segments: ${monthly.months.length}`);
  console.log(
    'key days: '
      + `monthly segments ${keyDays.monthlyHitSegments.length}, `
      + `highRisk ${keyDays.highRiskDayCount}, broad ${keyDays.broadDayCount}, `
      + `triple ${keyDays.tripleDays.length}`,
  );
}

await main();
