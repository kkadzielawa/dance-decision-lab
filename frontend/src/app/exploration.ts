import type { DanceState, TrailStep, Transition } from './types'

export function startTrail(state: DanceState): TrailStep[] {
  return [{ state }]
}

export function appendTransition(trail: TrailStep[], transition: Transition): TrailStep[] {
  const current = trail.at(-1)?.state
  if (!current || current.id !== transition.sourceStateId) return trail
  return [...trail, { state: transition.destination, transition }]
}

export function undoTrail(trail: TrailStep[]): TrailStep[] {
  return trail.length > 1 ? trail.slice(0, -1) : trail
}

export function rewindTrail(trail: TrailStep[], index: number): TrailStep[] {
  if (index < 0 || index >= trail.length) return trail
  return trail.slice(0, index + 1)
}
