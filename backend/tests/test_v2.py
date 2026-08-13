import os,tempfile,importlib.util
from pathlib import Path
from fastapi.testclient import TestClient

T=tempfile.TemporaryDirectory();os.environ['STEP_DB_PATH']=str(Path(T.name)/'step.db');os.environ['STEP_JWT_SECRET']='test-secret';os.environ['STEP_ADMIN_PASSWORD']='TeacherTest123!';os.environ['STEP_DEV_MODE']='true'
spec=importlib.util.spec_from_file_location('stepv2',Path(__file__).parents[1]/'server.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);c=TestClient(m.app)
def H(role):
 d=c.post('/api/auth/dev-login/'+role).json();return {'Authorization':'Bearer '+d['token']}
def test_role_specific_v2():
 th,ph,kh=H('admin'),H('parent'),H('kid')
 overview=c.get('/api/overview',headers=th).json();assert overview['students']==35 and overview['groups']==5
 parent=c.get('/api/overview',headers=ph).json();assert parent['student']['name'].startswith('Lina') and parent['latest_test']['auto_score']==17
 kid=c.get('/api/overview',headers=kh).json();assert kid['role']=='student'
 courses=c.get('/api/courses',headers=kh).json();assert courses and courses[0]['title']=='الضرب' and len(courses[0]['lessons'])==4
 sid=c.get('/api/students',headers=kh).json()[0]['id'];profile=c.get(f'/api/students/{sid}',headers=ph);assert profile.status_code==200 and profile.json()['progress']
 assert c.post('/api/courses',headers=kh,json={'title':'Forbidden'}).status_code==403
 cid=c.post('/api/courses',headers=th,json={'title':'Fractions series','grade':'Year 5','lessons':[{'title':'Fractions intro','video_url':'https://example.com/v'}]}).json()['id'];assert c.post(f'/api/courses/{cid}/assign',headers=th,json={'target_kind':'student','target_id':sid}).status_code==200
 lesson=c.post('/api/lessons/direct',headers=th,json={'start_at':'2026-09-01T17:00:00Z','end_at':'2026-09-01T18:00:00Z','topic':'Fractions','meeting_link':'https://meet.example/x','target_kind':'student','target_id':sid});assert lesson.json()['created']==1
