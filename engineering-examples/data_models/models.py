"""The domain behind RooMe's matching, as small immutable entities.

Three choices shape everything else:

* An entity that breaks its own rules cannot be constructed.
* Derived facts (free rooms, current roommates) are computed, never stored, so they cannot drift.
* Rules that span entities live in one place, `Community`.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field, replace
from datetime import date
from enum import Enum, IntFlag, StrEnum


class Relation(IntFlag):
    """What two people share. A bit mask, so a pair has one edge that can carry several."""

    FRIEND = 1
    FULL_ACADEMIC = 2  # same institution, degree and year
    SAME_ORIGIN = 4  # same hometown


class Gender(StrEnum):
    MALE = "MALE"
    FEMALE = "FEMALE"
    OTHER = "OTHER"


class GenderChoice(StrEnum):
    MEN = "MEN"
    WOMEN = "WOMEN"
    NO_PREFERENCE = "NO_PREFERENCE"


class RoomStatus(StrEnum):
    ACTIVE = "ACTIVE"
    REMOVED = "REMOVED"


class ApplicationStatus(Enum):
    """An application and the states it may move to. REJECTED and CLOSED are final."""

    PENDING = "PENDING"
    ACCEPTED = "ACCEPTED"
    REJECTED = "REJECTED"
    CLOSED = "CLOSED"

    def can_become(self, new: ApplicationStatus) -> bool:
        return new in _TRANSITIONS[self]

    @property
    def blocks_reapplying(self) -> bool:
        return self is not ApplicationStatus.CLOSED


_TRANSITIONS = {
    ApplicationStatus.PENDING: {
        ApplicationStatus.ACCEPTED,
        ApplicationStatus.REJECTED,
        ApplicationStatus.CLOSED,
    },
    ApplicationStatus.ACCEPTED: {ApplicationStatus.CLOSED},
    ApplicationStatus.REJECTED: set(),
    ApplicationStatus.CLOSED: set(),
}


class DomainError(ValueError):
    """An operation or a value that the domain does not allow."""


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise DomainError(message)


# --- people ----------------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Person:
    """Anyone with a profile. Seeker, roommate and publisher are roles, not types of person."""

    id: str
    name: str
    age: int | None = None
    gender: Gender | None = None
    academic_year: int | None = None
    institution: str | None = None
    degree: str | None = None
    hometown: str | None = None
    in_relationship: bool | None = None
    is_smoker: bool | None = None
    brings_pet: bool | None = None

    def __post_init__(self) -> None:
        _require(self.age is None or 16 <= self.age <= 99, f"{self.id}: age out of range")
        _require(self.academic_year in (None, 1, 2, 3, 4), f"{self.id}: unknown academic year")


@dataclass(frozen=True, slots=True)
class LevelPreference:
    """The level a seeker would like (1-5) and, separately, how much they care (1-5)."""

    level: int
    importance: int

    def __post_init__(self) -> None:
        _require(1 <= self.level <= 5 and 1 <= self.importance <= 5, "level and importance are 1-5")


@dataclass(frozen=True, slots=True)
class SeekerPreferences:
    """What one person is looking for. None always means "not answered", never "doesn't matter"."""

    person_id: str
    max_rent: int
    max_walk_minutes: int | None = None
    cleanliness: LevelPreference | None = None
    hangouts: LevelPreference | None = None
    vibes: LevelPreference | None = None
    distance_importance: int | None = None
    smoking_importance: int | None = None
    pets_importance: int | None = None
    age_importance: int | None = None  # 1 = any age ... 5 = same age
    year_importance: int | None = None  # 1 = any year ... 3 = same year
    roommate_gender: GenderChoice = GenderChoice.NO_PREFERENCE

    def __post_init__(self) -> None:
        _require(self.max_rent > 0, "a budget is positive")
        ratings = (self.distance_importance, self.smoking_importance, self.pets_importance)
        _require(all(r is None or 1 <= r <= 5 for r in ratings), "importance is 1-5")
        _require(
            self.age_importance is None or 1 <= self.age_importance <= 5, "age importance is 1-5"
        )
        _require(
            self.year_importance is None or 1 <= self.year_importance <= 3, "year importance is 1-3"
        )


@dataclass(frozen=True, slots=True)
class Friendship:
    """An accepted friendship, stored once per pair whoever asked first."""

    low_id: str
    high_id: str

    def __post_init__(self) -> None:
        _require(self.low_id < self.high_id, "use Friendship.between, which orders the pair")

    @classmethod
    def between(cls, a: str, b: str) -> Friendship:
        _require(a != b, "a friendship needs two different people")
        return cls(min(a, b), max(a, b))


# --- apartments ------------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Room:
    id: str
    monthly_price: int
    status: RoomStatus = RoomStatus.ACTIVE

    def __post_init__(self) -> None:
        _require(self.monthly_price > 0, f"room {self.id}: the price is positive")


@dataclass(frozen=True, slots=True)
class HouseholdRules:
    """What the current household accepts. The defaults accept everyone."""

    gender: GenderChoice = GenderChoice.NO_PREFERENCE
    accepts_smokers: bool = True
    accepts_pets: bool = True
    age_importance: int | None = None
    year_importance: int | None = None


@dataclass(frozen=True, slots=True)
class Apartment:
    id: str
    owner_id: str
    rooms: tuple[Room, ...]
    walk_minutes: int | None = None  # None: not computed, which is not the same as "far"
    cleanliness: int | None = None
    hangouts: int | None = None
    vibes: int | None = None
    has_smoker: bool = False
    has_pet: bool = False
    rules: HouseholdRules = field(default_factory=HouseholdRules)

    def __post_init__(self) -> None:
        levels = (self.cleanliness, self.hangouts, self.vibes)
        _require(all(v is None or 1 <= v <= 5 for v in levels), f"{self.id}: levels are 1-5")
        _require(len({r.id for r in self.rooms}) == len(self.rooms), f"{self.id}: duplicate room")

    @property
    def available_rooms(self) -> tuple[Room, ...]:
        """Counted from the rooms themselves, so it can never disagree with the prices."""
        return tuple(r for r in self.rooms if r.status is RoomStatus.ACTIVE)

    @property
    def lowest_price(self) -> int | None:
        return min((r.monthly_price for r in self.available_rooms), default=None)


@dataclass(frozen=True, slots=True)
class Tenure:
    """One person living in one apartment for a period.

    The person either has a profile (`person_id`) or is known only by name to the publisher
    (`external_name`). Ending a tenure keeps the row, so history is never rewritten.
    """

    apartment_id: str
    started_on: date
    person_id: str | None = None
    external_name: str | None = None
    ended_on: date | None = None

    def __post_init__(self) -> None:
        _require(
            (self.person_id is None) != (self.external_name is None),
            "a tenure is either an app user or an external person",
        )
        _require(self.ended_on is None or self.ended_on >= self.started_on, "ends before it starts")

    @property
    def is_current(self) -> bool:
        return self.ended_on is None


# --- matching --------------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Application:
    seeker_id: str
    apartment_id: str
    status: ApplicationStatus = ApplicationStatus.PENDING

    def moved_to(self, new: ApplicationStatus) -> Application:
        _require(self.status.can_become(new), f"{self.status.value} cannot become {new.value}")
        return replace(self, status=new)


@dataclass(frozen=True, slots=True)
class MatchCandidate:
    """One edge of the seeker-apartment graph. `score` is None when nothing can be scored."""

    seeker_id: str
    apartment_id: str
    score: float | None


# --- the aggregate ---------------------------------------------------------------------------


class Community:
    """All entities together, and the rules that involve more than one of them.

    In RooMe these rules are database constraints (foreign keys, checks and partial unique
    indexes), so that two simultaneous requests cannot break them. Here one object plays that part.
    """

    def __init__(
        self,
        people: Iterable[Person],
        friendships: Iterable[Friendship] = (),
        apartments: Iterable[Apartment] = (),
        tenures: Iterable[Tenure] = (),
        preferences: Iterable[SeekerPreferences] = (),
    ) -> None:
        self.people: dict[str, Person] = {}
        for person in people:
            _require(person.id not in self.people, f"duplicate person {person.id}")
            self.people[person.id] = person

        self.friendships = frozenset(friendships)
        for f in self.friendships:
            self._require_people(f.low_id, f.high_id)

        self.apartments: dict[str, Apartment] = {}
        owners: set[str] = set()
        for apartment in apartments:
            self._require_people(apartment.owner_id)
            _require(apartment.id not in self.apartments, f"duplicate apartment {apartment.id}")
            _require(
                apartment.owner_id not in owners, f"{apartment.owner_id} already has a listing"
            )
            owners.add(apartment.owner_id)
            self.apartments[apartment.id] = apartment

        self._tenures: list[Tenure] = []
        for tenure in tenures:
            self.move_in(tenure)

        self.preferences: dict[str, SeekerPreferences] = {}
        for p in preferences:
            self._require_people(p.person_id)
            self.preferences[p.person_id] = p

        self._applications: dict[tuple[str, str], Application] = {}

    def _require_people(self, *ids: str) -> None:
        for person_id in ids:
            _require(person_id in self.people, f"unknown person {person_id}")

    # Homes

    def move_in(self, tenure: Tenure) -> None:
        _require(tenure.apartment_id in self.apartments, f"unknown apartment {tenure.apartment_id}")
        if tenure.person_id is not None:
            self._require_people(tenure.person_id)
            if tenure.is_current:
                _require(self.home_of(tenure.person_id) is None, f"{tenure.person_id} has a home")
        self._tenures.append(tenure)

    def home_of(self, person_id: str) -> str | None:
        homes = (t.apartment_id for t in self._tenures if t.is_current and t.person_id == person_id)
        return next(homes, None)

    def roommates(self, apartment_id: str) -> list[Person]:
        """The app users living there now: who a seeker is compared with and connected to."""
        return [
            self.people[t.person_id]
            for t in self._tenures
            if t.is_current and t.apartment_id == apartment_id and t.person_id is not None
        ]

    # Applications

    def apply(self, seeker_id: str, apartment_id: str) -> Application:
        """At most one open or decided application per pair. A closed one doesn't block another."""
        _require(apartment_id in self.apartments, f"unknown apartment {apartment_id}")
        _require(self.apartments[apartment_id].owner_id != seeker_id, "that is their own listing")
        _require(seeker_id in self.preferences, f"{seeker_id} is not looking for a home")
        _require(self.home_of(seeker_id) != apartment_id, "they already live there")
        _require(bool(self.apartments[apartment_id].available_rooms), "no free room")
        existing = self._applications.get((seeker_id, apartment_id))
        _require(existing is None or not existing.status.blocks_reapplying, "already applied")
        application = Application(seeker_id, apartment_id)
        self._applications[seeker_id, apartment_id] = application
        return application

    def decide(self, seeker_id: str, apartment_id: str, new: ApplicationStatus) -> Application:
        application = self._applications.get((seeker_id, apartment_id))
        _require(application is not None, "no such application")
        self._applications[seeker_id, apartment_id] = moved = application.moved_to(new)
        return moved
