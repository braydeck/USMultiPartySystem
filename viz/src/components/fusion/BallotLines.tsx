import { PARTY_COLORS, PARTY_NAMES, getContrastText } from '../../constants/parties';
import type { BallotLine } from '../../lib/fusion';

const name = (p: string) => PARTY_NAMES[p] ?? p;

/** Each nominee on the ballot, with the parties that endorse them on their own lines. */
export function BallotLines({ lines, votes }: { lines: BallotLine[]; votes?: Record<string, number> }) {
  return (
    <ul className="space-y-1.5">
      {lines.map(l => {
        const c = PARTY_COLORS[l.nominee] ?? '#6b7280';
        return (
          <li key={l.nominee} className="flex flex-wrap items-center gap-2 text-sm">
            <span className="rounded px-2 py-0.5 text-xs font-semibold"
              style={{ backgroundColor: c, color: getContrastText(c) }}>
              {name(l.nominee)} nominee
            </span>
            {votes?.[l.nominee] != null && (
              <span className="tabular-nums font-semibold text-foreground">{votes[l.nominee].toFixed(1)}%</span>
            )}
            <span className="text-muted-foreground text-xs">
              {l.endorsers.length
                ? <>also on the {l.endorsers.map(name).join(', ')} line{l.endorsers.length > 1 ? 's' : ''}</>
                : 'own line only'}
            </span>
          </li>
        );
      })}
    </ul>
  );
}
