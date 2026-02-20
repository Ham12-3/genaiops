import { DotsThree } from "@phosphor-icons/react";

export default function ChatHeader() {
  return (
    <header className="h-16 flex items-center justify-between px-8 border-b border-border-light/50 bg-white/80 backdrop-blur-sm sticky top-0 z-10">
      <h2 className="text-sm font-medium text-gray-500">
        AI Support Assistant
      </h2>
      <div className="flex items-center gap-3">
        <span className="inline-flex items-center gap-1.5 px-2 py-1 rounded-md bg-green-50 text-green-700 text-xs font-medium border border-green-100">
          <div className="w-1.5 h-1.5 rounded-full bg-green-500" />
          Internal
        </span>
        <button className="text-gray-400 hover:text-gray-600 transition-colors">
          <DotsThree size={20} />
        </button>
      </div>
    </header>
  );
}
