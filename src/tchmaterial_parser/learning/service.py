# -*- coding: utf-8 -*-
"""学习闭环领域服务：教材、知识、课件、题目、作答、错题与复习。"""
from __future__ import annotations

import hashlib
import json
import math
import re
import time
import uuid
from pathlib import Path

from . import db
from ..web.paths import downloads_dir


def _id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:16]}"


def _json(value) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def _loads(value: str | None, fallback):
    try: return json.loads(value) if value else fallback
    except ValueError: return fallback


def list_learners() -> list[dict]:
    db.initialize()
    with db.connect() as c: return db.rows(c, "SELECT * FROM learner_profiles ORDER BY is_default DESC,created_at")


def create_learner(name: str, grade: int | None = None) -> dict:
    now=time.time(); learner_id=_id("lrn")
    with db.transaction() as c: c.execute("INSERT INTO learner_profiles VALUES(?,?,?,?,?,?,?)",(learner_id,name,grade,None,0,now,now))
    return {"id":learner_id,"name":name,"grade":grade}


def import_textbook(relative_path: str, title: str | None = None, subject: str | None = None, grade: int | None = None, edition: str | None = None, volume: str | None = None) -> dict:
    db.initialize(); path=(downloads_dir()/relative_path).resolve(); root=downloads_dir().resolve()
    path.relative_to(root)
    if not path.is_file() or path.suffix.lower() != ".pdf": raise ValueError("仅支持教材库中的 PDF")
    digest=hashlib.sha256(path.read_bytes()).hexdigest(); textbook_id="tb_"+digest[:16]; now=time.time()
    with db.transaction() as c:
        c.execute("""INSERT INTO textbooks(id,title,subject,grade,edition,volume,file_path,file_sha256,status,created_at,updated_at)
        VALUES(?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET title=excluded.title,subject=excluded.subject,grade=excluded.grade,edition=excluded.edition,volume=excluded.volume,updated_at=excluded.updated_at""",
        (textbook_id,title or path.stem,subject,grade,edition,volume,relative_path,digest,"downloaded",now,now))
    return get_textbook(textbook_id)


def list_textbooks() -> list[dict]:
    db.initialize()
    with db.connect() as c:
        result=db.rows(c,"SELECT t.*,(SELECT count(*) FROM chapters WHERE textbook_id=t.id) chapter_count,(SELECT count(*) FROM knowledge_points WHERE textbook_id=t.id AND status!='deprecated') knowledge_count FROM textbooks t ORDER BY updated_at DESC")
    return result


def get_textbook(textbook_id: str) -> dict:
    with db.connect() as c:
        row=c.execute("SELECT * FROM textbooks WHERE id=?",(textbook_id,)).fetchone()
        if not row: raise KeyError("教材不存在")
        item=dict(row); item["chapters"]=db.rows(c,"SELECT * FROM chapters WHERE textbook_id=? ORDER BY order_index",(textbook_id,)); return item


def ingest_textbook(textbook_id: str, progress=None) -> dict:
    """用 PyMuPDF 提取目录、逐页文本和可追溯内容块。"""
    import pymupdf
    textbook=get_textbook(textbook_id); path=downloads_dir()/textbook["file_path"]
    with pymupdf.open(path) as document:
        toc=document.get_toc(simple=True)
        chapters=[]
        if toc:
            parent_stack: dict[int, str] = {}
            for index,(level,title,page,*_) in enumerate(toc):
                next_page=next((entry[2]-1 for entry in toc[index+1:] if entry[0]<=level),document.page_count)
                chapter_id=f"ch_{hashlib.sha1(f'{textbook_id}:{index}:{title}'.encode()).hexdigest()[:16]}"
                chapters.append((chapter_id,parent_stack.get(level-1),title,level,index,max(1,page),max(page,next_page)))
                parent_stack[level]=chapter_id
                parent_stack={depth:value for depth,value in parent_stack.items() if depth<=level}
        else:
            chapters=[(f"ch_{textbook_id[3:]}_all",None,"全书",1,0,1,document.page_count)]
        with db.transaction() as c:
            c.execute("DELETE FROM content_blocks WHERE textbook_id=?",(textbook_id,))
            now=time.time()
            for chapter_id,parent_id,title,level,index,start,end in chapters:
                c.execute("INSERT INTO chapters(id,textbook_id,parent_id,title,level,order_index,page_start,page_end,created_at) VALUES(?,?,?,?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET parent_id=excluded.parent_id,title=excluded.title,level=excluded.level,order_index=excluded.order_index,page_start=excluded.page_start,page_end=excluded.page_end", (chapter_id,textbook_id,parent_id,title,level,index,start,end,now))
            block_count=0
            for page_index in range(document.page_count):
                if progress:
                    progress(page_index+1,document.page_count)
                text=document.load_page(page_index).get_text("text").strip()
                if not text: continue
                chapter=next((x for x in reversed(chapters) if x[5]<=page_index+1),chapters[0])
                content_hash=hashlib.sha256(text.encode()).hexdigest(); block_id="blk_"+content_hash[:20]
                c.execute("INSERT OR REPLACE INTO content_blocks(id,textbook_id,chapter_id,page_number,content,content_hash,created_at) VALUES(?,?,?,?,?,?,?)",(block_id,textbook_id,chapter[0],page_index+1,text,content_hash,now)); block_count+=1
            c.execute("UPDATE textbooks SET status='ingested',updated_at=? WHERE id=?",(now,textbook_id))
    return {"textbook_id":textbook_id,"chapters":len(chapters),"blocks":block_count}


