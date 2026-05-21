"""
NEON BLASTER — A synthwave arcade shooter.
Portfolio project by [Your Name].
Controls:
    Arrow keys / WASD — Move
    SPACE             — Shoot
    P                 — Pause
    ESC               — Quit
"""
import math
import random
import sys
import pygame
import numpy as np

# ---------- Config ----------
WIDTH, HEIGHT = 960, 720
FPS = 60
TITLE = "NEON BLASTER"

CYAN    = (0, 255, 247)
MAGENTA = (255, 64, 192)
YELLOW  = (255, 230, 80)
PINK    = (255, 110, 199)
PURPLE  = (130, 80, 220)
WHITE   = (240, 240, 255)
BG_TOP  = (10, 5, 30)
BG_BOT  = (60, 10, 80)

# ---------- Helpers ----------
def lerp(a, b, t): return a + (b - a) * t

def draw_glow_circle(surf, color, pos, radius, layers=6):
    """Additive-style glow by stacking translucent circles."""
    for i in range(layers, 0, -1):
        alpha = int(180 / i)
        r = int(radius * (1 + i * 0.35))
        s = pygame.Surface((r * 2, r * 2), pygame.SRCALPHA)
        pygame.draw.circle(s, (*color, alpha), (r, r), r)
        surf.blit(s, (pos[0] - r, pos[1] - r), special_flags=pygame.BLEND_ADD)
    pygame.draw.circle(surf, color, pos, max(1, int(radius * 0.6)))

def draw_glow_line(surf, color, p1, p2, width=2):
    for w, a in [(width + 6, 40), (width + 3, 80), (width, 255)]:
        s = pygame.Surface(surf.get_size(), pygame.SRCALPHA)
        pygame.draw.line(s, (*color, a), p1, p2, w)
        surf.blit(s, (0, 0), special_flags=pygame.BLEND_ADD)

def make_tone(freq=440, ms=120, vol=0.3, shape="sine"):
    sr = 22050
    n = int(sr * ms / 1000)
    t = np.linspace(0, ms / 1000, n, False)
    if shape == "sine":
        wave = np.sin(2 * np.pi * freq * t)
    elif shape == "square":
        wave = np.sign(np.sin(2 * np.pi * freq * t))
    else:  # noise
        wave = np.random.uniform(-1, 1, n)
    env = np.exp(-3 * t / (ms / 1000))
    wave = (wave * env * vol * 32767).astype(np.int16)
    stereo = np.column_stack([wave, wave])
    return pygame.sndarray.make_sound(stereo)

# ---------- Entities ----------
class Star:
    def __init__(self):
        self.x = random.uniform(0, WIDTH)
        self.y = random.uniform(0, HEIGHT)
        self.z = random.uniform(0.3, 1.0)
        self.size = self.z * 2
    def update(self, dt):
        self.y += 30 * self.z * dt
        if self.y > HEIGHT:
            self.y = 0; self.x = random.uniform(0, WIDTH)
    def draw(self, s):
        c = int(120 + 135 * self.z)
        pygame.draw.circle(s, (c, c, 255), (int(self.x), int(self.y)), max(1, int(self.size)))

class Particle:
    def __init__(self, x, y, color, vel=None, life=0.6, size=3):
        self.x, self.y = x, y
        a = random.uniform(0, math.tau)
        sp = random.uniform(60, 260)
        self.vx, self.vy = (math.cos(a)*sp, math.sin(a)*sp) if vel is None else vel
        self.life = self.max_life = life
        self.color = color
        self.size = size
    def update(self, dt):
        self.x += self.vx * dt; self.y += self.vy * dt
        self.vx *= 0.94; self.vy *= 0.94
        self.life -= dt
    def draw(self, s):
        if self.life <= 0: return
        t = self.life / self.max_life
        r = max(1, self.size * t)
        draw_glow_circle(s, self.color, (int(self.x), int(self.y)), r, layers=3)

class Bullet:
    def __init__(self, x, y):
        self.x, self.y = x, y
        self.vy = -780
        self.alive = True
        self.radius = 4
    def update(self, dt):
        self.y += self.vy * dt
        if self.y < -20: self.alive = False
    def draw(self, s):
        draw_glow_line(s, CYAN, (self.x, self.y - 14), (self.x, self.y + 6), 3)
        draw_glow_circle(s, WHITE, (int(self.x), int(self.y - 4)), 3, layers=3)

