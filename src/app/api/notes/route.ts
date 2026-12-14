import { NextResponse } from "next/server";
import { db } from "@/db";
import { presenterNotesTable } from "@/db/schema";

export const dynamic = "force-dynamic";

export async function GET() {
  try {
    const rows = await db.select().from(presenterNotesTable);
    const notes: Record<number, string> = {};
    for (const r of rows) {
      notes[r.slideIndex] = r.noteText;
    }
    return NextResponse.json({ notes });
  } catch (err) {
    console.error("GET /api/notes error:", err);
    return NextResponse.json({ error: "Failed to load notes" }, { status: 500 });
  }
}

export async function POST(req: Request) {
  try {
    const body = await req.json();
    const slideIndex = Number(body?.slideIndex);
    const noteText = typeof body?.noteText === "string" ? body.noteText : "";
    if (!Number.isInteger(slideIndex) || slideIndex < 0 || slideIndex > 100) {
      return NextResponse.json({ error: "Invalid slideIndex" }, { status: 400 });
    }

    await db
      .insert(presenterNotesTable)
      .values({ slideIndex, noteText, updatedAt: new Date() })
      .onConflictDoUpdate({
        target: presenterNotesTable.slideIndex,
        set: { noteText, updatedAt: new Date() },
      });

    return NextResponse.json({ ok: true });
  } catch (err) {
    console.error("POST /api/notes error:", err);
    return NextResponse.json({ error: "Failed to save note" }, { status: 500 });
  }
}
