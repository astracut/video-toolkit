# 키프레임 · 곡선 · 그룹 · 마커 · 내보내기 (2D 모션 메커닉)

`live-7e82c83ebe8c` 빌드, 1280x720 60 fps에서 내보낸 프레임을 numpy로 잰 값과 실제 명령 출력만 적었다. 시험 그림은 투명 1280x720 PNG 가운데의 100x100 흰 사각형(scale 1 = 100 px), 임계값 128이다.
`$EXE`는 스테이징된 실행 파일 `%LOCALAPPDATA%\AstraCut\MCP\bin\live-<sha>\starcut.exe`다(Git Bash: `EXE="$LOCALAPPDATA/AstraCut/MCP/bin/live-<sha>/starcut.exe"`).
무엇을 언제 어떤 곡선으로 움직일지는 `astracut-saas-motion` 스킬이 정한다. 여기는 만드는 방법만 있다.
카메라·`/motion`(layer camera, rig)·원근 시차는 depth-camera.md, 텍스트 스타일은 text.md, MCP 세션과 revision은 mcp.md 참고.

## 핵심 요약 (자주 틀리는 것)

1. `key`의 TIME은 타임라인 초다. 저장되는 `time`은 클립 기준(TIME − 클립 start)이다. JSON으로 직접 쓰는 `time`도 클립 기준이다.
2. +y는 아래, `rotate_z` +는 시계 방향이다. 위치 1.0 = 캔버스 절반(x 640 px, y 360 px).
3. 이미지는 scale 1에서 캔버스 안에 contain으로 맞춰진다. 클립 피벗 ±0.5는 맞춰진 PNG 전체의 가장자리다. 카드 PNG는 딱 맞게 자른다.
4. 곡선은 구간 **시작** 키에 건다. 마지막 키의 곡선은 아무 일도 안 한다. 곡선은 키 객체에 붙으므로 그 키에서 시작하는 모든 채널이 같은 곡선을 탄다.
5. JSON 키프레임에서 `channels`를 빼면 31(scale·회전·x·y·opacity)이다. `position_z`, `pitch`, `yaw`, `anchor_*`, `stretch_*`는 오류 없이 무시된다.
6. hold/step 보간은 없다. 점프 1/fps 전에 이전 값으로 키를 하나 더 건다.
7. 트림 먼저, 키 나중. `trim-clip`은 키를 지우고 새로 넣어서 키 인덱스 K가 바뀐다.
8. 그룹 안 자식에는 `key`가 안 된다(`No such text`). `/compounds/i/contents/...` 포인터로 쓴다. `group` 뒤에는 멤버가 부모 클립 하나로 바뀌어 기존 `/tracks/T/clips/c` 포인터가 안 맞는다(§8).
9. `script` 줄에서는 큰따옴표가 지워진다. JSON 객체를 못 넣고, 숫자 배열은 공백 없이 쓴다. 한 줄이라도 실패하면 아무것도 저장 안 된다. `import`의 상대 파일 이름은 프로젝트 폴더가 아니라 **현재 폴더** 기준이다.
10. `--export`에 `--transparent` 없이 `.webm`/`.gif`/`.mov`를 주면 확장자만 그렇고 H.264 MP4다(진짜 GIF는 `cli P export out.gif gif`). 출력 파일이 이미 있으면 `Output already exists`로 실패한다.

## 0. 실행 경로

| 경로 | 형태 | JSON 객체 값 | 비고 |
|---|---|---|---|
| MCP `project_cli` (주 경로) | `["key","5","0","x","-0.5"]` | 됨. 값을 문자열 하나로 넘기고 따옴표가 유지된다 | 편집 배치마다 `revision` 필요. `script`, `export` 없음(mcp.md) |
| headless argv | `MSYS_NO_PATHCONV=1 "$EXE" cli P key 5 0 x -0.5` | 됨. 작은따옴표로 감싼다 | `MSYS_NO_PATHCONV=1`이 없으면 Git Bash가 `/tracks/0`을 Windows 경로로 바꾼다. `[..]` 값도 작은따옴표로 감싼다(bash glob) |
| script 파일 | `"$EXE" cli P script steps.txt` | 안 됨(§11) | 한 번만 저장. 원자적. 상대 파일 이름은 현재 폴더 기준 |
| 파일 직접 편집 | python `json.load`/`json.dump` | 됨(§3) | 로드할 때 검증된다 |

```bash
export MSYS_NO_PATHCONV=1
"$EXE" cli P.starcut.json new 1280 720 60            # 트랙 id 1(Video), 2(Audio)
"$EXE" cli P.starcut.json script steps.txt
"$EXE" --project P.starcut.json --export out.mp4
ffmpeg -v error -i out.mp4 -vf "select=eq(n\,N)" -fps_mode passthrough -frames:v 1 fN.png   # 프레임 N 추출
```

- ID는 순서대로 나온다: `new` 뒤 `import a b` → `{"assets":[3,4]}`, `add-clip 3 1 0` → `{"clip":5}`, `add-clip 4 new 0` → clip 7(새 트랙 id 6). 그래도 출력으로 확인한다.
- `add-clip`의 두 번째 인자는 트랙 **id**다(인덱스 아님). `new` 트랙은 `/tracks/0`(맨 위, 위에 그려짐)에 들어가고 메인 트랙은 `/tracks/1`로 밀린다.
- `key`·`unkey`는 클립/텍스트 **ID**를 받는다. `set`은 **인덱스** 포인터(`/tracks/T/clips/c`, `/overlays/N`)를 받는다. 이 파일에서 T = 트랙 인덱스, c = 그 트랙 안 클립 인덱스, N = 텍스트 인덱스, K = 키 배열 인덱스다.
- `key`·`unkey` 결과 `{"keys":N}`의 N은 그 레이어의 키 개수다.
- 이미지 클립 기본 길이는 5초다. `trim-clip CLIP IN DURATION`으로 줄인다(§7).

