import { ToggleGroup } from './ToggleGroup';
import { useDcStatehood } from '../../lib/dc';

/** Settings-bar switch for DC statehood. Off (the default) drops DC's senators and House members. */
export function DcToggle() {
  const [dc, setDc] = useDcStatehood();
  return (
    <span title={dc
      ? 'DC is a state: two senators and its House members.'
      : 'DC is not a state: no senators and no House members. Its voters still choose 4 presidential electors.'}>
      <ToggleGroup label="DC statehood" value={dc ? 'on' : 'off'} onChange={v => setDc(v === 'on')}
        options={['off', 'on'] as const} labels={{ off: 'Off', on: 'On' }} />
    </span>
  );
}
