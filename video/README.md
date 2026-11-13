# Microcraft outro

The latest dark revision is under `output/dark/`. It has a thin black micro:bit
V2 board with open gold rings, tactile buttons and a red **S** matrix matching
the firmware, cold blue lighting, and an original D-minor electronic jingle.
The house is the original 140-block build, preserved in `original_house.json`.

The finished video thumbnail is [thumbnail/Microcraft_Thumbnail.jpg](thumbnail/Microcraft_Thumbnail.jpg).
It uses a gameplay frame and a background-removed yellow-accent micro:bit V2
product photograph from [InkSmith](https://www.inksmith.ca/products/micro-bit-v2-club-pack).
The image-editing prompts are saved beside the thumbnail. Large rendered videos,
Blender exports, and intermediate images stay in the ignored `output/` directory.

- `output/dark/Microcraft_Outro_with_sound.mp4`: revised finished outro.
- `output/dark/Microcraft_Outro_with_sound.blend`: editable scene with packed audio.
- `output/dark/Microcraft_Soundtrack.wav`: revised stereo soundtrack.
- `output/Microcraft_Recording_Dark_Outro.mp4`: supplied recording with the revised outro appended.

To rebuild the revision from the project directory:

```powershell
& 'C:\Program Files\Blender Foundation\Blender 4.1\blender.exe' --background --python video/build_outro.py
& 'C:\Program Files\Blender Foundation\Blender 4.1\blender.exe' --background --python video/add_sound.py -- --audio-only
& 'C:\Program Files\Blender Foundation\Blender 4.1\blender.exe' --background video/output/dark/Microcraft_Outro_with_sound.blend --render-anim
```

The generator reads the original house snapshot so later gameplay cannot change
the outro. `verify_outro.py -- --dark --with-sound` checks the rendered revision.
Earlier exports are kept separately as listed below.

Six-second landscape outro, 1920 × 1080, 24 fps, H.264 MP4.

- `output/Microcraft_Outro_with_sound.mp4`: finished video with original electronic sound effects and a closing chime.
- `output/Microcraft_Outro_with_sound.blend`: editable 3D scene with packed soundtrack.
- `output/Microcraft_Soundtrack.wav`: separate six-second stereo soundtrack, 48 kHz.

- `output/Microcraft_Outro_1080p.mp4`: finished video for your editor.
- `output/Microcraft_Outro.blend`: editable scene, animation, lights, camera, and packed font.
- `output/preview.png`: still from the finished composition.

The title assembles from voxels while the micro:bit rises and the saved house builds into a floating island. Light pulses travel along the tether. The final composition holds for the end of the clip.

The house geometry comes from the saved world at generation time. The Blender scene contains a complete copy of that geometry and does not need the server to run. The generator only reads world files; it does not change them.

For a silent render of the revised original-house scene, run from the project directory:

```powershell
& 'C:\Program Files\Blender Foundation\Blender 4.1\blender.exe' --background --python video/build_outro.py -- --render-video
```

In Blender, use the active camera and Render Animation to export again. The scene uses Eevee in Blender 4.1. The original exports remain silent. After rebuilding the picture, run `video/add_sound.py` with Blender's `--background --python` options to regenerate the soundtrack and the version with sound. The soundtrack is synthesized locally without external samples.