## 1. 좌표계

| 항목 | 값 | 측정 |
|---|---|---|
| 원점 | 캔버스 중앙. x=0, y=0이면 그림 중심이 (640,360) | f0 중심 (640.0, 360.0) |
| x | 1.0 = 캔버스 폭의 절반(640 px), + 오른쪽 | x 0→0.5: 중심 640→800→960 (f0/f30/f60) |
| y | 1.0 = 캔버스 높이의 절반(360 px), **+ 아래** | y 0.25 → cy 450. y −0.9333 → cy 23.5 |
| rotate_z | 도, **+ = 화면에서 시계 방향** | (840,360)의 사각형 +90 → (640,560) |
| 이미지 맞춤 | scale 1 = 캔버스 안에 contain | 64x64 PNG → 720x720, 200x100 → 1280x640 |
| 원래 픽셀 크기 | scale = 1/fit, fit = min(1280/w, 720/h) | 400x240 카드: fit 3 → `scale 0.333333` → 400x240 |
| 텍스트 x/y | 클립과 같은 단위 | x 0.5 → +320 px, y 0.5 → +180 px |
| 피벗(클립) | 그림 폭·높이의 비율. 그림 중심 0, ±0.5 = 맞춰진 PNG 전체의 가장자리 | §2 |
| 피벗(텍스트) | 프로젝트 px | `anchor_x 100` + 회전 90 → 중심 약 (+100, −100) |

## 2. `key` 명령

```
key CLIP|TEXT TIME PROPERTY [VALUE]
```

- script `key 5 0 x -0.5` = MCP `["key","5","0","x","-0.5"]` = argv `"$EXE" cli P key 5 0 x -0.5`.
- VALUE를 빼면 지금 값으로 키를 건다.
- 같은 TIME에 다른 속성을 키 하면 한 키 객체로 합쳐진다: `key 3 0 x 0` + `key 3 0 y 0` → `{"channels":12,...}` 하나.
- 채널마다 따로 보간된다. 키가 없는 채널은 같은 채널의 다른 키 값을, 그것도 없으면 클립 기본 필드 값을 쓴다.
- 키 범위 밖은 첫 값·끝 값을 유지한다. y를 1 s와 2 s에만 키 하면 1 s 전까지 첫 값이다(cy 360이 f60까지, f90에 450).

| 속성 (별칭) | JSON 필드 | bit | 단위 · 부호 · 범위 | 측정 (키 0 s→1 s, f0/f30/f60) |
|---|---|---|---|---|
| `scale` | `scale` | 1 | 배수 0.01..100. 그림 중심 기준(피벗 무시) | 1→2: 100→150→200 px. 텍스트 높이 128→256 |
| `rotate_z` (`rotation`, `rotate`) | `rotation` | 2 | 도, + 시계 방향, 유한값 | 0→90: (840,360)→(781.5,501.5)→(640,560) |
| `x` (`position_x`) | `position_x` | 4 | 캔버스 절반, ±10000 | §1 |
| `y` (`position_y`) | `position_y` | 8 | 캔버스 절반, + 아래, ±10000 | §1 |
| `opacity` | `opacity` | 16 | 0..1 | 1→0: 평균 밝기 255→129→0 (클립·텍스트) |
| `rotate_x` (`pitch`) | `pitch` | 32 | 도, + = 위 가장자리가 다가옴. 유한값(95 허용) | 0→60: 높이 100→87→50 (cos). 윗줄 102 px, 아랫줄 98 px |
| `rotate_y` (`yaw`) | `yaw` | 64 | 도, + = 오른쪽 가장자리가 다가옴 | 0→60: 폭 100→87→50. 오른쪽 열 102 px, 왼쪽 98 px |
| `pivot_x` (`anchor_x`) | `anchor_x` | 128 | 클립: 그림 폭 비율. 텍스트: px | 회전 90 + pivot_x 0→0.1: 중심 (640,360)→(704,296)→(768,232) |
| `pivot_y` (`anchor_y`) | `anchor_y` | 256 | 클립: 그림 높이 비율. 텍스트: px | 회전 90 + pivot_y 0→0.1: (640,360)→(676,396)→(712,432) |
| `width` (`stretch_x`) | `stretch_x` | 512 | scale 위에 곱하는 배수 | 1→2: 폭 100→150→200, 높이 100. 텍스트 1→3: 17→51 px |
| `height` (`stretch_y`) | `stretch_y` | 1024 | 같음 | 1→0.5: 높이 100→74→50 |
| `z` (`position_z`) | `position_z` | 2048 | −4..4. 크기와 중심 오프셋 ×4.5/(4.5−z). + = 가까움 | x 0.25, z 0→0.5→1: 100→112→129 px, cx 800→820→845.5. z −1: 82 px, cx 771. 텍스트 z 1: 128→164 |

- 틀린 속성: `unknown property wobble: scale x y z rotate_x rotate_y rotate_z opacity pivot_x pivot_y width height`.
- 고정값은 JSON 필드 이름으로 `set` 한다: `set /tracks/0/clips/0/anchor_x 0.5`. `pivot_x`는 필드 이름이 아니라 ``unknown field `pivot_x` ``로 실패한다(depth-camera.md).
- 범위 밖이면 클램프가 아니라 `AstraCut: Invalid clip <클립 ID>`다(z 4.01, scale −1, opacity 2). z 4는 통과한다.
- z 배율은 쌍곡선이라 z를 선형으로 키 해도 크기는 선형이 아니다(z 0→1: 100/106/112/129 px at 0/25/50/100 %). 목표 배율 s의 z = `4.5·(1 − 1/s)`. z +2 → 1.8배. 카메라와 layer camera 시차는 depth-camera.md.
- 텍스트에서 측정한 키: x, y, scale, rotate_z, opacity, width, z, rotate_x, pivot_x. 텍스트 시작 기준으로 저장된다(시작 1 s 텍스트에 `key 3 1.5 x` → time 0.5). 시작 전 TIME은 0이 된다.

