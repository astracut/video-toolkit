# 텍스트·타이포그래피 레시피 (측정 검증)

`$EXE` = 스테이징된 실행 파일(예: `%LOCALAPPDATA%\AstraCut\MCP\bin\live-<sha>\starcut.exe`). `P` = 프로젝트 `.starcut.json` 경로. Git Bash에서는 `MSYS_NO_PATHCONV=1`을 붙인다(없으면 `/overlays/...`가 Windows 경로로 바뀐다).
따로 적지 않은 수치는 모두 내보낸 mp4를 numpy로 잰 값이다. 기본 조건: 검은 배경, `Inter`, 밝기 임계값 128. `fs` = `font_size`.

## 핵심 요약 (자주 틀리는 것)
1. `add-text` 결과는 반투명 검은 상자(`background [0,0,0,160]`)를 달고 화면 아래(`position_y 0.7`)에 놓인다. 만들자마자 `background [0,0,0,0]`과 `position_y`를 고친다.
2. `set`은 오버레이 **인덱스**(`/overlays/N/...`), `key`는 텍스트 **ID**를 받는다. 새 프로젝트의 첫 텍스트 = ID 3, 인덱스 0.
3. 없는 글꼴 이름은 오류 없이 Arial이 된다. `"Inter Bold"`, `"Inter Regular"`, `"Inter-Bold"`는 없는 이름이다. 700 굵기 = `Inter` + `bold true`.
4. 한국어는 `Pretendard` 또는 `Malgun Gothic`. `Noto Sans KR`은 가늘게 나온다.
5. `font_size`는 캔버스와 무관한 출력 px(줄 상자 높이)다. 외곽선·그림자 크기는 fs에 비례한다.
6. JSON 객체 값(`spans`, `fill_gradient`, `animations`, `text_path`)과 줄바꿈은 `script` 파일로 못 넣는다. MCP `project_cli`, argv 직접 호출, Python 파일 편집(§12) 중 하나를 쓴다.
7. `spans`는 색만 바꾼다. 단어별 굵기는 오버레이 두 개로 나눈다(§5).
8. `enter`/`exit` 길이 = `min(motion_time, duration/2)`. `animations.in`이 있으면 `enter`는 무시된다. `set`으로 넣은 틀린 builtin 이름은 조용히 아무것도 안 한다.
9. `curve`는 구간 **시작** 키에 건다. `keyframes/K`의 K는 배열 위치이므로 키를 다 넣은 뒤 건다.
10. `Inter`는 실행 파일 옆 `fonts\`나 설치된 글꼴에서 읽는다. 첫 렌더에서 Arial 폴백인지 확인한다(§2).
11. 글자별·단어별 등장(Range Selector)은 Mod `text-range-animator`를 `animations.in`의 `source.mod`로 `set`하면 헤드리스에서도 렌더된다(§8.1, 렌더 확인). 텍스트 블러 인은 Mod `legacy-blur`를 `vfx.in`에(vfx Builtin Blur는 무효).
12. 텍스트 오버레이도 `track_matte`를 받는다. 도형 사각형을 매트로 쓰면 "선 뒤에서 올라오는" 마스크 라이즈가 된다(§8.2).

## 0. 실행 경로

| 경로 | 형태 | JSON 객체·줄바꿈 | 비고 |
|---|---|---|---|
| MCP `project_cli` (주 경로) | 명령 = 문자열 배열 `["set","/overlays/0/font_size","96"]` | 됨 (따옴표 유지) | GUI가 MCP 연결로 열려 있어야 한다. 편집 batch마다 최신 `revision`. `script`·`export`는 없다. mcp.md 참고 |
| headless argv | `MSYS_NO_PATHCONV=1 "$EXE" cli P.starcut.json set /overlays/0/font_size 96` | 됨 (작은따옴표로 감쌈) | 호출마다 저장 |
| `script FILE` | `"$EXE" cli P.starcut.json script steps.txt` (한 줄에 한 명령) | 안 됨 | 원자적: 한 줄이라도 실패하면 아무것도 저장 안 됨 |
| Python 파일 편집 | §12 | 됨 | 객체 여러 개를 한 번에 |

MCP 호출 모양:
```json
{"project":"C:/abs/P.starcut.json","revision":"<마지막 응답의 revision>","commands":[["add-text","Ship faster","0","3"],["set","/overlays/0/font_size","96"]]}
```
- 위 예시의 `/overlays/0`은 텍스트가 없는 프로젝트 기준이다. 새 텍스트의 인덱스 = 추가 전 `/overlays` 길이.
- 숫자, 숫자 배열, 한 단어 값은 세 경로에서 똑같이 쓴다. 아래에 script 줄로 적은 `set /overlays/0/font_size 96`은 MCP `["set","/overlays/0/font_size","96"]`, argv `"$EXE" cli P set /overlays/0/font_size 96`과 같다.
- `set`은 값을 먼저 JSON으로 읽고, 실패하면 그 단어를 문자열로 저장한다. 그래서 `set /overlays/0/font Inter`, `set /overlays/0/enter Fade`는 따옴표 없이 된다.
- 여러 단어 값: script는 `"Inter SemiBold"`처럼 큰따옴표로 묶는다(따옴표는 지워지고 단어만 묶인다). 묶지 않으면 첫 단어만 저장되고 오류도 없다(`font Inter Display` → `"Inter"`). MCP는 배열 원소 하나 `"Inter SemiBold"`, argv는 JSON 문자열 `'"Inter SemiBold"'`.
- script 제약: `"`는 토글로만 쓰이고 지워진다. 이스케이프가 없다. 숫자 배열은 공백 없이(`[255,255,255,255]`). 문자열 키가 있는 JSON은 어떤 따옴표 변형으로도 안 된다. 다른 문서의 우회법(구조체를 필드 순서대로 쓴 숫자 배열, serde 배열 형식)은 텍스트 필드에서 시험하지 않았다.
- 새 프로젝트: `"$EXE" cli P.starcut.json new 1920 1080 60` → 트랙 id 1, 2. `add-text "TEXT" START DUR` → `{"text":ID}`. 새 텍스트는 `/overlays` 끝에 붙는다.
- id는 트랙·에셋·클립·텍스트가 함께 쓰는 카운터에서 나온다. 새 프로젝트에 텍스트만 넣으면 3, 4, 5…이고, 그 사이에 import·클립 등을 만들면 건너뛴다. `key`에는 `add-text` 출력의 ID를 쓴다.
- 확인: `info`는 `texts:[{id,start,duration,text}]`만 준다(경계 없음). 인덱스 내용은 `get /overlays/N`.
- 내보내기: `"$EXE" --project P.starcut.json --export OUT.mp4`. 텍스트만 있어도 된다(1080p 6.5초 영상에 약 5초 걸림). `OUT.mp4`가 이미 있으면 `Output already exists`로 실패하므로 먼저 지운다.
- 프레임 추출: `ffmpeg -v error -i OUT.mp4 -vf "select=eq(n\,N)" -fps_mode passthrough -frames:v 1 fN.png`

