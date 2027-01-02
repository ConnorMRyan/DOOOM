import json
import math
import random
from pathlib import Path

import pygame

from maps import LEVELS
from sounds import Speaker

# Settings
RES = WIDTH, HEIGHT = 1200, 800
HALF_WIDTH = WIDTH // 2
HALF_HEIGHT = HEIGHT // 2
FPS = 60

PLAYER_ANGLE = 0
PLAYER_SPEED = 0.004
PLAYER_RADIUS = 0.2
PLAYER_ROT_SPEED = 0.002
MOUSE_SENSITIVITY = 0.005
# A slow frame counts as this long at most, so nobody can jump through a wall
MAX_FRAME_MS = 50

FOV = math.pi / 3
HALF_FOV = FOV / 2
NUM_RAYS = WIDTH // 2
DELTA_ANGLE = FOV / NUM_RAYS
MAX_DEPTH = 20

SCREEN_DIST = HALF_WIDTH / math.tan(HALF_FOV)
SCALE = WIDTH // NUM_RAYS

TEXTURE_SIZE = 256

MINIMAP_CELL = 10
MAP_SIZE = len(LEVELS[0]['rows'])
SPAWN_DISTANCE = 4
SCORE_FILE = Path.home() / '.dooom.json'


def load_best():
    try:
        return int(json.loads(SCORE_FILE.read_text())['best'])
    except (OSError, ValueError, KeyError, TypeError):
        return 0


def save_best(kills):
    try:
        SCORE_FILE.write_text(json.dumps({'best': kills}))
    except OSError:
        pass  # The game is still playable without a saved score


def wrap(angle):
    """The same angle, from -pi to pi."""
    return (angle + math.pi) % math.tau - math.pi


class Player:
    def __init__(self, game):
        self.game = game
        self.x, self.y = game.map.start
        self.angle = PLAYER_ANGLE
        self.shot = False
        self.health = 100
        self.game_over = False
        self.kills = 0
        self.reloading = False
        self.reload_timer = 0
        self.damage_flash_timer = 0
        self.damage_flash_duration = 200
        self.weapon_index = 0
        self.hurt_from = 0  # Direction on the map that the last hit came from
        self.walked = 0

    @property
    def current_weapon(self):
        return self.game.weapons[self.weapon_index]

    @property
    def ammo(self):
        return self.current_weapon.ammo

    def take_damage(self, amount, source=None):
        if not self.game_over:
            # Bites land on every frame, so only make a noise when the last one has faded
            if self.damage_flash_timer < 20:
                self.game.play('hurt', source)
            self.health = max(0, self.health - amount)
            self.damage_flash_timer = self.damage_flash_duration
            if source:
                self.hurt_from = math.atan2(source[1] - self.y, source[0] - self.x)
            if self.health <= 0:
                self.game_over = True
                self.game.play('dead')

    def start_reload(self):
        weapon = self.current_weapon
        if not self.reloading and weapon.ammo < weapon.magazine and weapon.spare > 0 and not self.game_over:
            self.reloading = True
            self.reload_timer = 0
            self.game.play('reload')

    def swap(self, index):
        """Changes guns, unless one is still firing. Putting a gun away cancels its reload."""
        if index != self.weapon_index and not self.current_weapon.firing:
            self.weapon_index = index
            self.reloading = False

    def shoot(self):
        weapon = self.current_weapon
        if self.game_over or self.reloading or weapon.firing:
            return
        if weapon.ammo > 0:
            self.shot = True
            weapon.ammo -= 1
            weapon.start_firing()
            self.game.play(weapon.name.lower())
        elif weapon.spare > 0:
            self.start_reload()
        else:
            self.swap(0)

    def update(self):
        if not self.game_over:
            self.movement()
            self.mouse_control()
        if self.damage_flash_timer > 0:
            self.damage_flash_timer -= self.game.delta_time
        if self.reloading:
            self.reload_timer += self.game.delta_time
            if self.reload_timer >= self.current_weapon.reload_duration:
                self.current_weapon.load()
                self.reloading = False
                self.reload_timer = 0

    def mouse_control(self):
        # The mouse is already measured in distance moved, so the length of the frame doesn't matter
        self.angle += pygame.mouse.get_rel()[0] * MOUSE_SENSITIVITY

    def movement(self):
        sin_a = math.sin(self.angle)
        cos_a = math.cos(self.angle)
        dx, dy = 0, 0
        speed = PLAYER_SPEED * self.game.delta_time

        keys = pygame.key.get_pressed()
        if keys[pygame.K_w]:
            dx += speed * cos_a
            dy += speed * sin_a
        if keys[pygame.K_s]:
            dx -= speed * cos_a
            dy -= speed * sin_a
        if keys[pygame.K_a]:
            dx += speed * sin_a
            dy -= speed * cos_a
        if keys[pygame.K_d]:
            dx -= speed * sin_a
            dy += speed * cos_a
        if keys[pygame.K_LEFT]:
            self.angle -= PLAYER_ROT_SPEED * self.game.delta_time
        if keys[pygame.K_RIGHT]:
            self.angle += PLAYER_ROT_SPEED * self.game.delta_time

        # Moving diagonally is no faster than moving straight
        length = math.hypot(dx, dy)
        if length > speed:
            dx, dy = dx * speed / length, dy * speed / length
        x, y = self.pos
        self.check_wall_collision(dx, dy)
        self.angle %= math.tau
        self.walked += math.hypot(self.x - x, self.y - y)
        if self.walked > 1.3:
            self.walked = 0
            self.game.play('step')

    def check_wall_collision(self, dx, dy):
        if not self.game.map.blocked(self.x + dx, self.y, PLAYER_RADIUS):
            self.x += dx
        if not self.game.map.blocked(self.x, self.y + dy, PLAYER_RADIUS):
            self.y += dy

    @property
    def pos(self):
        return self.x, self.y

    @property
    def map_pos(self):
        return int(self.x), int(self.y)


