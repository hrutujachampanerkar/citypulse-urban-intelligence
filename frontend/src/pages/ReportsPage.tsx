import React, { useEffect, useState } from 'react'
import { Download, FileSpreadsheet, FileText } from 'lucide-react'
import { api } from '../services/api'

export const ReportsPage: React.FC = () => {
  const [types, setTypes] = useState<any[]>([])
  const [history, setHistory] = useState<any[]>([])
  const [selected, setSelected] = useState('daily_operations')
  const [days, setDays] = useState(7)
  const [preview, setPreview] = useState<any>(null)

  const loadMeta = () => {
    api.reportTypes().then((res) => {
      setTypes(res.types || [])
      setHistory(res.history || [])
    }).catch(console.error)
  }

  useEffect(() => {
    loadMeta()
  }, [])

  useEffect(() => {
    api.reportPreview(selected, days).then(setPreview).catch(console.error)
  }, [selected, days])

  const triggerDownload = (fmt: 'csv' | 'xlsx' | 'pdf') => {
    window.open(api.reportExportUrl(selected, fmt, days), '_blank')
    setTimeout(loadMeta, 1200)
  }

  return (
    <div className="space-y-5">
      <div className="cp-card p-4 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-base font-semibold">Automated MIS Reporting & Exports</h2>
          <p className="text-xs opacity-75">Generated live from stored CityPulse PostgreSQL/SQLite records.</p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <select value={selected} onChange={(e) => setSelected(e.target.value)} className="cp-card-subtle px-3 py-1.5 text-xs outline-none">
            {types.map((t) => <option key={t.key} value={t.key}>{t.title}</option>)}
          </select>
          <select value={days} onChange={(e) => setDays(Number(e.target.value))} className="cp-card-subtle px-2.5 py-1.5 text-xs outline-none">
            <option value={1}>1 Day</option>
            <option value={7}>7 Days</option>
            <option value={30}>30 Days</option>
          </select>
          <button onClick={() => triggerDownload('csv')} className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium bg-[#344D5A] text-white hover:opacity-90">
            <Download className="h-3.5 w-3.5" /> CSV
          </button>
          <button onClick={() => triggerDownload('xlsx')} className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium bg-[#398F88] text-white hover:opacity-90">
            <FileSpreadsheet className="h-3.5 w-3.5" /> Excel
          </button>
          <button onClick={() => triggerDownload('pdf')} className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium bg-[#D66F68] text-white hover:opacity-90">
            <FileText className="h-3.5 w-3.5" /> PDF
          </button>
        </div>
      </div>

      {preview && (
        <div className="cp-card p-4 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h3 className="text-sm font-semibold">{preview.title}</h3>
              <p className="text-[11px] opacity-70">Generated: {preview.generated_at_ist} · Showing {preview.rows?.length || 0} of {preview.total_rows} rows</p>
            </div>
          </div>

          {preview.kpis && (
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
              {Object.entries(preview.kpis).map(([k, v]) => (
                <div key={k} className="cp-card-subtle p-3">
                  <div className="text-[10px] uppercase opacity-70">{k}</div>
                  <div className="text-base font-bold mt-0.5">{String(v)}</div>
                </div>
              ))}
            </div>
          )}

          <div className="overflow-x-auto border border-[#DCE5E2] dark:border-[#22323B] rounded-lg">
            <table className="w-full text-xs text-left">
              <thead className="bg-[#17242B] text-white text-[10px] uppercase">
                <tr>
                  {(preview.headers || []).map((h: string) => <th key={h} className="px-3 py-2 whitespace-nowrap">{h}</th>)}
                </tr>
              </thead>
              <tbody className="divide-y divide-[#DCE5E2] dark:divide-[#22323B]">
                {(preview.rows || []).slice(0, 12).map((row: any[], ri: number) => (
                  <tr key={ri}>
                    {row.map((cell, ci) => <td key={ci} className="px-3 py-2 whitespace-nowrap">{cell ?? '—'}</td>)}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
            <div className="cp-card-subtle p-3">
              <div className="font-semibold mb-1 text-[#398F88]">Key Observations</div>
              <ul className="list-disc pl-4 space-y-1 opacity-85">
                {(preview.observations || []).map((o: string, i: number) => <li key={i}>{o}</li>)}
              </ul>
            </div>
            <div className="cp-card-subtle p-3">
              <div className="font-semibold mb-1 text-[#D69C51]">Actionable Recommendations</div>
              <ul className="list-disc pl-4 space-y-1 opacity-85">
                {(preview.recommendations || []).map((r: string, i: number) => <li key={i}>{r}</li>)}
              </ul>
            </div>
          </div>
        </div>
      )}

      {history.length > 0 && (
        <div className="cp-card p-4">
          <h3 className="text-sm font-semibold mb-3">Recent Export History</h3>
          <div className="overflow-x-auto">
            <table className="w-full text-xs text-left">
              <thead className="text-[10px] uppercase opacity-70">
                <tr>
                  <th className="py-2 pr-4">File</th>
                  <th className="py-2 pr-4">Report</th>
                  <th className="py-2 pr-4">Format</th>
                  <th className="py-2 pr-4">Rows</th>
                  <th className="py-2">Generated (IST)</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#DCE5E2] dark:divide-[#22323B]">
                {history.map((h: any) => (
                  <tr key={h.id}>
                    <td className="py-2 pr-4 font-mono text-[11px]">{h.file_name}</td>
                    <td className="py-2 pr-4">{h.title}</td>
                    <td className="py-2 pr-4 uppercase font-semibold">{h.format}</td>
                    <td className="py-2 pr-4">{h.row_count}</td>
                    <td className="py-2 opacity-75">{h.created_at_ist}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  )
}