class Asteroid:
    def __init__(self, size=3):
        self.size = size
        self.radius = {1: 16, 2: 28, 3: 44}[size]
        self.x = random.uniform(self.radius, WIDTH - self.radius)
        self.y = -self.radius
        ang = random.uniform(math.pi*0.25, math.pi*0.75)
        sp = random.uniform(60, 130) + (4 - size) * 20
        self.vx, self.vy = math.cos(ang)*sp, math.sin(ang)*sp
        self.rot = 0
        self.rot_speed = random.uniform(-2, 2)
        self.color = random.choice([MAGENTA, PINK, YELLOW, PURPLE])
        n = random.randint(7, 11)
        self.points = [
            (math.cos(i/n*math.tau), math.sin(i/n*math.tau),
             random.uniform(0.75, 1.15))
            for i in range(n)
        ]
        self.alive = True
    def update(self, dt):
        self.x += self.vx * dt; self.y += self.vy * dt
        self.rot += self.rot_speed * dt
        if self.x < self.radius or self.x > WIDTH - self.radius: self.vx *= -1
        if self.y > HEIGHT + self.radius * 2: self.alive = False
    def polygon(self):
        pts = []
        for cx, cy, m in self.points:
            a = math.atan2(cy, cx) + self.rot
            r = self.radius * m
            pts.append((self.x + math.cos(a)*r, self.y + math.sin(a)*r))
        return pts
    def draw(self, s):
        pts = self.polygon()
        # Glow outline
        for w, a in [(8, 35), (4, 90), (2, 255)]:
            layer = pygame.Surface(s.get_size(), pygame.SRCALPHA)
            pygame.draw.polygon(layer, (*self.color, a), pts, w)
            s.blit(layer, (0, 0), special_flags=pygame.BLEND_ADD)
        # inner fill
        fill = pygame.Surface(s.get_size(), pygame.SRCALPHA)
        pygame.draw.polygon(fill, (*self.color, 30), pts)
        s.blit(fill, (0, 0), special_flags=pygame.BLEND_ADD)

class Ship:
    def __init__(self):
        self.x, self.y = WIDTH // 2, HEIGHT - 90
        self.speed = 380
        self.cooldown = 0
        self.invuln = 0
        self.thrust_phase = 0
    def update(self, dt, keys):
        dx = (keys[pygame.K_RIGHT] or keys[pygame.K_d]) - (keys[pygame.K_LEFT] or keys[pygame.K_a])
        dy = (keys[pygame.K_DOWN] or keys[pygame.K_s]) - (keys[pygame.K_UP] or keys[pygame.K_w])
        if dx and dy:
            inv = 1 / math.sqrt(2); dx *= inv; dy *= inv
        self.x = max(24, min(WIDTH - 24, self.x + dx * self.speed * dt))
        self.y = max(80, min(HEIGHT - 30, self.y + dy * self.speed * dt))
        self.cooldown = max(0, self.cooldown - dt)
        self.invuln = max(0, self.invuln - dt)
        self.thrust_phase += dt * 25
    def can_shoot(self): return self.cooldown <= 0
    def shoot(self):
        self.cooldown = 0.18
        return Bullet(self.x, self.y - 18)
    def polygon(self):
        return [(self.x, self.y - 22), (self.x - 18, self.y + 16), (self.x, self.y + 8), (self.x + 18, self.y + 16)]
    def draw(self, s):
        # thruster
        flicker = 6 + math.sin(self.thrust_phase) * 4
        draw_glow_circle(s, PINK, (int(self.x), int(self.y + 20)), flicker, layers=4)
        pts = self.polygon()
        blink = int(self.invuln * 12) % 2 == 0
        if blink:
            for w, a in [(8, 30), (4, 90), (2, 255)]:
                layer = pygame.Surface(s.get_size(), pygame.SRCALPHA)
                pygame.draw.polygon(layer, (*CYAN, a), pts, w)
                s.blit(layer, (0, 0), special_flags=pygame.BLEND_ADD)
            fill = pygame.Surface(s.get_size(), pygame.SRCALPHA)
            pygame.draw.polygon(fill, (*CYAN, 40), pts)
            s.blit(fill, (0, 0), special_flags=pygame.BLEND_ADD)

