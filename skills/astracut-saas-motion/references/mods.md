# 모드: 언제 만들고, 어떻게 만들고, 무엇이 들어 있나

모드는 AstraCut에 설치하는 효과 묶음이다. 플랜에서 모드를 거는 문법은 [plan-format.md](plan-format.md) §14에 있다. 이 문서는 만들지 말지 정하는 기준(§1), 준비(§2), 들어 있는 팩 6개(§3–4), 비용(§5), 새로 만드는 법(§6–7), 함정(§8)이다.

표기: **[M]** = 렌더하거나 잰 값. **[C]** = AstraCut 소스에서 읽음. **[I]** = 추정. 모드 파라미터의 px는 짧은 변 1080 기준이고, 시간은 60 fps 프레임이다.

## 핵심 요약
1. 두 번 쓰거나, 값에 키를 줘야 하거나, 레이어 여러 장을 대신하면 모드로 만든다. 한 번 쓰는 멈춘 그림이면 PNG나 `look`이 싸다.
2. 먼저 §3에서 찾는다. 있으면 만들지 않는다.
3. AstraCut은 **없는 모드를 말없이 건너뛴다.** 빌드 전에 `plan.py mods --need PLAN.json`을 돌린다.
4. 블록의 `strength`는 타임라인과 그룹에서 무시된다(늘 100 %). 모드의 `amount` 같은 파라미터에 키를 준다.
5. 검증기는 문법만 본다. 고칠 때마다 정지 화면 한 장을 본다. 틀린 기능 하나가 팩 전체를 말없이 숨긴다.
6. 한 샷에 센 모드는 하나다. 모드는 샷의 문장을 연기할 때 쓴다. 장식으로 쌓지 않는다.

## 1. 만들까 말까
| 상황 | 답 |
|---|---|
| 같은 모습을 2개 이상의 샷이나 영상에서 쓴다 | 모드 |
| 안쪽 값(빛의 자리, 파동의 진행, 숨은 폭)에 키를 줘야 한다 | 모드. 플랜의 `look`과 셰이더 한 조각은 키를 받지 않는다 |
| 레이어 여러 장으로 흉내 내고 있다(점 200개, 잔상 5겹, 막대 60개) | 모드 하나로 바꾼다. 고치기 쉽고 가볍다 |
| 품질이 오르고 뒤에 편집기에서 고칠 수 있다 | 모드 |
| 모티프가 여러 일을 한다(점 → 선 → 카드 → 로고) | 모드 하나에 모양 값을 두고 키로 넘긴다 |
| 멈춘 도형 | 네이티브 shape. PNG로 굽지 않는다 |
| 도형으로 못 그리는 멈춘 그림 한 장, 한 번 쓴다 | PNG(`ui.py`)나 `mesh.py` |
| 화면 전체의 결 하나를 영상 내내 | `look`([plan-format.md](plan-format.md) §13)이나 `light/finish` |
| 자리, 크기, 회전, 불투명도만 움직인다 | 레이어 키. 모드가 아니다 |
| 읽는 글자 위를 계속 흐르는 효과 | 만들지 않는다. 쉬는 동안 글자는 멀쩡해야 한다 |

## 2. 준비: 설치와 확인
팩은 `assets/mods/studio.astracut.*.acmod`로 들어 있다(`material`은 1.2.0, `motif`는 1.3.0, 나머지는 1.0.0).

```bash
python -X utf8 scripts/plan.py mods --need PLAN.json          # 플랜이 쓰는 기능마다 ok / MISSING / TURNED OFF. 없으면 종료 코드 1
python -X utf8 scripts/plan.py mods --install                 # 6개 모두 편집기 모드 폴더에. --install ID …로 고르고, --dry로 미리 본다
python -X utf8 scripts/plan.py mods --install --dir WORK/mods # 다른 폴더(헤드리스 전용)
python -X utf8 scripts/plan.py mods studio.astracut.light/edge --dir assets/mods   # 파라미터의 형, 범위, 기본값, 키 가능 여부
```
- 설치된 버전이 같거나 새것이면 그대로 둔다. 개발용 링크(`.modlink`)가 있는 ID도 건드리지 않는다.
- 사용자의 편집기 폴더에 설치하는 것은 사용자의 설정을 바꾸는 일이다. 먼저 `--dry` 결과를 보여 주고 묻는다. 헤드리스로 확인만 할 때는 플랜에 `"mods_dir": "<스킬>/assets/mods"`를 적으면 설치가 필요 없다.
- 편집기가 열려 있으면 MCP `editor_install_mod`로도 설치된다. 폴더에 놓인 `.acmod`는 편집기가 스스로 푼다 [C].

