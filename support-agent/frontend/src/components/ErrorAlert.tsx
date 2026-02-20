import { Warning, X } from "@phosphor-icons/react";

interface ErrorAlertProps {
  message: string;
  onDismiss: () => void;
}

export default function ErrorAlert({ message, onDismiss }: ErrorAlertProps) {
  return (
    <div className="max-w-3xl mx-auto w-full">
      <div className="flex items-start gap-3 bg-red-50 border border-red-200 rounded-xl px-4 py-3">
        <Warning size={18} weight="fill" className="text-red-500 mt-0.5 flex-shrink-0" />
        <p className="text-sm text-red-700 flex-1">{message}</p>
        <button
          onClick={onDismiss}
          className="text-red-400 hover:text-red-600 transition-colors flex-shrink-0"
        >
          <X size={16} />
        </button>
      </div>
    </div>
  );
}
