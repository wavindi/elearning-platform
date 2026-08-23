from __future__ import annotations

import json, os, sqlite3, secrets, shutil, time
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import bcrypt, jwt
from fastapi import FastAPI, Depends, HTTPException, Header, UploadFile, File, Form, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

ROOT=Path(__file__).resolve().parent
DB=Path(os.getenv('STEP_DB_PATH',ROOT/'data'/'step.db'))
UPLOADS=ROOT/'uploads'; DB.parent.mkdir(parents=True,exist_ok=True); UPLOADS.mkdir(exist_ok=True)
SECRET=os.getenv('STEP_JWT_SECRET')
DEV_MODE=os.getenv('STEP_DEV_MODE','false').lower()=='true'
if not SECRET:
 if DEV_MODE: SECRET=secrets.token_urlsafe(48)
 else: raise RuntimeError('STEP_JWT_SECRET is required when STEP_DEV_MODE is false')
APP_PREFIX=os.getenv('STEP_APP_PREFIX','/elearning')
ALLOWED_ORIGINS=[x.strip() for x in os.getenv('STEP_ALLOWED_ORIGINS','http://localhost:8000,http://127.0.0.1:8000').split(',') if x.strip()]
app=FastAPI(title='Step Academy API',version='1.1.0',docs_url=None,redoc_url=None)
app.add_middleware(CORSMiddleware,allow_origins=ALLOWED_ORIGINS,allow_methods=['*'],allow_headers=['*'])

LOGIN_ATTEMPTS={}
def rate_limited(key,limit=10,window=300):
 dq=LOGIN_ATTEMPTS.setdefault(key,deque()); t=time.time()
 while dq and t-dq[0]>window: dq.popleft()
 if len(dq)>=limit: return True
 dq.append(t); return False

def now(): return datetime.now(timezone.utc).isoformat()
def iso_utc(s):
 try: d=datetime.fromisoformat(str(s).strip().replace('Z','+00:00'))
 except ValueError: raise HTTPException(400,'Invalid date/time format')
 if d.tzinfo is None: d=d.replace(tzinfo=timezone.utc)
 return d.astimezone(timezone.utc).isoformat()
def db():
 c=sqlite3.connect(DB); c.row_factory=sqlite3.Row; c.execute('PRAGMA foreign_keys=ON'); return c
def rows(cur): return [dict(x) for x in cur.fetchall()]
def hashpw(p): return bcrypt.hashpw(p.encode(),bcrypt.gensalt()).decode()
def checkpw(p,h): return bcrypt.checkpw(p.encode(),h.encode())
TOKEN_DAYS=7
def token(u):
 jti=secrets.token_urlsafe(24); iat=datetime.now(timezone.utc); exp=iat+timedelta(days=TOKEN_DAYS)
 c=db(); c.execute('INSERT INTO sessions(jti,user_id,expires_at) VALUES(?,?,?)',(jti,u['id'],exp.isoformat())); c.commit(); c.close()
 return jwt.encode({'sub':str(u['id']),'role':u['role'],'jti':jti,'iat':iat,'exp':exp},SECRET,algorithm='HS256')
def notify(c,user_ids,title,body,kind='info'):
 for uid in set(user_ids): c.execute('INSERT INTO notifications(user_id,title,body,kind,created_at) VALUES(?,?,?,?,?)',(uid,title,body,kind,now()))
def targets(c,kind,target_id):
 if kind=='all': return [r[0] for r in c.execute("SELECT id FROM users WHERE role IN ('student','parent')")]
 if kind=='student':
  ids=[target_id]; ids += [r[0] for r in c.execute('SELECT parent_id FROM parent_children WHERE student_id=?',(target_id,))]; return ids
 if kind=='group':
  students=[r[0] for r in c.execute('SELECT student_id FROM group_members WHERE group_id=?',(target_id,))]
  parents=[r[0] for sid in students for r in c.execute('SELECT parent_id FROM parent_children WHERE student_id=?',(sid,))]
  return students+parents
 return []

