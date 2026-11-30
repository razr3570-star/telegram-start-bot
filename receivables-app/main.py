import os, csv, io, secrets, hashlib, hmac
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from typing import Optional
from fastapi import FastAPI, Request, HTTPException, Depends
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware
from sqlalchemy import create_engine, String, Integer, Numeric, Date, DateTime, ForeignKey, Text, UniqueConstraint, func, select
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker, Session

DATABASE_URL=os.environ.get("DATABASE_URL","")
if not DATABASE_URL: raise RuntimeError("DATABASE_URL is required")
if DATABASE_URL.startswith("postgresql://"): DATABASE_URL=DATABASE_URL.replace("postgresql://","postgresql+psycopg://",1)
SECRET_KEY=os.environ.get("SECRET_KEY")
if not SECRET_KEY: raise RuntimeError("SECRET_KEY is required")
engine=create_engine(DATABASE_URL,pool_pre_ping=True,pool_recycle=300)
SessionLocal=sessionmaker(bind=engine,autoflush=False,expire_on_commit=False)
class Base(DeclarativeBase): pass
class Workspace(Base):
    __tablename__="workspaces"
    id:Mapped[int]=mapped_column(Integer,primary_key=True)
    name:Mapped[str]=mapped_column(String(160))
    created_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),default=lambda:datetime.now(timezone.utc))
class User(Base):
    __tablename__="users"
    id:Mapped[int]=mapped_column(Integer,primary_key=True)
    workspace_id:Mapped[int]=mapped_column(ForeignKey("workspaces.id"),index=True)
    email:Mapped[str]=mapped_column(String(254),unique=True,index=True)
    full_name:Mapped[str]=mapped_column(String(120))
    password_hash:Mapped[str]=mapped_column(String(256))
    role:Mapped[str]=mapped_column(String(20),default="owner")
    created_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),default=lambda:datetime.now(timezone.utc))
class Invoice(Base):
    __tablename__="invoices"
    __table_args__=(UniqueConstraint("workspace_id","invoice_number",name="uq_workspace_invoice"),)
    id:Mapped[int]=mapped_column(Integer,primary_key=True)
    workspace_id:Mapped[int]=mapped_column(ForeignKey("workspaces.id"),index=True)
    invoice_number:Mapped[str]=mapped_column(String(80))
    buyer_name:Mapped[str]=mapped_column(String(180))
    amount:Mapped[Decimal]=mapped_column(Numeric(14,2))
    due_date:Mapped[date]=mapped_column(Date,index=True)
    blocker:Mapped[str]=mapped_column(String(80),default="Unclassified")
    status:Mapped[str]=mapped_column(String(40),default="Open")
    notes:Mapped[str]=mapped_column(Text,default="")
    owner:Mapped[str]=mapped_column(String(120),default="")
    created_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),default=lambda:datetime.now(timezone.utc))
    updated_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),default=lambda:datetime.now(timezone.utc),onupdate=lambda:datetime.now(timezone.utc))
class Activity(Base):
    __tablename__="activities"
    id:Mapped[int]=mapped_column(Integer,primary_key=True)
    workspace_id:Mapped[int]=mapped_column(ForeignKey("workspaces.id"),index=True)
    invoice_id:Mapped[int]=mapped_column(ForeignKey("invoices.id"),nullable=True)
    user_id:Mapped[int]=mapped_column(ForeignKey("users.id"))
    event:Mapped[str]=mapped_column(String(80))
    detail:Mapped[str]=mapped_column(Text,default="")
    created_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),default=lambda:datetime.now(timezone.utc))
Base.metadata.create_all(engine)
app=FastAPI(title="Receivables Resolution Desk",docs_url=None,redoc_url=None)
app.add_middleware(SessionMiddleware,secret_key=SECRET_KEY,session_cookie="rrd_session",max_age=60*60*12,same_site="lax",https_only=True)
app.mount("/static",StaticFiles(directory="static"),name="static")
@app.middleware("http")
async def security_and_csrf(request:Request,call_next):
    if request.method in {"POST","PUT","PATCH","DELETE"}:
        cookie=request.cookies.get("rrd_csrf","")
        header=request.headers.get("x-csrf-token","")
        if not cookie or not header or not hmac.compare_digest(cookie,header):
            return JSONResponse({"detail":"Security token expired. Refresh and try again."},status_code=403)
    response=await call_next(request)
    response.headers["X-Content-Type-Options"]="nosniff"
    response.headers["Referrer-Policy"]="strict-origin-when-cross-origin"
    response.headers["X-Frame-Options"]="DENY"
    response.headers["Permissions-Policy"]="camera=(), microphone=(), geolocation=()"
    response.headers["Cache-Control"]="no-store"
    return response
