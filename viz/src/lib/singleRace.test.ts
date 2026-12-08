import { describe, it, expect } from 'vitest'
import { createEngine } from './singleRace'
import type { SRMeta, SRCandidate } from './singleRace'

// Three parties on slots 0-2. Y sits up axis 2, which the pooled precision weights 4x, so
// Mahalanobis and plain distance disagree for a voter at [0.3, 0.4, 0, 0].
const lp = (x: number, y: number, z: number) => [x, y, z, -700, -700, -700, -700, -700, -700, -700]
const cand = (party: string, pos: number[]): SRCandidate => ({ code: party, party, axis: 'base', direction: 'base', pos })
const meta: SRMeta = {
  sigma: 0.35,
  geometry: {
    metric: 'mahalanobis',
    means: { X: [1, 0, 0, 0], Y: [0, 1, 0, 0], Z: [0, 0, 1, 0] },
    precision: [[1, 0, 0, 0], [0, 4, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]],
  },
  meNe: {},
  totalEV: 3,
  partyOrder: ['X', 'Y', 'Z'],
  partyClusters: { X: 0, Y: 1, Z: 2 },
  states: [],
  candidates: [cand('X', [1, 0, 0, 0]), cand('Y', [0, 1, 0, 0]), cand('Z', [0, 0, 1, 0])],
}
const thirdParty = [1, 0.3, 0.4, 0, 0, ...lp(-5, -1, -0.2)]   // own party Z; posterior prefers Y to X
const ownX = [1, 0, 1, 0, 0, ...lp(-0.1, -3, -5)]             // own party X, sitting on Y's mean
const engine = createEngine({ sigma: 0.35, byCD: { third: [thirdParty], own: [ownX] } }, meta)
const { X, Y } = engine.candByCode

describe('single race hybrid ballot', () => {
  it('sends a voter whose party is not running to the nearer party by pooled Mahalanobis distance', () => {
    expect(engine.headToHead(['third'], X, Y).winner).toBe('A')
  })
  it('keeps a voter whose party is running with that party, wherever they sit', () => {
    expect(engine.headToHead(['own'], X, Y).winner).toBe('A')
    expect(engine.headToHead(['own'], Y, X).winner).toBe('B')
  })
  it('moves only non-running voters under an opinion shift, recomputing distance on moved scores', () => {
    const shift = { opinionDelta: [-1, 1, 0, 0] }
    expect(engine.headToHead(['third'], X, Y, shift).winner).toBe('B')
    expect(engine.headToHead(['own'], X, Y, shift).winner).toBe('A')
  })
})
