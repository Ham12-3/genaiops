import { ChatsCircle, FileText } from "@phosphor-icons/react";

interface CitationChipProps {
  source: string;
}

export default function CitationChip({ source }: CitationChipProps) {
  const isChannel = source.startsWith("#");
  const Icon = isChannel ? ChatsCircle : FileText;

  return (
    <button className="group flex items-center gap-1.5 bg-white border border-gray-200 hover:border-gray-300 hover:bg-gray-50 px-3 py-1.5 rounded-full text-xs transition-all shadow-sm">
      <Icon
        size={14}
        className="text-gray-400 group-hover:text-gray-600 transition-colors"
      />
      <span className="text-gray-600 font-medium">{source}</span>
    </button>
  );
}
