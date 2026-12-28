import React, { useEffect, useState } from 'react'
import { Database, RefreshCw } from 'lucide-react'
import { DataBadge, StatusBadge } from '../components/DataBadge'
import { api } from '../services/api'

export const SourcesPage: React.FC<{ onRefreshed?: () => void }> = ({ onRefreshed }) => {
  const [data, setData] = useState<any>(null)
  const [running, setRunning] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)

  const load = () => {
    api.sources().then(setData).catch(console.error)
  }

  useEffect(load, [])

  const runNow = async (sourceKey?: string) => {
    setRunning(sourceKey || 'all')
    setNotice(null)
    try {
      const res = await api.triggerIngestion(sourceKey)
      setNotice(`Ingestion completed (${res.new_alerts ?? 0} new alerts generated).`)
      load()
      onRefreshed?.()
    } catch (err: any) {
      setNotice(`Ingestion error: ${err.message}`)
    } finally {
      setRunning(null)
    }
  }

  const sources = data?.sources || []
  const logs = data?.logs || []

  return (
    <div className="space-y-5">
      <div className="cp-card p-4 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-base font-semibold flex items-center gap-2">
            <Database className="h-4 w-4 text-[#398F88]" /> Data Source Registry & Ingestion Health
          </h2>
          <p className="text-xs opacity-75">
            Transparent classification of genuine live APIs, official static datasets, derived analytics, and labelled simulation fallbacks. API keys stay strictly server-side.
          </p>
        </div>
        <button
          disabled={running !== null}
          onClick={() => runNow()}
          className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg text-xs font-medium bg-[#398F88] text-white hover:bg-[#2F7872] disabled:opacity-60"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${running === 'all' ? 'animate-spin' : ''}`} />
          {running === 'all' ? 'Running Collectors...' : 'Run All Collectors Now'}
        </button>
      </div>

      {notice && (
        <div className="text-xs px-3 py-2 rounded-lg bg-[#398F88]/15 border border-[#398F88]/30 text-[#398F88] dark:text-[#A5C8BB]">
          {notice}
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        {sources.map((s: any) => (
          <div key={s.id} className="cp-card p-4 space-y-2.5">
            <div className="flex items-start justify-between gap-2">
              <div>
                <div className="text-sm font-semibold">{s.name}</div>
                <div className="text-[11px] uppercase tracking-wider opacity-70">{s.category} · Refresh every {s.update_frequency_minutes} min</div>
              </div>
              <div className="flex flex-col items-end gap-1">
                <StatusBadge status={s.status} />
                <DataBadge type={s.data_classification} small />
              </div>
            </div>
            <p className="text-xs text-[#344D5A] dark:text-[#A5C8BB]/80">{s.notes}</p>
            <div className="flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-[#DCE5E2] dark:border-[#22323B] text-[11px]">
              <span className="opacity-75">
                Last Success: <strong>{s.last_successful_update_ist || 'Not yet run'}</strong>
              </span>
              {s.key !== 'citypulse_alert_engine' && (
                <button
                  disabled={running !== null}
                  onClick={() => runNow(s.key)}
                  className="text-[#398F88] font-medium hover:underline disabled:opacity-50"
                >
                  {running === s.key ? 'Syncing...' : 'Sync Now'}
                </button>
              )}
            </div>
            {s.last_error && (
              <div className="text-[11px] text-[#D66F68] bg-[#D66F68]/10 rounded p-2 font-mono break-words">
                {s.last_error}
              </div>
            )}
          </div>
        ))}
      </div>

      <div className="cp-card overflow-hidden">
        <div className="p-4 border-b border-[#DCE5E2] dark:border-[#22323B]">
          <h3 className="text-sm font-semibold">Recent Ingestion Pipeline Logs</h3>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-xs text-left">
            <thead className="bg-[#F6F8F7] dark:bg-[#121D23] text-[10px] uppercase opacity-75">
              <tr>
                <th className="px-4 py-2.5">Source</th>
                <th className="px-4 py-2.5">Status</th>
                <th className="px-4 py-2.5">Type</th>
                <th className="px-4 py-2.5">Fetched / Inserted / Dup / Rej</th>
                <th className="px-4 py-2.5">Duration</th>
                <th className="px-4 py-2.5">Started (IST)</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#DCE5E2] dark:divide-[#22323B]">
              {logs.map((l: any) => (
                <tr key={l.id}>
                  <td className="px-4 py-2.5 font-medium">{l.source_name}</td>
                  <td className="px-4 py-2.5"><StatusBadge status={l.status} /></td>
                  <td className="px-4 py-2.5"><DataBadge type={l.data_classification} small /></td>
                  <td className="px-4 py-2.5 font-mono">{l.records_fetched} / {l.records_inserted} / {l.records_duplicate} / {l.records_rejected}</td>
                  <td className="px-4 py-2.5">{l.duration_ms} ms</td>
                  <td className="px-4 py-2.5 opacity-75">{l.started_at_ist}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  )
}
