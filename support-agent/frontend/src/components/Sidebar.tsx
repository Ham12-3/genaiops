import { Command, Gear, Plus } from "@phosphor-icons/react";

interface SidebarProps {
  onNewChat: () => void;
}

export default function Sidebar({ onNewChat }: SidebarProps) {
  return (
    <aside className="w-64 border-r border-border-light bg-surface-light/50 flex flex-col flex-shrink-0 z-20">
      {/* Logo */}
      <div className="p-4 h-16 flex items-center border-b border-transparent">
        <div className="flex items-center gap-2 font-semibold text-sm tracking-tight text-gray-900">
          <div className="w-6 h-6 rounded bg-black text-white flex items-center justify-center">
            <Command size={16} weight="bold" />
          </div>
          <span>Support OS</span>
        </div>
      </div>

      {/* New Chat */}
      <div className="px-3 py-2">
        <button
          onClick={onNewChat}
          className="w-full flex items-center gap-2 bg-white border border-gray-200 hover:border-gray-300 hover:shadow-sm text-gray-900 text-sm font-medium py-2 px-3 rounded-lg transition-all group"
        >
          <Plus
            size={14}
            weight="bold"
            className="text-gray-500 group-hover:text-gray-900"
          />
          <span>New Chat</span>
        </button>
      </div>

      {/* Chat history (static placeholder) */}
      <div className="flex-1 overflow-y-auto px-3 py-2 space-y-6">
        <div>
          <h3 className="text-[11px] font-medium text-gray-400 uppercase tracking-wider mb-2 px-2">
            Today
          </h3>
          <ul className="space-y-0.5">
            <li>
              <button className="w-full text-left px-2 py-1.5 text-sm rounded-md text-gray-600 hover:bg-gray-100 hover:text-gray-900 transition-colors truncate">
                New Conversation
              </button>
            </li>
          </ul>
        </div>
      </div>

      {/* User profile */}
      <div className="p-3 border-t border-border-light">
        <div className="flex items-center gap-3 w-full p-2 rounded-lg">
          <div className="w-8 h-8 rounded-full bg-gray-200 flex items-center justify-center text-gray-600 text-xs font-semibold">
            U
          </div>
          <div className="flex-1 overflow-hidden text-left">
            <p className="text-sm font-medium text-gray-900 truncate">User</p>
            <p className="text-xs text-gray-500 truncate">user@company.com</p>
          </div>
          <Gear size={16} className="text-gray-400" />
        </div>
      </div>
    </aside>
  );
}
