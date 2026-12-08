// Single Race Simulator: in-browser plurality head-to-heads on the app's ballot rule.
//
// Party against party follows the hybrid ballot (pipeline/hybrid_ballots.py; docs/framework.md,
// "A ballot ranks the voter's own party first, then the rest by distance"). A voter whose
// argmax-posterior party is one of the two votes for it. Any other voter votes for the party
// nearer by Mahalanobis distance under the pooled within-party covariance (meta.geometry, built by
// pipeline/build_single_race_data.py from hybrid_ballots.party_geometry). In a two-way race the
// vote goes to whichever candidate ranks higher, as an IRV/STV vote transfers.
//
// Variant candidates belong to the crossover field and keep its posterior scoring
// (generate_factor_deviation_ballots.compute_candidate_scores_hybrid), as do the generic DEM/IND/REP
// candidates, which have no typology cluster:
//
//   base candidate:    score = prob_cluster_k                          (GMM posterior)
//   variant candidate: score = prob_cluster_k * gauss(variant)/gauss(base)
//
// compared in log space. Any race with a variant or generic candidate on either side uses that
// scoring for both. Each shipped voter row is [w, f1..f4, lp0..lp9] where lp_k = log(prob_cluster_k).

export interface SRCandidate {
  code: string;
  party: string;
  axis: string;      // 'base' | 'so' | 'es' | 'pc'
  direction: string; // 'base' | 'hi' | 'lo'
  pos: number[];     // position on the app factor keys [F1, F2, F4, F5]
}

export interface SRState {
  fips: string;
  abbr: string;
  name: string;
  ev: number;
  cds: string[];
}

/** Hybrid-ballot geometry on the app keys [F1, F2, F4, F5]: party means, inverse pooled covariance. */
export interface SRGeometry {
  metric: 'mahalanobis';
  means: Record<string, number[]>;
  precision: number[][];
}

export interface SRMeta {
  sigma: number;
  geometry: SRGeometry;
  meNe: Record<string, { statewide: number; districts: string[] }>;
  totalEV: number;
  partyOrder: string[];
  partyClusters: Record<string, number>;
  states: SRState[];
  candidates: SRCandidate[];
}

export interface SRVoters {
  sigma: number;
  byCD: Record<string, number[][]>;
}

export interface H2HResult {
  shareA: number;
  shareB: number;
  wA: number;
  wB: number;
  winner: 'A' | 'B';
  margin: number; // |shareA - shareB|
  n: number;      // unweighted respondent count
}

export type ECRule = 'currentLaw' | 'proportional';

export interface ECStateResult {
  fips: string;
  abbr: string;
  ev: number;
  shareA: number;
  evA: number;
  evB: number;
  winner: 'A' | 'B';
  split: boolean; // ME/NE or proportional split between the two
}

export interface ECResult {
  states: ECStateResult[];
  evA: number;
  evB: number;
  needed: number;
  winner: 'A' | 'B' | 'tie';
}

const W_IDX = 0;
const N_F = 4;                // factor axes, in the order [F1, F2, F4, F5] (pipeline/factor_keys.py)
const F_IDX = 1;              // factors at rows[1..4]
const LP_IDX = F_IDX + N_F;   // log-posteriors at rows[5..14]
const GAUSS_FLOOR_ADD = -Math.log(1e-10); // 23.0258509 — mirrors the 1e-10 gauss(base) floor

/** The four factor axes exposed as electorate-shift sliders, ordered by how much each separates
 * the parties: Cultural Conservatism, Security & Order, Economic Conservatism, Government Distrust. */
export const SHIFT_AXES = [
  { idx: 2, factor: 'F4' },
  { idx: 0, factor: 'F1' },
  { idx: 3, factor: 'F5' },
  { idx: 1, factor: 'F2' },
] as const;

/** A zero shift vector, one entry per factor axis. */
export const zeroShift = (): number[] => new Array(N_F).fill(0);