## 1. add-text 기본값

| 필드 | 기본값 | 처리 |
|---|---|---|
| `background` | `[0,0,0,160]` | 상자가 실제로 그려진다 → `[0,0,0,0]` |
| `position_y` | `0.7` | 1080p "H" 중심 y 916.5 |
| `font_size` | 48 | px |
| `font` | `""` | = Arial |
| `color` | 흰색 | |
| `shadow_color` | `[0,0,0,0]` | 알파 0 = 그림자 꺼짐 |
| `motion_time` | `0.5` | enter/exit 길이 |
| `position_z`, `glow_color` | JSON에 없음 | `get` → `nothing at /overlays/0/position_z`. `set`은 된다 |

시작 블록(새 프로젝트라 인덱스 0):
```
add-text "Ship faster" 0 3
set /overlays/0/background [0,0,0,0]
set /overlays/0/position_y 0
set /overlays/0/font "Inter SemiBold"
set /overlays/0/font_size 96
```
MCP: `[["add-text","Ship faster","0","3"],["set","/overlays/0/background","[0,0,0,0]"],["set","/overlays/0/position_y","0"],["set","/overlays/0/font","Inter SemiBold"],["set","/overlays/0/font_size","96"]]`

## 2. 글꼴 (`/overlays/N/font` = 패밀리 이름 문자열)

Inter 굵기 (fs100 "H", 가운데 높이 획 폭 px / 밝은 픽셀 수):

| 값 | 굵기 | 측정 |
|---|---|---|
| `Inter Thin` | 100 | 42 / 316 |
| `Inter ExtraLight` | 200 | 43 / 530 |
| `Inter Light` | 300 | 45 / 831 |
| `Inter` | 400 | 47 / 1177 |
| `Inter Medium` | 500 | 48 / 1321 |
| `Inter SemiBold` | 600 | 50 / 1572 |
| `Inter` + `set /overlays/N/bold true` | 700 | 51 / 1760 |
| `Inter ExtraBold` | 800 | 52 / 1944 |
| `Inter Black` | 900 | 54 / 2206 |

- `""`와 없는 이름은 Arial로 렌더된다. 오류·경고가 없고 값도 그대로 저장된다.
- **폴백 검사**: fs100 "H"가 bbox 50x64 / lit 1352면 Arial이다(720p). Inter는 획 47 / lit 1177.
- Inter는 실행 파일 옆 `fonts\Inter-*.ttf`나 설치된 글꼴에 있어야 한다. 저장소의 `assets\fonts\Inter`는 빌드에 따라 읽히지 않는다(`live-821cbb0b1c35`는 Arial로 그렸다 [R]). 실행 파일만 다른 곳으로 옮기면 `fonts` 폴더도 같이 옮긴다. 없으면 말없이 Arial이다.
- Windows·사용자 설치 글꼴은 패밀리 이름으로 된다: `Arial`, `Segoe UI`, `Malgun Gothic`(= `맑은 고딕`, 픽셀 동일), `Pretendard`, `Pretendard SemiBold`, `Pretendard ExtraBold`, `Pretendard` + `bold true`, `Noto Sans KR`.

한국어 ("한글 가나다", fs120 @1080p):

| 글꼴 | lit px | bbox | 판단 |
|---|---|---|---|
| `Pretendard` | 9137 | 455x88 | 권장. 라틴도 Inter와 비슷(fs200 H 92x119 vs Inter 93x120) |
| `Pretendard SemiBold` | 12792 | 455x89 | 됨(Pretendard 폭 455. 이름이 틀려 폴백되면 맑은 고딕 폭 470~473) |
| `Pretendard` + bold / `Pretendard ExtraBold` | 14404 / 16312 | | 더 굵은 한글 |
| `Malgun Gothic` | 7663 | 473x85 | 됨 |
| `Inter` 또는 `""` | 7482 / 7633 | 470x85 | 한글은 Inter → arial → malgun 순 글자별 폴백으로 맑은 고딕이 된다. 두부(□)는 안 나온다 |
| `Noto Sans KR` | 4079 | | 가변 글꼴의 가는 기본 인스턴스가 그려진다. 피한다 |

- 한글 글꼴 이름이 틀려도 한글은 맑은 고딕으로 그려진다(오류 없음). 그래서 "글자가 나왔다"로는 확인이 안 된다. 위 표처럼 bbox 폭·밝은 픽셀 수로 확인한다.
- "Hello 한글"처럼 섞어도 `Inter`에서 정상이다.
- `italic true`: 합성 기울임(fs100 H 폭 47 → 60). `underline true`: 기준선 아래로 잉크가 약 18 px(fs100) 늘어난다.
- `case`: `AsTyped|Upper|Lower|Title` ("hello" Upper → HELLO, "hello world" Title → "Hello World").

## 3. 크기·위치·간격

| 필드 | 단위·부호 | 측정 |
|---|---|---|
| `font_size` | 출력 px = 줄 상자 높이(ascent+descent). 캔버스와 무관 | fs100 H 대문자 높이 60 px (1080p·720p·360p 모두), fs200 → 120 |
| `position_x`, `position_y` | 블록 중심 = `(W/2·(1+x), H/2·(1+y))`. 1.0 = 캔버스 절반, +y 아래 | 1080p (0,0) → 중심 (958,538.5), (0.5,-0.5) → (1438,268.5) |
| `rotation` | 도, 시계방향 | "L" 90° → "Γ" |
| `anchor_x`, `anchor_y` | 회전 중심. 텍스트 중앙에서 프로젝트 px(+x 오른쪽, +y 아래). 회전 중 고정점 | rot 90 + anchor_x 200 → 중앙 (+200,-200); anchor_y 200 → (+200,+200) |
| `stretch_x`, `stretch_y` | 배수 | 2 → 폭 47→96, 높이 60→120 |
| `letter_spacing` | 글자 사이마다 fs/20 단위(값 20 = 간격 +1·fs. em이 아니라 fs 기준) | "HH" fs100: 0 → 획 간격 62, 20 → 162(+1·fs), -5 → 전체 폭 109→84 |
| `line_spacing` | 줄 간격 = fs·(1+ls/20) (줄 높이 배수 L → ls = 20·(L−1)) | "H\nH" fs100: 0 → 100, 20 → 200 |
| `align` | `Left` / `Center` / `Right` = 블록 안 줄 정렬. 블록 중심은 그대로 | "H\nHH": Left → 두 줄 시작 x585, Right → 끝 x693 |

