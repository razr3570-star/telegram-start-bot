from fastapi.testclient import TestClient
import os
os.environ.setdefault("DATABASE_URL","sqlite:////tmp/receivables-test.db")
os.environ.setdefault("SECRET_KEY","test-only-secret-key-that-is-long-enough")
os.environ.setdefault("REQUIRE_EMAIL_VERIFICATION","false")
from main import app, SessionLocal, User, LoginAttempt, Document, hash_password, validate_document_signature, totp_code

def test_workspace_invoice_payment_task_and_reports():
    client=TestClient(app,base_url="https://testserver")
    token=client.get("/api/csrf").json()["csrf"]
    headers={"X-CSRF-Token":token}
    reg=client.post("/api/register",headers=headers,json={"name":"Test Owner","email":"owner@example.test","password":"a-very-long-test-password","workspace":"Test Co"})
    assert reg.status_code==200,reg.text
    inv=client.post("/api/invoices",headers=headers,json={"invoice_number":"T-001","buyer_name":"Buyer One","amount":"1000","due_date":"2026-12-01","notes":"Missing POD"})
    assert inv.status_code==200,inv.text
    assert inv.json()["blocker"]=="Missing POD"
    task=client.post("/api/tasks",headers=headers,json={"title":"Collect POD","invoice_id":inv.json()["id"],"due_date":"2026-12-02","priority":"High"})
    assert task.status_code==200,task.text
    payment=client.post("/api/payments",headers=headers,json={"invoice_id":inv.json()["id"],"amount":"400","paid_on":"2026-11-30","reference":"UTR-1","method":"NEFT"})
    assert payment.status_code==200,payment.text
    assert payment.json()["balance"]==600
    rec=client.get("/api/reconciliation").json()
    assert rec["paid_total"]==400
    assert rec["balance_total"]==600
    assert client.get("/api/dashboard").json()["total"]==600
    buyers=client.get("/api/buyers").json()["buyers"]
    assert buyers[0]["outstanding"]==600
    assert client.get("/api/tasks").json()["tasks"][0]["title"]=="Collect POD"
    summary=client.get("/api/reports/summary").json()
    assert summary["outstanding"]==600
    assert summary["open_invoice_count"]==1
    assert summary["resolved_invoice_count"]==0
    assert summary["unassigned_open_invoice_count"]==1
    assert summary["task_total"]==1 and summary["task_open"]==1
    assert summary["open_invoices_with_active_tasks"]==1
    assert summary["resolution_task_coverage"]==100
    assert client.get("/api/team").json()["members"][0]["role"]=="owner"
    draft=client.post("/api/communications/draft",headers=headers,json={"invoice_id":inv.json()["id"],"purpose":"payment_status"})
    assert draft.status_code==200 and draft.json()["sent"] is False
    assert "T-001" in draft.json()["subject"]
    assert "outstanding" in client.get("/api/reports/export.csv").text
    docs=client.get("/api/documents?invoice_id="+str(inv.json()["id"])).json()
    assert docs["documents"]==[]
    spoofed=client.post("/api/documents/presign",headers=headers,json={"invoice_id":inv.json()["id"],"filename":"payload.exe","content_type":"application/pdf","size_bytes":1024})
    assert spoofed.status_code==415
    presign=client.post("/api/documents/presign",headers=headers,json={"invoice_id":inv.json()["id"],"filename":"pod.pdf","content_type":"application/pdf","size_bytes":1024})
    assert presign.status_code==503  # CI intentionally has no object-storage credentials
    other=TestClient(app,base_url="https://testserver")
    other_token=other.get("/api/csrf").json()["csrf"]
    other.post("/api/register",headers={"X-CSRF-Token":other_token},json={"name":"Other Owner","email":"other@example.test","password":"another-isolated-password","workspace":"Other Co"})
    assert other.get("/api/invoices").json()["invoices"]==[]

def test_payment_cannot_exceed_balance():
    client=TestClient(app,base_url="https://testserver")
    token=client.get("/api/csrf").json()["csrf"]
    headers={"X-CSRF-Token":token}
    client.post("/api/register",headers=headers,json={"name":"Second Owner","email":"second@example.test","password":"another-long-test-password","workspace":"Second Co"})
    inv=client.post("/api/invoices",headers=headers,json={"invoice_number":"T-002","buyer_name":"Buyer Two","amount":"50","due_date":"2026-12-01"})
    assert inv.status_code==200
    over=client.post("/api/payments",headers=headers,json={"invoice_id":inv.json()["id"],"amount":"51","paid_on":"2026-11-30"})
    assert over.status_code==400

