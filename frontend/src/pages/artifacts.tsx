import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useEffect, useRef, useState } from "react"
import { Link } from "react-router-dom"
import { toast } from "sonner"
import { LessonContent } from "@/components/lesson-content"
import { Button, Card, CardContent } from "@/components/ui"
import { learningApi, type Lesson, type Question } from "@/learning-api"

function OutlineEditor({ lesson }: { lesson: Lesson }) {
    const client = useQueryClient()
    const [editing, setEditing] = useState(false)
    const [goals, setGoals] = useState(lesson.outline.goals.join("\n"))
    const [topics, setTopics] = useState(lesson.scenes.map(scene => scene.title || "").join("\n"))
    const save = useMutation({
        mutationFn: () => learningApi.updateOutline(lesson.id, goals.trim().split("\n"), topics.trim().split("\n"), lesson.revision),
        onSuccess: async () => { setEditing(false); await client.invalidateQueries({ queryKey: ["artifacts"] }); toast.success("大纲已保存") },
        onError: error => toast.error(error.message),
    })
    if (!editing) return <Button variant="outline" size="sm" onClick={() => setEditing(true)}>编辑大纲</Button>
    return <form className="space-y-3 rounded-lg border p-4" onSubmit={event => { event.preventDefault(); save.mutate() }}>
        <label className="block text-sm font-medium">学习目标（每行一项）<textarea required className="mt-1 block w-full rounded-md border bg-background p-2" rows={3} value={goals} onChange={event => setGoals(event.target.value)} /></label>
        <label className="block text-sm font-medium">场景标题（每行一项，按课件顺序）<textarea required className="mt-1 block w-full rounded-md border bg-background p-2" rows={lesson.scenes.length} value={topics} onChange={event => setTopics(event.target.value)} /></label>
        <div className="flex gap-2"><Button size="sm" type="submit" disabled={save.isPending}>保存大纲</Button><Button type="button" variant="outline" size="sm" disabled={save.isPending} onClick={() => { setEditing(false); setGoals(lesson.outline.goals.join("\n")); setTopics(lesson.scenes.map(scene => scene.title || "").join("\n")) }}>取消</Button></div>
    </form>
}

function QuestionPreview({ question }: { question: Question }) {
    const answer = question.answer
    return <div className="space-y-2">
        <p className="font-medium">{question.prompt}</p>
        {question.options.length > 0 && <ol className="list-[upper-alpha] space-y-1 pl-5 text-sm">
            {question.options.map((option, index) => <li key={index} className={index === answer?.index ? "font-semibold text-primary" : undefined}>{option}</li>)}
        </ol>}
        {answer?.index !== undefined && <p className="text-sm">答案　{String.fromCharCode(65 + answer.index)}. {question.options[answer.index]}</p>}
        {answer?.value !== undefined && <p className="text-sm">答案　{answer.value} {answer.unit}</p>}
        <p className="whitespace-pre-line text-sm text-muted-foreground">{question.explanation}</p>
    </div>
}

