import { AnalysisProvider } from "@/components/analysis-provider"

export default function ModelSettings() {
    return <div className="space-y-6">
        <header><h1 className="text-2xl font-bold">模型配置</h1><p className="text-sm text-muted-foreground">知识分析、课件图解、题目生成和 AI 学习对话共用同一套模型配置。</p></header>
        <AnalysisProvider />
    </div>
}
