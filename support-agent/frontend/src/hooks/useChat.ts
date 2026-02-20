import { useCallback, useRef, useState } from "react";
import { v4 as uuidv4 } from "uuid";
import { type Citation, streamMessage } from "../api";

export interface Message {
  id: string;
  role: "user" | "assistant";
  content: string;
  citations?: Citation[];
  actions?: Record<string, unknown>[];
  isStreaming?: boolean;
}

export function useChat() {
  const [messages, setMessages] = useState<Message[]>([]);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const sessionIdRef = useRef(uuidv4());

  const send = useCallback(async (text: string) => {
    const userMsg: Message = {
      id: uuidv4(),
      role: "user",
      content: text,
    };

    const assistantId = uuidv4();

    // Add user message and a placeholder assistant message for streaming
    setMessages((prev) => [
      ...prev,
      userMsg,
      { id: assistantId, role: "assistant", content: "", isStreaming: true },
    ]);
    setIsLoading(true);
    setError(null);

    try {
      await streamMessage(text, sessionIdRef.current, {
        onToken(token: string) {
          setMessages((prev) =>
            prev.map((m) =>
              m.id === assistantId
                ? { ...m, content: m.content + token }
                : m,
            ),
          );
        },

        onMetadata(data) {
          sessionIdRef.current = data.session_id;
          setMessages((prev) =>
            prev.map((m) =>
              m.id === assistantId
                ? { ...m, citations: data.citations, actions: data.actions }
                : m,
            ),
          );
        },

        onDone(data) {
          sessionIdRef.current = data.session_id;
          setMessages((prev) =>
            prev.map((m) =>
              m.id === assistantId
                ? {
                    ...m,
                    content: data.answer,
                    citations: data.citations,
                    actions: data.actions,
                    isStreaming: false,
                  }
                : m,
            ),
          );
        },

        onError(err: Error) {
          setError(err.message);
          // Remove the empty placeholder on error
          setMessages((prev) => prev.filter((m) => m.id !== assistantId));
        },
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Something went wrong");
      setMessages((prev) => prev.filter((m) => m.id !== assistantId));
    } finally {
      setIsLoading(false);
    }
  }, []);

  const clearError = useCallback(() => setError(null), []);

  const newChat = useCallback(() => {
    setMessages([]);
    setError(null);
    setIsLoading(false);
    sessionIdRef.current = uuidv4();
  }, []);

  return { messages, isLoading, error, send, clearError, newChat };
}
