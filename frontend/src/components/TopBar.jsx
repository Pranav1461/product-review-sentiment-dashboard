import { CheckCircle2, Menu, RefreshCw, Settings, Sparkles, WifiOff } from 'lucide-react';

const PROVIDER_SHORT = {
  gemini: 'Gemini',
  anthropic: 'Claude',
  openai: 'OpenAI',
};

export function TopBar({
  title,
  health,
  connectionError,
  onOpenMobileNav,
  onOpenSettings,
  onRefresh,
  isRefreshing = false,
}) {
  const serviceOk = Boolean(health && health.status === 'healthy');
  const aiOk = Boolean(health && health.ai_configured);
  const providerLabel = PROVIDER_SHORT[health?.ai_provider] || health?.ai_provider || 'AI';

  return (
    <header className="topbar">
      <div className="topbar-left">
        <button
          type="button"
          className="menu-trigger"
          onClick={onOpenMobileNav}
          aria-label="Open navigation menu"
        >
          <Menu size={18} aria-hidden="true" />
        </button>
        <h1 className="page-heading">{title}</h1>
      </div>

      <div className="topbar-right">
        {connectionError ? (
          <span className="status-pill error" title={connectionError}>
            <WifiOff size={13} aria-hidden="true" />
            <span>Service Offline</span>
          </span>
        ) : (
          <span className={`status-pill ${serviceOk ? 'ok' : 'warn'}`}>
            <CheckCircle2 size={13} aria-hidden="true" />
            <span>{serviceOk ? 'Online' : 'Limited Mode'}</span>
          </span>
        )}

        {health && (
          <button
            type="button"
            className={`status-pill ${aiOk ? 'ok' : 'warn'}`}
            style={{ cursor: 'pointer' }}
            onClick={onOpenSettings}
            title={
              aiOk
                ? `Using ${providerLabel} (${health.ai_model}) — Click to open Settings`
                : 'Click to add your AI key in Settings'
            }
          >
            <Sparkles size={13} aria-hidden="true" />
            <span>{aiOk ? `${providerLabel} Ready` : 'Add AI Key'}</span>
          </button>
        )}

        <button
          type="button"
          className="btn btn-sm"
          onClick={onOpenSettings}
          aria-label="Open settings"
        >
          <Settings size={13} aria-hidden="true" />
          <span>Settings</span>
        </button>

        <button
          type="button"
          className="btn btn-sm"
          onClick={onRefresh}
          disabled={isRefreshing}
          aria-label="Refresh dashboard"
        >
          <RefreshCw size={13} aria-hidden="true" />
          <span>Refresh</span>
        </button>
      </div>
    </header>
  );
}
