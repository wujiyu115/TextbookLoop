import { useQuery } from "@tanstack/react-query"
import { Link } from "react-router-dom"
import { Button, Card, CardContent } from "@/components/ui"
import { learningApi, practiceUrl } from "@/learning-api"

export default function Review() {
    const mistakes = useQuery({ queryKey: ["mistakes"], queryFn: learningApi.mistakes })
    const mastery = useQuery({ queryKey: ["mastery"], queryFn: learningApi.mastery })
    const reviews = useQuery({ queryKey: ["reviews"], queryFn: learningApi.reviews })
    const lessons = useQuery({ queryKey: ["lessons"], queryFn: learningApi.lessons })
    return <div className="space-y-6">
        <h1 className="text-2xl font-bold">错题与复习</h1>
        <section className="space-y-3">
            <h2 className="text-lg font-semibold">今日复习</h2>
            {reviews.isPending && <p role="status">正在加载复习安排…</p>}
            {reviews.isError && <p role="alert">{reviews.error.message}</p>}
            {reviews.data?.length === 0 && <p className="text-sm text-muted-foreground">今天没有到期任务。</p>}
            {reviews.data?.map(task => <Card key={task.id}><CardContent className="flex flex-wrap items-center justify-between gap-3 p-4">
                <div><b>{task.knowledge_name}</b><p className="text-sm text-muted-foreground">{task.prompt}</p></div>
                <Button asChild size="sm"><Link to={practiceUrl(task)}>开始复习</Link></Button>
            </CardContent></Card>)}
        </section>
        <div className="grid gap-6 lg:grid-cols-[3fr_2fr]">
            <section className="space-y-3">
                <h2 className="text-lg font-semibold">待巩固错题</h2>
                {mistakes.isPending && <p role="status">正在加载错题…</p>}
                {mistakes.isError && <p role="alert">{mistakes.error.message}</p>}
                {mistakes.data?.length === 0 && <p className="text-sm text-muted-foreground">暂无待巩固错题。</p>}
                {mistakes.data?.map(task => {
                    const lesson = lessons.data?.find(item => item.knowledge_point_id === task.knowledge_point_id)
                    return <Card key={task.id}><CardContent className="space-y-2 p-4">
                        <b>{task.knowledge_name}</b><p>{task.prompt}</p>
                        <p className="text-sm text-muted-foreground">{task.correct_streak ? "已订正，等待到期复习" : task.misconception}</p>
                        <div className="flex flex-wrap gap-2">
                            <Button asChild size="sm" variant="outline"><Link to={practiceUrl(task)}>重做此题</Link></Button>
                            {lesson && <Button asChild size="sm" variant="outline"><Link to={`/lessons/${lesson.id}`}>回看讲解</Link></Button>}
                        </div>
                    </CardContent></Card>
                })}
            </section>
            <section className="space-y-3">
                <h2 className="text-lg font-semibold">知识点掌握度</h2>
                {mastery.isError && <p role="alert">{mastery.error.message}</p>}
                {mastery.data?.length === 0 && <p className="text-sm text-muted-foreground">完成练习后可查看掌握情况。</p>}
                {mastery.data?.map(item => <div key={item.knowledge_point_id}>
                    <div className="flex justify-between text-sm"><span>{item.name}</span><b>{Math.round(item.probability * 100)}%</b></div>
                    <progress aria-label={`${item.name}掌握度`} max={1} value={item.probability} className="h-2 w-full accent-primary" />
                </div>)}
            </section>
        </div>
    </div>
}