def init():
 c=db(); c.executescript('''
 CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY,name TEXT NOT NULL,email TEXT UNIQUE NOT NULL,password_hash TEXT NOT NULL,role TEXT NOT NULL CHECK(role IN ('admin','teacher','parent','student')),grade TEXT,avatar TEXT,active INTEGER DEFAULT 1,created_at TEXT NOT NULL);
 CREATE TABLE IF NOT EXISTS sessions(jti TEXT PRIMARY KEY,user_id INTEGER NOT NULL,expires_at TEXT NOT NULL,revoked_at TEXT,FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE);
 CREATE TABLE IF NOT EXISTS parent_children(parent_id INTEGER,student_id INTEGER,PRIMARY KEY(parent_id,student_id),FOREIGN KEY(parent_id) REFERENCES users(id) ON DELETE CASCADE,FOREIGN KEY(student_id) REFERENCES users(id) ON DELETE CASCADE);
 CREATE TABLE IF NOT EXISTS groups(id INTEGER PRIMARY KEY,name TEXT NOT NULL,description TEXT,created_at TEXT);
 CREATE TABLE IF NOT EXISTS group_members(group_id INTEGER,student_id INTEGER,PRIMARY KEY(group_id,student_id),FOREIGN KEY(group_id) REFERENCES groups(id) ON DELETE CASCADE,FOREIGN KEY(student_id) REFERENCES users(id) ON DELETE CASCADE);
 CREATE TABLE IF NOT EXISTS tests(id INTEGER PRIMARY KEY,title TEXT NOT NULL,grade TEXT,description TEXT,deadline TEXT,questions_json TEXT NOT NULL,created_at TEXT);
 CREATE TABLE IF NOT EXISTS test_assignments(id INTEGER PRIMARY KEY,test_id INTEGER,target_kind TEXT,target_id INTEGER,assigned_at TEXT,FOREIGN KEY(test_id) REFERENCES tests(id) ON DELETE CASCADE);
 CREATE TABLE IF NOT EXISTS test_attempts(id INTEGER PRIMARY KEY,test_id INTEGER,student_id INTEGER,answers_json TEXT,auto_score REAL,max_score REAL,status TEXT,teacher_feedback TEXT,submitted_at TEXT,UNIQUE(test_id,student_id),FOREIGN KEY(test_id) REFERENCES tests(id),FOREIGN KEY(student_id) REFERENCES users(id));
 CREATE TABLE IF NOT EXISTS slots(id INTEGER PRIMARY KEY,start_at TEXT NOT NULL,end_at TEXT NOT NULL,status TEXT DEFAULT 'available',topic TEXT,meeting_link TEXT,student_id INTEGER,notes TEXT,recording_url TEXT,resource_url TEXT,created_at TEXT,FOREIGN KEY(student_id) REFERENCES users(id));
 CREATE TABLE IF NOT EXISTS resources(id INTEGER PRIMARY KEY,title TEXT NOT NULL,kind TEXT NOT NULL,url TEXT,file_path TEXT,description TEXT,target_kind TEXT,target_id INTEGER,created_at TEXT);
 CREATE TABLE IF NOT EXISTS messages(id INTEGER PRIMARY KEY,sender_id INTEGER,target_kind TEXT,target_id INTEGER,title TEXT,body TEXT,created_at TEXT,FOREIGN KEY(sender_id) REFERENCES users(id));
 CREATE TABLE IF NOT EXISTS notifications(id INTEGER PRIMARY KEY,user_id INTEGER,title TEXT,body TEXT,kind TEXT,read_at TEXT,created_at TEXT,FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE);
 CREATE TABLE IF NOT EXISTS progress(id INTEGER PRIMARY KEY,student_id INTEGER,subject TEXT,score REAL,note TEXT,created_at TEXT,FOREIGN KEY(student_id) REFERENCES users(id));
 CREATE TABLE IF NOT EXISTS courses(id INTEGER PRIMARY KEY,title TEXT NOT NULL,description TEXT,grade TEXT,cover TEXT,created_at TEXT);
 CREATE TABLE IF NOT EXISTS course_lessons(id INTEGER PRIMARY KEY,course_id INTEGER NOT NULL,title TEXT NOT NULL,position INTEGER DEFAULT 0,video_url TEXT,pdf_url TEXT,link_url TEXT,exercise TEXT,homework TEXT,locked INTEGER DEFAULT 0,FOREIGN KEY(course_id) REFERENCES courses(id) ON DELETE CASCADE);
 CREATE TABLE IF NOT EXISTS course_assignments(id INTEGER PRIMARY KEY,course_id INTEGER NOT NULL,target_kind TEXT NOT NULL,target_id INTEGER NOT NULL,assigned_at TEXT,FOREIGN KEY(course_id) REFERENCES courses(id) ON DELETE CASCADE);
 CREATE TABLE IF NOT EXISTS teacher_notes(id INTEGER PRIMARY KEY,student_id INTEGER NOT NULL,note TEXT NOT NULL,created_at TEXT,FOREIGN KEY(student_id) REFERENCES users(id) ON DELETE CASCADE);
 CREATE TABLE IF NOT EXISTS settings(id INTEGER PRIMARY KEY,key TEXT UNIQUE,value TEXT);
 ''')
 admin_email=os.getenv('STEP_ADMIN_EMAIL','teacher@step.academy').lower()
 if not c.execute('SELECT 1 FROM users WHERE email=?',(admin_email,)).fetchone():
  c.execute('INSERT INTO users(name,email,password_hash,role,created_at) VALUES(?,?,?,?,?)',(os.getenv('STEP_ADMIN_NAME','Rabeb · Step Academy'),admin_email,hashpw(os.getenv('STEP_ADMIN_PASSWORD','ChangeMe123!')),'admin',now()))
 if os.getenv('STEP_DEV_MODE','false').lower()=='true':
  parent_email='demo.parent@step.local'; student_email='demo.kid@step.local'
  p=c.execute('SELECT id FROM users WHERE email=?',(parent_email,)).fetchone()
  if not p:
   cur=c.execute('INSERT INTO users(name,email,password_hash,role,created_at) VALUES(?,?,?,?,?)',('Demo Parent',parent_email,hashpw(secrets.token_urlsafe(16)),'parent',now())); pid=cur.lastrowid
  else: pid=p[0]
  s=c.execute('SELECT id FROM users WHERE email=?',(student_email,)).fetchone()
  if not s:
   cur=c.execute('INSERT INTO users(name,email,password_hash,role,grade,created_at) VALUES(?,?,?,?,?,?)',('Ahmed · Demo Student',student_email,hashpw(secrets.token_urlsafe(16)),'student','Year 5',now())); sid=cur.lastrowid
  else: sid=s[0]
  c.execute('INSERT OR IGNORE INTO parent_children(parent_id,student_id) VALUES(?,?)',(pid,sid))
  c.execute("UPDATE users SET name='Lina · Demo Student',grade='Year 5' WHERE id=?",(sid,))
  # Seed a coherent, idempotent demonstration academy.
  if not c.execute("SELECT 1 FROM settings WHERE key='demo_v2'").fetchone():
   for i in range(2,36):
    email=f'demo.student{i}@step.local'; name=['Ahmed','Youssef','Mariem','Sarah','Adam','Nour','Ali','Aya','Omar','Sofia'][i%10]+f' {i}'
    c.execute('INSERT OR IGNORE INTO users(name,email,password_hash,role,grade,created_at) VALUES(?,?,?,?,?,?)',(name,email,hashpw(secrets.token_urlsafe(16)),'student',f'Year {4+(i%3)}',now()))
   student_ids=[r[0] for r in c.execute("SELECT id FROM users WHERE role='student' ORDER BY id LIMIT 35")]
   group_names=['Year 4 — Monday','Year 5 — Wednesday','Year 6 — Tuesday','Problem Solvers','Math Stars']
   gids=[]
   for name in group_names:
    cur=c.execute('INSERT INTO groups(name,description,created_at) VALUES(?,?,?)',(name,'Weekly Step Academy mathematics group',now())); gids.append(cur.lastrowid)
   for i,student_id in enumerate(student_ids): c.execute('INSERT OR IGNORE INTO group_members VALUES(?,?)',(gids[i%5],student_id))
   # Ensure Lina belongs to the featured Year 5 group.
   c.execute('DELETE FROM group_members WHERE student_id=?',(sid,)); c.execute('INSERT OR IGNORE INTO group_members VALUES(?,?)',(gids[1],sid))
   course=c.execute('INSERT INTO courses(title,description,grade,cover,created_at) VALUES(?,?,?,?,?)',('الضرب','A visual multiplication series with videos, exercises and homework.','Year 5','✖️',now())).lastrowid
   lessons=[('مفهوم الضرب','https://www.youtube.com/results?search_query=مفهوم+الضرب',0),('جداول الضرب','https://www.youtube.com/results?search_query=جداول+الضرب',0),('الضرب في عدد من رقم واحد','https://www.youtube.com/results?search_query=الضرب+في+عدد',1),('مسائل الضرب','https://www.youtube.com/results?search_query=مسائل+الضرب',1)]
   for pos,(title,video,locked) in enumerate(lessons,1): c.execute('INSERT INTO course_lessons(course_id,title,position,video_url,exercise,homework,locked) VALUES(?,?,?,?,?,?,?)',(course,title,pos,video,'Complete the interactive practice.','Solve exercises 1–5.',locked))
   c.execute('INSERT INTO course_assignments(course_id,target_kind,target_id,assigned_at) VALUES(?,?,?,?)',(course,'student',sid,now()))
   test=c.execute('INSERT INTO tests(title,grade,description,deadline,questions_json,created_at) VALUES(?,?,?,?,?,?)',('Weekly Test — Week 3','Year 5','Multiplication and word problems',(datetime.now(timezone.utc)+timedelta(days=5)).isoformat(),json.dumps([{'text':'6 × 4 = ?','type':'mcq','choices':['20','24','28'],'answer':'24','points':10},{'text':'Explain how multiplication helps solve a word problem.','type':'written','points':10}]),now())).lastrowid
   c.execute('INSERT INTO test_assignments(test_id,target_kind,target_id,assigned_at) VALUES(?,?,?,?)',(test,'student',sid,now()))
   c.execute('INSERT INTO test_attempts(test_id,student_id,answers_json,auto_score,max_score,status,teacher_feedback,submitted_at) VALUES(?,?,?,?,?,?,?,?)',(test,sid,json.dumps({'0':'24','1':'It adds equal groups.'}),17,20,'corrected','Excellent multiplication. Practise word problems a little more.',now()))
   starts=[datetime.now(timezone.utc)+timedelta(days=d,hours=2) for d in (1,2,3)]
   for i,start in enumerate(starts): c.execute('INSERT INTO slots(start_at,end_at,status,topic,meeting_link,student_id,created_at) VALUES(?,?,?,?,?,?,?)',(start.isoformat(),(start+timedelta(hours=1)).isoformat(),'booked',['Fractions','Multiplication review','Problem solving'][i],'https://meet.google.com/demo-step',student_ids[i],now()))
   for d in (4,5,6):
    start=datetime.now(timezone.utc)+timedelta(days=d,hours=2); c.execute('INSERT INTO slots(start_at,end_at,status,topic,meeting_link,created_at) VALUES(?,?,?,?,?,?)',(start.isoformat(),(start+timedelta(hours=1)).isoformat(),'available','Open mathematics lesson','',now()))
   for title,kind,url,desc in [('درس القسمة','video','https://www.youtube.com/results?search_query=درس+القسمة','New division video'),('Fractions Worksheet','homework','https://example.com/fractions-worksheet','Homework for the next lesson'),('Multiplication practice','link','https://www.mathsisfun.com/tables.html','Interactive practice')]: c.execute('INSERT INTO resources(title,kind,url,description,target_kind,target_id,created_at) VALUES(?,?,?,?,?,?,?)',(title,kind,url,desc,'student',sid,now()))
   admin_id=c.execute("SELECT id FROM users WHERE role='admin' ORDER BY id LIMIT 1").fetchone()[0]
   c.execute('INSERT INTO messages(sender_id,target_kind,target_id,title,body,created_at) VALUES(?,?,?,?,?,?)',(admin_id,'student',sid,'Great work!','Great work Lina! Don’t forget your homework.',now()))
   for subject,score,note in [('Multiplication',96,'Excellent understanding.'),('Division',82,'Good progress.'),('Fractions',62,'Needs more guided practice.'),('Problem solving',58,'Practise reading and identifying key information.')]: c.execute('INSERT INTO progress(student_id,subject,score,note,created_at) VALUES(?,?,?,?,?)',(sid,subject,score,note,now()))
   c.execute('INSERT INTO teacher_notes(student_id,note,created_at) VALUES(?,?,?)',(sid,'Lina is doing well in multiplication. She needs more practice with word problems.',now()))
   c.execute("INSERT INTO settings(key,value) VALUES('demo_v2','1')")
  if not c.execute("SELECT 1 FROM settings WHERE key='demo_v3'").fetchone():
   student_ids=[r[0] for r in c.execute("SELECT id FROM users WHERE role='student' ORDER BY id LIMIT 35")]
   base=datetime.now(timezone.utc).replace(hour=14,minute=0,second=0,microsecond=0)
   for i in range(3):
    start=base+timedelta(hours=i*2); c.execute('INSERT INTO slots(start_at,end_at,status,topic,meeting_link,student_id,created_at) VALUES(?,?,?,?,?,?,?)',(start.isoformat(),(start+timedelta(hours=1)).isoformat(),'booked',['Fractions','Geometry','Division'][i],'https://meet.google.com/demo-step-today',student_ids[i],now()))
   pending=c.execute('INSERT INTO tests(title,grade,description,deadline,questions_json,created_at) VALUES(?,?,?,?,?,?)',('Diagnostic tests to correct','Mixed','Written mathematics assessment',(datetime.now(timezone.utc)+timedelta(days=3)).isoformat(),json.dumps([{'text':'Explain your method.','type':'written','points':20}]),now())).lastrowid
   pending_students=[student_id for student_id in student_ids if student_id!=sid][:6]
   for student_id in pending_students: c.execute('INSERT INTO test_attempts(test_id,student_id,answers_json,auto_score,max_score,status,submitted_at) VALUES(?,?,?,?,?,?,?)',(pending,student_id,json.dumps({'0':'My written solution'}),0,20,'submitted',now()))
   admin_id=c.execute("SELECT id FROM users WHERE role='admin' ORDER BY id LIMIT 1").fetchone()[0]
   for i,body in enumerate(['Can we reschedule Thursday?','Homework completed.','Please share the next worksheet.'],1): c.execute('INSERT INTO messages(sender_id,target_kind,target_id,title,body,created_at) VALUES(?,?,?,?,?,?)',(admin_id,'student',sid,f'Parent conversation {i}',body,now()))
   c.execute("INSERT INTO settings(key,value) VALUES('demo_v3','1')")
 c.commit(); c.close()
