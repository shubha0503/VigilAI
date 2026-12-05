import EmptyState from './EmptyState.jsx';

const colors = {
  critical: '#c74652', high: '#d97732', medium: '#c08a19', low: '#31805b',
  none: '#9aa7b7', unscored: '#c3cad3', completed: '#31805b', succeeded: '#31805b',
  failed: '#c74652', failure: '#c74652', running: '#4d6ecb', started: '#4d6ecb',
  pending: '#c08a19', queued: '#c08a19', info: '#4774b8', received: '#4774b8',
  dismissed: '#77869a', confirmed: '#31805b',
};

export default function DistributionChart({ items, total, label = 'name', emptyDescription }) {
  if (total === 0 || !items?.length) {
    return (
      <EmptyState
        compact
        title={total === 0 ? 'No persisted data' : 'No breakdown available'}
        description={emptyDescription || (total === 0
          ? 'There are no records to visualize for this period.'
          : 'The API returned no category breakdown for the available records.')}
      />
    );
  }
  const maximum = Math.max(1, ...items.map((item) => item.count));
  return (
    <div className="distribution-chart" role="list" aria-label="Distribution chart">
      {items.map((item) => (
        <div className="distribution-row" role="listitem" key={item[label]}>
          <span className="distribution-name">{item[label]}</span>
          <span className="distribution-track" title={`${item.count} ${item[label]}`}>
            <span style={{ width: `${(item.count / maximum) * 100}%`, background: colors[String(item[label]).toLowerCase()] || '#4d6ecb' }} />
          </span>
          <strong aria-label={`${item.count} records`}>{item.count.toLocaleString()}</strong>
        </div>
      ))}
      <small className="chart-total">{total.toLocaleString()} total records</small>
    </div>
  );
}
