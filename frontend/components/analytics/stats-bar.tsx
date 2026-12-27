"use client";

import type { CollectionStats } from "@/lib/utils";

interface Props {
  stats: CollectionStats;
}

export function StatsBar({ stats }: Props) {
  return (
    <div className="hidden md:flex items-center gap-3 text-[10px] text-muted-foreground">
      <span>{stats.total_documents} docs</span>
      <span>{stats.total_chunks} chunks</span>
      <span>{stats.total_conversations} chats</span>
    </div>
  );
}