## 3. 카탈로그
`자리`는 [plan-format.md](plan-format.md) §14의 자리 이름이다. `ms`는 1080p 한 프레임에 더하는 값이다 [M, 한 대에서 잼]. 전체 예시는 `assets/mods/examples/`의 `light.json`, `line.json`, `material.json`(완성된 플랜)과 `type-joins.json`(조각)이고, 기능별 자리와 주의는 `features.json`에 있다.

### 3.1 `studio.astracut.light`: 빛과 바탕
| 기능 | 하는 일 | 자리 | 먼저 만질 값 | ms |
|---|---|---|---|---|
| `canvas` | 한쪽에서 빛이 드는 어두운 바탕, 옅은 연기 | 샷·플랜 `mods` `under` | `base` `lift` `far_side`, `light_x/y`, `reach`, `smoke`, `grain` 0.018 | 0.4 |
| `silk` | 비단 결. 바탕이나 화면을 덮는 컷 | `under`, 또는 컷에 걸친 `mods` | `shade` `body` `ridge`, `angle`, `width`, `folds`, `travel`(0 → 1이 한 번 지나감), `variation` | 0.2 |
| `edge` | 카드 둘레를 도는 빛 | `mods` + `follow`, 기운 카드는 rig `mods` | `position`(바퀴 수, 0 = 위 가운데, 시계 방향), `share` 0.3, `core`, `halo`, `amount` | 0.4 |
| `rim` | 고르지 않은 테두리 빛 | 같음 | `rim` `glow`, `line` 2, `tight` `wide`, `uneven`(0.3 이상) | 0.1 |
| `sheen` | 글자나 카드를 한 번 쓸고 가는 빛 | 레이어 `vfx` | `position` 0 → 1, `band`, `soft`, `before`(지나기 전 밝기) | 0.5 |
| `finish` | 번짐, 결, 아주 작은 색 어긋남 | 플랜 `mods` `after_look` | `bloom` 0.12, `grain` 0.012, `shift` 0.6. 영상에 한 번 | 0.2 |

```json
"mods": [{"mod": "studio.astracut.light/edge", "follow": "card",
          "params": {"corner": 36, "hot": "#C8F0FF", "cool": "#2A4C7B", "core": 5, "halo": 60, "share": 0.3},
          "keys": {"position": [[0, -0.1], ["90f", 0.9, "inout"]], "amount": [["2f", 0], ["14f", 1, "enter"], ["80f", 1], ["96f", 0, "exit"]]}}]
```
비단 컷은 컷 프레임에서 `travel`이 0.5이고 `width`가 2 이상이어야 화면을 다 덮는다. `variation`마다 결이 다르므로 컷 다음 프레임을 본다.

### 3.2 `studio.astracut.material`: 재질과 왜곡
| 기능 | 하는 일 | 자리 | 먼저 만질 값 | ms |
|---|---|---|---|---|
| `dither` | 점으로 흩어지거나(`dissolve`) 1비트 그림(`one-bit`) | `vfx` / `mods` | `amount`, `dot` 3, `front`(way·point·all), `front_px` | 0.1 |
| `halftone` | 망점, 줄 | `mods`·`vfx` | `cell` 11, `form`(round·line), `part`(dark·light), `ink` `paper` | 0.4 |
| `pixels` | 네모 칸으로 뭉개기. 계단식 | `mods`·`vfx` | `block` 36, `steps` 3, `gap`, `scatter` | 0.5 |
| `ripple` | 한 점에서 퍼지는 물결 | `mods` | `travel` 0 → 1, `push`, `wide`, `crests`, `center_x/y` | 0.5 |
| `glass` | 두꺼운 유리 렌즈 | `mods` | `width` `height` `corner`, `push` 26, `bevel` 72, `zoom` | 0.5 |
| `defocus` | 초점 밖으로 나간 층(피사계 심도) | `mods`(그룹 안) | `radius` 14(글을 못 읽게 하려면 14–26), `dim` | 0.5 |
| `warp` | 액체처럼 일렁임 | 제목 `vfx`, `mods` | `amount` 1 → 0, `push` 70, `size` 260, `light` 0(주름에 빛과 그늘. 글자가 크면 0.8) | 0.3 |
| `screen` | 화면을 카메라로 찍은 모습: 초점 띠, 그물 | 플랜·샷 `mods` | `band_y`, `band`, `blur`, `mesh` | 0.2 |
| `slit` | 글자가 한 줄에서 늘어나 선다 | 제목·카드 `vfx` | `line_at`, `lane`, `uneven`, `fade` | 0.4 |

