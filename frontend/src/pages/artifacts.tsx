import { useQuery } from "@tanstack/react-query"
import { Download, Presentation, Trash2 } from "lucide-react"
import { useEffect, useState } from "react"
import { toast } from "sonner"
import { Button, Card, CardContent } from "@/components/ui"
import { TeachingScene } from "@/components/teaching-scene"
import { learningApi } from "@/learning-api"

export default function Artifacts() {
    const points = useQuery({ queryKey: ["knowledge"], queryFn: () => learningApi.knowledge() })
    const artifacts = useQuery({ queryKey: ["artifacts"], queryFn: learningApi.artifacts })
    const [kp, setKp] = useState("")
    const [creating, setCreating] = useState(false)
    const [deleting, setDeleting] = useState(false)
    const [active, setActive] = useState<string | null>(null)
    const [job, setJob] = useState<any>(null)
    useEffect(()=>{
        if(!job?.id || !['queued','running'].includes(job.status))return
        const timer=setInterval(async()=>{
            const result=await learningApi.job(job.id);setJob(result)
            if(!['queued','running'].includes(result.status)){
                clearInterval(timer);setCreating(false)
                if(result.status==='succeeded'){await artifacts.refetch();setActive(result.output.artifact_id);toast.success('完整流程已生成，请审核课件和题目')}
                else toast.error(result.error||'生成失败')
            }
        },1200)
        return()=>clearInterval(timer)
    },[job?.id,job?.status])
    const selected = artifacts.data?.find(item => item.id === active) || artifacts.data?.[0]
    async function generate() {
        setCreating(true)
        try {
            const result = await learningApi.pipeline(kp)
            setJob(result)
        } catch (error) { setCreating(false);toast.error(error instanceof Error ? error.message : "生成失败") }
    }
    async function removeSelected() {
        if (!selected || !confirm(`删除课件「${selected.title}」？不会删除知识点和练习题。`)) return
        setDeleting(true)
        try { await learningApi.deleteArtifact(selected.id); setActive(null); await artifacts.refetch(); toast.success('课件已删除') }
        catch(error) { toast.error(error instanceof Error ? error.message : '删除失败') }
        finally { setDeleting(false) }
    }
    return <div className="space-y-6">
        <div><h1 className="text-2xl font-bold">课件与图解</h1><p className="text-sm text-muted-foreground">统一模型依据教材正文生成儿童讲解、实际图解和随堂检查</p></div>
        <Card><CardContent className="flex gap-2 p-4"><select className="h-9 flex-1 rounded-md border bg-background px-3" value={kp} onChange={e => setKp(e.target.value)}><option value="">选择已审核知识点</option>{points.data?.filter(x => x.status === "published").map(x => <option key={x.id} value={x.id}>{x.name}</option>)}</select><Button disabled={!kp || creating} onClick={generate}><Presentation className="h-4 w-4" />{creating ? "模型生成中…" : "生成讲解、图解和练习"}</Button></CardContent></Card>
        {job&&<p className="text-sm text-muted-foreground">{job.progress}% · {job.current_chapter?.title||job.status}{job.error?`：${job.error}`:''}</p>}
        <div className="grid gap-5 lg:grid-cols-[260px_1fr]">
            <aside className="space-y-2">{artifacts.data?.map(a => <button key={a.id} onClick={() => setActive(a.id)} className={`w-full rounded-md border p-3 text-left text-sm ${selected?.id === a.id ? "border-primary bg-accent" : ""}`}><b>{a.title}</b><div className="text-xs text-muted-foreground">{a.scenes.length} 个教学场景</div></button>)}</aside>
            {selected ? <main className="space-y-4"><div className="flex items-center justify-between"><h2 className="text-xl font-bold">{selected.title}</h2><div className="flex gap-2"><Button asChild variant="outline" size="sm"><a href={`/api/learning/artifacts/${selected.id}/export?format=html`}><Download className="h-4 w-4" />离线HTML</a></Button><Button asChild variant="outline" size="sm"><a href={`/api/learning/artifacts/${selected.id}/export?format=zip`}>资源包</a></Button><Button variant="outline" size="sm" disabled={deleting || creating} onClick={removeSelected}><Trash2 className="h-4 w-4 text-destructive"/>{deleting?'删除中…':'删除课件'}</Button></div></div>{selected.scenes.map((scene: any, i: number) => <TeachingScene key={i} scene={scene} />)}</main> : <p className="py-16 text-center text-muted-foreground">配置统一模型并生成第一个完整课件。</p>}
        </div>
    </div>
}
