# Clock In

**Clock In** is a 3D maze game where you play as a commuter trying to reach the office before time runs out. Each level generates a new maze as you travel through ten increasingly difficult environments, including a garden, park, city blocks, market, industrial zone, docks, suburbs, highway, and the office.

## Gameplay

- Navigate randomly generated mazes before the countdown reaches zero.
- Collect clock pickups to add **5 seconds** to the timer.
- Avoid red hazard cones; each one removes **20 energy**.
- Reach the office goal to complete the level.
- Lose the game if time or energy reaches zero.
- Unlock a new themed maze after completing each level.

## Controls

| Key | Action |
| --- | --- |
| `W`, `A`, `S`, `D` or arrow keys | Move |
| `P` | Pause / resume |
| `C` | Switch between overhead and chase cameras |
| `M` | Mute / unmute audio |
| `Enter` | Continue after a win or restart after a loss |
| `Esc` | Quit the game |

## Technologies

- **Python** - main game language
- **Pygame** - window creation, input handling, 2D text/HUD, timing, and audio
- **PyOpenGL** - 3D rendering, perspective cameras, lighting, textures, and scene display
- **OpenGL** - graphics API used for the 3D world
- **Python standard libraries** - random maze generation, breadth-first route search, and generated sound effects

## Requirements

- Python 3
- Pygame
- PyOpenGL

Install the Python packages:

```bash
pip install pygame PyOpenGL
```

A system with a working OpenGL implementation is also required.

## Run the Game

From the repository root:

```bash
cd clock_in
python main.py
```

## Project Structure

```text
clock_in/
├── main.py                # Game logic, rendering, controls, and level data
├── README.md              # Project documentation
└── assets/
    └── audio/
        └── city_ambience.mp3
```

