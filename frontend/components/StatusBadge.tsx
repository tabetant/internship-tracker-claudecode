"use client"
import { AppStatus } from "@/lib/supabase"

const CONFIG: Record<AppStatus, { label: string; classes: string }> = {
  not_applied:  { label: "Not Applied",  classes: "bg-zinc-800 text-zinc-400 border-zinc-700" },
  applied:      { label: "Applied",      classes: "bg-blue-950 text-blue-300 border-blue-800" },
  interviewing: { label: "Interviewing", classes: "bg-yellow-950 text-yellow-300 border-yellow-800" },
  offer:        { label: "Offer",        classes: "bg-green-950 text-green-300 border-green-800" },
  rejected:     { label: "Rejected",     classes: "bg-red-950 text-red-400 border-red-900" },
  withdrawn:    { label: "Withdrawn",    classes: "bg-zinc-900 text-zinc-500 border-zinc-800" },
}

export function StatusBadge({ status }: { status: AppStatus }) {
  const { label, classes } = CONFIG[status] ?? CONFIG.not_applied
  return (
    <span className={`inline-flex items-center px-2 py-0.5 rounded-md text-xs font-medium border ${classes}`}>
      {label}
    </span>
  )
}

export const STATUS_OPTIONS = Object.entries(CONFIG).map(([value, { label }]) => ({ value: value as AppStatus, label }))
