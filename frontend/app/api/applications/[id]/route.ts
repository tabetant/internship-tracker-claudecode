import { NextRequest, NextResponse } from "next/server"
import { supabaseAdmin } from "@/lib/supabase"

// PATCH /api/applications/:id — update status or notes
export async function PATCH(req: NextRequest, { params }: { params: { id: string } }) {
  const body = await req.json()
  const db = supabaseAdmin()

  const { data, error } = await db
    .from("applications")
    .update(body)
    .eq("id", params.id)
    .select()
    .single()

  if (error) return NextResponse.json({ error: error.message }, { status: 500 })
  return NextResponse.json(data)
}

// POST /api/applications/:id — create application row for a posting (posting_id = :id)
export async function POST(_req: NextRequest, { params }: { params: { id: string } }) {
  const db = supabaseAdmin()

  // Check it doesn't already exist
  const { data: existing } = await db
    .from("applications")
    .select("id")
    .eq("posting_id", params.id)
    .maybeSingle()

  if (existing) return NextResponse.json(existing)

  const { data, error } = await db
    .from("applications")
    .insert({ posting_id: params.id, status: "applied" })
    .select()
    .single()

  if (error) return NextResponse.json({ error: error.message }, { status: 500 })
  return NextResponse.json(data, { status: 201 })
}
