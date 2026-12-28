import React from 'react'

const CLASS_STYLES: Record<string, { label: string; cls: string }> = {
  live_api: {
    label: 'LIVE API',
    cls: 'bg-[#398F88]/15 text-[#398F88] dark:text-[#A5C8BB] border-[#398F88]/30',
  },
  official_historical: {
    label: 'OFFICIAL STATIC',
    cls: 'bg-[#344D5A]/15 text-[#344D5A] dark:text-[#D8C6A3] border-[#344D5A]/30',
  },
  simulated: {
    label: 'SIMULATED',
    cls: 'bg-[#D69C51]/15 text-[#B47A2E] dark:text-[#D69C51] border-[#D69C51]/35',
  },
  derived: {
    label: 'DERIVED ML',
    cls: 'bg-[#A5C8BB]/20 text-[#2C6E68] dark:text-[#A5C8BB] border-[#A5C8BB]/40',
  },
  unavailable: {
    label: 'UNAVAILABLE',
    cls: 'bg-[#D66F68]/15 text-[#D66F68] border-[#D66F68]/35',
  },
}

export const DataBadge: React.FC<{ type?: string; small?: boolean }> = ({ type = 'unavailable', small }) => {
  const cfg = CLASS_STYLES[type] || CLASS_STYLES.unavailable
  return (
    <span
      className={`inline-flex items-center gap-1 rounded-full border font-semibold tracking-wider uppercase ${
        small ? 'px-1.5 py-0.5 text-[9px]' : 'px-2 py-0.5 text-[10px]'
      } ${cfg.cls}`}
    >
      <span
        className={`rounded-full ${small ? 'h-1.5 w-1.5' : 'h-1.5 w-1.5'} ${
          type === 'live_api'
            ? 'bg-[#398F88] animate-pulse'
            : type === 'simulated'
            ? 'bg-[#D69C51]'
            : type === 'unavailable'
            ? 'bg-[#D66F68]'
            : 'bg-[#A5C8BB]'
        }`}
      />
      {cfg.label}
    </span>
  )
}

export const SeverityBadge: React.FC<{ severity: string }> = ({ severity }) => {
  const s = (severity || '').toLowerCase()
  const cls =
    s === 'critical'
      ? 'bg-[#D66F68]/20 text-[#D66F68] border-[#D66F68]/40'
      : s === 'high'
      ? 'bg-[#D66F68]/12 text-[#C85A53] dark:text-[#E5928C] border-[#D66F68]/30'
      : s === 'warning' || s === 'medium'
      ? 'bg-[#D69C51]/15 text-[#B47A2E] dark:text-[#D69C51] border-[#D69C51]/35'
      : 'bg-[#398F88]/15 text-[#398F88] border-[#398F88]/30'
  return (
    <span className={`inline-flex rounded-md border px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wide ${cls}`}>
      {severity}
    </span>
  )
}

export const StatusBadge: React.FC<{ status: string }> = ({ status }) => {
  const s = (status || '').toLowerCase()
  const cls =
    s === 'connected' || s === 'resolved' || s === 'on time' || s === 'success' || s === 'smooth'
      ? 'bg-[#398F88]/15 text-[#398F88] dark:text-[#A5C8BB] border-[#398F88]/30'
      : s === 'simulation_fallback' || s === 'acknowledged' || s === 'minor delay' || s === 'moderate' || s === 'awaiting_key'
      ? 'bg-[#D69C51]/15 text-[#B47A2E] dark:text-[#D69C51] border-[#D69C51]/35'
      : s === 'active' || s === 'failed' || s === 'unavailable' || s === 'severe' || s === 'disrupted' || s === 'heavy'
      ? 'bg-[#D66F68]/15 text-[#D66F68] border-[#D66F68]/35'
      : 'bg-[#344D5A]/15 text-[#344D5A] dark:text-[#D8C6A3] border-[#344D5A]/30'
  return (
    <span className={`inline-flex rounded-md border px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wide ${cls}`}>
      {status.replace(/_/g, ' ')}
    </span>
  )
}
