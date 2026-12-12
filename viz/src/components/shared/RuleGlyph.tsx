/**
 * Small ballot and counting diagrams for the rule tables (34 x 40, neutral ink only, so no rule
 * borrows a party colour): how a voter marks the ballot under each House system, and how each Senate
 * rule counts it.
 */
import type { ReactNode } from 'react';

export type GlyphKind = 'rank' | 'mark' | 'mmp' | 'pairs' | 'rounds' | 'fusion';

const INK = '#0f172a', MID = '#334155', SOFT = '#94a3b8', PALE = '#cbd5e1', BOX = '#64748b';

const Frame = ({ children, label }: { children: ReactNode; label: string }) => (
  <svg width="30" height="36" viewBox="0 0 34 40" role="img" aria-label={label} className="shrink-0">
    <rect x="1" y="1" width="32" height="38" rx="3" fill="#f8fafc" stroke={SOFT} />
    {children}
  </svg>
);

const Box = ({ x, y, t }: { x: number; y: number; t?: string }) => (
  <>
    <rect x={x} y={y} width="8" height="7" rx="1.5" fill="#fff" stroke={BOX} />
    {t && <text x={x + 4} y={y + 5.8} fontSize="6" textAnchor="middle" fill={INK} fontWeight="700">{t}</text>}
  </>
);
const Line = ({ x, y, w }: { x: number; y: number; w: number }) => (
  <rect x={x} y={y + 2.5} width={w} height="2" rx="1" fill={PALE} />
);
const Check = ({ x, y }: { x: number; y: number }) => (
  <path d={`M${x + 1.5} ${y + 3.6} l2 2 l3.6 -4`} stroke={INK} strokeWidth="1.6" fill="none" strokeLinecap="round" />
);

export function RuleGlyph({ kind }: { kind: GlyphKind }) {
  switch (kind) {
    case 'rank':
      return (
        <Frame label="A ballot ranking candidates">
          {[0, 1, 2, 3].map(i => (
            <g key={i}><Box x={5} y={6 + i * 8} t={['1', '2', '3', ''][i]} /><Line x={16} y={6 + i * 8} w={12} /></g>
          ))}
        </Frame>
      );
    case 'mark':
      return (
        <Frame label="A ballot with one party marked">
          {[0, 1, 2, 3].map(i => (
            <g key={i}><Box x={5} y={6 + i * 8} />{i === 1 && <Check x={5} y={6 + i * 8} />}<Line x={16} y={6 + i * 8} w={12} /></g>
          ))}
        </Frame>
      );
    case 'mmp':
      return (
        <Frame label="One mark that picks a district member and a party share">
          {[0, 1, 2, 3].map(i => (
            <g key={i}><Box x={5} y={6 + i * 8} />{i === 2 && <Check x={5} y={6 + i * 8} />}<Line x={16} y={6 + i * 8} w={8} /></g>
          ))}
          <path d="M26 22 l4 -5 M26 22 l4 5" stroke={MID} strokeWidth="1.6" strokeLinecap="round" />
        </Frame>
      );
    case 'pairs': {
      const W = [[0, 1, 1, 1], [0, 0, 1, 1], [0, 0, 0, 1], [0, 0, 0, 0]];
      const fill = (r: number, k: number) => (r === k ? '#fff' : W[r][k] ? (r === 0 ? MID : SOFT) : '#f1f5f9');
      return (
        <Frame label="A head-to-head grid in which one candidate beats all the others">
          {[0, 1, 2, 3].map(r => [0, 1, 2, 3].map(k => (
            <rect key={`${r}${k}`} x={6 + k * 5.8} y={8 + r * 5.8} width="5" height="5" rx="1" fill={fill(r, k)}
              stroke={r === k ? PALE : 'none'} strokeWidth=".6" />
          )))}
          <rect x="5.4" y="7.4" width="23.8" height="6.2" rx="1.6" fill="none" stroke={MID} strokeWidth=".9" />
          <text x="17" y="35" fontSize="5.5" textAnchor="middle" fill="#64748b">A wins all</text>
        </Frame>
      );
    }
    case 'rounds':
      return (
        <Frame label="The last-place bar drops out and its votes move to the others">
          <rect x="6" y="12" width="6" height="20" rx="1.5" fill={MID} />
          <rect x="14" y="16" width="6" height="16" rx="1.5" fill={SOFT} />
          <rect x="22" y="25" width="6" height="7" rx="1.5" fill="none" stroke={SOFT} strokeDasharray="1.6 1.2" />
          <path d="M25 23 C25 15 18 9 11 9" stroke={MID} strokeWidth="1.2" fill="none" />
          <path d="M11 9 l2.4 -1.6 M11 9 l2.4 1.6" stroke={MID} strokeWidth="1.2" strokeLinecap="round" />
          <path d="M25 23 C25 18 20 13 18 13" stroke={MID} strokeWidth="1.2" fill="none" opacity=".55" />
          <path d="M5 34h24" stroke={SOFT} />
        </Frame>
      );
    case 'fusion':
      return (
        <Frame label="Several party lines feeding one nominee">
          <Line x={5} y={5} w={12} /><Line x={5} y={13} w={12} /><Line x={5} y={21} w={12} />
          <path d="M18 8.5 C24 8.5 22 19 27 19 M18 16.5 C22 16.5 23 19 27 19 M18 24.5 C24 24.5 22 19 27 19" stroke={MID} strokeWidth="1.4" fill="none" />
          <circle cx="28" cy="19" r="2.4" fill={MID} />
          <Line x={5} y={29} w={22} />
        </Frame>
      );
  }
}
