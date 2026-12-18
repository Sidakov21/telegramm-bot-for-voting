from app.security import hash_voter_id


def test_hash_is_stable_and_not_raw_id():
    secret = "secret"
    h1 = hash_voter_id(42, secret)
    h2 = hash_voter_id(42, secret)
    assert h1 == h2
    assert h1 != "42"
    assert len(h1) == 64
    assert hash_voter_id(42, "other") != h1
