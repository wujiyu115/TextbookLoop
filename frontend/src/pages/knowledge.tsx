import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { Brain, FileSearch, Loader2, Network } from "lucide-react"
import { useEffect, useRef, useState } from "react"
import { Link } from "react-router-dom"
import { toast } from "sonner"
import { Button, Card, CardContent, CardHeader, CardTitle, Progress } from "@/components/ui"
import { learningApi } from "@/learning-api"
import { api } from "@/api"

export default function Knowledge() {
    const qc = useQueryClient()
    const [file, setFile] = useState("")
    const [job, setJob] = useState<any>(null)
    const [submitting, setSubmitting] = useState(false)
    const submittingRef = useRef(false)
    const books = useQuery({ queryKey: ["learning-books"], queryFn: learningApi.textbooks })
    const library = useQuery({ queryKey: ["library", ""], queryFn: () => api.library("") })
    const points = useQuery({ queryKey: ["knowledge"], queryFn: () => learningApi.knowledge() })
    const busy = submitting || Boolean(job && ["queued", "running"].includes(job.status))
    async function toggleKnowledge(id: string, status: string) {
        try {
            await learningApi.updateKnowledge(id, { status: status === "published" ? "draft" : "published" })
            await Promise.all(["knowledge", "published-knowledge", "lessons", "practice", "reviews", "mistakes", "learn-dashboard"].map(key => qc.invalidateQueries({ queryKey: [key] })))
        } catch (error) { toast.error(error instanceof Error ? error.message : "知识点状态更新失败") }
    }
    function refresh() {
        qc.invalidateQueries({ queryKey: ["learning-books"] })
        qc.invalidateQueries({ queryKey: ["knowledge"] })
    }
    useEffect(() => {
        if (!job?.id || !["queued", "running"].includes(job.status)) return
        let disposed = false
        const timer = setInterval(async () => {
            try {
                const next = await learningApi.job(job.id)
                if (disposed) return
                setJob(next)
                if (!["queued", "running"].includes(next.status)) {
                    clearInterval(timer); refresh()
                    next.status === "succeeded" ? toast.success("处理完成") : toast.error(next.error || "处理失败")
                }
            } catch { if (!disposed) toast.error("进度查询失败，稍后重试") }
        }, 800)
        return () => { disposed = true; clearInterval(timer) }
    }, [job?.id, job?.status])
    const importM = useMutation({ mutationFn: () => learningApi.importTextbook({ file }), onSuccess: () => { toast.success("教材已登记"); refresh() }, onError: (e: Error) => toast.error(e.message) })
    async function start(action: "ingest" | "analyze", id: string) {
        if (submittingRef.current || busy) return
        submittingRef.current = true; setSubmitting(true)
        try { setJob(action === "ingest" ? await learningApi.ingest(id) : await learningApi.analyzeTextbook(id)) }
        catch (error) { toast.error(error instanceof Error ? error.message : "提交失败") }
        finally { submittingRef.current = false; setSubmitting(false) }
    }
    return <div className="space-y-6">
        <header><h1 className="text-2xl font-bold">知识点</h1><p className="text-sm text-muted-foreground">先读取 PDF 目录与正文（不调用 AI），再由模型总结章节知识。<Link to="/models" className="ml-2 underline">模型配置</Link></p></header>
        {submitting && !job && <p role="status" className="flex items-center gap-2 text-sm"><Loader2 className="h-4 w-4 animate-spin" />正在提交任务…</p>}
        {job && <Card><CardContent className="space-y-3 p-4"><div className="flex items-center gap-2">{busy && <Loader2 className="h-4 w-4 animate-spin" />}<b>{job.job_type === "ingest" ? "提取章节与页码（非 AI）" : "AI 知识点分析"}</b><span className="ml-auto">{job.progress}%</span></div><Progress value={job.progress} /><p className="text-sm text-muted-foreground">{job.current_chapter ? `第 ${job.current_chapter.current}/${job.current_chapter.total} 节：${job.current_chapter.title}` : job.current_page ? `已提取 ${job.current_page}/${job.total_pages} 页` : job.status}</p>{job.error && <p className="text-sm text-destructive">{job.error}</p>}</CardContent></Card>}
        <Card><CardHeader><CardTitle>导入本地教材</CardTitle></CardHeader><CardContent className="flex gap-2"><select className="h-9 min-w-0 flex-1 rounded-md border bg-background px-3 text-sm" value={file} onChange={e => setFile(e.target.value)}><option value="">选择教材库中的 PDF</option>{library.data?.items.filter(x => x.file_format === "pdf").map(x => <option value={x.file} key={x.file}>{x.title}</option>)}</select><Button disabled={!file || busy || importM.isPending} onClick={() => importM.mutate()}><FileSearch className="h-4 w-4" />登记</Button></CardContent></Card>
        <div className="grid gap-4 lg:grid-cols-2">{books.data?.map(book => {
            const thisJob = job?.entity_id === book.id
            return <Card key={book.id}><CardHeader><CardTitle>{book.title}</CardTitle></CardHeader><CardContent className="space-y-3"><p className="text-sm text-muted-foreground">{book.chapter_count} 个目录章节 · {book.knowledge_count} 个知识点</p><div className="flex gap-2"><Button disabled={busy} variant="outline" onClick={() => start("ingest", book.id)}>{busy && thisJob && <Loader2 className="h-4 w-4 animate-spin" />}提取章节</Button><Button disabled={busy || book.status !== "ingested"} variant="outline" onClick={() => start("analyze", book.id)}><Brain className="h-4 w-4" />{busy && thisJob ? "处理中…" : "分析知识点"}</Button></div><p className="text-xs text-muted-foreground">全书校验完成后更新知识点。内容、目标与教材证据一致的知识点保留发布状态和学习进度，变更的知识点重新审核。</p></CardContent></Card>
        })}</div>
        <Card><CardHeader><CardTitle className="flex items-center gap-2"><Network className="h-5 w-5" />知识点审核</CardTitle></CardHeader><CardContent className="space-y-2">{points.data?.map(k => <div key={k.id} className="flex flex-col gap-2 rounded-md border p-3 sm:flex-row sm:items-center"><div className="flex-1"><h3 className="font-medium">{k.name}</h3><p className="text-sm text-muted-foreground">{k.description}</p><ul className="mt-2 list-inside list-disc text-xs text-muted-foreground">{k.mastery_criteria?.map((goal: string) => <li key={goal}>{goal}</li>)}</ul></div><Button size="sm" variant={k.status === "published" ? "outline" : "default"} onClick={() => toggleKnowledge(k.id, k.status)}>{k.status === "published" ? "撤回" : "审核发布"}</Button></div>)}</CardContent></Card>
    </div>
}