```json
"mods": [{"mod": "studio.astracut.material/ripple", "start": "20f", "dur": "60f",
          "params": {"center_x": 0.5, "center_y": 0.5, "push": 54, "reach": 1300, "wide": 640, "crests": 1, "light": 0.35},
          "keys": {"travel": [["20f", 0], ["80f", 1, [0.25, 0.5, 0.6, 1]]]}}]
```
- **뒤에 남긴 세계는 초점 밖에 둔다.** 앞에 읽을 글이 있을 때 뒤의 글이 같은 크기로 또렷하면 눈이 갈린다. 뒤의 벽을 한 그룹에 모으고 `defocus` 20 이상, 불투명도 0.25 이하, z를 −1.5보다 멀리 둔다. 앞의 일이 끝나는 순간에만 초점을 잠깐 돌려준다.
- **화면 전체를 휘게 할 때는 그룹을 화면보다 크게 잡는다**(1920×1080이면 2240×1260). 물결은 화면 밖의 그림을 끌어온다. 여유가 없으면 가장자리 픽셀이 줄무늬로 늘어난다.
- **물결이 접히지 않게 한다.** `push × 6.28 × crests ÷ wide`를 0.6 아래로 둔다. 넘으면 그림이 조각난다 [M]. `ripple`의 기본값은 **글이 든 카드나 표 위에서 쓰는 조용한 값**이다: push 14, wide 700, crests 1, light 0, split 0(식의 값 0.13). 그대로 쓰면 접히지 않는다. 물체가 선 뒤에 시작한다. 그림이나 타일 벽을 크게 흔들 때만 push 50–55, wide 600 이상, crests 1을 적는다. 영상의 절정에서 화면 전체를 들어 올릴 때는 물결을 더 키우지 말고 **더 길게** 한다: push 136, wide 1400, crests 1, light 0.42(식의 값 0.61), 끝나기 전에 카메라가 뒤로 물러난다([R] `examples/astracut-promo`). 글이 있으면 그렇게 하지 않는다: push 40에서는 접히지 않아도 카드가 젤리처럼 부풀었다 [R]. 1.0.0 팩의 기본값(38, 260, 1.6)은 접히므로, 그 팩이 설치된 편집기에서는 세 값을 적거나 1.1.0을 설치한다. `glass`는 `push`가 `bevel`의 0.4배 아래다. `plan.py check`가 `ripple`과 `warp`를 본다(WARN `folds`).
- 점과 그물(`dither` 1비트, `screen`)은 절반 크기 미리보기에서 다르게 보인다. 원래 크기 정지 화면이나 내보내기로 판단한다.
- `halftone`은 글자 높이가 칸의 3배 이상이어야 읽힌다.

### 3.3 `studio.astracut.line`: 선 하나
`wave`: 끝이 둥근 선 하나가 웃는 입, 사인파, 목소리 막대, 이징 곡선이 된다. 모든 모양이 한 선의 높이 값이라 키로 넘어간다. 자리는 `mods`, 0.3 ms.
- 모양: `bend`(웃음), `amplitude` + `waves` + `phase`(물결), `bars` 0 → 1 + `bar_height`(막대), `voice`(목소리 선), `rise` + `x1 y1 x2 y2` + `handles`(이징 곡선).
- 그리기: `trim_start`·`trim_end` 0–1. `end_size`를 주면 점이 선을 긋는다.

```json
"mods": [{"mod": "studio.astracut.line/wave",
          "params": {"length": 1100, "thickness": 5, "amplitude": 120, "waves": 2, "end_size": 14, "ink": "#F2F2F0", "point_ink": "#F2F2F0"},
          "keys": {"trim_end": [["6f", 0], ["52f", 1, [0.5, 0, 0, 1]]]}}]
```

### 3.4 `studio.astracut.type`: 글자
split을 쓰지 않아 레이어가 하나다. 자리는 텍스트 `anim`.

| 기능 | 하는 일 | 단계 | 먼저 만질 값 | ms |
|---|---|---|---|---|
| `rise` | 글자·단어·줄이 차례로 올라온다 | in, out | `unit`, `stagger`, `length`, `distance`(em), `angle`, `curve`, `tint` | 6–8 |
| `ink-wave` | 흐린 줄에 톤이 지나가며 또렷해진다 | in, out | `stagger` 1.6, `length` 28, `blur` 12, `tint_a` `tint_b` | 17–20 |
| `count` | 제목에 적힌 숫자까지 센다 | in, combo | `length` 80, `from`, `anchor`, `tabular` | 4 |
| `type-on` | 타자. 고르지 않은 간격과 캐럿 | in, out, combo | `step` 2–4, `uneven`, `pause`, `caret`, `trail` | 4–8 |

```json
{"id": "head", "kind": "text", "text": "Your week in one page", "size": 120, "font": "Inter SemiBold", "role": "message",
 "anim": {"in": {"mod": "studio.astracut.type/rise", "dur": "46f", "params": {"unit": "word", "stagger": 7.5, "length": 31, "curve": "soft-tail", "distance": 0.9, "fade": 12}}}}
```
글자 단위(`unit: "letter"`)는 영상에 한 번이다(B20). 메시지는 단어 단위로 온다. `type-on`의 `dur`는 약 1.6 × `step` × 글자 수 + 쉼 + 30f다.

