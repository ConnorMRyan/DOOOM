import pygame
import math

# Settings
RES = WIDTH, HEIGHT = 1200, 800
HALF_WIDTH = WIDTH // 2
HALF_HEIGHT = HEIGHT // 2
FPS = 60

PLAYER_POS = 1.5, 5
PLAYER_ANGLE = 0
PLAYER_SPEED = 0.004
PLAYER_ROT_SPEED = 0.002
MOUSE_SENSITIVITY = 0.0003
MOUSE_MAX_REL = 40
MOUSE_BORDER_LEFT = 100
MOUSE_BORDER_RIGHT = WIDTH - MOUSE_BORDER_LEFT

FOV = math.pi / 3
HALF_FOV = FOV / 2
NUM_RAYS = WIDTH // 2
DELTA_ANGLE = FOV / NUM_RAYS
MAX_DEPTH = 20

SCREEN_DIST = HALF_WIDTH / math.tan(HALF_FOV)
SCALE = WIDTH // NUM_RAYS

TEXTURE_SIZE = 256

_ = False
MAP = [
    [1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1],
    [1, _, _, _, _, _, _, _, _, _, _, _, _, _, 1],
    [1, _, _, 1, 1, 1, 1, _, _, 1, 1, 1, 1, _, 1],
    [1, _, _, 1, _, _, 1, _, _, 1, _, _, 1, _, 1],
    [1, _, _, 1, _, _, 1, _, _, 1, _, _, 1, _, 1],
    [1, _, _, _, _, _, _, _, _, _, _, _, _, _, 1],
    [1, _, _, _, 1, 1, _, _, _, 1, 1, _, _, _, 1],
    [1, _, _, _, 1, 1, _, _, _, 1, 1, _, _, _, 1],
    [1, _, _, _, _, _, _, _, _, _, _, _, _, _, 1],
    [1, _, _, 1, 1, 1, 1, _, _, 1, 1, 1, 1, _, 1],
    [1, _, _, 1, _, _, 1, _, _, 1, _, _, 1, _, 1],
    [1, _, _, 1, _, _, 1, _, _, 1, _, _, 1, _, 1],
    [1, _, _, _, _, _, _, _, _, _, _, _, _, _, 1],
    [1, _, _, _, _, _, _, _, _, _, _, _, _, _, 1],
    [1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1],
]


class Player:
    def __init__(self, game):
        self.game = game
        self.x, self.y = PLAYER_POS
        self.angle = PLAYER_ANGLE
        self.shot = False
        self.health = 100
        self.game_over = False
        self.kills = 0
        self.ammo = 30
        self.max_ammo = 30
        self.reloading = False
        self.reload_timer = 0
        self.reload_duration = 1500
        self.damage_flash_timer = 0
        self.damage_flash_duration = 200
        self.weapon_index = 0

    @property
    def current_weapon(self):
        return self.game.weapons[self.weapon_index]

    def take_damage(self, amount):
        if not self.game_over:
            self.health = max(0, self.health - amount)
            self.damage_flash_timer = self.damage_flash_duration
            if self.health <= 0:
                self.game_over = True

    def start_reload(self):
        if not self.reloading and self.ammo < self.max_ammo and not self.game_over:
            self.reloading = True
            self.reload_timer = 0

    def update(self):
        if not self.game_over:
            self.movement()
            self.mouse_control()
        if self.damage_flash_timer > 0:
            self.damage_flash_timer -= self.game.delta_time
        if self.reloading:
            self.reload_timer += self.game.delta_time
            if self.reload_timer >= self.reload_duration:
                self.ammo = self.max_ammo
                self.reloading = False
                self.reload_timer = 0

    def mouse_control(self):
        mx, _ = pygame.mouse.get_pos()
        if mx < MOUSE_BORDER_LEFT or mx > MOUSE_BORDER_RIGHT:
            pygame.mouse.set_pos([HALF_WIDTH, HALF_HEIGHT])
        rel = pygame.mouse.get_rel()[0]
        rel = max(-MOUSE_MAX_REL, min(MOUSE_MAX_REL, rel))
        self.angle += rel * MOUSE_SENSITIVITY * self.game.delta_time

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

        self.check_wall_collision(dx, dy)
        self.angle %= math.tau

    def check_wall_collision(self, dx, dy):
        if not self.game.map.world_map.get((int(self.x + dx), int(self.y))):
            self.x += dx
        if not self.game.map.world_map.get((int(self.x), int(self.y + dy))):
            self.y += dy

    @property
    def pos(self):
        return self.x, self.y

    @property
    def map_pos(self):
        return int(self.x), int(self.y)


