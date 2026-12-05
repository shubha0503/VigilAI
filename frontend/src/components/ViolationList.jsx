import StatusBadge from './StatusBadge.jsx';
import SeverityBadge from './SeverityBadge.jsx';

export default function ViolationList({ violations, onSelect }) {
  if (!violations?.length) return <p className="table-empty-copy">No violations match this view.</p>;
  return (
    <div className="table-scroll">
      <table className="data-table">
        <caption className="sr-only">Persisted policy violations with severity, evidence, confidence, and review status</caption>
        <thead><tr><th>Policy</th><th>Severity</th><th>Evidence</th><th>Confidence</th><th>Review</th><th /></tr></thead>
        <tbody>{violations.map((violation) => (
          <tr key={violation.id}>
            <td><strong className="table-primary">{violation.policy_name}</strong><small className="table-sub">{violation.policy_code} · v{violation.policy_version}</small></td>
            <td><SeverityBadge severity={violation.severity} /></td>
            <td className="evidence-cell"><mark>{violation.evidence_text}</mark></td>
            <td>{violation.confidence_score == null ? '—' : `${Math.round(violation.confidence_score * 100)}%`}</td>
            <td><StatusBadge state={violation.review_status} /></td>
            <td><button className="text-button" onClick={() => onSelect?.(violation)}>View</button></td>
          </tr>
        ))}</tbody>
      </table>
    </div>
  );
}
