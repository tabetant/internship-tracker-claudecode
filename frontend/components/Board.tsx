"use client"

import { useState, useCallback } from "react"
import { AppStatus, Application } from "@/lib/supabase"
import { StatusBadge, STATUS_OPTIONS } from "./StatusBadge"

// ─── helpers ──────────────────────────────────────────────────────────────────

const SOURCE_LABEL: Record<string, string> = {
  greenhouse: "GH", lever: "LV", linkedin: "LI",
  indeed: "IN", workday: "WD", yc: "YC", clnx: "UofT",
}

function shortDate(iso: string | null) {
  if (!iso) return "—"
  return new Date(iso).toLocaleDateString("en-CA", { month: "short", day: "numeric" })
}

function scoreColor(score: number) {
  if (score >= 85) return "text-green-400"
  if (score >= 70) return "text-yellow-400"
  return "text-zinc-500"
}

// ─── Row ──────────────────────────────────────────────────────────────────────

function Row({
  row,
  onStatusChange,
  onMarkApplied,
}: {
  row: RowData
  onStatusChange: (appId: string, status: AppStatus) => Promise<void>
  onMarkApplied: (postingId: string) => Promise<void>
}) {
  const [expanded, setExpanded] = useState(false)
  const [busy, setBusy] = useState(false)
  const [notes, setNotes] = useState(row.app?.notes ?? "")
  const [savingNotes, setSavingNotes] = useState(false)

  const handleStatus = async (e: React.ChangeEvent<HTMLSelectElement>) => {
    if (!row.app) return
    setBusy(true)
    await onStatusChange(row.app.id, e.target.value as AppStatus)
    setBusy(false)
  }

  const handleMarkApplied = async () => {
    setBusy(true)
    await onMarkApplied(row.postingId)
    setBusy(false)
  }

  const handleSaveNotes = async () => {
    if (!row.app) return
    setSavingNotes(true)
    await fetch(`/api/applications/${row.app.id}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ notes }),
    })
    setSavingNotes(false)
  }

  const status: AppStatus = row.app?.status ?? "not_applied"

  return (
    <>
      <tr
        className="border-b border-zinc-800/60 hover:bg-zinc-800/30 cursor-pointer transition-colors"
        onClick={() => setExpanded(v => !v)}
      >
        {/* Company + Role */}
        <td className="px-4 py-3">
          <div className="font-medium text-sm text-white leading-tight">{row.company}</div>
          <div className="text-xs text-zinc-400 mt-0.5 leading-tight">{row.role}</div>
        </td>

        {/* Source */}
        <td className="px-3 py-3 text-center">
          <span className="text-xs text-zinc-500 font-mono">{SOURCE_LABEL[row.source] ?? row.source}</span>
        </td>

        {/* Location */}
        <td className="px-3 py-3 text-xs text-zinc-400 max-w-[120px] truncate">{row.location || "—"}</td>

        {/* AI Score */}
        <td className="px-3 py-3 text-center">
          <span className={`text-sm font-semibold tabular-nums ${scoreColor(row.aiScore)}`}>
            {row.aiScore}
          </span>
        </td>

        {/* Found */}
        <td className="px-3 py-3 text-xs text-zinc-500 whitespace-nowrap">{shortDate(row.dateFound)}</td>

        {/* Status */}
        <td className="px-3 py-3" onClick={e => e.stopPropagation()}>
          {row.app ? (
            <select
              value={status}
              onChange={handleStatus}
              disabled={busy}
              className="bg-zinc-900 border border-zinc-700 text-xs rounded-md px-2 py-1.5 text-zinc-300 focus:outline-none focus:border-zinc-500 disabled:opacity-50 cursor-pointer"
            >
              {STATUS_OPTIONS.map(o => (
                <option key={o.value} value={o.value}>{o.label}</option>
              ))}
            </select>
          ) : (
            <button
              onClick={handleMarkApplied}
              disabled={busy}
              className="text-xs px-3 py-1.5 rounded-md border border-zinc-700 text-zinc-400 hover:border-blue-700 hover:text-blue-300 transition-colors disabled:opacity-50"
            >
              + Mark applied
            </button>
          )}
        </td>

        {/* Link */}
        <td className="px-3 py-3" onClick={e => e.stopPropagation()}>
          <a
            href={row.url}
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex items-center gap-1 text-xs px-2 py-1 rounded-md border border-zinc-700 text-zinc-400 hover:border-blue-600 hover:text-blue-300 hover:bg-blue-950/30 transition-colors whitespace-nowrap"
            title={row.url}
          >
            Apply ↗
          </a>
        </td>
      </tr>

      {/* Expanded detail row */}
      {expanded && (
        <tr className="bg-zinc-900/50 border-b border-zinc-800">
          <td colSpan={7} className="px-6 py-4">
            <div className="grid grid-cols-1 md:grid-cols-2 gap-6 text-xs text-zinc-400">

              {/* Outreach info */}
              {row.app && (
                <div className="space-y-2">
                  <p className="text-zinc-300 font-medium text-sm">Outreach</p>
                  <p>Email sent: <span className={row.app.outreach_sent ? "text-green-400" : "text-zinc-500"}>
                    {row.app.outreach_sent ? `Yes — ${shortDate(row.app.outreach_date)}` : "No"}
                  </span></p>

                  {row.app.cold_email_subject && (
                    <div className="mt-2">
                      <p className="text-zinc-500 mb-1">Subject</p>
                      <p className="text-zinc-300">{row.app.cold_email_subject}</p>
                    </div>
                  )}

                  {row.app.linkedin_note && (
                    <div className="mt-2">
                      <p className="text-zinc-500 mb-1">LinkedIn note ({row.app.linkedin_note.length} chars)</p>
                      <p className="text-zinc-300 italic">{row.app.linkedin_note}</p>
                    </div>
                  )}
                </div>
              )}

              {/* Posting URL */}
              <div className="space-y-1 col-span-full">
                <p className="text-zinc-500 text-xs">Posting URL</p>
                <a
                  href={row.url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="text-blue-400 hover:text-blue-300 text-xs break-all underline underline-offset-2"
                  onClick={e => e.stopPropagation()}
                >
                  {row.url}
                </a>
              </div>

              {/* Notes */}
              <div className="space-y-2">
                <p className="text-zinc-300 font-medium text-sm">Notes</p>
                <textarea
                  value={notes}
                  onChange={e => setNotes(e.target.value)}
                  onClick={e => e.stopPropagation()}
                  rows={3}
                  placeholder="Add notes..."
                  className="w-full bg-zinc-800 border border-zinc-700 rounded-md px-3 py-2 text-xs text-zinc-300 placeholder-zinc-600 focus:outline-none focus:border-zinc-500 resize-none"
                />
                {row.app && (
                  <button
                    onClick={(e) => { e.stopPropagation(); handleSaveNotes() }}
                    disabled={savingNotes}
                    className="text-xs px-3 py-1 rounded-md bg-zinc-700 hover:bg-zinc-600 text-zinc-300 transition-colors disabled:opacity-50"
                  >
                    {savingNotes ? "Saving…" : "Save notes"}
                  </button>
                )}
              </div>
            </div>
          </td>
        </tr>
      )}
    </>
  )
}

// ─── Types ────────────────────────────────────────────────────────────────────

interface RowData {
  postingId: string
  company: string
  role: string
  url: string
  source: string
  location: string
  aiScore: number
  dateFound: string
  app: Application["applications"] | null
}

type RawPosting = {
  id: string
  company: string
  role: string
  url: string
  source: string
  location: string
  ai_score: number
  date_found: string
  applications: Application[] | null
}

// ─── Board ────────────────────────────────────────────────────────────────────

export default function Board({ initialData }: { initialData: RawPosting[] }) {
  const [rows, setRows] = useState<RawPosting[]>(initialData)
  const [filter, setFilter] = useState<AppStatus | "all">("all")
  const [search, setSearch] = useState("")

  const buildRow = useCallback((p: RawPosting): RowData => ({
    postingId: p.id,
    company: p.company,
    role: p.role,
    url: p.url,
    source: p.source,
    location: p.location ?? "",
    aiScore: p.ai_score ?? 0,
    dateFound: p.date_found,
    app: p.applications?.[0] ?? null,
  }), [])

  const handleStatusChange = async (appId: string, status: AppStatus) => {
    await fetch(`/api/applications/${appId}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ status }),
    })
    setRows(prev => prev.map(p => {
      if (!p.applications?.[0] || p.applications[0].id !== appId) return p
      return { ...p, applications: [{ ...p.applications[0], status }] }
    }))
  }

  const handleMarkApplied = async (postingId: string) => {
    const res = await fetch(`/api/applications/${postingId}`, { method: "POST" })
    const app = await res.json()
    setRows(prev => prev.map(p =>
      p.id === postingId ? { ...p, applications: [{ ...app, status: "applied" as AppStatus }] } : p
    ))
  }

  // Stats
  const countByStatus = (s: AppStatus | "all") =>
    s === "all"
      ? rows.length
      : rows.filter(p => (p.applications?.[0]?.status ?? "not_applied") === s).length

  const filtered = rows
    .filter(p => {
      const status = p.applications?.[0]?.status ?? "not_applied"
      if (filter !== "all" && status !== filter) return false
      if (search) {
        const q = search.toLowerCase()
        return p.company.toLowerCase().includes(q) || p.role.toLowerCase().includes(q)
      }
      return true
    })

  const STATUS_TABS: { value: AppStatus | "all"; label: string }[] = [
    { value: "all", label: "All" },
    { value: "not_applied", label: "Not Applied" },
    { value: "applied", label: "Applied" },
    { value: "interviewing", label: "Interviewing" },
    { value: "offer", label: "Offer" },
    { value: "rejected", label: "Rejected" },
  ]

  return (
    <div className="min-h-screen bg-zinc-950 text-zinc-100">
      {/* Header */}
      <header className="border-b border-zinc-800 px-6 py-4">
        <div className="max-w-7xl mx-auto flex items-center justify-between">
          <div>
            <h1 className="text-lg font-semibold tracking-tight">Internship Tracker</h1>
            <p className="text-xs text-zinc-500 mt-0.5">{rows.length} eligible postings</p>
          </div>
          <input
            type="text"
            placeholder="Search company or role…"
            value={search}
            onChange={e => setSearch(e.target.value)}
            className="bg-zinc-900 border border-zinc-700 rounded-lg px-3 py-1.5 text-sm text-zinc-300 placeholder-zinc-600 focus:outline-none focus:border-zinc-500 w-56"
          />
        </div>
      </header>

      <main className="max-w-7xl mx-auto px-6 py-6">
        {/* Status filter tabs */}
        <div className="flex gap-1 mb-6 flex-wrap">
          {STATUS_TABS.map(tab => (
            <button
              key={tab.value}
              onClick={() => setFilter(tab.value)}
              className={`px-3 py-1.5 rounded-lg text-xs font-medium transition-colors ${
                filter === tab.value
                  ? "bg-zinc-700 text-white"
                  : "text-zinc-500 hover:text-zinc-300 hover:bg-zinc-800/60"
              }`}
            >
              {tab.label}
              <span className="ml-1.5 text-zinc-500 tabular-nums">{countByStatus(tab.value)}</span>
            </button>
          ))}
        </div>

        {/* Table */}
        <div className="rounded-xl border border-zinc-800 overflow-hidden">
          <table className="w-full text-sm">
            <thead>
              <tr className="bg-zinc-900 border-b border-zinc-800">
                <th className="px-4 py-3 text-left text-xs font-medium text-zinc-500 uppercase tracking-wider">Company / Role</th>
                <th className="px-3 py-3 text-center text-xs font-medium text-zinc-500 uppercase tracking-wider">Src</th>
                <th className="px-3 py-3 text-left text-xs font-medium text-zinc-500 uppercase tracking-wider">Location</th>
                <th className="px-3 py-3 text-center text-xs font-medium text-zinc-500 uppercase tracking-wider">Score</th>
                <th className="px-3 py-3 text-left text-xs font-medium text-zinc-500 uppercase tracking-wider">Found</th>
                <th className="px-3 py-3 text-left text-xs font-medium text-zinc-500 uppercase tracking-wider">Status</th>
                <th className="px-3 py-3" />
              </tr>
            </thead>
            <tbody>
              {filtered.length === 0 ? (
                <tr>
                  <td colSpan={7} className="px-4 py-12 text-center text-zinc-600 text-sm">
                    No postings match the current filter.
                  </td>
                </tr>
              ) : (
                filtered.map(p => (
                  <Row
                    key={p.id}
                    row={buildRow(p)}
                    onStatusChange={handleStatusChange}
                    onMarkApplied={handleMarkApplied}
                  />
                ))
              )}
            </tbody>
          </table>
        </div>

        <p className="text-xs text-zinc-600 mt-4">
          Click any row to expand outreach messages and notes.
        </p>
      </main>
    </div>
  )
}
