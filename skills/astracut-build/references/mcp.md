# 옛 MCP 도구: project_cli · editor_* · 모드 · 내보내기

> 도구 목록에 `look` `edit` `see` `help` `mod`가 있으면 [edit.md](edit.md)를 쓴다. 이 문서는 옛 빌드, 옛 도구 이름을 부르는 스크립트(plan.py 등), 오류 문구를 찾을 때 본다. 새 빌드에서도 옛 이름은 목록에만 없고 그대로 불린다.

빌드 `live-7e82c83ebe8c`, 2026-12-17 측정. 응답, 디스크 파일, 내보낸 영상 픽셀로 확인한 것만 적었다. 안 되는 것과 확인 안 된 것은 맨 끝 표에 있다.
무엇을 움직일지(타이밍, 이징, 깊이 배치)는 `astracut-saas-motion` 스킬이 정한다. 이 파일은 그것을 MCP로 넣는 방법이다.

## 핵심 요약 (자주 틀리는 것)

1. MCP 서버(`--mods-mcp`)는 에디터가 아니라 에디터에 붙는 클라이언트다. GUI를 `--mcp-editor --project ABS`로 먼저 띄운다. 안 띄우면 `No editor connection for ...`.
2. 편집 배치마다 마지막 응답의 `revision`을 넣는다. 이미 쓴 revision은 다시 못 쓴다(`The project changed. ...`).
3. 단위가 섞여 있다. `project_cli` 명령 = 타임라인 초. `editor_edit`·`editor_timeline`·`reveal_frame` = 프레임(= 초 × fps).
4. 배치는 원자적이다. 명령 하나가 실패하면 전체가 롤백된다(파일, revision, 새 id 모두 그대로).
5. JSON 객체 값은 MCP 배열에 문자열 하나로 넣는다: `["set","/motion","{\"layer_camera\":true}"]`. `script` 파일 줄에서는 따옴표가 지워져 실패한다(`/motion`은 script에서 `set /motion [true]`).
6. 기본값 필드는 파일에서 빠진다. 그래서 `get /motion`, `set /motion/layer_camera true`가 `nothing at ...`으로 실패한다. 부모 객체를 통째로 set 한다.
7. MCP에는 `new`, `export`, `script`가 없다. 만들기와 내보내기는 헤드리스 CLI로 한다. 내보내기는 GUI를 열어 둔 채로 해도 된다.
8. 외부 CLI로 파일을 쓰면 에디터가 다시 읽고 revision이 바뀐다. 다음 편집 전에 다시 읽는다.
9. `add-clip ASSET new START`는 새 트랙을 `/tracks/0`에 넣는다. 그 뒤 트랙 index가 하나씩 밀린다. 포인터는 index, 명령 인자는 id다.
10. 끝나면 내가 띄운 GUI만 PID로 닫는다. 이름으로 죽이지 않는다(다른 세션의 `starcut.exe`도 떠 있다).

## 0. 준비

`$EXE`는 스테이징된 바이너리다: `%LOCALAPPDATA%\AstraCut\MCP\bin\live-<sha>\starcut.exe` (Git Bash: `EXE="$LOCALAPPDATA/AstraCut/MCP/bin/live-<sha>/starcut.exe"`).

- MCP 서버 = stdio JSON-RPC: `"$EXE" --mods-mcp --workspace <MODS_DIR>` (기본 모드 폴더 `%LOCALAPPDATA%\AstraCut\MCP\Mods`). `initialize` 응답은 serverInfo `astracut-mods 0.1.0`, protocol `2025-06-18`.
- `--workspace`는 `mod_*` 도구와 `editor_install_mod`만 쓴다. 프로젝트 편집은 열린 에디터 창으로 간다.
- 도구: `mod_workflow mod_list mod_create mod_inspect mod_read_file mod_write_file mod_set_icon mod_validate mod_package project_cli editor_timeline editor_text_effects editor_edit editor_auto_captions editor_caption_status editor_install_mod`.
- 서버 안내 흐름: 읽기(`project_cli` `info` 또는 `editor_timeline`) → 받은 revision으로 작은 배치 → 클립/텍스트 움직임은 `key`, 프로젝트 속성은 `get`/`set` → 없는 시각 효과는 모드 만들기+검증 → `editor_install_mod` → `add-filter MOD/FEATURE START DURATION`.

### 프로젝트 만들기 → GUI 띄우기 → 연결 확인

```bash
P="C:/abs/scene.starcut.json"                                   # 항상 절대 경로
MSYS_NO_PATHCONV=1 "$EXE" cli "$P" new 1280 720 60             # -> {"created":"C:/abs/scene.starcut.json"}
```
새 프로젝트: 트랙 id 1(Video), 2(Audio). 다음 id는 3부터. 에셋·클립·텍스트·트랙·마커가 카운터 하나(`/next_id`)를 같이 쓴다(예: `add-text` → 3, `import` 2개 → 4·5, `add-clip` → 6, `add-clip ... new` → 트랙 7·클립 8, `marker` → 9).

```powershell
$EXE = "$env:LOCALAPPDATA\AstraCut\MCP\bin\live-<sha>\starcut.exe"
$p = Start-Process -PassThru $EXE -ArgumentList '--mcp-editor','--project','"C:/abs/scene.starcut.json"'
$p.Id | Out-File -Encoding ascii C:/abs/gui_pid.txt       # 내 GUI의 PID를 보관
Start-Sleep -Seconds 6                                     # 약 6초 뒤 연결 가능. 창 제목 "AstraCut"
```
- 프로젝트 경로는 큰따옴표로 감싼 것을 다시 작은따옴표로 싸서 넘긴다(`'"C:/abs/scene.starcut.json"'`, 경로의 공백 대비).
- 첫 호출은 읽기: `project_cli {"project":P,"commands":[["info"]]}`. `No editor connection` 이나 `(os error 10061)`이면 몇 초 뒤 다시 읽는다.

