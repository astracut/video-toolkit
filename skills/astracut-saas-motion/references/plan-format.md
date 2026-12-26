# plan.py 플랜 형식 (JSON → AstraCut)

`scripts/plan.py`가 읽는 샷 플랜의 모든 필드, 프리셋 표, 실행 방법이다. 무엇을 언제 움직일지는 [director.md](director.md)와 [shot-templates.md](shot-templates.md)가 정한다. AstraCut 쪽 명령·필드는 astracut-build 참조(`../../astracut-build/references/*.md`)에 있다.
표기: 시간은 60 fps 프레임 먼저, 초는 괄호. "(렌더 확인)" = 이 스킬의 템플릿을 내보내 프레임으로 본 것. "(코드)" = plan.py 소스 기준.

## 핵심 요약
1. 시간 값은 숫자 = 초, `"18f"` = 프레임(`canvas`의 fps로 센다. 문서의 수는 60 fps 기준이라 30 fps 캔버스에서는 반으로 적는다). 샷 안(`layers`, 샷 `rigs`, 샷 `camera`, `stagger`, `sfx`)은 **샷 시작 기준**이다. 최상위 `rigs`·`camera`만 절대 시간이다.
2. `pos`는 화면 중앙 기준 px(+y 아래)이고 **쉬는(rest) 위치**다. rig 자식도 화면 절대 px로 적는다. plan.py가 rig 위치를 빼서 넣는다.
3. `z`(−4..4, + = 가까이)를 바꿔도 쉬는 크기·위치는 자동 보정된다. 바뀌는 것은 카메라 반응(시차)과 그리기 순서뿐이다. 카메라를 p만큼 밀었을 때 z/4.5 ≥ F·(1−p)이면(F = focal_mm/72) 눈을 지나 안 그려진다(check가 프레임마다 본다).
4. 레이어 `keys`: `dx/dy` = 직전 값에 더하는 px, `x/y` = 화면 절대 px(커서 부품이면 화살표 끝이 그 점에 온다), `scale` = 쉬는 크기의 배수, `z/rx/ry/rot` = 직전 값에 더함(`"abs": true`면 절대값).
5. rig 하나에 움직임 하나. 같은 rig에서 두 구간이 겹치면 compile이 에러로 멈춘다. 두 번째 움직임은 자식 rig(`"parent"`)에 싣는다.
6. rig 키 `to`/`from`은 **rig 쉬는 자세 기준**이다(누적이 아님). `x/y`는 화면 절반 단위, `dx/dy`는 px다.
7. 키 객체 하나에 곡선 하나다. 같은 프레임에서 다른 곡선으로 시작하는 채널은 1f 옆으로 옮긴다(버전 5와 3). 버전 4는 0.002 s 옆에 두는데, 에디터는 저장할 때 키를 프레임에 맞추고 겹친 키를 버린다[코드]. 그래서 버전 4의 그 페이드는 사라진다. 버전 4 플랜에는 `"curve_slots": "frame"`을 적는다(§4.4).
8. 카메라 `"cut": true` = 새 화면 시작(빠진 값은 기본값). 이전 화면은 컷 1f 전 프레임 값으로 끝나고 그 직후 점프한다(§9.5). 템플릿의 첫 카메라 키에는 늘 넣어 두면 이어 붙일 때 고칠 것이 거의 없다.
9. `run --mcp`는 그 프로젝트를 연 GUI가 MCP 연결 상태여야 한다(`--launch-gui`, 또는 GUI에서 File > Open MCP connection). `--launch-gui`는 GUI를 분리 실행하므로 출력을 파이프해도(`| tail`) 멈추지 않는다. `--fresh`는 GUI를 띄우기 전에만 쓴다.
10. 내보내기는 덮어쓰지 않는다(`-2`, `-3`… 붙임). 예제는 `--out DIR`로 돌려 빌드 결과를 스킬 폴더 밖에 둔다.
11. 텍스트 `font`는 AstraCut 이름만 쓴다: `Inter`, `Inter Medium`, `Inter SemiBold`, `Inter ExtraBold`, `Inter Black`, 700은 `Inter` + `"bold": true`, 한국어는 `Pretendard`. 없는 이름은 오류 없이 Arial이 된다(text.md).
12. 카메라는 **편집기의 진짜 카메라**(`/camera`)에 자기 키로 컴파일된다. 타임라인의 Camera 줄에 다이아몬드로 보이고 거기서 고칠 수 있다. 물체나 null을 카메라 대신 움직이지 않는다(§9.1).
    - 카메라 목록에는 원시 키와 프리셋을 섞어 쓴다: `arrive`, `push`, `punch`, `whip`, `move`, `orbit`, `dolly_zoom`, `follow`, `floor`, `drift`, `lock`.
    - 곡선은 카메라 라이브러리 이름(`settle`, `glide`, `brake`, `launch` …, §5.1)이고 기본은 `"auto"`다.
    - 프리셋·샷 매크로·floor는 원시 키 위에 **더해진다**(§9).
13. 샷 `enter`/`exit` 매크로는 **카메라**를 움직인다(배경까지 같이 움직임). 두 샷을 움직임으로 잇는 기본은 `"join": {"carry": "speed", "dir": "left"}`이다: 12f 동안 빨라지고, 가장 빠를 때 자르고, 28f 동안 느려진다(§6.3). 다른 exit는 마지막 6f 모서리 속도가 `cap`(기본 180 %W/s) 이하가 되게 진폭이 줄어든다. 예전처럼 샷 rig를 움직이려면 `"on": "rig"`(§6.3).
14. 레이어 `"screen": true` = 화면 고정(캡션·그레인. 바탕에 쓰면 카메라가 가는 것이 안 보인다, C-19). ui 커서는 기본 `"screen": "track"` = 화면에 붙인 채 월드 위치를 따라가서 밀어도 크기가 그대로다(§9.6). 월드 배경(`"bg": true`, ui `bg`)은 `scale`을 안 주면 카메라 경로를 덮는 배율이 자동으로 걸린다(§9.7).
15. check는 샷 표 → 카메라 표 → 움직임 예산(보고) → 카메라 검사 → 밀도 보고 → P-* 표 → INFO → WARN → FAIL → **시니어 바 B1–B25**(§12.0) → `N warning(s), M FAIL` 순서로 찍는다. 되풀이되는 줄은 하나로 묶고, 많이 나온 것을 먼저 쓴다. B23은 화면이 거의 가지 않는 영상을 찾아 **무엇을 바꿀지** 말한다. 이유 없는 움직임을 더하라는 줄은 없다. `check --strict`는 FAIL이 있으면 종료 코드 1이다.
16. 룩(렌더 확인):
    - 레이어: `blur`(키 가능), `focus`(깊이 DOF와 초점 당기기), `bloom`, `sweep`(빛 띠), `reveal`(마스크 와이프), `glass`(서리 유리), `blur_motion`(§3.5–3.9).
    - 텍스트: `anim`(Mod 글자별 등장), `"rise-blur"`, `counter`(§3.8).
    - 플랜 `look`: 가장자리 블러, 휩 블러, 색수차, 글로우, LUT, 비네트, 8 fps 그레인 → `/effects`(§13).
    - 블러 양은 1920 기준 AstraCut strength(시그마 24 px × 값)이고 캔버스 폭에 비례해 바뀐다.
    - 전부 켜면 1080p60에서 0.56 s/프레임(기본 0.23, §13).
17. 기본은 가는 카메라다(`signature`, [director.md](director.md) §1.2). 샷 사이를 잇는 여정은 최상위 `camera`의 원시 키로 쓴다. `floor`(카메라 크리프)는 선택이고 여정을 대신하지 못한다. 빠른 카메라는 움직이는 그룹이 2개 이하인 창에만 둔다(C-14 `cam over build`, §12.3). 클릭 앞뒤 20f에는 카메라 속도 정점을 두지 않는다(B13).
18. 중심 UI 카드는 통째로 움직이지 않는다: `"explode": "deep"` + `assemble`(§3.10)로 부품을 2–3 물결로 세우고, 물결 사이와 끝에서 쉰다. `life`(§3.11)는 샷에 하나까지다. 텍스트는 `split`, 입력창은 `type`(§3.4), 숫자는 counter v3(§3.8), 선·체크·막대는 `draw`/`grow`(§3.12).
19. 비용 s/f = 0.04 + k·(0.04·L + 0.03·M)(k = 셔터 있으면 1, 없으면 0.5). 보이는 레이어 샷 최고 ≤ 36, 영상 평균 ≤ 18(§13.1).
20. **움직임 버전 5(기본).** 길이는 역할이 정한다(§4.2). 꼬리가 길고, 스프링과 예비 동작은 적어야 생기고, UI 부품은 0.92배에서 시작하고, 메시지는 단어로 왼쪽부터 들어오고, 퇴장은 빨라지기만 한다. `"motion_version": 4`와 `3`은 예전 키를 그대로 낸다. `"structure": "groups"`(기본)는 샷 루트 null, 표시 이름, 타임라인 이름을 만들고, 컴포넌트마다 AstraCut 그룹(복합 클립, ⌘G와 같은 기능)을 만든다(화면은 그대로, §6.4). 원칙 검사 P-*는 §12.5.
21. 모드: 이름에 `/`가 있으면 설치된 AstraCut 모드의 기능이다(`"mod": "모드.id/기능"`). 화면·배경은 `mods`, 레이어·그룹 자신은 `vfx`, 글자는 `anim`, 컷은 `join`(§14). 없는 모드와 틀린 값은 `check`가 FAIL로 내고 `run`이 멈춘다.
22. 샷마다 `message`(한 문장), 등장하는 레이어마다 `role`, 컷마다 `join.carry`를 적는다. 없으면 B1·B4가 FAIL이다. 필드는 §2.1, 검사는 §12.0.

## 0. 실행
```
python -X utf8 scripts/plan.py check   PLAN.json [--strict] [--out DIR]   # 타임라인 표 + 카메라 표 + 규칙 검사. AstraCut 불필요. --strict = FAIL이 있으면 종료 코드 1
python -X utf8 scripts/plan.py compile PLAN.json [-o C.json]        # UI PNG 렌더 + 명령 목록 저장
python -X utf8 scripts/plan.py run     PLAN.json --mcp [--launch-gui] [--fresh] [--export [OUT.mp4]] [--out DIR]
python -X utf8 scripts/plan.py run     PLAN.json --headless [--fresh] [--export [OUT.mp4]] [--out DIR]
python -X utf8 scripts/plan.py export  PLAN.json [OUT.mp4] [--out DIR]
python -X utf8 scripts/plan.py mods    [이름] [--dir DIR]             # 설치된 모드, 기능, 파라미터(§14.8)
python -X utf8 scripts/plan.py mods    --need PLAN.json              # 플랜이 쓰는 모드가 있는지. 하나라도 없으면 종료 코드 1
python -X utf8 scripts/plan.py mods    --install [ID…] [--dir DIR] [--dry]   # 스킬의 팩 설치(mods.md §2)
python -X utf8 scripts/timecheck.py    DIR/build/X.starcut.json      # 만든 프로젝트의 빈 프레임, 겹친 클립, 클립 밖의 키
```
| 옵션 | 동작 |
|---|---|
| `--out DIR` | `project`·`assets`·`export`(상대 경로)를 플랜 폴더 대신 DIR 기준으로 푼다. 입력(`src`, `sfx`)은 그대로 플랜 기준 |
| `--fresh` | 프로젝트가 있으면 `.bak<시각>`으로 옮기고 `cli new W H F`로 새로 만든다. 프로젝트가 없으면 자동으로 새로 만든다 |
| `--mcp` | 열린 GUI 에디터에 MCP(`--mods-mcp`, `project_cli`)로 넣는다. 최대 400개씩 배치, revision 자동 |
| `--launch-gui` | `starcut.exe --mcp-editor --project P`를 분리 실행한다: stdin·stdout·stderr를 물려주지 않고 새 프로세스 그룹(콘솔 없음)으로 띄운다(코드). 그래서 출력을 `tail` 등으로 파이프해도 plan.py가 끝나면 바로 돌아오고, GUI는 계속 떠 있다. PID를 `P.gui_pid`(프로젝트 경로 + `.gui_pid`)에 적고 `GUI pid N`을 찍는다. 닫을 때는 그 PID만 닫는다(PowerShell `Stop-Process -Id (Get-Content P.gui_pid)`) |
| `--headless` | GUI 없이 `starcut cli`로 넣는다. 구조 명령은 한 번에 하나씩, 이어지는 `set`들은 파일 한 번 쓰기 + `info` 검증으로 묶는다. 검증이 실패하면 원래 파일로 되돌리고 `set`을 하나씩 다시 돌려 에러 난 명령을 보여 준다 |
| `--export [OUT]` | 적용 후 헤드리스 내보내기. OUT이 없으면 플랜 `export`, 그것도 없으면 프로젝트 이름.mp4 |
| `-o FILE` (compile) | 명령 목록 경로. 없으면 플랜 옆 `<플랜 이름>.cmds.json`이다(`--out`과 무관, 코드). 템플릿을 compile할 때는 `--out 작업폴더 -o 작업폴더/X.cmds.json`을 준다 |

- 실행 파일: 환경 변수 `ASTRACUT_EXE`, 없으면 `%LOCALAPPDATA%/AstraCut/MCP/bin/live-*/starcut.exe` 중 가장 새것(코드).
- 꼭 있어야 하는 필드가 없으면 무엇이 없는지 말하고 멈춘다: 플랜 `project`, `shots`, 샷 `id`, `start`, `dur`(`canvas`는 비우면 1920x1080 60). 레이어에는 `ui`, `src`, `"kind": "text"` + `text`, `"kind": "shape"` 가운데 하나가 있어야 한다.
- Inter가 실행 파일 옆 `fonts/`에도 시스템에도 없으면 `check`와 `run`이 맨 처음에 `WARN fonts`를 찍는다. 그대로 내보내면 Arial로 그려진다. 고치는 법은 SKILL.md §4. `ASTRACUT_EXE`가 없는 파일을 가리키면 `WARN exe`를 찍고 설치된 것을 쓴다.
- 걸린 시간(렌더 확인, 1080p60 3 s): 명령 적용 6 s, 내보내기 1–4분(GPU를 다른 작업이 쓰면 길어진다).
- MCP 준비(mcp.md): GUI는 `--mcp-editor --project ABS`로 먼저 떠 있어야 하고, 아니면 `No editor connection`. 러너는 `info` 읽기를 0.5 s 간격으로 최대 20 s 재시도한다. GUI가 `Finish the current gesture, text edit or dialog`로 배치를 거절하면(마우스 누름·텍스트 입력·인스펙터 텍스트 버퍼·대화상자가 진행 중; 거절된 배치는 명령을 하나도 적용하지 않는다) 러너가 revision을 다시 읽고 같은 배치를 최대 120 s까지 다시 보낸다(코드). 대개 한 프레임 뒤 풀린다. 계속 거절되면 GUI에 열린 대화상자를 닫는다. MCP에는 `new`·`export`가 없어서 만들기(`--fresh`)와 내보내기는 항상 헤드리스 CLI로 한다. 내보내기는 GUI를 연 채로 해도 된다.
- `--fresh`를 GUI가 이미 연 프로젝트에 쓰지 않는다. 파일이 바뀌어 에디터와 어긋난다. 순서: `run --mcp --launch-gui --fresh`(새로 만든 뒤 GUI를 띄움) 또는 GUI를 닫고 다시.

### 명령 해석(바인딩·포인터)
- compile은 명령마다 `bind` 이름을 단다: 에셋 `_a0..`, 레이어 `<샷id>.<레이어id>`, 오디오 트랙 `_audio1..`(`_audio0` = 새 프로젝트의 오디오 트랙 id 2).
- `@이름` 인자는 실행 중 받은 id(clip/text/track/asset)로 바뀐다. `@ptr:이름/필드`는 `/tracks/i/clips/j/필드` 또는 `/overlays/k/필드`로 바뀐다. 트랙 index는 `add-clip … new`마다 밀리므로, 구조 명령 뒤에는 `/tracks`·`/overlays`를 다시 읽어 포인터를 만든다(코드).
- 순서: import → add-track → add-clip/add-text → trim → set(속성·키프레임) → 마지막에 `/next_id`를 올리고 `/motion`(layer_camera, rig, nulls, parents)을 통째로 set.
- null id = `/next_id` + 10부터. layer → null 연결은 `/motion/parents`(클립·텍스트 id → null id).
- 다른 레이어 참조: 명령 값 안의 `"@clip:<샷>.<id>"`는 그 레이어의 클립(텍스트면 오버레이) id, `"@track:<샷>.<id>"`는 그 트랙 id로 바뀐다(레이어가 다 생긴 뒤, 코드). 레이어 `set`에서도 된다: `"set": {"track_matte": {"source": "@clip:a.card", "kind": "alpha"}}`. plan.py가 만드는 `track_matte.source`, `/effects`의 `above`·`pen_clip`도 이 방식이다.
- 화면 전체 효과(`look`, 배경 블러 유리)는 기존 `/effects` 뒤에 붙고 id = `/next_id` + 10 + null 수부터다. `/next_id`는 그 위로 50 더 올린다(코드). 실행 로그: `motion: N null(s), M parented layer(s), K frame effect(s)`.
- plan.py가 만드는 보조 레이어 id: 유리 매트 `<id>-matte`, 서리 복사본 `<배경>-frost-<id>`, rise 매트 `<id>-mask`, 카운터 조각 `<id>-n0`, `<id>-n1`…(bind 정규식 때문에 `.` 대신 `-`). 보조 레이어는 check 표·예산·카메라 계산에서 빠진다.

## 1. 최상위 필드
| 필드 | 형 | 기본 | 뜻 |
|---|---|---|---|
| `project` | 문자열(필수) | | `.starcut.json` 경로. 플랜 폴더(또는 `--out`) 기준 |
| `assets` | 문자열 | `"assets"` | UI PNG를 렌더할 폴더 |
| `export` | 문자열 | 프로젝트 이름.mp4 | 내보낼 mp4 |
| `canvas` | `[W,H,F]` | `[1920,1080,60]` | 새 프로젝트 크기·fps |
| `lens` | 객체 | `{}` | §9 |
| `rigs` | `{이름: rig}` | `{}` | 플랜 전체 rig. 키 시간 **절대** |
| `camera` | `[항목]` \| `{"keys": [항목], "drift": {…}, "parent": rig}` | `[]` | 전역 카메라 항목(원시 키·프리셋, §9). 시간 **절대**. 프리셋은 t가 든 샷의 것이 된다. `drift`는 모든 샷에 기본 drift를 건다 |
| `camera_parent` | rig 이름 | 없음 | 카메라를 그 rig 위에 태운다(= `camera.parent`). 그 rig에 붙인 레이어는 카메라 키가 없으면 화면에 고정된다. 특별한 경우에만 쓴다: 궤도는 카메라의 `yaw`·`pitch` 키로 만든다(엔진 수단은 astracut-build depth-camera.md §5) |
| `sfxdir` | 경로 | env `ASTRACUT_SFXDIR` → `astracut-sfx/sfxdir.path` | 효과음 폴더 |
| `focus` | `{z, range, max, full, dur, rack}` \| 숫자 \| false | 없음(DOF 끔) | 모든 샷의 초점(§3.5). `rack` 시간은 **절대**. 샷 `focus`가 있으면 그것을 쓴다 |
| `look` | 객체 | 없음 | 화면 전체 효과 → `/effects`(§13) |
| `mods` | `[항목]` | 없음 | 모드 블록(§14.2). 시간 **절대**. 여러 샷에 걸칠 수 있다 |
| `mods_dir` | 경로 | 없음 | 에디터 모드 폴더에 더해 읽을 폴더(플랜 파일 기준, §14.1) |
| `motion_version` | 5 \| 4 \| 3 | 5 | 5 = 역할별 길이, 긴 꼬리, 스프링 없음(§4, §3.10). 4·3 = 예전 키를 그대로(바이트 그대로 남아야 하는 플랜). 적지 않으면 5이고 INFO가 나온다 |
| `curve_slots` | `"frame"` \| `"sub"` | 5·3은 `"frame"`, 4는 `"sub"` | 곡선이 부딪힌 키를 1f 옆 / 0.002 s 옆에 둔다(§4.4). 버전 4 플랜을 내보낼 때는 `"frame"` |
| `director` | 객체 | 없음 | 연출 메모(§2.1). 검사만 읽는다 |
| `world` | `"one"` \| `"acts"` | `"one"` | `"acts"` = 막마다 바탕을 바꾸기로 정한 영상. B16이 빠진다 |
| `motif` | 이름 \| `{shape, source, jobs, becomes_logo}` | 없음 | 되풀이되는 도형 하나(§2.1, B17) |
| `structure` | `"groups"` \| `"nulls"` \| false | `"groups"` | `"groups"`(true도 같다): 샷 루트 null `shot:<id>`, null 이름 = 라벨, `timeline_names`, 그리고 컴포넌트마다 AstraCut 그룹(복합 클립)(§6.4). `"nulls"`: 그룹 없이 나머지만. false = 예전 프로젝트 구조(P-STRUCT INFO). 어느 쪽이든 화면은 같다. 예전 평면 `group` 필드는 쓰지 않는다 |
| `palette` | 경로 | 없음 | `palette.py extract`의 palette.json 또는 `palette.py theme`의 theme 파일(플랜 파일 기준). 있으면 `check`가 `palette.py check`를 같이 돌린다(§12.6). 색으로 세지 않는다 |
| `palette_de` | 숫자 | 12 | §12.6의 ΔE2000 기준 |
| `shots` | `[샷]`(필수) | | §2 |

## 2. 샷 필드
| 필드 | 형 | 기본 | 뜻 |
|---|---|---|---|
| `id` | 문자열(필수) | | 레이어 bind 이름 앞부분. 플랜 안에서 유일 |
| `start`, `dur` | 시간(필수) | | 타임라인 위치. 클립은 기본으로 `[start, start+dur]` |
| `intent` | 문자열 | | check 표에만 찍힌다 |
| `message` | 문자열 | | 이 샷에서 남길 한 문장. "그리고"가 필요하면 샷을 둘로 나눈다(B1) |
| `kind` | `"montage"` \| `"endcard"` \| `"result"` | | `montage` = 일부러 빽빽한 샷(영상에 하나까지, 밀도 기준은 이 샷에만). `endcard` = 엔드카드(B19). `result` = 숫자·결과 샷: 쉼 45f(B2) |
| `eye_from`, `eye_to` | `[x, y]`(화면 비율 0–1) \| 레이어·rig id | | 샷이 시작·끝날 때 눈이 있는 곳(B12) |
| `label` | 문자열 | 샷 id | 에디터 이름: 샷 루트 null "S{n} · 라벨", 타임라인 "S{n} · 컴포넌트 · 레이어" |
| `enter` | `{type, dur, ease, amount, on}` | ease `"auto"`(라이브러리 enter 곡선, §5.1), dur 생략 = 곡선 pick 범위 안 해시값 | 카메라 입장 매크로(`type` `speed`는 §6.3): 오프셋에서 속도를 갖고 출발해 floor로 줄어든다. `"on": "rig"`면 예전 샷 rig 매크로(dur 24–30f, ease `out`) |
| `exit` | `{type, dur, ease, amount, cap, on}` | ease `"auto"`(보통 `launch`), cap `"180%W/s"` | 카메라 퇴장 매크로: 샷 끝(컷)으로 가속. `type` `carry` = 마지막 움직임 방향을 0.9배로 유지. `speed` = 가장 빠를 때 자르는 컷의 앞 절반. 없으면 그대로 컷(§6.3). `"on": "rig"`면 예전 샷 rig 매크로(14–24f, `in-strong`) |
| `rig` | rig | | 샷 rig `shot:<id>`의 자세·키(키 시간 샷 기준) |
| `rigs` | `{이름: rig}` | | 샷 로컬 rig(§6.1). 키 시간 샷 기준, parent 기본 = 샷 rig |
| `camera` | `[항목]` | | 샷 기준 시간의 카메라 원시 키·프리셋(§9) |
| `long` | 문자열 | | 180f를 넘는 샷(엔드카드는 240f)이 긴 이유. 적으면 길이 줄(INFO)이 꺼진다 |
| `layers` | `[레이어]`(필수) | | 목록 뒤쪽이 위에 그려진다(z가 같을 때) |
| `stagger` | `[{ids,t,step,p}]` | | §7 |
| `sfx` | `[{t,name,align,len,vol}]` | | §10 |
| `mods` | `[항목]` | | 모드 블록(§14.2). 시간 샷 기준 |
| `join` | `{carry, from, to, dir, peak, object, reason, mod, dur, params}` | | 앞 샷과의 컷을 무엇이 잇는가(§2.1). **컷에서 시작하는 샷**에 적는다. `mod`가 있으면 모드 전환이다(§14.7): 컷 양쪽이 클립 하나씩일 때만 |
| `focus` | `{z, range, max, full, dur, rack}` \| 숫자 \| false | 플랜 `focus` | 이 샷의 초점면과 초점 당기기(§3.5). `rack` 시간은 샷 기준. `false` = 이 샷은 DOF 없음 |

`structure`(기본 `"groups"`, `"nulls"`도 같다)면 샷 rig `shot:<id>`가 늘 생기고(키가 없으면 항등), `rig` 키가 없는 월드 레이어는 모두 그 rig에 붙는다. `structure: false`에서는 `rig`가 있거나 `"on": "rig"` 매크로가 있을 때만 생기고, 카메라 매크로만 있는 샷에는 샷 rig가 없다. 다른 rig가 `"parent": "shot:<id>"`로 그 이름을 부르면 키 없는 빈 샷 rig를 만들어 준다(예전 플랜 호환, 코드).

### 2.1 연출 필드
이 필드는 화면을 바꾸지 않는다. 시니어 바 검사(§12.0)와 `motioncheck.py review`가 읽는다. 예외는 `join.carry: "speed"` + `dir` 하나다.

```json
"director": {"idea": "한 점이 제품이 된다", "tone": ["calm", "exact"], "tone_not": "cute", "signature": "점이 스위치가 되는 컷",
             "cut": ["요금표", "팀 소개", "기능 목록"], "proof": "toast", "hero_moves": ["점이 선다", "스위치가 켜진다"], "curves": ["enter", "move"], "springs": []},
"world": "one", "motif": {"shape": "dot", "source": "제품의 스위치", "jobs": ["cursor", "switch", "mark"], "becomes_logo": true},
"shots": [{"id": "toast", "message": "It tells you the moment money lands.", "eye_from": [0.5, 0.52], "eye_to": "on",
           "join": {"carry": "speed", "dir": "left"},
           "layers": [{"id": "row", "role": "message"}, {"id": "bell", "role": "support"}]}]
```

