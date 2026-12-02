/**
 * Coalition shapes for the fusion formation chart, the TypeScript side of
 * analysis/fusion/coalitions.py: a coalition's shape pools its parties' voters (weighted mean and
 * covariance), and two shapes' overlap is their Bhattacharyya coefficient, 0 to 100.
 */
import type { FusionData, FusionStep } from './fusion';

export interface Shape { mean: number[]; cov: number[][] }

/** Mean and covariance of all of a coalition's voters, from each party's shape and size. */
export function pooled(parties: string[], data: Pick<FusionData, 'shapes' | 'support'>): Shape {
  const W = parties.map(p => data.support[p] ?? 0);
  const tot = W.reduce((a, b) => a + b, 0) || 1;
  const D = data.shapes[parties[0]].mean.length;
  const mean = Array.from({ length: D }, (_, i) =>
    parties.reduce((a, p, k) => a + W[k] * data.shapes[p].mean[i], 0) / tot);
  const cov = Array.from({ length: D }, (_, i) => Array.from({ length: D }, (_, j) =>
    parties.reduce((a, p, k) => {
      const s = data.shapes[p];
      return a + W[k] * (s.cov[i][j] + s.mean[i] * s.mean[j]);
    }, 0) / tot - mean[i] * mean[j]));
  return { mean, cov };
}

/** Lower Cholesky factor of a symmetric positive-definite matrix. */
function cholesky(A: number[][]): number[][] {
  const n = A.length;
  const L = A.map(() => Array(n).fill(0));
  for (let i = 0; i < n; i++) {
    for (let j = 0; j <= i; j++) {
      let s = A[i][j];
      for (let k = 0; k < j; k++) s -= L[i][k] * L[j][k];
      L[i][j] = i === j ? Math.sqrt(Math.max(s, 1e-12)) : s / L[j][j];
    }
  }
  return L;
}

const logdet = (A: number[][]) => 2 * cholesky(A).reduce((a, row, i) => a + Math.log(row[i]), 0);

/** xᵀ A⁻¹ x, by two triangular solves on A's Cholesky factor. */
function quad(A: number[][], x: number[]): number {
  const L = cholesky(A);
  const y: number[] = [];
  for (let i = 0; i < x.length; i++) {
    let s = x[i];
    for (let k = 0; k < i; k++) s -= L[i][k] * y[k];
    y.push(s / L[i][i]);
  }
  return y.reduce((a, v) => a + v * v, 0);
}

/** Overlap of two Gaussian shapes, 0 to 100 (100 = identical). Counts centers, spreads and tilts. */
export function overlap(a: Shape, b: Shape): number {
  const V = a.cov.map((row, i) => row.map((v, j) => (v + b.cov[i][j]) / 2));
  const d = a.mean.map((v, i) => v - b.mean[i]);
  const D = quad(V, d) / 8 + 0.5 * (logdet(V) - 0.5 * (logdet(a.cov) + logdet(b.cov)));
  return Math.exp(-D) * 100;
}

/** Straight-line distance between two centers, in standard deviations. */
export const centerDistance = (a: Shape, b: Shape) => Math.hypot(...a.mean.map((v, i) => v - b.mean[i]));

const key = (ps: string[]) => [...ps].sort().join(',');

/** The coalitions after each formation step: index 0 is every party alone, index k after step k. */
export function partitions(parties: string[], steps: FusionStep[]): string[][][] {
  let lines = parties.map(p => [p]);
  const out = [lines];
  for (const s of steps) {
    if (s[0] === 'm') {
      const a = key(s[1].split(',')), b = key(s[2].split(','));
      const merged = lines.filter(L => key(L) === a || key(L) === b).flat();
      lines = [...lines.filter(L => key(L) !== a && key(L) !== b), merged];
    } else {
      const [, p, from, to] = s;
      const f = key(from.split(',')), t = key(to.split(','));
      lines = lines.map(L => key(L) === f ? L.filter(x => x !== p) : key(L) === t ? [...L, p] : L)
        .filter(L => L.length);
    }
    out.push(lines);
  }
  return out;
}