# ---------- Background ----------
def draw_background(surf, t):
    # gradient
    for y in range(HEIGHT):
        k = y / HEIGHT
        c = (int(lerp(BG_TOP[0], BG_BOT[0], k)),
             int(lerp(BG_TOP[1], BG_BOT[1], k)),
             int(lerp(BG_TOP[2], BG_BOT[2], k)))
        pygame.draw.line(surf, c, (0, y), (WIDTH, y))
    # sun
    cx, cy = WIDTH // 2, int(HEIGHT * 0.55)
    for r, a in [(220, 30), (160, 60), (110, 110), (70, 180)]:
        glow = pygame.Surface((r*2, r*2), pygame.SRCALPHA)
        pygame.draw.circle(glow, (255, 100, 180, a), (r, r), r)
        surf.blit(glow, (cx - r, cy - r), special_flags=pygame.BLEND_ADD)
    # synthwave grid
    horizon = int(HEIGHT * 0.62)
    for i in range(1, 14):
        k = i / 13
        y = horizon + (HEIGHT - horizon) * (k ** 1.6)
        y = int(y + (t * 60) % ((HEIGHT - horizon) / 13))
        if y < HEIGHT:
            draw_glow_line(surf, MAGENTA, (0, y), (WIDTH, y), 1)
    for i in range(-12, 13):
        x1 = WIDTH // 2 + i * 22
        x2 = WIDTH // 2 + i * 240
        draw_glow_line(surf, MAGENTA, (x1, horizon), (x2, HEIGHT), 1)

