import { memo } from "react";
import type { TicketPriority } from "../types/tickets";
import { formatPriority, formatStatus, toToken } from "../utils/tickets";

type StatusTagProps = {
  status: string;
};

export const StatusTag = memo(function StatusTag({ status }: StatusTagProps) {
  const label = formatStatus(status);

  return (
    <span className={`tag tag--status tag--${toToken(label)}`}>{label}</span>
  );
});

type PriorityTagProps = {
  priority: TicketPriority | string;
};

export const PriorityTag = memo(function PriorityTag({
  priority,
}: PriorityTagProps) {
  const label = formatPriority(priority);

  return (
    <span className={`tag tag--priority tag--${toToken(label)}`}>{label}</span>
  );
});
