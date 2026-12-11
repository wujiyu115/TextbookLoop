import { TeachingAnimation } from "@/components/teaching-animation"

export function TeachingScene({ scene }: { scene: any }) {
    const segments = scene.diagram?.segments || []
    const total = segments.reduce((sum: number, item: any) => sum + item.value, 0)
    let offset = 40
    return <section className="space-y-4 rounded-lg border bg-card p-5">
        <h3 className="text-lg font-semibold">{scene.title}</h3>
        <p className="whitespace-pre-line text-base leading-7">{scene.body}</p>
        {scene.diagram?.kind === "animation" && <TeachingAnimation frames={scene.diagram.frames} title={scene.title} />}
        {scene.diagram?.kind === "segments" && <figure className="rounded-lg bg-sky-50 p-4 dark:bg-sky-950/40">
            <svg viewBox="0 0 700 170" role="img" aria-label={scene.diagram.caption || scene.title} className="w-full">
                {segments.map((segment: any, index: number) => {
                    const width = segment.value / total * 620
                    const x = offset; offset += width
                    return <g key={index}>
                        <rect x={x} y={45} width={width} height={38} rx={3} fill={index % 2 ? "#38bdf8" : "#0284c7"} stroke="white" strokeWidth={2} />
                        <text x={x + width / 2} y={35} textAnchor="middle" fill="currentColor" fontSize={14}>{segment.label}</text>
                        <text x={x + width / 2} y={108} textAnchor="middle" fill="currentColor" fontSize={14}>{segment.value}{scene.diagram.unit}</text>
                    </g>
                })}
                <text x={350} y={145} textAnchor="middle" fill="currentColor" fontSize={18}>合计：{total}{scene.diagram.unit}</text>
            </svg>
            <figcaption className="text-center text-sm">{scene.diagram.caption}</figcaption>
        </figure>}
        {scene.type === "checkpoint" && <div className="rounded bg-amber-50 p-4 dark:bg-amber-950/40"><p className="font-medium">{scene.prompt || "请先自己试一试"}</p><details className="mt-3"><summary className="cursor-pointer">查看答案与思路</summary><p className="mt-2 whitespace-pre-line">{scene.answer}</p></details></div>}
    </section>
}
