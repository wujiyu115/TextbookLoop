# -*- coding: utf-8 -*-
from __future__ import annotations
from pathlib import Path
from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from . import ai, db, export, jobs, service

router=APIRouter(prefix="/api/learning",tags=["learning"])

def call(fn,*args,**kwargs):
    try:return fn(*args,**kwargs)
    except (ValueError,KeyError,FileNotFoundError,RuntimeError) as e:raise HTTPException(400,str(e))

class LearnerIn(BaseModel):name:str;grade:int|None=None
class TextbookIn(BaseModel):file:str;title:str|None=None;subject:str|None=None;grade:int|None=None;edition:str|None=None;volume:str|None=None
class KnowledgeUpdate(BaseModel):name:str|None=None;domain:str|None=None;point_type:str|None=None;description:str|None=None;mastery_criteria:list[str]|None=None;status:str|None=None
class EdgeIn(BaseModel):source_id:str;target_id:str;edge_type:str="prerequisite"
class ArtifactIn(BaseModel):knowledge_point_id:str;artifact_type:str="lesson"
class QuestionsIn(BaseModel):knowledge_point_id:str;count:int=Field(6,ge=1,le=20)
class PublishIn(BaseModel):ids:list[str]
class AttemptIn(BaseModel):learner_id:str="default";question_id:str;answer:object;duration_ms:int=0;hints_used:int=0;session_id:str|None=None
class ProviderIn(BaseModel):base_url:str;model:str;api_key:str|None=None;provider:str="openai"
class TeacherIn(BaseModel):question:str;knowledge_point_id:str

@router.get("/dashboard")
def dashboard(learner_id:str="default"):return service.dashboard(learner_id)
@router.get("/learners")
def learners():return service.list_learners()
@router.post("/learners")
def create_learner(data:LearnerIn):return service.create_learner(data.name,data.grade)
@router.get("/textbooks")
def textbooks():return service.list_textbooks()
@router.post("/textbooks")
def import_textbook(data:TextbookIn):return call(service.import_textbook,data.file,data.title,data.subject,data.grade,data.edition,data.volume)
@router.get("/textbooks/{textbook_id}")
def textbook(textbook_id:str):return call(service.get_textbook,textbook_id)
@router.post("/textbooks/{textbook_id}/ingest")
def ingest(textbook_id:str):return jobs.submit(textbook_id,"ingest")
@router.post("/textbooks/{textbook_id}/analyze")
def analyze_textbook(textbook_id:str):return jobs.submit(textbook_id,"analyze")
@router.get("/jobs")
def jobs_list():return jobs.list_jobs()
@router.get("/jobs/{job_id}")
def job(job_id:str):
    result=jobs.get(job_id)
    if not result:raise HTTPException(404,"任务不存在")
    return result
@router.post("/chapters/{chapter_id}/analyze")
def analyze(chapter_id:str):return call(service.analyze_chapter,chapter_id)
@router.get("/knowledge")
def knowledge(textbook_id:str|None=None,status:str|None=None):return service.list_knowledge(textbook_id,status)
@router.get("/knowledge/{kp_id}")
def knowledge_one(kp_id:str):return call(service.get_knowledge_point,kp_id)
@router.patch("/knowledge/{kp_id}")
def knowledge_update(kp_id:str,data:KnowledgeUpdate):return call(service.update_knowledge,kp_id,data.model_dump(exclude_none=True))
@router.post("/knowledge/edges")
def edge(data:EdgeIn):service.add_edge(data.source_id,data.target_id,data.edge_type);return {"ok":True}
@router.get("/graph")
def graph(textbook_id:str|None=None):return service.graph(textbook_id)
@router.post("/knowledge/{kp_id}/generate-pipeline")
def generate_pipeline(kp_id:str):return call(jobs.submit,kp_id,"pipeline")
@router.get("/artifacts")
def artifacts(knowledge_point_id:str|None=None):return service.list_artifacts(knowledge_point_id)
@router.post("/artifacts")
def artifact(data:ArtifactIn):return call(service.generate_artifact,data.knowledge_point_id,data.artifact_type)
@router.delete("/artifacts/{artifact_id}")
def artifact_delete(artifact_id:str):return call(service.delete_artifact,artifact_id)
@router.delete("/questions/{question_id}")
def question_delete(question_id:str):return call(service.delete_question,question_id)
@router.get("/artifacts/{artifact_id}")
def artifact_one(artifact_id:str):return call(service.get_artifact,artifact_id)
@router.get("/artifacts/{artifact_id}/export")
def artifact_export(artifact_id:str,format:str="html"):
    path=call(export.export_artifact,artifact_id,format);return FileResponse(path,filename=path.name)
@router.get("/questions")
def questions(knowledge_point_id:str|None=None,status:str|None=None):return service.list_questions(knowledge_point_id,status,include_answers=True)
@router.post("/questions/generate")
def questions_generate(data:QuestionsIn):return call(service.generate_questions,data.knowledge_point_id,data.count)
@router.post("/questions/publish")
def questions_publish(data:PublishIn):return {"published":service.publish_questions(data.ids)}
@router.get("/practice")
def practice(knowledge_point_id:str|None=None):return service.list_questions(knowledge_point_id,"published",include_answers=False)
@router.post("/attempts")
def attempt(data:AttemptIn):return call(service.submit_attempt,**data.model_dump())
@router.get("/mistakes")
def mistakes(learner_id:str="default",status:str|None=None):return service.mistakes(learner_id,status)
@router.get("/mastery")
def mastery(learner_id:str="default"):return service.mastery(learner_id)
@router.get("/reviews/due")
def reviews(learner_id:str="default"):return service.due_reviews(learner_id)
@router.get("/ai/provider")
def provider():return ai.get_config()
@router.put("/ai/provider")
def provider_save(data:ProviderIn):return call(ai.save_config,data.base_url,data.model,data.api_key,data.provider)
@router.post("/ai/provider/test")
def provider_test():return {"answer":call(ai.chat,"你是连接测试助手。","请回复：模型连接成功。")}
@router.post("/teacher/chat")
def teacher_chat(data:TeacherIn):
    kp=call(service.get_knowledge_point,data.knowledge_point_id);context="\n".join(f"第{x['page_number']}页：{x['quote']}" for x in kp['sources']);return {"answer":ai.teacher(data.question,context),"sources":kp['sources']}
@router.post("/backup")
def backup():return {"path":str(db.backup())}
