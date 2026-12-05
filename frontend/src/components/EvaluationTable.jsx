import StatusBadge from './StatusBadge.jsx';
import RiskIndicator from './RiskIndicator.jsx';

export default function EvaluationTable({ evaluations, onSelect }) {
  if (!evaluations?.length) return <p className="table-empty-copy">No evaluations match this view.</p>;
  return (
    <div className="table-scroll">
      <table className="data-table">
        <caption className="sr-only">Persisted evaluations with risk scores and finding counts</caption>
        <thead><tr><th>Call</th><th>Status</th><th>Risk score</th><th>Violations</th><th>Started</th><th /></tr></thead>
        <tbody>{evaluations.map((evaluation) => (
          <tr key={evaluation.id}>
            <td><code className="id-code">{evaluation.external_call_id}</code></td>
            <td><StatusBadge state={evaluation.evaluation_status} /></td>
            <td><RiskIndicator score={evaluation.risk_score} level={evaluation.risk_level} compact /></td>
            <td>{evaluation.violation_count}</td>
            <td>{evaluation.started_at ? new Date(evaluation.started_at).toLocaleString() : '—'}</td>
            <td><button className="text-button" onClick={() => onSelect?.(evaluation.id)}>Details</button></td>
          </tr>
        ))}</tbody>
      </table>
    </div>
  );
}
