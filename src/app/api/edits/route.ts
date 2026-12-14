import { NextResponse } from "next/server";
import { eq } from "drizzle-orm";
import { db } from "@/db";
import { slideEditsTable } from "@/db/schema";

export const dynamic = "force-dynamic";
const DECK_KEY = "icma-mu-v1.4";

export async function GET() {
  try {
    const rows = await db
      .select()
      .from(slideEditsTable)
      .where(eq(slideEditsTable.deckKey, DECK_KEY))
      .limit(1);
    if (!rows.length) {
      return NextResponse.json({ texts: {}, boxes: {}, images: [] });
    }
    const parsed = JSON.parse(rows[0].payloadJson);
    return NextResponse.json(parsed);
  } catch (err) {
    console.error("GET /api/edits error:", err);
    return NextResponse.json({ error: "Failed to load edits" }, { status: 500 });
  }
}

export async function POST(req: Request) {
  try {
    const body = await req.json();
    const payload = {
      texts: body && typeof body.texts === "object" ? body.texts : {},
      boxes: body && typeof body.boxes === "object" ? body.boxes : {},
      images: body && Array.isArray(body.images) ? body.images : [],
    };
    const payloadJson = JSON.stringify(payload);

    await db
      .insert(slideEditsTable)
      .values({ deckKey: DECK_KEY, payloadJson, updatedAt: new Date() })
      .onConflictDoUpdate({
        target: slideEditsTable.deckKey,
        set: { payloadJson, updatedAt: new Date() },
      });

    return NextResponse.json({ ok: true });
  } catch (err) {
    console.error("POST /api/edits error:", err);
    return NextResponse.json({ error: "Failed to save edits" }, { status: 500 });
  }
}

export async function DELETE() {
  try {
    await db.delete(slideEditsTable).where(eq(slideEditsTable.deckKey, DECK_KEY));
    return NextResponse.json({ ok: true });
  } catch (err) {
    console.error("DELETE /api/edits error:", err);
    return NextResponse.json({ error: "Failed to reset edits" }, { status: 500 });
  }
}
