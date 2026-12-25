# 깊이·카메라·3D: layer camera, 시차, null, 카드 기울기
측정 기준은 `live-7e82c83ebe8c` 빌드, 2026-12-17이다. 내보낸 mp4 프레임을 픽셀로 잰 값만 적었다.
따로 적지 않으면 캔버스는 1280x720 @60이고, 사각형은 80 px다(캔버스 크기 투명 PNG 가운데의 160 px 사각형을 scale 0.5로).
`$EXE`는 스테이징된 실행 파일이다: `%LOCALAPPDATA%\AstraCut\MCP\bin\live-<sha>\starcut.exe` (Git Bash: `EXE="$LOCALAPPDATA/AstraCut/MCP/bin/live-<sha>/starcut.exe"`).
무엇을 언제 움직일지(타이밍·이징·깊이 배치)는 `astracut-saas-motion` 스킬이 정하고, 이 파일은 그 수단만 다룬다. §1의 ZOOM·Z·평면 모드 PITCH/YAW 수치, §4 focal·wiggle·shutter, §6 스포트라이트, §8 텍스트 3D 수치는 한 번만 측정했다(재검증 안 함). 안 되는 것과 확인 안 된 것은 맨 끝 표에 있다.

## 핵심 요약 (자주 틀리는 것)
- `layer_camera`를 켜지 않으면 카메라는 다 그린 평면 그림을 움직인다. 깊이별 시차가 없다.
- `/motion`은 기본값이면 파일에 없다. `set /motion/layer_camera true`는 `nothing at /motion/layer_camera`로 실패한다. `/motion`을 통째로 set 한다.
- `script` 줄에는 JSON 객체를 못 넣는다(큰따옴표가 지워진다). script에서는 배열 형식 `set /motion [true,[false,72,0,1,0,0]]`을 쓴다. null·부모·camera_parent·클립 Blur는 argv나 파일 편집으로 넣는다(확인됨). MCP도 같은 JSON 문자열을 넘기지만 이 값들은 MCP로 돌려 보지 않았다.
- `camera`는 인자 8개를 다 준다: `camera T ZOOM X Y TURN Z PITCH YAW`. Z/PITCH/YAW를 빼면 그 시각의 보간값을 물려받는다.
- `position_z` +는 가까이(크게)다. 범위는 −4..4. z가 하나라도 다르면 트랙 순서가 아니라 깊이 순서로 그린다. 배경이 z 0이면 음수 z 카드는 배경 뒤로 숨는다.
- 넓은 렌즈(작은 focal)에서는 z ≥ 4.5·focal/72인 레이어가 사라진다.
- 카메라 곡선은 구간 **시작** 키에 건다. `/camera/keys/0/curve`가 키 0→1 구간을 바꾼다.
- 회전 부호가 서로 다르다. 카메라 TURN + = 내용 반시계, null rotation + = 시계. 가까워지는 가장자리: 카메라 YAW + = 왼쪽, 카메라 PITCH + = 아래(둘 다 평면 모드), 클립 yaw + = 오른쪽, 클립 pitch + = 위.
- null을 넣기 전에 `set /next_id`를 올린다. 클립 피벗 필드는 `anchor_x`/`anchor_y`다. `pivot_x`는 `key` 속성 이름일 뿐이다.
- 렌즈 DOF(조리개·보케)는 없다. 깊이마다 클립 `vfx` Builtin Blur를 걸고 strength 키로 초점을 옮긴다(§9, 3D 장면에서 렌더 확인).
- shutter는 서브샘플 5개라 화면 속도가 1920 기준 약 32 px/프레임(960에서 16)을 넘으면 잔상 5겹이 보인다. 50 px 안팎 글자의 획은 약 16 px/프레임부터 줄무늬로 겹친다. 휩에는 `/effects` 방향 블러를 그 프레임에만 더한다(§4 shutter).

## 0. 경로·형식·좌표
| 경로 | 명령 모양 | JSON 객체 값 | 비고 |
|---|---|---|---|
| MCP `project_cli` (주 경로) | `["set","/motion","{\"layer_camera\":true}"]` | 됨, 따옴표 유지 | GUI를 `--mcp-editor --project ABS`로 먼저 띄워야 하고 편집 batch마다 최신 `revision`이 필요하다. `script`·`export`는 없다. mcp.md 참고 |
| 헤드리스 argv | `MSYS_NO_PATHCONV=1 "$EXE" cli P set /motion '{"layer_camera":true}'` | 됨, 작은따옴표로 감싼다 | `MSYS_NO_PATHCONV=1`이 없으면 Git Bash가 `/motion`을 Windows 경로로 바꾼다 |
| script 파일 | `MSYS_NO_PATHCONV=1 "$EXE" cli P script steps.txt` | 안 됨 | 한 줄이 실패하면 전체가 취소되고 아무것도 저장 안 된다 |

- 숫자, 숫자 배열, bool, 한 단어 값은 세 경로 모두 같은 단어다. `set /camera/keys/0/curve [0.16,1,0.3,1]` = MCP `["set","/camera/keys/0/curve","[0.16,1,0.3,1]"]` = argv `... set /camera/keys/0/curve [0.16,1,0.3,1]`.
- MCP 호출 전체 모양: `{"project":"C:/abs/P.starcut.json","revision":"<최신>","commands":[[...],[...]]}`. 에러 접두는 헤드리스 `AstraCut: `, MCP `Command N failed: `다.
- 이 파일의 MCP 형태는 argv와 같은 문자열이다. MCP로 직접 돌려 본 JSON 객체 값은 `/motion` layer_camera뿐이다(`camera`·`camera-key`·`key`도 MCP로 확인, mcp.md). rig·null·camera_parent·스포트라이트·effect 값은 argv와 script로 확인했다.
- script의 큰따옴표는 단어 묶기만 하고 지워진다. `add-text "Ship faster with Astra" 0 3.5`는 된다. 안 묶은 여러 단어 값은 오류 없이 첫 단어만 저장된다(`set /overlays/0/font Inter Display` → `"Inter"`, rc 0).
- `set`은 마지막 한 단계만 새로 만든다. 부모가 없으면 `nothing at ...`. 기본값 필드는 JSON에서 빠지므로 새 프로젝트에는 `/motion`이 없고, `set /motion [true]` 뒤에도 기본 rig는 빠져 있다.
- `set /motion ...`은 `/motion` 전체(rig, null, 스포트라이트 포함)를 바꾼다. 필요한 것을 한 값에 다 넣는다.

