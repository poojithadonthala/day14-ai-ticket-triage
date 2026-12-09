import { useCallback, useEffect, useMemo, useState } from "react";
import TaskCard from "../components/TaskCard";
import TaskFilterBar from "../components/TaskFilterBar";
import TicketForm from "../components/TicketForm";
import SupportChat from "../components/SupportChat";
import { createTicket, getErrorMessage, getTickets } from "../services/api";
import type {
  Ticket,
  TicketCreateInput,
  TicketFilter,
} from "../types/tickets";
import {
  countByFilter,
  matchesStatusFilter,
} from "../utils/tickets";

type TicketListPageProps = {
  onOpenTicket: (ticketId: number) => void;
};

function TicketListPage({ onOpenTicket }: TicketListPageProps) {
  const [tickets, setTickets] = useState<Ticket[]>([]);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState("");
  const [message, setMessage] = useState("");
  const [statusFilter, setStatusFilter] = useState<TicketFilter>("All");

  const loadTickets = useCallback(async (skip = 0) => {
    setLoading(true);
    setLoadError("");
    setMessage("");

    try {
      setTickets(await getTickets({ skip, limit: 20 }));
    } catch (error) {
      setLoadError(getErrorMessage(error));
      setTickets([]);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    let cancelled = false;

    async function loadInitialTickets() {
      try {
        const data = await getTickets({ skip: 0, limit: 20 });

        if (!cancelled) {
          setTickets(data);
          setLoadError("");
        }
      } catch (error) {
        if (!cancelled) {
          setLoadError(getErrorMessage(error));
          setTickets([]);
        }
      } finally {
        if (!cancelled) {
          setLoading(false);
        }
      }
    }

    void loadInitialTickets();

    return () => {
      cancelled = true;
    };
  }, []);

  const handleCreate = useCallback(
    async (input: TicketCreateInput) => {
      await createTicket(input);
      setStatusFilter("All");
      await loadTickets(0);
      setMessage("Ticket created successfully.");
    },
    [loadTickets],
  );

  const handleFilterChange = useCallback((nextFilter: TicketFilter) => {
    setStatusFilter(nextFilter);
  }, []);

  const handleClearFilter = useCallback(() => {
    setStatusFilter("All");
  }, []);

  const handleRefresh = useCallback(() => {
    void loadTickets(0);
  }, [loadTickets]);

  const handleTestEmpty = useCallback(() => {
    void loadTickets(999);
  }, [loadTickets]);

  const handleOpenTicket = useCallback(
    (ticket: Ticket) => {
      onOpenTicket(ticket.id);
    },
    [onOpenTicket],
  );

  const filteredTickets = useMemo(
    () =>
      tickets.filter((ticket) =>
        matchesStatusFilter(ticket.status, statusFilter),
      ),
    [tickets, statusFilter],
  );

  const counts = useMemo(() => countByFilter(tickets), [tickets]);

  const summary = loading
    ? "Loading tickets..."
    : loadError
      ? "Could not load tickets."
      : `Showing ${filteredTickets.length} of ${tickets.length} tickets`;

  const emptyMessage =
    tickets.length === 0
      ? "Create your first ticket using the form above."
      : `No tickets match the "${statusFilter}" filter.`;

  return (
    <>
      <a className="skip-link" href="#tickets">
        Skip to ticket list
      </a>

      <main className="app">
        <header className="app-header">
          <div>
            <p className="eyebrow">Support workspace</p>
            <h1>Ticket management</h1>
            <p className="app-header__subtitle">
              Review incoming requests, filter by status, and create new
              tickets. Open a ticket to update its status and comments.
            </p>
          </div>

          <div className="app-header__stat">
            <span className="app-header__stat-value">{tickets.length}</span>
            <span className="app-header__stat-label">tickets loaded</span>
          </div>
        </header>

        <section className="panel" aria-labelledby="create-ticket-heading">
          <div className="panel__heading">
            <h2 id="create-ticket-heading">Create a ticket</h2>
            <p>New tickets start with an Open status.</p>
          </div>

          <TicketForm onCreate={handleCreate} />
          <SupportChat />
        </section>

        {message && (
          <p className="alert alert--success" role="status">
            {message}
          </p>
        )}

        <section
          className="panel"
          id="tickets"
          aria-labelledby="tickets-heading"
        >
          <div className="panel__heading panel__heading--row">
            <div>
              <h2 id="tickets-heading">Tickets</h2>
              <p className="panel__summary" aria-live="polite">
                {summary}
              </p>
            </div>

            <div className="toolbar">
              <button
                className="button button--ghost"
                type="button"
                onClick={handleRefresh}
                disabled={loading}
              >
                Refresh
              </button>
              <button
                className="button button--ghost"
                type="button"
                onClick={handleTestEmpty}
                disabled={loading}
              >
                Test empty state
              </button>
            </div>
          </div>

          <TaskFilterBar
            value={statusFilter}
            onChange={handleFilterChange}
            counts={counts}
            disabled={loading || Boolean(loadError)}
          />

          <div id="ticket-results" aria-busy={loading}>
            {loading ? (
              <div className="state state--loading" role="status">
                <span className="spinner" aria-hidden="true" />
                <p>Loading tickets from the API...</p>
              </div>
            ) : loadError ? (
              <div className="state state--error">
                <p className="state__title" role="alert">
                  Tickets could not be loaded.
                </p>
                <p>{loadError}</p>
                <button
                  className="button button--primary"
                  type="button"
                  onClick={handleRefresh}
                >
                  Try again
                </button>
              </div>
            ) : filteredTickets.length === 0 ? (
              <div className="state state--empty" role="status">
                <p className="state__title">
                  {tickets.length === 0
                    ? "No tickets yet"
                    : "No matching tickets"}
                </p>
                <p>{emptyMessage}</p>
                {statusFilter !== "All" && (
                  <button
                    className="button button--ghost"
                    type="button"
                    onClick={handleClearFilter}
                  >
                    Clear filter
                  </button>
                )}
              </div>
            ) : (
              <ul className="task-list">
                {filteredTickets.map((ticket) => (
                  <li key={ticket.id}>
                    <TaskCard
                      ticket={ticket}
                      onOpenTicket={handleOpenTicket}
                    />
                  </li>
                ))}
              </ul>
            )}
          </div>
        </section>
      </main>
    </>
  );
}

export default TicketListPage;

