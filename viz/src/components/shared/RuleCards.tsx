import { MINOR_HEADING, CARD_HINT } from '../../constants/typography';

/**
 * One card per counting rule, side by side: what it does, its advantages, its tradeoffs, and what a
 * party loses by running its own candidate. The rule the page is showing gets a ring in its colour,
 * and below tablet width it is the only card shown, so the primer doesn't push the results down.
 *
 * The richer sibling of `MechanismStrip`, for the pages that let the reader switch between rules.
 */
export interface Rule {
  /** Matches the page's method key, for the active ring. */
  key: string;
  term: string;
  color: string;
  what: string;
  pros: string[];
  cons: string[];
  /** What running its own candidate costs a party: 0 almost nothing, 1 a little, 3 a lot. */
  cost: 0 | 1 | 3;
}

const COST_LABEL: Record<Rule['cost'], string> = { 0: 'Almost nothing', 1: 'A little', 3: 'A lot' };

export function CostPips({ n, color }: { n: number; color: string }) {
  return (
    <span className="flex gap-0.5" aria-hidden>
      {[0, 1, 2].map(i => (
        <span key={i} className={`w-3 h-1.5 rounded-sm ${i < n ? '' : 'bg-muted-foreground/20'}`}
          style={i < n ? { backgroundColor: color } : undefined} />
      ))}
    </span>
  );
}

function Points({ label, items, mark }: { label: string; items: string[]; mark: string }) {
  return (
    <div>
      <div className="text-3xs font-semibold uppercase tracking-widest text-muted-foreground mb-0.5">{label}</div>
      <ul className="space-y-0.5">
        {items.map(t => (
          <li key={t} className="flex gap-1.5 text-2xs leading-snug text-foreground/85">
            <span className="shrink-0 w-2 text-muted-foreground" aria-hidden>{mark}</span>{t}
          </li>
        ))}
      </ul>
    </div>
  );
}

export function RuleCards({ rules, active }: { rules: Rule[]; active: string[] }) {
  return (
    <div className={`grid gap-3 ${rules.length === 3 ? 'md:grid-cols-3' : 'sm:grid-cols-2'}`}>
      {rules.map(r => {
        const on = active.includes(r.key);
        return (
          <div key={r.key}
            className={`rounded-lg border border-border bg-card p-3 flex-col gap-2 ${on ? 'flex' : 'hidden md:flex'}`}
            style={on ? { boxShadow: `0 0 0 2px ${r.color}` } : undefined}>
            <div>
              <h4 className={`${MINOR_HEADING} mb-1`} style={{ color: r.color }}>{r.term}</h4>
              <p className={`${CARD_HINT} leading-snug`}>{r.what}</p>
            </div>
            <Points label="Advantages" items={r.pros} mark="+" />
            <Points label="Tradeoffs" items={r.cons} mark="−" />
            <div className="mt-auto pt-2 border-t border-border/50 flex items-center justify-between gap-2">
              <span className="text-2xs text-muted-foreground">Cost of running its own candidate</span>
              <span className="flex items-center gap-1.5">
                <CostPips n={r.cost} color={r.color} />
                <span className="text-2xs font-semibold text-foreground">{COST_LABEL[r.cost]}</span>
              </span>
            </div>
          </div>
        );
      })}
    </div>
  );
}