### `/motion` 배열 형식 (script에서 쓰는 serde 순서)
```
set /motion [LAYER_CAMERA,[ONE_NODE,FOCAL_MM,WIGGLE,FREQUENCY,SHUTTER,OFFSET],[SPOT,...]]
SPOT = [enabled,[px,py,pz],[tx,ty,tz],intensity,cone_angle,feather,[r,g,b,a],inverse_square]
```
- 뒤쪽 필드는 빼면 기본값이 된다. `set /motion [true]` = layer_camera만 켬. 배열 형식은 그냥 값이라 argv에서도 된다(`set /motion [true]` 확인). MCP에서는 같은 문자열 `["set","/motion","[true]"]`이다.
- 실제로 돌린 줄: `[true]`, `[true,[false,72,0,1,0,0]]`(기본 rig), `[true,[true,72,0,1,0,0]]`(one-node), `[true,[false,24,0,1,0,0]]`(24 mm), `[true,[false,72,40,2,180,0]]`(wiggle 40, 2 Hz, shutter 180).
- rig를 만든 뒤 필드 하나씩 고치기(script, 확인됨): `set /motion [true]` → `set /motion/rig [true]` → `set /motion/rig/focal_mm 50`. 결과는 one_node true, focal 50, 나머지 기본값이다.
- 문자열 키가 필요한 값(nulls, parents, camera_parent가 쓰는 null, 클립 effect)은 배열 형식이 없다(§5, §9).

### 좌표·ID·시간
- 위치 원점은 화면 중앙이다. +x 오른쪽, +y 아래, 1.0 = 화면 절반. 카메라 X/Y, null x/y도 같은 단위다.
- 이미지는 캔버스에 맞춰진다(contain). 1280x720에서 400x240 PNG가 scale 1일 때 1200x720이 된다. 캔버스 크기 투명 PNG 가운데에 카드를 그리면 scale 1 = 1:1 픽셀이다.
- `import`는 asset id, `add-clip`은 clip id를 출력한다. `add-clip A new`는 새 트랙(id 하나 사용)을 `/tracks/0`(맨 위)에 넣는다. 그때마다 기존 트랙 index가 하나씩 밀린다.
- 이미지 기본 길이는 5초다. `trim-clip CLIP 0 DUR`로 줄인다.
- `key CLIP TIME ...`의 TIME은 타임라인 초이고, 클립 기준으로 저장된다(2.8초에 시작한 클립에 2.8/3.2/3.6 → 0/0.4/0.8).

### 내보내기·프레임 확인
```bash
MSYS_NO_PATHCONV=1 "$EXE" --project P.starcut.json --export out.mp4
ffmpeg -v error -i out.mp4 -vf "select=eq(n\,180)" -fps_mode passthrough -frames:v 1 f180.png
```
- 걸린 시간: 720p 짧은 테스트 약 7초, 1080p 3.5초 영상 10–20초(다른 작업이 GPU를 쓰면 50–100초). 여기 ffmpeg(9.0.2)에는 `-vsync`가 없어서 `-fps_mode passthrough`를 쓴다.

## 1. 프로젝트 카메라 `/camera`
필드는 `zoom x y z pitch yaw rotation keys[]`다.

```
camera TIME ZOOM X Y TURN Z PITCH YAW
camera-key TIME
camera-unkey TIME
```
- `cli help`에는 인자 5개만 나오지만 8개가 된다. 키에 z/pitch/yaw가 저장된다.
- 키가 없을 때 `camera T ...`는 타임라인 전체의 고정 카메라를 바꾼다(`get /camera` → `{"rotation":0,"x":0,"y":0,"zoom":1.5}`, 키 없음).
- 움직이려면 `camera-key 0`으로 지금 값을 키로 만들고 `camera T ...`로 키를 더하거나 바꾼다. 키는 시간순으로 정렬된다.
- 인자를 빼면 보간값을 물려받는다. `camera 3 1 0.1 0 0`은 z 0.2와 yaw −5를, `camera 0.5 1 0.1 0 0`은 곡선이 적용된 z 0.12589를 물려받았다. 항상 8개를 준다.
- 마지막 키에 `camera-unkey`를 하면 그 값이 고정 카메라가 된다.
- MCP: `["camera-key","0"]`, `["camera","3","1","0","0","0","0.10","0","-3"]` → 응답 `{"camera":{...}}`.

| 인자 | 단위 | 부호 | 측정 (1280x720) |
|---|---|---|---|
| ZOOM | 배율, 화면 중심 기준 | | 2 → 400x240 사각형이 798x478 |
| X | 화면 폭의 절반 | + → 내용이 **왼쪽** | 0.5 → −320 px, 0.2 → −128 px |
| Y | 화면 높이의 절반 | + → 내용이 **위로** | 0.5 → 위로 180 px |
| TURN | 도 | + → 내용이 **반시계** | 30 → 점 (+320,0)이 (+277,−160) |
| Z | 눈 거리의 비율, 배율 1/(1−z) | + → 앞으로(확대) | 0.5 = zoom 2와 같은 픽셀. 범위 검사 없음(`set /camera/z 1.2` 받음). z ≥ 1이면 눈이 평면을 지난다. 실제 상한은 가장 가까운 레이어가 정한다: 레이어 z/4.5 ≥ F·(1 − Z)이면 그 레이어가 사라진다(§2 기하) |
| PITCH | 도 | + → **아래** 가장자리가 가까워짐 | 30(평면 모드) → 높이 240→207, 위/아래 폭 390/408 |
| YAW | 도 | + → **왼쪽** 가장자리가 가까워짐 | 30(평면 모드) → 폭 400→346, 왼/오 높이 250/230 |

PITCH/YAW 수치는 layer_camera가 꺼진 평면 모드 값이다. 켜면 rig에 따라 궤도 또는 팬이 된다(§4).

### 곡선 (이징)
```
set /camera/keys/0/curve [0.16,1,0.3,1]
```
- MCP: `["set","/camera/keys/0/curve","[0.16,1,0.3,1]"]`. 값은 CSS cubic-bezier `[x1,y1,x2,y2]`다.
- 구간 **시작** 키에 건다. `keys/N/curve`는 키 N→N+1 구간을 이징한다. N은 시간순 위치이므로 키를 다 넣은 뒤 건다.
- `[0,0,0.2,1]`: 25/50/75% 시점 진행도 .566/.836/.962 (bezier 계산 .578/.839/.964).
- `[0.16,1,0.3,1]`: 1/6, 1/3, 1/2, 2/3 시점 진행도 .696/.898/.968/.995 (계산 .686/.903/.972/.994).
- 같은 키를 `camera T ...`로 다시 써도 곡선은 남는다.
- 값 검사가 없다(`[1.5,0,0.3,1]`도 받음). x1, x2는 0..1로 쓴다.

### layer_camera가 꺼져 있으면
카메라는 다 그린 평면 그림을 움직인다. push·pan이 모든 깊이에 똑같이 걸린다(전부 ×1.176, 전부 −128 px). 시차가 없다.

