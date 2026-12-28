import React, { useCallback, useEffect, useState } from 'react'
import {
  Activity,
  BrainCircuit,
  Bus,
  Database,
  FileBarChart2,
  History,
  LayoutDashboard,
  Map,
  Menu,
  Moon,
  RefreshCw,
  ShieldAlert,
  Sun,
  TrafficCone,
  Wind,
  X,
} from 'lucide-react'
import { useCityPulseWebSocket } from './hooks/useWebSocket'
import { AlertsPage } from './pages/AlertsPage'
import { AnalyticsPage } from './pages/AnalyticsPage'
import { CityMapPage } from './pages/CityMapPage'
import { CommandCenter } from './pages/CommandCenter'
import { EnvironmentPage } from './pages/EnvironmentPage'
import { HistoricalPage } from './pages/HistoricalPage'
import { MobilityPage } from './pages/MobilityPage'
import { ReportsPage } from './pages/ReportsPage'
import { SourcesPage } from './pages/SourcesPage'
import { TrafficPage } from './pages/TrafficPage'
import { api } from './services/api'

const NAV_ITEMS = [
  { id: 'command', label: 'Command Center', icon: LayoutDashboard },
  { id: 'traffic', label: 'Traffic Intelligence', icon: TrafficCone },
  { id: 'environment', label: 'Environment & AQI', icon: Wind },
  { id: 'mobility', label: 'Urban Mobility', icon: Bus },
  { id: 'alerts', label: 'Alert Management', icon: ShieldAlert },
  { id: 'analytics', label: 'AI Analytics', icon: BrainCircuit },
  { id: 'map', label: 'City Map', icon: Map },
  { id: 'historical', label: 'Historical Trends', icon: History },
  { id: 'reports', label: 'MIS Reporting', icon: FileBarChart2 },
  { id: 'sources', label: 'Data Sources', icon: Database },
]