### 3.5 `studio.astracut.joins`: 넘기기
| 모양 | 컷 전환 `join`(양쪽이 클립·그룹 하나씩) | 레이어·rig `vfx` | 화면 위 `mods` |
|---|---|---|---|
| 원·상자가 열려 다음 세계가 된다 | `portal` | `portal-layer` 14 ms | `portal-fill` 5 ms(색으로 채움) |
| 잘려서 벌어진다 | `slice` | `slice-layer` 18 ms | – |
| 계단 띠가 덮는다 | `stairs` | – | `stairs-fill` 11 ms |
| 빠른 속도로 지나간다 | `through` | – | `through-cut` 12 ms(여러 레이어인 보통 샷에) |
| 충격파가 지나가며 바뀐다 | `shockwave` | `shockwave-layer` 21 ms | – |
| 빛 띠 뒤로 다음 것이 나온다 | `sweep` | `sweep-layer` 18 ms | `sweep-light` 11 ms |

`join` 전환은 13–28 ms다. `portal` 테두리는 `feather` 2–8 px여야 보인다. `hold` 단계 블록에서는 시작과 길이를 `params`의 `start`·`length`(f)로 준다. `start`가 음수면 끝에서부터 센다.

```json
"join": {"carry": "container", "from": "card", "to": "world", "mod": "studio.astracut.joins/portal", "dur": "36f"}
"mods": [{"mod": "studio.astracut.joins/through-cut", "start": "-28f", "dur": "68f", "params": {"cut": 28, "out_scale": 0.82, "in_scale": 1.5}}]
```
`through-cut`은 컷 **다음** 샷에 적고 `start` = −`cut`이다. 전환의 `dur`은 짝수로 두고 이웃 클립의 절반보다 길지 않게 한다. plan.py가 홀수를 짝수로 올리고 0.02f를 더한다.

### 3.6 `studio.astracut.motif`: 한 모양이 여러 일을 하는 부품
이어진 영상 한 편을 [film-builder.md](film-builder.md)로 만들 때 쓰는 부품이다. 모두 도형 하나를 한 번에 그린다.

| 기능 | 종류 | 하는 일 | 키를 주는 값 |
|---|---|---|---|
| `face` | generator | 두 눈과 입. 입이 막대가 되고 카드가 된다 | `open`(깜빡임), `look_x/y`, `draw`, `smile`, `melt` 0 → 1(`bar_*` 모양으로), `cam_x/y`, `zoom` |
| `wave` | generator | 소리 파형 막대 | `edge`(여기까지 나타남), `head`(재생 머리에서 튄다), `beat`, `grow`, `smear`(빠를 때 띠로 합침) |
| `card` | generator | 둥근 상자, 원, 선 테두리. 빛, 두께, 그림자를 줄 수 있다 | `width` `height` `radius` `angle` `line`, `light` `depth` `shadow` `shadow_x/y`, `cam_x/y`, `zoom` |
| `slider` | generator | 막대와 손잡이 | `value`, `press`, `show`, `cam_x/y`, `zoom` |
| `pointer` | generator | 마우스 화살표. 끝이 정확히 `x`, `y`에 선다 | `x` `y` `size`, `press`(누를 때 0 → 1 → 0), `ring`(누른 자리에서 퍼지는 고리 0 → 1), `show`, `cam_x/y`, `zoom` |
| `stroke` | generator | 양 끝에 머리가 있는 베지어 선. 재생 머리, 이징 곡선 | 점 4개 `ax…by`, `from` `upto`, `head_a/b`, `turn_a/b`, `width`, `cam_x/y`, `zoom` |
| `rule` | generator | 눈금자, 격자 | `cam_x/y`, `zoom`, `show`, `level` |
| `slice` | effect | 그림을 비스듬히 잘라 벌린다 | `gap`, `shift`, `spin`, `x`, `y` |
| `camera-blur` | effect | 카메라 속도로 만든 모션 블러 | `speed_x/y`(px/f), `grow`, `spin` |
| `select` | effect | 글자 선택 상자. 상자 안에서 글자색 `a`와 바탕색 `b`를 맞바꾼다. 글자만 든 그룹 안에 둔다 | `left` `right` |