## 2. layer_camera: 레이어별 원근과 시차
| 경로 | 켜기 |
|---|---|
| MCP | `["set","/motion","{\"layer_camera\":true}"]` |
| argv | `MSYS_NO_PATHCONV=1 "$EXE" cli "$P" set /motion '{"layer_camera":true}'` |
| script | `set /motion [true]` |

켠 뒤에 끄려면 `set /motion/layer_camera false`를 쓴다(mcp.md). 측정 장면: 파랑 z −2 (x −0.5), 초록 z 0, 빨강 z +2 (x 0.25).

| 레이어 | push Z 0→0.15, 평면 | push, layer_camera | 식 예측 | pan X 0.2, 평면 | pan, layer_camera |
|---|---|---|---|---|---|
| 파랑 z −2 | ×1.17 | ×1.11 (54→62 px) | 1.116 | −128 px | −89 px |
| 초록 z 0 | ×1.175 | ×1.175 (80→94) | 1.176 | −128 | −128 |
| 빨강 z +2 | ×1.18 | ×1.37 (144→197) | 1.368 | −128 | −230 |

### 기하 (위 측정과 일치)
L = 캔버스 긴 변(px), W = 폭, F = focal_mm/72.

- 눈과 z=0 평면 사이 거리: D = 2·L·F px. position_z 1 = 깊이 2L/4.5 px (1920에서 853 px).
- z 레이어까지 거리 d = D − z·2L/4.5. 화면 배율 = D/d = F/(F − z/4.5).
- 72 mm에서는 이 값이 평면 모드 배율 4.5/(4.5−z)와 같다. 그래서 layer_camera를 켜도 정지 구도는 안 바뀐다.
- 카메라 Z = p이면 눈이 p·D 앞으로 간다. 레이어 배율은 d/(d − p·D), z=0 평면은 1/(1−p).
- 카메라 X = x이면 레이어가 −x·(W/2)·D/d 만큼 움직인다.
- 목표 배율 s를 주는 z = 4.5·F·(1 − 1/s). 72 mm에서 s 1.2 → z 0.75.

## 3. 레이어 깊이 `position_z`와 그리기 순서
```
set /tracks/T/clips/C/position_z -1
set /overlays/N/position_z 0.4
key CLIP TIME z VALUE
```
- MCP: `["set","/tracks/0/clips/0/position_z","-1"]`, `["key","7","1","z","1"]`.
- 범위는 −4..4이고 4는 된다. 밖이면 클램프 없이 `Invalid clip <CLIP_ID>`(예: `Invalid clip 10`)로 실패한다.
- 새 텍스트에는 `position_z` 필드가 없다(`get` → `nothing at /overlays/0/position_z`). `set`은 된다.
- 위치도 화면 중심 기준으로 같은 배율이 걸린다. x 0.25 + z +2 → +287.5 px (z 0이면 +160).
- `key 7 0 z 0` + `key 7 1 z 1`: 크기 80→104 px, y 오프셋 180→231 px.
- 배율 4.5/(4.5−z): z −3 → 0.600, −2 → 0.692, −1 → 0.818, +0.4 → 1.098, +0.8 → 1.216, +1 → 1.286, +2 → 1.800.
- 측정: z −2 → 80→54–55 px, z +2 → 80→144 px, 텍스트 z +1 → ×1.287.

### 그리기 순서
- z가 모두 같으면 트랙 순서다. `/tracks/0`(맨 위 트랙)이 `/tracks/1` 위에 그려진다.
- z가 하나라도 다르면 깊이 정렬이다. z가 큰 것이 위에 온다. 평면 모드와 layer_camera 모두 같다.
- 측정: 아래 트랙의 빨강 z +0.5가 위 트랙 파랑을 완전히 덮었다. 위 트랙 파랑 z −0.5는 빨강 뒤로 갔다.
- 정렬 값은 레이어마다 하나다(소스 src/model.rs `depth_order`, src/motion.rs `depth`): 부모 null 사슬과 자기 `position_z`로 계산한 레이어 **원점**의 눈 깊이. 클립 자기 x·y와 pitch/yaw는 빼고 계산한다. 값이 같으면 원래 순서를 지키고, effect 단계와 전환·캔버스가 있는 클립에서 정렬 구간이 끊긴다. 그래서 서로 다른 null에 달린 레이어는 null 이동·기울기에 따라 z와 반대로 그려질 수 있다(렌더 확인: saas-motion chat-bubbles v5에서 스크롤한 말풍선 z 0.03이 다른 rig의 헤더 z 0.05 위에 그려짐). plan.py check가 이런 겹침을 경고한다.
- 그래서 배경부터 뒤로 민다(z −3 + scale 2.0, §10). 배경이 z 0이면 음수 z 카드가 안 보인다(shapes-cards.md).

## 4. rig: 초점거리, one-node/two-node, 흔들림, 셔터
| 필드 | 기본 | 범위·단위 | 뜻 |
|---|---|---|---|
| `one_node` | false | bool | false = 목표점 둘레 궤도(two-node), true = 제자리 회전(팬) |
| `focal_mm` | 72 | 8..400 mm | 작을수록 깊이 과장, 클수록 평평 |
| `wiggle` | 0 | 1920 기준 px (600은 에러) | 손떨림 크기 |
| `frequency` | 1 | Hz | 흔들림 속도 |
| `shutter` | 0 | 0..360° | 카메라·null 움직임 모션 블러 |
| `offset` | 0 | | 0으로 둔다 |

| 경로 | 예: focal 50 |
|---|---|
| script | `set /motion [true,[false,50,0,1,0,0]]` |
| MCP | `["set","/motion","{\"layer_camera\":true,\"rig\":{\"one_node\":false,\"focal_mm\":50,\"wiggle\":0,\"frequency\":1,\"shutter\":0,\"offset\":0}}"]` |
| argv | `MSYS_NO_PATHCONV=1 "$EXE" cli "$P" set /motion '{"layer_camera":true,"rig":{"one_node":false,"focal_mm":50,"wiggle":0,"frequency":1,"shutter":0,"offset":0}}'` |

- JSON rig는 일부 필드만 써도 된다(`"rig":{"one_node":true}` 확인). 빠진 필드는 기본값이다.
- 범위 밖이면 `Invalid camera lens or shake`(focal 5, wiggle 600).

### focal_mm
고정 중립 카메라, 기준 80 px. z 0 초록은 모든 focal에서 80 px로 그대로다(z=0 구도 유지). 레이어는 z < 4.5·focal/72여야 그려지고, 넘으면 오류 없이 사라진다.

