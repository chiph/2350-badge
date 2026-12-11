"""Break bricks with the badge's bottom buttons."""

import math
import os
import random
import sys


APP_DIR = "/system/apps/breakout"
os.chdir(APP_DIR)
sys.path.insert(0, APP_DIR)

badge.mode(HIRES | VSYNC)
screen.font = font.nope

BLACK = color.rgb(8, 12, 24)
WHITE = color.rgb(245, 248, 255)
DIM = color.rgb(145, 158, 185)
BLUE = color.rgb(55, 120, 255)
CYAN = color.rgb(70, 235, 230)
SILVER = color.rgb(190, 202, 220)
DAMAGED = color.rgb(105, 121, 145)
ORANGE = color.rgb(255, 166, 70)
PINK = color.rgb(255, 96, 142)

WIDTH = screen.width
HEIGHT = screen.height
LEFT_WALL = 4
RIGHT_WALL = WIDTH - 4
BRICK_ROWS = 6
BRICK_COLS = 10
BRICK_W = 27
BRICK_H = 9
BRICK_GAP = 3
BRICK_TOP = 43
BRICK_LEFT = (WIDTH - (BRICK_COLS * BRICK_W + (BRICK_COLS - 1) * BRICK_GAP)) / 2
PADDLE_H = 7
PADDLE_Y = HEIGHT - 23
BALL_RADIUS = 3
BASE_BALL_SPEED = 135
MAX_FRAME_MS = 40
DIFFICULTIES = ("easy", "normal", "hard")
PADDLE_WIDTHS = (72, 58, 44)
BALL_SPEEDS = (0.85, 1.0, 1.15)
WIN_LEVEL = 10
MAX_START_LEVEL = 10

STATE_INTRO = 0
STATE_PLAYING = 1
STATE_LEVEL = 2
STATE_OVER = 3
STATE_WON = 4

state = STATE_INTRO
score = 0
lives = 3
level = 1
difficulty_index = 1
starting_level = 1
paddle_x = (WIDTH - PADDLE_WIDTHS[difficulty_index]) / 2
ball_x = WIDTH / 2
ball_y = PADDLE_Y - BALL_RADIUS
ball_vx = 0
ball_vy = 0
bricks = []
transition_at = 0


def difficulty_name():
    return DIFFICULTIES[difficulty_index]


def paddle_width():
    return PADDLE_WIDTHS[difficulty_index]


def clamp(value, low, high):
    return max(low, min(high, value))


def create_bricks():
    result = []
    for row in range(BRICK_ROWS):
        for column in range(BRICK_COLS):
            multi = False
            if level == 5:
                multi = row == 2 and 4 <= column <= 5
            elif level == 6:
                multi = row in (2, 3) and column in (4, 5)
            elif level == 7:
                multi = row in (2, 3) and column in (1, 2, 7, 8)
            elif 8 <= level < 10:
                multi = row in (2, 3) and column in (1, 2, 4, 5, 7, 8)
            elif 10 <= level < 15:
                multi = row == 0 or (
                    row in (2, 3) and column in (1, 2, 4, 5, 7, 8)
                )
            elif level >= 15:
                multi = row in (0, 5) or (
                    row in (2, 3) and column in (1, 2, 4, 5, 7, 8)
                )
            x = BRICK_LEFT + column * (BRICK_W + BRICK_GAP)
            y = BRICK_TOP + row * (BRICK_H + BRICK_GAP)
            hits = 2 if multi else 1
            result.append([x, y, hits, hits, False])
    return result


def reset_ball():
    global ball_x, ball_y, ball_vx, ball_vy
    ball_x = paddle_x + paddle_width() / 2
    ball_y = PADDLE_Y - BALL_RADIUS
    ball_vx = 0
    ball_vy = 0


def start_game():
    global state, score, lives, level, paddle_x, bricks
    score = 0
    lives = 3
    level = starting_level
    paddle_x = (WIDTH - paddle_width()) / 2
    bricks = create_bricks()
    reset_ball()
    state = STATE_PLAYING


def launch_ball():
    global ball_vx, ball_vy
    angle = (random.random() - 0.5) * math.pi / 3
    speed = BASE_BALL_SPEED * BALL_SPEEDS[difficulty_index] * (1 + (level - 1) * 0.083)
    ball_vx = math.sin(angle) * speed
    ball_vy = -abs(math.cos(angle)) * speed


