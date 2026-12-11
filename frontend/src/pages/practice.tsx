import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useState } from "react"
import { Link, useSearchParams } from "react-router-dom"
import { Button, Card, CardContent, Input } from "@/components/ui"
import { learningApi, learningRequest, type Question } from "@/learning-api"

function Exercise({ question, nextId, similarId, onNext }: { question: Question; nextId?: string; similarId?: string; onNext: (id: string) => void }) {
    const [answer, setAnswer] = useState<number | string>("")
    const client = useQueryClient()
    const attempt = useMutation({
        mutationFn: () => learningApi.attempt({ question_id: question.id, answer }),
        onSuccess: () => {
            for (const key of ["reviews", "mistakes", "mastery", "learn-dashboard"]) void client.invalidateQueries({ queryKey: [key] })
        },
    })
    const following = attempt.data?.correct ? nextId : similarId
    const locked = attempt.isPending || attempt.isSuccess
    return <Card><CardContent className="space-y-4 p-5">
        <h2 className="text-lg font-semibold">{question.prompt}</h2>
        {question.question_type === "choice" ? <div className="space-y-2">{question.options.map((option, index) =>
            <button key={index} type="button" aria-pressed={answer === index} disabled={locked} onClick={() => setAnswer(index)} className={`w-full rounded-md border p-3 text-left ${answer === index ? "border-primary bg-accent" : ""}`}>
                {String.fromCharCode(65 + index)}. {option}
            </button>)}
        </div> : <Input aria-label="你的答案" disabled={locked} value={answer} inputMode={question.question_type === "numeric" ? "decimal" : "text"} placeholder="输入答案" onChange={event => setAnswer(event.target.value)} />}
        {!attempt.isSuccess && <Button disabled={locked || String(answer).trim() === ""} onClick={() => attempt.mutate()}>{attempt.isPending ? "提交中…" : "提交答案"}</Button>}
        {attempt.isError && <p role="alert" className="text-sm text-destructive">{attempt.error.message}</p>}
        {attempt.data && <div role="status" className="space-y-2 rounded-lg bg-muted p-4">
            <b>{attempt.data.correct ? "回答正确" : "再看一下解题思路"}</b>
            {attempt.data.misconception && <p className="text-sm">{attempt.data.misconception}</p>}
            <p className="whitespace-pre-line text-sm">{attempt.data.feedback}</p>
            <p className="text-xs text-muted-foreground">下次复习 · {new Date(attempt.data.due_at * 1000).toLocaleDateString()}</p>
        </div>}
        <div className="flex flex-wrap gap-2">
            {attempt.isSuccess && following && <Button onClick={() => onNext(following)}>{attempt.data.correct ? "下一题" : "做一道同类题"}</Button>}
            {attempt.isSuccess && <Button asChild variant="outline"><Link to="/review">查看复习安排</Link></Button>}
        </div>
    </CardContent></Card>
}

export default function Practice() {
    const [params, setParams] = useSearchParams()
    const kp = params.get("knowledge") || ""
    const target = params.get("question")
    const points = useQuery({ queryKey: ["published-knowledge"], queryFn: () => learningRequest<{ id: string; name: string }[]>("/knowledge?status=published") })
    const questions = useQuery({ queryKey: ["practice", kp], queryFn: () => learningApi.practice(kp), enabled: Boolean(kp) })
    const lessons = useQuery({ queryKey: ["lessons"], queryFn: learningApi.lessons, enabled: Boolean(kp) })
    const items = questions.data || []
    const index = target ? items.findIndex(item => item.id === target) : 0
    const question = items[index]
    const lesson = lessons.data?.find(item => item.knowledge_point_id === kp)
    return <div className="mx-auto max-w-2xl space-y-5">
        <h1 className="text-2xl font-bold">练习</h1>
        <select aria-label="练习知识点" className="h-10 w-full rounded-md border bg-background px-3" value={kp} onChange={event => setParams(event.target.value ? { knowledge: event.target.value } : {})}>
            <option value="">选择知识点</option>{points.data?.map(point => <option key={point.id} value={point.id}>{point.name}</option>)}
        </select>
        {points.isError && <p role="alert">{points.error.message}</p>}
        {kp && questions.isPending && <p role="status">正在加载练习…</p>}
        {questions.isError && <p role="alert">{questions.error.message}</p>}
        {kp && questions.isSuccess && !question && <p className="text-sm text-muted-foreground">{target ? "这道题已移出练习。" : "当前知识点暂无已发布练习。"}</p>}
        {question && <>
            <p className="text-sm text-muted-foreground">第 {index + 1} 题，共 {items.length} 题</p>
            <Exercise key={question.id} question={question} nextId={items[index + 1]?.id} similarId={items[index + 1]?.id || items.find(item => item.id !== question.id)?.id} onNext={id => setParams({ knowledge: kp, question: id })} />
        </>}
        {lesson && <Button asChild variant="outline"><Link to={`/lessons/${lesson.id}`}>回看知识点讲解</Link></Button>}
    </div>
}
