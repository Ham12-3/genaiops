import { Circle, Clock, Ticket } from "@phosphor-icons/react";

interface TicketCardProps {
  issueKey: string;
  summary: string;
  description?: string;
  status?: string;
  assignee?: string;
  updated?: string;
  link?: string;
}

function statusColor(status: string) {
  const s = status.toLowerCase();
  if (s === "done" || s === "closed" || s === "resolved")
    return "text-green-700 bg-green-50 border-green-100";
  if (s === "in progress")
    return "text-blue-700 bg-blue-50 border-blue-100";
  return "text-orange-700 bg-orange-50 border-orange-100";
}

function initials(name: string) {
  return name
    .split(" ")
    .map((w) => w[0])
    .join("")
    .toUpperCase()
    .slice(0, 2);
}

export default function TicketCard({
  issueKey,
  summary,
  description,
  status = "Open",
  assignee,
  updated,
  link,
}: TicketCardProps) {
  return (
    <div className="bg-white rounded-xl border border-gray-200 shadow-card overflow-hidden transition-all hover:border-gray-300">
      <div className="p-4">
        <div className="flex items-start justify-between mb-3">
          <div className="flex items-center gap-3">
            <div className="bg-blue-50 text-blue-600 p-1.5 rounded-md">
              <Ticket size={18} />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <span className="text-xs font-medium text-gray-500">
                  {issueKey}
                </span>
              </div>
              <h4 className="font-medium text-sm text-gray-900 mt-0.5">
                {summary}
              </h4>
            </div>
          </div>
          <span
            className={`flex items-center gap-1.5 text-xs font-medium px-2.5 py-1 rounded-full border ${statusColor(status)}`}
          >
            <Circle size={8} weight="fill" />
            {status}
          </span>
        </div>

        {description && (
          <p className="text-sm text-gray-600 mb-4 pl-[52px]">
            {description}
          </p>
        )}

        <div className="flex items-center justify-between border-t border-gray-100 pt-3 pl-[52px]">
          <div className="flex items-center gap-4">
            {assignee && (
              <div className="flex items-center gap-1.5">
                <div className="w-5 h-5 rounded-full bg-purple-100 text-purple-600 flex items-center justify-center text-[10px] font-bold">
                  {initials(assignee)}
                </div>
                <span className="text-xs text-gray-500">{assignee}</span>
              </div>
            )}
            {updated && (
              <div className="flex items-center gap-1.5 text-gray-400 text-xs">
                <Clock size={14} />
                <span>{updated}</span>
              </div>
            )}
          </div>
          {link && (
            <a
              href={link}
              target="_blank"
              rel="noopener noreferrer"
              className="text-xs font-medium text-blue-600 hover:text-blue-700 hover:underline"
            >
              View in Jira &rarr;
            </a>
          )}
        </div>
      </div>
    </div>
  );
}
