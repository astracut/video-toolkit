# 효과: 블러·글로우·마스크·트랙 매트·전환·블렌드·모드

측정 기준은 `live-7e82c83ebe8c` 빌드, 640x360@60이다(따로 적은 것 제외). 결과 수치는 모두 내보낸 mp4를 픽셀로 잰 값이다(파라미터 범위·기본값과 블록 최대 개수는 소스 기준).
안 되는 것과 확인 안 된 것은 맨 끝 표에 있다. 무엇을 언제 움직일지는 `astracut-saas-motion` 스킬이 정한다.

`$EXE`는 스테이징된 바이너리다: `%LOCALAPPDATA%\AstraCut\MCP\bin\live-<sha>\starcut.exe` (mcp.md 참고). `$P`는 `.starcut.json` 절대 경로이고 Git Bash에서도 `C:/...` 형식으로 쓴다. `MSYS_NO_PATHCONV=1`이 붙으면 `/c/...` 경로는 변환되지 않아 `AstraCut: Cannot open project /c/...`로 실패한다.

## 핵심 요약 (자주 틀리는 것)
1. 효과는 세 곳에 있다: 클립 `effect`(정적, 1개), `vfx` 스택(클립·텍스트, 키 가능), 타임라인 `/effects`(조정 레이어). Glow·LightSweep·CenterLight·Tear·ImageRain·CelShade는 클립 `effect`에 넣으면 오류 없이 아무것도 안 한다.
2. `vfx` 블록 필수 필드는 `id,start,duration,source,strength`다. 빠지면 ``missing field `id` ``. 줄임형 `{"source":..,"values":..}`는 안 된다.
3. 텍스트 `vfx`의 `{"Builtin":"Blur"}`는 오류 없이 무효다. 텍스트 블러 인은 Mod `legacy-blur`를 `vfx.in`에 넣는다(§3.7).
4. 키로 움직이는 블러는 `{"Builtin":"Blur"}`만 된다. `add-filter 블러`가 만드는 Mod `legacy-blur`는 `strength` 키를 무시한다. source를 Builtin으로 바꾼다.
5. 효과 블록 `keyframes`는 smoothstep(`3t²−2t³`)으로 보간한다. 선형이 필요하면 `expressions` 또는 `in`/`out` 단계를 쓴다.
6. JSON 객체 값(`vfx`, `effect`, `mask`, `track_matte`, `transition`, `/effects`)은 `script` 줄로 못 넣는다. MCP 배열이나 argv로 보낸다.
7. `filter-value`·`lower-filter`·`delete-filter`는 블록 **id**, `set /effects/N`은 배열 **위치**다.
8. 내장 전환(`Wipe`, `Circle` …)은 `add-transition`이 거부한다. `transition` 필드를 직접 set 한다. 전환은 모두 컷 중앙에 걸치고 타임라인 길이를 바꾸지 않는다.
9. 클립 `mask`는 정적이다. 움직이는 마스크는 효과 블록 `mask` + `mask-x` 키, 또는 트랙 매트로 만든다.
10. 블러 반경은 캔버스와 무관한 px(≈72 px × strength)이고 선형광에서 계산된다. 1080p에서는 strength를 올린다. 소스: 시그마 = 24 px × strength(디자인 폭 기준), 도달 거리 3σ ≤ 96 px, strength는 1에서 멈춘다(`media/builtin_effects.rs`).
11. LightSweep `center_x`는 화면 %가 아니라 **클립 자기 그림(알파 > 0 상자)의 %**다(§4.3). 빛은 클립 알파에 비례해서 알파 22인 유리 면에서는 안 보이고, 그림자가 든 PNG에서는 그림자 위에도 띠가 생긴다.
12. 커스텀 GLSL `uniform`은 정적 `values`만 받는다. uniform의 `keyframes`·`expressions`는 오류 없이 무효다. `strength` 키는 된다. 움직임은 셰이더 안에서 `time`으로 만든다(§10.1).
13. 클립 `adjust`는 투명 여백이 있는 PNG의 여백을 검게 칠한다(검은 상자, caps L11 측정). 화면 가득한 불투명 클립에만 쓴다. 클립 `look`(LUT)은 투명 PNG에서 검은 상자를 안 만들었다(측정). 화면 전체 색은 LUT 블록(§10.5).
14. 렌더 비용(1920x1080 60 fps, 200프레임): 3D 기본 0.23 s/프레임, 유리·DOF·스윕·글로우·LUT·그레인·색수차·휩 블러를 다 건 것 0.56 s/프레임(§13).

## 0. 실행 경로와 공통 규칙
| 경로 | 형태 | JSON 객체 값 |
|---|---|---|
| MCP `project_cli` (주 경로) | `["set","/ptr","{\"k\":1}"]` (JSON을 문자열 하나로) | 됨 |
| 헤드리스 argv | `MSYS_NO_PATHCONV=1 "$EXE" cli "$P" set /ptr '{"k":1}'` | 됨 |
| `script FILE` | 한 줄 = 한 명령. 원자적. `new`는 따로 먼저 | 안 됨 (큰따옴표가 지워진다) |

- 아래 레시피 코드 블록은 `[`로 시작하는 줄이 MCP 명령 배열, `MSYS_NO_PATHCONV=1`로 시작하는 줄이 같은 내용의 argv다. 둘 중 하나만 쓴다. MCP 호출 모양은 `{"project":ABS,"revision":R,"commands":[[...],[...]]}`이고 편집마다 최신 `revision`이 필요하다(mcp.md 참고).
- 접두어 없는 줄(`add-filter 블러 0 1` 등)은 CLI 명령 그대로다. `script` 파일 한 줄로 쓰거나 `MSYS_NO_PATHCONV=1 "$EXE" cli "$P"` 뒤에 붙인다. 줄 끝 `# …`은 설명이다(script에서도 무시된다). `add-filter-code`, `add-transition`, `transition-value`, `lower-filter`, `delete-filter`는 MCP 배열로는 미검증이다(끝 표).
- script에 객체를 넣으면: `AstraCut: line 1: set /tracks/0/clips/3/transition {"kind":"Wipe","duration":0.5}: that value does not fit there: invalid type: string "{kind:Wipe,duration:0.5}", expected struct Transition`.
- script에서 되는 값: 숫자(`brightness -1`), 숫자 배열(`shadow_color [255,0,0,255]`), 한 단어 enum(`blend Screen`). `effect`는 serde 배열 형식도 안 된다(depth-camera.md 참고). 그래서 이 파일에는 script용 객체 대체 형식이 없다.
- `/tracks/0`이 맨 위 레이어다. `add-track video`는 새 트랙을 index 0에 넣고 기존 트랙 index는 하나씩 밀린다(메인 비디오 → `/tracks/1`). `add-clip ASSET TRACK START`의 TRACK은 트랙 **id**다(메인 비디오 = 1). index를 주면 `AstraCut: Destination track does not exist`.
- `set`은 맵 안의 새 키를 못 만든다: `set /effects/0/keyframes/strength ...` → `nothing at /effects/0/keyframes/strength`. `keyframes` 객체째로 set 한다. 빠진 구조체 필드는 만든다(`set /overlays/1/glow_color [0,255,255,255]` 됨).
- 범위 밖 값은 거부된다: `set /tracks/0/clips/0/brightness 1.5` → `AstraCut: Invalid clip 6`(6 = 클립 id).
- `key CLIP TIME x V`: TIME은 타임라인 초(클립 기준으로 저장), x 1.0 = 화면 절반. 클립 키는 `curve`가 없으면 선형이다.

```bash
MSYS_NO_PATHCONV=1 "$EXE" --project "$P" --export out/X.mp4 2>/dev/null   # 진행 표시는 stderr. 출력은 매번 새 이름
ffmpeg -v error -i out/X.mp4 -vf "select=eq(n\,N)" -fps_mode passthrough -frames:v 1 fN.png
```
- 내보내기 시간: 640x360 1~5초 테스트는 0.5~4 s. 다른 starcut 프로세스가 GPU를 같이 쓸 때는 같은 프로젝트가 140~240 s 걸렸다. 테스트 클립은 짧게 만든다.

## 1. 효과가 있는 곳
| 위치 | 포인터·값 | 시간 | 키 | 넣는 법 |
|---|---|---|---|---|
| 클립 단일 효과 | `/tracks/T/clips/C/effect` = `{"kind":"Blur","strength":0.8}` (0..1) | 클립 전체 | 안 됨 | MCP/argv `set` |
| 오브젝트 VFX 스택 | `/tracks/T/clips/C/vfx`, `/overlays/O/vfx` = `{"in":[],"out":[],"hold":[],"lead":0,"tail":0}` | 아래 단계 | 됨 | MCP/argv `set` |
| 타임라인 효과 | `/effects/N` = 블록 + 타임라인 `start`·`duration` + 선택 `above` | 블록 구간 | 됨 | `add-filter`, `add-filter-code`, `filter-value`, `lower-filter`, `delete-filter`. Builtin source는 `set` |

vfx 단계: `hold` = 오브젝트 전체(블록 `start`·`duration` 무시). `in` = 오브젝트 시작부터 `duration` 동안 효과량 1→0(선형). `out` = 마지막 `duration` 초 동안 0→1. `in`, `out`, `lead`, `tail`은 생략 가능하지만 아래 레시피는 검증된 형태대로 `"lead":0,"tail":0`을 넣는다.

블록(EffectSegment) 필드:

