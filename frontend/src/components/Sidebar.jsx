import {
  Activity,
  BarChart3,
  FileSpreadsheet,
  History,
  LayoutDashboard,
  Layers,
  MessageSquarePlus,
  Search,
  Settings,
  X,
} from 'lucide-react';
import { useEffect, useRef } from 'react';

export const NAV_ITEMS = [
  { id: 'overview', label: 'Overview', icon: LayoutDashboard, group: 'Dashboard' },
  { id: 'analyze', label: 'Check a Review', icon: MessageSquarePlus, group: 'Add Reviews' },
  { id: 'bulk', label: 'Import & Bulk', icon: FileSpreadsheet, group: 'Add Reviews' },
  { id: 'explorer', label: 'All Reviews', icon: Search, group: 'Insights' },
  { id: 'analytics', label: 'Trends & Charts', icon: BarChart3, group: 'Insights' },
  { id: 'aspects', label: 'Topics & Aspects', icon: Layers, group: 'Insights' },
  { id: 'history', label: 'Past Uploads', icon: History, group: 'Workspace' },
  { id: 'settings', label: 'Settings', icon: Settings, group: 'Workspace' },
];

const PROVIDER_LABELS = {
  gemini: 'Google Gemini',
  anthropic: 'Anthropic Claude',
  openai: 'OpenAI',
};

function NavList({ activePage, onSelect }) {
  const groups = ['Dashboard', 'Add Reviews', 'Insights', 'Workspace'];

  return (
    <nav aria-label="Main navigation">
      {groups.map((group) => {
        const items = NAV_ITEMS.filter((item) => item.group === group);
        return (
          <div key={group}>
            <div className="nav-section-label">{group}</div>
            <ul className="nav-list">
              {items.map((item) => {
                const Icon = item.icon;
                const isActive = activePage === item.id;
                return (
                  <li key={item.id}>
                    <button
                      type="button"
                      className="nav-btn"
                      aria-current={isActive ? 'page' : undefined}
                      onClick={() => onSelect(item.id)}
                    >
                      <Icon size={16} aria-hidden="true" />
                      <span>{item.label}</span>
                    </button>
                  </li>
                );
              })}
            </ul>
          </div>
        );
      })}
    </nav>
  );
}

export function Sidebar({ activePage, onNavigate, mobileOpen, onCloseMobile, health }) {
  const drawerRef = useRef(null);

  useEffect(() => {
    const dialog = drawerRef.current;
    if (!dialog) return;

    if (mobileOpen && !dialog.open) {
      dialog.showModal();
    } else if (!mobileOpen && dialog.open) {
      dialog.close();
    }
  }, [mobileOpen]);

  const handleSelect = (pageId) => {
    onNavigate(pageId);
    onCloseMobile();
  };

  const providerName = PROVIDER_LABELS[health?.ai_provider] || health?.ai_provider || 'Not connected';

  return (
    <>
      <aside className="sidebar-desktop">
        <div className="brand">
          <div className="brand-mark" aria-hidden="true">
            <Activity size={16} />
          </div>
          <div>
            <p className="brand-title">SentimentPulse</p>
            <p className="brand-sub">Customer Review Insights</p>
          </div>
        </div>

        <NavList activePage={activePage} onSelect={onNavigate} />

        <div className="sidebar-footer">
          <div style={{ fontWeight: 600, color: 'var(--ink-secondary)' }}>AI Assistant</div>
          <div style={{ marginTop: '2px' }}>{providerName}</div>
          <div style={{ fontSize: '11.5px', marginTop: '2px', color: health?.ai_configured ? 'var(--pos-ink)' : 'var(--warn-ink)' }}>
            {health?.ai_configured ? 'Ready to analyze' : 'Needs API key in Settings'}
          </div>
        </div>
      </aside>

      <dialog
        ref={drawerRef}
        className="nav-dialog"
        aria-label="Mobile navigation menu"
        onClose={onCloseMobile}
        onClick={(e) => {
          if (e.target === drawerRef.current) onCloseMobile();
        }}
      >
        <div style={{ padding: '16px 14px', display: 'flex', flexDirection: 'column', height: '100%' }}>
          <div className="brand" style={{ justifyContent: 'space-between' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
              <div className="brand-mark" aria-hidden="true">
                <Activity size={16} />
              </div>
              <div>
                <p className="brand-title">SentimentPulse</p>
                <p className="brand-sub">Customer Review Insights</p>
              </div>
            </div>
            <button
              type="button"
              className="btn btn-sm"
              onClick={onCloseMobile}
              aria-label="Close navigation menu"
              autoFocus
            >
              <X size={15} aria-hidden="true" />
            </button>
          </div>

          <NavList activePage={activePage} onSelect={handleSelect} />
        </div>
      </dialog>
    </>
  );
}