class Map:
    def __init__(self, game, wave=1):
        self.game = game
        level = LEVELS[(wave - 1) % len(LEVELS)]
        self.mini_map = level['rows']
        self.start = level['start']
        self.brick = level['brick']
        self.world_map = {}
        self.open = []
        self.get_map()
        self.wall_texture = self.generate_texture()
        self.picture = self.draw_picture()
        self.steps_from = None
        self.steps = {}

    def generate_texture(self):
        # Generate a brick-like texture
        texture = pygame.Surface((TEXTURE_SIZE, TEXTURE_SIZE))
        texture.fill(self.brick)
        # Draw bricks
        brick_h = TEXTURE_SIZE // 8
        brick_w = TEXTURE_SIZE // 4
        for y in range(0, TEXTURE_SIZE, brick_h):
            offset = (y // brick_h % 2) * (brick_w // 2)
            pygame.draw.line(texture, (50, 50, 50), (0, y), (TEXTURE_SIZE, y), 2)  # Mortar
            for x in range(0, TEXTURE_SIZE + brick_w, brick_w):
                pygame.draw.line(texture, (50, 50, 50), (x - offset, y), (x - offset, y + brick_h), 2)
        
        # Add some noise/detail
        for _ in range(1000):
            rx = random.randint(0, TEXTURE_SIZE - 1)
            ry = random.randint(0, TEXTURE_SIZE - 1)
            light = random.uniform(0.8, 1.2)
            texture.set_at((rx, ry), [min(255, int(c * light)) for c in texture.get_at((rx, ry))[:3]])

        return texture

    def get_map(self):
        for j, row in enumerate(self.mini_map):
            for i, value in enumerate(row):
                if value == '#':
                    self.world_map[(i, j)] = True
                else:
                    self.open.append((i, j))

    def draw_picture(self):
        picture = pygame.Surface((MAP_SIZE * MINIMAP_CELL, MAP_SIZE * MINIMAP_CELL), pygame.SRCALPHA)
        picture.fill((0, 0, 0, 150))
        for x, y in self.world_map:
            picture.fill((255, 255, 255, 110), (x * MINIMAP_CELL, y * MINIMAP_CELL, MINIMAP_CELL, MINIMAP_CELL))
        return picture

    def blocked(self, x, y, radius):
        """Whether a body this wide would touch a wall here."""
        return any((int(x + i), int(y + j)) in self.world_map for i in (-radius, radius) for j in (-radius, radius))

    def clear(self, start, end, radius):
        """Whether a body this wide can walk straight from one spot to another."""
        (x1, y1), (x2, y2) = start, end
        steps = math.ceil(math.hypot(x2 - x1, y2 - y1) / 0.1)
        return not any(self.blocked(x1 + (x2 - x1) * i / steps, y1 + (y2 - y1) * i / steps, radius)
                       for i in range(1, steps + 1))

    def distances(self, target):
        """Steps from every open square to the target's square, by breadth-first search."""
        if target != self.steps_from:
            self.steps_from = target
            self.steps = {target: 0}
            queue = [target]
            for x, y in queue:
                for spot in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                    if spot not in self.steps and spot not in self.world_map:
                        self.steps[spot] = self.steps[x, y] + 1
                        queue.append(spot)
        return self.steps

    def waypoint(self, start, target, radius):
        """Where to head next: straight for the target if the way is clear, or else as far along the route
        as a straight line goes."""
        if self.clear(start, target, radius):
            return target
        steps = self.distances((int(target[0]), int(target[1])))
        x, y = int(start[0]), int(start[1])
        best = (x + 0.5, y + 0.5)
        while steps.get((x, y), 0) > 0:
            x, y = next(spot for spot in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1))
                        if steps.get(spot) == steps[x, y] - 1)
            if not self.clear(start, (x + 0.5, y + 0.5), radius):
                break
            best = (x + 0.5, y + 0.5)
        return best