| 필드 | 자리 | 값 |
|---|---|---|
| `director` | 플랜 | `idea`, `tone`, `tone_not`, `signature`, `cut`, `world`, `palette`, `motif`, `frames`, `eye`, `joins` `[{a, b, carry, object}]`, `rhythm`, `camera`, `hero_moves`, `curves`, `springs`, `mods`, `proof`(주장을 증명하는 샷 id, B22), `treatments`(처리안 셋, 고른 것 앞에 `CHOSEN`), `energy_profile` `"signature"`(기본) \| `"quiet"`와 `reason`(B23: [director.md](director.md) §1.2), `refs`(`refscout.py board cite`가 찍는 출처 `{board, look, take, refuse, ours}`: [scouting.md](scouting.md) §6). 샷에 `join`이 없으면 `director.joins`의 `carry`를 쓴다. `world`, `palette`, `motif`는 최상위에 적는다. 여기에만 적으면 `world`와 `motif`는 읽히지만 `palette`는 검사되지 않는다. 쓰는 순서와 양식은 [director.md](director.md) |
| `role` | 레이어·rig | `message` = 문장이 말하는 것, `support` = 그것을 돕는 것, `ambient` = 혼자 살아 있는 것 하나. rig에 적으면 멤버가 물려받는다. 셋 다 아니면 지운다 |
| `motif` | 레이어·rig·샷 | `true` 또는 이름. 모티프가 일하는 자리(B17은 3곳 이상을 센다). 엔드카드의 rig에 적으면 그 rig의 레이어 전부가 마크 하나로 세어진다(B19) |
| `group` | 레이어 | 이름. 한 그림의 조각들(면, 선, 점, 숫자)에 같은 이름을 적으면 움직이는 것 하나로 센다(C-14, 밀도). 화면과 AstraCut 그룹은 바뀌지 않는다. 묶어서 움직이려면 `rig`를 쓴다 |
| `bleed` | 레이어·rig | `true` = 일부러 화면 끝에서 잘린다(B15에서 빠짐) |
| `playful` | 레이어·rig | `true` = 영상에서 튀어도 되는 부품 하나(넘침 12 %까지, B8) |

| `join.carry` | 컷을 넘는 것 | 필요한 것 |
|---|---|---|
| `shape` | 같은 자리의 도형이 다른 것이 된다 | `from`, `to` = 두 샷의 레이어·rig id. 가운데 차이 1 %W까지. 크기가 바뀌는 중이면 컷의 크기 변화는 A 마지막 변화의 1–2.5배, 같은 방향 |
| `container` | 상자(카드, 창)가 다음 화면이 된다 | `from`, `to`(위와 같다) |
| `leader` | 선이나 커서가 다음 것으로 데려간다 | `object` = 그 이름 |
| `speed` | 움직임. 가장 빠를 때 자른다 | `dir`(left right up down in out), `peak`(기본 240 %W/s). 앞 샷 `exit`와 이 샷 `enter`를 plan.py가 만든다. 둘 중 하나라도 직접 적었으면 만들지 않는다 |
| `world` | 같은 공간, 같은 바탕 | |
| `place` | 같은 자리(5 %W까지) | `from`, `to` |
| `plain` | 없음 | `reason`. 이유 없는 것은 20 s에 하나까지 |

- `shape`·`container`·`leader`는 눈에 띄는 연결이다. 같은 종류와 같은 `object`를 한 영상에서 두 번 쓰면 WARN이다.
- 없는 필드 이름은 WARN(비슷한 이름이 있을 때) 또는 INFO로 나온다(`field a.row: 'rol' (did you mean 'role'?)`). 플랜, 샷, 레이어, rig, `in`·`out`·`keys`, `join`, `director`, `shape`를 본다. `note`, `notes`, `comment`와 `_`로 시작하는 이름은 메모다.

## 3. 레이어 필드
### 3.1 공통
| 필드 | 형·단위 | 기본 | 뜻 |
|---|---|---|---|
| `id` | 문자열(필수) | | 샷 안에서 유일. bind = `<샷>.<id>` |
| `label` | 문자열 | id(`_`·`-` → 공백) | 타임라인 이름 "S{n} · 컴포넌트 · 라벨". split 단위는 "· 글자 i/N"(chars) / "· 단어 i/N"(words) / "· 줄 i/N"(lines), 카운터는 "· 값" |
| `pivot` | `center` \| `bottom` \| `top` \| `left` \| `right` \| `[fx, fy]` | 없음(가운데) | 크기·스트레치의 기준점(표시 상자 비율). AstraCut 크기는 가운데 기준(그려지는 크기 = scale × stretch)이라 plan.py가 위치 보정 키를 같이 넣는다: 가운데 이동 = R((1 − S)·o + S·(1 − s)·o), 같은 피벗이면 (1 − S·s)·o(한 곱 채널만 바뀌는 구간은 정확, 아니면 프레임마다 굽는다). 주 크기는 피벗에 둔 리그 `zoom`이 더 낫다 |
| `mech` | bool | false(`spin` 매크로가 있으면 true) | 기계 움직임: P-SLOW(긴 선형)에서 뺀다 |
| `role`, `motif`, `bleed`, `playful` | | 없음 | §2.1. 등장하는 레이어에는 `role`을 적는다 |
| `kind` | `png` \| `shape` \| `text` | `png` | `ui` 또는 `src`가 있는 그림은 `png`. 사각형, 카드, 알약, 원, 선, 바탕은 `shape`로 쓴다(style.md §11) |
| `pos` | `[x,y]` px | `[0,0]` | 쉬는 위치, 화면 중앙 기준, +y 아래. rig 자식도 화면 절대 px |
| `z` | −4..4 | 0 | 깊이, + = 가까이. 쉬는 크기·위치 보정(§8) |
| `compensate` | bool | true | false면 z 보정을 끈다(z만큼 커지고 바깥으로 밀린다) |
| `tilt` | `[rx, ry]` 도 | `[0,0]` | 클립 pitch/yaw. rx + = 위 가장자리가 가까이, ry + = 오른쪽 가장자리가 가까이 |
| `rot` | 도 | 0 | 화면 회전, + = 시계 |
| `scale` | 배수 | 1 | 쉬는 크기 배수. 텍스트는 §3.4 |
| `opacity` | 0..1 | 1 | 쉬는 불투명도. 텍스트는 §3.4 |
| `anchor` | `[ax, ay]` | 중앙 | png·shape만. 회전·크기 중심. PNG 전체 크기의 비율, −0.5 = 왼쪽/위 끝(그림자 여백 포함) |
| `blend` | 문자열 | | png·shape만. 클립 `blend` 값 그대로 |
| `blur` | 값 \| `[[t, 값], …]` | | png·ui·shape. 클립 `vfx` Builtin Blur, 1920 기준 strength(시그마 24 px × 값, 캔버스 폭 비례). 목록 = 키(샷 기준 시간, smoothstep). 있으면 `focus` 대신 쓴다(§3.5). 텍스트는 무효(경고) |
| `focus` | false | | 이 레이어만 DOF에서 뺀다(§3.5) |
| `bloom` | 값 \| `{exposure, radius, threshold}` \| true | exposure 0.35, radius 60·W/1920, threshold 55 | 클립 `vfx` Glow. exposure > 0.4는 채도 높은 면을 하얗게 날려서 0.4로 자르고 경고(caps L5) |
| `sweep` | `{t, dur, angle, width, intensity, mode}` \| 목록 \| true | §3.7 | 빛 띠 한 번(§3.7) |
| `reveal` | `{t, dur, dir, ease, feather}` 또는 `{dir, feather, from, steps}` \| true | §3.7 | 클립 `pen_mask` 와이프로 나타남(png·ui·shape, §3.7) |
| `glass` | true \| `{source, blur, fill, rim, mode}` | §3.6 | ui card/pill 또는 shape를 서리 유리로(§3.6) |
| `blur_motion` | bool | false | 위치 키를 자동 null로 옮겨 렌즈 `shutter`가 블러하게 한다(§3.9) |
| `vfx` | `[항목]` | | 이 레이어에만 거는 모드 효과(§14.4) |
| `set` | `{필드: 값}` | | 마지막에 그대로 `set`. 경로에 `/` 가능(`"enhance/motion_blur": 0.2`) |
| `layer` | 정수 | 0 | 트랙 생성 순서 키. 큰 값이 나중(위). 같으면 샷 순서 → 목록 순서 |
| `rig` | rig 이름 \| `"shot"` \| `"none"` | 샷 rig(있을 때) | 붙일 null. 샷 로컬 이름이 최상위 이름보다 먼저 |
| `from` | 시간(샷 기준) | 0 | 클립 시작 |
| `until` | 시간(샷 기준) | 없음 | 클립 끝(있으면 `tail` 무시) |
| `tail` | 시간 | 0 | 샷 끝 뒤로 클립을 늘림(겹치는 전환용) |
| `in`, `keys`, `out` | | | §4 |
| `screen` | `true` \| `"track"` \| `false` | 없음(ui 커서는 `"track"`) | 화면 고정(§9.6). `true` = 카메라와 무관하게 화면에 고정, `"track"` = 화면에 붙인 채 월드 위치를 매 프레임 따라감(크기 그대로), `false` = 월드 |
| `bg` | bool | ui `bg` 부품이면 true | 배경. 내용 레이어로 세지 않고(죽은 프레임·예산), 덮임을 본다. `scale`이 없으면 월드 배경에 자동 배율(§9.7) |
| `read` | bool | false | 읽어야 하는 글자: 75 px 안전 여백(1920 기준), 화면 대문자 높이 ≥ 3.5 %H 검사(§12) |
| `endcard` | bool | false | 엔드카드 로크업: 75 px 안전 여백 검사, B19 |
| `cap` | px | 없음 | `read` png(글자 그림)의 대문자 높이(표시 px). 텍스트는 글꼴에서 계산 |

### 3.2 png / ui
| 필드 | 뜻 |
|---|---|
| `ui` | `scripts/ui.py` 부품 spec. 부품·카드 항목 전체 목록은 [ui-parts.md](ui-parts.md). 표시 px로 적고 2배 해상도 PNG로 렌더 |
| `size` | ui 부품 표시 크기 배수(기본 1) |
| `src` | 플랜 기준 PNG 경로(`ui` 대신) |
| `w` | `src`의 표시 폭 px(기본 PNG 폭/2 = 2배 PNG 가정) |
| `tip_at_pos` | 커서 부품이면 `pos`가 화살표 끝(기본 true) |

ui 부품 크기 = 표시 px 그대로(그림자 여백 `pad` 포함). card 항목 목록은 ui-parts.md §4. 반투명 card는 위쪽 유리 하이라이트가 자동으로 들어간다(`"highlight": false`로 끔).

### 3.3 shape
`shape` = 클립 `shape` JSON 그대로(shapes-cards.md: `stroke_width` 0을 꼭 적는다). `w` = 표시 폭(기본 shape `width`). 그림 파일은 만들지 않는다.
도구가 그리는 도형(`type`이 `rect` `path` `line` `ring` `check`)은 §3.12에 있다. 화면보다 큰 도형은 캔버스 2048 px에 맞춰 `res`가 낮아진다.

**`bands`: 도형 하나에 단단한 띠.** 그래프의 온도 층, 원통의 밝은 쪽과 어두운 쪽에 쓴다.
```json
"shape": {"type": "path", "closed": true, "width": 0, "points": ["…"], "bands": {"dir": "y", "at": [-140, -52, 36, 119], "fill": ["#FFBE4A", "#EE7220", "#BF3518", "#7C1F14", "#3B1611"]}},
"paint": [{"t": "56f", "dur": "20f", "fill": ["#FFF1CF", "#FFECBF", "#FFE6AC", "#FFDD95", "#FFD27A"]}]
```
- `dir`: `x`(세로 띠, 왼쪽부터) 또는 `y`(가로 띠, 위부터). `at` = 띠 경계(레이어 `pos` 기준 px), `fill` = 색. 색은 경계보다 하나 많고 8개까지다.
- 레이어는 하나다. 띠마다 도형을 따로 두면 경계에 바탕색이 비치고 내보내기가 느려진다(띠 37장이 있는 영상 475 s → `bands`로 145 s [M]).
- `paint`의 `fill`에 같은 수의 색 목록을 주면 띠가 함께 바뀐다. 어두운 색에서 밝은 색으로 바로 가면 중간이 탁해진다. 같은 색상의 중간 색 키를 하나 더 둔다.

### 3.4 text
| 필드 | 기본 | 뜻 |
|---|---|---|
| `text` | 필수 | 한 줄 |
| `font` | `Inter` | AstraCut 글꼴 이름(핵심 요약 11) |
| `size` | 64 | font_size(출력 px, 줄 상자 높이). ui.py의 `size`는 em이다: Inter는 em = size / 1.211이라 같은 숫자면 텍스트 레이어가 17 % 작다. ui 알약 라벨을 따로 뺀 레이어는 `ui.pill_layout(spec)["label"]["plan_size"]`를 쓴다(ui-parts §0) |
| `color` | `#ffffff` | `#rrggbb[aa]` 또는 `[r,g,b,a]` |
| `bold` | false | 700 굵기(`Inter`에만) |
| `spacing` | 0 | letter_spacing, fs/20 단위(−1 = 글자 사이 −fs/20) |
| `origin` | `center` | `left`/`right`: `pos.x`가 글줄 왼쪽/오른쪽 끝(Inter 글꼴 advance로 계산) |
| `split` | 버전 5: 등장하는 메시지 | `"chars"` \| `"words"` \| `"lines"` \| `false`: 단위마다 텍스트 레이어 `{id}.c{k}` / `{id}.w{k}` / `{id}.l{k}`, x를 계산해 한 줄로 놓는다. 버전 5는 `role: message`나 `hero`이고 `in`이 있는 2–8단어 글을 단어로 나눈다(INFO). `false` = 한 조각. 16글자·8단어를 넘으면 Mod `text-range-animator` 한 개로 대신한다 |
| `step` | words 9f, chars 2.5f, lines 12f | 단위 간격(버전 4: words `[8,6,9,7]`f, chars 2f, lines 6f). 목록이면 순서대로 돌려 쓴다 |
| `order` | `ltr` | `ltr` \| `rtl` \| `center`(블록 중심에서 2-D 거리) \| `random:SEED`. 읽는 글은 `ltr`만 쓴다(B14) |
| `jitter` | 0 | ± 프레임(결정적). 1f 간격은 2f로 넓힌다 |
| `in` (split) | words 32f dy 0.38 cap fade 16f · chars 28f dy 0.35 em fade 10f · lines 40f dy 0.5 cap fade 16f, 곡선 `enter` | 단위마다 같은 등장. 버전 5는 크기를 바꾸지 않는다. 버전 4: chars 14f `out-soft` scale 0.7 · words 18f · lines 20f. `blur: [px, 0]` = Mod legacy-blur 인(0으로 풀리는 값만) |
| `phase2` | 없음 | `{from, to: ink, dur, lag, ease, blur}`: 자리 잡은 뒤 색이 한 번 더 바뀐다. `from` = 색 \| 테마 토큰 \| 숫자(잉크를 바탕 쪽으로 섞음) \| `{"hue": 40}`. 쌍둥이 `{id}.c{k}-p2` |
| `collapse` | true | `true` \| `"40f"` \| `false`: 마지막 단위 끝 +1f에 원래 id 한 레이어로 합친다(INFO) |
| `gradient` | 없음 | 단위마다 잘라 칠한다(linear만) |
| `type` | 없음 | `{"cps": 30, "t": "10f", "caret": true \| {blink: "10f", color, w, h, gap}}` 타자기. 한 줄만, `split`과 같이 못 쓴다. 캐럿 = shape rect `{id}-caret`(카메라 `follow` 대상) |
| `word_color` | | `{"3": "#A5C4B4"}` = 3번째(0부터) 단어 색. `split: "words"`가 있어야 한다(없으면 WARN). 한 줄로 합치면 색이 하나가 되므로 `collapse` 기본이 `false`로 바뀐다 |
| `anim` | | `{"in"\|"out"\|"combo": 항목}`. 항목 = `{"name": 내장 이름, "dur"}`(text.md §7) \| `{"mod": Default Mod feature, "params", "dur"}` \| `{"range": {…}, "dur"}`(글자별 등장) + `"blur": true`(그 단계에 Mod 블러). 또는 문자열 `"rise-blur"`. 텍스트 클립 시작부터 돈다(`from`으로 시작을 맞춘다). §3.8 |
| `rise` | | `"anim": "rise-blur"`의 설정 `{dy, dur, ease, fade, blur, mask, edge}`(§3.8) |
| `counter` | | v3 `{style, from, to, t, …}` 숫자 카운터(§3.8). 예전 `ease`는 WARN |
| `opacity`·`scale`(§3.1) | | 텍스트는 `in`/`keys`/`out`이 그 채널을 움직일 때만 적용된다(코드). 정지 상태로 흐리게 두려면 `color` 알파(`#FFFFFF80`), 크게 두려면 `size` |
| `blend`·`blur`·`anchor`·`reveal` | | 텍스트에서는 무시된다(코드, `blur`·`reveal`은 경고). 텍스트 블러 인은 `anim` 단계 `"blur": true` 또는 `"rise-blur"`(Mod `legacy-blur`가 vfx `in`에 들어감) |

새 텍스트의 검은 배경 상자는 plan.py가 `[0,0,0,0]`으로 지운다. 텍스트 `scale` 키는 font_size 배수다.

### 3.5 블러·초점(DOF)·블룸
- 블러 단위: 플랜 값 v = 1920 폭에서의 AstraCut Blur strength. 실제 strength = v × W/1920(최대 1). AstraCut 블러는 캔버스와 무관한 px(시그마 24 px × strength, 도달 3σ ≤ 96 px)라서 이렇게 해야 화면 대비 흐림이 해상도와 상관없이 같다(코드, effects.md §3.1).
- `focus` = `{z: 초점 깊이 0, range: 0.25, max: 0.6, full: 0.5, dur: "30f", rack: [{t, z, dur}]}`(숫자만 주면 z). 레이어마다 착란원 c = 얇은 렌즈식 |1/d − 1/df|(쉬는 z, 카메라 쉬는 자세, focal 반영)을 계산해 초점면 ±`range` 안은 0, c가 `full`에 이르면 `max`까지 선형. focal 50, 초점 0에서 z −1.2 → 0.28, +0.8 → 0.37, +1.0 → 0.56(코드).
- `rack` 항목마다 t부터 `dur` 동안 초점 z를 smoothstep으로 옮긴다. 클립 vfx Blur `keyframes.strength`가 된다(키 보간도 smoothstep).
- 랙이 눈에 보이려면 두 판의 z 차가 커야 한다: 기본값(range 0.25)에서 z 차 0.25는 0이다. `range` 0.15·`full` 0.3에 z 차 0.4면 보인다. z 차 0.25는 거의 안 보인다(렌더 확인).
- DOF에서 빠지는 것: 텍스트(vfx Blur 무효), `screen` 레이어(배경판 제외), ui `glow`, `"focus": false`, `blur`를 직접 준 레이어. 카메라 밀기·레이어 z 키는 반영하지 않는다(한계).
- 렌더 확인(v1 look-all, 960, z −2/0/+1.5 카드, 초점 0 → −2 랙): 랙 전 Far·Near 흐리고 Focus 선명, 랙 뒤 f240 Far 선명·Focus·Near 흐림. caps D1(1080, 기울인 카드)도 같다.
- `bloom`: 클립 `vfx` `hold`에 Builtin Glow. 플랜 `look.glow.layers: [id…]`로 여러 레이어에 같은 값을 줄 수 있다. 렌더 확인: 그라데이션 알약(premium-1080)에 파란 후광이 뚜렷하다. 채도 높은 알약에는 0.25–0.35.
- vfx 안 순서: 빛 띠 → 블룸 → 블러(블러가 띠도 무르게 한다).

### 3.6 유리 (`glass`)
`"glass": true` 또는 `{source: 배경 레이어 id(기본 = 샷의 첫 bg), blur: 시그마 px(기본 1.5 %W), fill: "#FFFFFF1C", rim: {stops, angle: 135, width: 1.5}, mode: "matte" | "backdrop"}`. ui card/pill(ui.py `glass: true`로 렌더) 또는 shape(채우기 `fill`, 그라데이션 테 흰 190 → 흰 30 @0.45 → [170,150,255,150])에 건다.
- `mode: "matte"`(기본, caps L2): 배경 PNG를 Pillow로 흐린 복사본 `<배경>-frost-<id>`를 배경 바로 위에(같은 z·배율·rig·키) 두고, 카드 모양 불투명 매트 `<id>-matte`(숨음, 카드와 같은 위치·기울기·키)로 알파 트랙 매트를 건다. 3D 카메라에서도 맞는다. 렌더 확인: look-all(카드 안 격자 점 안 보임), look-b 샷 orbit(궤도 yaw −14→10°, pitch 6→−4°, 밀기 0.12, 카드 yaw −12°에서 서리가 카드에 맞음).
- `mode: "backdrop"`(caps L1): `/effects` Blur `above` = 배경 트랙, `pen_clip` = 카드, `pen_mask` = 카드 둥근 사각형. 평면 샷 전용(카메라가 움직이면 마스크가 어긋남). 렌더 확인: look-b 샷 flat.
- 한계: 배경 평면만 흐려진다. 배경과 유리 사이 레이어는 유리 뒤에서 선명하다. 그래서 카메라 z/yaw/pitch가 움직이는 샷의 유리는 check가 경고한다(§12). 비용 +0.03–0.1 s/프레임(1080p, caps).
- 유리 위 빛 띠는 흐린 복사본에 GLSL 스윕으로 건다(알파 22인 유리 면에는 LightSweep이 안 보임, §3.7).

### 3.7 빛 띠(`sweep`)·마스크 와이프(`reveal`)
- `sweep`: `{t: 등장 끝 + 10f, dur: "40f", angle: 20, width: 12, intensity: 0.35, mode}`. `width` = 띠 폭(레이어 화면 폭의 %), `angle` = 띠 기울기(도, + = 위쪽이 오른쪽으로 `/`). 목록이면 여러 번.
  - `mode: "builtin"`(shape·png·text 기본): 클립 vfx LightSweep, `center_x` 키는 **클립 그림 %**(화면 % 아님, caps L3)라 그림 밖에서 시작·끝나도록 여유를 계산한다. smoothstep. 렌더 확인: shape(look-all f75, −20°).
  - `mode: "glsl"`(ui 부품 기본, 유리): 시간으로 움직이는 셰이더(uniform은 키를 못 받으므로 띠 경로를 시작·끝 프레임의 화면 상자로 미리 계산). 불투명 화소만 밝혀서 ui 그림자는 어둡게 남는다. 렌더 확인: 불투명 카드(look-all f45, 그림자 안 밝아짐, +20°에서 `/`로 기욺), 유리 흐린 복사본(f45, f55).
  - 흰 글자·흰 면에는 안 보인다(빛을 더해도 흰색, look-b "Shine text"). 색·그라데이션 면에.
  - 클립 vfx `hold` 블록은 클립 내내 돈다(시간 창은 키나 셰이더 `delay`로). 그래서 GLSL 띠는 클립의 모든 프레임에 비용이 든다.
- `reveal`: `{t: in.t, dur: "24f", dir: left|right|up|down|center, ease: "out", feather: 0.02}`. 클립 `pen_mask` 키 두 개(그림 0..1 좌표, 클립 기준 시간, 곡선은 첫 키). 렌더 확인: look-all f16 일부, f30 전체. 텍스트 오버레이에는 `pen_mask`가 없어서 무시된다.
  - **가다가 쉬는 와이프**: `{"dir": "right", "feather": 0, "from": 0.27, "steps": [{"t": "14f", "dur": "70f", "to": 0.55, "ease": "move"}, {"t": "106f", "dur": "66f", "to": 0.84, "ease": "move-long"}]}`. `from`·`to`는 그림 폭(높이)의 비율이다. `to`가 1이면 끝이 남지 않게 102 %까지 연다. 끝점을 다른 레이어가 이끌면 마지막 걸음만 1로 하고 앞은 정확한 비율을 적는다.

### 3.8 텍스트 등장·카운터
- `anim` 단계 항목(텍스트 `/overlays/N/animations`, 헤드리스 렌더 확인):
  - `{"range": {by: grapheme|word|line|all, overlap: 0.3, easing: out, offset_y: 40, start_scale: 0.6, start_opacity: 0}}` → Default Mod `text-range-animator`(글자별 등장, look-b 렌더 확인).
  - `{"mod": "in-13", "params": {…}}` → 그 Default Mod feature(`in-13` 순차 스태거 확인, `in-09` 블러 리빌은 caps 확인).
  - `{"mod": "모드.id/기능", "params", "keys", "dur"}` → 설치된 모드의 글자 효과(§14.6).
  - `"blur": true` → 그 단계(in/out) 길이의 Mod `legacy-blur`를 텍스트 vfx에(반경 작음).
  - Mod 기능은 사용자 프로필의 Default Mod 0.1.5(package_hash `f7eb6c7e…`)에 기댄다.
- `"anim": "rise-blur"` + `"rise": {dy: 36(1920 기준), dur: "12f", ease: "out-soft", fade: "8f", blur: true, mask: true, edge: 0.62}`: 단어로 나누고(`step` 기본 5/7/6/8f 불규칙) 단어마다 dy 아래에서 올라오며 8f 페이드, Mod 블러 인, 글줄 매트 `<id>-mask`(글자 중심에서 위 1.4·size, 아래 `edge`·size 사각형)로 아래 끝에서 잘린다. 단어 클립은 그 단어의 상승 시작에 열린다. 렌더 확인: look-all f8–f30(블러 + 스태거), look-b(`edge` 0: 글자 중심 아래가 잘림).
- `counter`(v3): `style`, 접두·접미 객체, `creep`, `to95`, `digit_blur` 중 하나가 있으면 v3다. 글자 `"$1,280/mo"`에서 접두·`to`·접미를 읽는다.

| 필드 | 기본 | 뜻 |
|---|---|---|
| `style` | | `decay` = 2f마다 남은 차이에 `decay`(예 0.92)를 곱해 `dur`(예 60f)에 착지 · `ramp-creep` = `to95`까지 `at`(예 0.95)에 오르고 `creep`로 컷까지 기어감. `"fit"`이 아니면 `to`를 넘는다(+38 %, to95 26f, creep 0.4 %/f → 컷에 42) |
| `from`, `to`, `t`, `decimals`, `format`, `every` | | 값·시작·표기 |
| `creep` | | `"0.4%/f"`(|to|의 %/프레임) \| `"24%/s"` \| 숫자(단위/프레임) \| `"fit"` |
| `prefix` | | `"+"` \| `{text, t: "-3f", fade: "4f", color}` |
| `suffix` | | `"%"` \| `{text, t: "+7f", dur: "16f", from_color, land_color, scale: 0.6, fade, ease, follow: 1 \| 6 \| "ratchet"}` |
| `digit_blur`, `blur` | | 바뀌는 자리 블러(예 4) |
| `small`, `small_digits` | ramp-creep 0.62 · decay 1.0, 2 | 뒤 자리 크기 |
| `echo`, `echo_alpha` | decay true, 0.35 | 지난 값 잔상 |
| `color` | ramp-creep 기본 블록 | `{from: accent, to: ink, t: "0f", dur: "16f"}` |

