from mcpgw.core.audit import AuditLog
from mcpgw.core.wrapper import TokenBucket


def test_audit_chain_detects_edits():
    log = AuditLog()
    log.write("u1", "t", "allow", {})
    log.write("u2", "t", "deny", {"reason": "x"})
    assert log.verify()
    log.entries[0]["user"] = "someone-else"
    assert not log.verify()


def test_rate_limit_per_person():
    t = [0.0]
    b = TokenBucket(rate_per_minute=2, clock=lambda: t[0])
    assert b.take("a") and b.take("a") and not b.take("a")
    assert b.take("b")
    t[0] = 30.0
    assert b.take("a")
