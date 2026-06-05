import { api } from "./client";
import type { Client } from "./types";

export interface CreateClientPayload {
  name: string;
  default_filename_pattern?: string;
  notes?: string | null;
}

export async function listClients(): Promise<Client[]> {
  const { data } = await api.get<Client[]>("/clients");
  return data;
}

export async function createClient(payload: CreateClientPayload): Promise<Client> {
  const { data } = await api.post<Client>("/clients", payload);
  return data;
}

export async function getClient(id: string): Promise<Client> {
  const { data } = await api.get<Client>(`/clients/${id}`);
  return data;
}

export async function updateClient(id: string, payload: Partial<CreateClientPayload>): Promise<Client> {
  const { data } = await api.patch<Client>(`/clients/${id}`, payload);
  return data;
}
