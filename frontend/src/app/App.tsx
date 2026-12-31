import { useEffect, useMemo, useState } from 'react'
import type { Edge, Node } from '@xyflow/react'
import { FlowCanvas } from '../components/FlowCanvas'
import { DANCES_QUERY, FIGURE_SEARCH_QUERY, INCOMING_QUERY, OPTIONS_QUERY, STATES_QUERY, STATUS_QUERY, TRANSITION_COMPATIBILITY_QUERY, graphQuery } from './api'
import { appendTransition, rewindTrail, startTrail, undoTrail } from './exploration'
import type { Compatibility, DanceState, DanceStyle, Figure, TrailStep, Transition, TransitionOption } from './types'
import { isVerifiedRecommendation, layoutGraph } from './graphModel'

type NodesResult = { states: DanceState[] }
type TransitionResult = { incomingTransitions?: Transition[] }
type TransitionOptionsResult = { transitionOptions: TransitionOption[] }
function titleCase(value: string) {
  return value.replaceAll('_', ' ').replaceAll('-', ' ')
}

function statusLabel(value: string) {
  return value === 'VERIFIED' ? 'Verified' : value === 'REVIEWED' ? 'Reviewed' : value === 'UNVERIFIED' ? 'Unverified' : 'Draft'
}

export default function App() {
  const [dances, setDances] = useState<DanceStyle[]>([])
  const [selectedDanceId, setSelectedDanceId] = useState('')
  const [states, setStates] = useState<DanceState[]>([])
  const [currentId, setCurrentId] = useState('')
  const [trail, setTrail] = useState<TrailStep[]>([])
  const [outgoingOptions, setOutgoingOptions] = useState<TransitionOption[]>([])
  const [incoming, setIncoming] = useState<Transition[]>([])
  const [nextOptions, setNextOptions] = useState<TransitionOption[]>([])
  const [expandedTransitions, setExpandedTransitions] = useState<Transition[]>([])
  const [selectedTransition, setSelectedTransition] = useState<Transition | null>(null)
  const [selectedCompatibility, setSelectedCompatibility] = useState<Compatibility | null>(null)
  const [detailOriginStateId, setDetailOriginStateId] = useState('')
  const [mode, setMode] = useState<'DRAFT' | 'VERIFIED'>('DRAFT')
  const [search, setSearch] = useState('')
  const [figureMatches, setFigureMatches] = useState<Figure[]>([])
  const [loadingDances, setLoadingDances] = useState(true)
  const [loadingStates, setLoadingStates] = useState(false)
  const [loadingTransitions, setLoadingTransitions] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [status, setStatus] = useState<{ totalTransitions: number; verified: number; draft: number } | null>(null)
  const [layoutVersion, setLayoutVersion] = useState(0)

  const dance = dances.find((item) => item.id === selectedDanceId)
  const current = states.find((item) => item.id === currentId) ?? trail.at(-1)?.state
  const visibleOutgoingOptions = mode === 'VERIFIED'
    ? outgoingOptions.filter((option) => option.available)
    : outgoingOptions
  const detailTransitionAvailable = Boolean(
    selectedTransition && selectedCompatibility?.status === 'COMPATIBLE'
    && selectedCompatibility.unsatisfiedEntryConditions.length === 0
    && selectedTransition.executable
    && current?.id === selectedTransition.sourceStateId
    && (mode === 'DRAFT' || selectedTransition.verificationStatus === 'VERIFIED'),
  )

  useEffect(() => {
    let alive = true
    Promise.all([
      graphQuery<{ availableDances: DanceStyle[] }>(DANCES_QUERY),
      graphQuery<{ curriculumVerificationStatus: { totalTransitions: number; verified: number; draft: number } }>(STATUS_QUERY),
    ]).then(([result, statusResult]) => {
      if (!alive) return
      setDances(result.availableDances)
      const initialDance = result.availableDances[0]
      if (initialDance) {
        setSelectedDanceId(initialDance.id)
      }
      setStatus(statusResult.curriculumVerificationStatus)
    }).catch((reason: unknown) => {
      if (alive) setError(reason instanceof Error ? reason.message : 'Unable to connect to the dance graph.')
    }).finally(() => { if (alive) setLoadingDances(false) })
    return () => { alive = false }
  }, [])

  useEffect(() => {
    if (!selectedDanceId) return
    let alive = true
    setLoadingStates(true)
    setError('')
    graphQuery<NodesResult>(STATES_QUERY, { danceStyleId: selectedDanceId }).then((result) => {
      if (!alive) return
      setStates(result.states)
      const selectedDance = dances.find((item) => item.id === selectedDanceId)
      const valid = result.states.some((item) => item.id === currentId)
      const startId = selectedDance?.startStateId ?? result.states[0]?.id ?? ''
      const first = result.states.find((item) => item.id === (valid ? currentId : startId))
      if (first) {
        setCurrentId(first.id)
        setTrail(startTrail(first))
      }
    }).catch((reason: unknown) => {
      if (alive) setError(reason instanceof Error ? reason.message : 'Unable to load dance states.')
    }).finally(() => { if (alive) setLoadingStates(false) })
    return () => { alive = false }
  }, [selectedDanceId, dances])

  useEffect(() => {
    if (!currentId || !selectedDanceId) return
    let alive = true
    setLoadingTransitions(true)
    setOutgoingOptions([])
    setIncoming([])
    Promise.all([
      graphQuery<TransitionOptionsResult>(OPTIONS_QUERY, { stateId: currentId, mode }),
      graphQuery<TransitionResult>(INCOMING_QUERY, { stateId: currentId }),
    ]).then(([optionsResult, inResult]) => {
      if (!alive) return
      const options = optionsResult.transitionOptions ?? []
      const out = options.map((option) => option.transition)
      const inc = inResult.incomingTransitions ?? []
      setOutgoingOptions(options)
      setIncoming(inc)
      setExpandedTransitions((prior) => {
        const merged = new Map(prior.map((item) => [item.id, item]))
        for (const item of [...out, ...inc]) merged.set(item.id, item)
        return [...merged.values()]
      })
    }).catch((reason: unknown) => {
      if (alive) setError(reason instanceof Error ? reason.message : 'Unable to expand this part of the graph.')
    }).finally(() => { if (alive) setLoadingTransitions(false) })
    return () => { alive = false }
  }, [currentId, selectedDanceId, mode])

  useEffect(() => {
    if (!selectedTransition || !detailOriginStateId) {
      setSelectedCompatibility(null)
      return
    }
    let alive = true
    graphQuery<{ transitionCompatibility: { compatibility: Compatibility } | null }>(
      TRANSITION_COMPATIBILITY_QUERY,
      { stateId: detailOriginStateId, transitionId: selectedTransition.id, mode },
    ).then((result) => {
      if (alive) setSelectedCompatibility(result.transitionCompatibility?.compatibility ?? null)
    }).catch(() => {
      if (alive) setSelectedCompatibility(null)
    })
    return () => { alive = false }
  }, [selectedTransition?.id, detailOriginStateId, mode])

  useEffect(() => {
    if (!selectedTransition) { setNextOptions([]); return }
    let alive = true
    graphQuery<TransitionOptionsResult>(OPTIONS_QUERY, {
      stateId: selectedTransition.destinationStateId,
      mode,
    }).then((result) => {
      if (alive) setNextOptions(result.transitionOptions ?? [])
    }).catch(() => {
      if (alive) setNextOptions([])
    })
    return () => { alive = false }
  }, [selectedTransition?.id, selectedTransition?.destinationStateId, mode])

  useEffect(() => {
    const query = search.trim()
    if (!query || !selectedDanceId) { setFigureMatches([]); return }
    let alive = true
    const timer = window.setTimeout(() => {
      graphQuery<{ searchFigures: Figure[] }>(FIGURE_SEARCH_QUERY, { query, danceStyleId: selectedDanceId })
        .then((result) => { if (alive) setFigureMatches(result.searchFigures) })
        .catch(() => { if (alive) setFigureMatches([]) })
    }, 140)
    return () => { alive = false; window.clearTimeout(timer) }
  }, [search, selectedDanceId])

  const known = useMemo(() => {
    const map = new Map(states.map((item) => [item.id, item]))
    for (const transition of expandedTransitions) {
      map.set(transition.source.id, transition.source)
      map.set(transition.destination.id, transition.destination)
    }
    return map
  }, [states, expandedTransitions])

  const graphNodes = useMemo<Node[]>(() => {
    const ids = new Set<string>()
    for (const item of expandedTransitions) { ids.add(item.sourceStateId); ids.add(item.destinationStateId) }
    if (current) ids.add(current.id)
    for (const step of trail) ids.add(step.state.id)
    const values: Node[] = [...ids].filter((id) => known.has(id)).map((id) => {
      const state = known.get(id)!
      return { id, position: { x: 0, y: 0 }, data: { label: state.name }, className: id === current?.id ? 'flow-state flow-state-current' : 'flow-state' }
    })
    const edges: Edge[] = expandedTransitions.map((item) => ({ id: item.id, source: item.sourceStateId, target: item.destinationStateId,
      label: item.name, className: item.verificationStatus === 'VERIFIED' ? 'flow-edge-verified' : 'flow-edge-draft',
      animated: item.verificationStatus === 'VERIFIED',
      style: { stroke: item.verificationStatus === 'VERIFIED' ? '#43816f' : '#c78c53', strokeWidth: 1.7 },
      labelStyle: { fill: '#5c665f', fontSize: 10 }, labelBgStyle: { fill: '#f8f9f6', fillOpacity: .96 },
    }))
    return layoutGraph(values, edges, current?.id ?? '')
  }, [expandedTransitions, current, known, trail, layoutVersion])

  const graphEdges = useMemo<Edge[]>(() => expandedTransitions.map((item) => ({
    id: item.id, source: item.sourceStateId, target: item.destinationStateId, label: item.name,
    className: item.verificationStatus === 'VERIFIED' ? 'flow-edge-verified' : 'flow-edge-draft',
    animated: item.verificationStatus === 'VERIFIED',
    style: { stroke: item.verificationStatus === 'VERIFIED' ? '#43816f' : '#c78c53', strokeWidth: 1.7 },
    labelStyle: { fill: '#5c665f', fontSize: 10 }, labelBgStyle: { fill: '#f8f9f6', fillOpacity: .96 },
  })), [expandedTransitions])

  function changeDance(nextId: string) {
    if (nextId === selectedDanceId) {
      reset()
      return
    }
    setSelectedDanceId(nextId)
    setStates([])
    setCurrentId('')
    setTrail([])
    setOutgoingOptions([]); setIncoming([]); setNextOptions([]); setExpandedTransitions([]); setSelectedTransition(null)
    setSelectedCompatibility(null); setDetailOriginStateId('')
    setSearch(''); setNotice('Dance changed. Exploration reset to its neutral start state.')
  }

  function reset() {
    const start = states.find((item) => item.id === dance?.startStateId)
    if (!start) return
    setCurrentId(start.id); setTrail(startTrail(start)); setSelectedTransition(null); setNotice('Returned to the neutral start state.')
    setSelectedCompatibility(null); setDetailOriginStateId('')
  }

  function choose(transition: Transition) {
    if (transition.sourceStateId !== current?.id) return
    const option = outgoingOptions.find((item) => item.transition.id === transition.id)
    if (!option?.available) return
    setCurrentId(transition.destination.id)
    setTrail((prior) => appendTransition(prior, transition))
    setSelectedTransition(transition)
    setDetailOriginStateId(transition.sourceStateId)
    setSelectedCompatibility(option.compatibility)
    setNotice(transition.verificationStatus === 'VERIFIED' ? 'Transition added to your combination.' : 'Draft transition added to exploration. Instructor review is still needed.')
  }

  function jumpToState(state: DanceState) {
    setCurrentId(state.id); setTrail(startTrail(state)); setSelectedTransition(null); setSelectedCompatibility(null); setDetailOriginStateId(''); setSearch('')
  }

  function showTransition(transition: Transition) {
    setSelectedTransition(transition)
    setDetailOriginStateId(current?.id ?? '')
  }

  function undo() {
    if (trail.length < 2) return
    const next = undoTrail(trail)
    if (next === trail) return
    const previous = next.at(-1)
    setTrail(next)
    setCurrentId(previous?.state.id ?? '')
    setSelectedTransition(previous?.transition ?? null)
    setDetailOriginStateId(previous?.transition?.sourceStateId ?? '')
    setNotice('Undid the last transition.')
  }

  function autoLayout() {
    setLayoutVersion((prior) => prior + 1)
    setNotice('The movement graph has been laid out from the current state.')
  }

  const handholdText = current?.attributes.handholds === null
    ? 'Handhold topology unknown'
    : current?.attributes.handholds.length
      ? current.attributes.handholds.map((hold) => `${hold.leaderHand} ↔ ${hold.followerHand}${hold.crossed ? ' · crossed' : ''}${hold.wrap !== 'none' ? ` · ${titleCase(hold.wrap)}` : ''}`).join(' / ')
      : 'No joined handhold recorded'
  const stateMatches = search.trim() ? states.filter((item) => item.name.toLowerCase().includes(search.trim().toLowerCase())) : []

  return <div className="app-shell">
    <aside className="sidebar">
      <div className="brand-lockup"><div className="brand-mark"><span>↗</span></div><div><strong>Dance Decision Lab</strong><small>PARTNER MOVEMENT GRAPH</small></div></div>
      <div className="nav-caption">WORKSPACE</div>
      <div className="side-nav"><div className="side-nav-link active"><span className="nav-icon">◉</span><span>Movement explorer</span><span className="nav-count">01</span></div><div className="side-nav-link muted"><span className="nav-icon">⌘</span><span>Curriculum graph</span><span className="coming-soon">PHASE 1</span></div></div>
      <div className="sidebar-rule" />
      <div className="nav-caption">DANCE STYLES</div>
      <div className="dance-list">{dances.map((item, index) => <button className={`dance-choice ${selectedDanceId === item.id ? 'selected' : ''}`} key={item.id} onClick={() => changeDance(item.id)} aria-pressed={selectedDanceId === item.id}><span className={`dance-marker marker-${index}`} /><span>{item.name}</span>{selectedDanceId === item.id && <span className="choice-check">✓</span>}</button>)}</div>
      <div className="sidebar-bottom"><div className="connection-indicator"><span className="connection-dot" /> GRAPH CONNECTED</div><span>CURRICULUM · DRAFT</span><span>PHASE 1 · LOCAL BUILD</span></div>
    </aside>
    <main className="main-area">
      <header className="topbar"><div className="breadcrumb-top"><span>LAB</span><b>/</b><strong>Movement explorer</strong></div><div className="top-meta"><span className={`mode-indicator ${mode.toLowerCase()}`}>{mode === 'DRAFT' ? 'Draft exploration' : 'Verified mode'}</span><span className="status-count">{status ? `${status.verified} verified · ${status.draft} draft transitions` : 'Loading curriculum status'}</span><div className="user-mark">DL</div></div></header>
      <div className="page-wrap">
        <section className="page-intro"><div><div className="eyebrow"><span className="eyebrow-line" /> PARTNER DANCE · DECISION PRACTICE</div><h1>Explore the movement.</h1><p className="intro-copy">Start with a physical state, follow the connection, and build a combination one transition at a time.</p></div><div className="intro-stamp"><span className="stamp-icon">↗</span><span>LEADER’S<br />VIEWPOINT</span></div></section>
        <section className="toolbar panel-surface">
          <label className="dance-select-wrap"><span className="toolbar-caption">DANCE STYLE</span><select aria-label="Dance style" value={selectedDanceId} onChange={(event) => changeDance(event.target.value)} disabled={loadingDances}>{dances.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}</select></label>
          <div className="toolbar-divider" />
          <div className="search-wrap"><span className="search-icon">⌕</span><input aria-label="Search states and figures" placeholder="Search states or figures" value={search} onChange={(event) => setSearch(event.target.value)} /><kbd>⌘ K</kbd>
            {search.trim() && <div className="search-results">{stateMatches.slice(0, 5).map((item) => <button key={item.id} onClick={() => jumpToState(item)}><span className="result-symbol">◉</span><span><strong>{item.name}</strong><small>STATE</small></span></button>)}{figureMatches.slice(0, 5).map((item) => { const candidate = states.find((state) => state.figureId === item.id); return <button key={item.id} onClick={() => candidate && jumpToState(candidate)} disabled={!candidate}><span className="result-symbol">↗</span><span><strong>{item.name}</strong><small>FIGURE {candidate ? `· ${candidate.name}` : ''}</small></span></button> })}{!stateMatches.length && !figureMatches.length && <div className="search-empty">No matching states or figures</div>}</div>}
          </div>
          <div className="mode-switch" role="group" aria-label="Exploration mode"><button aria-pressed={mode === 'DRAFT'} onClick={() => setMode('DRAFT')}>Draft exploration</button><button aria-pressed={mode === 'VERIFIED'} onClick={() => setMode('VERIFIED')}>Verified mode</button></div>
          <div className="toolbar-actions"><span className="phase-tag">01 / EXPLORE</span><button className="undo-button" onClick={undo} disabled={trail.length < 2} aria-label="Undo last transition">↶ Undo</button><button className="reset-button" onClick={reset} disabled={!current}><span>↺</span> Reset</button></div>
        </section>
        <div className={`mode-note ${mode.toLowerCase()}`} role="note">{mode === 'DRAFT' ? 'Draft exploration is not instructor approved. Tango pivot-preparation and collection phases, and Salsa cross-body preparation, are not recorded in this seed.' : `Verified mode excludes Draft transitions. ${status?.verified ?? 0} of ${status?.totalTransitions ?? 0} transitions are Verified.`}</div>
        {error && <div className="error-banner" role="alert"><span>!</span><div><strong>Graph connection needed</strong><p>{error}</p></div></div>}
        {notice && <div className="notice-banner" role="status"><span className="notice-dot" />{notice}<button onClick={() => setNotice('')} aria-label="Dismiss message">×</button></div>}
        <div className="content-grid">
          <section className="left-column">
            <section className="card current-card">
              <div className="card-heading"><div><span className="card-eyebrow">CURRENT STATE</span><span className="live-chip"><i /> NOW</span></div><span className="card-index">01</span></div>
              {loadingDances || loadingStates || !current ? <div className="loading-state">Loading movement state…</div> : <>
                <div className="state-identity"><div className="state-symbol">◎</div><div><h2>{current.name}</h2><span>{titleCase(current.attributes.relativeOrientation)} · {titleCase(current.attributes.walkingSystem)} system</span></div></div>
                <p className="state-copy">{current.description}</p>
                <div className="state-mini-grid"><div><span>LEADER WEIGHT</span><strong>{titleCase(current.attributes.leaderSupportingFoot)} <i>·</i> {titleCase(current.attributes.leaderFreeFoot)} free</strong></div><div><span>FOLLOWER WEIGHT</span><strong>{titleCase(current.attributes.followerSupportingFoot)} <i>·</i> {titleCase(current.attributes.followerFreeFoot)} free</strong></div></div>
                <div className="state-details"><div><span>HANDHOLD TOPOLOGY</span><strong>{handholdText}</strong></div><div><span>CONNECTION</span><strong>{titleCase(current.attributes.embraceConfiguration)} · {titleCase(current.attributes.connectionDynamics)}</strong></div><div><span>MOVEMENT + SPACE</span><strong>{titleCase(current.attributes.relativeSlotPosition)} <i>·</i> {titleCase(current.attributes.rotationDirection)} rotation <i>·</i> {titleCase(current.attributes.momentum)} momentum</strong></div><div><span>MUSICAL PHASE</span><strong>{titleCase(current.attributes.musicalCount)} <i>·</i> {titleCase(current.attributes.timingPhase)}</strong></div><div><span>STYLE DETAILS</span><strong>{Object.entries(current.attributes.styleSpecific).map(([key, value]) => `${titleCase(key)}: ${titleCase(value)}`).join(' · ')}</strong></div></div>
              </>}
            </section>
            <section className="card trail-card"><div className="card-heading"><div><span className="card-eyebrow">YOUR COMBINATION</span><span className="trail-length">{trail.length} {trail.length === 1 ? 'state' : 'states'}</span></div><button className="icon-button" aria-label="Reset combination" onClick={reset}>↺</button></div>
              {trail.length ? <div className="trail-list">{trail.map((step, index) => <div className={`trail-row ${index === trail.length - 1 ? 'trail-current' : ''}`} key={`${step.state.id}-${index}`}><span className="trail-marker">{index === trail.length - 1 ? '●' : '✓'}</span>{index > 0 && <span className="trail-connector" />}{index > 0 && <span className="trail-via">{step.transition?.name ?? 'Graph state'}</span>}<button onClick={() => { setTrail(rewindTrail(trail, index)); setCurrentId(step.state.id); setSelectedTransition(step.transition ?? null); setDetailOriginStateId(step.transition?.sourceStateId ?? '') }}>{step.state.name}</button><span className="trail-step-number">{String(index + 1).padStart(2, '0')}</span></div>)}</div> : <div className="empty-note">Choose a start state to begin a combination.</div>}
            </section>
            <section className="card incoming-card"><div className="card-heading"><div><span className="card-eyebrow">INCOMING TRANSITIONS</span></div><span className="count-chip">{incoming.length}</span></div>{loadingTransitions && !incoming.length ? <div className="loading-line" /> : incoming.length ? <div className="incoming-list">{incoming.map((item) => <button className="incoming-row" key={item.id} onClick={() => showTransition(item)}><span className="incoming-arrow">↙</span><span className="incoming-name">{item.name}<small>FROM {item.source.name}</small></span><span className={`status-mini ${item.verificationStatus.toLowerCase()}`}>{statusLabel(item.verificationStatus)}</span></button>)}</div> : <div className="empty-note">This state has no recorded incoming transitions.</div>}</section>
          </section>
          <section className="card graph-card"><div className="graph-heading"><div><span className="card-eyebrow">MOVEMENT GRAPH</span><h2>Follow the connection</h2><p>Explore one local neighborhood at a time.</p></div><div className="graph-tools"><span className="graph-key"><i /> VERIFIED</span><span className="graph-key draft"><i /> DRAFT</span><button className="layout-button" onClick={autoLayout} aria-label="Auto layout graph">✦ <span>Auto layout</span></button></div></div>
            <div className="flow-canvas" data-testid="movement-graph">{graphNodes.length ? <FlowCanvas nodes={graphNodes} edges={graphEdges} currentId={current?.id ?? ''} layoutVersion={layoutVersion} onSelectNode={(id) => { const state = known.get(id); if (state) jumpToState(state) }} onSelectEdge={(id) => { const found = expandedTransitions.find((item) => item.id === id); if (found) showTransition(found) }} /> : <div className="graph-empty">{loadingStates ? 'Loading state graph…' : 'Choose a dance state to expand the graph.'}</div>}</div>
            <div className="graph-footer"><span><b>{graphNodes.length}</b> visible states</span><span><b>{graphEdges.length}</b> transitions in this neighborhood</span><span className="graph-tip">Select a node to inspect its connections</span></div>
          </section>
          <section className="right-column">
            <section className="card outgoing-card"><div className="card-heading"><div><span className="card-eyebrow">OUTGOING TRANSITIONS</span><span className="outgoing-subtitle">{mode === 'DRAFT' ? 'Draft exploration · structurally compatible only' : 'Verified mode · verified transitions only'}</span></div><span className="count-chip accent">{visibleOutgoingOptions.length}</span></div>
              {loadingTransitions && !visibleOutgoingOptions.length ? <div className="loading-options"><i /><i /><i /></div> : visibleOutgoingOptions.length ? <div className="option-list">{visibleOutgoingOptions.map((option, index) => { const item = option.transition; return <article className={`option-card ${selectedTransition?.id === item.id ? 'option-selected' : ''}`} key={item.id}><button className="option-open" onClick={() => showTransition(item)}><span className="option-number">{String(index + 1).padStart(2, '0')}</span><span className="option-main"><strong>{item.name}</strong><small>{item.figure.name} <i>·</i> {item.kind.replaceAll('_', ' ').toLowerCase()}</small></span><span className={`verification-badge ${item.verificationStatus.toLowerCase()}`}>{statusLabel(item.verificationStatus)}</span></button><button className="continue-button" disabled={!option.available} onClick={() => choose(item)}>{option.available ? isVerifiedRecommendation(item) ? 'Continue' : 'Explore draft' : 'Unavailable'} <span>→</span></button></article> })}</div> : <div className="empty-next"><span>◌</span><strong>{mode === 'VERIFIED' ? 'No verified transitions are available' : 'No outgoing transitions here yet'}</strong><p>{mode === 'VERIFIED' ? `${status?.draft ?? 0} transitions are Draft and are excluded from verified exploration.` : 'Reset to a neutral state or choose another state from the graph.'}</p>{mode === 'DRAFT' && <button onClick={reset}>Return to neutral <span>↺</span></button>}</div>}
            </section>
            {selectedTransition && <section className="card instruction-card"><div className="instruction-head"><div><span className="card-eyebrow">TRANSITION DETAIL</span><h3>{selectedTransition.name}</h3></div><button className="close-detail" onClick={() => setSelectedTransition(null)} aria-label="Close transition detail">×</button></div>
              <div className="detail-status-row"><span className={`verification-badge ${selectedTransition.verificationStatus.toLowerCase()}`}>{statusLabel(selectedTransition.verificationStatus)}</span><span className={`compatibility-badge ${selectedCompatibility?.status.toLowerCase() ?? 'indeterminate'}`}>{selectedCompatibility?.status === 'COMPATIBLE' ? 'Compatible' : selectedCompatibility?.status === 'INCOMPATIBLE' ? 'Incompatible' : 'Compatibility indeterminate'}</span><span className="kind-label">{titleCase(selectedTransition.kind)}</span><span className="difficulty-label">LEVEL {selectedTransition.difficulty}</span></div>
              {selectedTransition.verificationStatus !== 'VERIFIED' && <div className="draft-callout"><span>◷</span><p><strong>Instructor review needed.</strong> This transition is Draft and is not instructor approved.</p></div>}
              <div className="detail-state"><span>STARTING PHYSICAL STATE · {selectedTransition.figure.name}</span><strong>{selectedTransition.source.name}</strong><small>Leader supports {titleCase(selectedTransition.source.attributes.leaderSupportingFoot)} · follower supports {titleCase(selectedTransition.source.attributes.followerSupportingFoot)} · {selectedTransition.source.attributes.handholds?.length ? `${selectedTransition.source.attributes.handholds.length} recorded handhold(s)` : selectedTransition.source.attributes.handholds === null ? 'handhold topology unknown' : 'no joined handhold recorded'} · {titleCase(selectedTransition.source.attributes.relativeOrientation)} · {titleCase(selectedTransition.source.attributes.connectionDynamics)} · {titleCase(selectedTransition.source.attributes.relativeSlotPosition)}</small></div>
              <div className="instruction-block"><span className="instruction-label"><i className="leader-dot" /> LEADER PREPARATION + ACTION</span><p>{selectedTransition.leaderAction.preparation} {selectedTransition.leaderAction.action}</p></div>
              <div className="instruction-block"><span className="instruction-label"><i className="follower-dot" /> EXPECTED FOLLOWER RESPONSE</span><p>{selectedTransition.followerResponse.expectedResponse}</p></div>
              <div className="instruction-block"><span className="instruction-label"><i className="timing-dot" /> TIMING + FOOTWORK</span><p>{selectedTransition.timing}</p><small>{selectedTransition.footworkSequence.description}</small><small>Leader transfer: {selectedTransition.footworkSequence.leaderWeightTransfer} · follower transfer: {selectedTransition.footworkSequence.followerWeightTransfer}</small></div>
              <div className="detail-endpoint"><span>{selectedTransition.source.name}</span><b>→</b><strong>{selectedTransition.destination.name}</strong></div>
              <div className="detail-state result-state"><span>RESULTING PHYSICAL STATE</span><strong>{selectedTransition.destination.name}</strong><small>Leader supports {titleCase(selectedTransition.destination.attributes.leaderSupportingFoot)} · follower supports {titleCase(selectedTransition.destination.attributes.followerSupportingFoot)} · {titleCase(selectedTransition.destination.attributes.relativeOrientation)} · {titleCase(selectedTransition.destination.attributes.connectionDynamics)}</small></div>
              <section className="compatibility-panel"><div className="card-heading"><span className="card-eyebrow">COMPATIBILITY EXPLANATION</span></div>{selectedCompatibility ? <><ul>{selectedCompatibility.explanations.map((reason, index) => <li key={`${selectedCompatibility.reasonCodes[index] ?? 'reason'}-${index}`}>{reason}</li>)}</ul>{selectedCompatibility.missingMandatoryStateAttributes.length > 0 && <p><strong>Unknown or missing:</strong> {selectedCompatibility.missingMandatoryStateAttributes.join(', ')}</p>}{selectedCompatibility.unsatisfiedEntryConditions.length > 0 && <p><strong>Unsatisfied conditions:</strong> {selectedCompatibility.unsatisfiedEntryConditions.join(', ')}</p>}{selectedCompatibility.requiredPreparationTransitions.length > 0 && <p><strong>Recorded preparation:</strong> {selectedCompatibility.requiredPreparationTransitions.map((item) => item.name).join(' → ')}</p>}</> : <p>Compatibility is being checked against the selected starting state.</p>}</section>
              <section className="next-options"><span className="card-eyebrow">COMPATIBLE NEXT TRANSITIONS</span>{nextOptions.some((option) => option.available) ? <ul>{nextOptions.filter((option) => option.available).map((option) => <li key={option.transition.id}>{option.transition.name} <span>{statusLabel(option.transition.verificationStatus)}</span></li>)}</ul> : <p>{mode === 'VERIFIED' ? 'No verified next transitions are available.' : 'No structurally compatible next transitions are recorded.'}</p>}</section>
              <button className="detail-continue" disabled={!detailTransitionAvailable} onClick={() => choose(selectedTransition)}>{detailTransitionAvailable ? 'Continue from this state' : selectedCompatibility?.status === 'INCOMPATIBLE' ? 'Transition cannot continue here' : mode === 'VERIFIED' ? 'Unavailable in verified mode' : 'Transition is not confirmed'} <span>→</span></button>
            </section>}
            <section className="card learn-card"><div className="learn-icon">✳</div><div><span className="card-eyebrow">HOW TO USE THIS LAB</span><p>Dance states describe physical connection and weight. Each arrow records one specific entry and exit.</p></div></section>
          </section>
        </div>
        <footer className="page-footer"><span>Dance Decision Lab <b>·</b> Phase 1</span><span>Movement curriculum is draft material and has not been professionally validated.</span><span>LOCAL GRAPH <i /></span></footer>
      </div>
    </main>
  </div>
}
