import { useMemo, useState, useEffect } from 'react';
import { useUrlState, resetUrlParams } from '../hooks/useUrlState';
import { usePartyHighlight } from '../hooks/usePartyHighlight';
import { Card } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import type { HouseSeat, TransferMatrix, HouseStateEntry, ClusterProfile, FDHouseSeat, FPTPState, DistrictResult } from '../types';
import { IdeologicalConstellation } from '../components/house/IdeologicalConstellation';
import { HouseMap } from '../components/house/HouseMap';
import { StateDrilldown, toGroups } from '../components/house/StateDrilldown';
import { HouseGridChart } from '../components/house/HouseGridChart';
import { PartyHighlightFilter } from '../components/house/PartyHighlightFilter';
import { seatTotals } from '../lib/seatTotals';
import { ParliamentChart } from '../components/shared/ParliamentChart';
import { PartyVariantBar } from '../components/shared/PartyVariantBar';
import { PartyProfileGrid } from '../components/shared/PartyProfileGrid';
import { FPTPvsSTV } from '../components/house/FPTPvsSTV';
import { UrbSubRurChart } from '../components/house/UrbSubRurChart';
import { FPTPDisproportionality } from '../components/house/FPTPDisproportionality';
import { TransferFlowChart } from '../components/house/TransferFlowChart';
import { QuotaCompositionChart } from '../components/house/QuotaCompositionChart';
// import { BallotExhaustionChart } from '../components/house/BallotExhaustionChart'; // parked
import { FLOW_VIEWS, FLOW_VIEW_LABELS, FLOW_SORTS_TRANSFERS, FLOW_SORTS_COMPOSITION, FLOW_SORT_LABELS, type FlowView, type FlowSort } from '../lib/partyFlow';
import { configAt, flowKey, type QuotaFlows } from '../lib/quotaFlows';
import { StateSeatsTable } from '../components/house/StateSeatsTable';
import { PartyListView, seatMapToHouseSeats, Stat } from '../components/house/PartyListView';
import type { PLConfig } from '../components/house/PartyListView';
import { MmpView } from '../components/house/MmpView';
import type { MmpConfig, MmpNational } from '../components/house/MmpView';
import { ReserveView } from '../components/house/ReserveView';
import type { ReserveConfig, ReserveNational } from '../components/house/ReserveView';
import { VotesVsSeats, type Span, type SystemEntry } from '../components/shared/VotesVsSeats';
import { VariantImpactChart } from '../components/house/VariantImpactChart';
import { AttractionDriverChart } from '../components/house/AttractionDriverChart';
import { VariantAttractionChart } from '../components/house/VariantAttractionChart';
import type { ParliamentSegment } from '../components/shared/ParliamentChart';
import { CLUSTER_TO_PARTY, PARTY_TO_CLUSTER, F5_ORDER, PARTY_NAMES, partyOrder, FACTOR_LABELS, DISPLAY_FACTORS } from '../constants/parties';
import depthNational from '../data/houseDepthNational.json';
import mmpNational from '../data/houseMmpNational.json';
import reserveNational from '../data/houseReserveNational.json';
import currentHouseBaseline from '../data/currentHouseBaseline.json';
import { PIPELINE_LABELS, HOUSE_SYSTEM_LABELS } from '../constants/labels';
import { SHOW_CROSSOVER, PIPELINE_OPTIONS } from '../constants/features';
import { DEPTH_KEYS, DEPTH_LABELS, type DepthKey } from '../constants/depth';
import { ToggleGroup } from '../components/shared/ToggleGroup';
import { ParticipationSlider, GAP_STOPS } from '../components/shared/ParticipationSlider';
import { StickyControlBar } from '../components/shared/StickyControlBar';
import { CollapsibleSection } from '../components/shared/CollapsibleSection';
import { populationShares, voteSharesAt, partyListSharesAt, houseSeatsFor, houseMap, loadHouseRanges, type HouseRangeData } from '../lib/uncertainty';
// Compression stops (5-point steps to 30% of the turnout gap closed); floor comes via props.
import houseSeatsL5 from '../data/houseSeatsTurnoutL5.json';
import houseSeatsL10 from '../data/houseSeatsTurnoutL10.json';
import houseSeatsL15 from '../data/houseSeatsTurnoutL15.json';
import houseSeatsL20 from '../data/houseSeatsTurnoutL20.json';
import houseSeatsL25 from '../data/houseSeatsTurnoutL25.json';
import houseSeatsL30 from '../data/houseSeatsTurnoutL30.json';
import houseStateMapL5 from '../data/houseStateMapTurnoutL5.json';
import houseStateMapL10 from '../data/houseStateMapTurnoutL10.json';
import houseStateMapL15 from '../data/houseStateMapTurnoutL15.json';
import houseStateMapL20 from '../data/houseStateMapTurnoutL20.json';
import houseStateMapL25 from '../data/houseStateMapTurnoutL25.json';
import houseStateMapL30 from '../data/houseStateMapTurnoutL30.json';
import houseDistL5 from '../data/districtStvResultsTurnoutL5.json';
import houseDistL10 from '../data/districtStvResultsTurnoutL10.json';
import houseDistL15 from '../data/districtStvResultsTurnoutL15.json';
import houseDistL20 from '../data/districtStvResultsTurnoutL20.json';
import houseDistL25 from '../data/districtStvResultsTurnoutL25.json';
import houseDistL30 from '../data/districtStvResultsTurnoutL30.json';
// Crossover (FD) + triple-Wyoming compression stops.
import fdSeats0 from '../data/fdHouseSeatsTurnout.json';
import fdSeats5 from '../data/fdHouseSeatsTurnoutL5.json';
import fdSeats10 from '../data/fdHouseSeatsTurnoutL10.json';
import fdSeats15 from '../data/fdHouseSeatsTurnoutL15.json';
import fdSeats20 from '../data/fdHouseSeatsTurnoutL20.json';
import fdSeats25 from '../data/fdHouseSeatsTurnoutL25.json';
import fdSeats30 from '../data/fdHouseSeatsTurnoutL30.json';
import fdDist0 from '../data/fdDistrictStvResultsTurnout.json';
import fdDist5 from '../data/fdDistrictStvResultsTurnoutL5.json';
import fdDist10 from '../data/fdDistrictStvResultsTurnoutL10.json';
import fdDist15 from '../data/fdDistrictStvResultsTurnoutL15.json';
import fdDist20 from '../data/fdDistrictStvResultsTurnoutL20.json';
import fdDist25 from '../data/fdDistrictStvResultsTurnoutL25.json';
import fdDist30 from '../data/fdDistrictStvResultsTurnoutL30.json';
import seatsTri0 from '../data/houseSeatsTripleTurnout.json';
import seatsTri5 from '../data/houseSeatsTripleTurnoutL5.json';
import seatsTri10 from '../data/houseSeatsTripleTurnoutL10.json';
import seatsTri15 from '../data/houseSeatsTripleTurnoutL15.json';
import seatsTri20 from '../data/houseSeatsTripleTurnoutL20.json';
import seatsTri25 from '../data/houseSeatsTripleTurnoutL25.json';
import seatsTri30 from '../data/houseSeatsTripleTurnoutL30.json';
import distTri0 from '../data/districtStvResultsTripleTurnout.json';
import distTri5 from '../data/districtStvResultsTripleTurnoutL5.json';
import distTri10 from '../data/districtStvResultsTripleTurnoutL10.json';
import distTri15 from '../data/districtStvResultsTripleTurnoutL15.json';
import distTri20 from '../data/districtStvResultsTripleTurnoutL20.json';
import distTri25 from '../data/districtStvResultsTripleTurnoutL25.json';
import distTri30 from '../data/districtStvResultsTripleTurnoutL30.json';
import fdSeatsTri0 from '../data/fdHouseSeatsTripleTurnout.json';
import fdSeatsTri5 from '../data/fdHouseSeatsTripleTurnoutL5.json';
import fdSeatsTri10 from '../data/fdHouseSeatsTripleTurnoutL10.json';
import fdSeatsTri15 from '../data/fdHouseSeatsTripleTurnoutL15.json';
import fdSeatsTri20 from '../data/fdHouseSeatsTripleTurnoutL20.json';
import fdSeatsTri25 from '../data/fdHouseSeatsTripleTurnoutL25.json';
import fdSeatsTri30 from '../data/fdHouseSeatsTripleTurnoutL30.json';
import fdDistTri0 from '../data/fdDistrictStvResultsTripleTurnout.json';
import fdDistTri5 from '../data/fdDistrictStvResultsTripleTurnoutL5.json';
import fdDistTri10 from '../data/fdDistrictStvResultsTripleTurnoutL10.json';
import fdDistTri15 from '../data/fdDistrictStvResultsTripleTurnoutL15.json';
import fdDistTri20 from '../data/fdDistrictStvResultsTripleTurnoutL20.json';
import fdDistTri25 from '../data/fdDistrictStvResultsTripleTurnoutL25.json';
import fdDistTri30 from '../data/fdDistrictStvResultsTripleTurnoutL30.json';
import { PAGE_TITLE, CARD_HEADING, MINOR_HEADING, METRIC_VALUE, CARD_HINT } from '../constants/typography';
import { HouseRuleTable } from '../components/house/HouseRuleTable';
import { MethodSteps } from '../components/shared/MethodSteps';
import { RepresentedByChoice } from '../components/house/RepresentedByChoice';
import { useScenarioFiles, useLazyData, fetchJson } from '../hooks/useDissolve';
import { loadScenario, type ByStop } from '../lib/dissolve';
import { DissolveCompareContext, type DissolveCompare } from '../lib/dissolveCompare';
import { DissolveMenu } from '../components/shared/DissolveMenu';
import { DcToggle } from '../components/shared/DcToggle';
import { useDcStatehood, DC_FIPS, houseSizeLabels } from '../lib/dc';
import {
  MMP_STRATEGIC_SHARES, MMP_STRATEGIC_SHARE_LABELS, MMP_STRATEGIC_SHAPES, MMP_STRATEGIC_SHAPE_LABELS,
  strategicMmpConfig, type MmpStrategicData, type MmpStrategicShape, type MmpStrategicShare,
} from '../lib/mmpStrategic';
import {
  dcHouse, configWithoutDC, reserveConfigWithoutDC, reserveNationalWithoutDC, mmpNationalWithoutDC,
  depthEntryWithoutDC, houseSeatsWithoutDC, electedCounts, mapWithoutDC,
} from '../lib/dcHouse';