쓰는 약속:
- 좌표는 **캔버스 가운데에서 잰 px**이고, `canvas`는 그 캔버스의 설계 높이다. film.py가 알아서 채운다. plan.py에서는 기본 1080이 맞다(1080이 아닌 세로는 직접 준다).
- **진짜 카메라(`r.cam`)가 있으면 `cam_x`, `cam_y`, `zoom`은 쉬는 값에 두고 움직이지 않는다.** 카메라 블러의 키는 `cam.flow(f)`에서 읽는다([소개 영상](../examples/astracut-promo/promo.py)의 `camblur`). 아래 두 줄은 모드 하나가 세계 전체를 그리고 영상에 카메라가 없을 때만 쓴다.
- `cam_x`, `cam_y`, `zoom`에는 영상 카메라와 **같은 함수**를 넣는다. 그러면 모드 안의 그림이 카메라와 함께 움직이면서도 어느 배율에서나 또렷하다.
- `camera-blur`의 키는 카메라의 미분이다. `d(fn, f) = fn(f+.5) − fn(f−.5)`일 때 `speed_x = −d(x)·zoom`, `speed_y = −d(y)·zoom`, `grow = d(log zoom)`. `shutter` 180.
- **카메라가 아닌 물체도 30 px/f를 넘으면 블러가 있어야 한다.** 없으면 물체가 여러 번 찍힌 것처럼 보인다. 그 물체(또는 같은 방향으로 떠나는 패널들)만 든 그룹을 만들고 그 안에 `camera-blur`를 넣는다. 그룹의 자리가 `X(f)`, 크기가 `S(f)`이면 `speed_x = d(X)/S`, `speed_y = d(Y)/S`, `grow = d(log S)`다. 블러가 잘리지 않게 둘레에 한 프레임 이동 거리만큼 여백을 둔다(예제 `nine`, `leaves`, `end`의 재생 머리).
- 빛이 벽을 지나갈 때는 타일마다 12f에 `[0.4,0,0.2,1]`로 오르고 이웃 타일은 9f 늦게 시작한다. 6f에 가파른 곡선(`[0.1,0.9,0.2,1]`)으로 올리면 첫 프레임에 4분의 3이 켜져 깜빡임으로 보인다.
- 굽히는 모드(`warp`, `ripple`)는 **글자 크기에 맞춘다.** 무늬 `size` ≈ 글자 크기의 0.7–0.85배, `push` ≈ 0.25–0.33배(그룹 안의 px. 재료 모드의 1 px는 그룹의 짧은 변 ÷ 1080). 큰 글자의 값을 작은 클립에 그대로 쓰면 가장자리가 찢어지고 획이 뭉친다.
- 섞는 양 파라미터가 없다. 켜고 끄기는 블록의 시작과 끝으로, 드나들기는 `grow`·`show`·`draw`·`upto`로 한다.
- **물체에 몸을 준다(`card` 1.2.0).** `light`는 왼쪽 위에 선 키 라이트 하나다. 면이 오른쪽 아래로 어두워지고 빛을 보는 모서리가 밝다. `depth`는 아래로 보이는 두께(px), `shadow`는 바닥 그림자의 세기다. 처음 쓰는 값: `light` 0.8–1, `depth` 화면 높이의 1–1.5 %, `shadow` 0.6, `shadow_size` 70–130, `shadow_y`가 `shadow_x`의 두 배, `shadow_ink`는 바탕색을 어둡게 한 색(호박색 바탕이면 `#7A4708`). 기본값은 모두 0이라 전과 같은 평평한 상자다.
  - 물체가 뜨면 그림자가 멀어진다: `shadow_x/y`를 높이와 같은 곡선으로 키운다. 3D 카메라에서는 `fill` 불투명도 0인 `card`(그림자만 그려진다)를 바닥 높이에 따로 두고 카드와 같은 null에 단다.
  - 화면을 꽉 채우거나 UI 안에 눕는 물체는 그 전에 세 값을 0으로 되돌린다. 안 그러면 다음 샷의 평평한 바탕과 이어지지 않는다.
  - 빛의 방향은 영상 전체에서 하나다. 글자에는 그림자를 주지 않는다.
  - 자르는 모드(`slice`)는 그림자를 물체와 함께 자른다. 잘린 그림자는 딱딱한 세로선으로 끝나 종이처럼 보인다. 몸과 그림자를 다른 그룹에 두고, 자른 뒤에는 조각마다 그림자 카드를 하나씩 둔다(예제 `cut`).
  - 기운 카메라에서 카드를 높이 띄우면(`z` 0.2) 시차 때문에 그림자가 빛 쪽으로 넘어가 보인다. `z` 0.08 아래로 띄우고 그림자 거리를 처음부터 준다.
  - 카메라가 기울어 도는 샷에서는 바닥 그림자를 **바닥과 같은 그룹 안에** 둔다. 층이 따로면 편집기가 깊이로 다시 줄을 세워 격자가 그림자 위에 그려진다.
  - 그룹 안에서는 그림자가 그룹의 가장자리에서 잘린다. 그룹을 `shadow_y + shadow_size + depth`만큼 넉넉하게 잡는다.
