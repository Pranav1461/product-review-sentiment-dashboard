import { PieChart as PieIcon } from 'lucide-react';
import { Cell, Pie, PieChart, ResponsiveContainer, Tooltip } from 'recharts';

const COLORS = {
  Positive: '#10b981',
  Negative: '#ef4444',
  Neutral: '#64748b',
};

export function SentimentDistributionChart({ summary }) {
  const completed = summary?.completed_reviews ?? 0;

  if (!completed) {
    return (
      <div className="empty-state">
        <div className="empty-state-icon" aria-hidden="true">
          <PieIcon size={20} />
        </div>
        <h3>No reviews checked yet</h3>
        <p>Once you check a few reviews, you will see how happy, unhappy, and neutral feedback compares.</p>
      </div>
    );
  }

  const data = [
    { name: 'Positive', value: summary.positive_count, pct: summary.positive_percentage },
    { name: 'Negative', value: summary.negative_count, pct: summary.negative_percentage },
    { name: 'Neutral', value: summary.neutral_count, pct: summary.neutral_percentage },
  ];

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
      <div style={{ position: 'relative', width: '100%', height: 220 }}>
        <ResponsiveContainer width="100%" height="100%">
          <PieChart>
            <Pie
              data={data}
              dataKey="value"
              nameKey="name"
              cx="50%"
              cy="50%"
              innerRadius={62}
              outerRadius={88}
              paddingAngle={3}
              cornerRadius={4}
            >
              {data.map((entry) => (
                <Cell key={entry.name} fill={COLORS[entry.name]} stroke="#ffffff" strokeWidth={2} />
              ))}
            </Pie>
            <Tooltip
              formatter={(value, name, props) => [`${value} reviews (${props.payload.pct.toFixed(1)}%)`, name]}
              contentStyle={{
                borderRadius: '10px',
                border: '1px solid #e5e7eb',
                boxShadow: '0 4px 12px rgba(17,24,39,0.08)',
                fontSize: '12.5px',
              }}
            />
          </PieChart>
        </ResponsiveContainer>

        {/* Dribbble-style centered donut summary */}
        <div
          style={{
            position: 'absolute',
            inset: 0,
            display: 'flex',
            flexDirection: 'column',
            alignItems: 'center',
            justifyContent: 'center',
            pointerEvents: 'none',
          }}
        >
          <span className="tabular-nums" style={{ fontSize: '22px', fontWeight: 700, lineHeight: 1.1 }}>
            {completed.toLocaleString()}
          </span>
          <span style={{ fontSize: '11.5px', color: 'var(--ink-muted)' }}>Total</span>
        </div>
      </div>

      <div style={{ display: 'flex', flexDirection: 'column', gap: '11px' }}>
        {data.map((row) => (
          <div key={row.name} style={{ display: 'flex', flexDirection: 'column', gap: '5px' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '12.5px' }}>
              <span style={{ fontWeight: 600, display: 'inline-flex', alignItems: 'center', gap: '7px' }}>
                <span
                  aria-hidden="true"
                  style={{
                    width: '9px',
                    height: '9px',
                    borderRadius: '3px',
                    backgroundColor: COLORS[row.name],
                    display: 'inline-block',
                  }}
                />
                {row.name}
              </span>
              <span className="tabular-nums" style={{ color: 'var(--ink-secondary)' }}>
                {row.value.toLocaleString()} ({row.pct.toFixed(1)}%)
              </span>
            </div>
            <div
              style={{
                height: '7px',
                borderRadius: '999px',
                backgroundColor: 'var(--bg-subtle)',
                overflow: 'hidden',
              }}
            >
              <div
                style={{
                  width: `${row.pct}%`,
                  height: '100%',
                  borderRadius: '999px',
                  backgroundColor: COLORS[row.name],
                }}
              />
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
