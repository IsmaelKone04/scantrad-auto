/**
 * Client HTTP typé vers l'API FastAPI.
 *
 * - Même origine en production (le backend sert le frontend) : URLs relatives.
 * - Jeton d'accès optionnel : stocké en localStorage, envoyé en en-tête
 *   `Authorization` ; pour les <img>, utiliser `withToken(url)` (paramètre
 *   `?token=`, car une balise image ne peut pas envoyer d'en-têtes).
 */

import type {
  Chapter,
  ChapterDetail,
  Job,
  JobCreateRequest,
  LanguagePair,
  PageCount,
} from "./types";

const TOKEN_KEY = "scantrad_token";

export function getToken(): string {
  try {
    return localStorage.getItem(TOKEN_KEY) ?? "";
  } catch {
    return ""; // localStorage indisponible (navigation privée…)
  }
}

export function setToken(token: string): void {
  try {
    if (token) localStorage.setItem(TOKEN_KEY, token);
    else localStorage.removeItem(TOKEN_KEY);
  } catch {
    /* ignore */
  }
}

/** Ajoute le jeton en paramètre d'URL (pour les balises <img>). */
export function withToken(url: string): string {
  const token = getToken();
  if (!token) return url;
  const sep = url.includes("?") ? "&" : "?";
  return `${url}${sep}token=${encodeURIComponent(token)}`;
}

function authHeaders(): Record<string, string> {
  const token = getToken();
  return token ? { Authorization: `Bearer ${token}` } : {};
}

/** Extrait un message d'erreur lisible d'une réponse en échec. */
async function errorMessage(response: Response): Promise<string> {
  try {
    const body: unknown = await response.json();
    if (
      typeof body === "object" &&
      body !== null &&
      "detail" in body &&
      typeof (body as { detail: unknown }).detail === "string"
    ) {
      return (body as { detail: string }).detail;
    }
  } catch {
    /* corps non-JSON */
  }
  return `Erreur HTTP ${response.status}`;
}

async function request<T>(url: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(url, {
      ...init,
      headers: { ...authHeaders(), ...(init?.headers ?? {}) },
    });
  } catch {
    throw new Error("Serveur injoignable — vérifiez que l'application est démarrée.");
  }
  if (!response.ok) {
    throw new Error(await errorMessage(response));
  }
  if (response.status === 204) {
    return undefined as T;
  }
  return (await response.json()) as T;
}

// ---------------------------------------------------------------------------
// Endpoints
// ---------------------------------------------------------------------------

export function listChapters(): Promise<Chapter[]> {
  return request<Chapter[]>("/api/chapters");
}

export function getChapter(id: string): Promise<ChapterDetail> {
  return request<ChapterDetail>(`/api/chapters/${id}`);
}

export function deleteChapter(id: string): Promise<void> {
  return request<void>(`/api/chapters/${id}`, { method: "DELETE" });
}

export function listLanguages(): Promise<LanguagePair[]> {
  return request<LanguagePair[]>("/api/languages");
}

export function createJob(payload: JobCreateRequest): Promise<Job> {
  return request<Job>("/api/jobs", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

export function getJob(id: string): Promise<Job> {
  return request<Job>(`/api/jobs/${id}`);
}

export function getJobPageCount(id: string): Promise<PageCount> {
  return request<PageCount>(`/api/jobs/${id}/pages`);
}

export function jobPageUrl(jobId: string, index: number): string {
  return withToken(`/api/jobs/${jobId}/pages/${index}`);
}

export function chapterPageUrl(chapterId: string, index: number): string {
  return withToken(`/api/chapters/${chapterId}/pages/${index}`);
}

export function downloadUrl(jobId: string): string {
  return withToken(`/api/jobs/${jobId}/download`);
}

/**
 * Upload avec suivi de progression.
 * `XMLHttpRequest` est utilisé (et non `fetch`) car c'est le seul moyen
 * standard d'obtenir la progression d'ENVOI.
 */
export function uploadChapter(
  file: File,
  onProgress: (pct: number) => void,
): Promise<Chapter> {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("POST", "/api/chapters");
    const token = getToken();
    if (token) xhr.setRequestHeader("Authorization", `Bearer ${token}`);

    xhr.upload.addEventListener("progress", (event) => {
      if (event.lengthComputable) {
        onProgress(Math.round((event.loaded / event.total) * 100));
      }
    });
    xhr.addEventListener("load", () => {
      if (xhr.status >= 200 && xhr.status < 300) {
        try {
          resolve(JSON.parse(xhr.responseText) as Chapter);
        } catch {
          reject(new Error("Réponse du serveur illisible."));
        }
      } else {
        try {
          const body = JSON.parse(xhr.responseText) as { detail?: string };
          reject(new Error(body.detail ?? `Erreur HTTP ${xhr.status}`));
        } catch {
          reject(new Error(`Erreur HTTP ${xhr.status}`));
        }
      }
    });
    xhr.addEventListener("error", () =>
      reject(new Error("Échec réseau pendant l'upload.")),
    );
    xhr.addEventListener("abort", () => reject(new Error("Upload annulé.")));

    const form = new FormData();
    form.append("file", file);
    xhr.send(form);
  });
}
