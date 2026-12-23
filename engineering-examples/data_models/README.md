# Data Models

[← All examples](../README.md) · Next: [Social graph](../social_graph/)

**Code:** [`models.py`](models.py) · **Tests:** [`test_models.py`](test_models.py) · **Run:** `python -m data_models.example`

The entities that everything else works on, and the rules that keep them consistent.

```mermaid
erDiagram
    PERSON ||--o| SEEKER_PREFERENCES : "may be looking"
    PERSON }o--o{ PERSON : "friendship"
    PERSON |o--o{ TENURE : "lives in"
    APARTMENT ||--o{ TENURE : "is home to"
    PERSON ||--o| APARTMENT : "lists"
    APARTMENT ||--|{ ROOM : "has"
    PERSON ||--o{ APPLICATION : "sends"
    APARTMENT ||--o{ APPLICATION : "receives"
```

## Decisions worth noticing

| Decision | Reason |
|---|---|
| Seeker, roommate and publisher are roles of one `Person` | The same student can list a room today and look for one next year |
| `available_rooms` is computed from the rooms | A stored counter could disagree with the room list |
| `Friendship.between(a, b)` orders the pair | Two people can never have two friendship rows, whoever asked first |
| A `Tenure` is ended, never deleted | "Who lived here" stays true after someone moves out |
| `None` means "not answered" | Scoring must be able to tell a missing answer from a low one |
| `ApplicationStatus` knows its own transitions | A rejected application can't be quietly accepted later |

## How the algorithms use it

- `Relation` is a bit mask, so a pair of people is one edge with a set of reasons. The [social graph](../social_graph/) needs exactly that.
- `Community.roommates` returns the people a seeker is compared with and connected to.
- A `MatchCandidate` is an edge of the seeker–apartment graph in the [global optimization](../global_optimization/).

## Compared with RooMe

RooMe has many more entities and fields, such as invitations, open houses, addresses and notifications. There, the rules that span entities are database constraints. "One current home per person" is a unique index over open tenures only, so two requests arriving at the same moment can't both succeed. Here, the `Community` class checks the same rules in memory and has no concurrency.
