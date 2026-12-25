# 도형·카드 (shape): 경로, 스트로크, 그라디언트, trim, repeat, 효과

`$EXE` = 스테이징된 실행 파일 `%LOCALAPPDATA%\AstraCut\MCP\bin\live-<sha>\starcut.exe` (Git Bash: `EXE="$LOCALAPPDATA/AstraCut/MCP/bin/live-<sha>/starcut.exe"`).
측정 기준은 `live-7e82c83ebe8c` 빌드다. 수치는 내보낸 mp4/webm을 numpy로 잰 값이다. 기본 조건: 1280x720 60 fps, 배경 (14,16,24).
`(1회)`는 한 번만 측정되고 다시 측정하지 않은 항목이다. 안 되는 것과 확인 안 된 것은 맨 끝 표에 있다.
무엇을 언제 움직일지(타이밍·이징·깊이 배치)는 `astracut-saas-motion` 스킬이 정한다.

## 핵심 요약 (자주 틀리는 것)

1. `stroke_width`를 빼면 흰 4 px 외곽선이 그려진다. 외곽선이 없으면 항상 `"stroke_width":0`.
2. 1:1 픽셀은 `scale = max(W/PW, H/PH)`. 안 주면 shape 캔버스가 화면에 contain으로 꽉 차게 늘어난다.
3. 그림자·글로우·블러는 shape 캔버스 밖에서 잘린다. 여백 ≥ radius + |offset|.
4. `script` 줄에는 JSON 객체를 못 넣는다(큰따옴표가 지워진다). gradient·effects·grid/radial·스트로크 그라디언트는 MCP `project_cli`나 argv로 만든다. 만든 뒤의 leaf 수정은 script로 된다(§15).
5. `add-clip … new`와 `add-track`은 새 트랙을 `/tracks/0`(맨 위)에 넣고 기존 인덱스를 +1 민다. `key`는 바뀌지 않는 clip ID를 받는다.
6. shape 키(`trim_keys`, `path_keys`, `paint_keys`, `repeat.time_offset`) 시간은 클립 로컬 초다. 클립 `key`의 TIME은 타임라인 초다.
7. `curve`는 구간 **시작** 키에 건다.
8. 작은 캔버스를 키우면 흐려진다. W×H는 화면에서 가장 커질 때 크기로 잡는다(§13).
9. 반투명 유리 카드에 `drop_shadow`를 걸면 카드 속으로 비친다. 빼기 링 그림자를 아래 클립으로 깐다(§12).
10. Git Bash는 `MSYS_NO_PATHCONV=1` 필수. 빠지면 `AstraCut: nothing at C:/Program Files/Git/tracks/0/clips/0/scale`.
11. `width`·`height`는 정수다. 소수(`347.49`)는 `expected u32`로 거부된다.
12. 유리 카드 뒤 배경을 흐리게(서리 유리) 하려면 흐린 배경 복사본 + 알파 트랙 매트를 쓴다(§12.1). 카드 자체의 `blur` 효과는 카드만 흐린다.

## 0. 실행 경로

| 경로 | JSON 객체 값 | 형태 |
|---|---|---|
| MCP `project_cli` (주 경로) | 됨, 따옴표 유지 | `["set","/tracks/0/clips/0/shape","{\"width\":200,...}"]` |
| headless argv | 됨, 작은따옴표로 감싼다 | `MSYS_NO_PATHCONV=1 "$EXE" cli "$P" set /tracks/0/clips/0/shape '{"width":200,...}'` |
| `"$EXE" cli "$P" script FILE` | 안 됨 | serde 배열형과 leaf set만(§15) |

- MCP 규칙(GUI 띄우기, `revision`, 배치 원자성)은 mcp.md 참고. MCP로는 `script`, `export`가 안 된다. 내보내기는 headless다.
- 숫자, 숫자 배열, 한 단어 값은 세 경로 모두 같은 글자 그대로 쓴다. 아래 `set /ptr 0.5` 꼴의 줄은 MCP `["set","/ptr","0.5"]`, argv `MSYS_NO_PATHCONV=1 "$EXE" cli "$P" set /ptr 0.5`와 같다. argv에서 `[0.2,0.8]` 같은 배열 값은 bash glob을 피하려고 작은따옴표로 감싼다(`'[0.2,0.8]'`). shape 픽셀은 argv로 측정했다.
- 내보내기: `"$EXE" --project "$P" --export OUT.mp4`. 같은 이름 파일이 있으면 실패하니 먼저 지운다. §17의 2 s 장면은 약 18 s 걸렸다.
- 프레임 확인: `ffmpeg -v error -i OUT.mp4 -vf "select=eq(n\,N)" -fps_mode passthrough -frames:v 1 fN.png`

## 1. shape가 사는 곳

shape는 일반 비디오 클립의 `clip.shape`(ShapeGraphic)다. `shape`가 있으면 shape만 그리고 asset 픽셀은 안 쓴다(불투명 마젠타 PNG 클립에 shape: 마젠타 0 px). 이미지 클립을 shape로 바꾸는 것도 `set …/shape` 하나다.

**.png를 만들거나 가져오지 않는다.** 투명 `blank.png`에 shape를 얹던 옛 방법도 쓰지 않는다. 보관함과 타임라인에 뜻 없는 그림이 남는다.

### Route A: `shape` 한 줄 (권장)

`edit`에 쓴다. 편집기가 1:1 크기로 놓는다.
```
card = shape rect 0 2 w=440 h=280 radius=20 fill=#ffffff name="카드"
dot = shape ellipse 0 2 w=24 h=24 fill=#5084ea
rule = shape line 0 2 w=400 h=4 stroke=#5084ea stroke_width=4
```
직접 그린 경로, 그라디언트, 효과는 만든 클립의 `shape`를 통째로 바꾼다. 아래 `T`, `C`는 그 클립의 자리다.

shape 넣기 (200x120 파란 사각형, 1:1 픽셀):
```
MCP : ["set","/tracks/0/clips/0/shape","{\"width\":200,\"height\":120,\"path\":[{\"at\":[0,0]},{\"at\":[1,0]},{\"at\":[1,1]},{\"at\":[0,1]}],\"closed\":true,\"fill\":[80,132,234,255],\"stroke_width\":0}"]
argv: MSYS_NO_PATHCONV=1 "$EXE" cli "$P" set /tracks/0/clips/0/shape '{"width":200,"height":120,"path":[{"at":[0,0]},{"at":[1,0]},{"at":[1,1]},{"at":[0,1]}],"closed":true,"fill":[80,132,234,255],"stroke_width":0}'
set /tracks/0/clips/0/scale 0.166667          # max(200/1280, 120/720)
```
- 패턴: Route B로 만든 `add-clip A new 0` 직후 `/tracks/0/clips/0/…`을 쓴다. MCP 배치 안에서도 앞 명령의 결과가 뒤 명령에 보인다. 나중에 넣은 트랙이 위에 그려진다.
- `duplicate-clip ID` → 같은 트랙, 원본 끝에 붙는다(원본 0..0.5면 사본 start 0.5).