### 피벗과 경첩(hinge)

- scale은 피벗과 상관없이 그림 중심 기준이다(`anchor_x 0.1`이어도 중심 640 유지). 피벗은 회전(`rotate_z`, `rotate_x`, `rotate_y`)의 중심이다. width/height(stretch)에 피벗이 작용하는지는 측정 안 됐다.
- 카드를 한 가장자리 축으로 돌리려면 피벗을 그 가장자리에 둔다.
  - 딱 맞게 자른 400x240 카드(`scale 0.333333`): `set /tracks/0/clips/0/anchor_x 0.5`, `key C 0 rotate_y 0`, `key C 1 rotate_y 60` → 오른쪽 가장자리 x 839 고정, 왼쪽 440→700. 투영 폭은 200이 아니라 140이다(먼 쪽이 원근으로 줄어든다).
  - 전체 캔버스 PNG 속 100 px 사각형: 가장자리 = 50/1280 → `anchor_x 0.0390625` + rotate_y 0→60 → 오른쪽 가장자리 x 689 고정, 왼쪽 590→605→642. `anchor_y 0.0694444`(=50/720) + rotate_x → 아래 가장자리 y 409 고정.

### unkey

`unkey CLIP TIME PROP`은 그 키에서 그 채널만 뺀다. 채널이 하나도 안 남은 키는 지워진다. 어떤 채널의 마지막 키가 빠지면 그때 보이던 값이 기본 필드에 써진다(y 키 0.2를 `unkey 4 1 y` → `position_y` = 0.2).

## 3. TransformKeyframe JSON

| 대상 | 포인터 |
|---|---|
| 클립 | `/tracks/T/clips/c/keyframes` |
| 텍스트 | `/overlays/N/keyframes` |
| 그룹 안 클립 | `/compounds/i/contents/tracks/T/clips/c/keyframes` |

```json
{"time":0.0,"scale":1,"rotation":0,"position_x":0,"position_y":0,"opacity":1,
 "position_z":0,"pitch":0,"yaw":0,"anchor_x":0,"anchor_y":0,"stretch_x":1,"stretch_y":1,
 "channels":4,"curve":[0.16,1,0.3,1]}
```

- 필수: `time scale rotation position_x position_y opacity`. 모르는 필드는 거부된다.
- `time`은 클립 기준이고 배열 안에서 엄격히 증가해야 한다. 시작 1 s 클립에 time 0, 0.5 키 → 타임라인 1.0~1.5 s에 움직인다(f60 cx 640, f75 800, f90 960).
- `channels`는 위 표의 bit 합이다. 빼면 **31**. 자주 쓰는 값: 12 = x+y, 5 = scale+x, 96 = pitch+yaw, 2048 = z, 31 = 기본 5채널.
- bit가 꺼진 필드 값은 쓰이지 않는다. z 0→1 키를 `channels` 없이 넣으면 모든 프레임 100 px, `"channels":2048`이면 100→112→128. `"channels":96` + pitch 60 → 높이 100→87→50.

배열 전체 쓰기 (z 0→1, 1초):

```json
["set","/tracks/0/clips/0/keyframes","[{\"time\":0,\"scale\":1,\"rotation\":0,\"position_x\":0,\"position_y\":0,\"opacity\":1,\"position_z\":0,\"channels\":2048},{\"time\":1,\"scale\":1,\"rotation\":0,\"position_x\":0,\"position_y\":0,\"opacity\":1,\"position_z\":1,\"channels\":2048}]"]
```

```bash
MSYS_NO_PATHCONV=1 "$EXE" cli P set /tracks/0/clips/0/keyframes '[{"time":0,"scale":1,"rotation":0,"position_x":0,"position_y":0,"opacity":1,"position_z":0,"channels":2048},{"time":1,"scale":1,"rotation":0,"position_x":0,"position_y":0,"opacity":1,"position_z":1,"channels":2048}]'
```

| 경우 | 결과 |
|---|---|
| 모르는 필드 `ease` | ``that value does not fit there: unknown field `ease`, expected one of `time`, `scale`, ... `stretch_y` `` |
| 필드 빠짐 | ``that value does not fit there: missing field `opacity` `` |
| curve 길이 3 | `invalid length 3, expected an array of length 4` |
| 시간 역순(1 다음 0.5) | `AstraCut: Invalid clip 4` |
| time 9 (5초 클립) | 통과. 5.0으로 저장(프레임 스냅 + 길이로 클램프) |
| scale 0.01..100, z ±4, opacity 0..1 밖 | `AstraCut: Invalid clip <ID>` |

- `cli set`은 이유 없이 `Invalid clip N`만 준다. 파일에 직접 쓴 나쁜 값은 로드할 때 진짜 이유가 나온다: `cli P info` → `AstraCut: Invalid project data: Invalid clip 4: Keyframe position Z must be finite and between -4 and 4` (rc 1). 원인 찾기에 쓴다.
- script 줄에는 키프레임 JSON 객체를 못 넣는다. script 안에서는 `key` 줄로 키를 만들고 `set .../keyframes/K/curve [..]`로 곡선을 건다. 필드 이름 없이 값만 순서대로 쓰는 serde 배열 형식(따옴표가 없어 script에서도 남는다)이 키프레임에 통하는지는 확인 안 됐다.
- 파일 직접 편집(확인됨). GUI가 MCP로 열려 있으면 에디터가 다시 읽고 revision이 바뀐다(mcp.md).

