import Icon from './Icon.jsx';

export default function EmptyState({ title, description, compact = false }) {
  return (
    <div className={`empty-state ${compact ? 'empty-state--compact' : ''}`}>
      <div className="empty-icon"><Icon name="search" size={20} /></div>
      <strong>{title}</strong>
      <p>{description}</p>
    </div>
  );
}
