import { useMemo, type ReactNode } from 'react';
import { useUrlState } from '../hooks/useUrlState';
import { DEPTH_KEYS, type DepthKey } from '../constants/depth';
import type { PresidentialElection, PresidentialScenario, ClusterProfile, VoteModelRow, FDCandidateProfile, HouseStateEntry, TopTwoBundle } from '../types';
import { Card } from '@/components/ui/card';
import { PARTY_COLORS, buildDisplayLabels } from '../constants/parties';
import { PIPELINE_LABELS } from '../constants/labels';
import { SHOW_CROSSOVER, PIPELINE_OPTIONS } from '../constants/features';
import { ToggleGroup } from '../components/shared/ToggleGroup';
import { ParticipationSlider, GAP_STOPS } from '../components/shared/ParticipationSlider';
import { StickyControlBar } from '../components/shared/StickyControlBar';
import { uncertaintyAt } from '../lib/uncertainty';
// Gap-compression stops (5-point steps to 30%); the λ=0 floor comes via props.
import presTL5 from '../data/rawMultiPresidentialElectionTurnoutL5.json';
import presTL10 from '../data/rawMultiPresidentialElectionTurnoutL10.json';
import presTL15 from '../data/rawMultiPresidentialElectionTurnoutL15.json';
import presTL20 from '../data/rawMultiPresidentialElectionTurnoutL20.json';
import presTL25 from '../data/rawMultiPresidentialElectionTurnoutL25.json';
import presTL30 from '../data/rawMultiPresidentialElectionTurnoutL30.json';
// Senate bill vote model (rank-7 winnow + depth-7 president) for the divergent-bills panel.
import senVMTurnout from '../data/senateVoteModelTurnout.json';
import senVML5 from '../data/senateVoteModelTurnoutL5.json';
import senVML10 from '../data/senateVoteModelTurnoutL10.json';
import senVML15 from '../data/senateVoteModelTurnoutL15.json';
import senVML20 from '../data/senateVoteModelTurnoutL20.json';
import senVML25 from '../data/senateVoteModelTurnoutL25.json';
import senVML30 from '../data/senateVoteModelTurnoutL30.json';
import { NationalFPTPProjection } from '../components/presidential/NationalFPTPProjection';
import { IRVSankey } from '../components/presidential/IRVSankey';
import { PresidentialComparison } from '../components/presidential/PresidentialComparison';
import { CondorcetMatrix } from '../components/presidential/CondorcetMatrix';
import { PartyProfileCard } from '../components/shared/PartyProfileCard';
import { PresidentRangeCard } from '../components/presidential/PresidentRangeCard';
import { CollapsibleSection } from '../components/shared/CollapsibleSection';
import { ECScenarioCards, ContingentVoteCard } from '../components/presidential/ECScenarioCards';
import { ECCartogram } from '../components/presidential/ECCartogram';
import { FusionPresidencyView, FusionPresidencySummary } from '../components/fusion/FusionPresidencyView';
import { FusionMainControls } from '../components/fusion/FusionControls';
import { useFusionSetting } from '../lib/fusion';
import { TopTwoScenarioCards } from '../components/presidential/TopTwoScenarioCards';
import { TopTwoCartogram, type TopTwoAlloc, type TopTwoMethod } from '../components/presidential/TopTwoCartogram';
import {
  ecWeights, allocateEC, contingentVote, nationalFirstChoice,
  EC_METHODS, type ECMethod, type ECTally,
} from '../lib/ecAllocation';
import { PAGE_TITLE, SECTION_HEADING, CARD_HEADING, GROUP_LABEL, FIELD_LABEL, CARD_HINT, MINOR_HEADING } from '../constants/typography';
import { RuleCards, type Rule } from '../components/shared/RuleCards';
import { MethodSteps } from '../components/shared/MethodSteps';
import { SYSTEM_COLORS } from '../constants/parties';
import { SIGNAL } from '../lib/bam';
import { useScenarioFiles, useLazyData, fetchJson } from '../hooks/useDissolve';
import { loadScenario, type ByStop } from '../lib/dissolve';
import { DissolveMenu } from '../components/shared/DissolveMenu';