| focal | 파랑 z −2 | 빨강 z +2 |
|---|---|---|
| 24 | 34 px | 안 그려짐 (눈 뒤: z ≥ 4.5F = 1.5) |
| 36 | 42 px (예측 42) | 화면 밖 (예측 ×9 = 720 px) |
| 72 | 55 px | 144 px |
| 135 | 64 px (예측 64.7) | 104 px (예측 105) |
| 200 | 68 px (예측 69) | 95 px |

### two-node(기본) 궤도 vs one-node 팬
- two-node(`one_node:false`)는 z=0 평면의 목표점 둘레로 눈이 돈다.
  - YAW +: z 0 레이어는 가운데에 남고 폭만 cos만큼 준다(yaw 15: 80→77). 먼 레이어는 왼쪽, 가까운 레이어는 오른쪽으로 간다(눈이 왼쪽으로 돈다).
  - PITCH +: 가까운 레이어는 위로, 먼 레이어는 아래로 간다(눈이 아래로 간다).
- one-node(`one_node:true`)는 제자리에서 돈다. 모든 레이어가 같이 움직이는 팬이고 시차가 없다.
  - YAW +5 → 전부 **왼쪽** 약 224 px. PITCH +5 → 전부 **아래** 약 224 px.
  - 이동량은 1280에서 2L·tan(각)과 맞는다(2560·tan5 = 224, yaw 15 → 약 680 px로 화면 밖).

two-node 측정(1280, 사각형 z −0.6/0/+0.6, x −0.45/0/+0.45):

| 움직임 | 먼 레이어 | z 0 | 가까운 레이어 |
|---|---|---|---|
| YAW −15 → +15 (1초) | −170 px | 중심 639.5±1, ±15에서 폭 77 | +181.5 px |
| PITCH +10 | +53 px (아래) | 그대로 | −68 px (위) |

- 위 크기(z ±0.6, |x| ≤ 0.45)로는 ±15° sweep에서 1280 화면 밖으로 안 나갔다. z ±2면 같은 sweep에서 앞뒤 레이어가 화면 밖으로 나갔다.
- script 예(two-node 궤도, 위 측정): `set /motion [true]`, `camera-key 0`, `camera 0 1 0 0 0 0 0 -15`, `camera 1 1 0 0 0 0 0 15`.

### wiggle / frequency
- wiggle 40, frequency 2: 1280에서 중심이 ±22 px 안에서 부드럽게 흔들렸다. 최대치는 wiggle·L/1920 = 26.7 px다. value noise라 매번 같은 결과가 나온다(결정적).
- script: `set /motion [true,[false,72,40,2,180,0]]` (shutter 180 포함).

### shutter
- layer_camera가 켜져 있어야 한다. 소스 기준으로 카메라와 null 움직임만 블러한다. 서브샘플은 5개다.
- 180°, 팬 속도 21.3 px/프레임: 가장자리 램프 11 px(프레임당 이동의 절반). 정지 프레임은 1 px.
- 5샘플이라 샘플 간격 = 속도 × (shutter/360) / 4. 간격이 선 굵기·무늬보다 커지면 매끈한 번짐 대신 겹친 복사본이 된다. 측정: 960에서 100 px/프레임 상당일 때 4 px 선이 51/255 복사본 5개, 6 px 간격(caps C2/t17). 16 px/프레임(960) ≈ 32 px/프레임(1920)부터 보인다(caps). plan.py 렌더 확인: 960 캔버스, 셔터 180, null에 실린 알약 83 px/프레임 → 또렷한 복사본 5개(look-all f172). 휩 입장 13–27 px/프레임 구간(f121–f126)에서도 가는 선이 겹쳐 보였다(f123). 1080 렌더(셔터 180): 글자 "Focus"(Inter SemiBold 52 px 카드 글자, 레이어 크기 그대로)가 프레임당 19–22 px 움직일 때 줄무늬 복사본, 14 px에서는 깨끗했다(plan.py cost/nolut-1080 f107–f110). 그래서 글자에는 1920 기준 16 px/프레임을 기준으로 둔다.
- 대책: 휩 정점 둘레(화면 속도 ≥ 16 px/프레임·1920 기준 구간, 최소 6, 최대 20프레임)에 `/effects` 24탭 방향 블러(effects.md §10.4)를 `strength` 키로 그 프레임의 속도 비율만큼 건다. 길이 = 속도 × max(shutter,180)/360. 렌더 확인: look-all f117·f119 매끈한 번짐, 1080 whip2-1080 f106–f108 줄무늬가 사라짐(창을 32 px/프레임까지만 두었을 때는 남음). 비용은 960에서 0.5 s/프레임(caps L17)이라 휩 프레임에만 둔다. 1080에서 창을 6프레임(색수차 4프레임) 늘리니 내보내기가 1.4 s 늘었다(측정). plan.py `look.whip_blur`.
- 클립 키 움직임의 블러는 클립 `enhance/motion_blur`를 쓴다(effects.md).

## 5. Null·부모·camera_parent
- `/motion/nulls` = `{"ID":{"name":..,"parent":ID?,"pose":Camera}}`, `/motion/parents` = `{"레이어ID":nullID}`(클립 id나 텍스트 id), `/motion/camera_parent` = null ID.
- 문자열 키라 script로는 안 된다. argv와 파일 편집(아래)은 확인됐다. MCP는 같은 JSON 문자열을 넘기는 형태만 적었다(MCP로는 미확인).
- 순서: 먼저 `set /next_id`를 새 null id보다 크게 올린다. 그다음 `/motion`을 통째로 set 한다(layer_camera·rig도 같은 값에 넣는다).

예: Root(20)가 x 0→0.25로 움직이고, Child(21)는 Root의 자식이다. clip 5 → Child, text 8 → Root.

```bash
MSYS_NO_PATHCONV=1 "$EXE" cli "$P" set /next_id 30
MSYS_NO_PATHCONV=1 "$EXE" cli "$P" set /motion '{"nulls":{"20":{"name":"Root","pose":{"zoom":1,"x":0,"y":0,"rotation":0,"keys":[{"time":0,"zoom":1,"x":0,"y":0,"rotation":0},{"time":1,"zoom":1,"x":0.25,"y":0,"rotation":0}]}},"21":{"name":"Child","parent":20}},"parents":{"5":21,"8":20}}'
```