def db_session():
    db=SessionLocal()
    try: yield db
    finally: db.close()
def hash_password(password:str)->str:
    salt=secrets.token_bytes(16)
    derived=hashlib.scrypt(password.encode(),salt=salt,n=2**14,r=8,p=1,dklen=32)
    return "scrypt$"+salt.hex()+"$"+derived.hex()
def verify_password(password:str,stored:str)->bool:
    try:
        algo,salt_hex,digest=stored.split("$")
        if algo!="scrypt": return False
        check=hashlib.scrypt(password.encode(),salt=bytes.fromhex(salt_hex),n=2**14,r=8,p=1,dklen=32)
        return hmac.compare_digest(check.hex(),digest)
    except Exception: return False
def current_user(request:Request,db:Session=Depends(db_session))->User:
    uid=request.session.get("uid")
    if not uid: raise HTTPException(401,"Please sign in to continue.")
    user=db.get(User,int(uid))
    if not user: request.session.clear(); raise HTTPException(401,"Session expired. Please sign in again.")
    return user
def log(db,user,invoice,event,detail=""):
    db.add(Activity(workspace_id=user.workspace_id,invoice_id=invoice.id if invoice else None,user_id=user.id,event=event,detail=detail[:1500]))
def suggest_blocker(text:str)->str:
    t=(text or "").lower()
    rules=[(("pod","proof of delivery","delivery proof"),"Missing POD"),(("grn","goods receipt","receipt note"),"Missing GRN"),(("purchase order","po mismatch","po number"),"PO mismatch"),(("quality","damaged","rejected"),"Quality dispute"),(("short payment","deduction","underpaid"),"Short payment"),(("approval","approved","buyer review"),"Buyer approval"),(("gst","tax mismatch","invoice mismatch"),"Invoice mismatch"),(("allocated","allocation","unidentified payment"),"Payment allocation")]
    for words,label in rules:
        if any(w in t for w in words): return label
    return "Unclassified"
def invoice_json(i):
    today=date.today()
    return {"id":i.id,"invoice_number":i.invoice_number,"buyer_name":i.buyer_name,"amount":float(i.amount),"due_date":i.due_date.isoformat(),"days_overdue":max(0,(today-i.due_date).days),"blocker":i.blocker,"status":i.status,"notes":i.notes,"owner":i.owner}
@app.get("/",response_class=HTMLResponse)
def home(): return open("static/index.html",encoding="utf-8").read()
@app.get("/health")
def health(db:Session=Depends(db_session)):
    db.execute(select(1))
    return {"status":"ok","database":"connected"}
@app.get("/api/csrf")
def csrf(request:Request):
    token=request.cookies.get("rrd_csrf")
    if not token: token=secrets.token_urlsafe(32)
    response=JSONResponse({"csrf":token})
    response.set_cookie("rrd_csrf",token,secure=True,httponly=False,samesite="lax",max_age=3600)
    return response
@app.post("/api/register")
def register(payload:dict,request:Request,db:Session=Depends(db_session)):
    name=str(payload.get("name","")).strip()[:120]
    email=str(payload.get("email","")).strip().lower()
    password=str(payload.get("password",""))
    workspace=str(payload.get("workspace","")).strip()[:160] or (name+" workspace")
    if len(name)<2 or "@" not in email or len(email)>254: raise HTTPException(400,"Enter a valid name and email.")
    if len(password)<12: raise HTTPException(400,"Use a password with at least 12 characters.")
    if db.scalar(select(User).where(User.email==email)): raise HTTPException(409,"An account with this email already exists.")
    w=Workspace(name=workspace); db.add(w); db.flush()
    u=User(workspace_id=w.id,email=email,full_name=name,password_hash=hash_password(password),role="owner")
    db.add(u); db.flush(); log(db,u,None,"workspace_created","New workspace created")
    db.commit(); request.session.clear(); request.session["uid"]=u.id
    return {"ok":True,"user":{"name":u.full_name,"email":u.email,"workspace":w.name}}
