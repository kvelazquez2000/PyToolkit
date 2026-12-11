import pygame 
import random
import numpy as np 
import sqlite3
import datetime
import time
import importlib
import os
import argparse
import sys
import re
import io
from collections import Counter, defaultdict
from contextlib import redirect_stdout
from functools import lru_cache, partial, update_wrapper, wraps
from itertools import groupby, combinations
from collections.abc import Iterator


BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PARENT_DIR = os.path.dirname(BASE_DIR)
os.chdir(BASE_DIR)

for folder in (BASE_DIR, PARENT_DIR):
    if folder and folder not in sys.path:
        sys.path.insert(0, folder)

def build_parser():
     parser = argparse.ArgumentParser("Pytoolkit text untilities")
     sub = parser.add_subparsers(dest="command", required=True)

     analyze = sub.add_parser("analyze", help="Analyze a text file")
     analyze.add_argument("-f", "--file", required=True, help="Input file") 
     analyze.add_argument("-v", "--verbose", action="store_true")
     timer_parser = sub.add_parser('timer', help="Game timer")
     timer_parser.add_argument("-hr", "--hours", type=int, required=True, default=0, help="Game timer countup")
     timer_parser.add_argument("-m", "--minutes", type=int, required=True, default=0, help="Game timer countup")
     timer_parser.add_argument("-s", "--seconds", type=int, required=True, default=0, help="Game timer countup")
     timer_parser.add_argument("-ms", "--milliseconds", type=int, required=True, default=0, help="Game timer countup")
     return parser

def analyze_file(path, verbose=False):
    with open(path, encoding="utf-8") as f:
        text = f.read()
    words = text.split()
    if verbose:
         print(f"Characters: {len(words)}")
         print(f"{(words)}")

def safe_read(path):
    try:
        with open(path, encoding="utf-8") as f:
            return f.read()
    except FileNotFoundError:
        print(f"Error: File '{path}' not found.")
        return None

def load_plugin(uppercase, spritesheet=None):
    module1 = importlib.import_module(f"pygameproject.plugins.{uppercase}")
    if spritesheet is None:
        return module1.apply
    module2 = importlib.import_module(f"pygameproject.plugins.{spritesheet}")
    return module1.apply, module2.SpriteSheet


#def get_player_kills():


    

