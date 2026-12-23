"""Run with: python -m data_models.example"""

from community.sample import build_community
from data_models.models import ApplicationStatus, DomainError, Friendship


def attempt(label: str, action) -> None:
    try:
        action()
    except DomainError as error:
        print(f"  refused: {label:<38} ({error})")
    else:
        raise AssertionError(f"{label} should have been refused")


def main() -> None:
    community = build_community()
    print(
        f"{len(community.people)} people, {len(community.preferences)} of them looking for a home"
    )
    print(f"{len(community.apartments)} apartments, {len(community.friendships)} friendships\n")

    home = community.apartments["A1"]
    names = " and ".join(p.name for p in community.roommates("A1"))
    print(f"A1: {names} live there; {len(home.available_rooms)} free room at {home.lowest_price}\n")

    print("Noa applies and is accepted:")
    application = community.apply("noa", "A1")
    print(f"  {application.status.value}", end=" -> ")
    print(community.decide("noa", "A1", ApplicationStatus.ACCEPTED).status.value)

    print("\nWhat the model does not allow:")
    attempt("applying twice", lambda: community.apply("noa", "A1"))
    attempt("un-accepting", lambda: community.decide("noa", "A1", ApplicationStatus.PENDING))
    attempt("applying to your own home", lambda: community.apply("omer", "A1"))
    attempt("being your own friend", lambda: Friendship.between("noa", "noa"))


if __name__ == "__main__":
    main()