### Route B: 그림 파일 없는 asset (`shape`가 없는 옛 빌드, 스크립트로 많이 만들 때)

```
set /next_id 1000              # 먼저. 쓰일 id(asset 900)보다 커야 한다. 빠지면 Next identifier must exceed all used identifiers and leave allocation space
MCP : ["set","/assets","[{\"id\":900,\"path\":\"shape://none\",\"name\":\"Shape\",\"kind\":\"Image\",\"duration\":5.0,\"width\":16,\"height\":16,\"has_audio\":false}]"]
argv: MSYS_NO_PATHCONV=1 "$EXE" cli "$P" set /assets '[{"id":900,"path":"shape://none","name":"Shape","kind":"Image","duration":5.0,"width":16,"height":16,"has_audio":false}]'
add-clip 900                   -> {"clip":1000}       asset 항목이 없으면 Media asset does not exist
```
- `set /assets`는 배열 전체를 바꾼다. 이미 미디어가 있으면 `get /assets`로 읽어 끝에 이 항목만 더한 배열을 넣는다. 하나면 모든 도형이 함께 쓴다. script로는 못 만든다(객체).
- 측정: 640x360 프로젝트, 640x360 shape, 경로 0.25..0.75 → x160..479, y90..269.

## 2. ShapeGraphic JSON

| 필드 | 단위·범위 | 기본값 | 메모 |
|---|---|---|---|
| `width`, `height` | shape 캔버스 px, 정수 1..2048 | 640, 360 | 4096 → `AstraCut: Invalid clip <id>`. 소수 → `expected u32` |
| `path` | `[{"at":[x,y],"in_handle":[dx,dy],"out_handle":[dx,dy],"smooth":false}]`. 좌표는 W·H 비율 0..1, 핸들은 `at` 기준 오프셋 | 0.08..0.92 사각형 | `at`만 필수. 닫힌 경로 ≥3점, 열린 경로 ≥2점, 최대 1024점 |
| `closed` | bool | true | 선은 `false` |
| `fill`, `stroke` | RGBA u8 0..255, straight alpha | 흰색, 흰색 | |
| `stroke_width` | 캔버스 px, 경로 중앙에 걸침, 0..1024 | **4.0** | 2000 → `Invalid clip` |
| `stroke_style` | `{cap, join, miter_limit, gradient, taper}` | 없음 | §5 |
| `gradient`, `fill_stops`, `fill_range`, `fill_axis` | §6 | `null` | gradient가 fill색과 `paint_keys`보다 우선 |
| `trim_keys` · `path_keys` · `paint_keys` | 시간 = 클립 로컬 초 | `[]` | §7, §10, §9 |
| `repeat` | §8 | count 1 | |
| `boolean_op`, `operands` | §10 | 없음 | |
| `effects` | §11 | 없음 | 최대 8개 |

빠진 필드는 기본값을 쓴다. 저장된 전체는 `get /tracks/0/clips/0/shape`로 본다. 정적 `trim_start/trim_end/trim_offset`, `view_scale`은 확인 안 됨(끝 표).

## 3. 크기·위치·1:1 픽셀

- shape 캔버스 W×H는 프로젝트 PW×PH 안에 contain으로 맞춰진 뒤 `clip.scale`이 곱해진다. 1:1은 `scale = max(W/PW, H/PH)`(GUI와 같은 식).
- 중심 px: `cx = PW/2·(1+position_x)`, `cy = PH/2·(1+position_y)`. +y는 아래, 1.0 = 화면 절반.
- 측정: 200x120 카드, position (-0.5,-0.4), 1280x720 → bbox x220..419, y156..275 정확.
- 1280x720에서 1:1 `scale`: 1280x720 → 1, 200x120 → 0.166667, 440x280 → 0.388889, 496x336 → 0.466667, 600x40 → 0.46875, 500x500 → 0.694444.
- 경계를 딱 떨어지게: W·H는 짝수, 중심은 정수 px, 경로 모서리는 정수 px(경로 300..400 → 픽셀 300..399).
- 1 px 선(헤어라인): 경로를 반 픽셀(`x+0.5`)에 두고 `stroke_width 1`. 선 픽셀 하나가 94..101로 지배적이고 이웃은 조금 번진다(밖 14..22, 안 37..48; 배경 14, 내부 35). 경로를 정수 px에 두면 2 px로 번진다((59,60,67)+(71,72,79)).
- 두 방식 모두 픽셀 정확(1회): 요소별 캔버스(W×H = 카드 + 2×여백) 또는 전체 화면 캔버스(W,H = PW,PH, scale 1, 경로 = 프레임 px ÷ PW,PH).

## 4. 경로 헬퍼 (Python)