- 글자 기하(Inter): 대문자 높이 = 0.60·fs, 기준선 = 블록 중심 + 0.30·fs. Arial 대문자 = 0.64·fs.
- (1,1)이면 텍스트 중심이 오른쪽 아래 모서리에 온다.
- 줄바꿈은 JSON 문자열을 직접 넣을 때만 된다(측정: 2줄, 줄 간격 = fs):
  - MCP: `["set","/overlays/0/text","\"Line one\\nLine two\""]`
  - argv: `MSYS_NO_PATHCONV=1 "$EXE" cli P set /overlays/0/text '"Line one\nLine two"'`
  - script의 `"a\nb"`는 글자 그대로 `a\nb`(백슬래시+n)로 저장된다.

### 놓는 자리와 순서
- 텍스트는 트랙과 상관없이 같은 타임라인의 **모든 클립 위**에 그려진다(깊이가 같을 때). 글 위에 무엇을 올리려면 글을 그룹에 넣는다([keys-curves.md](keys-curves.md) §8).
- 그룹 안의 텍스트는 자기 그림 안에 있어야 한다(`|x|` ≤ 폭/2, `|y|` ≤ 높이/2). 밖에 두면 프로젝트가 열리지 않는다. 화면 밖으로 보내려면 글이 든 그룹을 움직인다.
- 자간을 −0.035 em까지 줄이면 단어 사이가 붙는다. 보통 칸 대신 U+2005 + U+200A를 넣는다(보통 칸의 1.3–1.4배).

## 4. 색·배경 알약·외곽선·그림자·글로우

| 필드 | 값·단위 | 측정 |
|---|---|---|
| `color`, `background` | `[r,g,b,a]` 0~255 | color 알파 128 → 최대 픽셀 129. `opacity 0.5`도 129 |
| 배경 상자 크기 | 줄 상자(가로 advance, 세로 fs) + 사방 약 0.3~0.33·fs 여백 | fs100 "H" → 124x164; fs60 "Hello World" → 312x96 |
| `background_radius` | 0..1. 1 = 모서리 반지름이 상자 높이 절반(양끝 반원 알약) | 312x96 상자: 모서리 픽셀 검정, 양끝이 r=48 반원과 일치. 0.5 = 둥근 모서리 |
| `stroke_color` + `stroke_width` | 외곽 두께 px = fs·stroke_width/100·0.15 | fs100: 20 → 잉크 밖 3~4 px, 100 → 15~17 px |
| `shadow_distance`, `shadow_blur` | fs 대비 % | fs100 d50 → 50 px 이동. blur 20 → 가장자리 약 ±6 px 퍼짐 |
| `shadow_angle` | 도, 오른쪽에서 시계방향 (0 = 오른쪽, 90 = 아래) | d20 a45 → (+14,+14) |
| `shadow_color` | 알파 0이면 꺼짐 | |
| `glow_color` | 알파 > 0이면 켜짐 | |
| `glow_intensity`, `glow_range`, `glow_blur` | 0..100, 기본 50 | fs100, 잉크 밖 후광 길이: range 0/50/100(blur 50) → 29/38/47 px; blur 0/50/100(range 100) → 23/47/69 px. intensity 30 vs 100 → 가장자리 5 px 지점 G 186 vs 242 |
| `glow_style` | `Outward` / `Inward` / `Both` / `Rays` | Inward = 글자 안만 물듦. Both = 안+밖. Rays = 빛줄기, range 50 Rays가 range 100 Outward보다 멀리 감 |
| `glow_x`, `glow_y` | -100..100 | glow_x 100 → 후광 중심이 오른쪽으로 30 px (fs100) |

알약 라벨:
```
set /overlays/1/font "Inter Medium"
set /overlays/1/font_size 36
set /overlays/1/background [99,102,241,255]
set /overlays/1/background_radius 1
```
그림자·글로우:
```
set /overlays/0/shadow_color [0,0,0,160]
set /overlays/0/shadow_blur 20
set /overlays/0/shadow_distance 6
set /overlays/0/shadow_angle 90
set /overlays/2/glow_color [99,102,241,255]
set /overlays/2/glow_intensity 60
set /overlays/2/glow_range 40
set /overlays/2/glow_blur 60
```
텍스트 VFX 스택(`/overlays/N/vfx`)·트랙 매트·블러는 effects.md 참고.

## 5. 채우기 그라디언트·spans·단어별 굵기

### fill_gradient (`color`를 덮어씀)
`axis` = 텍스트 상자 정규 좌표(0..1, y 아래) 두 점. `kind`는 소문자 `linear|radial|angular|diamond`. stop 2~16개, `position` 0..1 증가.
- MCP: `["set","/overlays/0/fill_gradient","{\"kind\":\"linear\",\"axis\":[[0,0],[1,0]],\"stops\":[{\"position\":0,\"rgba\":[255,0,0,255]},{\"position\":1,\"rgba\":[0,0,255,255]}]}"]`
- argv: `MSYS_NO_PATHCONV=1 "$EXE" cli P set /overlays/0/fill_gradient '{"kind":"linear","axis":[[0,0],[1,0]],"stops":[{"position":0,"rgba":[255,0,0,255]},{"position":1,"rgba":[0,0,255,255]}]}'`
- 측정: 왼쪽 열 [245,1,5], 오른쪽 [4,0,245]. 세로 `[[0,0],[0,1]]` 흰색→인디고: 한글 R값이 위 232 → 아래 131(그라디언트 없으면 160 일정).
- 옛 형식 `style:{"name":"g","gradient":[[255,0,0,255],[0,0,255,255],0]}`도 같은 결과.

### spans (글자 범위 색)
글자 인덱스, `start` 포함·`end` 미포함. **색만** 된다.
- MCP: `["set","/overlays/0/spans","[{\"start\":6,\"end\":11,\"color\":[255,0,0,255]}]"]`
- argv: `MSYS_NO_PATHCONV=1 "$EXE" cli P set /overlays/0/spans '[{"start":6,"end":11,"color":[255,0,0,255]}]'`
- 측정: "Hello World"에서 "World"만 빨강.

### 단어별 굵기 = 오버레이 두 개
spans에 `bold`를 넣으면 거부된다. 단어마다 텍스트를 따로 만들고, 실제 글꼴 파일의 advance로 x를 계산한다. 같은 `font_size`·`position_y`, 한 줄.
- `left = W/2·(1+x0) − (adv(단어1+" ") + adv(단어2))/2` (x0 = 줄 전체 중심, 측정 예는 0)
- 단어 중심 = `left + 앞부분 advance + adv(단어)/2` → `position_x = 중심/(W/2) − 1`