```python
# python -X utf8 edit.py P.starcut.json   -> 그다음 "$EXE" --project P.starcut.json --export out.mp4
import json, sys
p = sys.argv[1]
with open(p, encoding="utf-8") as f:
    d = json.load(f)
c = d["tracks"][0]["clips"][0]
c["position_x"] = 0.25                      # bit 4가 없으므로 기본 필드 값이 쓰인다
base = {"scale": 1, "rotation": 0, "position_x": 0, "position_y": 0, "opacity": 1, "channels": 2048}
c["keyframes"] = [dict(base, time=0, position_z=0, curve=[0.16, 1, 0.3, 1]),
                  dict(base, time=1, position_z=1)]
with open(p, "w", encoding="utf-8") as f:
    json.dump(d, f)
```

측정: 100 px(f0), 122 px(f15, z 0.825로 감속), 129 px(f60). `cli P get /tracks/0/clips/0/keyframes`로 다시 읽힌다.

## 4. 시간 규칙: 클립 기준 시간, 프레임 스냅

- `key TIME`의 TIME은 타임라인 초. 저장 `time` = TIME − start, [0, duration]으로 클램프. 0.5 s에 시작한 클립에 `key 4 0.5 x 0` → time 0.0.
- 저장 시간은 프로젝트 프레임 격자로 스냅된다: 60 fps에서 0.98 → 0.98333, 0.505 → 0.5. JSON `set .../keyframes/K/time 0.97` → 0.96667.
- `set /fps 30` 뒤 기존 0.98333 키가 1.0이 됐다. fps를 먼저 정하고 키를 건다.
- 명령의 시간은 n/fps를 소수 6자리로 쓰면 된다(59/60 = `0.983333`). `add-clip`과 `key`가 프레임에 맞춘다.
- **파일을 직접 쓸 때는 반올림하지 않는다.** 946/60을 15.766667로 적으면 그 클립은 자기 첫 프레임에 아직 없어서 빈 프레임이 하나 생긴다. `n / fps`를 그대로 쓰고, 길이는 `끝 − 시작`으로 구해 `시작 + 길이`가 끝을 넘으면 한 단계 작은 double로 내린다.
- 한 트랙의 두 클립은 반올림만큼도 겹치면 안 되고, 키는 클립의 끝을 넘으면 안 된다. 세 가지를 한 번에 본다: `python -X utf8 ../astracut-saas-motion/scripts/timecheck.py P.starcut.json`.
- 내보낸 프레임 n은 정확히 n/fps 시점이다(선형 0→1 키: f58 = 0.966, f59 = 0.984).

## 5. 곡선 `curve` = CSS cubic-bezier `[x1,y1,x2,y2]`, 구간 시작 키에

- **어떤 곡선을 쓸지 모르면 비운다.** `anim`에 `ease`가 없으면 편집기가 움직임에 맞는 것을 고른다([edit.md](edit.md) §3.2). 이름과 값은 `help eases`.
- 키 k의 곡선이 구간 k→k+1을 만든다. 마지막 키의 곡선은 효과가 없다(선형 0.250/0.500/0.750으로 측정).
- y1, y2는 0..1 밖도 허용된다(오버슈트, 예비 동작).
- 곡선은 키 객체에 붙는다. 그 키에서 시작하는 **모든** 채널이 같은 곡선을 탄다. `channels` 5(scale+x) + `[0.16,1,0.3,1]` → 25 % 지점에 x 진행 0.825, scale(1→2)도 1.82.
- 채널마다 다른 곡선이 필요하면 키를 1프레임 이상 띄워 서로 다른 키 객체로 만든다.
- K는 키 배열 위치(0부터, 시간순)다. 키를 다 넣고 트림도 끝낸 뒤 `get /tracks/T/clips/c/keyframes`로 순서를 보고 곡선을 건다.

| 경로 | 명령 |
|---|---|
| MCP | `["set","/tracks/0/clips/0/keyframes/0/curve","[0.16,1,0.3,1]"]` |
| argv | `MSYS_NO_PATHCONV=1 "$EXE" cli P set /tracks/0/clips/0/keyframes/0/curve '[0.16,1,0.3,1]'` (따옴표 없으면 bash가 `1` 같은 파일 이름으로 바꿀 수 있다) |
| script | `set /tracks/0/clips/0/keyframes/0/curve [0.16,1,0.3,1]` (공백 없이) |
| 텍스트 | `set /overlays/N/keyframes/K/curve [0.65,0,0.35,1]` |

### 측정 진행률 (x 0→0.5, 1.000 s, 60 fps, f15/f30/f45 = p25/p50/p75)