def lose_life():
    global lives, state
    lives -= 1
    if lives <= 0:
        state = STATE_OVER
    else:
        reset_ball()


def award_points(points):
    global score, lives
    previous_score = score
    score += points
    if score // 10000 > previous_score // 10000:
        lives += 1


def complete_level():
    global state, level, transition_at
    if any(not brick[4] for brick in bricks):
        return
    level += 1
    if level > WIN_LEVEL:
        state = STATE_WON
    else:
        state = STATE_LEVEL
        transition_at = badge.ticks + 1500


def hit_brick():
    global ball_vx, ball_vy, ball_x, ball_y
    for brick in bricks:
        if brick[4]:
            continue
        x, y = brick[0], brick[1]
        closest_x = clamp(ball_x, x, x + BRICK_W)
        closest_y = clamp(ball_y, y, y + BRICK_H)
        dx = ball_x - closest_x
        dy = ball_y - closest_y
        if dx * dx + dy * dy >= BALL_RADIUS * BALL_RADIUS:
            continue

        brick[2] -= 1
        if brick[2] <= 0:
            brick[4] = True
            award_points(15 if brick[3] == 2 else 10)

        if abs(dx) > abs(dy):
            ball_vx = -ball_vx
            ball_x = x - BALL_RADIUS if ball_x < x + BRICK_W / 2 else x + BRICK_W + BALL_RADIUS
        else:
            ball_vy = -ball_vy
            ball_y = y - BALL_RADIUS if ball_y < y + BRICK_H / 2 else y + BRICK_H + BALL_RADIUS
        complete_level()
        return True
    return False


def step_ball(dt):
    global ball_x, ball_y, ball_vx, ball_vy
    if ball_vx == 0 and ball_vy == 0:
        reset_ball()
        return

    max_distance = max(abs(ball_vx * dt), abs(ball_vy * dt))
    steps = max(1, int(math.ceil(max_distance / 3)))
    step_time = dt / steps
    for _ in range(steps):
        ball_x += ball_vx * step_time
        ball_y += ball_vy * step_time

        if ball_x <= LEFT_WALL + BALL_RADIUS:
            ball_x = LEFT_WALL + BALL_RADIUS
            ball_vx = abs(ball_vx)
        elif ball_x >= RIGHT_WALL - BALL_RADIUS:
            ball_x = RIGHT_WALL - BALL_RADIUS
            ball_vx = -abs(ball_vx)

        if ball_y <= 29 + BALL_RADIUS:
            ball_y = 29 + BALL_RADIUS
            ball_vy = abs(ball_vy)

        if ball_vy > 0 and (
            ball_y + BALL_RADIUS >= PADDLE_Y
            and ball_y - BALL_RADIUS <= PADDLE_Y + PADDLE_H
            and paddle_x <= ball_x <= paddle_x + paddle_width()
        ):
            hit = (ball_x - paddle_x) / paddle_width()
            angle = (hit - 0.5) * math.pi / 3
            speed = math.sqrt(ball_vx * ball_vx + ball_vy * ball_vy)
            ball_vx = math.sin(angle) * speed
            ball_vy = -abs(math.cos(angle)) * speed
            ball_y = PADDLE_Y - BALL_RADIUS
        elif ball_y >= HEIGHT - BALL_RADIUS:
            lose_life()
            return

        if hit_brick() and state != STATE_PLAYING:
            return


def draw_text(text, x, y, pen=WHITE):
    screen.pen = pen
    screen.text(text, x, y)


def centred(text, y, pen=WHITE):
    width, _ = screen.measure_text(text)
    draw_text(text, (WIDTH - width) / 2, y, pen)


def draw_background():
    screen.pen = BLACK
    screen.rectangle(0, 0, WIDTH, HEIGHT)
    screen.pen = color.rgb(26, 37, 61)
    screen.line(LEFT_WALL, 28, LEFT_WALL, HEIGHT - 7)
    screen.line(RIGHT_WALL, 28, RIGHT_WALL, HEIGHT - 7)
    screen.line(LEFT_WALL, 28, RIGHT_WALL, 28)