_GENERIC_CHAPTERS = re.compile(r"^(整理和复习|复习与提高|练习[一二三四五六七八九十\d]*|做一做|想一想|说一说|你知道吗|数学游戏|本章小结)$")


def _knowledge_name(chapter_title: str) -> str | None:
    """目录标题是核心语义锚点；正文问句和活动指令只能作为证据。"""
    title=re.sub(r"^[一二三四五六七八九十\d]+[、.．]\s*","",chapter_title).strip().replace("干米","千米")
    if _GENERIC_CHAPTERS.match(title): return None
    problem=re.match(r"(?:问题解决|解决问题)[（(](.+?)[）)]",title)
    if problem:
        concept=problem.group(1).strip()
        if "估测" in concept and "距离" in concept:return "估测较长距离的方法"
        return f"运用{concept}解决实际问题"
    if title.endswith("的故事") or "故事（" in title:
        match=re.search(r"[（(](.+?)[）)]",title)
        return match.group(1) if match else None
    return title


def _candidate_points(text: str, chapter_title: str) -> list[tuple[str,str]]:
    """一个目录小节对应一个章节核心知识点，而不是逐行抄录正文。"""
    name=_knowledge_name(chapter_title)
    if not name:return []
    if name.startswith("运用") or name.endswith("的方法"):
        description=f"掌握{name}，能选择合适的信息和策略分析、解决并检验实际问题。"
    elif "认识" in name:
        description=f"理解{name}的含义、特征和表示方法，并能在具体情境中正确使用。"
    elif "运算" in name or "计算" in name:
        description=f"理解{name}的运算顺序和算理，能够正确计算并解释过程。"
    else:
        description=f"理解{name}的核心概念、方法和适用情境，并能解决相应问题。"
    return [(name,description)]


def analyze_chapter(chapter_id: str) -> list[dict]:
    with db.connect() as c:
        chapter=c.execute("SELECT * FROM chapters WHERE id=?",(chapter_id,)).fetchone()
        if not chapter: raise KeyError("章节不存在")
        blocks=db.rows(c,"SELECT * FROM content_blocks WHERE chapter_id=? ORDER BY page_number",(chapter_id,))
    from .analysis import summarize
    text="\n".join(x["content"] for x in blocks)
    candidates=summarize(chapter["title"],blocks,_candidate_points(text,chapter["title"]))
    now=time.time(); created=[]
    with db.transaction() as c:
        c.execute("DELETE FROM knowledge_points WHERE chapter_id=? AND status='draft'",(chapter_id,))
        for index,point in enumerate(candidates):
            name,description=point["name"],point["description"]
            slug=hashlib.sha1(f'{chapter["textbook_id"]}:{chapter_id}:{name}'.encode()).hexdigest()[:16]; kp_id="kp_"+slug
            criteria=point["mastery_criteria"]
            existing=c.execute("SELECT status FROM knowledge_points WHERE id=?",(kp_id,)).fetchone()
            if existing and existing["status"]!='draft':
                created.append(kp_id)
                continue
            c.execute("""INSERT INTO knowledge_points(id,textbook_id,chapter_id,name,description,mastery_criteria_json,status,created_at,updated_at)
            VALUES(?,?,?,?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET description=excluded.description,mastery_criteria_json=excluded.mastery_criteria_json,updated_at=excluded.updated_at""",(kp_id,chapter["textbook_id"],chapter_id,name,description,_json(criteria),"draft",now,now))
            source=next((block for block in blocks if block["page_number"]==point["page_number"]),None)
            c.execute("DELETE FROM knowledge_sources WHERE knowledge_point_id=?",(kp_id,))
            if source: c.execute("INSERT INTO knowledge_sources(knowledge_point_id,content_block_id,page_number,quote,confidence) VALUES(?,?,?,?,?)",(kp_id,source["id"],source["page_number"],point["quote"],.65))
            created.append(kp_id)
    return [get_knowledge_point(x) for x in created]


