import { useQuery } from "@tanstack/react-query"
import { Loader2 } from "lucide-react"
import { Badge, Card, CardContent, Progress } from "@/components/ui"
import { learningApi } from "@/learning-api"

const labels: Record<string, string> = {
    ingest: "提取章节", analyze: "分析知识点",
    queued: "排队中", running: "正在处理", succeeded: "已完成", failed: "失败",
}

export default function GenerationTasks() {
    const query = useQuery({ queryKey: ["generation-jobs"], queryFn: learningApi.jobs, refetchInterval: 1200 })
    return <section className="space-y-4">
        <div><h2 className="text-lg font-semibold">生成任务</h2><p className="text-sm text-muted-foreground">章节提取和知识分析的进度与处理记录</p></div>
        {query.isError && <p className="text-sm text-destructive">任务加载失败，请稍后重试。</p>}
        {!query.isLoading && !query.data?.length && <p className="py-12 text-center text-muted-foreground">还没有生成任务，在知识点页面提取或分析教材后会显示在这里。</p>}
        {query.data?.map(job => <Card key={job.id}><CardContent className="space-y-3 p-4">
            <div className="flex items-center gap-2">
                {job.status === "running" && <Loader2 className="h-4 w-4 animate-spin" />}
                <h3 className="min-w-0 flex-1 truncate font-medium">{job.textbook_title || job.entity_id}</h3>
                <Badge>{labels[job.job_type] || job.job_type} · {labels[job.status] || job.status}</Badge>
            </div>
            <Progress value={job.progress} />
            <p className="text-xs text-muted-foreground">{job.progress}%{job.current_chapter ? ` · 第 ${job.current_chapter.current}/${job.current_chapter.total} 节：${job.current_chapter.title}` : ""}</p>
            {job.error && <p className="text-sm text-destructive">{job.error}</p>}
        </CardContent></Card>)}
    </section>
}
