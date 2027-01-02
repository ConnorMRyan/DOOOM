# DOOOM

[![Tests](https://github.com/ConnorMRyan/DOOOM/actions/workflows/tests.yml/badge.svg)](https://github.com/ConnorMRyan/DOOOM/actions/workflows/tests.yml)

A small first-person shooter in the style of early 90s games, written in Python with [pygame](https://www.pygame.org/). There are no image files, sound files or 3D libraries: the walls are drawn by raycasting, and every texture, enemy, gun and sound is generated in code.

**[Play it in your browser](https://connorryan.dev/dooom/)**, in a TypeScript version of this game with the same maps, enemies, weapons and sounds.

![Two demons in a blue brick room, with a map of the level in the corner](docs/screenshot.png)

## Play the original

You need Python 3.13 and [uv](https://docs.astral.sh/uv/).

```
uv run python main.py
```

Clear each wave of enemies to reach a bigger one on the next of four maps. A faster enemy, the Stalker, appears from wave 2. The Spitter throws fireballs from wave 3, and glows just before it does.

The shotgun is deadly up close but weak across a room, and its shells have to be found. The pistol is exact and never runs out of spare bullets. Your best score is kept in `.dooom.json` in your home folder.

| Input | What it does |
| --- | --- |
| W, A, S, D | Move |
| Mouse or left and right arrows | Look |
| Left click | Shoot |
| 1, 2 | Pistol, shotgun |
| R | Reload, start the next wave, or restart after dying |
| M | Turn sound on or off |
| Esc | Quit |

## How it works

The world is a flat, 15 by 15 grid. For each of 600 columns on the screen, the game sends a ray across the grid until it hits a wall, then draws a strip of brick that gets shorter with distance. It measures that distance straight ahead instead of along the ray, because otherwise the walls would bulge like a fisheye photo.

Enemies find you with a breadth-first search over the grid. Each sound is a few notes that slide from one pitch to another, mixed with random hiss.

The tests check that geometry, along with collisions, weapons, enemy behavior, maps, sounds and waves.

## Also here

`platformer_1d.py` is a platformer with only one dimension. You move along a line and dash through hazards to reach the goal.

```
uv run python platformer_1d.py
```

## Test it

```
uv run python -m unittest
```

## More

DOOOM is by [Connor Ryan](https://connorryan.dev).
