const allowedSeverities = new Set(['critical', 'high', 'medium', 'low', 'info']);

export default function SeverityBadge({ severity }) {
  const value = String(severity || 'info').toLowerCase();
  const safeValue = allowedSeverities.has(value) ? value : 'info';
  return (
    <span className={`severity-label severity-label--${safeValue}`} aria-label={`${value} severity`}>
      {value}
    </span>
  );
}
