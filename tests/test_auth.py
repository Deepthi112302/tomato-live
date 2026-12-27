def test_register_customer(client):
    response = client.post("/api/auth/register", json={
        "name": "Test Customer",
        "email": "customer@test.com",
        "password": "TestPass@123"
    })

    assert response.status_code == 200
    assert response.json()["email"] == "customer@test.com"
    assert response.json()["role"] == "customer"


def test_duplicate_registration(client):
    payload = {
        "name": "Test Customer",
        "email": "customer@test.com",
        "password": "TestPass@123"
    }

    client.post("/api/auth/register", json=payload)
    response = client.post("/api/auth/register", json=payload)

    assert response.status_code == 409


def test_login_success(client):
    client.post("/api/auth/register", json={
        "name": "Test Customer",
        "email": "customer@test.com",
        "password": "TestPass@123"
    })

    response = client.post("/api/auth/login", json={
        "email": "customer@test.com",
        "password": "TestPass@123"
    })

    assert response.status_code == 200
    assert "access_token" in response.json()


def test_login_invalid_password(client):
    client.post("/api/auth/register", json={
        "name": "Test Customer",
        "email": "customer@test.com",
        "password": "TestPass@123"
    })

    response = client.post("/api/auth/login", json={
        "email": "customer@test.com",
        "password": "WrongPass@123"
    })

    assert response.status_code == 401


def test_authenticated_profile(client):
    client.post("/api/auth/register", json={
        "name": "Test Customer",
        "email": "customer@test.com",
        "password": "TestPass@123"
    })

    login = client.post("/api/auth/login", json={
        "email": "customer@test.com",
        "password": "TestPass@123"
    })

    token = login.json()["access_token"]

    response = client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 200
    assert response.json()["email"] == "customer@test.com"
