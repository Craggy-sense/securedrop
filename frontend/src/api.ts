const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? "http://127.0.0.1:8000";

export type User = { id: number; email: string; created_at: string };
export type StoredFile = {
  id: number;
  original_name: string;
  content_type: string;
  size_bytes: number;
  created_at: string;
};
export type Share = {
  id: number;
  file_id: number;
  expires_at: string;
  max_downloads: number | null;
  download_count: number;
  revoked_at: string | null;
  created_at: string;
};
export type CreatedShare = {
  id: number;
  token: string;
  expires_at: string;
  max_downloads: number | null;
};
type TokenResponse = { access_token: string; token_type: string; expires_at: string };

async function request<T>(path: string, init: RequestInit = {}, token?: string): Promise<T> {
  const headers = new Headers(init.headers);
  if (token) headers.set("Authorization", `Bearer ${token}`);
  if (init.body && !(init.body instanceof FormData)) headers.set("Content-Type", "application/json");
  const response = await fetch(`${API_BASE_URL}${path}`, { ...init, headers });
  if (!response.ok) {
    const body = await response.json().catch(() => ({ detail: response.statusText }));
    throw new Error(body.detail ?? "Request failed");
  }
  if (response.status === 204) return undefined as T;
  return response.json() as Promise<T>;
}

export function register(email: string, password: string) {
  return request<User>("/auth/register", { method: "POST", body: JSON.stringify({ email, password }) });
}
export function login(email: string, password: string) {
  return request<TokenResponse>("/auth/login", { method: "POST", body: JSON.stringify({ email, password }) });
}
export function getMe(token: string) { return request<User>("/auth/me", {}, token); }
export function logout(token: string) { return request<void>("/auth/logout", { method: "POST" }, token); }
export function listFiles(token: string) { return request<StoredFile[]>("/files", {}, token); }
export function uploadFile(token: string, file: File) {
  const body = new FormData();
  body.append("upload", file);
  return request<StoredFile>("/files", { method: "POST", body }, token);
}
export function deleteFile(token: string, fileId: number) {
  return request<void>(`/files/${fileId}`, { method: "DELETE" }, token);
}
export function listShares(token: string) { return request<Share[]>("/shares", {}, token); }
export function createShare(token: string, input: { file_id: number; expires_in_seconds: number; password?: string }) {
  return request<CreatedShare>("/shares", { method: "POST", body: JSON.stringify(input) }, token);
}
export function revokeShare(token: string, shareId: number) {
  return request<void>(`/shares/${shareId}`, { method: "DELETE" }, token);
}
export async function downloadSharedFile(token: string, password: string) {
  const response = await fetch(`${API_BASE_URL}/shares/${encodeURIComponent(token)}/download`, {
    headers: password ? { "X-Share-Password": password } : {},
  });
  if (!response.ok) {
    const body = await response.json().catch(() => ({ detail: "Download failed" }));
    throw new Error(body.detail ?? "Download failed");
  }
  const disposition = response.headers.get("Content-Disposition") ?? "";
  const filename = disposition.match(/filename="([^"]+)"/)?.[1] ?? "shared-file";
  const blobUrl = URL.createObjectURL(await response.blob());
  const link = document.createElement("a");
  link.href = blobUrl;
  link.download = filename;
  link.click();
  URL.revokeObjectURL(blobUrl);
}
export async function downloadFile(token: string, fileId: number, filename: string) {
  const response = await fetch(`${API_BASE_URL}/files/${fileId}/download`, {
    headers: { Authorization: `Bearer ${token}` },
  });
  if (!response.ok) throw new Error("Download failed");
  const blobUrl = URL.createObjectURL(await response.blob());
  const link = document.createElement("a");
  link.href = blobUrl;
  link.download = filename;
  link.click();
  URL.revokeObjectURL(blobUrl);
}
