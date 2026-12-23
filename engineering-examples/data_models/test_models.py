from datetime import date

import pytest

from community.sample import build_community
from data_models.models import (
    Apartment,
    Application,
    ApplicationStatus,
    Community,
    DomainError,
    Friendship,
    LevelPreference,
    Person,
    Room,
    RoomStatus,
    SeekerPreferences,
    Tenure,
)

TODAY = date(2026, 1, 1)
S = ApplicationStatus


@pytest.fixture
def community() -> Community:
    return build_community()


def test_a_friendship_is_one_row_whoever_asked():
    assert Friendship.between("omer", "noa") == Friendship.between("noa", "omer")
    assert len({Friendship.between("omer", "noa"), Friendship.between("noa", "omer")}) == 1
    with pytest.raises(DomainError):
        Friendship("omer", "noa")  # the unordered pair cannot be stored the wrong way round


def test_available_rooms_are_derived_from_room_status():
    rooms = (Room("r1", 1500, RoomStatus.REMOVED), Room("r2", 1700))
    apartment = Apartment("X", "o", rooms)
    assert [r.id for r in apartment.available_rooms] == ["r2"]
    assert apartment.lowest_price == 1700
    assert Apartment("Y", "o", rooms[:1]).lowest_price is None


@pytest.mark.parametrize(
    "build",
    [
        lambda: Person("p", "P", age=12),
        lambda: LevelPreference(level=6, importance=3),
        lambda: SeekerPreferences("p", max_rent=0),
        lambda: SeekerPreferences("p", max_rent=1500, year_importance=4),
        lambda: Room("r", 0),
        lambda: Tenure("A1", TODAY),  # nobody
        lambda: Tenure("A1", TODAY, person_id="p", external_name="Q"),  # two people at once
        lambda: Tenure("A1", TODAY, person_id="p", ended_on=date(2025, 1, 1)),
    ],
)
def test_invalid_entities_cannot_be_built(build):
    with pytest.raises(DomainError):
        build()


@pytest.mark.parametrize("old", S)
@pytest.mark.parametrize("new", S)
def test_application_transitions(old, new):
    allowed = {(S.PENDING, S.ACCEPTED), (S.PENDING, S.REJECTED), (S.PENDING, S.CLOSED)}
    allowed.add((S.ACCEPTED, S.CLOSED))
    application = Application("noa", "A1", old)
    if (old, new) in allowed:
        assert application.moved_to(new).status is new
        assert application.status is old  # the original value is untouched
    else:
        with pytest.raises(DomainError):
            application.moved_to(new)


def test_only_a_closed_application_can_be_repeated(community):
    community.apply("noa", "A1")
    with pytest.raises(DomainError, match="already applied"):
        community.apply("noa", "A1")
    community.decide("noa", "A1", S.CLOSED)
    assert community.apply("noa", "A1").status is S.PENDING
    community.decide("noa", "A1", S.REJECTED)
    with pytest.raises(DomainError, match="already applied"):
        community.apply("noa", "A1")


def test_one_current_home_per_person(community):
    with pytest.raises(DomainError, match="has a home"):
        community.move_in(Tenure("A2", TODAY, person_id="omer"))
    community.move_in(Tenure("A2", TODAY, person_id="omer", ended_on=TODAY))  # history is fine
    assert community.home_of("omer") == "A1"


def test_one_listing_per_owner():
    rooms = (Room("r", 1500),)
    with pytest.raises(DomainError, match="already has a listing"):
        Community(
            [Person("o", "O")], apartments=[Apartment("X", "o", rooms), Apartment("Y", "o", rooms)]
        )


def test_external_roommates_live_there_but_have_no_profile(community):
    community.move_in(Tenure("A2", TODAY, external_name="Someone without the app"))
    assert [p.id for p in community.roommates("A2")] == ["michal"]
