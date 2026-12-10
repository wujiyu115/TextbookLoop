import { useQuery } from "@tanstack/react-query"
import { useEffect, useState } from "react"
import { toast } from "sonner"
import { learningApi } from "@/learning-api"
import { Button, Card, CardContent, CardHeader, CardTitle, Input } from "@/components/ui"

export function AnalysisProvider() {
    const query = useQuery({ queryKey: ["analysis-provider"], queryFn: learningApi.provider })
    const [provider, setProvider] = useState("openai")
    const [baseUrl, setBaseUrl] = useState("")
    const [model, setModel] = useState("")
    const [key, setKey] = useState("")
    const [saving, setSaving] = useState(false)
    useEffect(() => {
        if (query.data) { setProvider(query.data.provider || "openai"); setBaseUrl(query.data.base_url); setModel(query.data.model) }
    }, [query.data])
    return <Card>
        <CardHeader><CardTitle>统一生成模型</CardTitle></CardHeader>
        <CardContent className="space-y-3">
            <p className="text-sm text-muted-foreground">{query.data?.configured
                ? "已启用 AI：结合章节标题和正文，总结概念、规则与方法，并核验教材页码证据。"
                : "尚未配置 AI：知识分析、课件和题目生成将不可用，章节提取不受影响。"}</p>
            <div className="grid gap-2 sm:grid-cols-4">
                <select aria-label="模型接口类型" className="h-9 rounded-md border bg-background px-3 text-sm" value={provider} onChange={e => setProvider(e.target.value)}><option value="openai">OpenAI-compatible</option><option value="gemini">Gemini API</option></select>
                <Input aria-label="模型接口地址" placeholder="https://api.openai.com/v1" value={baseUrl} onChange={e => setBaseUrl(e.target.value)} />
                <Input aria-label="模型名称" placeholder="模型名称" value={model} onChange={e => setModel(e.target.value)} />
                <Input aria-label="API Key" type="password" autoComplete="off" placeholder="API Key（留空保留已有密钥）" value={key} onChange={e => setKey(e.target.value)} />
            </div>
            <div className="flex gap-2"><Button disabled={saving || !baseUrl} variant="outline" onClick={async () => {
                setSaving(true)
                try {
                    await learningApi.saveProvider({ provider, base_url: baseUrl, model, api_key: key || null })
                    setKey("")
                    await query.refetch()
                    toast.success("统一模型已保存")
                } catch (error) { toast.error(error instanceof Error ? error.message : "保存失败") }
                finally { setSaving(false) }
            }}>{saving ? "保存中…" : "保存统一模型"}</Button><Button variant="outline" disabled={!query.data?.configured} onClick={async()=>{try{const result=await learningApi.testProvider();toast.success(result.answer)}catch(error){toast.error(error instanceof Error?error.message:'连接失败')}}}>测试连接</Button></div>
        </CardContent>
    </Card>
}
