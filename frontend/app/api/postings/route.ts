import { NextResponse } from "next/server"
import { supabaseAdmin } from "@/lib/supabase"

// GET /api/postings — eligible postings with their application row (if any)
export async function GET() {
  const db = supabaseAdmin()

  const { data, error } = await db
    .from("postings")
    .select("*, applications(id, status, outreach_sent, outreach_date, date_applied, cold_email_subject, cold_email_body, linkedin_note, notes)")
    .eq("eligible", true)
    .order("ai_score", { ascending: false })
    .order("date_found", { ascending: false })
    .limit(500)

  if (error) return NextResponse.json({ error: error.message }, { status: 500 })
  return NextResponse.json(data)
}
