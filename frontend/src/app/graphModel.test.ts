import { describe, expect, it } from 'vitest'
import type { Edge, Node } from '@xyflow/react'
import { isVerifiedRecommendation, layoutGraph } from './graphModel'

const nodes: Node[] = ['a', 'b', 'c'].map((id) => ({ id, position: { x: 0, y: 0 }, data: { label: id } }))
const edges: Edge[] = [{ id: 'ab', source: 'a', target: 'b', data: {} }, { id: 'bc', source: 'b', target: 'c', data: {} }, { id: 'ca', source: 'c', target: 'a', data: {} }]

describe('graph layout', () => {
  it('assigns every state a deterministic position through a cycle', () => {
    const first = layoutGraph(nodes, edges, 'a')
    const second = layoutGraph(nodes, edges, 'a')
    expect(first.map((node) => node.position)).toEqual(second.map((node) => node.position))
    expect(first.every((node) => Number.isFinite(node.position.x) && Number.isFinite(node.position.y))).toBe(true)
  })

  it('keeps a disconnected state visible', () => {
    const disconnected = [...nodes, { id: 'd', position: { x: 0, y: 0 }, data: { label: 'd' } }]
    expect(layoutGraph(disconnected, edges, 'a')).toHaveLength(4)
  })
})

describe('recommendation verification', () => {
  it('requires both an executable transition and verified curriculum status', () => {
    expect(isVerifiedRecommendation({ executable: true, verificationStatus: 'VERIFIED' })).toBe(true)
    expect(isVerifiedRecommendation({ executable: true, verificationStatus: 'DRAFT' })).toBe(false)
    expect(isVerifiedRecommendation({ executable: false, verificationStatus: 'VERIFIED' })).toBe(false)
  })
})
