import { BookOpen, Compass, Download, History, Loader2 } from "lucide-react"
import { NavLink, Outlet } from "react-router-dom"

const tabs = [
    { to: "/materials/library", label: "教材浏览", icon: BookOpen },
    { to: "/materials/sources", label: "资源来源", icon: Compass },
    { to: "/materials/downloads", label: "下载任务", icon: Download },
    { to: "/materials/generation", label: "生成任务", icon: Loader2 },
    { to: "/materials/records", label: "下载记录", icon: History },
]

export default function MaterialCenter() {
    return <div className="space-y-5">
        <header>
            <h1 className="text-2xl font-bold">教材中心</h1>
            <p className="mt-1 text-sm text-muted-foreground">导入教材、浏览原文，并管理下载与内容生成任务</p>
        </header>
        <nav aria-label="教材中心" className="flex overflow-x-auto border-b">
            {tabs.map(tab => <NavLink key={tab.to} to={tab.to}
                className={({ isActive }) => `flex shrink-0 items-center gap-2 border-b-2 px-4 py-3 text-sm font-medium transition-colors ${isActive ? "border-primary text-primary" : "border-transparent text-muted-foreground hover:text-foreground"}`}>
                <tab.icon className="h-4 w-4" />{tab.label}
            </NavLink>)}
        </nav>
        <Outlet />
    </div>
}