```python
import os
from PIL import ImageFont
F = os.environ["ASTRACUT_FONTS"]           # Inter-*.ttf가 있는 폴더 (편집기 옆 fonts\ 폴더도 된다)
def adv(ttf, fs, s):                       # AstraCut px 크기 = fs·1000/(ascent+descent @1000)
    a, d = ImageFont.truetype(ttf, 1000).getmetrics()
    return ImageFont.truetype(ttf, fs*1000/(a+d)).getlength(s)
W, fs, x0 = 1920, 80, 0.0
reg, blk = F + r"\Inter-Regular.ttf", F + r"\Inter-Black.ttf"
a1, a1s, a2 = adv(reg, fs, "Ship"), adv(reg, fs, "Ship "), adv(blk, fs, "faster")
left = W/2*(1+x0) - (a1s + a2)/2
px = lambda c: c/(W/2) - 1
print(px(left + a1/2), px(left + a1s + a2/2))   # -0.114583 0.08125
```
```
add-text "Ship" 0 3
set /overlays/0/font Inter
set /overlays/0/font_size 80
set /overlays/0/background [0,0,0,0]
set /overlays/0/position_y 0
set /overlays/0/position_x -0.114583
add-text "faster" 0 3
set /overlays/1/font "Inter Black"
set /overlays/1/font_size 80
set /overlays/1/background [0,0,0,0]
set /overlays/1/position_y 0
set /overlays/1/position_x 0.08125
```
측정: advance "Ship " 156, "Ship" 137, "faster"(Black) 201 px. 단어 사이 x914→937(예측 914→938, ±1 px), 전체 잉크 x784~1135, 중심 959.5.

## 6. enter/exit 프리셋 (옛 방식, 한 단어 값)
- 값: `None|Fade|SlideUp|SlideDown|SlideLeft|SlideRight`. 예: `set /overlays/1/enter SlideUp`, `set /overlays/1/exit Fade`, `set /overlays/1/motion_time 0.4`.
- 길이 = `min(motion_time, duration/2)`: 1 s 텍스트에 2.0 → 0.5 s에 끝남. 4 s 텍스트에 2.0 → 2 s 페이드인 + 2 s 페이드아웃.
- `Fade`: 선형(p 0.2에서 53/255).
- 슬라이드: 프레임 크기의 0.12만큼 움직이며 동시에 선형 페이드. 등장 오프셋 = `0.12·dim·(1−p)²`(ease-out). dim = 위아래 슬라이드는 프레임 높이, 좌우 슬라이드는 프레임 폭.
  - `SlideUp` 720p: p 0.2/0.4/0.6/0.8 → 끝 위치보다 +55/+31/+14/+3 px 아래, 최대 밝기 52/103/153/204.
  - `SlideUp` = 아래에서, `SlideDown` = 위에서, `SlideLeft` = 오른쪽에서(1280: p 0.2에 +98 px), `SlideRight` = 왼쪽에서.
- `exit Fade`: 마지막 motion_time 동안 선형.

## 7. 내장 애니메이션 (`/overlays/N/animations`)
`in`, `out`, `combo` 세 단계. `duration`은 초. live 에디터 없이 headless 내보내기에서도 렌더된다.
- MCP: `["set","/overlays/0/animations","{\"in\":{\"source\":{\"builtin\":\"Typewriter\"},\"duration\":0.5},\"out\":{\"source\":{\"builtin\":\"Fade\"},\"duration\":0.3},\"combo\":{\"source\":{\"builtin\":\"Pulse\"},\"duration\":1}}"]`
- argv: `MSYS_NO_PATHCONV=1 "$EXE" cli P set /overlays/0/animations '{"in":{"source":{"builtin":"Typewriter"},"duration":0.5},"out":{"source":{"builtin":"Fade"},"duration":0.3},"combo":{"source":{"builtin":"Pulse"},"duration":1}}'`
- MCP 대안(프레임 단위, 텍스트 ID): `editor_edit`의 `edits` 원소 `{"op":"set_text_effect","text":6,"phase":"in","effect":{"builtin":"Typewriter"},"duration_frames":30}` → `animations.in {"duration":0.5,...}`로 저장. combo에서 `duration_frames`를 빼면 텍스트 길이. `"effect":null`은 그 단계를 지운다. mcp.md 참고.
- 이름: in/out = `Fade, Slide up, Slide down, Slide left, Slide right, Typewriter, Word reveal, Bounce, Elastic, Fly through, Explode`. combo = `Pulse, Wiggle, Float, Blink, Wave`.
- `animations.in`이 있으면 옛 `enter`는 무시된다(SlideUp을 준 알약이 첫 프레임부터 제자리·불투명).
- 배경 상자는 애니메이션되지 않는다: Typewriter 알약은 상자가 첫 프레임부터 다 보이고 글자만 찍힌다.

in (D = 0.5 s, 60fps, p = 진행률):

| 이름 | 모양 |
|---|---|
| `Fade` | 선형. duration 0.25 → 0.1/0.2/0.3 s에 0.4/0.8/1.0 |
| `Typewriter` | 보이는 글자 수 ≈ floor(p·N), p·N이 정수인 경계에서 1 적을 수 있다. 글자 k는 t ≈ k·D/N에 0~1프레임 늦게 뜬다. N=10, D=0.5 s @60fps: p 0.2/0.4/0.6/0.8/1 → 2/4/5/7/10글자, 첫 글자 프레임 4(p≈0.13). 글자는 제자리(줄 재배치 없음), 처음부터 불투명. 타자 속도 = N/D 글자/초 |
| `Word reveal` | 단어가 하나씩: 4단어, p 0.2/0.4/0.6/0.8/1 → 0/1/2/3/4단어 |
| `Bounce` | 0에서 커짐: p 0.2/0.4/0.6/0.8/1 → ×0.32/0.92/0.78/0.97/1 |
| `Elastic` | ×1.13/1.05/1.0/1.02/1 |
| `Fly through` | 글자별로 시차를 둔 큰 줌인. 초반은 프레임마다 크기가 튄다(p 0.2 높이 ×9.2, p 0.233 ×3.2). 이후 p 0.4/0.6/0.8/1 → ×2.10/1.32/1.03/1. 초반 타이밍에 기대지 않는다 |
| `Explode` | 흩어진 글자(bbox 535x322 vs 최종 355x60)가 모이며 페이드인 |

out: `Fade` 0.3 s → out 구간 0.05/0.1/0.15/0.2/0.25 s에 최대 밝기 214/171/128/86/44(선형). `Slide up` → p²로 위로 이동(720p p 0.5에 −22 px) + 페이드.

combo (`duration` = 주기):

