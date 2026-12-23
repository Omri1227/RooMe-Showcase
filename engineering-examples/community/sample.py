"""The fictional student community used by every example and by the interactive demos.

Every person and home is invented. The hero story: Noa (looking) knows Daniel, Daniel knows Omer,
and Omer lives with Tamar in apartment A1.
"""

from datetime import date

from data_models.models import (
    Apartment,
    Community,
    Friendship,
    Gender,
    LevelPreference,
    Person,
    Room,
    SeekerPreferences,
    Tenure,
)

F, M = Gender.FEMALE, Gender.MALE

# id, name, gender, age, year, degree, hometown
_PEOPLE = [
    ("noa", "Noa Levi", F, 23, 2, "Computer Science", "Haifa"),
    ("omer", "Omer Cohen", M, 25, 3, "Software Eng.", "Rehovot"),
    ("tamar", "Tamar Adler", F, 24, 3, "Psychology", "Haifa"),
    ("daniel", "Daniel Katz", M, 24, 2, "Computer Science", "Ashdod"),
    ("maya", "Maya Peretz", F, 22, 2, "Economics", "Netanya"),
    ("yael", "Yael Mizrahi", F, 23, 3, "Psychology", "Kfar Saba"),
    ("ido", "Ido Shaked", M, 24, 3, "Software Eng.", "Tel Aviv"),
    ("lior", "Lior Ben-David", M, 25, 3, "Electrical Eng.", "Ashdod"),
    ("shira", "Shira Golan", F, 24, 2, "Economics", "Modi'in"),
    ("amit", "Amit Biton", M, 23, 2, "Computer Science", "Jerusalem"),
    ("roni", "Roni Azulay", F, 23, 2, "Communication", "Haifa"),
    ("yonatan", "Yonatan Segal", M, 24, 2, "Electrical Eng.", "Rehovot"),
    ("michal", "Michal Rosen", F, 26, 4, "Biomedical Eng.", "Rehovot"),
    ("itay", "Itay Friedman", M, 26, 4, "Mechanical Eng.", "Netanya"),
    ("dana", "Dana Shalev", F, 24, 3, "Industrial Eng.", "Jerusalem"),
    ("eitan", "Eitan Barak", M, 25, 3, "Physics", "Tel Aviv"),
    ("hila", "Hila Sasson", F, 25, 3, "Social Work", "Kfar Saba"),
    ("adam", "Adam Wolf", M, 24, 3, "Economics", "Haifa"),
    ("gal", "Gal Harel", F, 25, 3, "Life Sciences", "Modi'in"),
    ("tal", "Tal Regev", F, 24, 3, "Law", "Eilat"),
    ("neta", "Neta Avrahami", F, 22, 2, "Chemistry", "Tiberias"),
    ("guy", "Guy Nahum", M, 25, 3, "Physics", "Holon"),
    ("liat", "Liat Dror", F, 23, 3, "Economics", "Ramla"),
    ("nadav", "Nadav Carmi", M, 24, 3, "Life Sciences", "Lod"),
    ("rotem", "Rotem Sela", F, 23, 2, "Psychology", "Afula"),
    ("sivan", "Sivan Amar", F, 24, 3, "Law", "Arad"),
    ("boaz", "Boaz Harari", M, 25, 3, "Chemistry", "Nahariya"),
]

_FRIENDS = """
noa-daniel noa-maya noa-amit daniel-omer daniel-lior daniel-yonatan omer-tamar omer-ido yael-tamar
maya-yael maya-shira maya-roni ido-michal ido-eitan amit-dana lior-itay lior-yonatan yael-hila
shira-adam roni-gal
"""