class Raycasting:
    def __init__(self, game):
        self.game = game
        self.ray_casting_result = []

    def ray_cast(self):
        self.ray_casting_result = []
        ox, oy = self.game.player.pos
        x_map, y_map = self.game.player.map_pos

        ray_angle = self.game.player.angle - HALF_FOV + 0.0001
        for ray in range(NUM_RAYS):
            sin_a = math.sin(ray_angle)
            cos_a = math.cos(ray_angle)

            # Horizontal intersections
            y_hor, dy = (y_map + 1, 1) if sin_a > 0 else (y_map - 1e-6, -1)
            depth_hor = (y_hor - oy) / sin_a
            x_hor = ox + depth_hor * cos_a
            delta_depth_h = dy / sin_a
            dx_h = delta_depth_h * cos_a

            for _ in range(MAX_DEPTH):
                if (int(x_hor), int(y_hor)) in self.game.map.world_map:
                    break
                x_hor += dx_h
                y_hor += dy
                depth_hor += delta_depth_h
            else:
                depth_hor = float('inf')

            # Vertical intersections
            x_vert, dx = (x_map + 1, 1) if cos_a > 0 else (x_map - 1e-6, -1)
            depth_vert = (x_vert - ox) / cos_a
            y_vert = oy + depth_vert * sin_a
            delta_depth_v = dx / cos_a
            dy_v = delta_depth_v * sin_a

            for _ in range(MAX_DEPTH):
                if (int(x_vert), int(y_vert)) in self.game.map.world_map:
                    break
                x_vert += dx
                y_vert += dy_v
                depth_vert += delta_depth_v
            else:
                depth_vert = float('inf')

            # Pick closer hit; vertical walls are darker for contrast
            if depth_vert < depth_hor:
                depth = depth_vert
                offset = y_vert % 1
            else:
                depth = depth_hor
                offset = x_hor % 1

            # Remove fisheye
            depth *= math.cos(self.game.player.angle - ray_angle)

            proj_height = SCREEN_DIST / (depth + 0.0001)
            
            # Wall texturing. Up close, most of the strip is off the screen, so only scale the part that shows
            height = min(HEIGHT, max(1, int(proj_height)))
            shown = max(1, min(TEXTURE_SIZE, math.ceil(TEXTURE_SIZE * height / max(1, proj_height))))
            wall_column = self.game.map.wall_texture.subsurface(
                offset * (TEXTURE_SIZE - 1), (TEXTURE_SIZE - shown) // 2, 1, shown
            )
            wall_column = pygame.transform.scale(wall_column, (SCALE, height))

            # Shading
            brightness = min(255, 255 / (1 + depth * 0.5))
            if depth_vert < depth_hor:
                brightness *= 0.7
            wall_column.fill((brightness, brightness, brightness), special_flags=pygame.BLEND_RGB_MULT)

            self.game.screen.blit(wall_column, (ray * SCALE, HALF_HEIGHT - height // 2))

            self.ray_casting_result.append((depth, proj_height, None, ray))
            ray_angle += DELTA_ANGLE

    def open_line(self, start, end):
        """Whether there is no wall between two spots."""
        return self.game.map.clear(start, end, 0)


class SpriteObject:
    ready = False  # Whether it's about to attack

    def __init__(self, game, pos=(10.5, 3.5), scale=0.7, shift=0.27, color_variant='r'):
        self.game = game
        self.player = game.player
        self.x, self.y = pos
        self.color_variant = color_variant
        self.image = self._make_image()
        self.IMAGE_WIDTH = self.image.get_width()
        self.IMAGE_HALF_WIDTH = self.IMAGE_WIDTH // 2
        self.IMAGE_RATIO = self.IMAGE_WIDTH / self.image.get_height()
        self.dx = self.dy = self.theta = 0
        self.screen_x = 0
        self.dist = self.norm_dist = 1
        self.sprite_half_width = 0
        self.SPRITE_SCALE = scale
        self.SPRITE_HEIGHT_SHIFT = shift
        self.alive = True
        self.health = 3
        self.attack_dist = 0.8
        self.damage_per_sec = 10
        self.speed = 0.001
        self.hit_flash = 0
        self.damage_indicators = []
        self.radius = scale * self.IMAGE_RATIO / 2
        self.growl_timer = random.uniform(1000, 7000)
        self.target = None
        self.plan_timer = 0

    def _make_image(self):
        # 16×20 pixel-art demon, each art pixel is 10 screen pixels → 160×200 surface
        psize = 10
        main_c, shadow_c, highlight_c = {
            'r': ((192, 44, 16, 255), (110, 16, 5, 255), (245, 95, 44, 255)),
            'b': ((16, 120, 192, 255), (5, 40, 110, 255), (44, 160, 245, 255)),
            'g': ((70, 140, 40, 255), (30, 70, 15, 255), (130, 200, 80, 255)),
        }[self.color_variant]
        palette = {
            ' ': None,
            'k': ( 15,   5,   0, 255),  # near-black outline
            'r': shadow_c,  # dark red shadow
            'm': main_c,  # main face red
            'h': highlight_c,  # highlight / brow ridge
            'y': (175, 125,   0, 255),  # dim yellow (eye surround)
            'Y': (255, 215,  10, 255),  # bright iris
            'B': (  5,   5,  12, 255),  # pupil
            'd': ( 55,   9,   2, 255),  # very dark (tooth gaps, chin cleft)
            'W': (255, 248, 224, 255),  # tooth white
            'w': (180, 170, 150, 255),  # tooth shadow
            'C': (218, 192, 150, 255),  # claw / bone ivory
            'o': (255, 130,   0, 255),  # fire
            'O': (255, 225, 110, 255),  # bright fire
        }
        art = [
            "    kkkkkkkkk   ",  # 0  head top
            "   krmmmmmmmmrk ",  # 1
            "  krmmmmmmmmmrk ",  # 2
            "  krmmmmmmmmmrk ",  # 3  forehead
            " krmhyYYmYYyhmrk",  # 4  eyes – iris top
            " krmhyYBmBYyhmrk",  # 5  eyes – pupils
            " krmhyYYmYYyhmrk",  # 6  eyes – iris bottom
            " krmmmmmmmmmmmrk",  # 7  cheeks
            " krmmmmmmmmmmmrk",  # 8  above mouth
            " krmmdkdkdkdmmrk",  # 9  upper lip / tooth gaps (k = dark gap)
            " krmmWwWwWwWmmrk",  # 10 teeth (W = white, w = shadow)
            " krmmmmmdmmmmmrk",  # 11 chin (d = cleft)
            " krrmmmmmmmmmrrk",  # 12 lower chin
            "  krrrmmmmrrrk  ",  # 13 neck top
            "   krrrrrrrrk   ",  # 14 neck
            "   krmmmmmmrk   ",  # 15 neck body
            "  krmmmmmmmmmrk ",  # 16 shoulders
            " krrrmmmmmmmrrrk",  # 17 upper torso
            " kCCrmmmmmmrCCk ",  # 18 arms / claws
            "kCCCrmmmmmmrCCCk",  # 19 claw tips
        ]
        if self.color_variant == 'g':
            # The spitter's mouth is open, with a fire inside
            art[9:12] = [" krmmmkkkkkmmmrk", " krmmkoOOOokmmrk", " krmmmkoOokmmmrk"]
        art_w, art_h = len(art[0]), len(art)  # 16, 20
        surf = pygame.Surface((art_w * psize, art_h * psize), pygame.SRCALPHA)
        for row, line in enumerate(art):
            for col, ch in enumerate(line):
                color = palette.get(ch)
                if color is not None:
                    pygame.draw.rect(surf, color,
                                     (col * psize, row * psize, psize, psize))
        return surf

    def update(self):
        if self.hit_flash > 0:
            self.hit_flash -= 1
        if self.alive and not self.player.game_over:
            self.growl_timer -= self.game.delta_time
            if self.growl_timer <= 0:
                self.growl_timer = random.uniform(4000, 10000)
                self.game.play('growl', (self.x, self.y))
            self.act(math.hypot(self.player.x - self.x, self.player.y - self.y))

        # Update damage indicators
        for ind in self.damage_indicators[:]:
            ind['timer'] -= self.game.delta_time
            ind['y'] -= 0.05 * self.game.delta_time
            if ind['timer'] <= 0:
                self.damage_indicators.remove(ind)

    def act(self, dist):
        if dist <= self.attack_dist and self.sees_player():
            self.player.take_damage(self.damage_per_sec * self.game.delta_time / 1000, (self.x, self.y))
        else:
            self.chase()

    def sees_player(self):
        return self.game.raycasting.open_line((self.x, self.y), self.player.pos)

    def chase(self):
        # Finding the way takes a while, so plan a few times a second instead of on every frame
        self.plan_timer -= self.game.delta_time
        if self.target is None or self.plan_timer <= 0:
            self.plan_timer = 150
            self.target = self.game.map.waypoint((self.x, self.y), self.player.pos, self.radius)
        dx, dy = self.target[0] - self.x, self.target[1] - self.y
        left = math.hypot(dx, dy)
        if left < 0.05:
            self.plan_timer = 0
        pace = min(self.speed * self.game.delta_time, left) / (left or 1)
        self.walk(dx * pace, dy * pace)

    def walk(self, dx, dy):
        if not self.game.map.blocked(self.x + dx, self.y, self.radius):
            self.x += dx
        if not self.game.map.blocked(self.x, self.y + dy, self.radius):
            self.y += dy

    def get_sprite_projection(self):
        proj = SCREEN_DIST / self.norm_dist * self.SPRITE_SCALE
        proj_w, proj_h = proj * self.IMAGE_RATIO, proj

        img = self.image
        if self.hit_flash > 0:
            img = img.copy()
            overlay = pygame.Surface(img.get_size(), pygame.SRCALPHA)
            overlay.fill((255, 80, 80, 160))
            img.blit(overlay, (0, 0))

        elif self.ready:
            img = img.copy()
            img.fill((70, 70, 40, 0), special_flags=pygame.BLEND_RGBA_ADD)

        scaled = pygame.transform.scale(img, (int(proj_w), int(proj_h)))
        self.sprite_half_width = proj_w // 2
        pos = (self.screen_x - self.sprite_half_width,
               HALF_HEIGHT - proj_h // 2 + proj_h * self.SPRITE_HEIGHT_SHIFT)

        if 0 < self.screen_x < WIDTH:
            ray_idx = int(self.screen_x // SCALE)
            if 0 <= ray_idx < len(self.game.raycasting.ray_casting_result):
                if self.norm_dist < self.game.raycasting.ray_casting_result[ray_idx][0]:
                    self.game.screen.blit(scaled, pos)

    def get_sprite(self):
        dx = self.x - self.player.x
        dy = self.y - self.player.y
        self.theta = math.atan2(dy, dx)
        delta = wrap(self.theta - self.player.angle)
        delta_rays = delta / DELTA_ANGLE
        self.screen_x = (HALF_WIDTH // SCALE + delta_rays) * SCALE
        self.dist = math.hypot(dx, dy)
        self.norm_dist = self.dist * math.cos(delta)
        if -self.IMAGE_HALF_WIDTH < self.screen_x < (WIDTH + self.IMAGE_HALF_WIDTH) and self.norm_dist > 0.5:
            self.get_sprite_projection()

    def draw(self):
        if self.alive:
            self.get_sprite()
            # Draw damage indicators
            for ind in self.damage_indicators:
                txt = self.game.font.render(f"-{ind['val']}", True, 'red')
                self.game.screen.blit(txt, (self.screen_x - txt.get_width() // 2, 
                                            HALF_HEIGHT - self.sprite_half_width + ind['y']))

    def check_hit(self, offset=0):
        """Call after get_sprite(). Returns True if a pellet this far from the crosshair hit this enemy."""
        if not self.alive or self.norm_dist <= 0:
            return False
        aim = HALF_WIDTH + offset / DELTA_ANGLE * SCALE
        half_width = SCREEN_DIST / self.norm_dist * self.SPRITE_SCALE * self.IMAGE_RATIO / 2
        if not aim - half_width < self.screen_x < aim + half_width:
            return False
        ray_idx = max(0, min(NUM_RAYS - 1, int(self.screen_x // SCALE)))
        if self.norm_dist >= self.game.raycasting.ray_casting_result[ray_idx][0]:
            return False
        self.health -= 1
        self.hit_flash = 6
        if self.health <= 0:
            self.alive = False
            self.player.kills += 1
        return True


class Pickup(SpriteObject):
    def __init__(self, game, type='health', pos=(10.5, 3.5)):
        super().__init__(game, pos, scale=0.4, shift=0.6)
        self.type = type
        self.image = self._make_pickup_image()

    def _make_pickup_image(self):
        surf = pygame.Surface((100, 100), pygame.SRCALPHA)
        if self.type == 'health':
            pygame.draw.circle(surf, 'white', (50, 50), 40)
            pygame.draw.rect(surf, 'red', (40, 20, 20, 60))
            pygame.draw.rect(surf, 'red', (20, 40, 60, 20))
        else: # ammo
            pygame.draw.rect(surf, 'gold', (20, 20, 60, 60))
            pygame.draw.rect(surf, 'black', (30, 30, 40, 40), 5)
        return surf

    def update(self):
        if self.alive:
            dx = self.player.x - self.x
            dy = self.player.y - self.y
            if math.hypot(dx, dy) < 0.5:
                if self.type == 'health' and self.player.health < 100:
                    self.player.health = min(100, self.player.health + 25)
                    self.alive = False
                    self.game.play('pickup')
                elif self.type == 'ammo':
                    self.game.weapons[1].spare += SHELLS_IN_BOX
                    self.alive = False
                    self.game.play('pickup')


class Stalker(SpriteObject):
    def __init__(self, game, pos=(10.5, 3.5)):
        super().__init__(game, pos, scale=0.5, shift=0.5, color_variant='b')
        self.health = 1
        self.speed = 0.002
        self.damage_per_sec = 20


class Spitter(SpriteObject):
    """Keeps its distance and throws fireballs. It glows for the last half second before each one."""
    SPIT_MS = 2400
    GLOW_MS = 500
    RANGE = 8

    def __init__(self, game, pos=(10.5, 3.5)):
        super().__init__(game, pos, scale=0.65, shift=0.3, color_variant='g')
        self.health = 2
        self.speed = 0.0008
        self.charge = 0

    @property
    def ready(self):
        return self.charge > self.SPIT_MS - self.GLOW_MS

    def act(self, dist):
        seen = self.sees_player()
        self.charge = self.charge + self.game.delta_time if seen and dist < self.RANGE else 0
        if self.charge >= self.SPIT_MS:
            self.charge = 0
            self.game.fireballs.append(Fireball(self.game, (self.x, self.y)))
            self.game.play('spit', (self.x, self.y))
        if not (seen and dist < 4):
            self.chase()


class Fireball(SpriteObject):
    SPEED = 0.0032
    DAMAGE = 12

    def __init__(self, game, pos):
        super().__init__(game, pos, scale=0.25, shift=0.3)
        self.image = pygame.Surface((64, 64), pygame.SRCALPHA)
        for color, radius in (((255, 90, 0), 32), ((255, 180, 30), 22), ((255, 255, 210), 12)):
            pygame.draw.circle(self.image, color, (32, 32), radius)
        self.IMAGE_RATIO = 1
        self.heading = math.atan2(self.player.y - self.y, self.player.x - self.x)

    def update(self):
        dx, dy = math.cos(self.heading), math.sin(self.heading)
        self.x += dx * self.SPEED * self.game.delta_time
        self.y += dy * self.SPEED * self.game.delta_time
        if math.hypot(self.player.x - self.x, self.player.y - self.y) < 0.35:
            self.player.take_damage(self.DAMAGE, (self.x - dx, self.y - dy))
            self.alive = False
        elif (int(self.x), int(self.y)) in self.game.map.world_map:
            self.alive = False


SHELLS_IN_BOX = 8


class Weapon:
    def __init__(self, game, name='Pistol', anim_speed=80, magazine=12, spare=math.inf, reload_duration=1000, pellets=(0,)):
        self.game = game
        self.name = name
        self.anim_speed = anim_speed
        self.magazine = self.ammo = magazine
        self.spare = spare
        self.reload_duration = reload_duration
        self.pellets = pellets  # How far each pellet flies from the crosshair, in radians
        self.frames = self._make_frames()
        first = self.frames[0]
        self.pos = (HALF_WIDTH - first.get_width() // 2, HEIGHT - first.get_height())
        self.firing = False
        self.frame_idx = 0
        self.anim_timer = 0

    def load(self):
        taken = min(self.magazine - self.ammo, self.spare)
        self.ammo += taken
        self.spare -= taken

    def start_firing(self):
        self.firing = True
        self.frame_idx = 0
        self.anim_timer = 0

    def _make_frames(self):
        frames = []
        for i in range(5):
            surf = pygame.Surface((400, 300), pygame.SRCALPHA)
            offset = i * 15 if i < 3 else (5 - i) * 15
            if self.name == 'Pistol':
                # Sleek grey pistol
                color = (70, 70, 70)
                pygame.draw.rect(surf, color, (170, 120 + offset, 60, 180))
                pygame.draw.rect(surf, (40, 40, 40), (170, 70 + offset, 60, 100))
            else:
                # Heavy green shotgun
                color = (30, 90, 30)
                pygame.draw.rect(surf, color, (140, 100 + offset, 120, 200))
                pygame.draw.rect(surf, (20, 60, 20), (140, 40 + offset, 120, 140))
                pygame.draw.rect(surf, (50, 50, 50), (185, 40 + offset, 30, 140))
            
            if i == 1:
                # Muzzle flash
                flash_size = 50 if self.name == 'Pistol' else 80
                pygame.draw.circle(surf, (255, 200, 0), (200, 40), flash_size)
                pygame.draw.circle(surf, (255, 255, 200), (200, 40), flash_size // 2)
            frames.append(surf)
        return frames

    def animate(self):
        if self.firing:
            self.anim_timer += self.game.delta_time
            if self.anim_timer > self.anim_speed:
                self.anim_timer = 0
                self.frame_idx += 1
                if self.frame_idx >= len(self.frames):
                    self.firing = False
                    self.frame_idx = 0

    def draw(self):
        self.animate()
        self.game.screen.blit(self.frames[self.frame_idx], self.pos)


class Game:
    def __init__(self):
        pygame.init()
        self.screen = pygame.display.set_mode(RES)
        pygame.display.set_caption('DOOOM')
        # Hiding and holding the mouse lets it turn forever without hitting the edge of the screen
        pygame.mouse.set_visible(False)
        pygame.event.set_grab(True)
        pygame.mouse.get_rel()
        self.speaker = Speaker()
        self.best = load_best()
        self.clock = pygame.time.Clock()
        self.delta_time = 1
        self.font = pygame.font.SysFont('arial', 48, bold=True)
        self.hud_font = pygame.font.SysFont('arial', 36, bold=True)
        self.big_font = pygame.font.SysFont('arial', 100, bold=True)
        self.wave = 1
        self.new_game()

    def new_game(self):
        self.map = Map(self, self.wave)
        self.record = False
        self.player = Player(self)
        self.raycasting = Raycasting(self)
        self.weapons = [
            Weapon(self, name='Pistol'),
            Weapon(self, name='Shotgun', anim_speed=150, magazine=6, spare=12, reload_duration=1500,
                   pellets=(-0.12, -0.08, -0.04, 0, 0.04, 0.08, 0.12)),
        ]
        self.start_wave()

    def start_wave(self):
        self.player.x, self.player.y = self.map.start
        self.player.angle = PLAYER_ANGLE
        self.fireballs = []
        self.cleared = False

        # Leave the player some breathing room
        spots = [(x + 0.5, y + 0.5) for x, y in self.map.open
                 if math.hypot(x + 0.5 - self.player.x, y + 0.5 - self.player.y) > SPAWN_DISTANCE]
        random.shuffle(spots)
        pickups = ['health', 'ammo'] * (1 if self.wave % 2 else 2)
        self.pickups = [Pickup(self, type=kind, pos=spots.pop()) for kind in pickups]
        self.enemies = [self.new_enemy(i, spot) for i, spot in enumerate(spots[:4 + self.wave * 2])]

    def new_enemy(self, i, spot):
        if self.wave > 1 and i % 3 == 0:
            return Stalker(self, pos=spot)
        if self.wave > 2 and i % 4 == 1:
            return Spitter(self, pos=spot)
        return SpriteObject(self, pos=spot)

    def play(self, name, source=None):
        """Plays a sound. With a source, it comes from that side and gets quieter with distance."""
        if source is None:
            self.speaker.play(name)
            return
        dx, dy = source[0] - self.player.x, source[1] - self.player.y
        pan = math.sin(math.atan2(dy, dx) - self.player.angle)
        self.speaker.play(name, pan, 1 / (1 + math.hypot(dx, dy) * 0.35))

    def update(self):
        self.player.update()
        for enemy in self.enemies:
            enemy.update()
        self.separate()
        if not self.player.game_over:
            for thing in self.fireballs + self.pickups:
                thing.update()
        self.fireballs = [f for f in self.fireballs if f.alive]
        self.delta_time = min(self.clock.tick(FPS), MAX_FRAME_MS)

    def separate(self):
        """Nudges enemies apart, so they don't walk inside each other."""
        alive = [e for e in self.enemies if e.alive]
        for i, a in enumerate(alive):
            for b in alive[i + 1:]:
                dx, dy = b.x - a.x or 0.01, b.y - a.y
                gap = math.hypot(dx, dy)
                if gap < 0.55:
                    push = (0.55 - gap) * 0.003 * self.delta_time / gap
                    a.walk(-dx * push, -dy * push)
                    b.walk(dx * push, dy * push)

    def fire(self):
        """Sends each pellet into the nearest enemy in its path."""
        near = sorted(self.enemies, key=lambda e: e.dist)
        hits = {}
        for pellet in self.player.current_weapon.pellets:
            enemy = next((e for e in near if e.check_hit(pellet)), None)
            if enemy:
                hits[enemy] = hits.get(enemy, 0) + 1
        for enemy, damage in hits.items():
            enemy.damage_indicators.append({'val': damage, 'timer': 500, 'y': 0})
            self.play('hit' if enemy.alive else 'death', (enemy.x, enemy.y))
        if self.player.kills > self.best:
            self.best = self.player.kills
            self.record = True
            save_best(self.best)
        if not self.cleared and not any(e.alive for e in self.enemies):
            self.cleared = True
            self.play('clear')

    def draw(self):
        # 1. Background
        self.screen.fill('black')
        pygame.draw.rect(self.screen, (60, 60, 60), (0, 0, WIDTH, HALF_HEIGHT))       # ceiling
        pygame.draw.rect(self.screen, (30, 30, 30), (0, HALF_HEIGHT, WIDTH, HEIGHT))  # floor

        # 2. Walls
        self.raycasting.ray_cast()

        # 3. Sprites (far to near for correct painter's-order blending)
        objects = sorted(self.enemies + self.fireballs + self.pickups, key=lambda e: e.dist, reverse=True)
        for obj in objects:
            obj.draw()

        # 4. Hit detection — uses raycasting result from step 2 and screen_x from step 3
        if self.player.shot:
            self.fire()
            self.player.shot = False

        # 5. Weapon
        self.player.current_weapon.draw()

        # 6. Crosshair
        pygame.draw.line(self.screen, 'white', (HALF_WIDTH - 12, HALF_HEIGHT), (HALF_WIDTH + 12, HALF_HEIGHT), 2)
        pygame.draw.line(self.screen, 'white', (HALF_WIDTH, HALF_HEIGHT - 12), (HALF_WIDTH, HALF_HEIGHT + 12), 2)

        # 7. Damage flash
        if self.player.damage_flash_timer > 0:
            alpha = int(120 * self.player.damage_flash_timer / self.player.damage_flash_duration)
            flash = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
            flash.fill((255, 0, 0, alpha))
            self.screen.blit(flash, (0, 0))
            self._draw_hurt_marker()

        self._draw_minimap()

        # 8. HUD bar
        pygame.draw.rect(self.screen, (10, 10, 10), (0, HEIGHT - 80, WIDTH, 80))

        health_col = 'red' if self.player.health < 30 else ('yellow' if self.player.health < 60 else 'lime')
        self._draw_hud_text(f'HP: {max(0, int(self.player.health))}', health_col, 'left')
        self._draw_hud_text(f'KILLS: {self.player.kills} | WAVE: {self.wave}', 'white', 'center')

        # Weapon and ammo share the right side, with the reload bar along the bottom edge
        if self.player.reloading:
            bar_w = int(200 * self.player.reload_timer / self.player.current_weapon.reload_duration)
            pygame.draw.rect(self.screen, (60, 60, 60), (WIDTH - 220, HEIGHT - 16, 200, 8))
            pygame.draw.rect(self.screen, 'yellow', (WIDTH - 220, HEIGHT - 16, bar_w, 8))
            self._draw_hud_text('RELOADING', 'yellow', 'right')
        else:
            ammo_col = 'red' if self.player.ammo == 0 else 'white'
            self._draw_hud_text(self._ammo_text(), ammo_col, 'right')

        # 9. Overlay messages
        alive = sum(1 for e in self.enemies if e.alive)
        if self.player.game_over:
            self._draw_centered_message('GAME OVER', 'red', 'Press R to restart', self._score_text())
        elif alive == 0:
            self._draw_centered_message(f'WAVE {self.wave} CLEAR!', 'lime', 'Press R for next wave')

        pygame.display.flip()

    def _ammo_text(self):
        weapon = self.player.current_weapon
        spare = '' if weapon.spare == math.inf else f' + {weapon.spare}'
        return f'{weapon.name}: {weapon.ammo}{spare}'

    def _score_text(self):
        return f'{self.player.kills} kills, your best yet' if self.record else f'{self.player.kills} kills. Best: {self.best}'

    def _draw_hurt_marker(self):
        """An arc around the crosshair, on the side the hit came from."""
        middle = self.player.hurt_from - self.player.angle - math.pi / 2
        radius = HEIGHT * 0.24
        points = [(HALF_WIDTH + r * math.cos(middle + i / 10), HALF_HEIGHT + r * math.sin(middle + i / 10))
                  for r, steps in ((radius, range(-4, 5)), (radius + 16, range(4, -5, -1))) for i in steps]
        pygame.draw.polygon(self.screen, (255, 70, 40), points)

    def _draw_minimap(self):
        left, top = WIDTH - self.map.picture.get_width() - 16, 16
        self.screen.blit(self.map.picture, (left, top))

        def place(x, y):
            return left + x * MINIMAP_CELL, top + y * MINIMAP_CELL

        for pickup in self.pickups:
            if pickup.alive:
                pygame.draw.circle(self.screen, 'white' if pickup.type == 'health' else 'gold', place(pickup.x, pickup.y), 4)
        # Enemies out of sight stay off the map, until only two are left to track down
        alive = [e for e in self.enemies if e.alive]
        for enemy in alive:
            if len(alive) <= 2 or enemy.sees_player():
                pygame.draw.circle(self.screen, (255, 90, 60), place(enemy.x, enemy.y), 5)
        x, y = place(*self.player.pos)
        arrow = [(x + r * math.cos(self.player.angle + a), y + r * math.sin(self.player.angle + a))
                 for r, a in ((10, 0), (9, 2.4), (9, -2.4))]
        pygame.draw.polygon(self.screen, (110, 231, 255), arrow)

    def _draw_hud_text(self, text, color, align):
        surf = self.hud_font.render(text, True, color)
        rect = surf.get_rect(centery=HEIGHT - 44)
        if align == 'left':
            rect.left = 20
        elif align == 'right':
            rect.right = WIDTH - 20
        else:
            rect.centerx = HALF_WIDTH
        self.screen.blit(surf, rect)

    def _draw_centered_message(self, title, color, subtitle, note=None):
        dim = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        dim.fill((0, 0, 0, 160))
        self.screen.blit(dim, (0, 0))
        msg = self.big_font.render(title, True, color)
        self.screen.blit(msg, (HALF_WIDTH - msg.get_width() // 2, HALF_HEIGHT - msg.get_height() // 2))
        sub = self.font.render(subtitle, True, 'white')
        self.screen.blit(sub, (HALF_WIDTH - sub.get_width() // 2, HALF_HEIGHT + 80))
        if note:
            line = self.hud_font.render(note, True, 'white')
            self.screen.blit(line, (HALF_WIDTH - line.get_width() // 2, HALF_HEIGHT + 150))

    def check_events(self):
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                exit()
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    pygame.quit()
                    exit()
                if event.key == pygame.K_r:
                    if self.player.game_over:
                        self.wave = 1
                        self.new_game()
                    elif all(not e.alive for e in self.enemies):
                        self.wave += 1
                        self.map = Map(self, self.wave)
                        self.start_wave()
                    else:
                        self.player.start_reload()
                if event.key in (pygame.K_1, pygame.K_2):
                    self.player.swap(event.key - pygame.K_1)
                if event.key == pygame.K_m:
                    self.speaker.muted = not self.speaker.muted
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                self.player.shoot()

    def run(self):
        while True:
            self.check_events()
            self.update()
            self.draw()


if __name__ == '__main__':
    game = Game()
    game.run()