- 조각(piece) 이름: `{id}-pre`(접두), `{id}-h{k}`(머리), `{id}-t{k}`(바뀌는 자리), `{id}-e{k}`(잔상), `{id}-suf[k]`(접미). 바뀐 값마다 텍스트 오버레이 하나 → 적용 시간 약 0.35 s/개(§13.1).
- 숫자는 멈춘 뒤에 읽힌다. 샷 끝 45f 전에 멈추게 둔다(B2). 컷까지 기어가는 `creep`은 뜻이 있을 때만 쓴다. 버전 4만 WARN: 예전 `ease`, 컷보다 30f 넘게 먼저 멈춤.
- 짧은 문법 `{from, to, dur, t, ease, format, prefix, suffix, decimals, every}`도 컴파일된다(값마다 `<id>-n<i>` 조각, look-all 렌더 확인 $0 → $12,480).


### 3.9 `blur_motion`
`"blur_motion": true`: 레이어의 위치 키(x/y/z)를 프레임마다 구워 자동 null `<샷>.<id>/motion`(원래 rig의 자식)에 옮긴다. AstraCut 셔터는 카메라·null 움직임만 블러하기 때문이다. 레이어는 쉬는 위치에 남는다. 플랜 `lens.shutter`가 있어야 하고(기본 0 = 블러 없음, 경고), 5샘플이라 1920 기준 16 px/프레임을 넘으면 글자 같은 가는 획에 줄무늬 복사본이, 32 px/프레임을 넘으면 모든 가장자리에 복사본이 보인다(경고). 렌더 확인: 960에서 83 px/프레임 알약 → 복사본 5개(look-all f172). 셔터 블러 길이는 속도 × shutter/360이라 16 px/프레임 아래에서는 번짐도 8 px 미만이다. 그래서 효과가 작다. 빠른 휩은 카메라에 싣고 `look.whip_blur`를 쓴다.


### 3.10 조립 히어로 (`"explode": "deep"` + `assemble`)
규칙: 6개 이상 항목이 든 중심 카드를 90f 넘게 보여 주면 부품으로 나눠 세운다(없으면 WARN `glued hero`). 부품은 많아도 된다. **물결은 2–3개**이고 읽는 순서로 온다. 물결 안 간격은 3–6f, 물결 사이 쉼은 18–42f다. 깊은 분해는 한 샷에 하나다.

```json
{"id": "dash", "rig": "card", "role": "message", "pos": [0, 0], "size": 1.25, "explode": "deep",
 "ui": {"type": "card", "...": "...", "items": [{"t": "text", "id": "title", "...": "..."}]},
 "assemble": {"lanes": [{"id": "head", "groups": ["title", "k1", "k2", "k3"], "steps": [5]},
                        {"id": "charts", "groups": ["chart", "bars"], "steps": [8]}]}}
```
버전 5는 나머지를 채운다: 컨테이너가 48f 동안 들어오고(dy 40, zoom 0.95, `enter-long`), 20f 뒤 첫 물결이 시작하고, 다음 물결은 앞 물결의 마지막 시작 + `lane_rest`(24f)에 시작한다. `lanes`를 빼면 읽는 순서로 2물결(그룹 12개부터 3물결)을 만든다. 카드 안 제목은 한 줄로 들어온다.

| 필드 | 기본 | 뜻 |
|---|---|---|
| `explode` | | `"deep"` = 카드 항목을 부품(part)으로. 항목 `id` = 그룹 이름. 36 px 이상 두 단어 이상 제목은 단어로 자동 분할 |
| `ui.explode` | | `{depth, keep, frames: "plate" \| "part", frame_area, split_min, split, merge}`(ui-parts.md, `ui.py explode`) |
| `content_at` | 20f(버전 4: 4f) | 첫 레인 시작(컨테이너 등장 시작 기준). 버전 4는 컨테이너가 착지한 뒤면 WARN |
| `enter` | 48f, dy 40, zoom 0.95 | 컨테이너 rig 등장. `from`은 rig 키만(`zoom dx dy x y z pitch yaw rot`, opacity는 에러). `false` = plate 페이드만. 등장은 **리그 전체**를 움직인다. 앞 샷에서 넘겨받은 물체가 같은 리그에 있으면 `false`로 둔다([transitions.md](transitions.md) §2.2) |
| `lanes[]` | | `{id, groups, start, steps, order, per_frame, cluster, intra, chart, count, kinds, life, collapse}`. `groups`는 부품 이름 → 그룹 이름 → 글롭 순으로 찾는다(`"team.av*"`). 남은 그룹은 레인 `rest`(WARN). `start`를 빼면 앞 레인 뒤에서 쉰 다음 시작한다(`lane_rest`). `order` list \| ltr \| rtl \| ttb \| center \| random:SEED |
| `steps` | [4] | 레인 안 그룹 간격(프레임 목록). 버전 5는 고르게 두거나 점점 늘린다(버전 4: 불규칙). `min_step` 3(버전 4: 4), `cluster_step` 3, `min_gap` 2 |
| `lane_rest` | 24f | 버전 5: 앞 레인의 마지막 시작에서 다음 레인 시작까지. 18–42f(B10) |
| `chart` | | `{line, area_lag, area_feather, dots, tip, line_at, bar_steps, grow_from}` |
| `count` | | 레인의 value 부품을 counter v3로(`{style, to95, creep, suffix}`, §3.8) |
| `kinds` | KINDS 표 | 종류별 등장 덮어쓰기(플랜·레인 단위). 크기를 키우려고 덮어쓰지 않는다 |
| `amplitude_min` | | 버전 4만: 작은 움직임을 dy ≥ 24 px / scale ≤ 0.7로 올린다(INFO) |
| `life` | | 히어로 전체 루프(§3.11). 샷에 하나까지 |
| `second_wave` | | `{t, lanes}`: 착지 뒤 두 번째 물결. 버전 5는 레인 두 개로 충분하다 |
| `collapse` | `"stages"` | 자리 잡은 레인을 Pillow 합성 스테이지 하나로(`xfade` 기본 24f, 선형). `false` = 끝까지 부품 |
| `settle`, `seed`, `rest`, `sink` | | 스테이지 교체 여유, 해시 씨앗, 쉬는 평면 `"plate" \| "lift"` |

**`KINDS` 버전 5 표**(`assemble.KINDS_V5`, 기본). 길이 `auto` = 물결 띠 30–55f 안에서 이동 거리로 정한다(§4.2). 스프링 없음, 곡선 `enter`. 플랜·레인 `kinds`로 덮어쓴다.

| kind | p | from | 길이 · 곡선 |
|---|---|---|---|
| plate | fade | | 14f 선형 |
| panel | rise | dy 24, scale 0.97 | auto |
| row, text, word | rise | dy 20 | auto |
| label, char | rise | dy 16 | auto |
| value | rise | dy 20 | auto, `enter-long` |
| chip, icon, avatar | pop | scale 0.92 | auto |
| image / dot / tooltip | pop | scale 0.95 / 0.85 / 0.94 + dy 10 | auto |
| ind | right | dx −48 | auto, `move` |
| grid, track | fade | | 18f 선형 |
| line, area / fill / check | draw | | 48f / 36f / 14f |
| bar, cap | grow | 0.15 | 36f |
| caret | fade | | 2f 선형 |

**`KINDS` 버전 3 표**(`assemble.KINDS`, 60 fps 프레임. z = 등장 들림, `rest: "lift"`면 쉬는 높이). 부품의 kind는 이름 마지막 토큰 → explode kind → 다른 토큰 순으로 `assemble.ALIAS`에서 찾는다(`glow`·`fx`·`shadow` → grid 페이드).

| kind | p | from | dur | ease | fade | z |
|---|---|---|---|---|---|---|
| plate | fade | | 10 | `linear` | | 0 |
| panel | rise | dy 24, scale 0.96 | 12 | `out` | 8 | 0.01 |
| row | rise | dy 24 | 12 | `out-soft` | 8 | 0.012 |
| text | rise | dy 28 | 14 | `out-soft` | 8 | 0.015 |
| label | rise | dy 24 | 10 | `out-soft` | 6 | 0.015 |
| word / char | rise | dy 24, scale 0.7 | 12 / 8 | `out-soft` | 6 / 4 | 0.015 |
| value | rise | dy 28, scale 0.94 | 20 | `out` | 8 | 0.015 |
| chip / icon / avatar | pop | scale 0.6 | 8 | `overshoot-soft` | 4 | 0.03 / 0.02 / 0.02 |
| image | pop | scale 0.6 | 10 | `out` | 6 | 0.012 |
| dot | pop | scale 0.4 | 6 | `overshoot-soft` | 3 | 0.02 |
| tooltip | pop | scale 0.6, dy 10 | 10 | `overshoot` | 4 | 0.03 |
| ind | right | dx −48 | 12 | `snap` | 4 | 0.012 |
| grid / track | fade | | 8 | `linear` | | 0.01 |
| line / area / fill / check | draw(펜 마스크) | | 28 / 28 / 20 / 8 | `out` | | 0.014 / 0.012 / 0.014 / 0.02 |
| bar / cap | grow | 0.15 | 16 | `out` | (grow fade 4f) | 0.014 / 0.015 |
| caret | fade | | 2 | `linear` | | 0.02 |

**`KINDS` 버전 4 표**(`assemble.KINDS_V4`, `motion_version` 4). 길이 `auto` = §4.2의 버전 4 법칙(글자는 잔상 바닥), 스프링은 §4.5.

| kind | p | from | 곡선 / 스프링 | 메모 |
|---|---|---|---|---|
| plate | fade | | 선형 10f | |
| panel | rise | dy 24, scale 0.96 | `enter`, auto | |
| row | rise | dy 24 | `enter`, auto | |
| text / label | rise | dy 28 / 24 | `enter`, auto + 잔상 바닥 | scale 없음 |
| word / char | rise | dy 24, scale 0.7 | `enter`, auto + 잔상 바닥 | 오버슈트 없음 |
| value | rise | dy 28, scale 0.94 | `enter-long`, auto | |
| chip / icon / avatar | pop | scale 0.6 | 스프링 over 0.12 ζ 0.45 | z 들림 없음 |
| image | pop | scale 0.6 | 스프링 over 0.04 ζ 0.6 | |
| dot | pop | scale 0.4 | 스프링 over 0.18 ζ 0.4 | |
| tooltip | pop | scale 0.6, dy 10 | 스프링 over 0.10 ζ 0.5 | |
| ind | right | dx −48 | `move`, auto | |
| line / area / fill / check | draw | | `enter` | |
| bar / cap | grow | 0.15 | `enter` + 뚜껑 스프링 over 0.04 ζ 0.6 | |
| caret | fade | | 선형 2f | 그대로 |

- **그룹 리그(버전 4·5).** dy로 움직이는 부품이 2개 이상인 그룹(row0, k1 …)마다 자식 리그 `asm-<id>/<group>`(부모 = 히어로 리그, pos = 그룹 상자 가운데, `label`)가 생긴다. 그룹의 레인 등장(dy, `enter`, auto 길이)은 그 리그에 걸리고 부품은 리그를 탄다(셔터 블러도 리그 쪽). 버전 4만 `follow`를 받고, 버전 5는 그룹이 한 덩어리로 움직인다. `"group_rigs": false`면 예전처럼 부품마다 dy.
- 막대: 몸통은 `grow {anchor: "bottom", h}`, 뚜껑은 따로 `in.from.dy`(같은 곡선). `h`와 뚜껑 이동은 글로우 여백이 아니라 불투명한 몸(`assemble._core_rows`)으로 잰다.
- `collapse`의 `xfade` > 0: 단계 그림은 자기가 바꾸는 부품만 담고(plate 없음) 히어로 끝까지 남는다. 반투명 부품(알파 < 0.95)은 단계 밑에서 `FADE_FIT` 곡선으로 사라져 겹침 튐이 없다. `"xfade": 0` = 예전 하드 교체(누적 단계, 1프레임 가장자리 깜빡임).
- 카메라 `to`가 히어로 id면 그 plate(`ID.plate`)를 겨냥한다.
- 메시지: WARN = `min_step` 미만, `matches no part group`, `in no lane`. 버전 4만: 레인 퍼짐 > 28f, 10f 넘게 새 시작 없음, 12개 이상 부품에 레인 < 3, 같은 ease·dur > 50 %, `second_wave` 범위 밖, `N pieces < 60 px start alone`(→ `cluster`). 버전 5의 물결은 B10이 본다. INFO = 요약 줄(`N pieces in L lanes [...]; collapse fA:lane; layers peak / mean; proxy ...`), `N visible layers at fK`, 살아 있는 부품 위에 그린 부품은 같이 살아 있음.
- 근거(렌더): dashboard-card 템플릿은 2물결(제목·KPI 3개 / 차트·막대), 카메라 이동 한 번, 샷 210f다. 루프가 걸린 부품 위에 그린 부품은 같이 살아 합쳐지지 않으므로(INFO `part(s) drawn over live parts stay live`) 넓은 면(차트 면, 카드 판)에는 루프를 걸지 않는다.

### 3.11 살아 있는 루프 (`life`)
규칙: 루프는 뜻이 있을 때만 쓴다: 깜빡이는 캐럿, 돌아가는 기록 표시처럼 그 물건이 정말 살아 있을 때. 샷에 하나까지다(B1 `ambient`). 엔드카드에는 두지 않는다. 자리 잡은 화면은 쉬게 둔다. 루프는 `assemble` 레인·히어로, 또는 아무 레이어의 `"life": [...]`에 둔다.

| 프리셋 | 기본 | 기본 대상 |
|---|---|---|
| `tick` | every 9f, dy 4 | value, label, chip |
| `creep` | dy −0.12 px/f | value |
| `roll` | every 24f, dy 10 | value |
| `travel` | dur 40f, every 50f, `inout-soft`, pingpong | line(마지막 점 복제가 선을 따라감) |
| `pulse` | period 26f, scale 1.08, `inout-soft` | chip, dot, icon, avatar |
| `blink` | period 10f | caret, dot |
| `cycle` | every 8f, scale 0.85 | icon, chip, avatar |
| `scroll` | 1.5 px/f, max 90 | row |
| `sway` | period 60f, rot 2, `inout-soft` | chip, avatar, icon |
| `drain` | 끝까지 | fill, bar, track |
| `sweep` | dur 16f, every 60f, angle 20, width 14, intensity 0.35 | 아무거나(GLSL) |
| `shimmer` | n 3, gap 8f, dur 20f, width 12, intensity 0.3 | 아무거나(GLSL) |
| `scale-creep` | 0.1 %/f, `"on": "hero"` = 컨테이너 rig | hero |

- 공통 `{"p", "on", "t", "until", …}`. 레인 루프의 `t` 기본 = 레인 마지막 등장 끝 +4f, `until` 기본 = 히어로 끝. 보통 레이어는 `t` 기본 = 자기 `in` 끝 +4f, `until` 기본 = 클립 끝(코드 `expand_life`).
- 루프는 온전한 주기만 돈다: 마지막 키가 `until` − 1f 안에 끝나지 않는 주기는 통째로 빠진다(코드 `build_life`). 컷까지 돌리려면 끝 프레임을 맞춘다(E = `until` − 1):

| 루프 | 마지막 키 끝 | 예(E = 149) |
|---|---|---|
| `pulse`, `blink` | t + n·period | pulse t 53f, period 24f |
| `sway` | t + round(h/2) + n·h, h = period/2 | t 84f, period 52f |
| `sweep` | t + n·every + dur | t 73f, every 30f, dur 16f |
| `shimmer` | t + (n − 1)·gap + dur | t 113f(n 3, gap 8f, dur 20f) |
| `roll` / `cycle` | t + n·every + 11f / + 5f | roll t 144f every 12f(E 167) |

- 주기가 10 % 안으로 비슷한 루프끼리는 위상이 10f 넘게 벌어지도록 시작이 밀린다(INFO). 끝을 맞출 루프는 주기를 서로 10 % 넘게 다르게 둔다. 루프 부품은 합쳐지지(collapse) 않는다.
- 밀도 보고는 루프를 움직이는 그룹으로 센다(C-14 포함). 빠른 카메라 앞에서는 `until`로 끊는다.
- 루프가 도는 레이어에는 `"role": "ambient"`를 적는다. 조용한 멈춤(B3)은 살아 있는 레이어 하나까지 허용한다.

### 3.12 선 그리기·칠하기·자라기 (`draw`, `paint`, `grow`)
```json
"shape": {"type": "line" | "path" | "check" | "ring" | "rect", ...},
"draw":  {"t": "36f", "dur": "22f", "ease": "out", "from": 0, "to": 1, "steps": [[0.35, "10f"]], "erase": {"t", "dur": "16f"}},
"paint": [{"t": "40f", "dur": "12f", "fill": "#..", "stroke": "#.."}],
"grow":  {"t": "80f", "from": 0.04, "dur": "40f", "ease": "linear", "anchor": "left", "h": 1000, "fade": "4f"}
```
- shape 종류: `line {from, to, width, stroke, cap}`, `path {points, smooth, closed}`, `check {size, width, stroke}`, `ring {r, width, c, start, sweep}`, `rect {w, h, r, fill, stroke, width}`. 2048 px 넘는 캔버스는 `res`를 낮춘다(WARN).
- `draw` → `shape.trim_keys`, `paint` → `shape.paint_keys`. png·ui의 `draw`는 pen-mask 리빌(INFO), shape 아닌 `paint`는 WARN.
- `grow`: `anchor` bottom \| top \| left \| right \| center 쪽 가장자리를 고정하고 stretch + position을 같은 키로. 기본 `from` 0.15, `dur` 16f, `ease` out, `fade` 4f.
- `grow.follow: "<몸통 id>"` = 늘지 않는 뚜껑 조각이 몸통의 움직이는 끝을 따라간다(이동 (1−s)·h). 가로로 따라가면 몸통과 뚜껑 모두에 `"h"` = 몸통 폭을 준다(없으면 상자 높이를 읽는다).
- 말풍선 폭이 글자를 따라가게: 왼쪽 둥근 뚜껑(고정) + 몸통 rect `grow` anchor left(`linear`, dur = 글자 수 / cps) + 오른쪽 뚜껑 `grow.follow` + 같은 `t`의 `type` 텍스트(chat-bubbles 템플릿).

## 4. 움직임: `in` / `keys` / `out`
### 4.1 `in` = 쉬는 상태로 들어오기
`{"p": 프리셋, "t": 시작, "dur": 길이, "ease": 곡선, "amount": 배수, "from": {추가 델타}, "fade": 길이, "spring": …, "arc": …, "squash": …}`
- **버전 5(기본):** p `rise`, t 0, dur `"auto"`(§4.2의 역할 띠), 곡선 `enter`(중심 카드·메시지는 `enter-long`), 스프링 없음. opacity는 선형으로 clamp(0.5 × dur, 6f, 14f). `pop`은 0.92배에서, `tilt`는 rx +14°에서, `swing`은 ry −16°에서 시작한다. 묶음 사이의 `fade_members`는 12f, 모두 같이.
- **버전 4:** p `rise`, t 0, dur `"auto"`(§4.2 버전 4 법칙), ease는 프리셋의 v4 곡선(아래 표), `pop`·`grow`는 클래스 스프링. opacity는 t + 0.002 s에서 **선형**으로 clamp(round(0.5 × dur), 4f, 10f)(dur보다 길지 않게, `fade`가 있으면 그것).
- **v3:** dur `30f`(0.50s), ease `out`(프리셋 곡선), fade = dur×0.6, opacity가 **같은 곡선**(같은 키 객체).
- 움직임은 `from` 상태 → 쉬는 상태. `in`의 `antic`은 무시된다(아직 안 보인다, INFO).
- `amount`는 dx/dy를 곱하고 scale 델타를 `1+(s−1)×amount`로 줄인다. z·rx·ry는 그대로.
- `from`은 프리셋 위에 덮는다: `{"p":"pop","from":{"dy":16}}`, `{"p":"fade","from":{"dx":640,"dy":460,"rot":-12}}`(이미 움직이며 들어오는 커서, prompt-box).

| `in` 프리셋 | 시작 상태(쉬는 상태 대비) | 버전 4 곡선 | 버전 3 곡선 |
|---|---|---|---|
| `fade` | opacity 0 | 선형 | out |
| `rise` / `drop` | 40 px 아래 / 위, opacity 0 | enter | out |
| `left` / `right` | 80 px 오른쪽 / 왼쪽(왼쪽으로 / 오른쪽으로 들어옴), opacity 0 | enter | out |
| `pop` | ×0.92(버전 4·3: ×0.82), opacity 0 | 클래스 스프링 | overshoot(~5 %) |
| `grow` | ×0.01, opacity 0 | 클래스 스프링 | overshoot-big(~10 %) |
| `settle` | ×1.12(줄어들며 안착), opacity 0 | enter-long | out |
| `fly` | z +1.2(카메라 쪽에서), opacity 0 | enter-long | out |
| `recede` | z −1.5(멀리서), opacity 0 | enter-long | out |
| `tilt` | rx +28°, 30 px 아래, opacity 0 | enter-long | out |
| `swing` | ry −32°, 40 px 오른쪽, opacity 0 | enter-long | out |
| `none` | 없음 | |

### 4.2 `keys` = 쉬는 상태 이후의 이동
`[{"t": 시작, "dur": 길이, "to": {…}, "ease": 곡선, "abs": false, "spring": …, "antic": …, "arc": …, "squash": …}]`. 기본 dur `"auto"`, ease `move`(v3: `24f`(0.40s), `inout`). 키 하나를 `{"t", "press": {…}}`나 `{"t", "spin": {…}}`로 쓰면 그 매크로다(§4.5).

**auto 길이, 버전 5(`BANDS_V5`, 60 fps 프레임).** 띠는 역할이 정하고, 이동 거리는 띠 안의 자리만 정한다(0 px = 짧은 끝, 800 px 이상 = 긴 끝, 1920 화면 px). [띠는 전문가 영상 실측, 거리 자리는 추정]

| 띠 | 길이 | 붙는 곳 |
|---|---|---|
| 클릭에 답하는 UI | 0–12f(0–0.2 s) | 스위치, 누름. `dur`를 직접 적는다 |
| 작은 부품 | 18–30f(0.3–0.5 s) | 칩, 아이콘, 라벨 |
| 물결 항목 | 30–55f(0.5–0.9 s) | `stagger` 줄, assemble 부품, 단어 |
| 중심 | 36–64f(0.6–1.1 s) | `role: message`, 카드·패널·그림, 72 px 이상 글자 |
| 카메라 팬 / 큰 옆 이동 | 45–80f / 55–80f | §5.1 `pan` / `truck` |
| 컷 뒤 절반 | 20–36f | `speed` enter |
| 퇴장 | 14–54f | `out` |

잔상 바닥(글자 16 px/f, 그림 32 px/f)은 띠의 긴 끝까지만 늘린다. 넘으면 INFO "put the move on a rig".

**auto 길이, 버전 4(fps/60배):** d_eff = |Δpos| + 0.5·w·|Δscale| + 0.5·h·|Δsy|(1920 화면 px). dur = clamp(round(8 + 12·√(d_eff/400) + m), 6, 40)f, m = −2(w < 60 px), 0(60–240), +1(240–700), +2(> 700). 잔상 바닥 dur ≥ ceil(pk(곡선)·d_eff / g), g = 텍스트 16, 그림 32, `blur_motion`이나 리그 이동은 없음. 40f에 막히면 WARN "move it on a rig (shutter blur) or add blur_motion". 예: 120 px 칩 팝 11f, 520 px 카드 상승 14f, 1540 px 창 13f, 96 px 글자 19f.

| `to` 키 | 단위 | 기준 |
|---|---|---|
| `dx`, `dy` | px | 직전 값에 더함 |
| `x`, `y` | 화면 px | 절대(쉬는 rig 기준 화면 위치). 커서 부품(`tip_at_pos` 기본)은 화살표 끝 위치. 목표 버튼·체크박스의 중심 좌표를 그대로 쓴다 |
| `scale` | 배수 | **쉬는 크기**의 배수(1 = 원래대로) |
| `z` | 깊이 | 직전 값에 더함, `abs`면 절대 |
| `rx`, `ry`, `rot` | 도 | 직전 값에 더함, `abs`면 절대 |
| `opacity` | 0..1 | 절대 |
| `sx`, `sy` | 배수 | 스트레치(쉬는 1의 배수). stretch_x / stretch_y |

- 키는 시간순으로 이어 붙는다. v4: 앞 키가 끝나기 전에 다음 키가 시작하면 그 순간 채널 값을 샘플하고 앞 구간을 정확히(de Casteljau) 잘라 거기서 이어 간다(튀지 않는다). v3: 다음 키의 시작값은 앞 키의 **목표값**이다(튐). 클릭처럼 이어지는 키는 앞 키 끝 = 뒤 키 시작으로 둔다(`106f`+8f → `114f`).
- 쉬는 상태와 클립 범위 밖의 키는 클립 안으로 잘리고 WARN이 난다.

### 4.3 `out` = 나가기
`{"p": 프리셋, "t": 시작, "dur": 길이, "ease": 곡선, "to": {추가 델타}, "fade": 길이}`
- 기본: p `fade`, dur `"auto"`(버전 5: 14–54f, 버전 4: 10f 이상), ease `leave`, t = 클립 끝 − dur. 퇴장은 빨라지기만 한다: 사라지기 전 6f 안에 느려지면 B9 WARN. 컷에서 가장 빠르게 두려면 [0.6, 0, 0.9, 0.7]. [0.8, 0, 1, 0.4]는 카메라의 `speed` 컷 전용이다: 물체에 쓰면 마지막 1f에 뛰어 사라져 보인다. `antic` 가능(보이는 요소). v3: dur `14f`(0.23s), ease `in`. 델타는 쉬는 상태 기준.
- opacity는 `fade`(기본 dur×0.7) 동안 **선형**으로 내려가 움직임과 같은 프레임에 끝난다.

| `out` 프리셋 | 끝 상태 |
|---|---|
| `fade` | opacity 0 |
| `sink` / `lift` | 30 px 아래 / 위 + opacity 0 |
| `shrink` | ×0.9 + opacity 0 |
| `fly` / `away` | z +1.5 / −1.5 + opacity 0 |
| `left` / `right` | 120 px 왼쪽 / 오른쪽 + opacity 0 |

