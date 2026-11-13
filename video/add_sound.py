"""Create original procedural audio and mux it into the six-second outro."""
import bpy
import numpy as np
import wave
import sys
from pathlib import Path

OUT = Path(__file__).resolve().parent / 'output' / 'dark'
RATE = 48000
audio = np.zeros((RATE * 6, 2), dtype=np.float64)
rng = np.random.default_rng(27)

def add(start, signal, gain=1, pan=0):
    offset = round(start * RATE)
    length = min(len(signal), len(audio) - offset)
    audio[offset:offset+length, 0] += signal[:length] * gain * np.sqrt((1-pan)/2)
    audio[offset:offset+length, 1] += signal[:length] * gain * np.sqrt((1+pan)/2)

def tone(freq, duration, decay=4, shimmer=False):
    t = np.arange(round(duration*RATE))/RATE
    envelope = (1-np.exp(-t*180)) * np.exp(-t*decay)
    signal = np.sin(2*np.pi*freq*t)
    if shimmer:
        signal += .23*np.sin(2*np.pi*freq*2*t) + .10*np.sin(2*np.pi*freq*3*t)
    return signal * envelope * np.minimum(1, (duration-t)/.04)

# Low, restrained D-minor drone with a slow pulse as the board emerges.
t = np.arange(round(1.65*RATE))/RATE
sweep = np.sin(2*np.pi*(55*t + 18*t*t))
add(.08, sweep * np.sin(np.pi*t/1.65)**2, .10, -.15)
t = np.arange(round(5.75*RATE))/RATE
drone = (.6*np.sin(2*np.pi*73.416*t)+.24*np.sin(2*np.pi*110*t)+.14*np.sin(2*np.pi*146.832*t))
drone *= np.sin(np.pi*t/5.75)**2*(.78+.22*np.sin(2*np.pi*.45*t))
add(.08,drone,.13)

# Rounded voxel clicks, timed to the staggered title and house arrivals.
for i in range(10):
    t = np.arange(round(.105*RATE))/RATE
    click = (.55*np.sin(2*np.pi*(280+19*i)*t) + .06*rng.normal(size=len(t)))
    click *= (1-np.exp(-t*1500))*np.exp(-t*65)
    add(.58+i*.13, click, .07, -.45+.9*i/9)

# A gentle low impact as the assembled world settles.
t = np.arange(round(.45*RATE))/RATE
add(1.85, np.sin(2*np.pi*(65*t-20*t*t))*np.exp(-t*9)*(1-np.exp(-t*100)), .14)

# Small digital arpeggio follows the moving data along the tether.
for i, freq in enumerate([293.665, 261.626, 220.0, 146.832]):
    add(2.12+i*.23, tone(freq,1.05,3.8,True), .11, -.30+i*.20)

# A low D-minor closing bell, held in the dark instead of a bright major flourish.
for freq, pan in [(146.832,-.35),(174.614,0),(220,.35),(293.665,.1)]:
    chime = tone(freq,2.8,1.25,True)
    add(3.08,chime,.085,pan)
    add(3.42,chime,.022,-pan)

# Low-level stereo echoes; fade the ending cleanly to silence.
dry = audio.copy()
for delay, gain in [(0.23,.18),(.47,.10),(.71,.05)]:
    n = round(delay*RATE)
    audio[n:] += dry[:-n,::-1]*gain
audio[-round(.8*RATE):] *= np.linspace(1,0,round(.8*RATE))[:,None]
peak = float(np.max(np.abs(audio)))
audio *= .50/max(peak, .001)
pcm = (audio*32767).astype('<i2')
wav = OUT/'Microcraft_Soundtrack.wav'
with wave.open(str(wav),'wb') as f:
    f.setnchannels(2); f.setsampwidth(2); f.setframerate(RATE); f.writeframes(pcm.tobytes())
print('AUDIO_QA: 6 seconds, stereo 48000 Hz, peak',float(np.max(np.abs(audio))))

def output_settings(scene):
    scene.render.resolution_x=1920; scene.render.resolution_y=1080
    scene.render.resolution_percentage=100; scene.render.fps=24
    scene.frame_start=1; scene.frame_end=144
    scene.render.image_settings.file_format='FFMPEG'
    scene.render.ffmpeg.format='MPEG4'; scene.render.ffmpeg.codec='H264'
    scene.render.ffmpeg.constant_rate_factor='HIGH'
    scene.render.ffmpeg.audio_codec='AAC'; scene.render.ffmpeg.audio_bitrate=192
    scene.render.ffmpeg.audio_mixrate=RATE
    scene.render.filepath=str(OUT/'Microcraft_Outro_with_sound.mp4')

# Preserve the full editable 3D scene, with its soundtrack packed inside.
bpy.ops.wm.open_mainfile(filepath=str(OUT/'Microcraft_Outro.blend'))
scene=bpy.context.scene
scene.sequence_editor_create().sequences.new_sound('Original Microcraft sound design',str(wav),channel=1,frame_start=1)
output_settings(scene)
bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'Microcraft_Outro_with_sound.blend'))
if '--audio-only' in sys.argv:
    raise SystemExit(0)

# Encode the already rendered picture with audio without re-rendering geometry.
bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene
scene.view_settings.view_transform='Standard'
editor=scene.sequence_editor_create()
movie=editor.sequences.new_movie('Finished picture',str(OUT/'Microcraft_Outro_1080p.mp4'),channel=1,frame_start=1)
assert movie.frame_duration==144
editor.sequences.new_sound('Sound design',str(wav),channel=2,frame_start=1)
output_settings(scene)
bpy.ops.render.render(animation=True)