// The scenario files the House tab reads for a dissolved field (see lib/dissolve.ts); the three
// big bundles below them load lazily per depth, like their full-field counterparts.
const HOUSE_FILES = ['houseSeats', 'houseStateMap', 'districtStvResults', 'houseSeatsTriple', 'districtStvResultsTriple',
  'houseDepthNational', 'houseMmpNational', 'houseReserveNational', 'transferMatrix'] as const;
type HouseFiles = {
  houseSeats: ByStop<HouseSeat[]>; houseStateMap: ByStop<Record<string, HouseStateEntry>>;
  districtStvResults: ByStop<Record<string, DistrictResult[]>>; houseSeatsTriple: ByStop<HouseSeat[]>;
  districtStvResultsTriple: ByStop<Record<string, DistrictResult[]>>;
  houseDepthNational: typeof BASE_DEPTH_NATIONAL; houseMmpNational: typeof BASE_MMP_NATIONAL;
  houseReserveNational: ReserveNationalMap; transferMatrix: TransferMatrix;
};

interface Props {
  seats: HouseSeat[];
  seatsProbBased: HouseSeat[];
  transfers: TransferMatrix;
  stateMap: Record<string, HouseStateEntry>;
  clusters: ClusterProfile[];
  fdHouseSeats: FDHouseSeat[];
  fptpStates: FPTPState[];
  countyTiers: Record<string, string>;
  districtResults: Record<string, DistrictResult[]>;
  districtCountyMap: Record<string, string[]>;
  houseTransfers: { source: string; totalVoters: number; destinations: { party: string; pct: number }[] }[];
  fdVariantAttraction: { variant: string; party: string; axis: string; direction: string; totalVoters: number; homePct: number; crossPct: number; sources: { party: string; pct: number }[] }[];
  fdCandidatePositions: { code: string; party: string; axis: string; direction: string; F1: number; F2: number; F3: number; F4: number; F5: number }[];
  clusterSpreads: { party: string; n: number; [key: string]: string | number }[];
  fdAttractionDrivers: { variant: string; party: string; axis: string; direction: string; attracted: string; attractedPct: number; factors: { factor: string; pct: number }[] }[];
  fdDistrictResults: Record<string, DistrictResult[]>;
  seatsTriple: HouseSeat[];
  fdHouseSeatsTriple: FDHouseSeat[];
  stateMapTriple: Record<string, HouseStateEntry>;
  districtResultsTriple: Record<string, DistrictResult[]>;
  fdDistrictResultsTriple: Record<string, DistrictResult[]>;
  districtCountyMapTriple: Record<string, string[]>;
  seatsTurnout: HouseSeat[];
  stateMapTurnout: Record<string, HouseStateEntry>;
  districtResultsTurnout: Record<string, DistrictResult[]>;
}

type WyomingRule = 'double' | 'triple';

// Population share by party code, stop-invariant. The pre-built houseSeats*.json bundles already
// carry these as pctPopulation; the depth bundles carry no population field, so they read it here.
const LP_SHARES = populationShares();

/** National seat counts and their density-tier split, per ballot depth x Wyoming map x turnout
 *  stop. A 71 KB projection of housePartyList.json's national blocks, emitted by the same script
 *  in the same loop, so it cannot disagree with the 4.1 MB file it is drawn from. */
type PartyCounts = Record<string, number>;
const BASE_MMP_NATIONAL = mmpNational as unknown as Record<'double' | 'triple', Record<string, MmpNational>>;

type ReserveNationalMap = Record<string, Record<string, Record<string, ReserveNational>>>;
const BASE_RESERVE_NATIONAL = reserveNational as unknown as ReserveNationalMap;

type TierBlock = { urban: PartyCounts; suburban: PartyCounts; rural: PartyCounts };
const BASE_DEPTH_NATIONAL = depthNational as unknown as Record<string, Record<string, Record<string, {
  national: { stvSeats: PartyCounts; voteShare: PartyCounts };
  stvTiers: TierBlock;
  listTiers: TierBlock;
}>>>;
// Party code to the cluster index HouseSeat.party carries.
const CLUSTER_OF: Record<string, number> = Object.fromEntries(
  Object.entries(CLUSTER_TO_PARTY).map(([k, v]) => [v, Number(k)]));

function tierBlockToHouseSeats(tiers: TierBlock): HouseSeat[] {
  return F5_ORDER.map(p => {
    const u = tiers.urban[p] ?? 0, s = tiers.suburban[p] ?? 0, r = tiers.rural[p] ?? 0;
    return { party: CLUSTER_OF[p], partyName: PARTY_NAMES[p], national: u + s + r,
      urban: u, suburban: s, rural: r, pctNational: 0, pctPopulation: 0 };
  }).filter(s => s.national > 0) as unknown as HouseSeat[];
}

