import type { ReactNode } from 'react';
import { Card } from '@/components/ui/card';
import { CARD_HEADING, CARD_HINT, TABLE_HEADER } from '../../constants/typography';
import { PARTY_COLORS, PARTY_NAMES, partyOrder } from '../../constants/parties';
import {
  FUSION_TAU_LEVELS, FUSION_W, FUSION_W_LABELS, cellKey, majorityParty,
  type FusionCell, type FusionData, type FusionSetting, type FusionTau, type FusionW,
  type useFusionSetting,
} from '../../lib/fusion';

type Office = 'senate' | 'president';

const NONE = '#cbd5e1';
const name = (p: string) => PARTY_NAMES[p] ?? p;

/** The party that wins outright: a Senate majority alone, or an Electoral College majority. */
function winner(c: FusionCell, office: Office): string | null {
  return office === 'senate' ? majorityParty(c.maj) : c.ew;
}

/** How much the result depends on the settings: every cutoff × willingness cell for the current
 *  nominee rule, coloured by the party that wins outright. Click a cell to select it. */
export function FusionGridCard({ data, ctl, office }: {
  data: FusionData;
  ctl: ReturnType<typeof useFusionSetting>;
  office: Office;
}) {
  const { setting, setTau, setWDSA, setWSTY } = ctl;
  const at = (s: FusionSetting) => data.cells[cellKey(s)];
  const all = FUSION_TAU_LEVELS.flatMap(tau => FUSION_W.flatMap(wDSA => FUSION_W.map(wSTY =>
    at({ ...setting, tau, wDSA, wSTY }))));
  const counts: Record<string, number> = {};
  for (const c of all) {
    const b = winner(c, office) ?? 'none';
    counts[b] = (counts[b] ?? 0) + 1;
  }
  const pct = (n: number) => `${Math.round((n / all.length) * 100)}%`;
  const what = office === 'senate' ? 'a Senate majority alone' : 'an Electoral College majority';
  const noneLabel = office === 'senate' ? 'Takes a coalition' : 'No majority (House decides)';
  const winners = partyOrder().filter(p => counts[p]);

  const grid = (party: 'DSA' | 'STY') => (
    <div>
      <div className={`${TABLE_HEADER} mb-1`}>{party === 'DSA' ? 'DSA' : 'Solidarity'} endorses →</div>
      <div className="inline-grid gap-px" style={{ gridTemplateColumns: `auto repeat(${FUSION_W.length}, 4.5rem)` }}>
        <span />
        {FUSION_W.map(w => <span key={w} className="text-3xs text-center text-muted-foreground px-1">{FUSION_W_LABELS[w]}</span>)}
        {FUSION_TAU_LEVELS.map((tau, ti) => (
          <Row key={tau} label={`${data.taus.overlap[ti]}% overlap`}>
            {FUSION_W.map(w => {
              const s: FusionSetting = party === 'DSA' ? { ...setting, tau, wDSA: w } : { ...setting, tau, wSTY: w };
              const b = winner(at(s), office) ?? 'none';
              const current = s.tau === setting.tau && s.wDSA === setting.wDSA && s.wSTY === setting.wSTY;
              return (
                <button key={w} type="button"
                  onClick={() => { setTau(tau as FusionTau); if (party === 'DSA') setWDSA(w as FusionW); else setWSTY(w as FusionW); }}
                  className={`h-5 rounded-sm ${current ? 'ring-2 ring-foreground ring-offset-1' : ''}`}
                  style={{ backgroundColor: b === 'none' ? NONE : PARTY_COLORS[b] }}
                  title={b === 'none' ? noneLabel : `${name(b)} wins`}
                  aria-label={`${data.taus.overlap[ti]}% overlap needed, endorses ${FUSION_W_LABELS[w]}: ${b === 'none' ? noneLabel : name(b)}`} />
              );
            })}
          </Row>
        ))}
      </div>
    </div>
  );

  return (
    <Card className="p-4">
      <h4 className={`${CARD_HEADING} mb-1`}>How Much the Settings Matter</h4>
      <p className={`${CARD_HINT} mb-3 max-w-3xl`}>
        Across all {all.length} combinations of overlap needed and how DSA and Solidarity endorse, under this
        nominee rule, the party winning {what}:{' '}
        {winners.map(p => `${name(p)} ${pct(counts[p])}`).join(', ') || 'none'}
        {counts.none ? `; ${noneLabel.toLowerCase()} ${pct(counts.none)}` : ''}. Each grid holds the other party&apos;s
        setting at its current value; the outlined cell is the one shown.
      </p>
      <div className="flex flex-wrap gap-8">
        {grid('DSA')}
        {grid('STY')}
      </div>
      <div className={`flex flex-wrap gap-3 mt-3 ${TABLE_HEADER}`}>
        {[...winners, 'none'].map(b => (
          <span key={b} className="flex items-center gap-1">
            <span className="w-3 h-3 rounded-sm" style={{ backgroundColor: b === 'none' ? NONE : PARTY_COLORS[b] }} />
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
      <span className="text-3xs text-muted-foreground pr-2 self-center whitespace-nowrap">{label}</span>
      {children}
    </>
  );
}
