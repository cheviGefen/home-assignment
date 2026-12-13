from __future__ import annotations

import pytest


def test_health_returns_ok(client):
    response = client.get("/health")

    assert response.status_code == 200
    assert response.get_json() == {"status": "ok"}


def test_health_does_not_depend_on_docker(client, fake_docker):
    fake_docker.available = False

    assert client.get("/health").status_code == 200


@pytest.mark.parametrize("path", ["/", "/containers"])
def test_lists_running_containers(client, path):
    response = client.get(path)

    assert response.status_code == 200
    body = response.get_json()
    assert body["count"] == 2
    assert body["containers"][0] == {
        "id": "a1b2c3",
        "name": "nginx-proxy",
        "image": "nginx:1.27",
        "status": "running",
    }


def test_empty_container_list(client, fake_docker):
    fake_docker.containers = []

    assert client.get("/containers").get_json() == {"count": 0, "containers": []}


def test_docker_unavailable_returns_503_json(client, fake_docker):
    fake_docker.available = False

    response = client.get("/containers")

    assert response.status_code == 503
    assert response.get_json()["error"] == "docker_unavailable"


def test_request_info_echoes_proxy_headers(client):
    response = client.get(
        "/request-info",
        headers={"X-Real-IP": "203.0.113.7", "X-Forwarded-For": "203.0.113.7"},
    )

    body = response.get_json()
    assert body["x_real_ip"] == "203.0.113.7"
    assert body["x_forwarded_for"] == "203.0.113.7"


def test_request_info_without_proxy_headers(client):
    body = client.get("/request-info").get_json()

    assert body["x_real_ip"] is None
    assert body["remote_addr"] == "127.0.0.1"


def test_unknown_route_returns_json_404(client):
    response = client.get("/does-not-exist")

    assert response.status_code == 404
    assert response.get_json()["error"] == "not_found"


def test_unexpected_error_returns_json_500_without_details(client, fake_docker):
    def boom():
        raise ValueError("secret internal detail")

    fake_docker.list_running_containers = boom

    response = client.get("/containers")

    assert response.status_code == 500
    assert response.get_json()["error"] == "internal_error"
    assert "secret" not in response.get_data(as_text=True)
