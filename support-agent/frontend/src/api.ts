export interface Citation {
  source: string;
  chunk_id: string;
}

export interface ChatResponse {
  answer: string;
  citations: Citation[];
  actions: Record<string, unknown>[];
  session_id: string;
}

export interface StreamCallbacks {
  onToken: (token: string) => void;
  onMetadata: (data: {
    citations: Citation[];
    actions: Record<string, unknown>[];
    session_id: string;
    cached?: boolean;
  }) => void;
  onDone: (data: ChatResponse) => void;
  onError: (error: Error) => void;
}

/**
 * Parse an SSE stream from a fetch Response.
 *
 * SSE frames look like:
 *   event: token\n
 *   data: Hello\n
 *   \n                    <-- empty line = end of frame
 *
 * sse-starlette may use \r\n line endings, so we normalise first.
 */
export async function streamMessage(
  message: string,
  sessionId: string,
  callbacks: StreamCallbacks,
): Promise<void> {
  let res: Response;
  try {
    res = await fetch("/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message, session_id: sessionId }),
    });
  } catch (err) {
    callbacks.onError(
      err instanceof Error ? err : new Error("Network error"),
    );
    return;
  }

  if (!res.ok) {
    const body = await res.text().catch(() => "Unknown error");
    callbacks.onError(new Error(body || `Request failed (${res.status})`));
    return;
  }

  const reader = res.body?.getReader();
  if (!reader) {
    callbacks.onError(new Error("No response body"));
    return;
  }

  const decoder = new TextDecoder();
  let buffer = "";

  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;

      buffer += decoder.decode(value, { stream: true });

      // Split on double-newline (frame boundary), normalising \r\n to \n
      const normalised = buffer.replace(/\r\n/g, "\n").replace(/\r/g, "\n");
      const frames = normalised.split("\n\n");

      // Last element is either empty or an incomplete frame — keep as buffer
      buffer = frames.pop() ?? "";

      for (const frame of frames) {
        if (!frame.trim()) continue;

        let eventType = "";
        let data = "";

        for (const line of frame.split("\n")) {
          if (line.startsWith("event:")) {
            eventType = line.slice(6).trim();
          } else if (line.startsWith("data:")) {
            // Accumulate data lines (SSE spec: multi-line data joined with \n)
            data += (data ? "\n" : "") + line.slice(5);
            // Remove leading space after "data:" per SSE spec
            if (data.startsWith(" ")) data = data.slice(1);
          }
        }

        if (!eventType) continue;

        switch (eventType) {
          case "token":
            callbacks.onToken(data);
            break;
          case "metadata":
            try {
              callbacks.onMetadata(JSON.parse(data));
            } catch {
              /* ignore malformed metadata */
            }
            break;
          case "done":
            try {
              callbacks.onDone(JSON.parse(data));
            } catch {
              /* ignore malformed done */
            }
            break;
        }
      }
    }
  } finally {
    reader.releaseLock();
  }
}

/** Non-streaming fallback */
export async function sendMessage(
  message: string,
  sessionId: string,
): Promise<ChatResponse> {
  const res = await fetch("/chat/sync", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ message, session_id: sessionId }),
  });

  if (!res.ok) {
    const body = await res.text().catch(() => "Unknown error");
    throw new Error(body || `Request failed (${res.status})`);
  }

  return res.json() as Promise<ChatResponse>;
}
