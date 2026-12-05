from pathlib import Path

def test_frontend_uses_in_app_dialogs_not_browser_blocking_prompts():
    source = (Path(__file__).parents[1] / "static" / "app.js").read_text(encoding="utf-8")
    assert "uiNotice" in source
    assert "uiAsk" in source
    assert "alert(" not in source
    assert "prompt(" not in source
    assert "confirm(" not in source

def test_invoice_upload_is_client_side_and_requires_human_review():
    source = (Path(__file__).parents[1] / "static" / "app.js").read_text(encoding="utf-8")
    assert "Please verify every value before saving." in source
    assert "Reading this file locally in your browser." in source

def test_frontend_supports_workspace_invitation_acceptance_and_manual_sharing():
    source = (Path(__file__).parents[1] / "static" / "app.js").read_text(encoding="utf-8")
    assert "/api/team/invitations/preview/" in source
    assert "/api/team/invitations/accept" in source
    assert "/api/team/invitations" in source
    assert "Copy invitation link" in source


def test_frontend_exposes_password_recovery_mfa_and_optional_ai_review():
    source = (Path(__file__).parents[1] / "static" / "app.js").read_text(encoding="utf-8")
    html = (Path(__file__).parents[1] / "static" / "index.html").read_text(encoding="utf-8")
    assert "/api/auth/password-reset/request" in source
    assert "/api/auth/password-reset/confirm" in source
    assert "/api/security/mfa/setup" in source
    assert "/api/security/mfa/confirm" in source
    assert "/api/intelligence/analysis" in source
    assert "passwordResetConfirmDialog" in html
    assert 'data-view="security"' in html
    assert "ai-review-card" in html


def test_large_invoice_files_can_be_attached_after_manual_entry():
    source = (Path(__file__).parents[1] / "static" / "app.js").read_text(encoding="utf-8")
    html = (Path(__file__).parents[1] / "static" / "index.html").read_text(encoding="utf-8")
    assert "PDFDataRangeTransport" in source
    assert "rangeChunkSize:65536" in source
    assert 'first "+pagesReviewed+" of "+totalPages+" pages' in source
    assert "12*1024*1024" not in source
    assert "larger files attach after saving" in html


def test_mfa_recovery_codes_are_presented_once_in_security_ui():
    source = (Path(__file__).parents[1] / "static" / "app.js").read_text(encoding="utf-8")
    assert "Save these ten single-use recovery codes now" in source
    assert "copyMfaRecovery" in source


def test_large_pdf_extraction_uses_range_reads_and_caps_auto_fill_pages():
    source = (Path(__file__).parents[1] / "static" / "app.js").read_text(encoding="utf-8")
    assert "file.slice(begin,end).arrayBuffer()" in source
    assert "disableStream:true" in source
    assert "Math.min(totalPages,20)" in source
    assert "await doc.destroy()" in source

def test_frontend_handles_email_verification_links_and_resend():
    source = (Path(__file__).parents[1] / "static" / "app.js").read_text(encoding="utf-8")
    assert 'get("verify")' in source
    assert "/api/auth/email-verification/confirm" in source
    assert "/api/auth/email-verification/resend" in source
    assert "Resend verification email" in source
