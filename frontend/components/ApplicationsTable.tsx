"use client"

import * as React from "react"
import { ChevronDown, ChevronRight, ExternalLink, Loader2, Save, Send, Star, Trash2 } from "lucide-react"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Select } from "@/components/ui/select"
import { Textarea } from "@/components/ui/textarea"
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table"
import { createClient } from "@/lib/supabase/client"
import { cn } from "@/lib/utils"

export type ApplicationStatus =
  | "new"
  | "outreach_drafted"
  | "outreach_sent"
  | "applied"
  | "rejected"

type PostingRef = {
  id: string
  company: string
  role: string
  url: string | null
  ai_score: number | null
  location: string | null
  eligible: boolean | null
  priority_source: boolean | null
}

export interface ApplicationRow {
  id: string
  posting_id: string
  status: ApplicationStatus
  cold_email_subject: string | null
  cold_email_body: string | null
  linkedin_note: string | null
  outreach_sent: boolean
  outreach_date: string | null
  created_at: string
  postings: PostingRef | null
}

const STATUS_OPTIONS: ApplicationStatus[] = [
  "new",
  "outreach_drafted",
  "outreach_sent",
  "applied",
  "rejected",
]

const FILTER_OPTIONS: Array<{ value: "all" | ApplicationStatus; label: string }> = [
  { value: "all", label: "All" },
  { value: "new", label: "New" },
  { value: "outreach_drafted", label: "Drafted" },
  { value: "outreach_sent", label: "Sent" },
  { value: "applied", label: "Applied" },
  { value: "rejected", label: "Rejected" },
]

type SortKey = "newest" | "score"

const SORT_OPTIONS: Array<{ value: SortKey; label: string }> = [
  { value: "newest", label: "Newest" },
  { value: "score", label: "Highest score" },
]

function formatStatus(status: ApplicationStatus): string {
  return status
    .split("_")
    .map((w) => w.charAt(0).toUpperCase() + w.slice(1))
    .join(" ")
}

function formatDate(iso: string | null): string {
  if (!iso) return "—"
  return new Date(iso).toLocaleDateString("en-CA", {
    year: "numeric",
    month: "short",
    day: "numeric",
  })
}

function scoreVariant(score: number | null): "success" | "warning" | "danger" | "default" {
  if (score === null) return "default"
  if (score >= 80) return "success"
  if (score >= 60) return "warning"
  return "danger"
}

