import { useState, type FormEvent } from "react";
import { getAuthToken } from "../services/api";

type ChatMessage = {
  role: "user" | "assistant";
  content: string;
};

export default function SupportChat() {
  const [input, setInput] = useState("");
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();

    const text = input.trim();
    const token = getAuthToken();

    if (!text || loading) return;

    if (!token) {
      setError("Please sign in again to use the AI assistant.");
      return;
    }

    const conversation: ChatMessage[] = [
      ...messages,
      { role: "user", content: text },
    ];

    setMessages([
      ...conversation,
      { role: "assistant", content: "" },
    ]);
    setInput("");
    setError("");
    setLoading(true);

    try {
      const response = await fetch("http://127.0.0.1:8000/chat", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify({ messages: conversation }),
      });

      if (!response.ok) {
        const data = await response.json().catch(() => ({}));
        throw new Error(data.detail || "Chat request failed.");
      }

      if (!response.body) {
        throw new Error("Streaming response is unavailable.");
      }

      const reader = response.body.getReader();
      const decoder = new TextDecoder();

      while (true) {
        const { value, done } = await reader.read();
        if (done) break;

        const chunk = decoder.decode(value, { stream: true });

        setMessages((current) => {
          const updated = [...current];
          const last = updated[updated.length - 1];

          updated[updated.length - 1] = {
            ...last,
            content: last.content + chunk,
          };

          return updated;
        });
      }

      const remaining = decoder.decode();
      if (remaining) {
        setMessages((current) => {
          const updated = [...current];
          const last = updated[updated.length - 1];
          updated[updated.length - 1] = {
            ...last,
            content: last.content + remaining,
          };
          return updated;
        });
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Chat request failed.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <section className="panel" aria-labelledby="support-chat-heading">
      <div className="panel__heading">
        <h2 id="support-chat-heading">AI Support Assistant</h2>
        <p>Ask for help describing an issue or understanding a support problem.</p>
      </div>

      <div aria-live="polite" className="support-chat__messages">
        {messages.length === 0 && (
          <p className="field__hint">
            Try: "Help me describe a laptop that keeps disconnecting."
          </p>
        )}

        {messages.map((message, index) => (
          <div key={index} className="support-chat__message">
            <strong>{message.role === "user" ? "You" : "Assistant"}</strong>
            <p>{message.content || (loading && index === messages.length - 1 ? "Thinking..." : "")}</p>
          </div>
        ))}
      </div>

      {error && <p className="alert alert--error">{error}</p>}

      <form className="form-actions" onSubmit={handleSubmit}>
        <input
          aria-label="Message for AI support assistant"
          value={input}
          onChange={(event) => setInput(event.target.value)}
          placeholder="Describe your issue..."
        />
        <button
          className="button button--primary"
          type="submit"
          disabled={!input.trim() || loading}
        >
          {loading ? "Responding..." : "Send"}
        </button>
      </form>
    </section>
  );
}
