import os, tempfile, importlib.util
from pathlib import Path
from fastapi.testclient import TestClient

T=tempfile.TemporaryDirectory(); os.environ['STEP_DB_PATH']=str(Path(T.name)/'step.db'); os.environ['STEP_JWT_SECRET']='test-secret-long-enough'; os.environ['STEP_ADMIN_PASSWORD']='TeacherTest123!'; os.environ['STEP_DEV_MODE']='false'
spec=importlib.util.spec_from_file_location('stepserver',Path(__file__).parents[1]/'server.py'); mod=importlib.util.module_from_spec(spec); spec.loader.exec_module(mod); c=TestClient(mod.app)

def auth(token): return {'Authorization':f'Bearer {token}'}
def test_badges_and_polling():
 r=c.get('/api/badges'); assert r.status_code==401
 teacher=c.post('/api/auth/login',json={'email':'teacher@step.academy','password':'TeacherTest123!'}).json(); th=auth(teacher['token'])
 fam=c.post('/api/auth/register-parent',json={'parent_name':'Badge Parent','parent_email':'bp@test.local','parent_password':'Parent123!','child_name':'Badge Child','child_grade':'Year 5','child_password':'Child123!'}).json()
 ph=auth(fam['token']); child=c.post('/api/auth/login',json={'email':fam['child_login'],'password':'Child123!'}).json(); ch=auth(child['token'])
 b=c.get('/api/badges',headers=ch).json(); assert b=={'unread':1,'todo':0}
 sid=c.get('/api/students',headers=ph).json()[0]['id']
 tid=c.post('/api/tests',headers=th,json={'title':'Badge test','questions':[{'text':'2+2','type':'written','points':5}]}).json()['id']
 assert c.post(f'/api/tests/{tid}/assign',headers=th,json={'target_kind':'student','target_id':sid}).status_code==200
 assert c.post(f'/api/tests/{tid}/submit',headers=ch,json={'answers':{'0':'4'}}).status_code==200
 tb=c.get('/api/badges',headers=th).json(); assert tb['todo']==1
 cb=c.get('/api/badges',headers=ph).json(); assert cb['unread']>=1 and cb['todo']==0
 assert c.post('/api/notifications/read',headers=ph).status_code==200
 assert c.get('/api/badges',headers=ph).json()['unread']==0
