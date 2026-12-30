"""Sets up places through the API, for any test that needs them."""

from dataclasses import dataclass

from fastapi.testclient import TestClient


def created(response) -> dict:
    assert response.status_code == 201, response.text
    return response.json()


def add_site(person: TestClient, name: str = "Housing") -> int:
    body = {"name": name, "type": "student_housing"}
    return created(person.post("sites", json=body))["id"]


def add_space(
    person: TestClient, site: int, name: str, kind: str, parent: int | None = None
) -> int:
    body = {"name": name, "kind": kind, "parent_id": parent}
    return created(person.post(f"sites/{site}/spaces", json=body))["id"]


def add_device(person: TestClient, site: int, space: int) -> dict:
    body = {"name": "Bedroom AC", "type": "ac", "space_id": space}
    return created(person.post(f"sites/{site}/devices", json=body))


@dataclass
class Floor:
    site: int
    floor: int
    room_1: int
    room_2: int
    device: int
    device_key: str


def add_floor(person: TestClient) -> Floor:
    """Two rooms, an AC in the first, and a meter."""
    site = add_site(person)
    top = add_space(person, site, "Floor 1", "floor")
    room_1 = add_space(person, site, "Room 1", "room", top)
    room_2 = add_space(person, site, "Room 2", "room", top)
    device = add_device(person, site, room_1)
    created(person.post(f"sites/{site}/meter", json={"external_id": "SIM-001"}))
    return Floor(site, top, room_1, room_2, device["id"], device["device_key"])
