import { AlertTriangle, CheckCircle2, MinusCircle, XCircle } from 'lucide-react';

export function SentimentBadge({ sentiment, status = 'completed' }) {
  if (status === 'failed' || !sentiment) {
    return (
      <span className="sentiment-badge failed">
        <AlertTriangle size={13} aria-hidden="true" />
        <span>Failed</span>
      </span>
    );
  }

  if (sentiment === 'Positive') {
    return (
      <span className="sentiment-badge positive">
        <CheckCircle2 size={13} aria-hidden="true" />
        <span>Positive</span>
      </span>
    );
  }

  if (sentiment === 'Negative') {
    return (
      <span className="sentiment-badge negative">
        <XCircle size={13} aria-hidden="true" />
        <span>Negative</span>
      </span>
    );
  }

  return (
    <span className="sentiment-badge neutral">
      <MinusCircle size={13} aria-hidden="true" />
      <span>Neutral</span>
    </span>
  );
}
