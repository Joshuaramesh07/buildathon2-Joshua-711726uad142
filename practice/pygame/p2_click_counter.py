"""
🟡 MEDIUM · Exercise P2: Click counter
Task: count mouse clicks anywhere in the window, and show the count as text in the middle.

There is NO solution for this one: you write it. The starter code below already runs
(a dark window that you can close). Do the TODOs one at a time and run it after each one.

Run it (terminal in the practice/pygame folder):
    python p2_click_counter.py

Stuck? Ask your AI tutor: "I'm on TODO 1 of practice P2. Give me one hint, not the answer."
"""
import pygame

pygame.init()
screen = pygame.display.set_mode((800, 600))
pygame.display.set_caption("Click Counter")
clock = pygame.time.Clock()
font = pygame.font.SysFont(None, 72)

clicks = 0
click_positions = []  # Stores (x, y) of each click for TODO 3

running = True
while running:
    # 1. EVENTS
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False
        # TODO 1: Count mouse clicks
        elif event.type == pygame.MOUSEBUTTONDOWN:
            clicks += 1
            click_positions.append(event.pos)  # Save click location for TODO 3

    # 3. DRAW
    screen.fill((30, 30, 46))

    # TODO 3 (extra): Draw a small circle at every saved click position
    for pos in click_positions:
        pygame.draw.circle(screen, (255, 200, 0), pos, 10)

    # TODO 2: Render and center the click counter text
    text = font.render(f"Clicks: {clicks}", True, (255, 255, 255))
    screen.blit(text, text.get_rect(center=(400, 300)))

    pygame.display.flip()
    clock.tick(60)

pygame.quit()