| 이름 | 모양 (duration 1 s) |
|---|---|
| `Pulse` | 크기 최대 약 +7% |
| `Wiggle` | 회전 흔들림("HH" bbox 높이 60→72) |
| `Float` | y ±10 px 사인, 아래로 먼저(0.2~0.3 s +10, 0.7~0.8 s −10) |
| `Blink` | 불투명도 35% ↔ 99% |
| `Wave` | 글자별 세로 물결 약 ±18 px |

## 8. 모드 텍스트 효과 (MCP `editor_text_effects`)
live 에디터가 MCP로 열려 있을 때만 쓴다. `editor_text_effects {"project":"C:/abs/P.starcut.json"}` →
`{"builtin":{"in":[..],"out":[..],"combo":[..]},"installed":[{feature,mod_id,name,phases,default_duration_seconds,params:[{id,type,default,min,max,interpolation,keyframes,name,options?}]}]}`
- 이 빌드의 설치 목록(51개): `com.astracut.default`의 `in-01..in-24`, `out-01..out-17`, `spam-*`, `text-spam-*`, `legacy-text-*`, `text-elastic`, `text-explode`, `text-range-animator`, `text-neon`; `com.astracut.director`의 `counter`. 표시 이름은 한국어(예: `in-10` = 타자기, `out-11` = 카메라 쪽으로 커짐).
- `text-range-animator`: 단위 `grapheme|word|line|all`, `range_start/end/offset/softness`, 순서 `forward|reverse|random`, `overlap`, easing `linear|in|out|in-out|bounce|elastic`, `offset_x/y`(px), `start_scale`, `rotation`, `start_opacity`.
- `text-neon`: radius 1..100, strength 0..8, tint rgba, frequency, pulse. `counter`: first, last, finish, comma.
- 정확한 param id·범위·`phases`는 응답의 `params`에서 읽는다.
- 적용(저장 구조만 확인, 렌더 미확인): `editor_edit`의 `edits` 원소 `{"op":"set_text_effect","text":13,"phase":"combo","effect":{"mod_id":"com.astracut.default","feature":"spam-01","params":{"word":1}}}` → `source.mod`로 저장, 안 준 파라미터는 기본값.
- `editor_edit`는 틀린 builtin 이름을 거부한다: `Edit 1 failed: Unknown built-in effect for this phase. Call editor_text_effects`.

### 8.1 `set`으로 모드 애니메이션 넣기 (MCP 없이, 렌더 확인)
`/overlays/N/animations`의 `source`에 `{"mod":{…}}`를 직접 넣는다. 키 이름은 애니메이션 안에서는 소문자 `mod`, vfx·`/effects` 안에서는 `Mod`다. `package_hash`·`version`은 사용자 프로필의 Default Mod 0.1.5 값이다(다른 프로필에서는 바뀔 수 있음).
```
MSYS_NO_PATHCONV=1 "$EXE" cli "$P" set /overlays/0/animations '{"in":{"source":{"mod":{"mod":"com.astracut.default","feature":"text-range-animator","name":"범위 애니메이터","mod_name":"Default Mod","version":"0.1.5","package_hash":"f7eb6c7eb4b47ec9535fbbc60b692103ec26ce5bd9ac32382cc1f76ef2a26d9d","params":{"by":"grapheme","overlap":0.3,"easing":"out","offset_y":40.0,"start_scale":0.6,"start_opacity":0.0}}},"duration":0.8}}'
```
- 결과(caps T3): 글자가 차례로 올라온다(f6 "Pe", f15 "Per-c", f36 "Per-char ris"). plan.py 렌더(look-b, 960): `range` grapheme 40f가 글자별로 올라왔고, `in-13`(순차 스태거, `by` word)이 단어별로 들어왔다.
- 다른 feature: `in-09` 블러 리빌(반경 작음, caps T4), `in-13` 순차 스태거, `in-11`, `text-elastic`, `text-explode`, `out-10/11`. 파라미터 `by` grapheme/word/line/all, `order`, `overlap`, `easing` linear/in/out/in-out/bounce/elastic, `offset_x/y`, `start_scale`, `rotation`, `start_opacity`.
- 블러 인: vfx `{"in":[{"id":1,"start":0,"duration":0.2,"source":{"Mod":{… "feature":"legacy-blur","name":"블러","params":{"strength":1.0}}},"strength":1,"enabled":true}],"out":[],"hold":[],"lead":0,"tail":0}`. 반경이 작다(텍스트 vfx Builtin Blur는 무효라 이것뿐). 강한 초점 인은 글자를 PNG로 만들어 vfx Blur 키(effects.md §3.3).
- 카운터: `com.astracut.director`의 `counter`(first, last, finish, comma)는 렌더 미확인이고 caps 조사에서는 설치 목록에 없었다. 확인된 방법은 값마다 짧은 텍스트 오버레이를 바꿔 끼우는 것(plan.py `counter`, look-all에서 $0 → $12,480 확인: f6 $0, f16 $1,683, f55 $10,084, f112 $12,480). 숫자 폭이 바뀌므로 왼쪽·오른쪽 정렬로 둔다.

- `studio.astracut.type`(astracut-saas-motion에 들어 있음): `rise`(단어·글자 등장), `ink-wave`(색이 지나가며 들어옴), `type-on`(타자기와 캐럿), `count`(숫자). 텍스트 하나로 되고 끝나면 비용이 없다. 파라미터는 [mods.md](../../astracut-saas-motion/references/mods.md) §3.4.
- 텍스트 애니메이션의 파라미터 키(`params` 곁의 `keyframes`)는 직선으로 이어진다. 효과 블록의 키는 smoothstep이다.

### 8.2 트랙 매트 (텍스트 대상)
`/overlays/N/track_matte` = `{"source":<도형 CLIP id>,"kind":"alpha"}`. source는 자동으로 숨는다.
- 렌더 확인(look-b f10–f40, 960): 사각형 아래 끝을 글줄 중심에 두면 "Masked line" 아래 절반이 잘린 채 단어가 올라왔다. 매트 하나를 단어 오버레이 여러 개가 같이 쓴다.
- plan.py `"anim": "rise-blur"`: 단어로 나누고 5/7/6/8f 간격, 36 px(1920 기준) 12f `out-soft` 상승 + 8f 페이드 + `legacy-blur` in + 사각형 매트(`edge` = 글자 크기 대비 아래 끝 위치, 기본 0.62).

### 8.3 텍스트 위 빛 띠(LightSweep)
vfx `hold`에 Builtin `LightSweep`(effects.md §4.3, `center_x`는 글줄 상자 %). 빛을 더하는 효과라 **흰 글자에서는 안 보인다**(look-b "Shine text" 흰색 52 px, `sweep_intensity` 200: 확대해도 띠 없음, 렌더 확인. caps T2는 "흰 글자에서 약함"). 색 글자나 `fill_gradient` 글자에 쓴다(caps T2: 그라데이션 글자에서 f36/f60 보임).

