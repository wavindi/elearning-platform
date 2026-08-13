import os, tempfile, importlib.util
from pathlib import Path
from fastapi.testclient import TestClient

T=tempfile.TemporaryDirectory(); os.environ['STEP_DB_PATH']=str(Path(T.name)/'step.db'); os.environ['STEP_JWT_SECRET']='test-secret-long-enough'; os.environ['STEP_ADMIN_PASSWORD']='TeacherTest123!'; os.environ['STEP_DEV_MODE']='false'
spec=importlib.util.spec_from_file_location('stepserver',Path(__file__).parents[1]/'server.py'); mod=importlib.util.module_from_spec(spec); spec.loader.exec_module(mod); c=TestClient(mod.app)

def auth(token): return {'Authorization':f'Bearer {token}'}
def test_complete_private_workflow():
 teacher=c.post('/api/auth/login',json={'email':'teacher@step.academy','password':'TeacherTest123!'}).json(); th=auth(teacher['token'])
 fam=c.post('/api/auth/register-parent',json={'parent_name':'Parent One','parent_email':'p1@test.local','parent_password':'Parent123!','child_name':'Child One','child_grade':'Year 5','child_password':'Child123!'}); assert fam.status_code==200
 parent=fam.json(); ph=auth(parent['token']); child_email=parent['child_login']; child=c.post('/api/auth/login',json={'email':child_email,'password':'Child123!'}).json(); ch=auth(child['token'])
 fam2=c.post('/api/auth/register-parent',json={'parent_name':'Parent Two','parent_email':'p2@test.local','parent_password':'Parent123!','child_name':'Child Two','child_grade':'Year 4','child_password':'Child123!'}).json(); p2h=auth(fam2['token'])
 students=c.get('/api/students',headers=th).json(); assert len(students)==2; sid=next(x['id'] for x in students if x['name']=='Child One')
 assert [x['name'] for x in c.get('/api/students',headers=ph).json()]==['Child One']; assert [x['name'] for x in c.get('/api/students',headers=p2h).json()]==['Child Two']
 gid=c.post('/api/groups',headers=th,json={'name':'Year 5 Monday','student_ids':[sid]}).json()['id']
 tid=c.post('/api/tests',headers=th,json={'title':'Fractions','grade':'Year 5','questions':[{'text':'1/2 + 1/2','type':'mcq','choices':['1','2'],'answer':'1','points':2},{'text':'Explain','type':'written','points':3}]}).json()['id']; assert c.post(f'/api/tests/{tid}/assign',headers=th,json={'target_kind':'group','target_id':gid}).status_code==200
 tests=c.get('/api/tests',headers=ch).json(); assert len(tests)==1 and 'answer' not in tests[0]['questions'][0]
 result=c.post(f'/api/tests/{tid}/submit',headers=ch,json={'answers':{'0':'1','1':'Because'} }).json(); assert result=={'score':2.0,'max_score':5.0}
 slot=c.post('/api/slots',headers=th,json={'start_at':'2026-08-20T17:00:00Z','end_at':'2026-08-20T18:00:00Z','topic':'Fractions','meeting_link':'https://meet.example/lesson'}).json()['id']; assert c.post(f'/api/slots/{slot}/book',headers=ch).status_code==200
 assert c.post('/api/resources',headers=th,json={'title':'Fractions video','kind':'video','url':'https://video.example/fractions','description':'Watch it','target_kind':'student','target_id':sid}).status_code==200
 assert len(c.get('/api/resources',headers=ch).json())==1; assert len(c.get('/api/resources',headers=p2h).json())==0
 assert c.post('/api/messages',headers=th,json={'target_kind':'student','target_id':sid,'title':'Homework','body':'Please finish the worksheet.'}).status_code==200
 assert len(c.get('/api/messages',headers=ph).json())==1; assert len(c.get('/api/messages',headers=p2h).json())==0
 assert c.post('/api/progress',headers=th,json={'student_id':sid,'subject':'Fractions','score':85,'note':'Good progress'}).status_code==200
 assert c.get('/api/dashboard',headers=ch).status_code==200