MCP:
```json
["set","/next_id","30"]
["set","/motion","{\"nulls\":{\"20\":{\"name\":\"Root\",\"pose\":{\"zoom\":1,\"x\":0,\"y\":0,\"rotation\":0,\"keys\":[{\"time\":0,\"zoom\":1,\"x\":0,\"y\":0,\"rotation\":0},{\"time\":1,\"zoom\":1,\"x\":0.25,\"y\":0,\"rotation\":0}]}},\"21\":{\"name\":\"Child\",\"parent\":20}},\"parents\":{\"5\":21,\"8\":20}}"]
```
- 결과: clip 5(Child → Root)가 +160 px, text 8이 +159 px 움직였다. layer_camera 없이도, 있어도 된다.
- null id는 프로젝트의 어떤 id와도 겹치면 안 되고 `next_id`보다 작아야 한다.
- 에러: `Next identifier must exceed all used identifiers and leave allocation space`(next_id 안 올림), `Duplicate identifier 4`(clip id와 같은 null id), `Missing null parent 99`(없는 부모).
- pose와 키마다 `zoom,x,y,rotation`을 다 적는다(확인된 형태). `z`, `yaw`, `pitch`는 필요한 키에만 더한다. 키 시간은 엄격히 증가해야 한다.

| pose 필드 | 단위 | 부호·기준 | 측정 (자식 레이어) |
|---|---|---|---|
| x, y | 화면 절반 | +x 오른쪽, +y 아래 | x 0.25 → +160 px, y 0.25 → +90 px 아래 |
| rotation | 도, null 원점(화면 중심) 기준 | + = **시계** | 30 → (+160,0)이 (138.6,80), 자식 자체도 돈다 |
| zoom | 원점 기준 균일 배율 | | 1.5 → 80→120 px, 오프셋 160→240 |
| z | 눈 거리의 비율 | + = 앞으로 | 0.2 → ×1.25 |
| yaw | 도 | camera_parent에서 궤도 | 아래 참고 |

### camera_parent: 카메라를 null에 태운다
```bash
MSYS_NO_PATHCONV=1 "$EXE" cli "$P" set /next_id 50
MSYS_NO_PATHCONV=1 "$EXE" cli "$P" set /motion '{"layer_camera":true,"rig":{"one_node":true},"camera_parent":40,"nulls":{"40":{"name":"CamRig","pose":{"zoom":1,"x":0,"y":0,"rotation":0,"keys":[{"time":0,"zoom":1,"x":0,"y":0,"rotation":0},{"time":1,"zoom":1,"x":0,"y":0,"yaw":10,"rotation":0}]}}}}'
```

MCP:
```json
["set","/next_id","50"]
["set","/motion","{\"layer_camera\":true,\"rig\":{\"one_node\":true},\"camera_parent\":40,\"nulls\":{\"40\":{\"name\":\"CamRig\",\"pose\":{\"zoom\":1,\"x\":0,\"y\":0,\"rotation\":0,\"keys\":[{\"time\":0,\"zoom\":1,\"x\":0,\"y\":0,\"rotation\":0},{\"time\":1,\"zoom\":1,\"x\":0,\"y\":0,\"yaw\":10,\"rotation\":0}]}}}}"]
```
- rig가 one-node여도 null 원점 둘레로 **궤도**를 돈다.
- 결과는 two-node 카메라 yaw 10과 픽셀까지 같았다. 사각형 z −0.6/0/+0.6, x −0.45/0/+0.45일 때 화면 중심 기준 위치: 파랑 −308.5 px, 초록 −0.5 px(폭 78), 빨강 +385.3 px.
- 다른 점을 중심으로 돌리려면 null을 그 점으로 옮긴다.

### 파일 직접 편집 (script만 쓸 때의 대안)
JSON 객체를 script로 못 넣을 때 프로젝트 파일을 고친 뒤 내보낸다. 확인됨.

```python
import json
p = "C:/abs/P.starcut.json"
j=json.load(open(p,encoding="utf-8"))
j["tracks"][2]["clips"][0]["effect"]={"kind":"Blur","strength":0.3}
j["next_id"]=max(j["next_id"],100)            # still required for new null ids
j["motion"]={"layer_camera":True,"nulls":{"60":{"name":"Root","pose":{"zoom":1,"x":0,"y":0,"rotation":0,"keys":[{"time":0,"zoom":1,"x":0,"y":0,"rotation":0},{"time":1,"zoom":1,"x":0,"y":0.25,"rotation":0}]}}},"parents":{"8":60}}
json.dump(j,open(p,"w",encoding="utf-8"))
```
- `cli get`이 정상으로 읽었고 내보내기도 됐다: Blur 램프 16 px, null y 0.25 → 초록 사각형 +90 px 아래.
- GUI가 MCP로 열려 있으면 외부 쓰기 뒤 revision을 다시 읽는다(mcp.md).

## 6. 스포트라이트 (주의)
```
set /motion [true,[false,72,0,1,0,0],[[true,[0,0,0.45],[0.3,0,0],1.22,30,1,[255,255,255,255],false]]]
```
- script에서 된다(같은 배열 값을 MCP·argv에도 쓸 수 있다). 저장 모양(`get /motion`): `{"layer_camera":true,"spotlights":[{"enabled":true,"position":[0,0,0.45],"target":[0.3,0,0],"intensity":1.22,"cone_angle":30,"feather":1,"color":[255,255,255,255],"inverse_square":false}]}`.
- 측정: 회색 60 평면이 원뿔 중심(x≈832 = target x 0.3)에서 밝기 69, 원뿔 밖은 0.
- 스포트라이트가 하나라도 있으면 비추지 않는 곳은 검정이 된다. ambient 항은 없었다. SaaS 장면에서는 쓰지 않는 편이 안전하다.

## 7. 카드 기울기 (클립 `pitch`/`yaw`, 키 `rotate_x`/`rotate_y`)
```
set /tracks/T/clips/C/yaw -16
set /tracks/T/clips/C/pitch -10
key CLIP TIME rotate_y 30
key CLIP TIME rotate_x 30
set /tracks/T/clips/C/anchor_x -0.5
key CLIP TIME pivot_x -0.5
```

| 입력 | 단위 | 부호 | 측정 |
|---|---|---|---|
| 필드 `yaw` / 키 `rotate_y` | 도 | + = **오른쪽** 가장자리가 가까워짐 | 캔버스 크기 PNG의 400x240 카드, 30 → 폭 346, 왼/오 높이 230/248. 꽉 찬 400x240 PNG(scale 1/3), 30 → 폭 352, 높이 214/274 |
| 필드 `pitch` / 키 `rotate_x` | 도 | + = **위** 가장자리가 가까워짐 | 캔버스 크기 PNG의 카드, 30 → 높이 207, 위/아래 폭 408/390 |
| 필드 `anchor_x`/`anchor_y`, 키 `pivot_x`/`pivot_y` | 그림 크기의 비율 | −0.5 = 왼쪽/위쪽 끝 | 꽉 찬 400x240 PNG(scale 1/3), yaw 30 + anchor_x −0.5 → 왼쪽 끝 x 440 고정, 오른쪽 높이 320 px (경첩) |

- 기울기 원근의 초점거리 = 화면에 보이는 그 레이어 그림의 긴 변 × 2다.
  - 꽉 찬 400x240 카드 → 800 px. 가까운 변 274 px 예측 = 측정.
  - 1920 캔버스 크기 PNG → 3840 px. 72 mm 장면의 눈 거리와 같고 기울기가 더 은은하다.
