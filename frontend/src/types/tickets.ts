export const TICKET_STATUSES = ["Open", "In Progress", "Closed"] as const;
export type TicketStatus = (typeof TICKET_STATUSES)[number];

export const TICKET_PRIORITIES = ["Low", "Medium", "High"] as const;
export type TicketPriority = (typeof TICKET_PRIORITIES)[number];

export const TICKET_CATEGORIES = [
  "Account Access", "Hardware", "Software", "Network", "Email", "Other",
] as const;
export type TicketCategory = (typeof TICKET_CATEGORIES)[number];

export type TicketFilter = "All" | "Open" | "In Progress" | "Completed";

export type Ticket = {
  id: number;
  title: string;
  description: string;
  category: TicketCategory;
  status: TicketStatus;
  priority: TicketPriority;
  user_id: number;
  created_at: string;
  updated_at: string;
};

export type TicketCreateInput = {
  title: string;
  description: string;
  category: TicketCategory;
  status?: TicketStatus;
  priority?: TicketPriority;
  user_id?: number;
};

export type TicketPatchInput = Partial<
  Pick<Ticket, "title" | "description" | "category" | "status" | "priority" | "user_id">
>;

export type Comment = {
  id: number;
  content: string;
  ticket_id: number;
  user_id: number;
  created_at: string;
};

export type CommentCreateInput = {
  content: string;
  user_id: number;
};

export type User = {
  id: number;
  name: string;
  email: string;
};

export type TicketFilterCounts = Record<TicketFilter, number>;

export type ValidationErrorDetail = {
  loc: Array<string | number>;
  msg: string;
  type: string;
  input?: unknown;
  ctx?: Record<string, unknown>;
};

export type ApiErrorDetail = string | ValidationErrorDetail[];
