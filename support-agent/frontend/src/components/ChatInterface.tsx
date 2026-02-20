import { useChat } from "../hooks/useChat";
import ChatHeader from "./ChatHeader";
import ChatInput from "./ChatInput";
import MessageList from "./MessageList";
import Sidebar from "./Sidebar";

export default function ChatInterface() {
  const { messages, isLoading, error, send, clearError, newChat } = useChat();

  return (
    <div className="bg-white text-text-light font-sans h-screen flex overflow-hidden selection:bg-gray-200 selection:text-black">
      <Sidebar onNewChat={newChat} />
      <main className="flex-1 flex flex-col bg-white min-h-0">
        <ChatHeader />
        <MessageList
          messages={messages}
          isLoading={isLoading}
          error={error}
          onDismissError={clearError}
        />
        <ChatInput onSend={send} disabled={isLoading} />
      </main>
    </div>
  );
}
