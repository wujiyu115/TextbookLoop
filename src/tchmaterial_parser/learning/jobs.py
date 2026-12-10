# -*- coding: utf-8 -*-
"""教材提取与知识分析的持久后台任务。"""
from __future__ import annotations
import json,threading,time,uuid
from . import db,service

_running:set[tuple[str,str]]=set();_lock=threading.RLock()
_progress:dict[str,dict]={}

def _view(row)->dict:
 x=dict(row);x["input"]=json.loads(x.pop("input_json"));x["output"]=json.loads(x.pop("output_json")) if x.get("output_json") else None
 with db.connect() as c:
  event=c.execute("SELECT payload_json FROM generation_events WHERE job_id=? AND event_type='chapter' ORDER BY id DESC LIMIT 1",(x['id'],)).fetchone()
 x['current_chapter']=json.loads(event[0]) if event else None
 x.update(_progress.get(x['id'],{}))
 return x

def get(job_id:str)->dict|None:
 with db.connect() as c:r=c.execute("SELECT * FROM generation_jobs WHERE id=?",(job_id,)).fetchone()
 return _view(r) if r else None

def list_jobs(limit: int = 100) -> list[dict]:
 with db.connect() as c:
  rows=c.execute("SELECT j.*,t.title textbook_title FROM generation_jobs j LEFT JOIN textbooks t ON t.id=j.entity_id ORDER BY j.created_at DESC LIMIT ?",(limit,)).fetchall()
 return [_view(row) for row in rows]


def active(entity_id:str,job_type:str)->dict|None:
 with db.connect() as c:r=c.execute("SELECT * FROM generation_jobs WHERE entity_id=? AND job_type=? AND status IN ('queued','running') ORDER BY created_at DESC LIMIT 1",(entity_id,job_type)).fetchone()
 return _view(r) if r else None

def _event(job_id:str,event_type:str,payload:dict):
 with db.transaction() as c:c.execute("INSERT INTO generation_events(job_id,event_type,payload_json,created_at) VALUES(?,?,?,?)",(job_id,event_type,json.dumps(payload,ensure_ascii=False),time.time()))
def _update(job_id:str,progress:float,**fields):
 assignments=["progress=?"];values=[progress]
 for k,v in fields.items():assignments.append(f"{k}=?");values.append(json.dumps(v,ensure_ascii=False) if k=="output_json" else v)
 values.append(job_id)
 with db.transaction() as c:c.execute(f"UPDATE generation_jobs SET {','.join(assignments)} WHERE id=?",tuple(values))

def submit(entity_id:str,job_type:str)->dict:
 db.initialize()
 if job_type=='pipeline':service.get_knowledge_point(entity_id)
 else:service.get_textbook(entity_id)
 with _lock:
  with db.transaction() as c:
   existing=c.execute("SELECT * FROM generation_jobs WHERE entity_id=? AND status IN ('queued','running') ORDER BY created_at DESC LIMIT 1",(entity_id,)).fetchone()
   if existing:return _view(existing)
   job_id="job_"+uuid.uuid4().hex[:16];now=time.time()
   c.execute("INSERT INTO generation_jobs(id,job_type,entity_type,entity_id,status,input_json,created_at) VALUES(?,?,?,?,?,?,?)",(job_id,job_type,"knowledge" if job_type=='pipeline' else "textbook",entity_id,"queued","{}",now))
  threading.Thread(target=_run,args=(job_id,entity_id,job_type),daemon=True,name=f"learning-{job_type}").start()
 return get(job_id)

def _run(job_id:str,textbook_id:str,job_type:str):
 key=(textbook_id,job_type)
 with _lock:
  if key in _running:return
  _running.add(key)
 try:
  _update(job_id,1,status="running",started_at=time.time());_event(job_id,"started",{})
  if job_type=="ingest":
   def report(current,total):
    _progress[job_id]={'progress':round(current*100/max(1,total),1),'current_page':current,'total_pages':total}
   result=service.ingest_textbook(textbook_id,progress=report);_progress.pop(job_id,None);_update(job_id,100,status="succeeded",output_json=result,finished_at=time.time())
  elif job_type=="analyze":
   from .full_analysis import analyze_textbook
   def report(current,total,chapter):
    _event(job_id,"chapter",{"chapter_id":chapter["id"],"title":chapter["title"],"current":current,"total":total})
    _update(job_id,round((current-1)*95/total,1))
   result=analyze_textbook(textbook_id,report=report)
   _update(job_id,100,status="succeeded",output_json=result,finished_at=time.time())
  elif job_type=='pipeline':
   kp=service.get_knowledge_point(textbook_id)
   _event(job_id,'chapter',{'title':'根据教材原文重新总结知识点','current':1,'total':4})
   from .analysis import summarize
   with db.connect() as c:
    chapter=c.execute('SELECT title FROM chapters WHERE id=?',(kp['chapter_id'],)).fetchone()
    blocks=db.rows(c,'SELECT * FROM content_blocks WHERE chapter_id=? ORDER BY page_number',(kp['chapter_id'],))
   points=summarize(chapter['title'],blocks,[])
   if not points:raise ValueError('该章节未提取到知识点')
   point=next((p for p in points if p['name']==kp['name']),points[0])
   chosen=service.update_knowledge(kp['id'],{'description':point['description'],'mastery_criteria':point['mastery_criteria'],'status':'draft'})
   _update(job_id,25)
   _event(job_id,'chapter',{'title':'生成儿童讲解与实际图解','current':2,'total':4})
   artifact=service.generate_artifact(chosen['id'])
   _update(job_id,60)
   _event(job_id,'chapter',{'title':'生成练习题并独立解答复核','current':3,'total':4})
   questions=service.generate_questions(chosen['id'],6)
   _update(job_id,95)
   result={'knowledge_point':chosen,'artifact_id':artifact['id'],'question_ids':[q['id'] for q in questions],'needs_review':True}
   _update(job_id,100,status='succeeded',output_json=result,finished_at=time.time())
  else:raise ValueError("未知任务")
  _event(job_id,"finished",result)
 except Exception as e:
  _update(job_id,100,status="failed",error=str(e),finished_at=time.time());_event(job_id,"failed",{"error":str(e)})
 finally:
  _progress.pop(job_id,None)
  with _lock:_running.discard(key)

def recover():
 with db.transaction() as c:c.execute("UPDATE generation_jobs SET status='failed',error='容器重启，任务已中断',finished_at=? WHERE status IN ('queued','running')",(time.time(),))