init()

class Login(BaseModel): email:str; password:str
class Register(BaseModel): parent_name:str; parent_email:str; parent_password:str=Field(min_length=8); child_name:str; child_grade:str; child_password:str=Field(min_length=6)
class StudentIn(BaseModel): name:str; email:str; password:str=Field(min_length=6); grade:str=''; parent_email:str|None=None
class GroupIn(BaseModel): name:str; description:str=''; student_ids:list[int]=[]
class TestIn(BaseModel): title:str; grade:str=''; description:str=''; deadline:str|None=None; questions:list[dict]
class AssignIn(BaseModel): target_kind:str; target_id:int
class AttemptIn(BaseModel): answers:dict
class SlotIn(BaseModel): start_at:str; end_at:str; topic:str='Math lesson'; meeting_link:str=''
class BookingAction(BaseModel): action:str; start_at:str|None=None; meeting_link:str|None=None; notes:str|None=None; recording_url:str|None=None; resource_url:str|None=None
class ResourceIn(BaseModel): title:str; kind:str; url:str=''; description:str=''; target_kind:str; target_id:int
class MessageIn(BaseModel): target_kind:str; target_id:int; title:str; body:str
class ProgressIn(BaseModel): student_id:int; subject:str='Mathematics'; score:float=Field(ge=0,le=100); note:str=''
class CourseIn(BaseModel): title:str; description:str=''; grade:str=''; cover:str='📚'; lessons:list[dict]=[]
class NoteIn(BaseModel): note:str
class CorrectionIn(BaseModel): score:float=Field(ge=0); max_score:float=Field(gt=0); feedback:str=''
class DirectLessonIn(BaseModel): start_at:str; end_at:str; topic:str; meeting_link:str=''; target_kind:str='student'; target_id:int