def test_mutations_require_csrf():
    client=TestClient(app,base_url="https://testserver")
    response=client.post("/api/register",json={"name":"No CSRF","email":"csrf@example.test","password":"long-enough-password"})
    assert response.status_code==403


def test_document_listing_checks_invoice_ownership_and_draft_type():
    client=TestClient(app,base_url="https://testserver")
    token=client.get("/api/csrf").json()["csrf"]
    headers={"X-CSRF-Token":token}
    reg=client.post("/api/register",headers=headers,json={"name":"Document Owner","email":"docs-owner@example.test","password":"document-owner-long-password","workspace":"Docs Co"})
    assert reg.status_code==200,reg.text
    missing=client.get("/api/documents?invoice_id=987654321")
    assert missing.status_code==404
    invalid=client.post("/api/communications/draft",headers=headers,json={"purpose":"send_money_now"})
    assert invalid.status_code==400

 
def test_csv_export_neutralizes_spreadsheet_formulas():
    client=TestClient(app,base_url="https://testserver")
    token=client.get("/api/csrf").json()["csrf"]
    headers={"X-CSRF-Token":token}
    reg=client.post("/api/register",headers=headers,json={"name":"CSV Owner","email":"csv-owner@example.test","password":"csv-owner-long-password","workspace":"CSV Co"})
    assert reg.status_code==200,reg.text
    inv=client.post("/api/invoices",headers=headers,json={"invoice_number":"=1+1","buyer_name":"+SUM(1,1)","amount":"100","due_date":"2026-12-01"})
    assert inv.status_code==200,inv.text
    exported=client.get("/api/reports/export.csv").text
    assert "'=1+1" in exported
    assert "'+SUM(1,1)" in exported

 
def test_viewer_role_cannot_create_invoices():
    owner=TestClient(app,base_url="https://testserver")
    owner_token=owner.get("/api/csrf").json()["csrf"]
    owner_headers={"X-CSRF-Token":owner_token}
    reg=owner.post("/api/register",headers=owner_headers,json={"name":"Role Owner","email":"role-owner@example.test","password":"role-owner-long-password","workspace":"Role Co"})
    assert reg.status_code==200,reg.text
    with SessionLocal() as db:
        workspace_user=db.query(User).filter(User.email=="role-owner@example.test").one()
        viewer=User(workspace_id=workspace_user.workspace_id,email="role-viewer@example.test",full_name="Read Only",password_hash=hash_password("role-viewer-long-password"),role="viewer")
        db.add(viewer)
        db.commit()
    client=TestClient(app,base_url="https://testserver")
    token=client.get("/api/csrf").json()["csrf"]
    login=client.post("/api/login",headers={"X-CSRF-Token":token},json={"email":"role-viewer@example.test","password":"role-viewer-long-password"})
    assert login.status_code==200,login.text
    denied=client.post("/api/invoices",headers={"X-CSRF-Token":token},json={"invoice_number":"VIEW-1","buyer_name":"Buyer","amount":"100","due_date":"2026-12-03"})
    assert denied.status_code==403
    denied_invite=client.post("/api/team/invitations",headers={"X-CSRF-Token":token},json={"email":"unauthorized@example.test","role":"member"})
    assert denied_invite.status_code==403
    assert client.get("/api/invoices").status_code==200
    denied_task=client.post("/api/tasks",headers={"X-CSRF-Token":token},json={"title":"Viewer task","due_date":"2026-12-10"})
    assert denied_task.status_code==403
    denied_payment=client.post("/api/payments",headers={"X-CSRF-Token":token},json={"invoice_id":1,"amount":"1","paid_on":"2026-12-05"})
    assert denied_payment.status_code==403
    denied_update=client.patch("/api/invoices/1",headers={"X-CSRF-Token":token},json={"notes":"unauthorized"})
    assert denied_update.status_code==403



