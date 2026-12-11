import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { ArrowRight, BookOpen, History, MessageCircle, Plus, Send, Sparkles } from "lucide-react"
import { useEffect, useRef, useState } from "react"
import { Link, useSearchParams } from "react-router-dom"
import { Button } from "@/components/ui"
import { assistantApi, type AssistantTurn } from "@/learning-api"

function CoursewareLink({ turn }: { turn: Pick<AssistantTurn, "id" | "lesson_title"> }) {
    if (!turn.lesson_title) return null
    return <Link to={`/assistant/lessons/${turn.id}`} className="flex min-w-0 items-center gap-3 rounded-xl border bg-card p-3 text-card-foreground hover:border-primary/50 hover:bg-accent">
        <div className="rounded-lg bg-primary/10 p-2 text-primary"><BookOpen className="h-5 w-5" /></div>
        <div className="min-w-0 flex-1"><p className="break-words font-medium">{turn.lesson_title}</p><p className="text-xs text-muted-foreground">观看课件与图解</p></div>
        <ArrowRight aria-hidden="true" className="h-4 w-4 shrink-0 text-muted-foreground" />
    </Link>
}

export default function Assistant() {
    const client = useQueryClient()
    const [params, setParams] = useSearchParams()
    const historyView = params.get("view") === "history"
    const sessions = useQuery({ queryKey: ["assistant", "sessions"], queryFn: assistantApi.sessions })
    const sessionId = params.get("session") || sessions.data?.[0]?.id
    const session = useQuery({
        queryKey: ["assistant", "session", sessionId], queryFn: () => assistantApi.session(sessionId!), enabled: Boolean(sessionId) && !historyView,
        refetchInterval: query => query.state.data?.turns.some(turn => turn.status === "pending") ? 1200 : false,
    })
    const history = useQuery({ queryKey: ["assistant", "history"], queryFn: assistantApi.history, enabled: historyView })
    const [draft, setDraft] = useState("")
    const [error, setError] = useState("")
    const bottom = useRef<HTMLDivElement>(null)
    const composer = useRef<HTMLTextAreaElement>(null)
    const turns = session.data?.turns || []
    const last = turns[turns.length - 1]
    const targetTurn = params.get("turn")
    const pending = last?.status === "pending"

    useEffect(() => {
        if (!last || historyView) return
        if (targetTurn) document.getElementById(`turn-${targetTurn}`)?.scrollIntoView({ block: "start" })
        else bottom.current?.scrollIntoView({ block: "end" })
    }, [sessionId, last?.id, last?.status, targetTurn, historyView])

    function openSession(id: string) {
        setDraft("")
        setError("")
        setParams({ session: id })
    }

    const create = useMutation({
        mutationFn: assistantApi.create,
        onSuccess: data => { openSession(data.id); void client.invalidateQueries({ queryKey: ["assistant", "sessions"] }) },
        onError: cause => setError(cause.message),
    })
    const send = useMutation({
        mutationFn: async (makeLesson: boolean) => {
            const id = sessionId || (await assistantApi.create()).id
            if (!sessionId) {
                setParams({ session: id })
                void client.invalidateQueries({ queryKey: ["assistant", "sessions"] })
            }
            await assistantApi.send(id, draft.trim(), makeLesson)
            return id
        },
        onSuccess: async id => {
            setDraft("")
            await Promise.all([client.invalidateQueries({ queryKey: ["assistant", "session", id] }), client.invalidateQueries({ queryKey: ["assistant", "sessions"] }), client.invalidateQueries({ queryKey: ["assistant", "history"] })])
        },
        onError: cause => setError(cause.message),
    })
    const busy = create.isPending || send.isPending
    const canSend = Boolean(draft.trim()) && !busy && !pending && sessions.isSuccess && (!sessionId || !session.isPending)
    function submit(makeLesson: boolean) {
        if (!canSend) return
        setError("")
        if (targetTurn) setParams(sessionId ? { session: sessionId } : {}, { replace: true })
        send.mutate(makeLesson)
    }

    return <section className="mx-auto flex h-[calc(100dvh-9rem-env(safe-area-inset-bottom))] min-h-[28rem] max-w-6xl flex-col overflow-hidden rounded-2xl border bg-card/60 md:h-[calc(100dvh-3rem)]">
        <header className="flex flex-wrap items-center justify-between gap-2 border-b px-3 py-3 md:px-6">
            <h1 className="flex items-center gap-2 text-lg font-bold md:text-xl"><Sparkles aria-hidden="true" className="h-5 w-5 text-primary" />AI 学习助手</h1>
            <nav className="flex rounded-lg bg-muted p-1" aria-label="AI 学习助手">
                <Button size="sm" variant={historyView ? "ghost" : "default"} aria-pressed={!historyView} onClick={() => setParams(sessionId ? { session: sessionId } : {})}><MessageCircle className="h-4 w-4" />AI 对话</Button>
                <Button size="sm" variant={historyView ? "default" : "ghost"} aria-pressed={historyView} onClick={() => {
                    setParams({ ...(sessionId ? { session: sessionId } : {}), view: "history" })
                    void client.invalidateQueries({ queryKey: ["assistant", "history"] })
                }}><History className="h-4 w-4" />历史问答</Button>
            </nav>
        </header>
        <div className="flex min-h-0 min-w-0 flex-1 flex-col md:grid md:grid-cols-[14rem_minmax(0,1fr)]">
            <aside aria-label="会话列表" className="flex min-w-0 shrink-0 items-center gap-2 border-b p-2 md:flex-col md:items-stretch md:overflow-y-auto md:border-b-0 md:border-r md:p-3">
                <Button variant="outline" size="sm" className="shrink-0 justify-start" disabled={busy} onClick={() => create.mutate()}><Plus className="h-4 w-4" />新会话</Button>
                <div className="flex min-w-0 gap-1 overflow-x-auto md:flex-col md:overflow-visible">
                    {sessions.data?.map(item => <Button variant="ghost" size="sm" className={`max-w-40 shrink-0 justify-start md:max-w-none ${item.id === sessionId && !historyView ? "bg-accent font-semibold" : ""}`} key={item.id} title={item.title} aria-pressed={item.id === sessionId && !historyView} disabled={send.isPending} onClick={() => openSession(item.id)}>
                        <span className="min-w-0 truncate">{item.title}</span>
                    </Button>)}
                </div>
            </aside>
            {historyView ? <section className="min-h-0 min-w-0 overflow-auto px-3 py-4 md:px-8" aria-label="历史问答记录">
                {history.isPending && <p role="status" className="text-sm text-muted-foreground">正在读取历史问答…</p>}
                {history.isError && <p role="alert" className="text-sm text-destructive">{history.error.message}</p>}
                {history.data?.length === 0 && <p className="text-sm text-muted-foreground">还没有历史问答。</p>}
                <ul className="mx-auto max-w-3xl space-y-3">
                    {history.data?.map(item => <li key={item.id} className="space-y-2 rounded-xl border bg-card p-4">
                        <Link to={`/assistant?session=${item.session_id}&turn=${item.id}`} className="block space-y-1 hover:underline">
                            <p className="text-xs text-muted-foreground">{item.session_title} · {new Date(item.created_at * 1000).toLocaleDateString()}</p>
                            <p className="break-words font-medium">{item.prompt}</p>
                            <p className="break-words text-sm text-muted-foreground">{item.status === "failed" ? "处理未完成" : item.answer_preview}</p>
                        </Link>
                        <CoursewareLink turn={item} />
                    </li>)}
                </ul>
            </section> : <div className="flex min-h-0 min-w-0 flex-1 flex-col">
                <section aria-label="会话内容" className="min-h-0 flex-1 overflow-auto px-3 py-4 md:px-8">
                    {sessions.isError && <p role="alert" className="text-sm text-destructive">{sessions.error.message}</p>}
                    {session.isError && <p role="alert" className="text-sm text-destructive">{session.error.message}</p>}
                    {(sessions.isPending || (sessionId && session.isPending)) && <p role="status" className="text-sm text-muted-foreground">正在加载会话…</p>}
                    {!turns.length && sessions.isSuccess && (!sessionId || session.isSuccess) && <div className="mx-auto flex h-full max-w-md flex-col items-center justify-center gap-3 text-center">
                        <Sparkles aria-hidden="true" className="h-8 w-8 text-primary" />
                        <h2 className="text-xl font-semibold">今天想学什么？</h2>
                        <p className="text-sm text-muted-foreground">问一道难题，或输入学科、年级和主题，生成可以逐步播放的图解课件。</p>
                    </div>}
                    <div className="mx-auto max-w-3xl space-y-5">
                        {turns.map(turn => <article key={turn.id} id={`turn-${turn.id}`} className="space-y-3">
                            <div className="ml-auto w-fit max-w-[92%] whitespace-pre-wrap break-words rounded-2xl rounded-br-sm bg-primary/10 px-4 py-3 text-sm md:max-w-[80%]" aria-label="你的消息">{turn.prompt}</div>
                            <div className="w-fit max-w-full space-y-3 rounded-2xl rounded-bl-sm border bg-background px-4 py-3 text-sm" aria-label="AI 回复">
                                {turn.status === "pending" && <p role="status" className="text-muted-foreground">{turn.make_lesson ? "正在制作课件与图解…" : "正在准备回复…"}</p>}
                                {turn.status === "failed" && <div className="space-y-2"><p className="text-destructive">{turn.error}</p><Button size="sm" variant="outline" disabled={busy || pending} onClick={() => { setDraft(turn.prompt); composer.current?.focus() }}>将问题放回输入框</Button></div>}
                                {turn.answer && <p className="whitespace-pre-wrap break-words">{turn.answer}</p>}
                                <CoursewareLink turn={turn} />
                            </div>
                        </article>)}
                        <div ref={bottom} />
                    </div>
                </section>
                <form className="shrink-0 border-t bg-card p-2 md:px-8 md:py-4" onSubmit={event => { event.preventDefault(); submit(false) }}>
                    <div className="mx-auto max-w-3xl space-y-2">
                        {error && <p role="alert" className="text-sm text-destructive">{error}</p>}
                        <textarea ref={composer} aria-label="输入学习问题" maxLength={2000} value={draft} disabled={send.isPending} rows={2} placeholder="例如：用动画讲讲三年级两位数乘法" onChange={event => setDraft(event.target.value)} onKeyDown={event => {
                            if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing && event.nativeEvent.keyCode !== 229) {
                                event.preventDefault()
                                submit(false)
                            }
                        }} className="block w-full resize-y rounded-lg border bg-background px-3 py-2 text-base placeholder:text-muted-foreground md:text-sm" />
                        <div className="flex flex-wrap items-center justify-end gap-2">
                            <span className="mr-auto text-xs text-muted-foreground">{draft.length} / 2000</span>
                            <Button size="sm" type="button" variant="outline" disabled={!canSend} onClick={() => submit(true)}><Sparkles className="h-4 w-4" />生成课件</Button>
                            <Button size="sm" type="submit" disabled={!canSend}><Send className="h-4 w-4" />发送</Button>
                        </div>
                    </div>
                </form>
            </div>}
        </div>
    </section>
}
