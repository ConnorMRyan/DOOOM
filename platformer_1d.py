import pygame
import sys
import random

# Configuration
WIDTH, HEIGHT = 800, 200
FPS = 60

# Colors
WHITE = (255, 255, 255)
BLACK = (0, 0, 0)
RED = (255, 0, 0)
GREEN = (0, 255, 0)
BLUE = (0, 0, 255)
GRAY = (100, 100, 100)

class Player:
    def __init__(self):
        self.pos = 50.0  # 1D position
        self.width = 15
        self.speed = 4.0
        self.health = 3
        self.win = False
        
        # Dodge mechanics
        self.dash_timer = 0
        self.dash_duration = 30  # frames
        self.dash_speed_mult = 2.0
        self.is_dashing = False

    def update(self, obstacles, goal):
        keys = pygame.key.get_pressed()
        current_speed = self.speed
        if (keys[pygame.K_SPACE] or keys[pygame.K_w] or keys[pygame.K_UP]) and not self.is_dashing:
            self.is_dashing = True
            self.dash_timer = self.dash_duration

        if self.is_dashing:
            current_speed *= self.dash_speed_mult
            self.dash_timer -= 1
            if self.dash_timer <= 0:
                self.is_dashing = False

        if keys[pygame.K_LEFT] or keys[pygame.K_a]:
            self.pos -= current_speed
        if keys[pygame.K_RIGHT] or keys[pygame.K_d]:
            self.pos += current_speed

        if self.pos < 0:
            self.pos = 0

        # Collision detection in 1D
        player_start = self.pos
        player_end = self.pos + self.width

        # Only check hazards if not dashing
        # For true 1D dodging, dashing provides invulnerability
        is_dodging = self.is_dashing 

        for obs in obstacles:
            obs_start = obs['pos']
            obs_end = obs['pos'] + obs['width']
            
            # Check overlap
            if player_start < obs_end and player_end > obs_start:
                if obs['type'] == 'hazard' and not is_dodging:
                    self.health -= 1
                    self.pos = 0 # Respawn at start
                    break
        
        # Check Goal
        if player_start < goal['pos'] + goal['width'] and player_end > goal['pos']:
            self.win = True

    def draw(self, screen, camera_x):
        # Draw player as a segment on the 1D line
        color = BLUE
        if self.is_dashing:
            # Visual feedback for dodging: lighter blue or blinking
            color = (100, 100, 255)
            
        pygame.draw.rect(screen, color, (self.pos - camera_x, HEIGHT // 2 - 5, self.width, 10))

class Obstacle:
    # This class manages moving hazards in 1D
    def __init__(self, pos, width, speed, range_min, range_max):
        self.pos = pos
        self.width = width
        self.speed = speed
        self.range_min = range_min
        self.range_max = range_max

    def update(self):
        self.pos += self.speed
        if self.pos < self.range_min or self.pos + self.width > self.range_max:
            self.speed *= -1

class Game:
    def __init__(self):
        pygame.init()
        self.screen = pygame.display.set_mode((WIDTH, HEIGHT))
        pygame.display.set_caption("True 1D Platformer")
        self.clock = pygame.time.Clock()
        self.font = pygame.font.SysFont('Arial', 24)
        self.reset()

    def reset(self):
        self.player = Player()
        self.line_y = HEIGHT // 2
        
        # 1D World Layout
        # Hazards are defined by position and width
        self.static_hazards = [
            {'pos': 300, 'width': 50, 'type': 'hazard'},
            {'pos': 700, 'width': 80, 'type': 'hazard'},
            {'pos': 1200, 'width': 40, 'type': 'hazard'},
        ]
        
        # Moving hazards (enemies in 1D)
        self.moving_hazards = [
            Obstacle(pos=500, width=20, speed=3, range_min=400, range_max=650),
            Obstacle(pos=1000, width=20, speed=5, range_min=850, range_max=1150),
            Obstacle(pos=1500, width=30, speed=2, range_min=1400, range_max=1700),
        ]
        
        self.goal = {'pos': 2000, 'width': 40}
        self.camera_x = 0

    def run(self):
        while True:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    pygame.quit()
                    sys.exit()
                if event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_r and (self.player.health <= 0 or self.player.win):
                        self.reset()

            if self.player.health > 0 and not self.player.win:
                # Prepare all obstacles for the player update
                all_obs = self.static_hazards.copy()
                for mh in self.moving_hazards:
                    mh.update()
                    all_obs.append({'pos': mh.pos, 'width': mh.width, 'type': 'hazard'})
                
                self.player.update(all_obs, self.goal)
                
                # Camera follow
                target_cam_x = self.player.pos - WIDTH // 4
                self.camera_x += (target_cam_x - self.camera_x) * 0.1
                self.camera_x = max(0, self.camera_x)

            self.draw()
            self.clock.tick(FPS)

    def draw(self):
        self.screen.fill(WHITE)
        
        # Draw the 1D world line
        pygame.draw.line(self.screen, BLACK, (0 - self.camera_x, self.line_y), (2500 - self.camera_x, self.line_y), 2)

        # Draw static hazards
        for h in self.static_hazards:
            pygame.draw.rect(self.screen, RED, (h['pos'] - self.camera_x, self.line_y - 5, h['width'], 10))
            
        # Draw moving hazards
        for mh in self.moving_hazards:
            pygame.draw.rect(self.screen, RED, (mh.pos - self.camera_x, self.line_y - 8, mh.width, 16))
            
        # Draw goal
        pygame.draw.rect(self.screen, GREEN, (self.goal['pos'] - self.camera_x, self.line_y - 10, self.goal['width'], 20))
        
        self.player.draw(self.screen, self.camera_x)

        # UI
        health_text = self.font.render(f"Health: {self.player.health}", True, BLACK)
        self.screen.blit(health_text, (10, 10))
        
        instr = self.font.render("Move: A/D. Dodge/Dash: Space/W. Reach the Goal!", True, BLACK)
        self.screen.blit(instr, (10, HEIGHT - 35))

        if self.player.health <= 0:
            msg = self.font.render("GAME OVER - Press R to Restart", True, RED)
            self.screen.blit(msg, (WIDTH // 2 - msg.get_width() // 2, HEIGHT // 4))
        elif self.player.win:
            msg = self.font.render("YOU WIN! - Press R to Restart", True, GREEN)
            self.screen.blit(msg, (WIDTH // 2 - msg.get_width() // 2, HEIGHT // 4))

        pygame.display.flip()

if __name__ == "__main__":
    game = Game()
    game.run()
