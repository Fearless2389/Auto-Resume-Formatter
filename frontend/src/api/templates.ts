import { api } from "./client";
import type {
  MissingFieldPolicy,
  PlaceholderSchema,
  Template,
  TemplateListItem,
  TemplateUploadResponse,
} from "./types";

export async function listTemplates(clientId?: string): Promise<TemplateListItem[]> {
  const { data } = await api.get<TemplateListItem[]>("/templates", {
    params: clientId ? { client_id: clientId } : undefined,
  });
  return data;
}

export async function getTemplate(id: string): Promise<Template> {
  const { data } = await api.get<Template>(`/templates/${id}`);
  return data;
}

export async function uploadTemplate(
  file: File,
  clientId: string,
  name: string
): Promise<TemplateUploadResponse> {
  const form = new FormData();
  form.append("file", file);
  form.append("client_id", clientId);
  form.append("name", name);
  const { data } = await api.post<TemplateUploadResponse>("/templates", form, {
    headers: { "Content-Type": "multipart/form-data" },
  });
  return data;
}

export interface ConfirmTemplatePayload {
  placeholder_schema: PlaceholderSchema;
  missing_field_policy: MissingFieldPolicy;
  missing_field_custom_text?: string | null;
}

export async function confirmTemplate(id: string, payload: ConfirmTemplatePayload): Promise<Template> {
  const { data } = await api.post<Template>(`/templates/${id}/confirm`, payload);
  return data;
}
