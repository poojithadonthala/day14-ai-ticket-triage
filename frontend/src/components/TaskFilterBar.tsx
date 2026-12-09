import { memo } from "react";
import type { TicketFilter, TicketFilterCounts } from "../types/tickets";
import { STATUS_FILTERS } from "../utils/tickets";

type TaskFilterBarProps = {
  value: TicketFilter;
  onChange: (filter: TicketFilter) => void;
  counts: TicketFilterCounts;
  disabled?: boolean;
  controlsId?: string;
};

function TaskFilterBar({
  value,
  onChange,
  counts,
  disabled = false,
  controlsId = "ticket-results",
}: TaskFilterBarProps) {
  return (
    <div className="filter-bar" role="group" aria-label="Filter tickets by status">
      {STATUS_FILTERS.map(({ value: filterValue, label }) => {
        const active = value === filterValue;
        const count = counts[filterValue];

        return (
          <button
            key={filterValue}
            type="button"
            className={`filter-bar__button${active ? " is-active" : ""}`}
            aria-pressed={active}
            aria-controls={controlsId}
            disabled={disabled}
            onClick={() => onChange(filterValue)}
          >
            <span>{label}</span>
            <span className="filter-bar__count">{count}</span>
            <span className="sr-only">
              {` ${count === 1 ? "ticket" : "tickets"}`}
            </span>
          </button>
        );
      })}
    </div>
  );
}

export default memo(TaskFilterBar);