라운드 사각형·타원·선 경로를 만들고 JSON을 낸다. 이 코드로 만든 카드·링·그라디언트·선을 내보내 측정했다.
```python
import json, subprocess
K = 0.5522847498307936
def _p(a, i=(0, 0), o=(0, 0)):                 # PenPoint 배열형 [at, in_handle, out_handle]
    r = lambda v: [round(v[0], 6), round(v[1], 6)]
    return [r(a), r(i), r(o)]
def rrect(x0, y0, x1, y1, r, W, H):             # 캔버스 px -> 정규화 8점, 왼쪽 위에서 시계 방향
    rx, ry = r / W, r / H; l, t, R, b = x0 / W, y0 / H, x1 / W, y1 / H; kx, ky = rx * K, ry * K
    return [_p((l+rx, t), (-kx, 0)), _p((R-rx, t), (0, 0), (kx, 0)), _p((R, t+ry), (0, -ky)), _p((R, b-ry), (0, 0), (0, ky)),
            _p((R-rx, b), (kx, 0)), _p((l+rx, b), (0, 0), (-kx, 0)), _p((l, b-ry), (0, ky)), _p((l, t+ry), (0, 0), (0, -ky))]
def ellipse(cx, cy, rx, ry, W, H):              # 4점: 위, 오른쪽, 아래, 왼쪽
    cx, cy, rx, ry = cx / W, cy / H, rx / W, ry / H; hx, hy = rx * K, ry * K
    return [_p((cx, cy-ry), (-hx, 0), (hx, 0)), _p((cx+rx, cy), (0, -hy), (0, hy)),
            _p((cx, cy+ry), (hx, 0), (-hx, 0)), _p((cx-rx, cy), (0, hy), (0, -hy))]
def line(x0, y0, x1, y1, W, H):                 # 열린 경로 2점 (closed=False와 같이)
    return [_p((x0 / W, y0 / H)), _p((x1 / W, y1 / H))]
def obj(path):                                  # 배열형 -> 객체형
    return [{"at": a, "in_handle": i, "out_handle": o} for a, i, o in path]
def shape(W, H, path, closed=True, fill=(255, 255, 255, 255), stroke=(0, 0, 0, 0), stroke_width=0, **extra):
    s = {"width": W, "height": H, "path": obj(path), "closed": closed,
         "fill": list(fill), "stroke": list(stroke), "stroke_width": stroke_width}
    s.update(extra); return s
def J(v): return json.dumps(v, separators=(",", ":"))      # argv·MCP에 넘길 한 줄 JSON
def mcp_set(ptr, v): return ["set", ptr, J(v)]              # project_cli 명령 1개
def scale11(W, H, PW, PH): return round(max(W / PW, H / PH), 6)
```
쓰는 법:
```python
card = shape(440, 280, rrect(20.5, 20.5, 419.5, 259.5, 20, 440, 280), fill=(255,255,255,22), stroke=(255,255,255,90), stroke_width=1)
print(J([mcp_set("/tracks/0/clips/0/shape", card)]))                    # project_cli "commands"에 넣을 값
subprocess.run([EXE, "cli", P, "set", "/tracks/0/clips/0/shape", J(card)], check=True)   # argv, 셸 따옴표 문제 없음
print("set /tracks/0/clips/0/shape/path " + J(rrect(20.5, 20.5, 419.5, 259.5, 20, 440, 280)))  # script 줄(배열형)
```
- 라운드 사각형: 반경 r px → `rx=r/W, ry=r/H`, 핸들 `K=0.5523`. 200x120 r24 → bbox x60..259, y48..167 정확, 모서리 안쪽이 빈다.
- 알약: `r = h/2`. 240x48 r24 → x520..759, y306..353.
- 타원: 200x120 → x60..259, y48..167 (1회).
- 배열형 PenPoint는 `[at, in_handle, out_handle, smooth]`. `rrect()` 결과는 그대로 script 줄에 쓸 수 있다.

## 5. 스트로크

- 선은 경로 중앙에 걸친다. 경로 x380, w8 → x376..383. 캔버스 안에 w/2 이상 여백을 둔다.
- `stroke_style`이 없으면 끝이 둥글다(w12 선의 끝이 6 px 더 나감). 길이를 정확히 맞출 때는 `cap butt`.
- `stroke_style`은 일부 필드만 줘도 된다. 빠진 값은 `join round`, `miter_limit 4`, `gradient null`.
```
MCP : ["set","/tracks/0/clips/0/shape/stroke_style","{\"cap\":\"butt\",\"join\":\"miter\",\"miter_limit\":4}"]
argv: MSYS_NO_PATHCONV=1 "$EXE" cli "$P" set /tracks/0/clips/0/shape/stroke_style '{"cap":"butt","join":"miter","miter_limit":4}'
script: set /tracks/0/clips/0/shape/stroke_style []      다음 줄에  set /tracks/0/clips/0/shape/stroke_style/cap butt
```

| 항목 | 값 | 측정 |
|---|---|---|
| `cap` | `butt` `round` `square` | 100 px 선, w10: butt 300..399, round·square 295..404 (1회) |
| `join` | `miter` `bevel` `round`, `miter_limit` 4 | 모서리 바깥 대각 7 px 지점: miter만 칠해짐 (1회) |
| `taper` | 길이는 경로 비율, 폭은 끝에서의 배율 | w20, 360 px 선: 20% 지점 두께 10, 가운데 20, 양 끝 0 |

taper (script 배열형도 됨: `set …/shape/stroke_style/taper [0.4,0.4,0,0]` = start_length, end_length, start_width, end_width):
```
MCP : ["set","/tracks/0/clips/0/shape/stroke_style","{\"cap\":\"butt\",\"taper\":{\"start_length\":0.4,\"end_length\":0.4,\"start_width\":0,\"end_width\":0}}"]
argv: MSYS_NO_PATHCONV=1 "$EXE" cli "$P" set /tracks/0/clips/0/shape/stroke_style '{"cap":"butt","taper":{"start_length":0.4,"end_length":0.4,"start_width":0,"end_width":0}}'
```

### 스트로크 그라디언트 (script로 처음 만들 수 없음)

```
MCP : ["set","/tracks/0/clips/0/shape/stroke_style","{\"cap\":\"butt\",\"gradient\":{\"mapping\":{\"linear\":{\"start\":[0,0.5],\"end\":[1,0.5]}},\"stops\":[{\"position\":0,\"rgba\":[255,0,0,255]},{\"position\":1,\"rgba\":[0,255,0,255]}]}}"]
argv: MSYS_NO_PATHCONV=1 "$EXE" cli "$P" set /tracks/0/clips/0/shape/stroke_style '{"cap":"butt","gradient":{"mapping":{"linear":{"start":[0,0.5],"end":[1,0.5]}},"stops":[{"position":0,"rgba":[255,0,0,255]},{"position":1,"rgba":[0,255,0,255]}]}}'
```
측정: 600x40 캔버스, 선 20→580 px, w8 → x648..1207, 두께 8 px. 시작 (237,5,0) → 가운데 (127,124,0) → 끝 (3,234,0).

## 6. 그라디언트 채우기

| 키 | 값 | 측정 |
|---|---|---|
| `"kind":"linear"`, `angle` | 도, 시계 방향. 0 = 왼→오, 90 = 위→아래 | 200 px 폭, 왼 → 가운데 → 오른: (251,0,2) → (125,0,131) → (1,0,252) |
| `"kind":"radial"` | `from`은 중심, `to`는 bbox 가장자리(bbox에 맞춘 타원) | from 흰색, to 빨강: 중심 (255,250,249), 가장자리 (255,2,2) |
| `fill_stops` | `[{"position":0.5,"rgba":[0,255,0,255]}]` 중간 색 | 가운데 (5,246,14) |
| `fill_range` | `[0.2,0.8]` 범위 밖은 끝 색 단색 | 80 px 높이, angle 90: 위 16 px 빨강 단색, 아래 16 px 파랑 단색 |
| `fill_axis` | `[[0.25,0.5],[0.75,0.5]]` bbox 비율 시작·끝점 | 200 px 사각형: 왼쪽 25%까지 빨강, 오른쪽 25%부터 파랑 (1회) |

