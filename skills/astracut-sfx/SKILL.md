---
name: astracut-sfx
description: Use when a video edit needs sound effects (효과음, SFX, 클릭음, 우시, 팝, 알림음, 타이핑 소리, 전환음) found on the web, downloaded, chosen, levelled or placed on an AstraCut timeline. Recorded or library sounds only, never synthesized by code. Also says which sounds game channels and daily-life/vlog channels use in which situation (킬, 실패, 갑툭튀, 자막, 요리, 언박싱, 타임랩스). Covers research (YouTube breakdowns, articles), licences, the shared sfxdir and its library of downloaded sounds by role, picking by measurement, and aligning the peak to the exact frame with AstraCut CLI/MCP commands. Also background music (배경음악, BGM, 음악): real pieces found by mood and tempo and downloaded with their credit, never generated and never the editor's built-in tunes.
---

# AstraCut 효과음 찾기 · 내려받기 · 배치

**소리를 코드로 만들지 않는다.** numpy, ffmpeg `sine`/`anoisesrc`, 신시사이저 스크립트로 처음부터 만든 소리는 쓰지 않는다. 사람이 만들거나 녹음한 소리를 내려받아 쓴다. 받은 파일을 자르고, 페이드를 걸고, 빠르기와 크기를 바꾸는 것은 편집이라 괜찮다.

**배경음악도 가져온다.** 곡을 만들거나 편집기에 든 합성 배경음(Calm pad, Upbeat pulse, Lo-fi beat)을 쓰지 않는다. 찾기, 고르기, 깔기, 출처 적기는 [music.md](references/music.md)에 있다. 음악은 느낌을 정한 다음 장면의 초를 정하기 **전에** 고른다.

**게임 영상이나 일상·브이로그라면 먼저 [상황별 표](references/by-situation.md)를 본다.** 41개 상황마다 역할, 맞출 프레임, 빼야 할 때가 있다. SaaS·앱 영상은 아래 3절과 5절을 쓴다.

순서: 라이브러리에 맞는 소리가 있나 본다(3절) → 없으면 유튜브와 글에서 무엇을 쓰는지 보고 내려받는다(2절) → 재서 고른다 → 정점을 프레임에 맞춘다(4, 5절) → 완성본을 다시 잰다(6절).

## 1. 소리 폴더

| 순서 | 확인할 곳 | 값 |
| --- | --- | --- |
| 1 | 환경 변수 `ASTRACUT_SFXDIR` | 지정돼 있으면 그 폴더 |
| 2 | 이 스킬 폴더의 [sfxdir.path](sfxdir.path) | 한 줄에 절대 경로. 컴퓨터가 바뀌면 이 파일만 고친다 |

아래에서 `$SFX`는 이 폴더다(video-toolkit 저장소의 `sfxdir`). 두 곳에 모두 없으면 사용자에게 묻는다.

| 자리 | 내용 | 쓰는 때 |
| --- | --- | --- |
| `local/<사이트>/` | 내려받은 소리. Git에 올라가지 않는다 | **먼저 쓴다** |
| `skylight/` | 21개. **코드로 만든 합성음이다** | 완성본에 쓰지 않는다. 받은 소리가 없을 때 자리만 잡아 두는 용도이고, 도구가 `synthetic stand-in` 경고를 낸다 |

[library.json](library.json)은 받은 소리의 이름, 페이지, 해시, 측정값, 역할을 적은 목록이다. 소리 파일은 들어 있지 않다. 새 컴퓨터에서는 먼저 확인한다.

```bash
python -X utf8 scripts/soundlib.py fetch      # CC0 소리 43개를 고정된 주소에서 받고 해시를 확인한다
python -X utf8 scripts/soundlib.py check      # 남은 소리의 제목, 페이지, 저장할 자리를 알려 준다
```

## 2. 찾아서 내려받기

### 2.1 무엇을 쓰는지 먼저 본다

만들 영상과 같은 갈래의 소리 작업을 두세 개 본다. 유튜브 검색어: `SaaS motion graphics sound design`, `SFX breakdown explainer`, `UI sound effects pack`. 설명란에 검색어 목록이나 쓴 팩이 적혀 있다. 자막은 `yt-dlp --skip-download --write-auto-subs --sub-langs en-orig`로 읽는다. 팩의 데모 영상은 `soundlib.py measure`로 재서 음색과 크기의 기준으로만 쓴다. **유튜브 영상에서 소리를 떼어 쓰지 않는다.** 소리는 배포하는 페이지에서 받는다.

