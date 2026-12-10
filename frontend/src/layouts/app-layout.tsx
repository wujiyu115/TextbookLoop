import { BookOpen, Brain, GraduationCap, Home, Moon, Presentation, RotateCcw, Settings, Sun } from "lucide-react"
import { useEffect, useState } from "react"
import { NavLink } from "react-router-dom"
import { Button } from "@/components/ui"

const THEME_KEY = "tchmaterial.theme"
const NAV = [
    {to:"/home", icon:Home, label:"首页"},
    {to:"/materials", icon:BookOpen, label:"教材中心"},
    {to:"/knowledge", icon:Brain, label:"知识点"},
    {to:"/artifacts", icon:Presentation, label:"课件与图解"},
    {to:"/practice", icon:GraduationCap, label:"练习"},
    {to:"/review", icon:RotateCcw, label:"错题与复习"},
    {to:"/models", icon:Brain, label:"模型配置"},
    {to:"/settings", icon:Settings, label:"设置"},
]
const MOBILE_NAV = NAV.filter(item => !["/settings","/models"].includes(item.to)).map(item => ({ ...item, label: ({"/home":"首页","/materials":"教材","/knowledge":"知识点","/artifacts":"课件","/practice":"练习","/review":"复习"} as Record<string,string>)[item.to] }))

export function AppLayout({children}:{children:React.ReactNode}) {
    const [dark,setDark]=useState(()=>localStorage.getItem(THEME_KEY)==="dark" || (!localStorage.getItem(THEME_KEY) && matchMedia("(prefers-color-scheme: dark)").matches))
    useEffect(()=>{document.documentElement.classList.toggle("dark",dark);localStorage.setItem(THEME_KEY,dark?"dark":"light")},[dark])
    return <div className="flex h-dvh flex-col overflow-hidden bg-background md:flex-row">
        <header className="flex h-12 shrink-0 items-center justify-between border-b bg-sidebar px-3 md:hidden">
            <div className="flex items-center gap-2 font-bold"><BookOpen className="h-5 w-5"/>TextbookLoop</div>
            <div className="flex items-center gap-1"><NavLink to="/models" className="px-2 text-xs">模型配置</NavLink><Button variant="ghost" size="icon" onClick={()=>setDark(!dark)}>{dark?<Sun className="h-5 w-5"/>:<Moon className="h-5 w-5"/>}</Button></div>
        </header>
        <aside className="hidden w-56 shrink-0 flex-col border-r bg-sidebar text-sidebar-foreground md:flex">
            <div className="flex h-14 items-center gap-2 border-b px-4"><BookOpen className="h-6 w-6 text-primary"/><span className="text-lg font-bold">TextbookLoop</span></div>
            <nav className="flex-1 space-y-1 p-2">{NAV.map(item=><NavLink key={item.to} to={item.to} className={({isActive})=>`flex items-center gap-3 rounded-md px-3 py-2 text-sm transition-colors ${isActive?"bg-sidebar-accent font-medium text-sidebar-accent-foreground":"text-muted-foreground hover:bg-sidebar-accent/60 hover:text-foreground"}`}><item.icon className="h-4 w-4"/>{item.label}</NavLink>)}</nav>
            <div className="border-t p-3"><Button variant="ghost" size="sm" className="w-full justify-start text-muted-foreground" onClick={()=>setDark(!dark)}>{dark?<Sun className="h-4 w-4"/>:<Moon className="h-4 w-4"/>}{dark?"浅色模式":"深色模式"}</Button></div>
        </aside>
        <main className="min-w-0 flex-1 overflow-auto safe-bottom md:pb-0"><div className="mx-auto max-w-7xl p-4 md:p-6">{children}</div></main>
        <nav className="fixed inset-x-0 bottom-0 z-20 flex h-[calc(4rem+env(safe-area-inset-bottom))] items-stretch border-t bg-sidebar pb-[env(safe-area-inset-bottom)] md:hidden">{MOBILE_NAV.map(item=><NavLink key={item.to} to={item.to} className={({isActive})=>`flex flex-1 flex-col items-center justify-center gap-1 text-[10px] ${isActive?"text-primary":"text-muted-foreground"}`}><item.icon className="h-5 w-5"/><span>{item.label}</span></NavLink>)}</nav>
    </div>
}