def get_knowledge_point(kp_id: str) -> dict:
    with db.connect() as c:
        row=c.execute("SELECT * FROM knowledge_points WHERE id=?",(kp_id,)).fetchone()
        if not row: raise KeyError("知识点不存在")
        item=dict(row); item["mastery_criteria"]=_loads(item.pop("mastery_criteria_json"),[]); item["sources"]=db.rows(c,"SELECT * FROM knowledge_sources WHERE knowledge_point_id=?",(kp_id,)); return item


def list_knowledge(textbook_id: str | None=None, status: str | None=None) -> list[dict]:
    sql="SELECT * FROM knowledge_points WHERE status!='deprecated'"; params=[]
    if textbook_id: sql+=" AND textbook_id=?";params.append(textbook_id)
    if status: sql+=" AND status=?";params.append(status)
    sql+=" ORDER BY chapter_id,name"
    with db.connect() as c: data=db.rows(c,sql,tuple(params))
    for item in data:item["mastery_criteria"]=_loads(item.pop("mastery_criteria_json"),[])
    return data


def update_knowledge(kp_id: str, updates: dict) -> dict:
    allowed={"name","domain","point_type","description","status"}; fields=[];values=[]
    for key in allowed:
        if key in updates: fields.append(f"{key}=?");values.append(updates[key])
    if "mastery_criteria" in updates: fields.append("mastery_criteria_json=?");values.append(_json(updates["mastery_criteria"]))
    if fields:
        fields.extend(["revision=revision+1","updated_at=?"]);values.extend([time.time(),kp_id])
        with db.transaction() as c:c.execute(f"UPDATE knowledge_points SET {','.join(fields)} WHERE id=?",tuple(values))
    return get_knowledge_point(kp_id)


def add_edge(source_id: str,target_id: str,edge_type: str="prerequisite") -> None:
    with db.transaction() as c:c.execute("INSERT OR IGNORE INTO knowledge_edges(source_id,target_id,edge_type) VALUES(?,?,?)",(source_id,target_id,edge_type))


def graph(textbook_id: str | None=None) -> dict:
    points=list_knowledge(textbook_id)
    ids=[x["id"] for x in points]
    if not ids:return {"nodes":[],"edges":[]}
    marks=','.join('?'*len(ids))
    with db.connect() as c:edges=db.rows(c,f"SELECT * FROM knowledge_edges WHERE source_id IN ({marks})",tuple(ids))
    return {"nodes":points,"edges":edges}


def generate_artifact(kp_id: str, artifact_type: str="lesson") -> dict:
    from . import generation
    kp=get_knowledge_point(kp_id)
    scenes=generation.lesson(kp)
    artifact_id=_id("art");now=time.time()
    with db.transaction() as c:c.execute("INSERT INTO learning_artifacts VALUES(?,?,?,?,?,?,?,?,?,?)",(artifact_id,kp_id,artifact_type,f"{kp['name']}学习课件","draft",_json(scenes),_json(kp["sources"]),1,now,now))
    return get_artifact(artifact_id)


def delete_artifact(artifact_id: str) -> dict:
    with db.transaction() as c:
        result=c.execute("DELETE FROM learning_artifacts WHERE id=?",(artifact_id,))
        if not result.rowcount:raise KeyError("课件不存在")
    # 清除服务端导出缓存，避免已删除内容仍以旧文件提供。
    from ..web.paths import data_dir
    for suffix in ("html","json","zip"):
        (data_dir()/"exports"/f"{artifact_id}.{suffix}").unlink(missing_ok=True)
    return {"deleted":artifact_id}


def delete_question(question_id: str) -> dict:
    with db.transaction() as c:
        if not c.execute("SELECT 1 FROM questions WHERE id=?",(question_id,)).fetchone():
            raise KeyError("题目不存在")
        used=c.execute("SELECT 1 FROM attempts WHERE question_id=? LIMIT 1",(question_id,)).fetchone()
        if used:
            c.execute("UPDATE questions SET status='archived',updated_at=? WHERE id=?",(time.time(),question_id))
            c.execute("UPDATE review_items SET state='archived' WHERE question_id=?",(question_id,))
            return {"deleted":question_id,"archived":True}
        c.execute("DELETE FROM questions WHERE id=?",(question_id,))
    return {"deleted":question_id,"archived":False}


