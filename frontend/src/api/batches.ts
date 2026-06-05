import { api } from "./client";
import type { Batch, GeneratedResume } from "./types";

export interface CreateBatchPayload {
  template_id: string;
  employee_ids: string[];
  generate_pdf?: boolean;
  client_request_id?: string;
}

export async function listBatches(): Promise<Batch[]> {
  const { data } = await api.get<Batch[]>("/batches");
  return data;
}

export async function createBatch(payload: CreateBatchPayload): Promise<Batch> {
  const { data } = await api.post<Batch>("/batches", payload);
  return data;
}

export async function getBatch(id: string): Promise<Batch> {
  const { data } = await api.get<Batch>(`/batches/${id}`);
  return data;
}

export async function listBatchResumes(id: string): Promise<GeneratedResume[]> {
  const { data } = await api.get<GeneratedResume[]>(`/batches/${id}/resumes`);
  return data;
}

export function batchDownloadUrl(id: string): string {
  return `/api/batches/${id}/download`;
}
