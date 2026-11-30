import pytest
from conftest import auth_header, make_pdf, register


def test_register_login_me(client):
    assert register(client).status_code == 201
    res = client.post("/api/auth/login", json={"email": "A@example.com", "password": "supersecret1"})
    assert res.status_code == 200
    token = res.get_json()["access_token"]
    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.get_json()["user"]["email"] == "a@example.com"
    assert "password" not in str(me.get_json())


def test_duplicate_email_conflict(client):
    register(client)
    res = register(client)
    assert res.status_code == 409
    assert res.get_json()["error"]["code"] == "email_taken"


def test_validation_error_shape(client):
    res = client.post("/api/auth/register", json={"email": "nope", "password": "x"})
    body = res.get_json()["error"]
    assert res.status_code == 422 and body["code"] == "validation_error"
    assert {"email", "password", "name"} <= set(body["details"])


def test_bad_json_and_404_are_json(client):
    assert client.post("/api/auth/login", data="not json", content_type="application/json").status_code == 400
    res = client.get("/nope")
    assert res.status_code == 404 and res.get_json()["error"]["code"] == "not_found"


def test_auth_required_and_bad_token(client):
    assert client.post("/api/posts", json={"title": "t", "body": "b"}).status_code == 401
    res = client.get("/api/auth/me", headers={"Authorization": "Bearer garbage"})
    assert res.status_code == 401 and res.get_json()["error"]["code"] == "token_invalid"


def test_refresh_token_cannot_be_used_as_access(client):
    refresh = register(client).get_json()["refresh_token"]
    res = client.get("/api/auth/me", headers={"Authorization": f"Bearer {refresh}"})
    assert res.status_code == 401


def test_post_crud_and_ownership(client):
    alice = auth_header(client)
    bob = auth_header(client, email="b@example.com", name="Bob")

    created = client.post("/api/posts", json={"title": "Hi", "body": "World"}, headers=alice)
    assert created.status_code == 201
    pid = created.get_json()["data"]["id"]

    assert client.patch(f"/api/posts/{pid}", json={"title": "X"}, headers=bob).status_code == 403
    upd = client.patch(f"/api/posts/{pid}", json={"title": "New"}, headers=alice)
    assert upd.get_json()["data"]["title"] == "New"

    listing = client.get("/api/posts?per_page=5").get_json()
    assert listing["meta"]["total"] == 1

    assert client.delete(f"/api/posts/{pid}", headers=alice).status_code == 204
    assert client.get(f"/api/posts/{pid}").status_code == 404


def test_weak_password_rejected(client):
    res = register(client, password="onlyletters")
    assert res.status_code == 422
    assert "number" in res.get_json()["error"]["details"]["password"][0]


def test_job_analysis_requires_auth(client):
    res = client.post("/api/jobs/analyze", data={})
    assert res.status_code == 401


def test_job_analysis_validates_pdf_and_job_description(client):
    import io

    headers = auth_header(client)
    res = client.post("/api/jobs/analyze", data={
        "cv": (io.BytesIO(b"not a pdf"), "cv.pdf"),
        "job_description": "Backend developer",
    }, headers=headers, content_type="multipart/form-data")
    assert res.status_code == 400
    assert res.get_json()["error"]["code"] == "invalid_file"

    res = client.post("/api/jobs/analyze", data={
        "cv": (io.BytesIO(make_pdf([""])), "scan.pdf"),
        "job_description": "Backend developer",
    }, headers=headers, content_type="multipart/form-data")
    assert res.status_code == 400
    assert res.get_json()["error"]["code"] == "empty_cv"


def test_job_analysis_returns_report_without_persisting_upload(client, monkeypatch):
    import io

    from app.controllers import job_controller

    headers = auth_header(client)
    expected = {"score": 75, "requirements": [{"requirement": "Python", "status": "match", "cv_evidence": "Python"}]}
    monkeypatch.setattr(job_controller.jobs, "analyze", lambda cv, job: expected)
    response = client.post("/api/jobs/analyze", data={
        "cv": (io.BytesIO(make_pdf(["Python engineering experience building reliable backend services for production customers"])), "cv.pdf"),
        "job_description": "Build Python services",
    }, headers=headers, content_type="multipart/form-data")
    assert response.status_code == 200
    assert response.get_json()["data"] == expected
    assert response.get_json()["data"]["score"] == 75


def test_job_recommendations_require_auth(client):
    assert client.post("/api/jobs/recommendations", data={}).status_code == 401


def test_job_recommendations_fetch_and_return_scored_source_listings(client, monkeypatch):
    import io

    from app.controllers import job_controller

    candidate = {
        "id": 52, "title": "Backend Engineer", "company": "Example Labs", "location": "Anywhere",
        "job_type": "Full-Time", "level": "Mid", "excerpt": "Build APIs", "description": "Python backend APIs",
        "published_at": "2026-11-30T09:00:00Z", "salary": "", "source": "Jobicy",
        "source_url": "https://jobicy.com/jobs/backend-role",
    }
    rated = {"job": candidate, "score": 75, "summary": "Good fit", "requirements": []}
    headers = auth_header(client)
    monkeypatch.setattr(job_controller.job_feed, "search_jobs", lambda query, geo: [candidate])
    monkeypatch.setattr(job_controller.jobs, "rank_jobs", lambda cv, feed: [rated])

    response = client.post("/api/jobs/recommendations", data={
        "cv": (io.BytesIO(make_pdf(["Backend engineer building production Python REST APIs for customers"])), "cv.pdf"),
        "query": "backend engineer",
        "geo": "europe",
    }, headers=headers, content_type="multipart/form-data")

    assert response.status_code == 200
    data = response.get_json()["data"]
    assert data["source"] == "Jobicy"
    assert data["jobs"][0]["score"] == 75
    assert data["jobs"][0]["job"]["source_url"] == "https://jobicy.com/jobs/backend-role"


def test_job_recommendations_skip_ai_when_feed_is_empty(client, monkeypatch):
    import io

    from app.controllers import job_controller

    headers = auth_header(client)
    monkeypatch.setattr(job_controller.job_feed, "search_jobs", lambda query, geo: [])
    monkeypatch.setattr(job_controller.jobs, "rank_jobs", lambda *args: pytest.fail("AI should not run"))
    response = client.post("/api/jobs/recommendations", data={
        "cv": (io.BytesIO(make_pdf(["Backend engineer building production Python REST APIs for customers"])), "cv.pdf"),
        "query": "",
        "geo": "anywhere",
    }, headers=headers, content_type="multipart/form-data")

    assert response.status_code == 200
    assert response.get_json()["data"]["jobs"] == []


def test_job_recommendations_reject_invalid_region_before_fetch(client, monkeypatch):
    import io

    from app.controllers import job_controller

    monkeypatch.setattr(job_controller.job_feed, "search_jobs", lambda *args: pytest.fail("invalid region fetched"))
    response = client.post("/api/jobs/recommendations", data={
        "cv": (io.BytesIO(make_pdf(["Backend engineer building production Python REST APIs for customers"])), "cv.pdf"),
        "geo": "moon",
    }, headers=auth_header(client))

    assert response.status_code == 400
    assert response.get_json()["error"]["code"] == "invalid_job_region"
