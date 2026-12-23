# Engineering Examples

[← Back to README](../README.md)

Five small Python programs that show how RooMe's algorithms work in code. Each one runs on its own with synthetic data: no database, server or API keys.

They build on each other. The same fictional students and apartments go through all five, and they are the same ones you meet in the [interactive demos](https://omri1227.github.io/RooMe-Showcase/#explore).

| | Example | Start reading here | What it shows |
|---|---|---|---|
| 1 | [Data models](data_models/) | [`models.py`](data_models/models.py) | Immutable entities, invariants, a state machine |
| 2 | [Social graph](social_graph/) | [`strongest_path.py`](social_graph/strongest_path.py) | Layered dynamic programming, exact arithmetic |
| 3 | [Global optimization](global_optimization/) | [`optimizer.py`](global_optimization/optimizer.py) | Lexicographic 0–1 programming, bipartite matching |
| 4 | [Compatibility scoring](compatibility_scoring/) | [`scoring.py`](compatibility_scoring/scoring.py) | Explainable scoring with missing data |
| 5 | [Personalized learning](personalized_learning/) | [`hierarchy.py`](personalized_learning/hierarchy.py) | MAP estimation, empirical Bayes, shrinkage |

Short on time? Read `strongest_path.py`. The interesting part is `avoiding`, and `test_the_runner_up_replaces_an_excluded_first_step` shows what breaks without it.

## Run it

Python 3.11 or newer.

```bash
git clone https://github.com/Omri1227/RooMe-Showcase.git
cd RooMe-Showcase/engineering-examples
python -m pip install -r requirements.txt

python -m data_models.example
python -m social_graph.example
python -m compatibility_scoring.example
python -m global_optimization.example
python -m personalized_learning.example

python -m pytest
```

The first two examples need only the standard library. The optimizer uses the CBC solver that comes with PuLP.

## How this relates to RooMe

RooMe's source code is private. These are focused versions written for this repository, not extracts. They keep the algorithms and leave out the database, caching, scheduling and monitoring around them. Each folder's README lists what was simplified.

- **The numbers are illustrative.** Weights, tie strengths, curves, limits and prior widths were chosen for these examples. They are not RooMe's configuration.
- **The behavior was compared with the real code.** With RooMe's constants replaced by the illustrative ones, both versions ran on the same synthetic inputs:

| Example | Compared on | Result |
|---|---|---|
| Social graph | 245,876 pairs of people in 400 random graphs | same value, length and number of tied paths |
| Global optimization | the sample market and 60 random ones | same limits, same candidates, same value on all six goals |
| Compatibility scoring | 20,000 random pairs | same accept or refuse decision, same score up to rounding |
| Personalized learning | 840 synthetic reactions | same coefficients up to solver tolerance |

- **Authorship.** Like RooMe itself, these examples were developed with Claude, an AI coding assistant. [My role](../README.md#my-role) describes who did what.
