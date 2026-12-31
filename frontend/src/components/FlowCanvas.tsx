import { useEffect } from 'react'
import {
  Background,
  Controls,
  MiniMap,
  ReactFlow,
  ReactFlowProvider,
  useReactFlow,
  type Edge,
  type Node,
} from '@xyflow/react'
import '@xyflow/react/dist/style.css'

type FlowCanvasProps = {
  nodes: Node[]
  edges: Edge[]
  currentId: string
  layoutVersion: number
  onSelectNode: (id: string) => void
  onSelectEdge: (id: string) => void
}

function FlowViewport({ nodes, edges, currentId, layoutVersion, onSelectNode, onSelectEdge }: FlowCanvasProps) {
  const { fitView } = useReactFlow()
  useEffect(() => {
    if (nodes.length) void fitView({ padding: .18, duration: 180 })
  }, [fitView, nodes, layoutVersion])

  return <ReactFlow
    nodes={nodes}
    edges={edges}
    minZoom={.28}
    maxZoom={1.7}
    nodesConnectable={false}
    nodesDraggable={false}
    onNodeClick={(_, node) => onSelectNode(node.id)}
    onEdgeClick={(_, edge) => onSelectEdge(edge.id)}
    proOptions={{ hideAttribution: true }}
  >
    <Background color="#cbd2c8" gap={24} size={1} />
    <Controls showInteractive={false} position="bottom-left" />
    <MiniMap pannable zoomable nodeColor={(node) => node.id === currentId ? '#378875' : '#d5ddd5'} maskColor="rgba(245,247,242,.72)" />
  </ReactFlow>
}

export function FlowCanvas(props: FlowCanvasProps) {
  return <ReactFlowProvider><FlowViewport {...props} /></ReactFlowProvider>
}