`fill`은 불투명(흰색 등)으로 두고 gradient를 켠다. 기존 shape에 하위 포인터로 넣으면 된다:
```
MCP : ["set","/tracks/0/clips/0/shape/gradient","{\"kind\":\"linear\",\"from\":[255,0,0,255],\"to\":[0,0,255,255],\"angle\":0}"]
argv: MSYS_NO_PATHCONV=1 "$EXE" cli "$P" set /tracks/0/clips/0/shape/gradient '{"kind":"linear","from":[255,0,0,255],"to":[0,0,255,255],"angle":0}'
MCP : ["set","/tracks/0/clips/0/shape/fill_stops","[{\"position\":0.5,\"rgba\":[0,255,0,255]}]"]
argv: MSYS_NO_PATHCONV=1 "$EXE" cli "$P" set /tracks/0/clips/0/shape/fill_stops '[{"position":0.5,"rgba":[0,255,0,255]}]'
set /tracks/0/clips/0/shape/fill_range [0.2,0.8]
set /tracks/0/clips/0/shape/fill_axis [[0.25,0.5],[0.75,0.5]]
```
gradient가 생긴 뒤에는 script에서 leaf를 바꾼다: `set …/shape/gradient/kind linear`, `…/gradient/from [0,255,0,255]`, `…/gradient/to [255,0,0,255]`, `…/gradient/angle 90`.

## 7. trim (선 그려지기)

`trim_keys`: `[{"time":초,"start":0..1,"end":0..1,"offset":0,"curve":[x1,y1,x2,y2]}]`. start/end는 경로 길이 비율, time은 클립 로컬 초다. `curve`(CSS cubic-bezier)는 그 키에서 다음 키까지 구간에 걸린다.
```
MCP : ["set","/tracks/0/clips/0/shape/trim_keys","[{\"time\":0,\"start\":0,\"end\":0,\"offset\":0,\"curve\":[0.42,0,0.58,1]},{\"time\":1,\"start\":0,\"end\":1,\"offset\":0}]"]
argv: MSYS_NO_PATHCONV=1 "$EXE" cli "$P" set /tracks/0/clips/0/shape/trim_keys '[{"time":0,"start":0,"end":0,"offset":0,"curve":[0.42,0,0.58,1]},{"time":1,"start":0,"end":1,"offset":0}]'
script: set /tracks/0/clips/0/shape/trim_keys [[0,0,0,0,[0.42,0,0.58,1]],[1,0,1,0]]      # [time,start,end,offset,curve?]
```
- 선형(곡선 없음), x140에서 시작하는 360 px 선, `cap butt`: 0.5 s에 정확히 절반(x140..319), 1 s에 전부. 기본(둥근 끝)이면 양쪽으로 w/2씩 더 나온다(w8: x136..323).
- 곡선 `[0.42,0,0.58,1]`: t=.25에 13% 그려짐(베지어 값 0.129).
- 클립 로컬 시간: 클립 start 0.5, 키 0→1 s, 위 곡선 → 타임라인 0.6/0.767/1.0/1.5 s에 선 끝 x 370/442/639/919(베지어 예측 370/441.6/639/919).
- 첫 키 전에는 첫 키 값을 유지한다(0.4 s 키면 0.4 s까지 안 보임).
- 닫힌 경로(라운드 사각형, 선만): 왼쪽 위 모서리에서 시계 방향으로 그려진다. t=.5에 위·오른쪽 변까지 (1회).

## 8. repeat (사본·스태거)

| 필드 | 뜻 | 기본 |
|---|---|---|
| `count` | 사본 수(원본 포함) | 1 |
| `layout` | `"linear"` · `{"grid":{"columns":N}}` · `{"radial":{"radius":r,"start_angle":도,"sweep":도,"orient":false}}` | `"linear"` |
| `offset` | 사본마다 이동 `[dx,dy]`, 캔버스 W·H 비율 | `[0.12,0]` |
| `time_offset` | 사본 k의 키를 k×값 초 늦춘다(`paint_keys`로만 확인, trim·path 키는 끝 표) | 0 |
| `rotation`, `scale`, `opacity` | 사본별 변화 | 0, 1, 1 (확인 안 됨) |

일부 필드만 줘도 된다(나머지 기본값). 선형 + 스태거:
```
MCP : ["set","/tracks/0/clips/0/shape/repeat","{\"count\":4,\"layout\":\"linear\",\"offset\":[0.25,0],\"time_offset\":0.25}"]
argv: MSYS_NO_PATHCONV=1 "$EXE" cli "$P" set /tracks/0/clips/0/shape/repeat '{"count":4,"layout":"linear","offset":[0.25,0],"time_offset":0.25}'
script: set …/shape/repeat/count 4   set …/shape/repeat/offset [0.25,0]   set …/shape/repeat/time_offset 0.25   (한 줄에 하나씩)
```
여기에 `paint_keys` 알파 0→255(§9)를 더한다. 측정: 800 px 캔버스에서 사본 간격 200 px. 페이드 0..0.2 s, time_offset .25 → t=.3에 사본1 25%, t=.6에 사본2 50%, 사본3은 아직 0.

그리드와 원형 (script로 처음 만들 수 없음):
```
MCP : ["set","/tracks/0/clips/0/shape/repeat","{\"count\":9,\"layout\":{\"grid\":{\"columns\":3}},\"offset\":[0.25,0.25]}"]
argv: MSYS_NO_PATHCONV=1 "$EXE" cli "$P" set /tracks/0/clips/0/shape/repeat '{"count":9,"layout":{"grid":{"columns":3}},"offset":[0.25,0.25]}'
MCP : ["set","/tracks/0/clips/0/shape/repeat","{\"count\":6,\"offset\":[0,0],\"layout\":{\"radial\":{\"radius\":0.4,\"start_angle\":0,\"sweep\":360,\"orient\":false}}}"]
argv: MSYS_NO_PATHCONV=1 "$EXE" cli "$P" set /tracks/0/clips/0/shape/repeat '{"count":6,"offset":[0,0],"layout":{"radial":{"radius":0.4,"start_angle":0,"sweep":360,"orient":false}}}'
```
- 그리드: 200x200 캔버스, 20 px 사각형, offset .25 → 50 px 간격 3x3, bbox 120x120, 3600 px = 9×400. 4번째 열 없음.
- 원형: 반지름 px = `radius × min(W,H)`. 120x120 캔버스의 12 px 점 6개가 48 px 원 위에 놓이고 중심은 빈다.
- 그리드가 생긴 뒤 script leaf: `set …/shape/repeat/layout/grid/columns 3`.

## 9. paint_keys (색·알파 키)