def user(authorization:str|None=Header(None)):
 if not authorization or not authorization.startswith('Bearer '): raise HTTPException(401,'Please log in')
 try:
  payload=jwt.decode(authorization[7:],SECRET,algorithms=['HS256']); uid=int(payload['sub']); jti=str(payload.get('jti',''))
 except Exception: raise HTTPException(401,'Session expired')
 c=db()
 if not jti or not c.execute('SELECT 1 FROM sessions WHERE jti=? AND revoked_at IS NULL AND expires_at>?',(jti,now())).fetchone(): c.close(); raise HTTPException(401,'Session expired')
 u=c.execute('SELECT id,name,email,role,grade,active,created_at FROM users WHERE id=?',(uid,)).fetchone(); c.close()
 if not u or not u['active']: raise HTTPException(401,'Account unavailable')
 return dict(u)
def staff(u=Depends(user)):
 if u['role'] not in ('admin','teacher'): raise HTTPException(403,'Teacher access required')
 return u

def visible_students(c,u):
 if u['role'] in ('admin','teacher'): return [r[0] for r in c.execute("SELECT id FROM users WHERE role='student'")]
 if u['role']=='student': return [u['id']]
 return [r[0] for r in c.execute('SELECT student_id FROM parent_children WHERE parent_id=?',(u['id'],))]
def ensure_student(c,u,sid):
 if sid not in visible_students(c,u): raise HTTPException(403,'This student is not linked to your account')
def resource_visible(c,u,r):
 if u['role'] in ('admin','teacher'): return True
 sids=visible_students(c,u)
 ok=r['target_kind']=='all' or (r['target_kind']=='student' and r['target_id'] in sids)
 if not ok and r['target_kind']=='group': ok=any(c.execute('SELECT 1 FROM group_members WHERE group_id=? AND student_id=?',(r['target_id'],sid)).fetchone() for sid in sids)
 return ok

@app.get('/api/health')
def health(): return {'status':'ok','service':'Step Academy','dev_mode':DEV_MODE}
@app.post('/api/auth/dev-login/{role}')
def dev_login(role:str):
 if not DEV_MODE: raise HTTPException(404,'Development login is disabled')
 roles={'admin':('admin',None),'teacher':('admin',None),'parent':('parent','demo.parent@step.local'),'kid':('student','demo.kid@step.local'),'student':('student','demo.kid@step.local')}
 if role not in roles: raise HTTPException(404,'Unknown development role')
 wanted,email=roles[role]; c=db()
 u=c.execute('SELECT * FROM users WHERE email=? AND active=1',(email,)).fetchone() if email else c.execute('SELECT * FROM users WHERE role=? AND active=1 ORDER BY id LIMIT 1',(wanted,)).fetchone(); c.close()
 if not u: raise HTTPException(404,'Demo account unavailable')
 return {'token':token(u),'user':{k:u[k] for k in ('id','name','email','role','grade')}}
@app.post('/api/auth/login')
def login(x:Login):
 key='login:'+x.email.strip().lower()
 if rate_limited(key): raise HTTPException(429,'Too many attempts. Try again later.')
 c=db(); c.execute('DELETE FROM sessions WHERE expires_at<?',(now(),)); u=c.execute('SELECT * FROM users WHERE lower(email)=lower(?) AND active=1',(x.email.strip(),)).fetchone(); c.close()
 if not u or not checkpw(x.password,u['password_hash']): raise HTTPException(401,'Incorrect email or password')
 LOGIN_ATTEMPTS.pop(key,None)
 return {'token':token(u),'user':{k:u[k] for k in ('id','name','email','role','grade')}}
@app.post('/api/auth/logout')
def logout(u=Depends(user),authorization:str|None=Header(None)):
 jti=''
 try: jti=str(jwt.decode((authorization or '')[7:],SECRET,algorithms=['HS256']).get('jti',''))
 except Exception: pass
 if jti:
  c=db(); c.execute('UPDATE sessions SET revoked_at=? WHERE jti=? AND revoked_at IS NULL',(now(),jti)); c.commit(); c.close()
 return {'ok':True}
@app.post('/api/auth/register-parent')
def register(x:Register,request:Request):
 if rate_limited('register:'+(request.client.host if request.client else 'unknown'),limit=10,window=3600): raise HTTPException(429,'Too many registrations from this address.')
 c=db()
 try:
  pe=x.parent_email.strip().lower(); ce=f"child.{secrets.token_hex(3)}@step.local"
  cur=c.execute('INSERT INTO users(name,email,password_hash,role,created_at) VALUES(?,?,?,?,?)',(x.parent_name,pe,hashpw(x.parent_password),'parent',now())); pid=cur.lastrowid
  cur=c.execute('INSERT INTO users(name,email,password_hash,role,grade,created_at) VALUES(?,?,?,?,?,?)',(x.child_name,ce,hashpw(x.child_password),'student',x.child_grade,now())); sid=cur.lastrowid
  c.execute('INSERT INTO parent_children VALUES(?,?)',(pid,sid)); notify(c,[pid,sid],'Welcome to Step Academy','Your learning space is ready.','welcome'); c.commit()
  p=c.execute('SELECT * FROM users WHERE id=?',(pid,)).fetchone(); return {'token':token(p),'user':{k:p[k] for k in ('id','name','email','role','grade')},'child_login':ce}
 except sqlite3.IntegrityError: c.rollback(); raise HTTPException(409,'That parent email is already registered')
 finally:c.close()