### 4.4 곡선 충돌 자동 이동
AstraCut은 곡선을 키 객체(시작 키)에 하나만 단다(keys-curves.md §5). 키 시간은 엄격히 증가해야 하고 0.001 s 안의 키는 합쳐진다.
- 버전 5(와 `"curve_slots": "frame"`): 뒤에 오는 채널을 +1f 옮긴다. 보통 페이드가 움직임보다 1f 늦게 시작한다. 말없이 한다.
- 버전 4: plan.py가 키를 1e-4 s 격자로 묶고, 같은 프레임에서 다른 곡선으로 시작하는 채널을 `CURVE_EPS` = 0.002 s 옆 키 객체로 옮긴다(INFO). 선형 페이드, 호 혹, 스쿼시 키가 이렇게 자기 곡선을 갖는다. 격자에 없는 생성 시간(호 꼭짓점, 스쿼시 정점)이 다른 키 객체와 1 ms 안에 오면, 채널·곡선이 안 겹칠 때는 앞 객체로 합치고 아니면 뒤 객체를 +0.002 s로 옮긴다(에디터는 1 ms 안의 키를 한 키로 본다). 둘 다 안 되면 WARN. **에디터는 저장하고 편집할 때마다 모든 키를 프레임에 맞추고 겹친 키를 버린다**[코드, `snap_to_frames`]. 그래서 이 옆 키는 프로젝트 파일에 남지 않는다: 페이드가 없어지고, 클립이 `in`보다 먼저 시작하는 레이어는 처음부터 보인다. check가 `N fade(s) start 2 ms after their move` WARN을 낸다. 버전 4 플랜에 `"curve_slots": "frame"`을 적으면 고쳐진다.
- 버전 3: 한쪽을 +1f 밀고 `curve conflict` WARN. 피하려면 같은 레이어의 동시 시작 움직임에 같은 곡선을 쓴다.

### 4.5 매크로 (버전 4·5: `spring` · `antic` · `press` · `arc` · `squash` · `spin`)
키를 생성한다. 시간은 샷 기준. 만들어진 매크로는 `rec.macros`·`plan.rig_info[rig]["macros"]`에 `{kind, t, dur, params}`로 남고 원칙 검사(§12.5)와 B8·B20이 센다.

**버전 5는 매크로를 저절로 넣지 않는다.** 스프링은 적은 곳에만 생기고 기본 넘침이 작다: 점 4 %, 칩·아이콘·아바타 3 %, 툴팁 2 %, 그림 1.5 %, 카드 1 %, 패널·글자·카메라 0(ζ 0.6). `antic` 기본은 6 %, `press`는 깊이 3.5 %에 넘침 없음, `arc`는 적을 때만. 예산: 스프링 2개, `antic` 2번, 한 부품만 `"playful": true`로 12 %까지. 아래 표의 기본값은 버전 4다.

| 매크로 | 쓰는 곳 | 필드(기본) | 만드는 키 |
|---|---|---|---|
| `spring` | `in`, `keys`, rig 키 | `{"over": 0.12, "zeta": 0.45, "h": "auto"}` \| `"auto"`(클래스 기본) \| `over_px`(위치) | t0 시작 → t0+h 쉼 + over·S → t0+2h 쉼 − over·r·S → … → 쉼. over는 **쉬는 크기 대비**(scale). r(ζ) = {.3 .372, .4 .254, .5 .163, .6 .095, .7 .046}. 다리 곡선 `spring-leg(ζ)`, 최대 4다리. h = 첫 다리(auto 길이) |
| `antic` | `keys`, `out`, rig 키(`in`은 무시) | `{"amount": 0.15, "dur": "auto"}` 또는 숫자 | [t − da, t]에 −amount·Δ(`wind`), 주 움직임은 `release`(작가 ease가 없으면). amount는 4 px·3 % 이상, 20 % 이하. da 4f(w < 240) / 6f / 8f(> 700·히어로). 앞 구간과 겹치면 3f까지 줄이고, 안 되면 건너뛴다(INFO) |
| `press` | `keys` 항목, 레이어 `press` | `{"t", "depth": 0.06, "ring": 레이어 id}` | 5f에 1 → 1 − depth(`wind`) → 스프링 over 0.10 ζ 0.45 h 10f로 1. `ring` 레이어는 스프링 정점 +3f에 시작 |
| `arc` | `in`, `keys`, rig `by` 키 | 120 px 이상이면 기본 0.12. `{"arc": 0.12, "side": "auto"}` \| 숫자 \| `0`(끔) | 1축 이동: 수직 채널에 0 → 혹(arc × 현) → 0(`wind` 두 다리, 혹은 t50 지점). 대각선: 두 채널에 가운데 키, 각 반쪽 곡선 = 주 곡선의 정확한 절반 + 혹(꼭짓점에서 기울기 0)이라 꼭짓점에서 꺾이지 않는다(채널마다 곡선이 달라 서브프레임 슬롯을 쓴다). side auto = 가로 이동은 위로, 세로 이동은 화면 가운데 쪽. 리그 호는 자식 null 사슬 단계에 |
| `squash` | `in`, `keys` | `{"amount": 0.10, "on": "land" \| "both", "axis": "auto"}` | 착지(또는 첫 스프링 극값) t_l: t_l − 3f (1,1) → t_l 진행 축 1 − a, 옆 1/(1 − a) → +h_s 반동 → +2h_s (1,1). h_s = clamp(0.6·h, 4f, 8f). 글자는 0.03으로 자르고 WARN, 0.35 W 넘는 판은 건너뜀(INFO). y 착지의 피벗 기본 bottom |
| `spin` | `keys` 항목, 레이어 `spin` | `{"t", "dur", "deg_per_s": 240, "ramp": "12f"}` | 회전: `ramp-in`(각도 v·ramp/2) → 선형 몸통 → `ramp-out`. 속도가 이어진다. `mech: true`를 켠다 |

**클래스(`class`, 레이어·rig 필드):** `spring: "auto"`와 `pop`·`grow`의 기본 스프링을 고른다. 값은 `dot` `chip` `icon` `avatar` `tooltip` `image` `card` `panel` `text` `word` `char` `label` `value`(넘침·ζ는 [principles.md](principles.md) §2). 없으면 자동: 글자 레이어 `text`, 폭(1920 기준) 240 px 미만 `chip`, 0.35 W(672 px) 이하 `card`, 그보다 넓으면 `panel`(넘침 0). rig는 `w`로 같은 규칙(`card` / `panel`). `piece.kind`가 클래스 이름이면 그것을 쓴다.

`spring.over_px`: 위치 넘침을 px로 준다. 이동 방향(현)을 따라 over_px만큼 넘치고, 각 위치 채널은 over_px × |Δ채널| / 현을 받는다. scale·회전·zoom은 `over`(주지 않으면 0)를 따른다.

## 5. EASE (plan.py 이름 ↔ cubic-bezier)
진행률 = 길이의 10/25/50/75 % 시점 값(코드로 계산). 목록에 없는 곡선은 `[x1,y1,x2,y2]`를 그대로 쓴다.

**요소 곡선**(버전 5의 기본값이 쓰는 곡선. `motion_version` 4 아래의 플랜은 옛 값으로 나온다. `pan`과 `truck`만 어느 버전에서나 새 값이다. 수치는 [timing-easing.md](timing-easing.md) §1e): `enter` [0.25,0.40,0.25,1] (기본 등장), `enter-quick` [0.20,0.60,0.30,1] (누름의 답, 6–15f), `enter-long` [0.30,0.15,0.25,1] (값·z·큰 판), `move` [0.35,0,0.20,1](keys·rig 키 기본), `move-long` [0.40,0,0.20,1] (300 px 넘는 이동), `wind` [0.30,0,0.50,1] (예비 동작·호 혹), `release` [0.22,0,0.25,1] (감은 뒤 주 움직임), `leave` [0.40,0,0.80,0.50] (퇴장), `speed-out` [0.8,0,1,0.4]·`speed-in` [0.1,0.9,0.2,1] (컷 앞·뒤 절반), `pan` [0.36,0,0.22,1]·`truck` [0.42,0,0.20,1] (카메라, §5.1), `spring-leg.3`…`.7`과 `spring-leg`(ζ 0.45, 스프링 다리). 아래 표의 옛 이름은 그대로 돈다(v3 기본). 한 영상의 요소 곡선은 4개까지다(B20).

| 이름 | bezier | p10 / p25 / p50 / p75 | 쓰임 |
|---|---|---|---|
| `out` | [0.16,1,0.3,1] | .49 / .83 / .97 / 1.0 | 기본 입장, 리그 안착, 컷 뒤 감속 |
| `out-soft` | [0.2,0.8,0.2,1] | .40 / .77 / .95 / .99 | 글자·카드 입장(timing-easing의 기본 등장) |
| `out-std` | [0,0,0.58,1] | .16 / .38 / .68 / .91 | 부드러운 감속 |
| `inout` | [0.65,0,0.35,1] | .01 / .07 / .50 / .93 | v3 레이어 `keys` 기본(v4 기본은 `move`, rig 키는 v4 `move` / v3 `beat`), `dolly_zoom`, 강한 S. 카메라에 쓰고 뒤에 정지가 오면 check WARN(끝 속도 0 → 죽은 정지) |
| `inout-soft` | [0.42,0,0.58,1] | .02 / .13 / .50 / .87 | 느린 이동, 누름 |
| `snap` | [0.5,0,0,1] | .02 / .23 / .85 / .97 | 레이어 키: 이미 화면에 있는 것의 이동. 카메라에서는 **은퇴 이름**(→ `lead`/`travel`, §5.1) |
| `pullback` | [0.5,0.1,0,0.9] | .04 / .25 / .82 / .95 | 풀백 리빌(전체 화면 → 카드). 속도 정점 28 % |
| `in` | [0.42,0,1,1] | .02 / .09 / .32 / .62 | 퇴장 |
| `in-strong` | [0.7,0,0.84,0] | .00 / .00 / .03 / .17 | rig 퇴장 매크로. 카메라에서는 **은퇴 이름**(→ `launch`) |
| `overshoot` | [0.3,1.4,0.5,1] | .41 / .83 / 1.05 / 1.03 | 팝, 최대 +5.3 % |
| `overshoot-soft` | [0.25,1.3,0.4,1] | .45 / .86 / 1.03 / 1.01 | 최대 +3.0 % |
| `overshoot-big` | [0.34,1.56,0.64,1] | .40 / .82 / 1.09 / 1.06 | 최대 +9.8 % |
| `anticipate` | [0.5,−0.35,0.3,1] | −.05 / −.01 / .57 / .93 | 최대 −5.8 % 뒤로 갔다가 출발 |
| `back-inout` | [0.68,−0.55,0.27,1.55] | −.07 / −.08 / .60 / 1.09 | 앞뒤 모두 넘침 |
| `linear` | 없음 | .10 / .25 / .50 / .75 | 페이드, 드리프트, 카메라 크리프, 캐럿 |
| `exit-soft` | [0.15,0,0.65,0.17] | .02 / .08 / .25 / .54 | 부드러운 가속(레이어 퇴장). ref-11@2.47 |
| `land`, `land-hard`, `beat`, `exit`, `whip-legacy` | v2 곡선 | | **은퇴**(v2 카메라 기본). 컴파일은 되고, 카메라 움직임 2개 이상에 쓰면 WARN `cam legacy ease 'NAME' on N camera moves`. 플랜 `"camera_legacy": "auto"`면 `"auto"`로 읽는다(기본 `"keep"` = 적힌 대로). 대신 §5.1 |

`snap`·`pullback` 근거(레이어 이동): ref-33@44, ref-08@346.0(timing-easing.md §2). 목록 밖에서 자주 쓰는 리터럴: ref-34형 풀백 `[0.3,0.7,0.3,0.9]`(정점 9 %, ref-34@176.33), 펀치 `[0.5,0,0.35,1]`(정점 42 %), 상태 모프 `[0.9,0.01,0.06,1]`.

### 5.1 카메라 라이브러리 (`camlib.LIB`)
규칙: 카메라 곡선은 이 이름만 쓴다(기본 `"auto"`가 골라 준다). 역할(role)은 위치로 정해진다: 샷 첫 프레임에서 시작 = enter, 컷(f1 − 1)까지 가면 exit, 나머지 mid.

| 이름 | 역할 | 가족 | bezier | dur(f60) | 자동 dur | 쓰임 |
|---|---|---|---|---|---|---|
| `hit` | enter | DECAY | [0.12,0.27,0.27,1.0] | 10–20 | 12–18 | 모멘텀 컷 뒤 짧은 입장 |
| `settle` | enter | DECAY | [0.12,0.46,0.26,1.0] | 26–46 | 29–42 | 속도를 갖고 들어와 floor로 줄어듦 |
| `lead-in` | enter | FRONT | [0.32,0.23,0.27,1.0] | 10–50 | 18–35 | 조용한 컷 뒤, 정점보다 느리게 시작 |
| `glide-in` | enter | FRONT | [0.26,0.1,0.29,1.0] | 60–107 | 64–91 | 긴 오프닝 리빌 |
| `lead` | mid | FRONT | [0.22,0.0,0.23,1.0] | 10–50 | 16–35 | 새 요소로 밀기·팬, lock 뒤 출발 |
| `glide` | mid | FRONT | [0.21,0.0,0.27,1.0] | 60–107 | 64–91 | 빌드 아래 긴 설명 push |
| `travel` | mid | S-MID | [0.46,0.0,0.4,1.0] | 12–37 | 17–32 | 점에서 점으로, 다음 카드·단어로 홉 |
| `travel-long` | mid | S-MID | [0.52,0.0,0.34,1.0] | 42–85 | 44–68 | 긴 이동, 섹션 사이 틸트 |
| `brake` | mid | S-LATE | [0.64,0.0,0.55,1.0] | 10–49 | 18–40 | 쌓이다 목표에서 늦게 멈춤 |
| `cruise` | mid | GLIDE | [0.64,0.0,0.83,1.0] | 8–54 | 16–41 | 거의 일정한 follow·스크롤(floor ≥ 0.5배 필요) |
| `whip` | mid | S-MID | [0.45,0.0,0.56,1.0] | 12–30 | 14–28 | 샷 안 휩 홉(`whip_blur`와). v2 `whip` 곡선은 `whip-legacy`(은퇴) |
| `launch` | exit | ACCEL | [0.84,0.0,0.91,0.71] | 20–30 | 20–30 | 컷으로 가속, 캡 180 %W/s |
| `creep` | floor | GLIDE | [0.4,0.51,0.46,0.65] | 13–1000 | 13–57 | 샷마다 floor(감속 크리프) |
| `pan` | mid | S-MID | [0.36,0.0,0.22,1.0] | 45–80 | 45–80 | **버전 5 기본**: 다음 요소로 팬, 밀기, 패널에서 카드로. 꼬리 .25 이상 |
| `truck` | mid | S-MID | [0.42,0.0,0.2,1.0] | 55–80 | 55–80 | **버전 5 기본**: 화면 1/4 넘는 옆 이동 |
| `speed-out` | exit | ACCEL | [0.8,0.0,1.0,0.4] | 10–14 | 12 | `speed` 이음의 앞 절반. 컷에서 가장 빠르다 |
| `speed-in` | enter | DECAY | [0.1,0.9,0.2,1.0] | 20–36 | 28 | `speed` 이음의 뒤 절반 |
| `settle-stop` | lock | DECAY | [0.38,0.99,0.97,1.0] | 22–40 | 26–38 | 0.5 s 넘는 정지로 줄어듦(floor도 같은 프레임에 0) |
| `ramp-out` | lock | – | [0.33,0.66,0.67,1.0] | 18–60 | 18–24 | lock 앞 floor 내리기 |
| `ramp-in` | lock | – | [0.33,0.0,0.67,0.34] | 12–60 | 12–18 | lock 뒤 floor 올리기 |

- **버전 5의 `"auto"`는 이 표를 돌려 쓰지 않는다**: 중간 움직임 = `pan`, 화면 1/4 넘는 옆 이동 = `truck`, 샷 입장 = `settle` 36f, 퇴장 = `launch` 24f, `follow` = `cruise`. 같은 뜻의 움직임은 같은 곡선이 맞다. 버전 4·3은 아래 다양성 규칙으로 고른다.
- `carry`는 곡선이 아니라 exit 종류다: 마지막 움직임 방향을 0.9배로 컷까지(가족 GLIDE).
- 다른 이름(`out`, `out-soft`, `out-std`, `inout`, `inout-soft`, `in`, `overshoot*`, `anticipate`, `back-inout`, `pullback`, `exit-soft`, `linear`)도 그대로 돈다. 통계용 가족은 `camlib.OTHER_FAMILY`.
- 채널별 곡선: `"ease": {"x": "brake", "z": "glide", "*": "auto"}`. 채널 `x y z rot pitch yaw`, 묶음 `zoom pan orient`.
- 역할 바꾸기(자동 고침, WARN): enter 곡선을 샷 중간에 쓰면 쌍둥이(settle·hit·lead-in·settle-stop → `lead`, glide-in → `glide`, `cam enter-curve mid-shot`), 끝 속도가 남는 곡선이 컷 밖에서 끝나면 `brake`(`cam exit-curve not at cut`). `"fix": false`로 끈다. GLIDE 가족은 빠진다.
- 근거: `pan`·`truck`·`speed-*` 밖의 dur·pick은 레퍼런스 p10–p90이다.

## 6. rig (null)
### 6.1 세 종류
| 종류 | 만드는 법 | 키 시간 | parent 기본 |
|---|---|---|---|
| 플랜 rig | 최상위 `rigs` | 절대 | 없음 |
| 샷 rig `shot:<id>` | 샷의 `rig`, `"on": "rig"` 매크로 | 샷 기준 | 없음 |
| 샷 로컬 rig | 샷 `rigs` | 샷 기준 | 그 샷의 rig(없으면 없음) |
| HUD rig | 샷 `rigs`에 `"parent": "@camera.front"` | 샷 기준 | "Screen overlays"(카메라 앞, 화면 고정). 멤버는 화면 레이어 |

- 레이어 `rig` 값: 이름(샷 로컬 먼저, 다음 플랜 rig), `"shot"`, `"none"`(아무 rig에도 안 붙음). rig가 없는 레이어도 월드에 있으므로 카메라가 움직이면 화면에서의 자리가 바뀐다(레이어는 서 있다). 화면에 고정하려면 `"screen": true`(§9.6). 없는 이름은 compile 에러.
- 샷 로컬 rig 이름은 내부에서 `<샷>/<이름>`이 된다. 그래서 같은 이름(`card`)을 여러 샷에 써도 된다. 템플릿을 이어 붙일 때 고칠 것이 없다.

### 6.2 rig 필드
| 필드 | 단위 | 기본 | 뜻 |
|---|---|---|---|
| `pos` | 화면 px | [0,0] | null 원점 = 회전·기울기·zoom 중심. 자식 `pos`는 이 값을 빼서 넣는다 |
| `tilt` | [pitch, yaw] 도 | [0,0] | 쉬는 3D 기울기. 자식이 한 판처럼 같이 돈다(렌더 확인) |
| `zoom`, `rot`, `z` | 배수, 도, 눈 거리 비율 | 1, 0, 0 | 쉬는 자세. 1·0·0으로 두고 키로 움직인다(아니면 자식 `pos`가 화면 px와 어긋난다) |
| `parent` | rig 이름 \| `"shot"` \| `"none"` \| `"@camera.front"` | §6.1 | 부모 null. 자식 rig의 `pos`도 화면 절대 px로 적는다. 부모에 `by` 사슬이 있으면(호, 겹친 `by`, press) 자식 rig는 멤버처럼 가장 깊은 단에 붙는다(플랜·샷 rig 모두, `camera_parent`도) |
| `keys` | `[{t, dur, from, to, by, ease, spring, antic, arc, press}]` | 버전 4·5: dur auto, ease `move`. v3: dur **0.5 s**, ease `beat` | 움직임 |
| `label` | 문자열 | 키 이름 | 에디터 null 이름 "S{n} · 라벨"(체인 단계는 "· 2"). 컴포넌트 이름 = AstraCut 그룹 이름 |
| `group` | bool | 라벨 + 멤버 2개 이상인 샷 로컬 rig면 true | `structure: "groups"`에서 이 컴포넌트를 AstraCut 그룹(복합 클립)으로 만든다. false = 그룹 없이 null만, true = 라벨 없는 rig·플랜 rig도 그룹(§6.4) |
| `in` | 레이어 `in`과 같다 | 없음 | 리그 등장: `rise`·`drop`·`left`·`right` → dx/dy, `pop`·`grow` → zoom 0.92(버전 4: 0.6) / 0.05에서. `spring`·`antic`·dur auto 가능. `from`이 든 리그 키로 컴파일된다 |
| `fade_members` | `"stagger"` \| `"none"` | `in`이 있으면 `"stagger"` | 자기 `in`이 없는 멤버마다 `{"p": "fade", "t": in.t + i·step}` 선형 12f, step 0(버전 4: 6f, step 2f. `follow.step`이 있으면 그것) |
| `follow` | `{"lag": "2f", "step": "1f", "drag": 0.08, "settle": 0.05, "zeta": 0.45}` \| true | 없음 | 리그 이동 구간(t0 → t1, Δ)마다 멤버 i에 보조 키: t0 0(`move`) → t0 + 0.35·d −drag·Δ → t1 + lag_i +settle·Δ(`spring-leg`) → + h_f 0. lag_i = lag + i·step, h_f = clamp(0.5·d, 4f, 10f). 글자 멤버는 drag 절반, settle 0. 멤버 자기 구간과 겹치는 채널은 건너뜀(INFO) |
| `mods`, `vfx` | `[항목]` | 없음 | 그룹 안의 모드(§14.5), 그룹 클립의 모드 효과(§14.4). 있으면 rig가 AstraCut 그룹이 된다 |
| `role`, `motif`, `bleed`, `playful` | | 없음 | §2.1. rig에 적은 `role`은 멤버가 물려받는다 |

rig 키 값(`from`·`to` 모두 **쉬는 자세 기준**, 누적 아님):

| 키 | 단위 | 부호 |
|---|---|---|
| `dx`, `dy` | px | +x 오른쪽, +y 아래 |
| `x`, `y` | 화면 절반(1920에서 x 0.1 = 96 px) | 같음 |
| `zoom` | 쉬는 zoom의 배수 | |
| `z` | 밀기 비율 p, 배율 1/(1−p) | + = 앞으로(0.2 → ×1.25). focal과 무관하게 같은 배율(plan.py가 null z = F·p로 넣는다, 코드) |
| `pitch`, `yaw` | 도 | 자식 판이 한 덩어리로 기운다(렌더 확인) |
| `rot` | 도 | + = 시계 |

- `from`만: from → 쉬는 자세. `to`만: 현재 → 쉬는+to. 둘 다: 쉬는+from → 쉬는+to.
- 연속 이동은 누적값을 적는다: 첫 키 `{"dy": -88}`, 둘째 키 `{"dy": -228}`(chat-bubbles).
- **`by` 키**(더하는 델타)는 `to` 옆에 쓴다. 겹치는 `by` 구간은 자식 null 사슬 `<rig>·2`, `·3`…(최대 4단, 각 단 pos 0이라 이동은 더해지고 zoom·회전은 피벗을 나눈다)에 나눠 실리고 멤버는 가장 깊은 단에 붙는다.
- 한 rig의 `to` 구간이 겹치면 compile 에러(`rig X: a move starts at fN before the previous move ends`, 메시지가 `by`를 권한다). 겹치는 움직임은 `by`나 부모·자식 rig로 나눈다. 예: 바깥 rig = 스크롤 이동, 자식 rig = 기울기 펴기. 카메라 움직임은 rig가 아니라 `camera`·매크로에 둔다.
- null 위에서 움직이는 레이어는 `lens.shutter`로 모션 블러가 걸린다. 클립 자체 키 움직임은 블러가 없다(§11).

### 6.3 샷 매크로 (`enter` / `exit`, 카메라)
`{"type": 종류, "dur": 길이, "ease": 곡선, "amount": 배수, "on": "camera" | "rig"}`. 기본 `"on": "camera"` = 카메라에 더하는 움직임(§9.3)이다. 배경을 포함한 화면 전체가 같이 움직이고 레이어 깊이에 따라 시차가 난다. 값은 카메라 단위(x/y 화면 절반, x + → 내용이 왼쪽, z = 밀기 비율)다.

| `type` | `enter` 시작 오프셋 → 0 | `exit` 0 → 끝 오프셋(캡 전) |
|---|---|---|
| `push` | z −0.20(×0.83에서 착지) | z +0.40(×1.67). `ratio`·`to`·`z`·`fill`도 받는다 |
| `pull` | z +0.15(×1.18에서) | z −0.25(×0.8) |
| `whip-left` | x −0.45(내용이 오른쪽에서 왼쪽으로 들어옴) | x +0.9(내용이 왼쪽으로 나감) |
| `whip-right` | x +0.45 | x −0.9 |
| `whip-up` | y −0.45(내용이 아래에서 위로) | y +0.8 |
| `whip-down` | y +0.45 | y −0.8 |
| `spin` | rot −10°, z −0.15 | rot +10°, z +0.2 |
| `carry` | – | 오프셋 없음: 마지막 움직임 방향을 0.9배 속도로 컷까지 |
| `speed` | 최고 속도에서 출발해 28f(20–36f) 동안 느려져 선다 | 12f(10–14f) 동안 빨라져 컷에서 가장 빠르다. 캡 없음 |

- **`speed` 이음(기본으로 쓰는 카메라 컷).** 뒤 샷에 `"join": {"carry": "speed", "dir": "left"}`만 적으면 두 매크로가 생긴다. 따로 쓰면 앞 샷 `"exit": {"type": "speed", "dir": "left"}`, 뒤 샷 `"enter": {"type": "speed", "dir": "left"}`. `dir` = 내용이 가는 쪽(left right up down in out), `peak` = 컷 양쪽 모서리 속도(기본 240 %W/s). 컷 양쪽이 같은 속도로 보이게 거리를 계산한다. C-5·C-6·C-7은 이 컷에 적용하지 않는다(INFO). B5는 60 %W/s 이상과 컷 뒤 3f의 움직임을 본다.
- 곡선 `"ease": "auto"`(`SHOT_ENTER_EASE` / `SHOT_EXIT_EASE`): enter는 라이브러리 enter 곡선(§5.1), exit는 `launch`가 먼저다. `dur` 생략 = 그 곡선의 자동 dur 범위 안 해시값(§9.3). `amount`는 오프셋을 곱한다.
- 같은 `type`을 A의 `exit`와 B의 `enter`에 쓰면 방향이 이어진다(모멘텀 컷). exit는 샷 마지막 프레임에 끝나고 다음 샷 첫 프레임에서 카메라 오프셋이 끊긴다(§9.5).

**퇴장 캡** — 규칙: 샷 끝 6f(`CAP_FRAMES`)의 화면 모서리 속도 최대 ≤ `cap`.

| 값 | 기본 | 넘으면 |
|---|---|---|
| `cap` | `"180%W/s"`(`EXIT_CAP`) | 진폭을 이분법으로 줄인다(길이·곡선은 그대로). INFO `SHOT: exit capped A -> B %W/s over the last 6 f (cap C): exit launch amplitude xK` |
| 휩 컷 1회 | ≤ 400(`WHIP_CAP`), `look.whip_blur`가 있을 때 영상당 한 번 | 그 밖의 180 초과는 WARN `cam exit cap` + 180으로 자름 |
| C-5 샷 끝 6f 최대 | ≤ 180(휩 하나 ≤ 400) | FAIL `cam exit hot` |
| C-6 퇴장 정점 / 입장·중간 정점 | ≤ 1.6 | WARN `cam exit/enter` |
| C-7 컷 들어오는 속도 / 나가는 속도 | ≥ 0.8(나가는 쪽 ≥ 10 %W/s일 때) | WARN `cam cut drop` |