const GENERAL_FILES = ['rawMultiPresidentialElection'] as const;

interface Props {
  factorDev: PresidentialElection;
  rawMulti:  PresidentialElection;
  rawMultiTurnout: PresidentialElection;
  clusters:  ClusterProfile[];
  fdProfiles: Record<string, FDCandidateProfile>;
  senateVotes: VoteModelRow[];
  houseStateMap: Record<string, HouseStateEntry>;
  /** Optional control rendered first in the sticky control bar (e.g. the Presidency View toggle). */
  controlBarExtra?: ReactNode;
}

const PRES_LABELS = PIPELINE_LABELS;

// The three counting rules the page switches between. The instructive ballot is the frame the two
// ranked rules run inside, so it sits above these as a banner rather than as a fourth card.
const PRESIDENCY_RULES: Rule[] = [
  {
    key: 'condorcet',
    term: 'Condorcet',
    color: SYSTEM_COLORS.Condorcet,
    what: 'Elects whoever beats every rival head-to-head.',
    pros: ['Rewards broad acceptability: a candidate many voters rank second can beat one with more first choices.'],
    cons: ['Leans to the center: a compromise candidate can beat a party with a strong but narrow base.'],
    cost: 0,
  },
  {
    key: 'irv',
    term: 'IRV',
    color: SYSTEM_COLORS.IRV,
    what: 'Drops the last-place candidate each round and moves those ballots to their next choice, until one holds a majority.',
    pros: [
      "A party's voters keep a say after its candidate is out.",
      'Rewards a strong first-choice base.',
    ],
    cons: ['Can knock out a broadly preferred candidate early, before transfers reach them.'],
    cost: 1,
  },
  {
    key: 'fusion',
    term: 'Plurality + fusion',
    color: SYSTEM_COLORS.Fusion,
    what: "Parties endorse shared nominees, and a nominee's votes on every endorsing party's line add up. Most votes wins.",
    pros: [
      "Uses today's one-mark ballot.",
      'Each party keeps its own line, so the count shows which parties carried the winner.',
    ],
    cons: [
      'Works only if parties agree on shared nominees before the election. The fusion counts here assume they do.',
      // Default lines at every stop: DSA | STY:CUP,LBR,OAO,LP,PRG | CON:NAT (viz/public/data/fusion/fusionL*.json).
      'Folds most parties into a few broad lines. At the default setting there are two coalitions, and Democratic Socialists run alone.',
    ],
    cost: 3,
  },
];

/** The two ranked counting rules, in the order the page presents them. FPTP and plurality with
 *  fusion sit lower on the page, under results without ranked ballots. */
type Method = 'Condorcet' | 'IRV';

/**
 * One column per distinct winner. Tailwind needs the class as a literal, so these are
 * spelled out rather than interpolated.
 *
 * Three winners step 1 → 2 → 3 rather than jumping straight from one column to three: at
 * tablet width two winners fit side by side and the third wraps below, which is a far
 * gentler transition than every column becoming a full-width row at once.
 */
const GROUP_COLS: Record<number, string> = {
  1: '',
  2: 'md:grid-cols-2',
  3: 'md:grid-cols-2 xl:grid-cols-3',
};

function PresCell({ signs, partyCode }: { signs: string | undefined; partyCode: string }) {
  const color = PARTY_COLORS[partyCode] ?? '#6b7280';
  if (!signs) return <span className="text-slate-300 text-xs">—</span>;
  return (
    <span
      className="text-xs font-bold px-2 py-0.5 rounded border whitespace-nowrap"
      style={
        signs === 'SIGN'
          ? { backgroundColor: color + '18', color, borderColor: color + '55' }
          : { backgroundColor: SIGNAL.noBg, color: SIGNAL.noStrong, borderColor: SIGNAL.noBorder }
      }
    >
      {signs === 'SIGN' ? 'Signs' : 'Vetoes'}
    </span>
  );
}

type Count = 'ranked' | 'fusion';
const COUNTS: readonly Count[] = ['ranked', 'fusion'];
const COUNT_LABELS: Record<Count, string> = { ranked: 'Ranked ballots', fusion: 'Plurality + fusion' };

