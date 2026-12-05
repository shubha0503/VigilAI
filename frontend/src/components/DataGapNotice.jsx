import Icon from './Icon.jsx';

export default function DataGapNotice({ children }) {
  return <div className="data-gap-notice"><Icon name="clock" size={17} /><p>{children}</p></div>;
}
