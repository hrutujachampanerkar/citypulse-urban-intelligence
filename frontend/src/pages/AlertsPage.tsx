import React, { useEffect, useState } from 'react'
import { CheckCircle2, ShieldAlert } from 'lucide-react'
import { DataBadge, SeverityBadge, StatusBadge } from '../components/DataBadge'
import { api } from '../services/api'

export const AlertsPage: React.FC<{ onAlertChange?: () => void }> = ({ onAlertChange }) => {
  const [status, setStatus] = useState('All')
  const [severity, setSeverity] = useState('All')
  const [data, setData] = useState<any>(null)
  const [busyId, setBusyId] = useState<number | null>(null)

  const load = () => {
    api.alerts(status, severity).then(setData).catch(console.error)
  }

  useEffect(load, [status, severity])

  const act = async (id: number, nextStatus: string) => {
    setBusyId(id)
    try {
      await api.updateAlert(id, nextStatus, `Marked ${nextStatus} via CityPulse Console`)
      load()
      onAlertChange?.()
    } finally {
      setBusyId(null)
    }
  }

  const alerts = data?.alerts || []
  const counts = data?.counts || { active: 0, acknowledged: 0, resolved: 0 }

  return (
    <div className="space-y-5">
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <div className="cp-card p-4">
          <div className="text-xs uppercase tracking-wider text-[#D66F68] font-semibold">Active Alerts</div>
          <div className="text-2xl font-bold mt-1">{counts.active}</div>
        </div>
        <div className="cp-card p-4">
          <div className="text-xs uppercase tracking-wider text-[#D69C51] font-semibold">Acknowledged</div>
          <div className="text-2xl font-bold mt-1">{counts.acknowledged}</div>
        </div>
        <div className="cp-card p-4">
          <div className="text-xs uppercase tracking-wider text-[#398F88] font-semibold">Resolved</div>
          <div className="text-2xl font-bold mt-1">{counts.resolved}</div>
        </div>
      </div>

      <div className="cp-card p-4 flex flex-wrap items-center justify-between gap-3">
        <h2 className="text-base font-semibold flex items-center gap-2">
          <ShieldAlert className="h-4 w-4 text-[#D66F68]" /> Automated Urban Alert Engine
        </h2>
        <div className="flex gap-2">
          <select value={status} onChange={(e) => setStatus(e.target.value)} className="cp-card-subtle px-2.5 py-1.5 text-xs outline-none">
            {['All', 'active', 'acknowledged', 'resolved'].map((s) => <option key={s} value={s}>{s}</option>)}
          </select>
          <select value={severity} onChange={(e) => setSeverity(e.target.value)} className="cp-card-subtle px-2.5 py-1.5 text-xs outline-none">
            {['All', 'critical', 'high', 'warning', 'info'].map((s) => <option key={s} value={s}>{s}</option>)}
          </select>
        </div>
      </div>

      <div className="space-y-3">
        {alerts.length === 0 ? (
          <div className="cp-card p-8 text-center text-sm text-[#344D5A] dark:text-[#A5C8BB]">
            <CheckCircle2 className="h-6 w-6 mx-auto mb-2 text-[#398F88]" />
            No alerts match the current filter.
          </div>
        ) : (
          alerts.map((a: any) => (
            <div key={a.id} className="cp-card p-4 flex flex-col lg:flex-row lg:items-center justify-between gap-4">
              <div className="space-y-1.5">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="font-mono text-[11px] font-bold text-[#398F88]">{a.alert_code}</span>
                  <SeverityBadge severity={a.severity} />
                  <StatusBadge status={a.status} />
                  <DataBadge type={a.data_classification} small />
                  <span className="text-[11px] opacity-70">{a.category} · {a.location_name}</span>
                </div>
                <div className="text-sm font-semibold">{a.title}</div>
                <div className="text-xs text-[#344D5A] dark:text-[#A5C8BB]/80">{a.description}</div>
                <div className="text-[11px] opacity-65">
                  Source: {a.source} · Detected: {a.detected_at_ist}
                  {a.metric_value !== null && ` · Value: ${a.metric_value} (Threshold: ${a.threshold_value})`}
                </div>
              </div>
              <div className="flex items-center gap-2 shrink-0">
                {a.status === 'active' && (
                  <button
                    disabled={busyId === a.id}
                    onClick={() => act(a.id, 'acknowledged')}
                    className="px-3 py-1.5 rounded-lg text-xs font-medium border border-[#D69C51] text-[#D69C51] hover:bg-[#D69C51]/15 transition-colors"
                  >
                    Acknowledge
                  </button>
                )}
                {a.status !== 'resolved' && (
                  <button
                    disabled={busyId === a.id}
                    onClick={() => act(a.id, 'resolved')}
                    className="px-3 py-1.5 rounded-lg text-xs font-medium bg-[#398F88] text-white hover:bg-[#2F7872] transition-colors"
                  >
                    Resolve
                  </button>
                )}
              </div>
            </div>
          ))
        )}
      </div>
    </div>
  )
}
