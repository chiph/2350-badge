# Breakout

Breakout is a brick-smashing game controlled by the badge's bottom buttons.

## Usage

Open **Breakout** from the badge menu.

- Leftmost bottom button: move the paddle left.
- Middle bottom button: start the game or fire the ball.
- Rightmost bottom button: move the paddle right.
- On the title screen, use the outer bottom buttons to choose difficulty and
  Up/Down to select a starting level.

Catch the ball with the paddle, clear each brick layout, and score points.
Multi-hit bricks first appear on level 5. Standard bricks are worth 10 points;
multi-hit bricks are worth 15 when destroyed. Earn an extra life each 10,000
points. Complete level 10 to win. Sound effects from the browser game are
omitted because the badge app uses visual feedback.

No extra hardware or network access is required. The button mapping follows
physical position: the centre bottom switch fires even though the firmware
labels that logical input `BUTTON_RIGHT`.
