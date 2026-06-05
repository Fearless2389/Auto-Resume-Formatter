import { api } from "./client";
import type { GeneratedResume } from "./types";

export async function getGenerated(id: string): Promise<GeneratedResume> {
  const { data } = await api.get<GeneratedResume>(`/generated/${id}`);
  return data;
}

export async function regenerateResume(id: string, note?: string): Promise<GeneratedResume> {
  const { data } = await api.post<GeneratedResume>(`/generated/${id}/regenerate`, {
    note: note || null,
  });
  return data;
}

export function docxDownloadUrl(id: string): string {
  return `/api/generated/${id}/docx`;
}

export function pdfDownloadUrl(id: string): string {
  return `/api/generated/${id}/pdf`;
}
