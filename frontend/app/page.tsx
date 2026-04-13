import { supabaseAdmin } from "@/lib/supabase"
import Board from "@/components/Board"

export const revalidate = 0  // always fetch fresh data

export default async function Home() {
  const db = supabaseAdmin()

  const { data, error } = await db
    .from("postings")
    .select("*, applications(id, status, outreach_sent, outreach_date, date_applied, cold_email_subject, cold_email_body, linkedin_note, notes)")
    .eq("eligible", true)
    .order("ai_score", { ascending: false })
    .limit(500)

  if (error) {
    return (
      <div className="min-h-screen bg-zinc-950 flex items-center justify-center">
        <div className="text-red-400 text-sm font-mono">
          DB error: {error.message}
        </div>
      </div>
    )
  }

  return <Board initialData={data ?? []} />
}
