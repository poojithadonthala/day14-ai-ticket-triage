import { useCallback, useEffect, useMemo, useState } from "react";
import type { FormEvent } from "react";
import CommentForm from "../components/CommentForm";
import CommentList from "../components/CommentList";
import { PriorityTag, StatusTag } from "../components/TicketTags";
import {
  createComment,
  getComments,
  getErrorMessage,
  getTicket,
  getUsers,
  updateTicket,
} from "../services/api";
import {
  TICKET_STATUSES,
  type Comment,
  type CommentCreateInput,
  type Ticket,
  type TicketStatus,
  type User,
} from "../types/tickets";
import { formatDateTime, formatStatus } from "../utils/tickets";

type TicketDetailPageProps = {
  ticketId: number;
  onBack: () => void;
};

function TicketDetailPage({ ticketId, onBack }: TicketDetailPageProps) {
  const [ticket, setTicket] = useState<Ticket | null>(null);
  const [ticketLoading, setTicketLoading] = useState(true);
  const [ticketError, setTicketError] = useState("");
  const [reloadToken, setReloadToken] = useState(0);

  const [users, setUsers] = useState<User[]>([]);
  const [comments, setComments] = useState<Comment[]>([]);
  const [commentsLoading, setCommentsLoading] = useState(true);
  const [commentsError, setCommentsError] = useState("");
  const [commentMessage, setCommentMessage] = useState("");

  const [statusDraft, setStatusDraft] = useState<TicketStatus>("Open");
  const [statusSaving, setStatusSaving] = useState(false);
  const [statusMessage, setStatusMessage] = useState("");
  const [statusError, setStatusError] = useState("");

  useEffect(() => {
    let cancelled = false;

    async function loadTicketDetail() {
      try {
        const data = await getTicket(ticketId);

        if (!cancelled) {
          setTicket(data);
          setStatusDraft(data.status);
          setTicketError("");
        }
      } catch (error) {
        if (!cancelled) {
          setTicketError(getErrorMessage(error));
          setTicket(null);
        }
      } finally {
        if (!cancelled) {
          setTicketLoading(false);
        }
      }
    }

    async function loadUsers() {
      try {
        const data = await getUsers();

        if (!cancelled) {
          setUsers(data);
        }
      } catch {
        if (!cancelled) {
          setUsers([]);
        }
      }
    }

    async function loadComments() {
      try {
        const data = await getComments(ticketId);

        if (!cancelled) {
          setComments(data);
          setCommentsError("");
        }
      } catch (error) {
        if (!cancelled) {
          setCommentsError(getErrorMessage(error));
          setComments([]);
        }
      } finally {
        if (!cancelled) {
          setCommentsLoading(false);
        }
      }
    }

    void loadTicketDetail();
    void loadUsers();
    void loadComments();

    return () => {
      cancelled = true;
    };
  }, [ticketId, reloadToken]);

  const reloadComments = useCallback(async () => {
    setCommentsLoading(true);
    setCommentsError("");

    try {
      setComments(await getComments(ticketId));
    } catch (error) {
      setCommentsError(getErrorMessage(error));
      setComments([]);
    } finally {
      setCommentsLoading(false);
    }
  }, [ticketId]);

  const handleRetry = useCallback(() => {
    setTicketLoading(true);
    setTicketError("");
    setCommentsLoading(true);
    setCommentsError("");
    setStatusMessage("");
    setStatusError("");
    setReloadToken((current) => current + 1);
  }, []);

  const handleStatusSubmit = useCallback(
    async (event: FormEvent<HTMLFormElement>) => {
      event.preventDefault();
      setStatusSaving(true);
      setStatusMessage("");
      setStatusError("");

      try {
        const updated = await updateTicket(ticketId, { status: statusDraft });
        setTicket(updated);
        setStatusDraft(updated.status);
        setStatusMessage("Status updated successfully.");
      } catch (error) {
        setStatusError(getErrorMessage(error));
      } finally {
        setStatusSaving(false);
      }
    },
    [ticketId, statusDraft],
  );

  const handleCreateComment = useCallback(
    async (input: CommentCreateInput) => {
      setCommentMessage("");
      await createComment(ticketId, input);
      setCommentMessage("Comment added successfully.");
      await reloadComments();
    },
    [ticketId, reloadComments],
  );

  const usersById = useMemo<Record<number, User>>(() => {
    const lookup: Record<number, User> = {};

    for (const user of users) {
      lookup[user.id] = user;
    }

    return lookup;
  }, [users]);

  const owner = ticket ? usersById[ticket.user_id] : undefined;

  return (
    <>
      <a className="skip-link" href="#ticket-detail">
        Skip to ticket details
      </a>

      <main className="app">
        <nav className="detail-nav" aria-label="Ticket navigation">
          <button
            className="button button--ghost"
            type="button"
            onClick={onBack}
          >
            ← Back to tickets
          </button>
        </nav>

        <header className="app-header detail-header">
          <div>
            <p className="eyebrow">Ticket #{ticketId}</p>
            <h1>
              {ticket
                ? ticket.title
                : ticketLoading
                  ? "Loading ticket..."
                  : "Ticket details"}
            </h1>
            <p className="app-header__subtitle">
              Review ticket information, update its status, and read or add
              comments.
            </p>
          </div>

          {ticket && (
            <div className="app-header__stat">
              <span className="app-header__stat-value">
                {formatStatus(ticket.status)}
              </span>
              <span className="app-header__stat-label">current status</span>
            </div>
          )}
        </header>

        <div id="ticket-detail" aria-busy={ticketLoading}>
          {ticketLoading ? (
            <section className="panel">
              <div className="state state--loading" role="status">
                <span className="spinner" aria-hidden="true" />
                <p>Loading ticket details from the API...</p>
              </div>
            </section>
          ) : ticketError ? (
            <section className="panel">
              <div className="state state--error">
                <p className="state__title" role="alert">
                  Ticket could not be loaded.
                </p>
                <p>{ticketError}</p>
                <div className="state__actions">
                  <button
                    className="button button--primary"
                    type="button"
                    onClick={handleRetry}
                  >
                    Try again
                  </button>
                  <button
                    className="button button--ghost"
                    type="button"
                    onClick={onBack}
                  >
                    Back to tickets
                  </button>
                </div>
              </div>
            </section>
          ) : ticket ? (
            <>
              <section className="panel" aria-labelledby="ticket-details-heading">
                <div className="panel__heading">
                  <h2 id="ticket-details-heading">Ticket details</h2>
                  <p>
                    Created {formatDateTime(ticket.created_at)} · Updated{" "}
                    {formatDateTime(ticket.updated_at)}
                  </p>
                </div>

                <p className="detail-description">
                  {ticket.description || "No description provided."}
                </p>

                <dl className="detail-meta">
                  <div className="detail-meta__item">
                    <dt>Status</dt>
                    <dd>
                      <StatusTag status={ticket.status} />
                    </dd>
                  </div>

                  <div className="detail-meta__item">
                    <dt>Priority</dt>
                    <dd>
                      <PriorityTag priority={ticket.priority} />
                    </dd>
                  </div>

                  <div className="detail-meta__item detail-meta__item--wide">
                    <dt>User</dt>
                    <dd>
                      {owner ? (
                        <>
                          <strong>{owner.name}</strong>
                          <span className="detail-meta__sub">
                            {owner.email} · User #{ticket.user_id}
                          </span>
                        </>
                      ) : (
                        `User #${ticket.user_id}`
                      )}
                    </dd>
                  </div>
                </dl>
              </section>

              <section className="panel" aria-labelledby="status-update-heading">
                <div className="panel__heading">
                  <h2 id="status-update-heading">Update status</h2>
                  <p>
                    Status changes are saved with the existing ticket update
                    endpoint.
                  </p>
                </div>

                <form className="status-form" onSubmit={handleStatusSubmit}>
                  <div className="field">
                    <label htmlFor="ticket-status">Status</label>
                    <select
                      id="ticket-status"
                      name="status"
                      value={statusDraft}
                      onChange={(event) =>
                        setStatusDraft(event.target.value as TicketStatus)
                      }
                      disabled={statusSaving}
                      aria-describedby="ticket-status-hint"
                    >
                      {TICKET_STATUSES.map((option) => (
                        <option key={option} value={option}>
                          {formatStatus(option)}
                        </option>
                      ))}
                    </select>
                    <p className="field__hint" id="ticket-status-hint">
                      Completed is stored as Closed by the API.
                    </p>
                  </div>

                  <button
                    className="button button--primary"
                    type="submit"
                    disabled={statusSaving || statusDraft === ticket.status}
                  >
                    {statusSaving ? "Saving status..." : "Save status"}
                  </button>
                </form>

                {statusMessage && (
                  <p className="alert alert--success" role="status">
                    {statusMessage}
                  </p>
                )}

                {statusError && (
                  <p className="alert alert--error" role="alert">
                    {statusError}
                  </p>
                )}
              </section>

              <section
                className="panel"
                id="comments"
                aria-labelledby="comments-heading"
              >
                <div className="panel__heading">
                  <h2 id="comments-heading">Comments</h2>
                  <p>Conversation for this ticket.</p>
                </div>

                {commentMessage && (
                  <p className="alert alert--success" role="status">
                    {commentMessage}
                  </p>
                )}

                <CommentList
                  comments={comments}
                  usersById={usersById}
                  loading={commentsLoading}
                  error={commentsError}
                  onRetry={reloadComments}
                />

                <div className="comment-form-wrap">
                  <h3 className="comment-form__heading">Add a comment</h3>
                  <CommentForm onCreate={handleCreateComment} />
                </div>
              </section>
            </>
          ) : null}
        </div>
      </main>
    </>
  );
}

export default TicketDetailPage;