@app.get('/api/me')
def me(u=Depends(user)):
 c=db(); children=rows(c.execute('SELECT u.id,u.name,u.email,u.grade FROM users u JOIN parent_children pc ON pc.student_id=u.id WHERE pc.parent_id=?',(u['id'],))) if u['role']=='parent' else []
 unread=c.execute('SELECT COUNT(*) FROM notifications WHERE user_id=? AND read_at IS NULL',(u['id'],)).fetchone()[0]; c.close(); return {**u,'children':children,'unread':unread}

@app.get('/api/students')
def students(u=Depends(user)):
 c=db(); ids=visible_students(c,u); out=[]
 for sid in ids:
  s=dict(c.execute('SELECT id,name,email,grade,created_at FROM users WHERE id=?',(sid,)).fetchone())
  s['groups']=[r[0] for r in c.execute('SELECT g.name FROM groups g JOIN group_members gm ON gm.group_id=g.id WHERE gm.student_id=?',(sid,))]
  s['tests']=c.execute('SELECT COUNT(*) FROM test_attempts WHERE student_id=?',(sid,)).fetchone()[0]
  s['lessons']=c.execute("SELECT COUNT(*) FROM slots WHERE student_id=? AND status='booked'",(sid,)).fetchone()[0]; out.append(s)
 c.close(); return out
@app.post('/api/students')
def add_student(x:StudentIn,u=Depends(staff)):
 c=db()
 try:
  cur=c.execute('INSERT INTO users(name,email,password_hash,role,grade,created_at) VALUES(?,?,?,?,?,?)',(x.name,x.email.lower(),hashpw(x.password),'student',x.grade,now())); sid=cur.lastrowid
  if x.parent_email:
   p=c.execute("SELECT id FROM users WHERE lower(email)=lower(?) AND role='parent'",(x.parent_email,)).fetchone()
   if p:c.execute('INSERT OR IGNORE INTO parent_children VALUES(?,?)',(p[0],sid))
  c.commit(); return {'id':sid}
 except sqlite3.IntegrityError: raise HTTPException(409,'Email already exists')
 finally:c.close()

@app.get('/api/groups')
def groups(u=Depends(user)):
 c=db(); out=[]
 for g in rows(c.execute('SELECT * FROM groups ORDER BY name')):
  g['members']=rows(c.execute('SELECT u.id,u.name,u.grade FROM users u JOIN group_members gm ON gm.student_id=u.id WHERE gm.group_id=?',(g['id'],)))
  if u['role'] in ('student','parent') and not any(m['id'] in visible_students(c,u) for m in g['members']): continue
  out.append(g)
 c.close(); return out
@app.post('/api/groups')
def save_group(x:GroupIn,u=Depends(staff)):
 c=db(); cur=c.execute('INSERT INTO groups(name,description,created_at) VALUES(?,?,?)',(x.name,x.description,now())); gid=cur.lastrowid
 for sid in x.student_ids:c.execute('INSERT OR IGNORE INTO group_members VALUES(?,?)',(gid,sid))
 c.commit(); c.close(); return {'id':gid}

@app.get('/api/tests')
def get_tests(u=Depends(user)):
 c=db(); sids=visible_students(c,u); out=[]
 tests=rows(c.execute('SELECT * FROM tests ORDER BY created_at DESC'))
 for t in tests:
  qs=json.loads(t.pop('questions_json'))
  assigned=[]
  for sid in sids:
   gids=[r[0] for r in c.execute('SELECT group_id FROM group_members WHERE student_id=?',(sid,))]
   ok=c.execute("SELECT 1 FROM test_assignments WHERE test_id=? AND ((target_kind='student' AND target_id=?) OR target_kind='all')",(t['id'],sid)).fetchone() or (gids and c.execute("SELECT 1 FROM test_assignments WHERE test_id=? AND target_kind='group' AND target_id IN (%s)"%(','.join('?'*len(gids))),(t['id'],*gids)).fetchone())
   if ok: assigned.append(sid)
  if u['role'] not in ('admin','teacher') and not assigned: continue
  t['questions']=qs if u['role'] in ('admin','teacher') else [{k:v for k,v in q.items() if k!='answer'} for q in qs]
  t['assigned_students']=assigned; t['attempts']=rows(c.execute('SELECT a.*,u.name student_name FROM test_attempts a JOIN users u ON u.id=a.student_id WHERE test_id=?',(t['id'],)))
  out.append(t)
 c.close(); return out
@app.post('/api/tests')
def create_test(x:TestIn,u=Depends(staff)):
 c=db(); cur=c.execute('INSERT INTO tests(title,grade,description,deadline,questions_json,created_at) VALUES(?,?,?,?,?,?)',(x.title,x.grade,x.description,iso_utc(x.deadline) if x.deadline else None,json.dumps(x.questions),now())); c.commit(); c.close(); return {'id':cur.lastrowid}
@app.post('/api/tests/{tid}/assign')
def assign_test(tid:int,x:AssignIn,u=Depends(staff)):
 c=db(); c.execute('INSERT INTO test_assignments(test_id,target_kind,target_id,assigned_at) VALUES(?,?,?,?)',(tid,x.target_kind,x.target_id,now())); ids=targets(c,x.target_kind,x.target_id); notify(c,ids,'New math test assigned','A new test is ready in your dashboard.','test'); c.commit(); c.close(); return {'assigned':len(ids)}