## 9. 텍스트 키프레임·곡선
`key TEXT_ID TIME PROPERTY VALUE`. TIME = 타임라인 초, 텍스트 시작 기준으로 저장(1.5 s에 시작한 텍스트에 `key ID 1.5 ...` → `time:0.0`). 같은 시각 키는 한 객체로 합쳐진다(scale+opacity → `channels:17`, z+x → `2052`). 마지막 키 뒤는 그 값 유지. MCP: `["key","3","0","scale","0.8"]`.

| CLI 속성 | JSON 필드 | bit | 단위 | 측정 (0.5 s, 720p) |
|---|---|---|---|---|
| `scale` | `scale` | 1 | × font_size | 0.8→1 (곡선 표 참고) |
| `rotate_z` | `rotation` | 2 | 도, 시계방향 | |
| `x` | `position_x` | 4 | 캔버스 반폭 | −0.5→0.5: 중심 318.5→638.5→937.5 (선형) |
| `y` | `position_y` | 8 | 캔버스 반높이, +아래 | |
| `opacity` | `opacity` | 16 | 0..1 | 0→1: 중간 최대 128 |
| `rotate_x` | `pitch` | 32 | 도, + = 위 가장자리가 가까워짐 | 60 → 높이 33 |
| `rotate_y` | `yaw` | 64 | 도, + = 오른쪽 가장자리가 가까워짐 | 60 → "HHHH" 폭 232→127, 오른쪽이 큼 |
| `pivot_x` | `anchor_x` | 128 | 프로젝트 px | rot 90 + 0→200: 중심 (640,358)→(833,164) |
| `pivot_y` | `anchor_y` | 256 | 프로젝트 px | |
| `width` | `stretch_x` | 512 | 배수 | 1→2: 폭 48→95 |
| `height` | `stretch_y` | 1024 | 배수 | |
| `z` | `position_z` | 2048 | 원근 배율 4.5/(4.5−z) | 0→1: 높이 60→77 |

곡선 = CSS cubic-bezier `[x1,y1,x2,y2]`를 구간 시작 키에(y는 0..1 밖 허용). 숫자 배열이라 script도 된다:
- script: `set /overlays/0/keyframes/0/curve [0.2,0.8,0.2,1]` / MCP: `["set","/overlays/0/keyframes/0/curve","[0.2,0.8,0.2,1]"]`
- K = 키 배열 위치. 키를 모두 넣고 `get /overlays/N/keyframes`로 순서를 본 뒤 건다.
- 한 키에 여러 채널이 있으면 그 키에서 시작하는 채널 구간이 모두 같은 곡선을 탄다(scale 0→0.5 s와 opacity 0→0.4 s 둘 다 감속).

scale 0.8→1.0, 0.5 s, `[0.2,0.8,0.2,1]` @60fps (fs300 대문자 높이):

| 프레임 | 3 | 6 | 9 | 12 | 15 | 18 |
|---|---|---|---|---|---|---|
| 곡선 진행률 | 0.389 | 0.694 | 0.833 | 0.917 | 0.972 | 1.000 |
| 곡선 없음(선형) | 0.111 | 0.222 | 0.333 | 0.389 | 0.500 | 0.611 |

- 측정값은 CSS cubic-bezier 계산값과 대문자 높이 1 px(진행률 약 0.028) 안팎에서 맞는다.
- 오버슈트 `[0.34,1.56,0.64,1]`, scale 1→1.5: 중간 1.567(>1.5).
- 곡선 카탈로그·hold 키·키 JSON·`duration` 변경 시 키 처리는 keys-curves.md 참고.

`motion_blur` (정적, 약 0..1): 움직임 방향으로 번진다. 1.0 → 약 6프레임 이동 거리, 0.5 → 약 3.5프레임. 빠를 때 본체 밝기가 약 25%로 떨어진다.

## 10. 3D 텍스트·경로

| 필드 / 키 | 단위·부호 | 측정 |
|---|---|---|
| `yaw` / key `rotate_y` | 도. + = 오른쪽 가장자리가 가까워짐 | yaw 60 → 폭 ×0.5(48→24). yaw 40 "HHHH" 오른쪽 열 68 px, 왼쪽 54 px |
| `pitch` / key `rotate_x` | 도. + = 위 가장자리가 가까워짐(윗줄이 넓음) | pitch 60 → 높이 60→31 |
| `position_z` / key `z` | 캔버스 중심 기준 원근. 배율 = 4.5/(4.5−z). 중심에서의 x/y 오프셋도 같은 배율. 해상도 무관 | z +1 → 1.29배, +2 → 1.8배, −1 → 0.82배, −3 → 0.6배. x 0.5 + z 2 → 오프셋 320→576 px(720p) |
| `extrusion_depth` | 글자 크기 배수. 돌려야(pitch/yaw) 보인다 | "HELLO" fs150 yaw40 pitch10: depth 0.3에서 밝은 픽셀 8721→24609, 두께 있는 음영 면 |

- 목표 배율 s를 주는 z = `4.5·(1 − 1/s)`(예: 1.2배 → z 0.75). z 범위·layer camera 시차·카메라는 depth-camera.md 참고.

3D 타이틀 예: §13 demo.txt의 마지막 블록(`extrusion_depth 0.25` + `pitch 15` + `rotate_y` −30→30 키). 측정: 1080p 2.0 s에 잉크 y782~935, 두께 있는 면이 보인다.

### text_path (곡선 위 텍스트)
점 = 정규 캔버스 좌표(0..1, y 아래), 핸들 = 점 기준 오프셋. 텍스트는 경로 가운데에 놓이고 기준선이 경로 선과 겹치며, 글자는 접선 방향(`orient:true` 기본). `position_x/y`는 경로 전체를 옮긴다(x 0.5 → 1280에서 +320 px). `'{}'` = 기본 직선 (0.1,0.5)→(0.9,0.5), viewport [640,360].
- MCP: `["set","/overlays/0/text_path","{\"viewport\":[1920,1080],\"path\":{\"closed\":false,\"points\":[{\"at\":[0.2,0.6],\"in_handle\":[0,0],\"out_handle\":[0.15,-0.4],\"smooth\":false},{\"at\":[0.8,0.6],\"in_handle\":[-0.15,-0.4],\"out_handle\":[0,0],\"smooth\":false}]}}"]`
- argv: `MSYS_NO_PATHCONV=1 "$EXE" cli P set /overlays/0/text_path '{"viewport":[1920,1080],"path":{"closed":false,"points":[{"at":[0.2,0.6],"in_handle":[0,0],"out_handle":[0.15,-0.4],"smooth":false},{"at":[0.8,0.6],"in_handle":[-0.15,-0.4],"out_handle":[0,0],"smooth":false}]}}'`
- 측정(fs80 @1080p): 직선 y515~563 → 아치 y276~347. 곡선 꼭대기 y 324 = 0.3·1080, 대문자 윗끝 276 = 324 − 0.6·fs → 기준선이 경로 선과 겹친다. 양끝은 낮고 기울어짐. spans와 함께 써도 된다.

