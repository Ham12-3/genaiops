import { ArrowUp, ChartBar, Microphone, Paperclip, Ticket } from "@phosphor-icons/react";
import { useCallback, useRef, useState, type KeyboardEvent } from "react";

interface ChatInputProps {
  onSend: (text: string) => void;
  disabled?: boolean;
}

export default function ChatInput({ onSend, disabled }: ChatInputProps) {
  const [text, setText] = useState("");
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  const submit = useCallback(() => {
    const trimmed = text.trim();
    if (!trimmed || disabled) return;
    onSend(trimmed);
    setText("");
    if (textareaRef.current) {
      textareaRef.current.style.height = "auto";
    }
  }, [text, disabled, onSend]);

  const handleKeyDown = (e: KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      submit();
    }
  };

  const handleInput = () => {
    const el = textareaRef.current;
    if (el) {
      el.style.height = "auto";
      el.style.height = `${Math.min(el.scrollHeight, 200)}px`;
    }
  };

  return (
    <div className="flex-shrink-0 p-6 bg-white border-t border-gray-100">
      <div className="max-w-3xl mx-auto space-y-3">
        {/* Quick actions */}
        <div className="flex gap-2 overflow-x-auto pb-1 scrollbar-hide justify-center md:justify-start">
          <button
            type="button"
            onClick={() => onSend("Create new ticket")}
            disabled={disabled}
            className="flex-shrink-0 bg-white border border-gray-200 hover:border-gray-300 hover:bg-gray-50 hover:shadow-sm text-xs text-gray-600 px-3 py-1.5 rounded-full transition-all flex items-center gap-2 disabled:opacity-50"
          >
            <Ticket size={14} className="text-orange-500" />
            Create new ticket
          </button>
          <button
            type="button"
            onClick={() => onSend("Analyze error logs")}
            disabled={disabled}
            className="flex-shrink-0 bg-white border border-gray-200 hover:border-gray-300 hover:bg-gray-50 hover:shadow-sm text-xs text-gray-600 px-3 py-1.5 rounded-full transition-all flex items-center gap-2 disabled:opacity-50"
          >
            <ChartBar size={14} className="text-blue-500" />
            Analyze error logs
          </button>
        </div>

        {/* Input */}
        <div className="relative bg-white border border-gray-200 shadow-lg shadow-gray-200/50 rounded-2xl p-2 transition-all focus-within:ring-2 focus-within:ring-gray-100 focus-within:border-gray-300">
          <textarea
            ref={textareaRef}
            value={text}
            onChange={(e) => setText(e.target.value)}
            onKeyDown={handleKeyDown}
            onInput={handleInput}
            className="w-full bg-transparent border-none px-3 py-2 text-gray-900 placeholder-gray-400 focus:ring-0 resize-none min-h-[48px] text-[15px] leading-relaxed"
            placeholder="Ask follow-up..."
            rows={1}
            disabled={disabled}
          />
          <div className="flex items-center justify-between px-2 pb-1">
            <div className="flex items-center gap-2">
              <button
                type="button"
                className="p-1.5 text-gray-400 hover:text-gray-600 hover:bg-gray-100 rounded-lg transition-colors"
                title="Attach"
              >
                <Paperclip size={18} />
              </button>
              <button
                type="button"
                className="p-1.5 text-gray-400 hover:text-gray-600 hover:bg-gray-100 rounded-lg transition-colors"
                title="Voice"
              >
                <Microphone size={18} />
              </button>
            </div>
            <button
              type="button"
              onClick={submit}
              disabled={disabled || !text.trim()}
              className="bg-black text-white w-8 h-8 rounded-lg flex items-center justify-center hover:bg-gray-800 transition-colors shadow-sm disabled:opacity-50 disabled:cursor-not-allowed"
            >
              <ArrowUp size={14} weight="bold" />
            </button>
          </div>
        </div>

        <div className="text-center">
          <p className="text-[10px] text-gray-400">
            AI generated content may be inaccurate. Verify critical information.
          </p>
        </div>
      </div>
    </div>
  );
}
