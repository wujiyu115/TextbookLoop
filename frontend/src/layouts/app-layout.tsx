import { BookOpen, Brain, GraduationCap, Home, Moon, Presentation, RotateCcw, Settings, Sparkles, SquarePen, Sun } from "lucide-react"
import { useEffect, useState } from "react"
import { Link, NavLink, useLocation } from "react-router-dom"
import { Button } from "@/components/ui"

const THEME_KEY = "tchmaterial.theme"
const learning = [
    { to: "/home", icon: Home, label: "今日学习" },
    { to: "/lessons", icon: Presentation, label: "课件与大纲" },
    { to: "/practice", icon: GraduationCap, label: "练习" },
    { to: "/assistant", icon: Sparkles, label: "AI 对话" },
    { to: "/review", icon: RotateCcw, label: "错题与复习" },
]
const production = [
    { to: "/materials", icon: BookOpen, label: "教材中心" },
    { to: "/knowledge", icon: Brain, label: "知识点审核" },
    { to: "/studio", icon: SquarePen, label: "课件与练习制作" },
    { to: "/models", icon: Brain, label: "模型配置" },
    { to: "/settings", icon: Settings, label: "设置" },
]

export function AppLayout({ children }: { children: React.ReactNode }) {
    const { pathname } = useLocation()
    const studio = production.some(item => pathname === item.to || pathname.startsWith(`${item.to}/`))
    const links = studio ? production : learning
    const workspaceSwitch = <Link className="inline-flex items-center gap-2 rounded-md px-3 py-2 text-sm hover:bg-accent" to={studio ? "/home" : "/studio"}>
        {studio ? <GraduationCap className="h-4 w-4" /> : <SquarePen className="h-4 w-4" />}{studio ? "返回学习区" : "进入制作后台"}
    </Link>
    const [dark, setDark] = useState(() => localStorage.getItem(THEME_KEY) === "dark" || (!localStorage.getItem(THEME_KEY) && matchMedia("(prefers-color-scheme: dark)").matches))
    useEffect(() => { document.documentElement.classList.toggle("dark", dark); localStorage.setItem(THEME_KEY, dark ? "dark" : "light") }, [dark])
    const theme = <Button aria-label={dark ? "切换浅色模式" : "切换深色模式"} variant="ghost" size="icon" onClick={() => setDark(!dark)}>{dark ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}</Button>
    return <div className="flex h-dvh flex-col overflow-hidden bg-background md:flex-row">
        <header className="flex h-12 shrink-0 items-center justify-between border-b bg-sidebar px-2 md:hidden">
            <span className="font-bold">{studio ? "内容制作" : "TextbookLoop"}</span><div className="flex items-center">{workspaceSwitch}{theme}</div>
        </header>
        <aside className="hidden w-56 shrink-0 flex-col border-r bg-sidebar text-sidebar-foreground md:flex">
            <div className="flex h-14 items-center gap-2 border-b px-4"><BookOpen className="h-6 w-6 text-primary" /><span className="text-lg font-bold">{studio ? "内容制作" : "TextbookLoop"}</span></div>
            <nav aria-label={studio ? "制作后台" : "学习区"} className="flex-1 space-y-1 p-2">{links.map(item => <NavLink key={item.to} to={item.to} className={({ isActive }) => `flex items-center gap-3 rounded-md px-3 py-2 text-sm ${isActive ? "bg-sidebar-accent font-medium" : "text-muted-foreground hover:bg-sidebar-accent/60"}`}><item.icon className="h-4 w-4" />{item.label}</NavLink>)}</nav>
            <div className="flex items-center justify-between border-t p-2">{workspaceSwitch}{theme}</div>
        </aside>
        <main className="min-w-0 flex-1 overflow-auto safe-bottom md:pb-0"><div className="mx-auto max-w-7xl p-4 md:p-6">{children}</div></main>
        <nav aria-label={studio ? "制作后台" : "学习区"} className="fixed inset-x-0 bottom-0 z-20 flex h-[calc(4rem+env(safe-area-inset-bottom))] items-stretch border-t bg-sidebar pb-[env(safe-area-inset-bottom)] md:hidden">{links.map(item => <NavLink key={item.to} to={item.to} className={({ isActive }) => `flex flex-1 flex-col items-center justify-center gap-1 text-[10px] ${isActive ? "font-semibold text-primary" : "text-muted-foreground"}`}><item.icon className="h-5 w-5" />{item.label}</NavLink>)}</nav>
    </div>
}
