import os
import unittest

# Run without a window or a sound card
os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')

import pygame

import main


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
        self.player.check_wall_collision(-1, 0)
        self.assertEqual(self.player.pos, (1.5, 5.5))

    def test_the_player_slides_along_a_wall(self):
        self.player.x, self.player.y = 1.5, 5.5
        self.player.check_wall_collision(-1, 1)
        self.assertEqual(self.player.pos, (1.5, 6.5))

    def test_running_out_of_health_ends_the_game(self):
        self.player.take_damage(99)
        self.assertFalse(self.player.game_over)
        self.player.take_damage(50)
        self.assertTrue(self.player.game_over)
        self.assertEqual(self.player.health, 0)

    def test_reloading_takes_time(self):
        self.player.ammo = 0
        self.player.start_reload()
        self.game.delta_time = self.player.reload_duration - 1
        self.player.update()
        self.assertEqual(self.player.ammo, 0)
        self.game.delta_time = 1
        self.player.update()
        self.assertEqual(self.player.ammo, self.player.max_ammo)
        self.assertFalse(self.player.reloading)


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
        self.assertEqual(self.player.ammo, 29)

    def test_the_shotgun_kills_in_one_shot(self):
        enemy = self.add_enemy(4.5, 8.5)
        self.press(pygame.K_2)
        self.shoot()
        self.assertFalse(enemy.alive)
        self.assertEqual(self.player.kills, 1)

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


class WaveTest(GameTest):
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
        self.player.ammo = 0
        self.player.start_reload()
        self.check_hud()


if __name__ == '__main__':
    unittest.main()