- 캡이 걸린 퇴장은 진폭만 줄어 덜 간다. 더 가고 싶으면 퇴장 앞 `lead`/`brake` push로 거리를 벌고 퇴장은 캡에 맡긴다.
- 근거(렌더): demo-chain의 컷 dash → toast는 `speed` left다: 컷 양쪽 프레임의 속도가 같고, 28f 뒤에 선다.
- 빠른 퇴장은 움직이는 그룹이 2개 이하일 때만(C-14).
- 퇴장이 없으면 멈춘 채로 또는 floor 위에서 컷한다(템플릿 전부). 이어 붙일 때 `join`을 적는다(demo-chain).
- 카메라 매크로는 **배경까지** 움직인다. 월드 배경은 덮을 만큼 자동으로 커지고(§9.7), 그것이 카메라가 가는 것을 보여 준다. 카메라가 거의 안 갈 때만 배경판에 `"screen": true`를 쓴다.
- 매크로와 카메라 키·프리셋·floor는 더해진다(§9.3). floor는 매크로 아래에서도 계속 돈다(lock에서만 ramp로 0). 같은 구간의 `push`는 매크로 끝 자세를 기준으로 목표를 푼다.
- 매크로 구간(그리고 `whip`)은 여백 검사(§12)에서 빠진다. 빠르게 지나가는 프레임이라서다.

`"on": "rig"`(또는 `lens.layer_camera` false) = 예전 샷 rig 매크로. 샷 rig `shot:<id>`가 생기고 그 rig에 붙은 레이어만 움직인다(배경 `"rig": "none"`은 안 움직임). 값은 rig 자세 단위(코드 `RIG_ENTER`·`RIG_EXIT`):

| `type` | enter 시작 자세 | enter `dur` | exit 끝 자세 | exit `dur` |
|---|---|---|---|---|
| `push` | zoom ×0.82 | 24f | ×1.35 | 18f |
| `pull` | ×1.25 | 24f | ×0.8 | 20f |
| `whip-left` / `whip-right` | x +0.6 / −0.6 | 30f | x −0.6 / +0.6 | 24f |
| `whip-up` / `whip-down` | y +0.6 / −0.6 | 24f | y −0.6 / +0.6 | 14f |
| `spin` | rot +10°, ×0.85 | 24f | rot −10°, ×1.2 | 18f |

곡선은 enter `out`, exit `in-strong`(v2 그대로, rig 전용). 새 플랜은 카메라 매크로(위)를 쓴다.

### 6.4 구조 (`structure`, 컴포넌트 = AstraCut 그룹)
작가 규칙: 시각 단위(카드, 칩 줄, 트럭, 터미널, 진행 바, 타이틀) 하나 = 샷 로컬 rig 하나(`label`, `pos` = 피벗, parent `shot` 또는 HUD는 `"@camera.front"`). 멤버는 `"rig": "<이름>"`(pos는 화면 px 그대로, 원점은 plan.py가 뺀다). 주 움직임은 rig에(셔터 블러를 받는다), 자식은 `follow`·squash·보조 키만. 레시피는 [principles.md](principles.md) §3.

**컴포넌트 = AstraCut 그룹(복합 클립, ⌘G와 같은 기능).** AstraCut에서 "그룹"은 복합 클립 하나뿐이다(⌘G → `create_group`, CLI `group`). 타임라인에 그룹 클립 하나로 보이고, 열면 안에 멤버가 있고, `ungroup`으로 풀 수 있다. 예전 평면 그룹(클립·텍스트의 `group` 필드, 그룹 막대)은 없어진 기능이라 plan.py가 쓰지 않는다. 이미 있는 예전 평면 그룹은 `ungroup <그룹 id>`로 지운다.

`structure: "groups"`(기본)가 만드는 것(화면은 그대로):
- **null 나무** (에디터 "3D 널과 카메라" 창): 샷 루트 "S{n} · 샷 라벨" → 컴포넌트 "S{n} · rig 라벨" → 체인 단계 "… ·2". 카메라는 null이 아니라 Camera 줄의 키다. HUD rig는 "Screen overlays" 아래.
- **타임라인 이름** (`set /timeline_names`, 기존 값과 합침): 클립·텍스트마다 "S{n} · 컴포넌트 · 레이어 라벨", 효과는 "LOOK · 이름"·"S{n} · whip blur". 그룹 안에서도 이 이름이 그대로 보인다.
- **그룹** (`scripts/groups.py`, 실행의 맨 마지막 단계): 아래 단위마다 그룹 클립 하나, 이름 "S{n} · 라벨".
  - 라벨이 있고 멤버(레이어 + 안쪽 그룹)가 2개 이상인 샷 로컬 rig. rig `"group": false`면 빼고, `"group": true`면 라벨 없는 rig·플랜 rig도 넣는다.
  - HUD rig(`"parent": "@camera.front"`). 멤버는 저절로 화면 레이어가 된다(`"screen": false`면 compile 에러). rig 키는 화면 공간에서 그대로 움직인다.
  - split 텍스트(단어·글자·줄) 하나: "S{n} · 컴포넌트 · 원본 · 단어 k", 카운터 하나: "S{n} · 라벨 · 카운터 k". rise-blur 마스크도 같이 들어간다.
  - 컴포넌트 안의 컴포넌트(자식 rig, 그 안의 split·카운터)는 **중첩 그룹**: 안쪽을 먼저 만들고, 바깥 그룹이 안쪽 그룹 클립을 멤버로 받는다. 단 렌즈 `shutter`가 켜져 있고 안쪽 rig(또는 경계 안쪽 null)가 움직이면 중첩하지 않고 따로 최상위 그룹으로 둔다(그룹 타임라인에는 셔터가 없어서 그 움직임이 블러를 잃는다, INFO `stays a top-level group (its null moves …)`). 멤버 z가 0이 아닌 안쪽 split·카운터도 최상위 그룹이 된다(아래 정렬 깊이).

**안에 들어가는 것 / 그룹 클립에 남는 것**
- 그룹 안(그룹 자신의 타임라인): 멤버 클립·텍스트, 자기 키(등장, `follow`, squash, 보조 키)와 2D 자세 그대로. 바깥 경계 안쪽에 있는 2D null(자식 rig, 안쪽 그룹이 붙는 null)은 부모를 경계에서 끊은 복사본이 안에 남는다. 카메라·샷 루트·랙은 안에 넣지 않는다(안과 밖에서 두 번 걸리기 때문).
- 그룹 클립: 컴포넌트의 null(가장 깊은 체인 단계)에 붙는다. 주 움직임, 피벗, z, 기울기는 모두 바깥 null 사슬에 그대로 있어서 그룹이 통째로 3D로 움직인다. 클립 자세는 기본값(위치 0, 배율 1, 키 없음) 그대로 둔다.
- 3D 메모: 그룹 안은 평면이다(layer_camera 꺼짐). 깊이와 기울기는 그룹 클립(그 null)에 있다. 멤버 자기 `z`(≠ 0, 키 포함)는 안에 "S{n} · 라벨 · 깊이 +0.05" null(프레임마다 키)이 생겨 시차를 정확히 맞춘다. 멤버 자기 `tilt`는 2D 자세라 그대로 맞는다.
- **그리기 순서.** 그룹은 바깥에서 레이어 하나로, 그룹 클립의 깊이 하나에서 정렬된다. 그래서:
  - 정렬 깊이: 멤버가 모두 rig null에 바로 붙은 최상위 그룹(split·카운터·평면 rig)에서 멤버 `z`가 0이 아니면, 그룹 클립을 "S{n} · 라벨 · 정렬" null(rig null의 자식, 프레임마다 키: z = zs/4.5, zoom = 1 − zs/4.5 = z zs 레이어와 같은 평면)에 붙인다. zs = 그 프레임에 보이는 멤버 중 가장 뒤 z. 그래서 z 0.015 카운터가 z 0 카드 판 위에 그대로 그려진다(z 0에서 정렬하면 판 밑으로 숨는다). 이때 멤버는 모두 깊이 null을 받는다.
  - 같은 깊이: 트랙 순서가 정한다(tracks[0]이 맨 위, 같은 깊이의 텍스트는 클립 뒤). create_group은 그룹 클립을 맨 위 멤버 트랙이나 처음 빈 비디오 트랙(흔히 맨 아래 "Video 1")에 둔다. plan.py는 "nulls"에서 멤버가 그 레이어 위였는지 아래였는지 보고, 그룹을 만든 직후 그룹 클립을 새 "Groups" 트랙으로 옮겨 같은 순서를 만든다(실행 로그 `group clip moved to its own track`). 텍스트만 든 그룹(split·카운터)은 맨 위 트랙으로 간다(텍스트는 원래 모든 클립 뒤에 그려졌고, 배경 트랙 위에 낮춘 효과(유리 backdrop Blur)도 닿지 않았다). 안쪽 그룹은 바깥 그룹을 만들기 전에 옮긴다(바깥 그룹 타임라인이 그 트랙 순서를 복사한다).
  - 맞출 수 없는 경우는 WARN: `group …: X now draws above/below the whole group where it overlaps …`(다른 깊이의 바깥 레이어가 멤버 깊이 사이에 있거나, 같은 깊이의 바깥 텍스트가 멤버 아래였을 때), `… sits between its members in the draw order at the same depth`, `… draws above/below … inside the group`(경계 안 null에 붙은 멤버: 안에서는 z 0, 바깥에서는 기운 판 위 원점 깊이).
- 이름 세 곳: `/timeline_names/<그룹 id>`, 에셋 이름, 그룹 타임라인 이름. 에셋 길이는 클립 길이에 맞춘다(`ungroup`이 거절하지 않게). 그룹 타임라인의 빈 트랙·안 쓰는 에셋은 지운다. 중첩 뒤 남는 안쪽 소스도 지운다.

**그룹 밖에 남기는 것(정확하지 않게 되므로, INFO `group …: … stays outside on its null (이유)`)**: `blur_motion` 레이어(그룹 타임라인에는 셔터가 없다), 경계 안쪽 null 사슬에 z·기울기가 있는 레이어, 렌즈 `shutter`가 켜졌을 때 경계 안쪽 null이 움직이는 레이어(같은 이유), 그룹 캔버스(W×H) 밖으로 나가는 레이어(그룹은 자기 래스터에 그려져서 잘린다), 경계를 넘는 트랙 매트, 유리 backdrop(pen_clip) 대상. 안쪽 rig 사슬에 z·기울기가 있거나 내용이 바깥 캔버스를 넘으면 중첩하지 않고 따로 최상위 그룹으로 둔다(INFO). 남은 레이어는 원래 null에 붙어 있으므로 화면은 같다.

**실행 순서**: 그룹은 모든 add·set·키·`@ptr` 명령과 /motion 뒤에 만든다(멤버가 `/compounds/N/contents`로 옮겨 가서 그 뒤의 포인터는 그 안에서 찾는다). `run --mcp`(GUI)와 `--headless` 모두 같은 단계: `group` → 그룹 클립·소스 읽기 → 그룹 타임라인 `/motion`, (정렬 null `/motion/nulls/<id>`), `/motion/parents/<그룹>`, 에셋 길이, 이름, 정리 set → 필요하면 그룹 클립을 새 "Groups" 트랙으로(`/tracks`). 만든 그룹 클립 id는 실행 로그(`groups: N AstraCut group(s)`)에 나온다.

**검증(렌더 없음)**: `groups.simulate`가 motion.rs world/view/plane을 옮긴 계산으로 "groups"와 "nulls"의 멤버 모서리를 매 프레임 비교한다(테스트 기준 ≤ 1e-6 px, 그룹 안 그리기 순서 뒤집힘 0: 같은 깊이는 작성 순서, 텍스트는 클립 뒤). 그룹과 바깥 레이어 사이 순서는 compile의 `order_checks`가 본다(위 WARN). 같은 플랜을 headless로 두 번("groups"·"nulls", 같은 파일 이름: 카메라 길이 자동 선택이 플랜 파일 이름으로 정해진다) 만들어 프로젝트 파일끼리 비교해도 키 시각 반올림(1e-4 px 아래)만 남는다.

**한계(그룹이라서 생기는 것)**: 그룹은 W×H 래스터로 그린 뒤 변형되므로 카메라를 크게 밀면 그룹 안이 조금 부드러워진다. 셔터 블러는 그룹 클립 전체에 한 번 걸린다(그룹 null 사슬과 카메라의 움직임). 깊이 null이 맞추는 멤버별 시차 차이(카메라 이동 중 z가 다른 멤버끼리의 작은 상대 움직임)에는 블러가 없다. 멤버별 블러·DOF는 그룹 픽셀 안에서 걸린 뒤 함께 커진다(공통 DOF는 그룹 쪽이 낫다). `ungroup` 하면 멤버가 같은 이름·부모로 돌아온다. 깊이 null을 받은 멤버는 그 null 아래로 돌아오는데, 그 null을 지우면(멤버가 바깥 null로 다시 붙는다) 정확해진다.

`structure: "nulls"`: 위에서 그룹만 뺀 것(null 나무와 이름). `structure: false`: 예전 구조(P-STRUCT INFO).

## 7. stagger
`{"ids": [레이어 id…], "t": 첫 시작, "step": "4f" | ["4f","5f","6f"], "shape": "even", "p": 프리셋}`
- `shape`(버전 5·3 기본 `even`, 버전 4 `jitter`): 물결 안 간격은 고르거나 점점 늘어난다. 불규칙한 것은 물결의 크기와 물결 사이 쉼이다. `jitter` = step × 배수 순서(id crc32로 돌림, 오차 확산 반올림, 1f 간격 없음, 간격 CV ≥ 0.2가 되게 큰 간격을 늘림), `decel` = step·0.85^i(≥ 2f), `accel` = decel 거꾸로, `even` = 등간격. `step`이 목록이면 목록이 이긴다. split `step`·assemble 레인에도 같은 `shape`.
- i번째 레이어의 `in.t` = t + step 누적합. step이 목록이면 간격을 순서대로 돌려 쓴다.
- `p`는 그 레이어 `in`에 `p`가 없을 때만 채운다. ids에 없는 id가 있으면 compile 에러.
- 목록 순서가 등장 순서다. 화면에서 읽는 순서로 적는다.
- split 단어(`title.0`…)도 ids로 쓸 수 있다.

## 8. z 보정과 그리기 순서
- 보정 배율 c = F/(F − z/4.5), F = focal_mm/72. plan.py는 크기(png scale, text font_size)와 위치를 c로 나눠 넣어 쉬는 화면 크기·위치를 `pos`·`w`·`size` 그대로 맞춘다(코드). 카메라가 움직일 때만 z에 따라 다르게 반응한다(depth-camera.md §2).
- 사라지는 깊이: 카메라를 p만큼 밀었을 때 z/4.5 ≥ F·(1−p)(눈을 지남). check는 프레임마다 레이어가 눈 앞 5 % 안으로 들어오는지 보고 `passes the eye / vanishes` WARN을 낸다(§12). 예: F 0.694(50 mm), exit push p 0.4면 z ≥ 1.87은 컷 직전에 사라진다.
- z가 하나라도 다르면 AstraCut은 깊이 순으로 그린다(큰 z가 위). 모두 같으면 트랙 순서(목록 뒤 = 위). 앞에 보여야 하는 작은 부품은 z를 0.01–0.02 올린다(badge 0.27 over card 0.25). check 표는 z를 소수 두 자리로 찍으므로(`z+0.25`, `z+0.27`) 0.01–0.02 차이의 순서도 표에서 확인된다.
- 깊이 순서는 픽셀마다가 아니라 레이어마다 한 값이다: 레이어 원점(자기 x·y·기울기는 빼고, rig 사슬 + 자기 z)의 눈 깊이(AstraCut motion.rs `depth`). 같은 rig의 레이어끼리는 z 순서 그대로지만, 다른 rig에 있으면 기운 판이나 rig 이동 때문에 뒤집힐 수 있다. check는 화면에서 겹치는 월드 레이어 쌍마다 겹친 곳에서 더 가까운 판(같으면 목록 뒤)이 위인지 보고, 아니면 `X should cover Y … AstraCut draws it behind` WARN을 낸다(§12). 렌더 확인: chat-bubbles 헤더(rig `panel`, z 0.05)가 스크롤한 rig `stack`의 말풍선(z 0.03) 아래로 그려졌고(v4·v5 @1.75 s), 헤더 z 0.08에서 경고가 사라지고 헤더가 말풍선을 덮었다(v6).
- 판 뒤에서 나오게 하려면(가림): 뒤쪽 레이어 z를 살짝 낮춘다(logo-endcard: 글자 z −0.05가 타일 뒤에서 미끄러져 나옴).

## 9. camera · lens
### 9.1 구조: 카메라 하나
- compile은 카메라를 `/camera`의 키로 쓴다: `x` `y` `z` `pitch` `yaw` `rotation` `zoom`과 키마다 곡선 하나. 편집기 타임라인의 Camera 줄, 인스펙터, 3D 보기의 길에 그대로 보인다. 도는 순서는 yaw → pitch → rot이다(코드, AstraCut camera.rs). 카메라가 안 움직이면 키 없이 자세만 쓴다.
- 프레임마다 풀어야 하는 이동(`floor`, `push`, `follow`)은 화면에서 0.1 px 넘게 달라지지 않는 만큼만 키를 남긴다. 200f짜리 바닥이 키 15개쯤이 된다.
- null은 **화면 고정 레이어가 있을 때만** 생긴다: "Follows the camera"(x, y, yaw) → "· tilt"(pitch, rot. 둘 다 쓸 때만) → "· distance"(z). 카메라와 같은 키를 받아 따라갈 뿐이고, 카메라가 거기에 매달려 있지 않다. 카메라를 손으로 고치면 이 null도 같이 고친다.
- `lens.layer_camera` false면 `/camera` 키는 평면 확대·이동으로만 쓰이고, 매크로는 샷 rig로 간다(§6.3).
- 플랜 `camera`: 목록, 또는 `{"keys": [항목], "drift": {drift 설정}, "parent": rig 이름}`. `drift`는 모든 샷 시작에 drift 항목을 넣은 것과 같다(샷이 자기 drift를 시작 프레임에 두면 그것이 이긴다). `parent`(= 최상위 `camera_parent`)는 카메라를 그 rig 위에 태운다.
- 샷 `camera`: 목록(샷 기준 시간).
- 항목 하나 = 원시 키(§9.2) 또는 프리셋 하나(`{"t": 시점, "push": {…}}`, §9.3). 한 항목에 프리셋 둘은 에러.

### 9.2 원시 키
`{"t", "zoom", "x", "y", "z", "pitch", "yaw", "rot", "ease", "cut"}`
- 빠진 값은 **직전 키 값을 물려받는다**(시간순). 첫 키와 `"cut": true` 키는 물려받지 않고 기본값(zoom 1, 나머지 0)에서 시작한다. 그래서 컷 키에는 그 샷이 쓰는 값만 적으면 된다.
- `ease`는 그 키에서 다음 키까지 구간의 곡선(시작 키에 적는다). 없으면 선형(크리프·드리프트에 맞음).
- 단위(depth-camera.md §1): x/y = 화면 절반, x + → 내용이 왼쪽, y + → 위로. z = 밀기 비율 p, z=0 판 배율 1/(1−p). rot + = 내용 반시계. pitch/yaw = `/camera`의 회전(two-node 궤도: yaw + → 먼 판 왼쪽, 가까운 판 오른쪽). `zoom` = `/camera` 2D 배율.
- 같은 프레임 키가 둘이면 뒤 키가 이긴다. 키는 프레임으로 정렬되고, 같은 프레임에서는 `cut` 키가 뒤에 온다. 그래서 앞 샷의 끝 키(t = `dur`)와 다음 샷의 cut 키가 같은 프레임이어도 앞 샷 끝 값은 컷 1f 전에 남고 컷 프레임은 cut 키 값이 된다(예: start 310f + dur 180f 끝 키 z 0.012, start 490f cut 키 z 0 → f489 z 0.012, f490 z 0). 확인은 `check`의 카메라 표 또는 `.cmds.json`의 `set /camera` 키.
- 원시 키는 절대 자세다. 샷 매크로·프리셋은 그 위에 더해진다(§9.3).

### 9.3 프리셋과 합성
| 프리셋 | 필드(기본) | 하는 일 |
|---|---|---|
| `floor` | `rate` `"3%W/s"`(`FLOOR_RATE`; 숫자·`%W/s` = 모서리 평균 속도, `%/f`·`%/s` = 줌), `dir` `"auto"` \| `"in"` \| `"out"` \| `[dx, dy]`(팬) \| `"none"`, `until`(샷 끝), `roll` | 샷 전체 크리프. 속도는 `creep` 곡선(감속, 평균 = rate). `auto` = enter의 줌 부호, 없으면 주 움직임, 없으면 in. 다음 floor 항목이 앞 것을 끝낸다 |
| `drift` | `rate` `"0.12%/f"`(`DRIFT_RATE`), `pan` [x, y], `roll`, `dir` | v2 이름. floor와 같은 크리프 모양·lock ramp. 줌 부호는 enter를 따른다(INFO `SHOT: drift zoom follows the enter move`, `"dir": "keep"`이면 적힌 대로) |
| `arrive` | `from` 오프셋 `{z: 0.2}`(x, y, z, rot, pitch, yaw), `ease` auto(→ `settle`, `hit`, `glide-in`, `lead-in`) | 오프셋에서 속도를 갖고 출발해 floor로 줄어든다. 샷 첫 프레임에 둔다(= enter) |
| `push` | `to` 레이어 id \| `[x, y(, z)]` px, `ratio` 1.25 \| `z` \| `fill`, `frame` [0.5, 0.5], `at`, `rot`·`pitch`·`yaw` 델타, `ease` auto(버전 5: `pan` 45–80f. 버전 4: mid → `travel`, `travel-long`, `glide`; exit → `launch`) | 목표가 화면 `frame` 지점에 오도록 x·y·z를 푼다. `to`가 assemble 히어로면 `ID.plate` |
| `punch` | `push`와 같음, `ratio` 1.2 | 짧은 펀치인 |
| `whip` | `dx` 0.6(화면 절반, `dy`·`x`·`y`·`z`·`rot`), `ease` `whip` | 샷 안 휩·홉 |
| `move` | `x`·`y`·`z`·`rot`·`pitch`·`yaw` 델타(`dx`·`dy`) | 상대 이동 |
| `orbit` | `yaw`·`pitch`·`rot`: `[a, b]` 또는 `b` | 궤도. 샷 중간에서 a가 현재와 1° 넘게 다르면 WARN(튐) |
| `dolly_zoom` | `z` 델타 0.3(또는 `[a, b]`), `keep`, `ease` `inout` | 달리 + `/camera` 2D zoom으로 `keep` 크기 유지 |
| `follow` | `layer`(필수), `until`(필수), `lag` `"4f"`, `strength` 1(0..1), `push` 1, `frame`, `at`, `ease` auto(→ `cruise`) | `lag` > 0 = 두 단 1차 지연(각 lag/2, 정지에서 출발, 꾸준한 움직임에서 약 lag 프레임 뒤). 프레이밍 변화 + 따라간 움직임 × `strength`만 **더한다**(floor·다른 움직임은 그대로). 처음과 끝 min(12, n/3)프레임에서 정지로부터 오르고 정지로 줄어든다(빨리 출발하는 `out-std` 커서도 C-1 점프 없음) |
| `lock` | `reason` `click`(36f) \| `read`(120f) \| `video` \| `endcard`(샷 끝까지), `dur`, `ramp` `"18f"` | 정지 구간. floor가 앞에서 max(18f, `ramp`) 동안 선형으로 0, 안에서 0, 뒤 12f에 다시 오른다. 0.7 s 정지 WARN에서 빠진다 |

**모든 프리셋 공통 옵션**(arrive/enter, push, punch, move, whip, orbit, dolly_zoom, follow, exit):

| 키 | 문법 | 기본 | 뜻 |
|---|---|---|---|
| `ease` | 이름 \| `[x1,y1,x2,y2]` \| `{"x": "brake", "z": "glide", "*": "auto"}` | `"auto"` | 채널 `x y z rot pitch yaw` 또는 묶음 `zoom pan orient`별 곡선 |
| `dur` | 시간 | 해시 | 버전 5: 생략 = 역할 띠(§5.1) 안에서 이동 크기로. 버전 4: 생략 = 곡선 자동 dur 범위 안 crc32(플랜 파일 이름, 샷 id, 항목 순번, 프리셋). 직전 움직임과 같지 않고, 한 프리셋이 같은 길이를 2번 넘게 쓰지 않는다. 플랜 이름을 바꾸면 바뀐다 |
| `desync` | `"auto"` \| `false` \| `{"rot": -6, "x": 8}` | `"auto"` | 채널별 끝 어긋남(프레임 수 또는 `"+8f"`) |
| `stage` | `{"x": "+30f"}` | – | 채널별 시작 늦춤 |
| `fix` | `false` | true | 역할 바꾸기(§5.1)를 끈다 |
| `keep_dir` | `true` | false | 줌 요요 고침을 끈다 |
| `cap` | `"180%W/s"` | 180 | exit만(§6.3) |

