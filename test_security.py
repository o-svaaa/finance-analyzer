from app.security import create_token, decode_token, hash_password, verify_password


def test_password_is_hashed_and_verified():
    stored = hash_password("secret123")
    assert "secret123" not in stored
    assert verify_password("secret123", stored)
    assert not verify_password("wrong", stored)


def test_same_password_gives_different_hashes():
    assert hash_password("secret123") != hash_password("secret123")


def test_token_roundtrip_and_garbage():
    assert decode_token(create_token(42)) == 42
    assert decode_token("not-a-token") is None
