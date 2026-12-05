const labels = {
  PENDING: 'Queued', STARTED: 'Running', PROGRESS: 'Running', RETRY: 'Retrying',
  SUCCESS: 'Succeeded', FAILURE: 'Failed', REVOKED: 'Revoked', UNKNOWN: 'Unknown',
  UNAVAILABLE: 'Unavailable', COMPLETED: 'Completed', FAILED: 'Failed',
  pending: 'Pending review', confirmed: 'Confirmed', dismissed: 'Dismissed',
  active: 'Active', inactive: 'Inactive', received: 'Received', processing: 'Processing',
};

const successStates = new Set(['SUCCESS', 'COMPLETED', 'CONFIRMED', 'ACTIVE']);
const dangerStates = new Set(['FAILURE', 'FAILED', 'CRITICAL']);
const neutralStates = new Set(['DISMISSED', 'INACTIVE', 'REVOKED', 'UNAVAILABLE', 'UNKNOWN']);

export default function StatusBadge({ state = 'PENDING' }) {
  const normalized = String(state).toUpperCase();
  const tone = successStates.has(normalized)
    ? 'success'
    : dangerStates.has(normalized)
      ? 'danger'
      : neutralStates.has(normalized)
        ? 'neutral'
        : 'warning';
  return <span className={`status-badge status-badge--${tone}`}><span />{labels[state] || labels[normalized] || state}</span>;
}
