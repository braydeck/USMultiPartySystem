import { useEffect, useMemo, useRef, useState } from 'react';
import { Card } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { CARD_HEADING, CARD_HINT, CHART_FILL, CHART_TYPE, TABLE_HEADER } from '../../constants/typography';
import { FACTOR_POLES, PARTY_COLORS, PARTY_NAMES, partyOrder } from '../../constants/parties';
import { ellipseFromCov2 } from '../../lib/partyOverlap';
import { centerDistance, overlap, partitions, pooled, type Shape } from '../../lib/coalitionShapes';
import { useIsPhone } from '../../hooks/useIsPhone';
import { useElementWidth } from '../../hooks/useElementWidth';
import { parseLines, type FusionCell, type FusionData } from '../../lib/fusion';

const W = 560, H = 440;
const PHONE_MIN_PX = 10.5;
const AXES = ['F5', 'F4', 'F1'] as const; // horizontal, vertical, depth: the three factors parties differ on most
const DEFAULT_VIEW = { yaw: -0.6, pitch: 0.35 };
const TODAY = [['Democrats', 'DEM'], ['Republicans', 'REP']] as const;
const R2_HALF = 2 * Math.LN2;
const name = (p: string) => PARTY_NAMES[p] ?? p;
const color = (p: string) => PARTY_COLORS[p] ?? '#64748b';
// Today's shells use full-strength colors here; the muted global DEM/REP colors vanish into Solidarity's violet.
const TODAY_COLOR: Record<string, string> = { DEM: '#1d4ed8', REP: '#b91c1c' };
const ABSORB_FADE = 0.7; // how far an absorbed party drains toward light slate
const ABSORB_GREY = '#cbd5e1';
const mix = (a: string, b: string, t: number) => {
  const rgb = (h: string) => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16));
  const A = rgb(a), B = rgb(b);
  return '#' + A.map((v, i) => Math.round(v + (B[i] - v) * t).toString(16).padStart(2, '0')).join('');
};

type Vec3 = [number, number, number];
function rotation(yaw: number, pitch: number): Vec3[] {
  const cy = Math.cos(yaw), sy = Math.sin(yaw), cp = Math.cos(pitch), sp = Math.sin(pitch);
  return [[cy, 0, sy], [sy * sp, cp, -cy * sp], [-sy * cp, sp, cy * cp]];
}
const apply = (R: Vec3[], v: number[]): Vec3 => R.map(r => r[0] * v[0] + r[1] * v[1] + r[2] * v[2]) as Vec3;
function screenCov(R: Vec3[], S: number[][]) {
  const A = [R[0], R[1]];
  const AS = A.map(row => [0, 1, 2].map(k => row.reduce((a, x, m) => a + x * S[m][k], 0)));
  return AS.map(row => A.map(col => row.reduce((a, v, m) => a + v * col[m], 0)));
}

/** A coalition's label: its nominee once it is a final ballot line, else its largest party. */
function leadOf(L: string[], data: FusionData, finalLines: Map<string, string>) {
  return finalLines.get([...L].sort().join(',')) ?? [...L].sort((a, b) => (data.support[b] ?? 0) - (data.support[a] ?? 0))[0];
}

/**
 * How the national coalitions formed, step by step, in three factors. Each party is a faint shell
 * holding the middle half of its voters; each coalition of two or more is a bolder shell recomputed
 * from all its voters, with a line from each member to the coalition's center. At a merger, the two
 * shapes that merged show dashed, with arrows from their old centers to the new one.
 */
