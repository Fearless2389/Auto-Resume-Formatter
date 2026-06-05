// Mirrors the backend Pydantic schemas. Update these if backend shapes drift.

export type ParseStatus = "pending" | "parsing" | "ready" | "failed";
export type TemplateStatus =
  | "pending_prep"
  | "analyzing"
  | "awaiting_confirmation"
  | "ready"
  | "failed";
export type BatchStatus = "queued" | "running" | "completed" | "failed" | "partial";
export type GeneratedStatus = "pending" | "rendering" | "ready" | "failed" | "expired";
export type MissingFieldPolicy = "skip_section" | "blank" | "dash" | "custom_text";

export interface Client {
  id: string;
  name: string;
  default_filename_pattern: string;
  notes: string | null;
  created_at: string;
  updated_at: string;
}

export interface EmployeeData {
  name: string | null;
  email: string | null;
  phone: string | null;
  location: string | null;
  summary: string | null;
  skills: string[];
  experience: ExperienceItem[];
  education: EducationItem[];
  certifications: string[];
}

export interface ExperienceItem {
  title: string | null;
  company: string | null;
  start_date: string | null;
  end_date: string | null;
  location: string | null;
  bullets: string[];
}

export interface EducationItem {
  degree: string | null;
  institution: string | null;
  start_date: string | null;
  end_date: string | null;
  details: string | null;
}

export interface EmployeeListItem {
  id: string;
  name: string;
  email: string | null;
  parse_status: ParseStatus;
  parse_error: string | null;
  created_at: string;
}

export interface Employee {
  id: string;
  name: string;
  email: string | null;
  phone: string | null;
  location: string | null;
  raw_file_format: string;
  raw_text_length: number | null;
  parsed_data: EmployeeData | null;
  parse_status: ParseStatus;
  parse_error: string | null;
  created_at: string;
  updated_at: string;
}

export interface EmployeeUploadResponse {
  id: string;
  duplicate: boolean;
  parse_status: ParseStatus;
}

export interface PlaceholderSpec {
  type: "string" | "list[string]";
  section_label?: string;
  paragraph_index?: number;
  max_chars?: number | null;
  max_items?: number | null;
}

export type PlaceholderSchema = Record<string, PlaceholderSpec>;

export interface TemplateWarning {
  code: string;
  message: string;
  severity: "warn" | "block";
}

export interface TemplateListItem {
  id: string;
  client_id: string;
  name: string;
  status: TemplateStatus;
  error: string | null;
  created_at: string;
}

export interface Template {
  id: string;
  client_id: string;
  name: string;
  status: TemplateStatus;
  error: string | null;
  template_warnings: TemplateWarning[] | null;
  suggested_schema: PlaceholderSchema | null;
  placeholder_schema: PlaceholderSchema | null;
  missing_field_policy: MissingFieldPolicy;
  missing_field_custom_text: string | null;
  locked_by_batch_id: string | null;
  created_at: string;
  updated_at: string;
}

export interface TemplateUploadResponse {
  id: string;
  duplicate: boolean;
  status: TemplateStatus;
}

export interface Batch {
  id: string;
  template_id: string;
  employee_ids: string[];
  status: BatchStatus;
  total: number;
  completed: number;
  failed: number;
  generate_pdf: boolean;
  output_zip_path: string | null;
  error: string | null;
  created_at: string;
  completed_at: string | null;
}

export interface GeneratedResume {
  id: string;
  batch_job_id: string | null;
  employee_id: string;
  template_id: string;
  filename: string;
  status: GeneratedStatus;
  docx_path: string | null;
  pdf_path: string | null;
  hallucination_report: Record<string, unknown> | null;
  error: string | null;
  regeneration_note: string | null;
  regenerated_from_id: string | null;
  expires_at: string;
  created_at: string;
}

export interface ApiError {
  code: string;
  message: string;
}
