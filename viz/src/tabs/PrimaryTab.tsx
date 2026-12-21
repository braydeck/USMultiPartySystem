import { useMemo, type ReactNode } from 'react';
import { useUrlState, useUrlNumber } from '../hooks/useUrlState';
import { Card } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import type { PrimaryStateWinner, PrimaryStageShares, PrimarySankeyData, FDPrimaryData, ClusterProfile } from '../types';
import { PrimaryShareCartogram } from '../components/primary/PrimaryShareCartogram';
import PrimaryBuckets from '../components/primary/PrimaryBuckets';
import { IdeologicalConstellation } from '../components/house/IdeologicalConstellation';
import { DEFAULT_HOUSE_SEATS } from '../lib/defaultHouseSeats';
import { PartyProfileGrid } from '../components/shared/PartyProfileGrid';
import { PARTY_NAMES, PARTY_COLORS, F5_ORDER, getBlendColor, getContrastText } from '../constants/parties';
import { PIPELINE_LABELS_LONG, PIPELINE_DESC } from '../constants/labels';
import { SHOW_CROSSOVER, PIPELINE_OPTIONS } from '../constants/features';
import { ToggleGroup } from '../components/shared/ToggleGroup';
import { ParticipationSlider, GAP_STOPS } from '../components/shared/ParticipationSlider';
import { StickyControlBar } from '../components/shared/StickyControlBar';
import { CollapsibleSection } from '../components/shared/CollapsibleSection';
import { uncertaintyAt } from '../lib/uncertainty';
import { SlateRangeCard } from '../components/primary/SlateRangeCard';
import { DEPTH_KEYS, DEPTH_LABELS, type DepthKey } from '../constants/depth';
import { useScenarioFiles, useLazyData, fetchJson } from '../hooks/useDissolve';
import { loadScenario, type ByStop } from '../lib/dissolve';
import { DissolveMenu } from '../components/shared/DissolveMenu';

const PRIMARY_FILES = ['pureMultiPrimary', 'pureMultiPrimaryBuckets', 'pureMultiPrimaryStageShares'] as const;
// Compression stops for the primary (finalists + buckets + per-stage national shares).
import pmPrimTurnout from '../data/pureMultiPrimaryTurnout.json';
import pmPrimL5 from '../data/pureMultiPrimaryTurnoutL5.json';
import pmPrimL10 from '../data/pureMultiPrimaryTurnoutL10.json';
import pmPrimL15 from '../data/pureMultiPrimaryTurnoutL15.json';
import pmPrimL20 from '../data/pureMultiPrimaryTurnoutL20.json';
import pmPrimL25 from '../data/pureMultiPrimaryTurnoutL25.json';
import pmPrimL30 from '../data/pureMultiPrimaryTurnoutL30.json';
import pmBktTurnout from '../data/pureMultiPrimaryBucketsTurnout.json';
import pmBktL5 from '../data/pureMultiPrimaryBucketsTurnoutL5.json';
import pmBktL10 from '../data/pureMultiPrimaryBucketsTurnoutL10.json';
import pmBktL15 from '../data/pureMultiPrimaryBucketsTurnoutL15.json';
import pmBktL20 from '../data/pureMultiPrimaryBucketsTurnoutL20.json';
import pmBktL25 from '../data/pureMultiPrimaryBucketsTurnoutL25.json';
import pmBktL30 from '../data/pureMultiPrimaryBucketsTurnoutL30.json';
import pmShTurnout from '../data/pureMultiPrimaryStageSharesTurnout.json';
import pmShL5 from '../data/pureMultiPrimaryStageSharesTurnoutL5.json';
import pmShL10 from '../data/pureMultiPrimaryStageSharesTurnoutL10.json';
import pmShL15 from '../data/pureMultiPrimaryStageSharesTurnoutL15.json';
import pmShL20 from '../data/pureMultiPrimaryStageSharesTurnoutL20.json';
import pmShL25 from '../data/pureMultiPrimaryStageSharesTurnoutL25.json';
import pmShL30 from '../data/pureMultiPrimaryStageSharesTurnoutL30.json';
import { PAGE_TITLE, CARD_HEADING, FIELD_LABEL, CARD_HINT } from '../constants/typography';
// Truncated-ballot variants (depths 3/5/7/10 × 7 stops) live in a lazy-loaded bundle;
// 'full' ranking uses the static imports above.

// eslint-disable-next-line @typescript-eslint/no-explicit-any
type BucketData = any; // from pureMultiPrimaryBuckets.json