- layer_camera를 켜도 기울인 카드의 가장자리 비는 같다(0.80 vs 평면 0.796).
- 클립 필드 이름은 `anchor_x`다. `set .../pivot_x -0.5`는 `unknown field 'pivot_x'`로 실패하고, script라면 전체가 취소된다.
- `key CLIP T pivot_x V`는 된다. 키에 `anchor_x`로 저장되고, 그 순간의 scale·yaw도 같이 스냅샷된다(`channels` 비트마스크).
- 캔버스 크기 PNG에서는 ±0.5가 카드 끝이 아니라 캔버스 끝이다. 카드 끝 경첩은 anchor_x = ±(카드 폭/2)/PNG 폭이다(예: 1920 PNG의 600 px 카드 → ±0.15625). keys-curves.md 참고.

## 8. 텍스트 3D·돌출
- `set /overlays/N/yaw 30`: 클립처럼 오른쪽이 가까워진다.
- `key TEXT 0 rotate_x 0` + `key TEXT 1 rotate_x 40`: 높이 66→50 (cos40). 위 가장자리가 가까워진다(위/아래 폭 274/259).
- `set /overlays/N/extrusion_depth 0.3`: 단위 em, 범위 0..2. 돌렸을 때 옆면이 음영 있는 입체로 그려진다(font 110, yaw 30에서 어두운 옆면 약 7천 픽셀).
- layer_camera에 같이 걸린다. push 0.15에서 z 0 텍스트 ×1.174, z +1 텍스트 ×1.239(예측 1.239).
- 새 텍스트는 `background [0,0,0,160]`(상자), `position_y 0.7`이다. `set /overlays/N/background [0,0,0,0]`부터 한다. 글꼴·크기·위치는 text.md 참고.

## 9. 피사계 심도(DOF) 흉내: 깊이별 Blur
엔진에 렌즈 DOF가 없다(초점거리·조리개·보케 없음). 레이어마다 깊이에 맞춘 Blur를 건다. 정적이면 클립 `effect`, 초점을 옮기려면 클립 `vfx`의 Builtin Blur strength 키(§9.1).

| 경로 | 명령 |
|---|---|
| MCP | `["set","/tracks/2/clips/0/effect","{\"kind\":\"Blur\",\"strength\":0.1}"]` |
| argv | `MSYS_NO_PATHCONV=1 "$EXE" cli "$P" set /tracks/2/clips/0/effect '{"kind":"Blur","strength":0.1}'` |
| script | 안 됨. 파일 편집(§5)으로 대신한다 |

- 1280: strength 0.3을 z −1.5 레이어에 → 가장자리 램프 12–13 px. 같은 값을 z −0.6 레이어(layer_camera)에 → 16 px. z 0 레이어는 0 px로 선명했다. 램프 폭은 strength만으로 정해지지 않는다. 1280에서 0.3당 약 12–16 px로 본다.
- 1920: z −1 카드에 0.1 → 약 8 px 램프. z −3 배경에 0.2 → 점 격자가 뭉개짐(밝기 65→27).
- Blur는 카메라를 따라 변하지 않는다(밀어 들어가도 흐림 양은 그대로). 클립 `effect`는 정적이라 키로 못 움직인다.
- 반경: 시그마 = 24 px × strength(디자인 px), strength는 1에서 멈춘다(소스). 캔버스와 무관한 px라서 1080p는 960보다 약 2배 strength가 필요하다(caps D1).

### 9.1 초점 당기기(rack focus), 3D 장면에서 확인
먼 카드 vfx: `{"hold":[{"id":1,"start":0,"duration":D,"source":{"Builtin":"Blur"},"strength":1,"enabled":true,"keyframes":{"strength":[{"time":0.2,"value":0},{"time":0.9,"value":0.35}]}}],"lead":0,"tail":0}`, 가까운 카드는 반대(0.30 → 0). 키 시간은 클립 시작 기준 초, smoothstep.
- 측정(caps D1/t5): layer_camera·기울인 카드에서 가까운 카드 선명도 0.18(f0) → 1.77(f54), 먼 카드는 반대.
- plan.py 렌더 확인(look-all, 960, z −2/0/+1.5 카드 세 장, 초점 z 0 → −2 랙): 랙 전 "Far"·"Near" 흐림, "Focus" 선명. 랙 뒤(f240) "Far" 선명, "Focus"·"Near" 흐림. plan.py는 초점면과의 깊이 차 `|z − zf|`를 `range`로 나눈 값으로 strength를 정한다(최대 `max`, 1920 기준, 캔버스 폭 비례). 카메라 밀기·레이어 z 키는 반영하지 않는다(쉬는 z, 카메라 쉬는 자세 기준).
- 텍스트 오버레이 vfx Builtin Blur는 무효다(effects.md §3.7). 텍스트는 Mod legacy-blur `vfx.in`이나 `in-09` 블러 리빌로만 흐려진다(반경이 작음).

## 10. 1920x1080 깊이 시험 장면의 측정값 (focal 72, @60)
엔진 수단을 재려고 만든 시험 장면 한 개의 값이다. 연출 규칙이 아니다. SaaS 영상의 연출값(focal 50 기본, 샷마다 바닥 크립 + 역할별 곡선(진입·중간·퇴장), 샷 끝 ≤ 180 %W/s, push ×1.15–1.5, 화면 밖으로 넘치는 히어로, 기하로 정하는 한계)은 `astracut-saas-motion`의 depth-camera.md §3·§5·§8과 plan-format.md §9를 따른다. 아래 "한계" 행은 이 장면에서 잘림이 없던 범위일 뿐이다. 75 px 여백은 그 스킬에서 `read`·엔드카드 레이어에만 쓴다.

