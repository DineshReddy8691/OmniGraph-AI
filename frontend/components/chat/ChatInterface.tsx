"use client";
import { useState, useRef, useEffect } from "react";
import { Send, Loader2 } from "lucide-react";
import type { Message, Document } from "@/lib/types";
import { queryApi } from "@/lib/api";
import { MessageBubble } from "./MessageBubble";

let msgCounter = 0;
const nextId = () => `msg-${++msgCounter}`;

export function ChatInterface({ selectedDocIds }: { selectedDocIds: string[] }) {
  const [messages, setMessages] = useState<Message[]>([
    {
      id: nextId(),
      role: "assistant",
      content: "Hello! I'm OmniGraph AI — your enterprise knowledge copilot. Upload documents and ask me anything about them.",
      timestamp: new Date(),
    },
  ]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    const q = input.trim();
    if (!q || loading) return;

    const userMsg: Message = {
      id: nextId(),
      role: "user",
      content: q,
      timestamp: new Date(),
    };
    setMessages((prev) => [...prev, userMsg]);
    setInput("");
    setLoading(true);

    try {
      const result = await queryApi.ask(q, selectedDocIds.length ? selectedDocIds : undefined);
      const aiMsg: Message = {
        id: nextId(),
        role: "assistant",
        content: result.answer,
        timestamp: new Date(),
        queryResponse: result,
      };
      setMessages((prev) => [...prev, aiMsg]);
    } catch (err: unknown) {
      const errorMsg: Message = {
        id: nextId(),
        role: "assistant",
        content: `Error: ${err instanceof Error ? err.message : "Failed to get response"}`,
        timestamp: new Date(),
      };
      setMessages((prev) => [...prev, errorMsg]);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="flex flex-col h-full">
      <div className="flex-1 overflow-y-auto px-4 py-4 chat-scroll space-y-1">
        {messages.map((msg) => (
          <MessageBubble key={msg.id} message={msg} />
        ))}
        {loading && (
          <div className="flex gap-3 mb-4">
            <div className="w-8 h-8 rounded-full bg-accent flex items-center justify-center text-xs font-bold shrink-0">
              AI
            </div>
            <div className="bg-card border rounded-lg px-4 py-3 flex items-center gap-2 text-muted-foreground text-sm">
              <Loader2 className="h-4 w-4 animate-spin" />
              Thinking...
            </div>
          </div>
        )}
        <div ref={bottomRef} />
      </div>

      <form
        onSubmit={handleSubmit}
        className="border-t p-4 flex gap-2 bg-background"
      >
        <input
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder={
            selectedDocIds.length
              ? `Ask about ${selectedDocIds.length} selected document${selectedDocIds.length > 1 ? "s" : ""}...`
              : "Ask anything about your knowledge base..."
          }
          className="flex-1 bg-muted rounded-lg px-4 py-2 text-sm outline-none focus:ring-2 ring-primary/50"
          disabled={loading}
        />
        <button
          type="submit"
          disabled={loading || !input.trim()}
          className="bg-primary text-primary-foreground rounded-lg px-4 py-2 flex items-center gap-2 text-sm font-medium disabled:opacity-50 hover:bg-primary/90 transition-colors"
        >
          {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : <Send className="h-4 w-4" />}
          <span className="hidden md:inline">Send</span>
        </button>
      </form>
    </div>
  );
}
