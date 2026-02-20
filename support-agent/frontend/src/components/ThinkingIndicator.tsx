import { Sparkle } from "@phosphor-icons/react";

export default function ThinkingIndicator() {
  return (
    <div className="flex gap-4 max-w-3xl mx-auto w-full">
      <div className="flex-shrink-0 pt-1">
        <div className="w-7 h-7 rounded-lg border border-gray-200 bg-white flex items-center justify-center shadow-sm">
          <Sparkle size={18} weight="fill" className="text-gray-300" />
        </div>
      </div>
      <div className="flex-1 pt-1.5">
        <div className="flex space-x-1">
          <div className="w-1.5 h-1.5 bg-gray-300 rounded-full thinking-dot" />
          <div className="w-1.5 h-1.5 bg-gray-300 rounded-full thinking-dot" />
          <div className="w-1.5 h-1.5 bg-gray-300 rounded-full thinking-dot" />
        </div>
      </div>
    </div>
  );
}