| 필드 | 값 | 비고 |
|---|---|---|
| `id` | 0이 아닌 정수 | vfx: 오브젝트 안에서 유일(1, 2, …). `/effects`: 프로젝트 전체에서 안 쓴 값, `next_id`보다 작게 |
| `start`, `duration` | 초 | 필수 |
| `source` | `{"Builtin":KIND}`, `{"Mod":{...}}`, `{"Custom":{"code":"..","name":"..","saved":false}}` | 필수 |
| `strength` | 0..1 | 필수. 같은 이름 키가 있으면 키가 이긴다 |
| `enabled` | bool | 기본 true |
| `values` | `{"param":[v]}` | Builtin 파라미터. 배열로 저장 |
| `keyframes` | `{"name":[{"time":s,"value":v}]}` | 블록(vfx면 오브젝트) 시작 기준 초. smoothstep |
| `expressions` | `{"strength":"time"}` | 변수 `base time sound bass mid high hit pi`, 함수 `sin cos abs min max clamp` |
| `mask` | §6.1과 같은 객체 | 키 이름 `mask-x` 등(§6.2) |
| `above` | 트랙 id | `/effects` 전용. 그 트랙과 그 아래만 바뀐다. 없으면 텍스트 포함 전체 |

- 블록은 최대 64개. 이 표 밖 필드(`animations`, `adjust` 등)는 미측정.
- Mod source 복사용(Default Mod 0.1.5 `legacy-blur`). 다른 기능·버전은 `add-filter NAME 0 1` → `get /effects/N/source`로 읽어 복사하고 `delete-filter ID`(`{"deleted":"ID"}`)로 지운다.

```json
{"Mod":{"mod":"com.astracut.default","feature":"legacy-blur","name":"블러","mod_name":"Default Mod","version":"0.1.5","package_hash":"f7eb6c7eb4b47ec9535fbbc60b692103ec26ce5bd9ac32382cc1f76ef2a26d9d","params":{"strength":1.0}}}
```

## 2. EffectKind 목록
8 px 체커, strength 0.8. 괄호 = mad(원본과의 평균 절대 차, 0..255). "둘 다" = 클립 `effect`와 `vfx`에서 측정. "effect" = 클립 `effect`로만 측정(vfx 미측정). "vfx 전용" = 클립 `effect`에서는 무효.

| Kind | 넣는 곳 | 모양 | Kind | 넣는 곳 | 모양 |
|---|---|---|---|---|---|
| `Blur` (43) | 둘 다 | 흐림 §3 | `Negative` (181) | 둘 다 | 정확한 반전 |
| `Mosaic` (39) | effect | 블록 픽셀 | `Sepia` (37) | effect | 갈색 톤 |
| `Glitch` (32) | effect | 글리치 | `Edges` (51) | effect | 윤곽선, 선명도 8 → 25 |
| `Shake` (40) | effect | 위치 흔들림 | `Flash` | effect | 밝기 맥동(프레임 간 차 64) |
| `Vignette` (22) | effect | 가장자리 어둡게 | `Mirror` (46) | effect | 대칭 |
| `Noir` (37) | effect | 흑백 | `Grain` | effect | 움직이는 노이즈(프레임 간 차 19) |
| `CenterLight` (15) | vfx 전용 | 밝아짐, `radius` | `Tear` (39) | vfx 전용 | 찢김, `tilt` |
| `ImageRain` (75) | vfx 전용 | 움직임, `speed` | `CelShade` (46) | vfx 전용 | 셀 셰이딩 |
| `Glow` (62) | vfx 전용 | §4.1 | `LightSweep` (27) | vfx 전용 | §4.3 |

## 3. 블러
### 3.1 반경
10–90% 가장자리 폭(px), 흰 사각형. 클립 `effect`와 `vfx`가 같다. 1280x720에서도 strength .5 = 37 px라 캔버스 크기와 무관하다.

| strength | .02 | .05 | .1 | .2 | .3 | .5 | .75 | 1.0 |
|---|---|---|---|---|---|---|---|---|
| 폭 px | 1 | 4 | 7 | 15 | 22 | 37 | 55 | 70–73 |

- 선형광에서 계산된다: 8 px 흑백 체커가 128이 아니라 187로 흐려진다. 흐린 중간톤이 sRGB 블러보다 밝다.
- 3D 레이어(layer_camera)에서는 깊이 배율 때문에 폭이 달라진다(depth-camera.md 참고).

### 3.2 정적 클립 블러 (키 없음)
```
["set","/tracks/0/clips/0/effect","{\"kind\":\"Blur\",\"strength\":0.3}"]
MSYS_NO_PATHCONV=1 "$EXE" cli "$P" set /tracks/0/clips/0/effect '{"kind":"Blur","strength":0.3}'
```
결과: 가장자리 약 22 px 흐림, 클립 전체 구간.

### 3.3 클립 포커스 풀 (vfx 키, 흐림 → 선명)
```
["set","/tracks/0/clips/0/vfx","{\"hold\":[{\"id\":1,\"start\":0,\"duration\":5,\"source\":{\"Builtin\":\"Blur\"},\"strength\":1,\"enabled\":true,\"keyframes\":{\"strength\":[{\"time\":0,\"value\":1},{\"time\":1,\"value\":0}]}}],\"lead\":0,\"tail\":0}"]
MSYS_NO_PATHCONV=1 "$EXE" cli "$P" set /tracks/0/clips/0/vfx '{"hold":[{"id":1,"start":0,"duration":5,"source":{"Builtin":"Blur"},"strength":1,"enabled":true,"keyframes":{"strength":[{"time":0,"value":1},{"time":1,"value":0}]}}],"lead":0,"tail":0}'
```
결과: 가장자리 폭 73/62/37/12/0 px at f0/15/30/45/59 (smoothstep 예측과 일치). 키 시간은 클립 시작 기준 초.

### 3.4 타임라인 포커스 풀 (아래 트랙만 흐림)
```
add-filter 블러 0 1        # -> {"filter":ID}. Default Mod 필요. /effects 끝에 붙는다
lower-filter ID 1          # -> {"above":1}: 트랙 1과 그 아래만
```
그다음 source를 Builtin으로 바꾸고 키를 객체째로 넣는다(`/effects/0`의 0 = 그 블록의 배열 위치):
```
["set","/effects/0/source","{\"Builtin\":\"Blur\"}"]
["set","/effects/0/keyframes","{\"strength\":[{\"time\":0,\"value\":1},{\"time\":1,\"value\":0}]}"]
MSYS_NO_PATHCONV=1 "$EXE" cli "$P" set /effects/0/source '{"Builtin":"Blur"}'
MSYS_NO_PATHCONV=1 "$EXE" cli "$P" set /effects/0/keyframes '{"strength":[{"time":0,"value":1},{"time":1,"value":0}]}'
```
결과: 가장자리 폭 65/58/34/11/0 px at t=0/.25/.5/.75/1. 위 트랙 카드는 모든 프레임에서 선명(가장자리 255).

Default Mod가 없을 때(격리 환경 등)는 블록을 직접 쓴다. 블록 id는 프로젝트 전체에서 안 쓴 값이고 `next_id`보다 작아야 한다. `next_id`는 이미 쓰인 모든 id보다 커야 해서 낮출 수 없다. 그래서 `get /next_id`로 현재 값 N을 읽고, `set /next_id`로 N보다 크게 올린 뒤, N 이상·새 값 미만의 id를 쓴다. 아래 예는 N < 50인 새 프로젝트다(100으로 올리고 id 50). `/effects` 배열 전체를 set 하므로 기존 블록도 함께 넣어야 남는다. `set /next_id 100`은 script에서도 된다.
```
["set","/next_id","100"]
["set","/effects","[{\"id\":50,\"start\":0,\"duration\":1,\"source\":{\"Builtin\":\"Blur\"},\"strength\":1,\"enabled\":true,\"above\":1,\"keyframes\":{\"strength\":[{\"time\":0,\"value\":1},{\"time\":1,\"value\":0}]}}]"]
MSYS_NO_PATHCONV=1 "$EXE" cli "$P" set /next_id 100
MSYS_NO_PATHCONV=1 "$EXE" cli "$P" set /effects '[{"id":50,"start":0,"duration":1,"source":{"Builtin":"Blur"},"strength":1,"enabled":true,"above":1,"keyframes":{"strength":[{"time":0,"value":1},{"time":1,"value":0}]}}]'
```
결과: 위 `add-filter` 방식과 픽셀이 같다.

### 3.5 선형 램프: expressions
```
["set","/tracks/0/clips/0/vfx","{\"hold\":[{\"id\":1,\"start\":0,\"duration\":1,\"source\":{\"Builtin\":\"Blur\"},\"strength\":1,\"enabled\":true,\"expressions\":{\"strength\":\"time\"}}],\"lead\":0,\"tail\":0}"]
MSYS_NO_PATHCONV=1 "$EXE" cli "$P" set /tracks/0/clips/0/vfx '{"hold":[{"id":1,"start":0,"duration":1,"source":{"Builtin":"Blur"},"strength":1,"enabled":true,"expressions":{"strength":"time"}}],"lead":0,"tail":0}'
```
결과: 가장자리 0/19/37/55/71 px at t=0/.25/.5/.75/.98 (선형, `time` = 블록·클립 시작 후 초). 선명 → 흐림 방향이다. 1 s 클립에서 측정했다. 더 긴 클립에서는 `time`이 1을 넘는데 그 구간은 미측정이다. 흐림 → 선명 선형은 §3.6 `in` 단계를 쓴다.

