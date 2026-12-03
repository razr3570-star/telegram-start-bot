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
    assert "Reading your file in this browser." in source

def test_frontend_supports_workspace_invitation_acceptance_and_manual_sharing():
    source = (Path(__file__).parents[1] / "static" / "app.js").read_text(encoding="utf-8")
    assert "/api/team/invitations/preview/" in source
    assert "/api/team/invitations/accept" in source
    assert "/api/team/invitations" in source
    assert "Copy invitation link" in source
