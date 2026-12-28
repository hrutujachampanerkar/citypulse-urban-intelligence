import React, { useState } from 'react'
import { Layers, MapPin } from 'lucide-react'
import { DataBadge } from '../components/DataBadge'
import { MumbaiMap } from '../components/MumbaiMap'

export const CityMapPage: React.FC<{ locationsData: any; darkMode: boolean }> = ({ locationsData, darkMode }) => {
  const [showStations, setShowStations] = useState(true)
  const [showTraffic, setShowTraffic] = useState(true)
  const [showIncidents, setShowIncidents] = useState(true)
  const [selected, setSelected] = useState<any>(null)
  const [mapMode, setMapMode] = useState<'overview' | 'traffic' | 'environment'>('traffic')

  const locations = locationsData?.locations || []
  const incidents = locationsData?.incidents || []

  return (
    <div className="space-y-4">
      <div className="cp-card p-4 flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <Layers className="h-4 w-4 text-[#398F88]" />
          <h2 className="text-base font-semibold">Geospatial Intelligence – Mumbai Monitoring Network</h2>
        </div>
        <div className="flex flex-wrap items-center gap-3 text-xs">
          <label className="inline-flex items-center gap-1.5 cursor-pointer">
            <input type="checkbox" checked={showStations} onChange={(e) => setShowStations(e.target.checked)} className="accent-[#398F88]" />
            Stations
          </label>
          <label className="inline-flex items-center gap-1.5 cursor-pointer">
            <input type="checkbox" checked={showTraffic} onChange={(e) => setShowTraffic(e.target.checked)} className="accent-[#D69C51]" />
            Traffic Overlay
          </label>
          <label className="inline-flex items-center gap-1.5 cursor-pointer">
            <input type="checkbox" checked={showIncidents} onChange={(e) => setShowIncidents(e.target.checked)} className="accent-[#D66F68]" />
            Incidents ({incidents.length})
          </label>
          <select value={mapMode} onChange={(e) => setMapMode(e.target.value as any)} className="cp-card-subtle px-2.5 py-1 outline-none">
            <option value="overview">Overview Layer</option>
            <option value="traffic">Traffic Layer</option>
            <option value="environment">Air Quality Layer</option>
          </select>
        </div>
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-4 gap-5">
        <div className="xl:col-span-3">
          <MumbaiMap
            locations={locations}
            incidents={incidents}
            darkMode={darkMode}
            mode={mapMode}
            showStations={showStations}
            showTraffic={showTraffic}
            showIncidents={showIncidents}
            height="560px"
            onSelectLocation={setSelected}
          />
        </div>

        <div className="cp-card p-4 space-y-3 h-[560px] overflow-y-auto">
          <h3 className="text-sm font-semibold flex items-center gap-1.5">
            <MapPin className="h-4 w-4 text-[#398F88]" />
            {selected ? selected.name : 'Select a Location'}
          </h3>
          {selected ? (
            <div className="space-y-3 text-xs">
              <div className="cp-card-subtle p-3 space-y-1">
                <div className="font-semibold">{selected.zone}</div>
                <div className="opacity-75">{selected.corridor_name}</div>
                <div className="font-mono text-[10px] opacity-65">
                  {selected.latitude.toFixed(4)}° N, {selected.longitude.toFixed(4)}° E
                </div>
                <div className="opacity-75 pt-1">{selected.population_density_note}</div>
              </div>
              {selected.weather && (
                <div className="cp-card-subtle p-3 space-y-1">
                  <div className="flex justify-between items-center"><strong>Weather</strong><DataBadge type={selected.weather.classification} small /></div>
                  <div>{selected.weather.temperature_c}°C · {selected.weather.condition}</div>
                  <div>Humidity: {selected.weather.humidity_pct}%</div>
                </div>
              )}
              {selected.air_quality && (
                <div className="cp-card-subtle p-3 space-y-1">
                  <div className="flex justify-between items-center"><strong>Air Quality</strong><DataBadge type={selected.air_quality.classification} small /></div>
                  <div>AQI: {selected.air_quality.aqi_value} ({selected.air_quality.category})</div>
                  <div>PM2.5: {selected.air_quality.pm2_5} · PM10: {selected.air_quality.pm10}</div>
                </div>
              )}
              {selected.traffic && (
                <div className="cp-card-subtle p-3 space-y-1">
                  <div className="flex justify-between items-center"><strong>Traffic</strong><DataBadge type={selected.traffic.classification} small /></div>
                  <div>Congestion: {selected.traffic.congestion_index}/100 ({selected.traffic.condition})</div>
                  <div>Speed: {selected.traffic.avg_speed_kmh} km/h</div>
                </div>
              )}
            </div>
          ) : (
            <div className="space-y-2">
              {locations.map((loc: any) => (
                <button
                  key={loc.id}
                  onClick={() => setSelected(loc)}
                  className="w-full text-left cp-card-subtle p-2.5 hover:border-[#398F88]/60 transition-colors"
                >
                  <div className="text-xs font-semibold">{loc.name}</div>
                  <div className="text-[10px] opacity-70">{loc.zone} · {loc.latitude.toFixed(3)}°N, {loc.longitude.toFixed(3)}°E</div>
                </button>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
