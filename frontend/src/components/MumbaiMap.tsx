import React, { useEffect, useRef } from 'react'
import L from 'leaflet'

interface MumbaiMapProps {
  locations: any[]
  incidents?: any[]
  darkMode: boolean
  mode?: 'overview' | 'traffic' | 'environment'
  showStations?: boolean
  showTraffic?: boolean
  showIncidents?: boolean
  height?: string
  onSelectLocation?: (loc: any) => void
}

function getTrafficColor(idx: number) {
  if (idx >= 75) return '#D66F68'
  if (idx >= 55) return '#D69C51'
  if (idx >= 30) return '#D8C6A3'
  return '#398F88'
}

function getAqColor(pm25: number) {
  if (pm25 >= 100) return '#D66F68'
  if (pm25 >= 60) return '#D69C51'
  if (pm25 >= 35) return '#D8C6A3'
  return '#398F88'
}

export const MumbaiMap: React.FC<MumbaiMapProps> = ({
  locations,
  incidents = [],
  darkMode,
  mode = 'overview',
  showStations = true,
  showTraffic = true,
  showIncidents = true,
  height = '420px',
  onSelectLocation,
}) => {
  const containerRef = useRef<HTMLDivElement | null>(null)
  const mapRef = useRef<L.Map | null>(null)
  const tileRef = useRef<L.TileLayer | null>(null)
  const layerGroupRef = useRef<L.LayerGroup | null>(null)

  useEffect(() => {
    if (!containerRef.current || mapRef.current) return
    const map = L.map(containerRef.current, {
      center: [19.076, 72.86],
      zoom: 11,
      zoomControl: true,
    })
    mapRef.current = map
    layerGroupRef.current = L.layerGroup().addTo(map)
    return () => {
      map.remove()
      mapRef.current = null
    }
  }, [])

  useEffect(() => {
    const map = mapRef.current
    if (!map) return
    if (tileRef.current) map.removeLayer(tileRef.current)
    const tileUrl = darkMode
      ? 'https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png'
      : 'https://{s}.basemaps.cartocdn.com/light_all/{z}/{x}/{y}{r}.png'
    tileRef.current = L.tileLayer(tileUrl, {
      attribution: '&copy; OpenStreetMap &copy; CARTO',
      maxZoom: 18,
    }).addTo(map)
  }, [darkMode])

  useEffect(() => {
    const group = layerGroupRef.current
    if (!group) return
    group.clearLayers()

    if (showTraffic || showStations) {
      locations.forEach((loc) => {
        if (typeof loc.latitude !== 'number' || typeof loc.longitude !== 'number') return
        const cong = loc.traffic?.congestion_index ?? 0
        const pm25 = loc.air_quality?.pm2_5 ?? 0
        const color =
          mode === 'traffic'
            ? getTrafficColor(cong)
            : mode === 'environment'
            ? getAqColor(pm25)
            : '#398F88'

        if (showTraffic && (mode === 'traffic' || mode === 'overview')) {
          L.circle([loc.latitude, loc.longitude], {
            radius: Math.max(600, cong * 22),
            color,
            fillColor: color,
            fillOpacity: mode === 'traffic' ? 0.28 : 0.14,
            weight: 1.5,
          }).addTo(group)
        }

        const marker = L.circleMarker([loc.latitude, loc.longitude], {
          radius: 9,
          color: '#FFFFFF',
          weight: 2,
          fillColor: color,
          fillOpacity: 0.95,
        })
        const popupHtml = `
          <div style="min-width:190px;font-family:Inter,sans-serif;font-size:12px;color:#17242B">
            <div style="font-weight:700;font-size:13px;margin-bottom:4px">${loc.name}</div>
            <div style="color:#344D5A;margin-bottom:6px">${loc.zone} · ${loc.corridor_name || ''}</div>
            ${loc.weather ? `<div>🌡️ <b>${loc.weather.temperature_c ?? '-'}°C</b> · ${loc.weather.condition ?? ''} <span style="font-size:10px;color:#398F88">[${loc.weather.classification}]</span></div>` : ''}
            ${loc.air_quality ? `<div>💨 AQI <b>${loc.air_quality.aqi_value ?? '-'}</b> · PM2.5 <b>${loc.air_quality.pm2_5 ?? '-'}</b> µg/m³</div>` : ''}
            ${loc.traffic ? `<div>🚦 Congestion <b>${loc.traffic.congestion_index}/100</b> · ${loc.traffic.avg_speed_kmh} km/h <span style="font-size:10px;color:#D69C51">[${loc.traffic.classification}]</span></div>` : ''}
          </div>
        `
        marker.bindPopup(popupHtml)
        if (onSelectLocation) {
          marker.on('click', () => onSelectLocation(loc))
        }
        marker.addTo(group)
      })
    }

    if (showIncidents && incidents.length > 0) {
      incidents.forEach((inc) => {
        if (typeof inc.latitude !== 'number' || typeof inc.longitude !== 'number') return
        const incMarker = L.circleMarker([inc.latitude + 0.008, inc.longitude + 0.008], {
          radius: 7,
          color: '#17242B',
          weight: 2,
          fillColor: inc.severity === 'critical' ? '#D66F68' : '#D69C51',
          fillOpacity: 1,
        })
        incMarker.bindPopup(`
          <div style="min-width:180px;font-family:Inter,sans-serif;font-size:12px;color:#17242B">
            <div style="font-weight:700;color:#D66F68">⚠ ${inc.title}</div>
            <div style="margin-top:4px">${inc.description}</div>
            <div style="margin-top:4px;font-size:10px;color:#344D5A">${inc.reported_at_ist || ''}</div>
          </div>
        `)
        incMarker.addTo(group)
      })
    }
  }, [locations, incidents, mode, showStations, showTraffic, showIncidents, onSelectLocation])

  return (
    <div
      ref={containerRef}
      style={{ height }}
      className="w-full rounded-xl overflow-hidden border border-[#D4DFDB] dark:border-[#263842]"
    />
  )
}
