from dataclasses import dataclass

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Device, Meter, Site, Space, SpaceKind
from app.services.devices import hash_key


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


@pytest.fixture
def floor(sara: TestClient) -> Floor:
    """Sara's floor: two rooms, an AC in the first, and a meter."""
    site = add_site(sara)
    top = add_space(sara, site, "Floor 1", "floor")
    room_1 = add_space(sara, site, "Room 1", "room", top)
    room_2 = add_space(sara, site, "Room 2", "room", top)
    device = add_device(sara, site, room_1)
    created(sara.post(f"sites/{site}/meter", json={"external_id": "SIM-001"}))
    return Floor(site, top, room_1, room_2, device["id"], device["device_key"])


def test_a_floor_with_two_rooms(sara: TestClient, floor: Floor) -> None:
    assert sara.get("sites").json() == [
        {"id": floor.site, "name": "Housing", "type": "student_housing"}
    ]
    assert sara.get(f"sites/{floor.site}/spaces").json() == [
        {"id": floor.floor, "name": "Floor 1", "kind": "floor", "parent_id": None},
        {"id": floor.room_1, "name": "Room 1", "kind": "room", "parent_id": floor.floor},
        {"id": floor.room_2, "name": "Room 2", "kind": "room", "parent_id": floor.floor},
    ]
    assert sara.get(f"sites/{floor.site}/devices").json() == [
        {
            "id": floor.device,
            "name": "Bedroom AC",
            "type": "ac",
            "space_id": floor.room_1,
            "is_active": True,
        }
    ]
    meter = sara.get(f"sites/{floor.site}/meter").json()
    assert (meter["external_id"], meter["low_balance_egp"]) == ("SIM-001", 50)


def test_everything_needs_a_login(client: TestClient, floor: Floor) -> None:
    for path in ("sites", f"sites/{floor.site}", f"sites/{floor.site}/meter"):
        assert client.get(f"/api/v1/{path}").status_code == 401


def test_another_person_gets_404_everywhere(
    sara: TestClient, omar: TestClient, floor: Floor
) -> None:
    site, space, device = (
        f"sites/{floor.site}",
        f"spaces/{floor.room_1}",
        f"devices/{floor.device}",
    )
    new_space = {"name": "X", "kind": "room"}
    new_device = {"name": "X", "type": "ac", "space_id": floor.room_1}
    calls = [
        ("GET", site, None),
        ("PATCH", site, {"name": "X"}),
        ("DELETE", site, None),
        ("GET", f"{site}/spaces", None),
        ("POST", f"{site}/spaces", new_space),
        ("PATCH", space, {"name": "X"}),
        ("DELETE", space, None),
        ("GET", f"{site}/devices", None),
        ("POST", f"{site}/devices", new_device),
        ("PATCH", device, {"name": "X"}),
        ("DELETE", device, None),
        ("POST", f"{device}/new-key", None),
        ("GET", f"{site}/meter", None),
        ("POST", f"{site}/meter", {"external_id": "SIM-002"}),
        ("PATCH", f"{site}/meter", {"low_balance_egp": 1}),
        ("DELETE", f"{site}/meter", None),
    ]
    answers = {
        (method, path): omar.request(method, path, json=body).status_code
        for method, path, body in calls
    }

    assert set(answers.values()) == {404}, answers
    assert omar.get("sites").json() == []
    assert sara.get(site).json()["name"] == "Housing"


def test_an_unknown_id_gives_404(sara: TestClient) -> None:
    assert sara.get("sites/999999").status_code == 404


def test_an_id_too_big_for_the_database_is_refused(
    sara: TestClient, floor: Floor
) -> None:
    device = {"name": "X", "type": "ac", "space_id": 10**30}
    assert sara.get(f"sites/{10**30}").status_code == 422
    assert sara.post(f"sites/{floor.site}/devices", json=device).status_code == 422


def test_things_cannot_be_put_in_another_persons_space(
    omar: TestClient, floor: Floor
) -> None:
    site = add_site(omar)
    mine = add_space(omar, site, "Mine", "room")
    device = add_device(omar, site, mine)["id"]
    theirs = floor.room_1

    space_in = {"name": "X", "kind": "room", "parent_id": theirs}
    device_in = {"name": "X", "type": "ac", "space_id": theirs}
    assert omar.post(f"sites/{site}/spaces", json=space_in).status_code == 404
    assert omar.post(f"sites/{site}/devices", json=device_in).status_code == 404
    assert omar.patch(f"spaces/{mine}", json={"parent_id": theirs}).status_code == 404
    assert omar.patch(f"devices/{device}", json={"space_id": theirs}).status_code == 404


def test_a_device_stays_in_its_site(sara: TestClient, floor: Floor) -> None:
    other_room = add_space(sara, add_site(sara, "Home"), "Room", "room")
    url = f"devices/{floor.device}"

    assert sara.patch(url, json={"space_id": other_room}).status_code == 404
    assert sara.patch(url, json={"space_id": floor.room_2}).status_code == 200


