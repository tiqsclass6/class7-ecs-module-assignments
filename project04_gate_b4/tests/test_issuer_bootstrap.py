from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_fresh_issuer_deploy_installs_gateway_and_reviewer_secrets():
    script = (ROOT / "scripts" / "deploy_classroom_issuer.sh").read_text()
    assert "seir/m3/project04/b3/gateway-client" in script
    assert "seir/m3/project04/b3/reviewer-client" in script
    assert "GATEWAY_CLIENT_SECRET_ARN" in script
    assert "REVIEWER_CLIENT_SECRET_ARN" in script
    assert "GATEWAY_CLIENT_ID" in script
    assert "REVIEWER_CLIENT_ID" in script