@app.post("/api/login")
def login(payload:dict,request:Request,db:Session=Depends(db_session)):
    email=str(payload.get("email","")).strip().lower(); password=str(payload.get("password",""))
    u=db.scalar(select(User).where(User.email==email))
    if not u or not verify_password(password,u.password_hash): raise HTTPException(401,"Email or password is incorrect.")
    request.session.clear(); request.session["uid"]=u.id
    log(db,u,None,"signed_in","Successful sign-in"); db.commit()
    return {"ok":True,"user":{"name":u.full_name,"email":u.email}}
@app.post("/api/logout")
def logout(request:Request,db:Session=Depends(db_session),u:User=Depends(current_user)):
    log(db,u,None,"signed_out","Signed out"); db.commit(); request.session.clear(); return {"ok":True}
@app.get("/api/me")
def me(u:User=Depends(current_user),db:Session=Depends(db_session)):
    w=db.get(Workspace,u.workspace_id)
    return {"name":u.full_name,"email":u.email,"workspace":w.name if w else "Workspace","role":u.role}
@app.get("/api/dashboard")
def dashboard(u:User=Depends(current_user),db:Session=Depends(db_session)):
    base=Invoice.workspace_id==u.workspace_id
    today=date.today()
    open_filter=func.lower(Invoice.status).notin_(["paid","closed"])
    count,total=db.execute(select(func.count(Invoice.id),func.coalesce(func.sum(Invoice.amount),0)).where(base,open_filter)).one()
    overdue_count,overdue_total=db.execute(select(func.count(Invoice.id),func.coalesce(func.sum(Invoice.amount),0)).where(base,Invoice.due_date<today,open_filter)).one()
    blocker_rows=db.execute(select(Invoice.blocker,func.count(Invoice.id)).where(base,open_filter,Invoice.blocker.notin_(["Unclassified","No blocker logged"])).group_by(Invoice.blocker)).all()
    blockers=[{"name":name,"count":amount} for name,amount in blocker_rows]
    blockers.sort(key=lambda x:-x["count"])
    items=list(db.scalars(select(Invoice).where(base).order_by(Invoice.due_date.asc()).limit(12)))
    return {"count":count,"total":float(total),"overdue_count":overdue_count,"overdue_total":float(overdue_total),"blocker_count":sum(x["count"] for x in blockers),"blockers":blockers,"invoices":[invoice_json(i) for i in items]}
@app.get("/api/invoices")
def list_invoices(q:str="",status:str="",u:User=Depends(current_user),db:Session=Depends(db_session)):
    stmt=select(Invoice).where(Invoice.workspace_id==u.workspace_id)
    if q: stmt=stmt.where((Invoice.invoice_number.ilike(f"%{q[:80]}%"))|(Invoice.buyer_name.ilike(f"%{q[:120]}%"))|(Invoice.blocker.ilike(f"%{q[:80]}%")))
    if status: stmt=stmt.where(Invoice.status==status[:40])
    return {"invoices":[invoice_json(i) for i in db.scalars(stmt.order_by(Invoice.due_date.asc()).limit(500))]}
@app.post("/api/invoices")
def create_invoice(p:dict,u:User=Depends(current_user),db:Session=Depends(db_session)):
    try:
        no=str(p.get("invoice_number","")).strip()[:80]; buyer=str(p.get("buyer_name","")).strip()[:180]; amount=Decimal(str(p.get("amount","0"))); due=date.fromisoformat(str(p.get("due_date","")))
    except (ValueError,InvalidOperation): raise HTTPException(400,"Check invoice number, amount and due date.")
    if not no or not buyer or amount<=0 or amount>Decimal("999999999999"): raise HTTPException(400,"Invoice number, buyer and a positive amount are required.")
    notes=str(p.get("notes",""))[:3000]
    blocker=str(p.get("blocker","")).strip()[:80]
    if not blocker or blocker=="Unclassified": blocker=suggest_blocker(notes)
    status=str(p.get("status","Open")).strip()[:40] or "Open"
    if status not in {"Open","In review","Needs evidence","Needs action","Follow-up ready","Paid","Closed"}: raise HTTPException(400,"Choose a valid invoice status.")
    i=Invoice(workspace_id=u.workspace_id,invoice_number=no,buyer_name=buyer,amount=amount,due_date=due,blocker=blocker,status=status,notes=notes,owner=str(p.get("owner",""))[:120])
    db.add(i)
    try: db.flush()
    except Exception: db.rollback(); raise HTTPException(409,"That invoice number already exists in this workspace.")
    log(db,u,i,"invoice_created","Invoice added to register"); db.commit(); return invoice_json(i)
