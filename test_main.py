import math
import os
import tempfile
import unittest
from pathlib import Path

# Run without a window or a sound card
os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')

import pygame

import main
from maps import LEVELS
from sounds import RECIPES, synthesize


class RecordingSurface(pygame.Surface):
    """A screen that remembers where things were drawn on it."""

    def __init__(self, size):
        super().__init__(size)
        self.drawn = []

    def blit(self, source, dest, *args, **kwargs):
        rect = super().blit(source, dest, *args, **kwargs)
        self.drawn.append(pygame.Rect(dest[:2], source.get_size()))
        return rect


class GameTest(unittest.TestCase):
    def setUp(self):
        # Keep the player's real best score out of the tests
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        main.SCORE_FILE = Path(folder.name) / 'score.json'
        self.game = main.Game()
        self.player = self.game.player
        # An empty arena, so that random spawns can't affect a test
        self.game.enemies = []
        self.game.pickups = []
        self.game.delta_time = 16

    def press(self, key):
        pygame.event.clear()
        pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=key))
        self.game.check_events()

    def shoot(self):
        pygame.event.clear()
        pygame.event.post(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=(0, 0)))
        self.game.check_events()
        self.game.draw()


class RaycastingTest(GameTest):
    def test_middle_ray_measures_the_distance_to_the_wall(self):
        # Row 8 is clear from the player to the wall at x = 14
        self.player.x, self.player.y, self.player.angle = 1.5, 8.5, 0
        self.game.raycasting.ray_cast()
        depths = [hit[0] for hit in self.game.raycasting.ray_casting_result]
        self.assertEqual(len(depths), main.NUM_RAYS)
        self.assertAlmostEqual(depths[main.NUM_RAYS // 2], 12.5, places=2)

    def test_a_flat_wall_has_no_fisheye(self):
        self.player.x, self.player.y, self.player.angle = 12.5, 8.5, 0
        self.game.raycasting.ray_cast()
        middle = main.NUM_RAYS // 2
        for hit in self.game.raycasting.ray_casting_result[middle - 50:middle + 50]:
            self.assertAlmostEqual(hit[0], 1.5, places=2)


class PlayerTest(GameTest):
    def test_walls_stop_the_player(self):
        self.player.x, self.player.y = 1.5, 5.5
        self.player.check_wall_collision(-0.5, 0)
        self.assertEqual(self.player.pos, (1.5, 5.5))

    def test_the_player_slides_along_a_wall(self):
        self.player.x, self.player.y = 1.5, 5.5
        self.player.check_wall_collision(-0.5, 1)
        self.assertEqual(self.player.pos, (1.5, 6.5))

    def test_running_out_of_health_ends_the_game(self):
        self.player.take_damage(99)
        self.assertFalse(self.player.game_over)
        self.player.take_damage(50)
        self.assertTrue(self.player.game_over)
        self.assertEqual(self.player.health, 0)

    def test_reloading_takes_time(self):
        weapon = self.player.current_weapon
        weapon.ammo = 0
        self.player.start_reload()
        self.game.delta_time = weapon.reload_duration - 1
        self.player.update()
        self.assertEqual(self.player.ammo, 0)
        self.game.delta_time = 1
        self.player.update()
        self.assertEqual(self.player.ammo, weapon.magazine)
        self.assertFalse(self.player.reloading)

    def test_looking_around_does_not_depend_on_the_frame_rate(self):
        real = pygame.mouse.get_rel
        self.addCleanup(setattr, pygame.mouse, 'get_rel', real)
        turns = []
        for frames, self.game.delta_time in ((30, 16), (15, 33)):
            self.player.angle = 0
            pygame.mouse.get_rel = lambda: (300 / frames, 0)
            for _ in range(frames):
                self.player.mouse_control()
            turns.append(self.player.angle)
        self.assertAlmostEqual(*turns)

    def test_standing_at_a_wall_keeps_strips_on_the_screen(self):
        self.player.x, self.player.y, self.player.angle = 1.5, 5.5, math.pi
        for _ in range(200):
            self.player.check_wall_collision(-0.06, 0)
        self.assertGreaterEqual(self.player.x, 1 + main.PLAYER_RADIUS)
        self.game.screen = RecordingSurface(main.RES)
        self.game.raycasting.ray_cast()
        self.assertTrue(all(strip.height <= main.HEIGHT for strip in self.game.screen.drawn))


class CombatTest(GameTest):
    def setUp(self):
        super().setUp()
        self.player.x, self.player.y, self.player.angle = 1.5, 8.5, 0

    def add_enemy(self, x, y):
        enemy = main.SpriteObject(self.game, pos=(x, y))
        self.game.enemies.append(enemy)
        return enemy

    def test_the_pistol_takes_one_health_and_one_bullet(self):
        enemy = self.add_enemy(4.5, 8.5)
        self.shoot()
        self.assertEqual(enemy.health, 2)
        self.assertEqual(self.player.ammo, 11)

    def test_no_shooting_while_reloading(self):
        self.player.current_weapon.ammo = 5
        self.player.start_reload()
        self.shoot()
        self.assertEqual(self.player.ammo, 5)

    def test_swapping_guns_does_not_skip_the_wait_between_shots(self):
        self.shoot()
        self.press(pygame.K_2)
        self.assertEqual(self.player.weapon_index, 0)

    def test_the_shotgun_kills_up_close_in_one_shot(self):
        enemy = self.add_enemy(3.5, 8.5)
        self.press(pygame.K_2)
        self.shoot()
        self.assertFalse(enemy.alive)
        self.assertEqual(self.player.kills, 1)

    def test_the_shotgun_is_weak_across_a_room(self):
        enemy = self.add_enemy(11.5, 8.5)
        self.press(pygame.K_2)
        self.shoot()
        self.assertEqual(enemy.health, 2)

    def test_shells_run_out(self):
        self.press(pygame.K_2)
        shotgun = self.player.current_weapon
        shotgun.ammo = 0
        shotgun.spare = 4
        shotgun.load()
        self.assertEqual((shotgun.ammo, shotgun.spare), (4, 0))
        shotgun.ammo = 0
        self.shoot()
        self.assertEqual(self.player.current_weapon.name, 'Pistol')

    def test_enemies_reach_the_player_from_everywhere(self):
        for level in range(len(LEVELS)):
            self.game.map = main.Map(self.game, level + 1)
            self.player.x, self.player.y = self.game.map.start
            self.player.health = 1e9
            self.game.delta_time = 50
            for x, y in self.game.map.open[::4]:
                enemy = main.Stalker(self.game, pos=(x + 0.5, y + 0.5))
                for _ in range(600):
                    enemy.update()
                    if math.hypot(enemy.x - self.player.x, enemy.y - self.player.y) <= enemy.attack_dist:
                        break
                else:
                    self.fail(f'stuck on map {level + 1} after starting at {x}, {y}')

    def test_fireballs_hit_from_where_they_were_thrown(self):
        spitter = main.Spitter(self.game, pos=(4.5, 8.5))
        spitter.charge = spitter.SPIT_MS
        spitter.update()
        fireball, = self.game.fireballs
        for _ in range(100):
            if fireball.alive:
                fireball.update()
        self.assertEqual(self.player.health, 100 - fireball.DAMAGE)
        self.assertAlmostEqual(self.player.hurt_from, 0)
        self.game.enemies = [spitter]
        self.game.draw()

    def test_only_the_nearest_enemy_is_hit(self):
        far, near = self.add_enemy(6.5, 8.5), self.add_enemy(3.5, 8.5)
        self.shoot()
        self.assertEqual((near.health, far.health), (2, 3))

    def test_walls_block_shots(self):
        # The block at (4, 7) stands between them
        self.player.y = 7.5
        enemy = self.add_enemy(7.5, 7.5)
        self.shoot()
        self.assertEqual(enemy.health, 3)

    def test_enemies_chase_the_player_then_attack(self):
        enemy = self.add_enemy(4.5, 8.5)
        enemy.update()
        self.assertLess(enemy.x, 4.5)
        self.assertEqual(self.player.health, 100)
        enemy.x = 2
        enemy.update()
        self.assertLess(self.player.health, 100)


class PickupTest(GameTest):
    def test_health_is_only_used_when_needed(self):
        pickup = main.Pickup(self.game, type='health', pos=self.player.pos)
        pickup.update()
        self.assertTrue(pickup.alive)
        self.player.health = 90
        pickup.update()
        self.assertFalse(pickup.alive)
        self.assertEqual(self.player.health, 100)


class SoundTest(unittest.TestCase):
    def test_every_sound_can_be_heard_without_clipping(self):
        for name in RECIPES:
            peak = max(map(abs, synthesize(name)))
            self.assertTrue(0.05 < peak <= 1, name)


class ScoreTest(GameTest):
    def test_the_best_score_is_remembered(self):
        self.player.kills = 7
        self.game.fire()
        self.assertEqual(main.load_best(), 7)
        main.SCORE_FILE.write_text('not a score')
        self.assertEqual(main.load_best(), 0)


class WaveTest(GameTest):
    def test_every_map_is_closed_and_connected(self):
        for wave, level in enumerate(LEVELS, 1):
            rows = level['rows']
            self.assertEqual({len(rows), *map(len, rows)}, {15})
            edge = rows[0] + rows[-1] + ''.join(row[0] + row[-1] for row in rows)
            self.assertEqual(set(edge), {'#'})
            game_map = main.Map(self.game, wave)
            start = tuple(map(int, game_map.start))
            self.assertEqual(len(game_map.distances(start)), len(game_map.open))

    def test_enemies_start_at_a_distance(self):
        for _ in range(50):
            self.game.start_wave()
            for e in self.game.enemies:
                self.assertGreater(math.hypot(e.x - self.player.x, e.y - self.player.y), main.SPAWN_DISTANCE)

    def test_each_wave_is_bigger_and_stalkers_arrive_in_wave_two(self):
        self.game.start_wave()
        first = self.game.enemies
        self.assertEqual(len(first), 6)
        self.assertFalse(any(isinstance(e, main.Stalker) for e in first))
        for enemy in first:
            enemy.alive = False
        self.press(pygame.K_r)
        self.assertEqual(self.game.wave, 2)
        self.assertEqual(len(self.game.enemies), 8)
        self.assertTrue(any(isinstance(e, main.Stalker) for e in self.game.enemies))

    def test_nothing_spawns_inside_a_wall(self):
        self.game.wave = 20
        self.game.start_wave()
        for thing in self.game.enemies + self.game.pickups:
            self.assertNotIn((int(thing.x), int(thing.y)), self.game.map.world_map)


class HudTest(GameTest):
    def check_hud(self):
        self.game.screen = RecordingSurface(main.RES)
        self.game.draw()
        hud = [rect for rect in self.game.screen.drawn if rect.top >= main.HEIGHT - 80]
        self.assertEqual(len(hud), 3)
        for rect in hud:
            self.assertTrue(self.game.screen.get_rect().contains(rect))
        left, middle, right = sorted(hud, key=lambda rect: rect.left)
        self.assertLess(left.right, middle.left)
        self.assertLess(middle.right, right.left)

    def test_text_never_overlaps(self):
        self.game.enemies = [main.SpriteObject(self.game, pos=(12.5, 12.5))]
        self.player.kills, self.game.wave = 999, 99
        self.press(pygame.K_2)
        self.check_hud()
        self.player.current_weapon.ammo = 0
        self.player.start_reload()
        self.check_hud()


if __name__ == '__main__':
    unittest.main()