| 용도 | curve | p25 | p50 | p75 | 극값 (60프레임 중) |
|---|---|---|---|---|---|
| 선형 | 없음 | 0.250 | 0.500 | 0.750 | – |
| **강한 ease-out** (빠른 출발, 긴 착지). GUI "Slow down" | **`[0.16,1,0.3,1]`** | 0.825 | 0.972 | 0.997 | f48부터 1.000 |
| 부드러운 ease-out | `[0.2,0.8,0.2,1]` | 0.767 | 0.947 | 0.991 | – |
| 표준 ease-out. GUI "Ease out" | `[0,0,0.58,1]` | 0.378 | 0.684 | 0.906 | – |
| **강한 ease-in-out** | **`[0.65,0,0.35,1]`** | 0.072 | 0.500 | 0.928 | – |
| CSS ease-in-out. GUI "Ease in-out" | `[0.42,0,0.58,1]` | 0.128 | 0.500 | 0.872 | – |
| ease-in. GUI "Ease in" | `[0.42,0,1,1]` | 0.094 | 0.316 | 0.622 | – |
| 가속. GUI "Speed up" | `[0.7,0,0.84,0]` | 0.003 | 0.028 | 0.175 | – |
| **오버슈트 후 안착 ~5 %** | **`[0.3,1.4,0.5,1]`** | 0.825 | 1.050 | 1.028 | 최대 1.053 @f32 |
| 오버슈트 ~3 % | `[0.25,1.3,0.4,1]` | 0.859 | 1.028 | 1.016 | 최대 1.031 @f33 |
| 오버슈트 ~10 %. GUI "Overshoot" | `[0.34,1.56,0.64,1]` | 0.816 | 1.087 | 1.059 | – |
| **예비 동작** (~6 % 뒤로 갔다가 빠른 ease-out) | **`[0.5,-0.35,0.3,1]`** | -0.013 | 0.572 | 0.925 | 최소 -0.058 @f8~9 |
| back in-out (예비 + 오버슈트) | `[0.68,-0.55,0.27,1.55]` | -0.083 | 0.597 | 1.087 | 최소 -0.094 @f12, 최대 1.094 @f47 |
| GUI "Anticipate" (ease-in-back, 급정지) | `[0.36,0,0.66,-0.56]` | -0.059 | -0.087 | 0.184 | – |
| hold / step | 1프레임 간격 키 두 개(§6) | 0 | 0 | 0 | f59까지 0, f60에 1.0 |

- 측정값은 CSS cubic-bezier 계산값과 ±0.002 안에서 맞는다. 다른 제어점은 CSS bezier 계산기로 미리 계산하면 된다.
- 곡선 하나의 오버슈트는 혹 하나다(진동 없이 1로 돌아옴). 두 번째 튐이 필요하면 키와 곡선을 하나 더 넣는다.
- 극값 프레임은 스냅된 프레임 기준이다. 예비 동작의 최소는 f8(-0.0573)과 f9(-0.0579)가 픽셀상 같다.

## 6. hold 키 (계단 점프)

변환 키에는 hold/step 모드가 없다(JSON 필드 없음). 점프 직전 1/fps에 이전 값을 한 번 더 키 한다.

```
key C 0 x 0
key C 0.983333 x 0
key C 1 x 0.5
```

- MCP: `["key","C","0","x","0"]`, `["key","C","0.983333","x","0"]`, `["key","C","1","x","0.5"]`.
- 측정: f58·f59 cx 640, f60 cx 960. 정확히 1/fps를 쓴다(시간은 프레임으로 스냅된다).
- 회전 점프 예(§12 예제): `key 7 1 rotate_z 0`, `key 7 1.483333 rotate_z 0`, `key 7 1.5 rotate_z 45` → f89는 안 돌아감(108x108, 그룹 scale 때문에 100보다 크다), f90에 45° 회전(bbox 150).

## 7. 트림 후 키

- `trim-clip CLIP IN DURATION`으로 짧게 자르면 새 끝 뒤 키가 지워지고 끝에 보간된 키가 생긴다. 시작점에 키가 없으면 키가 하나 더 생긴다.
  - x 0@0, 0.5@1, 0.2@3 → `trim-clip 4 0 2` → 끝 키 x 0.35@2.0.
  - x 0@0.9833, 0.2@3 → `trim-clip 4 0 2` → x 0@0, 0@0.9833, 0.10083@2.0. 화면은 같지만 키 인덱스 K가 밀린다.
- 그래서 순서는 `trim-clip` → `key` → `curve`다.
- 텍스트에 `set /overlays/0/duration 4`를 해도 키 시간은 그대로다. 길이를 바꾼 뒤 키를 다시 건다.

## 8. 그룹 (컴파운드 클립)

준비: 흰 클립 5(메인 트랙, 0 s 시작, x −0.3), 빨강 클립 7(새 트랙 id 6, 0.5 s 시작, x 0.3). 마지막 멤버는 2.5 s에 끝난다.

```
group 5 7 name="두 상자" -> {"group":9}      # 이름을 꼭 넣는다. 옛 빌드: edit.md §3.1
key 9 0 x 0
key 9 1 x 0.25
key 9 1 scale 0.5
move-group 9 0.5     -> {"clips":[9],"filters":[],"texts":[]}
```

- `group A B ...`는 부모 클립(9)과 `Video` 에셋 8(이름을 안 주면 "Group 1")을 만든다. 부모는 맨 위 멤버의 트랙(id 6 = `/tracks/0`)에 놓이고 메인 트랙 1은 비어 있다. `/tracks/1/clips/0` 같은 기존 포인터는 더 이상 안 맞는다. `info`로 다시 확인한다(mcp.md 실험에서는 새 "Groups" 트랙이 생겼다).
- 부모는 첫 멤버 시작부터 마지막 멤버 끝까지다(여기 0~2.5 s).
- 부모에는 보통 `key` 명령으로 키를 건다. 부모 변환은 합성된 결과에 캔버스 중심 기준으로 걸린다. t=1(x 0.25, scale 0.5): 흰색 cx 704 = 640 − 192·0.5 + 160, 빨강 cx 896, 50 px.
- 자식은 같은 ID로 `/compounds/i/contents/tracks/T/clips/c`에 있다. `start`는 그룹 시작 기준이다. contents의 트랙 순서는 그룹 전 최상위 트랙 순서다. 먼저 `get /compounds/0/contents/tracks`로 인덱스를 본다(여기: [트랙 6 → 빨강 7, 트랙 1 → 흰색 5, 트랙 2 오디오]).
- 자식 키는 계속 클립 기준이다. 시작 0.5 s 빨강 자식은 f30에 처음 보이고, 자식 키 0~1 s는 타임라인 0.5~1.5 s에 재생된다.
- 내보내기는 contents를 다시 렌더한다: `set /compounds/0/contents/tracks/1/clips/0/position_x -0.6` → 흰색 f0 cx 256.
- 그룹 안 텍스트는 `/compounds/i/contents/overlays/N`으로 옮겨진다.

