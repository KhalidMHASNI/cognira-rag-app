"use client";

import { useState } from "react";
import { Download, Link2, Printer, Share2 } from "lucide-react";
import { Modal } from "@/components/modal";
import { api, API_BASE } from "@/lib/utils";

const ROW = "flex w-full items-center gap-3 rounded-lg border border-border px-4 py-3 text-start text-sm font-medium transition-colors hover:border-primary";

export function ShareAnswer({ conversationId }: { conversationId: string }) {
  const [open, setOpen] = useState(false);
  const [link, setLink] = useState("");
  const [note, setNote] = useState("");

  async function share() {
    try {
      const { share_token } = await api<{ share_token: string }>(`/conversations/${conversationId}/share`, { method: "POST" });
      const url = `${location.origin}/shared/${share_token}`;
      setLink(url);
      // the clipboard needs https or localhost, the field below always works
      await navigator.clipboard?.writeText(url).then(() => setNote("Link copied."), () => {});
    } catch (e) {
      setNote((e as Error).message);
    }
  }

  async function unshare() {
    try {
      await api(`/conversations/${conversationId}/share`, { method: "DELETE" });
      setLink("");
      setNote("The link no longer works.");
    } catch (e) {
      setNote((e as Error).message);
    }
  }

  return (
    <>
      <button onClick={() => { setNote(""); setOpen(true); }} className="flex items-center gap-2 rounded-md px-3 py-2 text-sm font-medium transition-colors hover:bg-muted">
        <Share2 size={16} /> <span className="max-sm:sr-only">Share</span>
      </button>
      {open && (
        <Modal title="Share or export" onClose={() => setOpen(false)}>
          <div className="space-y-2 p-5">
            <button onClick={share} className={ROW}><Link2 size={18} /> Copy a link for colleagues</button>
            {link && <input readOnly value={link} aria-label="Link" onFocus={(e) => e.target.select()} className="w-full rounded-lg bg-muted px-3 py-2 text-sm" />}
            <a href={`${API_BASE}/conversations/${conversationId}/export`} className={ROW}><Download size={18} /> Download as Word</a>
            <button onClick={() => { setOpen(false); setTimeout(() => window.print(), 50); }} className={ROW}>
              <Printer size={18} /> Print or save as PDF
            </button>
            {note && <p role="status" className="text-sm">{note}</p>}
            <p className="pt-2 text-sm text-muted-foreground">
              Anyone in your team with the link can read this conversation and its quotes, also when they cannot open the collection.
            </p>
            <button onClick={unshare} className="text-sm text-danger hover:underline">Turn the link off</button>
          </div>
        </Modal>
      )}
    </>
  );
}