export function PresidentialTab({ factorDev, rawMulti, rawMultiTurnout,
                                  clusters, senateVotes, houseStateMap,
                                  controlBarExtra }: Props) {
  const [scenarioSel, setScenario] = useUrlState<PresidentialScenario>('scenario', 'rawMulti', { allowed: PIPELINE_OPTIONS, map: { factorDev: 'crossover', rawMulti: 'party-line' } });
  // With parties dissolved every payload below is that field's run (party-line only, no bootstrap).
  const dz = useScenarioFiles<{ rawMultiPresidentialElection: ByStop<PresidentialElection> }>(GENERAL_FILES);
  const dzd = dz.on ? dz.data.rawMultiPresidentialElection : undefined;
  const scenario: PresidentialScenario = dzd ? 'rawMulti' : scenarioSel;
  // Participation: gap-compression stop (0 = observed 2024 turnout … 100 = full parity).
  const [part, setPart] = useUrlState<string>('part', '5', { allowed: ['0', '5', '10', '15', '20', '25', '30'] });
  // Plurality with fusion swaps the ranked-ballot sections for its own view. Party-line, full
  // field only: Crossover and dissolved fields have no fusion payload.
  const [count, setCount] = useUrlState<Count>('count', 'ranked', { allowed: [...COUNTS] });
  const fusionAvailable = scenario === 'rawMulti' && !dzd;
  const fusionCtl = useFusionSetting();
  const fusionOn = count === 'fusion' && fusionAvailable;
  const gi = Math.max(0, GAP_STOPS.indexOf(Number(part) as typeof GAP_STOPS[number]));
  const rmStops = dzd ? GAP_STOPS.map(st => dzd[String(st)]) : [rawMultiTurnout, presTL5, presTL10, presTL15, presTL20, presTL25, presTL30] as unknown as PresidentialElection[];
  // The general is a 5-finalist IRV/Condorcet contest — voters rank all 5, so there is no ballot-
  // depth toggle here. But WHICH 5 finalists advance depends on the primary's depth setting (shared
  // with the Primary view via the 'depth' URL param), so the general reads the depth-N finalists.
  const [depth] = useUrlState<DepthKey>('depth', 'top7', { allowed: [...DEPTH_KEYS] });
  // Bootstrap resample probabilities exist only for the raw multi-party pipeline at rank-7
  // ballots — Crossover (Factor Dev) has no uncertainty payload, and the bootstrap ran only the
  // top7 depth, so at any other depth the distribution describes a different finalist field and
  // a different president than the one on screen. Same gate HouseTab uses for its whiskers.
  const ud = scenario === 'rawMulti' && depth === 'top7' && !dzd ? uncertaintyAt(gi) : undefined;
  // Top-two per-state splits, lazily loaded like generalDepth: a state's payload carries only
  // first-choice shares, so whether a voter ranked one finalist above another comes from here.
  const lazy = <T,>(name: string) => (dzd ? () => loadScenario<T>(dz.key, name) : () => fetchJson<T>(`data/${name}.json`));
  const topTwo = useLazyData<TopTwoBundle>(dzd ? `${dz.key}/topTwo` : 'topTwo', lazy('topTwo'));
  const depthBundle = useLazyData<Record<string, Record<string, PresidentialElection>>>(
    depth === 'full' ? null : dzd ? `${dz.key}/generalDepth` : 'generalDepth', lazy('generalDepth'));
  const gd = (scenario === 'rawMulti' && depth !== 'full') ? depthBundle?.[depth]?.[part] : null;
  const rm = scenario !== 'rawMulti' ? rawMulti : (gd ?? rmStops[gi]);
  const data = scenario === 'rawMulti' ? rm : factorDev;

  const clusterByParty = useMemo(
    () => Object.fromEntries(clusters.map(c => [c.party, c])),
    [clusters],
  );

  // Raw Multi winners
  const rmCondWinner = rm.condorcetWinner;
  const rmIrvWinner  = rm.irvWinner;
  const rmCondParty  = rmCondWinner.split('_')[0];
  const rmIrvParty   = rmIrvWinner.split('_')[0];

  // Build Raw Multi display labels (CON_1 → CON when sole numbered variant)
  const rmLabels = useMemo(() => {
    const codes = new Set<string>();
    for (const r of rm.irvRounds) for (const c of r.candidates) codes.add(c.code);
    return buildDisplayLabels(codes);
  }, [rm]);
  const rmLabel = (code: string) => rmLabels[code] ?? code;

  // Top-two splits exist for the party-line pipeline at the four ranked depths only: Crossover
  // fields a different candidate set, and 'full' ranking has no matching primary tree. Same
  // shape of gate as the uncertainty payload above.
  const t2Cell = scenario === 'rawMulti' && depth !== 'full'
    ? topTwo?.[depth]?.[part]
    : undefined;

  // Factor Dev winner (same for both methods)
  const fdWinner     = factorDev.condorcetWinner;
  const fdWinnerParty = fdWinner.split('_')[0];

  // Grouped by winner rather than listed per rule, so rules that agree share one card instead
  // of repeating it.
  const nationalGroups = useMemo(() => {
    const entries: { method: Method; winner: string }[] = [
      { method: 'Condorcet', winner: data.condorcetWinner },
      { method: 'IRV', winner: data.irvWinner },
    ];
    const groups: { winner: string; methods: Method[] }[] = [];
    for (const e of entries) {
      const found = groups.find(g => g.winner === e.winner);
      if (found) found.methods.push(e.method);
      else groups.push({ winner: e.winner, methods: [e.method] });
    }
    return groups;
  }, [data]);

  // The college without the override: four allocation rules over the same state results.
  const ecWeightMap = useMemo(() => ecWeights(houseStateMap), [houseStateMap]);
  const ecTallies = useMemo(() => Object.fromEntries(
    EC_METHODS.map(m => [m, allocateEC(data.irvStateWinners, ecWeightMap, m)]),
  ) as Record<ECMethod, ECTally>, [data, ecWeightMap]);
  const houseVote = useMemo(() => contingentVote(data.irvStateWinners), [data]);
  // Condorcet by default: it is the rule the rest of the site treats as the honest one, so
  // the map opens on the case where the college still fails to elect its winner.
  const [ecView, setEcView] = useUrlState<ECMethod>('ec', 'condorcet', { allowed: [...EC_METHODS] });
  // Top-two map: allocation x method, with first-choice share as an overriding baseline.
  const [t2Share, setT2Share] = useUrlState<string>('t2s', '', { allowed: ['', '1'] });
  const [t2Alloc, setT2Alloc] = useUrlState<TopTwoAlloc>('t2a', 'prop', { allowed: ['prop', 'wta'] });
  const [t2Method, setT2Method] = useUrlState<TopTwoMethod>('t2m', 'condorcet', { allowed: ['condorcet', 'irv'] });

  // Senate bill vote model at the current turnout stop (rank-7 winnow + depth-7 president).
  const senVMStops = [senVMTurnout, senVML5, senVML10, senVML15, senVML20, senVML25, senVML30] as unknown as VoteModelRow[][];
  const senVotesRank7 = senVMStops[gi];
  // Bills where Raw Multi Condorcet and IRV presidents act differently
  const divergentBills = useMemo(
    // Keyed on the presidents this tab is displaying, not on the fixed columns: those carry the
    // winners of the tree that built the file, which at rank-7 and no turnout compression is a
    // different Condorcet president than the one shown above. Identical parties give identical
    // signs, so this is empty whenever both methods elect the same president — no branch needed.
    () => senVotesRank7.filter(r => {
      const cond = r.presSignsByParty?.[rmCondParty];
      const irv = r.presSignsByParty?.[rmIrvParty];
      return cond !== undefined && irv !== undefined && cond !== irv;
    }),
    [senVotesRank7, rmCondParty, rmIrvParty],
  );

  /**
   * The chart that shows how a rule reached its winner. Rendered inside that winner's column,
   * so the matrix always sits under a Condorcet result and the flow under an IRV one.
   *
   * The matrix drops to scale 1 here: at 1.5 it is ~480px wide, which overflows a third of the
   * grid, and it scrolls horizontally rather than shrinking the cells past legibility.
   */
  const methodVisual = (m: Method) => {
    if (m === 'Condorcet') {
      return (
        <Card className="p-4">
          <h4 className={`${CARD_HEADING} mb-1`}>
            Head-to-Head Matrix
          </h4>
          <p className={`${CARD_HINT} mb-3`}>
            Every possible pairing: green = row candidate wins; red = row candidate loses. The
            winner beats all other candidates (all-green row).
          </p>
          <div className="overflow-x-auto">
            <CondorcetMatrix matchups={data.condorcetMatchups} condorcetWinner={data.condorcetWinner} />
          </div>
        </Card>
      );
    }
    return (
      <Card className="p-4">
        <h4 className={`${CARD_HEADING} mb-1`}>
          Vote Flow
        </h4>
        <p className={`${CARD_HINT} mb-3`}>
          Each column is one elimination round. Eliminated candidates&apos; votes redistribute to the
          remaining field.
        </p>
        <IRVSankey rounds={data.irvRounds} irvWinner={data.irvWinner} />
      </Card>
    );
  };

  return (
    <div className="space-y-8">
      <div>
        <h2 className={`${PAGE_TITLE} mb-1`}>Presidential General Election</h2>
      </div>

      <div className="rounded-lg border border-border bg-card px-3 py-2.5 flex flex-col sm:flex-row sm:items-baseline gap-x-3 gap-y-1">
        <h4 className={`${MINOR_HEADING} shrink-0`}>Instructive Ballot</h4>
        <p className={`${CARD_HINT} leading-snug`}>
          The ranked counts use it: each ballot tells the electors to count the vote for whichever of the
          top two finalists the voter ranked higher, and states apportion electors proportionally. The
          Electoral College stays intact, and the election is not thrown to the House.
        </p>
      </div>

      <RuleCards rules={PRESIDENCY_RULES} active={fusionOn ? ['fusion'] : ['condorcet', 'irv']} />

      <StickyControlBar label="Presidency settings">
        {controlBarExtra}
        {SHOW_CROSSOVER && !dzd && (
          <ToggleGroup label="Scenario" value={scenario} onChange={setScenario}
            options={PIPELINE_OPTIONS} labels={PRES_LABELS} />
        )}
        {scenario === 'rawMulti' && (
          <ParticipationSlider value={Number(part)} onChange={v => setPart(String(v))} />
        )}
        {fusionAvailable && (
          <ToggleGroup label="Count" value={fusionOn ? 'fusion' : 'ranked'} onChange={setCount}
            options={COUNTS} labels={COUNT_LABELS} />
        )}
        {fusionOn && <FusionMainControls ctl={fusionCtl} />}
        {!fusionOn && <DissolveMenu status={dz.status} />}
      </StickyControlBar>

      {scenario === 'rawMulti' && (
        <MethodSteps methods={fusionOn ? ['fusion'] : ['condorcet', 'irv']} office="president" scope={fusionCtl.setting.scope} />
      )}

      {fusionOn ? (
        <FusionPresidencyView stop={part} houseStateMap={houseStateMap}
          ranked={{ irv: rmIrvParty, condorcet: rmCondParty }} />
      ) : (<>

      {/* Presidential Outcomes — scenario-dependent */}
      {scenario === 'rawMulti' ? (
        <div className="space-y-4">
          <h3 className={SECTION_HEADING}>Election Results w/ Instructive Ballot (National Override)</h3>
          <p className={CARD_HINT}>
            One nationwide vote, apportioned to electors by the instructive ballot in Condorcet and IRV. {nationalGroups.length === 1
              ? 'Condorcet and IRV elect the same president.'
              : 'Condorcet and IRV elect different presidents from the same ballots.'}
          </p>
          <div className={`grid gap-4 items-start ${GROUP_COLS[nationalGroups.length] ?? ''}`}>
            {nationalGroups.map(g => (
              <div key={g.winner} className="space-y-3">
                <h4 className={GROUP_LABEL}>
                  {g.methods.join(' · ')} — {rmLabel(g.winner)}
                </h4>
                {ud?.president && (
                  <p className={CARD_HINT}>
                    {g.methods.map(m => {
                      const share = ud.president[m === 'IRV' ? 'irv' : 'cond'].dist[g.winner.split('_')[0]] ?? 0;
                      return `${m === 'IRV' ? 'IRV' : 'Condorcet'} elects ${rmLabel(g.winner)} in ${Math.round(share * 100)}%`;
                    }).join('; ')} of {ud.nDraws.toLocaleString()} simulations.
                  </p>
                )}
                {clusterByParty[g.winner.split('_')[0]] && (
                  <PartyProfileCard cluster={clusterByParty[g.winner.split('_')[0]]} />
                )}
                {/* The evidence for each rule in this column, in the page's rule order: side by
                    side when one full-width column carries both rules. */}
                <div className={`grid gap-3 items-start ${nationalGroups.length === 1 && g.methods.length > 1 ? 'lg:grid-cols-2' : ''}`}>
                  {g.methods.map(m => <div key={m}>{methodVisual(m)}</div>)}
                </div>
              </div>
            ))}
          </div>

          {divergentBills.length > 0 && (
            <CollapsibleSection
              id="bills"
              title={`See ${divergentBills.length} bill${divergentBills.length !== 1 ? 's' : ''} with different presidential outcomes`}
              hint={`Where ${rmCondParty} (Condorcet) and ${rmIrvParty} (IRV) act differently`}
            >
              <Card className="overflow-hidden border-amber-300">
                <div className={`hidden md:grid grid-cols-[1fr_80px_80px] gap-x-2 px-4 py-2 border-b border-border/50 ${FIELD_LABEL}`}>
                  <div>Bill</div>
                  <div className="text-center font-bold" style={{ color: PARTY_COLORS[rmCondParty] ?? '#6b7280' }}>{rmCondParty}</div>
                  <div className="text-center font-bold" style={{ color: PARTY_COLORS[rmIrvParty] ?? '#6b7280' }}>{rmIrvParty}</div>
                </div>

                <div className="divide-y divide-slate-100">
                  {divergentBills.map(r => (
                    <div
                      key={r.variable}
                      className="flex flex-col md:grid md:grid-cols-[1fr_80px_80px] gap-x-2 items-start md:items-center px-4 py-2.5 bg-amber-50/30"
                    >
                      <div className="min-w-0 mb-1 md:mb-0">
                        <div className="text-sm text-foreground leading-snug">{r.question}</div>
                        <div className="text-xs text-muted-foreground mt-0.5">{r.domain}</div>
                      </div>
                      <div className="flex justify-center">
                        <PresCell signs={r.presSignsByParty?.[rmCondParty]} partyCode={rmCondParty} />
                      </div>
                      <div className="flex justify-center">
                        <PresCell signs={r.presSignsByParty?.[rmIrvParty]} partyCode={rmIrvParty} />
                      </div>
                    </div>
                  ))}
                </div>
              </Card>
            </CollapsibleSection>
          )}
        </div>
      ) : (
        /* Factor Dev — every rule elects the same president, so one column holds all three charts. */
        <div className="space-y-4">
          <h3 className={SECTION_HEADING}>Presidential Outcome</h3>
          <p className={CARD_HINT}>
            Both Condorcet and IRV elect the same president under Factor Dev.
          </p>
          <div className="space-y-3">
            <h4 className={GROUP_LABEL}>
              Winner — {fdWinner}
            </h4>
            {clusterByParty[fdWinnerParty] && (
              <div className="max-w-sm"><PartyProfileCard cluster={clusterByParty[fdWinnerParty]} /></div>
            )}
            {(['Condorcet', 'IRV'] as Method[]).map(m => <div key={m}>{methodVisual(m)}</div>)}
          </div>
        </div>
      )}

      {/* State Results — the national result laid out state by state, and the one place the
          unallocated vote sits beside the two allocations of it. Not collapsed: this is the
          interactive view of the result above, not supporting detail behind it. */}
      {t2Cell && (
        <div className="space-y-4">
          <div>
            <h3 className={`${SECTION_HEADING} mb-1`}>State Results</h3>
            <p className={CARD_HINT}>
              How the top-two reduction lands across the states, against the raw first-choice vote
              it is drawn from.
            </p>
          </div>
          <Card className="p-4">
            <TopTwoCartogram
              cell={t2Cell}
              stateWinners={data.irvStateWinners}
              nationalShares={nationalFirstChoice(data.irvRounds)}
              share={t2Share === '1'}
              alloc={t2Alloc}
              method={t2Method}
              onShare={v => setT2Share(v ? '1' : '')}
              onAlloc={setT2Alloc}
              onMethod={setT2Method}
              label={rmLabel}
            />
          </Card>
        </div>
      )}

      {/* Election Results Without National Override — the same ballots run through the college.
          Four rules, not six: a state's payload carries one first-choice share vector and two
          single winners, so proportional allocation can only be FPTP, and IRV and Condorcet can
          only be winner-take-all. */}
      {/* Which of the ballot's two clauses is load-bearing. Top two only, states free to go
          winner-take-all: the narrowing still delivers the national winner, so proportionality
          is insurance for a close race rather than the mechanism. */}
      {t2Cell && (
        <CollapsibleSection
          id="top2"
          title="Election Results w/ Partial Instructive Ballot (top 2)"
          hint="States must count the top two, but may go winner-take-all"
        >
          <p className={CARD_HINT}>
            Only the ballot&apos;s first clause binds: every vote counts for whichever of the two
            national finalists the voter ranked higher, and each state then allocates its electors
            however it likes. The narrowing alone is what keeps the result out of the House.
          </p>
          <TopTwoScenarioCards cell={t2Cell} clusterByParty={clusterByParty} label={rmLabel} />
        </CollapsibleSection>
      )}

      <CollapsibleSection
        id="noballot"
        title="Election Results w/o Instructive Ballot"
        hint="States apportion electors with no regard to the top two"
      >
        <p className={CARD_HINT}>
          Drop the narrowing as well and each state counts the whole field on its own. Three of the
          four rules then fail to seat anyone, and the presidency falls to the House.
        </p>
        <ECScenarioCards tallies={ecTallies} contingent={houseVote} clusterByParty={clusterByParty} />
        <Card className="p-4">
          <ECCartogram tallies={ecTallies} mapView={ecView} onMapView={setEcView} />
        </Card>
        <ContingentVoteCard contingent={houseVote} />
      </CollapsibleSection>

      {/* The plurality counts: no ranking at all. Smaller than the ranked results above, which
          are the page's headline. */}
      <div className="space-y-3">
        <div>
          <h3 className={`${SECTION_HEADING} mb-1`}>Election Results w/o Ranked Ballots</h3>
          <p className={CARD_HINT}>
            Under plurality, each voter marks one candidate, and the most votes wins.
            {fusionAvailable && " Under plurality + fusion, each voter marks their own party's line, which counts for the nominee it endorses, and the most votes wins."}
          </p>
        </div>
        <div className="grid gap-4 md:grid-cols-2 items-start">
          <NationalFPTPProjection shares={nationalFirstChoice(data.irvRounds)} label={rmLabel} />
          {fusionAvailable && (
            <FusionPresidencySummary stop={part} houseStateMap={houseStateMap} onOpen={() => {
              setCount('fusion');
              window.scrollTo({ top: 0, behavior: 'smooth' });
            }} />
          )}
        </div>
      </div>

      {/* Presidential Policy Comparison — Factor Dev only */}
      {scenario === 'factorDev' && (
        <Card className="p-4">
          <h4 className={`${CARD_HEADING} mb-1`}>
            Presidential Policy Comparison — Factor Dev · Raw Multi
          </h4>
          <p className={`${CARD_HINT} mb-4`}>
            How likely each potential president would sign or veto major legislation.
            Amber rows highlight where the presidents disagree. % = fraction of the president&apos;s
            voter coalition that supports the bill.
          </p>
          {/* `rm`, not the static `rawMulti` prop: this card names its party-line president, and
              the depth and turnout controls above have to move it too. */}
          <PresidentialComparison rows={senateVotes} factorDev={factorDev} rawMulti={rm} />
        </Card>
      )}

      {/* Last on the page: how far the result could move is what you ask after seeing the result,
          the head-to-head matrix, the vote flow and the map — not before any of them. */}
      {ud && ud.president && (
        <Card className="p-4">
          <PresidentRangeCard gi={gi} nDraws={ud.nDraws} />
        </Card>
      )}
      </>)}
    </div>
  );
}
