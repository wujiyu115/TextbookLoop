import { useQuery } from "@tanstack/react-query"
import { ArrowLeft, ArrowRight } from "lucide-react"
import { Link, useParams, useSearchParams } from "react-router-dom"
import { LessonContent } from "@/components/lesson-content"
import { Button } from "@/components/ui"
import { learningApi } from "@/learning-api"

export default function Lessons() {
    const { id } = useParams()
    const [params] = useSearchParams()
    const knowledge = params.get("knowledge")
    const list = useQuery({ queryKey: ["lessons"], queryFn: learningApi.lessons, enabled: !id })
    const detail = useQuery({ queryKey: ["lessons", id], queryFn: () => learningApi.lesson(id!), enabled: Boolean(id) })

    if (id) {
        const lesson = detail.isSuccess ? detail.data : undefined
        return <div className="mx-auto max-w-4xl space-y-5">
            <Link className="inline-flex items-center gap-2 text-sm text-muted-foreground hover:underline" to="/lessons"><ArrowLeft className="h-4 w-4" />全部课件</Link>
            {detail.isPending && <p role="status">正在加载课件…</p>}
            {detail.isError && <p role="alert" className="text-sm text-destructive">{detail.error.message}</p>}
            {lesson && <>
                <h1 className="text-2xl font-bold">{lesson.title}</h1>
                <LessonContent lesson={lesson} exportUrl={`/api/learning/lessons/${lesson.id}/export`} />
                <Button asChild><Link to={`/practice?knowledge=${lesson.knowledge_point_id}`}>开始练习<ArrowRight className="h-4 w-4" /></Link></Button>
            </>}
        </div>
    }

    const lessons = list.data?.filter(lesson => !knowledge || lesson.knowledge_point_id === knowledge)
    return <div className="space-y-5">
        <header className="flex flex-wrap items-center justify-between gap-3">
            <h1 className="text-2xl font-bold">课件与大纲</h1>
            {knowledge && <Button variant="outline" asChild><Link to="/lessons">查看全部课件</Link></Button>}
        </header>
        {list.isPending && <p role="status">正在加载课件…</p>}
        {list.isError && <p role="alert" className="text-sm text-destructive">{list.error.message}</p>}
        {lessons?.length === 0 && <p className="text-sm text-muted-foreground">{knowledge ? "这个知识点暂无已发布课件。" : "暂无已发布课件。"}</p>}
        <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
            {lessons?.map(lesson => <Link key={lesson.id} className="flex items-center justify-between gap-3 rounded-lg border bg-card p-4 hover:bg-accent" to={`/lessons/${lesson.id}`}>
                <div className="min-w-0"><h2 className="font-semibold">{lesson.title}</h2><p className="mt-1 text-sm text-muted-foreground">{lesson.textbook_title}</p></div>
                <ArrowRight className="h-4 w-4 shrink-0" />
            </Link>)}
        </div>
    </div>
}