interface Props {
  factorDev: FDPrimaryData;
  factorDevStateWinners: Record<string, PrimaryStateWinner>;
  factorDevStageShares: Record<string, PrimaryStageShares>;
  factorDevBuckets: BucketData;
  factorDevSankey: PrimarySankeyData;
  pureMulti: FDPrimaryData;
  pureMultiStateWinners: Record<string, PrimaryStateWinner>;
  pureMultiStageShares: Record<string, PrimaryStageShares>;
  pureMultiSankey: PrimarySankeyData;
  pureMultiBuckets: BucketData;
  clusters: ClusterProfile[];
  clusterSpreads: { party: string; n: number; [key: string]: string | number }[];
  /** Optional control rendered first in the sticky control bar (e.g. the Presidency View toggle). */
  controlBarExtra?: ReactNode;
}

type Pipeline = 'factorDev' | 'rawMulti';

export function PrimaryTab({
  factorDev, factorDevStageShares, factorDevBuckets,
  clusters, clusterSpreads, controlBarExtra,
}: Props) {
  const clusterByParty = useMemo(() => Object.fromEntries(clusters.map(c => [c.party, c])), [clusters]);
  const orderedClusters = useMemo(() => F5_ORDER.map(p => clusterByParty[p]).filter(Boolean) as ClusterProfile[], [clusterByParty]);
  const [pipelineSel, setPipeline] = useUrlState<Pipeline>('pipeline', 'rawMulti', { allowed: PIPELINE_OPTIONS, map: { factorDev: 'crossover', rawMulti: 'party-line' } });
  // With parties dissolved every payload below is that field's run (party-line only, no bootstrap).
  const dz = useScenarioFiles<{ pureMultiPrimary: ByStop<FDPrimaryData>; pureMultiPrimaryBuckets: ByStop<BucketData>;
    pureMultiPrimaryStageShares: ByStop<Record<string, PrimaryStageShares>> }>(PRIMARY_FILES);
  const dzd = dz.on ? dz.data : undefined;
  const pipeline: Pipeline = dzd ? 'rawMulti' : pipelineSel;
  const [stageIdx, setStageIdx] = useUrlNumber('stage', 0);
  // Non-voter turnout: share of current non-voters who show up (0 = 2024 actual … 100 = everyone).
  const [part, setPart] = useUrlState<string>('part', '5', { allowed: ['0', '5', '10', '15', '20', '25', '30'] });
  // Ballot depth: how many preferences voters rank (rawMulti only). 'full' uses static data;
  // truncated depths come from a lazy-loaded bundle. Default = top 7 (a realistic voter depth).
  const [depth, setDepth] = useUrlState<DepthKey>('depth', 'top7', { allowed: [...DEPTH_KEYS] });
  type DepthFamily = { primary: Record<string, FDPrimaryData>; buckets: Record<string, BucketData>; stageShares: Record<string, Record<string, PrimaryStageShares>> };
  // A dissolved field's bundle comes split by depth, so it loads only the active one.
  const depthBundle = useLazyData<Record<string, DepthFamily>>(
    depth === 'full' ? null : dzd ? `${dz.key}/primaryDepth/${depth}` : 'primaryDepth',
    dzd ? () => loadScenario<DepthFamily>(dz.key, `primaryDepth.${depth}`).then(f => ({ [depth]: f }))
        : () => fetchJson('data/primaryDepth.json'));
  const gi = Math.max(0, GAP_STOPS.indexOf(Number(part) as typeof GAP_STOPS[number]));
  // Bootstrap resample probabilities exist only for the raw multi-party pipeline at rank-7
  // ballots — Crossover (Factor Dev) has no uncertainty payload, and the bootstrap ran only the
  // top7 depth, so `observedSlate` is the top7 slate and would misclassify holders and
  // challengers against any other depth's slate. Same gate PresidentialTab/HouseTab use.
  const su = pipeline === 'rawMulti' && depth === 'top7' && !dzd ? uncertaintyAt(gi)?.primary : undefined;
  const nDraws = uncertaintyAt(gi)?.nDraws ?? 0;
  const stopsOf = <T,>(f: ByStop<T>) => GAP_STOPS.map(st => f[String(st)]);
  const primStops   = dzd?.pureMultiPrimary ? stopsOf(dzd.pureMultiPrimary) : [pmPrimTurnout, pmPrimL5, pmPrimL10, pmPrimL15, pmPrimL20, pmPrimL25, pmPrimL30] as unknown as FDPrimaryData[];
  const bucketStops = dzd?.pureMultiPrimaryBuckets ? stopsOf(dzd.pureMultiPrimaryBuckets) : [pmBktTurnout, pmBktL5, pmBktL10, pmBktL15, pmBktL20, pmBktL25, pmBktL30] as unknown as BucketData[];
  const shareStops  = dzd?.pureMultiPrimaryStageShares ? stopsOf(dzd.pureMultiPrimaryStageShares) : [pmShTurnout, pmShL5, pmShL10, pmShL15, pmShL20, pmShL25, pmShL30] as unknown as Record<string, PrimaryStageShares>[];
  // When a truncated depth is selected, read from the bundle keyed by [depth][part]; fall back to
  // full static data until the bundle loads (avoids a blank tab on first paint).
  const db = (depth !== 'full' && pipeline === 'rawMulti') ? depthBundle?.[depth] : null;
  const rmPrimary = (db?.primary[part] ?? primStops[gi]) as FDPrimaryData;
  const rmBuckets = (db?.buckets[part] ?? bucketStops[gi]) as BucketData;

  const data: FDPrimaryData =
    pipeline === 'factorDev' ? factorDev : rmPrimary;
  const stageShares  = pipeline === 'factorDev' ? factorDevStageShares : (db?.stageShares[part] ?? shareStops[gi]);
  const stage = data.stagesOrder[stageIdx] ?? data.stagesOrder[0];

  // National first-choice shares aggregated from stage-specific state data
  const STAGE_PODS: Record<string, Set<string>> = {
    After_Retail: new Set(['Retail']),
    After_Pod_A:  new Set(['Retail', 'A']),
    After_Pod_C:  new Set(['Retail', 'A', 'C']),
    After_Pod_BD: new Set(['Retail', 'A', 'B', 'C', 'D']),
  };
  const nationalShares = useMemo(() => {
    const activePods = STAGE_PODS[stage] ?? new Set();
    const totals: Record<string, number> = {};
    let totalResp = 0;
    for (const ss of Object.values(stageShares)) {
      if (!activePods.has(ss.pod)) continue;
      const stageData = ss.stages[stage];
      if (!stageData) continue;
      const n = ss.nRespondents;
      totalResp += n;
      for (const [code, share] of Object.entries(stageData.shares)) {
        totals[code] = (totals[code] ?? 0) + share * n;
      }
    }
    if (totalResp === 0) return [];
    return Object.entries(totals)
      .map(([code, weighted]) => ({ code, pct: weighted / totalResp }))
      .sort((a, b) => b.pct - a.pct);
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [stageShares, stage]);

  return (
    <div className="space-y-8">
      <div>
        <h2 className={`${PAGE_TITLE} mb-1`}>Presidential Qualifying Round</h2>
        <p className="text-muted-foreground text-sm">
          A 4-round STV simulation across regional pods. A crowded field collapses into a final set of survivors
          through elimination rounds.
        </p>
      </div>

      {/* Sticky controls */}
      <StickyControlBar label="Qualifying round settings">
        {controlBarExtra}
        {SHOW_CROSSOVER && !dzd && (
          <ToggleGroup label="Scenario"
            value={pipeline}
            onChange={(p) => { setPipeline(p); setStageIdx(0); }}
            options={PIPELINE_OPTIONS}
            labels={PIPELINE_LABELS_LONG}
          />
        )}
        {pipeline === 'rawMulti' && (
          <ParticipationSlider value={Number(part)} onChange={v => setPart(String(v))} />
        )}
        {pipeline === 'rawMulti' && (
          <ToggleGroup label="Ballots ranked" value={depth} onChange={setDepth}
            options={[...DEPTH_KEYS]} labels={DEPTH_LABELS} />
        )}
        <DissolveMenu status={dz.status} />
        <div className="flex items-center gap-2">
          <span className={FIELD_LABEL}>Stage</span>
          <div className="flex gap-1">
            {data.stagesOrder.map((s, i) => (
              <Button key={s} onClick={() => setStageIdx(i)}
                variant={stageIdx === i ? 'default' : 'secondary'} size="sm">
                {data.stageLabels[s] ?? s}
              </Button>
            ))}
          </div>
        </div>
      </StickyControlBar>
      <p className={CARD_HINT}>{dzd
        ? `The ${F5_ORDER.length - dz.dissolved.length} parties still standing field 3 intra-party candidates each (40/35/25 first-choice split). Same-party candidates share an identical position; only "popularity" differs.`
        : PIPELINE_DESC[pipeline]}</p>
      <div className="flex flex-wrap gap-1.5">
        {F5_ORDER.filter(p => !(dzd && dz.dissolved.includes(p))).map(p => (
          <span
            key={p}
            className="px-1.5 py-0.5 rounded text-3xs font-semibold leading-none chip-text"
            style={{ backgroundColor: PARTY_COLORS[p], color: getContrastText(PARTY_COLORS[p]) }}
          >
            {PARTY_NAMES[p] ?? p}
          </span>
        ))}
      </div>
      {/* Qualifying round winnowing — bucket composition */}
      {(() => {
        const buckets = pipeline === 'rawMulti' ? rmBuckets : factorDevBuckets;
        return buckets?.stages?.[stageIdx] ? (
          <Card className="p-4">
            <h4 className={`${CARD_HEADING} mb-1`}>
              Qualifying Round Winnowing
            </h4>
            <p className={`${CARD_HINT} mb-3`}>
              Each bar shows where a survivor&apos;s votes came from. Darkest = own first-choice supporters.
              Other colors = transfers from surplus or eliminated candidates.
            </p>
            <PrimaryBuckets data={buckets} stageIdx={stageIdx} />
          </Card>
        ) : null;
      })()}

      {/* State Vote Shares */}
      <Card className="p-4">
        <div className="flex items-center gap-2 mb-1">
          <h4 className={CARD_HEADING}>
            State Vote Shares
          </h4>
          <span className="text-3xs font-semibold uppercase tracking-widest text-foreground bg-muted rounded px-1.5 py-0.5">
            {data.stageLabels[stage] ?? stage}
          </span>
        </div>
        <p className={`${CARD_HINT} mb-3`}>
          States fill in as their pod votes, and the ones that voted earlier recolour: eliminating a
          candidate transfers their ballots.
        </p>
        <PrimaryShareCartogram stageShares={stageShares} stage={stage} primaryData={data} />
      </Card>

      {/* National First-Choice Share */}
      {nationalShares.length > 0 && (
        <Card className="p-4">
          <h4 className={`${CARD_HEADING} mb-1`}>
            National First-Choice Share
          </h4>
          <p className={`${CARD_HINT} mb-3`}>
            Aggregate first-choice vote across states that have voted at this stage.
          </p>
          <div>
            <div className="text-sm mb-2">
              <span className="font-bold" style={{ color: getBlendColor(nationalShares[0].code) }}>
                {nationalShares[0].code}
              </span>
              <span className="text-foreground"> leads with </span>
              <span className="font-bold">{(nationalShares[0].pct * 100).toFixed(1)}%</span>
              <span className="text-muted-foreground"> of the first-choice vote</span>
            </div>
            <div className="flex rounded overflow-hidden h-8 mb-2">
              {nationalShares.map(({ code, pct }) => {
                const w = pct * 100;
                const color = getBlendColor(code);
                return (
                  <div
                    key={code}
                    className="flex items-center justify-center overflow-hidden"
                    style={{ width: `${w}%`, backgroundColor: color, minWidth: w < 2 ? 2 : 0 }}
                    title={`${code}: ${(pct * 100).toFixed(1)}%`}
                  >
                    {w > 5 && (
                      <span className="text-xs font-bold px-0.5 truncate chip-text"
                        style={{ color: getContrastText(color), textShadow: '0 1px 2px rgba(0,0,0,0.5)' }}>
                        {code} {(pct * 100).toFixed(1)}%
                      </span>
                    )}
                  </div>
                );
              })}
            </div>
          </div>
        </Card>
      )}

      <CollapsibleSection id="profiles" title="See party profiles" hint="Nine parties, their positions and who they draw from">
        <PartyProfileGrid clusters={orderedClusters} />
        <Card className="p-4">
          <h4 className={`${CARD_HEADING} mb-1`}>
            Ideological Constellation
          </h4>
          <p className={`${CARD_HINT} mb-4`}>
            Pick a factor for each axis, size, and color, or switch to 3D. Seats are House seats at the default settings.
          </p>
          <IdeologicalConstellation
            nodes={clusters.filter(c => c.party).map(c => ({
              id: c.party,
              label: c.party,
              seats: DEFAULT_HOUSE_SEATS[c.party] ?? 0,
              F1: (c.z_F1 ?? 0),
              F2: (c.z_F2 ?? 0),
              F3: (c.z_F3 ?? 0),
              F4: (c.z_F4 ?? 0),
              F5: (c.z_F5 ?? 0),
            }))}
            clusterSpreads={clusterSpreads}
          />
        </Card>
      </CollapsibleSection>

      {/* Replaces a one-line "holds its place / breaks in" note, which reported the current stop
          only and so could not show that the last slot is decided by the turnout assumption. */}
      {su && (
        <Card className="p-4">
          <SlateRangeCard gi={gi} nDraws={nDraws} />
        </Card>
      )}

    </div>
  );
}
