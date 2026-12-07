import os, csv, io, secrets, hashlib, hmac, uuid, mimetypes, socket, re, base64, struct, time, ssl, smtplib, json, urllib.request, urllib.error
from email.message import EmailMessage
from urllib.parse import quote
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from typing import Optional
from fastapi import FastAPI, Request, HTTPException, Depends, UploadFile, File
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware
from sqlalchemy import create_engine, String, Integer, BigInteger, Boolean, Numeric, Date, DateTime, ForeignKey, Text, UniqueConstraint, func, select, inspect, text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker, Session
import boto3
from botocore.config import Config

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
    mfa_secret:Mapped[Optional[str]]=mapped_column(String(64),nullable=True)
    mfa_pending_secret:Mapped[Optional[str]]=mapped_column(String(64),nullable=True)
    mfa_recovery_hashes:Mapped[Optional[str]]=mapped_column(Text,nullable=True)
    mfa_enabled:Mapped[bool]=mapped_column(Boolean,default=False,nullable=False)
    session_version:Mapped[int]=mapped_column(Integer,default=0,nullable=False)
    email_verified:Mapped[bool]=mapped_column(Boolean,default=True,nullable=False)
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

class Payment(Base):
    __tablename__="payments"
    id:Mapped[int]=mapped_column(Integer,primary_key=True)
    workspace_id:Mapped[int]=mapped_column(ForeignKey("workspaces.id"),index=True)
    invoice_id:Mapped[int]=mapped_column(ForeignKey("invoices.id"),index=True)
    amount:Mapped[Decimal]=mapped_column(Numeric(14,2))
    paid_on:Mapped[date]=mapped_column(Date)
    reference:Mapped[str]=mapped_column(String(160),default="")
    method:Mapped[str]=mapped_column(String(40),default="Bank transfer")
    notes:Mapped[str]=mapped_column(Text,default="")
    created_by:Mapped[int]=mapped_column(ForeignKey("users.id"))
    created_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),default=lambda:datetime.now(timezone.utc))
class Task(Base):
    __tablename__="tasks"
    id:Mapped[int]=mapped_column(Integer,primary_key=True)
    workspace_id:Mapped[int]=mapped_column(ForeignKey("workspaces.id"),index=True)
    invoice_id:Mapped[Optional[int]]=mapped_column(ForeignKey("invoices.id"),nullable=True,index=True)
    title:Mapped[str]=mapped_column(String(180))
    detail:Mapped[str]=mapped_column(Text,default="")
    owner:Mapped[str]=mapped_column(String(120),default="")
    due_date:Mapped[date]=mapped_column(Date,index=True)
    status:Mapped[str]=mapped_column(String(20),default="Open")
    priority:Mapped[str]=mapped_column(String(20),default="Normal")
    created_by:Mapped[int]=mapped_column(ForeignKey("users.id"))
    created_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),default=lambda:datetime.now(timezone.utc))

class Document(Base):
    __tablename__="documents"
    id:Mapped[int]=mapped_column(Integer,primary_key=True)
    workspace_id:Mapped[int]=mapped_column(ForeignKey("workspaces.id"),index=True)
    invoice_id:Mapped[int]=mapped_column(ForeignKey("invoices.id"),index=True)
    uploaded_by:Mapped[int]=mapped_column(ForeignKey("users.id"))
    object_key:Mapped[str]=mapped_column(String(500),unique=True)
    filename:Mapped[str]=mapped_column(String(255))
    content_type:Mapped[str]=mapped_column(String(120))
    size_bytes:Mapped[int]=mapped_column(BigInteger)
    scan_status:Mapped[str]=mapped_column(String(30),default="pending")
    created_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),default=lambda:datetime.now(timezone.utc))

class TeamInvitation(Base):
    __tablename__="team_invitations"
    id:Mapped[int]=mapped_column(Integer,primary_key=True)
    workspace_id:Mapped[int]=mapped_column(ForeignKey("workspaces.id"),index=True)
    email:Mapped[str]=mapped_column(String(254),index=True)
    role:Mapped[str]=mapped_column(String(20),default="member")
    token_hash:Mapped[str]=mapped_column(String(64),unique=True,index=True)
    expires_at:Mapped[datetime]=mapped_column(DateTime(timezone=True))
    created_by:Mapped[int]=mapped_column(ForeignKey("users.id"))
    accepted_at:Mapped[Optional[datetime]]=mapped_column(DateTime(timezone=True),nullable=True)
    created_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),default=lambda:datetime.now(timezone.utc))
class LoginAttempt(Base):
    __tablename__="login_attempts"
    id:Mapped[int]=mapped_column(Integer,primary_key=True)
    subject_hash:Mapped[str]=mapped_column(String(64),index=True)
    attempted_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),index=True,default=lambda:datetime.now(timezone.utc))

class PasswordResetToken(Base):
    __tablename__="password_reset_tokens"
    id:Mapped[int]=mapped_column(Integer,primary_key=True)
    user_id:Mapped[int]=mapped_column(ForeignKey("users.id"),index=True)
    token_hash:Mapped[str]=mapped_column(String(64),unique=True,index=True)
    expires_at:Mapped[datetime]=mapped_column(DateTime(timezone=True))
    used_at:Mapped[Optional[datetime]]=mapped_column(DateTime(timezone=True),nullable=True)
    created_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),default=lambda:datetime.now(timezone.utc))

class EmailVerificationToken(Base):
    __tablename__="email_verification_tokens"
    id:Mapped[int]=mapped_column(Integer,primary_key=True)
    user_id:Mapped[int]=mapped_column(ForeignKey("users.id"),index=True)
    token_hash:Mapped[str]=mapped_column(String(64),unique=True,index=True)
    expires_at:Mapped[datetime]=mapped_column(DateTime(timezone=True))
    used_at:Mapped[Optional[datetime]]=mapped_column(DateTime(timezone=True),nullable=True)
    created_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),default=lambda:datetime.now(timezone.utc))

Base.metadata.create_all(engine)
# Safe additive migration for existing production databases.
with engine.begin() as conn:
    user_columns={c["name"] for c in inspect(conn).get_columns("users")}
    additions={"mfa_secret":"VARCHAR(64)","mfa_pending_secret":"VARCHAR(64)","mfa_recovery_hashes":"TEXT","mfa_enabled":"BOOLEAN NOT NULL DEFAULT FALSE","session_version":"INTEGER NOT NULL DEFAULT 0","email_verified":"BOOLEAN NOT NULL DEFAULT TRUE"}
    for column,ddl in additions.items():
        if column not in user_columns:
            conn.execute(text(f"ALTER TABLE users ADD COLUMN {column} {ddl}"))
    if conn.dialect.name=="postgresql":
        conn.execute(text("ALTER TABLE documents ALTER COLUMN size_bytes TYPE BIGINT"))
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
    response.headers["Content-Security-Policy"]="default-src 'self'; script-src 'self' 'wasm-unsafe-eval' https://cdnjs.cloudflare.com https://cdn.jsdelivr.net; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; font-src 'self' https://fonts.gstatic.com; connect-src 'self' https://cdnjs.cloudflare.com https://cdn.jsdelivr.net https://*.storage.c-5.ap-southeast-1.aws.neon.tech; worker-src 'self' blob: https://cdnjs.cloudflare.com; img-src 'self' data: blob:; object-src 'none'; base-uri 'self'; frame-ancestors 'none'"
    response.headers["Permissions-Policy"]="camera=(), microphone=(), geolocation=()"
    response.headers["Cache-Control"]="no-store"
    return response
def db_session():
    db=SessionLocal()
    try: yield db
    finally: db.close()
