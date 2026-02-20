import { useEffect, useRef } from "react";
import type { Message } from "../hooks/useChat";
import AssistantMessage from "./AssistantMessage";
import ErrorAlert from "./ErrorAlert";
import ThinkingIndicator from "./ThinkingIndicator";
import UserMessage from "./UserMessage";

interface MessageListProps {
  messages: Message[];
  isLoading: boolean;
  error: string | null;
  onDismissError: () => void;
}

export default function MessageList({
  messages,
  isLoading,
  error,
  onDismissError,
}: MessageListProps) {
  const scrollRef = useRef<HTMLDivElement>(null);
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const container = scrollRef.current;
    if (container) {
      container.scrollTop = container.scrollHeight;
    }
  }, [messages, isLoading, error]);

  return (
    <div ref={scrollRef} className="flex-1 min-h-0 overflow-y-auto p-4 md:p-8 space-y-10 scroll-smooth">
      {messages.length === 0 && !isLoading && (
        <div className="flex items-center justify-center h-full text-gray-400 text-sm">
          Start a conversation by typing a message below.
        </div>
      )}

      {messages.map((msg) =>
        msg.role === "user" ? (
          <UserMessage key={msg.id} content={msg.content} />
        ) : (
          <AssistantMessage
            key={msg.id}
            content={msg.content}
            citations={msg.citations}
            actions={msg.actions}
          />
        ),
      )}

      {isLoading && !messages.some((m) => m.isStreaming && m.content) && (
        <ThinkingIndicator />
      )}

      {error && <ErrorAlert message={error} onDismiss={onDismissError} />}

      <div ref={bottomRef} />
    </div>
  );
}