사이트에서 찾는 말: `whoosh` `swoosh` `sweep` `pop` `plop` `tick` `click` `button` `select` `typing` `chime` `impact` `riser` `rattle` `gears` `shutter`. 화면에 보이는 물건의 소리가 아니어도 된다. 마우스 클릭에 스위치나 볼펜, 두 물체가 만나는 순간에 책 덮는 소리를 쓴다.

### 2.2 받을 곳과 조건 (2026-12-23에 원문 확인)

| 곳 | 조건 | 받는 법 |
| --- | --- | --- |
| [Mixkit](https://mixkit.co/free-sound-effects/) | 상업 영상 포함 무료, 출처 표기 없어도 됨. 파일만 따로 나누어 주기, 도구·템플릿·원본 파일에 넣어 배포하기는 안 됨 | 로그인 없이 WAV. **스크립트로 한꺼번에 받는 것을 약관이 금지한다.** 들을 것을 정한 뒤 페이지의 내려받기 단추로 하나씩. 사람인지 묻는 화면이 뜨면 우회하지 않고 사용자에게 맡긴다 |
| GitHub의 CC0 묶음: [soundza/soundkit](https://github.com/soundza/soundkit)(영상용 225개, 사람이 만든 소리), [lavenderdotpet/CC0-Public-Domain-Sounds](https://github.com/lavenderdotpet/CC0-Public-Domain-Sounds)(Kenney, Ben Burnes의 폴리 등 4,351개) | CC0. 저장소에 넣어도 된다 | **스크립트로 받아도 된다.** 두 묶음을 파일별 해시와 함께 모은 [free-sfx-library](https://github.com/Robj1925/free-sfx-library)의 `CATALOG.csv`에서 이름으로 찾는다. 같은 곳의 `sfx-kit`과 `plinkfx`는 코드로 합성한 소리라 쓰지 않는다. `add`에 `--url`을 주면 `fetch`로 다시 받을 수 있다 |
| [BigSoundBank](https://bigsoundbank.com/) | CC0. 한 사람이 녹음한 실제 소리 | 봇의 접근을 막는다. 사용자가 Download를 직접 누른다 |
| [Kenney Interface Sounds](https://opengameart.org/content/interface-sounds), [UI SFX Set](https://opengameart.org/content/51-ui-sound-effects-buttons-switches-and-clicks) | CC0. 저장소에 넣어도 된다 | ZIP 하나. OGG는 WAV로 바꾼다. 이 사이트는 AI 도구의 접근을 막으므로 사용자가 받는다 |
| [Sonniss GDC 번들](https://sonniss.com/gameaudiogdc) | 상업 영상 무료, 표기 없어도 됨. 소리로 다시 배포 금지, AI 학습 금지([조건](https://sonniss.com/gdc-bundle-license/)) | 수 GB다. 받기 전에 크기와 디스크를 사용자에게 알린다 |
| [Pixabay](https://pixabay.com/sound-effects/) | 상업 영상 무료, 표기 없어도 됨. 파일만 따로 배포 금지([약관](https://pixabay.com/service/terms/)) | 하나씩. **대량·자동 복사 금지** |

- 조건은 바뀐다. 처음 쓰는 곳은 라이선스 원문을 열어 상업 사용, 표기, 재배포, 자동 내려받기를 확인한다. "No Copyright"라고만 적힌 유튜브 팩은 만든 사람과 조건이 분명하지 않으면 쓰지 않는다.
- 로그인, 결제, 이메일 입력이 필요하면 사용자에게 맡긴다.
- 프로젝트 폴더를 남에게 줄 때는 소리 파일을 빼고 `library.json`의 페이지를 알려 준다. 완성된 영상은 그대로 줘도 된다.

### 2.3 고르고 등록하기

1. **한 제작자의 한 시리즈로 맞춘다.** 우시는 우시끼리, UI음은 UI음끼리 같은 묶음에서 고른다. 질감이 섞이면 싸게 들린다. 사이트의 번호나 이름이 이어진 것이 대개 한 시리즈다.
2. **역할마다 후보 두세 개를 재서 비교한다.**

   ```bash
   python -X utf8 scripts/soundlib.py measure a.wav b.wav        # 어택, 끝, 타격 수, 음색 중심, 크기, 음이름
   python -X utf8 scripts/soundlib.py sheet cand.png a.wav b.wav  # 스펙트로그램을 나란히
   ```

3. SaaS와 앱 영상의 기준(SaaS용 팩 데모 `ref-39`를 잰 값): 팝과 클릭은 음색 중심 200–900 Hz, 20–70 ms 안에 사라진다. 히트는 150–210 Hz에 꼬리 0.5–0.7초. 밝고 날카로운 소리(중심 5 kHz 위)는 아주 작게만 깐다. 발소리와 환경음은 넣지 않는다.
4. **음이 있는 소리는 조를 맞춘다.** `measure`의 `tones`가 서로 어울리는 것만 함께 쓴다. 아래 표에서 울리는 소리는 모두 C와 G다. ±20센트 넘게 어긋난 것은 버린다.
5. `hits`가 2 이상이면 첫 타격(`onset`)에 맞춘다. 앞의 무음과 갑자기 끊긴 꼬리도 본다.
6. 등록한다. 역할 이름은 가장 나중에 등록한 소리를 가리킨다.

   ```bash
   python -X utf8 scripts/soundlib.py add 받은파일.wav glitch --title "Digital glitch break" --page "https://..." --license "Mixkit Sound Effects Free License"
   ```

듣지 못하는 환경이면 듣지 않았다고 사용자에게 말한다. 측정은 음색과 자리를 보장하지만 느낌은 사람이 들어야 안다.

## 3. 역할별 라이브러리

플랜(`"name"`)과 `film.py`(`sound`, `cue`)는 역할 이름이나 번호로 부른다. 정점과 끝(−20 dB)은 파일 처음부터의 시각이다.

| 역할 | 소리(Mixkit) | 정점 / 끝 | 음색 중심 · 음 | 쓰는 곳 |
| --- | --- | ---: | --- | --- |
| `airy` | 2605 Quick air woosh | 0.24 / 0.76 s | 598 Hz | 짧은 이동, 부드러운 물러남 |
| `whoosh` | 2632 Whoosh wind sweep | 0.43 / 0.65 s | 923 Hz | 카메라 푸시, 큰 카드의 이동 |
| `whoosh_v` | 2607 Fast air woosh | 0.47 / 0.57 s | 1194 Hz | 장면 전환. 정점 뒤가 급히 끝난다 |
| `whoosh_big` | 1469 Flying fast swoosh | 0.53 / 0.93 s | 1810 Hz | 색이나 막이 바뀌는 전환 |
| `truck` | 1471 Cinematic wind swoosh | 0.43 / 0.62 s | 429 Hz | 벽을 따라 옆으로 달림 |
| `swipe` | 168 Fast air sweep transition | 0.32 / 0.57 s | 512 Hz | 카드 하나가 빠르게 지나감 |
| `deep` | 2604 Deep air woosh | 0.45 / 1.87 s | 318 Hz | 가장 넓게 물러나는 카메라, 큰 물결. 꼬리가 길다 |
| `wind` | 1489 Air woosh | 0.71 / 1.08 s | 198 Hz | 느린 팬. 거의 들리지 않게 |
| `blade` `shutter` | 3115 Fast transitions swoosh | 0.11 / 0.20 s | 7402 Hz | 자르기, 칼날, 하드 컷. 밝고 짧다 |
| `rewind` | 1088 Tape rewind cinematic transition | 1.35 / 4.18 s | 401 Hz | 되감기. 0.5초만 잘라 쓴다 |
| `pop` | 2364 Hard pop click | 0.04 / 0.06 s | 723 Hz | 카드, 배지, 타일이 놓임 |
| `dull` | 3005 Explainer video pops whoosh light pop | 0.02 / 0.14 s | 636 Hz | 낮고 둥근 팝. 부드러운 시작, 눌림의 앞 |
| `bubble` | 2925 Soap bubble sound | 0.18 / 0.20 s | 1035 Hz · F6-37c | 두 번 톡톡. 표정, 장난스러운 등장 |
| `click` | 2582 Quick switch click | 0.00 / 0.08 s | 3541 Hz | 버튼 클릭. 순간 최대값이 높으니 다른 소리보다 3 dB 낮게 |
| `tap` `tick_down` | 2585 On or off light switch tap | 0.00 / 0.00 s | 2831 Hz | 잡기, 놓기, 카운터의 내림 |
| `gui` | 2573 Interface option select | 0.12 / 0.28 s | 1180 Hz · G6+3c | 선택 상자, 패널 열림 |
| `notify` `start` | 2574 Software interface start | 0.13 / 0.44 s | 589 Hz · G3+0c C4+4c C3-1c G4+3c | 보내기, 시작, 알림, 마지막 줄 |
| `tick_up` `pluck` | 3124 Modern technology select | 0.01 / 0.02 s | 1980 Hz | 키 찍기, 카운터의 오름, 항목 지나가기 |
| `key` | 2542 Hard single key press in a laptop | 0.11 / 0.15 s | 3683 Hz | 타이핑(큰 글쇠), 글자 하나를 바꿀 때 |
| `key2` | 2541 Single key press in a laptop | 0.12 / 0.15 s | 5614 Hz | 타이핑(작은 글쇠) |
| `confirm` | 2870 Correct answer tone | 0.02 / 0.21 s | 1372 Hz · C8+6c C6+5c C7+2c | 완료, 로고가 맞물림 |
| `bass` | 2299 Short bass hit | 0.08 / 0.45 s | 64 Hz | 클릭이나 컷 밑에 까는 낮은 한 방 |
| `impact` | 774 Space impact | 0.06 / 1.30 s | 162 Hz | 영상에서 가장 큰 한 순간 |

- 게임·일상용으로 등록한 43개(`punch` `boom` `fail` `scratch` `drumroll` `cash` `coin` `camera` `cheer` `levelup` `sparkle` `wrong` `ding` `riser` `scare` `glitch` `typing` `rain` …)는 [상황별 표](references/by-situation.md) 3절에 측정값과 함께 있다. 부르는 법은 같다.
- 아직 받은 소리가 없는 역할: `bloom` `draw` `crickets` `heartbeat` `clock`. 필요해지면 2절대로 하나 받아 등록한다.
- 정점이 0에 가까운 소리는 **클립 시작 = 맞출 프레임**, 정점이 뒤에 있는 소리(우시)는 **클립 시작 = 맞출 프레임 − 정점 시각**이다. 두 번 치는 소리(`gui` `notify` `bubble`)는 첫 타격을 맞춘다. `plan.py`와 `film.py`는 파일을 재서 이 계산을 한다.
- **크기는 파일마다 30 dB 넘게 다르다**(`key2` −39 dBFS, `bass` −5 dBFS). 라이브러리 소리는 도구가 같은 크기로 맞춘다: `vol` 1 = 가장 큰 0.1초가 −12 dBFS, 0.5 = −18, 0.25 = −24.

## 4. AstraCut에 놓기

MCP `edit`와 CLI `edit`는 같은 글을 쓴다. 한 줄이 한 동작이고 한꺼번에 적용된다([astracut-build](../astracut-build/SKILL.md) 2절). `python -X utf8 -c "import sys;sys.path.insert(0,r'<이 폴더>/scripts');import soundlib as s;print(s.find('punch'), s.level(s.find('punch')[0]))"`가 파일 경로, 같은 크기로 맞추는 배율, 첫 타격과 정점의 시각을 준다.

```text
fx = clip "$SFX/local/cc0/impact-punch-heavy-kenney.wav" 12.4-0.03 track=new volume=0.4      (정점 0.03초를 12.4초에)
set fx.track name="효과음" role=sfx
clip "$SFX/local/soundkit/vinyl-scratch.wav" 20.1 track=fx.track volume=0.3 fade_out=0.05
clip "$SFX/local/soundkit/snare-drumroll.wav" 30 1.6 track=fx.track volume=0.25               (앞 1.6초만)
set fx.track locked=true                                                                    (일부러 정한 크기를 지킨다)
mix gaming                                                                                  (잠근 트랙을 뺀 나머지를 채널 기준으로)
```

크기를 하나하나 정하지 않았다면 잠그지 말고 `mix gaming`이나 `mix daily`에 맡긴다. 효과음마다 가장 큰 순간을 기준 크기(게임 −20, 일상 −24 LUFS)로 똑같이 맞춘다. 딸깍처럼 짧고 뾰족한 소리는 목소리를 넘지 않게 더 작게 남는다. 그 뒤 펀치라인 하나만 `set ID volume=`으로 올린다.

예전 명령을 하나씩 쓰는 방법도 그대로 된다. 시간은 **초**, 프레임 f는 `f / fps`다. Git Bash에서 `/tracks` 같은 JSON 포인터는 경로로 바뀌므로 `MSYS_NO_PATHCONV=1`을 앞에 붙이거나 PowerShell을 쓴다.

```text
import "$SFX/local/mixkit/2582-quick-switch-click.wav"   → {"assets":[4]}
add-track audio                                                      → {"track":6}      (효과음 전용 트랙 하나)
add-clip 4 6 1.0                                                      → {"clip":7}       (자산 4를 트랙 6의 1.0초에)
trim-clip 7 0 0.06                                                    (IN DURATION: 어택 앞 무음이나 긴 꼬리를 잘라낸다)
get /tracks                                                           (트랙·클립의 배열 인덱스 확인; 포인터는 ID가 아니라 인덱스)
set /tracks/2/clips/0/volume 0.5                                      (배율; 1이 원음, 1보다 커도 된다)
set /tracks/2/clips/0/fade_out 0.05                                   (초. 클립 길이보다 짧아야 한다)
set /tracks/2/clips/0/speed 1.12                                      (빠르기. keep_pitch false면 음도 한 음 올라간다)
set /tracks/2/clips/0/keep_pitch false
```

- 같은 역할의 효과음은 **한 트랙에 시간순**으로 둔다. 겹치는 소리만 트랙을 늘린다. 배경음악은 별도 트랙([music.md](references/music.md)).
- 검증: `starcut.exe --project PROJECT --export out.mp4`로 내보낸 뒤 어택 위치를 잰다. 완성본 전체는 6절의 도구로 한 번에 잰다.

```powershell
# 출력에서 효과음 어택(10 % 문턱) 시각 읽기
ffmpeg -v error -i out.mp4 -vn -f s16le -ac 1 -ar 48000 - | python -X utf8 -c "import sys,numpy as np;x=np.frombuffer(sys.stdin.buffer.read(),np.int16)/32768.;w=480;r=np.array([np.sqrt((x[i:i+w]**2).mean()) for i in range(0,len(x)-w,w)]);t=r.max()*.1;print([round(i*.01,2) for i in range(1,len(r)) if r[i]>t and r[i-1]<=t])"
```

## 5. 배치 규칙

1. **주인공 동작에만.** 클릭, 카드 착지, 전환에 붙이고 레이어마다 복사하지 않는다(한꺼번에 오는 묶음에는 하나). 큰 소리는 샷마다 하나이고 나머지는 6 dB 이상 작게 둔다. 영상에서 가장 큰 순간 하나만 파일 3~5개를 겹쳐 만든다. 전체 밀도는 초당 0.4~0.8개면 된다. 타이핑은 글자마다가 아니라 단어 첫 글자마다 틱을 6f 이상 간격으로, 또는 베드 하나(sound.md 1·3·5·8절).
2. **접촉음은 접촉 프레임, 이동음은 최고 속도 프레임.** 클릭·팝·틱은 시각 변화가 처음 보이는 프레임에 어택, 우시·스와이프는 이동의 속도 정점에 소리의 정점. 전환음은 컷 2~6프레임 전에 시작해 컷에서 정점을 지난다.
3. **무음으로 먼저 본다.** 소리 없이도 컷의 역할이 읽혀야 한다. 소리는 강세를 더할 뿐 설명을 대신하지 않는다.
4. **음악 아래로.** 효과음 트랙은 보통 음악보다 작게(0.3~0.6), 대사가 있으면 대사 사이에만 두고 잔향은 다음 발화 전에 끝낸다.
5. 어떤 동작에 소리를 넣고 어떤 구간을 비울지, 레이어링과 음량은 [astracut-saas-motion의 sound.md](../astracut-saas-motion/references/sound.md)를 따른다. 샷 계획에서는 `plan.py`의 `"sfx"` 항목이 이 정렬 규칙(피크를 사건 프레임에)을 자동으로 적용한다.

## 6. 완성본 재기

```bash
python -X utf8 scripts/soundlib.py film out.mp4 PROJECT.starcut.json --png sound.png
```

소리마다 가장 큰 프레임과 크기, 전체 LUFS, 가장 날카로운 순간, 조용한 구간을 적는다. 볼 것:

- 소리의 정점이 사건 프레임 ±2f에 있나. 가까운 소리끼리 겹치면 큰 쪽의 값이 나온다.
- 우시 −19 ~ −27 dBFS(움직임이 클수록 크게), 작은 소리 −26 ~ −30, 타이핑 −32 ~ −34, 가장 큰 한 순간 −13 ~ −15.
- 순간 최대값 −3 dBFS 아래. 넘으면 대개 클릭이다. 클릭만 낮추고 밑에 `bass`나 `pop`을 둔다.
- 가장 큰 소리 앞 14–30f가 비었나. 우시의 앞부분이 새면 `cut`으로 자르고 `fin`을 준다.
- 음악 없는 영상은 −23 ~ −25 LUFS다.
