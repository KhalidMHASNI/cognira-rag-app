"use client";

import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import type { SourceTarget } from "@/components/documents/source-viewer";
import { Star, glazeFor } from "@/components/zellij";
import { cn, type ChatMessage, type Source } from "@/lib/utils";

interface MessageProps {
  message: ChatMessage;
  /** Makes citation targets unique on the page. */
  id: string;
  pending?: boolean;
  onOpenSource: (target: SourceTarget) => void;
}

function toTarget(source: Source): SourceTarget {
  return { documentId: source.document_id, filename: source.filename, page: source.page, quote: source.content };
}

/** Turns [2] into a link the renderer draws as a tile. Code is left alone. */
function linkCitations(markdown: string, id: string, total: number) {
  return markdown
    .split(/(```[\s\S]*?(?:```|$)|`[^`]*`)/)
    .map((part, i) =>
      i % 2
        ? part
        : part.replace(/\[(\d+)\](?!\()/g, (match, n) =>
            Number(n) >= 1 && Number(n) <= total ? `[${n}](#${id}-${n})` : match,
          ),
    )
    .join("");
}

export function Message({ message, id, pending, onOpenSource }: MessageProps) {
  if (message.role === "user") {
    return (
      <h2 dir="auto" className="whitespace-pre-wrap text-balance font-display text-2xl leading-snug sm:text-3xl">
        {message.content}
      </h2>
    );
  }

  const sources = message.sources ?? [];
  const isTable = /^\|.*\|$/m.test(message.content); // a comparison needs the full width

  return (
    <div className={cn("mt-6 grid gap-8", !isTable && "xl:grid-cols-[minmax(0,1fr)_19rem] xl:gap-12 print:block")}>
      <div dir="auto" className={cn("answer min-w-0", !isTable && "max-w-[68ch]")}>
        {pending && !message.content && (
          <p role="status" className="flex items-center gap-3 text-muted-foreground">
            <Star size={20} className="star-turn text-primary" />
            {sources.length ? "Writing the answer" : "Searching your documents"}
          </p>
        )}
        <ReactMarkdown
          remarkPlugins={[remarkGfm]}
          components={{
            table: (props) => <div className="overflow-x-auto"><table>{props.children}</table></div>,
            a({ href, children }) {
              const source = href?.startsWith(`#${id}-`) ? sources[Number(href.slice(id.length + 2)) - 1] : undefined;
              if (!source) return <a href={href} target="_blank" rel="noreferrer">{children}</a>;
              return <Citation source={source} onOpen={() => onOpenSource(toTarget(source))}>{children}</Citation>;
            },
          }}
        >
          {linkCitations(message.content, id, sources.length)}
        </ReactMarkdown>
      </div>
      {sources.length > 0 && <Evidence sources={sources} wide={isTable} onOpenSource={onOpenSource} />}
    </div>
  );
}

function Citation({ source, onOpen, children }: { source: Source; onOpen: () => void; children: React.ReactNode }) {
  const { tile, ink } = glazeFor(source.document_id);
  return (
    <button
      onClick={onOpen}
      title={`Open ${source.filename}${source.page ? `, page ${source.page}` : ""}`}
      style={{ background: tile, color: ink }}
      className="mx-0.5 inline-grid h-5 min-w-5 -translate-y-0.5 place-items-center rounded-[5px] px-1 text-xs font-semibold leading-none"
    >
      {children}
    </button>
  );
}

function Evidence({ sources, wide, onOpenSource }: {
  sources: Source[];
  wide: boolean;
  onOpenSource: (target: SourceTarget) => void;
}) {
  return (
    <aside aria-label="Evidence">
      <h3 className="mb-2 text-sm font-semibold">Evidence</h3>
      <ol className={cn("grid gap-2", wide && "sm:grid-cols-2 xl:grid-cols-3")}>
        {sources.map((source, i) => {
          const { tile, ink } = glazeFor(source.document_id);
          return (
            <li key={source.chunk_id} className="break-inside-avoid">
              <button
                onClick={() => onOpenSource(toTarget(source))}
                className="flex h-full w-full flex-col rounded-lg border border-border bg-card p-3 text-start transition-colors hover:border-primary"
              >
                <span className="flex w-full items-center gap-2 text-sm font-medium">
                  <span
                    style={{ background: tile, color: ink }}
                    className="grid h-5 min-w-5 shrink-0 place-items-center rounded-[5px] px-1 text-xs font-semibold"
                  >
                    {i + 1}
                  </span>
                  <span className="truncate" title={source.filename}>{source.filename}</span>
                  {source.page != null && <span className="ml-auto shrink-0 text-muted-foreground">p. {source.page}</span>}
                </span>
                <span dir="auto" className="mt-2 line-clamp-4 w-full text-sm leading-relaxed text-muted-foreground print:line-clamp-none">{source.content}</span>
              </button>
            </li>
          );
        })}
      </ol>
    </aside>
  );
}
