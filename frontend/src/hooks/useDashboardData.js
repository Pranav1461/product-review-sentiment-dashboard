import { useCallback, useEffect, useState } from 'react';
import { api } from '../services/api';

export function useSystemStatus() {
  const [health, setHealth] = useState(null);
  const [config, setConfig] = useState(null);
  const [connectionError, setConnectionError] = useState(null);
  const [loading, setLoading] = useState(true);

  const refreshSystem = useCallback(async () => {
    try {
      const [h, c] = await Promise.all([api.getHealth(), api.getConfig()]);
      setHealth(h);
      setConfig(c);
      setConnectionError(null);
    } catch (err) {
      setConnectionError(err.message || 'Backend unreachable');
      setHealth(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    refreshSystem();
  }, [refreshSystem]);

  return { health, config, connectionError, loading, refreshSystem };
}