- 한 번 뛰는 값은 `pulse(rest, peak, at, up=9, down=15)`로 만든다: 쉬는 값에서 9f에 올라가고 15f에 돌아온다. 쉬는 값에서도 멀쩡한 그림이어야 한다.
- 깜빡임은 4f에 감고(`[0.4,0,0.6,1]`), 2f 머물고, 8f에 뜬다(`[0.35,0,0.25,1]`, `open` 1 → .06 → 1). 가속 곡선으로 3f에 감으면 한 프레임에 닫힌다.
- 30 px 간격 막대가 프레임마다 30 px씩 움직이면 멈추거나 거꾸로 가 보인다. 6 px/f를 넘으면 `smear`를 올려 같은 평균 밝기의 띠로 합치고, 느려지면 되돌린다.

```json
"mods": [{"mod": "studio.astracut.motif/card", "under": true, "params": {"fill": "#17181A", "radius": 56},
          "keys": {"width": [["0f", 80], ["22f", 1440, [0.2, 0.8, 0.15, 1]]], "height": [["0f", 80], ["22f", 796, [0.2, 0.8, 0.15, 1]]], "angle": [["0f", 45], ["18f", 0, [0.2, 0.8, 0.15, 1]]]}}]
```

## 4. 고르는 법
| 하고 싶은 말 | 먼저 볼 것 |
|---|---|
| 이 카드를 보라 | `light/rim`(멈춤) 또는 `edge`(한 바퀴) 하나 |
| 다음 세계로 들어간다 | `joins/portal`, 넘길 모양이 없으면 `join.carry: "speed"` |
| 값을 바꾸니 그림이 바뀐다 | `motif/slider` + 같은 함수로 움직이는 효과 `amount` |
| 이 도구가 화면 자체를 바꾼다 | `material/ripple` 한 번(증명 샷에만) |
| 원본에서 완성으로 | `material/dither`·`pixels`의 `amount` 1 → 0 |
| 목소리·소리 | `line/wave` `bars`, 여러 샷에 걸치면 `motif/wave` |
| 빈 바탕이 심심하다 | 먼저 구도를 고친다. 앞 샷의 세계(타일 벽, 격자)를 13–26 % 밝기로 뒤에 남긴다. 그다음 `light/canvas` 하나를 영상 전체에 |
| 도형이 평평하고 가볍다 | `motif/card`의 `light`·`depth`·`shadow`, 휘는 글자는 `material/warp`의 `light` |

## 5. 비용과 미리보기
- 효과 하나에 1080p에서 0.1–0.5 ms, 4K에서 3 ms까지다 [M]. 한 프레임의 첫 모드는 그림을 옮기는 데 1.5–3 ms를 더 쓴다. 여러 개를 쌓기보다 한 기능 안에 단계를 더 둔다.
- 글자 모드는 CPU가 글자를 그린다. 글자마다 색을 주면 23자에 170 ms까지 간다 [M]. 글자마다 색을 바꾸지 말고 `tint`를 쓴다.
- 타임라인 `mods`는 편집기의 GPU 경로에서 그대로 돈다. **`vfx`에 건 모드와 합성 단계가 있는 글자 모드(`ink-wave`)는 느린 경로로 간다** [C]. 2026-12-23 전에 빌드한 편집기에서는 카메라, null, 그룹, 트랙 매트가 하나라도 있으면 프로젝트 전체가 느린 경로다. 미리보기가 거칠고 끊길 수 있고, 내보내기는 같다. 대처는 [SKILL.md](../SKILL.md) §6.
- 스크립트가 10 ms를 넘는 프레임이 8번 이어지면 편집기가 느린 경로로 바꾼다 [C].
- 재는 법: `ASTRACUT_RENDER_PROFILE=1`을 켜고 100프레임 이상 내보낸다. 모드 있는 것과 없는 것의 시간 차를 본다.

## 6. 새 모드 만들기
### 6.1 순서
1. 파라미터를 먼저 정한다(§6.3). 키를 줄 것이 무엇인지가 모드의 모양을 정한다.
2. 셰이더와 스크립트를 쓴다. 가장 가까운 팩의 소스를 베낀다: `assets/mods/src/<팩>/`.
3. 검증하고, 30–60프레임을 내보내 한 장씩 본다. 멈춘 값(0, 1), 중간 값, 끝 프레임과 그다음 프레임을 본다.
4. ms를 잰다. 절반 크기와 4K에서도 같은 모습인지 본다.
5. 플랜에 건다. 두 번째 영상에서도 쓸 것이면 `src/`에 팩으로 옮긴다.

### 6.2 두 가지 길
**편집기가 열려 있을 때 (MCP `astracut-mods`)**: `mod_create` → `mod_write_file`(파일마다) → `mod_validate` → `editor_install_mod` → `project_cli`로 `add-filter 모드.id/기능 시작 길이` → 블록을 다시 읽고 정지 화면을 본다. 도구 설명은 [astracut-build의 mcp.md](../../astracut-build/references/mcp.md)에 있다. `editor_install_mod`는 권한을 요구하는 모드를 설치하지 않는다 [C].

