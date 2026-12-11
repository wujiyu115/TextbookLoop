import { useQuery } from "@tanstack/react-query"
import { ArrowLeft } from "lucide-react"
import { Link, useParams } from "react-router-dom"
import { LessonContent } from "@/components/lesson-content"
import { assistantApi } from "@/learning-api"

export default function AssistantLesson() {
    const { id } = useParams()
    const query = useQuery({ queryKey: ["assistant", "lesson", id], queryFn: () => assistantApi.lesson(id!), enabled: Boolean(id) })
    const lesson = query.data
    return <div className="mx-auto max-w-4xl space-y-5">
        <Link to={lesson ? `/assistant?session=${lesson.session_id}&turn=${lesson.id}` : "/assistant"} className="inline-flex items-center gap-2 text-sm text-muted-foreground hover:underline"><ArrowLeft className="h-4 w-4" />返回 AI 对话</Link>
        {query.isPending && <p role="status">正在加载课件…</p>}
        {query.isError && <p role="alert" className="text-sm text-destructive">{query.error.message}</p>}
        {lesson && <>
            <h1 className="break-words text-2xl font-bold">{lesson.title}</h1>
            <LessonContent lesson={lesson} exportUrl={`/api/learning/assistant/lessons/${lesson.id}/export`} />
        </>}
    </div>
}
