import type { ReactNode } from 'react';
import { Card } from '@/components/ui/card';
import { CARD_HEADING, CARD_HINT, TABLE_HEADER } from '../../constants/typography';
import { PARTY_COLORS, PARTY_NAMES, getContrastText, partyOrder } from '../../constants/parties';
import {
  FUSION_MODELS, FUSION_MODEL_LABELS, FUSION_PULL, FUSION_RULES, FUSION_RULE_LABELS, fusionCell, parseLines,
  type FusionCell, type FusionData, type FusionSetting, type useFusionSetting,
} from '../../lib/fusion';

type Office = 'senate' | 'president';

const NONE = '#cbd5e1';
const name = (p: string) => PARTY_NAMES[p] ?? p;

/** The winner at every setting: a bar of how often each party wins across them, then the grid itself
 *  (nominee rule × vote of voters without a candidate, by endorsement pull), coloured by the party
 *  that wins outright. Click a cell to select it. */
export function FusionGridCard({ data, ctl, office }: {
  data: FusionData;
  ctl: ReturnType<typeof useFusionSetting>;
  office: Office;
}) {
  const { setting, setRule, setModel, setPull } = ctl;
  if (office === 'senate') return <SenateGrid data={data} ctl={ctl} />;
  const winner = (s: FusionSetting) => fusionCell(data, s).ew ?? 'none';
  const all = ROWS.flatMap(({ rule, model }) => FUSION_PULL.map(pull => winner({ ...setting, rule, model, pull })));
  const counts: Record<string, number> = {};
  for (const b of all) counts[b] = (counts[b] ?? 0) + 1;
  const pct = (n: number) => `${Math.round((n / all.length) * 100)}%`;
  const noneLabel = 'No majority (House decides)';
  const legend = [...partyOrder().filter(p => counts[p]), ...(counts.none ? ['none'] : [])];
  const swatch = (b: string) => (b === 'none' ? NONE : PARTY_COLORS[b]);
  const title = (b: string) => (b === 'none' ? noneLabel : `${name(b)} wins`);

  return (
    <Card className="p-4">
      <h4 className={`${CARD_HEADING} mb-1`}>Winner at Each Setting</h4>
      <p className={`${CARD_HINT} mb-3 max-w-3xl`}>
        The party winning an Electoral College majority under each nominee rule, vote of voters without a candidate, and endorsement
        pull. Click a cell to show it; the outlined cell is the one shown.
      </p>
      <div className="max-w-xl mb-1 flex h-6 rounded-sm overflow-hidden" role="img"
        aria-label={legend.map(b => `${b === 'none' ? noneLabel : name(b)} ${pct(counts[b])}`).join(', ')}>
        {legend.map(b => (
          <div key={b} className="h-full flex items-center justify-center text-3xs font-semibold tabular-nums overflow-hidden whitespace-nowrap"
            style={{ width: `${(counts[b] / all.length) * 100}%`, backgroundColor: swatch(b),
              color: b === 'none' ? 'var(--foreground)' : getContrastText(swatch(b)) }}
            title={`${title(b)} at ${counts[b]} of ${all.length} settings`}>
            {counts[b] / all.length >= 0.12 ? pct(counts[b]) : ''}
          </div>
        ))}
      </div>
      <div className={`flex flex-wrap gap-x-3 gap-y-1 mb-4 ${TABLE_HEADER}`}>
        {legend.map(b => (
          <span key={b} className="flex items-center gap-1">
            <span className="w-3 h-3 rounded-sm" style={{ backgroundColor: swatch(b) }} />
            {b === 'none' ? noneLabel : name(b)} <span className="tabular-nums">{pct(counts[b])}</span>
          </span>
        ))}
      </div>
      <div className="grid gap-1 max-w-xl" style={{ gridTemplateColumns: `auto repeat(${FUSION_PULL.length}, minmax(0, 1fr))` }}>
        <span className="text-2xs text-muted-foreground pr-2 self-end">Endorsement pull →</span>
        {FUSION_PULL.map(pull => <span key={pull} className="text-3xs sm:text-xs font-medium text-center text-muted-foreground tabular-nums">{pull}%</span>)}
        {ROWS.map(({ rule, model }) => (
          <Row key={`${rule}-${model}`} label={`${FUSION_RULE_LABELS[rule]} · ${FUSION_MODEL_LABELS[model]}`}>
            {FUSION_PULL.map(pull => {
              const b = winner({ ...setting, rule, model, pull });
              const current = rule === setting.rule && model === setting.model && pull === setting.pull;
              const label = `${FUSION_RULE_LABELS[rule]}, ${FUSION_MODEL_LABELS[model].toLowerCase()}, ${pull}% pull: ${title(b)}`;
              return (
                <button key={pull} type="button" onClick={() => { setRule(rule); setModel(model); setPull(pull); }}
                  className={`h-9 rounded ${current ? 'ring-2 ring-foreground ring-offset-2' : ''}`}
                  style={{ backgroundColor: swatch(b) }} title={label} aria-label={label} />
              );
            })}
          </Row>
        ))}
      </div>
    </Card>
  );
}

const ROWS = FUSION_RULES.flatMap(rule => FUSION_MODELS.map(model => ({ rule, model })));

