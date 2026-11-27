import {
  AlertCircle,
  CheckCircle2,
  Eye,
  EyeOff,
  KeyRound,
  Loader2,
  Lock,
  RefreshCw,
  Save,
  ShieldCheck,
  Trash2,
  TriangleAlert,
} from 'lucide-react';
import { useCallback, useEffect, useState } from 'react';
import { api } from '../services/api';

const DEFAULT_MODELS = {
  gemini: 'gemini-4-hydrogen',
  anthropic: 'claude-3-5-haiku-latest',
  openai: 'gpt-4o-mini',
};

const PROVIDER_NAMES = {
  gemini: 'Google Gemini',
  anthropic: 'Anthropic Claude',
  openai: 'OpenAI',
};

export function SettingsPage({ health, config, connectionError, onConfigUpdated }) {
  const [provider, setProvider] = useState(config?.ai_provider || 'gemini');
  const [model, setModel] = useState(config?.ai_model || DEFAULT_MODELS.gemini);
  const [apiKey, setApiKey] = useState('');
  const [showTypedKey, setShowTypedKey] = useState(false);
  const [editingKey, setEditingKey] = useState(false);

  const [fetchedModels, setFetchedModels] = useState([]);
  const [fetchingModels, setFetchingModels] = useState(false);
  const [modelFetchError, setModelFetchError] = useState(null);
  const [customModelMode, setCustomModelMode] = useState(false);

  const [saving, setSaving] = useState(false);
  const [feedback, setFeedback] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    if (!config) return;
    setProvider(config.ai_provider || 'gemini');
    setModel(config.ai_model || DEFAULT_MODELS[config.ai_provider || 'gemini']);
  }, [config]);

  const providerDefaults = config?.provider_defaults || DEFAULT_MODELS;
  const isProviderKeySaved = Boolean(config?.configured_providers?.[provider]);
  const showKeyInput = !isProviderKeySaved || editingKey;

  const handleFetchModels = useCallback(
    async (targetProvider = provider, overrideKey = null) => {
      const keyToSend = overrideKey !== null ? overrideKey : apiKey.trim() || null;
      if (!keyToSend && !config?.configured_providers?.[targetProvider]) {
        setModelFetchError(
          `Add your ${PROVIDER_NAMES[targetProvider] || targetProvider} API key first to load its available models.`
        );
        return;
      }

      setFetchingModels(true);
      setModelFetchError(null);
      try {
        const res = await api.fetchModels({
          ai_provider: targetProvider,
          api_key: keyToSend,
        });
        const list = res.models || [];
        setFetchedModels(list);
        if (list.length > 0) {
          setCustomModelMode(false);
          setModel((current) => {
            if (list.some((m) => m.id === current)) return current;
            return list[0].id;
          });
        }
      } catch (err) {
        setModelFetchError(err.message || 'Could not fetch models from the provider.');
      } finally {
        setFetchingModels(false);
      }
    },
    [apiKey, config, provider]
  );

  // Automatically fetch live models when a saved key is already configured for the active provider
  useEffect(() => {
    if (isProviderKeySaved && fetchedModels.length === 0 && !fetchingModels && !modelFetchError) {
      handleFetchModels(provider, null);
    }
  }, [isProviderKeySaved, provider, fetchedModels.length, fetchingModels, modelFetchError, handleFetchModels]);

  const handleProviderChange = (nextProvider) => {
    setProvider(nextProvider);
    setModel(providerDefaults[nextProvider] || DEFAULT_MODELS[nextProvider] || '');
    setApiKey('');
    setShowTypedKey(false);
    setEditingKey(false);
    setFetchedModels([]);
    setModelFetchError(null);
    setCustomModelMode(false);
    setError(null);
    setFeedback(null);
  };

  const handleSave = async (e) => {
    e.preventDefault();
    setError(null);
    setFeedback(null);

    if (showKeyInput && !apiKey.trim()) {
      setError(`Please paste your ${PROVIDER_NAMES[provider] || provider} API key first.`);
      return;
    }

    setSaving(true);
    try {
      await api.updateCredentials({
        ai_provider: provider,
        ai_model: model.trim() || null,
        api_key: apiKey.trim() || null,
      });
      setApiKey('');
      setShowTypedKey(false);
      setEditingKey(false);
      setFeedback('Saved! Your API key is stored safely and hidden, and your selected model is active.');
      onConfigUpdated?.();
    } catch (err) {
      setError(err.message || 'Could not save your settings.');
    } finally {
      setSaving(false);
    }
  };

  const handleClearKey = async () => {
    setSaving(true);
    setError(null);
    setFeedback(null);
    try {
      await api.clearCredentials(provider);
      setApiKey('');
      setShowTypedKey(false);
      setEditingKey(false);
      setFetchedModels([]);
      setModelFetchError(null);
      setFeedback('API key removed.');
      onConfigUpdated?.();
    } catch (err) {
      setError(err.message || 'Could not remove the API key.');
    } finally {
      setSaving(false);
    }
  };

  const selectedModelMeta = fetchedModels.find((m) => m.id === model);

  const rows = [
    {
      label: 'Service Connection',
      value: connectionError
        ? `Offline (${connectionError})`
        : health?.status === 'healthy'
          ? 'Connected & running smoothly'
          : 'Running in limited mode',
    },
    {
      label: 'Saved Review Storage',
      value: health?.database === 'connected' ? 'Ready (reviews stay saved)' : 'Unavailable',
    },
    {
      label: 'Selected AI Provider',
      value: PROVIDER_NAMES[config?.ai_provider] || config?.ai_provider || '—',
    },
    {
      label: 'Active Model',
      value: config?.ai_model || '—',
      mono: true,
    },
    {
      label: 'API Key Status',
      value: config?.ai_configured
        ? 'Saved & hidden safely'
        : 'Not added yet — paste your key above',
    },
    {
      label: 'Upload Limits',
      value: config
        ? `Up to ${config.max_batch_reviews} reviews per batch · ${config.max_csv_size_mb} MB max CSV`
        : '—',
    },
    {
      label: 'Version',
      value: config?.app_version || health?.version || '—',
      mono: true,
    },
  ];

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '20px' }}>
      <section className="panel" aria-labelledby="settings-key-title">
        <div className="panel-header">
          <div>
            <h2 id="settings-key-title" className="panel-title">
              <KeyRound size={16} aria-hidden="true" style={{ verticalAlign: '-3px', marginRight: '6px' }} />
              AI Provider, API Key & Model Selection
            </h2>
            <p className="panel-subtitle">
              {config?.byok_only
                ? 'Private session mode: add your own free or paid API key. Your key stays isolated to your session and is never shared with other visitors.'
                : 'Add your free or paid API key, fetch every model available on your key, and switch models anytime.'}
            </p>
          </div>
          {config?.ai_configured ? (
            <span className="status-pill ok">
              <CheckCircle2 size={14} aria-hidden="true" />
              <span>Ready to use</span>
            </span>
          ) : (
            <span className="status-pill warn">
              <TriangleAlert size={14} aria-hidden="true" />
              <span>Needs API key</span>
            </span>
          )}
        </div>

        <form className="form-stack" onSubmit={handleSave} noValidate>
          <div className="field">
            <label htmlFor="settings-provider">AI Service</label>
            <select
              id="settings-provider"
              className="select"
              value={provider}
              onChange={(e) => handleProviderChange(e.target.value)}
            >
              <option value="gemini">Google Gemini</option>
              <option value="anthropic">Anthropic Claude</option>
              <option value="openai">OpenAI</option>
            </select>
          </div>

          <div className="field">
            <label htmlFor="settings-api-key">
              {PROVIDER_NAMES[provider] || provider} API Key
            </label>

            {!showKeyInput ? (
              <div
                style={{
                  display: 'flex',
                  flexWrap: 'wrap',
                  alignItems: 'center',
                  justifyContent: 'space-between',
                  gap: '10px',
                  padding: '10px 14px',
                  border: '1px solid var(--pos-border)',
                  background: 'var(--pos-bg)',
                  borderRadius: '8px',
                }}
              >
                <div style={{ display: 'flex', alignItems: 'center', gap: '8px', color: 'var(--pos-ink)' }}>
                  <Lock size={15} aria-hidden="true" />
                  <span className="mono" style={{ letterSpacing: '0.12em', fontWeight: 600 }}>
                    ••••••••••••••••••••••••
                  </span>
                  <span style={{ fontSize: '12.5px', fontWeight: 500 }}>Saved & hidden</span>
                </div>

                <div style={{ display: 'flex', gap: '8px' }}>
                  <button
                    type="button"
                    className="btn btn-sm"
                    disabled={saving}
                    onClick={() => {
                      setEditingKey(true);
                      setApiKey('');
                      setFeedback(null);
                      setError(null);
                    }}
                  >
                    Change Key
                  </button>
                  <button
                    type="button"
                    className="btn btn-sm btn-danger-ghost"
                    disabled={saving}
                    onClick={handleClearKey}
                  >
                    <Trash2 size={13} aria-hidden="true" />
                    <span>Remove</span>
                  </button>
                </div>
              </div>
            ) : (
              <>
                <span className="field-hint">
                  Paste your key below. You can fetch available models right away, and the key will hide as soon as you
                  save.
                </span>
                <div style={{ display: 'flex', gap: '8px', alignItems: 'center', flexWrap: 'wrap' }}>
                  <input
                    id="settings-api-key"
                    type={showTypedKey ? 'text' : 'password'}
                    className="input mono"
                    style={{ flex: '1 1 260px' }}
                    value={apiKey}
                    autoComplete="off"
                    spellCheck={false}
                    placeholder={`Paste your ${PROVIDER_NAMES[provider] || provider} key here...`}
                    onChange={(e) => setApiKey(e.target.value)}
                  />
                  <button
                    type="button"
                    className="btn"
                    aria-pressed={showTypedKey}
                    aria-label={showTypedKey ? 'Hide typed API key' : 'Show typed API key'}
                    onClick={() => setShowTypedKey((v) => !v)}
                  >
                    {showTypedKey ? <EyeOff size={15} aria-hidden="true" /> : <Eye size={15} aria-hidden="true" />}
                    <span>{showTypedKey ? 'Hide' : 'Show'}</span>
                  </button>
                  {isProviderKeySaved && (
                    <button
                      type="button"
                      className="btn"
                      onClick={() => {
                        setEditingKey(false);
                        setApiKey('');
                        setShowTypedKey(false);
                      }}
                    >
                      Cancel
                    </button>
                  )}
                </div>
              </>
            )}
          </div>

          {/* Model Selection & Live Fetch Section */}
          <div className="field">
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '10px', flexWrap: 'wrap' }}>
              <label htmlFor="settings-model-select">Model</label>
              <div style={{ display: 'flex', gap: '8px', alignItems: 'center' }}>
                {fetchedModels.length > 0 && (
                  <button
                    type="button"
                    className="btn btn-sm"
                    onClick={() => setCustomModelMode((v) => !v)}
                  >
                    {customModelMode ? 'Pick from fetched list' : 'Type model manually'}
                  </button>
                )}
                <button
                  type="button"
                  className="btn btn-sm"
                  disabled={fetchingModels || (!apiKey.trim() && !isProviderKeySaved)}
                  onClick={() => handleFetchModels(provider, apiKey.trim() || null)}
                >
                  {fetchingModels ? (
                    <>
                      <Loader2 size={13} aria-hidden="true" />
                      <span>Fetching models...</span>
                    </>
                  ) : (
                    <>
                      <RefreshCw size={13} aria-hidden="true" />
                      <span>Fetch All Models</span>
                    </>
                  )}
                </button>
              </div>
            </div>

            {fetchedModels.length > 0 && !customModelMode ? (
              <>
                <span className="field-hint">
                  Loaded <strong className="tabular-nums">{fetchedModels.length}</strong> models from{' '}
                  {PROVIDER_NAMES[provider] || provider}. Pick any model supported by your key (for example a Flash or
                  Lite model for free tiers).
                </span>
                <select
                  id="settings-model-select"
                  className="select mono"
                  value={fetchedModels.some((m) => m.id === model) ? model : ''}
                  onChange={(e) => setModel(e.target.value)}
                >
                  {!fetchedModels.some((m) => m.id === model) && (
                    <option value="">Select a fetched model (current: {model})</option>
                  )}
                  {fetchedModels.map((m) => (
                    <option key={m.id} value={m.id}>
                      {m.display_name && m.display_name !== m.id
                        ? `${m.display_name} (${m.id})`
                        : m.id}
                    </option>
                  ))}
                </select>
                {selectedModelMeta?.description && (
                  <span className="field-hint">{selectedModelMeta.description}</span>
                )}
              </>
            ) : (
              <>
                <span className="field-hint">
                  Click <strong>Fetch All Models</strong> to load every model your key can use, or type a model ID
                  below.
                </span>
                <input
                  id="settings-model-select"
                  type="text"
                  className="input mono"
                  value={model}
                  placeholder={providerDefaults[provider] || ''}
                  onChange={(e) => setModel(e.target.value)}
                />
              </>
            )}

            {modelFetchError && (
              <div className="error-text" role="alert">
                <AlertCircle size={13} aria-hidden="true" />
                <span>{modelFetchError}</span>
              </div>
            )}
          </div>

          {error && (
            <div className="alert alert-error" role="alert">
              <AlertCircle size={16} aria-hidden="true" style={{ flexShrink: 0, marginTop: '2px' }} />
              <div>{error}</div>
            </div>
          )}

          {feedback && (
            <div className="alert alert-info" role="status">
              <CheckCircle2 size={16} aria-hidden="true" style={{ flexShrink: 0, marginTop: '2px' }} />
              <div>{feedback}</div>
            </div>
          )}

          <div>
            <button type="submit" className="btn btn-primary" disabled={saving}>
              {saving ? (
                <>
                  <Loader2 size={15} aria-hidden="true" />
                  <span>Saving...</span>
                </>
              ) : (
                <>
                  <Save size={15} aria-hidden="true" />
                  <span>{showKeyInput ? 'Save & Hide Key' : 'Save Model & Settings'}</span>
                </>
              )}
            </button>
          </div>
        </form>
      </section>

      <section className="panel" aria-labelledby="settings-status-title">
        <div className="panel-header">
          <div>
            <h2 id="settings-status-title" className="panel-title">
              System Status
            </h2>
            <p className="panel-subtitle">A quick look at your workspace setup</p>
          </div>
        </div>

        <div tabIndex={0} role="region" aria-label="Workspace settings summary" className="table-wrapper">
          <table className="data-table" style={{ minInlineSize: '420px' }}>
            <caption>Current workspace configuration</caption>
            <tbody>
              {rows.map((row) => (
                <tr key={row.label}>
                  <th scope="row" style={{ width: '36%', fontWeight: 600, color: 'var(--ink-secondary)' }}>
                    {row.label}
                  </th>
                  <td className={row.mono ? 'mono' : ''}>{row.value}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section className="panel" aria-labelledby="settings-security-title">
        <div className="panel-header">
          <div>
            <h2 id="settings-security-title" className="panel-title">
              <ShieldCheck size={16} aria-hidden="true" style={{ verticalAlign: '-3px', marginRight: '6px' }} />
              How Your Key Is Protected
            </h2>
            <p className="panel-subtitle">Your credentials stay private on your server</p>
          </div>
        </div>

        <ul
          style={{
            margin: 0,
            paddingInlineStart: '20px',
            display: 'flex',
            flexDirection: 'column',
            gap: '8px',
            color: 'var(--ink-secondary)',
          }}
        >
          <li>As soon as you save, your key is cleared from the browser and never shown on screen again.</li>
          <li>
            Keys are stored only on your backend server and are never saved in browser storage or alongside your
            reviews.
          </li>
        </ul>
      </section>
    </div>
  );
}
