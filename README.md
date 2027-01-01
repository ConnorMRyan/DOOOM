# DOOOM

[![Tests](https://github.com/ConnorMRyan/DOOOM/actions/workflows/tests.yml/badge.svg)](https://github.com/ConnorMRyan/DOOOM/actions/workflows/tests.yml)

A small first-person shooter in the style of early 90s games, written in Python with [pygame](https://www.pygame.org/). There are no image files or 3D libraries: the walls are drawn by raycasting, and every texture, enemy and gun is generated in code.

![A brick corridor with enemies ahead](docs/screenshot.png)

## Play it

You need Python 3.13 and [uv](https://docs.astral.sh/uv/).

```
uv run python main.py
```

Clear each wave of enemies to reach a bigger one. A faster enemy, the Stalker, appears from wave 2.

| Input | What it does |
| --- | --- |
| W, A, S, D | Move |
| Mouse or left and right arrows | Look |
| Left click | Shoot |
| 1, 2 | Pistol, shotgun |
| R | Reload, start the next wave, or restart after dying |
| Esc | Quit |

## Also here

`platformer_1d.py` is a platformer with only one dimension. You move along a line and dash through hazards to reach the goal.

```
uv run python platformer_1d.py
```

## Test it

```
uv run python -m unittest
```
