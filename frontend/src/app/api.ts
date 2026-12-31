const endpoint = import.meta.env.VITE_GRAPHQL_URL ?? 'http://localhost:8000/graphql'

export async function graphQuery<T>(query: string, variables?: Record<string, unknown>): Promise<T> {
  const response = await fetch(endpoint, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ query, variables }),
  })
  if (!response.ok) throw new Error(`Graph request failed (${response.status})`)
  const payload = await response.json() as { data?: T; errors?: Array<{ message: string }> }
  if (payload.errors?.length) throw new Error(payload.errors.map((error) => error.message).join('; '))
  if (!payload.data) throw new Error('The graph returned an empty response.')
  return payload.data
}

export const DANCES_QUERY = `query Dances {
  availableDances { id name description startStateId timingProfiles { id name description countLabels phases } }
}`

const STATE_FIELDS = `id styleId timingProfileIds figureId name description terminal
  attributes {
    leaderSupportingFoot leaderFreeFoot followerSupportingFoot followerFreeFoot
    relativeOrientation embraceConfiguration walkingSystem relativeSlotPosition rotationDirection
    connectionDynamics momentum musicalCount timingPhase styleSpecific
    handholds { leaderHand followerHand crossed wrap orientation }
  }`

export const STATES_QUERY = `query States($danceStyleId: String!) {
  states(danceStyleId: $danceStyleId) { ${STATE_FIELDS} }
}`

export const FIGURE_SEARCH_QUERY = `query SearchFigures($query: String!, $danceStyleId: String!) {
  searchFigures(query: $query, danceStyleId: $danceStyleId) { id styleId familyId name aliases description }
}`

export const TRANSITION_FIELDS = `id name styleId timingProfileId sourceStateId destinationStateId
  source { ${STATE_FIELDS} }
  destination { ${STATE_FIELDS} }
  figure { id styleId familyId name aliases description } kind executable
  entryConditions { id description mandatory resolved stateAttributeRequirements }
  leaderAction { id preparation action }
  followerResponse { id expectedResponse }
  footworkSequence { id description leaderWeightTransfer followerWeightTransfer }
  timing difficulty floorSpace commonMistakes
  recoveryOptions verificationStatus sourceIds`

export const OUTGOING_QUERY = `query Outgoing($stateId: String!) { outgoingTransitions(stateId: $stateId) { ${TRANSITION_FIELDS} } }`
export const INCOMING_QUERY = `query Incoming($stateId: String!) { incomingTransitions(stateId: $stateId) { ${TRANSITION_FIELDS} } }`

const COMPATIBILITY_FIELDS = `status compatible reasonCodes explanations missingMandatoryStateAttributes
  unsatisfiedEntryConditions requiredPreparationTransitions { id name sourceStateId destinationStateId }`
export const OPTIONS_QUERY = `query TransitionOptions($stateId: String!, $mode: String!) {
  transitionOptions(stateId: $stateId, mode: $mode) {
    available availabilityReasonCodes compatibility { ${COMPATIBILITY_FIELDS} }
    transition { ${TRANSITION_FIELDS} }
  }
}`
export const TRANSITION_COMPATIBILITY_QUERY = `query TransitionCompatibility($stateId: String!, $transitionId: String!, $mode: String!) {
  transitionCompatibility(stateId: $stateId, transitionId: $transitionId, mode: $mode) {
    available availabilityReasonCodes compatibility { ${COMPATIBILITY_FIELDS} }
  }
}`

export const STATUS_QUERY = `query Status { curriculumVerificationStatus { totalTransitions verified reviewed draft unverified } }`