- **desync `"auto"`**: 의미 있는 채널 묶음이 2개 이상일 때만(≥ 1 %W이고 최대의 25 % 이상). 20f 미만은 동기. 20–80f: orient가 round(0.12·dur)(4–8f) 먼저 끝나고, 늦은 묶음이 round(0.15·dur)(6–12f) 늦게 끝나며 2f 늦게 시작한다(짝수 샷 = zoom, 홀수 = pan). 80f 이상 zoom + pan: 앞 묶음이 62.5 %에 끝나고 다른 묶음은 37.5 %에 시작한다. enter는 작은 묶음이 늦고 mid 쌍둥이를 쓴다. exit는 시작만 2–4f 늦다.
- **auto 고르기, 버전 4·3**(`camlib.choose`. 버전 5는 §5.1): 프리셋 선호(PREF) → 역할 메뉴(MENU) 순서로, 다양성 규칙을 안 깨는 첫 후보. 규칙: 한 이름 > 35 %(3개 이상), 최근 5개에 가족 < 3, 같은 프리셋의 직전 곡선 반복, 연속 같은 이름, 역할 가족 엔트로피 < 0.9 bit, enter DECAY > 60 %, launch 퇴장 > 40 % 샷·> 60 % 퇴장, DECAY enter + launch exit(bracket) > 40 % 샷. 조용한 컷(앞 끝 < 20 %W/s)이고 직전 입장이 DECAY면 `lead-in`이 먼저다. 뜨거운 컷(앞 끝 ≥ 30 %W/s, `camlib.HOT_CUT`) 뒤 진입은 DECAY(`settle`·`hit`)만 후보다(C-7). 적은 `dur`가 둘 다에 안 맞을 때만 전체 메뉴로 돌아간다.
- **줌 요요 고침**: enter의 줌 부호가 그 enter 끝 30f 안에 시작하는 다음 줌과 반대면 enter z 오프셋을 뒤집는다(WARN `cam yo-yo fixed SHOT`, `"keep_dir": true`로 끔).
- **합성 규칙**: 카메라(f) = 원시 키 + floor(f) + 움직임(bell)의 합. 줌 델타는 로그 배율 `lm`으로 더한다(z = 1 − (1 − z_lin)·exp(−lm)); `dolly_zoom`·`follow`는 선형 z. 절대 목표(`push`의 `to`/`z`, `orbit [a, b]`)는 그 샷에서 먼저 시작한 움직임이 끝난 자세를 기준으로 푼다.
- 공통: `t`는 샷 기준(플랜 `camera`의 항목은 절대 시간이고, t가 든 샷의 것이 된다). `frame` = 화면 비율 [가로, 세로], `at` = 레이어 상자 안 비율 지점(기본 중심, 커서는 화살표 끝).
- 샷의 움직임 오프셋은 그 샷 마지막 프레임에서 끝난다. 다음 샷 시작은 항상 컷이다(§9.5). 샷을 넘는 연속 움직임은 플랜 `camera`의 원시 키로 쓴다.
- 키 출력: 같은 곡선 하나가 덮는 구간은 키 하나로, 겹친 곡선 구간은 프레임마다 선형 키로 굽는다.
- `check`는 샷마다 움직임 목록(`== camera`)을 찍는다: 풀린 목표와 `[곡선 길이 역할, desync]`(§12.1).

예(dashboard-card 템플릿, 210f). 부품이 두 물결로 서고, 쉬고, 카메라가 한 번 가서 다시 쉰다:
```json
"camera": [
  {"t": 0, "cut": true},
  {"t": 0, "floor": {"rate": "1.5%W/s", "dir": "in"}},
  {"t": "118f", "push": {"to": "dash", "at": [0.42, 0.3], "ratio": 1.22, "frame": [0.5, 0.42]}}
]
```

### 9.4 lock과 floor 고르기
규칙: 카메라는 뜻이 있을 때 움직이고, 도착하면 쉰다. 쉬는 동안에는 완전히 멈춰도 되고 1.5–3 %W/s의 `floor`를 두어도 된다. 한 샷에 큰 움직임은 하나나 둘이다. 5 s가 넘는 샷은 셋까지 된다. 영상 전체에서 화면이 가는 거리는 [director.md](director.md) §1.2의 표를 따른다. 영상 내내 `floor`만 있으면 `quiet`이다.

| 상황 | 쓰는 것 | 수치 |
|---|---|---|
| 빌드(그룹 ≥ 3 동시) | 정지 또는 floor | 카메라 ≤ 15 %W/s(C-14 WARN > 15, FAIL > 30) |
| 다음 요소로 | `push`·`move`(곡선 `pan`), 큰 옆 이동은 `truck` | 45–80f. 움직이는 그룹 ≤ 2인 창 |
| 클릭 | `lock` `click` | 클릭 앞뒤 20f에 속도 정점 없음(B13) |
| 읽기 | `lock` `read` 또는 floor | 온전히 선 뒤 단어마다 12f, 적어도 30f(B2, B21) |
| 조용한 멈춤 | `lock` 또는 floor ≤ 2 %W/s | 6 s마다 36f 이상(B3) |
| 엔드카드 | `lock` `endcard` | 60f 안에 다 서고, 60f 이상, 읽을 줄이 있으면 84f 쉰다(B19) |
| 정지로 줄어들기 | `settle-stop` | floor도 같은 프레임에 0 |

- 전문가 영상의 카메라는 움직이는 시간이 28–82 %로 넓게 갈린다[M]. 그래서 CLEAR·LOCKED는 보고만 한다. 멈추지 않는 카메라만 문제로 본다(`motioncheck.py camera` `clear_max` 0.88, `holds_min` 0.10).
- 4.5–15 %W/s로 1 s 넘게 기는 카메라는 쉬지도 가지도 않는 것으로 보인다. 샷이 비어 보이면 floor를 올리지 말고 구도를 고친다.
- 카메라 움직임이 `inout`(`inout-soft`)으로 끝나고 바로 정지가 오면 check가 WARN을 낸다(끝 속도 0 → 죽은 정지). `settle-stop`을 쓰거나 floor가 받게 둔다.

### 9.5 컷
- 샷 시작 프레임 c와 원시 `cut` 키 프레임은 컷이다. 이전 화면의 마지막 키는 c−1 프레임 값, 새 화면은 (c−1)/fps + 0.0005 s(`CUT_EPS`)부터 c 값으로 시작한다(코드).
- AstraCut 셔터는 각 프레임에서 시간을 거꾸로 샘플한다(t − span·i/4, span = shutter/360/fps). 그래서 프레임 c는 새 화면만 보고(셔터 < 349°, 60 fps), c−1은 이전 움직임의 블러를 그대로 갖는다. 렌더 확인(shutter 180): 컷 프레임에 번짐 없이 예측 위치에 있고, 그 앞 프레임은 이전 화면의 모션 블러다.
- 곡선 구간이 컷에서 잘리면 곡선을 그 지점에서 나눠(de Casteljau) 같은 모양을 유지한다.

### 9.6 화면 고정 레이어(`screen`)
- `"screen": true` = 카메라를 따라가는 null의 자식이 되어 카메라가 움직여도 화면에 그대로 있다(그레인, 캡션). 그 null은 화면 고정 레이어가 있을 때만 생긴다. 단색 배경판에 쓰면 카메라가 가는 것이 안 보인다(C-19). 샷 rig에는 붙지 않고, `rig`를 따로 적으면 compile 에러다(HUD rig, 곧 `"parent": "@camera.front"`인 rig는 예외: 그 멤버는 저절로 화면 레이어이고 rig 자세가 화면 공간에서 걸린다, §6.4). 레이어 자신의 `in`/`keys`/`out`은 그대로 돈다.
- `"screen": "track"`(ui `cursor` 부품의 기본) = 화면에 붙인 채, 매 프레임 월드에서의 위치(커서는 쉬는 화살표 끝, 레이어 키·rig 포함)를 카메라로 투영한 곳에 놓는다. 그래서 push 중에도 **화면 크기가 그대로**다(커서는 카메라와 같이 커지지 않는다). 키는 0.25 px 허용으로 줄인다. 카메라가 클립 내내 정지이고 rig가 없으면 원래 키를 그대로 쓴다(2D 결과와 같음).
- `"screen": false` = 커서도 월드에 둔다(밀면 같이 커진다).
- 렌더 확인(960x540, ×1.5 push): 트래킹 커서는 매 프레임 보이고 높이 22–26 px(누름 크기 변화 포함)로 일정하다. 부모 없이 월드에 두면 37–41 px로 커졌다.
- 그리기 순서: layer_camera가 켜져 있으면 AstraCut은 카메라 깊이 순으로 그린다(model.rs `depth_order`). 카메라 깊이에 둔 화면 레이어는 밀면 월드 레이어 뒤로 가서 안 보였다(렌더 확인). 그래서 plan.py는 화면 레이어를 `@camera.front`(눈 쪽으로 당기고 그만큼 축소, 모든 월드 레이어 앞) 또는 배경이면 `@camera.back`(뒤로 밀고 확대)에 단다. 화면 크기·위치는 그대로다(코드). 앞에 둘 수 없을 만큼 가까운 월드 레이어가 있으면 WARN.

### 9.7 월드 배경 덮기
- 배경(`"bg": true`, ui `bg`)이 화면 고정이 아니면 check가 매 프레임 화면을 덮는지 본다. `scale`을 주지 않았으면 카메라 경로 전체에서 가장 나쁜 프레임에 필요한 배율 × 1.02를 자동으로 건다(INFO `auto scale xN`). `scale`을 줬는데 모자라면 WARN(필요 배율과 함께).
- 렌더 확인: 예측한 안 덮이는 프레임이 렌더와 60/60 프레임 일치(배경 z −3, scale 1.15, orbit).
- 큰 휩·exit가 있으면 배율이 커진다(예: 한 샷에 whip 0.3 + exit whip-left 0.9 + push ×1.5 → ×2.08). 무늬가 있는 배경이 커지면 선이 굵어진다. ui `bg`의 `w`·`h`를 카메라가 가는 만큼 크게 주고 `"scale": 1`을 적는다(예: `examples/signature-chain.py`의 `paper`). 이때 자동 배율은 꺼지고, 모자라면 WARN이 난다.

### 9.8 lens
`lens` (모두 `/motion`에 들어감):
| 필드 | 기본 | 뜻 |
|---|---|---|
| `layer_camera` | true | 레이어별 원근·시차. 끄면 카메라가 평면 그림 전체를 움직인다(§9.1) |
| `focal_mm` | **50** | 8..400. F = focal/72. 작을수록 깊이 과장. 50(F 0.694)이 기본, 궤도·기울기가 많은 샷은 35, 평면 설명 영상만 72(audit R5, 추론). |
| `one_node` | false | true = 제자리 팬(시차 없음) |
| `shutter` | 0 | 0..360°. 카메라·null 움직임 모션 블러. 180 권장(ref-33@520.5) |
| `wiggle`, `frequency` | 0, 1 | 손떨림(1920 기준 px, Hz). 레퍼런스는 지속 흔들림을 안 쓰고 박자 순간 흔들림만 쓴다(높음: ref-15@290.87, ref-04@87.32) |

- z, 궤도, focal에는 고정 상한이 없다. 대신 프레임마다 사라짐, 배경 덮임, 여백, 글자 크기를 본다(§12).

## 10. sfx
`{"t": 시점, "name": "whoosh", "align": "peak"|"onset"|"start", "len": 길이, "vol": 0..1}`
- `t`는 샷 기준. `align` 기본 `peak`: WAV 포락선 최대점이 `t`에 오도록 클립을 앞당긴다. `onset` = 최대의 10 %를 처음 넘는 점, `start` = 파일 시작.
- 타임라인 0 전에 시작해야 하면 0에서 시작하고 WARN(`needs to start … before 0`)을 낸다. 그 경우 `t`를 늦춘다.
- 이름은 역할(`whoosh`), 라이브러리 번호(`2632`), 파일 이름, 절대 경로 중 하나다. 역할은 [astracut-sfx](../../astracut-sfx/SKILL.md) 3절의 **내려받은 소리**로 이어진다. 받은 소리가 없는 역할은 합성음이 자리만 채우고 WARN(`synthetic stand-in`)이 난다. 플랜의 `sfxdir`에 같은 이름의 파일이 있으면 그것을 그대로 쓴다.
- 트랙 배정: 겹치지 않으면 기존 오디오 트랙을 재사용, 겹치면 `add-track audio`. 첫 트랙 = 새 프로젝트의 오디오 트랙.
- `len` = 앞에서부터 자르기. `vol`: 라이브러리 소리는 1 = −12 dBFS로 맞춘 크기(0.5 = −18, 0.25 = −24), 직접 준 파일은 클립 volume 그대로.

## 11. AstraCut이 못 하는 것과 대신 쓰는 것
| 레퍼런스가 하는 것 | AstraCut | 대신(확인된 것) |
|---|---|---|
| 클립 키 움직임의 모션 블러 | `shutter`는 카메라·null만, 5샘플 | 빠른 움직임은 rig에 싣거나 `blur_motion`(§3.9, 글자가 있으면 1920 기준 16 px/프레임 아래만). 또는 레이어 `"set": {"enhance/motion_blur": 0.2}`(0.1–0.3, 정적, 뒤로 끌리는 잔상, effects.md) |
| 휩의 매끈한 번짐 | 셔터 5샘플이 1920 기준 16 px/프레임(가는 글자) · 32 px/프레임(모든 가장자리) 위에서 겹쳐 보임 | `look.whip_blur`(§13, 렌더 확인) |
| 카메라 DOF·초점 이동 | 렌즈 DOF 없음 | `focus`·`rack`(§3.5, 렌더 확인). 텍스트는 vfx Blur가 무효라 빠진다 |
| 글자별 블러 인(Range Selector) | Mod `text-range-animator` | `anim` `{"range": …}` + `"blur": true`, 또는 `"anim": "rise-blur"`(§3.8, 렌더 확인). Default Mod 0.1.5 프로필에 기댄다 |
| 서리 유리(뒤 배경 블러) | GUI backdrop blur는 3D에서 어긋남 | `glass`(§3.6). 배경 평면만 흐려진다 |
| 색수차·8 fps 그레인·LUT | 내장 없음 | `look.ca`·`look.grain`·`look.lut`(§13, GLSL `/effects`) |
| 카드 높이가 자라는 컨테이너 | PNG는 크기 키만 | 행을 각자 유리 카드로 만들고 재배치(list-rows) 또는 shape `path_keys`(shapes-cards.md) |
| 숫자 카운터 | 텍스트에 값 키가 없음 | 모드 `studio.astracut.type/count`([mods.md](mods.md) §3.4, 텍스트 하나), 또는 `counter`(§3.8: 값마다 짧은 텍스트 조각) |
| 비대칭 스프링 감쇠(2 Hz) | 키당 곡선 하나 | `overshoot` 계열 한 번, 필요하면 키 2개(눌림 → `overshoot` 복귀) |

## 12. check가 내는 경고
규칙: FAIL은 0으로 만든다(`check --strict`면 종료 코드 1). WARN은 이유를 적고 남길 수 있다. INFO와 `report`는 판정이 아니다. 출력 순서: 샷 표 → `== camera` → `== motion budget` → `== camera checks` → `== density report` → P-* → INFO → WARN → FAIL → `== senior bar` → `N warning(s), M FAIL`. 이름과 숫자만 다른 줄은 하나로 묶고(`x7`, 다른 이름들), 많이 나온 줄이 먼저다. **스크립트는 결함과 버릇만 찾는다. 좋은지는 사람이 포스터를 보고 정한다**(§12.7 `review`).

### 12.0 시니어 바 (B1–B25, `scripts/seniorbar.py`)
`check`의 마지막 블록이다. 한 줄 = 찾은 것 하나이고, 줄마다 `->` 뒤에 고칠 것이 있다. 영상을 가르는 힘이 큰 것부터 쓴다: 메시지, 쉼, 이음, 속도 순서다. 키가 아니라 **컴파일된 움직임을 프레임마다 샘플한 값**을 본다. 그래서 스프링, 호, `follow`, 카메라도 같은 기준으로 잰다. 프레임은 60 fps 기준이다. 혼자: `python -X utf8 scripts/seniorbar.py PLAN.json [--json OUT]`.

| 코드 | 수준 | 기준 | 고칠 것 |
|---|---|---|---|
| B1 메시지 | FAIL | 샷마다 `message`. 등장하는 레이어마다 `role`. 등장 묶음(18f 넘게 떨어진 것) 3개까지, `ambient` 1개까지. `montage` 샷은 영상에 1개 | 문장을 쓴다. 역할이 없는 레이어는 지운다. 등장을 한 묶음으로 모으거나 다음 샷으로 보낸다 |
| B2 쉼 | FAIL | 메시지의 마지막 키에서 샷 끝까지 30f(0.5 s) 이상, 숫자·결과는 45f. 카운터는 퇴장 20f 전에 끝난다 | 일찍 시작하거나, 부품을 빼거나, 샷을 늘린다. 빠르게 하지 않는다 |
| B3 조용한 멈춤 | WARN | 6 s마다 36f(0.6 s) 이상: 2 px/f 넘는 것이 없고 움직이는 것은 하나까지. 이웃한 멈춤의 길이가 ±3f 안으로 같지 않다 | 빌드 하나를 일찍 끝내고 그대로 둔다 |
| B4 이음 | FAIL / WARN | 컷마다 `join.carry`(FAIL). 이유 없는 `plain`은 20 s에 1개, 같은 눈에 띄는 이음은 한 번(WARN) | §2.1 |
| B5 맞춘 상자 | FAIL / WARN | `shape`·`container`: 가운데 차이 1 %W까지(`place`는 5 %W), 크기 변화는 A 마지막 변화의 1–2.5배로 같은 방향, B는 컷 뒤 3f 안에 멈춰 있지 않다. `speed`: 컷 앞 60 %W/s 이상. 평균 밝기 차 25/255까지(WARN, 플랜에서 추정) | A가 다음 프레임에 가질 크기에서 B를 시작한다 |
| B6 속도 모양 | FAIL / WARN | 8 %W 이상 또는 크기 20 % 이상인 움직임과 카메라. 정점 ≥ 평균의 2.1배(1.3 미만 = 등속, FAIL), 꼬리(90 → 98 %) ≥ 길이의 .25(크기는 배율과 로그 배율 가운데 긴 쪽), 절반 지점 ≤ .40. `steep` = 정점이 평균의 3.2배를 넘는데 짧아서(길이 ÷ 정점 < 12f) 길의 대부분이 몇 프레임에 지나간다. 퇴장, 타자기, 루프, `mech`는 빠진다. 밀기는 절반 지점을 보지 않는다 | `enter-long`, `move-long`, 카메라 `pan`·`truck`. 키를 더하지 않고 프레임을 더 준다 |
| B7 길이 | INFO | §4.2의 역할 띠 | `dur`를 지운다. 일부러 짧거나 길면 둔다 |
| B8 넘침 | FAIL / WARN | 12 % 초과 FAIL. 글자·카메라 0, 화면 3 % 넘는 것 1.5 %, 작은 부품 4 %, `playful` 하나 | `spring`을 지우거나 `over`를 낮춘다 |
| B9 퇴장 | WARN | 사라지기 전 6f에 느려지지 않는다 | `leave` 또는 [0.6, 0, 0.9, 0.7]이고 길이 화면 밖에서 끝난다. x2가 1인 곡선은 마지막 1f에 뛴다. 남길 것이면 `carry: place` |
| B10 물결 | FAIL / WARN | 첫 UI 공개가 한 프레임에 다 시작 = FAIL. 2–3물결, 물결 안 간격 3–6f, 물결 사이 18–42f, 항목 길이 ≥ 간격의 3배, 읽는 방향 하나. 카드와 같은 리그에서 48f 안에 뒤따라 서는 레이어(달력의 일정)도 물결로 센다 | `assemble` 레인 2–3개(§3.10) |
| B11 이어 가기 | WARN | 한 물체의 두 움직임 사이에서 속도가 작은 쪽 정점의 15 % 아래로 떨어지지 않는다. 또는 18f 이상 쉰다 | 뒤 움직임을 30–50 % 겹친다 |
| B12 눈길 | WARN | 마지막에 움직인 것과 다음에 시작하는 것의 거리 15 %W까지. 선·커서·카메라가 이으면 빠진다 | 옆에서 시작하거나 `eye_from`·`eye_to`를 적는다 |
| B13 원인 | FAIL | 클릭 뒤 2f 안에 답한다. 커서는 클릭 전 5–14f 쉰다. 커서가 결과를 가리지 않는다. 클릭 앞뒤 20f에 카메라 정점이 없다. 자리표시는 12f까지 | 결과를 클릭 프레임에 시작한다 |
| B14 글 | FAIL / WARN | 메시지 글 대비 4.5:1(바탕의 가장 나쁜 색에 4.5 미만이면 WARN). 읽는 순서로 온다. 높이 2 % 미만 글자는 혼자 움직이지 않는다. 대문자 3.3 %H 미만 WARN | 글자나 바탕의 밝기를 바꾼다. 그림자로 고치지 않는다 |
| B15 여백 | WARN | 샷 끝에서 메시지가 화면 끝에서 5 % 안쪽 | 구도를 고치거나 `bleed` |
| B16 세계 | WARN | 밝고 어두운 바탕이 15 s에 1번까지 바뀐다. 바탕 색 계열 2개까지 | 한 바탕, 또는 `"world": "acts"` |
| B17 모티프 | WARN | `motif`가 3곳 이상에서 일한다 | 레이어·이음에 `motif`를 적거나 버린다 |
| B18 리듬 | FAIL / WARN | 샷 길이 변동 계수 .30 이상, 같은 길이 넷이 잇달지 않는다. 모두 같으면 FAIL. 가장 바쁜 샷이 가장 조용한 샷의 2배 이상 | 생각이 끝나는 곳에서 자른다. 조용한 샷에서 부품을 뺀다 |
| B19 엔드카드 | FAIL / WARN | 요소 3개까지(마크, 이름, 한 줄. 컷 뒤 20f 안에 사라지는 앞 샷의 잔상은 빼고 센다). 60f(1.0 s) 안에 다 선다. 60f 이상 쉰다(뒤에 검은 화면 60f가 있으면 36f). 84f(1.4 s)보다 짧으면 WARN: 마지막 줄을 읽기에 모자란다 | 칩·버튼·배지·루프를 지운다. 샷을 늘린다 |
| B20 예산 | WARN | 요소 곡선 4, 스프링 2, `antic` 2, 글자 단위 등장 1, 휩 1, 큰 소리는 샷마다 1 | 가장 많이 쓴 것으로 맞춘다 |
| B21 읽는 시간 | FAIL / WARN | 메시지 줄이 한 번은 온전히 보인다(FAIL). 온전히 선 뒤 단어마다 12f(0.2 s), 최소 30f(WARN) | 단어를 줄이거나 더 둔다 |
| B22 증명 | WARN | 샷 4개부터. 주장을 증명하는 샷을 `director.proof`(없으면 `rhythm`에서 `energy`가 가장 높은 샷)로 안다. 첫 샷과 엔드카드 사이의 어떤 샷도 그 샷보다 길면서 더 시끄럽지(시작 수나 소리 크기 합) 않다 | 다른 샷을 줄인다. 증명은 줄이지 않는다: 움직임 60–75f, 자기 카메라 움직임, 뒤에 조용한 10f |
| B23 에너지 | WARN | `signature` 영상(기본)에서 화면이 10 s에 90 %W보다 덜 가거나(카메라 + 화면의 4분의 1이 넘는 물체, 6 %W/s 아래는 세지 않는다), 모든 샷에 그림이 하나뿐이다(샷이 10 s에 셋을 넘으면 빼 준다). 6 s 아래 영상과 `montage`는 보지 않는다. `quiet`이면 꺼지고, `reason`이 없을 때만 WARN | 줄이 가장 오래 선 샷과 그 안에서 갈 곳을 말한다: 눌릴 것으로 들어간다, 세부에서 시작해 전체로 나온다, 앞 샷의 물체를 다음 바탕이나 주인공으로 만든다. **떠다니기를 넣거나 이동을 늘려서 고치지 않는다** |
| B24 사라짐 | WARN | `shape`·`container`·`leader` 컷에서, 넘긴 물체가 아닌데 앞 프레임에 보이던 것(화면의 0.15 % 이상)이 다음 프레임에 없다. 물체 뒤에 있던 것, 같은 리그로 이어지는 것, 빠르게 지나가던 것(32 px/f 이상)은 빠진다 | 컷 2f 전까지 10–14f에 내보낸다. 또는 뒤 샷에 같은 레이어를 `"in": {"p": "none"}`으로 두고 12f에 흐린다. 또는 넘기는 물체가 덮는다 |
| B25 빠른 작은 글 | WARN | 높이 6 %H 미만의 글이 16 px/f보다 빠르게 4f 이상 간다(1920 기준, 카메라 + 자기 이동). 셔터 5장이 획을 여러 벌로 그린다. `speed` 이음의 앞뒤 12f는 빠진다. 카메라 탓이면 `look.whip_blur`가 있을 때 빠진다 | 이동이 끝난 뒤 들이거나 앞서 내보낸다. 또는 이동을 (속도 ÷ 16)배 길게 한다. 읽지 않는 이동이면 `"look": {"whip_blur": true}` |
| `field` | WARN / INFO | 아무도 읽지 않는 필드 이름(§2.1), 없는 글꼴 이름(`Inter Bold` → `"font": "Inter", "bold": true`) | 철자를 고치거나 `note`로 |

- 근거: 전문가 영상과 첫 작품 영상을 같은 도구로 잰 값이다[M]. 많이 움직이는 쪽이 아니라 쉬고, 크게 읽히고, 이어지는 쪽이 전문가였다.
- 한 조각 템플릿(샷 1개)은 B4·B5·B16–B18을 거의 만나지 않는다. 이어 붙인 뒤 다시 본다.
- 한 샷 템플릿과 `quiet` 영상은 B23에 걸리지 않는다. B23–B25는 WARN만 낸다. 이유가 있으면 둔다.
- 어떤 줄도 "그냥 더 움직여라"라고 하지 않는다. FAIL 0은 시작일 뿐이다: §12.7의 `review`로 포스터와 이음을 사람이 본다.

### 12.0.1 그 밖의 경고