| 항목 | 값 | 측정 |
|---|---|---|
| 배경 평면 | z −3, scale 2.0 (0.6배로 보이므로 캔버스의 1.2배) | 움직이는 내내 3 px 테두리가 검게 안 됨(최소 밝기 11) |
| 먼 카드 | z −1.0 | push 동안 ×1.076 |
| 중간 카드 | z 0 | ×1.109 (pill 줄 588→652 px) |
| 가까운 카드·전경 | z +0.8 | ×1.152 |
| 헤드라인 | z +0.4, 위쪽 y −0.64 | 글자 위 끝이 y ≥ 75 px 유지 |
| 한계 | 가까운 z ≤ 1, 먼 z ≥ −3, \|x\| ≤ 0.56 | 여백 항상 ≥ 75 px. 3 px 테두리에 카드·글자 픽셀 없음(최대 밝기 36 = 배경) |
| push(시험값) | 카메라 Z 0 → 0.10, 3초(≈0.03/s), 곡선 `[0.16,1,0.3,1]` | 움직임의 70%가 처음 0.5초에, 이후 긴 안착. 이 느린 밀기는 레퍼런스보다 훨씬 약하다(saas depth-camera §5.2 움직임 예산) |
| push 중 yaw(시험값) | 0 → −3° (two-node). 이 장면(z −3..+1)에서 ±15° sweep도 잘림이 없었다 | orb 테스트. 허용 범위는 장면 기하로 정한다(saas depth-camera §8, plan.py check의 사라짐·배경 덮기 경고) |
| 카드 기울기 | 모든 카드 pitch −10, yaw −16 (같은 방향으로 뒤로 기댐) | 캔버스 크기 카드에서 은은한 사다리꼴 |
| focal | 72(엔진 기본). 50–60이면 깊이가 강해진다(plan.py 기본 50). 그때 가까운 z < 4.5·F·(1 − 밀기)를 지킨다 | |
| DOF | z −1에 Blur 0.1, z −3에 0.2 (argv 또는 파일 편집, script 불가) | |
| 흔들림(선택) | wiggle 4–8 (1920 기준 px), frequency 0.5–1 | |
| 모션 블러(선택) | shutter 180 | |

## 11. 최소 동작 예제 (실제로 돌림: 1920x1080 60 fps, 210 프레임)
**이 예제의 PNG는 값을 재려고 만든 시험 그림이다. 실제 장면에서는 따라 하지 않는다**: 카드, 막대, 바탕은 `shape`로 만들고(shapes-cards.md §1) 카드마다 `group … name="…"`으로 묶어 그 그룹에 z와 기울기를 준다.

자산: 남색 그라디언트 + 점 격자 배경 1장, 액센트 pill(파랑·초록·분홍)이 있는 흰 UI 카드 3장. 카드는 1920x1080 투명 PNG 가운데에 그린다.
아래 파일을 한 폴더에 두고 그 폴더에서 실행한다(상대 경로가 맞도록). `import`는 절대 경로로 저장되므로 만든 뒤 폴더를 옮기면 내보내기가 `Cannot resolve native input ...`으로 실패한다.

`mkscene.py` (Pillow, numpy):
```python
# builds 1920x1080 full-canvas assets for the SaaS depth scene
from PIL import Image, ImageDraw, ImageFilter
import numpy as np, os
W,H=1920,1080; OUT=os.path.join(os.path.dirname(os.path.abspath(__file__)),"scene")
# background: vertical navy gradient + dot grid
y=np.linspace(0,1,H)[:,None]
top=np.array([7,9,20]); bot=np.array([20,24,52])
g=(top+(bot-top)*y[...,None]).repeat(W,axis=1)
bg=np.dstack([g,np.full((H,W,1),255)]).astype(np.uint8)
im=Image.fromarray(bg,"RGBA"); d=ImageDraw.Draw(im)
for yy in range(24,H,48):
    for xx in range(24,W,48): d.ellipse([xx-2,yy-2,xx+2,yy+2],fill=(44,54,96,255))
im.save(f"{OUT}/bg.png")
def card(name,cw,ch,accent,bars):
    im=Image.new("RGBA",(W,H),(0,0,0,0))
    x0,y0=(W-cw)//2,(H-ch)//2
    sh=Image.new("RGBA",(W,H),(0,0,0,0)); ds=ImageDraw.Draw(sh)
    ds.rounded_rectangle([x0,y0+18,x0+cw,y0+ch+18],radius=28,fill=(0,0,0,150)); sh=sh.filter(ImageFilter.GaussianBlur(22))
    im=Image.alpha_composite(im,sh); d=ImageDraw.Draw(im)
    d.rounded_rectangle([x0,y0,x0+cw,y0+ch],radius=28,fill=(246,247,251,255))
    d.rounded_rectangle([x0+32,y0+30,x0+32+120,y0+30+18],radius=9,fill=accent+(255,))       # accent pill (detector)
    d.rounded_rectangle([x0+32,y0+64,x0+cw-160,y0+64+12],radius=6,fill=(208,213,224,255))
    bw=(cw-64-(len(bars)-1)*16)//len(bars)
    for i,b in enumerate(bars):
        bx=x0+32+i*(bw+16); bh=int((ch-140)*b)
        d.rounded_rectangle([bx,y0+ch-32-bh,bx+bw,y0+ch-32],radius=8,fill=accent+(255,) if i==len(bars)-1 else (196,203,218,255))
    im.save(f"{OUT}/{name}.png")
card("cardA",600,380,(59,130,246),[.35,.55,.45,.7,.9])
card("cardB",680,420,(34,197,94),[.3,.5,.4,.65,.55,.8,1.0])
card("cardC",520,320,(236,72,153),[.6,.4,.8,.95])
print("ok")
```

`saas_depth2.txt`:
```
import scene/bg.png
import scene/cardA.png
import scene/cardB.png
import scene/cardC.png
add-clip 3
add-clip 4 new
add-clip 5 new
add-clip 6 new
add-text "Ship faster with Astra" 0 3.5
trim-clip 7 0 3.5
trim-clip 9 0 3.5
trim-clip 11 0 3.5
trim-clip 13 0 3.5
set /motion [true,[false,72,0,1,0,0]]
set /tracks/3/clips/0/position_z -3
set /tracks/3/clips/0/scale 2.0
set /tracks/2/clips/0/position_x -0.56
set /tracks/2/clips/0/position_y -0.16
set /tracks/2/clips/0/position_z -1.0
set /tracks/2/clips/0/pitch -10
set /tracks/2/clips/0/yaw -16
set /tracks/1/clips/0/position_x 0.0
set /tracks/1/clips/0/position_y 0.08
set /tracks/1/clips/0/pitch -10
set /tracks/1/clips/0/yaw -16
set /tracks/0/clips/0/position_x 0.36
set /tracks/0/clips/0/position_y 0.28
set /tracks/0/clips/0/position_z 0.8
set /tracks/0/clips/0/pitch -10
set /tracks/0/clips/0/yaw -16
set /overlays/0/background [0,0,0,0]
set /overlays/0/font_size 92
set /overlays/0/bold true
set /overlays/0/font Inter
set /overlays/0/position_y -0.64
set /overlays/0/position_z 0.4
camera-key 0
camera 3 1 0 0 0 0.10 0 -3
set /camera/keys/0/curve [0.16,1,0.3,1]
```

