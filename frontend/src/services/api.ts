import type {
  ApiErrorDetail,
  Comment,
  CommentCreateInput,
  Ticket,
  TicketCreateInput,
  TicketPatchInput,
  TicketPriority,
  TicketStatus,
  User,
} from "../types/tickets";

export const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? "http://127.0.0.1:8002";

const TOKEN_KEY = "ticket_access_token";

type LoginResponse = {
  access_token: string;
  token_type: string;
};

export function getAuthToken(): string | null {
  return localStorage.getItem(TOKEN_KEY);
}

export function setAuthToken(token: string): void {
  localStorage.setItem(TOKEN_KEY, token);
}

export function clearAuthToken(): void {
  localStorage.removeItem(TOKEN_KEY);
}

export class ApiError extends Error {
  status: number;

  constructor(message: string, status: number) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

async function readErrorMessage(
  response: Response,
  fallback: string,
): Promise<string> {
  try {
    const data = (await response.json()) as { detail?: ApiErrorDetail };
    const detail = data?.detail;

    if (typeof detail === "string") return detail;

    if (Array.isArray(detail)) {
      const messages = detail
        .map((item) => (typeof item === "string" ? item : item?.msg))
        .filter((item): item is string => Boolean(item));

      if (messages.length > 0) return messages.join(", ");
    }
  } catch {
    // Use fallback when the API does not return JSON.
  }

  return fallback;
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const headers = new Headers(init?.headers);
  const token = getAuthToken();

  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }

  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...init,
    headers,
  });

  if (!response.ok) {
    throw new ApiError(
      await readErrorMessage(
        response,
        `Request failed with status ${response.status}.`,
      ),
      response.status,
    );
  }

  if (response.status === 204) return undefined as T;

  return (await response.json()) as T;
}

export async function login(
  email: string,
  password: string,
): Promise<LoginResponse> {
  const body = new URLSearchParams({
    username: email,
    password,
  });

  const response = await fetch(`${API_BASE_URL}/token`, {
    method: "POST",
    headers: {
      "Content-Type": "application/x-www-form-urlencoded",
    },
    body,
  });

  if (!response.ok) {
    throw new ApiError(
      await readErrorMessage(response, "Login failed."),
      response.status,
    );
  }

  const data = (await response.json()) as LoginResponse;
  setAuthToken(data.access_token);
  return data;
}

export function register(
  name: string,
  email: string,
  password: string,
): Promise<User> {
  return request<User>("/register", {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify({ name, email, password }),
  });
}

type TicketQuery = {
  skip?: number;
  limit?: number;
  status?: TicketStatus;
  priority?: TicketPriority;
};

export function getTickets({
  skip = 0,
  limit = 20,
  status,
  priority,
}: TicketQuery = {}): Promise<Ticket[]> {
  const params = new URLSearchParams({
    skip: String(skip),
    limit: String(limit),
  });

  if (status) params.set("status", status);
  if (priority) params.set("priority", priority);

  return request<Ticket[]>(`/tickets?${params.toString()}`);
}

export function getTicket(ticketId: number): Promise<Ticket> {
  return request<Ticket>(`/tickets/${ticketId}`);
}

export function createTicket(input: TicketCreateInput): Promise<Ticket> {
  return request<Ticket>("/tickets", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(input),
  });
}

export function updateTicket(
  ticketId: number,
  input: TicketPatchInput,
): Promise<Ticket> {
  return request<Ticket>(`/tickets/${ticketId}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(input),
  });
}

export function getComments(ticketId: number): Promise<Comment[]> {
  return request<Comment[]>(`/tickets/${ticketId}/comments`);
}

export function createComment(
  ticketId: number,
  input: CommentCreateInput,
): Promise<Comment> {
  return request<Comment>(`/tickets/${ticketId}/comments`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(input),
  });
}

export function getUsers(): Promise<User[]> {
  return request<User[]>("/users?skip=0&limit=100");
}

export function getErrorMessage(error: unknown): string {
  if (error instanceof Error && error.message) return error.message;
  return "Unable to connect to the API.";
}
