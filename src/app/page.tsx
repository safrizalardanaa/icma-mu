import fs from "node:fs";
import path from "node:path";
import { eq } from "drizzle-orm";
import { db } from "@/db";
import { presenterNotesTable, slideEditsTable } from "@/db/schema";

export const dynamic = "force-dynamic";

const DECK_KEY = "icma-mu-v1.4";

async function getInitialCloudState() {
  let savedEdits: Record<string, unknown> | null = null;
  const savedNotes: Record<number, string> = {};

  try {
    const editRows = await db
      .select()
      .from(slideEditsTable)
      .where(eq(slideEditsTable.deckKey, DECK_KEY))
      .limit(1);
    if (editRows.length > 0) {
      savedEdits = JSON.parse(editRows[0].payloadJson);
    }

    const noteRows = await db.select().from(presenterNotesTable);
    for (const r of noteRows) {
      savedNotes[r.slideIndex] = r.noteText;
    }
  } catch (err) {
    console.error("SSR DB load error (falling back to defaults):", err);
  }

  return { savedEdits, savedNotes };
}

export default async function HomePage() {
  const { savedEdits, savedNotes } = await getInitialCloudState();
  const deckBodyHtml = fs.readFileSync(
    path.join(process.cwd(), "src", "data", "deck-body.html"),
    "utf8"
  );

  const bootstrapScript = `window.SAVED_SLIDE_EDITS = ${JSON.stringify(
    savedEdits
  )}; window.SAVED_PRESENTER_NOTES = ${JSON.stringify(savedNotes)};`;

  return (
    <>
      <div
        id="deck-root"
        suppressHydrationWarning
        dangerouslySetInnerHTML={{ __html: deckBodyHtml }}
      />
      <script
        id="saved-slide-edits"
        dangerouslySetInnerHTML={{ __html: bootstrapScript }}
      />
      {/* eslint-disable @next/next/no-sync-scripts */}
      <script src="/assets/vendor/katex/katex.min.js" />
      <script src="/assets/vendor/katex/auto-render.min.js" />
      <script src="/assets/js/slide-editor.js" />
      <script src="/assets/js/deck-engine.js" />
      <script src="/assets/data/results-data.js" />
      <script src="/assets/js/results-charts.js" />
      <script src="/assets/js/presenter-notes.js" />
    </>
  );
}