### 끝내기 (내 PID만)

```powershell
Stop-Process -Id ([int](Get-Content C:/abs/gui_pid.txt))   # 3~5초 뒤 프로세스가 사라진다
```
편집은 응답 시점에 이미 디스크에 저장돼 있다. 닫아도 잃는 것이 없다.

## 1. 호출 경로와 클라이언트

1. 세션에 등록된 `astracut-mods` 도구(`project_cli` 등)를 직접 부른다. 1순위. JSON 문자열 안 따옴표가 그대로 간다.
2. 도구가 없으면 아래 `acmcp.py`를 저장해 쓴다. 한 번 실행 = 서버 시작 + `initialize` + 호출들. 실측 0.13~0.35초.
3. 헤드리스 argv: `MSYS_NO_PATHCONV=1 "$EXE" cli "$P" WORD...`. GUI가 열려 있어도 된다(§6).

```python
"""acmcp.py - stdio client for the AstraCut MCP server (astracut-mods).
usage: python -X utf8 acmcp.py TOOL '{"json":"args"}'     # one call
       python -X utf8 acmcp.py CALLS.json                 # [{"tool":..,"args":{..}}, ...] in one session
"$revision" inside args becomes the last revision returned. Stops at the first error (exit 1).
env: ASTRACUT_EXE = staged starcut.exe (required), ASTRACUT_WORKSPACE = mods folder (optional)
"""
import json, os, subprocess, sys
EXE = os.environ["ASTRACUT_EXE"]
WS = os.environ.get("ASTRACUT_WORKSPACE") or os.path.expandvars(r"%LOCALAPPDATA%\AstraCut\MCP\Mods")
p = subprocess.Popen([EXE, "--mods-mcp", "--workspace", WS], stdin=subprocess.PIPE,
                     stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
nid = 0
def rpc(method, params=None, notify=False):
    global nid
    msg = {"jsonrpc": "2.0", "method": method}
    if params is not None: msg["params"] = params
    if not notify: nid += 1; msg["id"] = nid
    p.stdin.write((json.dumps(msg) + "\n").encode("utf-8")); p.stdin.flush()
    while not notify:
        line = p.stdout.readline()
        if not line: sys.exit("server closed")
        try: r = json.loads(line)
        except ValueError: continue
        if r.get("id") == nid: return r
rpc("initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                   "clientInfo": {"name": "astracut-build", "version": "1"}})
rpc("notifications/initialized", notify=True)
a = sys.argv[1:]
calls = (json.load(open(a[0], encoding="utf-8")) if a[0].endswith(".json")
         else [{"tool": a[0], "args": json.loads(a[1] if len(a) > 1 else "{}")}])
rev, code = None, 0
for c in calls:
    s = json.dumps(c["args"], ensure_ascii=False)
    if rev: s = s.replace("$revision", rev)
    r = rpc("tools/call", {"name": c["tool"], "arguments": json.loads(s)})
    if "error" in r: print("RPC error:", json.dumps(r["error"], ensure_ascii=False)); code = 1; break
    res = r["result"]
    text = "".join(x.get("text", "") for x in res.get("content", []))
    try:
        j = json.loads(text); print(json.dumps(j, ensure_ascii=False, indent=1))
        if isinstance(j, dict) and "revision" in j: rev = j["revision"]
    except ValueError: print(text)
    if res.get("isError"): print("[isError]"); code = 1; break
p.stdin.close(); p.terminate()
sys.exit(code)
```

```bash
export ASTRACUT_EXE="$EXE"
python -X utf8 acmcp.py project_cli '{"project":"C:/abs/scene.starcut.json","commands":[["info"]]}'
python -X utf8 acmcp.py calls.json     # bash heredoc으로 만들 때는 <<'EOF' (따옴표 없는 EOF면 셸이 $revision을 빈 값으로 바꾼다)
```

`calls.json` (그대로 돌려 확인한 순서):
```json
[{"tool":"project_cli","args":{"project":"C:/abs/scene.starcut.json","commands":[["info"]]}},
 {"tool":"project_cli","args":{"project":"C:/abs/scene.starcut.json","revision":"$revision","reveal_frame":30,
   "commands":[["add-text","Hello","0","2"],["set","/motion","{\"layer_camera\":true}"],["get","/motion"]]}},
 {"tool":"editor_edit","args":{"project":"C:/abs/scene.starcut.json","revision":"$revision",
   "edits":[{"op":"set_text_effect","text":3,"phase":"in","effect":{"builtin":"Typewriter"},"duration_frames":30}]}},
 {"tool":"editor_timeline","args":{"project":"C:/abs/scene.starcut.json"}}]
```
결과: `{"text":3}`, `{"set":"/motion"}`, `{"layer_camera":true}` → `{"phase":"in","text":3}` → 타임라인. revision 카운터 1 → 2 → 3.

- 도구 에러는 `result.isError: true`, 텍스트는 `content[0].text`. 없는 도구는 JSON-RPC 에러 `{"code":-32602,"message":"Unknown tool project_cli_x"}`.
- 등록 서버의 workspace는 등록 인자로 고정이다. 다른 폴더의 모드는 `ASTRACUT_WORKSPACE`로 이 클라이언트를 띄워 다룬다(§5).

## 2. project_cli

