---
name: astracut-build
description: AstraCut 편집기에서 실제로 만드는 방법. 라이브 MCP(look, edit, see, help, mod)와 CLI, 소리를 한 번에 맞추는 mix(게임·일상 유튜버 기준), 자막을 말에 맞추기(싱크)와 나누기, 키프레임과 베지어 곡선, 좌표와 단위, 3D 깊이(z·layer camera·카메라·null·기울기·초점 흐림 대체), 도형 카드, 텍스트, 효과·마스크·전환·모드, 내보내기를 다룬다. 모든 레시피는 내보낸 프레임을 픽셀로 재서 확인했다. AstraCut 프로젝트(.starcut.json)를 열거나 편집하거나 내보낼 때, MCP 오류가 날 때 쓴다. 무엇을 어떻게 연출할지는 astracut-saas-motion, 효과음은 astracut-sfx가 정한다.
---

# AstraCut 빌드

AstraCut(`starcut.exe`)을 명령으로 다루는 방법이다. 아래 내용은 빌드 `live-7e82c83ebe8c`(2026-12-17)에서 내보낸 영상 프레임을 재서 확인했다. 확인되지 않은 것과 안 되는 것은 각 참고 문서 맨 끝 표에 따로 적었다.

- 무엇을, 언제, 어떤 곡선과 깊이로 움직일지: `../astracut-saas-motion/SKILL.md`
- 효과음 찾기·복원·배치: `../astracut-sfx/SKILL.md`

## 1. 실행 파일과 경로 세 가지