/**
 * An electorate shift. Both are raw-factor vectors over [F1, F2, F4, F5], defaulting to none.
 *  - opinionDelta: minds change. Party against party, every voter's scores move by δ and the
 *    distance to each party is recomputed; a voter's own party (rank 1, the posterior argmax of the
 *    unmoved scores) does not change, so only voters whose party is not running can switch.
 *    Races with a variant or generic candidate add the crossover field's constant tilt
 *    δ·(posA−posB)/σ² to every voter's margin instead.
 *  - turnoutBeta: who turns out. Exponential re-weighting w·exp(Σ βⱼ·fⱼ) toward a pole.
 * At zero it reproduces the validated baseline exactly.
 */
export interface Shift {
  opinionDelta?: number[];
  turnoutBeta?: number[];
}

export interface SingleRaceEngine {
  candByCode: Record<string, SRCandidate>;
  statesByFips: Record<string, SRState>;
  allCds: string[];
  factorSD: number[];
  /** Solve per-axis β so the national weighted mean of each factor shifts by sigmaTargets·SD. */
  solveTurnoutBeta: (sigmaTargets: number[]) => number[];
  /** Effective sample fraction (ESS/n) of the national electorate under a turnout β. */
  essFraction: (turnoutBeta?: number[]) => number;
  headToHead: (cdIds: string[], a: SRCandidate, b: SRCandidate, shift?: Shift) => H2HResult;
  presidencyEC: (a: SRCandidate, b: SRCandidate, rule: ECRule, shift?: Shift) => ECResult;
  /** First-choice party makeup of an electorate (share per base party, sums to 1). */
  partyBreakdown: (cdIds: string[], turnoutBeta?: number[]) => Record<string, number>;
  /** Where each candidate's votes come from — their voters' first-choice-party composition. */
  coalition: (cdIds: string[], a: SRCandidate, b: SRCandidate, shift?: Shift) => Coalition;
  /** Per-cluster targeting inputs for candidate A in a geography: electorate weight + A's share. */
  microtarget: (cdIds: string[], a: SRCandidate, b: SRCandidate, shift?: Shift) => MicrotargetGroup[];
}

/** One cluster's targeting inputs within a geography, from candidate A's perspective. */
export interface MicrotargetGroup {
  party: string;
  weight: number;     // cluster's share of the (turnout-weighted) electorate here, 0–1
  alignment: number;  // A's two-way share among that cluster's voters, 0–1
  contestedA: number; // near-boundary voters currently leaning A, as share of the whole electorate
  contestedB: number; // near-boundary voters currently leaning B, as share of the whole electorate
}

export interface Coalition {
  a: Record<string, number>; // normalised within candidate A's voters (sums to 1)
  b: Record<string, number>;
  shareA: number;
  shareB: number;
}