/** Senate seats at every setting: one bar per cell, seats grouped by national coalition when the
 *  coalitions are national, with a tick at the majority. */
function SenateGrid({ data, ctl }: { data: FusionData; ctl: ReturnType<typeof useFusionSetting> }) {
  const { setting, setRule, setModel, setPull } = ctl;
  const national = setting.scope === 'national';
  return (
    <Card className="p-4">
      <h4 className={`${CARD_HEADING} mb-1`}>Senate at Each Setting</h4>
      <p className={`${CARD_HINT} mb-4 max-w-3xl`}>
        Seats by party under each nominee rule, vote of voters without a candidate, and endorsement pull
        {national ? ', grouped by national coalition' : ''}. The tick marks the {data.senateMajority} seats a
        majority needs. Click a cell to show it; the outlined cell is the one shown.
      </p>
      {/* Phones: each row's label sits above its three cells. */}
      <div className="grid grid-cols-3 sm:grid-cols-[auto_repeat(3,minmax(0,1fr))] gap-x-2 gap-y-2 max-w-4xl">
        <span className="hidden sm:block text-2xs text-muted-foreground pr-2 self-end">Endorsement pull →</span>
        {FUSION_PULL.map(pull => <span key={pull} className="text-3xs sm:text-xs font-medium text-center text-muted-foreground tabular-nums">{pull}%</span>)}
        {ROWS.map(({ rule, model }) => (
          <Row key={`${rule}-${model}`} stack label={`${FUSION_RULE_LABELS[rule]} · ${FUSION_MODEL_LABELS[model]}`}>
            {FUSION_PULL.map(pull => {
              const s = { ...setting, rule, model, pull };
              const current = rule === setting.rule && model === setting.model && pull === setting.pull;
              return (
                <SeatCell key={pull} cell={fusionCell(data, s)} national={national} majority={data.senateMajority}
                  current={current} what={`${FUSION_RULE_LABELS[rule]}, ${FUSION_MODEL_LABELS[model].toLowerCase()}, ${pull}% pull`}
                  onClick={() => { setRule(rule); setModel(model); setPull(pull); }} />
              );
            })}
          </Row>
        ))}
      </div>
    </Card>
  );
}

function SeatCell({ cell, national, majority, current, what, onClick }: {
  cell: FusionCell; national: boolean; majority: number; current: boolean; what: string; onClick: () => void;
}) {
  const total = Object.values(cell.seats).reduce((a, b) => a + b, 0);
  const order = partyOrder();
  const held = (ps: string[]) => order.filter(p => ps.includes(p) && cell.seats[p]);
  const sum = (ps: string[]) => ps.reduce((a, p) => a + (cell.seats[p] ?? 0), 0);
  // National scope: each seat-holding party sits in its national line; lines with the most seats first.
  const groups = national
    ? parseLines(cell.pl).map(l => ({ nominee: l.nominee, parties: held([l.nominee, ...l.endorsers]) }))
      .filter(g => g.parties.length).sort((a, b) => sum(b.parties) - sum(a.parties))
    : [{ nominee: '', parties: held(Object.keys(cell.seats)) }];
  const top = groups.find(g => g.nominee && sum(g.parties) >= majority);
  const caption = top ? `${name(top.nominee)} coalition ${sum(top.parties)}` : null;
  const seatText = groups.flatMap(g => g.parties).map(p => `${name(p)} ${cell.seats[p]}`).join(', ');
  const label = `${what}: ${top ? `${name(top.nominee)}'s coalition holds ${sum(top.parties)} seats. ` : ''}${seatText}`;
  return (
    <button type="button" onClick={onClick} title={label} aria-label={label}
      className={`rounded p-1.5 text-left hover:bg-muted ${current ? 'ring-2 ring-foreground' : 'ring-1 ring-border'}`}>
      <div className="relative flex h-5 gap-0.5">
        {groups.map(g => (
          <div key={g.nominee || 'all'} className="flex h-full rounded-sm overflow-hidden" style={{ width: `${(sum(g.parties) / total) * 100}%` }}>
            {g.parties.map(p => (
              <div key={p} className="h-full" style={{ width: `${(cell.seats[p] / sum(g.parties)) * 100}%`, backgroundColor: PARTY_COLORS[p] }} />
            ))}
          </div>
        ))}
        <div className="absolute -top-0.5 -bottom-0.5 w-0.5 bg-foreground" style={{ left: `${(majority / total) * 100}%` }} />
      </div>
      {caption && (
        <div className="mt-1 text-3xs sm:text-2xs font-medium text-foreground tabular-nums truncate">
          <span className="hidden sm:inline">{caption}</span>
          <span className="sm:hidden">{top!.nominee} coalition {sum(top!.parties)}</span>
        </div>
      )}
    </button>
  );
}

function Row({ label, stack = false, children }: { label: string; stack?: boolean; children: ReactNode }) {
  return (
    <>
      <span className={`text-2xs sm:text-xs font-medium text-foreground pr-2 whitespace-nowrap ${stack ? 'col-span-3 sm:col-span-1 -mb-1 sm:mb-0 sm:self-center' : 'self-center'}`}>{label}</span>
      {children}
    </>
  );
}