### 3.6 in/out 단계 블러 (등장 때 흐림 → 선명, 퇴장 때 반대)
```
["set","/tracks/0/clips/0/vfx","{\"in\":[{\"id\":1,\"start\":0,\"duration\":0.5,\"source\":{\"Builtin\":\"Blur\"},\"strength\":0.3,\"enabled\":true}],\"out\":[{\"id\":2,\"start\":0,\"duration\":0.5,\"source\":{\"Builtin\":\"Blur\"},\"strength\":0.3,\"enabled\":true}],\"lead\":0,\"tail\":0}"]
MSYS_NO_PATHCONV=1 "$EXE" cli "$P" set /tracks/0/clips/0/vfx '{"in":[{"id":1,"start":0,"duration":0.5,"source":{"Builtin":"Blur"},"strength":0.3,"enabled":true}],"out":[{"id":2,"start":0,"duration":0.5,"source":{"Builtin":"Blur"},"strength":0.3,"enabled":true}],"lead":0,"tail":0}'
```
결과(5 s 클립, 선명도 원본 8.08): in 0.09 f0 → 2.80 f10 → 5.41 f20 → 8.08 f30. out 8.08 f270 → 4.18 f285 → 0.43 f299.

### 3.7 텍스트 블러
| 원하는 것 | 방법 | 결과 |
|---|---|---|
| 블러 인(애니메이션) | `/overlays/O/vfx`의 `in`에 Mod `legacy-blur` | 0.5 s 동안 선형으로 선명해짐. 반경이 작다(몇 px) = 부드러운 포커스 인 |
| 정적 강한 블러 | `group TEXT_ID name="흐린 제목"` → 그룹 클립의 `effect` Blur | 선명도 5.29 → 0.55 |
| 장면 전체와 함께 | 타임라인 Builtin Blur, `above` 없음 | 텍스트도 흐려짐(선명도 3.22 → 0.59) |

블러 인:
```
["set","/overlays/0/vfx","{\"in\":[{\"id\":1,\"start\":0,\"duration\":0.5,\"source\":{\"Mod\":{\"mod\":\"com.astracut.default\",\"feature\":\"legacy-blur\",\"name\":\"블러\",\"mod_name\":\"Default Mod\",\"version\":\"0.1.5\",\"package_hash\":\"f7eb6c7eb4b47ec9535fbbc60b692103ec26ce5bd9ac32382cc1f76ef2a26d9d\",\"params\":{\"strength\":1.0}}},\"strength\":1,\"enabled\":true}],\"lead\":0,\"tail\":0}"]
MSYS_NO_PATHCONV=1 "$EXE" cli "$P" set /overlays/0/vfx '{"in":[{"id":1,"start":0,"duration":0.5,"source":{"Mod":{"mod":"com.astracut.default","feature":"legacy-blur","name":"블러","mod_name":"Default Mod","version":"0.1.5","package_hash":"f7eb6c7eb4b47ec9535fbbc60b692103ec26ce5bd9ac32382cc1f76ef2a26d9d","params":{"strength":1.0}}},"strength":1,"enabled":true}],"lead":0,"tail":0}'
```
결과: 글자 행 선명도 2.07/2.92/3.71/4.47/5.21/5.29, 최대 밝기 117/156/188/220/252/255 at f0/8/15/22/29/40. 같은 블록을 `hold`에 넣으면 정적 약한 블러(선명도 5.28 → 2.06).

정적 강한 블러(그룹 경유). `group 6`(6 = 텍스트 id) → `{"group":ID}`. 텍스트만 묶으면 맨 위에 "Groups" 트랙(`/tracks/0`)이 새로 생기고 그룹 클립이 그 안에 놓인다. 기존 트랙 index는 하나씩 밀린다(메인 → `/tracks/1`):
```
["group","6","name=흐린 제목"]
["set","/tracks/0/clips/0/effect","{\"kind\":\"Blur\",\"strength\":0.3}"]
MSYS_NO_PATHCONV=1 "$EXE" cli "$P" group 6 "name=흐린 제목"
MSYS_NO_PATHCONV=1 "$EXE" cli "$P" set /tracks/0/clips/0/effect '{"kind":"Blur","strength":0.3}'
```
결과: 선명도 5.29 → 0.55, 최대 255 → 102. 정적만 된다(그룹 클립 vfx 키 블러는 무효). 그룹 동작은 keys-curves.md §8 참고.
키로 못 움직이는 블러: 클립 `effect`, Mod `legacy-blur`의 `strength` 키, 텍스트 vfx의 Builtin Blur, 그룹 클립 vfx의 Blur 키(끝 표).

## 4. 글로우·라이트 스윕·그림자
### 4.1 Glow (`vfx` 또는 `/effects`)
| `values` 키 | 범위 | 기본 | 측정 |
|---|---|---|---|
| `exposure` | 0..5 | 0.5 | 3 → 6 px에서 255, 16 px에서 125, 약 54 px까지 밝음 |
| `radius` | 0..1000 | 80 | 20 → 후광 약 12 px, 80 → 약 24 px, 200 → 약 26 px(px당 더 어두움) |
| `threshold` | 0..100 (% 휘도) | 45 | 회색 128: 45에서 243으로, 60에서 그대로 128 |
| `gamma`, `composite` | 0.1..4, 0..3 | 1, 0 | 미측정 |

```
["set","/tracks/0/clips/0/vfx","{\"hold\":[{\"id\":1,\"start\":0,\"duration\":5,\"source\":{\"Builtin\":\"Glow\"},\"strength\":1,\"enabled\":true,\"values\":{\"exposure\":[1.5],\"radius\":[80],\"threshold\":[45]}}],\"lead\":0,\"tail\":0}"]
MSYS_NO_PATHCONV=1 "$EXE" cli "$P" set /tracks/0/clips/0/vfx '{"hold":[{"id":1,"start":0,"duration":5,"source":{"Builtin":"Glow"},"strength":1,"enabled":true,"values":{"exposure":[1.5],"radius":[80],"threshold":[45]}}],"lead":0,"tail":0}'
```
결과(20 px 흰 점, 검은 배경): 점 밖 +1/7/11/21/31/51 px = 255/133/75/29/10/3. 글로우 없으면 0.
- 같은 블록을 `/overlays/O/vfx`에 넣으면 텍스트 글로우가 된다: 밝아진 영역이 글자 경계 밖 약 34 px.

### 4.2 텍스트 자체 글로우·그림자
필드와 측정은 text.md 참고. 여기서 틀리기 쉬운 것만:
- `glow_color`는 새 텍스트 JSON에 없지만 `set /overlays/O/glow_color [0,255,255,255]`로 만들어진다. 알파 > 0이면 켜진다. fs48, intensity 80 → 후광 약 16 px.
- `shadow_distance`, `shadow_blur`는 **글자 크기 %**다. fs48에서 distance 10 → 5 px. `shadow_angle 90` = 바로 아래.

### 4.3 LightSweep (빛 띠가 지나감)
| `values`·키 이름 | 단위·범위 | 기본 | 측정·비고 |
|---|---|---|---|
| `center_x`, `center_y` | 클립 그림 % (-100..200): 그 클립의 보이는 알파 상자 기준, 화면 % 아님 | 50 | 키로 움직이면 smoothstep |
| `direction` | 도 | -30 | 0 = 세로 띠 |
| `width` | 0..4000 | 290 | 120 → 밝은 띠 약 90–110 px (640 폭) |
| `sweep_intensity` | 0..500 | 50 | 150 → 최대 +228~255 |
| `edge_intensity` | | 120 | 레시피는 0. 값에 따른 차이는 미측정 |
| `edge_thickness`, `light_r/g/b/a`, `shape` 0..2, `reception` 0..2 | | 2, 1, –, – | 미측정 |

```
["set","/tracks/0/clips/0/vfx","{\"hold\":[{\"id\":1,\"start\":0,\"duration\":1,\"source\":{\"Builtin\":\"LightSweep\"},\"strength\":1,\"enabled\":true,\"values\":{\"direction\":[0],\"edge_intensity\":[0],\"sweep_intensity\":[150],\"width\":[120]},\"keyframes\":{\"center_x\":[{\"time\":0,\"value\":-20},{\"time\":1,\"value\":120}]}}],\"lead\":0,\"tail\":0}"]
MSYS_NO_PATHCONV=1 "$EXE" cli "$P" set /tracks/0/clips/0/vfx '{"hold":[{"id":1,"start":0,"duration":1,"source":{"Builtin":"LightSweep"},"strength":1,"enabled":true,"values":{"direction":[0],"edge_intensity":[0],"sweep_intensity":[150],"width":[120]},"keyframes":{"center_x":[{"time":0,"value":-20},{"time":1,"value":120}]}}],"lead":0,"tail":0}'
```
결과: f0, f59 변화 없음(띠가 화면 밖). 밝은 열 8–59 (f15), 280–367 (f30, 중심 323), 584–639 (f45). Glow와 같이 쓰려면 `hold` 배열에 블록 두 개(id 1, 2)를 넣는다(이 조합의 렌더는 미측정).
- 위 측정은 화면 가득한 클립이라 클립 %와 화면 %가 같았다. 작은 카드(x 381–578)에서는 `center_x` 25 → 띠 중심 x 430, 75 → 529였다 = 카드 그림의 %(caps 측정). 640 캔버스, 200 px 카드, `center_x` 키 0 → 100(1 s): 0.1 s에 띠 x 220–236, 0.5 s에 308–331, 0.9 s에 404–419(smoothstep, 측정). 띠가 그림 밖에서 시작·끝나려면 `-100·(h/2·|sin θ| + width/2)/(w·|cos θ|)`에서 `100 + 같은 값`까지 키를 준다(plan.py `sweep`).
- `width` = 띠 전체 폭(디자인 px, 1:1 캔버스에서는 화면 px). 100 → 밝기 160 넘는 폭 83 px(측정). `direction` = 띠 법선 각도(도). + 값이면 띠 위쪽이 오른쪽으로 기운다(`/`, +y 아래).
- 클립 `vfx`의 `hold` 블록은 `start`·`duration`과 상관없이 클립 내내 돈다(start 0.3·duration 0.4 블록이 클립 0.03 s와 0.97 s에도 적용됨, 측정). 시간 창은 키로 만든다.
- 흰 글자·흰 카드에는 빛을 더해도 흰색이라 안 보인다. 색·그라데이션 면에 쓴다.