# ---------- Game ----------
class Game:
    def __init__(self):
        pygame.init()
        pygame.mixer.pre_init(22050, -16, 2, 256)
        self.screen = pygame.display.set_mode((WIDTH, HEIGHT))
        pygame.display.set_caption(TITLE)
        self.clock = pygame.time.Clock()
        self.font_big = pygame.font.SysFont("consolas", 64, bold=True)
        self.font_md  = pygame.font.SysFont("consolas", 32, bold=True)
        self.font_sm  = pygame.font.SysFont("consolas", 20, bold=True)
        self.snd_shoot = make_tone(880, 80, 0.18, "square")
        self.snd_boom  = make_tone(120, 220, 0.35, "noise")
        self.snd_hit   = make_tone(200, 300, 0.4, "noise")
        self.reset()
        self.state = "title"
    def reset(self):
        self.ship = Ship()
        self.bullets = []
        self.asteroids = []
        self.particles = []
        self.stars = [Star() for _ in range(120)]
        self.score = 0
        self.combo = 1
        self.combo_timer = 0
        self.lives = 3
        self.level = 1
        self.spawn_timer = 0
        self.shake = 0
        self.t = 0
    # ----------
    def spawn_logic(self, dt):
        self.spawn_timer -= dt
        if self.spawn_timer <= 0:
            self.asteroids.append(Asteroid(size=random.choice([2, 3, 3])))
            self.spawn_timer = max(0.35, 1.4 - self.level * 0.08)
        if self.score >= self.level * 1500:
            self.level += 1
    def explode(self, x, y, color, n=24):
        for _ in range(n):
            self.particles.append(Particle(x, y, color, life=random.uniform(0.4, 0.9), size=random.uniform(2, 4)))
    def split_asteroid(self, a):
        if a.size > 1:
            for _ in range(2):
                child = Asteroid(size=a.size - 1)
                child.x, child.y = a.x, a.y
                ang = random.uniform(0, math.tau)
                sp = random.uniform(120, 200)
                child.vx, child.vy = math.cos(ang)*sp, math.sin(ang)*sp
                self.asteroids.append(child)
    # ----------
    def update(self, dt, keys):
        self.t += dt
        for s in self.stars: s.update(dt)
        if self.state != "play": return
        self.ship.update(dt, keys)
        if (keys[pygame.K_SPACE]) and self.ship.can_shoot():
            self.bullets.append(self.ship.shoot())
            self.snd_shoot.play()
        for b in self.bullets: b.update(dt)
        self.bullets = [b for b in self.bullets if b.alive]
        for a in self.asteroids: a.update(dt)
        self.asteroids = [a for a in self.asteroids if a.alive]
        for p in self.particles: p.update(dt)
        self.particles = [p for p in self.particles if p.life > 0]
        # collisions: bullets vs asteroids
        for b in self.bullets:
            for a in self.asteroids:
                if (b.x - a.x)**2 + (b.y - a.y)**2 < (a.radius + b.radius)**2:
                    b.alive = False
                    a.alive = False
                    self.snd_boom.play()
                    self.shake = max(self.shake, 6)
                    self.score += 100 * a.size * self.combo
                    self.combo += 1
                    self.combo_timer = 2.0
                    self.explode(a.x, a.y, a.color, n=14 + a.size * 6)
                    self.split_asteroid(a)
                    break
        # collisions: ship vs asteroids
        if self.ship.invuln <= 0:
            for a in self.asteroids:
                if (self.ship.x - a.x)**2 + (self.ship.y - a.y)**2 < (a.radius + 14)**2:
                    a.alive = False
                    self.lives -= 1
                    self.snd_hit.play()
                    self.shake = 18
                    self.combo = 1
                    self.explode(self.ship.x, self.ship.y, CYAN, n=40)
                    self.explode(a.x, a.y, a.color, n=20)
                    self.ship.invuln = 2.0
                    if self.lives <= 0:
                        self.state = "gameover"
                    break
        # combo decay
        self.combo_timer -= dt
        if self.combo_timer <= 0: self.combo = 1
        self.spawn_logic(dt)
        self.shake = max(0, self.shake - 60 * dt)
    # ----------
    def draw_hud(self, s):
        score_s = self.font_md.render(f"{self.score:08d}", True, WHITE)
        s.blit(score_s, (20, 14))
        lvl_s = self.font_md.render(f"LEVEL {self.level}", True, CYAN)
        s.blit(lvl_s, (WIDTH//2 - lvl_s.get_width()//2, 14))
        for i in range(self.lives):
            cx = WIDTH - 30 - i * 32; cy = 30
            pts = [(cx, cy - 12), (cx - 10, cy + 10), (cx + 10, cy + 10)]
            pygame.draw.polygon(s, CYAN, pts, 2)
        if self.combo > 1:
            ctext = self.font_md.render(f"x{self.combo} COMBO", True, PINK)
            s.blit(ctext, (WIDTH//2 - ctext.get_width()//2, HEIGHT - 50))
    def draw_title(self, s):
        title = self.font_big.render("NEON BLASTER", True, CYAN)
        s.blit(title, (WIDTH//2 - title.get_width()//2, HEIGHT//2 - 120))
        sub = self.font_sm.render("ARROWS / WASD to move   ·   SPACE to shoot   ·   P to pause", True, WHITE)
        s.blit(sub, (WIDTH//2 - sub.get_width()//2, HEIGHT//2 - 30))
        blink = (math.sin(self.t * 4) + 1) / 2
        if blink > 0.4:
            press = self.font_md.render("PRESS ENTER TO START", True, PINK)
            s.blit(press, (WIDTH//2 - press.get_width()//2, HEIGHT//2 + 50))
    def draw_gameover(self, s):
        title = self.font_big.render("GAME OVER", True, PINK)
        s.blit(title, (WIDTH//2 - title.get_width()//2, HEIGHT//2 - 120))
        sc = self.font_md.render(f"FINAL SCORE: {self.score}", True, WHITE)
        s.blit(sc, (WIDTH//2 - sc.get_width()//2, HEIGHT//2 - 30))
        again = self.font_md.render("PRESS ENTER TO RESTART", True, CYAN)
        s.blit(again, (WIDTH//2 - again.get_width()//2, HEIGHT//2 + 40))
    # ----------
    def draw(self):
        frame = pygame.Surface((WIDTH, HEIGHT))
        draw_background(frame, self.t)
        for st in self.stars: st.draw(frame)
        if self.state == "play":
            for a in self.asteroids: a.draw(frame)
            for b in self.bullets: b.draw(frame)
            for p in self.particles: p.draw(frame)
            self.ship.draw(frame)
            self.draw_hud(frame)
        elif self.state == "title":
            self.draw_title(frame)
        elif self.state == "gameover":
            for p in self.particles: p.draw(frame)
            self.draw_gameover(frame)
        # screen shake
        ox = random.uniform(-self.shake, self.shake)
        oy = random.uniform(-self.shake, self.shake)
        self.screen.fill((0, 0, 0))
        self.screen.blit(frame, (ox, oy))
        pygame.display.flip()
    # ----------
    def run(self):
        while True:
            dt = self.clock.tick(FPS) / 1000.0
            for e in pygame.event.get():
                if e.type == pygame.QUIT: pygame.quit(); sys.exit()
                if e.type == pygame.KEYDOWN:
                    if e.key == pygame.K_ESCAPE: pygame.quit(); sys.exit()
                    if e.key == pygame.K_RETURN:
                        if self.state in ("title", "gameover"):
                            self.reset(); self.state = "play"
                    if e.key == pygame.K_p and self.state == "play":
                        self.state = "paused"
                    elif e.key == pygame.K_p and self.state == "paused":
                        self.state = "play"
            keys = pygame.key.get_pressed()
            if self.state != "paused":
                self.update(dt, keys)
            self.draw()

if __name__ == "__main__":
    Game().run()