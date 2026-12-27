import { ChatPanel } from "@/components/chat/chat-panel";
import { UploadPanel } from "@/components/documents/upload-panel";

export default function Home() {
  return (
    <div className="flex h-screen">
      <UploadPanel />
      <main className="flex-1 flex flex-col">
        <header className="border-b border-border px-6 py-3 flex items-center gap-3">
          <div className="w-8 h-8 rounded-lg bg-primary/10 flex items-center justify-center">
            <div className="w-3 h-3 rounded-full bg-primary" />
          </div>
          <div>
            <h1 className="text-sm font-semibold">Cognira</h1>
            <p className="text-xs text-muted-foreground">Intelligent RAG Platform</p>
          </div>
        </header>
        <ChatPanel />
      </main>
    </div>
  );
}