# id, residents (the first one owns the listing), room prices, walk to campus,
# cleanliness, hangouts, vibes
_APARTMENTS = [
    ("A1", ["omer", "tamar"], [1650], 9, 3, 4, 3),
    ("A2", ["michal"], [1500], 17, 3, 2, 2),
    ("A3", ["itay"], [1750], 7, 2, 5, 4),
    ("A4", ["dana"], [1600], 18, 3, 2, 4),
    ("A5", ["eitan"], [1450], 13, 2, 4, 2),
    ("A6", ["hila"], [1800], 11, 5, 1, 1),
    ("A7", ["adam"], [1350], 27, 3, 4, 4),
    ("A8", ["gal"], [1850], 8, 3, 4, 2),
    ("A9", ["sivan"], [1550, 1600], 14, 4, 3, 3),
    ("A10", ["boaz"], [1400], 19, 3, 3, 3),
]

# id, budget, walk; then (level, importance) for cleanliness, hangouts and vibes;
# then the importance of distance, age, year, smoking and pets
_SEEKERS = [
    ("noa", 1700, 15, (4, 4), (3, 3), (3, 3), 4, 2, 2, 4, 2),
    ("maya", 1700, 9, (5, 4), (4, 4), (5, 4), 3, 2, 2, 3, 3),
    ("ido", 1500, 12, (2, 3), (5, 4), (2, 4), 4, 2, 1, 3, 3),
    ("lior", 1650, 14, (2, 4), (5, 3), (5, 4), 3, 2, 1, 3, 3),
    ("shira", 1700, 14, (5, 4), (3, 3), (2, 4), 4, 2, 2, 3, 3),
    ("amit", 1450, 10, (2, 3), (5, 4), (4, 4), 1, 1, 1, 3, 3),
    ("roni", 1550, 15, (4, 4), (5, 4), (5, 4), 4, 2, 2, 3, 3),
    ("yonatan", 1550, 9, (2, 4), (4, 3), (4, 4), 3, 1, 1, 3, 3),
    ("tal", 1600, 10, (3, 3), (5, 4), (4, 3), 3, 2, 1, 3, 3),
    ("neta", 1650, 14, (5, 4), (2, 4), (2, 3), 3, 2, 2, 3, 3),
    ("guy", 1500, 10, (2, 3), (5, 5), (4, 4), 1, 1, 1, 3, 3),
    ("liat", 1700, 12, (4, 3), (4, 4), (2, 4), 4, 2, 2, 3, 3),
    ("nadav", 1550, 10, (3, 3), (5, 4), (4, 4), 1, 2, 1, 3, 3),
    ("rotem", 1700, 12, (4, 3), (2, 4), (3, 4), 4, 2, 2, 3, 3),
]


def build_community() -> Community:
    people = [
        Person(
            id=key,
            name=name,
            gender=gender,
            age=age,
            academic_year=year,
            degree=degree,
            hometown=hometown,
            institution="BGU",
            in_relationship=False,
            is_smoker=False,
            brings_pet=False,
        )
        for key, name, gender, age, year, degree, hometown in _PEOPLE
    ]
    friendships = [Friendship.between(*pair.split("-")) for pair in _FRIENDS.split()]
    apartments, tenures = [], []
    for key, residents, prices, walk, cleanliness, hangouts, vibes in _APARTMENTS:
        rooms = tuple(Room(f"{key}-{i}", price) for i, price in enumerate(prices, 1))
        apartments.append(
            Apartment(
                key,
                residents[0],
                rooms,
                walk_minutes=walk,
                cleanliness=cleanliness,
                hangouts=hangouts,
                vibes=vibes,
            )
        )
        tenures += [Tenure(key, date(2025, 10, 1), person_id=r) for r in residents]
    preferences = [
        SeekerPreferences(
            key,
            max_rent=budget,
            max_walk_minutes=walk,
            cleanliness=LevelPreference(*clean),
            hangouts=LevelPreference(*hang),
            vibes=LevelPreference(*vibe),
            distance_importance=distance,
            age_importance=age,
            year_importance=year,
            smoking_importance=smoking,
            pets_importance=pets,
        )
        for key, budget, walk, clean, hang, vibe, distance, age, year, smoking, pets in _SEEKERS
    ]
    return Community(people, friendships, apartments, tenures, preferences)
