import type {
  Ticket,
  TicketFilter,
  TicketFilterCounts,
} from "../types/tickets";

export const STATUS_FILTERS: ReadonlyArray<{
  value: TicketFilter;
  label: string;
}> = [
  { value: "All", label: "All" },
  { value: "Open", label: "Open" },
  { value: "In Progress", label: "In Progress" },
  { value: "Completed", label: "Completed" },
];

const STATUS_LABELS: Record<string, string> = {
  open: "Open",
  inprogress: "In Progress",
  closed: "Completed",
  completed: "Completed",
};

const STATUS_ALIASES: Record<string, string> = {
  closed: "completed",
  resolved: "completed",
  done: "completed",
};

export function normalizeStatus(status: string | null | undefined): string {
  const normalized = String(status ?? "")
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "");

  return STATUS_ALIASES[normalized] ?? normalized;
}

export function formatStatus(status: string | null | undefined): string {
  if (!status) {
    return "Unknown";
  }

  return STATUS_LABELS[normalizeStatus(status)] ?? String(status);
}

export function formatPriority(priority: string | null | undefined): string {
  const value = String(priority ?? "").trim();

  if (!value) {
    return "Unassigned";
  }

  return value
    .split(/\s+/)
    .map((word) => word.charAt(0).toUpperCase() + word.slice(1).toLowerCase())
    .join(" ");
}

export function matchesStatusFilter(
  status: string,
  filter: TicketFilter,
): boolean {
  return filter === "All" || normalizeStatus(status) === normalizeStatus(filter);
}

export function countByFilter(tickets: readonly Ticket[]): TicketFilterCounts {
  const counts: TicketFilterCounts = {
    All: tickets.length,
    Open: 0,
    "In Progress": 0,
    Completed: 0,
  };

  for (const ticket of tickets) {
    for (const { value } of STATUS_FILTERS) {
      if (value !== "All" && matchesStatusFilter(ticket.status, value)) {
        counts[value] += 1;
      }
    }
  }

  return counts;
}

export function toToken(value: string | null | undefined): string {
  const token = String(value ?? "")
    .trim()
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "");

  return token || "unknown";
}

export function formatDateTime(value: string | null | undefined): string {
  if (!value) {
    return "Unknown date";
  }

  const date = new Date(value);

  if (Number.isNaN(date.getTime())) {
    return "Unknown date";
  }

  return new Intl.DateTimeFormat(undefined, {
    dateStyle: "medium",
    timeStyle: "short",
  }).format(date);
}