| 인자 | 값 | 규칙 |
|---|---|---|
| `project` | `.starcut.json` 절대 경로 | 필수. 상대 경로는 에러 |
| `commands` | 문자열 배열의 배열, 1~1000개 | 필수. 한 명령 = CLI 단어들, 예 `["key","5","0","x","-0.5"]` |
| `revision` | 마지막 읽기/편집 응답의 값 | 편집 배치에 필수 |
| `reveal_frame` | 정수 ≥ 0, 프레임 | 편집 배치에서만. GUI 재생헤드를 옮기고 응답 `playhead_frame`이 같은 값. 끝을 넘으면 끝으로 잘린다(2초 프로젝트에서 9999 → 120) |

다른 인자는 거부된다. JSON 값은 문자열 하나로 넣는다. 따옴표가 살아 있다(`script`와 다르다).

읽기 응답(실측):
```json
{"changed":false,"mode":"live","path":"\\\\?\\C:\\...\\scene.starcut.json","playhead_frame":0,
 "results":[{"assets":[],"components":[],"duration":0.0,"filters":[],"fps":60,"height":720,"texts":[],
   "tracks":[{"clips":[],"id":1,"kind":"Video"},{"clips":[],"id":2,"kind":"Audio"}],"width":1280}],
 "revision":"07e6e15f9cd54fbf5ab0d79cf4c4d444:0:1:cfdabd3fa7582b26"}
```
- `results[i]` = 명령 i의 출력. 헤드리스 CLI가 찍는 JSON과 같다. `changed`는 편집이 있었을 때만 true.

### revision 흐름

```text
읽기  project_cli {"project":P,"commands":[["info"]]}              -> R1  ...:0:1:...
편집  project_cli {"project":P,"revision":R1,"commands":[...]}     -> R2  ...:0:2:...
편집  editor_edit {"project":P,"revision":R2,"edits":[...]}        -> R3  ...:0:3:...
```
- 형식 `<32hex>:<세대>:<편집 카운터>:<16hex>`. 편집 배치가 성공하면 카운터 +1.
- 외부 쓰기로 에디터가 파일을 다시 읽으면 세대와 카운터가 +1(`...:1:10:...` → `...:2:11:...`).
- `project_cli`, `editor_timeline`, `editor_edit`은 같은 revision을 주고받는다. 섞어 써도 된다.
- 실패한 배치는 revision을 바꾸지 않는다. 고쳐서 같은 revision으로 다시 보낸다.

### 편집 배치 (실측)

```json
{"project":P,"revision":R,"commands":[["import","C:/abs/red64.png","C:/abs/cyan64.png"]]}
```
→ `{"assets":[3,4]}`. 다음 배치:
```json
{"project":P,"revision":R,"reveal_frame":30,
 "commands":[["add-clip","3","1","0"],["trim-clip","5","0","4"],
   ["key","5","0","x","-0.5"],["key","5","1","x","0.5"],["key","5","2","x","0"],
   ["set","/tracks/0/clips/0/keyframes/0/curve","[0.25,0.85,0.5,1]"],
   ["add-text","Hello","0","4"],["add-clip","4","new","3"],["info"]]}
```
→ `{"clip":5}`, `{"trimmed":5}`, `{"keys":1}`, `{"keys":2}`, `{"keys":3}`, `{"set":"/tracks/0/clips/0/keyframes/0/curve"}`, `{"text":6}`, `{"clip":8}`, info. `playhead_frame` 30. 디스크 1222 → 9302 B.

- 뒤 명령은 앞 명령의 결과를 본다. 위 `/tracks/0`이 아직 트랙 1인 것은 `add-clip ... new`가 그 뒤에 있어서다.
- `add-clip ASSET new START`: 새 트랙(여기 id 7)이 `/tracks/0`(맨 위, 위에 그려짐)에 들어간다. 그 뒤 `/tracks/1` = 트랙 1. 겹친 곳에서 새 트랙의 청록이 빨강을 덮었다.
- `add-clip ASSET TRACK START`의 TRACK은 트랙 id다. 새 트랙 id 7에 다시 넣을 때는 `["add-clip","4","7","4"]`.
- `trim-clip CLIP IN DURATION`(초, IN = 소스 시작점). 이미지 클립 기본 길이는 5초다.
- 응답이 왔을 때 디스크 파일은 이미 다시 저장돼 있다(동기 자동 저장).
- 한 배치 = 장면 하나 또는 눈에 보이는 변경 하나(서버 안내). 크기는 문제가 아니다. 키 200개 배치도 40 ms.

### 결과 모양

| 명령 | 결과 |
|---|---|
| `info` | 프로젝트 요약(위 예시) |
| `get PTR` | 값 그대로 |
| `set PTR VALUE` | `{"set":"/ptr"}` |
| `import F...` | `{"assets":[3,4]}` |
| `add-clip` | `{"clip":5}` |
| `trim-clip` | `{"trimmed":5}` |
| `key` / `unkey` | `{"keys":N}` (그 레이어의 키 개수) |
| `add-text` | `{"text":6}` |
| `camera` | `{"camera":{...카메라 전체...}}` |
| `camera-key` | `{"keys":N}` |
| `group` | `{"group":9}` |
| `add-filter` | `{"filter":9}` |
| `filter-value` | `{"values":{...모든 파라미터...}}` |
| `marker` | `{"marker":12}` |

### 명령 목록

