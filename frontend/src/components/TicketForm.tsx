
import { useState } from "react";
import type { FormEvent } from "react";
import {
  API_BASE_URL,
  getAuthToken,
  getErrorMessage,
} from "../services/api";
import {
  TICKET_CATEGORIES,
  TICKET_PRIORITIES,
  type TicketCategory,
  type TicketCreateInput,
  type TicketPriority,
} from "../types/tickets";

type Values = {
  title: string;
  description: string;
  category: TicketCategory;
  priority: TicketPriority;
};

const INITIAL: Values = {
  title: "",
  description: "",
  category: "Other",
  priority: "Medium",
};

type Suggestion = {
  category: TicketCategory;
  priority: TicketPriority;
  suggested_reply: string;
  manual_triage: boolean;
  latency_ms: number;
  prompt_tokens: number;
  completion_tokens: number;
  pii_masked: boolean;
};

type SimilarTicket = {
  id: number;
  title: string;
  category: string;
  similarity_score: number;
};

type Props = {
  onCreate: (input: TicketCreateInput) => Promise<void>;
};

export default function TicketForm({ onCreate }: Props) {
  const [values, setValues] = useState<Values>(INITIAL);
  const [suggestion, setSuggestion] = useState<Suggestion | null>(null);
  const [suggestedReply, setSuggestedReply] = useState("");
  const [suggesting, setSuggesting] = useState(false);
  const [similarLoading, setSimilarLoading] = useState(false);
  const [similarTickets, setSimilarTickets] = useState<SimilarTicket[]>([]);
  const [similarError, setSimilarError] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [formError, setFormError] = useState("");
  const [message, setMessage] = useState("");

  function update<Key extends keyof Values>(
    field: Key,
    value: Values[Key],
  ) {
    setValues((current) => ({ ...current, [field]: value }));
  }

  async function findSimilarTickets() {
    if (!values.title.trim()) {
      setSimilarError("Enter a ticket title first.");
      return;
    }

    const token = getAuthToken();
    if (!token) {
      setSimilarError("Please log in first.");
      return;
    }

    setSimilarLoading(true);
    setSimilarError("");
    setSimilarTickets([]);

    try {
      const params = new URLSearchParams({
        title: values.title.trim(),
        description: values.description.trim(),
      });

      const response = await fetch(
        `${API_BASE_URL}/similar-tickets?${params}`,
        {
          headers: { Authorization: `Bearer ${token}` },
        },
      );

      const data = await response.json();

      if (!response.ok) {
        throw new Error(
          typeof data.detail === "string"
            ? data.detail
            : "Similar-ticket search failed.",
        );
      }

      setSimilarTickets(data.suggestions ?? []);
      if (!data.suggestions?.length) {
        setSimilarError("No resolved tickets found yet.");
      }
    } catch (error) {
      setSimilarError(getErrorMessage(error));
    } finally {
      setSimilarLoading(false);
    }
  }

  async function getSuggestion() {
    if (!values.title.trim()) {
      setFormError("Enter a ticket title before requesting an AI suggestion.");
      return;
    }

    const token = getAuthToken();
    if (!token) {
      setFormError("Please log in before requesting AI triage.");
      return;
    }

    setSuggesting(true);
    setFormError("");
    setMessage("");
    setSuggestion(null);
    setSuggestedReply("");

    try {
      const response = await fetch(`${API_BASE_URL}/ai/triage`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify({
          title: values.title,
          description: values.description,
        }),
      });

      const data = await response.json();

      if (!response.ok) {
        throw new Error(
          typeof data.detail === "string"
            ? data.detail
            : "AI triage request failed.",
        );
      }

      const result = data as Suggestion;
      setSuggestion(result);
      setSuggestedReply(result.suggested_reply);

      setValues((current) => ({
        ...current,
        category: result.category,
        priority: result.priority,
      }));

      setMessage(
        result.manual_triage
          ? "AI unavailable. Manual triage fallback has been applied."
          : "AI suggestion applied. Review or edit the fields before submitting.",
      );
    } catch (error) {
      setFormError(getErrorMessage(error));
    } finally {
      setSuggesting(false);
    }
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setFormError("");
    setMessage("");

    if (!values.title.trim() || !values.description.trim()) {
      setFormError("Enter both a title and description.");
      return;
    }

    setSubmitting(true);

    try {
      await onCreate({
        title: values.title.trim(),
        description: values.description.trim(),
        category: values.category,
        priority: values.priority,
        status: "Open",
      });

      if (suggestion) {
        try {
          await fetch("http://localhost:3001/api/suggestions/log", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
              suggestedCategory: suggestion.category,
              suggestedPriority: suggestion.priority,
              selectedCategory: values.category,
              selectedPriority: values.priority,
            }),
          });
        } catch {
          console.warn("Suggestion decision could not be logged.");
        }
      }

      setValues(INITIAL);
      setSuggestion(null);
      setSuggestedReply("");
      setSimilarTickets([]);
      setSimilarError("");
    } catch (error) {
      setFormError(getErrorMessage(error));
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <form className="ticket-form" onSubmit={handleSubmit} noValidate>
      <div className="form-grid">
        <div className="field field--full">
          <label htmlFor="ticket-title">Title</label>
          <input
            id="ticket-title"
            value={values.title}
            onChange={(e) => update("title", e.target.value)}
            placeholder="e.g. Cannot connect to office Wi-Fi"
            maxLength={160}
            required
          />
        </div>

        <div className="field field--full">
          <label htmlFor="ticket-description">Description</label>
          <textarea
            id="ticket-description"
            rows={3}
            value={values.description}
            onChange={(e) => update("description", e.target.value)}
            placeholder="Describe the issue and its impact."
            maxLength={5000}
            required
          />
        </div>
      </div>

      <div className="form-actions">
        <button
          className="button button--ghost"
          type="button"
          onClick={getSuggestion}
          disabled={suggesting || submitting}
        >
          {suggesting ? "Analyzing..." : "✨ Suggest category & priority with AI"}
        </button>

        <button
          className="button button--ghost"
          type="button"
          onClick={findSimilarTickets}
          disabled={similarLoading || submitting}
        >
          {similarLoading ? "Searching..." : "🔎 Find similar resolved tickets"}
        </button>
      </div>

      {(similarTickets.length > 0 || similarError) && (
        <section className="field field--full" aria-live="polite">
          <h3>Similar Resolved Tickets</h3>
          {similarError && <p className="field__hint">{similarError}</p>}
          {similarTickets.map((ticket) => (
            <div key={ticket.id} className="field__hint">
              <strong>{ticket.title}</strong>
              <p>
                Category: {ticket.category} | Similarity:{" "}
                {(ticket.similarity_score * 100).toFixed(1)}%
              </p>
            </div>
          ))}
        </section>
      )}

      {suggestion && (
        <>
          <p className="field__hint" role="status">
            AI suggested {suggestion.category} / {suggestion.priority}.
            Review or override the selections below.
          </p>

          {suggestion.manual_triage && (
            <p className="field__hint">
              Manual triage fallback is active.
            </p>
          )}

          <div className="field field--full">
            <label htmlFor="suggested-reply">
              Suggested reply (editable draft)
            </label>
            <textarea
              id="suggested-reply"
              rows={4}
              value={suggestedReply}
              onChange={(e) => setSuggestedReply(e.target.value)}
              maxLength={2000}
            />
          </div>

          <p className="field__hint">
            Response time: {suggestion.latency_ms.toFixed(0)} ms | Tokens:{" "}
            {suggestion.prompt_tokens + suggestion.completion_tokens} | PII
            masked: {suggestion.pii_masked ? "Yes" : "No"}
          </p>
        </>
      )}

      <div className="form-grid">
        <div className="field">
          <label htmlFor="ticket-category">Category</label>
          <select
            id="ticket-category"
            value={values.category}
            onChange={(e) =>
              update("category", e.target.value as TicketCategory)
            }
          >
            {TICKET_CATEGORIES.map((item) => (
              <option key={item} value={item}>
                {item}
              </option>
            ))}
          </select>
        </div>

        <div className="field">
          <label htmlFor="ticket-priority">Priority</label>
          <select
            id="ticket-priority"
            value={values.priority}
            onChange={(e) =>
              update("priority", e.target.value as TicketPriority)
            }
          >
            {TICKET_PRIORITIES.map((item) => (
              <option key={item} value={item}>
                {item}
              </option>
            ))}
          </select>
        </div>
      </div>

      {formError && (
        <p className="alert alert--error" role="alert">
          {formError}
        </p>
      )}

      {message && (
        <p className="alert alert--success" role="status">
          {message}
        </p>
      )}

      <div className="form-actions">
        <button
          className="button button--primary"
          type="submit"
          disabled={submitting}
        >
          {submitting ? "Creating ticket..." : "Create ticket"}
        </button>
      </div>
    </form>
  );
}