**편집기 없이 (따로 떼어 놓은 실험 폴더)**: 사용자의 모드 폴더를 건드리지 않는다.
```bash
export MSYS_NO_PATHCONV=1                       # Git Bash가 /effects 같은 경로를 바꾸지 않게
export STARCUT_MODS_DIR='C:\WORK\mods' STARCUT_CONFIG_DIR='C:\WORK\cfg' STARCUT_CACHE_DIR='C:\WORK\cache' TEMP='C:\WORK\tmp' TMP='C:\WORK\tmp'
mkdir -p C:/WORK/mods C:/WORK/cfg C:/WORK/cache C:/WORK/tmp    # 그룹 캐시는 TEMP에 생긴다. 고친 모드가 옛 모습이면 비운다
python -X utf8 assets/mods/build.py --folder C:/WORK/mods/studio.name.pack    # 검증. --pack을 더하면 .acmod도 쓴다
"$ASTRACUT_EXE" cli C:/WORK/t.starcut.json new 1920 1080 60
"$ASTRACUT_EXE" cli C:/WORK/t.starcut.json add-filter studio.name.pack/feature 0 1
"$ASTRACUT_EXE" --project C:/WORK/t.starcut.json --export C:/WORK/t.mp4       # t.mp4가 이미 있으면 안 된다
```
- 폴더 `mods/<모드 id>/`가 그대로 설치된 모드다. 고치고 다시 내보내면 된다.
- 이 폴더에는 Default Mod가 없다. `in-13` 같은 이름을 쓰면 `com.astracut.default`를 복사해 넣는다.
- `log("…")`는 내보내기의 stderr에 찍힌다.
- 검증기는 셰이더와 스크립트를 번역만 하고 실행하지 않는다. 몇 프레임을 꼭 내보낸다.

### 6.3 파라미터를 정하는 법
- 움직일 수 있는 것은 모두 **float**다. 키를 받는 것은 float·int·bool뿐이다. 점은 `x`, `y` 두 개로 나눈다. `color`, `choice`, `text`, `curve`는 키를 못 받는다.
- 섞는 양 하나(`amount`, 0–1)를 꼭 둔다. 0이면 `bypass: true`를 돌려준다.
- 진행은 0–1 하나(`travel`, `position`, `progress`)로 둔다. 키 사이는 smoothstep이므로 다른 곡선은 플랜이 2프레임마다 굽는다.
- 길이는 1080 기준 px로 받고 `px = ctx.resolution[1] / 1080.0`을 곱한다. 자리는 0–1이다. 그러면 절반 크기, 1080p, 4K가 같은 모습이다 [M].
- 카드에 붙는 효과는 이름을 `center_x`, `center_y`, `width`, `height`로 짓는다. `follow`가 그 네 이름을 채운다.
- 이름에 `strength`와 `mask-…`는 쓰지 않는다. 스크립트의 예약어도 안 된다: `shared` `static` `new` `use` `with` `default` `is` `match` `package` `goto` `spawn` `thread` `sync` `void` `print` `call` `in` `as` 들(전체는 `build.py`의 `RESERVED`. 걸리면 멈춘다). `exit` `source` `time` `input` `output`은 된다. float 기본값에는 소수점을 쓴다(`0.0`).
- 색은 파라미터로 낸다. 기본값은 무채색이다.
- 쉬는 값에서 고장처럼 보이면 안 된다. 1초 동안 반쯤 사라진 글자는 깨진 렌더로 읽힌다 [M].