- 스키마의 지원 명령: `info get set import add-clip model-animations model-animation move-clip trim-clip split delete-clip duplicate-clip enable add-track remove-track marker key unkey add-text delete-text split-text subtitle-track add-subtitle import-subtitles show-subtitles extract-audio filters add-filter add-filter-code filter-value filter-picture lower-filter delete-filter transitions add-transition add-transition-code transition-value remove-transition group ungroup move-group create-component insert-instance variable remove-variable instance-value push-to-main reset detach swap delete-component clip-component apply-component clip-push clip-reset clip-detach delete-clip-component camera camera-key camera-unkey`.
- MCP로 실제 돌린 것: `info get set import add-clip trim-clip key unkey add-text add-filter filter-value filters transitions group marker camera camera-key camera-unkey`. 나머지는 끝 표 참고. 인자는 헤드리스 CLI와 같다(`"$EXE" cli help`로 본다. 프로젝트 경로를 넣은 `cli P help`는 `unknown command help`).
- MCP에서 거부: `export`, `script`, `track`, `export-subtitles` → `Unsupported project command: export`(같은 형식). `new`는 목록에 없다.

## 3. 편집 레시피 (project_cli, 초 단위)

좌표: 원점 화면 중앙, +x 오른쪽, +y 아래, 1.0 = 화면 절반(1280x720이면 x 640 px, y 360 px). 이미지는 scale 1에서 캔버스 높이에 맞춰진다(64 px PNG → 720x720).

| 목적 | MCP 명령 | 단위·부호·범위 | 측정 |
|---|---|---|---|
| x 위치 키 | `["key","5","0","x","-0.5"]`, `["key","5","1","x","0.5"]` | TIME 타임라인 초. 값은 화면 절반 단위 | f000 중심 x 320, f060 중심 960 |
| y 위치 키 | `["key","10","4","y","-0.3"]` | +y 아래 | 중심 y 251.5 = 360 − 0.3×360 |
| 크기 | `["key","10","4","scale","0.3"]` | 배율 | 216x216 px (720×0.3) |
| 깊이 | `["key","11","4","z","-2"]` (`position_z`로 저장) | 화면 배율 4.5/(4.5−z). 음수 = 멀리. 범위 −4..4 | z −2 → 0.692배(216 → 150 px), 중심 오프셋도 0.692배. z +2 → 1.8배 |
| 이징 | `["set","/tracks/0/clips/0/keyframes/0/curve","[0.25,0.85,0.5,1]"]` | CSS cubic-bezier `[x1,y1,x2,y2]`. 그 키부터 다음 키까지의 구간에 걸린다(구간의 시작 키에 둔다). `keyframes/K`의 K는 배열 위치 | t=.25/.5/.75 중심 717.6/889.9/948 px (예측 718.1/889.8/948.3) |
| 카메라 키 시작 | `["camera-key","1"]` | 첫 `camera-key T`가 고정 카메라를 T의 키로 바꾼다 | 이후 `camera T ...`가 키를 더하거나 바꾼다 |
| 카메라 줌 | `["camera","2","2","0","0","0","0","0","0"]` | `camera TIME ZOOM X Y TURN [Z PITCH YAW]`. 줌은 화면 중심 기준. 키 사이 선형 | 크기와 중심 오프셋이 함께 커짐. f090(zoom 1.5) 빨강 왼쪽 끝 340 px, f105(1.75) 150 px, 예측과 같음 |
| 카메라 yaw | `["camera","3","2","0","0","0","0","0","35"]` | 8개 인자가 된다(`cli help`에는 5개만 나옴) | 키에 `"yaw":35.0` 저장. f170 빨강 오른쪽 끝이 1228 px로 들어옴 |
| 카메라 팬 | `["camera-key","4"]`, `["camera","5","1","0.3","0","0","0","0","0"]` | 카메라 x/y = 화면 절반 단위. 카메라 +x → 내용이 왼쪽으로. 키가 있는 카메라에 `camera-key T`를 하면 T의 보간값으로 키를 만든다 | t=4.5(x 0.15)에서 z 0 내용 −96 px (0.15×640). 측정 장면은 그 전에 `camera 3.0167 1 0 0 0 0 0 0`으로 줌 2·yaw 35를 되돌렸다 |
| 마커 | `["marker","0.5","3"]` | `marker TIME [COLOR]`. 색은 정수 인덱스 | `{"marker":12}`, 저장 `{"color":3,"id":12,"time":0.5,"title":""}` |
| 그룹 | `["group","3","6"]` | 묶을 id들 | `{"group":9}`. 맨 위에 "Groups" 트랙(id 7)과 클립 9(에셋 8 "Group 1")가 생김 |

- `key CLIP|TEXT TIME PROPERTY [VALUE]`. 속성: `scale x y z rotate_x rotate_y rotate_z opacity pivot_x pivot_y width height`. TIME은 타임라인 초로 받고 클립 기준으로 저장한다(4초에 시작한 클립에 TIME 4 → `time 0.0`). 키 하나가 모든 채널을 담고 `channels` 비트마스크가 키 걸린 채널을 표시한다. 회전 부호·피벗·hold는 keys-curves.md 참고.
- `camera`에서 Z/PITCH/YAW를 빼면 그 시각의 보간값을 물려받는다(예: 앞 키의 yaw 35가 그대로 남는다). 8개를 다 준다. 위 표의 측정 장면은 5개로 넣었지만 물려받은 값이 모두 0이라 8개(0,0,0)와 같다. 회전 부호와 카메라 곡선은 depth-camera.md 참고.
- 그룹 뒤 텍스트는 `/compounds/0/contents/overlays/N`으로 옮겨진다. 그 텍스트에 `key`는 `No such text`로 실패한다. `["set","/compounds/0/contents/overlays/0/keyframes/1/scale","1.2"]`는 성공한다(구조만 확인). 그룹 동작은 keys-curves.md 참고.

### JSON 객체 값: layer_camera (진짜 3D 시차)