`[{"time":초,"fill":[r,g,b,a],"stroke":[r,g,b,a]}]`, 클립 로컬 초. 단색만 된다(gradient가 있으면 gradient가 이긴다).
```
MCP : ["set","/tracks/0/clips/0/shape/paint_keys","[{\"time\":0.6,\"fill\":[255,200,0,0],\"stroke\":[0,0,0,0]},{\"time\":0.8,\"fill\":[255,200,0,255],\"stroke\":[0,0,0,0]}]"]
argv: MSYS_NO_PATHCONV=1 "$EXE" cli "$P" set /tracks/0/clips/0/shape/paint_keys '[{"time":0.6,"fill":[255,200,0,0],"stroke":[0,0,0,0]},{"time":0.8,"fill":[255,200,0,255],"stroke":[0,0,0,0]}]'
script: set /tracks/0/clips/0/shape/paint_keys [[0.6,[255,200,0,0],[0,0,0,0]],[0.8,[255,200,0,255],[0,0,0,0]]]     # [time,fill,stroke]
```
측정: 키 0→1 s 알파 0→255는 0.5 s에 정확히 반투명. 위 키 + repeat count 5, offset [0.2,0], time_offset 0.1(§17 장면): 0.8 s에 사본0 꽉, 사본1 절반, 사본2 없음. 1.2 s에 5개 모두 (253,197,0), 100 px 간격.

## 10. morph · boolean

morph: `path_keys`의 각 경로는 점 수가 같아야 한다. `path`는 첫 모양으로 둔다. 한쪽 변을 고정하면 모서리 고정 성장이 된다. 예는 640x360 프로젝트, 전체 화면 캔버스(640x360, scale 1):
```
MCP : ["set","/tracks/0/clips/0/shape/path_keys","[{\"time\":0,\"path\":[{\"at\":[0.0625,0.555556]},{\"at\":[0.21875,0.555556]},{\"at\":[0.21875,0.722222]},{\"at\":[0.0625,0.722222]}]},{\"time\":1,\"path\":[{\"at\":[0.0625,0.555556]},{\"at\":[0.375,0.555556]},{\"at\":[0.375,0.722222]},{\"at\":[0.0625,0.722222]}]}]"]
argv: MSYS_NO_PATHCONV=1 "$EXE" cli "$P" set /tracks/0/clips/0/shape/path_keys '[{"time":0,"path":[{"at":[0.0625,0.555556]},{"at":[0.21875,0.555556]},{"at":[0.21875,0.722222]},{"at":[0.0625,0.722222]}]},{"time":1,"path":[{"at":[0.0625,0.555556]},{"at":[0.375,0.555556]},{"at":[0.375,0.722222]},{"at":[0.0625,0.722222]}]}]'
```
측정: x40..139 → 40..189 → 40..239 (t=0, .5, 1). 폭 100 → 150 → 200, 왼쪽 변 고정.

boolean: `subtract`만 확인. 링 = 원 r40 − 원 r20 (120x120 캔버스). `J(shape(120,120,ellipse(60,60,40,40,120,120),fill=(120,220,160,255)))`로 바깥 원을 넣은 뒤:
```
MCP : ["set","/tracks/0/clips/0/shape/operands","[{\"path\":[{\"at\":[0.5,0.333333],\"in_handle\":[-0.092047,0],\"out_handle\":[0.092047,0]},{\"at\":[0.666667,0.5],\"in_handle\":[0,-0.092047],\"out_handle\":[0,0.092047]},{\"at\":[0.5,0.666667],\"in_handle\":[0.092047,0],\"out_handle\":[-0.092047,0]},{\"at\":[0.333333,0.5],\"in_handle\":[0,0.092047],\"out_handle\":[0,-0.092047]}],\"closed\":true}]"]
argv: MSYS_NO_PATHCONV=1 "$EXE" cli "$P" set /tracks/0/clips/0/shape/operands '[{"path":[{"at":[0.5,0.333333],"in_handle":[-0.092047,0],"out_handle":[0.092047,0]},{"at":[0.666667,0.5],"in_handle":[0,-0.092047],"out_handle":[0,0.092047]},{"at":[0.5,0.666667],"in_handle":[0.092047,0],"out_handle":[-0.092047,0]},{"at":[0.333333,0.5],"in_handle":[0,0.092047],"out_handle":[0,-0.092047]}],"closed":true}]'
set /tracks/0/clips/0/shape/boolean_op subtract          # script leaf로도 된다
```
측정: 중심은 배경, 띠만 (118,219,160)으로 칠해짐.

## 11. shape 효과 (그림자·글로우·블러)

`"effects":[{"kind":K,"enabled":true,"radius":R,"offset":[dx,dy],"color":[r,g,b,a],"amount":A}]`. 필드를 다 준다.

| 항목 | 값 |
|---|---|
| `kind` | `drop_shadow` `inner_shadow` `glow` `blur` 확인. `grain` `texture`는 확인 안 됨 |
| `radius` | 0..128 px |
| `amount` | 0..1 (항상 적는다) |
| `offset` | ±512 px, +y 아래 |
| 개수 | 최대 8 |
| 여백 | 캔버스 여백 ≥ radius + \|offset\|. 여백 0이면 그림자가 통째로 사라진다. 여백 40 → 카드 아래 (4,5,10)..(13,14,21) |

```
MCP : ["set","/tracks/0/clips/0/shape/effects","[{\"kind\":\"drop_shadow\",\"enabled\":true,\"radius\":16,\"offset\":[0,12],\"color\":[0,0,0,255],\"amount\":0.8}]"]
argv: MSYS_NO_PATHCONV=1 "$EXE" cli "$P" set /tracks/0/clips/0/shape/effects '[{"kind":"drop_shadow","enabled":true,"radius":16,"offset":[0,12],"color":[0,0,0,255],"amount":0.8}]'
```

| 효과 (160x100 카드, 여백 60) | 측정 |
|---|---|
| `drop_shadow` r16, offset [0,12], amount .8 | 카드 아래 (11,12,17), 배경 (20,21,30) |
| `glow` r20, color (87,193,255), amount 1 | 2 px 밖 (46,97,132), 22 px 밖 (25,42,59), 40 px 밖 = 배경 |
| `blur` r8, amount 1 | 가장자리 약 20 px가 부드러워짐 (1회) |
| `inner_shadow` r12, offset [0,8], amount .9 | 안쪽 위 (28,53,94), 중심 (79,131,233) (1회) |

- 효과가 생긴 뒤에는 leaf 수정이 된다: `set /tracks/0/clips/0/shape/effects/0/radius 8`. 범위 밖 → `AstraCut: Invalid clip <id>`(이유 안 나옴).
- 반투명 shape의 drop_shadow는 shape 알파만큼 약하게 채움 아래에 그려져 카드 속으로 비친다(보라 위 136→134). 유리 카드는 §12 방식을 쓴다.

## 12. 유리 카드 + 빼기 링 그림자

