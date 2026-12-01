from src.main import lexical_support


def test_claim_requires_textual_support():
    coverage, accepted = lexical_support("students report slow exports", "Several students report slow exports every day.")
    assert coverage >= 0.45
    assert accepted


def test_unrelated_evidence_does_not_support_claim():
    _, accepted = lexical_support("students report slow exports", "The product has a blue dashboard.")
    assert not accepted