MCP(1순위):
```json
["set","/motion","{\"layer_camera\":true}"]
["set","/motion/layer_camera","false"]
```
헤드리스 argv:
```bash
MSYS_NO_PATHCONV=1 "$EXE" cli "$P" set /motion '{"layer_camera":true}'
```
- `script` 파일 줄에서는 serde 배열 형식 `set /motion [true]`를 쓴다(depth-camera.md에서 확인).
- 켠 뒤 `get /motion` → `{"layer_camera":true}`. false로 두면 `/motion`이 기본값이 되어 파일에서 빠진다.
- 측정(t=4.5, 카메라 x 0.15): true → 빨강(z 0) −96 px, 청록(z −2) −66.5 px(비 0.693 = 깊이 배율). false → 둘 다 −96 px(시차 없음).
- z 0 레이어 하나뿐이면 카메라 yaw 결과 픽셀은 true/false가 같다.

### JSON 객체 값: 텍스트 등장 효과

- MCP: `editor_edit`의 `set_text_effect`(§4).
- 헤드리스 argv(확인):
```bash
MSYS_NO_PATHCONV=1 "$EXE" cli "$P" set /overlays/0/animations '{"in":{"duration":0.5,"source":{"builtin":"Typewriter"}}}'
```
`set`은 오버레이 index(`/overlays/0`), `key`와 `set_text_effect`는 텍스트 id를 쓴다. 텍스트 스타일은 text.md 참고.

### get/set 주의

- 기본값 필드는 JSON에 없어서 `get`이 실패한다: `Command 2 failed: nothing at /motion`(새 프로젝트), `nothing at /camera/keys`(키 없음), `nothing at /effects/0/params`.
- 빠진 객체의 자식은 set 할 수 없다: `set /motion/layer_camera true` → `nothing at /motion/layer_camera`. 부모를 통째로 set 한다.
- 모드 필터 파라미터는 `/effects/N/source/Mod/params`에 있다(`/effects/N/params` 아님).
- 문자열 값: argv `set /name '"Ext798"'`(확인). MCP에서는 같은 단어 `["set","/name","\"Ext798\""]`.

## 4. editor_* 도구 (프레임 단위)

### editor_timeline

`{"project":ABS,"start_frame":0,"end_frame":61}`. 인자는 모두 선택이다. `project`를 빼면 이 세션의 대상 파일이나 기본 MCP 창.

- 범위는 끝 제외이고, 범위에 걸치는 항목을 남긴다. 잘못된 범위 → `Provide a nonnegative start_frame and a later end_frame`.
- 응답 키: `duration_frames, effects[{above,enabled,end_frame,feature,id,mod_id,name,start_frame}], fps, path, playhead_frame, project(이름), revision, selected_clips, selected_texts, subtitle_tracks[{hidden,id,language,locked,name,unlinked}], texts[{animations,enabled,end_frame,id,locked,start_frame,subtitle_track,text,text_truncated}], tracks[{clips[{asset_id,enabled,end_frame,id,name,source_in_frame,start_frame}],id,kind,locked,name}]`.
- 그룹 안 텍스트는 목록에 없다. 자막 cue도 `texts`에 나온다(`subtitle_track`에 트랙 id).

### editor_text_effects

`{"project":ABS}` → `{"builtin":{"in":[..],"out":[..],"combo":[..]},"installed":[{feature,mod_id,name,phases,default_duration_seconds,params:[{id,type,default,min,max,interpolation,keyframes,name,options?}]}]}`

- builtin in/out: `Fade`, `Slide up`, `Slide down`, `Slide left`, `Slide right`, `Typewriter`, `Word reveal`, `Bounce`, `Elastic`, `Fly through`, `Explode`. combo: `Pulse`, `Wiggle`, `Float`, `Blink`, `Wave`.
- installed(51개): `com.astracut.default`의 `in-01..in-24`, `out-01..out-17`, `spam-*`, `text-spam-*`, `legacy-text-*`, `text-elastic`, `text-explode`, `text-range-animator`, `text-neon`, 그리고 `com.astracut.director`의 `counter`. 이름은 한국어(in-10 = 타자기, out-11 = 카메라 쪽으로 커짐).
- `text-range-animator`: by grapheme|word|line|all, range_start/end/offset/softness, order forward|reverse|random, overlap, easing linear|in|out|in-out|bounce|elastic, offset_x/y(px), start_scale, rotation, start_opacity.
- `text-neon`: radius 1..100, strength 0..8, tint rgba, frequency, pulse. `counter`: first, last, finish, comma.

### editor_edit

`{"project":ABS,"revision":REV,"edits":[...1~100개]}`. 위치와 길이는 모두 프레임. 응답 `{"changed":true,"results":[...],"revision":...}`(path/mode/playhead 없음). 원자적이다.

| op | 예시 | 결과 |
|---|---|---|
| `split_clip` | `{"op":"split_clip","clip":5,"frame":60}` | `{"clip":5,"right_clip":11}` |
| `trim_clip` | `{"op":"trim_clip","clip":11,"duration_frames":30,"source_in_frame":15}` (`start_frame` 선택) | `{"clip":11}` |
| `move_clip` | `{"op":"move_clip","clip":11,"start_frame":90}` (`track` 선택) | `{"clip":11}` |
| `delete_clip` | `{"op":"delete_clip","clip":11,"ripple":false}` | `{"clip":11}` |
| `add_subtitle_track` | `{"op":"add_subtitle_track","name":"English","language":"en","cues":[{"start_frame":0,"end_frame":60,"text":"First cue"},{"start_frame":60,"end_frame":120,"text":"Second cue"}]}` | `{"cues":[13,14],"track":12}` (트랙 id 다음에 cue id가 순서대로) |
| `add_subtitles` | `{"op":"add_subtitles","track":12,"cues":[{"start_frame":120,"end_frame":150,"text":"Third cue"}]}` | `{"cues":[15],"track":12}` |
| `update_subtitle` | `{"op":"update_subtitle","cue":13,"text":"First cue (edited)","end_frame":50}` | `{"cue":13}`. 50프레임 → 0.8333초로 저장 |
| `delete_subtitle` | `{"op":"delete_subtitle","cue":14}` | `{"cue":14}` |
| `set_text_effect` | 아래 표 | `{"phase":"in","text":10}` |

