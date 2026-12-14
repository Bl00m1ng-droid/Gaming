# Interactive 3D Shapes

This project is a set of five progressive Python and OpenGL exercises for exploring basic 3D graphics. View and interact with three wireframe models—a cube, a triangular pyramid, and a triangular prism—then build on them with movement, rotation, face colours, image textures, and colour tinting. Each question is a separate script, so you can run the stages independently.

## Exercises

| Script | What it demonstrates |
| --- | --- |
| `q1_display.py` | Displays and cycles through the cube, pyramid, and prism. |
| `q2_translate.py` | Adds horizontal/vertical movement and depth translation (zoom). |
| `q3_colour.py` | Adds face colours and toggleable automatic rotation. |
| `q4_texture.py` | Adds image textures to the models. |
| `q5_tint.py` | Combines face colours with textures for tinting/blending. |

## Controls

| Key | Action | Available in |
| --- | --- | --- |
| `Space` | Cycle through cube, pyramid, and prism | All exercises |
| `Up` / `Down` | Move the model up / down | Questions 2–5 |
| `Left` / `Right` | Move the model left / right | Questions 2–5 |
| `Z` | Move closer (zoom in) | Questions 2–5 |
| `Caps Lock` | Move farther away (zoom out) | Questions 2–5 |
| `R` | Toggle automatic rotation | Questions 3–5 |
| `C` | Toggle coloured faces | Questions 3–5 |
| `T` | Toggle image textures | Questions 4–5 |
| `B` | Enable colour-and-texture tinting | Question 5 |

Close the window to exit an exercise. The controls above reflect the keys handled by the scripts; the translation controls use the arrow keys.

## Technologies

- **Python 3** for the exercise scripts and application logic
- **Pygame** for the window, keyboard input, display, and loading texture images
- **PyOpenGL** (`OpenGL.GL` and `OpenGL.GLU`) for drawing 3D geometry, transformations, perspective projection, and texture mapping
- **OpenGL** for the 3D graphics context and rendering

## Requirements

Install Python 3 and the required packages:

```bash
pip install pygame PyOpenGL
```

A system with a working OpenGL implementation is required.

## Run an Exercise

From the repository root, enter the project directory and run the desired script:

```bash
cd ITGDA4-14-Project1-Midrand-Eduv13060965
python q1_display.py
```

Replace `q1_display.py` with `q2_translate.py`, `q3_colour.py`, `q4_texture.py`, or `q5_tint.py` to run another exercise. Run from this directory so the texture images used by Questions 4 and 5 (`grate.jpg`, `mud.jpg`, and `stonewall.jpg`) can be found.
