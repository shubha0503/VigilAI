export default function RiskIndicator({ score, level, compact = false }) {
  const numericScore = typeof score === 'number' ? score : Number(score);
  if (!Number.isFinite(numericScore) || score == null) {
    return <span className="risk-indicator-unscored">Not scored</span>;
  }
  const normalizedLevel = String(level || 'none').toLowerCase();
  return (
    <div className={`risk-indicator ${compact ? 'risk-indicator--compact' : ''} risk-indicator--${normalizedLevel}`}>
      <span className="risk-indicator-heading">
        <strong>{numericScore.toFixed(2)}</strong>
        <span>{normalizedLevel}</span>
      </span>
      {!compact && <>
        <div className="risk-indicator-track" role="meter" aria-label="Risk score" aria-valuemin="0" aria-valuemax="100" aria-valuenow={numericScore}>
          <span style={{ width: `${numericScore}%` }} />
        </div>
        <small>Backend-calculated score out of 100</small>
      </>}
    </div>
  );
}