### 4.4 클립 그림자 (속성 없음 → 복제 클립)
클립에는 그림자 필드가 없다(`ClipOutline`은 corner_radius/border/depth뿐). 카드와 같은 에셋을 **한 칸 아래 트랙**에 같은 시간으로 놓고(S = 그 트랙 index) 검게·반투명·오프셋·블러를 준다. 숫자 4개는 script로도 된다(`set /tracks/S/clips/0/brightness -1`).
```
["set","/tracks/S/clips/0/brightness","-1"]
["set","/tracks/S/clips/0/opacity","0.6"]
["set","/tracks/S/clips/0/position_x","0.05"]
["set","/tracks/S/clips/0/position_y","0.1"]
["set","/tracks/S/clips/0/effect","{\"kind\":\"Blur\",\"strength\":0.3}"]
MSYS_NO_PATHCONV=1 "$EXE" cli "$P" set /tracks/S/clips/0/effect '{"kind":"Blur","strength":0.3}'
```
결과(회색 128 위, 640x360): 오른쪽·아래에 그림자 53, 약 25–30 px에 걸쳐 128로 사라짐. 위·왼쪽은 그대로 128. 오프셋 0.05 = 16 px, 0.1 = 18 px. 도형 클립은 자체 `effects`의 `drop_shadow`를 쓴다(shapes-cards.md 참고).

## 5. 색·페이드·블렌드
| 필드 (`/tracks/T/clips/C/…`) | 범위·기본 | 측정 (빨강 255,64,32 / 회색 128) |
|---|---|---|
| `brightness` | -1..1, 0 | +.3 → (254,152,121), 회색 216. -.3 → (161,0,0) |
| `saturation` | 0..4, 1 | 0 → (115,117,114) ≈ Rec.601 휘도. 2 → (254,46,0) |
| `contrast` | 0..4, 1 | 약하다: 1.5 → (246,55,24), 회색 125. 0.5 → (253,66,37) |
| `fade_in`, `fade_out` | 초, ≤ 클립 길이 | 아래 것 위로 선형 페이드 |
| `opacity` | 0..1 | Normal .5 → 50% 섞임 |

모두 숫자라 script로 된다(`set /tracks/0/clips/0/fade_in 0.25`).
- 페이드 결과(1 s 파란 클립, in .5, out .25, 검정 위): B 0/60/126/186/244 at f0/7/15/22/29, f30부터 254. f52 136, f59 15.

블렌드: `set /tracks/T/clips/C/blend Screen` (script 가능, `blend_enabled` 기본 true). 텍스트 오버레이에는 필드가 없다.

| 모드 | 빨강(255,64,32)을 파랑(30,90,250) 위에 놓고 측정 | 모드 | 측정 |
|---|---|---|---|
| `Normal` | (254,63,32) | `Overlay` | (64,47,254) |
| `Brighten` | (252,94,254) | `HardLight` | (254,47,63) |
| `Screen` | (254,135,254) | `SoftLight` | (60,65,255) |
| `Darken` | (30,62,30) | `ColorDodge` | (255,126,254) |
| `Multiply` | (31,23,32) | `LinearBurn` | (32,0,32) |
| `ColorBurn` | (32,0,255) | Normal + opacity .5 | (143,78,141) |

공식과 오차 ≤ 3. 재측정: Screen (255,130,250), Multiply (30,22,31), Overlay (58,44,245).

## 6. 마스크
### 6.1 클립 마스크 (정적)
```
["set","/tracks/0/clips/0/mask","{\"shape\":\"Circle\",\"center_x\":0,\"center_y\":0,\"size\":0.5,\"rotation\":0,\"feather\":0,\"invert\":false}"]
MSYS_NO_PATHCONV=1 "$EXE" cli "$P" set /tracks/0/clips/0/mask '{"shape":"Circle","center_x":0,"center_y":0,"size":0.5,"rotation":0,"feather":0,"invert":false}'
```

| 필드 | 값 | 측정 (흰 클립, 검정 위) |
|---|---|---|
| `shape` | `Linear`, `Mirror`, `Circle`, `Rectangle` | Linear `center_y .5` → y=270에서 나뉨. Mirror .25 → 띠 y135–224 |
| `center_x`, `center_y` | 화면 절반 단위 -1..1, +y 아래 | Circle (.5,-.5) size .3 → 중심 (480,90) r 54 |
| `size` | 0.01..2 | Circle .5 → 반지름 90 = min(W,H)·size/2, bbox x230–409 y90–269. Rectangle .5 → 반폭 W·size/2, 반높이 H·size/2: x160–479 y90–269 |
| `rotation` | 도 | Linear 0 → 위 절반 남김, 90 → 오른쪽 절반. Rectangle 45 → 회전됨 |
| `feather` | 0..1 | 경계 폭 = feather × min(W,H)/4 px, 경계 중심. .5 → 45 px 램프 |
| `invert` | bool | 바깥을 남김(면적 .889) |

### 6.2 움직이는 마스크 (효과 블록의 `mask`)
키 이름: `mask-x`, `mask-y`, `mask-rotation`, `mask-size`, `mask-feather` (마스크 필드와 같은 단위). 예: 반전 효과 창이 왼쪽→오른쪽으로 지나감(블록 삽입 규칙은 §3.4).
```
["set","/next_id","100"]
["set","/effects","[{\"id\":50,\"start\":0,\"duration\":1,\"source\":{\"Builtin\":\"Negative\"},\"strength\":1,\"enabled\":true,\"mask\":{\"shape\":\"Rectangle\",\"center_x\":0,\"center_y\":0,\"size\":0.3,\"rotation\":0,\"feather\":0,\"invert\":false},\"keyframes\":{\"mask-x\":[{\"time\":0,\"value\":-0.8},{\"time\":1,\"value\":0.8}]}}]"]
MSYS_NO_PATHCONV=1 "$EXE" cli "$P" set /next_id 100
MSYS_NO_PATHCONV=1 "$EXE" cli "$P" set /effects '[{"id":50,"start":0,"duration":1,"source":{"Builtin":"Negative"},"strength":1,"enabled":true,"mask":{"shape":"Rectangle","center_x":0,"center_y":0,"size":0.3,"rotation":0,"feather":0,"invert":false},"keyframes":{"mask-x":[{"time":0,"value":-0.8},{"time":1,"value":0.8}]}}]'
```
결과: 폭 192 px(=640·.3), 행 126–233, 중심 143.5/318/495.5 px at f15/30/45 (smoothstep).

### 6.3 마스크 와이프 리빌 (세 가지)
1. 트랙 매트 와이프(레이어별, 가장 깔끔): §7.
2. `add-filter "마스크 리빌" START 0.5` (Default Mod `in-08`, 타임라인): 검정에서 왼→오 공개. x<170 at +8f, x<320 at +15f, x<468 at +22f, 전체 +31f. 아래 전부에 걸리니 `lower-filter ID TRACK_ID`로 범위를 정한다.
3. 내장 전환 `Wipe`: §8.

## 7. 트랙 매트
- 텍스트 오버레이도 대상이 된다: `/overlays/O/track_matte`에 도형 클립(사각형) id를 주면 그 사각형 밖 글자가 잘린다(글자 중심에 아래 끝을 둔 사각형 → 글자 아래 절반이 안 보임, 렌더 확인). 단어가 사각형 아래 끝에서 올라오는 "마스크 라이즈"를 이렇게 만든다(plan.py `rise-blur`).
- 같은 source를 여러 대상이 같이 써도 된다(단어 여러 개 → 매트 하나, 렌더 확인).
`/tracks/T/clips/C/track_matte` 또는 `/overlays/O/track_matte` = `{"source":LAYER_ID,"kind":K}`. K는 `alpha`, `alpha_inverted`, `luma`, `luma_inverted`. source는 같은 시간에 보이는 클립 id나 텍스트 id이고, 자동으로 숨겨진다(위 트랙에 둬도 됨).
```
["set","/tracks/1/clips/0/track_matte","{\"source\":10,\"kind\":\"luma\"}"]
MSYS_NO_PATHCONV=1 "$EXE" cli "$P" set /tracks/1/clips/0/track_matte '{"source":10,"kind":"luma"}'
```

| kind / source | 결과 (빨강 대상, 파랑 배경) |
|---|---|
| `alpha`, 알파 있는 원 PNG | 원 안만 빨강(면적 .14 = 원 .138). source 자체는 안 그려짐 |
| `alpha_inverted` | 빨강 면적 .86 |
| `luma`, 왼쪽 절반 흰 PNG | 빨강 x 0–319. `luma_inverted` → x 320–639 |
| `alpha`, source = 텍스트 id | 글자 안만 빨강(bbox = 글자 bbox). 흰 글자는 안 그려짐. 텍스트 기본 배경 상자는 매트에 안 들어감 |