### 6.4 팩의 모양
`manifest.json` + `icon.png`(1024 px까지) + `*.rhai`. 다른 파일은 거부된다. 셰이더는 `manifest.json`의 `shaders`에 글로 들어간다. `src/<모드 id>/pack.py`에 파라미터를 적고 `.glsl`, `.rhai`를 두면 `build.py`가 묶는다.
```bash
python -X utf8 assets/mods/build.py line --out C:/WORK/mods --check   # 소스에서 만들고 검증
python -X utf8 assets/mods/build.py line --pack                       # .acmod까지. 먼저 pack.py의 VERSION을 올린다
```
- ID는 소문자 역도메인이고 폴더 이름과 같다. 한 계열의 기능은 팩 하나에 모은다.
- 셰이더는 `vec4 effect(vec2 uv)` 하나를 정의한다. uv (0,0)이 왼쪽 위, 색은 sRGB, 알파는 곱하지 않은 값이다. 입력 `source`는 `source(uv)`로 읽는다. 배열, 구조체, 반복문을 쓸 수 있다.
- **`source(uv).a`는 그룹 안에서만 진짜 알파다.** 영상의 맨 바깥에서는 늘 1이다 [M]. 아래 그림의 모양이 필요한 효과는 그룹 안에 건다.
- **글을 모드에 넣는 법**: 글과 그림만 담은 그룹을 판처럼 펼쳐 두고, 그 위에 건 모드가 `source(uv)`로 그 자리를 읽어 자기 물체에 입힌다. 글이 편집기에서 고칠 수 있는 채로 남는다. 테이프에 찍힌 글이 이렇게 된 작은 모드가 [examples/cargo](../examples/cargo/README.md)의 `tape_mod.py`와 `world.glsl`이다. 여러 기능을 가진 모드는 [examples/lumen](../examples/lumen/README.md)의 `lumen.film.voice/`다
- 레이어 밖으로 나가는 빛은 태그 `astracut:output-alpha`를 달고 알파를 직접 돌려준다.
- 블러는 상자가 아니라 삼각형이나 가우스로 한다. 되풀이되는 그림에 상자 블러를 쓰면 유령이 남는다 [M].
- 필름 느낌의 그레인은 `floor(time*24)`로 갱신한다. 그러면 fps가 달라도 같다. 번짐의 띠를 막는 결은 **멈춘 결**이고 크기는 5단계(±2.5/255) 이상이다. 3단계 아래는 내보내기에서 지워진다 [M]. 움직이는 결은 V4가 움직임으로 잰다.

## 7. 글자 모드에서 알아 둘 것
- 글자마다 `offset`, `scale`, `rotation`, `opacity`가 듣는다. `blur`와 `outline`은 편집기가 버린다 [C]. 글자마다 흐리게 하려면 진행을 `opacity`에 실어 합성 단계에서 푼다(`type/ink-wave`의 소스).
- 등장은 `in` 단계로 만든다. 끝나면 편집기가 보통 글자를 그리므로 비용이 없다. `combo`는 글자가 있는 내내 돈다.
- 단계보다 글자가 많으면 스스로 빨라져 끝내게 한다. 아니면 마지막에 글자가 뛴다.
- 배열을 도우미 함수에 넘기지 않는다. 글자마다 통째로 복사돼 600자에서 멈춘다 [M]. 숫자만 넘긴다.

## 8. 함정
| 보이는 것 | 까닭과 고칠 것 |
|---|---|
| 효과가 없고 메시지도 없다 | 모드가 설치되지 않았거나 꺼졌다. 팩의 기능 하나가 틀려 팩 전체가 숨었다. `mods --need`, 그다음 검증 |
| 값에 키를 줬는데 늘 100 %다 | `strength`에 줬다. 모드의 파라미터에 준다 |
| 모드를 고쳤는데 그룹 안에서 옛 그림이 나온다 | 그룹 캐시(`%TEMP%/astracut-compounds`)는 프로젝트 글자로만 구별한다. 팩의 해시를 `package_hash`에 적는다. film.py는 늘 적는다. 아니면 버전을 올린다 |
| 카드에 맞춘 빛이 어긋난다 | `follow`는 곧은 상자다. 기운 카드는 rig `mods` |
| 빛이 네모나게 잘린다 | 그룹의 그림 끝에서 잘렸다. 그룹에 여백을 두거나 샷 `mods`로 옮긴다 |
| 가는 선이 겹으로 보이고 가운데가 비었다 | 예전 AstraCut이 그룹 안 generator의 부드러운 가장자리를 검정과 섞는다. 그 버전에서는 4 px보다 가는 선과 바탕색 테두리를 그룹에 넣지 않는다. 고친 버전에서는 선이 밝아지므로 색을 다시 고른다 |
| 넓은 그룹의 글자와 그림이 쉴 때도 흐리다 | 예전 AstraCut은 캔버스보다 넓은 그룹을 캔버스 폭으로 줄였다가 다시 키운다. 가장자리가 2 px보다 넓으면 그룹을 캔버스 폭 안으로 나눈다 |
| 잔상이 없다 | 그룹 안에는 앞 프레임 기록이 없다. 샷 `mods`에 둔다 |
| `has a default value outside its kind or range: 0` | float 기본값이 `0`이다. `0.0`으로 |
| `the Rhai bundle needs icon.png`, `Manifest id must match its folder` | 아이콘, 폴더 이름 |
| `Unknown variable: source` | `texture(source, uv)` 대신 `source(uv)` |
| `Function not found: * ((), f64)` | `ctx`나 파라미터 이름의 철자 |
| 미리보기와 내보내기가 다르다 | px를 해상도로 나누지 않았다(§6.3). 점·그물은 원래 크기로 본다 |
| 영상이 갑자기 한 프레임 비었다 | 모드가 아니라 시각이다. `python -X utf8 scripts/timecheck.py PROJECT.starcut.json` |