| 경고 | 수준 | 뜻 · 고칠 것 |
|---|---|---|
| `entrances Na and Nb are 1 frame apart` | WARN | 1f 차이는 떨림처럼 보인다. 2–6f 간격 또는 동시. 스테이지 합성·plate·`.travel` 복제와, `in`이 있는 rig의 멤버는 빼고 본다 |
| `SHOT: N entrances on one frame` | WARN | 한 프레임에 4개 이상 등장. stagger. assemble 부품과, `in`이 있는 rig의 멤버는 빼고 센다 |
| `shot is Nf` | INFO | 마지막이 아닌 샷이 180f 초과(티저 샷 평균 96–120f). 한 생각이 서고 쉬는 샷이면 괜찮다. 생각이 둘이면 나눈다. 샷 `long`에 이유를 적으면 꺼진다 |
| `end card is Nf` | WARN | 마지막 샷이 240f 초과. 레퍼런스 엔드카드는 100–230f |
| `X: passes the eye / vanishes fA-fB` | WARN | 카메라를 민 프레임에서 레이어가 눈 앞 5 % 안으로 들어오거나 지나간다(z/4.5 ≥ F(1−p), §8). 가까운 레이어 z를 4.5·F·(1−p 최대) 아래로, 또는 덜 민다 |
| `X: background does not cover the frame (needs scale xN …)` | WARN | 월드 배경이 카메라 경로 어딘가에서 화면을 다 덮지 못한다(§9.7). `scale`을 지워 자동 배율을 쓰거나 `w`·`h`를 키운다. `"screen": true`는 카메라가 거의 안 갈 때만 |
| `X: read text / end-card lockup reaches Npx past the Mpx safe margin` | WARN | `read`·`endcard` 레이어가 안전 여백(1920 기준 75 px, 폭에 비례) 밖으로 나간다. 불투명도 ≥ 0.9, 클립 앞뒤 6f, 그 레이어의 `in`/`out` 구간, enter/exit/whip 구간은 빼고 2프레임마다 본다. ui 부품은 `w`×`h` 상자로 잰다(그림자·글로우 여백은 뺀다) |
| `X: read text cap height N%H … < 3.5%H` | WARN | `read` 글자의 화면 대문자 높이(중앙값, `read` lock이 있으면 그 안에서)가 3.5 %H 미만. 키우거나 밀어 들어간다. 텍스트는 글꼴의 'H' 높이 ÷ 줄 상자 높이 × size(Inter 약 0.60·size, 코드), png는 `cap` |
| `dead frames fA-fB: no content layer visible` | WARN(> 18f) | 배경 말고 보이는(불투명도 ≥ 0.1, 화면 안) 레이어가 없는 프레임. 컷을 넘는 것을 두거나(`join`) 첫 부품을 앞당긴다. 렌더에서는 V7a가 0.5 s 넘으면 FAIL이다. taskloop-teaser 렌더에서 측정한 빈 프레임(taskloop-teaser@9.517–9.567)을 같은 프레임(f572–f573)으로 잡는다 |
| `X: visible only fA-fB next to a cut (1-2 frame flash)` | WARN | 컷 옆에서 1–2프레임만 보이는 레이어 |
| `X should cover Y where they overlap (fN) but AstraCut draws it behind` | WARN | 겹친 두 월드 레이어의 그리기 순서가 3D 앞뒤와 반대다(§8: AstraCut은 레이어 원점 깊이로 정렬). 두 레이어를 같은 rig에 두거나, 위에 올 레이어 z를 0.02–0.05(기울기가 크면 더) 올리거나, 카드 PNG에 굽는다. 통합 뒤: 7×7 격자 중 ≥ 10점이 두 내용 상자(png는 알파 > 8 상자) 안일 때만 |
| `X: text line '…' is Npx wide … AstraCut wraps it` | WARN | AstraCut 텍스트는 한 줄이 0.9·W − 2·ceil(0.3·font_size)(1920, size 200에서 1,608 px)를 넘으면 줄을 바꾼다(media.rs, 렌더 확인: prompt-box v1 `regi`/`on`). 줄바꿈되면 `origin: "left"` 위치도 틀어진다. 줄이거나 size를 낮추거나 단어·줄로 나눈다 |
| `X: SRC is WxH = N MP …` | WARN | AstraCut 일반 렌더러는 64 MiB RGBA(16.7 MP)를 넘는 그림을 거부하고 내보내기가 0프레임에서 실패한다. 줄인다. ui 부품은 ui.py가 16 MP 아래로 알아서 낮춰 그린다(예: `glow` r 1300) |
| `S: camera … eases out to a stop (inout) and a hold follows` | WARN | §9.4 |
| `S: lock (…) overlaps camera moves` | WARN | lock 구간에 floor·drift 아닌 카메라 움직임이 있다 |
| `S: orbit … jumps … (mid-shot)` | WARN | §9.3 `orbit` |
| `screen overlays … cannot be drawn in front of every world layer` | WARN | 화면 레이어를 모든 월드 레이어 앞에 둘 깊이가 없다(§9.6). 덜 밀거나 가까운 레이어를 화면 밖에 둔다 |
| `X: "screen" needs layer_camera` | WARN | `lens.layer_camera` false에서는 `screen`을 무시한다 |
| `curve conflict` | WARN(버전 3) | §4.4. 버전 5는 +1f를 말없이 옮긴다 |
| `N fade(s) start 2 ms after their move` | WARN(버전 4) | 에디터가 그 페이드를 버린다. `"curve_slots": "frame"`(§4.4) |
| `ailook …` | FAIL / WARN / INFO | AI가 만든 것처럼 보이는 색·움직임·문구([color.md](color.md) §7–9). `ailook.py plan`과 같은 검사가 `check` 안에서 돈다 |
| `key … outside the clip … clamped` | WARN | 키가 클립 밖. `from`/`until`/`tail` 확인 |
| `sfx … needs to start … before 0` | WARN | §10 |
| `X: bloom exposure N > 0.4 …` / `look.glow exposure N > 0.4 …` | WARN | 채도 높은 면이 하얗게 날아간다(caps L5). 0.4로 잘렸다 |
| `X: glass in a shot with camera z/yaw/pitch moves …` | WARN | 서리 복사본은 배경 평면을 따라가지만(렌더 확인) 배경과 유리 사이 레이어는 선명하고 깊이에 따라 안 바뀐다. 유리 샷은 될 수 있으면 평면으로 |
| `X: glass "backdrop" under camera … moves: the blur mask drifts …` | WARN | 배경 블러 마스크가 카드에서 벗어난다(caps L1). `mode: "matte"`로 |
| `X: blur_motion needs lens "shutter" …` | WARN | 셔터 기본 0이라 블러가 없다. `lens.shutter` 180 |
| `X: blur_motion peak N px/f > M px/f …` | WARN | 셔터 5샘플이 복사본으로 보이는 속도. 느리게 하거나 카메라 휩 + `whip_blur` |
| `X: "blur" on a text layer does nothing …` / `"reveal" (pen_mask) is for png/ui/shape clips …` | WARN | 텍스트는 `anim` 블러·`rise-blur`, 리빌은 png 글자로 |
| `X: clip "adjust" paints the transparent area of a PNG black …` | WARN | 투명 여백 PNG에 `set.adjust`(caps L11). 화면 전체 불투명 클립에만, 색은 `look.lut` |
| `X: sweep at …s runs past the clip end` / `sweep skipped …` | WARN | 띠가 클립 끝을 넘음 / 그 프레임에 레이어가 눈 뒤 |
| `look: whip_blur / ca on whips need a moving camera …` | WARN | 카메라 움직임이 없으면 휩 효과를 건너뛴다 |
| `structure groups: N AstraCut group(s) …` | INFO | 만들 그룹(복합 클립) 목록: 이름(멤버 수 + 안쪽 그룹 수). 실행 때 마지막 단계로 만든다(§6.4) |
| `group G: X stays outside on its null (이유)` | INFO | 그 레이어는 그룹에 넣으면 정확하지 않아서 원래 null에 남는다(`blur_motion`, 경계 안 null 사슬의 z·기울기, 그룹 캔버스 밖, 경계를 넘는 트랙 매트, 유리 backdrop). 화면은 같다. 그룹 안에 두고 싶으면 원인(캔버스 밖이면 리그 `pos`를 내용 가운데로)을 고친다 |
| `group G: stays a top-level group (…)` | INFO | 안쪽 컴포넌트가 바깥 그룹에 들어가지 못했다(사이 null 사슬에 z·기울기, 또는 바깥 캔버스 밖). 따로 최상위 그룹이 된다 |
| `group G: X sorts between its members' depths and overlaps them` | WARN | 그룹은 깊이 하나로 그려진다. 바깥 레이어가 멤버 깊이 사이에 끼어 겹치면 앞뒤가 바뀐다. 그 레이어를 같은 rig에 넣거나 깊이 범위 밖으로 옮긴다 |

### 12.1 카메라 표와 움직임 예산(check 출력)
`check`·`compile`·`run`은 경고 앞에 네 블록을 찍는다(dashboard-card 템플릿, 줄임):
```
== camera  one camera, own keys on /camera, focal 50mm, 50 keys
  dash
    f0-f210  floor creep zoom in (zoom 1.5 %W/s average)
    f118-f181  push -> dash: z 0.078->0.244 (x1.22), ...  [pan 55f mid, desync lm:+2/+8]
== motion budget  (predicted whole-frame measurement: ...)
  shot       frames        CLEAR   ANY  LOCKED  corner med/p90 %W/s  holds >= 0.7s
  dash       f0-f210        46%  100%      0%      2.7 /   27.2       f43-117 untagged
== camera checks (composed camera, per frame, plan-exact; ...)
  C-1   in-shot velocity jumps               0 (0.00 / 10 s; per-frame rule 5)        <= 1 / 10 s              ok
  C-2   most-used curve share                100% (pan, 1 curves)                                              report
  ...
== density report  (no gate, except "kind": "montage"; ...)
  shot       frames       pieces groups onsets  ons/s  conc   >=3 no-mot maxgap  layers pk/mean  est s/f
  dash       f0-f210          29     11     18    5.1  1.96  0.30   0.23    61f     23 / 11.7    0.54
```
- 움직임 예산은 **보고**다. CLEAR·LOCKED·멈춤에 기준이 없다. 빠르기는 빌드(C-14), 클릭(B13), 움직임 모양(B6)에서 본다.
- 카메라 줄의 `[곡선 길이 역할, desync]`가 auto가 고른 결과다. lock 구간이 있으면 floor 줄에 `ramp-out to fA, ramp-in from fB`가 붙는다(toast-notification).
- 예산은 렌더의 전체 화면 움직임 측정(gap/cam gm.py·analyze.py와 같은 정의)을 미리 계산한 것이다: 화면 16×9 점마다 그 점에 보이는 맨 위 레이어를 따라 움직이고, 점들에 닮음 변환을 강건하게 맞춘 뒤(줌·팬·롤), 0.2 s 평균으로 CLEAR / ANY / LOCKED를 나눈다.
- `corner`는 화면 모서리 점의 속도(%W/s) 중앙값 / 90 백분위다. 레퍼런스 약 10.9 / 114(클립별 중앙값 8.0 / 50). 결과값이고 목표가 아니다.
- 무늬 무게: 측정(gm.py)은 밝기 기울기에 무게를 두어 무늬 없는 면을 보지 않는다. 예측도 점마다 맨 위 레이어의 무늬 무게를 쓴다: 무늬 없는 ui `bg`(`grid`·`wordmark`·`rays` 없음) 0(그 점은 버림), 흐린 레이어(ui `ribbon`·`bokeh`, `blur`·DOF ≥ 0.15) 0.1, 나머지 1. 무늬 점이 3개 미만인 프레임은 정지로 센다(코드).
- 렌더 확인: 예측과 측정이 CLEAR 0.80 대 0.80, LOCKED 0.12 대 0.13, 모서리 중앙값 9.1 대 9.4 %W/s로 맞는다. 무늬 없는 판은 빼고 센다.
- 남은 한계: ANY는 엔드카드처럼 흐린 리본만 흐르는 화면에서 높게 나온다(예측 74 %, 측정 0.29).

### 12.2 카메라 검사 (C-1..C-13, C-16..C-20)
규칙: `== camera checks` 표는 합성된 카메라를 프레임마다(플랜 그대로) 본다. 줄 끝이 `ok` \| `WARN` \| `FAIL` \| `report`. **판정이 있는 것은 C-1, C-5–C-8, C-16, C-19, C-20과 `cam dead stop`뿐이다.** 나머지(C-2–C-4, C-9–C-13, C-17, C-18)는 숫자만 찍는다: 곡선이 몇 가지인지, 긴 움직임이 있는지는 영상의 수준을 가르지 못했다. 아래 표의 그 줄은 숫자를 읽는 법이고, 목표가 아니다. `speed` 이음은 C-5–C-7에서 빠진다.

| 코드 | 보는 것 | 목표 | 넘으면 |
|---|---|---|---|
| C-1 | 샷 안 속도 점프(움직임 경계의 한쪽 속도 차 ≥ 2 %W/s이고 > 25 %) | ≤ 1 / 10 s | FAIL. 점프마다 WARN `cam jump fN` |
| C-16 | 속도 스파이크 FWHM × dur | ≥ 3 f | WARN `cam spike` |
| C-19 | 카메라가 4.5 %W/s 넘게 간 길 ≥ 15 %W인 샷에, 뒤에 서 있는 것이 있나: 무늬 있는 월드 배경(ui `bg`의 `grid`·`mesh`·`blobs`·`rays`, 그림·모드 배경, `"reference": true`를 적은 레이어) 또는 z가 0.5 넘게 떨어진 월드 레이어(무늬 없는 배경은 세지 않는다) | 있다 | WARN `cam nothing stands still`, 60 %W부터 FAIL |
| C-20 | 화면의 물체가 모두 한 몸으로 밀리거나 커진 길 | < 15 %W | WARN `cam faked with objects`: 그 움직임을 `camera`로 옮긴다 |
| C-2 | 가장 많이 쓴 곡선 비율 | ≤ 35 % | 보고(`cam ease repeat`) |
| C-3 | 10 s 창의 가족 수 / 연속 5개 움직임 중 최악 | ≥ 4 / ≥ 3 | 보고(`cam ease repeat`) |
| C-4 | 역할별 가족 엔트로피(움직임 ≥ 3인 역할) | ≥ 0.9 bit | 보고(`cam role mono`) |
| C-5 | 샷 끝 6f 최대 속도 | ≤ 180(휩 하나 ≤ 400, `whip_blur`) | FAIL `cam exit hot` |
| C-6 | 퇴장 정점 / 입장·중간 정점 | ≤ 1.6 | WARN `cam exit/enter` |
| C-7 | 컷 들어오는 / 나가는 속도(나가는 ≥ 10) | ≥ 0.8 | WARN `cam cut drop` |
| C-8 | enter 뒤 줌 요요 | ≤ 5샷 중 1 | WARN `cam zoom yo-yo`(한도 안이면 INFO) |
| C-9 | 20f 이상 다축 움직임 중 반쯤 지점 어긋남 ≥ 3f | ≥ 40 % | 보고(`cam synced`) |
| C-10 | 60f 이상 움직임 | ≥ 1 / 10 s(영상 ≥ 3 s일 때만) | 보고(`cam no long move`) |
| C-11 | DECAY 입장 + ACCEL 퇴장 샷 | ≤ 40 %(샷 ≥ 2) | 보고(`cam bracket`) |
| C-12 | `launch`로 끝나는 샷 | ≤ 40 %(샷 ≥ 2) | 보고(`cam launch exits`) |
| C-13 | CLEAR / LOCKED(예측) | ≥ 55 % / ≤ 20 % | 보고 |
| C-17 | 템포: one-tempo 지수(×1.3 안 같은 높이 액센트 비율 × 샷 중간 CLEAR, 액센트 ≥ 4) | ≤ 0.45 | 보고(`cam one tempo`) |
| C-17 | 템포: 4.5–15 %W/s로 1 s 넘게 기는 시간(샷 길이와 상관없이) | ≤ 0.15 | 보고(`cam creep plateau`)(샷·프레임·속도를 적는다) |
| C-17 | 템포: 정지 띠(< 4.5) / 4.5–15 띠 | ≥ 0.25 또는 정지가 더 길다 | 보고(`cam creeps instead of resting`) |
| C-17 | 템포: CLEAR / 0.7 s 넘는 홀드 | ≤ 0.88 / ≥ 0.10 | 보고(`cam never rests`) |
| C-17 | 템포: 액센트 높이 p75/p25 / 한 모양 몫 | ≥ 1.5 / ≤ 0.70 | 보고(`cam accents one height`), `cam one accent shape` |
| C-17 | 템포: 움직임(CLEAR 구간) 길이 중앙값 | ≤ 1.10 s | 보고(`cam long carriers`) |
| C-18 | 엔벨로프: 가장 높은 샷 중간 액센트 둘(≥ 30 %W/s, whip 빼고)이 같은 가족(앞 < 0.30, 대칭, 뒤 > 0.70) + 같은 ease | 다르게 | 보고(`cam hero accents one envelope`)(샷·프레임·attack/decay, 대안 곡선) |
| C-18 | 엔벨로프: 60 %W/s 넘는 액센트를 한 ease가 만드는 수 | < 3 | 보고(`cam one ease drives the accents`) |
| C-18 | 엔벨로프: 30 %W/s 넘는 액센트 중 앞쏠림 몫(≥ 4개일 때) | < 0.70 | 보고(`cam front-loaded accents`) |

- C-17은 `motioncheck.py camera` 템포 게이트와 같은 식이다: 샷 안 모서리 속도를 0.2 s 평균하고, CLEAR는 줌 %/s·팬·롤 성분으로 정한다(`camlib.tempo_series`·`tempo_metrics`). 영상 단위 줄은 샷 ≥ 2, ≥ 6 s일 때만 보고, 한 샷 템플릿은 크립 줄만 본다(나머지 `n/a`).
- C-18은 0.2 s 평균 없이 프레임마다의 모서리 속도로 액센트(두드러진 정점)마다 attack(정점 10 % → 정점)·decay(정점 → 10 %) 프레임과 비대칭 attack/(attack + decay)을 잰다(`camlib.envelope_accents`, 결과 `plan.cam_summary["envelope"]`). 컷에 닿은 입장·퇴장은 샷 중간이 아니다.
- 표 아래 `cam tempo:` 줄에 띠 시간 비율(레퍼런스 클립별 값과 함께)과 액센트 목록(`fN 정점/반치폭 모양`)이 찍힌다. 결과는 `plan.cam_summary["tempo"]`(`metrics`, `status`, `rows`).

| 다른 카메라 메시지 | 수준 | 언제 |
|---|---|---|
| `cam dead stop fN` | WARN | 한 프레임에 ≥ 2 px/f → < 0.05 px/f |
| `cam durations identical` | 보고 | 두 움직임 길이가 같거나, 한 프리셋이 3개 이상 같은 길이 |
| `cam legacy ease 'NAME' on N camera moves` | WARN | 은퇴 이름을 움직임 2개 이상에(§5) |
| `cam ease repeat: P fA and fB both use 'NAME'` | 보고 | 같은 프리셋에 같은 곡선 |
| `cam enter-curve mid-shot` / `cam exit-curve not at cut` | WARN(자동 고침) | 역할 바꾸기(§5.1) |
| `cam yo-yo fixed SHOT` | WARN(자동 고침) | §9.3 |
| `cam exit cap SHOT` | WARN | 180 초과 캡인데 `whip_blur`가 없거나 두 번째 휩 |
| `SHOT: exit capped A -> B %W/s …` | INFO | 캡이 걸린 퇴장마다 |
| `SHOT: drift zoom follows the enter move` | INFO | drift 부호를 뒤집음 |


### 12.3 밀도 보고와 레이어 예산
규칙: 밀도에는 목표가 없다. 전문가 영상은 1초에 0.5–8개를 시작하고 시간의 1/4은 쉰다[M]. 표는 샷끼리 견주려고 본다. `"kind": "montage"`인 샷에만 onsets/s ≥ 12(글자만이면 10), 동시 그룹 ≥ 3.0, 3그룹 이상 ≥ 0.5, 무동작 ≤ 0.10을 건다.

| 메시지 | 수준 | 기준 |
|---|---|---|
| `glued hero S.ID: N baked items` | WARN | 가장 큰 ui 레이어(또는 `"hero": true`) 항목 ≥ 6, 샷 ≥ 90f, 보임 > 60f, assemble 없음 → §3.10. 일부러 한 덩어리면 `"hero": false` |
| `stagger hidden S fA-fB` | WARN | 카메라 > 30 %W/s인 동안 형제와 4f 안에 시작하거나 60×60 px 미만 조각 |
| `cam over build S fA-fB V %W/s`(C-14) | WARN > 15, FAIL > 30 | 그룹 3개 이상이 움직이는 동안의 카메라 속도 |
| `big pop LAYER fN` | WARN | 화면 > 8 %인 레이어가 6f 안에 다 보이는데 제 scale·slide가 없음(< 16 px, < 4 %), 또는 움직여도 배경 대비 밝기 차 ≥ 0.45. 컷 프레임 입장, assemble stage, 흐린 틴트 제외. 36–64f로 들인다 |
| `split proxy S`, `no onset S`, `thin lanes S` | WARN | `montage` 샷만 |
| `layers S peak N / shot mean M` | WARN | 샷 최고 > 36 |
| `layers video mean M > 18` | WARN | 영상 평균 > 18 |
| `part padding FILE` | WARN | 알파 상자 < PNG의 50 % |
| `est export X s/f` | INFO | 항상(§13.1) |

- 조각(piece): 등장, 키(1920/60 기준 ≥ 2 px/f 또는 불투명도 뒤집기 = 캐럿 깜빡임), 퇴장, reveal·draw, 글자 애니, sweep(회차마다), shape draw·paint, grow, 카운터 값 변화 ≥ 6f, life 루프, 2f 하드 컷. 그룹 = `piece.group` → 레이어 `group` → 카운터 id → 레이어 id. 시작(onset) = 그 그룹 직전 시작에서 ≥ 4f 뒤.
- 렌더에서 잰 값은 계획의 약 0.38(onsets/s) / 0.32(동시 그룹)배다[M, 영상 1개].

### 12.4 레이어 효과·분해·조립 메시지
| 메시지 | 수준 | 고칠 것 |
|---|---|---|
| `counter "ease" is deprecated` | WARN(버전 4) | `style`(§3.8) |
| 카운터가 샷 끝보다 30f 넘게 먼저 멈추고 다른 움직임 없음 | WARN(버전 4) | `ramp-creep` + `creep: "fit"` 또는 루프 |
| `shape canvas WxH > 2048: res 2.0 -> R` | WARN | 도형을 작게 |
| 범위 애니메이터(16글자·8단어 초과)에 `center` 순서 | WARN | `ltr`/`random` |
| 0으로 풀리지 않는 글자 blur | WARN | `blur: [px, 0]` |
| shape 아닌 레이어의 `paint` | WARN | shape로 |
| png·ui의 `draw` → reveal | INFO | |
| split collapse | INFO | |
| 범위 애니메이터의 `phase2` → 전체 크로스페이드 | INFO | |
| explode: `duplicate part name`, `… draws strokes outside its sub-parts; kept whole`, `geometry of TYPE`, `defocus\|chroma\|opacity dropped`, `stage […] matches no new group`, `groups in no stage`, `verify max N`(> 8) | WARN | ui-parts.md |
| explode: `residue PART: …`, `verify: plate + parts differ …` | ERROR(ok false, CLI 종료 2) | ui-parts.md |
| `assemble ID: first 3 lanes start over N f` | WARN(버전 4) | 첫 3 레인 퍼짐 > 28f |
| `… < min_step` | WARN | cluster 레인이 아닌데 간격 < `min_step` |
| `assemble ID: no new onset fA-fB (N f > 10 f) inside the build` | WARN(버전 4) | 첫 물결 안 시작 간격 > 10f |
| `assemble ID: N lanes for M pieces` | WARN(버전 4) | 부품 ≥ 12에 레인 < 3 |
| `assemble ID: P % of pieces share one ease and duration (+-2 f)` | WARN(버전 4) | > 50 %. 레인 `kinds`로 길이·곡선을 나눈다 |
| `assemble ID: second wave at +N f` | WARN(버전 4) | +56..+100f 밖(샷 ≥ 2.5 s) |
| `matches no part group`, `in no lane` | WARN | 레인 패턴 / 남은 그룹(레인 `rest`) |
| `N pieces < 60 px start alone` | WARN(버전 4) | `cluster: true` |
| `assemble ID: N visible layers at fK` | INFO | > 36(proxy `layers`가 WARN) |
| 요약 줄 `N pieces in L lanes […]; …` | INFO | 항상 |


### 12.5 원칙 검사 (P-*, `scripts/principles.py`)
밀도 보고 다음에 돈다. 여기에는 **보이는 결함**만 남는다. 길이·간격·예비 동작·넘침의 취향은 시니어 바(B2, B7, B8, B20)가 본다. 프레임마다 chan_at·RigPoser.world로 월드 위치·크기·스트레치를 샘플한다(60 fps, 1920 화면 px, 프레임 수는 fps/60배). `check --principles`는 샷별 표(행 = 샷, 열 = 규칙별 WARN/FAIL 수)를 찍고, `--dump-keys <레이어|rig>`는 프레임별 채널·월드 px·속도 px/f·sx·sy·진행을, `--spacing <컴포넌트> out.png`는 2f 간격 양파 껍질 진단 그림(PIL, 렌더 아님)을 만든다. 혼자: `python -X utf8 scripts/principles.py PLAN.json [--table] [--dump-keys X] [--spacing C out.png]`. 검사 하나가 예외를 내면 `P-ERR` INFO로 남기고 계속한다. 자세한 뜻과 레시피는 [principles.md](principles.md).

| 코드 | 수준 | 조건 | 고칠 것 |
|---|---|---|---|
| P-SQUASH | WARN / FAIL | sx·sy가 1 ± 0.04 밖 / ± 0.10 밖(`grow` 창과 그 앞의 `from` 유지, 불투명도 0인 프레임은 빼고 잰다). 글자 스쿼시 양 3 % 넘음(1 − min(s, 1/s)), 0.35 W 넘는 판 스트레치 WARN. | `squash` amount ≤ 0.10, 글자 0.03 |
| P-ANTIC | INFO | `in`의 `antic`은 안 보인다. 예비 동작이 없는 것은 결함이 아니다 | `antic`은 영상에 2번까지(B20) |
| P-STAGE | WARN | 히어로(최상위 컴포넌트 리그의 `in` 포함) 시작 ±6f에 다른 컴포넌트(자기 부모·하위 리그 제외) 에너지 > 0.67 × 히어로, 진폭 30 % 넘는 보조 3개 이상, 히어로·`read` 창 안 루프 > 3 %·4 px·3° | 시작을 벌리거나 리그로 묶기, 루프를 그 창 밖으로 |
| P-FOLLOW | WARN | 리그 밖 3개 이상이 같은 시작·길이·이동으로 움직인다. 컨테이너와 글자 자식이 둘 다 넘친다 | 컴포넌트 리그로 묶기, 글자 `spring` 빼기 |
| P-TELE | WARN / FAIL | 불투명도가 0.3을 넘는 순간(프레임 사이 선형 보간)의 진행 ≥ 35 %(버전 5: 50 %. 페이드가 1f 늦게 시작하고 `enter`는 그때 이미 움직이고 있다)(WARN). 블러 없는 1프레임 월드 이동 > 16 px(글자) / 16 px(그림 32/2) WARN, 2배 넘으면 FAIL. 멈춰 있다가 시작하는 키만 잰다(이미 날고 있는 구간, 굽거나 추적한 커서 키는 아님) | `enter` + 선형 페이드, auto 길이, 리그·`blur_motion` |
| P-SLOW | WARN | 12f 넘는 선형 위치·크기·회전(`mech`·`role: ambient` 아님, 내내 불투명도 < 0.3이면 빼고). 300 px 넘는 이동에 `inout`·`inout-soft`. 180° 넘는 회전을 대칭 S 하나로 | 곡선(`enter`·`move-long`), `spin`, `"mech": true` |
| P-ARC | WARN | 호의 처짐 > 30 %. 곧은 이동은 괜찮다 | `arc` 0.1 |
| P-TIME | FAIL | 회전 > 45°/f, 구간 길이 ≤ 0 | `spin`, `dur` |
| P-EXAG | FAIL / WARN | 넘침 > 23 %(FAIL). 정점 60f 뒤에도 0.4 % 밖(WARN) | `spring`을 낮춘다. 역할별 한도는 B8 |
| P-PIVOT | WARN | 선언한 피벗 점이 크기·스쿼시 동안 2 px 넘게 움직임 | `pivot`, 피벗에 둔 리그 `zoom` |
| P-APPEAL | WARN / INFO | 같은 kind·크기(±20 %) 형제의 등장 곡선·길이가 인덱스 짝·홀로 번갈아 바뀜(WARN). 한 컴포넌트에 등장 계열 3개 초과(INFO) | 크기·역할로 나누기, `jitter` |
| P-STRUCT | WARN / INFO | 레이어 12개 넘는 샷에 컴포넌트 리그 0(WARN). 멤버 1개 리그, `structure: false`(INFO) | §6.4 |

