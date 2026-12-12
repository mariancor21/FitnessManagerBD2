import { useCallback, useEffect, useState } from "react";

export type Role = "ADMIN" | "ANTRENOR" | "MEMBRU";
export type User = {
  id_utilizator: number;
  username: string;
  rol: Role;
  id_membru: number | null;
  id_antrenor: number | null;
};
export type Row = Record<string, string | number | boolean | null>;
export type Message = { category: string; text: string };
export type Result<T> = { data: T; messages: Message[] };
let csrfToken = "";
export class ApiError extends Error {
  constructor(
    message: string,
    public status: number,
  ) {
    super(message);
  }
}
export async function api<T>(
  path: string,
  form?: URLSearchParams,
  signal?: AbortSignal,
): Promise<Result<T>> {
  let response: Response;
  try {
    response = await fetch(`/api/v1${path}`, {
      method: form ? "POST" : "GET",
      credentials: "same-origin",
      signal,
      headers: form
        ? {
            "X-CSRFToken": csrfToken,
            "Content-Type": "application/x-www-form-urlencoded",
          }
        : {},
      body: form,
    });
  } catch (error) {
    if (error instanceof Error && error.name === "AbortError") throw error;
    throw new ApiError(
      "Serverul nu răspunde. Verifică fereastra de pornire și conexiunea.",
      0,
    );
  }
  const result: Result<T> = await response
    .json()
    .catch(() => { throw new ApiError("Răspuns neașteptat de la server. Reîncarcă pagina.", response.status); });
  if (!result || !Array.isArray(result.messages) || !result.data)
    throw new ApiError("Răspuns neașteptat de la server.", response.status);
  if (!response.ok) {
    if (response.status === 401)
      window.dispatchEvent(new Event("fm-session-expired"));
    throw new ApiError(
      result.messages.map((item) => item.text).join(" ") ||
        "Operația nu a putut fi efectuată.",
      response.status,
    );
  }
  return result;
}
export async function session() {
  const result = await api<{ user: User | null; csrf_token: string }>(
    "/session",
  );
  csrfToken = result.data.csrf_token;
  return result.data.user;
}
export function useApi<T>(path: string) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [revision, setRevision] = useState(0);
  const reload = useCallback(() => setRevision((value) => value + 1), []);
  useEffect(() => {
    const controller = new AbortController();
    setData(null);
    setError("");
    setLoading(true);
    api<T>(path, undefined, controller.signal)
      .then((result) => {
        if (!controller.signal.aborted) setData(result.data);
      })
      .catch((reason) => {
        if (!controller.signal.aborted) setError(reason.message);
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });
    return () => controller.abort();
  }, [path, revision]);
  return { data, error, loading, reload };
}
export const money = (value: unknown) =>
  new Intl.NumberFormat("ro-RO", { style: "currency", currency: "RON" }).format(
    Number(value || 0),
  );
export function dateLabel(value: unknown) {
  if (!value) return "—";
  const text = String(value);
  const parsed = new Date(text.length === 10 ? `${text}T12:00:00` : text);
  if (Number.isNaN(parsed.getTime())) return text;
  return new Intl.DateTimeFormat("ro-RO", {
    dateStyle: "medium",
    ...(text.length > 10 ? { timeStyle: "short" as const } : {}),
  }).format(parsed);
}
export function localDateTime() {
  const now = new Date();
  return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}-${String(now.getDate()).padStart(2, "0")}T${String(now.getHours()).padStart(2, "0")}:${String(now.getMinutes()).padStart(2, "0")}`;
}
export const today = () => localDateTime().slice(0, 10);
