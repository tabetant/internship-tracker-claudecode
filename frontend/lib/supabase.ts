import { createClient } from "@supabase/supabase-js"

const url = process.env.NEXT_PUBLIC_SUPABASE_URL!
const anonKey = process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY!
const serviceKey = process.env.SUPABASE_SERVICE_KEY!

// Browser client — uses anon key, safe to expose
export const supabase = createClient(url, anonKey)

// Server client — uses service key, only used in API routes
export const supabaseAdmin = () => createClient(url, serviceKey)

export type AppStatus = "not_applied" | "applied" | "interviewing" | "offer" | "rejected" | "withdrawn"

export interface Posting {
  id: string
  company: string
  role: string
  url: string
  source: string
  location: string
  ai_score: number
  date_found: string
  eligible: boolean
}

export interface Application {
  id: string
  posting_id: string
  status: AppStatus
  outreach_sent: boolean
  outreach_date: string | null
  date_applied: string | null
  cold_email_subject: string | null
  cold_email_body: string | null
  linkedin_note: string | null
  notes: string | null
  postings: Posting
}