### 12.6 팔레트 검사 (`"palette"`, `scripts/palette.py`)
플랜 최상위 `"palette": "lethal.theme.json"`(플랜 파일 기준 경로)이면 `check`가 원칙 검사 다음에 `palette.py check`를 같은 플랜에 돌린다. 줄은 그대로 WARN 목록에 들어가고(`--strict`는 FAIL만 본다), 요약은 INFO다. 키가 없으면 아무것도 안 한다. 자세한 절차는 [palette.md](palette.md) §6.

| 메시지 | 수준 | 뜻 |
|---|---|---|
| `palette: #HEX xN (e.g. 경로) is dE2000 D from the nearest reference swatch …` | WARN | 레퍼런스에 없는 색(기준 `palette_de`, 기본 12). 순수 흑백·알파 0은 면제 |
| `palette: generator palette "candy" …` | WARN | 이름 붙은 생성기 팔레트 |
| `palette: source / mood is empty …` | WARN | palette 파일의 출처·무드가 비었거나 `FILL` |
| `palette: X not found …` | WARN | 경로가 틀림 |
| `palette: N distinct colour(s) … (파일)` | INFO | 요약 |

### 12.7 렌더 검사 (`scripts/motioncheck.py`)
플랜 검사는 화면을 보지 못한다. 내보낸 뒤 다음을 한다. `bar`는 영상 1 s에 3 s쯤 걸린다. `--fast`는 카메라를 재는 V8·V10을 뺀다(몇 초). `--full`은 V1을 더한다(몇 분).

```
python -X utf8 scripts/motioncheck.py bar OUT.mp4 --plan PLAN.json     # 결함과 버릇 V2-V11. FAIL이면 종료 코드 1
python -X utf8 scripts/motioncheck.py bar OUT.mp4 --reads OUT.reads.json   # film.py 영상: V11까지
python -X utf8 scripts/motioncheck.py review OUT.mp4 OUTDIR [--plan P]  # 사람이나 다른 에이전트가 채울 심사 묶음
python -X utf8 scripts/motioncheck.py camera|look|split OUT.mp4         # 한 숫자를 자세히 볼 때만
```

| 코드 | 기준 | 수준 |
|---|---|---|
| V1 | 조용한 샷의 비율. 전문가 중앙값 .65, 가장 낮은 값 .06[M]. `--full`일 때만 | INFO |
| V2 / V2h | 밝고 어두운 화면이 15 s에 2번까지 바뀐다(`"world": "acts"`나 `--acts`면 끈다) / 색 계열 2개까지 | WARN / INFO |
| V3 | 강세 사이 간격의 변동 계수 ≥ .35(12 s 이상 영상, 앞 40 s) | WARN |
| V4 | 마지막 그림이 1.0 s 이상 쉰다. 뒤에 빈 화면이 1 s 있으면 0.6 s(6 s 이상 영상). 매 프레임 바뀌는 결이나 디더가 번짐 안에 있으면 움직임으로 잰다: 멈춘 결을 쓴다 | WARN |
| V5 | 움직임 옆의 하드 컷 목록. 빛이나 색이 3–8f에 화면을 덮는 것은 컷이 아니라 `floods`로 따로 적는다 | INFO |
| V6 | 0.5 s 이상 멈춤 목록과 그 비율(`signature`는 .25–.55) | INFO |
| V7a | 영상 안의 빈 화면: > 0.3 s WARN, > 0.5 s FAIL | WARN / FAIL |
| V7b | 움직이는 중에 같은 프레임이 되풀이된다(내보내기가 프레임을 놓침) | FAIL |
| V7c | 1초에 번쩍임 3번 초과 | FAIL |
| V8 | 등속 팬 3 s 이상, 또는 쉬지 않고 15 %W/s 위로 5 s 초과 | WARN |
| V9 | 화면 끝에 붙은 가는 조각(폭 1 %까지)이 0.25 s 안에 나타났다 사라진다: 나간 판의 옆면이 되돌아온 것이다. 전문가 영상 9편에서 0편[M] | WARN |
| V10 | 화면이 간 길(10 s에 몇 %W)과 멈춰 선 그림의 수. 90 %W보다 적으면 WARN. 전문가 17편 73–1012, 중앙값 282[M]. `quiet`이면 끈다(`--quiet` 또는 플랜) | WARN |
| V11 | `--reads`: 읽을 줄마다 상자 안이 온전하고, 아무것도 지나가지 않고, 1 px/f 아래로 서 있는 시간. 낱말마다 12f, 적어도 30f, 숫자 45f, 마지막 줄 84f. 함께 서 있는 줄은 더하고 이름표 둘은 낱말 하나다. 줄이 화면 밖이거나 한 번도 서지 않으면 FAIL | WARN / FAIL |

- 레퍼런스 영상을 잴 때는 `--ref`: V7b를 끄고 결함도 WARN으로만 낸다. 
- `camera`·`look`·`split`의 "얼마 이상" 기준은 모두 `info`(보고)다. 전문가 영상 대부분이 그 기준에 떨어졌다[M]. WARN으로 남은 것은 "너무 많다" 쪽이다: `clear_max`, `one_tempo_max`, `creep_run_max`, `holds_min`, `flips_max`, `hues_max`. `--set 이름=report|warn|fail|off`로 바꾼다. `split`은 `"kind": "montage"`나 `--montage`일 때만 판정한다.
- `review`는 `posters_188.png`(멈춤마다 가운데 프레임, 폭 188 px), `posters_N.png`(크게), `joins_N.png`(이음 앞뒤 6프레임), `rubric.md`(보는 순서, 기준 10개 0–4점, 멈춤·이음 목록)를 쓴다. 통과 = 40점 중 32점, 기준 3·6·7·9가 각각 3점 이상, 2점 미만 없음[추정]. 만든 사람이 자기 영상을 채점하지 않는다.

## 13. `look`: 화면 전체 효과(`/effects`)와 렌더 비용
플랜 최상위 `"look"`. 키를 쓴 것만 만든다. 블록 순서 = 그리기 순서: 유리 backdrop 블러 → `edge_blur` → `whip_blur` → `ca` → `glow` → `lut` → `vignette` → `grain`.

| 키 | 값 (기본) | 만드는 것 · 확인 |
|---|---|---|
| `edge_blur` | 값 \| `{strength: 0.4, size: 1.75, feather: 0.5}` | Builtin Blur + 반전 원 마스크(가장자리만 무름). caps D3(size 1.3, feather 0.9): 모서리 선명도 0.67 → 0.20, 중앙 그대로. 그 마스크는 1080p에서 중심 약 580 px부터 흐려 넓은 헤드라인의 첫 글자가 물러졌다(데모 v2 r4의 'Every' E, 'One' O). 기본값 1.75 / 0.5는 약 880 px 밖(모서리와 바깥 옆)만 흐리고 r5에서 글자가 선명했다 |
| `whip_blur` | true \| `{amount: 1}` | 카메라 휩마다 24탭 방향 블러 GLSL. 창 = 화면 속도(z 0 평면 5×3 점의 중앙값) ≥ 16 px/프레임(1920 기준) 구간, 정점 둘레 최소 6, 최대 20프레임(느린 끝부터 버림), 컷에서 방향이 꺾이면 나눔. 길이 = 정점 속도 × max(shutter,180)/360 × amount, `strength` 키 = 그 프레임 속도 / 정점 속도. 밀기·줌처럼 방향이 없는 정점은 건너뜀. 렌더 확인: look-all f117·f119 매끈한 번짐. 1080 휩(정점 163 px/프레임): 창을 32 px/프레임까지만 두었을 때 착지 꼬리 f106–f108(글자 19–31 px/프레임)의 "Focus" 글자에 줄무늬 복사본이 보였고, 16 px/프레임까지 넓히자(f91–f109) 매끈하게 번졌다(cost/nolut-1080 vs whip2-1080). 창 6프레임 추가 비용 +1.4 s |
| `ca` | px \| `{px: 3, on: "whips" \| "always"}` | 색수차 GLSL(화면 가장자리 어긋남 px, 1920 기준). `whips` = 휩 창 ±2프레임에만 `strength` 키. 렌더 확인: look-all f117·f119 붉은·푸른 테 |
| `glow` | 값 \| `{exposure: 0.3, radius: 85·W/1920, threshold: 65}` \| `{layers: [id…], …}` | Builtin Glow 화면 전체. `layers`가 있으면 그 레이어 vfx에만(`bloom`, §3.5). exposure ≤ 0.4 |
| `lut` | `"표.png"` \| `{table, strength}` \| `{look: 이름 \| {lift, gamma, gain, sat, contrast, temp, tint, sh, hi}, strength, mode: "effects" \| "clip"}` | 512x512 표(ui.py `make_lut`, 이름 `neutral` `warm-contrast` `cool-teal` `punch` `fade` `mono`). `effects` = `sampler2D` GLSL 한 블록(화면 전체, 렌더 확인: 항등 표 차 0.74 = 효과 없음 수준, 반전 표 정확). `clip` = 텍스트 외 모든 클립에 `look`(느린 CPU 경로) |
| `vignette` | 값(0.45) | Builtin Vignette. 레퍼런스는 `edge_blur`를 더 쓴다 |
| `grain` | 값 \| `{amount: 0.012, fps: 8}` | 8 fps로 바뀌는 GLSL 그레인(레퍼런스 방식, caps L9: 7–8프레임마다만 바뀜). `fps: 0` = Builtin Grain(매 프레임). 보통은 넣지 않는다. 넣으면 0.012–0.015이고, 0.02부터는 흐린 면이 지저분해진다([style.md](style.md) §9) |

- GLSL `uniform`은 정적 값만 받는다. 시간 창은 블록 `start`/`duration`과 `strength` 키로 만든다(effects.md §10).
- `whip_blur`·`ca`(whips)는 움직이는 카메라가 있어야 한다(layer_camera 켬).
- 렌더 비용(이 컴퓨터, 1920x1080 60 fps, 200프레임, `--export` 시간, 렌더 확인):

| 구성 | s/프레임 |
|---|---|
| 같은 레이어, 효과 없음(cost/plain-1080) | 0.23 |
| 레이어 효과만: 유리 matte + 스윕, DOF 랙, 블룸 + 스윕, 리빌, rise-blur, 카운터(nolook-1080) | 0.44 |
| 전부: + edge_blur, whip_blur, ca, glow, vignette, grain(nolut-1080) | 0.55 |
| 전부 + LUT(premium-1080) | 0.56 |

  휩 창이 13프레임이던 때의 값이다. 지금 규칙(16 px/프레임, 19프레임)으로는 전부 − LUT가 112.3 s(0.56 s/프레임, whip2-1080). 명령 적용: 효과 없음 74개 3.2 s, 전부 773개 15.0 s(657개가 카운터 조각). 12 s 티저 전부 켜면 내보내기 약 7분.

### 13.1 비용 공식과 레이어 예산
규칙: 내보내기 비용은 보이는 레이어 수로 정해진다. 샷 최고 ≤ 36, 영상 평균 ≤ 18을 지킨다.

| 항목 | 값 |
|---|---|
| 내보내기 추정(`splitproxy.layer_load`) | s/f = 0.04 + k·(0.04·L + 0.03·M), L = 보이는 레코드, M = 마스크 레코드(reveal·pen_mask), k = 셔터 > 0이면 1, 아니면 0.5. 대부분 ±30 % 안 |
| 보이는 레이어 | 샷 최고 ≤ 36(WARN `layers S peak`), 영상 평균 ≤ 18(WARN `layers video mean`) |
| 깊은 분해 | 샷당 히어로 카드 1–2개, 자리 잡은 레인은 `collapse` |
| plate·크로스페이드 스테이지 | 히어로 끝까지 남는다: 끝에서 +1 + (스테이지 수 − 1) 레이어 |
| 카운터 | 바뀐 값마다 텍스트 오버레이 1개, 적용 약 0.35 s/개 |
| explode | 렌더의 약 2.7배(`cache=True`면 다시 부를 때 0) |

- check는 `INFO est export X s/f (~N min for F f; shutter …)`를 항상 찍는다. 위쪽 한계로 읽는다: 2026-12-23(`live-821cbb0b1c35`) 564f 달력 영상은 추정 0.59 s/f, 실제 0.10–0.11 s/f(57–64 s)였고 demo-chain은 추정 0.35, 실제 0.10과 0.27이었다(같은 컴퓨터에서 두 번. 다른 작업이 GPU를 쓰면 길어진다).
- 템플릿 추정 대 측정(이 컴퓨터, `--headless --fresh --export`): dashboard-card 추정 0.75 s/f, 내보내기 r2 95.5 s / 168f = 0.57 s/f(적용 26 s), r3 147.5 s = 0.88 s/f(적용 35.5 s, 다른 렌더와 GPU 공유). list-rows 추정 0.72, 내보내기 90 s = 0.54 s/f(적용 70 s).
- 레이어를 줄이는 순서: 루프가 걸린 부품 위에 그린 부품(같이 살아 남음, §3.10) → 카운터 자릿수(`ramp-creep`는 끝 자리만 바뀜) → 레인 `collapse`를 앞당김 → 장식 레이어.

## 14. 모드 (`mods`, `vfx`, `anim`, `join`)
이름에 `/`가 있으면 모드 기능이다: `"모드.id/기능.id"`. 아래 표시: [렌더] = 시험 플랜을 헤드리스로 내보내 프레임으로 봄, [코드] = AstraCut 소스에서 읽음.

| 하고 싶은 것 | 자리 | 기능 종류 | 화면에서 |
|---|---|---|---|
| 움직이는 배경 | 샷·플랜 `mods` + `"under": true` | generator | 배경 레이어 위, 내용 아래 [렌더] |
| 화면 위 빛·왜곡 | 샷·플랜 `mods`(+ `above`, `follow`) | effect, generator | 지정한 레이어 바로 위, 없으면 글자까지 모두 덮음 [렌더] |
| 카드와 함께 3D로 도는 빛·무늬 | rig `mods` | effect, generator | 그룹 안. 투명한 곳은 투명하게 남는다 [렌더] |
| 레이어·그룹 하나의 겉모습 | 레이어·rig `vfx` | effect, generator | 그 픽셀에만. generator는 레이어 모양(글자 포함)을 채운다 [렌더] |
| 글자 등장·퇴장·숫자 | 텍스트 `anim` | text-effect | §14.6 [렌더] |
| 컷 전환 | 샷 `join` | transition | 컷 양쪽이 클립 하나씩일 때만(§14.7) [렌더] |

카드가 기울거나 돌면 rig `mods`를 쓴다. `follow`는 곧은 상자라 기운 카드의 모서리와 어긋난다.

### 14.1 모드 폴더
- 읽는 순서: `STARCUT_MODS_DIR` → `STARCUT_CONFIG_DIR/Mods` → `%APPDATA%/AstraCut/Mods`. 폴더, `.acmod`, `.modlink`를 읽고, 에디터에서 끈 모드(`.state.json`)는 없는 것으로 본다.
- `"mods_dir"`: 폴더 하나를 더 읽는다. 같은 id가 양쪽에 있으면 에디터 폴더 것이 이긴다. 헤드리스 실행·내보내기는 `<assets>/_mods`에 만든 링크를 읽는다. 사용자의 모드 폴더는 바꾸지 않는다.
- 이미 열린 에디터는 자기 폴더만 읽는다[코드]. `run --mcp`에 쓸 모드는 먼저 에디터에 설치한다(`editor_install_mod` 또는 모드 탭).
- 폴더에 넣은 `.acmod` 파일은 설치 명령 없이도 읽힌다. 헤드리스 실행이 풀어서 쓴다[렌더].
- 이 스킬의 팩 여섯 개는 `plan.py mods --install`로 넣는다. `--dry`가 무엇이 바뀌는지 먼저 보여 주고, 더 새로운 버전이 있으면 건드리지 않는다([mods.md](mods.md) §2).
- AstraCut은 없는 모드를 말없이 건너뛴다. 그래서 `run`은 `FAIL mods` 줄이 있으면 프로젝트를 만들기 전에 멈춘다(종료 코드 1).

### 14.2 샷·플랜 `mods`
```json
"mods": [
  {"mod": "ID/silk", "under": true, "params": {"body": "#22303A"}},
  {"mod": "ID/edge", "start": "20f", "dur": "90f", "above": "card", "follow": {"layer": "card", "pad": 6},
   "keys": {"lap": [["20f", 0], ["110f", 1.2, "move"]], "gain": [["20f", 0], ["32f", 1, "enter"], ["110f", 0, "exit"]]}}
]
```
| 필드 | 기본 | 뜻 |
|---|---|---|
| `mod` | (필수) | `"모드.id/기능"` |
| `start`, `dur` \| `until` | 샷(플랜) 전체 | 시간은 `"24f"` 또는 초, 샷 안에서는 샷 기준. `start`가 음수면 앞 샷에 걸친다. 영화 밖은 잘린다 |
| `params` | 모드 기본값 | 색 = `"#RRGGBB(AA)"`, `[r, g, b(, a)]`, 테마 토큰. 그림·글꼴 경로는 플랜 기준. 레이어 = `"샷.레이어"` |
| `keys` | | `{파라미터: [[t, 값, ease], …]}`(§14.3) |
| `bind` | | `{파라미터: 식}`(§14.3) |
| `follow` | | 레이어·rig의 화면 상자를 `center_x`, `center_y`(화면 비율), `width`, `height`(1080 기준 px)에 2프레임마다 굽는다. `{"layer", "pad": px \| [x, y]}`. 손으로 준 파라미터는 건드리지 않는다. 카메라 움직임도 들어간다 |
| `under` | false | 샷 배경 레이어(`"bg": true`) 바로 위. 배경이 없으면 맨 아래. 여러 샷에 걸치면 컷에서 나누고 시계는 이어진다. effect는 배경이 있어야 한다 |
| `above` | 없음(맨 위) | 그 레이어·rig 바로 위. 그 위의 레이어는 덮지 않는다. 글자는 늘 그 위에 그려진다 |
| `after_look` | false | `look` 블록 뒤에 그린다 |
| `label` | 기능 이름 | 타임라인 이름 |

서서히 켜고 끄기: 모드 자신의 파라미터(`gain`, `opacity`, `amount` 등)에 키를 준다. 에디터는 타임라인에 놓인 모드 블록의 `strength`를 무시하고 100 %로 그린다[렌더]. 그래서 샷·플랜·rig `mods`에 `strength`를 쓰면 FAIL이다. 섞는 양 파라미터가 없는 모드는 켜짐과 꺼짐만 된다.
`above`는 깊이 정렬을 그 자리에서 나눈다. 나뉜 두 쪽에서 앞뒤가 뒤집히면 WARN이 레이어 이름을 댄다.

### 14.3 키와 식
- 키의 ease는 **그 키에 도착하는** 움직임의 곡선이다. 기본 `"smooth"`(에디터 자체 곡선, 키 2개, 손으로 고치기 쉽다). 다른 값: `"hold"`, `"linear"`, §5의 이름, `[x1, y1, x2, y2]`.
- 에디터는 효과 키 사이를 smoothstep으로 잇는다. 그래서 나머지 곡선은 2프레임마다 키로 굽는다. 480프레임을 넘는 직선은 약 240개로 줄인다(오차는 이동량의 0.05 % 아래).
- 같은 속도로 계속 도는 값은 키 대신 식을 쓴다: `"bind": {"angle": "base + 0.02 * time"}`. 키가 없어 편집이 쉽다.
- 식에 쓰는 이름: `time`(블록 시작부터 초), `base`(키 또는 params 값), `pi`, 소리 `sound` `level` `bass` `mid` `high` `hit`. 함수: `abs` `sin` `cos` `min` `max` `clamp`. 식에 `base`가 없으면 그 파라미터의 키는 쓰이지 않는다(WARN).
- 키를 받는 것은 float·int·bool뿐이다. 색을 바꾸려면 색이 다른 블록 둘의 `gain`을 엇갈리게 한다.

### 14.4 레이어·rig `vfx`
`"vfx": [{"mod", "phase": "in" | "hold" | "out", "dur", "params", "keys", "bind", "strength", "follow": true}]`

| 단계 | 하는 일 |
|---|---|
| `hold`(기본) | 클립 내내. `start`·`dur`·`until`을 주면 그 구간에만 켠다(`strength` 키) |
| `in` | 등장 `dur` 동안 효과 100 % → 0 %. `start`는 못 준다 |
| `out` | 퇴장 `dur` 동안 0 % → 100 % |

- 좌표는 카드가 아니라 **화면** 기준이다. 카드 가장자리에 맞추려면 `"follow": true`(자기 자신).
- `strength`(0..1, 키 가능) = 효과를 섞는 양. 모드 블록에서 이 값이 듣는 곳은 `vfx`뿐이다[렌더].
- 레이어 밖으로 번지는 빛은 모드에 태그 `astracut:output-alpha`가 있어야 보인다. 없으면 레이어 모양에서 잘린다(INFO).
- `in`·`out`의 모드 시계는 단계 시작에서 0이지만 `ctx.progress`·`ctx.duration`은 클립 전체를 센다. 단계 진행도는 `keys`로 준다.
- split·카운터 텍스트의 `vfx`는 그 그룹 클립에 한 번 걸린다. generator 하나가 줄 전체의 글자를 이어서 채운다.
- rig `vfx`는 그룹 클립에 걸린다.

### 14.5 rig `mods`: 그룹 안의 모드
```json
"rigs": {"panel": {"label": "Panel", "tilt": [0, 24],
  "mods": [{"mod": "ID/rim", "follow": "card"}, {"mod": "ID/silk", "under": true}]}}
```
- 필드는 §14.2와 같고 `after_look`만 없다(`strength`도 여기서는 못 쓴다). `under` = 그룹 맨 아래, `above` = 그룹 안의 그 레이어 바로 위, `follow` = 그룹 안의 레이어만.
- 블록은 그룹 타임라인에 들어간다. 그래서 기울기·카메라·rig 이동을 카드와 똑같이 받고, 그룹을 복사하면 같이 복사된다. 중첩 그룹에서도 된다.
- 그룹에 들어갈 멤버가 2개 이상이고 `structure`가 `"groups"`여야 한다. 레이어 하나짜리는 레이어 `vfx`나 샷 `mods` + `follow`.
- 그룹 안은 프레임마다 따로 그린다[코드]. 앞 프레임을 읽는 기능(잔상, feedback)은 기록이 없다(WARN). 그런 기능은 샷 `mods`에 둔다.
- 그룹은 W×H 화면에 그려진다. 그 밖으로 나가는 빛은 잘린다.

### 14.6 글자 효과 `anim`
`"anim": {"in": {"mod": "ID/rise", "params": {…}, "keys": {…}, "dur": "84f"}, "out": {…}}` 또는 `{"combo": {…}}`(글자 수명 내내, `dur` 없음).
- 기능이 받는 단계만 쓴다(`plan.py mods`에 `phases`로 나온다). 글자 애니메이션 키는 직선으로 이어진다. `bind`·`follow`는 없다.
- `split` 텍스트에서 `in`은 조각마다 자기 시작(`step`)에서 돈다. 조각의 원래 등장(이동·페이드)은 모드가 대신한다. 둘 다 원하면 `"in": {"from": …}`을 준다. `out`은 조각이 한 줄로 합쳐진 뒤 줄 전체에서 돈다. `combo`면 합치지 않는다(`"collapse": false`).
- 글자마다 시차가 있는 모드는 split 없이 쓴다. 레이어가 1개라 싸고 고치기 쉽다.
- 숫자 모드가 문자열을 바꾸면 폭이 바뀐다. 왼쪽 정렬이나 고정폭 숫자를 쓴다.

### 14.7 모드 전환 `join`
`"join": {"mod": "ID/shift", "dur": "24f", "params": {…}}`은 이 샷이 시작하는 컷의 가운데에 놓인다.
- 컷 바로 앞과 바로 뒤에 보이는 것이 **각각 클립 하나**여야 한다: 샷의 모든 레이어를 한 rig(그룹)에 넣고, 배경은 rig `mods` `under`로 넣는다. plan.py가 두 클립을 한 트랙으로 옮긴다.
- 레이어가 여러 개인 보통 샷은 FAIL이다. 컷에 걸친 화면 효과를 쓴다: 뒤 샷 `"mods": [{"mod": 효과, "start": "-12f", "dur": "24f", "keys": {"gain": …}}]`.
- 카메라가 컷에서 뛰면 WARN. 전환은 두 샷을 그 프레임의 카메라로 본다.
- `dur`은 짝수 프레임이다. 홀수면 plan.py가 올리고, 반올림으로 짧아지지 않게 0.02f를 더한다.

### 14.8 명령과 메시지
`plan.py mods --install [ID…] [--dir DIR] [--dry]` = 스킬의 팩 설치. `plan.py mods` = 전체 목록, `plan.py mods ID/기능` = 파라미터의 형·범위·기본값·키 가능 여부, `--dir DIR` = 다른 폴더, `--need PLAN.json` = 플랜이 쓰는 기능마다 `ok 버전` / `MISSING` / `TURNED OFF`와 쓰인 자리.
`check`는 `== mods` 표(자리, 기능, 구간, 놓인 곳, 키 수)를 찍는다.

| 메시지 (`mods:`) | 수준 | 고칠 것 |
|---|---|---|
| `mod … is not installed`, `turned off`, `has no feature` | FAIL | 설치·켜기 또는 `mods_dir`. 비슷한 이름을 제안한다 |
| `unknown parameter`, `outside a..b`, `needs a whole number` 등 | FAIL | `plan.py mods ID/기능`으로 이름·범위·형을 본다 |
| `has the kind …; this place takes …`, `unknown field`, `the block is empty` | FAIL | 자리에 맞는 기능 종류, 철자, 시간 |
| `AstraCut ignores strength on a mod block` | FAIL | 모드의 `gain` 같은 파라미터에 키, 또는 `vfx`(§14.2) |
| `bind.X: … has the unknown name` | FAIL | 틀린 식은 프로젝트 파일을 못 읽게 만든다[코드] |
| `need the rig to be an AstraCut group` | FAIL | 멤버 2개 이상 또는 §14.4 |
| `join: a mod transition needs exactly one clip on each side` | FAIL | §14.7 |
| `is tilted or turned: a straight box misses its corners` | WARN | rig `mods`로 옮긴다 |
| `the block separates the depth order` | WARN | 목록 순서를 바꾸거나 rig `mods` |
| `reads earlier frames; inside a group …` | WARN | 샷 `mods`로 옮긴다 |
| `… folds the picture …` | WARN | 물결이 접힌다. `ripple`은 `push` × 6.28 × `crests` / `wide`, `warp`는 `push` × 3.1 / `size`를 0.6 아래로 둔다 |
| `Default Mod is not installed …` | WARN | `in-13` 같은 이름과 `"range"`가 빠진 채 나온다 |