export function createEngine(voters: SRVoters, meta: SRMeta): SingleRaceEngine {
  const clusters = meta.partyClusters;
  const twoSigmaSq = 2 * meta.sigma * meta.sigma;

  const basePos: Record<string, number[]> = {};
  const candByCode: Record<string, SRCandidate> = {};
  for (const c of meta.candidates) {
    candByCode[c.code] = c;
    if (c.axis === 'base') basePos[c.party] = c.pos;
  }
  const statesByFips: Record<string, SRState> = {};
  for (const s of meta.states) statesByFips[s.fips] = s;
  const allCds = Object.keys(voters.byCD);

  const clusterToParty: string[] = [];
  for (const [party, k] of Object.entries(clusters)) clusterToParty[k] = party;

  // Flat national view for factor stats / turnout solves.
  const allRows: number[][] = [];
  for (const cd of allCds) for (const row of voters.byCD[cd]) allRows.push(row);

  const factorMean = zeroShift();
  const factorSD = zeroShift();
  {
    let wsum = 0;
    for (const r of allRows) wsum += r[W_IDX];
    for (let i = 0; i < N_F; i++) {
      let m = 0;
      for (const r of allRows) m += r[W_IDX] * r[F_IDX + i];
      m /= wsum;
      let v = 0;
      for (const r of allRows) { const d = r[F_IDX + i] - m; v += r[W_IDX] * d * d; }
      factorMean[i] = m;
      factorSD[i] = Math.sqrt(v / wsum);
    }
  }

  function sqDist(row: number[], pos: number[]): number {
    let s = 0;
    for (let i = 0; i < N_F; i++) {
      const d = row[F_IDX + i] - pos[i];
      s += d * d;
    }
    return s;
  }

  const geo = meta.geometry;
  const prec = geo.precision;

  /** Squared pooled-Mahalanobis distance from a voter's (optionally moved) scores to a party mean. */
  function mahalSq(row: number[], party: string, delta?: number[]): number {
    const mu = geo.means[party];
    const d: number[] = new Array(N_F);
    for (let i = 0; i < N_F; i++) d[i] = row[F_IDX + i] + (delta ? delta[i] : 0) - mu[i];
    let s = 0;
    for (let i = 0; i < N_F; i++) {
      let t = 0;
      for (let j = 0; j < N_F; j++) t += prec[i][j] * d[j];
      s += d[i] * t;
    }
    return s;
  }

  const isParty = (c: SRCandidate) => c.axis === 'base' && c.party in geo.means;

  /** A voter's deciding margin, A minus B in log points; A takes the vote at >= 0. Party against
   * party it is the pooled-Gaussian log-likelihood ratio (dB² − dA²)/2, or ±Infinity when the
   * voter's own party is running. */
  function voteMargin(row: number[], a: SRCandidate, b: SRCandidate, k: number, delta?: number[]): number {
    if (isParty(a) && isParty(b)) {
      const own = firstParty(row);
      if (own === a.party) return Infinity;
      if (own === b.party) return -Infinity;
      return 0.5 * (mahalSq(row, b.party, delta) - mahalSq(row, a.party, delta));
    }
    return logScore(row, a) - logScore(row, b) + k;
  }

  function logScore(row: number[], cand: SRCandidate): number {
    // Generic real-party candidates (DEM/REP/IND) aren't typology clusters, so they have no
    // posterior — score them by pure Gaussian proximity to their factor-space centroid.
    if (cand.axis === 'current') return -sqDist(row, cand.pos) / twoSigmaSq;
    const lp = row[LP_IDX + clusters[cand.party]];
    if (cand.axis === 'base') return lp;
    const dVar = sqDist(row, cand.pos);
    const dBase = sqDist(row, basePos[cand.party]);
    return lp - dVar / twoSigmaSq + Math.min(dBase / twoSigmaSq, GAUSS_FLOOR_ADD);
  }

  /** Opinion tilt constant for a matchup: δ·(posA−posB)/σ² (position-independent, see Shift). */
  function opinionK(a: SRCandidate, b: SRCandidate, delta?: number[]): number {
    if (!delta) return 0;
    let k = 0;
    for (let i = 0; i < N_F; i++) k += delta[i] * (a.pos[i] - b.pos[i]);
    return k / (meta.sigma * meta.sigma);
  }

  /** Per-voter turnout weight multiplier exp(Σ βⱼ·fⱼ). */
  function turnoutMul(row: number[], beta?: number[]): number {
    if (!beta) return 1;
    let e = 0;
    for (let i = 0; i < N_F; i++) e += beta[i] * row[F_IDX + i];
    return Math.exp(e);
  }

  function headToHead(cdIds: string[], a: SRCandidate, b: SRCandidate, shift?: Shift): H2HResult {
    const delta = shift?.opinionDelta;
    const k = opinionK(a, b, delta);
    const beta = shift?.turnoutBeta;
    let wA = 0;
    let wB = 0;
    let n = 0;
    for (const cd of cdIds) {
      const rows = voters.byCD[cd];
      if (!rows) continue;
      for (const row of rows) {
        const w = row[W_IDX] * turnoutMul(row, beta);
        if (voteMargin(row, a, b, k, delta) >= 0) wA += w;
        else wB += w;
        n++;
      }
    }
    const tot = wA + wB || 1;
    return {
      shareA: wA / tot,
      shareB: wB / tot,
      wA,
      wB,
      winner: wA >= wB ? 'A' : 'B',
      margin: Math.abs(wA - wB) / tot,
      n,
    };
  }

  /** A voter's first-choice party = the base cluster with the highest posterior. */
  function firstParty(row: number[]): string {
    let bi = 0;
    let best = row[LP_IDX];
    for (let k = 1; k < 10; k++) {
      const v = row[LP_IDX + k];
      if (v > best) { best = v; bi = k; }
    }
    return clusterToParty[bi];
  }

  function partyBreakdown(cdIds: string[], turnoutBeta?: number[]): Record<string, number> {
    const acc: Record<string, number> = {};
    let tot = 0;
    for (const cd of cdIds) {
      const rows = voters.byCD[cd];
      if (!rows) continue;
      for (const row of rows) {
        const w = row[W_IDX] * turnoutMul(row, turnoutBeta);
        acc[firstParty(row)] = (acc[firstParty(row)] ?? 0) + w;
        tot += w;
      }
    }
    for (const p in acc) acc[p] /= tot || 1;
    return acc;
  }

  function coalition(cdIds: string[], a: SRCandidate, b: SRCandidate, shift?: Shift): Coalition {
    const delta = shift?.opinionDelta;
    const k = opinionK(a, b, delta);
    const beta = shift?.turnoutBeta;
    const aAcc: Record<string, number> = {};
    const bAcc: Record<string, number> = {};
    let wA = 0;
    let wB = 0;
    for (const cd of cdIds) {
      const rows = voters.byCD[cd];
      if (!rows) continue;
      for (const row of rows) {
        const w = row[W_IDX] * turnoutMul(row, beta);
        const p = firstParty(row);
        if (voteMargin(row, a, b, k, delta) >= 0) { aAcc[p] = (aAcc[p] ?? 0) + w; wA += w; }
        else { bAcc[p] = (bAcc[p] ?? 0) + w; wB += w; }
      }
    }
    for (const p in aAcc) aAcc[p] /= wA || 1;
    for (const p in bAcc) bAcc[p] /= wB || 1;
    const tot = wA + wB || 1;
    return { a: aAcc, b: bAcc, shareA: wA / tot, shareB: wB / tot };
  }

  // A voter is "contested" when the two candidates' deciding scores are within this many log points
  // (|margin| < CONTEST_BAND ≈ the two scores within ~1.8×, i.e. a two-way prob roughly 0.35–0.65).
  // These are the swingable voters a modest opinion shift would flip. Party against party, a voter
  // whose own party is running has an infinite margin and is never contested.
  const CONTEST_BAND = 0.6;

  /** Per first-choice cluster: weight in the electorate, A's share within it, and near-boundary mass. */
  function microtarget(cdIds: string[], a: SRCandidate, b: SRCandidate, shift?: Shift): MicrotargetGroup[] {
    const delta = shift?.opinionDelta;
    const k = opinionK(a, b, delta);
    const beta = shift?.turnoutBeta;
    const wTot: Record<string, number> = {};
    const wAwin: Record<string, number> = {};
    const wCloseA: Record<string, number> = {}; // near-boundary, currently A
    const wCloseB: Record<string, number> = {}; // near-boundary, currently B
    let total = 0;
    for (const cd of cdIds) {
      const rows = voters.byCD[cd];
      if (!rows) continue;
      for (const row of rows) {
        const w = row[W_IDX] * turnoutMul(row, beta);
        const p = firstParty(row);
        wTot[p] = (wTot[p] ?? 0) + w;
        total += w;
        const margin = voteMargin(row, a, b, k, delta);
        if (margin >= 0) {
          wAwin[p] = (wAwin[p] ?? 0) + w;
          if (margin < CONTEST_BAND) wCloseA[p] = (wCloseA[p] ?? 0) + w;
        } else if (-margin < CONTEST_BAND) {
          wCloseB[p] = (wCloseB[p] ?? 0) + w;
        }
      }
    }
    return Object.keys(wTot).map(p => ({
      party: p,
      weight: wTot[p] / (total || 1),
      alignment: (wAwin[p] ?? 0) / (wTot[p] || 1),
      contestedA: (wCloseA[p] ?? 0) / (total || 1),
      contestedB: (wCloseB[p] ?? 0) / (total || 1),
    }));
  }

  /** Solve β per axis (independent 1-D bisection) so the national weighted mean of each
   * shifted factor moves by sigmaTargets·SD. Non-shift axes get β=0. */
  function solveTurnoutBeta(sigmaTargets: number[]): number[] {
    const beta = zeroShift();
    for (const { idx } of SHIFT_AXES) {
      const s = sigmaTargets[idx] ?? 0;
      if (!s) continue;
      const target = factorMean[idx] + s * factorSD[idx];
      const meanAt = (bt: number) => {
        let num = 0, den = 0;
        for (const r of allRows) {
          const wv = r[W_IDX] * Math.exp(bt * r[F_IDX + idx]);
          num += wv * r[F_IDX + idx];
          den += wv;
        }
        return num / den;
      };
      let lo = -50, hi = 50;
      for (let it = 0; it < 60; it++) {
        const mid = (lo + hi) / 2;
        if (meanAt(mid) < target) lo = mid;
        else hi = mid;
      }
      beta[idx] = (lo + hi) / 2;
    }
    return beta;
  }

  function essFraction(beta?: number[]): number {
    let s = 0, s2 = 0;
    for (const r of allRows) {
      const w = r[W_IDX] * turnoutMul(r, beta);
      s += w;
      s2 += w * w;
    }
    return s2 > 0 ? (s * s) / s2 / allRows.length : 1;
  }

  function presidencyEC(a: SRCandidate, b: SRCandidate, rule: ECRule, shift?: Shift): ECResult {
    const states: ECStateResult[] = [];
    let evA = 0;
    let evB = 0;

    for (const st of meta.states) {
      const r = headToHead(st.cds, a, b, shift);
      let sA = 0;
      let sB = 0;
      let split = false;

      if (rule === 'currentLaw') {
        const meNe = meta.meNe[st.fips];
        if (meNe) {
          split = true;
          if (r.winner === 'A') sA += meNe.statewide;
          else sB += meNe.statewide;
          for (const cd of meNe.districts) {
            const rd = headToHead([cd], a, b, shift);
            if (rd.winner === 'A') sA += 1;
            else sB += 1;
          }
        } else if (r.winner === 'A') sA = st.ev;
        else sB = st.ev;
      } else {
        // Proportional: largest-remainder (Hamilton) two-way split.
        const aExact = r.shareA * st.ev;
        const bExact = st.ev - aExact;
        let aFloor = Math.floor(aExact);
        let bFloor = Math.floor(bExact);
        if (aFloor + bFloor < st.ev) {
          if (aExact - aFloor >= bExact - bFloor) aFloor += 1;
          else bFloor += 1;
        }
        sA = aFloor;
        sB = bFloor;
        split = sA > 0 && sB > 0;
      }

      evA += sA;
      evB += sB;
      states.push({
        fips: st.fips,
        abbr: st.abbr,
        ev: st.ev,
        shareA: r.shareA,
        evA: sA,
        evB: sB,
        winner: sA >= sB ? 'A' : 'B',
        split,
      });
    }

    const needed = Math.floor(meta.totalEV / 2) + 1; // 270
    const winner = evA >= needed ? 'A' : evB >= needed ? 'B' : 'tie';
    return { states, evA, evB, needed, winner };
  }

  return { candByCode, statesByFips, allCds, factorSD, solveTurnoutBeta, essFraction, headToHead, presidencyEC, partyBreakdown, coalition, microtarget };
}

// ── Candidate labelling (public-writing voice: plain position statements) ──────────

const AXIS_STYLE: Record<string, { hi: string; lo: string }> = {
  so: { hi: 'more law-and-order', lo: 'more civil-libertarian' },
  es: { hi: 'more election-skeptic', lo: 'more institutionalist' },
  pc: { hi: 'more economically conservative', lo: 'more economically progressive' },
};

/** Short style descriptor for a candidate variant, or '' for a base party. */
export function styleLabel(cand: SRCandidate): string {
  if (cand.axis === 'base' || cand.axis === 'current') return '';
  const s = AXIS_STYLE[cand.axis];
  if (!s) return `${cand.direction} ${cand.axis}`;
  return cand.direction === 'hi' ? s.hi : s.lo;
}
