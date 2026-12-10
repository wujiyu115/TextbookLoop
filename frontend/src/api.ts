export type LibraryItem = { file: string; name: string; title: string; file_format: string; size: number; edition?: string; relative_dir: string[]; modified_at: number }
export type CatalogItem = { path: string; name: string; is_leaf: boolean; count: number; url?: string; thumbnail?: string }
export type Task = { id: string; title: string; status: string; status_label: string; progress?: number; downloaded_size?: number; total_size?: number; speed?: number; file?: string; error?: string; created_at?: number }
export type Settings = { version: string; logged_in: boolean; has_mac_key: boolean; bookmarks: boolean; data_dir: string; downloads_dir: string; token_hint?: string }

async function request<T>(url: string, init?: RequestInit): Promise<T> {
    const response = await fetch(url, { headers: { "Content-Type": "application/json" }, ...init })
    const data = await response.json().catch(() => null)
    if (!response.ok) throw new Error(data?.detail || `请求失败（HTTP ${response.status}）`)
    return data
}

export const api = {
    stats: () => request<{library_count: number; library_size: number; records: number; active: number}>("/api/stats"),
    library: (q = "") => request<{items: LibraryItem[]; count: number; total_size: number}>(`/api/library?q=${encodeURIComponent(q)}`),
    deleteFile: (file: string) => request(`/api/library/file?relative_path=${encodeURIComponent(file)}`, { method: "DELETE" }),
    children: (path = "", refresh = false) => request<{items: CatalogItem[]}>(`/api/catalog/children?path=${encodeURIComponent(path)}${refresh ? "&refresh=1" : ""}`),
    catalog: (q: string) => request<{items: CatalogItem[]; leaves: number}>(`/api/catalog?q=${encodeURIComponent(q)}`),
    parse: (urls: string[], bookmarks: boolean) => request<{resources: {title: string; url: string; file_format: string}[]; failed: string[]}>("/api/parse", { method: "POST", body: JSON.stringify({ urls, bookmarks }) }),
    download: (urls: string[], bookmarks: boolean) => request<{created: number; failed: string[]}>("/api/downloads", { method: "POST", body: JSON.stringify({ urls, bookmarks }) }),
    tasks: () => request<{tasks: Task[]; active: number}>("/api/downloads"),
    stop: (id: string) => request(`/api/downloads/${encodeURIComponent(id)}/stop`, { method: "POST" }),
    stopAll: () => request<{stopped: number}>("/api/downloads/stop-all", { method: "POST" }),
    clearTasks: () => request("/api/downloads/clear-finished", { method: "POST" }),
    records: () => request<{records: Task[]; count: number}>("/api/records"),
    clearRecords: () => request<{cleared: number}>("/api/records", { method: "DELETE" }),
    settings: () => request<Settings>("/api/settings"),
    updateSettings: (bookmarks: boolean) => request<Settings>("/api/settings", { method: "PUT", body: JSON.stringify({ bookmarks }) }),
    saveToken: (token: string) => request<{message: string; logged_in: boolean}>("/api/token", { method: "POST", body: JSON.stringify({ token }) }),
}

export const fileUrl = (file: string, inline = false) => `/api/library/file?relative_path=${encodeURIComponent(file)}${inline ? "&inline=1" : ""}`
export const thumbnailUrl = (file: string) => `/api/library/thumbnail?relative_path=${encodeURIComponent(file)}`
