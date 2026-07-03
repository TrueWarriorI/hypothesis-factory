import { useEffect, useState, useMemo } from "react";
import ReactFlow, { Background, Controls, MarkerType } from "reactflow";
import "reactflow/dist/style.css";
import { getGraph } from "../api";

// Компонент визуализации графа связей. Узлы располагаются в три
// вертикальных слоя: документы слева, факты в центре, гипотезы справа.
//
// При большом объеме базы знаний список фактов может содержать сотни
// записей, что делает прямое отображение всех фактов нечитаемым:
// узлы накладываются друг на друга по вертикали. Поэтому в графе
// показываются только факты, действительно использованные хотя бы
// в одной гипотезе, поскольку именно они формируют содержательную
// связь между источником и выводом. Факты без ссылок из гипотез
// не добавляют полезной информации к графу обоснований.

const NODE_COLORS = {
  document: "#94a3b8",
  fact: "#60a5fa",
  hypothesis: "#34d399",
};

const NODE_LABELS = {
  document: "документ",
  fact: "факт",
  hypothesis: "гипотеза",
};

const LAYER_X = { document: 40, fact: 380, hypothesis: 720 };
const ROW_HEIGHT = 70;
const NODE_WIDTH = 240;

function filterRelevantFacts(graphData) {
  // собираем идентификаторы фактов, на которые ссылается хотя бы
  // одно ребро, ведущее к гипотезе, чтобы отсечь факты без связи
  // с выводами системы
  const factIdsUsedInHypotheses = new Set();
  for (const edge of graphData.edges) {
    if (edge.target.startsWith("hyp_")) {
      factIdsUsedInHypotheses.add(edge.source);
    }
  }

  const filteredNodes = graphData.nodes.filter(
    (node) => node.type !== "fact" || factIdsUsedInHypotheses.has(node.id)
  );
  const filteredNodeIds = new Set(filteredNodes.map((n) => n.id));

  const filteredEdges = graphData.edges.filter(
    (edge) => filteredNodeIds.has(edge.source) && filteredNodeIds.has(edge.target)
  );

  return { nodes: filteredNodes, edges: filteredEdges };
}

function buildFlowElements(graphData) {
  const { nodes, edges } = filterRelevantFacts(graphData);

  const nodesByType = { document: [], fact: [], hypothesis: [] };
  for (const node of nodes) {
    nodesByType[node.type]?.push(node);
  }

  const flowNodes = [];

  for (const [type, nodeList] of Object.entries(nodesByType)) {
    nodeList.forEach((node, index) => {
      flowNodes.push({
        id: node.id,
        position: { x: LAYER_X[type], y: index * ROW_HEIGHT + 30 },
        data: { label: node.label.length > 45 ? node.label.slice(0, 45) + "..." : node.label },
        style: {
          background: NODE_COLORS[type],
          color: "white",
          border: "none",
          borderRadius: 8,
          padding: 10,
          fontSize: 12,
          width: NODE_WIDTH,
          boxShadow: "0 1px 3px rgba(0,0,0,0.15)",
        },
      });
    });
  }

  const flowEdges = edges.map((edge, index) => ({
    id: `edge_${index}`,
    source: edge.source,
    target: edge.target,
    markerEnd: { type: MarkerType.ArrowClosed, color: "#cbd5e1" },
    style: { stroke: "#cbd5e1", strokeWidth: 1.5 },
  }));

  return { flowNodes, flowEdges, factsShown: nodesByType.fact.length };
}

export default function GraphView({ refreshKey }) {
  const [graphData, setGraphData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    let cancelled = false;

    async function loadGraph() {
      setLoading(true);
      setError(null);
      try {
        const data = await getGraph();
        if (!cancelled) {
          setGraphData(data);
        }
      } catch (err) {
        if (!cancelled) {
          setError(`Не удалось загрузить граф: ${err.message}`);
        }
      } finally {
        if (!cancelled) {
          setLoading(false);
        }
      }
    }

    loadGraph();

    return () => {
      cancelled = true;
    };
  }, [refreshKey]);

  const { flowNodes, flowEdges, factsShown, totalFacts } = useMemo(() => {
    if (!graphData) {
      return { flowNodes: [], flowEdges: [], factsShown: 0, totalFacts: 0 };
    }
    const totalFactsCount = graphData.nodes.filter((n) => n.type === "fact").length;
    const result = buildFlowElements(graphData);
    return { ...result, totalFacts: totalFactsCount };
  }, [graphData]);

  if (loading) {
    return (
      <div className="bg-white rounded-xl shadow-card text-sm text-slate-400 text-center py-8">
        Загрузка графа связей
      </div>
    );
  }

  if (error) {
    return (
      <div className="bg-red-50 border border-red-200 text-red-700 px-4 py-2 rounded-lg text-sm">
        {error}
      </div>
    );
  }

  if (!graphData || graphData.nodes.length === 0) {
    return (
      <div className="bg-white rounded-xl shadow-card text-sm text-slate-400 border border-dashed border-slate-300 p-8 text-center">
        Граф появится после загрузки документов и генерации гипотез
      </div>
    );
  }

  if (flowNodes.filter((n) => n.id.startsWith("hyp_")).length === 0) {
    return (
      <div className="bg-white rounded-xl shadow-card text-sm text-slate-400 border border-dashed border-slate-300 p-8 text-center">
        Граф отображает связи между документами, фактами и гипотезами.
        Сгенерируйте хотя бы одну гипотезу, чтобы увидеть связи.
      </div>
    );
  }

  // высота области рисования подстраивается под наибольшее число
  // узлов в одном из трех слоев, чтобы избежать как избыточной
  // пустоты при малом графе, так и обрезания при большом
  const maxNodesInLayer = Math.max(
    ...["document", "fact", "hypothesis"].map(
      (type) => flowNodes.filter((n) => n.style.background === NODE_COLORS[type]).length
    ),
    1
  );
  const canvasHeight = Math.min(Math.max(maxNodesInLayer * ROW_HEIGHT + 60, 300), 700);

  return (
    <div className="bg-white rounded-xl shadow-card p-4 space-y-3">
      <div className="flex items-center justify-between">
        <div className="flex gap-4 text-xs text-slate-500">
          <LegendItem color={NODE_COLORS.document} label={NODE_LABELS.document} />
          <LegendItem color={NODE_COLORS.fact} label={NODE_LABELS.fact} />
          <LegendItem color={NODE_COLORS.hypothesis} label={NODE_LABELS.hypothesis} />
        </div>
        {totalFacts > factsShown && (
          <span className="text-xs text-slate-400">
            показаны факты, использованные в гипотезах: {factsShown} из {totalFacts}
          </span>
        )}
      </div>

      <div style={{ height: canvasHeight }} className="border border-slate-100 rounded-lg">
        <ReactFlow
          nodes={flowNodes}
          edges={flowEdges}
          fitView
          minZoom={0.3}
          maxZoom={1.5}
          nodesDraggable={true}
          nodesConnectable={false}
          elementsSelectable={true}
        >
          <Background color="#f1f5f9" />
          <Controls />
        </ReactFlow>
      </div>
    </div>
  );
}

function LegendItem({ color, label }) {
  return (
    <div className="flex items-center gap-1.5">
      <span className="w-3 h-3 rounded-sm inline-block" style={{ backgroundColor: color }} />
      <span>{label}</span>
    </div>
  );
}
