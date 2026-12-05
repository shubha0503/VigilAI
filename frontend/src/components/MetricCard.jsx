import Icon from './Icon.jsx';

export default function MetricCard({ label, value, icon, tone = 'blue', note, loading = false }) {
  return (
    <article className="metric-card">
      <div className={`metric-icon metric-icon--${tone}`}><Icon name={icon} size={18} /></div>
      <span className="metric-label">{label}</span>
      <strong className="metric-value">{loading ? '—' : value ?? '—'}</strong>
      <span className="metric-note"><span className="metric-note-dot" />{note}</span>
    </article>
  );
}