@app.patch("/api/invoices/{invoice_id}")
def update_invoice(invoice_id:int,p:dict,u:User=Depends(current_user),db:Session=Depends(db_session)):
    i=db.scalar(select(Invoice).where(Invoice.id==invoice_id,Invoice.workspace_id==u.workspace_id))
    if not i: raise HTTPException(404,"Invoice not found.")
    for key,limit in [("blocker",80),("status",40),("notes",3000),("owner",120)]:
        if key in p: setattr(i,key,str(p[key])[:limit])
    if "blocker" not in p and "notes" in p and i.blocker=="Unclassified": i.blocker=suggest_blocker(i.notes)
    log(db,u,i,"invoice_updated","Updated: "+", ".join(k for k in p if k in {"blocker","status","notes","owner"})); db.commit(); return invoice_json(i)
@app.post("/api/invoices/import")
def import_csv(p:dict,u:User=Depends(current_user),db:Session=Depends(db_session)):
    raw=str(p.get("csv","")).lstrip("\ufeff")
    if len(raw)>1_000_000: raise HTTPException(413,"CSV must be smaller than 1 MB.")
    try: reader=csv.DictReader(io.StringIO(raw)); headers={h.strip().lower() for h in (reader.fieldnames or [])}
    except Exception: raise HTTPException(400,"Could not read CSV.")
    if not {"invoice_number","buyer_name","amount","due_date"}.issubset(headers): raise HTTPException(400,"Required columns: invoice_number, buyer_name, amount, due_date. Optional: blocker, status, notes, owner.")
    added=0; skipped=0; seen=set()
    for row in reader:
        try:
            r={str(k).strip().lower():v for k,v in row.items() if k}
            no=str(r.get("invoice_number","")).strip()[:80]; buyer=str(r.get("buyer_name","")).strip()[:180]; amount=Decimal(str(r.get("amount",""))); due=date.fromisoformat(str(r.get("due_date","")).strip())
            if not no or not buyer or amount<=0: raise ValueError()
            exists=db.scalar(select(Invoice.id).where(Invoice.workspace_id==u.workspace_id,Invoice.invoice_number==no))
            if exists or no in seen: skipped+=1; continue
            seen.add(no)
            notes=str(r.get("notes",""))[:3000]
            blocker=str(r.get("blocker","")).strip()[:80] or suggest_blocker(notes)
            db.add(Invoice(workspace_id=u.workspace_id,invoice_number=no,buyer_name=buyer,amount=amount,due_date=due,blocker=blocker,status=str(r.get("status","Open"))[:40],notes=notes,owner=str(r.get("owner",""))[:120])); added+=1
        except Exception: skipped+=1
    log(db,u,None,"csv_import",f"Imported {added}; skipped {skipped}")
    db.commit(); return {"added":added,"skipped":skipped}
@app.post("/api/invoices/{invoice_id}/activity")
def add_activity(invoice_id:int,p:dict,u:User=Depends(current_user),db:Session=Depends(db_session)):
    i=db.scalar(select(Invoice).where(Invoice.id==invoice_id,Invoice.workspace_id==u.workspace_id))
    if not i: raise HTTPException(404,"Invoice not found.")
    detail=str(p.get("detail","")).strip()
    if len(detail)<3: raise HTTPException(400,"Add a short activity note.")
    log(db,u,i,"note_added",detail); db.commit(); return {"ok":True}
@app.get("/api/activity")
def activity(u:User=Depends(current_user),db:Session=Depends(db_session)):
    rows=db.scalars(select(Activity).where(Activity.workspace_id==u.workspace_id).order_by(Activity.created_at.desc()).limit(100))
    return {"activity":[{"event":a.event,"detail":a.detail,"created_at":a.created_at.isoformat(),"invoice_id":a.invoice_id} for a in rows]}
