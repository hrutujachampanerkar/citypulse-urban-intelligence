import { useEffect, useRef, useState } from 'react'

export interface WsMessage {
  event: string
  timestamp_utc?: string
  data?: any
}

export function useCityPulseWebSocket(onEvent: (msg: WsMessage) => void) {
  const [connected, setConnected] = useState(false)
  const wsRef = useRef<WebSocket | null>(null)
  const retryRef = useRef<number>(1000)
  const onEventRef = useRef(onEvent)
  onEventRef.current = onEvent

  useEffect(() => {
    let active = true
    let timer: ReturnType<typeof setTimeout> | null = null

    const connect = () => {
      if (!active) return
      const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
      const wsUrl = `${protocol}//${window.location.host}/ws/citypulse`
      try {
        const ws = new WebSocket(wsUrl)
        wsRef.current = ws
        ws.onopen = () => {
          if (!active) return
          setConnected(true)
          retryRef.current = 1000
        }
        ws.onmessage = (evt) => {
          try {
            const parsed = JSON.parse(evt.data)
            onEventRef.current(parsed)
          } catch {
            // ignore non-json frames
          }
        }
        ws.onclose = () => {
          if (!active) return
          setConnected(false)
          timer = setTimeout(connect, retryRef.current)
          retryRef.current = Math.min(retryRef.current * 1.8, 15000)
        }
        ws.onerror = () => {
          ws.close()
        }
      } catch {
        setConnected(false)
        timer = setTimeout(connect, retryRef.current)
      }
    }

    connect()
    return () => {
      active = false
      if (timer) clearTimeout(timer)
      wsRef.current?.close()
    }
  }, [])

  return { connected }
}
