from fastapi.testclient import TestClient


def make_authenticated_client(
    app,
    email: str = 'researcher@university.edu',
    full_name: str = 'Test Researcher',
    password: str = 'SecurePass123!',
) -> TestClient:
    """Create a FastAPI TestClient pre-authenticated as a registered researcher."""
    client = TestClient(app)
    resp = client.post(
        '/api/auth/register',
        json={
            'full_name': full_name,
            'email': email,
            'password': password,
            'institution': 'CSE Department',
        },
    )
    if resp.status_code == 201:
        token = resp.json()['access_token']
    else:
        login_resp = client.post(
            '/api/auth/login',
            json={'email': email, 'password': password},
        )
        token = login_resp.json()['access_token']

    client.headers.update({'Authorization': f'Bearer {token}'})
    return client
