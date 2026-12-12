#!/usr/bin/env bash
# Material sintetic pentru testele locale, în data/test (ignorat de git).
#  - clip_artist_test.mp4: 1080 × 1920, 30 fps, 15 s, gradient cald cu grăunțe și o mișcare ușoară de mână.
#  - noapte_slowed_test.wav: 72 BPM, primul beat la 0,4 s, peste un acord care pornește de la 0.
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p data/test

ffmpeg -hide_banner -loglevel error -y \
  -f lavfi -i "gradients=s=1200x2040:r=30:d=15:c0=0x1d1430:c1=0x6b2f3a:c2=0xc9743a:c3=0x221a2e:n=4:speed=0.012" \
  -vf "crop=1080:1920:'60+28*sin(t*1.1)':'60+22*sin(t*0.83+1)',noise=alls=10:allf=t,eq=saturation=0.9" \
  -c:v libx264 -pix_fmt yuv420p -preset veryfast -crf 22 data/test/clip_artist_test.mp4

B=$(python3 -c 'print(60/72)')
ffmpeg -hide_banner -loglevel error -y -f lavfi -i \
  "aevalsrc='0.55*gte(t-0.4,0)*sin(2*PI*52*mod(t-0.4,$B))*exp(-9*mod(t-0.4,$B))+0.05*(sin(2*PI*220*t)+sin(2*PI*261.63*t)+sin(2*PI*329.63*t))':s=44100:d=15" \
  -af "aecho=0.8:0.7:120:0.35" -ac 2 data/test/noapte_slowed_test.wav

# „originalul” pentru șablonul Înainte / după: aceleași note, mai repede (88 BPM), fără ecou
O=$(python3 -c 'print(60/88)')
ffmpeg -hide_banner -loglevel error -y -f lavfi -i \
  "aevalsrc='0.55*sin(2*PI*64*mod(t,$O))*exp(-11*mod(t,$O))+0.05*(sin(2*PI*262*t)+sin(2*PI*311.13*t)+sin(2*PI*392*t))':s=44100:d=5" \
  -ac 2 data/test/original_test.wav

ls -la data/test