def test_login_rate_limit_is_persisted_in_database():
    import hashlib
    from datetime import datetime, timezone
    client=TestClient(app,base_url="https://testserver")
    token=client.get("/api/csrf").json()["csrf"]
    headers={"X-CSRF-Token":token}
    reg=client.post("/api/register",headers=headers,json={"name":"Rate Owner","email":"rate-owner@example.test","password":"rate-owner-long-password","workspace":"Rate Co"})
    assert reg.status_code==200,reg.text
    subject=hashlib.sha256("testclient:rate-owner@example.test".encode("utf-8")).hexdigest()
    with SessionLocal() as db:
        for _ in range(10):
            db.add(LoginAttempt(subject_hash=subject,attempted_at=datetime.now(timezone.utc)))
        db.commit()
    blocked=client.post("/api/login",headers=headers,json={"email":"rate-owner@example.test","password":"rate-owner-long-password"})
    assert blocked.status_code==429

def test_document_signature_validation_rejects_mime_spoofing():
    assert validate_document_signature("application/pdf", b"%PDF-1.7 sample")
    assert validate_document_signature("image/png", bytes.fromhex("89504E470D0A1A0A") + b"data")
    assert validate_document_signature("image/jpeg", bytes.fromhex("FFD8FF") + b"data")
    assert validate_document_signature("image/webp", b"RIFFxxxxWEBPdata")
    assert validate_document_signature("application/vnd.openxmlformats-officedocument.wordprocessingml.document", b"PK\x03\x04data")
    assert validate_document_signature("text/csv", b"invoice,buyer,amount\n1,Buyer,100")
    assert not validate_document_signature("application/pdf", b"<html>not a PDF</html>")
    assert not validate_document_signature("image/png", b"not an image")
    assert not validate_document_signature("text/csv", b"binary\x00payload")
    assert not validate_document_signature("application/octet-stream", b"anything")

def test_owner_can_create_single_use_invitation_and_member_can_accept():
    import uuid
    from urllib.parse import urlparse, parse_qs
    client=TestClient(app,base_url="https://testserver")
    token=client.get("/api/csrf").json()["csrf"]
    headers={"X-CSRF-Token":token}
    owner_email=f"smtp-owner-{uuid.uuid4().hex}@example.test"
    reg=client.post("/api/register",headers=headers,json={"name":"Invite Owner","email":owner_email,"password":"invite-owner-long-password","workspace":"Invite Co"})
    assert reg.status_code==200,reg.text
    created=client.post("/api/team/invitations",headers=headers,json={"email":"smtp-only-invitation-test@example.test","role":"member"})
    assert created.status_code==200,created.text
    invite_token=parse_qs(urlparse(created.json()["invite_url"]).query)["invite"][0]
    preview=client.get("/api/team/invitations/preview/"+invite_token)
    assert preview.status_code==200
    assert preview.json()["workspace"]=="Invite Co"
    assert preview.json()["email"]=="smtp-only-invitation-test@example.test"
    accepted=client.post("/api/team/invitations/accept",headers=headers,json={"token":invite_token,"name":"New Member","email":"smtp-only-invitation-test@example.test","password":"new-member-long-password"})
    assert accepted.status_code==200,accepted.text
    assert accepted.json()["user"]["workspace"]=="Invite Co"
    with SessionLocal() as db:
        member=db.query(User).filter(User.email=="smtp-only-invitation-test@example.test").one()
        assert member.role=="member"
    again=client.post("/api/team/invitations/accept",headers=headers,json={"token":invite_token,"name":"New Member","email":"smtp-only-invitation-test@example.test","password":"new-member-long-password"})
    assert again.status_code==404


def test_password_length_is_bounded_for_authentication():
    client=TestClient(app,base_url="https://testserver")
    token=client.get("/api/csrf").json()["csrf"]
    headers={"X-CSRF-Token":token}
    too_long="x"*129
    rejected_register=client.post("/api/register",headers=headers,json={"name":"Long Password","email":"long-password@example.test","password":too_long})
    assert rejected_register.status_code==400
    assert "128" in rejected_register.json()["detail"]
    rejected_login=client.post("/api/login",headers=headers,json={"email":"nobody@example.test","password":too_long})
    assert rejected_login.status_code==400


