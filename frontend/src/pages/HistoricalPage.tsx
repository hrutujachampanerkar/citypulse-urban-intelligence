import React, { useEffect, useState } from 'react'
import { Bar, BarChart, CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { api } from '../services/api'

export const HistoricalPage: React.FC<{ darkMode: boolean }> = ({ darkMode }) => {
  const [days, setDays] = useState(7)
  const [data, setData] = useState<any>(null)

  useEffect(() => {
    api.historical(days).then(setData).catch(console.error)
  }, [days])

  const tod = data?.time_of_day || []
  const locComp = data?.location_comparison || []
  const gridColor = darkMode ? '#22323B' : '#DCE5E2'
  const tickColor = darkMode ? '#A5C8BB' : '#344D5A'

  return (
    <div className="space-y-5">
      <div className="cp-card p-4 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-base font-semibold">Historical Urban Data Analytics</h2>
          <p className="text-xs opacity-75">
            Time-of-day diurnal profiles and zone comparisons across {data?.total_traffic_records ?? 0} traffic & {data?.total_aq_records ?? 0} air quality records.
          </p>
        </div>
        <select value={days} onChange={(e) => setDays(Number(e.target.value))} className="cp-card-subtle px-3 py-1.5 text-xs outline-none">
          <option value={3}>Last 3 Days</option>
          <option value={7}>Last 7 Days</option>
          <option value={14}>Last 14 Days</option>
          <option value={30}>Last 30 Days</option>
        </select>
      </div>

      <div className="cp-card p-4">
        <h3 className="text-sm font-semibold mb-3">Average Time-of-Day Profile (IST 00:00 – 23:00)</h3>
        <div className="h-72">
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={tod}>
              <CartesianGrid strokeDasharray="3 3" stroke={gridColor} />
              <XAxis dataKey="hour" tick={{ fill: tickColor, fontSize: 11 }} />
              <YAxis tick={{ fill: tickColor, fontSize: 11 }} />
              <Tooltip contentStyle={{ backgroundColor: darkMode ? '#17242B' : '#FFF', borderColor: gridColor, fontSize: 12 }} />
              <Legend wrapperStyle={{ fontSize: 11 }} />
              <Line type="monotone" dataKey="avg_congestion" name="Avg Congestion (0-100)" stroke="#D69C51" strokeWidth={2.5} dot={false} />
              <Line type="monotone" dataKey="avg_pm25" name="Avg PM2.5 (µg/m³)" stroke="#398F88" strokeWidth={2.5} dot={false} />
            </LineChart>
          </ResponsiveContainer>
        </div>
      </div>

      <div className="cp-card p-4">
        <h3 className="text-sm font-semibold mb-3">Location-Wise Comparison: Congestion vs PM2.5</h3>
        <div className="h-72">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={locComp}>
              <CartesianGrid strokeDasharray="3 3" stroke={gridColor} />
              <XAxis dataKey="location" tick={{ fill: tickColor, fontSize: 10 }} angle={-15} textAnchor="end" height={55} />
              <YAxis tick={{ fill: tickColor, fontSize: 11 }} />
              <Tooltip contentStyle={{ backgroundColor: darkMode ? '#17242B' : '#FFF', borderColor: gridColor, fontSize: 12 }} />
              <Legend wrapperStyle={{ fontSize: 11 }} />
              <Bar dataKey="avg_congestion" name="Avg Congestion" fill="#D69C51" radius={[3, 3, 0, 0]} />
              <Bar dataKey="avg_pm25" name="Avg PM2.5" fill="#398F88" radius={[3, 3, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>
    </div>
  )
}
