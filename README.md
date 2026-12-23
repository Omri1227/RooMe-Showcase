<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="media/logo-dark.png">
  <img src="media/logo-light.png" alt="RooMe" width="230">
</picture>

# Find the apartment. Meet the people.

A mobile app that matches students with a shared apartment **and the roommates who already live in it**,<br>using graph search, mathematical optimization and explainable scoring.

**[▶ Watch the demo](https://omri1227.github.io/RooMe-Showcase/demo/)** &nbsp;·&nbsp; **[Try the algorithms](https://omri1227.github.io/RooMe-Showcase/#explore)** &nbsp;·&nbsp; **[Read the code](#explore-the-code)** &nbsp;·&nbsp; [Deep dives](docs/README.md)

Designed and built by **[Omri Schein](https://github.com/Omri1227)**

<a href="https://omri1227.github.io/RooMe-Showcase/demo/"><img src="media/video/roome-demo-preview.gif" alt="Two phones side by side. Noa swipes right on an apartment, Omer reviews her profile and accepts, and both can now talk." width="860"></a>

<sub>Real app screens with synthetic people and homes. Click for the full 83-second walkthrough.</sub>

</div>

## The problem

I ran into this as a student in Be'er Sheva. Finding a room here usually means moving in with two or three people you have never met. Listings tell you the price and the street. They don't tell you whether you'll get along, whether the kitchen stays clean, or that your classmate's best friend lives there.

Housing sites match people to *apartments*. The harder question is whether they fit the *household*, and whether the household wants them too. RooMe checks both sides: a household's rules decide who is eligible, the score ranks what fits the student, and the household makes the final choice.

## The product

Seekers get a feed of homes ranked by fit, see how they're connected to the roommates, and receive up to three recommendations twice a day. Publishers review interested people and decide. Phone numbers open only after both sides say yes.

<a href="https://omri1227.github.io/RooMe-Showcase/demo/"><img src="media/screenshots/five-screens.webp" alt="Five RooMe screens: feed with match scores, connection to a roommate, Top 3 recommendations, interested applicants, and an open house with replies." width="100%"></a>

## The computer science behind it

Each product question turned out to be a different computational problem.

| Product question | Computational problem | Approach |
|---|---|---|
| How well does this home fit this student, within the household's rules? | Scoring many criteria under hard constraints | Two-way filters, then a weighted average that handles missing data |
| Do I know someone who lives there? | Strongest path of at most three edges in a weighted graph | Dynamic programming in three rounds, in the style of Bellman–Ford |
| Which homes should we recommend, given everyone else? | Allocation on a bipartite graph | Integer linear programming (MILP with yes/no variables), goals solved in strict priority order |
| What can we learn from likes and passes? | Learning from implicit feedback | Hierarchical logistic regression, **built but not yet influencing scores** |

## Explore it yourself

Four interactive pages that run in the browser, with nothing to install.

<table>
<tr>
<td width="50%" valign="top">
<a href="https://omri1227.github.io/RooMe-Showcase/interactive/social-graph/"><img src="media/previews/social-graph.webp" alt="A network of students with the strongest path from Noa to Omer highlighted"></a>
<h3>Explore the social graph</h3>
A friend of a friend can be a stronger link than a shared hometown. Pick a student and watch the search find the best path.
<br><br><b><a href="https://omri1227.github.io/RooMe-Showcase/interactive/social-graph/">▶ Open the demo</a></b> · <a href="docs/social-graph.md">Deep dive</a>
</td>
<td width="50%" valign="top">
<a href="https://omri1227.github.io/RooMe-Showcase/interactive/global-optimization/"><img src="media/previews/global-optimization.webp" alt="Students connected to the apartments recommended to them"></a>
<h3>Optimize a whole community</h3>
If everyone sees their own favorites, everyone sees the same homes. Compare that with choosing all lists together.
<br><br><b><a href="https://omri1227.github.io/RooMe-Showcase/interactive/global-optimization/">▶ Open the demo</a></b> · <a href="docs/global-matching.md">Deep dive</a>
</td>
</tr>
<tr>
<td width="50%" valign="top">
<a href="https://omri1227.github.io/RooMe-Showcase/interactive/match-scoring/"><img src="media/previews/match-scoring.webp" alt="A 98 percent match score broken down into eleven criteria"></a>
<h3>Change the answers, watch the score</h3>
Move the sliders and see how eleven criteria and one social connection become a single percentage.
<br><br><b><a href="https://omri1227.github.io/RooMe-Showcase/interactive/match-scoring/">▶ Open the demo</a></b> · <a href="docs/local-matching.md">Deep dive</a>
</td>
<td width="50%" valign="top">
<a href="https://omri1227.github.io/RooMe-Showcase/interactive/architecture/"><img src="media/previews/architecture.webp" alt="The app, API, database, worker and outside services"></a>
<h3>Follow one tap through the system</h3>
Step through publishing a home, preparing the Top 3 and creating a match, from phone to database and back.
<br><br><b><a href="https://omri1227.github.io/RooMe-Showcase/interactive/architecture/">▶ Open the demo</a></b> · <a href="docs/architecture.md">Deep dive</a>
</td>
</tr>
</table>

## Explore the code

Five short Python programs show the core of each algorithm. They run on synthetic data with nothing else to set up, and they were compared with the private implementation on the same inputs.

| Component | Idea | Implementation | Try it |
|---|---|---|---|
| Data models | Entities that can't be invalid | [`models.py`](engineering-examples/data_models/models.py) | [Tests](engineering-examples/data_models/test_models.py) · [Example](engineering-examples/data_models/example.py) |
| Social graph | Layered dynamic programming over simple paths | [`strongest_path.py`](engineering-examples/social_graph/strongest_path.py) | [Tests](engineering-examples/social_graph/test_strongest_path.py) · [Example](engineering-examples/social_graph/example.py) |
| Global optimization | Lexicographic integer programming, maximum matching | [`optimizer.py`](engineering-examples/global_optimization/optimizer.py) | [Tests](engineering-examples/global_optimization/test_optimizer.py) · [Example](engineering-examples/global_optimization/example.py) |
| Compatibility scoring | A weighted average that handles missing data | [`scoring.py`](engineering-examples/compatibility_scoring/scoring.py) | [Tests](engineering-examples/compatibility_scoring/test_scoring.py) · [Example](engineering-examples/compatibility_scoring/example.py) |
| Personalized learning (not active) | Hierarchical logistic regression, empirical Bayes | [`hierarchy.py`](engineering-examples/personalized_learning/hierarchy.py) | [Tests](engineering-examples/personalized_learning/test_learning.py) · [Example](engineering-examples/personalized_learning/example.py) |

[How to run them, and what was simplified](engineering-examples/README.md)

## How it's built

A **Flutter** app talks to a **FastAPI** backend through a client generated from the API contract. A separate **worker** runs the optimization (PuLP/CBC) and model training (NumPy/SciPy) on a schedule. Data lives in **SQLite**, photos in private **Cloudflare R2** storage, and address checks use **Google Maps**. It all runs in one **Docker** container on Railway.

| Decision | Why | What it costs |
|---|---|---|
| Solve recommendations on a schedule, not on request | A tap never waits for a solver | Lists are fresh twice a day, not every second |
| Settle coverage and fairness before match quality | Exposure is capped by free rooms, and match quality can never reduce how many students or homes are covered | Some students get a slightly weaker list. In the demo market, the average score drops from 90.4 to 87.7 |
| SQLite instead of a database server | Full transactions with nothing extra to operate | One writer and one machine; PostgreSQL is the growth path |
| Learned ranking starts at zero influence | A new model must prove itself before it affects anyone | No personalization from behavior yet |

Correctness is checked, not assumed. On small random cases, the optimizer must match an exhaustive search on all six goals, and the path search must match a full enumeration of paths. Concurrency tests cover competing writes. In total, the backend has more than 1,800 test functions and the app more than 400.

**Status:** working pre-release. The backend is deployed with a seeded demo community, and the iOS app is in device testing. There is no public launch, so I make no claims about usage or performance.

## My role

I identified the problem, shaped the product and defined the matching logic. The work then went in three steps:

1. **Backend, first version.** I came up with most of the backend's core ideas and built the first version.
2. **Backend, finished product.** I developed it further together with Claude, an AI coding assistant.
3. **App interface.** Claude implemented the UI, following my rules and guidance.

The application's source code is private. The [code examples](engineering-examples/README.md) show the core algorithms, and the [technical documentation](docs/README.md) explains them in depth, including limitations.

<sub>All people, homes and scores are synthetic, and demo weights, curves and cutoffs are illustrative. [Credits](docs/CREDITS.md)</sub>
