export type Handhold = {
  leaderHand: 'LEFT' | 'RIGHT'
  followerHand: 'LEFT' | 'RIGHT'
  crossed: boolean
  wrap: string
  orientation: string
}

export type StateAttributes = {
  leaderSupportingFoot: string
  leaderFreeFoot: string
  followerSupportingFoot: string
  followerFreeFoot: string
  relativeOrientation: string
  embraceConfiguration: string
  handholds: Handhold[] | null
  walkingSystem: string
  relativeSlotPosition: string
  rotationDirection: string
  connectionDynamics: string
  momentum: string
  musicalCount: string
  timingPhase: string
  styleSpecific: Record<string, string>
}

export type DanceState = {
  id: string
  styleId: string
  timingProfileIds: string[]
  figureId: string
  name: string
  description: string
  terminal: boolean
  attributes: StateAttributes
}

export type DanceStyle = {
  id: string
  name: string
  description: string
  startStateId: string
  timingProfiles: Array<{ id: string; name: string; description: string; countLabels: string[]; phases: string[] }>
}

export type Figure = {
  id: string
  styleId: string
  familyId: string
  name: string
  aliases: string[]
  description: string
}

export type Transition = {
  id: string
  name: string
  styleId: string
  timingProfileId: string
  sourceStateId: string
  destinationStateId: string
  source: DanceState
  destination: DanceState
  figure: Figure
  kind: string
  executable: boolean
  entryConditions: Array<{ id: string; description: string; mandatory: boolean; resolved: boolean; stateAttributeRequirements: Record<string, unknown> }>
  leaderAction: { id: string; preparation: string; action: string }
  followerResponse: { id: string; expectedResponse: string }
  footworkSequence: { id: string; description: string; leaderWeightTransfer: string; followerWeightTransfer: string }
  timing: string
  difficulty: number
  floorSpace: string
  commonMistakes: string[]
  recoveryOptions: string[]
  verificationStatus: string
  sourceIds: string[]
}

export type TrailStep = { state: DanceState; transition?: Transition }

export type Compatibility = {
  status: 'COMPATIBLE' | 'INCOMPATIBLE' | 'INDETERMINATE'
  compatible: boolean
  reasonCodes: string[]
  explanations: string[]
  missingMandatoryStateAttributes: string[]
  unsatisfiedEntryConditions: string[]
  requiredPreparationTransitions: Array<{
    id: string
    name: string
    sourceStateId: string
    destinationStateId: string
  }>
}

export type TransitionOption = {
  transition: Transition
  compatibility: Compatibility
  available: boolean
  availabilityReasonCodes: string[]
}
