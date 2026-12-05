import Icon from './Icon.jsx';

export default function SearchField({ label, value, onChange, placeholder, className = '' }) {
  return (
    <label className={`search-field ${className}`.trim()}>
      <Icon name="search" size={16} />
      <span className="sr-only">{label}</span>
      <input value={value} onChange={(event) => onChange(event.target.value)} placeholder={placeholder} />
    </label>
  );
}