export function App() {
  const [activeTab, setActiveTab] = useState('command')
  const [darkMode, setDarkMode] = useState(() => {
    const saved = localStorage.getItem('citypulse-theme')
    return saved ? saved === 'dark' : true
  })
  const [sidebarOpen, setSidebarOpen] = useState(false)
  const [overview, setOverview] = useState<any>(null)
  const [locationsData, setLocationsData] = useState<any>(null)
  const [refreshing, setRefreshing] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [lastEvent, setLastEvent] = useState<string | null>(null)

  useEffect(() => {
    document.documentElement.classList.toggle('dark', darkMode)
    localStorage.setItem('citypulse-theme', darkMode ? 'dark' : 'light')
  }, [darkMode])

  const loadCoreData = useCallback(async () => {
    setRefreshing(true)
    setError(null)
    try {
      const [ov, locs] = await Promise.all([api.overview(), api.locations()])
      setOverview(ov)
      setLocationsData(locs)
    } catch (err: any) {
      setError(`Backend unreachable: ${err.message}. Start FastAPI on port 8000.`)
    } finally {
      setRefreshing(false)
    }
  }, [])

  useEffect(() => {
    loadCoreData()
  }, [loadCoreData])

  const { connected } = useCityPulseWebSocket(
    useCallback(
      (msg) => {
        if (msg.event === 'ingestion_update' || msg.event === 'alert_updated') {
          setLastEvent(`${msg.event.replace(/_/g, ' ')} at ${new Date().toLocaleTimeString('en-IN')}`)
          loadCoreData()
        }
      },
      [loadCoreData]
    )
  )

  const currentNav = NAV_ITEMS.find((n) => n.id === activeTab) || NAV_ITEMS[0]

  const renderPage = () => {
    switch (activeTab) {
      case 'traffic':
        return <TrafficPage locationsData={locationsData} darkMode={darkMode} />
      case 'environment':
        return <EnvironmentPage locationsData={locationsData} darkMode={darkMode} />
      case 'mobility':
        return <MobilityPage />
      case 'alerts':
        return <AlertsPage onAlertChange={loadCoreData} />
      case 'analytics':
        return <AnalyticsPage darkMode={darkMode} />
      case 'map':
        return <CityMapPage locationsData={locationsData} darkMode={darkMode} />
      case 'historical':
        return <HistoricalPage darkMode={darkMode} />
      case 'reports':
        return <ReportsPage />
      case 'sources':
        return <SourcesPage onRefreshed={loadCoreData} />
      default:
        return (
          <CommandCenter
            overview={overview}
            locationsData={locationsData}
            darkMode={darkMode}
            onNavigate={setActiveTab}
          />
        )
    }
  }

  return (
    <div className="min-h-screen flex bg-[#EDF1EF] dark:bg-[#10191E] text-[#17242B] dark:text-[#EDF1EF]">
      {/* Mobile overlay */}
      {sidebarOpen && (
        <div
          className="fixed inset-0 bg-black/50 z-30 lg:hidden"
          onClick={() => setSidebarOpen(false)}
        />
      )}

      {/* Sidebar */}
      <aside
        className={`fixed lg:sticky top-0 left-0 z-40 h-screen w-64 shrink-0 border-r border-[#D4DFDB] dark:border-[#22323B] bg-[#17242B] text-[#EDF1EF] flex flex-col transition-transform duration-200 ${
          sidebarOpen ? 'translate-x-0' : '-translate-x-full lg:translate-x-0'
        }`}
      >
        <div className="px-5 py-5 flex items-center justify-between border-b border-[#263842]">
          <div className="flex items-center gap-2.5">
            <div className="h-9 w-9 rounded-xl bg-[#398F88] flex items-center justify-center shadow-inner">
              <Activity className="h-5 w-5 text-white" />
            </div>
            <div>
              <div className="text-base font-bold tracking-tight leading-none">CityPulse</div>
              <div className="text-[10px] uppercase tracking-widest text-[#A5C8BB] mt-1">
                Mumbai Intelligence
              </div>
            </div>
          </div>
          <button className="lg:hidden text-[#A5C8BB]" onClick={() => setSidebarOpen(false)}>
            <X className="h-5 w-5" />
          </button>
        </div>

        <nav className="flex-1 overflow-y-auto px-3 py-4 space-y-1">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon
            const active = activeTab === item.id
            const badge =
              item.id === 'alerts' && overview?.kpis?.active_alerts > 0
                ? overview.kpis.active_alerts
                : null
            return (
              <button
                key={item.id}
                onClick={() => {
                  setActiveTab(item.id)
                  setSidebarOpen(false)
                }}
                className={`w-full flex items-center justify-between px-3 py-2.5 rounded-lg text-xs font-medium transition-colors ${
                  active
                    ? 'bg-[#398F88] text-white shadow-sm'
                    : 'text-[#A5C8BB]/85 hover:bg-[#22323B] hover:text-white'
                }`}
              >
                <span className="flex items-center gap-2.5">
                  <Icon className="h-4 w-4 shrink-0" />
                  {item.label}
                </span>
                {badge !== null && (
                  <span className="px-1.5 py-0.5 rounded-full bg-[#D66F68] text-white text-[10px] font-bold">
                    {badge}
                  </span>
                )}
              </button>
            )
          })}
        </nav>

        <div className="p-4 border-t border-[#263842] text-[11px] space-y-1.5">
          <div className="flex items-center justify-between">
            <span className="text-[#A5C8BB]/75">WebSocket Stream</span>
            <span className={`inline-flex items-center gap-1 font-semibold ${connected ? 'text-[#A5C8BB]' : 'text-[#D69C51]'}`}>
              <span className={`h-2 w-2 rounded-full ${connected ? 'bg-[#398F88] animate-pulse' : 'bg-[#D69C51]'}`} />
              {connected ? 'Live' : 'Reconnecting'}
            </span>
          </div>
          <div className="text-[10px] text-[#A5C8BB]/60">Display TZ: Asia/Kolkata (IST)</div>
        </div>
      </aside>

      {/* Main Content */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className="sticky top-0 z-20 h-16 px-4 lg:px-6 border-b border-[#D4DFDB] dark:border-[#22323B] bg-white/90 dark:bg-[#17242B]/90 backdrop-blur flex items-center justify-between gap-3">
          <div className="flex items-center gap-3 min-w-0">
            <button
              className="lg:hidden p-2 rounded-lg cp-card-subtle"
              onClick={() => setSidebarOpen(true)}
            >
              <Menu className="h-4 w-4" />
            </button>
            <div className="min-w-0">
              <h1 className="text-base font-bold truncate">{currentNav.label}</h1>
              <p className="text-[11px] text-[#344D5A] dark:text-[#A5C8BB]/75 truncate">
                Mumbai, Maharashtra · {lastEvent ? `Last stream event: ${lastEvent}` : `Last ingest: ${overview?.last_ingestion_ist || 'Loading...'}`}
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2 shrink-0">
            <button
              onClick={loadCoreData}
              disabled={refreshing}
              title="Refresh data"
              className="p-2 rounded-lg cp-card-subtle hover:border-[#398F88]/60"
            >
              <RefreshCw className={`h-4 w-4 ${refreshing ? 'animate-spin text-[#398F88]' : ''}`} />
            </button>
            <button
              onClick={() => setDarkMode((d) => !d)}
              title="Toggle Dark/Light mode"
              className="p-2 rounded-lg cp-card-subtle hover:border-[#398F88]/60"
            >
              {darkMode ? <Sun className="h-4 w-4 text-[#D8C6A3]" /> : <Moon className="h-4 w-4 text-[#344D5A]" />}
            </button>
          </div>
        </header>

        <main className="flex-1 p-4 lg:p-6 max-w-[1600px] w-full mx-auto">
          {error && (
            <div className="mb-4 p-3 rounded-lg bg-[#D66F68]/15 border border-[#D66F68]/35 text-xs text-[#D66F68]">
              {error}
            </div>
          )}
          {renderPage()}
        </main>
      </div>
    </div>
  )
}

export default App
