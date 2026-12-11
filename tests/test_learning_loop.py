import json
import time
from pathlib import Path
import pymupdf
import pytest
import threading
from unittest.mock import patch
from fastapi.testclient import TestClient
from src.tchmaterial_parser.learning import db, export, jobs, service
from src.tchmaterial_parser.learning.analysis import summarize
from src.tchmaterial_parser.learning import generation
from src.tchmaterial_parser.web import paths
from src.tchmaterial_parser.web.server import create_app

@pytest.fixture
def learning_env(tmp_path,monkeypatch):
 monkeypatch.setenv("TCHMATERIAL_DATA_DIR",str(tmp_path));(tmp_path/"downloads").mkdir();
 doc=pymupdf.open();p=doc.new_page();p.insert_text((72,72),"Chapter 1 Addition\nHow can you calculate?\nPractice\nAnalysis");p2=doc.new_page();p2.insert_text((72,72),"Addition within 10\nUse objects to understand addition.");doc.set_toc([[1,"Chapter 1",1],[2,"Addition within 10",1]]);doc.save(tmp_path/"downloads"/"math.pdf");doc.close();db.initialize();return tmp_path

def test_full_learning_loop(learning_env):
 tb=service.import_textbook("math.pdf","一年级数学","数学",1,"测试版","上");result=service.ingest_textbook(tb["id"]);assert result["blocks"]==2
 chapters=service.get_textbook(tb["id"])["chapters"];chapter=chapters[1];assert chapter["parent_id"]==chapters[0]["id"]
 payload='{"points":[{"name":"Addition within 10","description":"Add quantities up to ten.","mastery_criteria":["Calculate addition within 10"],"page_number":2,"quote":"Addition within 10"}]}'
 with patch("src.tchmaterial_parser.learning.analysis.ai.get_config",return_value={"configured":True}),patch("src.tchmaterial_parser.learning.analysis.ai.chat",return_value=payload):points=service.analyze_chapter(chapter["id"])
 assert points and points[0]["sources"];assert points[0]["name"]=="Addition within 10";assert "How can" not in points[0]["name"]
 kp=service.update_knowledge(points[0]["id"],{"status":"published"});assert kp["status"]=="published"
 frames = [{"caption":f"第{i}步", "shapes":[{"type":"rect","color":"blue","x":20,"y":20,"width":i*60,"height":36}]} for i in (1, 2)]
 frames[1]["shapes"].append({"type":"text","color":"ink","x":30,"y":100,"text":"<b>两步</b>"})
 scenes = [{"type":"diagram","title":f"图{i}","body":"一段代表一步。","diagram":{"kind":"animation","frames":frames}} for i in (1, 2)]
 scenes += [{"type":kind,"title":title,"body":body} for kind,title,body in (
  ("explain","方法","选择标准再相乘"), ("example","例题","每步1米，走10步是10米"), ("summary","小结","标准乘段数"))]
 scenes.append({"type":"checkpoint","title":"检查","body":"试一试","prompt":"20步多少米","answer":"20米"})
 invalid = json.dumps({"scenes":scenes}).replace('"color": "blue"', '"color": "url(example.invalid)"')
 with patch.object(generation.pi_agent, "chat", side_effect=[invalid, json.dumps({"scenes":scenes})]) as chat:
  artifact = service.generate_artifact(kp["id"])
  assert chat.call_count == 2
  assert "动画图解不符合约定" in chat.call_args.args[0]
 assert artifact["scenes"] == scenes
 document = export.export_artifact(artifact["id"]).read_text(encoding="utf-8")
 assert document.count("data-step hidden") == 2
 assert "&lt;b&gt;两步&lt;/b&gt;" in document and "<b>两步</b>" not in document
 question_items=[]
 for i in range(6):question_items.append({"question_type":"numeric" if i<2 else "choice","difficulty":["basic","standard","advanced"][i%3],"prompt":f"每步1米，走{i+2}步共多少米？","options":[] if i<2 else [str(i+2),"1","10","20"],"answer":{"value":i+2,"unit":"米"} if i<2 else {"index":0},"explanation":f"1×{i+2}={i+2}米","misconceptions":{}})
 with patch("src.tchmaterial_parser.learning.structured.ai.chat",side_effect=[__import__('json').dumps({"questions":question_items},ensure_ascii=False),'{"valid":true,"issues":[]}']):questions=service.generate_questions(kp["id"],6)
 assert service.publish_questions([q["id"] for q in questions])==6
 wrong=service.submit_attempt("default",questions[0]["id"],1);assert not wrong["correct"];assert service.mistakes("default","open")
 correct=service.submit_attempt("default",questions[0]["id"],2)
 assert correct["due_at"] == wrong["due_at"] and service.active_mistakes("default")
 with patch("src.tchmaterial_parser.learning.service.time.time",return_value=wrong["due_at"]+1):
  assert len(service.due_reviews("default")) == 1
  service.submit_attempt("default",questions[0]["id"],2)
 assert not service.mistakes("default","open")
 assert service.mastery("default",kp["id"])["evidence_count"]==3
 assert service.due_reviews("default",wrong["due_at"]+4*86400)
 assert db.backup().joinpath("learning.db").is_file()