export function HouseTab({ seats, transfers, clusters, fptpStates, districtCountyMap, fdVariantAttraction, fdCandidatePositions, clusterSpreads, fdAttractionDrivers, stateMapTriple, districtCountyMapTriple, seatsTurnout, stateMapTurnout, districtResultsTurnout}: Props) {
  const [scenarioSel, setScenario] = useUrlState<'rawMulti' | 'factorDev'>('scenario', 'rawMulti', { allowed: PIPELINE_OPTIONS, map: { factorDev: 'crossover', rawMulti: 'party-line' } });
  // With parties dissolved every payload below is that field's run (party-line only, no bootstrap).
  const dz = useScenarioFiles<HouseFiles>(HOUSE_FILES);
  const dzd = dz.on ? dz.data as HouseFiles : undefined;
  const scenario = dzd ? 'rawMulti' : scenarioSel;
  const MMP_NATIONAL = dzd?.houseMmpNational ?? BASE_MMP_NATIONAL;
  const RESERVE_NATIONAL = dzd?.houseReserveNational ?? BASE_RESERVE_NATIONAL;
  const DEPTH_NATIONAL = dzd?.houseDepthNational ?? BASE_DEPTH_NATIONAL;
  // Without DC statehood (the default) every seat source below drops DC's district.
  const [dc] = useDcStatehood();
  const [wyoming, setWyoming] = useUrlState<WyomingRule>('wyoming', 'double', { allowed: ['double', 'triple'] });
  // Voting system: STV (default) vs a Sainte-Laguë party list on the same districts.
  const [system, setSystem] = useUrlState<'stv' | 'list' | 'mmp'>('system', 'stv', { allowed: ['stv', 'list', 'mmp'] });
  // Ballot depth: how many preferences voters rank (drives STV exhaustion / representation).
  // Default = top 7, a realistic "typical voter" depth; 'full' is the exhaustive-ranking floor.
  const [depth, setDepth] = useUrlState<DepthKey>('depth', 'top7', { allowed: [...DEPTH_KEYS] });
  // One control for both party-to-party matrices, so the pair always reads the same way.
  // One pair of controls per matrix: the two cards answer different questions, so a shared
  // toggle made changing one silently reshape the other.
  const [tfView, setTfView] = useUrlState<FlowView>('tfview', 'heatmap', { allowed: [...FLOW_VIEWS] });
  const [tfSort, setTfSort] = useUrlState<FlowSort>('tfsort', 'spread', { allowed: [...FLOW_SORTS_TRANSFERS] });
  const [qcView, setQcView] = useUrlState<FlowView>('qcview', 'heatmap', { allowed: [...FLOW_VIEWS] });
  const [qcSort, setQcSort] = useUrlState<FlowSort>('qcsort', 'reliance', { allowed: [...FLOW_SORTS_COMPOSITION] });
  // Flow matrices across apportionment x depth x turnout. Fetched only when the deep-dive is
  // open, so a closed section costs nothing.
  const flowsOpen = useUrlState<string>('transfers', '', { allowed: ['', '1'] })[0] === '1';
  const lazy = <T,>(name: string, file = name) => (dzd
    ? () => loadScenario<T>(dz.key, file) : () => fetchJson<T>(`data/${file}.json`));
  const lazyId = (name: string, want: boolean) => (want ? (dzd ? `${dz.key}/${name}` : name) : null);
  const flowData = useLazyData<QuotaFlows>(lazyId('quotaFlows', flowsOpen), lazy('quotaFlows'));
  // Participation: gap-compression stop (0 = observed 2024 turnout … 100 = full parity).
  const [part, setPart] = useUrlState<string>('part', '5', { allowed: ['0', '5', '10', '15', '20', '25', '30'] });
  const gi = Math.max(0, GAP_STOPS.indexOf(Number(part) as typeof GAP_STOPS[number]));
  // The flow matrices follow the same three controls as the rest of the tab.
  const flowCfgKey = flowKey(depth, wyoming, part);
  // Party-list results are lazy-fetched (public static asset) only when the list flip is on.
  const [reserve, setReserve] = useUrlState<'off' | 'on'>('reserve', 'off', { allowed: ['off', 'on'] });
  // A dissolved field's two biggest bundles come split by depth: load the active depth, plus
  // 'full' for the below-quota floor, and assemble them into the full-field bundle's shape.
  const byDepth = <T,>(name: string) => () => Promise.all([depth, 'full'].map(dk => loadScenario<T>(dz.key, `${name}.${dk}`)))
    .then(([a, f]) => ({ [depth]: a, full: f }) as Record<string, T>);
  const plData = useLazyData<Record<string, Record<string, Record<string, PLConfig>>>>(
    dzd ? `${dz.key}/housePartyList/${depth}` : (system === 'mmp' || system === 'list' || scenario === 'rawMulti' || reserve === 'on') ? 'housePartyList' : null,
    dzd ? byDepth('housePartyList') : lazy('housePartyList'));
  const mmpData = useLazyData<Record<string, Record<string, MmpConfig>>>(lazyId('houseMmp', system === 'mmp'), lazy('houseMmp'));
  // Strategic district voting under single-vote MMP (docs/framework.md, "Mechanical effect only").
  // A dissolved field has no strategic payload, so it stays sincere and the controls hide.
  const [mmpShare, setMmpShare] = useUrlState<MmpStrategicShare>('mmpvote', '10', { allowed: MMP_STRATEGIC_SHARES });
  const [mmpShape, setMmpShape] = useUrlState<MmpStrategicShape>('mmpwhere', 'close', { allowed: MMP_STRATEGIC_SHAPES });
  const mmpStrategic = system === 'mmp' && !dzd && mmpShare !== '0';
  const mmpStratData = useLazyData<MmpStrategicData>(mmpStrategic ? 'houseMmpStrategic' : null,
    () => fetchJson<MmpStrategicData>('data/houseMmpStrategic.json'));
  const mmpFor = useMemo(() => (map: 'double' | 'triple') => (mmpStrategic
    ? strategicMmpConfig(mmpData?.[map]?.[part], mmpStratData ?? undefined, map, part, mmpShape, mmpShare)
    : mmpData?.[map]?.[part]), [mmpStrategic, mmpData, mmpStratData, part, mmpShape, mmpShare]);
  const reserveData = useLazyData<Record<string, Record<string, Record<string, ReserveConfig>>>>(
    reserve !== 'on' ? null : dzd ? `${dz.key}/houseReserve/${depth}` : 'houseReserve',
    dzd ? byDepth('houseReserve') : lazy('houseReserve'));
  const noDC = !dc;
  const reserveConfig = noDC ? reserveConfigWithoutDC(reserveData?.[depth]?.[wyoming]?.[part]) : reserveData?.[depth]?.[wyoming]?.[part];
  const reserveConfigDouble = noDC ? reserveConfigWithoutDC(reserveData?.[depth]?.['double']?.[part]) : reserveData?.[depth]?.['double']?.[part];
  const mmpConfigRaw = useMemo(() => mmpFor(wyoming), [mmpFor, wyoming]);
  const mmpConfigDoubleRaw = useMemo(() => mmpFor('double'), [mmpFor]);
  const mmpConfigDouble = noDC ? configWithoutDC(mmpConfigDoubleRaw) : mmpConfigDoubleRaw;
  const plConfigRaw = plData?.[depth]?.[wyoming]?.[part];
  const plConfig = noDC ? configWithoutDC(plConfigRaw) : plConfigRaw;
  // DC's seats in this field: its own state rows where a lazy config is loaded (full field or
  // dissolved), else the full field's from dcHouseSeats.json.
  const plDC = (plConfigRaw as unknown as { byState?: Record<string, { stvSeats: Record<string, number>; listSeats: Record<string, number> }> } | undefined)?.byState?.[DC_FIPS];
  const mmpDC = (mmpConfigRaw as unknown as { byState?: Record<string, { mmpSeats: Record<string, number>; districtSeats: Record<string, number>; districtCount?: number }> } | undefined)?.byState?.[DC_FIPS];
  const dcStv = noDC ? (plDC ? { seats: plDC.stvSeats, tier: 'urban' } : dcHouse('stv', depth, wyoming, part)) : undefined;
  const dcList = noDC ? (plDC ? { seats: plDC.listSeats, tier: 'urban' } : dcHouse('list', depth, wyoming, part)) : undefined;
  const dcMmp = noDC ? (mmpDC ? { seats: mmpDC.mmpSeats, districtSeats: mmpDC.districtSeats, districts: mmpDC.districtCount, tier: 'urban' } : dcHouse('mmp', depth, wyoming, part)) : undefined;
  const reserveNatRaw = RESERVE_NATIONAL?.[depth]?.[wyoming]?.[part];
  const reserveNat = noDC
    ? reserveNationalWithoutDC(reserveNatRaw, dcHouse('reserveList', depth, wyoming, part), dcHouse('reserveStv', depth, wyoming, part))
    : reserveNatRaw;
  const mmpNatRaw = mmpStrategic ? mmpConfigRaw?.national : MMP_NATIONAL[wyoming]?.[part];
  const mmpNat = noDC ? mmpNationalWithoutDC(mmpNatRaw, dcMmp) : mmpNatRaw;
  // configWithoutDC drops DC's *Seats counts but not its district from the density tiers.
  const mmpConfigNoDC = noDC ? configWithoutDC(mmpConfigRaw) : mmpConfigRaw;
  const mmpTiersNoDC = noDC ? mmpNationalWithoutDC(mmpConfigRaw?.national, dcMmp)?.districtTiers : undefined;
  const mmpConfig = mmpConfigNoDC && mmpTiersNoDC
    ? { ...mmpConfigNoDC, national: { ...mmpConfigNoDC.national, districtTiers: mmpTiersNoDC } }
    : mmpConfigNoDC;
  // Double-Wyoming party-list config, for the party-list view's double-vs-triple comparison rows.
  const plConfigDouble = noDC ? configWithoutDC(plData?.[depth]?.['double']?.[part]) : plData?.[depth]?.['double']?.[part];
  const partyListSeatsForChart = useMemo(
    () => (scenario === 'rawMulti' && plConfig ? seatMapToHouseSeats(plConfig.national.listSeats) : undefined),
    [scenario, plConfig],
  );
  const mmpSeatsForChart = useMemo(
    () => seatMapToHouseSeats(mmpNat?.mmpSeats ?? {}),
    [mmpNat],
  );
  const depthEntryRaw = DEPTH_NATIONAL[depth]?.[wyoming]?.[part];
  const depthEntry = noDC ? depthEntryWithoutDC(depthEntryRaw, dcStv, dcList) : depthEntryRaw;
  const listTierSeats = useMemo(
    () => depthEntry?.listTiers ? tierBlockToHouseSeats(depthEntry.listTiers) : undefined,
    [depthEntry],
  );
  const stvTierSeats = useMemo(
    () => depthEntry?.stvTiers ? tierBlockToHouseSeats(depthEntry.stvTiers) : undefined,
    [depthEntry],
  );
  // Compression stops [0,5,10,15,20,25,30] per scenario × Wyoming. Every cell now tracks the
  // slider: RawMulti/Crossover × double/triple.
  const rmDistrictRaw = dzd?.districtStvResults[part] ?? [districtResultsTurnout, houseDistL5, houseDistL10, houseDistL15, houseDistL20, houseDistL25, houseDistL30][gi] as unknown as Record<string, DistrictResult[]>;
  const rmSeatsRaw = dzd?.houseSeats[part] ?? [seatsTurnout, houseSeatsL5, houseSeatsL10, houseSeatsL15, houseSeatsL20, houseSeatsL25, houseSeatsL30][gi] as unknown as HouseSeat[];
  const rmSeats    = noDC ? houseSeatsWithoutDC(rmSeatsRaw, electedCounts(rmDistrictRaw[DC_FIPS])) : rmSeatsRaw;
  const rmStateMapRaw = dzd?.houseStateMap[part] ?? [stateMapTurnout, houseStateMapL5, houseStateMapL10, houseStateMapL15, houseStateMapL20, houseStateMapL25, houseStateMapL30][gi] as unknown as Record<string, HouseStateEntry>;
  const rmStateMap = noDC ? mapWithoutDC(rmStateMapRaw)! : rmStateMapRaw;
  const rmDistrict = noDC ? mapWithoutDC(rmDistrictRaw)! : rmDistrictRaw;
  const fdSeatsGi        = [fdSeats0, fdSeats5, fdSeats10, fdSeats15, fdSeats20, fdSeats25, fdSeats30][gi] as unknown as FDHouseSeat[];
  const fdSeatsTripleGi  = [fdSeatsTri0, fdSeatsTri5, fdSeatsTri10, fdSeatsTri15, fdSeatsTri20, fdSeatsTri25, fdSeatsTri30][gi] as unknown as FDHouseSeat[];
  const seatsTripleRaw   = dzd?.houseSeatsTriple[part] ?? [seatsTri0, seatsTri5, seatsTri10, seatsTri15, seatsTri20, seatsTri25, seatsTri30][gi] as unknown as HouseSeat[];
  const fdDistrictRaw      = [fdDist0, fdDist5, fdDist10, fdDist15, fdDist20, fdDist25, fdDist30][gi] as unknown as Record<string, DistrictResult[]>;
  const fdDistrictTripleRaw = [fdDistTri0, fdDistTri5, fdDistTri10, fdDistTri15, fdDistTri20, fdDistTri25, fdDistTri30][gi] as unknown as Record<string, DistrictResult[]>;
  const fdDistrictGi       = noDC ? mapWithoutDC(fdDistrictRaw)! : fdDistrictRaw;
  const fdDistrictTripleGi = noDC ? mapWithoutDC(fdDistrictTripleRaw)! : fdDistrictTripleRaw;
  const districtTripleRaw  = dzd?.districtStvResultsTriple[part] ?? [distTri0, distTri5, distTri10, distTri15, distTri20, distTri25, distTri30][gi] as unknown as Record<string, DistrictResult[]>;
  const districtTripleGi   = noDC ? mapWithoutDC(districtTripleRaw)! : districtTripleRaw;
  const seatsTripleGi      = noDC ? houseSeatsWithoutDC(seatsTripleRaw, electedCounts(districtTripleRaw[DC_FIPS])) : seatsTripleRaw;
  const stateMapTripleGi   = noDC ? mapWithoutDC(stateMapTriple)! : stateMapTriple;
  // Sampling uncertainty at the active stop, map and depth. The default chamber (double, rank-7)
  // comes from the bundled uncertainty payloads and resolves at first paint; every other map and
  // depth has its own bootstrap in houseSeatRanges.json, fetched when the reader leaves the
  // default. The ranges always describe the chamber the point estimate beside them comes from:
  // depth alone moves a party by up to 6 seats, so borrowing rank-7 bounds would not.
  const [houseRanges, setHouseRanges] = useState<HouseRangeData | null>(null);
  useEffect(() => {
    if (!houseRanges && (wyoming !== 'double' || depth !== 'top7' || reserve === 'on')) {
      loadHouseRanges().then(setHouseRanges);
    }
  }, [houseRanges, wyoming, depth, reserve]);
  // No ranges for a dissolved field: its bootstrap would need its own re-clustered draws.
  const houseU = scenario === 'rawMulti' && !dzd ? houseSeatsFor(houseRanges, gi, wyoming, depth) : undefined;
  // The party-list view has no Scenario control — the list is always allocated from the party-line
  // vote — so it must not inherit a stale `factorDev` from the STV view. Depth still binds: the
  // list is depth-invariant, but its STV comparison row's point estimate is not.
  const houseUList = dzd ? undefined : houseSeatsFor(houseRanges, gi, wyoming, depth);
  const reserveU = dzd ? undefined : houseSeatsFor(houseRanges, gi, houseMap(wyoming, true), depth);

  const clusterByParty = useMemo(() => Object.fromEntries(clusters.map(c => [c.party, c])), [clusters]);
  const orderedClusters = useMemo(() => partyOrder().map(p => clusterByParty[p]).filter(Boolean) as ClusterProfile[], [clusterByParty]);
  const [mapView, setMapView] = useUrlState<'map' | 'grid'>('view', 'map', { allowed: ['map', 'grid'] });
  const [mapState, setMapState] = useUrlState<string>('mapstate', 'national');
  const [highlight, setHighlight] = usePartyHighlight();
  const [parliamentFactor, setParliamentFactor] = useUrlState<string>('factor', 'F5', { allowed: [...DISPLAY_FACTORS] });
  const [seatShareState, setSeatShareState] = useUrlState<string>('state', 'national');

  // Below-quota seat share (STV) at the current ballot depth vs the full-ranking floor, for the
  // geography selected in the seat-share chart. Reads the same lazy party-list bundle.
  const belowQuota = useMemo(() => {
    if (scenario !== 'rawMulti' || !plData) return null;
    const pick = (dk: DepthKey): number | null => {
      const cfg = plData?.[dk]?.[wyoming]?.[part];
      if (!cfg) return null;
      if (seatShareState !== 'national') {
        const s = Object.values(cfg.byState).find(v => v.abbr === seatShareState);
        return s?.belowQuota?.stv ?? null;
      }
      return cfg.national.belowQuota?.stv ?? null;
    };
    const current = pick(depth); const floor = pick('full');
    return (current == null || floor == null) ? null : { current, floor };
  }, [scenario, plData, depth, wyoming, part, seatShareState]);

  const fdSeatsAggregated: HouseSeat[] = useMemo(() => {
    const byCluster: Record<number, { urban: number; suburban: number; rural: number; national: number }> = {};
    for (const s of fdSeatsGi) {
      const cluster = s.party in PARTY_TO_CLUSTER ? Number(PARTY_TO_CLUSTER[s.party]) : -1;
      if (cluster < 0) continue;
      if (!byCluster[cluster]) byCluster[cluster] = { urban: 0, suburban: 0, rural: 0, national: 0 };
      byCluster[cluster].urban += s.urban;
      byCluster[cluster].suburban += s.suburban;
      byCluster[cluster].rural += s.rural;
      byCluster[cluster].national += s.national;
    }
    const fdTotal = Object.values(byCluster).reduce((s, r) => s + r.national, 0) || 1;
    const rows = Object.entries(byCluster).map(([k, v]) => ({
      party: Number(k),
      partyName: PARTY_NAMES[CLUSTER_TO_PARTY[k]] ?? '',
      urban: v.urban, suburban: v.suburban, rural: v.rural,
      national: v.national,
      pctNational: v.national / fdTotal * 100,
      pctPopulation: seats.find(s => s.party === Number(k))?.pctPopulation ?? 0,
    }));
    return noDC ? houseSeatsWithoutDC(rows, electedCounts(fdDistrictRaw[DC_FIPS])) : rows;
  }, [fdSeatsGi, seats, noDC, fdDistrictRaw]);

  // FD aggregation for triple Wyoming
  const fdSeatsTripleAggregated: HouseSeat[] = useMemo(() => {
    const byCluster: Record<number, { urban: number; suburban: number; rural: number; national: number }> = {};
    for (const s of fdSeatsTripleGi) {
      const cluster = s.party in PARTY_TO_CLUSTER ? Number(PARTY_TO_CLUSTER[s.party]) : -1;
      if (cluster < 0) continue;
      if (!byCluster[cluster]) byCluster[cluster] = { urban: 0, suburban: 0, rural: 0, national: 0 };
      byCluster[cluster].urban += s.urban;
      byCluster[cluster].suburban += s.suburban;
      byCluster[cluster].rural += s.rural;
      byCluster[cluster].national += s.national;
    }
    const fdTotal = Object.values(byCluster).reduce((s, r) => s + r.national, 0) || 1;
    const rows = Object.entries(byCluster).map(([k, v]) => ({
      party: Number(k),
      partyName: PARTY_NAMES[CLUSTER_TO_PARTY[k]] ?? '',
      urban: v.urban, suburban: v.suburban, rural: v.rural,
      national: v.national,
      pctNational: v.national / fdTotal * 100,
      pctPopulation: seats.find(s => s.party === Number(k))?.pctPopulation ?? 0,
    }));
    return noDC ? houseSeatsWithoutDC(rows, electedCounts(fdDistrictTripleRaw[DC_FIPS])) : rows;
  }, [fdSeatsTripleGi, seats, noDC, fdDistrictTripleRaw]);

  // Helper: convert cluster to percentile-based constellation node
  const clusterToNode = (c: ClusterProfile) => {
    const party = c.party;
    const cp = clusterByParty[party] ?? clusterByParty[party.split('_')[0]];
    return {
      id: party, label: party,
      seats: chamberSeatsByCode[party] ?? 0,
      F1: (cp?.z_F1 ?? 0),
      F2: (cp?.z_F2 ?? 0),
      F3: (cp?.z_F3 ?? 0),
      F4: (cp?.z_F4 ?? 0),
      F5: (cp?.z_F5 ?? 0),
    };
  };

  // Truncated ballots: the rawMulti STV results come from the depth-limited runs (party-list is
  // depth-invariant). Adapt housePartyList's per-depth STV fields into the STV view's shapes.
  // National seat counts by party for the active depth, from the 71 KB bundled projection of
  // housePartyList.json rather than the 4.1 MB file itself. These drive the headline charts, so
  // sourcing them here is what lets those render at first paint instead of after a fetch.
  const stvDepthSeats = useMemo(() => {
    if (depth === 'full' || scenario !== 'rawMulti') return null;
    const cfg = depthEntry;
    if (!cfg) return null;
    const total = Object.values(cfg.national.stvSeats).reduce((a, b) => a + b, 0) || 1;
    return F5_ORDER.map(code => {
      const k = CLUSTER_OF[code];
      const n = cfg.national.stvSeats[code] ?? 0;
      return {
        party: k, partyName: PARTY_NAMES[code],
        urban: cfg.stvTiers.urban[code] ?? 0,
        suburban: cfg.stvTiers.suburban[code] ?? 0,
        rural: cfg.stvTiers.rural[code] ?? 0,
        national: n, pctNational: n / total * 100,
        // True population share, matching the field's name and the "Population" label it renders
        // under. This held vote share until 2026-07-30 — a different quantity (Solidarity showed
        // 9.84 against a real 14.25). Vote share is now its own row in the range view, read from
        // the same populationShareRange payload as this. Do not restore.
        pctPopulation: LP_SHARES[code]?.point ?? 0,
      };
    }).filter(r => r.national > 0) as unknown as HouseSeat[];
  }, [depth, scenario, depthEntry]);

  // Per-state and per-district detail for the same run. This is the part that genuinely needs the
  // big payload, and it feeds the map and state table further down the page, where arriving a
  // moment late is not visible the way a swapped headline chart is.
  const stvDepthDetail = useMemo(() => {
    // A dissolved field has no full-ranking triple state map of its own, so it reads this one at every depth.
    if ((depth === 'full' && !dzd) || scenario !== 'rawMulti') return null;
    const cfg = plConfig as unknown as {
      national: { voteShare: Record<string, number> };
      byState: Record<string, { abbr: string; totalSeats: number; stvSeats: Record<string, number>; voteShare: Record<string, number> }>;
      districts: Record<string, { districtId: string; densityTier: string; seatCount: number; stvElected: string[]; nRespondents: number }[]>;
    } | undefined;
    if (!cfg) return null;
    const districts: Record<string, DistrictResult[]> = {};
    for (const [fips, ds] of Object.entries(cfg.districts)) {
      districts[fips] = ds.map(d => ({ districtId: d.districtId, densityTier: d.densityTier as DistrictResult['densityTier'], seatCount: d.seatCount, elected: d.stvElected, nRespondents: d.nRespondents }));
    }
    const stateMap: Record<string, HouseStateEntry> = {};
    for (const [fips, s] of Object.entries(cfg.byState)) {
      const plur = Object.entries(s.stvSeats).sort((a, b) => b[1] - a[1])[0]?.[0] ?? '';
      // No popShares: this held s.voteShare until 2026-07-30, which the state-level card rendered
      // under a "Population" label (California Conservative 12.8 against a real 12.2). The depth
      // bundle carries no per-state population field, so leaving it out lets the card fall back to
      // the state map's own popShares, which are population and stop-invariant. Do not restore.
      stateMap[fips] = { stateAbbr: s.abbr, pluralityParty: plur, totalSeats: s.totalSeats, seats: s.stvSeats } as unknown as HouseStateEntry;
    }
    return { stateMap, districts };
  }, [depth, scenario, plConfig, dzd]);

  const activeSeats = useMemo(() => {
    if (stvDepthSeats) return stvDepthSeats;
    if (wyoming === 'triple') return scenario === 'rawMulti' ? seatsTripleGi : fdSeatsTripleAggregated;
    return scenario === 'rawMulti' ? rmSeats : fdSeatsAggregated;
  }, [stvDepthSeats, wyoming, scenario, rmSeats, seatsTripleGi, fdSeatsAggregated, fdSeatsTripleAggregated]);
  const activeTotalSeats = activeSeats.reduce((s, r) => s + r.national, 0);

  // VotesVsSeats data for STV view — built from activeSeats + uncertainty bootstrap
  const stvVssData = useMemo(() => {
    const stvTotal = activeTotalSeats || 1;
    const voteIvs = houseU ? voteSharesAt(gi) : undefined;
    const listIvs = houseU ? partyListSharesAt(gi, wyoming) : undefined;

    const stvIvs: Record<string, Span> = {};
    const voteSpans: Record<string, Span> = {};
    const listSpans: Record<string, Span> = {};
    if (houseU) {
      for (const code of F5_ORDER) {
        const u = houseU[code];
        if (u) stvIvs[code] = { expected: u.expected / stvTotal * 100, lo: u.lo / stvTotal * 100, hi: u.hi / stvTotal * 100 };
        const vv = voteIvs?.[code]; if (vv) voteSpans[code] = vv;
        const lv = listIvs?.[code]; if (lv) listSpans[code] = lv;
      }
    }
    return {
      stvIvs: Object.keys(stvIvs).length ? stvIvs : undefined,
      voteSpans: Object.keys(voteSpans).length ? voteSpans : undefined,
      listSpans: Object.keys(listSpans).length ? listSpans : undefined,
    };
  }, [activeTotalSeats, houseU, gi, wyoming]);

  const activeDistrictResults = stvDepthDetail ? stvDepthDetail.districts : (wyoming === 'triple'
    ? (scenario === 'factorDev' ? fdDistrictTripleGi : districtTripleGi)
    : (scenario === 'factorDev' ? fdDistrictGi : rmDistrict));
  const activeDistrictCountyMap = wyoming === 'triple' ? districtCountyMapTriple : districtCountyMap;
  const mapTotals = useMemo(() => seatTotals(activeDistrictResults), [activeDistrictResults]);
  // Party-list seats per state, so the FPTP spotlight can show list beside STV.
  const listStateMap = useMemo(() => {
    if (!plConfig) return undefined;
    const out: Record<string, HouseStateEntry> = {};
    for (const [fips, st] of Object.entries(plConfig.byState)) {
      const plur = Object.entries(st.listSeats).sort((a, b) => b[1] - a[1])[0]?.[0] ?? '';
      out[fips] = { stateAbbr: st.abbr, pluralityParty: plur, totalSeats: st.totalSeats,
        seats: st.listSeats } as unknown as HouseStateEntry;
    }
    return out;
  }, [plConfig]);
  const activeStateMap = stvDepthDetail ? stvDepthDetail.stateMap : (wyoming === 'triple' ? stateMapTripleGi : rmStateMap);
  const activeFdHouseSeats = wyoming === 'triple' ? fdSeatsTripleGi : fdSeatsGi;
  const activeFdSeatsByCode = useMemo(() => {
    const map: Record<string, number> = {};
    for (const s of activeFdHouseSeats) map[s.code] = s.national;
    return map;
  }, [activeFdHouseSeats]);

  const reserveParliamentSeats = useMemo(
    () => (reserve === 'on' && reserveNat && system !== 'mmp')
      ? seatMapToHouseSeats(reserveNat[system].seats)
      : null,
    [reserve, reserveNat, system]);
  const parliamentSeats = reserveParliamentSeats
    ?? (system === 'mmp' ? mmpSeatsForChart
      : system === 'list' ? partyListSeatsForChart
      : activeSeats) ?? [];
  const parliamentSegments: ParliamentSegment[] = parliamentSeats
    .filter(s => s.national > 0)
    .map(s => {
      const code = CLUSTER_TO_PARTY[String(s.party)] ?? '';
      const fVal = (clusterByParty[code] as unknown as Record<string, number>)?.[parliamentFactor] ?? 0;
      return { code, seats: s.national, fVal };
    })
    .filter(s => s.code)
    .sort((a, b) => a.fVal - b.fVal);

  // The chamber on screen (system, map, depth, turnout, reserve, dissolve) sizes the
  // constellation's nodes. Under a dissolve, the full field's seats under the same settings feed
  // the comparison bars (bundled national blocks, so nothing extra to load).
  const chamberSeatsByCode = Object.fromEntries(
    parliamentSeats.map(r => [CLUSTER_TO_PARTY[String(r.party)], r.national])) as Record<string, number>;
  const compare = useMemo((): DissolveCompare | null => {
    if (!dzd) return null;
    const full = (sys: 'stv' | 'list') => (noDC ? dcHouse(sys, depth, wyoming, part) : undefined);
    const baseDepth = BASE_DEPTH_NATIONAL[depth]?.[wyoming]?.[part];
    const nat = (noDC ? depthEntryWithoutDC(baseDepth, full('stv'), full('list')) : baseDepth)?.national as { stvSeats: PartyCounts; listSeats?: PartyCounts } | undefined;
    const baseRes = BASE_RESERVE_NATIONAL[depth]?.[wyoming]?.[part];
    const res = noDC ? reserveNationalWithoutDC(baseRes, dcHouse('reserveList', depth, wyoming, part), dcHouse('reserveStv', depth, wyoming, part)) : baseRes;
    const baseMmp = BASE_MMP_NATIONAL[wyoming]?.[part];
    const mmpFull = noDC ? mmpNationalWithoutDC(baseMmp, dcHouse('mmp', depth, wyoming, part)) : baseMmp;
    const on = reserve === 'on';
    return { dissolved: dz.dissolved, full: {
      'STV': seatMapToHouseSeats((on ? res?.stv.seats : nat?.stvSeats) ?? {}),
      'Party List': seatMapToHouseSeats((on ? res?.list.seats : nat?.listSeats) ?? {}),
      'MMP': seatMapToHouseSeats(mmpFull?.mmpSeats ?? {}),
    } };
  }, [dzd, dz.dissolved, depth, wyoming, part, reserve, noDC]);

  // Built once and handed to whichever view is on screen, so the reader meets the same
  // card in the same slot under STV and party list.
  const chamberNode = (
  <Card className="p-4">
    <div className="flex flex-wrap items-center gap-2 mb-3">
      <h4 className={CARD_HEADING}>Chamber Composition</h4>
      <span className="text-xs text-muted-foreground">— order by:</span>
      {DISPLAY_FACTORS.map(f => (
        <Button key={f} onClick={() => setParliamentFactor(f)} title={FACTOR_LABELS[f]}
          variant={parliamentFactor === f ? 'default' : 'secondary'}
          size="sm">
          {FACTOR_LABELS[f]}
        </Button>
      ))}
    </div>
    <ParliamentChart segments={parliamentSegments} factor={parliamentFactor} />
  </Card>
  );
  const fptpDisproNode = fptpStates.length > 0 ? (
    <section>
      <h5 className={`${MINOR_HEADING} mb-1`}>
        By state
      </h5>
      <p className={`${CARD_HINT} mb-3`}>
        How far each state&apos;s FPTP result diverges from proportional, and what the same
        state returns under each of the two proportional rules.
      </p>
      <FPTPDisproportionality states={fptpStates} stateMap={activeStateMap} listStateMap={listStateMap} />
    </section>
  ) : null;
  const constellationNode = (
  <Card className="p-4">
    <h4 className={`${CARD_HEADING} mb-3`}>
      Ideological Constellation
    </h4>
    <IdeologicalConstellation
      nodes={(() => {
        if (scenario === 'factorDev') {
          const fdNodes = fdCandidatePositions
            .filter(c => (activeFdSeatsByCode[c.code] ?? 0) > 0)
            .map(c => ({
              id: c.code,
              label: c.axis === 'base' ? c.party : c.code,
              seats: activeFdSeatsByCode[c.code] ?? 1,
              F1: c.F1, F2: c.F2, F3: c.F3, F4: c.F4, F5: c.F5,
            }));
          return fdNodes.length > 0 ? fdNodes : [];
        }
        return clusters
          .filter(c => (chamberSeatsByCode[c.party] ?? 0) > 0)
          .map(c => clusterToNode(c));
      })()}
      transfers={scenario === 'rawMulti' ? (dzd?.transferMatrix ?? transfers) : undefined}
      clusterSpreads={clusterSpreads}
    />
  </Card>
  );

  return (
    <DissolveCompareContext.Provider value={compare}>
    <div className="space-y-8">
      <div>
        <h2 className={`${PAGE_TITLE} mb-1`}>House of Representatives</h2>
      </div>

      <HouseRuleTable wyoming={wyoming} system={system} dcOn={dc}
        atDefaults={part === '5' && depth === 'top7' && scenario === 'rawMulti' && !dzd} />

      {/* Scenario toggle — sticky */}
      <StickyControlBar label="House settings">
        <ToggleGroup label="Wyoming" value={wyoming} onChange={setWyoming}
          options={['double', 'triple'] as const} labels={houseSizeLabels(dc)} />
        {(system === 'stv' || system === 'list') && (
          <ToggleGroup label="Reserve" value={reserve} onChange={setReserve}
            options={['off', 'on'] as const} labels={{ off: 'Off', on: '~20%' }} />
        )}
        <ToggleGroup label="System" value={system} onChange={setSystem}
          options={['stv', 'list', 'mmp'] as const} labels={HOUSE_SYSTEM_LABELS} />
        {SHOW_CROSSOVER && system === 'stv' && !dzd && (
          <ToggleGroup label="Scenario" value={scenario} onChange={setScenario}
            options={PIPELINE_OPTIONS} labels={PIPELINE_LABELS} />
        )}
        {system !== 'mmp' && (system === 'list' || scenario === 'rawMulti') && (
          <ToggleGroup label="Ballots ranked" value={depth} onChange={setDepth}
            options={[...DEPTH_KEYS]} labels={DEPTH_LABELS} />
        )}
        {system === 'mmp' && !dzd && (<>
          <ToggleGroup label="Strategic district voting" value={mmpShare} onChange={setMmpShare}
            options={MMP_STRATEGIC_SHARES} labels={MMP_STRATEGIC_SHARE_LABELS} />
          <ToggleGroup label="Where" value={mmpShape} onChange={setMmpShape}
            options={MMP_STRATEGIC_SHAPES} labels={MMP_STRATEGIC_SHAPE_LABELS} />
        </>)}
        <ParticipationSlider value={Number(part)} onChange={v => setPart(String(v))} />
        <DissolveMenu status={dz.status} />
        <DcToggle />
      </StickyControlBar>

      <MethodSteps methods={[system]} office="house" reserve={reserve === 'on' && system !== 'mmp'} />

      {reserve === 'on' && (system === 'list' || system === 'stv') && (reserveConfig
        ? <ReserveView config={reserveConfig} national={reserveNat!} system={system}
            wyoming={wyoming} onWyomingChange={setWyoming}
            doubleConfig={reserveConfigDouble} base={plConfig}
            mmpGallagher={mmpNat?.gallagher?.mmp}
            mmpCoverage={mmpNat?.softCoverage}
            mmpUnrep={mmpNat?.unrepresented}
            mmpExcess={mmpNat?.excess}
            mmpNational={mmpNat?.mmpSeats ? {
              seats: mmpNat!.mmpSeats,
              totalSeats: mmpNat!.totalSeats,
            } : undefined}
            baseSeats={system === 'stv' ? (stvTierSeats ?? activeSeats) : listTierSeats}
            clusters={orderedClusters} profilesExtra={constellationNode}
            chamber={chamberNode} gi={gi} reserveU={reserveU} baseU={houseUList} />
        : <div className="py-24 text-center text-sm text-muted-foreground">Loading reserve results…</div>)}

      {system === 'mmp' && (
        <div className="space-y-3">
          {!dzd && (
            <p className={CARD_HINT}>
              Strategic district voting: voters whose party finishes third or lower in their district
              vote for one of the top two, and with one vote that also leaves their party&apos;s
              statewide total.
            </p>
          )}
          {mmpConfig
            ? <MmpView config={mmpConfig} national={mmpNat!} wyoming={wyoming}
                onWyomingChange={setWyoming}
                doubleConfig={mmpConfigDouble} pl={plConfig}
                reserveNat={reserveNat}
                clusters={orderedClusters}
                profilesExtra={constellationNode} chamber={chamberNode} />
            : <div className="py-24 text-center text-sm text-muted-foreground">Loading MMP results…</div>}
        </div>
      )}

      {system === 'list' && reserve !== 'on' && (plConfig
        ? <PartyListView config={plConfig} wyoming={wyoming} onWyomingChange={setWyoming}
            doubleConfig={plConfigDouble}
            districtCountyMap={wyoming === 'triple' ? districtCountyMapTriple : districtCountyMap}
            houseU={houseUList} gi={gi} clusters={orderedClusters}
            profilesExtra={constellationNode} chamber={chamberNode}
            fptpDispro={fptpDisproNode}
            mmpNational={mmpNat?.mmpSeats ? {
              seats: mmpNat!.mmpSeats,
              totalSeats: mmpNat!.totalSeats,
            } : undefined} />
        : <div className="py-24 text-center text-sm text-muted-foreground">Loading party-list results…</div>)}

      {system === 'stv' && reserve !== 'on' && (<>
      {/* ═══════════════════════════════════════════════════════════════════════
          SECTION 1: REPRESENTATION
          ═══════════════════════════════════════════════════════════════════════ */}

      {/* Hero: FPTP vs STV */}
      <Card className="p-5">
        <FPTPvsSTV
          seats={activeSeats}
          voteShare={scenario === 'rawMulti' ? depthEntry?.national.voteShare : undefined}
          systemLabel="STV"
          doubleSeats={rmSeats}
          wyoming={wyoming}
        />
      </Card>

      <CollapsibleSection id="profiles" title="See party profiles" hint="Nine parties, their positions and who they draw from">
        {/* Nine-Party Profiles — above the map */}
        <PartyProfileGrid clusters={orderedClusters} />
        {constellationNode}
      </CollapsibleSection>

      {chamberNode}

      {/* State Composition — both views */}
      <Card className="p-4">
        <div className="flex items-center justify-between mb-3">
          <h4 className={CARD_HEADING}>State Composition</h4>
          <div className="flex gap-1">
            {([['map', 'Map'], ['grid', 'Grid']] as const).map(([v, label]) => (
              <Button key={v} onClick={() => setMapView(v)}
                variant={mapView === v ? 'default' : 'secondary'}
                size="sm">
                {label}
              </Button>
            ))}
          </div>
        </div>
        <div className="mb-3">
          <PartyHighlightFilter totals={mapTotals} value={highlight} onChange={setHighlight} />
        </div>
        {mapView === 'map' && <HouseMap districtResults={activeDistrictResults}
          wyoming={wyoming} selectedFips={mapState} onSelectFips={setMapState} highlight={highlight} />}
        {mapView === 'grid' && <HouseGridChart stateMap={activeStateMap} districtResults={activeDistrictResults} highlight={highlight} />}
        {mapState !== 'national' && activeDistrictResults[mapState] && (
          <div className="mt-3">
            <StateDrilldown fips={mapState} groups={toGroups(activeDistrictResults[mapState])}
              districtCountyMap={activeDistrictCountyMap} />
          </div>
        )}
      </Card>

      {/* Seats by District Type */}
      <Card className="p-4">
        <h4 className={`${CARD_HEADING} mb-1`}>
          Seats by District Type
        </h4>
        <p className={`${CARD_HINT} mb-3`}>
          Progressive parties dominate urban seats, conservatives dominate rural, suburbs are contested.
        </p>
        <UrbSubRurChart seats={activeSeats} />
      </Card>


      {/* Two views of the same party-to-party matrix: outflow on elimination or surplus, then
          inflow at election. Collapsed by default — the page spine is the seat comparison, and
          CollapsibleSection unmounts these until asked for. */}
      {scenario === 'rawMulti' && (
        <CollapsibleSection id="transfers" title="See vote transfer deep-dive"
          hint="Where each party's votes go, and whose votes filled its seats">
          <Card className="p-4">
            <div className="flex flex-wrap items-start justify-between gap-2 mb-1">
              <h4 className={CARD_HEADING}>
                Vote Transfer Destinations{seatShareState !== 'national' ? ` — ${seatShareState}` : ''}
              </h4>
              <div className="flex flex-wrap items-center gap-3">
                <ToggleGroup label="Sort" value={tfSort} onChange={setTfSort}
                  options={FLOW_SORTS_TRANSFERS} labels={FLOW_SORT_LABELS} />
                <ToggleGroup value={tfView} onChange={setTfView}
                  options={FLOW_VIEWS} labels={FLOW_VIEW_LABELS} />
              </div>
            </div>
            <p className={`${CARD_HINT} mb-4`}>
              Where each party&apos;s votes go when they leave it, as surplus above quota or on
              elimination. Cross-party votes only. <em>Spread</em> is low when a party&apos;s votes
              pile into one destination and high when they divide evenly across many.
              {seatShareState !== 'national' && ` Parties that won seats in ${seatShareState}; patterns are national averages.`}
            </p>
            <TransferFlowChart
            config={configAt(flowData, flowCfgKey)}
              view={tfView}
              sort={tfSort}
              filterParties={seatShareState === 'national' ? undefined : (() => {
                const fips = Object.entries(activeStateMap).find(([, v]) => v.stateAbbr === seatShareState)?.[0];
                const entry = fips ? activeStateMap[fips] : undefined;
                return entry ? Object.keys(entry.seats) : undefined;
              })()}
            />
          </Card>

          <Card className="p-4">
            <div className="flex flex-wrap items-start justify-between gap-2 mb-1">
              <h4 className={CARD_HEADING}>Whose Votes Filled Each Party&apos;s Seats</h4>
              <div className="flex flex-wrap items-center gap-3">
                <ToggleGroup label="Sort" value={qcSort} onChange={setQcSort}
                  options={FLOW_SORTS_COMPOSITION} labels={FLOW_SORT_LABELS} />
                <ToggleGroup value={qcView} onChange={setQcView}
                  options={FLOW_VIEWS} labels={FLOW_VIEW_LABELS} />
              </div>
            </div>
            <p className={`${CARD_HINT} mb-4`}>
              Which parties' voters help fill each party's seats via first choice "own" voters,
              eliminations, and transfers. <em>Self-reliance</em> is the "Own" column: the share cast
              by a party's own voters. High self-reliance = a party gets most seats from their own first-choice voters.
            </p>
            <QuotaCompositionChart
            config={configAt(flowData, flowCfgKey)}
              view={qcView}
              sort={qcSort}
              filterParties={seatShareState === 'national' ? undefined : (() => {
                const fips = Object.entries(activeStateMap).find(([, v]) => v.stateAbbr === seatShareState)?.[0];
                const entry = fips ? activeStateMap[fips] : undefined;
                return entry ? Object.keys(entry.seats) : undefined;
              })()}
            />
          </Card>
        </CollapsibleSection>
      )}

      {/* FD: Variant bar right after seat share */}
      {scenario === 'factorDev' && (
        <Card className="p-4">
          <h4 className={`${CARD_HEADING} mb-1`}>
            Seats by Variant
          </h4>
          <p className={`${CARD_HINT} mb-3`}>
            {activeTotalSeats} seats stacked by axis variant. Full color = base; lighter = hi axis; darker = lo axis.
          </p>
          <PartyVariantBar seats={activeFdHouseSeats} totalLabel={`${activeTotalSeats} house seats`} />
        </Card>
      )}

      {/* ═══════════════════════════════════════════════════════════════════════
          SECTION 2: PARTIES & GEOGRAPHY
          ═══════════════════════════════════════════════════════════════════════ */}

      {/* Population vs Seat Share */}
      {/* Three measures of the same thing — what a party earns against what it wins,
          what that costs voters, and how it varies by state — so they read as one
          section rather than three cards a reader has to connect. */}
      <CollapsibleSection id="dispro" title="See disproportionality & method comparison"
        hint="Coverage, Gallagher index, and votes against seats across electoral methods">
        <section className="space-y-6">
          {/* Metric cards — moved here from main page flow */}
          {scenario === 'rawMulti' && plConfig && (
            <div className="grid gap-4 xl:grid-cols-3">
              <Card className="p-4">
                <h5 className={`${MINOR_HEADING} mb-1`}>Representational coverage</h5>
                <p className={`${CARD_HINT} mb-3`}>Posterior identity on a seated party.</p>
                <div className="grid grid-cols-3 gap-2">
                  <Stat label="Today's House" value={100 - currentHouseBaseline.lostShare} tone="worst" note="2024 · binary" />
                  <Stat label="Party list" value={plConfig.national.softCoverage.listState}
                    tone={plConfig.national.softCoverage.listState >= plConfig.national.softCoverage.stvState ? 'best' : 'mid'} />
                  <Stat label="STV" value={plConfig.national.softCoverage.stvState}
                    tone={plConfig.national.softCoverage.stvState >= plConfig.national.softCoverage.listState ? 'best' : 'mid'} />
                </div>
              </Card>
              <Card className="p-4">
                <h5 className={`${MINOR_HEADING} mb-1`}>Voters left unrepresented</h5>
                <p className={`${CARD_HINT} mb-3`}>Nobody they voted for won a seat.</p>
                <div className="grid grid-cols-3 gap-2">
                  <Stat label="Today's House" value={currentHouseBaseline.lostShare} tone="worst" note="2024" />
                  <Stat label="Party list" value={plConfig.national.unrepresented.list} tone="mid" />
                  <Stat label="STV" value={plConfig.national.unrepresented.stv} tone="best" sub={plConfig.national.firstPartyShutOut && `${plConfig.national.firstPartyShutOut.stv.toFixed(1)}% saw their first-choice party win no seat`} />
                </div>
              </Card>
              <Card className="p-4">
                <h5 className={`${MINOR_HEADING} mb-1`}>Over-quota surplus</h5>
                <p className={`${CARD_HINT} mb-3`}>Votes above what a winner needed.</p>
                <div className="grid grid-cols-3 gap-2">
                  <Stat label="Today's House" value={currentHouseBaseline.surplusShare} tone="worst" note="2024" />
                  <Stat label="Party list" value={plConfig.national.excess.list} tone="mid" note="stranded" />
                  <Stat label="STV" value={plConfig.national.excess.stv} tone="best" note="transferred" />
                </div>
              </Card>
            </div>
          )}

          {scenario === 'rawMulti' && <RepresentedByChoice />}

          {/* Gallagher index */}
          {scenario === 'rawMulti' && plConfig && (
            <div>
              <h5 className={`${MINOR_HEADING} mb-1`}>Gallagher index</h5>
              <p className={`${CARD_HINT} mb-3`}>Lower is closer to proportional.</p>
              <div className="grid grid-cols-3 gap-2 max-w-md">
                <Stat label="FPTP (drawn)" value={plConfig.national.gallagher.fptp} tone="worst" isIndex />
                <Stat label="Party list" value={plConfig.national.gallagher.list}
                  tone={plConfig.national.gallagher.list <= plConfig.national.gallagher.stv ? 'best' : 'mid'} isIndex />
                <Stat label="STV" value={plConfig.national.gallagher.stv}
                  tone={plConfig.national.gallagher.stv <= plConfig.national.gallagher.list ? 'best' : 'mid'} isIndex />
              </div>
            </div>
          )}

          {/* Unified votes-against-seats */}
          <div>
            <h5 className={`${MINOR_HEADING} mb-1`}>Votes against seats</h5>
            <p className={`${CARD_HINT} mb-3`}>
              {seatShareState !== 'national' ? `${seatShareState}. ` : ''}The share of the vote each party wins compared
              with the share of seats it ends up with.
            </p>
            <StvVotesVsSeatsChart
              activeSeats={activeSeats}
              fdSeats={wyoming === 'triple' ? fdSeatsTripleAggregated : fdSeatsAggregated}
              scenario={scenario}
              wyoming={wyoming}
              onWyomingChange={setWyoming}
              stateMap={activeStateMap}
              selectedState={seatShareState}
              onStateChange={setSeatShareState}
              houseU={houseU}
              stvVssData={stvVssData}
              plConfig={plConfig}
              mmpNationalEntry={mmpNat}
              nationalVoteShare={scenario === 'rawMulti' ? depthEntry?.national.voteShare : undefined}
            />
          </div>

          {/* Seats won below quota */}
          {scenario === 'rawMulti' && belowQuota && (
            <Card className="p-4">
              <h4 className={`${CARD_HEADING} mb-1`}>
                Seats won below quota{seatShareState !== 'national' ? ` — ${seatShareState}` : ''}
              </h4>
              <div className="grid grid-cols-2 gap-2 max-w-md">
                <div className="rounded-lg border border-amber-200 bg-amber-50 p-3">
                  <div className="text-2xs text-muted-foreground">Ballots ranked {DEPTH_LABELS[depth].toLowerCase()}</div>
                  <div className={`${METRIC_VALUE} text-amber-700`}>{belowQuota.current.toFixed(1)}%</div>
                </div>
                <div className="rounded-lg border border-emerald-200 bg-emerald-50 p-3">
                  <div className="text-2xs text-muted-foreground">Rank all · floor</div>
                  <div className={`${METRIC_VALUE} text-emerald-700`}>{belowQuota.floor.toFixed(1)}%</div>
                </div>
              </div>
            </Card>
          )}

          {fptpDisproNode}
        </section>
      </CollapsibleSection>

      {/* Vote Transfer Destinations removed — now below Population vs Seat Share */}

      {/* ═══════════════════════════════════════════════════════════════════════
          SECTION 3: IDEOLOGICAL LANDSCAPE
          ═══════════════════════════════════════════════════════════════════════ */}


      <Card className="p-4 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h4 className={`${CARD_HEADING} mb-1`}>
            How this chamber votes on bills
          </h4>
          <p className={CARD_HINT}>
            The bill simulator lives on the Legislation tab, where the whipping rules and the
            full bill set are.
          </p>
        </div>
        <Button onClick={() => resetUrlParams({ tab: 'legislation' })}>Open Legislation</Button>
      </Card>

      <CollapsibleSection id="perstate" title="See how seats change per state"
        hint="Every state's delegation, STV against today's House">
        <StateSeatsTable stateMap={activeStateMap} wyoming={wyoming} />
      </CollapsibleSection>

      {/* ═══════════════════════════════════════════════════════════════════════
          SECTION 4: FACTOR DEV VARIANT ANALYSIS (FD only, at bottom)
          ═══════════════════════════════════════════════════════════════════════ */}

      {scenario === 'factorDev' && (
        <>
          <div className="border-t-2 border-violet-200 pt-6">
            <h3 className="text-lg font-bold text-violet-800 mb-1">Crossover Analysis</h3>
            <p className={`${CARD_HINT} mb-6`}>
              How do ideological deviations from party baselines affect seat composition and cross-party attraction?
            </p>
          </div>

          {/* Variant Impact */}
          <Card className="p-4">
            <h4 className={`${CARD_HEADING} mb-1`}>
              Variant Impact by Party
            </h4>
            <p className={`${CARD_HINT} mb-4`}>
              Which ideological deviations win seats? Stacked bars show base vs axis variant contributions.
            </p>
            <VariantImpactChart seats={activeFdHouseSeats} />
          </Card>

          {/* Variant Voter Attraction Sources */}
          {fdVariantAttraction.length > 0 && (
            <Card className="p-4">
              <h4 className={`${CARD_HEADING} mb-1`}>
                Variant Voter Attraction Sources
              </h4>
              <p className={`${CARD_HINT} mb-4`}>
                Incremental cross-party attraction for each deviation relative to the party base.
              </p>
              <VariantAttractionChart data={fdVariantAttraction} />
            </Card>
          )}

          {/* Cross-Party Attraction Drivers */}
          {fdAttractionDrivers.length > 0 && (
            <Card className="p-4">
              <h4 className={`${CARD_HEADING} mb-1`}>
                Cross-Party Attraction Drivers
              </h4>
              <p className={`${CARD_HINT} mb-3`}>
                Which factors explain each variant&apos;s cross-party pull? Bars show per-factor contribution
                to closing the distance between the variant and the attracted party.
              </p>
              <AttractionDriverChart data={fdAttractionDrivers} />
            </Card>
          )}
        </>
      )}
      </>)}
    </div>
    </DissolveCompareContext.Provider>
  );
}

