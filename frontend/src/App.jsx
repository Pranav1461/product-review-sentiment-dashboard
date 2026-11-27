import { useCallback, useEffect, useState } from 'react';
import { ReviewDetailDialog } from './components/ReviewDetailDialog';
import { NAV_ITEMS, Sidebar } from './components/Sidebar';
import { TopBar } from './components/TopBar';
import { useSystemStatus } from './hooks/useDashboardData';
import { AnalysisHistoryPage } from './pages/AnalysisHistoryPage';
import { AnalyzeReviewPage } from './pages/AnalyzeReviewPage';
import { AspectAnalysisPage } from './pages/AspectAnalysisPage';
import { BulkAnalysisPage } from './pages/BulkAnalysisPage';
import { OverviewPage } from './pages/OverviewPage';
import { ReviewExplorerPage } from './pages/ReviewExplorerPage';
import { SentimentAnalyticsPage } from './pages/SentimentAnalyticsPage';
import { SettingsPage } from './pages/SettingsPage';
import { api } from './services/api';

export function App() {
  const [activePage, setActivePage] = useState('overview');
  const [mobileNavOpen, setMobileNavOpen] = useState(false);
  const [refreshSignal, setRefreshSignal] = useState(0);

  const { health, config, connectionError, refreshSystem } = useSystemStatus();

  const [summary, setSummary] = useState(null);
  const [trends, setTrends] = useState([]);
  const [productMetrics, setProductMetrics] = useState([]);
  const [aspectMetrics, setAspectMetrics] = useState([]);
  const [recentReviews, setRecentReviews] = useState([]);
  const [productsList, setProductsList] = useState([]);
  const [overviewLoading, setOverviewLoading] = useState(true);
  const [overviewError, setOverviewError] = useState(null);

  const [selectedReview, setSelectedReview] = useState(null);
  const [busyId, setBusyId] = useState(null);
  const [actionFeedback, setActionFeedback] = useState(null);

  const loadGlobalData = useCallback(async () => {
    setOverviewLoading(true);
    setOverviewError(null);
    try {
      const [sum, tr, prodM, aspM, rec, prodNames] = await Promise.all([
        api.getAnalyticsSummary(),
        api.getAnalyticsTrends(),
        api.getAnalyticsProducts(),
        api.getAnalyticsAspects(),
        api.listReviews({ limit: 8, sort_by: 'created_at', sort_order: 'desc' }),
        api.listProducts(),
      ]);
      setSummary(sum);
      setTrends(tr);
      setProductMetrics(prodM);
      setAspectMetrics(aspM);
      setRecentReviews(rec.items || []);
      setProductsList(prodNames.products || []);
    } catch (err) {
      setOverviewError(err.message || 'Unable to load dashboard analytics.');
    } finally {
      setOverviewLoading(false);
    }
  }, []);

  useEffect(() => {
    loadGlobalData();
  }, [loadGlobalData, refreshSignal]);

  const triggerRefresh = useCallback(() => {
    refreshSystem();
    setRefreshSignal((n) => n + 1);
  }, [refreshSystem]);

  const handleRetryReview = async (reviewId) => {
    setBusyId(reviewId);
    setActionFeedback(null);
    try {
      const updated = await api.retryReview(reviewId);
      if (selectedReview?.review_id === reviewId) {
        setSelectedReview(updated);
      }
      triggerRefresh();
    } catch (err) {
      setActionFeedback(err.message || 'Retry failed.');
    } finally {
      setBusyId(null);
    }
  };

  const handleDeleteReview = async (reviewId) => {
    setBusyId(reviewId);
    setActionFeedback(null);
    try {
      await api.deleteReview(reviewId);
      if (selectedReview?.review_id === reviewId) {
        setSelectedReview(null);
      }
      triggerRefresh();
    } catch (err) {
      setActionFeedback(err.message || 'Delete failed.');
    } finally {
      setBusyId(null);
    }
  };

  const currentTitle = NAV_ITEMS.find((i) => i.id === activePage)?.label || 'Overview';

  return (
    <div className="app-shell">
      <Sidebar
        activePage={activePage}
        onNavigate={setActivePage}
        mobileOpen={mobileNavOpen}
        onCloseMobile={() => setMobileNavOpen(false)}
        health={health}
      />

      <div className="main-column">
        <TopBar
          title={currentTitle}
          health={health}
          connectionError={connectionError}
          onOpenMobileNav={() => setMobileNavOpen(true)}
          onOpenSettings={() => setActivePage('settings')}
          onRefresh={triggerRefresh}
          isRefreshing={overviewLoading}
        />

        <main className="content-area">
          {actionFeedback && (
            <div className="alert alert-error" role="alert">
              <div>{actionFeedback}</div>
            </div>
          )}

          {activePage === 'overview' && (
            <OverviewPage
              summary={summary}
              trends={trends}
              products={productMetrics}
              aspects={aspectMetrics}
              recentReviews={recentReviews}
              loading={overviewLoading}
              error={overviewError}
              onNavigate={setActivePage}
              onInspectReview={setSelectedReview}
              onRetryReview={handleRetryReview}
              busyId={busyId}
            />
          )}

          {activePage === 'analyze' && (
            <AnalyzeReviewPage
              onAnalysisComplete={triggerRefresh}
              maxLength={config?.max_review_length ?? 5000}
            />
          )}

          {activePage === 'bulk' && (
            <BulkAnalysisPage
              config={config}
              onAnalysisComplete={triggerRefresh}
              onInspectReview={setSelectedReview}
              onRetryReview={handleRetryReview}
              busyId={busyId}
            />
          )}

          {activePage === 'explorer' && (
            <ReviewExplorerPage
              products={productsList}
              onInspectReview={setSelectedReview}
              onRetryReview={handleRetryReview}
              onDeleteReview={handleDeleteReview}
              busyId={busyId}
              refreshSignal={refreshSignal}
            />
          )}

          {activePage === 'analytics' && (
            <SentimentAnalyticsPage productsList={productsList} refreshSignal={refreshSignal} />
          )}

          {activePage === 'aspects' && (
            <AspectAnalysisPage productsList={productsList} refreshSignal={refreshSignal} />
          )}

          {activePage === 'history' && (
            <AnalysisHistoryPage
              onInspectReview={setSelectedReview}
              onRetryReview={handleRetryReview}
              onDeleteReview={handleDeleteReview}
              busyId={busyId}
              refreshSignal={refreshSignal}
            />
          )}

          {activePage === 'settings' && (
            <SettingsPage
              health={health}
              config={config}
              connectionError={connectionError}
              onConfigUpdated={triggerRefresh}
            />
          )}
        </main>
      </div>

      <ReviewDetailDialog
        review={selectedReview}
        onClose={() => setSelectedReview(null)}
        onRetry={handleRetryReview}
        onDelete={handleDeleteReview}
        busyId={busyId}
      />
    </div>
  );
}

export default App;