@app.post('/api/tests/{tid}/submit')
def submit_test(tid:int,x:AttemptIn,u=Depends(user)):
 if u['role']!='student': raise HTTPException(403,'Student account required')
 c=db(); t=c.execute('SELECT questions_json FROM tests WHERE id=?',(tid,)).fetchone()
 if not t: raise HTTPException(404,'Test not found')
 gids=[r[0] for r in c.execute('SELECT group_id FROM group_members WHERE student_id=?',(u['id'],))]
 assigned=c.execute("SELECT 1 FROM test_assignments WHERE test_id=? AND ((target_kind='student' AND target_id=?) OR target_kind='all')",(tid,u['id'])).fetchone() or (gids and c.execute("SELECT 1 FROM test_assignments WHERE test_id=? AND target_kind='group' AND target_id IN (%s)"%(','.join('?'*len(gids))),(tid,*gids)).fetchone())
 if not assigned: raise HTTPException(403,'This test is not assigned to you')
 if c.execute('SELECT 1 FROM test_attempts WHERE test_id=? AND student_id=?',(tid,u['id'])).fetchone(): raise HTTPException(409,'You already submitted this test')
 qs=json.loads(t[0]); score=0; maximum=0
 for i,q in enumerate(qs):
  pts=float(q.get('points',1)); maximum+=pts
  if q.get('type')=='mcq' and str(x.answers.get(str(i),'')).strip().lower()==str(q.get('answer','')).strip().lower():score+=pts
 c.execute('INSERT INTO test_attempts(test_id,student_id,answers_json,auto_score,max_score,status,submitted_at) VALUES(?,?,?,?,?,?,?)',(tid,u['id'],json.dumps(x.answers),score,maximum,'submitted',now()))
 parents=[r[0] for r in c.execute('SELECT parent_id FROM parent_children WHERE student_id=?',(u['id'],))]; teachers=[r[0] for r in c.execute("SELECT id FROM users WHERE role IN ('admin','teacher')")]; notify(c,parents+teachers,'Test completed',f'{u["name"]} submitted a mathematics test.','result'); c.commit(); c.close(); return {'score':score,'max_score':maximum}

@app.get('/api/slots')
def slots(u=Depends(user)):
 c=db(); sids=visible_students(c,u); out=rows(c.execute('SELECT s.*,u.name student_name FROM slots s LEFT JOIN users u ON u.id=s.student_id ORDER BY start_at'))
 if u['role'] not in ('admin','teacher'): out=[s for s in out if s['status']=='available' or s['student_id'] in sids]
 c.close(); return out
@app.post('/api/slots')
def add_slot(x:SlotIn,u=Depends(staff)):
 c=db(); cur=c.execute('INSERT INTO slots(start_at,end_at,topic,meeting_link,created_at) VALUES(?,?,?,?,?)',(iso_utc(x.start_at),iso_utc(x.end_at),x.topic,x.meeting_link,now())); c.commit(); c.close(); return {'id':cur.lastrowid}
@app.post('/api/slots/{sid}/book')
def book(sid:int,u=Depends(user)):
 if u['role'] not in ('student','parent'): raise HTTPException(403)
 c=db(); students_ids=visible_students(c,u); student_id=u['id'] if u['role']=='student' else (students_ids[0] if len(students_ids)==1 else None)
 if not student_id: raise HTTPException(400,'Choose a child from the parent dashboard first')
 cur=c.execute("UPDATE slots SET status='booked',student_id=? WHERE id=? AND status='available'",(student_id,sid))
 if not cur.rowcount: raise HTTPException(409,'This time is no longer available')
 teachers=[r[0] for r in c.execute("SELECT id FROM users WHERE role IN ('admin','teacher')")]; notify(c,teachers+[student_id],'Lesson booked','A lesson booking was created.','lesson'); c.commit(); c.close(); return {'status':'booked'}
@app.patch('/api/slots/{sid}')
def manage_slot(sid:int,x:BookingAction,u=Depends(staff)):
 c=db(); slot=c.execute('SELECT * FROM slots WHERE id=?',(sid,)).fetchone();
 if not slot: raise HTTPException(404)
 status={'accept':'booked','cancel':'cancelled','complete':'completed','reschedule':'booked'}.get(x.action,slot['status'])
 c.execute('UPDATE slots SET status=?,start_at=COALESCE(?,start_at),meeting_link=COALESCE(?,meeting_link),notes=COALESCE(?,notes),recording_url=COALESCE(?,recording_url),resource_url=COALESCE(?,resource_url) WHERE id=?',(status,iso_utc(x.start_at) if x.start_at else None,x.meeting_link,x.notes,x.recording_url,x.resource_url,sid))
 if slot['student_id']: notify(c,targets(c,'student',slot['student_id']),'Lesson updated',f'Your lesson was {status}.','lesson')
 c.commit(); c.close(); return {'status':status}

@app.get('/api/resources')
def get_resources(u=Depends(user)):
 c=db(); out=[]
 for r in rows(c.execute('SELECT * FROM resources ORDER BY created_at DESC')):
  if resource_visible(c,u,r): out.append(r)
 c.close(); return out
@app.post('/api/resources')
def add_resource(x:ResourceIn,u=Depends(staff)):
 c=db(); cur=c.execute('INSERT INTO resources(title,kind,url,description,target_kind,target_id,created_at) VALUES(?,?,?,?,?,?,?)',(x.title,x.kind,x.url,x.description,x.target_kind,x.target_id,now())); ids=targets(c,x.target_kind,x.target_id); notify(c,ids,f'New {x.kind} available',x.title,'resource'); c.commit(); c.close(); return {'id':cur.lastrowid}
@app.post('/api/resources/upload')
async def upload_resource(title:str=Form(...),description:str=Form(''),target_kind:str=Form(...),target_id:int=Form(...),file:UploadFile=File(...),u=Depends(staff)):
 ext=Path(file.filename or '').suffix.lower(); allowed={'.pdf','.doc','.docx','.png','.jpg','.jpeg'}
 if ext not in allowed: raise HTTPException(400,'Unsupported file type')
 name=f'{secrets.token_hex(12)}{ext}'; dest=UPLOADS/name
 with dest.open('wb') as f: shutil.copyfileobj(file.file,f)
 c=db(); public_url=f'{APP_PREFIX}/api/files/{name}'; cur=c.execute('INSERT INTO resources(title,kind,url,file_path,description,target_kind,target_id,created_at) VALUES(?,?,?,?,?,?,?,?)',(title,'document',public_url,name,description,target_kind,target_id,now())); ids=targets(c,target_kind,target_id); notify(c,ids,'New document available',title,'resource'); c.commit(); c.close(); return {'id':cur.lastrowid,'url':public_url}
