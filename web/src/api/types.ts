/** Types miroirs des schémas Pydantic du backend — aucun `any` dans le projet. */

export type ChapterStatus = "uploaded" | "error";
export type JobStatus = "pending" | "running" | "done" | "error";
export type OutputFormat = "cbz" | "pdf";
export type EngineName = "helsinki" | "deepl";

export interface Chapter {
  id: string;
  original_filename: string;
  file_format: string;
  page_count: number | null;
  status: ChapterStatus;
  uploaded_at: string;
}

export interface Job {
  id: string;
  chapter_id: string;
  source_lang: string;
  target_lang: string;
  translation_engine: string;
  output_format: OutputFormat;
  status: JobStatus;
  progress_pct: number;
  current_step: string;
  error_message: string | null;
  result_size_bytes: number | null;
  created_at: string;
  started_at: string | null;
  finished_at: string | null;
}

export interface ChapterDetail extends Chapter {
  jobs: Job[];
}

export interface LanguagePair {
  id: string;
  source_lang: string;
  target_lang: string;
  label: string;
  engines: EngineName[];
}

export interface PageCount {
  count: number;
}

export interface JobCreateRequest {
  chapter_id: string;
  source_lang: string;
  target_lang: string;
  translation_engine: EngineName;
  output_format: OutputFormat;
}
