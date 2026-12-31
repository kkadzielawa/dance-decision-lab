import { describe, expect, it } from 'vitest'
import { appendTransition, rewindTrail, startTrail, undoTrail } from './exploration'
import type { DanceState, Transition } from './types'

const state = (id: string): DanceState => ({
  id,
  styleId: 'argentine-tango',
  timingProfileIds: ['tango-social'],
  figureId: 'neutral',
  name: id,
  description: '',
  terminal: false,
  attributes: {
    leaderSupportingFoot: 'LEFT',
    leaderFreeFoot: 'RIGHT',
    followerSupportingFoot: 'RIGHT',
    followerFreeFoot: 'LEFT',
    relativeOrientation: 'facing',
    embraceConfiguration: 'close',
    handholds: [],
    walkingSystem: 'parallel',
    relativeSlotPosition: 'center',
    rotationDirection: 'none',
    connectionDynamics: 'neutral',
    momentum: 'settled',
    musicalCount: 'flexible',
    timingPhase: 'grounded',
    styleSpecific: {},
  },
})

const transition = (sourceId: string, destinationId: string): Transition => ({
  id: `${sourceId}-${destinationId}`,
  name: `${sourceId} to ${destinationId}`,
  styleId: 'argentine-tango',
  timingProfileId: 'tango-social',
  sourceStateId: sourceId,
  destinationStateId: destinationId,
  source: state(sourceId),
  destination: state(destinationId),
  figure: { id: 'neutral', styleId: 'argentine-tango', familyId: 'walk', name: 'Walk', aliases: [], description: '' },
  kind: 'COMPLETE_FIGURE',
  executable: true,
  entryConditions: [],
  leaderAction: { id: 'leader', preparation: '', action: '' },
  followerResponse: { id: 'follower', expectedResponse: '' },
  footworkSequence: { id: 'feet', description: '', leaderWeightTransfer: 'LEFT->LEFT', followerWeightTransfer: 'RIGHT->RIGHT' },
  timing: '',
  difficulty: 1,
  floorSpace: '',
  commonMistakes: [],
  recoveryOptions: [],
  verificationStatus: 'DRAFT',
  sourceIds: [],
})

describe('exploration trail state', () => {
  it('adds only transitions that start at the current state', () => {
    const start = state('start')
    const valid = transition('start', 'middle')
    const trail = appendTransition(startTrail(start), valid)
    expect(trail.map((step) => step.state.id)).toEqual(['start', 'middle'])
    expect(appendTransition(trail, transition('other', 'end'))).toBe(trail)
  })

  it('undo and breadcrumb rewind preserve a connected path', () => {
    const first = transition('start', 'middle')
    const second = transition('middle', 'end')
    const trail = appendTransition(appendTransition(startTrail(state('start')), first), second)
    expect(undoTrail(trail).map((step) => step.state.id)).toEqual(['start', 'middle'])
    expect(rewindTrail(trail, 0).map((step) => step.state.id)).toEqual(['start'])
    expect(undoTrail(startTrail(state('start'))).map((step) => step.state.id)).toEqual(['start'])
  })

  it('changing to a different dance start begins a fresh trail', () => {
    const prior = appendTransition(startTrail(state('tango')), transition('tango', 'tango-walk'))
    const switched = startTrail({ ...state('salsa'), styleId: 'salsa-on1', timingProfileIds: ['salsa-on1-count'] })
    expect(prior).toHaveLength(2)
    expect(switched.map((step) => step.state.id)).toEqual(['salsa'])
  })
})