export function CoalitionFormation({ data, cell }: { data: FusionData; cell: FusionCell }) {
  const parties = useMemo(() => partyOrder().filter(p => data.shapes[p]), [data]);
  const ix = AXES.map(f => data.factors.indexOf(f));
  const steps = cell.steps;
  const parts = useMemo(() => partitions(parties, steps), [parties, steps]);
  const [k, setK] = useState(steps.length);
  useEffect(() => setK(steps.length), [steps]);
  const step = Math.min(k, steps.length);
  const lines = parts[step];

  const finalLines = useMemo(() => new Map(parseLines(cell.pl).map(l => [[l.nominee, ...l.endorsers].sort().join(','), l.nominee])), [cell.pl]);
  const shapeOf = useMemo(() => {
    const memo = new Map<string, Shape>();
    return (L: string[]) => {
      const key = [...L].sort().join(',');
      if (!memo.has(key)) memo.set(key, pooled(L, data));
      return memo.get(key)!;
    };
  }, [data]);

  const [view, setView] = useState(DEFAULT_VIEW);
  // Phone only: the rotation the crop was fitted to, refreshed when a drag ends so the frame does not zoom mid-drag.
  const [fitView, setFitView] = useState(DEFAULT_VIEW);
  const [today, setToday] = useState(false);
  // On a phone the 560-unit viewBox renders near 0.58x, which puts the 9-10 unit labels at about 5px.
  // Scale text in viewBox units so it lands at PHONE_MIN_PX on screen; desktop keeps the typography tokens.
  const phone = useIsPhone();
  const [boxRef, boxWidth] = useElementWidth();
  const todayShapes = TODAY.map(([g, c]) => ({ g, c, s: data.twoParty.shapes[g] as Shape }));
  const drag = useRef<{ x: number; y: number; yaw: number; pitch: number } | null>(null);
  const R = rotation(view.yaw, view.pitch);
  const sub = (s: Shape) => ({ c: ix.map(i => s.mean[i]), S: ix.map(i => ix.map(j => s.cov[i][j])) });
  // Everything drawn at any step, parties and coalitions, fits a sphere of this radius, so the scale
  // holds steady while rotating or stepping.
  const radius = useMemo(() => Math.max(...[...parties.map(p => data.shapes[p]), ...parts.flat().filter(L => L.length > 1).map(shapeOf),
    data.twoParty.shapes.Democrats, data.twoParty.shapes.Republicans]
    .map(sh => { const { c, S } = sub(sh); return Math.hypot(...c) + Math.sqrt(R2_HALF * Math.max(S[0][0], S[1][1], S[2][2])); })),
  [parties, parts, data, shapeOf]); // eslint-disable-line react-hooks/exhaustive-deps
  const px = (H / 2 - 18) / radius;
  const projectR = (Rm: Vec3[], v: number[]) => { const q = apply(Rm, v); return { x: W / 2 + q[0] * px, y: H / 2 - q[1] * px, depth: q[2] }; };
  const project = (v: number[]) => projectR(R, v);
  const outline = (s: Shape) => {
    const { c, S } = sub(s);
    const P = screenCov(R, S);
    return { at: project(c), e: ellipseFromCov2(P[0][0], P[0][1], P[1][1]) };
  };

  const coalitions = lines.filter(L => L.length > 1);
  const alone = lines.filter(L => L.length === 1).map(L => L[0]);
  // Every member of a coalition except its lead is absorbed; it stays drawn, greyed.
  const absorbed = new Map<string, string>();
  for (const L of coalitions) { const lead = leadOf(L, data, finalLines); for (const p of L) if (p !== lead) absorbed.set(p, lead); }
  // With today's parties on, everything but the coalitions and today's shells steps back.
  const F = today ? 1 : 0;
  const greyOf = (p: string) => mix(color(p), ABSORB_GREY, ABSORB_FADE);
  const labelGrey = mix('#1e293b', '#94a3b8', ABSORB_FADE);
  const last = step > 0 ? steps[step - 1] : null;
  const before = step > 0 ? parts[step - 1] : null;
  const changed = last && before
    ? (last[0] === 'm' ? [last[1].split(','), last[2].split(',')]
      : before.filter(L => L.includes(last[1]) || [...L].sort().join(',') === [...last[3].split(',')].sort().join(',')))
    : [];

  const axisLen = radius * 0.9;
  const axisEnds = AXES.map((f, a) => {
    const v = (t: number) => { const u = [0, 0, 0]; u[a] = t; return u; };
    return { f, lo: project(v(-axisLen)), hi: project(v(axisLen)) };
  });

  // ---- Phone layout: crop the frame to the data, put axis titles on the frame edges, and place labels
  // by collision. Desktop keeps the fixed 560x440 frame and in-plot labels above.
  const fitted = phone && boxWidth > 0;
  const layout = (() => {
    const Rf = rotation(fitView.yaw, fitView.pitch);
    const shapes: { s: Shape; dot: number }[] = [
      ...parties.map(p => ({ s: data.shapes[p] as Shape, dot: 3 + 9 * Math.sqrt((data.support[p] ?? 0) / 25) })),
      ...parts.flat().filter(L => L.length > 1).map(L => ({ s: shapeOf(L), dot: 7 })),
      ...(today ? todayShapes.map(t => ({ s: t.s, dot: 6 })) : []),
    ];
    let [x0, y0, x1, y1] = [Infinity, Infinity, -Infinity, -Infinity];
    for (const { s: sh, dot } of fitted ? shapes : []) {
      const { c, S } = sub(sh);
      const P = screenCov(Rf, S);
      const at = projectR(Rf, c);
      const hx = Math.max(Math.sqrt(R2_HALF * P[0][0]), dot), hy = Math.max(Math.sqrt(R2_HALF * P[1][1]), dot);
      x0 = Math.min(x0, at.x - hx); x1 = Math.max(x1, at.x + hx); y0 = Math.min(y0, at.y - hy); y1 = Math.max(y1, at.y + hy);
    }
    const B = Math.min(boxWidth, 620);
    // fs solves fs = PHONE_MIN_PX * viewBoxWidth / B with a 1.7 fs margin each side for the edge titles.
    const f = fitted ? Math.min(40, (PHONE_MIN_PX * 1.03 * (x1 - x0)) / Math.max(B - PHONE_MIN_PX * 1.03 * 3.4, 1)) : CHART_TYPE.axisTick;
    const m = fitted ? f * 1.7 : 0;
    const vb = fitted ? { x: x0 - m, y: y0 - m, w: x1 - x0 + 2 * m, h: y1 - y0 + 2 * m } : { x: 0, y: 0, w: W, h: H };
    const padX = fitted ? 0 : 2, padY = fitted ? 0.5 : 0.7;
    const cw = (t: string, size = f) => t.length * (fitted ? 0.62 : 0.68) * size;
    type Box = [number, number, number, number];
    const placed: Box[] = [];
    const hit = (a: Box, b: Box) => a[0] < b[2] && a[2] > b[0] && a[1] < b[3] && a[3] > b[1];
    const dots: { x: number; y: number; r: number }[] = [];
    const items: { key: string; text: string; x: number; y: number; rot: number; fill: string; weight: number; opacity?: number; leader?: [number, number, number, number] }[] = [];

    // Axis titles: each pole goes to the frame edge its end points toward, then slides along the edge off other titles.
    const cx = vb.x + vb.w / 2, cy = vb.y + vb.h / 2;
    // Desktop keeps its in-plot axis titles; their boxes only reserve space so no party label lands on one.
    if (!fitted) for (const { f: fac, lo, hi } of axisEnds) {
      for (const [pt, text, dy] of [[hi, `${FACTOR_POLES[fac]?.high ?? ''} →`, -4], [lo, FACTOR_POLES[fac]?.low ?? '', 11]] as const) {
        const w = text.length * 0.6 * CHART_TYPE.smallTick;
        placed.push([pt.x - w / 2, pt.y + dy - CHART_TYPE.smallTick, pt.x + w / 2, pt.y + dy + 2]);
      }
    }
    if (fitted) for (const { f: fac, lo, hi } of axisEnds) {
      for (const [pt, text, hiEnd] of [[hi, FACTOR_POLES[fac]?.high ?? '', true], [lo, FACTOR_POLES[fac]?.low ?? '', false]] as const) {
        const dx = (pt.x - cx) / (vb.w / 2), dy = (pt.y - cy) / (vb.h / 2);
        const side = Math.abs(dx) > Math.abs(dy) ? (dx > 0 ? 'r' : 'l') : (dy > 0 ? 'b' : 't');
        const len = cw(text), horiz = side === 't' || side === 'b';
        const along = horiz ? pt.x : pt.y;
        const lo_ = horiz ? vb.x + len / 2 + 2 : vb.y + len / 2 + 2, hi_ = horiz ? vb.x + vb.w - len / 2 - 2 : vb.y + vb.h - len / 2 - 2;
        const mk = (a: number): Box => {
          const fixed = side === 't' ? vb.y + f * 0.9 : side === 'b' ? vb.y + vb.h - f * 0.9 : side === 'l' ? vb.x + f * 0.9 : vb.x + vb.w - f * 0.9;
          return horiz ? [a - len / 2, fixed - f / 2, a + len / 2, fixed + f / 2] : [fixed - f / 2, a - len / 2, fixed + f / 2, a + len / 2];
        };
        let a = Math.min(hi_, Math.max(lo_, along));
        for (const d of [0, 1, -1, 2, -2, 3, -3, 4, -4]) {
          const t = Math.min(hi_, Math.max(lo_, along + d * (len * 0.55 + f)));
          if (!placed.some(b => hit(mk(t), b))) { a = t; break; }
        }
        const bx = mk(a);
        placed.push(bx);
        items.push({ key: `ax-${fac}-${hiEnd}`, text, x: (bx[0] + bx[2]) / 2, y: (bx[1] + bx[3]) / 2, rot: side === 'l' ? -90 : side === 'r' ? 90 : 0,
          fill: hiEnd ? CHART_FILL.label : CHART_FILL.tick, weight: hiEnd ? 600 : 400 });
      }
    }

    // Marks that labels must stay off: party dots, coalition diamonds, identifier squares.
    const anchors: { key: string; text: string; x: number; y: number; r: number; fill: string; opacity: number; weight: number }[] = [];
    for (const p of parties) {
      const at = project(sub(data.shapes[p]).c);
      const r = 3 + 9 * Math.sqrt((data.support[p] ?? 0) / 25);
      dots.push({ x: at.x, y: at.y, r: r + 1 });
      const gone = absorbed.has(p);
      anchors.push({ key: `p-${p}`, text: p, x: at.x, y: at.y, r, fill: gone ? labelGrey : '#1e293b', opacity: gone ? 1 - 0.6 * F : 1, weight: gone ? 500 : 700 });
    }
    for (const L of coalitions) { const at = project(sub(shapeOf(L)).c); dots.push({ x: at.x, y: at.y, r: 7 }); }
    if (today) for (const { g, c, s: sh } of todayShapes) {
      const at = project(sub(sh).c);
      dots.push({ x: at.x, y: at.y, r: 6 });
      const { e } = outline(sh);
      anchors.push({ key: `t-${g}`, text: g, x: at.x, y: at.y + (g === 'Republicans' ? -1 : 1) * Math.max(e.ry, e.rx) * px * 0.85, r: 0, fill: TODAY_COLOR[c] ?? color(c), opacity: 1, weight: 700 });
    }
    const hitDot = (b: Box) => dots.some(d => {
      const nx = Math.max(b[0], Math.min(d.x, b[2])), ny = Math.max(b[1], Math.min(d.y, b[3]));
      return (nx - d.x) ** 2 + (ny - d.y) ** 2 < d.r ** 2;
    });
    const dirs = [[0, -1], [0, 1], [1, 0], [-1, 0], [1, -1], [-1, -1], [1, 1], [-1, 1]];
    for (const a of anchors) {
      const w = cw(a.text);
      let best: { box: Box; x: number; y: number; k: number } | null = null;
      search: for (let k = 0; k < 6; k++) {
        const gap = a.r + 2 + k * f * 0.9;
        for (const [ux, uy] of dirs) {
          const x = a.x + (ux ? ux * (gap + w / 2) : 0), y = a.y + (uy ? uy * (gap + f / 2) : 0);
          const box: Box = [x - w / 2 - padX, y - f * padY, x + w / 2 + padX, y + f * padY];
          if (box[0] < vb.x + m * 0.5 || box[2] > vb.x + vb.w - m * 0.5 || box[1] < vb.y + m * 0.5 || box[3] > vb.y + vb.h - m * 0.5) continue;
          if (placed.some(b => hit(box, b)) || hitDot(box)) continue;
          best = { box, x, y, k }; break search;
        }
      }
      if (!best) best = { box: [a.x - w / 2, a.y - f - a.r, a.x + w / 2, a.y - a.r], x: a.x, y: a.y - a.r - f / 2, k: 0 };
      placed.push(best.box);
      items.push({ key: a.key, text: a.text, x: best.x, y: best.y, rot: 0, fill: a.fill, weight: a.weight, opacity: a.opacity,
        leader: best.k > 0 ? [a.x, a.y, best.x, best.y] : undefined });
    }
    return { vb, f, items, phone: fitted };
  })();

  const order = partyOrder();
  const label = (L: string) => L.split(',').sort((a, b) => order.indexOf(a) - order.indexOf(b)).join(' + ');
  const stepText = (s: typeof steps[number]) => {
    if (s[0] === 'v') return `${s[1]} moves from ${label(s[2])} to ${label(s[3])}`;
    const [a, b] = [s[1], s[2]].sort((x, y) => x.split(',').length - y.split(',').length);
    return a.includes(',') || !b.includes(',') ? `${label(a)} and ${label(b)} merge` : `${a} joins ${label(b)}`;
  };

  return (
    <Card className="p-4">
      <h4 className={`${CARD_HEADING} mb-1`}>How the Coalitions Formed</h4>
      <p className={`${CARD_HINT} mb-3 max-w-3xl`}>
        The national race, one merger at a time. Each faint shell holds the middle half of a party's voters on the
        three factors parties differ on most; each bold shell is a coalition, recomputed from all its voters when
        another party joins. A party that joins a coalition turns grey; the coalition takes its lead party's color. Step through the mergers, and drag to rotate. Today's parties adds dashed shells for
        voters who call themselves Democrats or Republicans, and the rest of the chart steps back so the overlap reads first.
      </p>
      <div className="flex flex-col gap-4 lg:flex-row lg:items-start">
        <div className="min-w-0 flex-1">
          <div ref={boxRef}>
          <svg viewBox={layout?.phone ? `${layout.vb.x} ${layout.vb.y} ${layout.vb.w} ${layout.vb.h}` : `0 0 ${W} ${H}`} width="100%" style={{ height: 'auto', maxWidth: 620, display: 'block', margin: '0 auto', touchAction: 'none', cursor: 'grab' }}
            onPointerDown={e => { (e.target as Element).setPointerCapture?.(e.pointerId); drag.current = { x: e.clientX, y: e.clientY, ...view }; }}
            onPointerMove={e => {
              const d = drag.current;
              if (d) setView({ yaw: d.yaw + (e.clientX - d.x) * 0.01, pitch: Math.max(-1.2, Math.min(1.4, d.pitch + (e.clientY - d.y) * 0.01)) });
            }}
            onPointerUp={() => { drag.current = null; setFitView(view); }} onPointerCancel={() => { drag.current = null; setFitView(view); }}
            aria-label={`Coalitions after step ${step} of ${steps.length}: ${lines.map(L => L.join(' + ')).join('; ')}`}>
            <defs>
              <marker id="cf-arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
                <path d="M0,0 L10,5 L0,10 z" fill="#334155" />
              </marker>
            </defs>
            {axisEnds.map(({ f, lo, hi }) => (
              <g key={f}>
                <line x1={lo.x} y1={lo.y} x2={hi.x} y2={hi.y} stroke="#cbd5e1" strokeDasharray="4,3" />
                {!layout?.phone && <text x={hi.x} y={hi.y} dy={-4} textAnchor="middle" fontSize={CHART_TYPE.smallTick} fontWeight={600}
                  fill={CHART_FILL.label} stroke="#fff" strokeWidth={3} paintOrder="stroke">{FACTOR_POLES[f]?.high} →</text>}
                {!layout?.phone && <text x={lo.x} y={lo.y} dy={11} textAnchor="middle" fontSize={CHART_TYPE.smallTick}
                  fill={CHART_FILL.tick} stroke="#fff" strokeWidth={3} paintOrder="stroke">{FACTOR_POLES[f]?.low}</text>}
              </g>
            ))}

            {parties.map(p => {
              const { at, e } = outline(data.shapes[p]);
              const gone = absorbed.has(p), c = gone ? greyOf(p) : color(p);
              return <ellipse key={p} cx={at.x} cy={at.y} rx={e.rx * px} ry={e.ry * px} transform={`rotate(${-e.angle} ${at.x} ${at.y})`}
                fill={c} fillOpacity={0.04 * (1 - F)} stroke={c} strokeOpacity={0.3 * (1 - (gone ? F : 0.85 * F))} strokeWidth={1} />;
            })}

            {today && todayShapes.map(({ g, c, s }) => {
              const { at, e } = outline(s);
              return (
                <g key={g}>
                  <ellipse cx={at.x} cy={at.y} rx={e.rx * px} ry={e.ry * px} transform={`rotate(${-e.angle} ${at.x} ${at.y})`}
                    fill={TODAY_COLOR[c] ?? color(c)} fillOpacity={0.08} stroke={TODAY_COLOR[c] ?? color(c)} strokeWidth={2} strokeDasharray="7,4" />
                </g>
              );
            })}

            {changed.map(L => {
              const { at, e } = outline(shapeOf(L));
              return <ellipse key={`was-${L.join()}`} cx={at.x} cy={at.y} rx={e.rx * px} ry={e.ry * px} transform={`rotate(${-e.angle} ${at.x} ${at.y})`}
                fill="none" stroke="#334155" strokeOpacity={0.6 * (1 - 0.75 * F)} strokeWidth={1.2} strokeDasharray="5,4" />;
            })}

            {coalitions.map(L => {
              const lead = leadOf(L, data, finalLines);
              const { at, e } = outline(shapeOf(L));
              return (
                <g key={L.join()}>
                  <ellipse cx={at.x} cy={at.y} rx={e.rx * px} ry={e.ry * px} transform={`rotate(${-e.angle} ${at.x} ${at.y})`}
                    fill={color(lead)} fillOpacity={0.1} stroke={color(lead)} strokeWidth={2} />
                  {L.map(p => {
                    const m = project(sub(data.shapes[p]).c);
                    return <line key={p} x1={m.x} y1={m.y} x2={at.x} y2={at.y} stroke={color(lead)} strokeOpacity={0.55 * (1 - 0.8 * F)} strokeWidth={1} />;
                  })}
                </g>
              );
            })}

            {last?.[0] === 'm' && changed.map(L => {
              const from = project(sub(shapeOf(L)).c);
              const to = project(sub(shapeOf([...changed[0], ...changed[1]])).c);
              return Math.hypot(to.x - from.x, to.y - from.y) > 6
                ? <line key={`arrow-${L.join()}`} x1={from.x} y1={from.y} x2={to.x} y2={to.y} stroke="#334155" strokeOpacity={1 - 0.6 * F} strokeWidth={1.5} markerEnd="url(#cf-arrow)" />
                : null;
            })}

            {parties.map(p => ({ p, at: project(sub(data.shapes[p]).c), lead: absorbed.get(p) }))
              .sort((a, b) => (Number(!!b.lead) - Number(!!a.lead)) || (a.at.depth - b.at.depth)).map(({ p, at, lead }) => {
              const r = 3 + 9 * Math.sqrt((data.support[p] ?? 0) / 25);
              return (
                <g key={p}>
                  <title>{`${name(p)}: ${data.support[p]?.toFixed(1)}% of voters' favorite${lead ? `, endorsing ${name(lead)}` : ''}`}</title>
                  <circle cx={at.x} cy={at.y} r={r} fill={lead ? greyOf(p) : color(p)} fillOpacity={lead ? 1 - 0.7 * F : 1 - 0.3 * F} stroke="#fff" strokeWidth={1.5} />
                  {!layout && <text x={at.x} y={at.y - r - 3} textAnchor="middle" fontSize={CHART_TYPE.axisTick} fontWeight={lead ? 500 : 700}
                    fill={lead ? labelGrey : '#1e293b'} fillOpacity={lead ? 1 - 0.6 * F : 1} stroke="#f8fafc" strokeWidth={3} paintOrder="stroke">{p}</text>}
                </g>
              );
            })}

            {coalitions.map(L => {
              const at = project(sub(shapeOf(L)).c);
              const lead = leadOf(L, data, finalLines);
              return <rect key={`c-${L.join()}`} x={at.x - 5} y={at.y - 5} width={10} height={10} transform={`rotate(45 ${at.x} ${at.y})`}
                fill="#fff" stroke={color(lead)} strokeWidth={2.5} />;
            })}
            {today && todayShapes.map(({ g, c, s }) => {
              const at = project(sub(s).c);
              // Labels sit on the rim of each shell, away from the party dots crowding its center.
              const { e } = outline(s);
              const lx = at.x, ly = at.y + (g === 'Republicans' ? -1 : 1) * Math.max(e.ry, e.rx) * px * 0.85;
              return (
                <g key={`lab-${g}`}>
                  <rect x={at.x - 4} y={at.y - 4} width={8} height={8} fill={TODAY_COLOR[c] ?? color(c)} stroke="#fff" strokeWidth={1} />
                  {!layout && <text x={lx} y={ly} textAnchor="middle" fontSize={CHART_TYPE.axisTick} fontWeight={700} fill={TODAY_COLOR[c] ?? color(c)}
                    stroke="#fff" strokeWidth={3.5} paintOrder="stroke">{g}</text>}
                </g>
              );
            })}
            {layout && (
              <g pointerEvents="none">
                {layout.items.filter(i => i.leader).map(i => (
                  <line key={`l-${i.key}`} x1={i.leader![0]} y1={i.leader![1]} x2={i.leader![2]} y2={i.leader![3]} stroke="#94a3b8" strokeWidth={1} />
                ))}
                {layout.items.map(i => (
                  <text key={i.key} x={i.x} y={i.y} textAnchor="middle" dominantBaseline="central" fontSize={layout.f} fontWeight={i.weight}
                    fill={i.fill} fillOpacity={i.opacity} stroke="#fff" strokeWidth={3} paintOrder="stroke"
                    transform={i.rot ? `rotate(${i.rot} ${i.x} ${i.y})` : undefined}>{i.text}</text>
                ))}
              </g>
            )}
          </svg>
          </div>
          <p className={`${CARD_HINT} mt-1 text-center`}>
            Diamonds mark each coalition's center, the average of its voters. Dots are sized by each party's share of voters.
            {today && ' Small squares mark the centers of Democratic and Republican identifiers.'}
          </p>
        </div>

        <div className="flex shrink-0 flex-col gap-3 lg:w-80 lg:border-l lg:border-border lg:pl-4">
          <Button size="sm" variant={today ? 'default' : 'secondary'} className="h-7 px-2 self-start" aria-pressed={today}
            onClick={() => setToday(t => !t)}>{today ? "Hide today's parties" : "Show today's parties"}</Button>
          <div className="flex items-center gap-2">
            <Button size="sm" variant="secondary" className="h-7 px-2" disabled={step === 0} onClick={() => setK(step - 1)}>Back</Button>
            <input type="range" min={0} max={steps.length} value={step} onChange={e => setK(Number(e.target.value))}
              className="flex-1 accent-indigo-600" aria-label="Formation step" />
            <Button size="sm" variant="secondary" className="h-7 px-2" disabled={step === steps.length} onClick={() => setK(step + 1)}>Next</Button>
          </div>
          <ol className="space-y-0.5 text-xs">
            <li>
              <button type="button" onClick={() => setK(0)} className={`w-full text-left rounded px-1.5 py-0.5 ${step === 0 ? 'bg-muted font-semibold' : 'hover:bg-muted/60'}`}>
                Every party alone
              </button>
            </li>
            {steps.map((s, i) => (
              <li key={i}>
                <button type="button" onClick={() => setK(i + 1)}
                  className={`w-full text-left rounded px-1.5 py-0.5 flex justify-between gap-2 ${step === i + 1 ? 'bg-muted font-semibold' : 'hover:bg-muted/60'}`}>
                  <span>{i + 1}. {stepText(s)}</span>
                  <span className="tabular-nums text-muted-foreground shrink-0">{s[0] === 'm' ? `overlap ${Math.round(s[3])}` : 'ballot check'}</span>
                </button>
              </li>
            ))}
          </ol>

          {coalitions.map(L => {
            const sh = shapeOf(L);
            const lead = leadOf(L, data, finalLines);
            const fits = L.map(p => ({ p, v: overlap(data.shapes[p], sh) })).sort((a, b) => b.v - a.v);
            const share = L.reduce((a, p) => a + (data.support[p] ?? 0), 0);
            return (
              <div key={L.join()} className="space-y-1">
                <div className="text-xs font-semibold" style={{ color: color(lead) }}>
                  {[...L].sort((a, b) => order.indexOf(a) - order.indexOf(b)).join(' + ')} <span className="text-muted-foreground font-normal tabular-nums"
                    title="Share of voters whose own party is in this coalition. How they vote depends on the nominee.">
                    members: {share.toFixed(1)}% of voters</span>
                </div>
                {today && (
                  <div className="text-2xs tabular-nums text-muted-foreground">
                    Overlap with Democrats {Math.round(overlap(sh, data.twoParty.shapes.Democrats))} · Republicans{' '}
                    {Math.round(overlap(sh, data.twoParty.shapes.Republicans))}
                  </div>
                )}
                <div className={TABLE_HEADER}>Each member's fit with the coalition's shape</div>
                {fits.map(({ p, v }) => (
                  <div key={p} className="flex items-center gap-2 text-2xs">
                    <span className="w-8 font-semibold" style={{ color: color(p) }}>{p}</span>
                    <div className="h-2 flex-1 rounded-sm bg-muted overflow-hidden">
                      <div className="h-full" style={{ width: `${v}%`, backgroundColor: color(p) }} />
                    </div>
                    <span className="w-6 text-right tabular-nums">{Math.round(v)}</span>
                  </div>
                ))}
              </div>
            );
          })}

          {coalitions.length >= 2 && (
            <div className="space-y-0.5">
              <div className={TABLE_HEADER}>Distance between coalition centers</div>
              {coalitions.flatMap((a, i) => coalitions.slice(i + 1).map(b => (
                <div key={`${a.join()}|${b.join()}`} className="text-2xs tabular-nums">
                  {leadOf(a, data, finalLines)}'s and {leadOf(b, data, finalLines)}'s coalitions: {centerDistance(shapeOf(a), shapeOf(b)).toFixed(2)} SD
                </div>
              )))}
            </div>
          )}

          {alone.length > 0 && coalitions.length > 0 && (
            <div className="space-y-0.5">
              <div className={TABLE_HEADER}>Parties running alone, and their best overlap</div>
              {alone.map(p => {
                const best = coalitions.map(L => ({ L, v: overlap(data.shapes[p], shapeOf(L)) })).sort((a, b) => b.v - a.v)[0];
                return (
                  <div key={p} className="text-2xs">
                    <span className="font-semibold" style={{ color: color(p) }}>{name(p)}</span>: {Math.round(best.v)} with{' '}
                    {leadOf(best.L, data, finalLines)}'s coalition
                  </div>
                );
              })}
            </div>
          )}
          <Button size="sm" variant="secondary" className="h-6 px-2 self-start" onClick={() => { setView(DEFAULT_VIEW); setFitView(DEFAULT_VIEW); }}>Reset view</Button>
        </div>
      </div>
    </Card>
  );
}