카드 400x240 r20, 여백 48 → 캔버스 496x336. 링 그림자 클립을 먼저(아래), 유리 카드를 나중에(위) 같은 위치에 둔다. §4 헬퍼를 쓴다.
```python
PW, PH = 1280, 720
M, CW, CH, R = 48, 400, 240, 20                 # 여백, 카드 크기, 모서리 반경 (px)
W, H = CW + 2*M, CH + 2*M                       # 496x336, 짝수
ring = shape(W, H, rrect(M, M+10, M+CW, M+CH+10, R, W, H), fill=(0, 0, 0, 255),      # 카드를 아래로 10 px 민 사각형
             boolean_op="subtract", operands=[{"path": obj(rrect(M, M, M+CW, M+CH, R, W, H)), "closed": True}],
             effects=[{"kind": "blur", "enabled": True, "radius": 14, "offset": [0, 0], "color": [0, 0, 0, 255], "amount": 1}])
glass = shape(W, H, rrect(M+0.5, M+0.5, M+CW-0.5, M+CH-0.5, R, W, H),               # 반 픽셀 경로 = 1 px 헤어라인
              fill=(255, 255, 255, 22), stroke=(255, 255, 255, 90), stroke_width=1)
S = "/tracks/0/clips/0"
cmds = []
for sh, extra in ((ring, [["set", S + "/opacity", "0.7"]]), (glass, [])):
    cmds += [["add-clip", "3", "new", "0"], ["set", S + "/duration", "2"], mcp_set(S + "/shape", sh),
             ["set", S + "/scale", str(scale11(W, H, PW, PH))],                        # 0.466667
             ["set", S + "/position_x", "-0.45"], ["set", S + "/position_y", "-0.3"]] + extra
print(J(cmds))                                       # MCP project_cli의 "commands" 값
# argv: for c in cmds: subprocess.run([EXE, "cli", P, *c], check=True)
```
- 측정: 카드 x152..551, y132..371. 헤어라인 y132, y371, x152, x551 (94..101). 내부 (35,36,43) = 그림자 없을 때와 같다.
- 카드 아래 (10,11,18) vs 배경 (14,15,24), +40 px 안팎에서 사라진다. 아래 변 안쪽 약 10 px에 약한 번짐(31..32 vs 35).
- 빼지 않은 블러 검은 카드를 깔면 유리 내부가 34→27로 어두워진다. 그래서 빼기 링을 쓴다.

### 12.1 서리 유리(뒤 배경 블러) + 그라데이션 테
아래에서 위로: 배경 `BG` → 흐린 배경 `BGB` → (숨은) 매트 `Mt` → 유리 `G` → 카드 내용.
1. `BGB` = 배경 PNG를 Pillow `GaussianBlur`로 흐린 복사본(1080p에서 시그마 약 28 px = 1.5 %W). `BG`와 같은 z·배율·부모·키. `"track_matte":{"source":<Mt clip id>,"kind":"alpha"}`.
2. `Mt` = 유리와 같은 경로의 불투명 사각형(fill `[255,255,255,255]`, `stroke_width` 0), 유리와 같은 위치·기울기·키. 매트로 쓰이면 자동으로 안 그려진다.
3. `G` = fill `[255,255,255,18–28]`, `stroke_width` 1.5, `stroke_style` `{"cap":"butt","gradient":{"mapping":{"linear":{"start":[0,0],"end":[1,1]}},"stops":[{"position":0,"rgba":[255,255,255,190]},{"position":0.45,"rgba":[255,255,255,30]},{"position":1,"rgba":[170,150,255,150]}]}}`(왼쪽 위 밝게 → 오른쪽 아래 보라).
- 결과: 평면과 3D 카메라(밀기·yaw·카드 기울기)에서 카드 안 배경이 프레임마다 흐렸고 테가 보였다(caps L2/t13). plan.py 렌더 확인(look-b 960: 궤도 yaw −14→10°, pitch 6→−4°, 밀기 0.12, 카드 yaw −12°에서 서리가 카드 모양에 맞게 남음. look-all: 카드 안 격자 점이 안 보임).
- 한계: 배경 평면만 흐려진다. 배경과 유리 사이 레이어는 유리 뒤에서 선명하다. 블러가 깊이·카메라 거리에 따라 바뀌지 않는다.
- 평면 샷이면 `/effects` 배경 블러 블록(`above` + `pen_clip` + `pen_mask`)도 된다. 카메라가 움직이면 마스크가 카드에서 벗어난다(effects.md §7.1).
- 빛 띠: 알파 22인 유리 면에는 LightSweep이 안 보인다(빛이 알파에 비례). 흐린 복사본 `BGB`에 GLSL 시간 스윕을 건다(effects.md §10.1, look-all f45·f55 렌더 확인).
- plan.py: 레이어 `"glass": true`(astracut-saas-motion plan-format.md §3.6).

## 13. 선명도 규칙

shape는 자기 W×H로 래스터화된 뒤 이미지처럼 리샘플된다. 200 px 원 둘레의 AA 픽셀 수(적을수록 선명, h264, 1회): 200 px 벡터 캔버스 그대로 861, 100 px 캔버스를 scale ×2 **1366**(눈에 띄게 흐림), Pillow 2x PNG(400 px)를 200 px로 773, Pillow 1x PNG 807.

- **W×H는 화면에서 가장 커질 때 크기(카메라 푸시, z 확대 포함)로 잡고, 평소에는 scale로 줄인다.** 픽셀 정렬된 직선 경계는 어느 경우나 딱딱하다.
- 예: `position_z` +2(+ = 가까이, 배율 `4.5/(4.5−z)` = ×1.8)까지 다가오는 200x120 카드 → 360x216 캔버스로 만들고 평소 scale = `scale11(360,216,PW,PH)/1.8`. z 공식은 depth-camera.md 참고.

## 14. 그림 파일로 대신하지 않는다

둥근 카드, 알약, 원, 선, 단색·그라디언트 바탕을 Pillow 등으로 .png로 그려 넣지 않는다. 벡터 도형이 그만큼 선명하고(위 표), 편집기에서 색과 크기를 고칠 수 있다. 그림 파일은 사진, 로고, 화면 캡처, 도형으로 못 그리는 질감에만 쓴다.

## 15. script로 shape 만들기