실행:
```bash
mkdir -p scene && python -X utf8 mkscene.py
MSYS_NO_PATHCONV=1 "$EXE" cli saas_depth2.starcut.json new 1920 1080 60
MSYS_NO_PATHCONV=1 "$EXE" cli saas_depth2.starcut.json script saas_depth2.txt
# optional DOF (argv or MCP; JSON with string keys cannot go in a script):
MSYS_NO_PATHCONV=1 "$EXE" cli saas_depth2.starcut.json set /tracks/2/clips/0/effect '{"kind":"Blur","strength":0.1}'
MSYS_NO_PATHCONV=1 "$EXE" cli saas_depth2.starcut.json set /tracks/3/clips/0/effect '{"kind":"Blur","strength":0.2}'
MSYS_NO_PATHCONV=1 "$EXE" --project saas_depth2.starcut.json --export saas_depth2.mp4
ffmpeg -v error -i saas_depth2.mp4 -vf "select=eq(n\,180)" -fps_mode passthrough -frames:v 1 f180.png
```
- DOF 두 줄의 MCP 형태: `["set","/tracks/2/clips/0/effect","{\"kind\":\"Blur\",\"strength\":0.1}"]`, `["set","/tracks/3/clips/0/effect","{\"kind\":\"Blur\",\"strength\":0.2}"]`.
- MCP에는 `script`가 없다. script 한 줄 = 문자열 배열 하나로 바꿔 batch로 보낸다. 예: `["add-text","Ship faster with Astra","0","3.5"]`, `["set","/motion","[true,[false,72,0,1,0,0]]"]`. 이때 `import`에는 절대 경로를 쓴다.
- script 뒤 트랙 배치: `tracks/0` = cardC (clip 13), `tracks/1` = cardB (11), `tracks/2` = cardA (9), `tracks/3` = bg (7), 텍스트 id 14.
- 측정 f0 → f180: pill·액센트 bbox 폭 B 588→652, C 532→613, A 92→99. 흰 픽셀은 끝에서 x[268,1738], y[75,985] 안. 테두리 최대 밝기 36(배경뿐), 최소 11. f180: 깊이 정렬된 기울어진 카드 3장, A는 블러, 헤드라인이 맨 위, 텍스트 상자 없음.

## 안 되는 것 / 확인 안 된 것
| 항목 | 상태 | 에러·관찰 | 대안 |
|---|---|---|---|
| script 줄에 `/motion` JSON 객체 | FAILED | `invalid type: string "{layer_camera:true}", expected struct MotionScene` (작은따옴표도 같음) | 배열 형식 `set /motion [true,...]`, MCP, argv |
| script 줄에 클립 effect JSON | FAILED | `that value does not fit there: invalid type: string "{kind:Blur,strength:0.3}", expected struct Effect` | MCP, argv, 파일 편집 |
| effect를 script로 우회 | FAILED | `set .../effect [Blur,0.3]` → `invalid type: string "[Blur,0.3]", expected struct Effect`. `set /tracks/0/clips/0/effect/kind Blur` → `nothing at /tracks/0/clips/0/effect/kind` | 위와 같음. script 전용 경로는 없다 |
| 새 프로젝트에서 `set /motion/layer_camera true` | FAILED | `nothing at /motion/layer_camera` | `set /motion [true]` 또는 JSON 객체 |
| `set /motion [true]` 뒤 `set /motion/rig/one_node true` | FAILED | `nothing at /motion/rig/one_node` | `set /motion/rig [true]`를 먼저, 또는 전체 배열 |
| 클립 필드 `pivot_x` set | FAILED | `that value does not fit there: unknown field 'pivot_x', expected one of ... 'anchor_x', 'anchor_y' ...` (script 전체 취소) | `anchor_x`, 또는 `key CLIP T pivot_x V` |
| `position_z 5`, `key CLIP T z 4.5` | FAILED | `Invalid clip <CLIP_ID>` | −4..4 |
| focal 5, wiggle 600 | FAILED | `Invalid camera lens or shake` | focal 8..400 |
| next_id 안 올리고 null 추가 | FAILED | `Next identifier must exceed all used identifiers and leave allocation space` | `set /next_id N` 먼저 |
| null id = 기존 id / 없는 부모 | FAILED | `Duplicate identifier 4` / `Missing null parent 99` | 안 쓰는 id, 부모 null을 같은 값에 넣는다 |
| z ≥ 4.5·focal/72 레이어 | 오류 없이 안 그려짐 | 눈 뒤에 있다 | z를 낮추거나 focal을 키운다 |
| 안 묶은 여러 단어 값(script) | 오류 없이 잘림 | `Inter Display` → `"Inter"`, rc 0 | `"Inter Display"`로 묶는다 |
| 프레임 추출 `-vsync 0` | FAILED | `Unrecognized option 'vsync'` | `-fps_mode passthrough` |
| 카메라 Z, curve 값 범위 | 검사 없음 | `set /camera/z 1.2`, `[1.5,0,0.3,1]`도 받음 | Z < 0.5, x1·x2는 0..1 |
| DOF(초점거리·조리개·보케) | 없음 | 소스에 없다 | §9 깊이별 Blur |
| Blur 강도 키로 포커스 이동 | 렌더 확인(§9.1) | 클립 `effect`는 키 불가. 블러가 카메라 거리를 안 따른다 | 클립 `vfx`의 `{"Builtin":"Blur"}` strength 키 |
| shutter로 빠른 휩(1920 기준 > 32 px/프레임, 글자는 > 16) | 잔상 5겹 | 5샘플 고정(caps C2) | `/effects` 방향 블러를 휩 프레임에만(§4 shutter) |
| 배경 블러 블록(`above`+`pen_clip`+`pen_mask`)을 카메라 움직임 중에 | 어긋남 | 흐린 영역이 유리 카드에서 벗어남(caps L1) | 트랙 매트 가짜 서리(effects.md §7.1) |
| shutter로 클립 키 움직임 블러 | 소스상 안 됨, 미측정 | 카메라·null 움직임만 | 클립 `enhance/motion_blur`(effects.md) |
| 곡선 구간 안에 카메라 키 끼우기 | JSON만 확인, 렌더 미확인 | 곡선이 시작 키에 남아 앞쪽 짧은 구간만 이징한다 | 키를 다 넣은 뒤 곡선을 건다 |
| MCP로 nulls·camera_parent·rig·effect set, §11 예제 전체를 MCP batch로 | UNTESTED | JSON 문자열 전달 자체는 `/motion` layer_camera로 확인(mcp.md) | argv, 헤드리스 script(확인됨) |
| 스포트라이트 ambient, position z 단위 | 확인 안 됨 | 비추지 않는 곳은 검정 | 스포트라이트를 쓰지 않는다 |
| focal ≠ 72에서 one-node 팬 거리 | UNTESTED | 2L·tan(각)은 72 mm에서만 확인 | |
| GUI 전용 기능 | 없음 | rig 필드는 GUI 카메라 렌즈 패널("Shutter angle")에도 있다 | 위 CLI로 다 된다 |
