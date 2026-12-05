function formatPercent(value) {
  return typeof value === 'number' ? `${Math.round(value * 100)}%` : '—';
}

function RuleCard({ rule, index }) {
  const isKeyword = rule?.type === 'keyword' && Array.isArray(rule.terms);
  const isRegex = rule?.type === 'regex' && typeof rule.pattern === 'string';
  return (
    <article className="policy-rule-card">
      <div className="policy-rule-heading">
        <div><span className="policy-rule-index">Rule {index + 1}</span><strong>{rule.id || 'Unnamed rule'}</strong></div>
        <span className="policy-rule-type">{rule.type || 'unknown type'}</span>
      </div>
      {isKeyword && <>
        <p className="policy-rule-label">Matched phrases</p>
        <div className="policy-term-list">{rule.terms.map((term, termIndex) => <code key={`${term}-${termIndex}`}>{term}</code>)}</div>
        <p className="policy-rule-meta">{rule.case_sensitive ? 'Case-sensitive' : 'Case-insensitive'} · {rule.whole_word ? 'Whole word' : 'Substring'} matching</p>
      </>}
      {isRegex && <>
        <p className="policy-rule-label">Pattern</p><code className="policy-pattern">{rule.pattern}</code>
        {rule.flags?.length > 0 && <p className="policy-rule-meta">Flags: {rule.flags.join(', ')}</p>}
      </>}
      {!isKeyword && !isRegex && <pre className="policy-definition policy-definition--compact">{JSON.stringify(rule, null, 2)}</pre>}
      <div className="policy-rule-footer"><span>Confidence {formatPercent(rule.confidence)}</span>{rule.explanation && <span>{rule.explanation}</span>}</div>
    </article>
  );
}

export default function PolicyRuleSummary({ definition }) {
  const rules = Array.isArray(definition?.rules) ? definition.rules : [];
  if (!rules.length) {
    return <div className="policy-rules-empty">This policy version has no configured matching rules.</div>;
  }
  return (
    <section className="policy-rules" aria-label="Policy matching rules">
      <div className="policy-rules-heading"><div><h3>Matching configuration</h3><p>{definition.format || 'Unversioned definition'} · {rules.length} rule{rules.length === 1 ? '' : 's'}</p></div></div>
      <div className="policy-rule-list">{rules.map((rule, index) => <RuleCard key={rule.id || index} rule={rule} index={index} />)}</div>
    </section>
  );
}
