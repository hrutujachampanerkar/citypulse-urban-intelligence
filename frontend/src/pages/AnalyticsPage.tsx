import React, { useEffect, useState } from 'react'
import { BrainCircuit } from 'lucide-react'
import {
  Area,
  CartesianGrid,
  ComposedChart,
  Line,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { DataBadge } from '../components/DataBadge'
import { api } from '../services/api'

export const AnalyticsPage: React.FC<{ darkMode: boolean }> = ({ darkMode }) => {
  const [data, setData] = useState<any>(null)
  const [metric, setMetric] = useState<'traffic_congestion' | 'pm2_5' | 'temperature_c'>('traffic_congestion')
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    setLoading(true)
    api.analyticsOverview(7)
      .then(setData)
      .catch(console.error)
      .finally(() => setLoading(false))
  }, [])

  if (loading || !data) {
    return <div className="cp-card p-8 text-sm text-[#344D5A] dark:text-[#A5C8BB]">Running Scikit-learn analytics pipelines (correlations, KMeans, IsolationForest, Ridge forecasting)...</div>
  }

  const corr = data.correlations || {}
  const clust = data.clustering || {}
  const anom = data.anomalies || {}
  const fcast = data.forecasts?.[metric] || {}

  const chartData = [
    ...(fcast.history || []).map((p: any) => ({
      label: p.label_ist,
      actual: p.actual,
    })),
    ...(fcast.points || []).map((p: any) => ({
      label: p.label_ist,
      predicted: p.predicted,
      range: [p.lower_bound, p.upper_bound],
    })),
  ]

  const gridColor = darkMode ? '#22323B' : '#DCE5E2'
  const tickColor = darkMode ? '#A5C8BB' : '#344D5A'

  return (
    <div className="space-y-5">
      <div className="cp-card p-4 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-base font-semibold flex items-center gap-2">
            <BrainCircuit className="h-4 w-4 text-[#398F88]" /> AI-Powered Urban Analytics & Forecasting
          </h2>
          <p className="text-xs text-[#344D5A] dark:text-[#A5C8BB]/80">
            Transparent Scikit-learn pipelines with explicit validation metrics (MAE, RMSE, R², silhouette score) and stated limitations.
          </p>
        </div>
        <DataBadge type="derived" />
      </div>

      {/* Forecasting */}
      <div className="cp-card p-4 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h3 className="text-sm font-semibold">24-Hour Short-Term Forecast</h3>
            <p className="text-xs opacity-75">{fcast.model_name}</p>
          </div>
          <div className="flex gap-1.5">
            {[
              { id: 'traffic_congestion', label: 'Traffic Congestion' },
              { id: 'pm2_5', label: 'PM2.5' },
              { id: 'temperature_c', label: 'Temperature' },
            ].map((m) => (
              <button
                key={m.id}
                onClick={() => setMetric(m.id as any)}
                className={`px-3 py-1.5 rounded-lg text-xs font-medium ${
                  metric === m.id ? 'bg-[#398F88] text-white' : 'cp-card-subtle'
                }`}
              >
                {m.label}
              </button>
            ))}
          </div>
        </div>

        {fcast.status === 'ok' ? (
          <>
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
              <div className="cp-card-subtle p-2.5"><div className="opacity-70">MAE</div><div className="text-base font-bold">{fcast.metrics?.mae}</div></div>
              <div className="cp-card-subtle p-2.5"><div className="opacity-70">RMSE</div><div className="text-base font-bold">{fcast.metrics?.rmse}</div></div>
              <div className="cp-card-subtle p-2.5"><div className="opacity-70">R² Score</div><div className="text-base font-bold">{fcast.metrics?.r2 ?? 'N/A'}</div></div>
              <div className="cp-card-subtle p-2.5"><div className="opacity-70">Train / Test</div><div className="text-base font-bold">{fcast.training_samples} / {fcast.test_samples}</div></div>
            </div>
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <ComposedChart data={chartData}>
                  <CartesianGrid strokeDasharray="3 3" stroke={gridColor} />
                  <XAxis dataKey="label" tick={{ fill: tickColor, fontSize: 10 }} interval="preserveStartEnd" />
                  <YAxis tick={{ fill: tickColor, fontSize: 11 }} />
                  <Tooltip contentStyle={{ backgroundColor: darkMode ? '#17242B' : '#FFF', borderColor: gridColor, fontSize: 12 }} />
                  <Area type="monotone" dataKey="range" name="Prediction Interval" fill="#398F88" fillOpacity={0.14} stroke="none" />
                  <Line type="monotone" dataKey="actual" name="Actual" stroke="#D8C6A3" strokeWidth={2.2} dot={false} />
                  <Line type="monotone" dataKey="predicted" name="Forecast" stroke="#398F88" strokeWidth={2.4} strokeDasharray="5 3" dot={false} />
                </ComposedChart>
              </ResponsiveContainer>
            </div>
            <div className="text-[11px] text-[#D69C51] bg-[#D69C51]/10 border border-[#D69C51]/25 rounded-lg p-2.5">
              <strong>Limitation:</strong> {fcast.limitations}
            </div>
          </>
        ) : (
          <div className="text-xs opacity-75 p-6 text-center">{fcast.message || 'Insufficient data for forecast.'}</div>
        )}
      </div>

      {/* Correlations + Clustering */}
      <div className="grid grid-cols-1 xl:grid-cols-2 gap-5">
        <div className="cp-card p-4 space-y-3">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold">Weather ↔ Pollution Correlation (Pearson)</h3>
            <span className="text-[11px] opacity-70">n = {corr.sample_size}</span>
          </div>
          <div className="space-y-2 max-h-72 overflow-y-auto pr-1">
            {(corr.pairs || []).slice(0, 10).map((p: any, idx: number) => (
              <div key={idx} className="cp-card-subtle p-2.5 flex items-center justify-between text-xs">
                <div>
                  <span className="font-semibold">{p.weather_variable}</span>
                  <span className="opacity-60 mx-1.5">vs</span>
                  <span className="font-semibold">{p.pollutant}</span>
                </div>
                <div className="flex items-center gap-2">
                  <span className="text-[10px] opacity-75">{p.strength} {p.direction}</span>
                  <span className={`font-mono font-bold ${p.correlation >= 0 ? 'text-[#398F88]' : 'text-[#D66F68]'}`}>
                    {p.correlation > 0 ? '+' : ''}{p.correlation}
                  </span>
                </div>
              </div>
            ))}
          </div>
        </div>

        <div className="cp-card p-4 space-y-3">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold">Traffic Corridor Clustering (KMeans, k={clust.k})</h3>
            <span className="text-[11px] opacity-70">Silhouette: {clust.silhouette_score ?? 'N/A'}</span>
          </div>
          <div className="space-y-2 max-h-72 overflow-y-auto pr-1">
            {(clust.clusters || []).map((c: any) => (
              <div key={c.location_id} className="cp-card-subtle p-2.5 flex items-center justify-between text-xs">
                <div>
                  <div className="font-semibold">{c.location_name}</div>
                  <div className="text-[10px] opacity-70">{c.cluster_label}</div>
                </div>
                <div className="text-right">
                  <div className="font-bold">{c.avg_congestion}/100</div>
                  <div className="text-[10px] opacity-70">{c.avg_speed_kmh} km/h · +{c.avg_delay_min}m</div>
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Anomalies */}
      <div className="cp-card p-4 space-y-3">
        <div className="flex items-center justify-between">
          <h3 className="text-sm font-semibold">Detected Statistical Anomalies ({anom.method})</h3>
          <span className="text-xs opacity-75">{anom.total_detected} flagged</span>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-xs text-left">
            <thead className="bg-[#F6F8F7] dark:bg-[#121D23] text-[#344D5A] dark:text-[#A5C8BB] uppercase text-[10px]">
              <tr>
                <th className="px-3 py-2.5">Domain</th>
                <th className="px-3 py-2.5">Location</th>
                <th className="px-3 py-2.5">Metric / Value</th>
                <th className="px-3 py-2.5">Context</th>
                <th className="px-3 py-2.5">Score</th>
                <th className="px-3 py-2.5">Detected (IST)</th>
                <th className="px-3 py-2.5">Source</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#DCE5E2] dark:divide-[#22323B]">
              {(anom.anomalies || []).slice(0, 10).map((a: any, i: number) => (
                <tr key={i}>
                  <td className="px-3 py-2.5 font-medium">{a.domain}</td>
                  <td className="px-3 py-2.5">{a.location_name}</td>
                  <td className="px-3 py-2.5 font-bold text-[#D66F68]">{a.metric}: {a.value}</td>
                  <td className="px-3 py-2.5 opacity-80">{a.context}</td>
                  <td className="px-3 py-2.5 font-mono">{a.anomaly_score}</td>
                  <td className="px-3 py-2.5 opacity-75">{a.observed_at_ist}</td>
                  <td className="px-3 py-2.5"><DataBadge type={a.data_classification} small /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  )
}
