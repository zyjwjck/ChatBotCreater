"""Tests for user auth: register, login, JWT, workspace isolation."""
from src.service.auth import hash_password, verify_password, create_access_token, decode_token


class TestPasswordHashing:
    def test_hash_and_verify(self):
        h = hash_password("test123")
        assert h != "test123"
        assert verify_password("test123", h)
        assert not verify_password("wrong", h)

    def test_different_hashes(self):
        assert hash_password("same") != hash_password("same")


class TestJWT:
    def test_create_and_decode(self):
        token = create_access_token({"user_id": "u1", "workspace_id": "ws1", "role": "owner"})
        payload = decode_token(token)
        assert payload["user_id"] == "u1"
        assert payload["workspace_id"] == "ws1"
        assert payload["role"] == "owner"

    def test_invalid_token(self):
        import pytest
        from fastapi import HTTPException
        with pytest.raises(HTTPException):
            decode_token("invalid.token.here")


class TestAuthAPI:
    def test_register(self, client):
        resp = client.post("/api/auth/register", json={
            "email": "test1@example.com", "password": "pass123"
        })
        assert resp.status_code == 200
        data = resp.json()
        assert "token" in data
        assert data["email"] == "test1@example.com"

    def test_duplicate_email_rejected(self, client):
        client.post("/api/auth/register", json={
            "email": "test2@example.com", "password": "pass123"
        })
        resp = client.post("/api/auth/register", json={
            "email": "test2@example.com", "password": "pass456"
        })
        assert resp.status_code == 400

    def test_login(self, client):
        client.post("/api/auth/register", json={
            "email": "test3@example.com", "password": "pass123"
        })
        resp = client.post("/api/auth/login", json={
            "email": "test3@example.com", "password": "pass123"
        })
        assert resp.status_code == 200
        assert "token" in resp.json()

    def test_wrong_password(self, client):
        client.post("/api/auth/register", json={
            "email": "test4@example.com", "password": "pass123"
        })
        resp = client.post("/api/auth/login", json={
            "email": "test4@example.com", "password": "wrong"
        })
        assert resp.status_code == 401

    def test_protected_endpoint_no_token(self, client):
        resp = client.get("/api/chatbots")
        assert resp.status_code == 401

    def test_protected_endpoint_with_token(self, client):
        reg = client.post("/api/auth/register", json={
            "email": "test5@example.com", "password": "pass123"
        })
        token = reg.json()["token"]
        resp = client.get("/api/chatbots", headers={"Authorization": f"Bearer {token}"})
        assert resp.status_code == 200


class TestWorkspaceIsolation:
    def test_cross_workspace_invisible(self, client):
        reg1 = client.post("/api/auth/register", json={
            "email": "ws1@example.com", "password": "pass"
        })
        token1 = reg1.json()["token"]
        client.post("/api/chatbots", json={"name": "bot_ws1", "config": {}},
                    headers={"Authorization": f"Bearer {token1}"})

        reg2 = client.post("/api/auth/register", json={
            "email": "ws2@example.com", "password": "pass"
        })
        token2 = reg2.json()["token"]
        resp = client.get("/api/chatbots", headers={"Authorization": f"Bearer {token2}"})
        bots = resp.json()
        assert all(b["name"] != "bot_ws1" for b in bots)