script 토크나이저는 `"`를 토글로만 쓰고 지운다(이스케이프 없음). 작은따옴표는 안 벗긴다. 대신 serde 배열형(필드 순서대로, 뒤쪽 생략 가능)과 한 단어 enum은 된다:
```
set /tracks/0/clips/0/shape [440,280]                                # 기본 shape 440x280 (흰 채움 + 흰 4 px 선)
set /tracks/0/clips/0/shape/path [[[0,0]],[[1,0]],[[1,1]],[[0,1]]]
set /tracks/0/clips/0/shape/fill [14,16,24,255]
set /tracks/0/clips/0/shape/stroke_width 0
set /tracks/0/clips/0/shape/closed false
set /tracks/0/clips/0/shape/stroke_style []                          # 기본 스타일
set /tracks/0/clips/0/shape/stroke_style/cap butt
set /tracks/0/clips/0/shape/repeat/count 5
set /tracks/0/clips/0/shape/boolean_op subtract
set /tracks/0/clips/0/blend Screen
```
taper·trim_keys·paint_keys의 배열형은 §5·§7·§9에 있다.
script로 처음부터 못 만드는 것: `gradient`, `effects`, grid/radial `layout`, 스트로크 그라디언트, 가짜 asset. `{}`도 거부된다(`Gradient`·`ShapeEffect`에 기본값이 없다). 우회는 둘이다.

**경로 1: 프로젝트 JSON 파일을 고친다.** 파일은 평범한 JSON이다. 고친 뒤 `get`, `script`, 내보내기가 그대로 된다. GUI가 MCP로 열려 있으면 파일을 다시 읽으면서 revision이 바뀐다(mcp.md).
```python
import json
d = json.load(open(P, encoding="utf-8"))
clip = lambda cid: next(c for t in d["tracks"] for c in t["clips"] if c["id"] == cid)
clip(6)["shape"]["gradient"] = {"kind": "radial", "from": [255, 255, 255, 255], "to": [0, 0, 255, 255], "angle": 0}
clip(8)["shape"]["repeat"]["layout"] = {"grid": {"columns": 3}}
json.dump(d, open(P, "w", encoding="utf-8"))
```
측정: 방사형 사각형 중심 흰색, 가장자리 빨강(이후 leaf로 `to [255,0,0,255]`). 그리드 9개, 3열.

**경로 2: 템플릿 하나를 argv/MCP로 만들고 script에서 복제한다.** 아래 id는 경로 1의 예 기준이다(클립 6 = 그라디언트 템플릿, 8 = 그리드).
```
duplicate-clip 6          -> {"clip":9}     같은 트랙, 원본 끝에 붙음(프로젝트가 길어진다)
add-track video           -> {"track":10}   /tracks/0에 들어감
move-clip 9 0 10          -> {"moved":9}    CLIP START [TRACK]
set /tracks/0/clips/0/position_x 0
set /tracks/0/clips/0/shape/gradient/kind linear
set /tracks/0/clips/0/shape/gradient/from [0,255,0,255]
```
측정: 사본은 초록→파랑 (0,249,5)/(0,123,129)/(0,0,251), 원본 방사형은 그대로.

## 16. 블렌드 · 투명 내보내기 · 클립 키

블렌드: `set /tracks/T/clips/C/blend Screen` (script 됨). 이름: `Normal Brighten Screen Darken Overlay HardLight Multiply SoftLight ColorDodge LinearBurn ColorBurn`. 회색 100 위 Screen → (108,109,114), 이론 (108,110,115). 11개 전체 측정은 effects.md 참고.

투명 내보내기: 배경 클립 없이 내보낸다.
```
"$EXE" --project "$P" --export OUT.webm --transparent
ffmpeg -v error -c:v libvpx-vp9 -i OUT.webm -vf "select=eq(n\,0)" -fps_mode passthrough -frames:v 1 -pix_fmt rgba f0.png
```
측정: VP9 `alpha_mode=1`. 배경 (0,0,0,0), fill `[255,255,255,26]` → (255,255,255,26), 경계 딱딱함. 알파는 `-c:v libvpx-vp9`를 `-i` 앞에 두고 읽었다. `.mp4`에 `--transparent`는 실패한다(keys-curves.md).

클립 키는 shape에 관련된 것만 적는다(곡선·그룹은 keys-curves.md, 깊이는 depth-camera.md 참고). `key CLIP TIME PROP VALUE`, TIME은 타임라인 초이고 클립 로컬로 저장된다.

| PROP | 단위 | 측정 |
|---|---|---|
| `opacity` | 0..1 | 0.5 → 배경과 색의 중간 |
| `x`, `y` | 화면 절반 = 1, +y 아래 | x -0.6→0.6: 중심 256→640→1024 |
| `scale` | **절대** `clip.scale`(배수 아님), 선형 | 100/720→200/720: t=.3/.5/.6에 130/150/160 px |
| `width`, `height` | 늘이기 배수, **중심** 기준 | width 1→2: 100 px 사각형 x590..689 → x540..739 |
| `rotate_z` (`rotate`도 받음) | 도, + = 시계 방향 | 0→90, t=.3에 27° |
| `pivot_x`, `pivot_y` (키 이름. 고정값 필드는 `anchor_x`, `anchor_y`) | 원본 크기 비율, -0.5 = 왼/위 끝 | 회전 중심만 옮긴다. width 1→2는 `pivot_x` 키 -0.5나 `anchor_x` -0.5여도 x540..739로 중심 기준 |

- 고정 피벗은 `set /tracks/T/clips/C/anchor_x -0.5`로 건다. `set …/pivot_x`는 ``unknown field `pivot_x` ``로 실패한다(depth-camera.md).
- shape 팝인: `key ID T scale` 값 = 1:1 scale × 배율(예: 500 px 원 0.8×→1× = 0.555556 → 0.694444).
- 모서리 고정 성장: `width` 키와 `x` 키를 같이 주거나 `path_keys`(§10).
- 곡선: `set /tracks/T/clips/C/keyframes/K/curve [0.42,0,0.58,1]`(K→K+1). x가 t=.25에 12.8%, t=.5에 49.7%.
- 3D: 고정 필드 `yaw 40`(키는 `rotate_y`) → 200x120 카드가 156 px 폭, 왼쪽 변 높이 104, 오른쪽 140(+yaw = 오른쪽이 가까움). 고정 필드 `pitch 40`(키는 `rotate_x`) → 위 변 폭 220, 아래 180(+pitch = 위가 가까움).
- 깊이가 트랙 순서보다 우선한다(`position_z` + = 가까이). 전체 화면 배경을 z 0에 두면 z<0(더 먼) 카드는 배경 뒤에 숨어 안 보인다. 배경을 `position_z -2` + `scale 1.6`으로 보낸다(scale 없이는 화면 모서리가 검게 빈다).

## 17. 조립 순서 (검증된 장면)