`set_text_effect`: `text` = 텍스트 id(자막 cue id도 됨), `phase` = `in` / `out` / `combo`, `effect` 필수(`null` = 제거).

| 목적 | 인자 | 저장 결과 |
|---|---|---|
| 타자기 등장 | `"phase":"in","effect":{"builtin":"Typewriter"},"duration_frames":30` | `animations.in = {"duration":0.5,"source":{"builtin":"Typewriter"}}` |
| 페이드 퇴장 | `"phase":"out","effect":{"builtin":"Fade"},"duration_frames":20` | duration 0.3333 |
| 반복 효과 | `"phase":"combo","effect":{"builtin":"Pulse"}` (길이 생략) | duration = 텍스트 길이(2.0초) |
| 모드 효과 | `"phase":"combo","effect":{"mod_id":"com.astracut.default","feature":"spam-01","params":{"word":1}}` | `source.mod`, 나머지 파라미터는 기본값으로 채움 |
| 제거 | `"phase":"in","effect":null` | 그 phase 삭제 |

- 렌더 측정: Typewriter. "Hello" 30프레임에서 흰 글자 폭 0/24/49/57/67/92 px(f003/006/012/018/024/031), 글자당 0.1초.
- 이름이 틀리면 `Edit 1 failed: Unknown built-in effect for this phase. Call editor_text_effects`.

## 5. 모드 (없는 시각 효과 붙이기)

순서: 모드 만들기+검증 → `editor_install_mod` → `add-filter MOD/FEATURE START DURATION`. 이미 있는 모드는 설치부터.

```bash
# 다른 폴더(예: video-toolkit 저장소의 mods/)의 모드를 복사 없이 다룬다
ASTRACUT_WORKSPACE='C:\path\to\video-toolkit\mods' python -X utf8 acmcp.py calls.json
```

| 도구 | 인자 | 결과 |
|---|---|---|
| `mod_list` | `{}` | `{"mods":[workspace 폴더 이름들]}` |
| `mod_create` | `{"mod_id":"studio.name.pack","name":"Pack","template":"effect"}` | `{files:["manifest.json","main.rhai","icon.png"], folder, id}` |
| `mod_read_file` / `mod_write_file` | `{"mod_id","file"}` / `{"mod_id","file","text","replace":true}` | 글 / `{bytes, file}` |
| `mod_validate` | `{"mod_id":"astracut.emphasis"}` | `{files, hash, manifest}` |
| `mod_package` | `{"mod_id"}` | `{archive:"…/<id>-<버전>.acmod", hash, id}` |
| `editor_install_mod` | `{"mod_id":"astracut.emphasis","project":ABS}` | `{"changed":true,"mod_id":"astracut.emphasis","status":"Active","version":"1.0.0"}`. 다시 하면 `changed:false` |

- 설치는 사용자의 AstraCut에 계속 남는다. 그 뒤로는 헤드리스 `cli ... add-filter astracut.emphasis/lantern`도 된다.
- 설치 직후 새 feature 이름이 `filters` 결과에 나온다. 안 나오면 팩 안의 기능 하나가 틀린 것이다. 메시지는 없다. `mod_validate`를 돌린다.
- 만드는 순서와 오류는 [effects.md](effects.md) §11.6.

적용(초 단위). `add-filter MOD/FEATURE START DURATION`, `filter-value FILTER_ID PARAM VALUE`. MCP:
```json
["add-filter","astracut.emphasis/lantern","3","1"]
["add-filter","astracut.framing/card","0","1"]
["filter-value","16","zoom","1.3"]
```
헤드리스 argv: `MSYS_NO_PATHCONV=1 "$EXE" cli "$P" add-filter astracut.emphasis/lantern 3 1`.

- `add-filter` → `{"filter":9}`. `/effects/0`에 저장: `{"duration":1.0,"enabled":true,"id":9,"source":{"Mod":{"feature":"lantern","mod":"astracut.emphasis","params":{"center_x":0.5,"center_y":0.5,"dim":0.91,"fade":0.13,"feather":0.17,"radius":0.16,"tighten":0.24},...}},"start":3.0,"strength":1.0}`.
- `filter-value`의 FILTER_ID는 `add-filter`가 돌려준 id다(위 card는 `{"filter":16}`). 파라미터 하나만 바꾸고 `{"values":{...모든 파라미터...}}`를 돌려준다(card `zoom` 2.6 → 1.3, 나머지 그대로).
- 측정(lantern 3초, 1초): 타임라인 start_frame 180, end_frame 240. f210에서 중앙 약 212 px 원 밖이 거의 검정(텍스트 포함). f239에 색이 다 돌아온다.
- emphasis feature: `row`(center_y, box_h, feather, dim, fade), `exclude`(center_x/y, size_ratio, weight, dim, draw), `lantern`(center_x/y, radius, feather, dim, tighten, fade), `panel`(center_x/y, box_w/h, warm, weight, dim, fade). 다른 모드, `lower-filter`, 클립 효과는 effects.md 참고.

## 6. 디스크 · 외부 편집 · 내보내기

