import React, { useEffect, useState } from 'react'
import { Bus, Train, TramFront } from 'lucide-react'
import { DataBadge, StatusBadge } from '../components/DataBadge'
import { api } from '../services/api'

const MODES = ['All', 'Bus', 'Metro', 'Suburban Rail']

export const MobilityPage: React.FC = () => {
  const [mode, setMode] = useState('All')
  const [data, setData] = useState<any>(null)

  useEffect(() => {
    api.mobility(mode).then(setData).catch(console.error)
  }, [mode])

  const routes = data?.routes || []
  const iconFor = (m: string) =>
    m === 'Metro' ? <TramFront className="h-4 w-4 text-[#398F88]" /> : m === 'Suburban Rail' ? <Train className="h-4 w-4 text-[#D8C6A3]" /> : <Bus className="h-4 w-4 text-[#D69C51]" />

  return (
    <div className="space-y-5">
      <div className="cp-card p-4 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-base font-semibold">Urban Mobility & Public Transport – Mumbai</h2>
          <p className="text-xs text-[#344D5A] dark:text-[#A5C8BB]/80 max-w-2xl">{data?.note}</p>
        </div>
        <div className="flex gap-1.5">
          {MODES.map((m) => (
            <button
              key={m}
              onClick={() => setMode(m)}
              className={`px-3 py-1.5 rounded-lg text-xs font-medium transition-colors ${
                mode === m
                  ? 'bg-[#398F88] text-white'
                  : 'cp-card-subtle hover:border-[#398F88]/50'
              }`}
            >
              {m}
            </button>
          ))}
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
        {routes.map((rt: any) => (
          <div key={rt.id} className="cp-card p-4 space-y-3">
            <div className="flex items-start justify-between gap-2">
              <div className="flex items-center gap-2.5">
                <div className="p-2 rounded-lg bg-[#344D5A]/15">{iconFor(rt.mode)}</div>
                <div>
                  <div className="text-xs font-bold text-[#398F88]">{rt.route_code}</div>
                  <div className="text-sm font-semibold leading-tight">{rt.operator} · {rt.mode}</div>
                </div>
              </div>
              <StatusBadge status={rt.service_status} />
            </div>

            <div className="text-xs font-medium">{rt.origin} → {rt.destination}</div>

            <div className="grid grid-cols-3 gap-2 text-center">
              <div className="cp-card-subtle p-2">
                <div className="text-[10px] opacity-70 uppercase">Headway</div>
                <div className="text-xs font-bold">{rt.scheduled_headway_min}m</div>
              </div>
              <div className="cp-card-subtle p-2">
                <div className="text-[10px] opacity-70 uppercase">Delay</div>
                <div className="text-xs font-bold text-[#D69C51]">+{rt.avg_delay_min}m</div>
              </div>
              <div className="cp-card-subtle p-2">
                <div className="text-[10px] opacity-70 uppercase">Load</div>
                <div className="text-xs font-bold">{rt.occupancy_pct}%</div>
              </div>
            </div>

            <div className="flex items-center justify-between pt-1 border-t border-[#DCE5E2] dark:border-[#22323B] text-[11px]">
              <span className="opacity-75">{rt.active_vehicles} vehicles · {rt.distance_km} km</span>
              <div className="flex gap-1">
                <DataBadge type="official_historical" small />
                <DataBadge type={rt.data_classification} small />
              </div>
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}