## 11. 텍스트 경계 재기
`info`는 경계를 주지 않는다. 미리 계산하고, 필요하면 렌더해서 잰다.

오프라인 예측(한 줄, 렌더와 ±2 px). advance 상자 중심 = position, 높이 fs인 줄 상자를 세로 중앙에:
```python
import numpy as np
from PIL import ImageFont, Image, ImageDraw
def textbox(ttf, fs, text, W=1920, H=1080, px=0.0, py=0.0):
    a, d = ImageFont.truetype(ttf, 1000).getmetrics()
    f = ImageFont.truetype(ttf, fs*1000/(a+d)); adv = f.getlength(text)
    im = Image.new("L", (int(adv)+400, int(fs*3)), 0)
    ImageDraw.Draw(im).text((200, fs), text, font=f, fill=255)
    ys, xs = np.nonzero(np.array(im) > 128)
    cx, cy = W/2*(1+px), H/2*(1+py)
    ox, oy = cx - adv/2 - 200, cy - fs/2 - fs
    return adv, (xs.min()+ox, ys.min()+oy, xs.max()+ox, ys.max()+oy)   # advance, ink x0,y0,x1,y1
```
- 크기 계수 k = 1000/(ascent+descent @1000): Inter 0.8258, Pretendard 0.8375, Malgun·Segoe UI 0.7513.
- 글꼴 파일: Inter `%ASTRACUT_FONTS%\Inter-<Weight>.ttf`(`bold true` = `Inter-Bold.ttf`), Pretendard `%LOCALAPPDATA%\Microsoft\Windows\Fonts\Pretendard-<Weight>.otf`, `C:\Windows\Fonts\malgun.ttf`, `C:\Windows\Fonts\segoeui.ttf`.
- 측정: Inter "Hello World" fs100 @720p 예측 x420~860 y329~390, 렌더 x419~859 y329~389. "Ship faster" fs80 @1080p (−0.3,0.2) 예측 x507~838 y621~685, 렌더 x506~838 y621~684. Pretendard 한글·Malgun·Segoe UI도 맞았다.
- 배경 상자까지 포함한 크기 = advance × fs에 사방 약 0.3·fs를 더한다(§4).

렌더 측정(검은 배경, 텍스트 `background [0,0,0,0]`). 텍스트가 여럿이면 y 범위로 잘라서 잰다:
```bash
ffmpeg -v error -i OUT.mp4 -vf "select=eq(n\,120)" -fps_mode passthrough -frames:v 1 f120.png
python -X utf8 -c "import numpy as np;from PIL import Image;y0,y1=250,380;m=np.array(Image.open('f120.png').convert('RGB'))[y0:y1].max(2)>128;ys,xs=np.nonzero(m);print(xs.min(),xs.max(),ys.min()+y0,ys.max()+y0,int(m.sum()))"
```

## 12. Python 파일 편집 경로
script로 못 넣는 객체를 파일에 직접 넣는다. 여러 객체를 한 번에 넣을 때 편하다(측정: `spans`, `text_path`).
```python
import json
p = r"C:\abs\P.starcut.json"
d = json.load(open(p, encoding="utf-8")); o = d["overlays"][0]
o["spans"] = [{"start":6,"end":11,"color":[255,0,0,255]}]
o["text_path"] = {"viewport":[1920,1080],"path":{"closed":False,"points":[
  {"at":[0.2,0.6],"in_handle":[0,0],"out_handle":[0.15,-0.4],"smooth":False},
  {"at":[0.8,0.6],"in_handle":[-0.15,-0.4],"out_handle":[0,0],"smooth":False}]}}
json.dump(d, open(p, "w", encoding="utf-8"))
```
- 측정: "World" 빨강 + 아치 경로가 함께 렌더됐다. CLI `get`과 내보내기가 그대로 읽는다. 빠진 필드는 기본값(`orient:true`, `keys:[]` 등).
- GUI가 MCP로 열려 있으면 외부 쓰기 뒤 revision 세대가 바뀐다. 다음 MCP 편집 전에 revision을 다시 읽는다(mcp.md).

## 13. 최소 예제 (실행·측정됨)
```
"$EXE" cli demo.starcut.json new 1920 1080 60
"$EXE" cli demo.starcut.json script demo.txt
"$EXE" --project demo.starcut.json --export demo.mp4
```
demo.txt (텍스트 ID 3~6 = 인덱스 0~3):
```
add-text "Ship faster with Astra" 0 3
set /overlays/0/font "Inter SemiBold"
set /overlays/0/font_size 96
set /overlays/0/color [255,255,255,255]
set /overlays/0/background [0,0,0,0]
set /overlays/0/position_y -0.15
set /overlays/0/letter_spacing -0.4
set /overlays/0/shadow_color [0,0,0,160]
set /overlays/0/shadow_blur 20
set /overlays/0/shadow_distance 6
set /overlays/0/shadow_angle 90
key 3 0 scale 0.8
key 3 0.5 scale 1
key 3 0 opacity 0
key 3 0.4 opacity 1
set /overlays/0/keyframes/0/curve [0.2,0.8,0.2,1]
add-text "NEW  AI workflows" 0.3 2.7
set /overlays/1/font "Inter Medium"
set /overlays/1/font_size 36
set /overlays/1/color [255,255,255,255]
set /overlays/1/background [99,102,241,255]
set /overlays/1/background_radius 1
set /overlays/1/position_y -0.42
set /overlays/1/enter SlideUp
set /overlays/1/motion_time 0.4
add-text "자동화로 더 빠르게" 0.6 2.4
set /overlays/2/font "Pretendard SemiBold"
set /overlays/2/font_size 56
set /overlays/2/color [160,170,255,255]
set /overlays/2/background [0,0,0,0]
set /overlays/2/position_y 0.12
set /overlays/2/glow_color [99,102,241,255]
set /overlays/2/glow_intensity 60
set /overlays/2/glow_range 40
set /overlays/2/glow_blur 60
set /overlays/2/enter Fade
add-text "3D" 1 2
set /overlays/3/font "Inter Black"
set /overlays/3/font_size 220
set /overlays/3/background [0,0,0,0]
set /overlays/3/position_y 0.6
set /overlays/3/extrusion_depth 0.25
set /overlays/3/pitch 15
key 6 1 rotate_y -30
key 6 2 rotate_y 30
```
script로 못 넣는 값은 이어서 직접 넣는다.
- argv:
```
MSYS_NO_PATHCONV=1 "$EXE" cli demo.starcut.json set /overlays/0/spans '[{"start":17,"end":22,"color":[129,140,248,255]}]'
MSYS_NO_PATHCONV=1 "$EXE" cli demo.starcut.json set /overlays/2/fill_gradient '{"kind":"linear","axis":[[0,0],[0,1]],"stops":[{"position":0,"rgba":[255,255,255,255]},{"position":1,"rgba":[99,102,241,255]}]}'
MSYS_NO_PATHCONV=1 "$EXE" cli demo.starcut.json set /overlays/1/animations '{"in":{"source":{"builtin":"Typewriter"},"duration":0.6}}'
```
- MCP(한 batch):
```json
[["set","/overlays/0/spans","[{\"start\":17,\"end\":22,\"color\":[129,140,248,255]}]"],
 ["set","/overlays/2/fill_gradient","{\"kind\":\"linear\",\"axis\":[[0,0],[0,1]],\"stops\":[{\"position\":0,\"rgba\":[255,255,255,255]},{\"position\":1,\"rgba\":[99,102,241,255]}]}"],
 ["set","/overlays/1/animations","{\"in\":{\"source\":{\"builtin\":\"Typewriter\"},\"duration\":0.6}}"]]
```
측정(프레임 120, 1080p, 임계값 60): 알약 y282~343(중심 312.5, 예측 313), 제목 y426~502, 한글 y570~638(중심 604, 예측 605), "3D" y782~935. 제목 크기·불투명도는 §9 곡선 표대로. "Astra"만 인디고(x1157~1347). 한글은 위가 밝고 아래가 어둡다. 알약은 상자가 처음부터 보이고 글자만 찍히며 SlideUp은 무시된다. `"NEW  AI workflows"`의 이중 공백은 유지된다.