def test_resolution_priorities_are_workspace_scoped_and_explainable():
    client=TestClient(app,base_url="https://testserver")
    token=client.get("/api/csrf").json()["csrf"]
    headers={"X-CSRF-Token":token}
    reg=client.post("/api/register",headers=headers,json={"name":"Priority Owner","email":"priority-owner@example.test","password":"priority-owner-long-password","workspace":"Priority Co"})
    assert reg.status_code==200,reg.text
    overdue=client.post("/api/invoices",headers=headers,json={"invoice_number":"PRI-OVERDUE","buyer_name":"Buyer A","amount":"250000","due_date":"2026-10-01","blocker":"Missing POD"})
    assert overdue.status_code==200,overdue.text
    current=client.post("/api/invoices",headers=headers,json={"invoice_number":"PRI-CURRENT","buyer_name":"Buyer B","amount":"1000","due_date":"2026-12-20","blocker":"Unclassified","owner":"Asha"})
    assert current.status_code==200,current.text
    priorities=client.get("/api/resolution/priorities?limit=5")
    assert priorities.status_code==200,priorities.text
    data=priorities.json()
    assert len(data["items"])==2
    assert data["items"][0]["invoice_number"]=="PRI-OVERDUE"
    assert data["items"][0]["priority_score"]>data["items"][1]["priority_score"]
    assert "90" not in data["items"][0]["recommended_next_action"]
    assert data["items"][0]["reasons"]
    assert set(data["items"][0]["priority_components"])=={"overdue","blocker","amount","unassigned_owner","no_active_task"}
    assert sum(data["items"][0]["priority_components"].values())==data["items"][0]["priority_score"]
    assert "not AI predictions" in data["scoring_note"]
    assert client.get("/api/resolution/priorities?limit=1000").json()["items"]
    other=TestClient(app,base_url="https://testserver")
    other_token=other.get("/api/csrf").json()["csrf"]
    other.post("/api/register",headers={"X-CSRF-Token":other_token},json={"name":"Isolated Owner","email":"priority-other@example.test","password":"priority-other-long-password","workspace":"Other Priority Co"})
    assert other.get("/api/resolution/priorities").json()["items"]==[]


def test_registration_and_invitation_reject_malformed_emails():
    client=TestClient(app,base_url="https://testserver")
    token=client.get("/api/csrf").json()["csrf"]
    headers={"X-CSRF-Token":token}
    bad_register=client.post("/api/register",headers=headers,json={"name":"Bad Email","email":"person@","password":"a-long-password-for-tests"})
    assert bad_register.status_code==400
    reg=client.post("/api/register",headers=headers,json={"name":"Invite Owner","email":"email-guard-owner@example.test","password":"email-guard-owner-long-password","workspace":"Email Guard"})
    assert reg.status_code==200,reg.text
    bad_invite=client.post("/api/team/invitations",headers=headers,json={"email":"broken@","role":"member"})
    assert bad_invite.status_code==400


def test_document_download_fails_closed_and_is_workspace_scoped(monkeypatch):
    monkeypatch.delenv("CLAMD_HOST",raising=False)
    owner=TestClient(app,base_url="https://testserver")
    token=owner.get("/api/csrf").json()["csrf"]
    headers={"X-CSRF-Token":token}
    reg=owner.post("/api/register",headers=headers,json={"name":"Vault Owner","email":"vault-owner@example.test","password":"vault-owner-long-password","workspace":"Vault Co"})
    assert reg.status_code==200,reg.text
    invoice=owner.post("/api/invoices",headers=headers,json={"invoice_number":"VAULT-1","buyer_name":"Buyer","amount":"1000","due_date":"2026-12-20"})
    assert invoice.status_code==200,invoice.text
    with SessionLocal() as db:
        user=db.query(User).filter(User.email=="vault-owner@example.test").one()
        doc=Document(workspace_id=user.workspace_id,invoice_id=invoice.json()["id"],uploaded_by=user.id,object_key=f"workspaces/{user.workspace_id}/invoices/{invoice.json()['id']}/sample.pdf",filename="sample.pdf",content_type="application/pdf",size_bytes=100,scan_status="quarantined")
        db.add(doc)
        db.commit()
        document_id=doc.id
    assert owner.get(f"/api/documents/{document_id}/download").status_code==423
    scan=owner.post(f"/api/documents/{document_id}/scan",headers=headers)
    assert scan.status_code==503
    other=TestClient(app,base_url="https://testserver")
    other_token=other.get("/api/csrf").json()["csrf"]
    other_headers={"X-CSRF-Token":other_token}
    other_reg=other.post("/api/register",headers=other_headers,json={"name":"Other Vault Owner","email":"other-vault-owner@example.test","password":"other-vault-owner-long-password","workspace":"Other Vault"})
    assert other_reg.status_code==200,other_reg.text
    assert other.get(f"/api/documents/{document_id}/download").status_code==404
    assert other.delete(f"/api/documents/{document_id}",headers=other_headers).status_code==404
    assert other.get(f"/api/documents?invoice_id={invoice.json()['id']}").status_code==404


