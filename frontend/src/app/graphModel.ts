import type { Edge, Node } from '@xyflow/react'

export function layoutGraph(nodes: Node[], edges: Edge[], rootId: string): Node[] {
  const adjacency = new Map<string, Set<string>>()
  for (const node of nodes) adjacency.set(node.id, new Set())
  for (const edge of edges) {
    adjacency.get(edge.source)?.add(edge.target)
    adjacency.get(edge.target)?.add(edge.source)
  }
  const depth = new Map<string, number>(nodes.some((node) => node.id === rootId) ? [[rootId, 0]] : [])
  const queue = [...depth.keys()]
  for (let cursor = 0; cursor < queue.length; cursor += 1) {
    const current = queue[cursor]
    for (const next of adjacency.get(current) ?? []) {
      if (depth.has(next)) continue
      depth.set(next, (depth.get(current) ?? 0) + 1)
      queue.push(next)
    }
  }
  const buckets = new Map<number, Node[]>()
  for (const node of nodes) {
    const layer = depth.get(node.id) ?? (depth.size + 1)
    const group = buckets.get(layer) ?? []
    group.push(node)
    buckets.set(layer, group)
  }
  const positions = new Map<string, { x: number; y: number }>()
  for (const [layer, group] of buckets) {
    group.sort((a, b) => String(a.data.label).localeCompare(String(b.data.label)))
    group.forEach((node, index) => positions.set(node.id, {
      x: 78 + layer * 245,
      y: 76 + index * 132 - Math.max(0, group.length - 1) * 44,
    }))
  }
  return nodes.map((node) => ({ ...node, position: positions.get(node.id) ?? node.position }))
}

export function isVerifiedRecommendation(transition: { executable: boolean; verificationStatus: string }) {
  return transition.executable && transition.verificationStatus === 'VERIFIED'
}