@app.get('/api/files/{name}')
def get_file(name:str,u=Depends(user)):
 safe=Path(name).name; p=UPLOADS/safe
 if not p.exists(): raise HTTPException(404)
 c=db(); rec=c.execute('SELECT target_kind,target_id FROM resources WHERE file_path=?',(safe,)).fetchone(); allowed=bool(rec) and resource_visible(c,u,dict(rec)); c.close()
 if not allowed: raise HTTPException(403,'You do not have access to this file')
 return FileResponse(p)

@app.get('/api/messages')
def get_messages(u=Depends(user)):
 c=db(); sids=visible_students(c,u); out=[]
 for m in rows(c.execute('SELECT m.*,u.name sender_name FROM messages m JOIN users u ON u.id=m.sender_id ORDER BY m.created_at DESC')):
  if u['role'] in ('admin','teacher') or m['target_kind']=='all' or (m['target_kind']=='student' and m['target_id'] in sids) or (m['target_kind']=='parent' and m['target_id']==u['id']): out.append(m); continue
  if m['target_kind']=='group' and any(c.execute('SELECT 1 FROM group_members WHERE group_id=? AND student_id=?',(m['target_id'],sid)).fetchone() for sid in sids):out.append(m)
 c.close(); return out
@app.post('/api/messages')
def send_message(x:MessageIn,u=Depends(user)):
 c=db()
 if u['role'] in ('admin','teacher'):
  kind,target_id=x.target_kind,x.target_id; ids=targets(c,kind,target_id) if kind!='parent' else [target_id]
 else:
  kind='teacher'; target_id=c.execute("SELECT id FROM users WHERE role IN ('admin','teacher') ORDER BY id LIMIT 1").fetchone()[0]; ids=[target_id]
 cur=c.execute('INSERT INTO messages(sender_id,target_kind,target_id,title,body,created_at) VALUES(?,?,?,?,?,?)',(u['id'],kind,target_id,x.title,x.body,now())); notify(c,ids,x.title,x.body,'message'); c.commit(); c.close(); return {'id':cur.lastrowid}
@app.get('/api/notifications')
def notifications(u=Depends(user)):
 c=db(); out=rows(c.execute('SELECT * FROM notifications WHERE user_id=? ORDER BY created_at DESC LIMIT 100',(u['id'],))); c.close(); return out
@app.post('/api/notifications/read')
def mark_read(u=Depends(user)):
 c=db(); c.execute('UPDATE notifications SET read_at=? WHERE user_id=? AND read_at IS NULL',(now(),u['id'])); c.commit(); c.close(); return {'ok':True}
@app.get('/api/progress')
def get_progress(u=Depends(user)):
 c=db(); ids=visible_students(c,u); out=[]
 for sid in ids:
  student=dict(c.execute('SELECT id,name,grade FROM users WHERE id=?',(sid,)).fetchone()); student['entries']=rows(c.execute('SELECT * FROM progress WHERE student_id=? ORDER BY created_at',(sid,))); student['attempts']=rows(c.execute('SELECT a.auto_score,a.max_score,a.submitted_at,t.title FROM test_attempts a JOIN tests t ON t.id=a.test_id WHERE a.student_id=?',(sid,))); out.append(student)
 c.close(); return out
@app.post('/api/progress')
def add_progress(x:ProgressIn,u=Depends(staff)):
 c=db(); cur=c.execute('INSERT INTO progress(student_id,subject,score,note,created_at) VALUES(?,?,?,?,?)',(x.student_id,x.subject,x.score,x.note,now())); notify(c,targets(c,'student',x.student_id),'Progress updated',x.note or f'{x.subject}: {x.score}%','progress'); c.commit(); c.close(); return {'id':cur.lastrowid}

@app.get('/api/students/{sid}')
def student_detail(sid:int,u=Depends(user)):
 c=db(); ensure_student(c,u,sid); s=dict(c.execute('SELECT id,name,email,grade,created_at FROM users WHERE id=?',(sid,)).fetchone())
 s['parents']=rows(c.execute('SELECT u.id,u.name,u.email FROM users u JOIN parent_children pc ON pc.parent_id=u.id WHERE pc.student_id=?',(sid,)))
 s['groups']=rows(c.execute('SELECT g.id,g.name FROM groups g JOIN group_members gm ON gm.group_id=g.id WHERE gm.student_id=?',(sid,)))
 s['tests']=rows(c.execute('SELECT t.title,a.auto_score,a.max_score,a.status,a.teacher_feedback,a.submitted_at FROM test_attempts a JOIN tests t ON t.id=a.test_id WHERE a.student_id=? ORDER BY a.submitted_at DESC',(sid,)))
 s['lessons']=rows(c.execute('SELECT * FROM slots WHERE student_id=? ORDER BY start_at DESC',(sid,)))
 s['resources']=[r for r in get_resources(u) if r['target_kind']=='all' or (r['target_kind']=='student' and r['target_id']==sid) or (r['target_kind']=='group' and any(g['id']==r['target_id'] for g in s['groups']))]
 s['progress']=rows(c.execute('SELECT * FROM progress WHERE student_id=? ORDER BY created_at DESC',(sid,)))
 s['notes']=rows(c.execute('SELECT * FROM teacher_notes WHERE student_id=? ORDER BY created_at DESC',(sid,))) if u['role'] in ('admin','teacher') else []
 c.close(); s['courses']=get_courses(u); return s

@app.post('/api/students/{sid}/notes')
def add_note(sid:int,x:NoteIn,u=Depends(staff)):
 c=db(); cur=c.execute('INSERT INTO teacher_notes(student_id,note,created_at) VALUES(?,?,?)',(sid,x.note,now())); c.commit(); c.close(); return {'id':cur.lastrowid}

@app.get('/api/courses')
def get_courses(u=Depends(user)):
 c=db(); sids=visible_students(c,u); out=[]
 for course in rows(c.execute('SELECT * FROM courses ORDER BY created_at DESC')):
  assigned=[]
  for sid in sids:
   gids=[r[0] for r in c.execute('SELECT group_id FROM group_members WHERE student_id=?',(sid,))]
   ok=c.execute("SELECT 1 FROM course_assignments WHERE course_id=? AND (target_kind='all' OR (target_kind='student' AND target_id=?))",(course['id'],sid)).fetchone() or (gids and c.execute("SELECT 1 FROM course_assignments WHERE course_id=? AND target_kind='group' AND target_id IN (%s)"%(','.join('?'*len(gids))),(course['id'],*gids)).fetchone())
   if ok:assigned.append(sid)
  if u['role'] not in ('admin','teacher') and not assigned:continue
  course['lessons']=rows(c.execute('SELECT * FROM course_lessons WHERE course_id=? ORDER BY position,id',(course['id'],))); course['assigned_students']=assigned; out.append(course)
 c.close(); return out