### 그룹에서 지킬 것 (렌더 확인)
| 규칙 | 숫자 |
|---|---|
| 카드가 그룹의 끝에 닿지 않게 한다. 3D로 돌리면 그 끝은 매끈해지지 않는다 | 네 변에 투명 여백 12 px 이상 |
| 화면에서 가장 크게 보일 크기로 그린다(카메라 배율 × 크기 × 깊이). 그보다 크게는 그리지 않는다 | 1.15배로 보일 띠는 1.3배로 |
| 늦게 시작하는 그룹에는 `in_point`를 준다 | 안의 시각을 샷 처음부터 짰고 그룹이 s에 시작하면 `in_point` = s |
| 컷을 지나 계속되는 것은 그룹 소스 하나를 두 클립이 쓴다. 복사하면 어긋난다 | `in_point`만 다르게 |
| 기운 그룹 안의 2 px보다 가는 선은 작게 그려 키운다 | 1/1.6로 그리고 그룹 `scale` 1.6 |
| 고치기 전 버전(그룹 캐시가 v13보다 앞)은 그룹 안 generator의 부드러운 가장자리를 검정과 섞는다. 가는 선이 겹으로 보이고 가운데가 빈다 | 그룹 안에서 4 px보다 가는 선과 바탕색 테두리를 쓰지 않는다 |
| 같은 버전들은 캔버스보다 넓은 그룹을 캔버스 폭으로 줄였다가 다시 키운다(내보내기도). 5120 px 그룹의 글자 가장자리가 1.4 px 대신 3.9 px로 번졌다 | 100 %로 보일 그룹은 캔버스보다 넓게 만들지 않는다. 쉬는 프레임에서 가장자리가 2 px보다 넓으면 고장이다 |

- `group` 명령은 멤버 클립의 키를 프레임에 맞춰 옮긴다. 프레임 사이의 키는 어긋난다.
- 카메라, null, 부모, 그룹, 트랙 매트가 하나라도 있으면 편집기 미리보기는 프로젝트 전체를 느린 경로로 그린다. 끊겨도 내보내기는 같다. 대처는 [astracut-saas-motion](../../astracut-saas-motion/SKILL.md) §6.

### 자식에 키 걸기 (`key`는 `AstraCut: No such text`로 실패)

```json
["set","/compounds/0/contents/tracks/0/clips/0/keyframes","[{\"time\":0,\"scale\":1,\"rotation\":0,\"position_x\":0.3,\"position_y\":0,\"opacity\":1,\"channels\":8},{\"time\":1,\"scale\":1,\"rotation\":0,\"position_x\":0.3,\"position_y\":0.25,\"opacity\":1,\"channels\":8}]"]
```

```bash
MSYS_NO_PATHCONV=1 "$EXE" cli P set /compounds/0/contents/tracks/0/clips/0/keyframes '[{"time":0,"scale":1,"rotation":0,"position_x":0.3,"position_y":0,"opacity":1,"channels":8},{"time":1,"scale":1,"rotation":0,"position_x":0.3,"position_y":0.25,"opacity":1,"channels":8}]'
```

측정(빨강 자식은 그룹 기준 0.5 s 시작, 그룹을 0.5 s로 옮김, 부모 scale 0.5): cy 360(f60), 383(f90), 405(f120) = 360 + 0.25·360·0.5. 자식 시간은 클립 기준이고 부모 scale 안에서 움직인다.

### move-group, ungroup, 중첩

- `move-group G S`: 부모를 키·자식과 함께 S초**만큼** 옮긴다(절대 시작이 아니라 이동량. 1.0 s에 시작한 그룹에 `move-group 9 0.5`를 두 번 → start 1.5 → 2.0). 0 s 그룹에 `move-group 9 0.5` → 전부 30프레임 늦게(f29 빈 화면, f30 흰색 cx 448, 빨강 f60부터).
- `ungroup G`는 부모에 트림·속도·효과·변환이 있으면 실패한다: `AstraCut: Reset the compound clip's trim, speed, effects and transforms before ungrouping`.
  - 먼저 키를 비운다: script `set /tracks/0/clips/0/keyframes []`, argv `MSYS_NO_PATHCONV=1 "$EXE" cli P set /tracks/0/clips/0/keyframes '[]'`, MCP `["set","/tracks/0/clips/0/keyframes","[]"]`. 그 뒤 `ungroup 9` → `{"ungrouped":"9"}`.
  - 자식은 타임라인 위치(흰색 0.5, 빨강 1.0)로 돌아오지만 클립·트랙·에셋 ID가 **새로** 나온다(클립 12/14, 트랙 13/15, 에셋 10/11). 자식 자신의 키는 남는다. 컴파운드 소스는 `/compounds`에 남는다.
- 중첩: 그룹 부모 + 다른 클립 + 텍스트를 다시 `group` 할 수 있다. 두 단계 변환이 모두 적용된다(t=1 빨강 896, 초록 (800,180)). 텍스트는 안쪽 `contents.overlays`로 옮겨지고, 중첩된 컴파운드 소스도 최상위 `/compounds`에 나열된다.

## 9. 마커

```
marker 0.5          -> {"marker":5}
marker 1.0 3        # 색 인덱스 0..5
```

