import { api } from "./client";
import type { Employee, EmployeeListItem, EmployeeUploadResponse } from "./types";

export async function listEmployees(): Promise<EmployeeListItem[]> {
  const { data } = await api.get<EmployeeListItem[]>("/employees");
  return data;
}

export async function getEmployee(id: string): Promise<Employee> {
  const { data } = await api.get<Employee>(`/employees/${id}`);
  return data;
}

export async function uploadEmployee(file: File): Promise<EmployeeUploadResponse> {
  const form = new FormData();
  form.append("file", file);
  const { data } = await api.post<EmployeeUploadResponse>("/employees", form, {
    headers: { "Content-Type": "multipart/form-data" },
  });
  return data;
}

export async function reparseEmployee(id: string): Promise<EmployeeUploadResponse> {
  const { data } = await api.post<EmployeeUploadResponse>(`/employees/${id}/reparse`);
  return data;
}