움직이는 와이프: source를 화면 가득한 흰 클립으로 하고(`luma`) x를 -2 → 0으로 키 한다: `key SRC 0 x -2`, `key SRC 0.5 x 0`(SRC 클립이 0 s에 시작할 때. TIME은 타임라인 초).
결과: 공개 비율 0 → .27 → .50 → .73 → .97 at f0/8/15/22/29 (클립 키라 선형). 이징은 구간 시작 키의 `curve`로 건다(keys-curves.md §5 참고).

### 7.1 유리(서리) 카드: 배경 블러
두 방법. 3D 카메라가 움직이면 2번만 맞다.
1. **배경 블러 블록**(GUI "backdrop blur"와 같은 것): `/effects` `{"id":250,"start":0,"duration":D,"source":{"Builtin":"Blur"},"strength":0.35,"enabled":true,"above":<배경 TRACK id>,"pen_clip":<유리 CLIP id>,"pen_mask":{"keys":[{"time":0,"path":{"points":<유리와 같은 0..1 둥근 사각형>,"closed":true}}],"feather":0}}`. 평면에서 카드 안 격자 선명도 0.17–0.18 vs 밖 0.88, 키로 움직이는 카드를 따라갔다(caps 측정). **layer_camera + 카메라 움직임에서는 마스크가 카드에서 벗어난다**(f72에 흐린 영역 약 331 px 폭 vs 카드 460 px, caps 측정). 평면 샷이나 정지 카메라에만.
2. **가짜 서리(트랙 매트)**: 배경 PNG를 Pillow로 흐린 복사본(1080p에서 시그마 약 28 px = 1.5 %W)을 배경 바로 위 트랙에 같은 z·배율·부모로 놓고 `"track_matte":{"source":<매트 clip id>,"kind":"alpha"}`. 매트 = 유리 모양의 불투명 복제(같은 위치·기울기·키, 자동으로 숨음). 유리 자체는 위에: fill `[255,255,255,18–28]`, `stroke_width` 1.5, `stroke_style.gradient` 선형 `[0,0]→[1,1]`, 흰 190 → 흰 30 → 보라 150. 카메라 밀기·yaw·카드 기울기에서 카드 안 배경이 프레임마다 흐렸다(caps t13, plan.py 렌더 look-b f100–f175 궤도 yaw −14→10°·pitch 6→−4°·밀기). 한계: 배경 평면만 흐려진다. 배경과 유리 사이 레이어는 유리 뒤에서 선명하게 보이고, 깊이에 따라 블러가 달라지지 않는다. 비용 +0.03–0.1 s/프레임(1080p, caps).
- plan.py `"glass"` 매크로가 둘 다 만든다(astracut-saas-motion plan-format.md §3.6).

## 8. 전환
모드 전환: `add-transition CLIP NAME [DURATION]` → `{"transition":ID}`. CLIP은 들어오는 클립이고, 같은 트랙의 다른 클립이 끝나는 시점에 정확히 시작해야 한다. 저장: `/mod_transitions[]` + 클립 `transition:{"kind":{"Mod":ID},"duration":D}`.
```
add-transition 7 "Cross Fade" 0.5          # MCP 형태 ["add-transition","7","Cross Fade","0.5"]는 미검증
```
이름 목록은 `transitions`(Default Mod, 59개): `Cross Fade`, `Fade Away`, `Slide Left`, `Slide Right`, `Slide Up`, `Slide Down`, `Slide Zoom`, `Wipe Up`, `Wipe Down`, `Blur`, `Circle Open`, `Zoom In`, `Swirl`, `3D Flip Horizontal`, `3D Cube`, `TR-06 크로스 디졸브`, `TR-13 직선 와이프`, `TR-20 루마 와이프` 등.

내장 전환(`Fade`, `SlideLeft`, `SlideRight`, `SlideUp`, `SlideDown`, `Blur`, `Zoom`, `Wipe`, `Circle`, `Pixelate`)은 `add-transition`이 거부한다: `AstraCut: no active mod feature or saved program called Wipe; install and enable its mod first`. 직접 set 한다:
```
["set","/tracks/0/clips/1/transition","{\"kind\":\"Wipe\",\"duration\":0.5}"]
MSYS_NO_PATHCONV=1 "$EXE" cli "$P" set /tracks/0/clips/1/transition '{"kind":"Wipe","duration":0.5}'
```

모든 전환은 **컷 중앙**에 걸친다(컷 ± duration/2). 타임라인 길이는 그대로다. 60 fps 측정:

| 전환 | 컷 | 결과 |
|---|---|---|
| 내장 `Wipe` 0.5 | f60 | 왼→오 선형: x 0–21 f46, 0–277 f58, 0–319 f60, 0–617 f74, 전체 f76 |
| 내장 `Circle` 0.5 | f60 | 중앙 상자 164–477 at f60, f75에 전체 |
| `Circle Open` 0.5 | f60 | 들어온 면적 0 f45, .05 f50, .45 f60, .89 f70, 1.0 f74 |
| `TR-13 직선 와이프` 1.0 | f120 | 0 f90, .14 f100, .49 f120, .83 f140, 1.0 f150 |
| `Cross Fade` 0.5 | f120 | f104까지 이전 클립, f120 50/50, f136 새 클립 |

## 9. 모션 블러
- **보통 값은 0.05다**(`set ID motion_blur=0.05`, 글도 같다). 한 프레임이 지나는 길을 나눠 섞는다: 느리면 5번, 빠를수록 촘촘하게 16번까지(2026-12 이전 빌드는 늘 5번이라 빠르면 겹쳐 보였다). 30 fps에서 셔터 180° 안팎이다. 1은 긴 잔상 효과다. 카메라와 null은 `set project motion.layer_camera=true motion.rig.shutter=180`(`layer_camera`가 꺼져 있으면 셔터가 듣지 않는다. 켠 뒤 `see`로 구도가 그대로인지 본다).
- 클립: `set /tracks/T/clips/C/enhance/motion_blur 1` (0..1, script 가능). 뒤로만 끌리는 잔상, 창 = 2+round(6·s) 프레임. 변환 키 2개 이상이나 클립 애니메이션이 있어야 한다.
- 결과(640 px/s로 움직이는 사각형): s=0 x 270–370 선명. s=1 x 195–370(75 px 꼬리), 꽉 찬 흰 코어 38 px, 앞 가장자리는 그대로.
- 텍스트 `motion_blur`는 text.md, 카메라 셔터 블러는 depth-camera.md 참고.

## 10. 커스텀 셰이더 효과
`add-filter-code FILE NAME START DUR` → `{"filter":ID}` (타임라인 블록, 기본 strength 0.5). GLSL 부분집합: `vec4 effect(vec2 uv)`, `texture(uv)`, `time`, `strength`, `resolution`. uv (0,0) = 왼쪽 위. Rhai가 아니다(Rhai는 모드용).
```glsl
vec4 effect(vec2 uv) {
    vec4 c = texture(uv);
    if (uv.x < 0.5) { return vec4(mix(c.r, 1.0 - c.r, strength), c.g, c.b, c.a); }
    return c;
}
```
`add-filter-code inv.glsl InvRedLeft 2.5 0.5`, 필요하면 `set /effects/N/strength 1`.
결과: 빨강 strength 1 → 왼쪽 (0,62,30), 오른쪽 (254,63,32). 파랑 strength .5 → 왼쪽 (126,95,255), 오른쪽 (31,95,255).

- `uniform float NAME = 기본값;` 줄은 파라미터가 되고 블록 `values` `{"NAME":[값]}`로 바꾼다(정적). uniform의 `keyframes`·`expressions`는 무효(1,873 px = 인코더 잡음 기준선, caps 측정). `strength` 키는 된다.
- `time`: 클립 `vfx`에서는 **클립 시작 기준** 초(0.5 s에 시작한 클립에서 `time < 0.25` 분기가 클립 0.03 s에 켜지고 0.53 s에 꺼짐, 측정). `/effects`에서는 **블록 시작 기준**(0.5 s 블록이 0.53 s에 time 0.03). `/effects` 블록 `keyframes`도 블록 시작 기준이다(0.1 s 0.2 → 0.5 s 1.0 키가 블록 0.167 s에 0.25, smoothstep 예측 0.26, 측정).
- uv는 캔버스 uv다(클립 vfx에서도 레이어 uv가 아님, caps t21). (0,0) = 왼쪽 위(`/effects`에서 uv.y < 0.25가 화면 위쪽 1/4, 측정).
- 입력 `texture(uv)`는 곧은(straight) 알파다(내장 블러 셰이더가 직접 미리 곱함, 소스).
- `uniform sampler2D NAME;` + 블록 `"pictures":{"NAME":"C:/abs/x.png"}`(최대 4장) → `texture(NAME, uv)`로 그림을 읽는다(소스 `shader.rs`, §10.5 렌더 확인).

