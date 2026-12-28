"use client";

import type { CollectionStats } from "@/lib/utils";

interface Props {
  stats: CollectionStats;
}

function count(n: number, noun: string) {
  return `${n.toLocaleString("en")} ${noun}${n === 1 ? "" : "s"}`;
}

export function StatsBar({ stats }: Props) {
  return (
    <p className="hidden text-sm text-muted-foreground sm:block">
      {count(stats.total_documents, "document")}, {count(stats.total_chunks, "passage")}
    </p>
  );
}
