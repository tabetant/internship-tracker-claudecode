import { createClient } from "@/lib/supabase/server"
import { ApplicationsTable, type ApplicationRow } from "@/components/ApplicationsTable"

export const revalidate = 0
export const dynamic = "force-dynamic"

export default async function DashboardPage() {
  const supabase = createClient()

  const { data, error } = await supabase
    .from("applications")
    .select(
      `id, posting_id, status, cold_email_subject, cold_email_body, linkedin_note,
       outreach_sent, outreach_date, created_at,
       postings:posting_id!inner ( id, company, role, url, ai_score, location, eligible, priority_source )`,
    )
    .eq("postings.eligible", true)
    .order("created_at", { ascending: false })
    .limit(500)

  if (error) {
    return (
      <div className="min-h-screen bg-zinc-950 text-zinc-100 flex items-center justify-center p-6">
        <div className="rounded-md border border-red-500/30 bg-red-500/10 p-4 text-sm text-red-300 font-mono">
          Failed to load applications: {error.message}
        </div>
      </div>
    )
  }

  const rows = (data ?? []) as unknown as ApplicationRow[]

  return (
    <div className="min-h-screen bg-zinc-950 text-zinc-100">
      <header className="border-b border-zinc-800 px-6 py-5">
        <div className="mx-auto max-w-7xl">
          <h1 className="text-lg font-semibold tracking-tight">Review dashboard</h1>
          <p className="mt-0.5 text-xs text-zinc-500">
            {rows.length} application{rows.length === 1 ? "" : "s"} — localhost only
          </p>
        </div>
      </header>
      <main className="mx-auto max-w-7xl px-6 py-6">
        <ApplicationsTable initialRows={rows} />
      </main>
    </div>
  )
}
