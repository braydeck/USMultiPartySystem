import type { ReactNode } from 'react';
import { Card } from '@/components/ui/card';
import { CARD_HEADING, CARD_HINT, TABLE_HEADER } from '../../constants/typography';
import { PARTY_COLORS, PARTY_NAMES, partyOrder } from '../../constants/parties';
import {
  FUSION_F, FUSION_S, FUSION_S_LABELS, FUSION_V, FUSION_W, FUSION_W_LABELS, fusionCell, majorityParty,
  type FusionData, type FusionSetting, type useFusionSetting,
} from '../../lib/fusion';

type Office = 'senate' | 'president';

const NONE = '#cbd5e1';
const name = (p: string) => PARTY_NAMES[p] ?? p;

/** How much the result depends on the gates: every viability × senior partner × followability
 *  combination for the current nominee rule, willingness and filter, coloured by the party that wins
 *  outright; then DSA × Solidarity willingness at the current gates. Click a cell to select it. */
export function FusionGridCard({ data, ctl, office }: {
  data: FusionData;
  ctl: ReturnType<typeof useFusionSetting>;
  office: Office;
}) {
  const { setting, setV, setS, setF, setWDSA, setWSTY } = ctl;
  const winner = (s: FusionSetting) => {
    const c = fusionCell(data, s);
    return (office === 'senate' ? majorityParty(c.maj) : c.ew) ?? 'none';
  };
  const gates = FUSION_S.flatMap(S => FUSION_V.flatMap(V => FUSION_F.map(F => winner({ ...setting, S, V, F }))));
  const counts: Record<string, number> = {};
  for (const b of gates) counts[b] = (counts[b] ?? 0) + 1;
  const pct = (n: number) => `${Math.round((n / gates.length) * 100)}%`;
  const what = office === 'senate' ? 'a Senate majority alone' : 'an Electoral College majority';
  const noneLabel = office === 'senate' ? 'Takes a coalition' : 'No majority (House decides)';
  const winners = partyOrder().filter(p => counts[p]);
  const willing = FUSION_W.flatMap(wDSA => FUSION_W.map(wSTY => winner({ ...setting, wDSA, wSTY })));
  const legend = [...partyOrder().filter(p => counts[p] || willing.includes(p)), 'none'];
  const swatch = (b: string) => (b === 'none' ? NONE : PARTY_COLORS[b]);
  const title = (b: string) => (b === 'none' ? noneLabel : `${name(b)} wins`);

  const cell = (s: FusionSetting, onClick: () => void, label: string) => {
    const b = winner(s);
    const current = (Object.keys(s) as (keyof FusionSetting)[]).every(k => s[k] === setting[k]);
    return (
      <button key={label} type="button" onClick={onClick}
        className={`h-5 rounded-sm ${current ? 'ring-2 ring-foreground ring-offset-1' : ''}`}
        style={{ backgroundColor: swatch(b) }} title={title(b)} aria-label={`${label}: ${title(b)}`} />
    );
  };

  return (
    <Card className="p-4">
      <h4 className={`${CARD_HEADING} mb-1`}>How Much the Settings Matter</h4>
      <p className={`${CARD_HINT} mb-3 max-w-3xl`}>
        Across all {gates.length} combinations of viability, senior partner and voters who follow, under this
        nominee rule, the party winning {what}:{' '}
        {winners.map(p => `${name(p)} ${pct(counts[p])}`).join(', ') || 'none'}
        {counts.none ? `; ${noneLabel.toLowerCase()} ${pct(counts.none)}` : ''}. The outlined cell is the one shown.
      </p>
      <div className="flex flex-wrap gap-x-6 gap-y-4">
        {FUSION_S.map(S => (
          <div key={S}>
            <div className={`${TABLE_HEADER} mb-1`}>Senior partner {FUSION_S_LABELS[S]}</div>
            <div className="inline-grid gap-px" style={{ gridTemplateColumns: `auto repeat(${FUSION_F.length}, 1.75rem)` }}>
              <span className="text-4xs text-muted-foreground pr-1 self-end">viab. \ follow</span>
              {FUSION_F.map(F => <span key={F} className="text-4xs text-center text-muted-foreground">{F}%</span>)}
              {FUSION_V.map(V => (
                <Row key={V} label={`${V}%`}>
                  {FUSION_F.map(F => cell({ ...setting, S, V, F }, () => { setS(S); setV(V); setF(F); },
                    `Senior partner ${FUSION_S_LABELS[S]}, viability ${V}%, ${F}% follow`))}
                </Row>
              ))}
            </div>
          </div>
        ))}
        <div>
          <div className={`${TABLE_HEADER} mb-1`}>DSA ↓ · Solidarity →</div>
          <div className="inline-grid gap-px" style={{ gridTemplateColumns: `auto repeat(${FUSION_W.length}, 3.25rem)` }}>
            <span />
            {FUSION_W.map(w => <span key={w} className="text-4xs text-center text-muted-foreground">{FUSION_W_LABELS[w]}</span>)}
            {FUSION_W.map(wDSA => (
              <Row key={wDSA} label={FUSION_W_LABELS[wDSA]}>
                {FUSION_W.map(wSTY => cell({ ...setting, wDSA, wSTY }, () => { setWDSA(wDSA); setWSTY(wSTY); },
                  `DSA endorses ${FUSION_W_LABELS[wDSA]}, Solidarity endorses ${FUSION_W_LABELS[wSTY]}`))}
              </Row>
            ))}
          </div>
        </div>
      </div>
      <div className={`flex flex-wrap gap-3 mt-3 ${TABLE_HEADER}`}>
        {legend.map(b => (
          <span key={b} className="flex items-center gap-1">
            <span className="w-3 h-3 rounded-sm" style={{ backgroundColor: swatch(b) }} />
            {b === 'none' ? noneLabel : name(b)}
          </span>
        ))}
      </div>
    </Card>
  );
}

function Row({ label, children }: { label: string; children: ReactNode }) {
  return (
    <>
      <span className="text-4xs text-muted-foreground pr-1 self-center whitespace-nowrap">{label}</span>
      {children}
    </>
  );
}