2 s 장면(배경, Screen 원, 유리 카드 페이드인, trim 선, 점 5개 스태거, 그라디언트 알약)을 이 순서로 만들었다. script rc 0, 측정값은 위 각 절과 같았다.
1. `new 1280 720 60` → §1 Route B의 asset 하나(아래의 3은 그 id다). `edit`을 쓰면 이 단계 없이 `shape` 줄로 만든다.
2. 배경: `add-clip 3 1 0`(clip 4, 메인 트랙 = 맨 아래) → `duration 2` → `shape [1280,720]` → `path [[[0,0]],[[1,0]],[[1,1]],[[0,1]]]` → `fill [14,16,24,255]` → `stroke_width 0` → `scale 1`.
3. 요소마다 아래에서 위 순서로: `add-clip 3 new 0`(clip 6, 8, 10 …) → `duration` → `shape [W,H]`·`path`·`fill`·`stroke_width` → `scale`(1:1 × 배율) → `position_x/y` → `key ID …`. 여기까지 script 파일 하나로 된다.
4. JSON 객체 값(effects, gradient …)은 script 뒤에 MCP/argv로 넣는다. 요소를 n개 넣었으면 k번째(1부터) 요소는 `/tracks/{n-k}`, 배경은 `/tracks/{n}`이다.
5. 내보내고 프레임을 뽑아 확인한다(§0).

측정: 선(`trim_keys [[0.4,0,0,0,[0.42,0,0.58,1]],[1.2,0,1,0]]`)은 0.4 s까지 없음, 0.5 s x360..377, 0.8 s x360..639(정확히 절반), 1.2 s 이후 x360..919. 카드(opacity·y 키 0→0.4 s)는 0.2 s에 반투명·18 px 아래, 0.4 s 이후 헤어라인 y240/y479/x440/x839, 내부 (34,35,42). 원(scale 키 0.555556→0.694444)은 지름 400 → 420(0.2 s) → 500(1.2 s), Screen 색 (131,116,254). 알약 x520..759, y306..353, (87,190,254) → (103,148,254) → (122,108,255).

## 안 되는 것 / 확인 안 된 것

| 항목 | 상태 | 오류·증상 | 대안 |
|---|---|---|---|
| script 줄에 JSON 객체(gradient·effects·스트로크 그라디언트·가짜 asset), `{}` | FAILED | `that value does not fit there: invalid type: string "{kind:linear,from:[255,0,0,255],...}", expected struct Gradient` | MCP, argv, §15 경로 1·2 |
| script `set …/repeat/layout grid` | FAILED | `invalid type: unit variant, expected struct variant` | argv/MCP로 객체, 이후 `repeat/layout/grid/columns N` |
| script 작은따옴표 `set /next_id '1000'` | FAILED | `invalid type: string "'1000'", expected u64` | 따옴표 없이 |
| `/next_id` 없이 가짜 asset | FAILED | `Next identifier must exceed all used identifiers and leave allocation space` | `set /next_id 1000` 먼저 |
| asset 항목 없이 `add-clip 900` | FAILED | `Media asset does not exist` | Route A 또는 `/assets` 먼저 |
| 범위 밖 (width 4096, stroke_width 2000, effect radius 500) | FAILED | `AstraCut: Invalid clip <id>` (이유 없음) | §2·§11 범위 |
| effect `kind shadow` | FAILED | ``AstraCut: that value does not fit there: unknown variant `shadow`, expected one of `inner_shadow`, `drop_shadow`, `blur`, `grain`, `texture`, `glow` `` | `drop_shadow` |
| blend `Lighten` | FAILED | ``unknown variant `Lighten`, expected one of ...`` | `Brighten` |
| 여백 0 + 그림자·글로우 | 조용히 안 보임 | 캔버스 밖이 잘림 | 여백 ≥ radius + \|offset\| |
| 유리 카드에 drop_shadow | 비쳐 보임 | 카드 안이 어두워짐 | §12 빼기 링 |
| 작은 캔버스를 scale로 확대 | 흐림 | AA 861 → 1366 | §13 |
| z 0 배경 + z<0 카드 | 안 보임 | 깊이가 트랙 순서보다 우선 | 배경 `position_z -2`, `scale 1.6` |
| 고정값 `set …/pivot_x` | FAILED | ``unknown field `pivot_x`, expected one of ...`` | `anchor_x`, `anchor_y` (`pivot_x`는 `key` 속성 이름) |
| Git Bash에서 `MSYS_NO_PATHCONV` 없이 | FAILED | `AstraCut: nothing at C:/Program Files/Git/tracks/0/clips/0/scale` | `MSYS_NO_PATHCONV=1` |
| 없는 포인터 | FAILED | `AstraCut: nothing at /tracks/99/clips/0/shape` | `info`로 인덱스 확인 |
| 클립 없이 내보내기 | FAILED | `AstraCut: Add at least one clip before exporting` | |
| `"$EXE" cli P help` | FAILED | ``AstraCut: unknown command help; see `starcut cli help` `` | `"$EXE" cli help` (프로젝트 없이) |
| MCP `script`, `export` | FAILED | `Unsupported project command: export` | headless `--export`, 명령은 배열로 |
| `.mp4`에 `--transparent` | FAILED | `AstraCut: Transparent exports require a .webm filename` | `.webm` |
| gradient `angular`, `diamond` | 확인 안 됨 | | `linear`, `radial` |
| 효과 `grain`, `texture` | 확인 안 됨 | | |
| 정적 `trim_start`/`trim_end`, `trim_offset` | 확인 안 됨 | | `trim_keys` |
| `view_scale` | 확인 안 됨 | | |
| `fill_stop_keys`, `stroke_stop_keys` | 확인 안 됨 | | |
| 방사형 스트로크 그라디언트 mapping | 확인 안 됨 | | `linear` mapping |
| repeat 사본별 `rotation`/`scale`/`opacity` | 확인 안 됨 | | 클립 여러 개 |
| `repeat.time_offset`이 trim·path 키도 늦추는지 | 확인 안 됨 | `paint_keys`로만 측정 | 클립 여러 개 + 시작 시간 차이 |
| `boolean_op` `subtract` 외 | 확인 안 됨 | | |
| 원형 repeat의 시작 방향(`start_angle` 0의 위치) | 확인 안 됨 | 6개 대칭 배치라 구분 못함 | 첫 렌더로 확인 |
| shape 값을 MCP로 보낸 픽셀 측정 | 부분 확인 | 경로(따옴표 유지)는 mcp.md에서 확인, shape 픽셀은 argv로만 측정 | 첫 렌더로 확인 |
| MCP `run_project_batch` | 확인 안 됨 | 이 서버 도구 목록에 없음 | `project_cli` |
| 대화형 그리기 도구(`shapes_ui`) | GUI-ONLY | 렌더와 무관 | JSON으로 만든다 |
| 소수 `width`/`height` | FAILED | `set /tracks/5/clips/0/shape {"width":347.495…` → `expected u32` | 반올림한 정수 |
