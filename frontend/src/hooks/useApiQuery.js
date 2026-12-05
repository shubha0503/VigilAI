import { useCallback, useEffect, useState } from 'react';

export function useApiQuery(loader, refreshKey) {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let current = true;
    setData(null);
    setLoading(true);
    setError('');
    loader()
      .then((result) => { if (current) setData(result); })
      .catch((reason) => {
        if (current) setError(reason?.message || 'The requested data could not be loaded.');
      })
      .finally(() => { if (current) setLoading(false); });
    return () => { current = false; };
  }, [loader, refreshKey, attempt]);

  const retry = useCallback(() => setAttempt((value) => value + 1), []);
  return { data, loading, error, retry };
}
