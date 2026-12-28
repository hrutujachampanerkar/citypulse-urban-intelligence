import React from 'react'
import {
  Activity,
  AlertTriangle,
  Bus,
  CloudRain,
  Database,
  Gauge,
  Thermometer,
  Wind,
} from 'lucide-react'
import {
  Area,
  AreaChart,
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { DataBadge, SeverityBadge, StatusBadge } from '../components/DataBadge'
import { KpiCard } from '../components/KpiCard'
import { MumbaiMap } from '../components/MumbaiMap'

interface Props {
  overview: any
  locationsData: any
  darkMode: boolean
  onNavigate: (tab: string) => void
}

export const CommandCenter: React.FC<Props> = ({ overview, locationsData, darkMode, onNavigate }) => {
  if (!overview) {
    return <div className="p-8 text-sm text-[#344D5A] dark:text-[#A5C8BB]">Loading Mumbai command center telemetry...</div>
  }
  const k = overview.kpis || {}
  const trend = overview.trend_24h || []
  const alerts = overview.recent_alerts || []
  const gridColor = darkMode ? '#22323B' : '#DCE5E2'
  const tickColor = darkMode ? '#A5C8BB' : '#344D5A'

  return (
    <div className="space-y-5">
      {/* KPI Grid */}
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        <KpiCard
          title="Temperature"
          value={k.temperature_c ?? '—'}
          unit="°C"
          subtitle={`${k.weather_condition || 'Monitoring'} · ${k.humidity_pct ?? '—'}% RH`}
          icon={<Thermometer className="h-4 w-4" />}
          accent="#398F88"
          classification={k.weather_classification}
        />
        <KpiCard
          title="Air Quality (AQI)"
          value={k.aqi_value ?? '—'}
          unit="US EPA"
          subtitle={`PM2.5: ${k.pm2_5 ?? '—'} µg/m³ · Wind ${k.wind_speed_kmh ?? '—'} km/h`}
          icon={<Wind className="h-4 w-4" />}
          accent={(k.aqi_value ?? 0) > 150 ? '#D66F68' : (k.aqi_value ?? 0) > 100 ? '#D69C51' : '#398F88'}
          classification={k.aq_classification}
        />
        <KpiCard
          title="Traffic Congestion"
          value={k.congestion_index ?? '—'}
          unit="/ 100"
          subtitle={`Avg speed: ${k.avg_speed_kmh ?? '—'} km/h across 8 corridors`}
          icon={<Gauge className="h-4 w-4" />}
          accent={(k.congestion_index ?? 0) >= 70 ? '#D66F68' : '#D69C51'}
          classification={k.traffic_classification}
        />
        <KpiCard
          title="Active Alerts"
          value={k.active_alerts ?? 0}
          subtitle={`${k.critical_alerts ?? 0} critical · ${k.sources_connected ?? 0}/${k.sources_total ?? 0} sources active`}
          icon={<AlertTriangle className="h-4 w-4" />}
          accent={(k.critical_alerts ?? 0) > 0 ? '#D66F68' : '#D69C51'}
          classification="derived"
        />
      </div>

      {/* Secondary Executive Strip */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <div className="cp-card p-3.5 flex items-center gap-3">
          <div className="p-2 rounded-lg bg-[#398F88]/15 text-[#398F88]"><CloudRain className="h-4 w-4" /></div>
          <div>
            <div className="text-[11px] uppercase tracking-wider text-[#344D5A] dark:text-[#A5C8BB]/80">Total Rainfall (8 zones)</div>
            <div className="text-base font-semibold">{k.rainfall_mm ?? 0} mm</div>
          </div>
        </div>
        <div className="cp-card p-3.5 flex items-center gap-3 cursor-pointer hover:border-[#398F88]/50" onClick={() => onNavigate('mobility')}>
          <div className="p-2 rounded-lg bg-[#D8C6A3]/20 text-[#B47A2E] dark:text-[#D8C6A3]"><Bus className="h-4 w-4" /></div>
          <div>
            <div className="text-[11px] uppercase tracking-wider text-[#344D5A] dark:text-[#A5C8BB]/80">Transit Routes Monitored</div>
            <div className="text-base font-semibold">{k.transit_routes ?? 0} routes · Avg delay {k.transit_avg_delay_min ?? 0} min</div>
          </div>
        </div>
        <div className="cp-card p-3.5 flex items-center gap-3 cursor-pointer hover:border-[#398F88]/50" onClick={() => onNavigate('sources')}>
          <div className="p-2 rounded-lg bg-[#398F88]/15 text-[#398F88]"><Database className="h-4 w-4" /></div>
          <div>
            <div className="text-[11px] uppercase tracking-wider text-[#344D5A] dark:text-[#A5C8BB]/80">Live APIs / Last Ingest</div>
            <div className="text-sm font-semibold">{k.sources_live_api ?? 0} live · {overview.last_ingestion_ist || 'Pending'}</div>
          </div>
        </div>
      </div>

      {/* Charts Row */}
      <div className="grid grid-cols-1 xl:grid-cols-2 gap-5">
        <div className="cp-card p-4">
          <div className="flex items-center justify-between mb-3">
            <div>
              <h3 className="text-sm font-semibold">24h Congestion & Speed Trend (IST)</h3>
              <p className="text-xs text-[#344D5A] dark:text-[#A5C8BB]/75">Mumbai arterial corridor average</p>
            </div>
            <DataBadge type={k.traffic_classification} small />
          </div>
          <div className="h-60">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={trend}>
                <defs>
                  <linearGradient id="congFill" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#D69C51" stopOpacity={0.35} />
                    <stop offset="95%" stopColor="#D69C51" stopOpacity={0.02} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke={gridColor} />
                <XAxis dataKey="label" tick={{ fill: tickColor, fontSize: 11 }} />
                <YAxis tick={{ fill: tickColor, fontSize: 11 }} />
                <Tooltip contentStyle={{ backgroundColor: darkMode ? '#17242B' : '#FFF', borderColor: gridColor, fontSize: 12 }} />
                <Area type="monotone" dataKey="congestion" name="Congestion (0-100)" stroke="#D69C51" fill="url(#congFill)" strokeWidth={2} />
                <Line type="monotone" dataKey="speed" name="Avg Speed (km/h)" stroke="#398F88" strokeWidth={2} dot={false} />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="cp-card p-4">
          <div className="flex items-center justify-between mb-3">
            <div>
              <h3 className="text-sm font-semibold">24h Air Quality Trend (PM2.5 & AQI)</h3>
              <p className="text-xs text-[#344D5A] dark:text-[#A5C8BB]/75">Citywide mean across 8 monitoring zones</p>
            </div>
            <DataBadge type={k.aq_classification} small />
          </div>
          <div className="h-60">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={trend}>
                <CartesianGrid strokeDasharray="3 3" stroke={gridColor} />
                <XAxis dataKey="label" tick={{ fill: tickColor, fontSize: 11 }} />
                <YAxis tick={{ fill: tickColor, fontSize: 11 }} />
                <Tooltip contentStyle={{ backgroundColor: darkMode ? '#17242B' : '#FFF', borderColor: gridColor, fontSize: 12 }} />
                <Line type="monotone" dataKey="pm25" name="PM2.5 (µg/m³)" stroke="#398F88" strokeWidth={2.5} dot={false} />
                <Line type="monotone" dataKey="aqi" name="AQI" stroke="#D66F68" strokeWidth={2} dot={false} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Map + Alerts */}
      <div className="grid grid-cols-1 xl:grid-cols-3 gap-5">
        <div className="cp-card p-4 xl:col-span-2">
          <div className="flex items-center justify-between mb-3">
            <div>
              <h3 className="text-sm font-semibold">Mumbai Urban Operations Overview</h3>
              <p className="text-xs text-[#344D5A] dark:text-[#A5C8BB]/75">Click any verified station marker for real-time telemetry</p>
            </div>
            <button
              onClick={() => onNavigate('map')}
              className="text-xs font-medium text-[#398F88] hover:underline"
            >
              Open Full Map →
            </button>
          </div>
          <MumbaiMap
            locations={locationsData?.locations || []}
            incidents={locationsData?.incidents || []}
            darkMode={darkMode}
            mode="overview"
            height="330px"
          />
        </div>

        <div className="cp-card p-4 flex flex-col">
          <div className="flex items-center justify-between mb-3">
            <h3 className="text-sm font-semibold flex items-center gap-1.5">
              <Activity className="h-4 w-4 text-[#D69C51]" /> Recent Urban Alerts
            </h3>
            <button onClick={() => onNavigate('alerts')} className="text-xs font-medium text-[#398F88] hover:underline">
              Manage →
            </button>
          </div>
          <div className="space-y-2.5 flex-1 overflow-y-auto max-h-[330px] pr-1">
            {alerts.length === 0 ? (
              <div className="text-xs text-[#344D5A] dark:text-[#A5C8BB] py-8 text-center">No active alerts detected.</div>
            ) : (
              alerts.map((a: any) => (
                <div key={a.id} className="cp-card-subtle p-3 space-y-1">
                  <div className="flex items-center justify-between gap-2">
                    <SeverityBadge severity={a.severity} />
                    <StatusBadge status={a.status} />
                  </div>
                  <div className="text-xs font-semibold leading-snug">{a.title}</div>
                  <div className="flex items-center justify-between text-[11px] text-[#344D5A] dark:text-[#A5C8BB]/75">
                    <span>{a.location_name}</span>
                    <span>{a.detected_at_ist?.slice(11, 16)} IST</span>
                  </div>
                </div>
              ))
            )}
          </div>
        </div>
      </div>
    </div>
  )
}