class Map:
    def __init__(self, game):
        self.game = game
        self.mini_map = MAP
        self.world_map = {}
        self.get_map()
        self.wall_texture = self.generate_texture()

    def generate_texture(self):
        # Generate a brick-like texture
        texture = pygame.Surface((TEXTURE_SIZE, TEXTURE_SIZE))
        texture.fill((100, 30, 20))  # Base brick color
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
            rx, ry = math.floor(pygame.time.get_ticks() % TEXTURE_SIZE), math.floor((pygame.time.get_ticks() * 1.5) % TEXTURE_SIZE)
            # Use pseudo random based on position for stability? 
            # Actually just use random for simple texture generation
            import random
            rx = random.randint(0, TEXTURE_SIZE - 1)
            ry = random.randint(0, TEXTURE_SIZE - 1)
            color = texture.get_at((rx, ry))
            c = max(0, min(255, color[0] + random.randint(-20, 20)))
            texture.set_at((rx, ry), (c, c // 3, c // 4))
            
        return texture

    def get_map(self):
        for j, row in enumerate(self.mini_map):
            for i, value in enumerate(row):
                if value:
                    self.world_map[(i, j)] = value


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
            
            # Wall texturing
            wall_column = self.game.map.wall_texture.subsurface(
                offset * (TEXTURE_SIZE - 1), 0, 1, TEXTURE_SIZE
            )
            wall_column = pygame.transform.scale(wall_column, (SCALE, int(proj_height)))
            
            # Shading
            brightness = min(255, 255 / (1 + depth * 0.5))
            if depth_vert < depth_hor:
                brightness *= 0.7
            
            shade_surf = pygame.Surface((SCALE, int(proj_height)))
            shade_surf.fill((brightness, brightness, brightness))
            wall_column.blit(shade_surf, (0, 0), special_flags=pygame.BLEND_RGB_MULT)

            self.game.screen.blit(wall_column, (ray * SCALE, HALF_HEIGHT - proj_height // 2))
            
            self.ray_casting_result.append((depth, proj_height, None, ray))
            ray_angle += DELTA_ANGLE


class SpriteObject:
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

    def _make_image(self):
        # 16×20 pixel-art demon, each art pixel is 10 screen pixels → 160×200 surface
        psize = 10
        main_c = (192, 44, 16, 255) if self.color_variant == 'r' else (16, 120, 192, 255)
        shadow_c = (110, 16, 5, 255) if self.color_variant == 'r' else (5, 40, 110, 255)
        highlight_c = (245, 95, 44, 255) if self.color_variant == 'r' else (44, 160, 245, 255)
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
            dx = self.player.x - self.x
            dy = self.player.y - self.y
            dist = math.hypot(dx, dy)
            if dist > self.attack_dist:
                angle = math.atan2(dy, dx)
                # Avoid walls
                next_x = self.x + math.cos(angle) * self.speed * self.game.delta_time
                next_y = self.y + math.sin(angle) * self.speed * self.game.delta_time
                if (int(next_x), int(self.y)) not in self.game.map.world_map:
                    self.x = next_x
                if (int(self.x), int(next_y)) not in self.game.map.world_map:
                    self.y = next_y
            else:
                self.player.take_damage(self.damage_per_sec * self.game.delta_time / 1000)
        
        # Update damage indicators
        for ind in self.damage_indicators[:]:
            ind['timer'] -= self.game.delta_time
            ind['y'] -= 0.05 * self.game.delta_time
            if ind['timer'] <= 0:
                self.damage_indicators.remove(ind)

    def get_sprite_projection(self):
        proj = SCREEN_DIST / self.norm_dist * self.SPRITE_SCALE
        proj_w, proj_h = proj * self.IMAGE_RATIO, proj

        img = self.image
        if self.hit_flash > 0:
            img = img.copy()
            overlay = pygame.Surface(img.get_size(), pygame.SRCALPHA)
            overlay.fill((255, 80, 80, 160))
            img.blit(overlay, (0, 0))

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
        delta = self.theta - self.player.angle
        if (dx > 0 and self.player.angle > math.pi) or (dx < 0 and dy < 0):
            delta += math.tau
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

    def check_hit(self):
        """Call after get_sprite(). Returns True if this enemy was hit."""
        if not self.alive:
            return False
        in_crosshair = HALF_WIDTH - self.sprite_half_width < self.screen_x < HALF_WIDTH + self.sprite_half_width
        if not in_crosshair:
            return False
        ray_idx = max(0, min(NUM_RAYS - 1, int(self.screen_x // SCALE)))
        if ray_idx >= len(self.game.raycasting.ray_casting_result):
            return False
        wall_depth = self.game.raycasting.ray_casting_result[ray_idx][0]
        if self.norm_dist >= wall_depth:
            return False
        self.health -= self.game.player.current_weapon.damage
        self.hit_flash = 6
        self.damage_indicators.append({'val': self.game.player.current_weapon.damage, 'timer': 500, 'y': 0})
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
                elif self.type == 'ammo' and self.player.ammo < self.player.max_ammo:
                    self.player.ammo = min(self.player.max_ammo, self.player.ammo + 10)
                    self.alive = False


class Stalker(SpriteObject):
    def __init__(self, game, pos=(10.5, 3.5)):
        super().__init__(game, pos, scale=0.5, shift=0.5, color_variant='b')
        self.health = 1
        self.speed = 0.002
        self.damage_per_sec = 20


class Weapon:
    def __init__(self, game, damage=1, anim_speed=80, name='Pistol'):
        self.game = game
        self.damage = damage
        self.anim_speed = anim_speed
        self.name = name
        self.frames = self._make_frames()
        first = self.frames[0]
        self.pos = (HALF_WIDTH - first.get_width() // 2, HEIGHT - first.get_height())
        self.reloading = False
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
        if self.reloading:
            self.anim_timer += self.game.delta_time
            if self.anim_timer > self.anim_speed:
                self.anim_timer = 0
                self.frame_idx += 1
                if self.frame_idx >= len(self.frames):
                    self.reloading = False
                    self.frame_idx = 0

    def draw(self):
        self.animate()
        self.game.screen.blit(self.frames[self.frame_idx], self.pos)


class Game:
    def __init__(self):
        pygame.init()
        pygame.mouse.set_visible(False)
        self.screen = pygame.display.set_mode(RES)
        self.clock = pygame.time.Clock()
        self.delta_time = 1
        self.font = pygame.font.SysFont('arial', 48, bold=True)
        self.hud_font = pygame.font.SysFont('arial', 36, bold=True)
        self.big_font = pygame.font.SysFont('arial', 100, bold=True)
        self.wave = 1
        self.new_game()

    def new_game(self):
        self.map = Map(self)
        self.player = Player(self)
        self.raycasting = Raycasting(self)
        self.weapons = [
            Weapon(self, damage=1, anim_speed=80, name='Pistol'),
            Weapon(self, damage=3, anim_speed=150, name='Shotgun')
        ]
        self.start_wave()

    def start_wave(self):
        self.enemies = []
        import random
        # Spawn enemies in empty spots
        empty_spots = []
        for y, row in enumerate(MAP):
            for x, val in enumerate(row):
                if not val and (x, y) != (int(PLAYER_POS[0]), int(PLAYER_POS[1])):
                    empty_spots.append((x + 0.5, y + 0.5))
        
        num_enemies = 4 + self.wave * 2
        spawn_spots = random.sample(empty_spots, min(len(empty_spots), num_enemies))
        for i, spot in enumerate(spawn_spots):
            if self.wave > 1 and i % 3 == 0:
                self.enemies.append(Stalker(self, pos=spot))
            else:
                self.enemies.append(SpriteObject(self, pos=spot))
        
        self.pickups = [
            Pickup(self, type='health', pos=random.choice(empty_spots)),
            Pickup(self, type='ammo', pos=random.choice(empty_spots)),
        ]
        if self.wave % 2 == 0:
             self.pickups.append(Pickup(self, type='health', pos=random.choice(empty_spots)))
             self.pickups.append(Pickup(self, type='ammo', pos=random.choice(empty_spots)))

    def update(self):
        self.player.update()
        for enemy in self.enemies:
            enemy.update()
        for pickup in self.pickups:
            pickup.update()
        self.delta_time = self.clock.tick(FPS)
        pygame.display.set_caption(f'{self.clock.get_fps():.1f}')

    def draw(self):
        # 1. Background
        self.screen.fill('black')
        pygame.draw.rect(self.screen, (60, 60, 60), (0, 0, WIDTH, HALF_HEIGHT))       # ceiling
        pygame.draw.rect(self.screen, (30, 30, 30), (0, HALF_HEIGHT, WIDTH, HEIGHT))  # floor

        # 2. Walls
        self.raycasting.ray_cast()

        # 3. Sprites (far to near for correct painter's-order blending)
        objects = sorted(self.enemies + self.pickups, key=lambda e: e.dist, reverse=True)
        for obj in objects:
            obj.draw()

        # 4. Hit detection — uses raycasting result from step 2 and screen_x from step 3
        if self.player.shot:
            for enemy in sorted(self.enemies, key=lambda e: e.dist):
                if enemy.check_hit():
                    break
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

        # 8. HUD bar
        pygame.draw.rect(self.screen, (10, 10, 10), (0, HEIGHT - 80, WIDTH, 80))

        health_col = 'red' if self.player.health < 30 else ('yellow' if self.player.health < 60 else 'lime')
        self._draw_hud_text(f'HP: {max(0, int(self.player.health))}', health_col, 'left')
        self._draw_hud_text(f'KILLS: {self.player.kills} | WAVE: {self.wave}', 'white', 'center')

        # Weapon and ammo share the right side, with the reload bar along the bottom edge
        if self.player.reloading:
            bar_w = int(200 * self.player.reload_timer / self.player.reload_duration)
            pygame.draw.rect(self.screen, (60, 60, 60), (WIDTH - 220, HEIGHT - 16, 200, 8))
            pygame.draw.rect(self.screen, 'yellow', (WIDTH - 220, HEIGHT - 16, bar_w, 8))
            self._draw_hud_text('RELOADING', 'yellow', 'right')
        else:
            ammo_col = 'red' if self.player.ammo == 0 else 'white'
            self._draw_hud_text(f'{self.player.current_weapon.name}: {self.player.ammo}', ammo_col, 'right')

        # 9. Overlay messages
        alive = sum(1 for e in self.enemies if e.alive)
        if self.player.game_over:
            self._draw_centered_message('GAME OVER', 'red', 'Press R to restart')
        elif alive == 0:
            self._draw_centered_message(f'WAVE {self.wave} CLEAR!', 'lime', 'Press R for next wave')

        pygame.display.flip()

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

    def _draw_centered_message(self, title, color, subtitle):
        dim = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        dim.fill((0, 0, 0, 160))
        self.screen.blit(dim, (0, 0))
        msg = self.big_font.render(title, True, color)
        self.screen.blit(msg, (HALF_WIDTH - msg.get_width() // 2, HALF_HEIGHT - msg.get_height() // 2))
        sub = self.font.render(subtitle, True, 'white')
        self.screen.blit(sub, (HALF_WIDTH - sub.get_width() // 2, HALF_HEIGHT + 80))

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
                        self.start_wave()
                    else:
                        self.player.start_reload()
                if event.key in (pygame.K_1, pygame.K_2):
                    self.player.weapon_index = event.key - pygame.K_1
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                if not self.player.game_over and not self.player.current_weapon.reloading:
                    if self.player.ammo > 0:
                        self.player.shot = True
                        self.player.ammo -= 1
                        self.player.current_weapon.reloading = True
                        self.player.current_weapon.frame_idx = 0
                        self.player.current_weapon.anim_timer = 0
                    elif not self.player.reloading:
                        self.player.start_reload()

    def run(self):
        while True:
            self.check_events()
            self.update()
            self.draw()


if __name__ == '__main__':
    game = Game()
    game.run()
