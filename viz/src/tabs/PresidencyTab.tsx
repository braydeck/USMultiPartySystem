import type { ComponentProps } from 'react';
import { useUrlState } from '../hooks/useUrlState';
import { PrimaryTab } from './PrimaryTab';
import { PresidentialTab } from './PresidentialTab';
import { ToggleGroup } from '../components/shared/ToggleGroup';

type View = 'qualifying' | 'runoff';

interface Props {
  generalProps: Omit<ComponentProps<typeof PresidentialTab>, 'controlBarExtra'>;
  primaryProps: Omit<ComponentProps<typeof PrimaryTab>, 'controlBarExtra'>;
}

/** Unified Presidency scenario: a Qualifying round/Runoff view toggle (default Runoff) injected
 * into the active child tab's sticky control bar, so View and Scenario sit on one bar. */
export function PresidencyTab({ generalProps, primaryProps }: Props) {
  const [view, setView] = useUrlState<View>('view', 'runoff', { allowed: ['qualifying', 'runoff'], aliases: { general: 'runoff', primary: 'qualifying' } });

  const viewToggle = (
    <ToggleGroup
      label="View"
      value={view}
      onChange={setView}
      options={['qualifying', 'runoff'] as const}
      labels={{ qualifying: 'Qualifying round', runoff: 'Runoff' }}
    />
  );

  return view === 'runoff'
    ? <PresidentialTab {...generalProps} controlBarExtra={viewToggle} />
    : <PrimaryTab {...primaryProps} controlBarExtra={viewToggle} />;
}