def test_totp_mfa_is_required_and_valid_code_allows_sign_in():
    import base64
    client=TestClient(app,base_url="https://testserver")
    token=client.get("/api/csrf").json()["csrf"]
    headers={"X-CSRF-Token":token}
    reg=client.post("/api/register",headers=headers,json={"name":"MFA Owner","email":"mfa-owner@example.test","password":"mfa-owner-long-password","workspace":"MFA Co"})
    assert reg.status_code==200,reg.text
    secret=base64.b32encode(b"receivables-resolution-mfa-test-secret").decode("ascii").rstrip("=")
    with SessionLocal() as db:
        user=db.query(User).filter(User.email=="mfa-owner@example.test").one()
        user.mfa_secret=secret
        user.mfa_enabled=True
        db.commit()
    fresh=TestClient(app,base_url="https://testserver")
    csrf=fresh.get("/api/csrf").json()["csrf"]
    login_headers={"X-CSRF-Token":csrf}
    missing=fresh.post("/api/login",headers=login_headers,json={"email":"mfa-owner@example.test","password":"mfa-owner-long-password"})
    assert missing.status_code==401
    valid=fresh.post("/api/login",headers=login_headers,json={"email":"mfa-owner@example.test","password":"mfa-owner-long-password","totp":totp_code(secret)})
    assert valid.status_code==200,valid.text


def test_password_reset_is_single_use_and_revokes_existing_sessions(monkeypatch):
    import re
    import main
    sent=[]
    monkeypatch.setattr(main,"email_delivery_configured",lambda:True)
    monkeypatch.setattr(main,"send_transactional_email",lambda to,subject,body:sent.append((to,subject,body)))
    client=TestClient(app,base_url="https://testserver")
    csrf=client.get("/api/csrf").json()["csrf"]
    headers={"X-CSRF-Token":csrf}
    reg=client.post("/api/register",headers=headers,json={"name":"Recovery Owner","email":"recovery-owner@example.test","password":"recovery-old-password","workspace":"Recovery Co"})
    assert reg.status_code==200,reg.text
    assert client.get("/api/me").status_code==200
    requested=client.post("/api/auth/password-reset/request",headers=headers,json={"email":"recovery-owner@example.test"})
    assert requested.status_code==200,requested.text
    assert len(sent)==1
    match=re.search(r"\?reset=([A-Za-z0-9_-]+)",sent[0][2])
    assert match
    reset_token=match.group(1)
    confirmed=client.post("/api/auth/password-reset/confirm",headers=headers,json={"token":reset_token,"password":"recovery-new-password"})
    assert confirmed.status_code==200,confirmed.text
    assert client.get("/api/me").status_code==401
    replay=client.post("/api/auth/password-reset/confirm",headers=headers,json={"token":reset_token,"password":"recovery-another-password"})
    assert replay.status_code==400
    new_client=TestClient(app,base_url="https://testserver")
    new_csrf=new_client.get("/api/csrf").json()["csrf"]
    signed_in=new_client.post("/api/login",headers={"X-CSRF-Token":new_csrf},json={"email":"recovery-owner@example.test","password":"recovery-new-password"})
    assert signed_in.status_code==200,signed_in.text


def test_password_reset_fails_closed_without_email_delivery(monkeypatch):
    import main
    monkeypatch.setattr(main,"email_delivery_configured",lambda:False)
    client=TestClient(app,base_url="https://testserver")
    csrf=client.get("/api/csrf").json()["csrf"]
    response=client.post("/api/auth/password-reset/request",headers={"X-CSRF-Token":csrf},json={"email":"nobody@example.test"})
    assert response.status_code==503


