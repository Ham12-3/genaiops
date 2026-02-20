import { Sparkle } from "@phosphor-icons/react";
import Markdown from "react-markdown";
import type { Citation } from "../api";
import CitationChip from "./CitationChip";
import TicketCard from "./TicketCard";

interface AssistantMessageProps {
  content: string;
  citations?: Citation[];
  actions?: Record<string, unknown>[];
}

interface JiraIssue {
  issue_key?: string;
  key?: string;
  summary?: string;
  description?: string;
  status?: string;
  assignee?: string;
  updated?: string;
  link?: string;
}

function extractTickets(actions: Record<string, unknown>[]): JiraIssue[] {
  const tickets: JiraIssue[] = [];
  for (const action of actions) {
    // The backend returns actions like { tool: "get_issue", args: { issue_key: "PAY-404" }, result: { ... } }
    const result = action.result as JiraIssue | undefined;
    if (result && (result.issue_key ?? result.key)) {
      tickets.push(result);
    }
    // Also handle if the action itself contains issue data
    const args = action.args as JiraIssue | undefined;
    if (!result && args && (args.issue_key ?? args.key)) {
      tickets.push(args);
    }
  }
  return tickets;
}

export default function AssistantMessage({
  content,
  citations,
  actions,
}: AssistantMessageProps) {
  const tickets = actions ? extractTickets(actions) : [];

  return (
    <div className="flex gap-4 max-w-3xl mx-auto w-full">
      <div className="flex-shrink-0 pt-1">
        <div className="w-7 h-7 rounded-lg border border-gray-200 bg-white flex items-center justify-center shadow-sm">
          <Sparkle size={18} weight="fill" className="text-indigo-500" />
        </div>
      </div>
      <div className="flex-1 space-y-5 min-w-0">
        <div className="prose prose-sm prose-gray max-w-none text-gray-800">
          <Markdown>{content}</Markdown>
        </div>

        {tickets.map((t) => (
          <TicketCard
            key={t.issue_key ?? t.key ?? t.summary}
            issueKey={t.issue_key ?? t.key ?? ""}
            summary={t.summary ?? ""}
            description={t.description}
            status={t.status}
            assignee={t.assignee}
            updated={t.updated}
            link={t.link}
          />
        ))}

        {citations && citations.length > 0 && (
          <div className="flex flex-wrap gap-2 pt-1">
            <span className="text-[10px] font-semibold text-gray-400 uppercase tracking-wider py-1.5 self-center mr-1">
              Sources
            </span>
            {citations.map((c) => (
              <CitationChip key={c.chunk_id} source={c.source} />
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
