import { memo } from "react";
import type { Ticket } from "../types/tickets";
import { PriorityTag, StatusTag } from "./TicketTags";

type TaskCardProps = {
  ticket: Ticket;
  onOpenTicket: (ticket: Ticket) => void;
};

function TaskCard({ ticket, onOpenTicket }: TaskCardProps) {
  const { id, title, description, status, priority, user_id: userId } = ticket;

  const titleId = `task-title-${id}`;
  const displayTitle = title || "Untitled ticket";

  return (
    <article className="task-card" aria-labelledby={titleId}>
      <div>
        <h3 className="task-card__title" id={titleId}>
          {displayTitle}
        </h3>
        <p className="task-card__description">
          {description || "No description provided."}
        </p>
      </div>

      <dl className="task-card__meta">
        <div className="task-card__meta-item">
          <dt>Status</dt>
          <dd>
            <StatusTag status={status} />
          </dd>
        </div>

        <div className="task-card__meta-item">
          <dt>Priority</dt>
          <dd>
            <PriorityTag priority={priority} />
          </dd>
        </div>

        {userId !== null && userId !== undefined && (
          <div className="task-card__meta-item">
            <dt>User ID</dt>
            <dd>{userId}</dd>
          </div>
        )}
      </dl>

      <div className="task-card__actions">
        <button
          className="button button--ghost button--small"
          type="button"
          onClick={() => onOpenTicket(ticket)}
          aria-label={`View details for ${displayTitle}`}
        >
          View details
        </button>
      </div>
    </article>
  );
}

export default memo(TaskCard);