// Builds system entries and delegates to VotesVsSeats for the STV disproportionality section.
function StvVotesVsSeatsChart({ activeSeats, fdSeats, scenario, wyoming, onWyomingChange, stateMap, selectedState, onStateChange, houseU, stvVssData, plConfig, mmpNationalEntry, nationalVoteShare }: {
  activeSeats: HouseSeat[];
  fdSeats: HouseSeat[];
  scenario: 'rawMulti' | 'factorDev';
  wyoming: 'double' | 'triple';
  onWyomingChange: (w: 'double' | 'triple') => void;
  stateMap: Record<string, HouseStateEntry>;
  selectedState: string;
  onStateChange: (s: string) => void;
  houseU?: Record<string, import('../lib/uncertainty').SeatInterval>;
  stvVssData: { stvIvs?: Record<string, Span>; voteSpans?: Record<string, Span>; listSpans?: Record<string, Span> };
  plConfig?: PLConfig;
  mmpNationalEntry?: MmpNational;
  nationalVoteShare?: PartyCounts;
}) {
  const isNational = selectedState === 'national';

  const stateOpts = useMemo(() => [
    { value: 'national', label: 'National' },
    ...Object.values(stateMap).map(e => ({ value: e.stateAbbr, label: e.stateAbbr }))
      .sort((a, b) => a.label.localeCompare(b.label)),
  ], [stateMap]);

  // Resolve state-level data
  const stateEntry = useMemo(() => {
    if (isNational) return undefined;
    const fips = Object.entries(stateMap).find(([, v]) => v.stateAbbr === selectedState)?.[0];
    return fips ? stateMap[fips] : undefined;
  }, [isNational, selectedState, stateMap]);

  const stvTotal = useMemo(() => {
    if (stateEntry) return stateEntry.totalSeats || 1;
    return activeSeats.reduce((s, r) => s + r.national, 0) || 1;
  }, [activeSeats, stateEntry]);

  const stvSeatsMap = useMemo((): Record<string, number> => {
    if (stateEntry) return stateEntry.seats;
    const m: Record<string, number> = {};
    for (const s of activeSeats) m[CLUSTER_TO_PARTY[String(s.party)]] = s.national;
    return m;
  }, [activeSeats, stateEntry]);

  const voteShare = useMemo((): Record<string, number> => {
    if (!isNational) {
      // State level: use plConfig's state-level vote shares if available, else popShares
      if (plConfig) {
        const fips = Object.entries(stateMap).find(([, v]) => v.stateAbbr === selectedState)?.[0];
        const plState = fips ? plConfig.byState[fips] : undefined;
        if (plState) return plState.voteShare;
      }
      return stateEntry?.popShares ?? {};
    }
    // Turnout-weighted first-preference share, identical at every depth. Before 2026-10-18 only
    // rank 7 got a real vote share (via the bootstrap); every other depth fell through to
    // pctPopulation and drew population share under a "Votes" label (STY 12.4 against 7.27).
    if (nationalVoteShare) return nationalVoteShare;
    if (stvVssData.voteSpans) {
      const out: Record<string, number> = {};
      for (const code of F5_ORDER) {
        const v = stvVssData.voteSpans[code];
        if (v) out[code] = v.expected ?? v.lo;
      }
      if (Object.keys(out).length > 0) return out;
    }
    return Object.fromEntries(activeSeats.map(s => [CLUSTER_TO_PARTY[String(s.party)], s.pctPopulation ?? 0]).filter((e): e is [string, number] => (e[1] as number) > 0));
  }, [activeSeats, stateEntry, isNational, stvVssData, plConfig, stateMap, selectedState, nationalVoteShare]);

  // At national level with bootstrap: use pre-computed intervals.
  // At state level or without bootstrap: no intervals.
  const voteIntervals = isNational ? stvVssData.voteSpans : undefined;

  const popShare = useMemo((): Record<string, number> | undefined => {
    if (!isNational) return undefined;
    const out: Record<string, number> = {};
    for (const code of F5_ORDER) { const v = LP_SHARES[code]; if (v) out[code] = v.point ?? 0; }
    return Object.keys(out).length > 0 ? out : undefined;
  }, [isNational]);
  const popIntervals = isNational && houseU ? LP_SHARES as Record<string, Span> : undefined;

  const systems = useMemo((): SystemEntry[] => {
    const entries: SystemEntry[] = [{
      key: 'stv', label: 'STV', texture: 'primary',
      seats: stvSeatsMap, totalSeats: stvTotal,
      intervals: isNational ? stvVssData.stvIvs : undefined,
      defaultOn: true,
    }];

    // Party List (from plConfig)
    if (plConfig && scenario === 'rawMulti') {
      if (isNational) {
        entries.push({
          key: 'list', label: 'Party List', texture: 'compare',
          seats: plConfig.national.listSeats, totalSeats: plConfig.national.totalSeats,
          intervals: stvVssData.listSpans,
        });
      } else {
        const fips = Object.entries(stateMap).find(([, v]) => v.stateAbbr === selectedState)?.[0];
        const plState = fips ? plConfig.byState[fips] : undefined;
        if (plState) {
          entries.push({
            key: 'list', label: 'Party List', texture: 'compare',
            seats: plState.listSeats, totalSeats: plState.totalSeats,
          });
        }
      }
    }

    // MMP (national only, from bundled data)
    if (isNational && mmpNationalEntry) {
      entries.push({
        key: 'mmp', label: 'MMP', texture: 'compare',
        seats: mmpNationalEntry.mmpSeats, totalSeats: mmpNationalEntry.totalSeats,
      });
    }

    // Crossover (FD)
    if (scenario === 'factorDev' && isNational) {
      const fdTotal = fdSeats.reduce((s, r) => s + r.national, 0) || 1;
      const fdMap: Record<string, number> = {};
      for (const s of fdSeats) fdMap[CLUSTER_TO_PARTY[String(s.party)]] = s.national;
      entries.push({
        key: 'fd', label: 'Crossover', texture: 'compare',
        seats: fdMap, totalSeats: fdTotal,
      });
    }

    return entries;
  }, [stvSeatsMap, stvTotal, isNational, stvVssData, plConfig, scenario, selectedState, stateMap, mmpNationalEntry, fdSeats]);

  return (
    <VotesVsSeats
      systems={systems}
      voteShare={voteShare}
      voteIntervals={voteIntervals}
      populationShare={popShare}
      populationIntervals={popIntervals}
      stateOptions={stateOpts}
      selectedState={selectedState}
      onStateChange={onStateChange}
      wyoming={wyoming}
      onWyomingChange={onWyomingChange}
    />
  );
}
