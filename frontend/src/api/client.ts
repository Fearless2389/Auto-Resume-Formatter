import axios, { AxiosError } from "axios";
import type { ApiError } from "./types";

export const api = axios.create({
  baseURL: "/api",
  headers: { "Content-Type": "application/json" },
});

export function extractApiError(err: unknown): string {
  if (err instanceof AxiosError) {
    const detail = err.response?.data?.detail;
    if (detail && typeof detail === "object" && "message" in detail) {
      return (detail as ApiError).message;
    }
    if (typeof detail === "string") return detail;
    return err.message;
  }
  if (err instanceof Error) return err.message;
  return "Unknown error.";
}