def test_ai_analysis_fails_clearly_when_provider_is_not_configured(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY",raising=False)
    client=TestClient(app,base_url="https://testserver")
    csrf=client.get("/api/csrf").json()["csrf"]
    headers={"X-CSRF-Token":csrf}
    reg=client.post("/api/register",headers=headers,json={"name":"AI Owner","email":"ai-owner@example.test","password":"ai-owner-long-password","workspace":"AI Co"})
    assert reg.status_code==200,reg.text
    response=client.post("/api/intelligence/analysis",headers=headers,json={})
    assert response.status_code==503
    assert "OPENAI_API_KEY" in response.json()["detail"]


def test_large_document_metadata_supports_files_above_two_gibibytes(monkeypatch):
    class FakeStorage:
        def generate_presigned_url(self,*args,**kwargs):
            return "https://storage.example.test/upload"
    monkeypatch.setattr("main.storage_client",lambda:FakeStorage())
    client=TestClient(app,base_url="https://testserver")
    csrf=client.get("/api/csrf").json()["csrf"]
    headers={"X-CSRF-Token":csrf}
    reg=client.post("/api/register",headers=headers,json={"name":"Large File Owner","email":"large-file-owner@example.test","password":"large-file-owner-long-password","workspace":"Large File Co"})
    assert reg.status_code==200,reg.text
    invoice=client.post("/api/invoices",headers=headers,json={"invoice_number":"LARGE-1","buyer_name":"Buyer","amount":"1000","due_date":"2026-12-20"})
    assert invoice.status_code==200,invoice.text
    size=5*1024*1024*1024
    response=client.post("/api/documents/presign",headers=headers,json={"invoice_id":invoice.json()["id"],"filename":"large.pdf","content_type":"application/pdf","size_bytes":size})
    assert response.status_code==200,response.text
    with SessionLocal() as db:
        document=db.query(Document).filter(Document.filename=="large.pdf").one()
        assert document.size_bytes==size
    too_large=client.post("/api/documents/presign",headers=headers,json={"invoice_id":invoice.json()["id"],"filename":"too-large.pdf","content_type":"application/pdf","size_bytes":size+1})
    assert too_large.status_code==413


def test_mfa_recovery_code_is_single_use():
    import base64
    import main
    client=TestClient(app,base_url="https://testserver")
    csrf=client.get("/api/csrf").json()["csrf"]
    headers={"X-CSRF-Token":csrf}
    reg=client.post("/api/register",headers=headers,json={"name":"MFA Backup Owner","email":"mfa-backup@example.test","password":"mfa-backup-long-password","workspace":"MFA Backup Co"})
    assert reg.status_code==200,reg.text
    secret=base64.b32encode(b"mfa-recovery-test-key").decode("ascii").rstrip("=")
    with SessionLocal() as db:
        user=db.query(User).filter(User.email=="mfa-backup@example.test").one()
        user.mfa_pending_secret=secret
        db.commit()
    enabled=client.post("/api/security/mfa/confirm",headers=headers,json={"code":main.totp_code(secret)})
    assert enabled.status_code==200,enabled.text
    codes=enabled.json()["recovery_codes"]
    assert len(codes)==10
    fresh=TestClient(app,base_url="https://testserver")
    fresh_csrf=fresh.get("/api/csrf").json()["csrf"]
    login=fresh.post("/api/login",headers={"X-CSRF-Token":fresh_csrf},json={"email":"mfa-backup@example.test","password":"mfa-backup-long-password","totp":codes[0]})
    assert login.status_code==200,login.text
    replay=TestClient(app,base_url="https://testserver")
    replay_csrf=replay.get("/api/csrf").json()["csrf"]
    rejected=replay.post("/api/login",headers={"X-CSRF-Token":replay_csrf},json={"email":"mfa-backup@example.test","password":"mfa-backup-long-password","totp":codes[0]})
    assert rejected.status_code==401


def test_root_supports_head_for_platform_health_checks():
    client=TestClient(app,base_url="https://testserver")
    response=client.head("/")
    assert response.status_code==200


def test_team_invitation_uses_smtp_when_configured(monkeypatch):
    import main
    import uuid
    sent=[]
    monkeypatch.setattr(main,"email_delivery_configured",lambda:True)
    monkeypatch.setattr(main,"send_transactional_email",lambda to,subject,body:sent.append((to,subject,body)))
    client=TestClient(app,base_url="https://testserver")
    csrf=client.get("/api/csrf").json()["csrf"]
    headers={"X-CSRF-Token":csrf}
    reg=client.post("/api/register",headers=headers,json={"name":"Invite Owner","email":"invite-owner@example.test","password":"invite-owner-long-password","workspace":"Invite Co"})
    assert reg.status_code==200,reg.text
    invitee=f"smtp-invite-{uuid.uuid4().hex}@example.test"
    response=client.post("/api/team/invitations",headers=headers,json={"email":invitee,"role":"member"})
    assert response.status_code==200,response.text
    assert response.json()["delivery"]=="email"
    assert sent and sent[0][0]==invitee
    assert response.json()["invite_url"] in sent[0][2]


def test_email_verification_is_required_and_single_use(monkeypatch):
    import main, re, uuid
    sent=[]
    monkeypatch.setenv("REQUIRE_EMAIL_VERIFICATION","true")
    monkeypatch.setattr(main,"email_delivery_configured",lambda:True)
    monkeypatch.setattr(main,"send_transactional_email",lambda to,subject,body:sent.append((to,subject,body)))
    email=f"verify-{uuid.uuid4().hex}@example.test"
    client=TestClient(app,base_url="https://testserver")
    csrf=client.get("/api/csrf").json()["csrf"]
    headers={"X-CSRF-Token":csrf}
    registered=client.post("/api/register",headers=headers,json={"name":"Verified Owner","email":email,"password":"verified-owner-long-password","workspace":"Verify Co"})
    assert registered.status_code==200,registered.text
    assert registered.json()["verification_required"] is True
    assert client.get("/api/me").status_code==401
    blocked=client.post("/api/login",headers=headers,json={"email":email,"password":"verified-owner-long-password"})
    assert blocked.status_code==403
    match=re.search(r"\?verify=([A-Za-z0-9_-]+)",sent[0][2])
    assert match
    verification=client.post("/api/auth/email-verification/confirm",headers=headers,json={"token":match.group(1)})
    assert verification.status_code==200,verification.text
    signed_in=client.post("/api/login",headers=headers,json={"email":email,"password":"verified-owner-long-password"})
    assert signed_in.status_code==200,signed_in.text
    replay=client.post("/api/auth/email-verification/confirm",headers=headers,json={"token":match.group(1)})
    assert replay.status_code==400


def test_registration_fails_closed_when_email_verification_has_no_smtp(monkeypatch):
    import main, uuid
    monkeypatch.setenv("REQUIRE_EMAIL_VERIFICATION","true")
    monkeypatch.setattr(main,"email_delivery_configured",lambda:False)
    email=f"no-smtp-{uuid.uuid4().hex}@example.test"
    client=TestClient(app,base_url="https://testserver")
    csrf=client.get("/api/csrf").json()["csrf"]
    response=client.post("/api/register",headers={"X-CSRF-Token":csrf},json={"name":"No SMTP","email":email,"password":"no-smtp-long-password"})
    assert response.status_code==503
    with SessionLocal() as db:
        assert db.query(User).filter(User.email==email).first() is None


def test_document_upload_requires_clean_clamav_scan_before_download(monkeypatch):
    import io, sys, types, main
    payload=b"%PDF-1.7 test document"

    class FakeStorage:
        def generate_presigned_url(self,*args,**kwargs):
            return "https://storage.example.test/document"
        def head_object(self,**kwargs):
            return {"ContentLength":len(payload),"ContentType":"application/pdf"}
        def get_object(self,**kwargs):
            return {"Body":io.BytesIO(payload)}

    scan_results=iter(["OK","FOUND"])
    class FakeClamd:
        def ping(self):
            return "PONG"
        def instream(self,stream):
            assert stream.read()==payload
            status=next(scan_results)
            return {"stream":(status,"test result")}

    monkeypatch.setenv("CLAMD_HOST","clamd.internal")
    monkeypatch.setattr(main,"storage_client",lambda:FakeStorage())
    monkeypatch.setitem(sys.modules,"clamd",types.SimpleNamespace(ClamdNetworkSocket=lambda **kwargs:FakeClamd()))

    client=TestClient(app,base_url="https://testserver")
    csrf=client.get("/api/csrf").json()["csrf"]
    headers={"X-CSRF-Token":csrf}
    reg=client.post("/api/register",headers=headers,json={"name":"Scan Owner","email":"scan-owner@example.test","password":"scan-owner-long-password","workspace":"Scan Co"})
    assert reg.status_code==200,reg.text
    invoice=client.post("/api/invoices",headers=headers,json={"invoice_number":"SCAN-1","buyer_name":"Buyer","amount":"1000","due_date":"2026-12-20"})
    assert invoice.status_code==200,invoice.text

    clean_upload=client.post("/api/documents/presign",headers=headers,json={"invoice_id":invoice.json()["id"],"filename":"clean.pdf","content_type":"application/pdf","size_bytes":len(payload)})
    assert clean_upload.status_code==200,clean_upload.text
    clean_id=clean_upload.json()["document_id"]
    completed=client.post(f"/api/documents/{clean_id}/complete",headers=headers)
    assert completed.status_code==200 and completed.json()["scan_status"]=="quarantined"
    assert client.get(f"/api/documents/{clean_id}/download").status_code==423
    scanned=client.post(f"/api/documents/{clean_id}/scan",headers=headers)
    assert scanned.status_code==200 and scanned.json()["scan_status"]=="clean"
    downloaded=client.get(f"/api/documents/{clean_id}/download")
    assert downloaded.status_code==200
    assert downloaded.json()["url"]=="https://storage.example.test/document"

    infected_upload=client.post("/api/documents/presign",headers=headers,json={"invoice_id":invoice.json()["id"],"filename":"infected.pdf","content_type":"application/pdf","size_bytes":len(payload)})
    assert infected_upload.status_code==200,infected_upload.text
    infected_id=infected_upload.json()["document_id"]
    assert client.post(f"/api/documents/{infected_id}/complete",headers=headers).status_code==200
    infected_scan=client.post(f"/api/documents/{infected_id}/scan",headers=headers)
    assert infected_scan.status_code==200 and infected_scan.json()["scan_status"]=="infected"
    assert client.get(f"/api/documents/{infected_id}/download").status_code==423


def test_ai_portfolio_analysis_uses_only_anonymized_aggregates(monkeypatch):
    import json, main
    monkeypatch.setenv("NEON_AI_GATEWAY_TOKEN","test-gateway-token")
    monkeypatch.setenv("NEON_AI_GATEWAY_BASE_URL","https://gateway.example.test")
    monkeypatch.delenv("OPENAI_API_KEY",raising=False)
    monkeypatch.delenv("OPENAI_BASE_URL",raising=False)
    captured={}

    class FakeResponse:
        def __enter__(self):
            return self
        def __exit__(self,*args):
            return False
        def read(self,limit):
            return json.dumps({"choices":[{"message":{"content":"Prioritize overdue balances and assign clear owners."}}]}).encode()

    def fake_urlopen(request,timeout):
        captured["payload"]=json.loads(request.data.decode())
        captured["authorization"]=request.headers.get("Authorization")
        captured["url"]=request.full_url
        return FakeResponse()

    monkeypatch.setattr(main.urllib.request,"urlopen",fake_urlopen)
    client=TestClient(app,base_url="https://testserver")
    csrf=client.get("/api/csrf").json()["csrf"]
    headers={"X-CSRF-Token":csrf}
    reg=client.post("/api/register",headers=headers,json={"name":"AI Test Owner","email":"ai-success@example.test","password":"ai-success-long-password","workspace":"AI Test Co"})
    assert reg.status_code==200,reg.text
    invoice=client.post("/api/invoices",headers=headers,json={"invoice_number":"PRIVATE-INV-01","buyer_name":"Confidential Buyer","amount":"1500","due_date":"2026-12-01"})
    assert invoice.status_code==200,invoice.text
    response=client.post("/api/intelligence/analysis",headers=headers,json={})
    assert response.status_code==200,response.text
    assert "Prioritize overdue balances" in response.json()["analysis"]
    assert captured["authorization"]=="Bearer test-gateway-token"
    assert captured["url"]=="https://gateway.example.test/v1/chat/completions"
    user_message=captured["payload"]["messages"][1]["content"]
    assert "Confidential Buyer" not in user_message
    assert "PRIVATE-INV-01" not in user_message
    assert "outstanding_total" in user_message


def test_team_invitation_email_failure_is_reported_and_link_invalidated(monkeypatch):
    import main
    monkeypatch.setattr(main,"email_delivery_configured",lambda:True)
    def fail_email(*args,**kwargs):
        raise RuntimeError("SMTP unavailable")
    monkeypatch.setattr(main,"send_transactional_email",fail_email)
    client=TestClient(app,base_url="https://testserver")
    csrf=client.get("/api/csrf").json()["csrf"]
    headers={"X-CSRF-Token":csrf}
    reg=client.post("/api/register",headers=headers,json={"name":"SMTP Owner","email":"smtp-failure-owner@example.test","password":"smtp-failure-owner-long-password","workspace":"SMTP Failure Co"})
    assert reg.status_code==200,reg.text
    response=client.post("/api/team/invitations",headers=headers,json={"email":"smtp-failure-member@example.test","role":"member"})
    assert response.status_code==503
    with SessionLocal() as db:
        invitation=db.query(main.TeamInvitation).filter(main.TeamInvitation.email=="smtp-failure-member@example.test").one()
        assert main.utc_datetime(invitation.expires_at) <= main.datetime.now(main.timezone.utc)