def get_artifact(artifact_id: str) -> dict:
    with db.connect() as c:r=c.execute("SELECT * FROM learning_artifacts WHERE id=?",(artifact_id,)).fetchone()
    if not r:raise KeyError("课件不存在")
    item=dict(r);item["scenes"]=_loads(item.pop("scenes_json"),[]);item["sources"]=_loads(item.pop("source_json"),[]);return item


def list_artifacts(kp_id: str | None=None) -> list[dict]:
    with db.connect() as c:data=db.rows(c,"SELECT * FROM learning_artifacts WHERE status!='archived'"+(" AND knowledge_point_id=?" if kp_id else "")+" ORDER BY updated_at DESC",(kp_id,) if kp_id else ())
    for x in data:x["scenes"]=_loads(x.pop("scenes_json"),[]);x["sources"]=_loads(x.pop("source_json"),[])
    return data


def generate_questions(kp_id: str,count: int=6) -> list[dict]:
    from . import generation
    kp=get_knowledge_point(kp_id);created=[];now=time.time()
    items=generation.questions(kp,count)
    with db.transaction() as c:
      for question in items:
        qid=_id("q")
        c.execute("INSERT INTO questions VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",(qid,kp_id,question['question_type'],question['difficulty'],question['prompt'],_json(question.get('options',[])),_json(question['answer']),question['explanation'],_json(question.get('misconceptions',{})),"draft",1,now,now));created.append(qid)
    return [get_question(x) for x in created]


def get_question(qid: str, include_answer: bool=True) -> dict:
    with db.connect() as c:r=c.execute("SELECT * FROM questions WHERE id=?",(qid,)).fetchone()
    if not r:raise KeyError("题目不存在")
    x=dict(r);x["options"]=_loads(x.pop("options_json"),[]);x["answer"]=_loads(x.pop("answer_json"),{});x["misconceptions"]=_loads(x.pop("misconception_json"),{});
    if not include_answer:x.pop("answer",None)
    return x


def list_questions(kp_id: str | None=None,status: str | None=None,include_answers: bool=True) -> list[dict]:
    sql="SELECT id FROM questions WHERE status!='archived'";p=[]
    if kp_id:sql+=" AND knowledge_point_id=?";p.append(kp_id)
    if status:sql+=" AND status=?";p.append(status)
    with db.connect() as c:ids=[r[0] for r in c.execute(sql,tuple(p))]
    return [get_question(x,include_answers) for x in ids]


def publish_questions(ids: list[str]) -> int:
    with db.transaction() as c:
        result=c.execute(f"UPDATE questions SET status='published',updated_at=? WHERE id IN ({','.join('?'*len(ids))})",(time.time(),*ids)) if ids else None
        return result.rowcount if result else 0


