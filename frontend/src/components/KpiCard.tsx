import React from 'react'
import { DataBadge } from './DataBadge'

interface KpiCardProps {
  title: string
  value: string | number
  unit?: string
  subtitle?: string
  icon: React.ReactNode
  accent?: string
  classification?: string
}

export const KpiCard: React.FC<KpiCardProps> = ({
  title,
  value,
  unit,
  subtitle,
  icon,
  accent = '#398F88',
  classification,
}) => {
  return (
    <div className="cp-card p-4 flex flex-col justify-between gap-2.5 hover:border-[#398F88]/50 transition-all">
      <div className="flex items-start justify-between gap-2">
        <span className="text-xs font-medium uppercase tracking-wider text-[#344D5A] dark:text-[#A5C8BB]/80">
          {title}
        </span>
        <div
          className="p-2 rounded-lg shrink-0"
          style={{ backgroundColor: `${accent}1F`, color: accent }}
        >
          {icon}
        </div>
      </div>
      <div className="flex items-baseline gap-1.5">
        <span className="text-2xl font-bold tracking-tight text-[#17242B] dark:text-[#EDF1EF]">
          {value}
        </span>
        {unit && (
          <span className="text-xs font-medium text-[#344D5A] dark:text-[#A5C8BB]">
            {unit}
          </span>
        )}
      </div>
      <div className="flex items-center justify-between gap-2 flex-wrap">
        {subtitle && (
          <span className="text-xs text-[#344D5A]/80 dark:text-[#A5C8BB]/75 truncate">
            {subtitle}
          </span>
        )}
        {classification && <DataBadge type={classification} small />}
      </div>
    </div>
  )
}