- MCP `["marker","0.5","3"]` → `{"marker":ID}`. 저장: `/markers/i` = `{"color":0,"id":5,"time":0.5,"title":""}`.
- 다른 마커와 반 프레임 안이면 새로 안 만들고 기존 id를 돌려준다.
- 제목: script `set /markers/0/title "Beat 1"`(따옴표는 단어 묶기용으로 지워지고 문자열 `Beat 1`이 저장된다). argv `MSYS_NO_PATHCONV=1 "$EXE" cli P set /markers/0/title '"Beat 1"'`. MCP는 argv와 같은 단어 `["set","/markers/0/title","\"Beat 1\""]`.
- 마커는 렌더되지 않고 키를 끌어당기지도 않는다. `get /markers`로 시간을 읽어 `key` TIME에 직접 쓴다.
- 오류: `marker 2 99` → `AstraCut: Marker color is unknown`, `marker -1` → `Marker time is invalid`, 색에 hex(MCP) → `invalid digit found in string`.

## 10. 내보내기

| 명령 | 결과 |
|---|---|
| `"$EXE" --project P --export out.mp4` | H.264 yuv420p + AAC, 프로젝트 크기·fps. 프레임 수 = 타임라인 길이(1.5 s → 90) |
| `--export out.webm --transparent` | VP9 `alpha_mode=1` + Opus. 배경 α=0, 사각형 α=255 |
| `--export x.webm` / `x.gif` / `x.mov` (`--transparent` 없음) | 확장자 무시, H.264+AAC MP4 |
| `--export out.mp4 --transparent` | `AstraCut: Transparent exports require a .webm filename` |
| `"$EXE" cli P export out.gif gif` | 진짜 GIF. 짧은 변 320(568x320), 15 fps(1.5 s → 23프레임), 불투명(모서리 α=255) |
| `"$EXE" cli P export out.mov` | H.264 MP4, 결과 `{"exported":...}` |
| 출력 파일이 이미 있음 | `AstraCut: Output already exists`, rc 1 (두 경로 모두) |

- 투명 webm의 알파는 libvpx 디코더로 읽어야 보인다:
  `ffmpeg -v error -c:v libvpx-vp9 -i out.webm -vf "select=eq(n\,N)" -fps_mode passthrough -frames:v 1 -pix_fmt rgba fN.png`
- MCP에는 `export`가 없다. GUI를 연 채로 헤드리스 `--export`를 돌린다(mcp.md).

## 11. script 파일 규칙

- 한 줄에 명령 하나. `#` 줄은 건너뛴다.
- `import`의 상대 파일 이름은 프로젝트 폴더가 아니라 **명령을 실행한 현재 폴더** 기준이다. 다른 폴더에서 돌리면 `line 1: import white.png: Cannot open <현재 폴더>\white.png: The system cannot find the file specified. (os error 2)`로 멈춘다. 프로젝트 폴더로 `cd` 한 뒤 실행하거나 절대 경로를 쓴다.
- 끝에 한 번만 저장한다. 첫 실패 줄에서 멈추고 **아무것도 저장 안 된다**. 오류 앞에 `line N: <그 줄>:`이 붙는다.
- 단어는 공백으로 나뉜다. `"`는 묶기 토글이고 **지워진다**. 이스케이프 문자는 없다.
  - `add-text "Ship faster" 0 2` 된다(두 단어가 하나로 묶임).
  - 숫자 배열은 공백 없이: `set .../curve [0.16,1,0.3,1]`. 공백이 있으면:
    `line 11: set ... [0.16, 1, 0.3, 1]: that value does not fit there: invalid type: string "[0.16,", expected an array of length 4`
  - JSON 객체는 따옴표가 지워져 실패한다:
    `that value does not fit there: invalid type: string "[{time:0,scale:1,...}]", expected a sequence`
    → MCP 배열, argv 한 줄(작은따옴표), 파일 직접 편집(§3) 중 하나로 보낸다.
- `set` 값이 JSON이 아니면 문자열로 저장된다: `set /overlays/0/text Hello` → `"Hello"`.
- MCP에는 `script`가 없다. 각 줄을 문자열 배열 하나로 바꿔 한 배치(최대 1000개)로 보낸다: `add-text "Ship faster" 0 2` → `["add-text","Ship faster","0","2"]`.

## 12. 최소 예제 (실행·측정됨)

`white.png`, `red.png` = 투명 1280x720 PNG 가운데에 100x100 사각형. `steps.txt`와 함께 한 폴더에 두고 그 폴더에서 실행한다(상대 경로는 현재 폴더 기준, §11).

```
# steps.txt  (실행: "$EXE" cli mwe.starcut.json script steps.txt)
import white.png red.png
add-clip 3 1 0
add-clip 4 new 0
trim-clip 5 0 2
trim-clip 7 0 2
set /tracks/1/clips/0/position_x -0.3
set /tracks/0/clips/0/position_x 0.3
key 5 0 y -0.5
key 5 0.8 y 0
set /tracks/1/clips/0/keyframes/0/curve [0.16,1,0.3,1]
key 7 0.2 scale 0.6
key 7 1 scale 1
set /tracks/0/clips/0/keyframes/0/curve [0.3,1.4,0.5,1]
key 7 1 rotate_z 0
key 7 1.483333 rotate_z 0
key 7 1.5 rotate_z 45
add-text "Ship faster" 0 2
set /overlays/0/background [0,0,0,0]
set /overlays/0/font_size 72
set /overlays/0/position_y 0.6
key 8 0 opacity 0
key 8 0.5 opacity 1
set /overlays/0/keyframes/0/curve [0.65,0,0.35,1]
group 5 7
key 10 0 scale 1
key 10 2 scale 1.1
marker 1.0 2
```

