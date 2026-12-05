const colors = {
  critical: '#cf4c56', high: '#df8750', medium: '#d5a43b', low: '#4b9c7a',
  none: '#9aa7b7', unscored: '#c3cad3', completed: '#368f69', failed: '#ce535b',
  running: '#5576d1', pending: '#d2a242', info: '#8292a8',
};

export default function DistributionChart({ items, total, label = 'name' }) {
  if (total === 0) return <div className="chart-no-data">No records in this period.</div>;
  const maximum = Math.max(1, ...items.map((item) => item.count));
  return (
    <div className="distribution-chart" role="list">
      {items.map((item) => (
        <div className="distribution-row" role="listitem" key={item[label]}>
          <span className="distribution-name">{item[label]}</span>
          <span className="distribution-track"><span style={{ width: `${(item.count / maximum) * 100}%`, background: colors[item[label]] || '#6682d8' }} /></span>
          <strong>{item.count}</strong>
        </div>
      ))}
      <small className="chart-total">{total} total records</small>
    </div>
  );
}