def run_game(hours=0, minutes=0, seconds=0, milliseconds=0):
    pygame.init()

    BG = (144, 201, 120)
    black = (0, 0, 0)
    white = (255, 255, 255)
    green = (0, 255, 0)
    blue = (0, 0, 128)
    red = (255, 0, 0)
    grey = (110, 110, 110)
    SCREEN_WIDTH = 1080
    SCREEN_HEIGHT = 1080
    hud_font = pygame.font.Font("freesansbold.ttf", 16)
    screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
    pygame.display.set_caption('shooter')
    clock = pygame.time.Clock()
    FPS = 60
    GRAVITY = 0.75


    start_monotonic = time.monotonic()

    moving_left = False
    moving_right = False
    shoot = False
    shoot_release = True
    jump_release = True
    bomb = False
    bomb_thrown = False
    raw_bullet = pygame.image.load('objects/bullet/bullet.png').convert_alpha()
    bullet_img = raw_bullet.subsurface(raw_bullet.get_bounding_rect()).copy()
    bomb_img = pygame.image.load('objects/bomb/bomb.png').convert_alpha()
    health_box_img = pygame.image.load('objects/item/health_box.png').convert_alpha()
    bomb_box_img = pygame.image.load('objects/item/bomb_box.png').convert_alpha()
    ammo_box_img = pygame.image.load('objects/item/ammo_box.png').convert_alpha()
    gold_img = pygame.image.load('objects/item/gold.png').convert_alpha()
    item_boxes = {
        'health' : health_box_img,
        'ammo' : ammo_box_img,
        'bomb' : bomb_box_img,  
        'gold' : gold_img        
    }

    def draw_text(text, hud_font, text_col, x, y):
        img = hud_font.render(text, True, text_col)
        screen.blit(img, (x, y))



    class HealthBar():
        def __init__(self, x, y, health, max_health):
            self.x = x 
            self.y = y
            self.health = health
            self.max_health = max_health

        def draw(self, health):
            self.health = max(0, min(200, health))
            self.bar_length = 200
            self.bar_width = 30
            pygame.draw.rect(screen, black, (self.x -2, self.y -2, self.bar_length + 4 , self.bar_width + 4 ))
            pygame.draw.rect(screen, red, (self.x, self.y, self.bar_length, self.bar_width))
            
            if self.health > 0:
                green_width = min(self.health, 100)
                pygame.draw.rect(screen, green, ( self.x, self.y, green_width, self.bar_width ))
            if self.health > 100:
                blue_width = self.health - 100
                pygame.draw.rect(screen, blue, (self.x + 100, self.y,  blue_width,  self.bar_width))
           
         
        
 

    class ItemBox(pygame.sprite.Sprite):
            def __init__(self, item_type, x, y, scale, respawn_delay=2400):
                pygame.sprite.Sprite.__init__(self)
                self.item_type = item_type
                self.vel_y = 0
                img = item_boxes[self.item_type]  
                self.image = pygame.transform.scale(img, (int(img.get_width() * scale), int(img.get_height() * scale)))
                self.rect = self.image.get_rect()
                self.rect.center = (x, y)
                self.hitbox = pygame.Rect(0, 0, int(self.rect.width * 0.40), int(self.rect.height * 0.80))
                self.hitbox.center = self.rect.center
                self.respawn_time = None
                self.respawn_delay = respawn_delay
                self.spawn_pos = (x, y)
                self.active = True
            def update(self):

                now = pygame.time.get_ticks()
                if not self.active:
                    if self.respawn_time is not None and now >= self.respawn_time:
                        self.rect.center = self.spawn_pos
                        self.hitbox.center = self.rect.center
                        self.vel_y = 0
                        self.active = True
                        self.respawn_time = None
                    return
                        
                self.vel_y += GRAVITY
                if self.vel_y > 10:
                    self.vel_y = 10
                dy =self.vel_y
                ground_y = 500
                item_box_bottom_offset = 55
                target_bottom = ground_y + item_box_bottom_offset
                if self.rect.bottom + dy >= target_bottom:
                    dy = target_bottom - self.rect.bottom
                    self.vel_y = 0 

            
            
                self.rect.y += dy
                self.hitbox.center = (self.rect.centerx + -7 , self.rect.centery)
                
               
               
                if self.hitbox.colliderect(player.hitbox):
                    if self.item_type == 'health':
                        player.health += 50
                        if player.health > 200:
                            player.health = 200    
                    elif self.item_type == 'ammo':
                        player.ammo += 25
                    elif self.item_type == 'bomb':
                        player.bomb += 5
                    elif self.item_type == 'gold':
                        player.alive += 1
                        if player.gold_bars % 5 == 0:
                            player.lives += 1
                        player.save_high_score()
                    self.active = False
                    self.respawn_time = now + self.respawn_delay
                    

            def box_open(self):
                now = pygame.time.get_ticks()
                if self.respawn_time is not None:
                    if now >= self.respawn_time:
                        self.box_open = True
                        self.vel_y = 0
                        self.respawn_time = None
                        self.update_action(0)
                      
                if self.open_box > 1:
                    if self.char_type == 'enemy':
                        self.respawn_time = now + 2400
                    else:
                        self.box_open = False

    class Bullet(pygame.sprite.Sprite):
        def __init__(self, x, y, direction, scale, owner):
            pygame.sprite.Sprite.__init__(self)
            self.speed = 10
            self.owner = owner
            img = bullet_img
            self.image = pygame.transform.scale(img, (int(img.get_width() * scale), int(img.get_height() * scale)))
            self.rect = self.image.get_rect()
            self.rect.center = (x, y)
            self.direction = direction
        def update(self):
            self.rect.x += (self.direction * self.speed)
            if self.rect.right < 0 or self.rect.right > screen.get_width():
                self.kill()
            if self.owner != player and self.rect.colliderect(player.hitbox):
                if player.alive:
                    player.health -= 10
                    self.kill()
            for enemy in enemy_group:
                if self.owner != enemy and self.rect.colliderect(enemy.hitbox):
                    if enemy.alive:
                        enemy.health -= 30
                        self.kill()
            


    class Bomb(pygame.sprite.Sprite):
        def __init__(self, x, y, direction, scale, owner= None):
            pygame.sprite.Sprite.__init__(self)
            self.timer = 100
            self.vel_y = -11
            self.speed = 7
            self.owner = owner
            img = bomb_img
            self.image = pygame.transform.scale(img, (int(img.get_width() * scale), int(img.get_height() * scale)))
            self.rect = self.image.get_rect()
            self.rect.center = (x, y)
            self.direction = direction

        def update(self):
            self.vel_y += GRAVITY
            dx = self.direction * self.speed
            dy =self.vel_y


            ground_y = 500
            bomb_bottom_offset = 90
            target_bottom = ground_y + bomb_bottom_offset
            if self.rect.bottom + dy >= target_bottom:
                dy = target_bottom - self.rect.bottom
                self.vel_y = 0 
                self.speed = 0
                dx = 0

            if self.rect.left + dx < 0 or self.rect.right + dx > screen.get_width():
                self.direction *= -1
                dx =self.direction * self.speed

            self.rect.x += dx
            self.rect.y += dy

            self.timer -= 1
            if self.timer <= 0:
                self.kill()
                explosion = Explosion(self.rect.centerx, self.rect.centery)
                explosion_group.add(explosion)
                if self.owner != player:
                    if abs(self.rect.centerx - player.rect.centerx) < 25 * 2 and \
                        abs(self.rect.centery - player.rect.centery) < 50 * 2:
                        player.health -= 100
                    elif abs(self.rect.centerx - player.rect.centerx) < 50 * 2 and \
                        abs(self.rect.centery - player.rect.centery) < 100 * 2:
                        player.health -= 50
                for enemy in enemy_group:
                    if self.owner != enemy:
                        if abs(self.rect.centerx - enemy.rect.centerx) < 25 * 2 and \
                        abs(self.rect.centery - enemy.rect.centery) < 50 * 2:
                            enemy.health -= 100
                        elif abs(self.rect.centerx - enemy.rect.centerx) < 50 * 2 and \
                        abs(self.rect.centery - enemy.rect.centery) < 100 * 2:
                            enemy.health -= 50

    class Explosion(pygame.sprite.Sprite):
            def __init__(self, x, y,):
                pygame.sprite.Sprite.__init__(self)
                self.images = []
                sprite_sheet = pygame.image.load(f'objects/explosion/bomb_explode.png').convert_alpha()
                sheet = SpriteSheet(sprite_sheet)
                num_frames = max(1, sprite_sheet.get_width() // 64)  
                for i in range(num_frames):
                    self.images.append(sheet.get_image(i, 64, 64, 3, BG))
                self.frame_index = 0
                self.image = self.images[self.frame_index]
                self.rect = self.image.get_rect()
                self.rect.center = (x, y)
                self.counter = 0


            def update(self):
                Explosion_SPEED = 4
                self. counter += 1
                if self. counter >= Explosion_SPEED:
                    self.counter = 0
                    self.frame_index += 1
                    if self.frame_index >= len(self.images):
                        self.kill()
                    else:
                        self.image = self.images[self.frame_index]

    bullet_group = pygame.sprite.Group()
    bomb_group = pygame.sprite.Group()
    explosion_group =  pygame.sprite.Group()
    item_box_group = pygame.sprite.Group()
    enemy_group = pygame.sprite.Group()


    running = True
    _,SpriteSheet = load_plugin("uppercase", "spritesheet")
    player_pos = pygame.Vector2(screen.get_width() / 2, screen.get_height() /2)
    controls_file = 'gametext/controls.txt'
    start_offset_milliseconds = (hours * 3600000 + minutes * 60000 + seconds * 1000 + milliseconds) 
    def get_game_text():
            with open(controls_file, encoding="utf-8") as f:
                text = load_plugin("uppercase")(f.read())
            return text

    def get_game_time():
       elapsed_ms = int((time.monotonic() - start_monotonic) * 1000)
       total_milliseconds = max(0, elapsed_ms + start_offset_milliseconds)
       hrs, rem = divmod(total_milliseconds, 3600000)
       mins,rem = divmod(rem, 60000)
       sec, mills = divmod(rem, 1000)
       return f"Time: {hrs:02d}:{mins:02d}:{sec:02d}:{mills:03d}"

    def draw_bg():
        screen.fill(BG)
        floor_y = 500
        pygame.draw.rect(screen, grey, (0, floor_y, SCREEN_WIDTH, SCREEN_HEIGHT - floor_y))
        pygame.draw.line(screen, red, (0, 500), (SCREEN_WIDTH, 500))


  
    class Soldier(pygame.sprite.Sprite):
        def __init__(self, char_type, x, y, speed, ammo, bomb, lives):
            pygame.sprite.Sprite.__init__(self)
            self.alive = True
            self.char_type = char_type   
            self.speed = speed
            self.ammo = ammo
            self.bomb = bomb
            self.start_ammo = ammo
            self.attack = False
            self.crouch = False
            self.stab = False
            self.bomb_cooldown = 0
            self.shoot_cooldown = 0 
            self.lives = lives
            self.health = 100
            self.max_health = self.health
            self.direction = 1
            self.jump = False
            self.in_air = True
            self.flip = False
            self.frame_index = 0
            self.action = 0
            self.animation_list = []
            self.update_time = pygame.time.get_ticks()
            self.start_speed = speed
            self.start_bomb = bomb
            self.bomb_cooldown = 0
            self.bombs_in_window = 0
            self.bomb_window_timer = 0
            self.ai_think_timer = 0 
            self.ai_dodge_timer = 0
            self.ai_strafe_dir = 0
            self.ai_preferred_close = "swing"
            self.player_crouch_seen = 0
            self.player_jump_seen = 0
            self.player_was_crouching = False
            self.player_was_in_air = False
            self.kills = 0
            self.gold = 0
            self.gold_bars = 0
            self.score = 0
            self.counted_death = False
            self.removed = False
            animation_types = ['idle', 'walk', 'jump', 'death', 'attack', 'crouch', 'stab']
            for animation in animation_types:
                temp_list = []
                sprite_sheet = pygame.image.load(f'{self.char_type}/{self.char_type}_animations/{animation}/{self.char_type}_{animation}.png').convert_alpha()
                sheet = SpriteSheet(sprite_sheet)
                num_frames = max(1, sprite_sheet.get_width() // 64)
                for i in range(num_frames):
                    temp_list.append(sheet.get_image(i, 64, 64, 3, BG))
                self.animation_list.append(temp_list)

            self.image = self.animation_list[self.action][self.frame_index]
            self.rect = self.image.get_rect()
            self.rect.center = (x, y)
            self.hitbox = pygame.Rect(0, 0, int(self.rect.width * 0.40), int(self.rect.height * 0.80))
            self.attack_hitbox = pygame.Rect(0, 0, 60 , 40)
            self.attack_hit = False
            self.swing_box_ready_time = None
            self.respawn_time = None
            self.vel_y = 0
            self.move_counter = 0
            self.idle = False
            self.idle_counter = 0
            self.vision = pygame.Rect(0, 0 , 300, 100)
         

        def update_animation(self):
            cooldowns = { 0:100, 1:100, 2:100, 3:180, 4:180}
            ANIMATION_COOLDOWN = cooldowns.get(self.action, 100)
            self.image = self.animation_list[self.action][self.frame_index]
            if pygame.time.get_ticks() - self.update_time > ANIMATION_COOLDOWN:
                self.update_time = pygame.time.get_ticks()
                self.frame_index +=1
            if self.frame_index >= len(self.animation_list[self.action]):
                if self.action in (2, 3, 4):
                    self.frame_index = len(self.animation_list[self.action]) -1
                else:
                    self.frame_index = 0
         
            if self.action == 3 and not self.alive and self.respawn_time is None and self.is_on_last_frame():
                self.removed = True
                self.kill()

       
        def update_action(self, new_action):
            if new_action != self.action:
                self.action = new_action
                self.frame_index = 0
                self.update_time = pygame.time.get_ticks()

        def load_high_score(self):
            filename = os.path.join(BASE_DIR, "high_score.txt")
            if not os.path.exists(filename):
                return 0
            with open (filename, "r", encoding="utf_8") as file:
                scores = [int(s) for s in file.read().split() if s.isdigit()]
            return max(scores) if scores else 0
  
        def save_high_score(self):
            best = self.load_high_score()
            self.score = self.kills * max(1, self.gold)
            if self.score > best:
                with open("high_score.txt", "w" ,encoding="utf_8") as file:
                    file.write(f"{self.score}\n")
        def check_alive(self):
            now = pygame.time.get_ticks()
            if self.respawn_time is not None:
                if now >= self.respawn_time: 
                    self.health = self.max_health
                    self.speed = 5
                    self.alive = True
                    self.vel_y = 0
                    self.respawn_time = None
                    self.counted_death = False
                    self.update_action(0)
                    if self.char_type == 'player':
                        self.rect.center = (100, 200)
                    if self.char_type == 'enemy':
                        self.rect.center = (1000, 200)
                return

            if self.health <= 0:
                self.health = 0
                self.speed = 0
                self.alive = False
                
                self.update_action(3)
                if self.char_type == 'enemy':
                    if not self.counted_death:
                        self.count_deaths = True
                        player.kills += 1
                        player.gold += 5 
                        player.save_high_score()
                    self.respawn_time = now + 2400
                elif self.lives > 0:
                    self.lives -= 1
                    self.respawn_time = now + 2400
                else:
                    self.save_high_score()
          
            
            





        def update(self):
            self.check_alive()
            self.update_animation()
            self.hit()
            self.draw()
            if self.shoot_cooldown > 0:
                self.shoot_cooldown -= 1
            if self.bomb_cooldown > 0:
                self.bomb_cooldown -= 1





        def move(self, moving_left, moving_right):
            dx = 0
            dy = 0

            if moving_left:
                dx= -self.speed
                self.flip = True
                self.direction = -1

            if moving_right:
                dx= self.speed
                self.flip = False
                self.direction = 1

            if self.jump and not self.in_air:
                self.vel_y = -11
                self.jump = False
                self.in_air = True
            else:
                self.jump = False
            self.vel_y += GRAVITY
            if self.vel_y > 10:
                self.vel_y = 10
            dy += self.vel_y

            ground_y = 500
            soldier_bottom_offset = 10
            target_bottom = ground_y + soldier_bottom_offset
            if self.rect.bottom + dy >= target_bottom:
                dy = target_bottom - self.rect.bottom
                self.vel_y = 0 
                self.in_air = False

            self.rect.x += dx
            self.rect.y += dy

            full_h = int(self.rect.height * 0.80)
            crouch_h = int(self.rect.height * 0.65)
            jump_h = int(self.rect.height * 0.60)

            hx, hy = self.rect.midbottom
            hx_offset = -15 if self. direction ==1 else 15
            target_x = hx + hx_offset
           

            if self.in_air:
                self.hitbox.height = jump_h
                jump_lift = int(self.rect.height * 0.20)
                self.hitbox.centerx = target_x
                self.hitbox.bottom = hy - jump_lift
            elif self.crouch:
                self.hitbox.height = crouch_h
                self.hitbox.midbottom = (target_x, hy)
            else:
                self.hitbox.height = full_h
                self.hitbox.midbottom = (target_x, hy)


            y_offset = -20 if self.crouch else -35
            if self.direction == 1:
                ax, ay = self.hitbox.midright
                self.attack_hitbox.midleft = (ax, ay + y_offset)
            else: 
                ax, ay = self.hitbox.midleft
                self.attack_hitbox.midright = (ax, ay + y_offset)


        def get_predicted_player_x(self, lookahead_frames=10):
            now_x = player.hitbox.centerx
            if not hasattr(self, "_prev_player_x"):
                self._prev_player_x = now_x
                return now_x

            player_vx = now_x - self._prev_player_x
            self._prev_player_x = now_x

            if abs(player_vx) > 25:
                return now_x

            dist_x = abs(now_x - self.hitbox.centerx)
            effective_frames = min(lookahead_frames, max(2, int(dist_x/25)))
            predicted_x = now_x + (player_vx * 0.68 * effective_frames)

            if now_x >= self.hitbox.centerx:
                predicted_x = max(self.hitbox.centerx + 10, predicted_x)
            else:
                predicted_x = min(self.hitbox.centerx - 10, predicted_x)
                                   
            if "SCREEN_WIDTH" in globals():
                predicted_x = max(40, min(SCREEN_WIDTH - 40, predicted_x))
            return predicted_x

        def ai(self):
            if not self.attack or self.is_on_last_frame():
                self.attack = False
                self.stab = False
            self.crouch = False

            if self.bomb_window_timer > 0:
                self.bomb_window_timer -= 1
                if self.bomb_window_timer == 0:
                    self.bombs_in_window = 0

            if not (self.alive and self.respawn_time is None and player.alive and player.respawn_time is None):
                self.move(False, False)
                return

            pred_x = self.get_predicted_player_x(lookahead_frames=10)
            dx_pred = pred_x - self.hitbox.centerx
            pred_dist_x = abs(dx_pred)
            to_pred = 1 if dx_pred >= 0 else -1
            if player.crouch and not self.player_was_crouching:
                self.player_crouch_seen += 1
            if player.in_air and not self.player_was_in_air:
                self.player_jump_seen += 1
            self.player_was_crouching = player.crouch
            self.player_was_in_air = player.in_air

            self.vision.center = (self.hitbox.centerx + 220 * self.direction, self.rect.centery)
            dx_to_player = player.hitbox.centerx - self.hitbox.centerx
            dist_x = abs(dx_to_player)
            to_player = 1 if dx_to_player >= 0  else -1

            for b in bomb_group:
                if abs(b.rect.centerx- self.hitbox.centerx) < 135 and abs(b.rect.centery - self.hitbox.centery) < 120:
                    away_dir = -1 if b.rect.centerx >= self.hitbox.centerx else 1
                    self.direction = away_dir
                    self.flip = (self.direction == -1)
                    self.move(away_dir == -1, away_dir == 1)
                    if not self.in_air and random.randint(1, 12) == 1:
                        self.jump = True
                    self.update_action(2 if self.in_air else 1)
                    return

            if self.ai_dodge_timer > 0:
                self.ai_dodge_timer -= 1
                self.crouch = True
            else:
                for b in bullet_group:
                    if b.owner == player:
                        dx_b = self.hitbox.centerx - b.rect.centerx
                        coming_at_ai = (dx_b > 0 and  b.direction == 1) or (dx_b < 0 and b.direction == -1)
                        if coming_at_ai and abs(dx_b) < 165:
                            bullet_low = b.rect.centery > self.hitbox.centery + 8
                            if bullet_low and not self.in_air and random.random() < 0.65:
                                self.jump = True
                            elif random.random() < 0.7:
                                self.crouch = True
                                self.ai_dodge_timer = random.randint(15, 25)
                            break

            player_attacking = getattr(player, "attack", False) or getattr(player, "stab", False)
            has_ranged = (self.ammo > 0 or self.bomb > 0)


            if self.vision.colliderect(player.hitbox) or dist_x < 145:
                self.idle = False
                self.direction = to_player
                self.flip = (self.direction == -1)

                if self.ai_think_timer > 0:
                    self.ai_think_timer -= 1
                else:
                    self.ai_think_timer = random.randint(18, 35)
                    self.ai_strafe_dir = random.choice([-1, 0, 1])
                    if player.crouch or self. player_crouch_seen >= 3:
                        self.ai_preferred_close = "stab" if random.random() < 0.75 else "swing"
                    elif player.in_air or self.player_jump_seen >= 3:
                        self.ai_preferred_close = "swing" if random.random() < 0.65 else "stab"
                        
                    else:
                        self.ai_preferred_close = "swing" if random.random() < 0.65 else "stab"

                if dist_x < 75 and not self.in_air:
                    self.move(False, False)
                    if player_attacking and self.health < 35 and random.random() < 0.55:
                        retreat_dir = -to_player
                        self.move(retreat_dir == -1, retreat_dir == 1)
                        self.update_action(1)
                        return
                    if player.crouch or self.ai_preferred_close == "stab":
                        self.crouch = True
                        self.attack = True
                        self.stab = True
                        self.update_action(6)
                    else:
                        self.crouch = False
                        self.attack = True
                        self.stab = False
                        self.update_action(4)
                    return

                can_throw_smart_bomb = (
                    140 <= pred_dist_x <= 275
                    and self.bomb >0
                    and self.bomb_cooldown == 0
                    and self.bombs_in_window <2
                    and not self.in_air 
                    and (player.crouch or (self.health < 45 and random.random() < 0.04) or random.random() < 0.015)
                )
                if can_throw_smart_bomb:
                    saved_dir = self.direction
                    self.direction = to_pred
                    self.flip = (self.direction == -1)
                    self.throw_bomb()
                    self.direction = saved_dir
                    self.flip = (self.direction == -1)
                    self.bombs_in_window += 1
                    if self.bomb_window_timer == 0:
                        self.bomb_window_timer = 180

                if self.ammo > 0 and self.shoot_cooldown == 0 and pred_dist_x > 75:
                    if player.crouch or self.player_crouch_seen >= 4:
                        self.crouch = True
                    saved_dir = self.direction
                    self.direction = to_pred
                    self.flip = (self.direction == -1)
                    self.shoot()
                    self.direction = saved_dir
                    self.flip = (self.direction == -1)
                if self.crouch and dist_x >= 90:
                    self.move(False, False)
                    self.update_action(5)
                elif not has_ranged or dist_x > 215:
                    self.move(to_player == -1, to_player== 1)
                    self.update_action(2 if self.in_air else 1)
                elif dist_x < 115 and not has_ranged:
                    retreat_dir = -self.direction
                    self.move(retreat_dir == -1, retreat_dir ==1)
                    self.direction = to_player
                    self.flip = (self.direction == -1)
                else:
                    if not self.in_air and self.player_jump_seen >= 3 and random.random() < 0.03:
                        self.move(self.ai_strafe_dir == -1, self.ai_strafe_dir == 1)
                        self.direction = to_player
                        self.flip = (self.direction == -1)
                        self.update_action(2 if self.in_air else 1)
                    else:
                        self.move(False, False)
                        self.update_action(2 if self.in_air else 0)

            else:
                if not self.idle and random.randint(1, 200) == 1:
                    self.update_action(0)
                    self.idle = True
                    self.idle_counter = 50
                if not self.idle:
                    self.flip = (self.direction == -1)
                    self.move(self.direction == -1, self.direction == 1)
                    self.update_action(1)
                    self.move_counter += 1
                    if self.move_counter > 40:
                        self.direction *= -1
                        self.flip = (self.direction == -1)
                        self.move_counter = 0
                else:
                    self.move(False, False)
                    self.idle_counter -= 1
                    if self.idle_counter <= 0:
                        self.idle = False


        def is_on_last_frame(self):
            frames = self.animation_list[self.action]
            return len(frames) > 0 and self.frame_index >= len(frames) - 1

        def is_swing_box_ready(self, delay_ms=50):
            if not self.attack or self.stab:
                self.swing_box_ready_time = None
                return False
            if not self.is_on_last_frame():
                self.swing_box_ready_time = None 
                return False

            now = pygame.time.get_ticks()
            if self.swing_box_ready_time is None:
                self.swing_box_ready_time = now + delay_ms
            return now >= self.swing_box_ready_time
              

        
        
        def hit(self):
            if not (self.attack or self.stab):
                self.attack_hit = False
                self.swing_box_ready_time = None
                return

            if self.attack and not self.stab:
                if not self.is_swing_box_ready(delay_ms=50):
                    return
            
            if self.attack_hit:
                return

            if self != player and self.attack_hitbox.colliderect(player.hitbox):
                if player.alive:
                    if self.stab:
                        player.health -= 30
                    elif self.attack:
                        player.health -= 40
                    self.attack_hit = True
            for enemy in enemy_group:
                if self != enemy and  self.attack_hitbox.colliderect(enemy.hitbox):
                    if enemy.alive:
                        if self.stab:
                            enemy.health -= 40
                        elif self.attack:
                           enemy.health -= 50
                        self.attack_hit = True
        def shoot(self):
            if self.shoot_cooldown == 0 and self.ammo > 0:
                self.shoot_cooldown = 20
                y_offset = -15 if self.crouch else -45
                bullet = Bullet( self.rect.centerx + (0.3*self.rect.size[0]) * self.direction, self.rect.centery + y_offset, self.direction, scale=5.0, owner=self)
                bullet_group.add(bullet)
                self.ammo -= 1

        def throw_bomb(self):
            if self.bomb_cooldown == 0 and self.bomb > 0:
                self.bomb_cooldown = 240
                y_offset = 15 if self.crouch else -15
                new_bomb = Bomb(player.hitbox.centerx + (0.1 * self.rect.size[0] * player.direction),
                    player.hitbox.top + y_offset, self.direction, scale=3.0, owner=self)
                bomb_group.add(new_bomb)
                self.bomb -= 1
                
                




        def draw(self):
            if self.removed:
                return
            screen.blit(pygame.transform.flip(self.image, self.flip, False), self.rect)
            pygame.draw.rect(screen, blue, self.rect, 1) 
            pygame.draw.rect(screen, green, self.hitbox, 1)
            if self.stab or self.is_swing_box_ready(delay_ms=200):
                pygame.draw.rect(screen, red, self.attack_hitbox, 1)
            if self.removed:
                return
           
    item_box = ItemBox('health', 100, 0, 3)
    item_box_group.add(item_box)
    item_box = ItemBox('ammo', 500, 0, 3)
    item_box_group.add(item_box)
    item_box = ItemBox('bomb', 300, 0, 3)
    item_box_group.add(item_box)
    item_box = ItemBox('gold', 700, 0, 3)
    item_box_group.add(item_box)
    player = Soldier('player', 200, 200, 5, 50, 10, 3)
    health_bar = HealthBar(10, 120, player.health, player.health)
    enemy = Soldier('enemy', 700, 200, 3, 50, 10, 3)
    enemy.direction = -1
    enemy.flip = True
    enemy2 = Soldier('enemy', 400, 400, 3, 50, 10, 3)
    enemy.direction = -1
    enemy.flip = True
    
    enemy_group.add(enemy)
    enemy_group.add(enemy2)
    last_fps_log = 0.0



    while running: 
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False

        now = time.monotonic()
        clock.tick(FPS)
        actual_fps = clock.get_fps()
        if 0 < actual_fps < 55 and now - last_fps_log >= 1.0:
            print(f"FPS drop: {actual_fps:.1f} | bullets: {len(bullet_group)}")
            last_fps_log = now
        draw_bg()
        draw_text(get_game_text(), hud_font, white, 10, 30)
        draw_text(get_game_time(), hud_font, white, 10, 70)
        draw_text(f'ammo: {player.ammo}', hud_font, white, 100, 175)
        draw_text(f'heath: {player.health}', hud_font, white, 100, 150)
        health_bar.draw(player.health)
        draw_text(f'bomb: {player.bomb}', hud_font, white, 100, 200)
        draw_text(f'lives: {player.lives}', hud_font, white, 100, 250)
        draw_text(f'score: {player.score}', hud_font, white, 100, 300)
      
    
        if not player.removed:
            player.update()
        for enemy in enemy_group:
            enemy.ai()
            enemy.update()
        if not player.removed:
            player.update()
        if player.alive and player.respawn_time is None:
            if shoot:
                player.shoot()
            elif bomb and bomb_thrown == False and player.bomb > 0:
                y_offset = 15 if player.crouch else -15
                new_bomb = Bomb(player.hitbox.centerx + (0.1 * player.rect.size[0] * player.direction),
                    player.hitbox.top + y_offset, player.direction, scale=3.0, owner=player)
                bomb_group.add(new_bomb)
                bomb_thrown = True
                player.bomb -= 1
            if player.in_air:
                player.update_action(2)
            elif player.stab:
                player.update_action(6)
            elif player.attack:
                player.update_action(4)
            elif player.crouch:
                player.update_action(5)
            elif moving_left or moving_right:
                player.update_action(1)
            else:
                player.update_action(0)
        else:
                moving_left = False
                moving_right = False
    
        player.move(moving_left, moving_right)
        bullet_group.update()
        bomb_group.update()
        explosion_group.update()
        item_box_group.update()
        bullet_group.draw(screen)
        bomb_group.draw(screen)
        item_box_group.draw(screen)
        for i in item_box_group:
            pygame.draw.rect(screen, blue, i.rect, 1)
            pygame.draw.rect(screen, red, i.hitbox, 1)
        for b in bomb_group:
            pygame.draw.rect(screen, blue, b.rect, 1)
        explosion_group.draw(screen)

    



        keys = pygame.key.get_pressed()
        if keys[pygame.K_e]:
            time.sleep(0.025)
        if keys[pygame.K_ESCAPE]:
            running = False
        if keys[pygame.K_SPACE]:
            shoot = True
        else: 
            shoot = False
        if keys[pygame.K_q]:
            bomb = True
        else: 
            bomb = False
            bomb_thrown = False
        player.crouch = keys[pygame.K_s]
        player.attack = keys[pygame.K_f]
        player.stab = keys[pygame.K_f] and player.crouch
        if keys[pygame.K_w] and player.alive:
            player.jump = True
        if player.attack or player.crouch:
            moving_left = False
            moving_right = False
        else:
            moving_left = keys[pygame.K_a]
            moving_right = keys[pygame.K_d]
        
        pygame.display.update()

    pygame.quit()

def main():
    if len(sys.argv)>1:
        args = build_parser().parse_args()
        if args.command == "timer":
            run_game(hours=args.hours, minutes=args.minutes, seconds=args.seconds, milliseconds=args.milliseconds)
        if args.command == "analyze":
            text = safe_read(args.file)
            if text is None:
                sys.exit(1)

            analyze_file(args.file, args.verbose)
    else:
        run_game()
if __name__=="__main__":
    main()