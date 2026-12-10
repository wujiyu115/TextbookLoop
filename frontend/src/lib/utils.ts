import { clsx, type ClassValue } from "clsx"
import { twMerge } from "tailwind-merge"

export function cn(...inputs: ClassValue[]) {
    return twMerge(clsx(inputs))
}

export function formatBytes(bytes = 0) {
    if (bytes < 1024) return `${bytes} B`
    const units = ["KB", "MB", "GB", "TB"]
    let value = bytes / 1024
    let index = 0
    while (value >= 1024 && index < units.length - 1) { value /= 1024; index += 1 }
    return `${value.toFixed(value >= 100 ? 0 : 1)} ${units[index]}`
}

export function formatDate(epoch?: number) {
    return epoch ? new Date(epoch * 1000).toLocaleString("zh-CN", { hour12: false }) : "—"
}