def draw_bricks():
    for brick in bricks:
        if brick[4]:
            continue
        if brick[3] == 2:
            screen.pen = SILVER if brick[2] == 2 else DAMAGED
        else:
            screen.pen = BLUE
        screen.shape(shape.rectangle(brick[0], brick[1], BRICK_W, BRICK_H))
        screen.pen = color.rgb(255, 255, 255, 85)
        screen.line(brick[0] + 1, brick[1] + 1, brick[0] + BRICK_W - 2, brick[1] + 1)


def draw_hud():
    draw_text("SCORE %05d" % score, 8, 7, WHITE)
    draw_text("LIVES %d" % lives, 119, 7, CYAN)
    draw_text("LV %02d" % level, 258, 7, ORANGE)


def draw_paddle_and_ball():
    screen.pen = CYAN
    screen.shape(shape.rounded_rectangle(paddle_x, PADDLE_Y, paddle_width(), PADDLE_H, 3))
    screen.pen = WHITE
    screen.shape(shape.circle(ball_x, ball_y, BALL_RADIUS))


def draw_intro():
    centred("BREAKOUT", 54, CYAN)
    centred("Choose difficulty: LEFT / RIGHT", 93, WHITE)
    centred("Start level: UP / DOWN  %02d" % starting_level, 113, DIM)
    centred("DIFFICULTY: %s" % difficulty_name().upper(), 139, ORANGE)
    centred("Middle button: FIRE / START", 174, WHITE)
    centred("Use the outer bottom buttons to move", 194, DIM)
    if int(badge.ticks / 450) % 2:
        centred("PRESS MIDDLE TO PLAY", 215, CYAN)


def draw_overlay(title, message, pen):
    screen.pen = color.rgb(8, 12, 24, 220)
    screen.rectangle(24, 78, WIDTH - 48, 86)
    centred(title, 95, pen)
    centred(message, 128, WHITE)


def update():
    global state, difficulty_index, starting_level, paddle_x
    global level, bricks

    dt = min(badge.ticks_delta, MAX_FRAME_MS) / 1000
    draw_background()

    if state == STATE_INTRO:
        if badge.pressed(BUTTON_LEFT):
            difficulty_index = (difficulty_index - 1) % len(DIFFICULTIES)
            paddle_x = clamp(paddle_x, LEFT_WALL, RIGHT_WALL - paddle_width())
        if badge.pressed(BUTTON_SELECT):
            difficulty_index = (difficulty_index + 1) % len(DIFFICULTIES)
            paddle_x = clamp(paddle_x, LEFT_WALL, RIGHT_WALL - paddle_width())
        if badge.pressed(BUTTON_UP):
            starting_level = min(MAX_START_LEVEL, starting_level + 1)
        if badge.pressed(BUTTON_DOWN):
            starting_level = max(1, starting_level - 1)
        if badge.pressed(BUTTON_RIGHT):
            start_game()
        draw_intro()
        return

    if state == STATE_LEVEL and badge.ticks >= transition_at:
        state = STATE_PLAYING
        bricks = create_bricks()
        paddle_x = (WIDTH - paddle_width()) / 2
        reset_ball()

    if state == STATE_PLAYING:
        if badge.held(BUTTON_LEFT):
            paddle_x -= 235 * dt
        if badge.held(BUTTON_SELECT):
            paddle_x += 235 * dt
        paddle_x = clamp(paddle_x, LEFT_WALL, RIGHT_WALL - paddle_width())

        if badge.pressed(BUTTON_RIGHT) and ball_vx == 0 and ball_vy == 0:
            launch_ball()

        step_ball(dt)

    draw_bricks()
    draw_hud()
    draw_paddle_and_ball()

    if state == STATE_LEVEL:
        draw_overlay("LEVEL COMPLETE", "Get ready for level %d" % level, CYAN)
    elif state == STATE_OVER:
        draw_overlay("GAME OVER", "Middle button to restart", PINK)
        if badge.pressed(BUTTON_RIGHT):
            start_game()
    elif state == STATE_WON:
        draw_overlay("YOU WIN!", "Middle button to play again", ORANGE)
        if badge.pressed(BUTTON_RIGHT):
            start_game()


run(update)