## 안 되는 것 / 확인 안 된 것

| 항목 | 상태 | 오류·증상 | 대안 |
|---|---|---|---|
| `font "Inter Bold"`, `"Inter Regular"`, `"Inter-Bold"`, 없는 이름 | FAILED (조용히) | 오류 없이 Arial로 렌더, 값은 그대로 저장 | `Inter` + `bold true` / `Inter` |
| 다른 빌드·저장소 이동 시 `Inter` | UNTESTED | 조용히 Arial이 될 수 있다. 실행 파일 옆 `fonts/`를 읽는다는 것은 소스에서 읽은 내용뿐 | 첫 렌더에서 §2 폴백 검사 |
| `Pretendard`의 다른 굵기 이름(`Pretendard Medium`, `Pretendard Bold` 등) | UNTESTED | `Pretendard SemiBold`·`Pretendard ExtraBold`만 측정. 틀린 이름이어도 한글은 맑은 고딕으로 나온다 | 렌더 후 bbox 폭·lit 비교(§2) |
| `Noto Sans KR` | 됨, 품질 나쁨 | 가는 기본 인스턴스로 그려짐 | `Pretendard`, `Malgun Gothic` |
| spans에 굵기 | FAILED | ``unknown field `bold`, expected one of `start`, `end`, `color` `` | §5 오버레이 두 개 |
| 한글 텍스트의 spans 인덱스 | UNTESTED | ASCII만 측정 | 렌더로 확인 |
| `enter`/`exit`에 `Typewriter` 등 | FAILED | ``unknown variant `Typewriter`, expected one of `None`, `Fade`, `SlideUp`, `SlideDown`, `SlideLeft`, `SlideRight` `` | `animations.in` builtin |
| 퇴장: 옛 `exit SlideUp` 등, `animations.out`의 `Fade`·`Slide up` 외 이름 | UNTESTED | 모양 미측정 | `exit Fade`, `animations.out` `Fade`/`Slide up`(측정됨) |
| `glow_style Sideways` | FAILED | ``unknown variant `Sideways`, expected one of `Outward`, `Inward`, `Both`, `Rays` `` | 네 값만 |
| `fill_gradient` `"kind":"Linear"` | FAILED | ``unknown variant `Linear`, expected one of `linear`, `radial`, `angular`, `diamond` `` | 소문자 |
| script에 JSON 객체 | FAILED | `text_path`: `invalid type: string "{viewport:[640,360]}", expected struct TextPath`. spans는 `'[{"start":..}]'`, `[{\"start\"..}]`, `[{""start""..}]`, stdin `script -` 모두 `invalid type: string "...", expected a sequence` | MCP, argv 직접 호출, §12 Python |
| script의 `"a\nb"` | 의도와 다름 | 글자 그대로 `a\nb` 저장 | §3 JSON 문자열 직접 호출 |
| script의 따옴표 없는 여러 단어 | 조용히 잘림 | `font Inter Display` → `"Inter"`, rc 0 | 큰따옴표로 묶기(예: `"Inter SemiBold"`) |
| `glyph_moves` 직접 설정 | FAILED | ``unknown field `glyph_moves`, expected one of `id`, ... `track_matte` `` (그릴 때만 채워짐) | §7 builtin 또는 §8 모드 효과 |
| `animations`에 없는 builtin 이름(`set`) | 조용히 무시 | rc 0, 효과 없음 | `editor_text_effects`로 이름 확인 |
| 모드 텍스트 효과 렌더 `text-range-animator`, `in-13`, `in-09` | 렌더 확인 | `set`으로 `source.mod`(§8.1), 헤드리스 | |
| 모드 텍스트 효과 렌더 `text-neon`, `counter`, 그 밖의 `in-NN`/`out-NN`, `spam-*` | UNTESTED | 저장 구조만 확인 | builtin `animations`, 카운터는 오버레이 교체(§8.1) |
| 흰 글자 위 LightSweep | 안 보임 | 흰색에 빛을 더해도 흰색 | 색·그라데이션 글자(§8.3) |
| `Fly through` 초반 크기 | 표본 의존 | 글자별 시차라 프레임마다 크기가 튐 | p ≥ 0.4 값만 믿는다 |
| 애니메이션 안의 파라미터 `keyframes`, `key_interpolation` | UNTESTED / GUI-ONLY | GUI: Text > Animation > 키 보간 | |
| `text_path`의 `offset`, `baseline`, `reverse`, `start_margin`, `end_margin`, `distribute`, `keys`, viewport 1..2048 | UNTESTED | 소스에서 읽은 내용뿐 | |
| 텍스트 VFX의 `{"Builtin":"Blur"}` | FAILED | 일반 텍스트와 픽셀 동일 | Mod `legacy-blur` (effects.md) |
| MCP `script`, `export` | FAILED | `Unsupported project command: export` | headless `--export` |
| 그룹 안 텍스트에 `key` | FAILED | `No such text` | JSON 포인터 편집(keys-curves.md) |
