"use client";

import { AnnouncementBar } from "@/components/arc/announcement-bar/announcement-bar";

const MESSAGES = [
  {
    id: "synthetic-data",
    message: "Demo only. Synthetic data. Letter text is sent to a third-party model.",
  },
];

/** Permanent demo notice: synthetic data only (PLAN.md, UI). */
export function DemoBanner() {
  return (
    <AnnouncementBar
      id="demo-notice"
      label="Demo notice"
      messages={MESSAGES}
      autoPlay={false}
      controls={false}
      dismissible={false}
    />
  );
}
