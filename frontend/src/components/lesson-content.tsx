import { Download } from "lucide-react"
import { TeachingScene } from "@/components/teaching-scene"
import { Button, Card, CardContent } from "@/components/ui"
import type { Courseware } from "@/learning-api"

export function LessonContent({ lesson, exportUrl }: { lesson: Courseware; exportUrl: string }) {
    return <div className="space-y-4">
        <Card>
            <CardContent className="space-y-4 p-5">
                <div className="flex flex-wrap items-center justify-between gap-3">
                    <h2 className="text-lg font-semibold">学习大纲</h2>
                    <div className="flex flex-wrap gap-2" aria-label="下载学习资料">
                        <Button asChild variant="outline" size="sm"><a href={`${exportUrl}?format=md`}>下载大纲</a></Button>
                        <Button asChild variant="outline" size="sm"><a href={`${exportUrl}?format=html`}><Download className="h-4 w-4" />离线课件</a></Button>
                        <Button asChild variant="outline" size="sm"><a href={`${exportUrl}?format=zip`}>下载资源包</a></Button>
                    </div>
                </div>
                {lesson.outline.goals.length > 0 && <ul className="list-disc space-y-1 pl-5 text-sm">
                    {lesson.outline.goals.map((goal, index) => <li key={index}>{goal}</li>)}
                </ul>}
                <ol className="list-decimal space-y-1 pl-5 text-sm">
                    {lesson.outline.topics.map((topic, index) => <li key={index}>{topic}</li>)}
                </ol>
                <p className="text-sm text-muted-foreground">{lesson.textbook_title}{lesson.outline.pages.length > 0 && ` · PDF 第 ${lesson.outline.pages.join("、")} 页`}</p>
            </CardContent>
        </Card>
        {lesson.scenes.map((scene, index) => <TeachingScene key={`${lesson.id}-${index}`} scene={scene} />)}
    </div>
}
