import { useQuery } from "@tanstack/react-query"
import { CheckCircle2, Trash2, XCircle } from "lucide-react"
import { useState } from "react"
import { toast } from "sonner"
import { Button, Card, CardContent, CardHeader, CardTitle, Input } from "@/components/ui"
import { learningApi } from "@/learning-api"

export default function Practice() {
    const points = useQuery({ queryKey: ["knowledge"], queryFn: () => learningApi.knowledge() })
    const [kp, setKp] = useState("")
    const questions = useQuery({ queryKey: ["practice", kp], queryFn: () => learningApi.practice(kp), enabled: !!kp })
    const [index, setIndex] = useState(0)
    const [answer, setAnswer] = useState<any>(null)
    const [result, setResult] = useState<any>(null)
    const [generating, setGenerating] = useState(false)
    const [deleting, setDeleting] = useState(false)
    const question = questions.data?.[index]
    async function selectKnowledge(id: string) {
        setKp(id); setIndex(0); setAnswer(null); setResult(null)
        if (!id) return
        const existing = await learningApi.questions(id)
        if (existing.length) return
        setGenerating(true)
        try {
            const generated = await learningApi.generateQuestions(id)
            await learningApi.publishQuestions(generated.map((item: any) => item.id))
            await questions.refetch()
            toast.success("模型已生成并独立复核练习题")
        } catch (error) {
            setKp(""); toast.error(error instanceof Error ? error.message : "出题失败")
        } finally { setGenerating(false) }
    }
    async function removeQuestion() {
        if(!question || !confirm('删除当前题目？已有作答、错题记录会保留，题目将从练习中移除。'))return
        setDeleting(true)
        try {
            const removed=await learningApi.deleteQuestion(question.id)
            setIndex(0);setAnswer(null);setResult(null)
            await questions.refetch()
            toast.success(removed.archived?'题目已移除，历史学习记录已保留':'题目已删除')
        }catch(error){toast.error(error instanceof Error?error.message:'删除失败')}
        finally{setDeleting(false)}
    }
    return <div className="space-y-6">
        <div><h1 className="text-2xl font-bold">练习</h1><p className="text-sm text-muted-foreground">模型依据教材生成有数字情境、计算过程和错误诊断的练习</p></div>
        <select disabled={generating} className="h-9 w-full max-w-md rounded-md border bg-background px-3" value={kp} onChange={e => selectKnowledge(e.target.value)}><option value="">选择已发布知识点</option>{points.data?.filter(x => x.status === "published").map(x => <option key={x.id} value={x.id}>{x.name}</option>)}</select>
        {kp&&!questions.isLoading&&!questions.data?.length&&!generating&&<p className="text-sm text-muted-foreground">当前知识点没有已发布练习题。</p>}
        {generating && <p className="text-sm text-muted-foreground">正在生成题目，并由模型独立解答复核…</p>}
        {question && <Card className="max-w-2xl"><CardHeader><div className="mb-2 text-xs text-muted-foreground">{question.difficulty} · {question.question_type === "numeric" ? "计算题" : "选择题"}</div><CardTitle>{question.prompt}</CardTitle></CardHeader><CardContent className="space-y-4">
            {question.question_type === "choice" ? <div className="space-y-2">{question.options.map((option: string, i: number) => <button key={i} className={`w-full rounded-md border p-3 text-left ${answer === i ? "border-primary bg-accent" : ""}`} onClick={() => setAnswer(i)}>{String.fromCharCode(65 + i)}. {option}</button>)}</div> : <Input inputMode="decimal" placeholder="输入数值答案" onChange={e => setAnswer(e.target.value)} />}
            <Button disabled={answer === null || answer === ""} onClick={async () => setResult(await learningApi.attempt({ question_id: question.id, answer }))}>提交答案</Button>
            {result && <div className={`rounded-md p-4 ${result.correct ? "bg-green-500/10" : "bg-red-500/10"}`}>{result.correct ? <CheckCircle2 className="inline h-5 w-5 text-green-600" /> : <XCircle className="inline h-5 w-5 text-red-600" />} <b>{result.correct ? "回答正确" : "需要再复习"}</b><p className="mt-2 whitespace-pre-line text-sm">{result.feedback}</p></div>}
            <div className="flex justify-between"><span className="text-sm text-muted-foreground">{index + 1} / {questions.data?.length}</span><Button variant="outline" disabled={deleting} onClick={removeQuestion}><Trash2 className="h-4 w-4 text-destructive"/>{deleting?'删除中…':'删除题目'}</Button><Button variant="outline" disabled={index + 1 >= (questions.data?.length || 0)} onClick={() => { setIndex(index + 1); setAnswer(null); setResult(null) }}>下一题</Button></div>
        </CardContent></Card>}
    </div>
}
