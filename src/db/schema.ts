import { pgTable, serial, integer, text, timestamp } from "drizzle-orm/pg-core";

export const slideEditsTable = pgTable("slide_edits", {
  id: serial("id").primaryKey(),
  deckKey: text("deck_key").notNull().unique(),
  payloadJson: text("payload_json").notNull(),
  updatedAt: timestamp("updated_at").defaultNow().notNull(),
});

export const presenterNotesTable = pgTable("presenter_notes", {
  id: serial("id").primaryKey(),
  slideIndex: integer("slide_index").notNull().unique(),
  noteText: text("note_text").notNull(),
  updatedAt: timestamp("updated_at").defaultNow().notNull(),
});
