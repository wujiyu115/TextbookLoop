export async function learningRequest<T>(url:string,init?:RequestInit):Promise<T>{const r=await fetch('/api/learning'+url,{headers:{'Content-Type':'application/json'},...init});const d=await r.json().catch(()=>null);if(!r.ok)throw new Error(d?.detail||`HTTP ${r.status}`);return d}
export type LessonSummary = { id: string; title: string; knowledge_point_id: string; textbook_title: string }
export type Courseware = {
    id: string
    title: string
    textbook_title: string
    outline: { goals: string[]; topics: string[]; pages: number[] }
    scenes: { title: string; type: string; [key: string]: unknown }[]
}
export type Lesson = LessonSummary & Courseware & {
    knowledge_name: string
    revision: number
    status: 'draft' | 'published' | 'archived'
}
export type Question = {
    id: string; question_type: string; difficulty: string; prompt: string; options: string[]; status: string
    answer?: { index?: number; value?: number; unit?: string; keywords?: string[] }
    explanation?: string
}
export type ReviewTask = { id: string; knowledge_point_id: string; question_id: string; knowledge_name: string; prompt: string }
export type Mistake = ReviewTask & { misconception: string | null; correct_streak: number }
export type AttemptResult = { correct: boolean; feedback: string; misconception: string | null; due_at: number }

export function practiceUrl(task: ReviewTask) {
    return `/practice?${new URLSearchParams({ knowledge: task.knowledge_point_id, question: task.question_id })}`
}

export type AssistantSession = { id: string; title: string }
export type AssistantTurn = {
    id: string; prompt: string; make_lesson: number; status: 'pending' | 'completed' | 'failed'
    answer: string | null; lesson_title: string | null; error: string | null; created_at: number
}
export type AssistantHistory = Pick<AssistantTurn, 'id' | 'prompt' | 'status' | 'lesson_title' | 'created_at'> & {
    session_id: string; session_title: string; answer_preview: string | null
}

export const assistantApi = {
    sessions: () => learningRequest<AssistantSession[]>('/assistant/sessions'),
    create: () => learningRequest<AssistantSession>('/assistant/sessions', { method: 'POST' }),
    session: (id: string) => learningRequest<AssistantSession & { turns: AssistantTurn[] }>(`/assistant/sessions/${id}`),
    send: (id: string, prompt: string, make_lesson: boolean) => learningRequest<AssistantTurn>(`/assistant/sessions/${id}/turns`, {
        method: 'POST', body: JSON.stringify({ prompt, make_lesson }),
    }),
    history: () => learningRequest<AssistantHistory[]>('/assistant/history'),
    lesson: (id: string) => learningRequest<Courseware & { session_id: string }>(`/assistant/lessons/${id}`),
}

export const learningApi={
 deleteArtifact:(id:string)=>learningRequest<any>(`/artifacts/${id}`,{method:'DELETE'}),deleteQuestion:(id:string)=>learningRequest<any>(`/questions/${id}`,{method:'DELETE'}),
 jobs:()=>learningRequest<any[]>('/jobs'),pipeline:(id:string)=>learningRequest<any>(`/knowledge/${id}/generate-pipeline`,{method:'POST'}),
 dashboard:(learner='default')=>learningRequest<any>(`/dashboard?learner_id=${learner}`),learners:()=>learningRequest<any[]>('/learners'),
 textbooks:()=>learningRequest<any[]>('/textbooks'),importTextbook:(data:any)=>learningRequest<any>('/textbooks',{method:'POST',body:JSON.stringify(data)}),textbook:(id:string)=>learningRequest<any>(`/textbooks/${id}`),ingest:(id:string)=>learningRequest<any>(`/textbooks/${id}/ingest`,{method:'POST'}),analyzeTextbook:(id:string)=>learningRequest<any>(`/textbooks/${id}/analyze`,{method:'POST'}),job:(id:string)=>learningRequest<any>(`/jobs/${id}`),analyze:(id:string)=>learningRequest<any[]>(`/chapters/${id}/analyze`,{method:'POST'}),
 knowledge:(textbookId?:string)=>learningRequest<any[]>(`/knowledge${textbookId?'?textbook_id='+textbookId:''}`),updateKnowledge:(id:string,data:any)=>learningRequest<any>(`/knowledge/${id}`,{method:'PATCH',body:JSON.stringify(data)}),graph:()=>learningRequest<any>('/graph'),
 artifacts:()=>learningRequest<Lesson[]>('/artifacts'),
 publishArtifact:(id:string,published:boolean,revision:number)=>learningRequest<Lesson>(`/artifacts/${id}/publication`,{method:'PATCH',body:JSON.stringify({published,revision})}),
 updateOutline:(id:string,goals:string[],topics:string[],revision:number)=>learningRequest<Lesson>(`/artifacts/${id}/outline`,{method:'PATCH',body:JSON.stringify({goals,topics,revision})}),
 lessons:()=>learningRequest<LessonSummary[]>('/lessons'),lesson:(id:string)=>learningRequest<Lesson>(`/lessons/${id}`),
 questions:(kp?:string)=>learningRequest<Question[]>(`/questions${kp?'?knowledge_point_id='+kp:''}`),generateQuestions:(knowledge_point_id:string)=>learningRequest<Question[]>('/questions/generate',{method:'POST',body:JSON.stringify({knowledge_point_id,count:6})}),publishQuestions:(ids:string[])=>learningRequest<{published:number}>('/questions/publish',{method:'POST',body:JSON.stringify({ids})}),practice:(kp:string)=>learningRequest<Question[]>(`/practice?knowledge_point_id=${encodeURIComponent(kp)}`),attempt:(data:{question_id:string;answer:string|number})=>learningRequest<AttemptResult>('/attempts',{method:'POST',body:JSON.stringify(data)}),
 mistakes:()=>learningRequest<Mistake[]>('/mistakes/active'),mastery:()=>learningRequest<any[]>('/mastery'),reviews:()=>learningRequest<ReviewTask[]>('/reviews/due'),provider:()=>learningRequest<any>('/ai/provider'),saveProvider:(data:any)=>learningRequest<any>('/ai/provider',{method:'PUT',body:JSON.stringify(data)}),testProvider:()=>learningRequest<any>('/ai/provider/test',{method:'POST'})
}