def test_the_database_keeps_a_child_in_its_parents_site(
    sara: TestClient, session: Session, floor: Floor
) -> None:
    other_site = add_site(sara, "Home")
    session.add(
        Space(
            site_id=other_site, parent_id=floor.floor, name="X", kind=SpaceKind.ROOM
        )
    )
    with pytest.raises(IntegrityError):
        session.flush()


def test_changing_only_what_was_sent(sara: TestClient, floor: Floor) -> None:
    room = sara.patch(f"spaces/{floor.room_1}", json={"name": "Study"}).json()
    assert (room["name"], room["kind"]) == ("Study", "room")
    assert room["parent_id"] == floor.floor

    room = sara.patch(f"spaces/{floor.room_1}", json={"parent_id": None}).json()
    assert (room["name"], room["parent_id"]) == ("Study", None)

    assert sara.patch(f"sites/{floor.site}", json={"name": None}).status_code == 422
    assert sara.patch(f"sites/{floor.site}", json={"owner_id": 1}).status_code == 422


def test_a_space_cannot_be_inside_itself(sara: TestClient, floor: Floor) -> None:
    for inside in (floor.floor, floor.room_1):
        response = sara.patch(f"spaces/{floor.floor}", json={"parent_id": inside})
        assert response.status_code == 409


def test_a_room_cannot_contain_other_spaces(sara: TestClient, floor: Floor) -> None:
    for kind in ("room", "floor"):
        inside = {"name": "X", "kind": kind, "parent_id": floor.room_1}
        added = sara.post(f"sites/{floor.site}/spaces", json=inside)
        assert added.status_code == 409

    moved = sara.patch(f"spaces/{floor.room_2}", json={"parent_id": floor.room_1})
    assert moved.status_code == 409


def test_a_space_with_children_cannot_become_a_room(
    sara: TestClient, floor: Floor
) -> None:
    room = {"kind": "room"}
    assert sara.patch(f"spaces/{floor.floor}", json=room).status_code == 409

    empty = add_space(sara, floor.site, "Floor 2", "floor")
    assert sara.patch(f"spaces/{empty}", json=room).status_code == 200


def test_a_space_in_use_cannot_be_deleted(sara: TestClient, floor: Floor) -> None:
    assert sara.delete(f"spaces/{floor.floor}").status_code == 409
    assert sara.delete(f"spaces/{floor.room_1}").status_code == 409
    sara.delete(f"devices/{floor.device}")
    assert sara.delete(f"spaces/{floor.room_1}").status_code == 409
    assert sara.delete(f"spaces/{floor.room_2}").status_code == 204


def test_deleting_a_device_only_switches_it_off(
    sara: TestClient, floor: Floor
) -> None:
    assert sara.delete(f"devices/{floor.device}").status_code == 204

    [device] = sara.get(f"sites/{floor.site}/devices").json()
    assert device["is_active"] is False
    assert sara.post(f"devices/{floor.device}/new-key").status_code == 409


def test_the_key_is_shown_once_and_only_its_hash_is_stored(
    sara: TestClient, session: Session, floor: Floor
) -> None:
    def stored() -> str:
        return session.scalars(select(Device.key_hash)).one()

    assert stored() == hash_key(floor.device_key)

    new = sara.post(f"devices/{floor.device}/new-key").json()["device_key"]
    assert new != floor.device_key
    assert stored() == hash_key(new)

    changed = sara.patch(f"devices/{floor.device}", json={"name": "AC"})
    for response in (sara.get(f"sites/{floor.site}/devices"), changed):
        assert "key" not in response.text


def test_a_meter_is_used_once(sara: TestClient, omar: TestClient, floor: Floor) -> None:
    second = {"external_id": "SIM-002"}
    assert sara.post(f"sites/{floor.site}/meter", json=second).status_code == 409

    omars = f"sites/{add_site(omar)}/meter"
    assert omar.get(omars).status_code == 404
    assert omar.post(omars, json={"external_id": "SIM-001"}).status_code == 409
    sara.delete(f"sites/{floor.site}/meter")
    assert omar.post(omars, json={"external_id": "SIM-001"}).status_code == 201


def test_changing_a_meter(sara: TestClient, floor: Floor) -> None:
    url = f"sites/{floor.site}/meter"

    changed = sara.patch(url, json={"low_balance_egp": 75.25})
    assert changed.json()["low_balance_egp"] == 75.25
    for refused in (
        {"external_id": "SIM-002"},
        {"low_balance_egp": -1},
        {"low_balance_egp": 1.234},
    ):
        assert sara.patch(url, json=refused).status_code == 422


def test_deleting_a_site_deletes_everything_under_it(
    sara: TestClient, session: Session, floor: Floor
) -> None:
    assert sara.delete(f"sites/{floor.site}").status_code == 204

    for table in (Site, Space, Device, Meter):
        assert session.scalar(select(func.count()).select_from(table)) == 0