`$EXE` = `%LOCALAPPDATA%\AstraCut\MCP\bin\live-<sha12>\starcut.exe` (가장 최근 폴더). 직접 지은 빌드를 쓰려면 환경 변수 `ASTRACUT_EXE`에 그 `starcut.exe`를 적는다. Inter는 실행 파일 옆 `fonts\` 폴더나 설치된 글꼴에 있어야 나온다. 소스 저장소의 `assets\fonts`는 편집기가 찾지 않는다 [R]. 어디에도 없으면 조용히 Arial로 바뀐다. 긴 내보내기 전에 한 장을 내보내 글자 폭을 본다.

| 경로 | 언제 | 명령 모양 | 주의 |
|---|---|---|---|
| **라이브 MCP** `look` `edit` `see` `help` `mod` | 사용자가 보는 에디터에서 편집할 때(기본) | `edit {"script":"t = text \"안녕\" 1 2 size=96\nanim t 1>1.5 y=0.2>0 opacity=0>1"}` | GUI가 그 프로젝트를 MCP 연결로 열고 있어야 한다. 여러 줄을 한 번에 보낸다. 만들기와 내보내기는 없다. [references/edit.md](references/edit.md) |
| 같은 말의 CLI | 터미널에서 | `"$EXE" cli P.starcut.json look\|edit\|see\|help …` | 창이 열려 있으면 창에, 아니면 파일에 적용한다 |
| 옛 MCP `project_cli` | 도구 목록에 `look`이 없는 옛 빌드 | `{"project":ABS,"revision":REV,"commands":[["key","5","0","x","-0.5"]]}` | 편집마다 최신 `revision`. [references/mcp.md](references/mcp.md) |
| 헤드리스 CLI | 프로젝트 만들기, 내보내기, GUI 없이 빌드 | `"$EXE" cli P.starcut.json COMMAND ARGS...` | Git Bash에서는 `MSYS_NO_PATHCONV=1`을 붙인다(`/tracks/0`이 윈도 경로로 바뀐다) |
| `script FILE` | 따옴표 없는 명령 여러 줄을 한 번에 | 한 줄에 명령 하나 | 큰따옴표가 지워진다 → JSON 객체 불가. 한 줄이라도 실패하면 아무것도 저장 안 됨 |

MCP 서버는 `"$EXE" --mods-mcp --workspace %LOCALAPPDATA%\AstraCut\MCP\Mods`이고, Claude Code에는 `astracut-mods`로 등록되어 있다. 서버는 에디터가 아니라 에디터에 붙는 클라이언트다.

## 2. 라이브 MCP로 편집하는 순서

1. 프로젝트가 없으면 헤드리스로 만든다: `"$EXE" cli "C:/abs/demo.starcut.json" new 1920 1080 60`
2. GUI를 그 파일로 띄우고 PID를 적어 둔다(PowerShell):
   `$p = Start-Process -PassThru $EXE -ArgumentList '--mcp-editor','--project','"C:/abs/demo.starcut.json"'; $p.Id`
   이미 열린 창이면 **파일 → MCP 연결 열기**. 6초쯤 뒤에 연결된다.
3. `look`으로 ID와 구조를 본다. 길면 `look "10-25"`.
4. 장면 하나를 글 하나로 써서 `edit`에 보낸다. 전부 되거나 전부 안 되고, 응답이 오면 이미 저장돼 있다. `!` 경고를 고친다.
   같은 애니메이션이나 효과를 두 번 넘게 쓰거나 내장 효과로 품질이 모자라면, 키를 베끼지 말고 `mod`로 한 번 만들어 모두에 건다([edit.md](references/edit.md) §7).
   바뀐 순간을 `see "3.0-3.8/8"`로 본다. 소리가 있으면 마지막에 `mix gaming` 또는 `mix daily`.
5. 내보내기는 MCP에 없다. GUI를 연 채로 헤드리스로 내보낸다: `"$EXE" --project ABS --export C:/abs/out.mp4` (같은 이름이 있으면 실패 → 새 이름).
6. 옛 `project_cli`를 쓰는 스크립트라면 편집마다 응답의 새 `revision`을 다음에 넣고, 외부 CLI로 파일을 고쳤으면 다시 읽는다.
7. 끝나면 **내가 띄운 PID만** 닫는다: `Stop-Process -Id <PID>`. 다른 `starcut.exe`(다른 세션의 MCP 서버)는 건드리지 않는다.

여러 명령을 계획대로 넣는 일은 `../astracut-saas-motion/scripts/plan.py run PLAN.json --mcp`가 대신한다(바인딩·포인터 해석·배치·revision 처리 포함).

## 3. 좌표와 단위 (모든 경로 공통)

| 항목 | 값 |
|---|---|
| 위치 x, y | 원점 = 화면 가운데, 1.0 = 캔버스 절반, **+y = 아래**. px → `x = 2·px/W − 1`(왼쪽 위 기준) 또는 `x = px_from_centre/(W/2)` |
| 이미지 크기 | scale 1 = 캔버스 안에 contain으로 맞춘 크기. 표시 px → `scale = 표시폭 / (min(W/pw, H/ph)·pw)` |
| 도형 | 도형 캔버스 W×H가 같은 규칙으로 맞춰진다. 1:1 = `max(Wc/W, Hc/H)` |
| 텍스트 | `font_size` = 출력 px의 줄 높이(Inter 대문자 높이 = 0.60·fs). 새 텍스트는 어두운 배경 `[0,0,0,160]`과 `position_y 0.7`로 생긴다 → `background [0,0,0,0]` |
| z (`position_z`) | −4..4, **+ = 가까이**. 화면 배율 `4.5/(4.5−z)`(focal 72). 깊이가 다르면 트랙 순서가 아니라 깊이 순서로 그린다 |
| 회전 | 도(°). `rotate_z` + = 시계. 클립 `rotate_y`(yaw) + = 오른쪽 가장자리가 가까워짐, `rotate_x`(pitch) + = 위 가장자리가 가까워짐 |
| 시간 | `key`의 TIME = 타임라인 초, 저장은 클립 기준. JSON `keyframes[].time`도 클립 기준. 카메라 키·null 키 = 타임라인 초 |
| 곡선 | `curve` [x1,y1,x2,y2](CSS cubic-bezier)를 구간 **시작** 키에. y는 0..1 밖도 된다(오버슈트) |
| ID와 포인터 | 명령 인자는 id(`key 5 ...`), JSON 포인터는 index(`/tracks/0/clips/0`). `add-clip A new`는 새 트랙을 `/tracks/0`(맨 위)에 넣어 index를 민다 |

## 4. 자주 틀리는 것

1. `set /motion/...`처럼 기본값이라 파일에 없는 필드의 하위를 set → `nothing at ...`. 부모 객체(`/motion`, `/camera`)를 통째로 set 한다.
2. null id를 넣기 전에 `set /next_id`를 올리지 않음 → `Next identifier must exceed all used identifiers...`.
3. JSON 키프레임에 `channels`를 빼면 z·pitch·yaw가 조용히 무시된다(기본 31). z 2048, pitch 32, yaw 64를 더한다.
4. 한 키에서 시작하는 모든 채널은 같은 곡선을 탄다. 한 물체가 같은 시각에 하는 일은 `anim` 한 줄에 쓴다(이동과 페이드를 함께). 다른 곡선이 필요하면 키를 1프레임 어긋나게 둔다. `anim`은 부딪치면 스스로 한 프레임 비키고 `!`로 알려 준다.
5. 클립 피벗 필드는 `anchor_x`/`anchor_y`다. `pivot_x`는 `key`의 속성 이름일 뿐이다. 피벗은 회전에만 영향을 준다(scale은 항상 가운데 기준).
6. `layer_camera`가 꺼져 있으면 카메라를 움직여도 시차가 없다.
7. 렌즈 DOF(조리개·보케)는 없지만 깊이별 블러로 만든다. 정적 흐림은 클립 `effect` `{"kind":"Blur","strength":0.1~0.2}`(키 불가). 초점 당기기·블러 인/아웃은 클립 `vfx`의 `{"Builtin":"Blur"}` 블록 `keyframes.strength`(3D 장면에서 렌더 확인, depth-camera.md §9.1) 또는 `in`/`out` 단계(effects.md §3). 시그마 = 24 px × strength(캔버스와 무관, 1에서 멈춤). `add-filter 블러`가 만드는 Mod 블러는 세기 키를 무시한다. 텍스트 vfx Builtin Blur는 무효(Mod legacy-blur `in`만).
8. 셔터(모션 블러)는 카메라와 null의 움직임에만 걸리고 샘플이 5개다. 클립과 글이 스스로 움직이면 `motion_blur=0.05`(effects.md §9). 1920 기준 약 32 px/프레임(가는 글자는 16)을 넘으면 복사본 5겹이 보이므로 휩에는 `/effects` GLSL 방향 블러를 그 프레임에만 더한다(depth-camera.md §4, effects.md §10.4).
9. 서리 유리(뒤 배경 블러): 3D 카메라가 움직이면 흐린 배경 복사본 + 알파 트랙 매트(shapes-cards.md §12.1). `/effects` 배경 블러 블록은 평면 샷에서만 맞다(카메라가 움직이면 어긋남). 색수차·8 fps 그레인·가장자리 블러·화면 전체 LUT는 `/effects` GLSL로 된다(effects.md §10). GLSL `uniform`은 키를 못 받는다(`strength` 키와 `time`으로 움직인다). LightSweep `center_x`는 화면 %가 아니라 클립 그림 %다. 비용: 1080p60 효과 전부 0.56 s/프레임 vs 기본 0.23(effects.md §13).
10. 글꼴 이름 `Inter Bold`, `Inter Regular`는 없다(조용히 Arial). `Inter`, `Inter Medium`, `Inter SemiBold`, `Inter ExtraBold`, `Inter Black`, 700은 `"bold":true`. 한글은 `Pretendard`.
11. 이 ffmpeg(9.x)에는 `-vsync`가 없다. 프레임 추출: `ffmpeg -v error -i OUT.mp4 -vf "select=eq(n\,N)" -fps_mode passthrough -frames:v 1 fN.png`.
12. 타임라인에 놓은 모드 블록의 `strength`는 듣지 않는다(늘 100 %). 모드의 파라미터에 키를 준다. `vfx`에 건 모드에서만 듣는다(effects.md §11.1).
13. 프로젝트가 가리키는 모드가 없거나 팩의 기능 하나가 틀리면 효과가 말없이 사라진다. `filters`로 목록을 보고 `mod_validate`로 검증한다.
14. "그룹"은 복합 클립 하나뿐이다(`group A B … name="가격 카드"`, ⌘G). **그룹을 만들 때마다 무엇인지 알 수 있는 이름을 넣는다.** "Group 1"로 남겨 두지 않는다(edit.md §3.1). 클립·텍스트의 `group` 필드는 없어진 기능이다. 카드는 그룹의 끝에서 12 px 넘게 떨어뜨리고, 가장 크게 보일 크기로 그린다(keys-curves.md §8).
15. 프로젝트 파일을 직접 쓸 때 시각을 반올림하지 않는다. 빈 프레임이 하나 생긴다(keys-curves.md §4).
16. 텍스트는 같은 타임라인의 모든 클립 위에 그려진다. 글 위에 무엇을 올리려면 글을 그룹에 넣는다(text.md §3).
17. **도형은 편집기의 도형으로 만든다**(`shape rect|ellipse|line|arrow|polygon|star …`, shapes-cards.md §1). 사각형, 둥근 카드, 알약, 원, 선, 단색·그라디언트 바탕을 위해 .png를 그리거나 가져오지 않는다. 투명 `blank.png`도 쓰지 않는다. 그림 파일은 사진, 로고, 화면 캡처, 도형으로 못 그리는 질감에만 쓴다.
18. **음악과 효과음은 실제로 있는 것을 받아 쓴다.** 코드로 만들지 않고, 편집기에 든 합성 배경음과 효과음도 쓰지 않는다(`clip`이 거절한다). 찾는 법: `../astracut-sfx/references/music.md`.
19. **시험 삼아 놓은 것은 이름을 "시험"으로 짓고 본 다음 바로 지운다.** 참고 사진은 `web`으로 보고 타임라인에 올리지 않는다.

## 5. 참고 문서

| 문서 | 내용 |
|---|---|
| [references/edit.md](references/edit.md) | **먼저 볼 문서.** look·edit·see·help·mod, 편집하는 글의 규칙과 동작, 소리 맞추기 `mix`와 역할별 기준 크기, 되풀이되는 효과를 모드로 만드는 기준(§7) |
| [references/subtitles.md](references/subtitles.md) | **자막을 만들거나 고칠 때 먼저 본다.** 말에 싱크 맞추기(`look speech`), 뜻 단위로 나누기, 유지 시간, 확인 |
| [references/mcp.md](references/mcp.md) | 옛 도구 project_cli·editor_*의 응답과 오류 문구 전체, 창 띄우기, 지연 시간, 파이썬 MCP 클라이언트 |
| [references/keys-curves.md](references/keys-curves.md) | `key` 속성·채널 비트·키프레임 JSON, 곡선 측정표(오버슈트·예비동작 포함), hold 대체, 그룹과 그룹에서 지킬 것, 마커, 내보내기 형식, script 파서 규칙 |
| [references/depth-camera.md](references/depth-camera.md) | 카메라 8인자·곡선, layer_camera 시차 공식, z 법칙·그리기 순서, focal, 1노드/2노드·궤도, wiggle·shutter, null·부모·camera_parent, 카드 기울기, 3D 텍스트, DOF 대체, 1920x1080 권장값, 실행된 예제 |
| [references/shapes-cards.md](references/shapes-cards.md) | 도형 클립(ShapeGraphic) JSON, 1:1 픽셀, 둥근 카드·선·그라디언트·테이퍼·트림 드로우온·반복·모프·불리언, 도형 효과, 유리 카드, 선명도 규칙 |
| [references/text.md](references/text.md) | 글꼴 이름·한글, 크기·위치·간격, 색·배경 알약·외곽선·그림자·글로우, spans, 내장 애니메이션(Typewriter 등)·콤보, 텍스트 키·3D, 경계 예측 |
| [references/effects.md](references/effects.md) | 효과가 붙는 세 곳, EffectKind, 블러·글로우·그림자, 색·페이드·블렌드, 마스크, 트랙 매트, 서리 유리, 내장 전환, 모션 블러, 셰이더 효과(GLSL 스윕·그레인·색수차·방향 블러·LUT·가장자리 블러), 모드(명령, 설치, 새로 만들기), 렌더 비용 |
