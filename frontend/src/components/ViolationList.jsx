import StatusBadge from './StatusBadge.jsx';

export default function ViolationList({ violations, onSelect }) {
  if (!violations?.length) return <p className="table-empty-copy">No violations match this view.</p>;
  return (
    <div className="table-scroll">
      <table className="data-table">
        <thead><tr><th>Policy</th><th>Severity</th><th>Evidence</th><th>Confidence</th><th>Review</th><th /></tr></thead>
        <tbody>{violations.map((violation) => (
          <tr key={violation.id}>
            <td><strong className="table-primary">{violation.policy_name}</strong><small className="table-sub">{violation.policy_code} · v{violation.policy_version}</small></td>
            <td><span className={`severity-label severity-label--${violation.severity}`}>{violation.severity}</span></td>
            <td className="evidence-cell">“{violation.evidence_text}”</td>
            <td>{violation.confidence_score == null ? '—' : `${Math.round(violation.confidence_score * 100)}%`}</td>
            <td><StatusBadge state={violation.review_status} /></td>
            <td><button className="text-button" onClick={() => onSelect?.(violation)}>View</button></td>
          </tr>
        ))}</tbody>
      </table>
    </div>
  );
}
