"""README video: python tools/make_video.py [ru|en ...]. Plays build/demo-<lang> frames recorded by tests/demo.lua in mGBA -> docs/media/demo-<lang>.mp4 and demo.gif.
Needs a built ROM, mGBA and: pip install imageio-ffmpeg. Add --keep to reuse frames recorded earlier."""
import os, subprocess, sys
from pathlib import Path
import imageio_ffmpeg
R = Path(__file__).resolve().parent.parent; FF = imageio_ffmpeg.get_ffmpeg_exe(); FPS = '16777216/280896'      # the exact GBA frame rate
GIF = [('nupogodi', 60, 420), ('ehockey', 60, 300), ('krybolov', 60, 300), ('auslalom', 440, 240), ('taynyoke', 60, 300)]      # scene, first frame, length
(R/'docs/media').mkdir(parents=True, exist_ok=True)
for lang in [a for a in sys.argv[1:] if a in ('ru', 'en')] or ['ru', 'en']:
    d = R/f'build/demo-{lang}'
    if '--keep' not in sys.argv:
        subprocess.run(['pwsh', '-NoProfile', '-File', str(R/'tests/run-e2e.ps1'), '-Script', 'demo.lua', '-Name', d.name], env={**os.environ, 'DEMO_LANG': '01'[lang == 'en']}, check=True)
    at = {w[1]: int(w[0]) for w in map(str.split, (d/'e2e.log').read_text().splitlines()) if w[0].isdigit()}
    src = ['-y', '-v', 'error', '-framerate', FPS, '-i', str(d/'f%05d.png')]; out = R/f'docs/media/demo-{lang}'
    subprocess.run([FF, *src, '-f', 's8', '-ar', '32768', '-ac', '1', '-i', str(d/'audio.pcm'), '-vf', 'scale=960:640:flags=neighbor,fps=60', '-c:v', 'libx264', '-crf', '20', '-preset', 'slow',
                    '-pix_fmt', 'yuv420p', '-af', 'highpass=f=20,volume=0.35', '-c:a', 'aac', '-b:a', '128k', '-ar', '48000', '-shortest', '-movflags', '+faststart', f'{out}.mp4'], check=True)
    if lang == 'en': continue                                       # the games look the same in every language
    cut = '+'.join(f'between(n,{at[s]+a},{at[s]+a+n})' for s, a, n in GIF)
    subprocess.run([FF, *src, '-vf', f"select='{cut}',setpts=N/({FPS})/TB,fps=15,scale=480:320:flags=neighbor,split[a][b];[a]palettegen=max_colors=128:stats_mode=diff[p];[b][p]paletteuse=dither=none:diff_mode=rectangle", str(R/'docs/media/demo.gif')], check=True)
for f in sorted((R/'docs/media').glob('demo*')): print(f.name, f.stat().st_size//1024, 'KB')
