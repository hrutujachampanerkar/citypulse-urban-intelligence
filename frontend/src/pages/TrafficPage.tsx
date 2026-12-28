import React, { useEffect, useState } from 'react'
import { Bar, BarChart, CartesianGrid, Cell, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { DataBadge, StatusBadge } from '../components/DataBadge'
import { MumbaiMap } from '../components/MumbaiMap'
import { api } from '../services/api'

const ZONES = ['All', 'South Mumbai', 'Western Suburbs', 'Central Suburbs', 'Harbour']
const CONDITIONS = ['All', 'Smooth', 'Moderate', 'Heavy', 'Severe']

const condColor = (idx: number) =>
  idx >= 75 ? '#D66F68' : idx >= 55 ? '#D69C51' : idx >= 30 ? '#D8C6A3' : '#398F88'

export const TrafficPage: React.FC<{ locationsData: any; darkMode: boolean }> = ({ locationsData, darkMode }) => {
  const [zone, setZone] = useState('All')
  const [condition, setCondition] = useState('All')
  const [hours, setHours] = useState(24)
  const [data, setData] = useState<any>(null)

  useEffect(() => {
    api.traffic(zone, condition, hours).then(setData).catch(console.error)
  }, [zone, condition, hours])

  const corridors = data?.corridors || []
  const trend = data?.trend || []
  const gridColor = darkMode ? '#22323B' : '#DCE5E2'
  const tickColor = darkMode ? '#A5C8BB' : '#344D5A'

  return (
    <div className="space-y-5">
      <div className="cp-card p-4 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-base font-semibold">Live Traffic Intelligence – Mumbai Corridors</h2>
          <p className="text-xs text-[#344D5A] dark:text-[#A5C8BB]/80">
            Configure <code className="px-1 rounded bg-[#344D5A]/15">TOMTOM_API_KEY</code> for live road flow; otherwise simulation fallback is transparently labelled.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <DataBadge type={data?.classification || 'simulated'} />
          <select value={zone} onChange={(e) => setZone(e.target.value)} className="cp-card-subtle px-2.5 py-1.5 text-xs outline-none">
            {ZONES.map((z) => <option key={z}>{z}</option>)}
          </select>
          <select value={condition} onChange={(e) => setCondition(e.target.value)} className="cp-card-subtle px-2.5 py-1.5 text-xs outline-none">
            {CONDITIONS.map((c) => <option key={c}>{c}</option>)}
          </select>
          <select value={hours} onChange={(e) => setHours(Number(e.target.value))} className="cp-card-subtle px-2.5 py-1.5 text-xs outline-none">
            <option value={12}>Last 12h</option>
            <option value={24}>Last 24h</option>
            <option value={48}>Last 48h</option>
          </select>
        </div>
      </div>

      {/* Legend */}
      <div className="flex flex-wrap items-center gap-4 text-xs px-1">
        <span className="font-medium text-[#344D5A] dark:text-[#A5C8BB]">Congestion Legend:</span>
        {[
          { label: 'Smooth (0–29)', color: '#398F88' },
          { label: 'Moderate (30–54)', color: '#D8C6A3' },
          { label: 'Heavy (55–74)', color: '#D69C51' },
          { label: 'Severe (75–100)', color: '#D66F68' },
        ].map((l) => (
          <span key={l.label} className="inline-flex items-center gap-1.5">
            <span className="h-2.5 w-2.5 rounded-full" style={{ backgroundColor: l.color }} />
            {l.label}
          </span>
        ))}
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-2 gap-5">
        <div className="cp-card p-4">
          <h3 className="text-sm font-semibold mb-3">Corridor Congestion Map</h3>
          <MumbaiMap
            locations={locationsData?.locations || []}
            incidents={locationsData?.incidents || []}
            darkMode={darkMode}
            mode="traffic"
            height="340px"
          />
        </div>
        <div className="cp-card p-4">
          <h3 className="text-sm font-semibold mb-3">Corridor Congestion Ranking</h3>
          <div className="h-[340px]">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={corridors} layout="vertical" margin={{ left: 20 }}>
                <CartesianGrid strokeDasharray="3 3" stroke={gridColor} />
                <XAxis type="number" domain={[0, 100]} tick={{ fill: tickColor, fontSize: 11 }} />
                <YAxis type="category" dataKey="location_name" width={125} tick={{ fill: tickColor, fontSize: 11 }} />
                <Tooltip contentStyle={{ backgroundColor: darkMode ? '#17242B' : '#FFF', borderColor: gridColor, fontSize: 12 }} />
                <Bar dataKey="congestion_index" name="Congestion Index" radius={[0, 4, 4, 0]}>
                  {corridors.map((c: any, idx: number) => (
                    <Cell key={idx} fill={condColor(c.congestion_index)} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      <div className="cp-card p-4">
        <h3 className="text-sm font-semibold mb-3">Congestion & Average Speed Trend</h3>
        <div className="h-60">
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={trend}>
              <CartesianGrid strokeDasharray="3 3" stroke={gridColor} />
              <XAxis dataKey="label" tick={{ fill: tickColor, fontSize: 10 }} interval="preserveStartEnd" />
              <YAxis tick={{ fill: tickColor, fontSize: 11 }} />
              <Tooltip contentStyle={{ backgroundColor: darkMode ? '#17242B' : '#FFF', borderColor: gridColor, fontSize: 12 }} />
              <Line type="monotone" dataKey="congestion_index" name="Congestion" stroke="#D69C51" strokeWidth={2.2} dot={false} />
              <Line type="monotone" dataKey="avg_speed_kmh" name="Speed (km/h)" stroke="#398F88" strokeWidth={2.2} dot={false} />
            </LineChart>
          </ResponsiveContainer>
        </div>
      </div>

      <div className="cp-card overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-xs text-left">
            <thead className="bg-[#F6F8F7] dark:bg-[#121D23] text-[#344D5A] dark:text-[#A5C8BB] uppercase tracking-wider text-[10px]">
              <tr>
                <th className="px-4 py-3">Location</th>
                <th className="px-4 py-3">Road Segment</th>
                <th className="px-4 py-3">Speed</th>
                <th className="px-4 py-3">Free-Flow</th>
                <th className="px-4 py-3">Congestion</th>
                <th className="px-4 py-3">Delay</th>
                <th className="px-4 py-3">Condition</th>
                <th className="px-4 py-3">Source</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#DCE5E2] dark:divide-[#22323B]">
              {corridors.map((c: any) => (
                <tr key={c.location_id} className="hover:bg-[#398F88]/5">
                  <td className="px-4 py-3 font-medium">{c.location_name}<div className="text-[10px] text-[#344D5A] dark:text-[#A5C8BB]/70">{c.zone}</div></td>
                  <td className="px-4 py-3">{c.road_segment}</td>
                  <td className="px-4 py-3 font-semibold">{c.avg_speed_kmh} km/h</td>
                  <td className="px-4 py-3">{c.free_flow_speed_kmh} km/h</td>
                  <td className="px-4 py-3 font-bold" style={{ color: condColor(c.congestion_index) }}>{c.congestion_index}/100</td>
                  <td className="px-4 py-3">+{c.delay_min} min</td>
                  <td className="px-4 py-3"><StatusBadge status={c.condition} /></td>
                  <td className="px-4 py-3"><DataBadge type={c.data_classification} small /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  )
}