def test_chapter_summary_rejects_activity_titles(learning_env):
 blocks=[{"page_number":31,"content":"从你家到学校大约有多远？怎么估计呢？\n做一做\n分析解答"}]
 assert summarize("做一做",blocks,[("做一做","错误")])==[]
 with patch("src.tchmaterial_parser.learning.analysis.ai.get_config",return_value={"configured":False}),pytest.raises(RuntimeError):summarize("问题解决（估测距离）",blocks,[("估测较长距离的方法","掌握估测方法")])


def test_model_is_required_for_generation(learning_env):
 tb=service.import_textbook("math.pdf","数学");service.ingest_textbook(tb["id"]);chapter=service.get_textbook(tb["id"])["chapters"][1]
 with patch("src.tchmaterial_parser.learning.analysis.ai.get_config",return_value={"configured":False}),pytest.raises(RuntimeError):service.analyze_chapter(chapter["id"])


def test_generation_rejects_empty_courseware_and_template_question(learning_env):
 kp={"name":"估测较长距离的方法","description":"选择标准","mastery_criteria":["会估测"],"chapter_id":"ch"}
 with patch("src.tchmaterial_parser.learning.generation.context",return_value="{}"),patch.object(generation.pi_agent,"chat",return_value='{"scenes":[{"type":"explain","title":"概念","body":"空泛"}]}'),pytest.raises(ValueError):generation.lesson(kp)
 bad='{"questions":[{"question_type":"choice","difficulty":"basic","prompt":"哪项说法最符合教材要点？","options":["a","b","c","d"],"answer":{"index":0},"explanation":"a","misconceptions":{}}]}'
 with patch("src.tchmaterial_parser.learning.generation.context",return_value="{}"),patch("src.tchmaterial_parser.learning.structured.ai.chat",return_value=bad),pytest.raises(ValueError):generation.questions(kp,1)


def test_ai_summary_uses_verified_source(learning_env):
 blocks=[{"page_number":31,"content":"估测较长距离时，可以选择一段熟悉的距离作为标准。"}]
 payload='{"points":[{"name":"估测较长距离的方法","description":"选择熟悉的距离作为标准进行估测。","mastery_criteria":["能选择估测标准"],"page_number":31,"quote":"选择一段熟悉的距离作为标准"}]}'
 with patch("src.tchmaterial_parser.learning.analysis.ai.get_config",return_value={"configured":True}),patch("src.tchmaterial_parser.learning.analysis.ai.chat",return_value=payload):
  assert summarize("问题解决（估测距离）",blocks,[])[0]["page_number"]==31
 bad=payload.replace("选择一段熟悉的距离作为标准","教材不存在的句子")
 with patch("src.tchmaterial_parser.learning.analysis.ai.get_config",return_value={"configured":True}),patch("src.tchmaterial_parser.learning.analysis.ai.chat",return_value=bad),pytest.raises(ValueError):summarize("问题解决（估测距离）",blocks,[])


def test_jobs_deduplicate_same_textbook(learning_env,monkeypatch):
 tb=service.import_textbook("math.pdf","数学")
 gate=threading.Event()
 monkeypatch.setattr(service,"ingest_textbook",lambda *args,**kwargs: gate.wait(.2) or {"ok":True})
 first=jobs.submit(tb["id"],"ingest");second=jobs.submit(tb["id"],"analyze")
 assert second["id"]==first["id"]
 gate.set()
 for _ in range(100):
  if jobs.get(first["id"])["status"] not in ("queued","running"):break
  time.sleep(.01)
 assert jobs.get(first["id"])["status"]=="succeeded"


def test_learning_http_api_and_spa(learning_env,tmp_path):
 frontend=tmp_path/"front";frontend.mkdir();(frontend/"index.html").write_text("<div id='root'>app</div>")
 with TestClient(create_app(frontend)) as client:
  assert client.get("/api/learning/dashboard").status_code==200
  imported=client.post("/api/learning/textbooks",json={"file":"math.pdf","title":"数学"});assert imported.status_code==200
  tid=imported.json()["id"];job=client.post(f"/api/learning/textbooks/{tid}/ingest").json()
  for _ in range(100):
   job=client.get(f"/api/learning/jobs/{job['id']}").json()
   if job['status'] not in ('queued','running'):break
   time.sleep(.01)
  assert job['status']=='succeeded';assert job['output']['blocks']==2
  listed=client.get('/api/learning/jobs').json()
  assert listed[0]['id']==job['id'];assert listed[0]['textbook_title']=='数学'
  chapter=client.get(f"/api/learning/textbooks/{tid}").json()["chapters"][1]
  payload='{"points":[{"name":"Addition within 10","description":"Add quantities up to ten.","mastery_criteria":["Calculate addition within 10"],"page_number":2,"quote":"Addition within 10"}]}'
  with patch("src.tchmaterial_parser.learning.analysis.ai.get_config",return_value={"configured":True}),patch("src.tchmaterial_parser.learning.analysis.ai.chat",return_value=payload):points=client.post(f"/api/learning/chapters/{chapter['id']}/analyze").json()
  assert points;assert client.patch(f"/api/learning/knowledge/{points[0]['id']}",json={"status":"published"}).status_code==200
