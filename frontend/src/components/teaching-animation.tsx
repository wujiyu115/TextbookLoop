import { useEffect, useState } from "react"
import { Button } from "@/components/ui"

const colors = { blue: "#38bdf8", amber: "#fbbf24", pink: "#f472b6", muted: "#475569", ink: "#f8fafc" }
type Shape = { color: keyof typeof colors } & (
    | { type: "rect"; x: number; y: number; width: number; height: number }
    | { type: "line"; x1: number; y1: number; x2: number; y2: number; dashed?: boolean }
    | { type: "circle"; cx: number; cy: number; r: number }
    | { type: "text"; x: number; y: number; text: string }
)

export function TeachingAnimation({ frames, title }: { frames: { caption: string; shapes: Shape[] }[]; title: string }) {
    const [step, setStep] = useState(0)
    const [playing, setPlaying] = useState(false)
    const last = frames.length - 1
    const frame = frames[step]
    useEffect(() => {
        if (!playing || step >= last) return
        const timer = window.setTimeout(() => {
            setStep(step + 1)
            if (step + 1 === last) setPlaying(false)
        }, 900)
        return () => window.clearTimeout(timer)
    }, [playing, step, last])
    if (!frame) return null
    return <figure className="space-y-3 rounded-lg bg-slate-950 p-3 text-slate-50">
        <svg viewBox="0 0 480 240" role="img" aria-label={`${title}：${frame.caption}`} className="w-full rounded-md bg-slate-900" fontSize={18}>
            {frame.shapes.map((shape, i) => {
                const color = colors[shape.color]
                switch (shape.type) {
                    case "rect": return <rect key={i} x={shape.x} y={shape.y} width={shape.width} height={shape.height} fill={color} />
                    case "line": return <line key={i} x1={shape.x1} y1={shape.y1} x2={shape.x2} y2={shape.y2} stroke={color} strokeWidth={2} strokeDasharray={shape.dashed ? "6 4" : undefined} />
                    case "circle": return <circle key={i} cx={shape.cx} cy={shape.cy} r={shape.r} fill={color} />
                    case "text": return <text key={i} x={shape.x} y={shape.y} fill={color}>{shape.text}</text>
                }
            })}
        </svg>
        <figcaption aria-live={playing ? "off" : "polite"} className="text-sm">{step + 1} / {frames.length} · {frame.caption}</figcaption>
        <div className="flex flex-wrap gap-2">
            <Button size="sm" disabled={step >= last} onClick={() => { setPlaying(false); setStep(step + 1) }}>{step >= last ? "已完成" : "下一步"}</Button>
            <Button size="sm" variant="outline" className="border-slate-600 bg-transparent hover:bg-slate-800" onClick={() => { setPlaying(false); setStep(0) }}>重播</Button>
            <Button size="sm" variant="outline" className="border-slate-600 bg-transparent hover:bg-slate-800" onClick={() => { if (step >= last) setStep(0); setPlaying(!playing) }}>{playing ? "暂停" : "自动"}</Button>
        </div>
    </figure>
}