def valid_email(value:str)->bool:
    return bool(re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+",value or ""))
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

def totp_code(secret:str,at_time:Optional[float]=None)->str:
    """RFC 6238 TOTP using SHA-1, six digits and a 30-second time step."""
    padded=secret.upper()+"="*((8-len(secret)%8)%8)
    key=base64.b32decode(padded,casefold=True)
    counter=int((time.time() if at_time is None else at_time)//30)
    digest=hmac.new(key,struct.pack(">Q",counter),hashlib.sha1).digest()
    offset=digest[-1]&0x0f
    number=(struct.unpack(">I",digest[offset:offset+4])[0]&0x7fffffff)%1_000_000
    return f"{number:06d}"

def verify_totp(secret:str,code:str)->bool:
    if not secret or not re.fullmatch(r"\d{6}",str(code or "")): return False
    now=time.time()
    return any(hmac.compare_digest(totp_code(secret,now+step*30),str(code)) for step in (-1,0,1))

def consume_mfa_recovery_code(user:User,code:str)->bool:
    if not code or not user.mfa_recovery_hashes: return False
    try: hashes=json.loads(user.mfa_recovery_hashes)
    except Exception: return False
    digest=hashlib.sha256(str(code).strip().upper().encode("utf-8")).hexdigest()
    if digest not in hashes: return False
    hashes.remove(digest)
    user.mfa_recovery_hashes=json.dumps(hashes)
    return True

def email_delivery_configured()->bool:
    return bool(os.environ.get("SMTP_HOST") and os.environ.get("SMTP_FROM_EMAIL"))

def send_transactional_email(to_email:str,subject:str,body:str)->None:
    if not email_delivery_configured():
        raise RuntimeError("SMTP_HOST and SMTP_FROM_EMAIL are required for email delivery.")
    message=EmailMessage()
    message["From"]=os.environ["SMTP_FROM_EMAIL"]
    message["To"]=to_email
    message["Subject"]=subject
    message.set_content(body)
    host=os.environ["SMTP_HOST"]
    port=int(os.environ.get("SMTP_PORT","587"))
    if os.environ.get("SMTP_USE_SSL","false").lower()=="true":
        server=smtplib.SMTP_SSL(host,port,timeout=20,context=ssl.create_default_context())
    else:
        server=smtplib.SMTP(host,port,timeout=20)
    try:
        if os.environ.get("SMTP_USE_STARTTLS","true").lower()=="true" and os.environ.get("SMTP_USE_SSL","false").lower()!="true":
            server.starttls(context=ssl.create_default_context())
        username=os.environ.get("SMTP_USERNAME","")
        if username: server.login(username,os.environ.get("SMTP_PASSWORD",""))
        server.send_message(message)
    finally:
        server.quit()

def utc_datetime(value:datetime)->datetime:
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)
def email_verification_required()->bool:
    return os.environ.get("REQUIRE_EMAIL_VERIFICATION","true").lower() not in {"0","false","no","off"}
def prepare_email_verification(user:User,request:Request,db:Session):
    raw=secrets.token_urlsafe(40)
    now=datetime.now(timezone.utc)
    row=EmailVerificationToken(user_id=user.id,token_hash=hashlib.sha256(raw.encode()).hexdigest(),expires_at=now+timedelta(hours=24))
    db.add(row)
    base=os.environ.get("PUBLIC_APP_URL",str(request.base_url).rstrip("/")).rstrip("/")
    return row,base+"/?verify="+raw
def current_user(request:Request,db:Session=Depends(db_session))->User:
    uid=request.session.get("uid")
    if not uid: raise HTTPException(401,"Please sign in to continue.")
    user=db.get(User,int(uid))
    if not user: request.session.clear(); raise HTTPException(401,"Session expired. Please sign in again.")
    if int(request.session.get("sv",0))!=int(user.session_version or 0):
        request.session.clear()
        raise HTTPException(401,"Your session was revoked. Please sign in again.")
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
@app.api_route("/",methods=["GET","HEAD"],response_class=HTMLResponse)
def home(): return open("static/index.html",encoding="utf-8").read()
@app.get("/health")
def health(db:Session=Depends(db_session)):
    db.execute(select(1))
    storage_ready=bool(STORAGE_ENDPOINT and STORAGE_BUCKET and os.environ.get("NEON_STORAGE_ACCESS_KEY") and os.environ.get("NEON_STORAGE_SECRET_KEY"))
    scanner_ready=False
    scanner_host=os.environ.get("CLAMD_HOST","")
    if scanner_host:
        try:
            import clamd
            scanner_ready=bool(clamd.ClamdNetworkSocket(host=scanner_host,port=int(os.environ.get("CLAMD_PORT","3310")),timeout=3).ping())
        except Exception:
            scanner_ready=False
    ai_ready=bool(os.environ.get("OPENAI_API_KEY") or (os.environ.get("NEON_AI_GATEWAY_TOKEN") and os.environ.get("NEON_AI_GATEWAY_BASE_URL")))
    return {"status":"ok" if storage_ready and scanner_ready else "degraded","database":"connected","private_storage_configured":storage_ready,"malware_scanner_configured":scanner_ready,"email_delivery_configured":email_delivery_configured(),"email_verification_required":email_verification_required(),"ai_analysis_configured":ai_ready,"automated_backups_configured":False,"customer_readiness":"not_certified"}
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
    if len(name)<2 or len(email)>254 or not valid_email(email): raise HTTPException(400,"Enter a valid name and email.")
    if len(password)<12 or len(password)>128: raise HTTPException(400,"Use a password between 12 and 128 characters.")
    if db.scalar(select(User).where(User.email==email)): raise HTTPException(409,"An account with this email already exists.")
    verify_email=email_verification_required()
    if verify_email and not email_delivery_configured():
        raise HTTPException(503,"Email verification is required for new workspaces, but SMTP is not configured. Connect a verified sender before accepting new registrations.")
    w=Workspace(name=workspace); db.add(w); db.flush()
    u=User(workspace_id=w.id,email=email,full_name=name,password_hash=hash_password(password),role="owner",email_verified=not verify_email)
    db.add(u); db.flush(); log(db,u,None,"workspace_created","New workspace created")
    verification=None
    if verify_email: verification=prepare_email_verification(u,request,db)
    db.commit()
    if verify_email:
        try:
            send_transactional_email(email,"Verify your Receivables Resolution Desk email address",f"Welcome to Receivables Resolution Desk. Verify your email within 24 hours to activate your workspace.\n\n{verification[1]}\n\nIf you did not create this account, ignore this email.")
        except Exception:
            verification[0].used_at=datetime.now(timezone.utc); db.commit()
            raise HTTPException(503,"Your workspace was created but verification email could not be delivered. Fix SMTP and request a new verification email.")
        return {"ok":True,"verification_required":True,"message":"Workspace created. Check your inbox for the 24-hour email verification link before signing in."}
    request.session.clear(); request.session["uid"]=u.id; request.session["sv"]=u.session_version
    return {"ok":True,"user":{"name":u.full_name,"email":u.email,"workspace":w.name}}
@app.post("/api/login")
def login(payload:dict,request:Request,db:Session=Depends(db_session)):
    email=str(payload.get("email","")).strip().lower()[:254]; password=str(payload.get("password",""))
    if len(password)>128: raise HTTPException(400,"Password must be 128 characters or fewer.")
    ip=request.client.host if request.client else "unknown"
    subject_hash=hashlib.sha256((ip+":"+email).encode("utf-8")).hexdigest()
    now=datetime.now(timezone.utc); cutoff=now-timedelta(minutes=15)
    db.query(LoginAttempt).filter(LoginAttempt.attempted_at<cutoff).delete(synchronize_session=False)
    attempts=db.scalar(select(func.count(LoginAttempt.id)).where(LoginAttempt.subject_hash==subject_hash,LoginAttempt.attempted_at>=cutoff)) or 0
    if attempts>=10:
        db.commit()
        raise HTTPException(429,"Too many sign-in attempts. Try again in 15 minutes.")
    u=db.scalar(select(User).where(User.email==email))
    if not u or not verify_password(password,u.password_hash):
        db.add(LoginAttempt(subject_hash=subject_hash,attempted_at=now)); db.commit()
        raise HTTPException(401,"Email or password is incorrect.")
    if not u.email_verified:
        raise HTTPException(403,"Please verify your email address before signing in. Use the resend verification email option.")
    if u.mfa_enabled:
        supplied_code=str(payload.get("totp","")).strip()
        if not verify_totp(u.mfa_secret or "",supplied_code) and not consume_mfa_recovery_code(u,supplied_code):
            db.add(LoginAttempt(subject_hash=subject_hash,attempted_at=now)); db.commit()
            raise HTTPException(401,"Enter a valid authenticator code or an unused recovery code.")
    db.query(LoginAttempt).filter(LoginAttempt.subject_hash==subject_hash).delete(synchronize_session=False)
    request.session.clear(); request.session["uid"]=u.id; request.session["sv"]=u.session_version
    log(db,u,None,"signed_in","Successful sign-in"); db.commit()
    return {"ok":True,"user":{"name":u.full_name,"email":u.email}}
@app.post("/api/auth/email-verification/confirm")
def email_verification_confirm(p:dict,db:Session=Depends(db_session)):
    raw=str(p.get("token",""))
    token_hash=hashlib.sha256(raw.encode()).hexdigest()
    row=db.scalar(select(EmailVerificationToken).where(EmailVerificationToken.token_hash==token_hash,EmailVerificationToken.used_at.is_(None)))
    now=datetime.now(timezone.utc)
    if not row or utc_datetime(row.expires_at)<now: raise HTTPException(400,"This verification link is invalid or expired. Request a new one.")
    user=db.get(User,row.user_id)
    if not user: raise HTTPException(400,"This verification link is invalid or expired. Request a new one.")
    user.email_verified=True
    for other in db.scalars(select(EmailVerificationToken).where(EmailVerificationToken.user_id==user.id,EmailVerificationToken.used_at.is_(None))):
        other.used_at=now
    db.add(Activity(workspace_id=user.workspace_id,invoice_id=None,user_id=user.id,event="email_verified",detail="Email address verified"))
    db.commit()
    return {"ok":True,"message":"Email verified successfully. You can now sign in."}

@app.post("/api/auth/email-verification/resend")
def email_verification_resend(p:dict,request:Request,db:Session=Depends(db_session)):
    email=str(p.get("email","")).strip().lower()[:254]
    if not valid_email(email): raise HTTPException(400,"Enter a valid business email address.")
    if not email_delivery_configured(): raise HTTPException(503,"Email delivery is not configured. Connect SMTP before resending verification.")
    ip=request.client.host if request.client else "unknown"
    subject_hash=hashlib.sha256(("email-verify:"+ip+":"+email).encode("utf-8")).hexdigest()
    now=datetime.now(timezone.utc); cutoff=now-timedelta(hours=1)
    attempts=db.scalar(select(func.count(LoginAttempt.id)).where(LoginAttempt.subject_hash==subject_hash,LoginAttempt.attempted_at>=cutoff)) or 0
    if attempts>=3: raise HTTPException(429,"Too many verification requests. Try again later.")
    db.add(LoginAttempt(subject_hash=subject_hash,attempted_at=now))
    user=db.scalar(select(User).where(User.email==email))
    if user and not user.email_verified:
        for old in db.scalars(select(EmailVerificationToken).where(EmailVerificationToken.user_id==user.id,EmailVerificationToken.used_at.is_(None))):
            old.used_at=now
        row,link=prepare_email_verification(user,request,db)
        db.commit()
        try: send_transactional_email(email,"Verify your Receivables Resolution Desk email address",f"Use this link within 24 hours to verify your email address.\n\n{link}\n\nIf you did not request this, ignore this email.")
        except Exception:
            row.used_at=now; db.commit()
            raise HTTPException(503,"Verification email could not be delivered. Check the SMTP configuration.")
    else:
        db.commit()
    return {"ok":True,"message":"If the address belongs to an unverified account, a new verification link has been sent."}

@app.post("/api/auth/password-reset/request")
def password_reset_request(p:dict,request:Request,db:Session=Depends(db_session)):
    email=str(p.get("email","")).strip().lower()[:254]
    if not valid_email(email): raise HTTPException(400,"Enter a valid business email address.")
    if not email_delivery_configured():
        raise HTTPException(503,"Account recovery email is not configured yet. The workspace administrator must connect SMTP email delivery.")
    ip=request.client.host if request.client else "unknown"
    subject_hash=hashlib.sha256(("password-reset:"+ip+":"+email).encode("utf-8")).hexdigest()
    now=datetime.now(timezone.utc); cutoff=now-timedelta(hours=1)
    db.query(LoginAttempt).filter(LoginAttempt.attempted_at<now-timedelta(days=1)).delete(synchronize_session=False)
    attempts=db.scalar(select(func.count(LoginAttempt.id)).where(LoginAttempt.subject_hash==subject_hash,LoginAttempt.attempted_at>=cutoff)) or 0
    if attempts>=3:
        db.commit()
        raise HTTPException(429,"Too many recovery requests. Try again later.")
    db.add(LoginAttempt(subject_hash=subject_hash,attempted_at=now))
    user=db.scalar(select(User).where(User.email==email))
    if user:
        raw_token=secrets.token_urlsafe(40)
        token_hash=hashlib.sha256(raw_token.encode()).hexdigest()
        db.add(PasswordResetToken(user_id=user.id,token_hash=token_hash,expires_at=now+timedelta(minutes=30)))
        db.commit()
        base=os.environ.get("PUBLIC_APP_URL",str(request.base_url).rstrip("/")).rstrip("/")
        link=base+"/?reset="+raw_token
        try:
            send_transactional_email(email,"Reset your Receivables Resolution Desk password",f"Use this one-time link to reset your password. It expires in 30 minutes.\n\n{link}\n\nIf you did not request this, ignore this email.")
        except Exception:
            db.query(PasswordResetToken).filter(PasswordResetToken.token_hash==token_hash).update({"used_at":now})
            db.commit()
            raise HTTPException(503,"Recovery email could not be delivered. Check the SMTP configuration.")
    else:
        db.commit()
    return {"ok":True,"message":"If an account exists for that email, a recovery link has been sent."}

@app.post("/api/auth/password-reset/confirm")
def password_reset_confirm(p:dict,db:Session=Depends(db_session)):
    raw_token=str(p.get("token",""))
    password=str(p.get("password",""))
    if len(password)<12 or len(password)>128: raise HTTPException(400,"Use a password between 12 and 128 characters.")
    token_hash=hashlib.sha256(raw_token.encode()).hexdigest()
    row=db.scalar(select(PasswordResetToken).where(PasswordResetToken.token_hash==token_hash,PasswordResetToken.used_at.is_(None)))
    now=datetime.now(timezone.utc)
    if not row or utc_datetime(row.expires_at)<now: raise HTTPException(400,"This recovery link is invalid or expired. Request a new one.")
    user=db.get(User,row.user_id)
    if not user: raise HTTPException(400,"This recovery link is invalid or expired. Request a new one.")
    user.password_hash=hash_password(password)
    user.session_version=int(user.session_version or 0)+1
    for other in db.scalars(select(PasswordResetToken).where(PasswordResetToken.user_id==user.id,PasswordResetToken.used_at.is_(None))):
        other.used_at=now
    log(db,user,None,"password_reset","Password reset completed; previous sessions revoked")
    db.commit()
    return {"ok":True,"message":"Password updated. Sign in with your new password."}

@app.post("/api/logout")
def logout(request:Request,db:Session=Depends(db_session),u:User=Depends(current_user)):
    log(db,u,None,"signed_out","Signed out"); db.commit(); request.session.clear(); return {"ok":True}
@app.get("/api/me")
def me(u:User=Depends(current_user),db:Session=Depends(db_session)):
    w=db.get(Workspace,u.workspace_id)
    return {"name":u.full_name,"email":u.email,"workspace":w.name if w else "Workspace","role":u.role}

@app.get("/api/security/mfa/status")
def mfa_status(u:User=Depends(current_user)):
    return {"enabled":bool(u.mfa_enabled),"method":"TOTP authenticator" if u.mfa_enabled else None}

@app.post("/api/security/mfa/setup")
def mfa_setup(p:dict,u:User=Depends(current_user),db:Session=Depends(db_session)):
    if not verify_password(str(p.get("password","")),u.password_hash):
        raise HTTPException(403,"Confirm your current password to set up two-step verification.")
    secret=base64.b32encode(secrets.token_bytes(20)).decode("ascii").rstrip("=")
    u.mfa_pending_secret=secret
    db.commit()
    label=quote("Receivables Resolution Desk:"+u.email,safe="")
    issuer=quote("Receivables Resolution Desk",safe="")
    uri=f"otpauth://totp/{label}?secret={secret}&issuer={issuer}&algorithm=SHA1&digits=6&period=30"
    return {"secret":secret,"otpauth_uri":uri,"message":"Add this key to an authenticator app, then confirm with its current six-digit code."}

@app.post("/api/security/mfa/confirm")
def mfa_confirm(p:dict,u:User=Depends(current_user),db:Session=Depends(db_session)):
    if not verify_totp(u.mfa_pending_secret or "",str(p.get("code",""))):
        raise HTTPException(400,"The authenticator code is not valid. Check the device time and try again.")
    recovery_codes=[secrets.token_hex(5).upper() for _ in range(10)]
    u.mfa_secret=u.mfa_pending_secret; u.mfa_pending_secret=None; u.mfa_enabled=True
    u.mfa_recovery_hashes=json.dumps([hashlib.sha256(code.encode("utf-8")).hexdigest() for code in recovery_codes])
    log(db,u,None,"mfa_enabled","TOTP two-step verification enabled; ten single-use recovery codes issued")
    db.commit()
    return {"ok":True,"enabled":True,"recovery_codes":recovery_codes}

@app.post("/api/security/mfa/disable")
def mfa_disable(p:dict,u:User=Depends(current_user),db:Session=Depends(db_session)):
    if not verify_password(str(p.get("password","")),u.password_hash):
        raise HTTPException(403,"Your current password is required.")
    supplied_code=str(p.get("code","")).strip()
    if not verify_totp(u.mfa_secret or "",supplied_code) and not consume_mfa_recovery_code(u,supplied_code):
        raise HTTPException(403,"A valid authenticator or unused recovery code is required.")
    u.mfa_enabled=False; u.mfa_secret=None; u.mfa_pending_secret=None; u.mfa_recovery_hashes=None
    log(db,u,None,"mfa_disabled","TOTP two-step verification disabled")
    db.commit()
    return {"ok":True,"enabled":False}
@app.get("/api/dashboard")
def dashboard(u:User=Depends(current_user),db:Session=Depends(db_session)):
    base=Invoice.workspace_id==u.workspace_id
    today=date.today()
    open_filter=func.lower(Invoice.status).notin_(["paid","closed"])
    paid_sub=select(Payment.invoice_id.label("invoice_id"),func.sum(Payment.amount).label("paid")).where(Payment.workspace_id==u.workspace_id).group_by(Payment.invoice_id).subquery()
    balance_expr=Invoice.amount-func.coalesce(paid_sub.c.paid,0)
    count,total=db.execute(select(func.count(Invoice.id),func.coalesce(func.sum(balance_expr),0)).select_from(Invoice).outerjoin(paid_sub,paid_sub.c.invoice_id==Invoice.id).where(base,open_filter)).one()
    overdue_count,overdue_total=db.execute(select(func.count(Invoice.id),func.coalesce(func.sum(balance_expr),0)).select_from(Invoice).outerjoin(paid_sub,paid_sub.c.invoice_id==Invoice.id).where(base,Invoice.due_date<today,open_filter)).one()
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
    require_write(u)
    try:
        no=str(p.get("invoice_number","")).strip()[:80]; buyer=str(p.get("buyer_name","")).strip()[:180]; amount=Decimal(str(p.get("amount","0"))); due=date.fromisoformat(str(p.get("due_date","")))
    except (ValueError,InvalidOperation): raise HTTPException(400,"Check invoice number, amount and due date.")
    if not no or not buyer or amount<=0 or amount>Decimal("999999999999"): raise HTTPException(400,"Invoice number, buyer and a positive amount are required.")
    notes=str(p.get("notes",""))[:3000]
    blocker=str(p.get("blocker","")).strip()[:80]
    if not blocker or blocker=="Unclassified": blocker=suggest_blocker(notes)
    status=str(p.get("status","Open")).strip()[:40] or "Open"
    if status not in {"Open","In review","Needs evidence","Needs action","Follow-up ready","Partially paid","Paid","Closed"}: raise HTTPException(400,"Choose a valid invoice status.")
    i=Invoice(workspace_id=u.workspace_id,invoice_number=no,buyer_name=buyer,amount=amount,due_date=due,blocker=blocker,status=status,notes=notes,owner=str(p.get("owner",""))[:120])
    db.add(i)
    try: db.flush()
    except Exception: db.rollback(); raise HTTPException(409,"That invoice number already exists in this workspace.")
    log(db,u,i,"invoice_created","Invoice added to register"); db.commit(); return invoice_json(i)
@app.patch("/api/invoices/{invoice_id}")
def update_invoice(invoice_id:int,p:dict,u:User=Depends(current_user),db:Session=Depends(db_session)):
    require_write(u)
    i=db.scalar(select(Invoice).where(Invoice.id==invoice_id,Invoice.workspace_id==u.workspace_id))
    if not i: raise HTTPException(404,"Invoice not found.")
    for key,limit in [("blocker",80),("status",40),("notes",3000),("owner",120)]:
        if key in p:
            value=str(p[key])[:limit]
            if key=="status" and value not in {"Open","In review","Needs evidence","Needs action","Follow-up ready","Partially paid","Paid","Closed"}: raise HTTPException(400,"Choose a valid invoice status.")
            setattr(i,key,value)
    if "blocker" not in p and "notes" in p and i.blocker=="Unclassified": i.blocker=suggest_blocker(i.notes)
    log(db,u,i,"invoice_updated","Updated: "+", ".join(k for k in p if k in {"blocker","status","notes","owner"})); db.commit(); return invoice_json(i)
@app.post("/api/invoices/import")
def import_csv(p:dict,u:User=Depends(current_user),db:Session=Depends(db_session)):
    require_write(u)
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
            status=str(r.get("status","Open")).strip()[:40] or "Open"
            if status not in {"Open","In review","Needs evidence","Needs action","Follow-up ready","Partially paid","Paid","Closed"}: raise ValueError()
            db.add(Invoice(workspace_id=u.workspace_id,invoice_number=no,buyer_name=buyer,amount=amount,due_date=due,blocker=blocker,status=status,notes=notes,owner=str(r.get("owner",""))[:120])); added+=1
        except Exception: skipped+=1
    log(db,u,None,"csv_import",f"Imported {added}; skipped {skipped}")
    db.commit(); return {"added":added,"skipped":skipped}
@app.post("/api/invoices/{invoice_id}/activity")
def add_activity(invoice_id:int,p:dict,u:User=Depends(current_user),db:Session=Depends(db_session)):
    require_write(u)
    i=db.scalar(select(Invoice).where(Invoice.id==invoice_id,Invoice.workspace_id==u.workspace_id))
    if not i: raise HTTPException(404,"Invoice not found.")
    detail=str(p.get("detail","")).strip()
    if len(detail)<3: raise HTTPException(400,"Add a short activity note.")
    log(db,u,i,"note_added",detail); db.commit(); return {"ok":True}
@app.get("/api/activity")
def activity(u:User=Depends(current_user),db:Session=Depends(db_session)):
    rows=db.scalars(select(Activity).where(Activity.workspace_id==u.workspace_id).order_by(Activity.created_at.desc()).limit(100))
    return {"activity":[{"event":a.event,"detail":a.detail,"created_at":a.created_at.isoformat(),"invoice_id":a.invoice_id} for a in rows]}


def require_write(u:User):
    if u.role not in {"owner","admin","member"}: raise HTTPException(403,"Your workspace role is read-only.")
@app.get("/api/payments")
def list_payments(u:User=Depends(current_user),db:Session=Depends(db_session)):
    rows=db.scalars(select(Payment).where(Payment.workspace_id==u.workspace_id).order_by(Payment.paid_on.desc(),Payment.id.desc()).limit(500))
    return {"payments":[{"id":p.id,"invoice_id":p.invoice_id,"invoice_number":db.get(Invoice,p.invoice_id).invoice_number if db.get(Invoice,p.invoice_id) else "","buyer_name":db.get(Invoice,p.invoice_id).buyer_name if db.get(Invoice,p.invoice_id) else "","amount":float(p.amount),"paid_on":p.paid_on.isoformat(),"reference":p.reference,"method":p.method,"notes":p.notes} for p in rows]}
@app.post("/api/payments")
def create_payment(p:dict,u:User=Depends(current_user),db:Session=Depends(db_session)):
    require_write(u)
    try:
        invoice_id=int(p.get("invoice_id")); amount=Decimal(str(p.get("amount","0"))); paid_on=date.fromisoformat(str(p.get("paid_on","")))
    except (ValueError,InvalidOperation,TypeError): raise HTTPException(400,"Choose an invoice, valid amount and payment date.")
    i=db.scalar(select(Invoice).where(Invoice.id==invoice_id,Invoice.workspace_id==u.workspace_id).with_for_update())
    if not i: raise HTTPException(404,"Invoice not found.")
    if amount<=0 or amount>Decimal("999999999999"): raise HTTPException(400,"Payment must be a positive amount.")
    reference=str(p.get("reference","")).strip()[:160]
    if reference and db.scalar(select(Payment.id).where(Payment.workspace_id==u.workspace_id,Payment.reference==reference)):
        raise HTTPException(409,"That payment reference is already recorded in this workspace.")
    already=db.scalar(select(func.coalesce(func.sum(Payment.amount),0)).where(Payment.invoice_id==i.id,Payment.workspace_id==u.workspace_id)) or Decimal("0")
    if already+amount>i.amount: raise HTTPException(400,"This payment exceeds the remaining invoice balance.")
    payment=Payment(workspace_id=u.workspace_id,invoice_id=i.id,amount=amount,paid_on=paid_on,reference=reference,method=str(p.get("method","Bank transfer"))[:40],notes=str(p.get("notes",""))[:1000],created_by=u.id)
    db.add(payment); db.flush()
    new_paid=already+amount
    if new_paid>=i.amount: i.status="Paid"
    elif new_paid>0: i.status="Partially paid"
    log(db,u,i,"payment_recorded",f"Payment {amount} recorded · {paid_on.isoformat()} · balance {i.amount-new_paid}")
    db.commit()
    return {"ok":True,"payment_id":payment.id,"paid":float(new_paid),"balance":float(i.amount-new_paid),"status":i.status}
@app.get("/api/reconciliation")
def reconciliation(u:User=Depends(current_user),db:Session=Depends(db_session)):
    invoices=list(db.scalars(select(Invoice).where(Invoice.workspace_id==u.workspace_id).order_by(Invoice.due_date.asc()).limit(1000)))
    result=[]
    for i in invoices:
        paid=db.scalar(select(func.coalesce(func.sum(Payment.amount),0)).where(Payment.invoice_id==i.id,Payment.workspace_id==u.workspace_id)) or Decimal("0")
        balance=max(Decimal("0"),i.amount-paid)
        result.append({"invoice_id":i.id,"invoice_number":i.invoice_number,"buyer_name":i.buyer_name,"invoice_amount":float(i.amount),"paid":float(paid),"balance":float(balance),"status":i.status,"due_date":i.due_date.isoformat(),"blocker":i.blocker,"owner":i.owner})
    return {"items":result,"invoice_total":sum(x["invoice_amount"] for x in result),"paid_total":sum(x["paid"] for x in result),"balance_total":sum(x["balance"] for x in result)}
@app.get("/api/tasks")
def list_tasks(u:User=Depends(current_user),db:Session=Depends(db_session)):
    rows=db.scalars(select(Task).where(Task.workspace_id==u.workspace_id).order_by(Task.status.asc(),Task.due_date.asc()).limit(500))
    return {"tasks":[{"id":t.id,"invoice_id":t.invoice_id,"title":t.title,"detail":t.detail,"owner":t.owner,"due_date":t.due_date.isoformat(),"status":t.status,"priority":t.priority,"invoice_number":db.get(Invoice,t.invoice_id).invoice_number if t.invoice_id and db.get(Invoice,t.invoice_id) else ""} for t in rows]}
@app.post("/api/tasks")
def create_task(p:dict,u:User=Depends(current_user),db:Session=Depends(db_session)):
    require_write(u)
    title=str(p.get("title","")).strip()[:180]
    try: due=date.fromisoformat(str(p.get("due_date","")))
    except ValueError: raise HTTPException(400,"Choose a valid task due date.")
    try: invoice_id=int(p["invoice_id"]) if p.get("invoice_id") else None
    except (ValueError,TypeError): raise HTTPException(400,"Choose a valid invoice.")
    if invoice_id and not db.scalar(select(Invoice.id).where(Invoice.id==invoice_id,Invoice.workspace_id==u.workspace_id)): raise HTTPException(404,"Invoice not found.")
    if len(title)<3: raise HTTPException(400,"Task title must contain at least 3 characters.")
    priority=str(p.get("priority","Normal"))
    if priority not in {"Low","Normal","High","Urgent"}: raise HTTPException(400,"Choose a valid priority.")
    t=Task(workspace_id=u.workspace_id,invoice_id=invoice_id,title=title,detail=str(p.get("detail",""))[:1500],owner=str(p.get("owner",""))[:120],due_date=due,status="Open",priority=priority,created_by=u.id)
    db.add(t); db.flush(); log(db,u,db.get(Invoice,invoice_id) if invoice_id else None,"task_created",title); db.commit()
    return {"id":t.id,"title":t.title}
@app.patch("/api/tasks/{task_id}")
def update_task(task_id:int,p:dict,u:User=Depends(current_user),db:Session=Depends(db_session)):
    require_write(u)
    t=db.scalar(select(Task).where(Task.id==task_id,Task.workspace_id==u.workspace_id))
    if not t: raise HTTPException(404,"Task not found.")
    if "status" in p:
        if p["status"] not in {"Open","In progress","Done","Cancelled"}: raise HTTPException(400,"Choose a valid task status.")
        t.status=p["status"]
    if "owner" in p: t.owner=str(p["owner"])[:120]
    log(db,u,db.get(Invoice,t.invoice_id) if t.invoice_id else None,"task_updated",f"{t.title}: {t.status}"); db.commit()
    return {"ok":True}
@app.get("/api/reports/summary")
def report_summary(u:User=Depends(current_user),db:Session=Depends(db_session)):
    recon=reconciliation(u,db)
    today=date.today()
    open_items=[x for x in recon["items"] if x["balance"]>0 and x["status"].lower() not in {"paid","closed"}]
    overdue=[x for x in open_items if date.fromisoformat(x["due_date"])<today]
    task_total=db.scalar(select(func.count(Task.id)).where(Task.workspace_id==u.workspace_id)) or 0
    task_done=db.scalar(select(func.count(Task.id)).where(Task.workspace_id==u.workspace_id,Task.status=="Done")) or 0
    task_open=db.scalar(select(func.count(Task.id)).where(Task.workspace_id==u.workspace_id,Task.status.notin_(["Done","Cancelled"]))) or 0
    task_overdue=db.scalar(select(func.count(Task.id)).where(Task.workspace_id==u.workspace_id,Task.status.notin_(["Done","Cancelled"]),Task.due_date<today)) or 0
    active_task_invoice_ids=set(db.scalars(select(Task.invoice_id).where(Task.workspace_id==u.workspace_id,Task.invoice_id.is_not(None),Task.status.notin_(["Done","Cancelled"]))))
    blocker_counts={}
    for item in open_items:
        blocker=item["blocker"] or "Unclassified"
        blocker_counts[blocker]=blocker_counts.get(blocker,0)+1
    open_with_tasks=sum(1 for item in open_items if item["invoice_id"] in active_task_invoice_ids)
    open_invoice_ids={item["invoice_id"] for item in open_items}
    unassigned_open=sum(1 for invoice_id,owner in db.execute(select(Invoice.id,Invoice.owner).where(Invoice.workspace_id==u.workspace_id)).all() if invoice_id in open_invoice_ids and not (owner or "").strip())
    return {"generated_at":datetime.now(timezone.utc).isoformat(),"invoice_count":len(recon["items"]),"gross_invoiced":recon["invoice_total"],"cash_received":recon["paid_total"],"outstanding":recon["balance_total"],"overdue_count":len(overdue),"overdue_value":sum(x["balance"] for x in overdue),"collection_rate":round(recon["paid_total"]/recon["invoice_total"]*100,2) if recon["invoice_total"] else 0,"open_invoice_count":len(open_items),"resolved_invoice_count":len(recon["items"])-len(open_items),"unassigned_open_invoice_count":unassigned_open,"task_total":task_total,"task_open":task_open,"task_done":task_done,"task_overdue":task_overdue,"task_completion_rate":round(task_done/task_total*100,2) if task_total else 0,"open_invoices_with_active_tasks":open_with_tasks,"resolution_task_coverage":round(open_with_tasks/len(open_items)*100,2) if open_items else 100,"blocker_distribution":blocker_counts}

STORAGE_ENDPOINT=os.environ.get("NEON_STORAGE_ENDPOINT","")
STORAGE_REGION=os.environ.get("NEON_STORAGE_REGION","ap-southeast-1")
STORAGE_BUCKET=os.environ.get("NEON_STORAGE_BUCKET","")
def validate_document_signature(content_type:str, header:bytes)->bool:
    """Reject obvious file-extension/MIME spoofing before a document can be scanned."""
    signatures={
        "application/pdf": lambda b:b.startswith(b"%PDF-"),
        "image/jpeg": lambda b:b.startswith(bytes.fromhex("FFD8FF")),
        "image/png": lambda b:b.startswith(bytes.fromhex("89504E470D0A1A0A")),
        "image/webp": lambda b:len(b)>=12 and b[:4]==b"RIFF" and b[8:12]==b"WEBP",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document": lambda b:b.startswith(b"PK\x03\x04"),
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": lambda b:b.startswith(b"PK\x03\x04"),
        "application/msword": lambda b:b.startswith(bytes.fromhex("D0CF11E0A1B11AE1")),
        "application/vnd.ms-excel": lambda b:b.startswith(bytes.fromhex("D0CF11E0A1B11AE1")),
    }
    if content_type=="text/csv":
        return bool(header) and b"\x00" not in header and not header.startswith(b"\x7fELF")
    check=signatures.get(content_type)
    return bool(check and check(header))

def storage_client():
    if not all([STORAGE_ENDPOINT,STORAGE_BUCKET,os.environ.get("NEON_STORAGE_ACCESS_KEY"),os.environ.get("NEON_STORAGE_SECRET_KEY")]):
        raise HTTPException(503,"Private document storage is not configured.")
    return boto3.client("s3",endpoint_url=STORAGE_ENDPOINT,region_name=STORAGE_REGION,aws_access_key_id=os.environ["NEON_STORAGE_ACCESS_KEY"],aws_secret_access_key=os.environ["NEON_STORAGE_SECRET_KEY"],config=Config(signature_version="s3v4",s3={"addressing_style":"path"}))
@app.get("/api/documents")
def list_documents(invoice_id:int,u:User=Depends(current_user),db:Session=Depends(db_session)):
    if not db.scalar(select(Invoice.id).where(Invoice.id==invoice_id,Invoice.workspace_id==u.workspace_id)):
        raise HTTPException(404,"Invoice not found.")
    rows=db.scalars(select(Document).where(Document.workspace_id==u.workspace_id,Document.invoice_id==invoice_id).order_by(Document.created_at.desc()))
    return {"documents":[{"id":d.id,"filename":d.filename,"content_type":d.content_type,"size_bytes":d.size_bytes,"scan_status":d.scan_status,"created_at":d.created_at.isoformat()} for d in rows]}
@app.post("/api/documents/presign")
def presign_document(p:dict,u:User=Depends(current_user),db:Session=Depends(db_session)):
    require_write(u)
    try: invoice_id=int(p.get("invoice_id")); size=int(p.get("size_bytes",0))
    except (ValueError,TypeError): raise HTTPException(400,"Choose an invoice and valid file size.")
    if not db.scalar(select(Invoice.id).where(Invoice.id==invoice_id,Invoice.workspace_id==u.workspace_id)): raise HTTPException(404,"Invoice not found.")
    filename=os.path.basename(str(p.get("filename","document"))).replace("\\","_")[:255]
    content_type=str(p.get("content_type") or mimetypes.guess_type(filename)[0] or "application/octet-stream").lower()[:120]
    allowed={"application/pdf","image/jpeg","image/png","image/webp","application/vnd.openxmlformats-officedocument.wordprocessingml.document","application/vnd.openxmlformats-officedocument.spreadsheetml.sheet","application/msword","application/vnd.ms-excel","text/csv"}
    if content_type not in allowed: raise HTTPException(415,"Allowed files: PDF, JPG, PNG, WEBP, DOC, DOCX, XLS, XLSX and CSV.")
    extensions={
        "application/pdf":(".pdf",),"image/jpeg":(".jpg",".jpeg"),"image/png":(".png",),"image/webp":(".webp",),
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document":(".docx",),
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet":(".xlsx",),
        "application/msword":(".doc",),"application/vnd.ms-excel":(".xls",),"text/csv":(".csv",),
    }
    if not filename.lower().endswith(extensions[content_type]):
        raise HTTPException(415,"The filename extension does not match the declared file type.")
    if size<=0 or size>5*1024*1024*1024: raise HTTPException(413,"A single direct upload must be between 1 byte and 5 GB.")
    key=f"workspaces/{u.workspace_id}/invoices/{invoice_id}/{uuid.uuid4().hex}-{filename}"
    try:
        url=storage_client().generate_presigned_url("put_object",Params={"Bucket":STORAGE_BUCKET,"Key":key,"ContentType":content_type},ExpiresIn=900)
    except Exception: raise HTTPException(503,"Could not prepare secure document upload.")
    d=Document(workspace_id=u.workspace_id,invoice_id=invoice_id,uploaded_by=u.id,object_key=key,filename=filename,content_type=content_type,size_bytes=size,scan_status="pending_upload")
    db.add(d); db.commit()
    return {"document_id":d.id,"upload_url":url,"headers":{"Content-Type":content_type},"expires_in":900}
@app.post("/api/documents/{document_id}/complete")
def complete_document(document_id:int,u:User=Depends(current_user),db:Session=Depends(db_session)):
    require_write(u)
    d=db.scalar(select(Document).where(Document.id==document_id,Document.workspace_id==u.workspace_id))
    if not d: raise HTTPException(404,"Document not found.")
    try:
        client=storage_client()
        head=client.head_object(Bucket=STORAGE_BUCKET,Key=d.object_key)
        if int(head.get("ContentLength",0))!=d.size_bytes: raise HTTPException(400,"Uploaded file size does not match the declared size.")
        if str(head.get("ContentType","")).lower()!=d.content_type:
            raise HTTPException(400,"Uploaded file content type does not match the declared type.")
        sample=client.get_object(Bucket=STORAGE_BUCKET,Key=d.object_key,Range="bytes=0-31")["Body"].read(32)
    except HTTPException: raise
    except Exception: raise HTTPException(400,"Upload is not yet present or readable in private storage.")
    if not validate_document_signature(d.content_type,sample):
        d.scan_status="rejected"
        db.commit()
        raise HTTPException(415,"The file contents do not match the declared file type. Upload rejected.")
    d.scan_status="quarantined"; log(db,u,db.get(Invoice,d.invoice_id),"document_uploaded",f"{d.filename} uploaded; security scan required"); db.commit()
    return {"ok":True,"scan_status":d.scan_status,"message":"Uploaded to private storage. File remains quarantined until ClamAV scanning is configured and passes."}
@app.post("/api/documents/{document_id}/scan")
def scan_document(document_id:int,u:User=Depends(current_user),db:Session=Depends(db_session)):
    require_write(u)
    d=db.scalar(select(Document).where(Document.id==document_id,Document.workspace_id==u.workspace_id))
    if not d: raise HTTPException(404,"Document not found.")
    if d.scan_status not in {"quarantined","infected"}:
        raise HTTPException(409,"Document must finish uploading before it can be scanned.")
    host=os.environ.get("CLAMD_HOST","")
    if not host: raise HTTPException(503,"ClamAV scanner is not connected. Document remains quarantined.")
    try:
        import clamd
        client=clamd.ClamdNetworkSocket(host=host,port=int(os.environ.get("CLAMD_PORT","3310")),timeout=max(30,min(int(os.environ.get("CLAMD_TIMEOUT_SECONDS","600")),3600)))
        obj=storage_client().get_object(Bucket=STORAGE_BUCKET,Key=d.object_key)
        result=client.instream(obj["Body"])
        status=(result.get("stream") or ("ERROR","No scan result"))[0]
        if status=="OK": d.scan_status="clean"
        elif status=="FOUND": d.scan_status="infected"
        else: d.scan_status="quarantined"
        log(db,u,db.get(Invoice,d.invoice_id),"document_scan",f"{d.filename}: {d.scan_status}"); db.commit()
        return {"ok":True,"scan_status":d.scan_status}
    except Exception: raise HTTPException(503,"ClamAV scan could not complete. Document remains quarantined.")
@app.get("/api/documents/{document_id}/download")
def download_document(document_id:int,u:User=Depends(current_user),db:Session=Depends(db_session)):
    d=db.scalar(select(Document).where(Document.id==document_id,Document.workspace_id==u.workspace_id))
    if not d: raise HTTPException(404,"Document not found.")
    if d.scan_status!="clean": raise HTTPException(423,"Document is quarantined until a clean ClamAV scan is recorded.")
    url=storage_client().generate_presigned_url("get_object",Params={"Bucket":STORAGE_BUCKET,"Key":d.object_key},ExpiresIn=300)
    return {"url":url,"expires_in":300}
@app.delete("/api/documents/{document_id}")
def delete_document(document_id:int,u:User=Depends(current_user),db:Session=Depends(db_session)):
    require_write(u)
    d=db.scalar(select(Document).where(Document.id==document_id,Document.workspace_id==u.workspace_id))
    if not d: raise HTTPException(404,"Document not found.")
    storage_client().delete_object(Bucket=STORAGE_BUCKET,Key=d.object_key)
    log(db,u,db.get(Invoice,d.invoice_id),"document_deleted",d.filename); db.delete(d); db.commit()
    return {"ok":True}
@app.get("/api/reports/export.csv")
def export_report(u:User=Depends(current_user),db:Session=Depends(db_session)):
    rows=list(db.scalars(select(Invoice).where(Invoice.workspace_id==u.workspace_id).order_by(Invoice.buyer_name,Invoice.due_date)))
    def safe_cell(value):
        text=str(value)
        return "'" + text if text.startswith(("=","+","-","@","\t","\r")) else text
    out=io.StringIO(); writer=csv.writer(out)
    writer.writerow(["invoice_number","buyer_name","invoice_amount","received","outstanding","due_date","days_overdue","blocker","status","owner"])
    for i in rows:
        paid=db.scalar(select(func.coalesce(func.sum(Payment.amount),0)).where(Payment.workspace_id==u.workspace_id,Payment.invoice_id==i.id)) or Decimal("0")
        writer.writerow([safe_cell(i.invoice_number),safe_cell(i.buyer_name),str(i.amount),str(paid),str(max(Decimal("0"),i.amount-paid)),i.due_date.isoformat(),max(0,(date.today()-i.due_date).days),safe_cell(i.blocker),safe_cell(i.status),safe_cell(i.owner)])
    from fastapi.responses import StreamingResponse
    return StreamingResponse(iter([out.getvalue()]),media_type="text/csv",headers={"Content-Disposition":"attachment; filename=receivables-report.csv"})
@app.get("/api/team")
def team(u:User=Depends(current_user),db:Session=Depends(db_session)):
    members=db.scalars(select(User).where(User.workspace_id==u.workspace_id).order_by(User.created_at))
    return {"members":[{"id":m.id,"name":m.full_name,"email":m.email,"role":m.role,"created_at":m.created_at.isoformat()} for m in members]}
@app.patch("/api/team/{member_id}")
def update_team_member(member_id:int,p:dict,u:User=Depends(current_user),db:Session=Depends(db_session)):
    if u.role!="owner": raise HTTPException(403,"Only the workspace owner can change team permissions.")
    member=db.scalar(select(User).where(User.id==member_id,User.workspace_id==u.workspace_id))
    if not member: raise HTTPException(404,"Team member not found.")
    role=str(p.get("role",""))
    if role not in {"admin","member","viewer"}: raise HTTPException(400,"Choose admin, member or viewer.")
    if member.role=="owner": raise HTTPException(400,"The workspace owner role cannot be changed here.")
    member.role=role; log(db,u,None,"team_role_updated",f"{member.email} set to {role}"); db.commit()
    return {"ok":True,"role":member.role}
@app.post("/api/team/invitations")
def create_team_invitation(p:dict,request:Request,u:User=Depends(current_user),db:Session=Depends(db_session)):
    if u.role!="owner": raise HTTPException(403,"Only the workspace owner can invite team members.")
    email=str(p.get("email","")).strip().lower()
    role=str(p.get("role","member"))
    if len(email)>254 or not valid_email(email): raise HTTPException(400,"Enter a valid business email.")
    if role not in {"admin","member","viewer"}: raise HTTPException(400,"Choose admin, member or viewer.")
    if db.scalar(select(User.id).where(User.email==email)): raise HTTPException(409,"This email already has an account. Ask them to sign in instead.")
    db.query(TeamInvitation).filter(TeamInvitation.workspace_id==u.workspace_id,TeamInvitation.email==email,TeamInvitation.accepted_at.is_(None)).delete(synchronize_session=False)
    token=secrets.token_urlsafe(32)
    invite=TeamInvitation(workspace_id=u.workspace_id,email=email,role=role,token_hash=hashlib.sha256(token.encode()).hexdigest(),expires_at=datetime.now(timezone.utc)+timedelta(days=7),created_by=u.id)
    db.add(invite); log(db,u,None,"team_invitation_created",f"Invitation prepared for {email} ({role})"); db.commit()
    invite_base=os.environ.get("PUBLIC_APP_URL",str(request.base_url).rstrip("/")).rstrip("/")
    invite_url=invite_base+"/?invite="+token
    delivery="manual_share"
    if email_delivery_configured():
        workspace=db.get(Workspace,u.workspace_id)
        try:
            send_transactional_email(email,f"Invitation to join {workspace.name if workspace else 'a Receivables Resolution Desk workspace'}",f"You have been invited to join {workspace.name if workspace else 'a Receivables Resolution Desk workspace'} as {role}. This secure invitation link expires in 7 days.\n\n{invite_url}\n\nIf you were not expecting this invitation, ignore this email.")
            delivery="email"
        except Exception:
            invite.expires_at=datetime.now(timezone.utc)
            log(db,u,None,"team_invitation_email_failed",f"Invitation email delivery failed for {email}")
            db.commit()
            raise HTTPException(503,"Invitation email could not be delivered. Check SMTP settings and try again.")
    return {"ok":True,"email":email,"role":role,"invite_url":invite_url,"expires_at":invite.expires_at.isoformat(),"delivery":delivery}
@app.get("/api/team/invitations/preview/{token}")
def preview_team_invitation(token:str,db:Session=Depends(db_session)):
    token_hash=hashlib.sha256(token.encode()).hexdigest()
    invite=db.scalar(select(TeamInvitation).where(TeamInvitation.token_hash==token_hash))
    if not invite or invite.accepted_at or invite.expires_at.replace(tzinfo=timezone.utc)<datetime.now(timezone.utc): raise HTTPException(404,"Invitation is invalid or expired. Ask the workspace owner for a new link.")
    workspace=db.get(Workspace,invite.workspace_id)
    return {"workspace":workspace.name if workspace else "Workspace","email":invite.email,"role":invite.role,"expires_at":invite.expires_at.isoformat()}
@app.post("/api/team/invitations/accept")
def accept_team_invitation(p:dict,request:Request,db:Session=Depends(db_session)):
    token=str(p.get("token", ""))
    name=str(p.get("name", "")).strip()[:120]
    email=str(p.get("email", "")).strip().lower()
    password=str(p.get("password", ""))
    invite=db.scalar(select(TeamInvitation).where(TeamInvitation.token_hash==hashlib.sha256(token.encode()).hexdigest()).with_for_update())
    if not invite or invite.accepted_at or invite.expires_at.replace(tzinfo=timezone.utc)<datetime.now(timezone.utc): raise HTTPException(404,"Invitation is invalid or expired. Ask the workspace owner for a new link.")
    if email!=invite.email: raise HTTPException(403,"Use the email address this invitation was issued to.")
    if len(name)<2: raise HTTPException(400,"Enter your full name.")
    if len(password)<12 or len(password)>128: raise HTTPException(400,"Use a password between 12 and 128 characters.")
    if db.scalar(select(User.id).where(User.email==email)): raise HTTPException(409,"This email already has an account. Sign in instead.")
    verify_email=email_verification_required()
    if verify_email and not email_delivery_configured():
        raise HTTPException(503,"Email verification is required before joining a workspace. SMTP must be configured first.")
    user=User(workspace_id=invite.workspace_id,email=email,full_name=name,password_hash=hash_password(password),role=invite.role,email_verified=not verify_email)
    db.add(user); db.flush(); invite.accepted_at=datetime.now(timezone.utc)
    db.add(Activity(workspace_id=invite.workspace_id,invoice_id=None,user_id=user.id,event="team_invitation_accepted",detail=f"{email} joined as {invite.role}"))
    verification=prepare_email_verification(user,request,db) if verify_email else None
    db.commit()
    workspace=db.get(Workspace,invite.workspace_id)
    if verify_email:
        try: send_transactional_email(email,"Verify your Receivables Resolution Desk email address",f"You have joined {workspace.name if workspace else 'a Receivables Resolution Desk workspace'}. Verify your email within 24 hours to activate your account.\n\n{verification[1]}\n\nIf you did not expect this, contact the workspace owner.")
        except Exception:
            verification[0].used_at=datetime.now(timezone.utc); db.commit()
            raise HTTPException(503,"Your invitation was accepted, but the verification email could not be delivered. Fix SMTP and resend verification.")
        return {"ok":True,"verification_required":True,"message":"Invitation accepted. Check your inbox for the email verification link, then sign in."}
    request.session.clear(); request.session["uid"]=user.id; request.session["sv"]=user.session_version
    return {"ok":True,"user":{"name":user.full_name,"email":user.email,"workspace":workspace.name if workspace else "Workspace"}}
@app.post("/api/communications/draft")
def communication_draft(p:dict,u:User=Depends(current_user),db:Session=Depends(db_session)):
    require_write(u)
    invoice_id=p.get("invoice_id")
    i=db.scalar(select(Invoice).where(Invoice.id==int(invoice_id),Invoice.workspace_id==u.workspace_id)) if invoice_id else None
    if invoice_id and not i: raise HTTPException(404,"Invoice not found.")
    buyer=(i.buyer_name if i else str(p.get("buyer_name","Buyer"))[:180])
    number=(i.invoice_number if i else str(p.get("invoice_number",""))[:80])
    amount=i.amount if i else Decimal(str(p.get("amount","0") or "0"))
    purpose=str(p.get("purpose","payment_status")).lower()
    if purpose not in {"payment_status","missing_document","dispute"}:
        raise HTTPException(400,"Choose a valid communication draft type.")
    if purpose=="missing_document":
        subject=f"Documents required to process invoice {number}"
        body=f"Hello {buyer},\n\nWe are following up on invoice {number}. Could you please confirm the status of the supporting document(s) required to process this invoice?\n\nPlease let us know if any additional information is needed from our side.\n\nRegards,\nAccounts Receivable Team"
    elif purpose=="dispute":
        subject=f"Request for clarification — invoice {number}"
        body=f"Hello {buyer},\n\nWe would appreciate clarification on the issue currently holding invoice {number} ({amount}). Please share the specific discrepancy and any supporting details so both teams can review and resolve it.\n\nRegards,\nAccounts Receivable Team"
    else:
        subject=f"Payment status request — invoice {number}"
        body=f"Hello {buyer},\n\nThis is a courteous follow-up regarding invoice {number} for {amount}. Could you please share the current approval or payment status and the expected payment date? If the invoice is awaiting any document or clarification, please let us know so we can assist.\n\nRegards,\nAccounts Receivable Team"
    log(db,u,i,"communication_draft_created",f"Prepared {purpose} follow-up draft for {buyer}"); db.commit()
    return {"subject":subject,"body":body,"approval_required":True,"sent":False}
@app.get("/api/resolution/priorities")
def resolution_priorities(limit:int=20,u:User=Depends(current_user),db:Session=Depends(db_session)):
    """Transparent rules-based work queue; not a prediction of payment or recovery."""
    limit=max(1,min(limit,100))
    paid_sub=select(Payment.invoice_id.label("invoice_id"),func.sum(Payment.amount).label("paid")).where(Payment.workspace_id==u.workspace_id).group_by(Payment.invoice_id).subquery()
    rows=db.execute(
        select(Invoice,func.coalesce(paid_sub.c.paid,0).label("paid"))
        .outerjoin(paid_sub,paid_sub.c.invoice_id==Invoice.id)
        .where(Invoice.workspace_id==u.workspace_id)
        .order_by(Invoice.due_date.asc())
        .limit(1000)
    ).all()
    today=date.today()
    blocker_weights={
        "PO mismatch":22,"Quality dispute":20,"Missing POD":18,"Missing GRN":18,
        "Invoice mismatch":16,"Short payment":15,"Buyer approval":12,
        "Payment allocation":10,"Unclassified":8,"No blocker logged":5,
    }
    next_actions={
        "Missing POD":"Request signed proof of delivery and attach it to the invoice.",
        "Missing GRN":"Ask the buyer to confirm goods receipt and share the GRN.",
        "PO mismatch":"Compare the purchase order, invoice lines and approved quantities.",
        "Quality dispute":"Collect the rejection details and supporting quality evidence.",
        "Short payment":"Reconcile deductions against remittance advice and the invoice balance.",
        "Buyer approval":"Confirm the buyer-side approver and the outstanding approval step.",
        "Invoice mismatch":"Compare invoice, tax and purchase-order details; correct only after review.",
        "Payment allocation":"Match unidentified receipts to bank references and open invoices.",
        "Unclassified":"Review the invoice notes and record the actual payment blocker.",
        "No blocker logged":"Confirm whether any operational issue is holding this invoice.",
    }
    result=[]
    for invoice,paid in rows:
        balance=max(Decimal("0"),Decimal(invoice.amount)-Decimal(paid or 0))
        if balance<=0 or invoice.status.lower() in {"paid","closed"}:
            continue
        overdue=max(0,(today-invoice.due_date).days)
        blocker=invoice.blocker or "Unclassified"
        overdue_score=35 if overdue>=90 else 28 if overdue>=60 else 20 if overdue>=30 else 12 if overdue>0 else 0
        blocker_score=blocker_weights.get(blocker,8)
        amount_score=min(20,max(0,int(Decimal(str(balance)).log10()*4))) if balance>0 else 0
        owner_score=5 if not (invoice.owner or "").strip() else 0
        open_task=db.scalar(select(Task.id).where(Task.workspace_id==u.workspace_id,Task.invoice_id==invoice.id,Task.status.notin_(["Done","Cancelled"])).limit(1))
        task_score=10 if not open_task else 0
        score=min(100,overdue_score+blocker_score+amount_score+owner_score+task_score)
        reasons=[]
        if overdue: reasons.append(f"{overdue} days overdue")
        if blocker not in {"","Unclassified","No blocker logged"}: reasons.append(f"Recorded blocker: {blocker}")
        if not (invoice.owner or "").strip(): reasons.append("No owner assigned")
        if not open_task: reasons.append("No open resolution task")
        result.append({
            "invoice_id":invoice.id,"invoice_number":invoice.invoice_number,"buyer_name":invoice.buyer_name,
            "outstanding":float(balance),"due_date":invoice.due_date.isoformat(),"days_overdue":overdue,
            "blocker":blocker,"owner":invoice.owner,"status":invoice.status,"priority_score":score,
            "priority_band":"Critical" if score>=75 else "High" if score>=55 else "Normal",
            "priority_components":{"overdue":overdue_score,"blocker":blocker_score,"amount":amount_score,"unassigned_owner":owner_score,"no_active_task":task_score},
            "reasons":reasons,"recommended_next_action":next_actions.get(blocker,"Review the invoice and record the next evidence-led action.")
        })
    result.sort(key=lambda item:(-item["priority_score"],-item["outstanding"],item["due_date"]))
    return {"items":result[:limit],"scoring_note":"Transparent operational triage heuristic. Scores prioritize review; they are not AI predictions, credit assessments or guarantees of recovery."}

@app.post("/api/intelligence/analysis")
def ai_portfolio_analysis(u:User=Depends(current_user),db:Session=Depends(db_session)):
    api_key=os.environ.get("NEON_AI_GATEWAY_TOKEN") or os.environ.get("OPENAI_API_KEY","")
    if not api_key:
        raise HTTPException(503,"AI analysis is not enabled. Configure NEON_AI_GATEWAY_TOKEN with NEON_AI_GATEWAY_BASE_URL, or configure OPENAI_API_KEY and OPENAI_BASE_URL; the rules-based priority queue remains available.")
    invoices=list(db.scalars(select(Invoice).where(Invoice.workspace_id==u.workspace_id).limit(5000)))
    paid_rows=db.execute(select(Payment.invoice_id,func.sum(Payment.amount)).where(Payment.workspace_id==u.workspace_id).group_by(Payment.invoice_id)).all()
    paid_by_invoice={invoice_id:Decimal(str(total or 0)) for invoice_id,total in paid_rows}
    today=date.today(); open_rows=[]; blocker_counts={}
    for invoice in invoices:
        balance=max(Decimal("0"),Decimal(invoice.amount)-paid_by_invoice.get(invoice.id,Decimal("0")))
        if balance<=0 or invoice.status.lower() in {"paid","closed"}: continue
        overdue=max(0,(today-invoice.due_date).days); open_rows.append((invoice,balance,overdue))
        blocker=invoice.blocker or "Unclassified"; blocker_counts[blocker]=blocker_counts.get(blocker,0)+1
    task_total=db.scalar(select(func.count(Task.id)).where(Task.workspace_id==u.workspace_id)) or 0
    task_done=db.scalar(select(func.count(Task.id)).where(Task.workspace_id==u.workspace_id,Task.status=="Done")) or 0
    aggregate={"invoice_count":len(invoices),"open_invoice_count":len(open_rows),"outstanding_total":round(sum(float(b) for _,b,_ in open_rows),2),"overdue_invoice_count":sum(1 for _,_,days in open_rows if days>0),"overdue_outstanding":round(sum(float(b) for _,b,days in open_rows if days>0),2),"blocker_distribution":blocker_counts,"unassigned_open_invoices":sum(1 for i,_,_ in open_rows if not (i.owner or "").strip()),"tasks_total":task_total,"tasks_completed":task_done}
    payload={"model":os.environ.get("OPENAI_MODEL","gpt-4o-mini"),"temperature":0.2,"messages":[{"role":"system","content":"You are an accounts-receivable operations analyst. Analyze only the aggregate metrics supplied. Give 4-6 concise, prioritized observations and practical next steps. Do not invent causes, predict payment, promise recovery, or provide legal/credit decisions. Clearly distinguish observed facts from hypotheses. No customer names or invoice-level details are supplied."},{"role":"user","content":"Review this anonymized receivables portfolio summary and return a concise operational review:\n"+json.dumps(aggregate,ensure_ascii=False)}]}
    gateway_base=os.environ.get("OPENAI_BASE_URL","").strip().rstrip("/") or os.environ.get("NEON_AI_GATEWAY_BASE_URL","").strip().rstrip("/")
    if not gateway_base and os.environ.get("NEON_AI_GATEWAY_TOKEN"):
        raise HTTPException(503,"NEON_AI_GATEWAY_BASE_URL is required when using a Neon AI Gateway credential.")
    if not gateway_base: gateway_base="https://api.openai.com/v1"
    if not gateway_base.endswith("/v1"): gateway_base+="/v1"
    req=urllib.request.Request(gateway_base+"/chat/completions",data=json.dumps(payload).encode("utf-8"),headers={"Authorization":"Bearer "+api_key,"Content-Type":"application/json"},method="POST")
    try:
        with urllib.request.urlopen(req,timeout=30) as response: result=json.loads(response.read(1_000_000).decode("utf-8"))
        message_content=result["choices"][0]["message"].get("content")
        if isinstance(message_content,list):
            analysis="\n".join(str(part.get("text","")) for part in message_content if isinstance(part,dict) and part.get("type")=="text").strip()
        else:
            analysis=str(message_content or "").strip()
        if not analysis: raise ValueError("Empty AI response")
    except urllib.error.HTTPError:
        raise HTTPException(502,"The AI provider rejected the request. Check the configured API key and model.")
    except Exception:
        raise HTTPException(502,"AI analysis could not be completed. Try again later.")
    log(db,u,None,"ai_portfolio_analysis","Generated an analysis from anonymized aggregate receivables metrics"); db.commit()
    return {"analysis":analysis,"aggregate":aggregate,"data_scope":"Only anonymized aggregate counts and totals were sent. Buyer names, invoice numbers, notes and documents were not sent."}

@app.get("/api/buyers")
def buyers(u:User=Depends(current_user),db:Session=Depends(db_session)):
    rows=db.execute(select(Invoice.buyer_name,func.count(Invoice.id),func.coalesce(func.sum(Invoice.amount),0)).where(Invoice.workspace_id==u.workspace_id).group_by(Invoice.buyer_name).order_by(func.sum(Invoice.amount).desc()).limit(500)).all()
    output=[]
    for name,count,total in rows:
        ids=list(db.scalars(select(Invoice.id).where(Invoice.workspace_id==u.workspace_id,Invoice.buyer_name==name)))
        paid=db.scalar(select(func.coalesce(func.sum(Payment.amount),0)).where(Payment.workspace_id==u.workspace_id,Payment.invoice_id.in_(ids))) if ids else Decimal("0")
        output.append({"buyer_name":name,"invoice_count":count,"invoiced":float(total),"received":float(paid or 0),"outstanding":float(max(Decimal("0"),Decimal(total)-Decimal(paid or 0)))})
    return {"buyers":output}