export default function Artifacts() {
    const client = useQueryClient()
    const points = useQuery({ queryKey: ["knowledge"], queryFn: () => learningApi.knowledge() })
    const artifacts = useQuery({ queryKey: ["artifacts"], queryFn: learningApi.artifacts })
    const [kp, setKp] = useState("")
    const [active, setActive] = useState<string>()
    const [jobId, setJobId] = useState<string>()
    const handledJob = useRef<string>()
    const jobQuery = useQuery({
        queryKey: ["generation-job", jobId], queryFn: () => learningApi.job(jobId!), enabled: Boolean(jobId),
        refetchInterval: query => ["succeeded", "failed", "cancelled"].includes(query.state.data?.status) ? false : 1200,
    })
    const job = jobQuery.data
    const visibleArtifacts = artifacts.data?.filter(item => !kp || item.knowledge_point_id === kp)
    const selected = visibleArtifacts?.find(item => item.id === active) || visibleArtifacts?.[0]
    const questionKp = kp || selected?.knowledge_point_id || ""
    const questions = useQuery({ queryKey: ["questions", questionKp], queryFn: () => learningApi.questions(questionKp), enabled: Boolean(questionKp) })
    const canGenerateQuestions = points.data?.some(point => point.id === questionKp && point.status === "published")

    useEffect(() => {
        if (!job || !["succeeded", "failed", "cancelled"].includes(job.status) || handledJob.current === job.id) return
        handledJob.current = job.id
        void client.invalidateQueries({ queryKey: ["artifacts"] })
        void client.invalidateQueries({ queryKey: ["questions"] })
        if (job.status === "succeeded") {
            setActive(job.output.artifact_id)
            toast.success("草稿已生成")
        } else toast.error(job.error || "生成未完成")
    }, [client, job])

    const generate = useMutation({ mutationFn: learningApi.pipeline, onSuccess: result => setJobId(result.id), onError: error => toast.error(error.message) })
    const busy = generate.isPending || Boolean(jobId && (!job || ["queued", "running"].includes(job.status)))
    const refreshContent = async () => {
        await Promise.all([client.invalidateQueries({ queryKey: ["artifacts"] }), client.invalidateQueries({ queryKey: ["lessons"] })])
    }
    const publication = useMutation({
        mutationFn: (published: boolean) => learningApi.publishArtifact(selected!.id, published, selected!.revision),
        onSuccess: async result => { await refreshContent(); toast.success(result.status === "published" ? "课件和大纲已发布" : "课件已撤回") },
        onError: error => toast.error(error.message),
    })
    const remove = useMutation({
        mutationFn: learningApi.deleteArtifact,
        onSuccess: async () => { setActive(undefined); await refreshContent(); toast.success("课件已删除") },
        onError: error => toast.error(error.message),
    })
    const generateQuestions = useMutation({
        mutationFn: learningApi.generateQuestions,
        onSuccess: async () => { await client.invalidateQueries({ queryKey: ["questions"] }); toast.success("练习草稿已生成") },
        onError: error => toast.error(error.message),
    })
    const questionAction = useMutation({
        mutationFn: async ({ id, publish }: { id: string; publish: boolean }) => {
            if (publish) {
                const result = await learningApi.publishQuestions([id])
                if (!result.published) throw new Error("请确认知识点和题目草稿的状态")
            } else await learningApi.deleteQuestion(id)
        },
        onSuccess: async () => {
            await Promise.all(["questions", "practice", "reviews", "mistakes"].map(key => client.invalidateQueries({ queryKey: [key] })))
        },
        onError: error => toast.error(error.message),
    })

    return <div className="space-y-6">
        <header><h1 className="text-2xl font-bold">课件与练习制作</h1><p className="mt-1 text-sm text-muted-foreground">选择已发布的知识点生成草稿。审核后，课件、大纲和题目会出现在学习区。</p></header>
        <Card><CardContent className="flex flex-wrap gap-2 p-4">
            <select aria-label="制作知识点" className="h-9 min-w-0 flex-1 rounded-md border bg-background px-3 text-sm" value={kp} disabled={busy} onChange={event => { setKp(event.target.value); setActive(undefined) }}>
                <option value="">全部课件</option>
                {points.data?.filter(point => point.status === "published").map(point => <option key={point.id} value={point.id}>{point.name}</option>)}
            </select>
            <Button disabled={!kp || busy} onClick={() => generate.mutate(kp)}>{busy ? "生成中…" : "生成课件和练习"}</Button>
        </CardContent></Card>
        {job && <p role="status" className="text-sm text-muted-foreground">{job.progress}% · {job.error || (job.status === "succeeded" ? "草稿已生成" : job.current_chapter?.title || "等待处理")}</p>}
        {jobQuery.isError && <p role="alert" className="text-sm text-destructive">{jobQuery.error.message}</p>}
        {artifacts.isError && <p role="alert" className="text-sm text-destructive">{artifacts.error.message}</p>}
        <div className="grid gap-5 lg:grid-cols-[240px_minmax(0,1fr)]">
            <aside aria-label="课件列表" className="space-y-2">
                {visibleArtifacts?.map(item => <button type="button" key={item.id} aria-pressed={selected?.id === item.id} onClick={() => setActive(item.id)} className={`w-full rounded-md border p-3 text-left text-sm ${selected?.id === item.id ? "border-primary bg-accent" : "hover:bg-accent"}`}>
                    <b>{item.title}</b><p className="text-xs text-muted-foreground">{item.status === "published" ? "已发布" : "草稿"} · {item.scenes.length} 个场景</p>
                </button>)}
                {visibleArtifacts?.length === 0 && <p className="text-sm text-muted-foreground">暂无课件。</p>}
            </aside>
            <div className="min-w-0 space-y-6">
                {selected && <section className="space-y-4">
                    <div className="flex flex-wrap items-center justify-between gap-3">
                        <h2 className="text-xl font-semibold">{selected.title}</h2>
                        <div className="flex flex-wrap gap-2">
                            {selected.status === "published" && <Button asChild variant="outline" size="sm"><Link to={`/lessons/${selected.id}`}>在学习区查看</Link></Button>}
                            <Button size="sm" variant={selected.status === "published" ? "outline" : "default"} disabled={publication.isPending || remove.isPending} onClick={() => publication.mutate(selected.status !== "published")}>
                                {selected.status === "published" ? "撤回课件" : "发布课件和大纲"}
                            </Button>
                            <Button size="sm" variant="outline" disabled={remove.isPending || publication.isPending} onClick={() => {
                                if (confirm(`删除课件「${selected.title}」？`)) remove.mutate(selected.id)
                            }}>删除课件</Button>
                        </div>
                    </div>
                    {selected.status === "draft" && <OutlineEditor key={`${selected.id}-${selected.revision}`} lesson={selected} />}
                    <LessonContent lesson={selected} exportUrl={`/api/learning/artifacts/${selected.id}/export`} />
                </section>}
                {questionKp && <section className="space-y-3">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                        <h2 className="text-xl font-semibold">练习审核</h2>
                        {canGenerateQuestions && <Button variant="outline" size="sm" disabled={busy || generateQuestions.isPending} onClick={() => generateQuestions.mutate(questionKp)}>
                            {generateQuestions.isPending ? "出题中…" : "生成练习题"}
                        </Button>}
                    </div>
                    {questions.isError && <p role="alert" className="text-sm text-destructive">{questions.error.message}</p>}
                    {questions.data?.length === 0 && <p className="text-sm text-muted-foreground">暂无练习题。</p>}
                    {questions.data?.map(question => <Card key={question.id}><CardContent className="space-y-3 p-4">
                        <p className="text-xs text-muted-foreground">{question.status === "published" ? "已发布" : "待审核"}</p>
                        <QuestionPreview question={question} />
                        <div className="flex flex-wrap gap-2">
                            {question.status === "draft" && <Button size="sm" disabled={questionAction.isPending} onClick={() => questionAction.mutate({ id: question.id, publish: true })}>发布此题</Button>}
                            <Button size="sm" variant="outline" disabled={questionAction.isPending} onClick={() => {
                                if (confirm("移除此题？已有作答记录会保留。")) questionAction.mutate({ id: question.id, publish: false })
                            }}>移除此题</Button>
                        </div>
                    </CardContent></Card>)}
                </section>}
            </div>
        </div>
    </div>
}
