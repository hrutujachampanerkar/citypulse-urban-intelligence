import React, { useEffect, useState } from 'react'
import { Bar, BarChart, CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { DataBadge } from '../components/DataBadge'
import { MumbaiMap } from '../components/MumbaiMap'
import { api } from '../services/api'

export const EnvironmentPage: React.FC<{ locationsData: any; darkMode: boolean }> = ({ locationsData, darkMode }) => {
  const [hours, setHours] = useState(24)
  const [data, setData] = useState<any>(null)

  useEffect(() => {
    api.environment(hours).then(setData).catch(console.error)
  }, [hours])

  const stations = data?.stations || []
  const trend = data?.trend || []
  const gridColor = darkMode ? '#22323B' : '#DCE5E2'
  const tickColor = darkMode ? '#A5C8BB' : '#344D5A'

  return (
    <div className="space-y-5">
      <div className="cp-card p-4 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-base font-semibold">Environmental & Air Quality Intelligence</h2>
          <p className="text-xs text-[#344D5A] dark:text-[#A5C8BB]/80">
            Displays direct US EPA AQI from Open-Meteo (CAMS) alongside derived Indian CPCB PM sub-index estimates.
          </p>
        </div>
        <select value={hours} onChange={(e) => setHours(Number(e.target.value))} className="cp-card-subtle px-3 py-1.5 text-xs outline-none">
          <option value={12}>Last 12h</option>
          <option value={24}>Last 24h</option>
          <option value={48}>Last 48h</option>
        </select>
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-2 gap-5">
        <div className="cp-card p-4">
          <h3 className="text-sm font-semibold mb-3">PM2.5 Station Map</h3>
          <MumbaiMap locations={locationsData?.locations || []} darkMode={darkMode} mode="environment" height="330px" />
        </div>
        <div className="cp-card p-4">
          <h3 className="text-sm font-semibold mb-3">Station-wise Pollutant Comparison (µg/m³)</h3>
          <div className="h-[330px]">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={stations}>
                <CartesianGrid strokeDasharray="3 3" stroke={gridColor} />
                <XAxis dataKey="location_name" tick={{ fill: tickColor, fontSize: 10 }} angle={-15} textAnchor="end" height={55} />
                <YAxis tick={{ fill: tickColor, fontSize: 11 }} />
                <Tooltip contentStyle={{ backgroundColor: darkMode ? '#17242B' : '#FFF', borderColor: gridColor, fontSize: 12 }} />
                <Legend wrapperStyle={{ fontSize: 11 }} />
                <Bar dataKey="pm2_5" name="PM2.5" fill="#398F88" radius={[3, 3, 0, 0]} />
                <Bar dataKey="pm10" name="PM10" fill="#D8C6A3" radius={[3, 3, 0, 0]} />
                <Bar dataKey="no2" name="NO₂" fill="#D69C51" radius={[3, 3, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      <div className="cp-card p-4">
        <h3 className="text-sm font-semibold mb-3">Multi-Pollutant Temporal Trend</h3>
        <div className="h-64">
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={trend}>
              <CartesianGrid strokeDasharray="3 3" stroke={gridColor} />
              <XAxis dataKey="label" tick={{ fill: tickColor, fontSize: 10 }} interval="preserveStartEnd" />
              <YAxis tick={{ fill: tickColor, fontSize: 11 }} />
              <Tooltip contentStyle={{ backgroundColor: darkMode ? '#17242B' : '#FFF', borderColor: gridColor, fontSize: 12 }} />
              <Legend wrapperStyle={{ fontSize: 11 }} />
              <Line type="monotone" dataKey="pm2_5" name="PM2.5" stroke="#398F88" strokeWidth={2.2} dot={false} />
              <Line type="monotone" dataKey="pm10" name="PM10" stroke="#D8C6A3" strokeWidth={2} dot={false} />
              <Line type="monotone" dataKey="ozone" name="Ozone (O₃)" stroke="#D69C51" strokeWidth={2} dot={false} />
              <Line type="monotone" dataKey="no2" name="NO₂" stroke="#D66F68" strokeWidth={1.8} dot={false} />
            </LineChart>
          </ResponsiveContainer>
        </div>
      </div>

      <div className="cp-card overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-xs text-left">
            <thead className="bg-[#F6F8F7] dark:bg-[#121D23] text-[#344D5A] dark:text-[#A5C8BB] uppercase tracking-wider text-[10px]">
              <tr>
                <th className="px-4 py-3">Station</th>
                <th className="px-4 py-3">AQI / Std</th>
                <th className="px-4 py-3">CPCB Est.</th>
                <th className="px-4 py-3">PM2.5</th>
                <th className="px-4 py-3">PM10</th>
                <th className="px-4 py-3">NO₂ / O₃</th>
                <th className="px-4 py-3">Weather</th>
                <th className="px-4 py-3">Classification</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#DCE5E2] dark:divide-[#22323B]">
              {stations.map((s: any) => (
                <tr key={s.location_id} className="hover:bg-[#398F88]/5">
                  <td className="px-4 py-3 font-medium">{s.location_name}<div className="text-[10px] opacity-70">{s.zone}</div></td>
                  <td className="px-4 py-3 font-semibold">{s.aqi_value ?? '—'} <span className="text-[10px] font-normal opacity-70">({s.aqi_standard})</span></td>
                  <td className="px-4 py-3">{s.cpcb_aqi_estimate ?? '—'}</td>
                  <td className="px-4 py-3 font-semibold text-[#398F88]">{s.pm2_5 ?? '—'}</td>
                  <td className="px-4 py-3">{s.pm10 ?? '—'}</td>
                  <td className="px-4 py-3">{s.no2 ?? '—'} / {s.ozone ?? '—'}</td>
                  <td className="px-4 py-3">{s.temperature_c ?? '—'}°C · {s.humidity_pct ?? '—'}% RH</td>
                  <td className="px-4 py-3"><DataBadge type={s.aq_classification} small /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  )
}