### 10.1 시간으로 움직이는 빛 띠 (클립 vfx)
uniform을 키로 못 움직이므로 위치를 `time`에서 계산한다. 띠 경로(시작·끝 x, 기울기, 폭)는 레이어의 화면 상자로 미리 계산해 `values`로 넣는다. `smoothstep(lo, hi, c.a)`로 불투명 화소만 밝히면 PNG 그림자는 어둡게 남는다(look-all f45, 렌더 확인). plan.py `GLSL_SWEEP`(유리처럼 알파가 얇은 면은 `lift` 1로 알파도 올린다).
```glsl
uniform float x0 = 0.0; uniform float x1 = 1920.0; uniform float cy = 540.0; uniform float nx = 0.94; uniform float ny = 0.34;
uniform float hw = 60.0; uniform float delay = 0.0; uniform float dur = 0.66; uniform float gain = 0.35;
uniform float lo = 0.85; uniform float hi = 0.98; uniform float lift = 0.0; uniform float cw = 1920.0; uniform float chh = 1080.0;
vec4 effect(vec2 uv) {
    vec4 c = texture(uv);
    float k = (time - delay) / dur;
    if (k < 0.0 || k > 1.0) return c;
    float u = k * k * (3.0 - 2.0 * k);
    vec2 p = uv * vec2(cw, chh);
    float d = abs((p.x - (x0 + (x1 - x0) * u)) * nx + (p.y - cy) * ny);
    float t = max(1.0 - d / hw, 0.0);
    float L = t * t * (3.0 - 2.0 * t) * gain * strength * smoothstep(lo, hi, c.a);
    float a2 = c.a + (1.0 - c.a) * L * lift;
    vec3 p0 = c.rgb * c.a;
    vec3 p2 = p0 + (vec3(a2, a2, a2) - p0) * L;
    return vec4(p2 / max(a2, 0.0001), a2);
}
```

### 10.2 8 fps 그레인 (`/effects`)
레퍼런스 그레인은 매 프레임이 아니라 7–8프레임마다 바뀐다. Builtin `Grain` 0.35는 매 프레임 바뀐다(프레임 간 평균 차 4.40). 아래 GLSL은 7–8프레임마다만 바뀌었다(차 9.5 at f8/f15/f23, 그 사이 약 0, caps 측정).
```glsl
uniform float amount = 0.04; uniform float rate = 8.0;
vec4 effect(vec2 uv) {
    vec4 c = texture(uv);
    float t = floor(time * rate);
    vec2 p = floor(uv * resolution) + vec2(t * 17.0, t * 31.0);
    float n = fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453) - 0.5;
    return vec4(c.rgb + vec3(n * amount * 2.0 * strength), c.a);
}
```
- 양: 0.04는 잡음 진폭 ±10/255다. 이 정도면 흐린 면이 질감으로 덮인다(0.02에서도 같다). 넣는다면 0.012–0.015다([astracut-saas-motion style.md](../../astracut-saas-motion/references/style.md) §9).

### 10.3 색수차 (`/effects`)
R은 중심에서 바깥, B는 안쪽으로 읽는다. `amount` = 화면 가장자리 어긋남 ÷ 폭(3 px@1920 = 0.0016). 휩에서만 쓰려면 `keyframes.strength`를 휩 프레임에만 0 → 1 → 0. 렌더 확인: look-all f117·f119(휩 퇴장에서 노란 막대 가장자리에 붉은·푸른 테). Mod `RGB 스플릿` 기본 0.35는 글리치 수준이다(평균 차 3.14, caps).
```glsl
uniform float amount = 0.0016;
vec4 effect(vec2 uv) {
    vec2 d = (uv - vec2(0.5, 0.5)) * amount * 2.0 * strength;
    vec4 c = texture(uv);
    return vec4(texture(uv + d).r, c.g, texture(uv - d).b, c.a);
}
```

### 10.4 방향(휩) 블러 (`/effects`)
24탭 평균. `dx, dy` = 탭 전체 길이(uv), `strength` 키로 휩 프레임만 켠다. 960에서 0.5 s/프레임(caps)이라 휩 둘레 프레임에만 블록을 둔다. 길이 = 그 프레임 화면 속도 × 셔터 각/360이면 셔터 5샘플 사이 틈을 메운다(look-all f117: 매끈한 번짐, 렌더 확인). 휩 꼬리에서 글자가 1920 기준 16 px/프레임 넘게 움직이는 프레임까지 넣어야 줄무늬가 안 남는다(depth-camera.md §4 shutter).
```glsl
uniform float dx = 0.02; uniform float dy = 0.0;
vec4 effect(vec2 uv) {
    vec4 acc = vec4(0.0);
    for (int i = 0; i < 24; i++) {
        float o = (float(i) / 23.0 - 0.5) * strength;
        acc += texture(uv + vec2(dx, dy) * o);
    }
    return acc / 24.0;
}
```

### 10.5 화면 전체 LUT (`/effects` + `pictures`)
클립 `look` `{"name","table":"C:/abs/x.png","strength"}`은 클립마다이고 CPU 경로라 느리다(960에서 30프레임 5.7 s vs 0.5 s, caps). 화면 전체는 `sampler2D`로 512x512 표를 읽는다. 표: 픽셀 `((b%8)*64 + r, (b//8)*64 + g)`에 (r,g,b)/63의 결과 색(ui.py `make_lut`). `.cube`는 오류(`The file extension ."cube" was not recognized as an image format`).
```glsl
uniform sampler2D lut;
vec3 lutslice(float b, vec2 rg) {
    vec2 o = vec2(mod(b, 8.0) * 64.0, floor(b / 8.0) * 64.0);
    vec2 p0 = floor(rg); vec2 p1 = min(p0 + vec2(1.0, 1.0), vec2(63.0, 63.0)); vec2 f = rg - p0;
    vec3 a = texture(lut, (o + p0 + vec2(0.5, 0.5)) / 512.0).rgb;
    vec3 b1 = texture(lut, (o + vec2(p1.x, p0.y) + vec2(0.5, 0.5)) / 512.0).rgb;
    vec3 c = texture(lut, (o + vec2(p0.x, p1.y) + vec2(0.5, 0.5)) / 512.0).rgb;
    vec3 d = texture(lut, (o + p1 + vec2(0.5, 0.5)) / 512.0).rgb;
    return mix(mix(a, b1, f.x), mix(c, d, f.x), f.y);
}
vec4 effect(vec2 uv) {
    vec4 c = texture(uv);
    vec3 col = clamp(c.rgb, 0.0, 1.0) * 63.0;
    float b0 = floor(col.b); float b1 = min(b0 + 1.0, 63.0);
    vec3 g = mix(lutslice(b0, col.rg), lutslice(b1, col.rg), col.b - b0);
    return vec4(mix(c.rgb, g, strength), c.a);
}
```
블록: `{"source":{"Custom":{"code":…,"name":"lut","saved":false}},"strength":1,"pictures":{"lut":"C:/abs/lut.png"},…}`.
결과(640x360, 색상·회색 램프): 항등 표 평균 절대 차 0.74(효과 없음 0.73 = 인코딩 잡음), 회색 램프 계단 최대 2. 반전 표 (255,239,0) → (0,16,255)(예측 (0,15,255)). 1080p 전체 스택에서 LUT 블록 비용 약 0.01 s/프레임(110.9 s vs 112.6 s / 200프레임, 측정). 8비트 표를 삼선형으로 읽는다(셰이더 안 보간이라 표 필터링과 무관).

### 10.6 가장자리 블러 (렌즈 무름)
`/effects` Builtin Blur 0.25 + `"mask":{"shape":"Circle","center_x":0,"center_y":0,"size":1.3,"rotation":0,"feather":0.9,"invert":true}`: 모서리 선명도 0.67 → 0.20, 중앙 0.79 → 0.80(caps 측정). 레퍼런스는 비네트보다 이것을 더 쓴다.

이 마스크는 1080p에서 중심에서 약 580 px부터 흐려지기 시작해, 화면 폭 65 % 넘는 헤드라인의 첫·끝 글자가 물러진다(데모 v2 r4, 렌더 확인). 헤드라인이 넓으면 `"size": 1.75, "feather": 0.5`(약 880 px 밖만 흐림, r5에서 글자 선명)를 쓴다. plan.py `look.edge_blur`의 기본 마스크가 이것이다.

## 11. 모드
### 11.1 명령
| 명령 | 결과 | 비고 |
|---|---|---|
| `filters` | 이름 배열 | 활성 모드 효과 기능 + 저장된 프로그램(실제 프로필 123개) |
| `add-filter NAME START DUR` | `{"filter":ID}` | NAME = 표시 이름, 기능 id, `mod/feature`. 예: `"Iris • Focus pull"` = `studio.astracut.irisfintech/focus`. params는 기본값으로 저장 |
| `filter-value ID PARAM V` | `{"values":{…전체…}}` | `/effects/N/source/Mod/params`에 쓴다 |
| `lower-filter ID TRACK_ID` | `{"above":TRACK_ID}` | 그 트랙과 아래만. `lower-filter ID all` → `{"above":null}` |
| `delete-filter ID` | `{"deleted":"ID"}` | |