```bash
export MSYS_NO_PATHCONV=1
cd "$MWE_DIR"                # white.png·red.png·steps.txt가 있는 폴더
"$EXE" cli mwe.starcut.json new 1280 720 60
"$EXE" cli mwe.starcut.json script steps.txt
"$EXE" --project mwe.starcut.json --export mwe.mp4
```

- ID: 에셋 [3,4], 클립 5·7, 텍스트 8, `{"group":10}`, 마커 11. 120프레임.
- 흰색: f0 cy 180, f12 cy 328.5(강한 ease-out 0.825 × 그룹 scale 1.01 예측 328.3), f48 cy 360.
- 빨강: f0·f12 60 px(첫 키 0.2 s 전은 첫 값 유지), f30~f48 102~104 px(오버슈트 × 그룹 scale). f89 안 돌아감(108x108), f90 bbox 150(45° 점프).
- 그룹 scale 1→1.1: 흰색 cx 448 → f119 429(−192 × 1.099).
- 텍스트 최대 밝기: f0 0, f12 67(in-out 곡선 40 % 예측 64), f30부터 255.

## 안 되는 것 / 확인 안 된 것

| 항목 | 상태 | 에러 / 근거 | 대안 |
|---|---|---|---|
| script 줄의 JSON 객체 | FAILED | `that value does not fit there: invalid type: string "[{time:0,scale:1,...}]", expected a sequence` | MCP 배열, argv 작은따옴표, 파일 직접 편집(§3) |
| script 숫자 배열에 공백 | FAILED | `...: that value does not fit there: invalid type: string "[0.16,", expected an array of length 4` | `[0.16,1,0.3,1]` |
| script 안의 키프레임 serde 배열 형식 | UNTESTED | – | `key` 줄 + `set .../curve [..]` |
| script `import`의 상대 경로를 프로젝트 폴더 기준으로 찾기 | FAILED | 현재 폴더에서 찾는다: `Cannot open <현재 폴더>\white.png ... (os error 2)` | 프로젝트 폴더로 `cd`, 또는 절대 경로 |
| 그룹 자식에 `key` | FAILED | `AstraCut: No such text` (rc 1) | `/compounds/i/contents/tracks/T/clips/c/keyframes` set (§8) |
| 그룹 안 텍스트 키를 포인터로 수정 | 구조만 확인 | `set /compounds/0/contents/overlays/0/keyframes/1/scale 1.2` 저장됨, 렌더 미측정 | 내보내서 프레임 확인 |
| 변환이 있는 그룹 `ungroup` | FAILED | `AstraCut: Reset the compound clip's trim, speed, effects and transforms before ungrouping` | 부모 `keyframes []` 뒤 ungroup |
| 변환 키 hold/step 보간 | 없음 | JSON에 필드 없음 | 1/fps 앞 반복 키(§6) |
| 텍스트 애니메이션 `key_interpolation` Hold | GUI-ONLY / UNTESTED | 모드 텍스트 효과의 숫자 파라미터(`/overlays/N/animations/...`) 전용. 변환 키에는 안 걸린다 | §6 |
| 한 키에서 채널별로 다른 곡선 | 불가 | 곡선은 키 객체당 하나 | 채널 키를 ≥1프레임 띄운다 |
| 마지막 키의 곡선 | 효과 없음 | 선형 0.250/0.500/0.750 측정 | 구간 시작 키에 건다 |
| `channels` 없는 JSON 키의 z/pitch/yaw/anchor/stretch | 조용히 무시 | 기본 31 | `channels` bit를 넣는다 |
| 피벗으로 scale 기준점 옮기기 | 안 됨 | scale은 항상 그림 중심 기준 | 검증된 대안 없음 |
| `set .../pivot_x` | FAILED | `unknown field` (필드 이름은 `anchor_x`) | `set .../anchor_x` |
| 범위 밖 값 (z 4.01, scale −1, opacity 2) | FAILED | `AstraCut: Invalid clip <ID>` (클램프 아님) | 범위 안으로. 이유는 파일 편집 뒤 `cli info` |
| JSON 키 시간 역순 | FAILED | `AstraCut: Invalid clip 4` | 시간 오름차순 |
| `set /overlays/N/duration`으로 텍스트 키 재배치 | 안 됨 | 키 시간 그대로 | 키를 다시 건다 |
| `--export out.mp4 --transparent` | FAILED | `AstraCut: Transparent exports require a .webm filename` | `.webm` |
| `--transparent` 없는 `.webm`/`.gif`/`.mov` | 조용히 MP4 | H.264+AAC MP4 컨테이너 | webm은 `--transparent`, GIF는 `cli P export out.gif gif` |
| 투명 GIF | 안 됨 | 불투명(모서리 α=255) | 투명 webm |
| 출력 파일이 이미 있음 | FAILED | `AstraCut: Output already exists` (rc 1) | 지우거나 새 이름 |
| `cli P export` 종류 mp3/wav/aac/flac | UNTESTED | 종류 목록만 있음 | – |
| MCP로 `export`, `script` | FAILED | `Unsupported project command: export` | 헤드리스 CLI(mcp.md) |
| 마커 색 범위 밖 / hex / 음수 시간 | FAILED | `AstraCut: Marker color is unknown` / `invalid digit found in string` / `Marker time is invalid` | 색 0..5, 시간 ≥ 0 |
| 마커 렌더, 마커로 키 스냅 | 없음 | 그려지지 않고 키를 끌어당기지 않는다 | 마커 time을 읽어 `key` TIME에 쓴다 |
| 카메라 `camera`/`camera-key`, `/motion`(layer camera, rig, null, parent) | 이 파일 범위 밖 | – | depth-camera.md |