@app.post('/api/courses')
def add_course(x:CourseIn,u=Depends(staff)):
 c=db(); cur=c.execute('INSERT INTO courses(title,description,grade,cover,created_at) VALUES(?,?,?,?,?)',(x.title,x.description,x.grade,x.cover,now())); cid=cur.lastrowid
 for i,l in enumerate(x.lessons,1): c.execute('INSERT INTO course_lessons(course_id,title,position,video_url,pdf_url,link_url,exercise,homework,locked) VALUES(?,?,?,?,?,?,?,?,?)',(cid,l.get('title','Lesson'),i,l.get('video_url'),l.get('pdf_url'),l.get('link_url'),l.get('exercise'),l.get('homework'),int(l.get('locked',False))))
 c.commit(); c.close(); return {'id':cid}

@app.post('/api/courses/{cid}/assign')
def assign_course(cid:int,x:AssignIn,u=Depends(staff)):
 c=db(); c.execute('INSERT INTO course_assignments(course_id,target_kind,target_id,assigned_at) VALUES(?,?,?,?)',(cid,x.target_kind,x.target_id,now())); ids=targets(c,x.target_kind,x.target_id); title=c.execute('SELECT title FROM courses WHERE id=?',(cid,)).fetchone(); notify(c,ids,'New course assigned',title[0] if title else 'A new course is ready','course'); c.commit(); c.close(); return {'assigned':len(ids)}

@app.post('/api/lessons/direct')
def direct_lesson(x:DirectLessonIn,u=Depends(staff)):
 c=db(); students=[]
 if x.target_kind=='student':students=[x.target_id]
 elif x.target_kind=='group':students=[r[0] for r in c.execute('SELECT student_id FROM group_members WHERE group_id=?',(x.target_id,))]
 else:students=[r[0] for r in c.execute("SELECT id FROM users WHERE role='student'")]
 ids=[]
 for sid in students:
  cur=c.execute('INSERT INTO slots(start_at,end_at,status,topic,meeting_link,student_id,created_at) VALUES(?,?,?,?,?,?,?)',(iso_utc(x.start_at),iso_utc(x.end_at),'booked',x.topic,x.meeting_link,sid,now())); ids.append(cur.lastrowid)
 notify(c,[x for sid in students for x in targets(c,'student',sid)],'New lesson scheduled',x.topic,'lesson'); c.commit(); c.close(); return {'created':len(ids)}

@app.patch('/api/tests/{tid}/attempts/{sid}')
def correct_attempt(tid:int,sid:int,x:CorrectionIn,u=Depends(staff)):
 if x.score>x.max_score: raise HTTPException(400,'Score cannot exceed max_score')
 c=db(); cur=c.execute("UPDATE test_attempts SET auto_score=?,max_score=?,status='corrected',teacher_feedback=? WHERE test_id=? AND student_id=?",(x.score,x.max_score,x.feedback,tid,sid))
 if not cur.rowcount:raise HTTPException(404,'Attempt not found')
 notify(c,targets(c,'student',sid),'Test corrected',x.feedback or f'Result: {x.score}/{x.max_score}','result'); c.commit(); c.close(); return {'ok':True}

@app.get('/api/overview')
def overview(u=Depends(user)):
 c=db(); ids=visible_students(c,u); utc=now(); today=datetime.now(timezone.utc).date().isoformat()
 if u['role'] in ('admin','teacher'):
  data={'role':'teacher','students':c.execute("SELECT COUNT(*) FROM users WHERE role='student'").fetchone()[0],'groups':c.execute('SELECT COUNT(*) FROM groups').fetchone()[0],'today_lessons':c.execute("SELECT COUNT(*) FROM slots WHERE status='booked' AND substr(start_at,1,10)=?",(today,)).fetchone()[0],'tests_to_correct':c.execute("SELECT COUNT(*) FROM test_attempts WHERE status='submitted'").fetchone()[0],'messages':c.execute('SELECT COUNT(*) FROM messages').fetchone()[0]}
 else:
  sid=ids[0] if ids else None; student=dict(c.execute('SELECT id,name,grade FROM users WHERE id=?',(sid,)).fetchone()) if sid else None
  nxt=dict(c.execute("SELECT * FROM slots WHERE student_id=? AND status='booked' AND start_at>=? ORDER BY start_at LIMIT 1",(sid,utc)).fetchone() or {}) if sid else {}
  latest=dict(c.execute('SELECT t.title,a.auto_score,a.max_score,a.teacher_feedback FROM test_attempts a JOIN tests t ON t.id=a.test_id WHERE a.student_id=? ORDER BY a.submitted_at DESC LIMIT 1',(sid,)).fetchone() or {}) if sid else {}
  note=c.execute('SELECT note FROM teacher_notes WHERE student_id=? ORDER BY created_at DESC LIMIT 1',(sid,)).fetchone() if sid else None
  data={'role':u['role'],'student':student,'next_lesson':nxt,'latest_test':latest,'teacher_note':note[0] if note else 'No teacher note yet.'}
 c.close(); return data

@app.get('/api/dashboard')
def dashboard(u=Depends(user)):
 c=db(); ids=visible_students(c,u); q=','.join('?'*len(ids)) or 'NULL'; today=now(); data={'students':len(ids),'available_slots':c.execute("SELECT COUNT(*) FROM slots WHERE status='available' AND start_at>=?",(today,)).fetchone()[0],'upcoming_lessons':c.execute(f"SELECT COUNT(*) FROM slots WHERE status='booked' AND start_at>=? AND student_id IN ({q})",(today,*ids)).fetchone()[0] if ids else 0,'resources':len(get_resources(u)),'messages':len(get_messages(u)),'unread':c.execute('SELECT COUNT(*) FROM notifications WHERE user_id=? AND read_at IS NULL',(u['id'],)).fetchone()[0]}
 c.close(); return data

@app.get('/api/badges')
def badges(u=Depends(user)):
 c=db(); data={'unread':c.execute('SELECT COUNT(*) FROM notifications WHERE user_id=? AND read_at IS NULL',(u['id'],)).fetchone()[0],'todo':c.execute("SELECT COUNT(*) FROM test_attempts WHERE status='submitted'").fetchone()[0] if u['role'] in ('admin','teacher') else 0}
 c.close(); return data