- `above`가 없으면 아래 전부(텍스트 포함)에 걸린다. `above: 1`이면 위 트랙의 흰 사각형은 255 그대로, 트랙 1의 빨강만 반전됐다.
- **타임라인 Mod 블록의 `strength`는 무시된다**(키를 줘도 늘 100 %, 렌더 확인). 클립·그룹의 `vfx`에 건 Mod에서만 듣는다. 서서히 켜려면 모드의 파라미터에 키를 준다: `set /effects/N/keyframes '{"bloom":[{"time":0,"value":0},{"time":0.5,"value":0.4}]}'`. 파라미터 id를 그대로 쓰고 시간은 블록 시작 기준이며, 사이는 smoothstep이다. 키를 받는 것은 float·int·bool뿐이다.
- `add-filter`는 없는 모드를 거부한다(`no active mod feature … install and enable its mod first`). 이미 저장된 프로젝트가 가리키는 모드가 없으면 **말없이 건너뛴다**. 효과가 안 보이면 `filters` 목록부터 본다.
- 팩의 기능 하나나 파라미터 하나가 틀리면 팩 **전체**가 목록에서 사라지고 메시지도 없다. 고칠 때마다 검증하고(§11.6) 한 장을 본다.
- 레이어 밖으로 번지는 빛은 모드에 태그 `astracut:output-alpha`가 있어야 보인다. 없으면 레이어 모양에서 잘린다.
- Mod 효과의 `keyframes.strength`는 Mod params로 전달되지 않는다(측정). `mask-*` 키도 params로 안 간다(소스 확인, 미실행). legacy-blur는 반경 파라미터 이름이 `strength`라서 키로 못 움직인다.

### 11.2 실제 프로필에 설치된 모드 (확인 시점, `%APPDATA%\AstraCut\Mods`)
`com.astracut.default` 0.1.5, `asta.image-spam`, `asta.tv-screen`, `replaylab.spotlight`, `studio.astracut.irisfintech`, `studio.astracut.typeoptics`, `studio.spica.dawn`, `studio.spica.light`, `studio.spica.parallax`, `astracut.framing`, `astracut.emphasis`. `astracut.atmosphere`는 미설치. 지금 목록은 `filters`로 본다.

astracut-saas-motion 스킬에는 모션 그래픽용 팩 여섯 개(`studio.astracut.light` `material` `line` `type` `joins` `motif`)가 `assets/mods/`에 들어 있다. 기능과 파라미터는 [mods.md](../../astracut-saas-motion/references/mods.md) §3에 있다.

### 11.3 video-toolkit 모드 기능 (`mod/feature`, 표시 이름, 파라미터=기본)
| 기능 | 이름 | 파라미터 | 렌더 |
|---|---|---|---|
| `astracut.emphasis/row` | 한 줄만 밝히기 | center_y .5, box_h .125, feather .006, dim .75, fade .13 | 측정 |
| `astracut.emphasis/lantern` | 좁아지는 시야 | center_x/y .5, radius .16, feather .17, dim .91, tighten .24, fade .13 | 측정(mcp.md) |
| `astracut.emphasis/exclude` | 금지 조건에 X | center_x/y .5, size_ratio .4, weight .105, dim .52, draw .39 | 미측정 |
| `astracut.emphasis/panel` | 선택지 테두리 | center_x/y .5, box_w .48, box_h .44, warm 1, weight .011, dim .29, fade .13 | 미측정 |
| `astracut.framing/detail` | 수치와 표정 확대 | center_x/y .5, zoom 1.7, dim .22, enter .24, leave .33 | 미측정 |
| `astracut.framing/pullback` | 단서에서 전경으로 | center_x/y .5, zoom 2.25, dim .28, hold .18 | 미측정 |
| `astracut.framing/roll` | 밀어 넣으며 기울이기 | angle 8.5, zoom 1.06 | 미측정 |
| `astracut.framing/card` | 댓글 카드 돌려 키우기 | center_x/y .5, box_w .86, box_h .18, angle 36, zoom 2.6, shadow .42 | 미측정 |
| `astracut.atmosphere/recall` | 회상에서 현재로 | mono 1, hold .74, restore .12 | 미측정 |
| `astracut.atmosphere/blackout` | 소리를 남긴 암전 | dim 1, fade 0 | 미측정 |
| `astracut.atmosphere/tape` | 기록 영상 | tear .027, grain .14, scan .16, mono 1 | 미측정 |
| `astracut.atmosphere/bars` | 가로 색띠 전환 | amount .83, jitter .34 | 미측정 |
| `astracut.atmosphere/burst` | 한 번의 섬광 | center_x/y .5, amount .64, radius .68 | 미측정 |

center·box 값은 화면 비율(0..1, 위가 0). 파라미터 범위는 각 모드 폴더의 `manifest.json`에 있다.
- `row` 측정(회색 128, `filter-value ID center_y 0.25`, `filter-value ID box_h 0.2`): 띠 y≈54–126(= .25·360 ± .1·360)은 128 그대로, 바깥 31(dim .75). 블록 양끝에서 페이드(바깥 111 at f2, 123 at f58).
- `lantern` 측정은 mcp.md 참고(가운데 약 212 px 원 밖이 거의 검정, 텍스트 포함).

### 11.4 설치
- 모드 폴더에 놓을 수 있는 것은 세 가지다: 풀린 폴더(이름 = 모드 id), `.acmod` 파일(다음 실행 때 폴더로 풀린다), `.modlink`(다른 폴더를 가리키는 개발용 링크). 읽는 폴더는 `STARCUT_MODS_DIR` → `STARCUT_CONFIG_DIR/Mods` → `%APPDATA%/AstraCut/Mods` 순서다.
- 스킬의 팩: `python -X utf8 ../astracut-saas-motion/scripts/plan.py mods --install --dry`로 무엇이 바뀌는지 보고, `--dry`를 빼서 넣는다. 같은 버전이나 더 새 버전이 있으면 그대로 둔다. 사용자의 편집기 폴더를 바꾸는 일이므로 먼저 묻는다.
- 실행 중인 에디터: MCP `editor_install_mod {"mod_id":"astracut.emphasis","project":ABS}` → `{"changed":true,...,"status":"Active"}`. 설치는 사용자 AstraCut에 남고, 그 뒤 헤드리스 `add-filter`도 된다. 절차는 mcp.md 참고.
- 헤드리스 격리 설치(GUI 없음, 실제 프로필 안 건드림). 격리 폴더에는 Default Mod가 없다(`블러`, `Cross Fade`, `마스크 리빌` 없음). 내보내기도 같은 환경 변수로 실행한다.
```bash
W=$(cygpath -w "$PWD"); mkdir -p modcfg/config/Mods
cp <video-toolkit>/mods/astracut.{emphasis,atmosphere}-1.0.0.acmod modcfg/config/Mods/
export STARCUT_CONFIG_DIR="$W\\modcfg\\config" STARCUT_MODS_DIR="$W\\modcfg\\config\\Mods"
MSYS_NO_PATHCONV=1 "$EXE" cli "$P" filters    # .acmod가 폴더로 풀리고 "회상에서 현재로", "한 줄만 밝히기" 등이 나온다
```

### 11.5 vfx 안의 Mod source
- `legacy-negative`를 클립 `vfx.hold`에 → 정확한 반전. `vfx.in`에 → 반전량 mad 180.6 → 120.4 → 60.1 → 6.3 → 0 (0.5 s).
- 텍스트는 §3.7의 `legacy-blur` `in`이 된다. `in-08`(마스크 리빌)은 vfx에서 무효다(끝 표).

### 11.6 새 모드 만들기 (실행 확인)
| 단계 | MCP `astracut-mods` | 헤드리스 |
|---|---|---|
| 뼈대 | `mod_create {"mod_id":"studio.name.pack","name":"Pack","template":"effect"}`(`effect` `generator` `text-effect` `command`) → `manifest.json`, `main.rhai`, `icon.png` | 가까운 팩의 소스를 베낀다 |
| 파일 | `mod_read_file`, `mod_write_file {"mod_id","file","text","replace":true}`. `manifest.json`과 바깥 `.rhai`만 | 폴더에 직접 쓴다 |
| 검증 | `mod_validate {"mod_id"}` → `files`, `hash`, `manifest`. 셰이더와 스크립트를 번역만 한다 | `python -X utf8 ../astracut-saas-motion/assets/mods/build.py --folder DIR` |
| 묶기 | `mod_package {"mod_id"}` → `<workspace>/<id>-<버전>.acmod` | 위 명령에 `--pack` |
| 설치 | `editor_install_mod {"mod_id","project":ABS}`. 권한을 요구하는 모드는 받지 않는다. 같은 id의 다른 내용은 편집기에서 확인해야 한다. 이 이름의 도구는 공용(모드 폴더)에 넣는다. 이 프로젝트에만 두려면 `scope:"local"` 또는 `mod do=build`(기본이 로컬, [edit.md](edit.md) §7.2) | `STARCUT_MODS_DIR` 폴더에 둔다 |
| 적용 | `project_cli`의 `["add-filter","모드.id/기능","0","1"]` | `cli P add-filter 모드.id/기능 0 1` |

- 번역이 되어도 그림이 맞는 것은 아니다. 30–60프레임을 내보내 한 장씩 본다.
- 언제 만들지, 파라미터를 어떻게 정할지, 자주 나는 오류는 [mods.md](../../astracut-saas-motion/references/mods.md) §1, §6, §8에 있다.
- 그룹 안에서 모드를 고쳤는데 옛 그림이 나오면 그룹 캐시(`%TEMP%/astracut-compounds`) 때문이다. 블록의 `package_hash`를 새 해시로 바꾸거나 모드 버전을 올린다.

