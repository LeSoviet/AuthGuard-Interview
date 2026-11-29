import type { RuleReason } from "@/lib/api";

/**
 * Plain-language reason for each rule id. The API message stays on screen as
 * the office detail; this table only translates the id, never the decision.
 */
export const REASON_COPY: Record<string, string> = {
  R0: "Too short to bill. Choose a longer session.",
  R1: "No signed approval covers this patient on this date. The office needs to fix the authorization.",
  R2: "This date is covered, but this service is not listed on the approval. Ask the office to add it.",
  R3: "This week's approved time is already used up. Try a shorter session or another day.",
  R4: "Over the insurer's daily limit. Try a shorter session.",
  R5: "Needs a supervisor present and a signed note.",
  R6: "The approval ends soon. Plan the next sessions with the office.",
  R7: "At this pace the approved time runs out early. Check with the office.",
  R8: "No insurer rule is loaded for this service, so default counting was used. Ask the office to review.",
};

/** Human sentence first; unknown ids fall back to the API message. */
export function reasonText(reason: RuleReason): string {
  return REASON_COPY[reason.rule] ?? reason.message;
}