- 자동 저장: 편집이 성공하면 응답 직후 파일 크기와 sha1이 바뀌어 있다. 실패한 배치는 파일을 건드리지 않는다.
- GUI가 열린 채 외부 CLI로 쓰기: `MSYS_NO_PATHCONV=1 "$EXE" cli "$P" set /name '"Ext798"'`(98 ms). 바로 다음 `project_cli` 읽기(47 ms 뒤)가 새 값을 돌려주고 revision 세대가 오른다. 옛 revision은 `The project changed. Call editor_timeline again before applying edits`로 거부된다.
- 그러니 헤드리스 CLI 편집과 MCP 편집은 섞어 써도 된다. 외부 쓰기 뒤마다 revision을 다시 읽는다. 세대(두 번째 필드)가 올랐는지 보면 다시 읽혔는지 알 수 있다.

내보내기(MCP로는 안 됨. GUI를 연 채로 4번 확인):
```bash
MSYS_NO_PATHCONV=1 "$EXE" --project "$P" --export "C:/abs/out.mp4"     # stdout: Exported C:/abs/out.mp4, exit 0
ffmpeg -v error -i C:/abs/out.mp4 -vf "select=eq(n\,N)" -fps_mode passthrough -frames:v 1 fN.png   # 프레임 N
```
- 결과 1280x720 60 fps, 5초 → 300프레임. 내보내기는 프로젝트 파일을 바꾸지 않는다(sha1 그대로). GUI는 계속 돌고 그 뒤 MCP 호출도 된다.
- 시간: 720p60 240~300프레임에 40~91초(NVENC, GUI 열림, 다른 작업과 겹침). 부하에 따라 다르다.
- 이 ffmpeg(9.0.2)에는 `-vsync`가 없다. `-fps_mode passthrough`를 쓴다.
- 출력 파일이 이미 있으면 `AstraCut: Output already exists`(exit 1)로 실패한다. 새 이름으로 내보낸다(keys-curves.md).
- MCP로만 만든 curve, 카메라 zoom/yaw/pan, z 시차, Typewriter, lantern이 모두 헤드리스 내보내기에 나왔다. 같은 장면을 `script` + argv로 만들어도 측정값이 같았다.

## 7. 에러 텍스트

`Command N` / `Edit N`의 N은 배치 안에서 1부터 센다.

| 상황 | 텍스트 |
|---|---|
| 편집에 revision 없음 | `Read the project revision before editing` |
| 편집에 낡은/엉터리/이미 쓴 revision | `The project changed. Call editor_timeline again before applying edits` |
| 읽기 배치에 낡은 revision | `The project changed. Read its current revision` |
| 읽기 배치에 `reveal_frame` | `Use reveal_frame with an edit batch` |
| `reveal_frame` −1 | `Invalid frame number: -1` |
| 모르는 인자 | ``Invalid tool arguments: unknown field `bogus`, expected one of `project`, `commands`, `revision`, `reveal_frame` `` |
| `project` 빠짐 | ``Invalid tool arguments: missing field `project` `` |
| 명령 0개 또는 1001개 | `Provide 1–1000 commands` |
| `[[]]` | `A CLI command cannot be empty` |
| 상대 경로 | `Provide an absolute path to an existing .starcut.json project` |
| 파일 없음 | `Cannot find the project file: The system cannot find the file specified. (os error 2)` (폴더도 없으면 `...path specified. (os error 3)`) |
| 파일은 있으나 MCP 창에 안 열림 / GUI 닫힘 | `No editor connection for \\?\C:\...\scene.starcut.json. In AstraCut, open the project and choose File > Open MCP connection in that window.` |
| project 없이 `editor_timeline`, 에디터 없음 | `In AstraCut, open the project and choose File > Open MCP connection in that window.: Could not reach the editor: No connection could be made because the target machine actively refused it. (os error 10061)` |
| 잘못된 포인터 | `Command 1 failed: nothing at /nonexistent/zzz` |
| 타입 틀림 | `Command 1 failed: that value does not fit there: invalid type: string "sixty", expected u32` |
| 없는 텍스트 / 그룹 안 텍스트에 `key` | `Command 1 failed: No such text` |
| 없는 텍스트 삭제 | `Command 2 failed: Text overlay does not exist` |
| 틀린 key 속성 | `Command 1 failed: unknown property wobble: scale x y z rotate_x rotate_y rotate_z opacity pivot_x pivot_y width height` |
| 같은 트랙 클립 겹침 | `Command 1 failed: Clips 5 and 9 overlap on track 1` |
| 마커 색에 hex | `Command 1 failed: invalid digit found in string` |
| MCP에 없는 명령 | `Unsupported project command: export` |
| 모르는 edit op | ``unknown variant `explode_clip`, expected one of `split_clip`, `trim_clip`, `move_clip`, `delete_clip`, `add_subtitle_track`, `add_subtitles`, `update_subtitle`, `delete_subtitle`, `set_text_effect` `` |
| edit에서 없는 클립 | `Edit 2 failed: Clip 9999 does not exist` |
| phase에 없는 builtin | `Edit 1 failed: Unknown built-in effect for this phase. Call editor_text_effects` |
| 같은 트랙 자막 겹침 | `Edit 6 failed: Subtitles on the same track must not overlap` |
| 그룹 안 텍스트에 `set_text_effect` | `Edit 6 failed: No such text` |
| 모드 폴더 없음 | `The system cannot find the file specified. (os error 2)` |
| 틀린 mod id | `Mod id must be a lowercase reverse-domain id such as studio.example` |
| 없는 도구 | JSON-RPC `{"code":-32602,"message":"Unknown tool project_cli_x"}` |