## 12. 최소 예제 (실행·측정됨)
미디어: `detail.png`(질감 배경), `card.png`(투명 바탕 위 흰 카드, 캔버스 크기), `blue.png`(단색). id는 이 순서일 때의 값이다. `"$EXE" cli "$P" new 640 360 60` 다음 `"$EXE" cli "$P" script mwe.txt`(MCP로 보내려면 각 줄을 배열로 한 배치에 넣는다. 단 `add-transition`, `lower-filter`, `add-filter-code`는 MCP로는 미검증). `inv.glsl`은 §10의 GLSL을 저장한 파일이다. 마지막 출력은 `…{"filter":11},{"values":{"strength":0.6}},{"above":1},{"filter":12},{"filter":13}]`.
```
import media/detail.png media/card.png media/blue.png
add-clip 3
trim-clip 6 0 2
add-clip 5 1 2
trim-clip 7 0 1
add-transition 7 "Cross Fade" 0.5
add-track video
add-clip 4 9 0.5
trim-clip 10 0 1.5
set /tracks/0/clips/0/blend Screen
set /tracks/0/clips/0/fade_in 0.25
set /tracks/0/clips/0/enhance/motion_blur 1
key 10 0.5 x -1
key 10 1.0 x 0
add-filter 블러 0 1
filter-value 11 strength 0.6
lower-filter 11 1
add-filter "마스크 리빌" 2 0.5
add-filter-code inv.glsl InvRedLeft 2.5 0.5
```
객체 값과 source 교체는 따로 보낸다:
```
["set","/effects/0/keyframes","{\"strength\":[{\"time\":0,\"value\":1},{\"time\":1,\"value\":0}]}"]
["set","/tracks/0/clips/0/vfx","{\"hold\":[{\"id\":1,\"start\":0,\"duration\":1.5,\"source\":{\"Builtin\":\"Glow\"},\"strength\":1,\"enabled\":true,\"values\":{\"exposure\":[1.5]}}],\"lead\":0,\"tail\":0}"]
["set","/effects/0/source","{\"Builtin\":\"Blur\"}"]
["set","/effects/0/strength","0.6"]
MSYS_NO_PATHCONV=1 "$EXE" cli "$P" set /effects/0/keyframes '{"strength":[{"time":0,"value":1},{"time":1,"value":0}]}'
MSYS_NO_PATHCONV=1 "$EXE" cli "$P" set /tracks/0/clips/0/vfx '{"hold":[{"id":1,"start":0,"duration":1.5,"source":{"Builtin":"Glow"},"strength":1,"enabled":true,"values":{"exposure":[1.5]}}],"lead":0,"tail":0}'
MSYS_NO_PATHCONV=1 "$EXE" cli "$P" set /effects/0/source '{"Builtin":"Blur"}'
MSYS_NO_PATHCONV=1 "$EXE" cli "$P" set /effects/0/strength 0.6
```
결과(180프레임, 내보내기 약 4 s):
- 0–1 s 배경 포커스 풀: 행 선명도 0.17 (f0, f30) → 1.56 (f45) → 11.59 (f55). 위 카드는 계속 선명(`lower-filter 11 1`).
- 카드: 0.5 s에 x=-1에서 들어와 75 px 모션 블러 꼬리를 남기고 x 170–469에 멈춘다. 글로우 후광 x=480 → 255, x=500 → 101(배경 81).
- 2.0 s 컷: Cross Fade가 f106부터 보이고, 마스크 리빌이 검정에서 x=20 (f122), x=320 (f140), x=600 (f149) 순으로 연다.
- 2.5–3 s 셰이더: 왼쪽 R 126, 오른쪽 R 28~31.

## 13. 렌더 비용 (1920x1080 60 fps)
이 컴퓨터, `--export` 시간 ÷ 200프레임(시작 시간 포함). plan.py 검증 플랜(`premium-1080` = 유리 카드 matte + 스윕, 카운터, 블룸 알약 + 스윕, 리빌, rise-blur 헤드라인, 휩 퇴장·입장, DOF 랙 + 밀기, look 전부).

| 구성 | s/프레임 |
|---|---|
| 같은 레이어, 효과 없음(plain-1080) | 0.23 |
| 레이어 효과만(유리·DOF·스윕·블룸·리빌·카운터, look 없음) | 0.44 |
| 전부(+ edge_blur, whip_blur, 색수차, 글로우, LUT, 비네트, 8 fps 그레인) | 0.56 |
| 전부 − LUT | 0.55 |

휩 블러 창 13프레임 때의 값이다. 19프레임이면 전부 − LUT 0.56 s/프레임(112.3 s). caps 측정: 3D 기본 0.11 s/프레임, 1080p 전체 스택 0.45 s/프레임(150프레임). 방향 블러 24탭은 960에서 0.5 s/프레임이라 휩 프레임에만 둔다.

## 안 되는 것 / 확인 안 된 것
| 항목 | 상태 | 에러·증상 | 대안 |
|---|---|---|---|
| script 줄의 JSON 객체, `effect` 배열형 `[Blur,0.3]` | FAILED | `invalid type: string "{kind:Wipe,duration:0.5}", expected struct Transition` / `invalid type: string "[Blur,0.3]", expected struct Effect` | MCP 배열, argv |
| vfx 블록 줄임형(id 등 빠짐) | FAILED | ``missing field `id` `` → ``missing field `start` `` → ``missing field `strength` `` | 필수 5필드 모두 |
| `/effects`에 직접 블록 (`"id":1`, `next_id` 이상 id, `/effects/-`) | FAILED | `AstraCut: Duplicate identifier 1` / `AstraCut: Next identifier must exceed all used identifiers and leave allocation space` / `AstraCut: nothing at /effects/-` | `set /next_id 100` 후 더 작은 안 쓴 id로 배열 전체 set, 또는 `add-filter` |
| `set /effects/0/keyframes/strength` | FAILED | `nothing at /effects/0/keyframes/strength` | `keyframes` 객체째로 |
| VFX 종류를 클립 `effect`로 | 무효(오류 없음) | Glow, LightSweep, CenterLight, Tear, ImageRain, CelShade → mad ≈ 0 | `vfx` 또는 `/effects` |
| `StarGlow` | 거의 무변화 | effect mad 2.8, vfx mad 1.1 | `Glow` |
| Mod `legacy-blur`(`블러`) `strength` 키 | FAILED(오류 없음) | f0–f59 내내 같은 블러 | source를 `{"Builtin":"Blur"}`로 (§3.4) |
| 텍스트 vfx의 Builtin `Blur` | FAILED(오류 없음) | plain 텍스트와 mad 0.00 | §3.7: Mod legacy-blur `in`, 그룹 `effect`, 타임라인 Blur |
| 그룹 클립 vfx Blur 키(.3→0) | FAILED | 선명도 5.29/5.28/5.27 그대로 | 텍스트 블러 인은 legacy-blur `in` |
| Mod `in-08`을 클립 `vfx.in`에 | FAILED | 어느 프레임도 변화 없음 | 타임라인 `add-filter "마스크 리빌"` |
| 내장 전환 이름으로 `add-transition` | FAILED | `AstraCut: no active mod feature or saved program called Wipe; install and enable its mod first` | `transition` 직접 set |
| 내장 전환 `Fade`, `Slide*`, `Blur`, `Zoom`, `Pixelate`; `transition-value CLIP NAME V` | 미측정 | `Wipe`, `Circle`만 측정 | 측정된 모드 전환 |
| 클립 `mask` 키 | 없음 | 정적 필드 | §6.2 효과 블록 마스크, §7 트랙 매트 |
| vfx 블록 안 `mask` | 미측정 | 타임라인 블록만 측정 | `/effects` 블록 |
| 커스텀 GLSL uniform의 `keyframes`·`expressions` | FAILED(오류 없음) | 변화 없음(인코더 잡음 수준) | 정적 `values` + 셰이더 안 `time`(§10.1), `strength` 키 |
| 배경 블러 블록(`above` + `pen_clip` + `pen_mask`)을 3D 카메라 움직임에서 | 어긋남 | 흐린 영역이 카드에서 벗어남(331 px vs 460 px) | §7.1 가짜 서리(트랙 매트) |
| 클립 `adjust`를 투명 여백 PNG에 | 검은 상자 | 여백이 검게 칠해짐 | 불투명 전체 화면 클립에만, 색은 LUT |
| LUT `.cube` 파일 | FAILED | `The file extension ."cube" was not recognized as an image format` | 512x512 PNG 표(§10.5) |
| 클립 그림자 속성 / 텍스트 `blend` | 없음 | 필드 없음 | 그림자는 §4.4, 도형은 shapes-cards.md |
| 타임라인 Mod 블록의 `strength`(값, 키) | 무시(오류 없음) | 늘 100 % | 모드의 파라미터에 키(§11.1) |
| `expressions`의 `time` 외 식; Glow `gamma`·`composite`; LightSweep `shape`·`reception`·`light_*`·`edge_thickness` | 미측정 | | `in`/`out` 단계, 측정된 파라미터 |
| emphasis `exclude`/`panel`, framing 전체, atmosphere 전체 렌더 | 미측정 | params만 확인 | `row`, `lantern` |
| Default Mod In/Out 중 `in-08` 외(`in-17` 서클 리빌, `in-18` 3D 플립 인, `out-07` 마스크 와이프 아웃 …) | 미측정 | 타임라인 효과 | `in-08` |
| `com.astracut.lens-warp`, `studio.kinetic-type`; body 효과(`body`), Mask 전환 | 미설치 / 미측정 / GUI | | |
| 효과 블록 `animations`("Fade in", "Wipe in", "Pulse", "Flicker"), `canvas` 블러 채움, `--transparent` 내보내기 | 미측정 | | |
| MCP로 `add-filter-code`, `add-transition`, `transition-value`, `lower-filter`, `delete-filter` | MCP로는 미검증 | 헤드리스 CLI로는 됨 | argv |