def submit_attempt(learner_id: str,question_id: str,answer,duration_ms: int=0,hints_used: int=0,session_id: str|None=None) -> dict:
    question=get_question(question_id); expected=question["answer"]
    if question["question_type"]=="choice":correct=int(answer)==int(expected.get("index",-1)); misconception=question["misconceptions"].get(str(answer))
    elif question["question_type"]=="numeric":
        try:correct=math.isclose(float(str(answer).strip()),float(expected['value']),rel_tol=1e-6,abs_tol=1e-6)
        except (ValueError,TypeError):correct=False
        misconception=None if correct else "计算或单位换算错误"
    else:
        normalized=str(answer).casefold();keywords=expected.get("keywords",[]);correct=bool(keywords) and all(str(k).casefold() in normalized for k in keywords);misconception=None if correct else "核心概念表述不完整"
    attempt_id=_id("att");now=time.time();score=1.0 if correct else 0.0
    with db.transaction() as c:
        c.execute("INSERT INTO attempts VALUES(?,?,?,?,?,?,?,?,?,?,?)",(attempt_id,session_id,learner_id,question_id,_json(answer),int(correct),score,duration_ms,hints_used,question["explanation"],now))
        row=c.execute("SELECT * FROM mastery_states WHERE learner_id=? AND knowledge_point_id=?",(learner_id,question["knowledge_point_id"])).fetchone()
        alpha=(row["alpha"] if row else 1.4)+(1 if correct else 0);beta=(row["beta"] if row else 2.6)+(0 if correct else 1);count=(row["evidence_count"] if row else 0)+1
        c.execute("INSERT OR REPLACE INTO mastery_states VALUES(?,?,?,?,?,?,?)",(learner_id,question["knowledge_point_id"],alpha,beta,count,now,now))
        if not correct:
            mistake_id=_id("mist");c.execute("INSERT INTO mistake_records VALUES(?,?,?,?,?,?,?,?,?,?)",(mistake_id,learner_id,question_id,question["knowledge_point_id"],attempt_id,misconception,"open",0,now,None))
        else:
            mistakes=c.execute("SELECT id,correct_streak FROM mistake_records WHERE learner_id=? AND question_id=? AND status='open'",(learner_id,question_id)).fetchall()
            for m in mistakes:
                streak=m["correct_streak"]+1;c.execute("UPDATE mistake_records SET correct_streak=?,status=?,resolved_at=? WHERE id=?",(streak,"resolved" if streak>=2 else "open",now if streak>=2 else None,m["id"]))
        review_id="rev_"+hashlib.sha1(f"{learner_id}:{question['knowledge_point_id']}:{question_id}".encode()).hexdigest()[:16]
        interval=1 if not correct else 3;due=now+interval*86400
        c.execute("""INSERT INTO review_items(id,learner_id,knowledge_point_id,question_id,due_at,interval_days,stability,difficulty,repetitions,state,updated_at)
        VALUES(?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(learner_id,knowledge_point_id,question_id) DO UPDATE SET due_at=excluded.due_at,interval_days=excluded.interval_days,stability=review_items.stability+?,difficulty=max(1,min(10,review_items.difficulty+?)),repetitions=review_items.repetitions+1,state='review',updated_at=excluded.updated_at""",(review_id,learner_id,question["knowledge_point_id"],question_id,due,interval,1.3 if correct else .8,4.8 if correct else 6,1,"review",now,.3 if correct else -.1,-.2 if correct else .4))
    return {"attempt_id":attempt_id,"correct":correct,"score":score,"feedback":question["explanation"],"misconception":misconception,"mastery":mastery(learner_id,question["knowledge_point_id"])}


def mastery(learner_id: str,kp_id: str|None=None) -> dict|list[dict]:
    with db.connect() as c:
        if kp_id:
            r=c.execute("SELECT * FROM mastery_states WHERE learner_id=? AND knowledge_point_id=?",(learner_id,kp_id)).fetchone();x=dict(r) if r else {"learner_id":learner_id,"knowledge_point_id":kp_id,"alpha":1.4,"beta":2.6,"evidence_count":0};x["probability"]=x["alpha"]/(x["alpha"]+x["beta"]);return x
        data=db.rows(c,"SELECT m.*,k.name FROM mastery_states m JOIN knowledge_points k ON k.id=m.knowledge_point_id WHERE learner_id=?",(learner_id,))
    for x in data:x["probability"]=x["alpha"]/(x["alpha"]+x["beta"])
    return data


def mistakes(learner_id: str,status: str|None=None) -> list[dict]:
    sql="""SELECT m.*,q.prompt,k.name knowledge_name FROM mistake_records m JOIN questions q ON q.id=m.question_id JOIN knowledge_points k ON k.id=m.knowledge_point_id WHERE m.learner_id=?""";p=[learner_id]
    if status:sql+=" AND m.status=?";p.append(status)
    sql+=" ORDER BY m.created_at DESC"
    with db.connect() as c:return db.rows(c,sql,tuple(p))


def due_reviews(learner_id: str,now: float|None=None) -> list[dict]:
    now=now or time.time()
    with db.connect() as c:return db.rows(c,"""SELECT r.*,k.name knowledge_name,q.prompt,q.question_type,q.options_json FROM review_items r JOIN knowledge_points k ON k.id=r.knowledge_point_id LEFT JOIN questions q ON q.id=r.question_id WHERE r.learner_id=? AND r.due_at<=? AND r.state!='archived' ORDER BY r.due_at""",(learner_id,now))


def dashboard(learner_id: str="default") -> dict:
    with db.connect() as c:
        counts={name:c.execute(sql,(learner_id,) if '?' in sql else ()).fetchone()[0] for name,sql in {
          "textbooks":"SELECT count(*) FROM textbooks","knowledge":"SELECT count(*) FROM knowledge_points WHERE status='published'","open_mistakes":"SELECT count(*) FROM mistake_records WHERE learner_id=? AND status='open'","due_reviews":"SELECT count(*) FROM review_items WHERE learner_id=? AND due_at<=strftime('%s','now')"}.items()}
    ms=mastery(learner_id);counts["average_mastery"]=sum(x["probability"] for x in ms)/len(ms) if ms else 0;return counts