원자성 실측: `["set","/name","X"],["delete-text","99999"]` → `Command 2 failed: Text overlay does not exist`, `/name` 그대로. editor_edit `trim_clip` + `split_clip 9999` → `Edit 2 failed: ...`, 클립 그대로. 실패한 `add-clip`이 잡았던 id 9는 다음 성공 때 다시 쓰였다.

## 8. 지연 시간 (왕복)

| 호출 | 시간 |
|---|---|
| 읽기(`info`, `get`, `editor_timeline`) | 4~20 ms |
| 편집 배치 | 15~110 ms |
| `key` 60개 한 배치 / 200개 한 배치 | 78 ms / 40 ms |
| `editor_text_effects` | 42~58 ms |
| `editor_install_mod` | 20~77 ms |
| 클라이언트 1회(python + 서버 시작 + initialize + 호출 1~4개) | 0.13~0.35초 |
| 외부 CLI `set` 1번 | 약 0.1초 |

## 9. 단위 한눈에

| 자리 | 단위 | 예 (60 fps) |
|---|---|---|
| `project_cli`의 시간(`key`, `trim-clip`, `add-text`, `add-filter`, `camera`, `marker`) | 타임라인 초 | `add-filter ... 3 1` → start_frame 180, end_frame 240 |
| `editor_edit`, `editor_timeline`, `reveal_frame`, `playhead_frame` | 프레임 | `duration_frames` 30 → 0.5초, 20 → 0.3333초 |
| 저장된 키 `time` | 클립 기준 초 | 4초 시작 클립에 `key ... 4 ...` → 0.0 |
| 위치 x/y, 카메라 x/y | 화면 절반 = 1.0, 원점 중앙, +y 아래 | x 0.5 = +320 px (1280 폭) |
| 카메라 x 부호 | +x → 내용이 왼쪽 | x 0.15 → −96 px |
| z | 배율 4.5/(4.5−z), 범위 −4..4 | z −2 → 0.692배, z +2 → 1.8배 |
| scale | 배율. 이미지는 캔버스 높이에 맞춤 | 64 px PNG, scale 0.3 → 216 px |
| 마커 색 | 정수 인덱스 | `marker 0.5 3` |

## 안 되는 것 / 확인 안 된 것

| 항목 | 상태 | 에러 / 근거 | 대안 |
|---|---|---|---|
| MCP로 `export` | FAILED | `Unsupported project command: export` | 헤드리스 `"$EXE" --project P --export OUT.mp4` (GUI 열린 채 됨) |
| MCP로 `script` | FAILED | `Unsupported project command: script` | 명령들을 한 배치 배열로 보낸다(최대 1000개) |
| MCP로 `track`, `export-subtitles` | FAILED | `Unsupported project command: track` (같은 형식) | 헤드리스 CLI (여기서는 미확인) |
| MCP로 `new` | 목록에 없음 | 스키마 지원 명령에 없다 | 헤드리스 `cli P new W H FPS` (확인) |
| `script` 줄의 JSON 객체 | FAILED | `invalid type: string "{layer_camera:true}", expected struct MotionScene` | MCP 배열 또는 argv 한 줄. `/motion`은 script에서 `set /motion [true]` |
| 마커 hex 색 | FAILED | `Command 1 failed: invalid digit found in string` | 정수 색 인덱스 |
| 기본값 필드 `get`, 빠진 부모의 자식 `set` | FAILED | `nothing at /motion`, `nothing at /motion/layer_camera` | 부모 객체째로 set |
| z 범위 밖 | FAILED | `Invalid clip <클립 id>` (클램프가 아니라 거부, depth-camera.md) | −4..4 안으로 |
| 그룹 안 텍스트에 `key` / `set_text_effect` | FAILED | `No such text` / `Edit 6 failed: No such text` | `/compounds/0/contents/overlays/N/...` 포인터 set (구조만 확인, 렌더 미측정, keys-curves.md) |
| Typewriter 외 `set_text_effect`의 렌더 | UNTESTED | MCP로는 구조만 확인 | 같은 `animations` 구조의 렌더는 text.md |
| `editor_auto_captions` | UNTESTED | `editor_caption_status`만 확인: `{"message":"No automatic caption job has been started","status":"idle"}` | 자막은 `add_subtitle_track` / `add_subtitles` |
| `mod_create`, `mod_write_file`, `mod_package`, `mod_set_icon` | UNTESTED | 스키마만 확인(`mod_create` template: `command effect generator text-effect`) | 형식은 `mod_workflow`로 읽는다. 검증은 `mod_validate` |
| MCP 배치 실행 취소(undo) | GUI-ONLY | 도구 설명에만 undoable | 되돌릴 값을 직접 다시 set |
| `reveal_frame` 뒤 미리보기 갱신 | GUI-ONLY | 응답 `playhead_frame`만 확인 | 확인은 내보낸 프레임으로 |
| GUI 사용자가 동시에 편집 | UNTESTED | revision 검사가 보호 장치 | 에러가 나면 다시 읽고 다시 보낸다 |
| `--mcp-editor` 없이 연 창에 연결 | GUI-ONLY | File > Open MCP connection 필요 | `--mcp-editor --project ABS`로 새로 띄운다 |
| MCP로 안 돌린 명령 | UNTESTED | `model-animations model-animation move-clip split delete-clip duplicate-clip enable add-track remove-track delete-text split-text subtitle-track add-subtitle import-subtitles show-subtitles extract-audio add-filter-code filter-picture lower-filter delete-filter add-transition add-transition-code transition-value remove-transition ungroup move-group create-component insert-instance variable remove-variable instance-value push-to-main reset detach swap delete-component clip-component apply-component clip-push clip-reset clip-detach delete-clip-component` | 헤드리스 검증은 keys-curves.md, effects.md, shapes-cards.md, text.md |
