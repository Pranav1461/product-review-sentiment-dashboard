import { ArrowRight, Clock, FileSpreadsheet, MessageSquarePlus, Sparkles } from 'lucide-react';
import { AspectSentimentChart } from '../charts/AspectSentimentChart';
import { ProductComparisonChart } from '../charts/ProductComparisonChart';
import { SentimentDistributionChart } from '../charts/SentimentDistributionChart';
import { SentimentTrendChart } from '../charts/SentimentTrendChart';
import { ReviewTable } from '../components/ReviewTable';
import { SentimentBadge } from '../components/SentimentBadge';
import { StatStrip } from '../components/StatStrip';

export function OverviewPage({
  summary,
  trends,
  products,
  aspects,
  recentReviews,
  loading,
  error,
  onNavigate,
  onInspectReview,
  onRetryReview,
  busyId,
}) {
  if (error) {
    return (
      <div className="alert alert-error">
        <div>
          <strong>Could not load your dashboard right now:</strong> {error}
        </div>
      </div>
    );
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '22px' }}>
      <div className="overview-intro">
        <div>
          <h2>Customer Feedback at a Glance</h2>
          <p>See how customers feel about your products, what they praise, and where issues come up.</p>
        </div>
        <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap' }}>
          <button type="button" className="btn btn-primary" onClick={() => onNavigate('analyze')}>
            <MessageSquarePlus size={15} aria-hidden="true" />
            <span>Check a Review</span>
          </button>
          <button type="button" className="btn" onClick={() => onNavigate('bulk')}>
            <FileSpreadsheet size={15} aria-hidden="true" />
            <span>Import CSV</span>
          </button>
        </div>
      </div>

      <StatStrip summary={summary} />

      <div className="meta-strip">
        <span>
          Overall Approval:{' '}
          <strong className="tabular-nums">{(summary?.positive_percentage ?? 0).toFixed(1)}% positive</strong>
        </span>
        <span>
          Most Common Mood:{' '}
          {summary?.most_common_sentiment ? (
            <SentimentBadge sentiment={summary.most_common_sentiment} />
          ) : (
            <strong>No reviews yet</strong>
          )}
        </span>
        <span style={{ marginInlineStart: 'auto' }}>
          <Clock size={13} aria-hidden="true" style={{ verticalAlign: '-2px', marginRight: '5px' }} />
          Last Updated:{' '}
          <strong>
            {summary?.latest_analysis_at ? new Date(summary.latest_analysis_at).toLocaleString() : 'Never'}
          </strong>
        </span>
      </div>

      <div className="grid-asymmetric heavy-section">
        <section className="panel" aria-labelledby="overview-dist-title">
          <div className="panel-header">
            <div>
              <h2 id="overview-dist-title" className="panel-title">
                How Customers Feel
              </h2>
              <p className="panel-subtitle">Breakdown of positive, negative, and neutral feedback</p>
            </div>
          </div>
          <SentimentDistributionChart summary={summary} />
        </section>

        <section className="panel" aria-labelledby="overview-trend-title">
          <div className="panel-header">
            <div>
              <h2 id="overview-trend-title" className="panel-title">
                Feedback Over Time
              </h2>
              <p className="panel-subtitle">Daily review volume and customer mood</p>
            </div>
            <button type="button" className="btn btn-sm" onClick={() => onNavigate('analytics')}>
              <span>Explore trends</span>
              <ArrowRight size={13} aria-hidden="true" />
            </button>
          </div>
          <SentimentTrendChart trends={trends} />
        </section>
      </div>

      <div className="grid-2 heavy-section">
        <section className="panel" aria-labelledby="overview-prod-title">
          <div className="panel-header">
            <div>
              <h2 id="overview-prod-title" className="panel-title">
                Product Comparison
              </h2>
              <p className="panel-subtitle">How each product is performing with buyers</p>
            </div>
          </div>
          <ProductComparisonChart products={products} />
        </section>

        <section className="panel" aria-labelledby="overview-aspect-title">
          <div className="panel-header">
            <div>
              <h2 id="overview-aspect-title" className="panel-title">
                What People Mention Most
              </h2>
              <p className="panel-subtitle">Sentiment by topic such as quality, price, or delivery</p>
            </div>
            <button type="button" className="btn btn-sm" onClick={() => onNavigate('aspects')}>
              <span>All topics</span>
              <ArrowRight size={13} aria-hidden="true" />
            </button>
          </div>
          <AspectSentimentChart aspects={aspects} />
        </section>
      </div>

      <section className="panel heavy-section" aria-labelledby="overview-recent-title">
        <div className="panel-header">
          <div>
            <h2 id="overview-recent-title" className="panel-title">
              Latest Reviews
            </h2>
            <p className="panel-subtitle">Most recently checked customer feedback</p>
          </div>
          <button type="button" className="btn btn-sm" onClick={() => onNavigate('explorer')}>
            <span>View all reviews</span>
            <ArrowRight size={13} aria-hidden="true" />
          </button>
        </div>

        {loading && recentReviews.length === 0 ? (
          <div className="empty-state">
            <p>Loading your recent reviews...</p>
          </div>
        ) : recentReviews.length === 0 ? (
          <div className="empty-state">
            <div className="empty-state-icon" aria-hidden="true">
              <Sparkles size={20} />
            </div>
            <h3>Start by checking your first review</h3>
            <p>
              Paste a customer review or upload a CSV spreadsheet to see instant mood ratings, plain-English summaries,
              and mentioned topics.
            </p>
            <button type="button" className="btn btn-primary" onClick={() => onNavigate('analyze')}>
              <MessageSquarePlus size={15} aria-hidden="true" />
              <span>Check First Review</span>
            </button>
          </div>
        ) : (
          <ReviewTable
            reviews={recentReviews}
            caption="Recently checked customer reviews"
            onInspect={onInspectReview}
            onRetry={onRetryReview}
            busyId={busyId}
          />
        )}
      </section>
    </div>
  );
}
