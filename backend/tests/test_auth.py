import sqlite3

import pytest
from fastapi.testclient import TestClient

from app import create_app
from app.config import TestingConfig


@pytest.fixture()
def app(tmp_path):
    class IsolatedAuthConfig(TestingConfig):
        DATABASE_PATH = str(tmp_path / 'auth_test.db')
        UPLOAD_FOLDER = str(tmp_path / 'uploads')
        CHROMA_PERSIST_DIR = str(tmp_path / 'chroma_db')

    return create_app(IsolatedAuthConfig)


@pytest.fixture()
def anon_client(app):
    return TestClient(app)


def test_registration_hashes_password_and_rejects_duplicates(app, anon_client):
    reg_resp = anon_client.post(
        '/api/auth/register',
        json={
            'full_name': 'A. Sharma',
            'email': 'asharma@college.edu',
            'password': 'StrongPassword99',
            'institution': 'B.Tech CSE',
        },
    )
    assert reg_resp.status_code == 201
    body = reg_resp.json()
    assert body['token_type'] == 'bearer'
    assert body['access_token']
    assert body['user']['email'] == 'asharma@college.edu'
    assert 'password' not in body['user']
    assert 'password_hash' not in body['user']

    # Verify DB stored PBKDF2-SHA256 hash rather than plaintext
    conn = sqlite3.connect(app.state.config['DATABASE_PATH'])
    pw_hash = conn.execute(
        'SELECT password_hash FROM users WHERE email = ?', ('asharma@college.edu',)
    ).fetchone()[0]
    conn.close()
    assert pw_hash.startswith('pbkdf2_sha256$')
    assert 'StrongPassword99' not in pw_hash

    # Duplicate email rejected
    dup_resp = anon_client.post(
        '/api/auth/register',
        json={
            'full_name': 'Duplicate',
            'email': 'ASHARMA@college.edu',
            'password': 'AnotherPassword99',
        },
    )
    assert dup_resp.status_code == 400

    # Weak password rejected
    weak_resp = anon_client.post(
        '/api/auth/register',
        json={'full_name': 'Weak User', 'email': 'weak@college.edu', 'password': '123'},
    )
    assert weak_resp.status_code == 400


def test_login_logout_and_protected_routes_enforcement(anon_client):
    # Unauthenticated access to protected routes must return 401
    for method, path in (
        ('GET', '/api/papers'),
        ('GET', '/api/dashboard/stats'),
        ('GET', '/api/citations'),
        ('GET', '/api/history'),
        ('GET', '/api/discover'),
        ('GET', '/api/evaluations'),
        ('GET', '/api/auth/me'),
    ):
        resp = anon_client.request(method, path)
        assert resp.status_code == 401

    anon_client.post(
        '/api/auth/register',
        json={
            'full_name': 'R. Nair',
            'email': 'rnair@college.edu',
            'password': 'MySecretPass2025',
        },
    )

    # Wrong password -> 401
    bad_login = anon_client.post(
        '/api/auth/login',
        json={'email': 'rnair@college.edu', 'password': 'WrongPassword'},
    )
    assert bad_login.status_code == 401

    # Valid login -> 200
    ok_login = anon_client.post(
        '/api/auth/login',
        json={'email': 'rnair@college.edu', 'password': 'MySecretPass2025'},
    )
    assert ok_login.status_code == 200
    token = ok_login.json()['access_token']
    auth_headers = {'Authorization': f'Bearer {token}'}

    # Protected route accessible with valid token
    me_resp = anon_client.get('/api/auth/me', headers=auth_headers)
    assert me_resp.status_code == 200
    assert me_resp.json()['user']['email'] == 'rnair@college.edu'

    papers_resp = anon_client.get('/api/papers', headers=auth_headers)
    assert papers_resp.status_code == 200

    # Logout revokes session token
    out_resp = anon_client.post('/api/auth/logout', headers=auth_headers)
    assert out_resp.status_code == 200

    revoked_resp = anon_client.get('/api/auth/me', headers=auth_headers)
    assert revoked_resp.status_code == 401