function todayISO(): string {
  const d = new Date()
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`
}

interface ToastState {
  id: number
  message: string
}

export function ApplicationsTable({ initialRows }: { initialRows: ApplicationRow[] }) {
  const supabase = React.useMemo(() => createClient(), [])
  const [rows, setRows] = React.useState<ApplicationRow[]>(initialRows)
  const [filter, setFilter] = React.useState<"all" | ApplicationStatus>("all")
  const [sortKey, setSortKey] = React.useState<SortKey>("newest")
  const [expandedId, setExpandedId] = React.useState<string | null>(null)
  const [toasts, setToasts] = React.useState<ToastState[]>([])

  const pushToast = React.useCallback((message: string) => {
    const id = Date.now() + Math.random()
    setToasts((prev) => [...prev, { id, message }])
    setTimeout(() => {
      setToasts((prev) => prev.filter((t) => t.id !== id))
    }, 4000)
  }, [])

  const refetchRow = React.useCallback(
    async (applicationId: string) => {
      const { data, error } = await supabase
        .from("applications")
        .select(
          `id, posting_id, status, cold_email_subject, cold_email_body, linkedin_note,
           outreach_sent, outreach_date, created_at,
           postings:posting_id ( id, company, role, url, ai_score, location, eligible, priority_source )`,
        )
        .eq("id", applicationId)
        .single()

      if (error || !data) return
      const fresh = data as unknown as ApplicationRow
      setRows((prev) => prev.map((r) => (r.id === applicationId ? fresh : r)))
    },
    [supabase],
  )

  const updateStatus = React.useCallback(
    async (applicationId: string, nextStatus: ApplicationStatus) => {
      const snapshot = rows
      setRows((prev) =>
        prev.map((r) => (r.id === applicationId ? { ...r, status: nextStatus } : r)),
      )
      const { error } = await supabase
        .from("applications")
        .update({ status: nextStatus })
        .eq("id", applicationId)

      if (error) {
        setRows(snapshot)
        pushToast(`Failed to update status: ${error.message}`)
        return
      }
      await refetchRow(applicationId)
    },
    [rows, supabase, refetchRow, pushToast],
  )

  const deleteRow = React.useCallback(
    async (applicationId: string, postingId: string) => {
      const snapshot = rows
      setRows((prev) => prev.filter((r) => r.id !== applicationId))

      const { error: appErr } = await supabase
        .from("applications")
        .delete()
        .eq("id", applicationId)
      if (appErr) {
        setRows(snapshot)
        pushToast(`Failed to delete: ${appErr.message}`)
        return
      }

      const { error: postErr } = await supabase
        .from("postings")
        .update({ eligible: false, status: "filtered" })
        .eq("id", postingId)
      if (postErr) {
        // application is already gone; surface the partial-failure but don't restore
        pushToast(`Application deleted, but failed to mark posting ineligible: ${postErr.message}`)
      }
    },
    [rows, supabase, pushToast],
  )

  const visibleRows = React.useMemo(() => {
    const base = filter === "all" ? rows : rows.filter((r) => r.status === filter)
    const cmpSecondary =
      sortKey === "score"
        ? (a: ApplicationRow, b: ApplicationRow) =>
            (b.postings?.ai_score ?? -1) - (a.postings?.ai_score ?? -1)
        : (a: ApplicationRow, b: ApplicationRow) =>
            new Date(b.created_at).getTime() - new Date(a.created_at).getTime()
    // Priority postings are always pinned above non-priority, regardless of sort key.
    return [...base].sort((a, b) => {
      const ap = a.postings?.priority_source ? 1 : 0
      const bp = b.postings?.priority_source ? 1 : 0
      if (ap !== bp) return bp - ap
      return cmpSecondary(a, b)
    })
  }, [rows, filter, sortKey])

  const countFor = React.useCallback(
    (value: "all" | ApplicationStatus) =>
      value === "all" ? rows.length : rows.filter((r) => r.status === value).length,
    [rows],
  )

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-3">
        <div className="flex flex-wrap items-center gap-2">
          {FILTER_OPTIONS.map((opt) => {
          const active = filter === opt.value
          return (
            <button
              key={opt.value}
              type="button"
              onClick={() => setFilter(opt.value)}
              className={cn(
                "inline-flex h-11 items-center gap-2 rounded-full border px-4 text-sm font-medium transition-colors",
                active
                  ? "border-zinc-600 bg-zinc-700 text-white"
                  : "border-zinc-800 bg-zinc-900 text-zinc-400 hover:border-zinc-700 hover:text-zinc-200",
              )}
            >
              {opt.label}
              <span
                className={cn(
                  "tabular-nums text-xs",
                  active ? "text-zinc-300" : "text-zinc-500",
                )}
              >
                {countFor(opt.value)}
              </span>
            </button>
          )
        })}
        </div>
        <div className="ml-auto flex items-center gap-2">
          <label className="text-xs uppercase tracking-wider text-zinc-500">Sort</label>
          <Select
            value={sortKey}
            onChange={(e) => setSortKey(e.target.value as SortKey)}
            className="min-w-[160px]"
          >
            {SORT_OPTIONS.map((o) => (
              <option key={o.value} value={o.value}>
                {o.label}
              </option>
            ))}
          </Select>
        </div>
      </div>

      <div className="overflow-hidden rounded-xl border border-zinc-800 bg-zinc-950">
        <Table>
          <TableHeader>
            <TableRow className="hover:bg-transparent">
              <TableHead className="w-10" />
              <TableHead>Company</TableHead>
              <TableHead>Role</TableHead>
              <TableHead className="w-40">Location</TableHead>
              <TableHead className="w-24">Score</TableHead>
              <TableHead className="w-48">Status</TableHead>
              <TableHead className="w-40">Created</TableHead>
              <TableHead className="w-24" />
            </TableRow>
          </TableHeader>
          <TableBody>
            {visibleRows.length === 0 ? (
              <TableRow>
                <TableCell colSpan={8} className="py-12 text-center text-sm text-zinc-500">
                  No applications match this filter.
                </TableCell>
              </TableRow>
            ) : (
              visibleRows.map((row) => (
                <ApplicationRowView
                  key={row.id}
                  row={row}
                  expanded={expandedId === row.id}
                  onToggle={() => setExpandedId((prev) => (prev === row.id ? null : row.id))}
                  onStatusChange={(next) => updateStatus(row.id, next)}
                  onMutated={() => refetchRow(row.id)}
                  onError={pushToast}
                  onDelete={() => deleteRow(row.id, row.posting_id)}
                  supabase={supabase}
                  setRowLocal={(updater) =>
                    setRows((prev) => prev.map((r) => (r.id === row.id ? updater(r) : r)))
                  }
                />
              ))
            )}
          </TableBody>
        </Table>
      </div>

      <div className="pointer-events-none fixed bottom-4 right-4 z-50 flex flex-col gap-2">
        {toasts.map((t) => (
          <div
            key={t.id}
            className="pointer-events-auto rounded-md border border-red-500/40 bg-red-500/10 px-4 py-2 text-sm text-red-200 shadow-lg"
          >
            {t.message}
          </div>
        ))}
      </div>
    </div>
  )
}

interface ApplicationRowViewProps {
  row: ApplicationRow
  expanded: boolean
  onToggle: () => void
  onStatusChange: (next: ApplicationStatus) => Promise<void> | void
  onMutated: () => Promise<void> | void
  onError: (message: string) => void
  onDelete: () => Promise<void> | void
  supabase: ReturnType<typeof createClient>
  setRowLocal: (updater: (row: ApplicationRow) => ApplicationRow) => void
}

function ApplicationRowView({
  row,
  expanded,
  onToggle,
  onStatusChange,
  onMutated,
  onError,
  onDelete,
  supabase,
  setRowLocal,
}: ApplicationRowViewProps) {
  const posting = row.postings
  const [subject, setSubject] = React.useState(row.cold_email_subject ?? "")
  const [body, setBody] = React.useState(row.cold_email_body ?? "")
  const [linkedin, setLinkedin] = React.useState(row.linkedin_note ?? "")
  const [savingDrafts, setSavingDrafts] = React.useState(false)
  const [markingSent, setMarkingSent] = React.useState(false)
  const [sentSuccess, setSentSuccess] = React.useState(false)
  const [deleting, setDeleting] = React.useState(false)

  const handleDelete = async (e: React.MouseEvent) => {
    e.stopPropagation()
    const label = posting ? `${posting.company} — ${posting.role}` : "this posting"
    const ok = window.confirm(`Delete ${label}? This will hide it from the dashboard permanently.`)
    if (!ok) return
    setDeleting(true)
    await onDelete()
    // local state is removed by parent; no need to clear `deleting` if unmounted
  }

  React.useEffect(() => {
    setSubject(row.cold_email_subject ?? "")
    setBody(row.cold_email_body ?? "")
    setLinkedin(row.linkedin_note ?? "")
    setSentSuccess(false)
  }, [row.id, row.cold_email_subject, row.cold_email_body, row.linkedin_note])

  const handleSaveDrafts = async () => {
    setSavingDrafts(true)
    const patch = {
      cold_email_subject: subject || null,
      cold_email_body: body || null,
      linkedin_note: linkedin || null,
    }
    const prev = {
      cold_email_subject: row.cold_email_subject,
      cold_email_body: row.cold_email_body,
      linkedin_note: row.linkedin_note,
    }
    setRowLocal((r) => ({ ...r, ...patch }))
    const { error } = await supabase.from("applications").update(patch).eq("id", row.id)
    setSavingDrafts(false)
    if (error) {
      setRowLocal((r) => ({ ...r, ...prev }))
      onError(`Failed to save drafts: ${error.message}`)
      return
    }
    await onMutated()
  }

  const handleMarkSent = async () => {
    setMarkingSent(true)
    const today = todayISO()
    const prev = {
      status: row.status,
      outreach_sent: row.outreach_sent,
      outreach_date: row.outreach_date,
    }
    setRowLocal((r) => ({
      ...r,
      status: "outreach_sent",
      outreach_sent: true,
      outreach_date: today,
    }))
    const { error } = await supabase
      .from("applications")
      .update({
        status: "outreach_sent",
        outreach_sent: true,
        outreach_date: today,
      })
      .eq("id", row.id)
    if (error) {
      setRowLocal((r) => ({ ...r, ...prev }))
      setMarkingSent(false)
      onError(`Failed to mark as sent: ${error.message}`)
      return
    }
    await onMutated()
    setSentSuccess(true)
    setMarkingSent(false)
  }

  return (
    <>
      <TableRow
        className="cursor-pointer"
        onClick={onToggle}
        aria-expanded={expanded}
      >
        <TableCell className="w-10 pr-0">
          {expanded ? (
            <ChevronDown className="h-4 w-4 text-zinc-400" />
          ) : (
            <ChevronRight className="h-4 w-4 text-zinc-500" />
          )}
        </TableCell>
        <TableCell className="font-medium text-zinc-100">
          <div className="flex items-center gap-2">
            {posting?.priority_source ? (
              <span
                className="inline-flex items-center gap-1 rounded-md border border-amber-400/40 bg-amber-400/10 px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-wider text-amber-300"
                title="Priority source"
              >
                <Star className="h-3 w-3 fill-amber-300" />
                Priority
              </span>
            ) : null}
            <span>{posting?.company ?? "—"}</span>
          </div>
        </TableCell>
        <TableCell className="text-zinc-300">{posting?.role ?? "—"}</TableCell>
        <TableCell className="max-w-[200px] truncate text-sm text-zinc-400" title={posting?.location ?? undefined}>
          {posting?.location || "—"}
        </TableCell>
        <TableCell>
          {posting?.ai_score == null ? (
            <span className="text-xs text-zinc-500">—</span>
          ) : (
            <Badge variant={scoreVariant(posting.ai_score)}>{posting.ai_score}</Badge>
          )}
        </TableCell>
        <TableCell onClick={(e) => e.stopPropagation()}>
          <Select
            value={row.status}
            onChange={(e) => onStatusChange(e.target.value as ApplicationStatus)}
          >
            {STATUS_OPTIONS.map((s) => (
              <option key={s} value={s}>
                {formatStatus(s)}
              </option>
            ))}
          </Select>
        </TableCell>
        <TableCell className="text-xs text-zinc-400 whitespace-nowrap">
          {formatDate(row.created_at)}
        </TableCell>
        <TableCell className="w-24 text-right" onClick={(e) => e.stopPropagation()}>
          <div className="flex items-center justify-end gap-1">
            {posting?.url ? (
              <a
                href={posting.url}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex h-11 w-11 items-center justify-center rounded-md text-zinc-400 hover:bg-zinc-800 hover:text-white"
                aria-label="Open posting"
                title={posting.url}
              >
                <ExternalLink className="h-4 w-4" />
              </a>
            ) : null}
            <button
              type="button"
              onClick={handleDelete}
              disabled={deleting}
              className="inline-flex h-11 w-11 items-center justify-center rounded-md text-zinc-400 hover:bg-red-500/10 hover:text-red-300 disabled:opacity-50"
              aria-label="Delete posting"
              title="Delete posting"
            >
              {deleting ? (
                <Loader2 className="h-4 w-4 animate-spin" />
              ) : (
                <Trash2 className="h-4 w-4" />
              )}
            </button>
          </div>
        </TableCell>
      </TableRow>

      <tr className="border-b border-zinc-800/60">
        <td colSpan={8} className="p-0">
          <div
            className={cn(
              "grid overflow-hidden transition-all duration-150 ease-out",
              expanded ? "grid-rows-[1fr] opacity-100" : "grid-rows-[0fr] opacity-0",
            )}
          >
            <div className="min-h-0">
              <div className="space-y-4 bg-zinc-900/40 px-6 py-5">
                <div className="grid gap-4 md:grid-cols-2">
                  <div className="space-y-2">
                    <label className="text-xs font-medium uppercase tracking-wider text-zinc-400">
                      Cold email — subject
                    </label>
                    <Textarea
                      value={subject}
                      onChange={(e) => setSubject(e.target.value)}
                      rows={2}
                      placeholder="Subject line"
                    />
                  </div>
                  <div className="space-y-2">
                    <label className="text-xs font-medium uppercase tracking-wider text-zinc-400">
                      LinkedIn note
                    </label>
                    <Textarea
                      value={linkedin}
                      onChange={(e) => setLinkedin(e.target.value)}
                      rows={2}
                      placeholder="Short connection note"
                    />
                  </div>
                </div>
                <div className="space-y-2">
                  <label className="text-xs font-medium uppercase tracking-wider text-zinc-400">
                    Cold email — body
                  </label>
                  <Textarea
                    value={body}
                    onChange={(e) => setBody(e.target.value)}
                    rows={8}
                    placeholder="Email body"
                  />
                </div>

                <div className="flex flex-wrap items-center gap-3 pt-1">
                  <Button
                    variant="outline"
                    onClick={handleSaveDrafts}
                    disabled={savingDrafts}
                  >
                    {savingDrafts ? (
                      <Loader2 className="h-4 w-4 animate-spin" />
                    ) : (
                      <Save className="h-4 w-4" />
                    )}
                    Save drafts
                  </Button>
                  <Button
                    onClick={handleMarkSent}
                    disabled={markingSent || sentSuccess || row.outreach_sent}
                  >
                    {markingSent ? (
                      <Loader2 className="h-4 w-4 animate-spin" />
                    ) : (
                      <Send className="h-4 w-4" />
                    )}
                    {row.outreach_sent || sentSuccess ? "Sent" : "Mark as Sent"}
                  </Button>
                  {row.outreach_date && (
                    <span className="text-xs text-zinc-500">
                      Sent on {formatDate(row.outreach_date)}
                    </span>
                  )}
                </div>
              </div>
            </div>
          </div>
        </td>
      </tr>
    </>
  )
}
