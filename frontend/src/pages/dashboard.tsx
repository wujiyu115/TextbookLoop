import { useQuery } from "@tanstack/react-query"
import { BookOpen, Brain, CircleAlert, CalendarClock, ArrowRight } from "lucide-react"
import { Link } from "react-router-dom"
import { Card, CardContent } from "@/components/ui"
import { learningApi } from "@/learning-api"

const steps = [
    { to: "/materials/sources", label: "导入教材", description: "查找资源并下载到教材中心" },
    { to: "/knowledge", label: "提取章节", description: "整理目录和教材正文" },
    { to: "/knowledge", label: "审核知识点", description: "确认章节的核心知识" },
    { to: "/artifacts", label: "生成课件和题目", description: "准备讲解、图解与练习" },
    { to: "/practice", label: "开始练习", description: "作答并查看即时反馈" },
    { to: "/review", label: "复习错题", description: "巩固薄弱知识点" },
]

export default function Dashboard() {
    const { data } = useQuery({ queryKey: ["learn-dashboard"], queryFn: () => learningApi.dashboard() })
    const cards = [[BookOpen, "教材", data?.textbooks], [Brain, "已发布知识点", data?.knowledge],
        [CircleAlert, "待解决错题", data?.open_mistakes], [CalendarClock, "今日复习", data?.due_reviews]] as const
    return <div className="space-y-6">
        <div><h1 className="text-2xl font-bold">学习首页</h1><p className="text-sm text-muted-foreground">从教材出发，形成学习、练习和复习闭环</p></div>
        <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">{cards.map(([Icon, label, value]) => <Card key={label}><CardContent className="p-4"><Icon className="mb-3 h-5 w-5 text-muted-foreground" /><div className="text-2xl font-bold">{value ?? "-"}</div><div className="text-sm text-muted-foreground">{label}</div></CardContent></Card>)}</div>
        <section className="space-y-3"><h2 className="font-semibold">学习流程</h2>
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">{steps.map((step, i) => <Link key={step.label} to={step.to} className="group rounded-lg border p-4 transition-colors hover:bg-accent">
                <div className="flex items-center gap-2"><span className="flex h-6 w-6 items-center justify-center rounded-full bg-primary text-xs text-primary-foreground">{i + 1}</span><h3 className="font-medium">{step.label}</h3><ArrowRight className="ml-auto h-4 w-4 text-muted-foreground" /></div>
                <p className="mt-2 text-sm text-muted-foreground">{step.description}</p>
            </Link>)}</div>
        </section>
        <Card><CardContent className="p-6"><div className="text-sm text-muted-foreground">平均掌握度</div><div className="mt-2 text-4xl font-bold">{Math.round((data?.average_mastery || 0) * 100)}%</div></CardContent></Card>
    </div>
}
