import { useQuery } from "@tanstack/react-query"
import { Link } from "react-router-dom"
import { Button, Card, CardContent } from "@/components/ui"
import { learningApi, practiceUrl } from "@/learning-api"

export default function Dashboard() {
    const reviews = useQuery({ queryKey: ["reviews"], queryFn: learningApi.reviews })
    const stats = useQuery({ queryKey: ["learn-dashboard"], queryFn: () => learningApi.dashboard() })
    const lessons = useQuery({ queryKey: ["lessons"], queryFn: learningApi.lessons })
    const first = reviews.data?.[0]
    return <div className="space-y-6">
        <h1 className="text-2xl font-bold">今日学习</h1>
        <Card><CardContent className="space-y-4 p-5">
            <h2 className="text-lg font-semibold">{first ? `今日有 ${reviews.data?.length} 道题待复习` : "今日复习"}</h2>
            {reviews.isError && <p role="alert">{reviews.error.message}</p>}
            {reviews.isPending && <p role="status">正在加载复习安排…</p>}
            {first && <><p>{first.knowledge_name} · {first.prompt}</p><Button asChild><Link to={practiceUrl(first)}>开始今日复习</Link></Button></>}
            {reviews.data?.length === 0 && <><p className="text-sm text-muted-foreground">今天没有到期任务，可以继续学习新内容。</p><Button asChild><Link to="/lessons">浏览课件与大纲</Link></Button></>}
        </CardContent></Card>
        <div className="grid gap-3 sm:grid-cols-2">
            <Link to="/review" className="rounded-lg border p-4 hover:bg-accent"><h2 className="font-semibold">待巩固错题</h2><p className="mt-1 text-sm text-muted-foreground">{stats.data?.open_mistakes ?? "—"} 道题</p></Link>
            <Link to="/practice" className="rounded-lg border p-4 hover:bg-accent"><h2 className="font-semibold">知识点练习</h2><p className="mt-1 text-sm text-muted-foreground">选择知识点开始作答</p></Link>
        </div>
        <section className="space-y-3">
            <div className="flex items-center justify-between gap-3"><h2 className="text-lg font-semibold">最新课件</h2><Link className="text-sm underline" to="/lessons">查看全部</Link></div>
            {lessons.isError && <p role="alert">{lessons.error.message}</p>}
            {lessons.data?.length === 0 && <p className="text-sm text-muted-foreground">暂无已发布课件。</p>}
            {lessons.data?.slice(0, 4).map(lesson => <Link to={`/lessons/${lesson.id}`} key={lesson.id} className="block rounded-lg border bg-card p-4 hover:bg-accent"><b>{lesson.title}</b><p className="text-sm text-muted-foreground">{lesson.textbook_title}</p></Link>)}
        </section>
    </div>
}
