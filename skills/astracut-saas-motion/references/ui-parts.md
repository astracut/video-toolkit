# ui.py 부품 레퍼런스

`scripts/ui.py`는 SaaS UI 조각을 투명 PNG로 그린다(Pillow + numpy). 이 문서는 모든 부품(part)과 카드 항목(item)의 키, 기본값, 예시 JSON, 썸네일을 정리한다. 처음 보는 사람은 §1(공통 규칙)과 §2(부품 목록)부터 읽는다.

- 예시 JSON은 `ui.py`의 `EXAMPLES`와 같다. `python -X utf8 scripts/ui.py example NAME`으로 한 줄 JSON을 받는다.
- `python -X utf8 scripts/ui.py gallery OUTDIR`는 아래 보드를 전부 다시 그린다.
  - 보드: `01_…`–`16_…`, `20_items_dark/light`, `22_parts_index`
  - 부품 PNG: `OUTDIR/parts`, `OUTDIR/items`, `OUTDIR/thumbs`
- 이 문서의 썸네일 경로 G = 위 `gallery` 명령의 `OUTDIR`(스킬 밖 작업 폴더). 보드와 썸네일은 스킬에 넣지 않으므로 볼 때 그 명령으로 만든다.
- 근거 표기:
  - "측정"은 레퍼런스에서 잰 값이다. `<레퍼런스 번호>@<초>`는 잰 곳이다.
  - "선택"은 그 값으로 렌더해 보고 정한 출발값이다.

## 0. 명령

```
python -X utf8 scripts/ui.py gallery OUTDIR               # 보드 01–22 + 부품 PNG
python -X utf8 scripts/ui.py render SPEC.json|'{...}' OUT.png [SCALE]   # 한 개 렌더, info JSON 출력
python -X utf8 scripts/ui.py lut LOOK OUT.png [STRENGTH]  # 512×512 LUT
python -X utf8 scripts/ui.py list                         # 부품·항목·아이콘·팔레트·프리셋·룩·글꼴 이름
python -X utf8 scripts/ui.py example NAME                 # 이 문서의 예시 JSON
python -X utf8 scripts/ui.py explode CARD.json|'{...}' OUTDIR [--depth item|deep] [--crop-pad 2] [--name NAME]
                     [--stages [rows|groups|'[["title*"],["k*"]]']] [--scale K] [--sheet] [--cache]
                                                  # 부품으로 분해 + NAME.parts.json (§10)
```

파이썬에서 쓸 수 있는 함수:
- `render(spec, path, scale=None)` → info
- `explode(spec, outdir, depth=None, name=None, stages=None, crop_pad=None, scale=None, sheet=False, cache=False, strict=False, snap=True)` → parts.json dict, `explode_sheet(res, out_png, width=1600)` → 확인 시트 경로(§10)
- `display_size(spec)` → `([w, h], tip|None)`. 플랜 검사용이다. 일반 카드는 그리지 않고 계산한다.
- `pill_w(spec, pad=None)` → 라벨을 감싸는 알약 너비(표시 px): 점·아이콘·라벨의 잉크 폭 + 양쪽 `pad`(기본 h × 0.45). 글자 수로 너비를 어림하지 말고 이걸 쓴다([M] r9 끝 카드: `104 + 18 × 글자 수`는 긴 라벨 "Automations"에 오른쪽 여백 48 px, 짧은 라벨에 22–35 px를 남겼다).
- `pill_layout(spec)` → 알약 라벨 배치(§2 pill): `icon` {x, size, cx}, `label` {x, w, plan_size}, `dot` {cx, r}, `ink`, `pad`(x는 알약 왼쪽 끝 기준, y는 모두 h/2). 아이콘·라벨을 따로 움직이는 레이어로 만들 때 이 위치에 놓으면 한 장 렌더와 정확히 겹친다(알약 중심 기준 = x − w/2). 라벨을 plan 텍스트 레이어로 만들면 `"size": label["plan_size"]`, `"origin": "left"`로 준다: plan `size`는 줄 상자 높이라 ui `size`(em)와 같은 숫자를 쓰면 Inter에서 17 % 작다(r9 끝 카드 칩: 텍스트 레이어 size 32 + 칩 너비를 em 32로 어림 → "Automations" 오른쪽 여백 계산 68 표시 px [I], 화면에서 48 px [M]). 아이콘을 따로 붙이면서 라벨만 가운데에 두면 묶음이 한쪽으로 쏠린다([M] r9 "Start free →" 왼쪽 82 / 오른쪽 33 px).
- `compose(board, out)`, `size_for_cap(cap, mag, frame_h, font)`, `make_lut(look, strength)`, `lut_apply(rgb, look)`
- `art_image`, `app_icon_image`, `avatar_art_image`
- `font`, `FONT_FILES`, `rgba`

### render()가 돌려주는 info
| 키 | 뜻 |
|---|---|
| `path` | PNG 절대 경로 |
| `px` | PNG 픽셀 크기 |
| `display` | PNG 전체의 표시 px(여백 포함). plan.py는 이 값으로 클립 scale을 계산한다 |
| `pad` | 표시 px 여백(그림자·후광 등). 사방에 같은 폭이다 |
| `tip` | 커서만. PNG 중심에서 화살표 끝(또는 손가락 끝)까지의 표시 px 오프셋 |
| `cap_px` `size` `baseline` | `text` 부품만. 실제 대문자 높이, em 크기, 기준선 y(표시 px) |
| `matte` `rim` `fill` `content` `shadow` | `glass: true` 카드·알약의 분리 파일 경로(§3) |
| `edge0`… | `edge_light.frames` N개 프레임 |
| `b0`… / `n0`… | bokeh 흐림 단계별 / noise 프레임별 파일 |
| `discs` | bokeh만. `[{level, x, y, r, sigma, color, alpha}]`(캔버스 표시 px). 글자·버튼과의 간격 검사에 쓴다 |
| `burst` + `particles` | sparkle burst 파일 + `[[dx, dy, scale], …]`(별 중심 기준 표시 px) |
| `words` | `text`의 `"split":"words"`: `[{text, path, px, display, offset}]` |

분리 파일 이름은 `이름.키.png`이다(예: `card.matte.png`, `bokeh.b1.png`). 모든 분리 파일은 메인 PNG와 캔버스·px 밀도가 같다. 따라서 같은 transform을 주면 정확히 겹친다.

## 1. 공통 규칙

### 1.1 단위와 해상도
- 모든 크기는 표시 px다(1920×1080 프레임에서 보이는 크기).
- PNG는 `scale`배로 저장한다. 기본 2이고, bg·ribbon·noise·lut·bokeh·collage는 1이다.
- 모양은 SDF 해석적 안티에일리어싱으로 그린다. 그래서 몇 배로 그려도 가장자리가 선명하다.
- `mag`: 카메라가 이 부품을 몇 배로 당길지 알려 주는 값이다.
  - `scale ≥ ceil(mag)`로 올려서 2–3배 푸시에도 선명하게 남는다.
  - 표시 크기와 plan.py 배치는 그대로다. 해상도만 늘어난다.
  - 가장 긴 변은 16000 px를 넘지 않게 scale을 자동으로 낮춘다.
  - 면적도 16 MP(`MAX_AREA`)를 넘으면 scale을 낮춰 다시 그린다(`scale`을 직접 준 부품과 raw 출력은 빼고). AstraCut 일반 렌더러는 64 MiB RGBA(16.7 MP)를 넘는 그림을 거부해 내보내기가 0프레임에서 실패한다. 예: `glow` r 1300은 k 2에서 5200² = 27 MP였고 지금은 3920²로 그린다(표시 크기 2600 그대로).
- 모든 부품의 공통 후처리 키:
  - `defocus`: 구운 가우스 흐림 σ(표시 px). 여백이 자동으로 늘어난다.
  - `chroma`: R/B 채널을 방사 방향으로 어긋내는 px
  - `opacity`
  - 렌더 확인: `defocus` → G/16_hero_collage_wall.png 배경

### 1.2 색과 페인트
- 색: `"#rgb"`, `"#rgba"`, `"#rrggbb"`, `"#rrggbbaa"`, `[r,g,b,a]`, `"transparent"`. 잘못된 색은 이유를 적은 ValueError를 낸다.
- 페인트(채움을 받는 모든 키에 쓸 수 있음):
  - 단색
  - `{"linear":[c…], "angle":deg, "stops":[0..1]}`
  - `{"radial":[c…], "center":[fx,fy], "r":f|[fx,fy]}`
  - `{"conic":[c…], "center":[fx,fy], "angle":시작}`
  - `{"mesh":[[x,y,c,r],…], "base":c, "warp":0..2, "seed":n}`
- 색 목록 안에 `[위치, 색]` 쌍을 섞어 쓸 수 있다. `stops`가 색 수와 다르면 `[시작, 끝]` 구간으로 본다.
- 각도:
  - 0 = 왼→오, 90 = 위→아래, 45 = 왼쪽 위→오른쪽 아래
  - CSS `135deg` = ui.py 45. CSS `180deg` = ui.py 90.
- 그라디언트 램프는 premultiplied 알파로 섞는다. 투명 끝으로 갈 때 검게 탁해지지 않는다.

### 1.3 흐림 규약
- 예전 키인 `shadow.blur`, `glow.blur`(카드), 카드 `glow`는 블러 b = 가우스 σ의 2배다. `pad` 자동 계산은 `1.5b + |x| + |y|`로 예전과 같다.
- 새 키는 모두 σ(표시 px)다: `defocus`, image `blur`, ribbon `blur`·`core.blur`, `edge_light.blur`, bokeh `blur`, `backdrop`.
- 모든 흐림은 premultiplied다. 후광 가장자리에 회색 테가 없어서 라이트 바탕에서도 쓸 수 있다.

### 1.4 테마 토큰
- 카드·알약·항목의 색 자리에 토큰 이름을 쓸 수 있다.
- 테마 고르는 순서:
  1. `"theme":"dark"|"light"`를 쓴다.
  2. 없으면 불투명 `fill`의 밝기로 정한다(luma > 0.55면 라이트).
  3. 그래도 없으면 부모 테마를 따른다.
  4. 채움이 없는 예전 기본 카드(흰색)는 라이트다.

| 토큰 | dark | light |
|---|---|---|
| `surface` / `surface2` / `raised` | `#141416` / `#1D1D20` / `#26262A` | `#FFFFFF` / `#F4F4F7` / `#FFFFFF` |
| `fg` / `fg2` / `fg3` | `#FFFFFF` / `#FFFFFFA6` / `#FFFFFF5C` | `#0B0B10` / `#5B5B68` / `#9A9AA8` |
| `line` / `track` / `border` / `chip` | `#FFFFFF14` / `#FFFFFF1A` / `#FFFFFF1F` / `#FFFFFF0F` | `#0B0B1012` / `#0B0B100F` / `#0B0B1014` / `#0B0B100A` |
| `accent` / `accent2` | `#0099FF` / `#146EF5` | `#0068D6` / `#0099FF` |
| `good` / `bad` / `warn` | `#34D399` / `#FB7185` / `#FBBF24` | `#16A34A` / `#E11D48` / `#D97706` |
| `invert` / `invert_fg` | `#FFFFFF` / `#0B0B10` | `#0B0B10` / `#FFFFFF` |
| `accent-grad` | `accent→accent2`, 각도 0 | 같음 |
| `accent-grad-v` | 밝은 accent → accent, 각도 90 | 같음 |

- 카드 spec에 `"accent"`, `"accent2"`, `"good"`, `"bad"`, `"fg"`, `"fg2"`, `"fg3"`를 주면 그 테마 값을 덮어쓴다.
- `accent-grad`·`accent-grad-v`는 부품 자체의 `fill`로도 된다(예: `{"type":"pill","fill":"accent-grad"}`). 글자색 테마는 accent 색의 밝기로 정한다(어두운 accent → 흰 글자).
- 제품의 색은 카드 spec의 `accent`나 플랜 `theme`로 준다. 위 기본값은 자리를 채우는 값이다([palette.md](palette.md)).

### 1.5 위치
- 카드 항목의 `x`, `y`, `w`, `h`, `d`는 표시 px 또는 `"N%"`(부모 카드 기준)다. 위젯은 %로 적으면 카드 크기가 바뀌어도 비율이 유지된다.
- 원점은 카드 왼쪽 위(여백 제외)다.

### 1.6 글꼴과 글자 크기(U8)
- 글꼴은 Inter 9굵기다. 찾는 순서: 편집기 실행 파일(`ASTRACUT_EXE`, 없으면 설치된 `live-*`) 옆 `fonts/`, 환경 변수 `ASTRACUT_FONTS`의 폴더(없으면 스킬 폴더의 `fonts.path`에 한 줄로 적은 폴더), 사용자 글꼴, Windows 글꼴. Pretendard, Malgun Gothic, Cascadia Mono, Consolas도 있다.
- 이름 예: `"Inter Bold"`. 이 이름은 `ui.py` 그림에서만 쓴다. 편집기 글자는 가족 이름과 굵기로 고른다([film-builder.md](film-builder.md) §2). `{"font":"Inter","weight":"semibold"|600}`도 된다.
- 쓸 수 있는 굵기: thin, extralight, light, regular, medium, semibold, bold, extrabold, black(100–900).
- `size`: em px(예전과 같음).
- `cap`: 대문자 높이로 크기를 정한다.
  - `cap` < 1이면 프레임 높이의 비율, ≥ 1이면 px다.
  - `mag`를 주면 카메라 배율을 나눈다.
  - 공식: `size = cap × frame_h ÷ mag ÷ cap_ratio`. Inter Bold의 `cap_ratio`는 0.727이고, `frame_h` 기본값은 1080이다.
  - 예: `cap` 0.143, `mag` 1이면 대문자 154 px, size ≈ 212 em px.
  - 주의: `cap`은 카메라가 `mag`배 당긴 뒤의 대문자 높이다. plan.py는 PNG를 표시 크기 그대로 놓으므로 쉬는 화면에서는 `cap ÷ mag`로 작게 보인다. 쉬는 화면 크기가 `cap`이어야 하면 `mag` 1에 `scale` 2–3을 준다.
- 크기는 글이 하는 일이 정한다([style.md](style.md) §6.2). 읽혀야 하는 글의 바닥은 화면 높이의 3.5 %다.
- `tracking`: % em이다. −3이면 −0.03 em. 헤드라인은 −2~−3, 대문자 라벨은 +10~+14(선택).
- 단어별 색·그라디언트·굵기:
  - `lines`: 줄 목록이고, 각 줄은 문자열이거나 run 목록이다.
  - run 키: `{"text","fill"|"color","font","weight","size","tracking"}`. run `fill`에 토큰도 쓸 수 있다.
  - `key` + `key_fill`(+ `key_weight`): 해당 단어만 따로 칠한다. 강조는 한 단어의 단색이다([style.md](style.md) §6.4).
- `fill_span`: 페인트를 run마다 따로 펼치거나(`"run"`, 기본) 줄 전체로 펼친다(`"line"`, `"block"`).
- `preset:"pair"`: 굵은 줄 + 가는 줄 짝이다. 키는 `heavy`(bold), `light`(regular), `light_alpha`(0.55)다. G/07_type.png "Plan less. / Ship more."
- 줄바꿈:
  - `"wrap":true` + `max_w`(+ `max_lines`, 넘치면 …)
  - `align`: `left|center|right`
  - `line_h`: 기본 1.2
- 한계: Pillow에 raqm이 없어서 커닝이 적용되지 않는다. 큰 헤드라인은 네이티브 텍스트와 몇 px 다를 수 있다.

## 2. 부품(part) 목록

썸네일:
- 모든 부품 한 장: G/22_parts_index.png
- 개별 썸네일: G/thumbs/NAME.png(예시 JSON 그대로 렌더한 것)
- 다크·라이트 쓰임새: G/01–16 보드

### card (예전 키 유지 + 재질 키)
| 키 | 기본값 | 설명 |
|---|---|---|
| `w`, `h` | 필수 | 카드 몸체 표시 px |
| `radius` / `r` | 24 | 모서리 반경. 기준: 짧은 변 × 0.10(큰 패널), × 0.15–0.20(타일) (ref-42@12.9) |
| `fill` | `#ffffff`(glass면 `#FFFFFF1F`) | 페인트 또는 토큰 |
| `theme` | 자동 | `dark` / `light`. 채움 없이 테마만 주면 `surface`로 칠한다 |
| `border` | 없음 | 예전 `[색, 폭]` 또는 `{"stops":[…],"angle":45,"width":1.5,"dash":[28,18],"align":"inside\|center\|outside","paint":…,"color":…}`(U1 그라디언트 테두리) |
| `shadow` | 없음 | 예전 `{x,y,blur,spread,color}` 하나, 목록, 또는 프리셋 이름 `soft` / `float` / `lift` / `dark` / `deep` / `lift-dark`(§6) |
| `glow` | 없음 | 카드 모양 후광 `{color, blur(=2σ), spread, x, y}`. 이제 `pad`가 자동으로 늘어난다 |
| `sheen` | glass만 자동 | 위쪽 광택 `{"stops":[…],"h":0.5,"angle":90,"line":색\|true,"line_w":1}`. `line`은 맨 위 1 px 하이라이트 선(U2) |
| `inner_shadow` | 없음 | `{x,y,blur,spread,color}` 또는 목록. 모양 안쪽 그림자(U2) |
| `noise` | 없음 | 카드 안 모노 그레인 양(0.03–0.05 권장, 측정). 투명도만 바뀐다 |
| `edge_light` | 없음 | 둘레 일부에 비치는 액센트 빛 + 흐린 사본(U2). §3 |
| `glass` | false | 유리 출력(§3). 테마 기본 dark, 기본 sheen·rim, 그림자는 카드 아래를 비운다(knock) |
| `knockout` | false | 그림자를 카드 모양만큼 지운다(반투명 카드 속으로 그림자가 비치지 않게) |
| `image` | 없음 | 카드 바탕 그림 `{src\|gen, fit, dim, blur, overlay, lut}` |
| `chrome` | 없음 | macOS 창 제목 줄 `{"h":44,"title":…,"dots":true,"divider":true,"fill":…}` |
| `clip` | false | 항목을 카드 모양으로 자른다 |
| `highlight` | true | 예전 자동 위 하이라이트. 반투명 단색 채움이고 `sheen`이 없을 때만 그린다 |
| `items` | [] | 카드 항목(§4) |
| `pad` | 2 | 최소 여백. 그림자·후광·edge_light·바깥 테두리에 맞춰 자동으로 커진다 |

빛나는 다크 카드(`#1D1D2BCC`, 림 `#FFFFFF73→#FFFFFF0D`, 후광 blur 60, sheen 위 1/3, noise 4 %). 한 영상에 이런 카드는 하나다:
```json
{"type":"card","w":420,"h":260,"radius":32,"fill":"#1D1D2BCC","border":{"stops":["#FFFFFF73","#FFFFFF0D"],"angle":90,"width":1.5},"glow":{"color":"#52AEFF4D","blur":60},"sheen":{"stops":["#FFFFFF12","#FFFFFF00"],"h":0.33},"noise":0.04,"theme":"dark","items":[{"t":"text","x":28,"y":28,"text":"Premium card","size":22,"font":"Inter SemiBold"}]}
```

| 예시 | 썸네일 |
|---|---|
| 프리미엄 다크 | G/thumbs/card.png. 보드 G/01_materials_dark.png 가운데 위 |
| 흰 히어로 카드: r44, 바깥 5 px 테두리, `deep` 그림자 | G/parts/white_hero_card.png |
| 점선 28/18 @ 4 px | G/parts/dashed_card.png |
| 그라디언트 테두리 45° | G/parts/gradient_border_card.png |
| inner_shadow | G/parts/inner_shadow_card.png |
| 라이트판 | G/02_materials_light.png |

라이트 히어로 카드(측정: r40–48, 테두리 4–5 px, 2단 그림자 `0 2 6 #0000000F` + `0 30 80 #00000024` = 프리셋 `soft`):
```json
{"type":"card","w":400,"h":300,"radius":44,"fill":"#FFFFFF","theme":"light","border":{"color":"#FFFFFF","width":5,"align":"outside"},"shadow":"soft"}
```

### pill
`card`와 같은 키에 아래 키가 더해진다. 반경은 h/2로 자동이다.

| 키 | 기본값 | 설명 |
|---|---|---|
| `text` | 없음 | 라벨 |
| `size` | h × 0.42 | 글자 em px |
| `font` | Inter SemiBold | |
| `color` / `text_fill` | `#ffffff` | 라벨 색이나 페인트 |
| `icon` | 없음 | 아이콘 이름(§6). 라벨 앞에 그린다. 앞으로 가는 화살표(`arrow_right` `arrow_up_right` `arrow_down_right` `chevron_right`)는 라벨 뒤 |
| `icon_side` | `auto` | `left` / `right`로 아이콘 위치를 정한다 |
| `icon_draw` | true | false면 아이콘 자리는 남기고 그리지 않는다(화살표를 따로 움직이는 레이어로 둘 때. 그 레이어는 `pill_layout`의 `icon` 위치에) |
| `icon_dot` | 없음 | 아이콘 대신 색 점 |
| `icon_color`, `icon_stroke` | 라벨 색, 2.4 | |
| `tracking` | 0 | % em |

점·아이콘·라벨은 한 묶음으로 놓이고, 묶음의 **잉크**(보이는 획)가 가운데에 온다. 그래서 양쪽 여백이 같다(테스트: 칩·아이콘 버튼·점·tracking·아이콘만 모두 |왼쪽 − 오른쪽| ≤ 2 px). r10 전에는 상자 폭으로 가운데를 잡아 아이콘 격자 여백만큼(2–4 px), 점이 있으면 6.5 px, tracking 20이면 14 px 어긋났고, `arrow_right`가 라벨 앞("→ Get started")에 그려졌다 [M]. 너비는 `pill_w`로 정한다(위 함수 목록).

```json
{"type":"pill","w":220,"h":56,"text":"Start for free","icon":"arrow_right","fill":"#0B0B10","color":"#FFFFFF","shadow":"lift"}
```
썸네일: G/thumbs/pill.png. 알약 네 종(그라디언트·유리·외곽선·흰색)은 G/01_materials_dark.png 오른쪽 아래.

### cursor
| 키 | 기본값 | 설명 |
|---|---|---|
| `size` | 34 | 화살표 높이 기준 px. 화면 크기는 한 변 size + 24(`outline_w`를 주면 그 2배만큼 더 크다)이고, 파일은 그 2배 px로 그린다. 돌려받은 `display`를 폭으로 쓴다 |
| `style` | `"arrow"` | `"hand"` = 가리키는 손(엄지·주름 포함) |
| `fill` / `outline` | `#ffffff` / `#111318` | |
| `outline_w` | 1.6(가운데 정렬, 예전) | 값을 주면 바깥쪽으로 그린다. 두꺼워도 화살표 줄기가 먹히지 않는다 |
| `shadow` | true | 예전 그림자(오프셋 2,4, σ 3). false로 끈다 |

- `tip`은 그림 가운데에서 끝점까지의 거리이고 화면 px다(파일 px의 절반). 화살표 기본값은 (−size/2, −size/2)이고, plan.py 커서 배치와 같다.
- 손 모양: 이동·호버 = 화살표, 클릭 = 손가락([style.md](style.md) §8, ref-34@4.34).
```json
{"type":"cursor","size":44,"style":"hand"}
```
썸네일: G/thumbs/cursor.png, G/thumbs/cursor_hand.png, G/parts/cursor_arrow_thick.png

### ring
`size` 44, `width` 2.5, `color`/`fill` `#ffffffcc`, `glow` `{color, blur}`(선택). 클릭 파문용이다.
```json
{"type":"ring","size":56,"width":3,"color":"#FFFFFFCC","glow":{"color":"#0099FF","blur":12}}
```
썸네일: G/thumbs/ring.png

### glow
| 키 | 기본값 | 설명 |
|---|---|---|
| `r` | 300 | PNG = 2r 정사각 |
| `color` | 다크 테마 `accent`(`#0099FF`) | |
| `squash` | 1.0 | 세로 납작 비율(<1이면 가로로 긴 타원) |
| `core` | 없음 | 가운데 밝은 핵 색 |
| `core_r` | 0.35 | 핵 반경 비율 |

```json
{"type":"glow","r":220,"color":"#FA4616","core":"#FFFFFFAA","squash":0.6}
```
썸네일: G/thumbs/glow.png, G/parts/glow_core.png.

### bg (U4)
| 키 | 기본값 | 설명 |
|---|---|---|
| `w`, `h` | 1920, 1080 | |
| `preset` | 없음 | 아래 표 |
| `base` | `#0b0d14` | 바탕 단색 |
| `gradient` | 없음 | 페인트. `{"linear":["#F6F6F8","#E6E6EB"],"angle":90}` |
| `mesh` | 없음 | `[[x,y,색,반경],…]`(0..1), `warp`, `seed`. 흐린 블롭 3–4개 메시 |
| `blobs` | [] | 예전 `{"xy":[x,y],"r":…,"color":…,"soft":0.6}` |
| `rays` | 없음 | `{n:18, center, length:0.9, width:0.45, color, opacity:0.6, blur:6}` |
| `grid` | 없음 | `{step:32, dot:1.6, color, shape:"dot\|ring\|square\|plus\|mixed\|lines", line:1.5, fade:true, halftone}` |
| `grid.halftone` | 없음 | `{"center":[fx,fy],"r":0.33,"power":1.4,"min":0}` 가운데서 멀어질수록 점이 작아진다(G/12_hero_glass_prompt.png) |
| `wordmark` | 없음 | 반복 워드마크 `{text, size:28, font, gap:[48,26], offset:0.5, color}` |
| `vignette` / `noise` / `grain` | 0 | 비네트 강도, 예전 noise, 컬러 그레인 |

| 프리셋 | 내용 |
|---|---|
| `black` / `dark` | `#000000` / `#050507`(진짜 검정 판) |
| `light` / `white` | `#F2F2F5`(측정한 라이트 판) / `#FFFFFF` |
| `light-grad` | `#F6F6F8→#E6E6EB` 세로(측정) |
| `candy` | `#C4B9F5`·`#FB7ACA`·`#F49D8B` 메시 + 그레인. 흔한 조합이라 브랜드 색일 때만 쓴다([color.md](color.md) §7) |
| `brand` | `#052763 → #0B50E4 → #02A3FE` 세로 그라디언트. 한 색상이고 글자가 놓이는 위가 어둡다 |
| `sunset` | `#2B0A00` 위에 `#FF7A1A`·`#FA4616`·`#C4300C`·`#FFB36B` |
| `aurora` / `ocean` | `#04140E` 위 초록 셋 / `#052763` 위 파랑 셋 |
| `lime` / `peach` | 검정 위 라임 한 곳 / 살구 메시 |

```json
{"type":"bg","preset":"candy","w":480,"h":270}
```
썸네일:
- 개별: G/thumbs/bg.png
- 프리셋 다섯 개: G/parts/bg_candy.png, bg_brand.png, bg_sunset.png, bg_aurora.png, bg_light-grad.png
- 보드: G/06_light_fx.png 아래

### text (U8)
헤드라인·라벨을 단독 PNG로 그린다. 상자는 글꼴 메트릭 기준이라 여러 PNG의 기준선이 맞는다.

| 키 | 기본값 | 설명 |
|---|---|---|
| `text` / `lines` | | §1.6 run 문법 |
| `cap` / `size` | size 120 | `cap` 우선(§1.6) |
| `mag`, `frame_h` | 1, 1080 | |
| `font` / `weight` | Inter Bold | |
| `fill` / `color` | `#ffffff` | 페인트(그라디언트 글자) |
| `tracking` | 0 | % em |
| `key`, `key_fill`, `key_weight` | | 키워드 강조 |
| `preset` | 없음 | `"pair"` |
| `align`, `line_h`, `wrap`, `max_w`, `max_lines` | left, 1.2 | |
| `glow`, `shadow` | 없음 | `with_fx` 효과 |
| `split` | 없음 | `"words"`: 단어별 PNG + `words` 목록(단어 등장 애니메이션용) |

```json
{"type":"text","text":"Ship faster.","cap":0.143,"font":"Inter Bold","tracking":-3,"key":"faster.","key_fill":"#0099FF"}
```
썸네일: G/thumbs/text.png. 보드 G/07_type.png:
- 대문자 0.143
- 페어
- 추적 +14 %
- 위→아래 그라디언트 + 후광
- 모노
- 9굵기

### ribbon (U5)
3차 베지어 그라디언트 띠다. 넓은 흐린 띠 위에 밝은 코어를 얹는다.

| 키 | 기본값 | 설명 |
|---|---|---|
| `w`, `h` | 1920, 1080 | 캔버스 |
| `path` | | 3차 베지어 제어점 `[p0,c1,c2,p3, c1,c2,p3…]` |
| `points` | | 대신 통과점 목록(Catmull-Rom) |
| `colors` | `#FA4616→#FF7A1A→#FFB36B` | 길이 방향 그라디언트. 한 색상 안에서 고른다 |
| `width` | 200 | 160–260 권장(측정) |
| `blur` | 75 | σ, 60–90 권장(측정) |
| `taper` | 0.25 | 양 끝이 가늘어지는 비율 |
| `core` | `{width:34, blur:15, whiten:0.55, opacity:0.9, offset:0, color}` | 밝은 코어. 30–40 px, blur 12–18(측정) |
| `opacity` | 1.0 | |

```json
{"type":"ribbon","w":960,"h":400,"path":[[-40,300],[300,40],[640,400],[1000,120]],"width":200,"blur":70,"core":{"width":34,"blur":15}}
```
썸네일:
- G/thumbs/ribbon.png
- G/parts/ribbon_warm.png, ribbon_cool.png
- 보드: G/06_light_fx.png, G/15_hero_ribbon_headline.png

### image (U6)
| 키 | 기본값 | 설명 |
|---|---|---|
| `src` | | 파일 경로 |
| `gen` | | 절차 생성 그림(`art`와 같은 키) |
| `w`, `h`, `r` | 필수, 필수, 0 | |
| `fit` | `"cover"` | `cover` / `contain` / `stretch` |
| `focus` | [0.5,0.5] | cover 자를 때 중심 |
| `dim` | 0 | 어둡게(0..1) |
| `blur` | 0 | σ, 가장자리 늘림 후 흐림 |
| `tint` | 없음 | 덮는 색(알파 = 양) |
| `overlay` | 없음 | 위에 덮는 페인트(예: 아래쪽 어두운 그라디언트) |
| `lut` | 없음 | `"warm-contrast"` / 룩 dict / `[룩, 강도]`. AstraCut LUT과 같은 수식 |
| `shadow`, `border`, `glow`, `opacity` | | |

```json
{"type":"image","src":"C:/…/parts/art_landscape.png","w":400,"h":240,"r":24,"fit":"cover","dim":0.15,"shadow":"lift"}
```
썸네일: G/thumbs/image.png. LUT 적용 비교: G/parts/lut_img_neutral.png, lut_img_warm-contrast.png, lut_img_cool-teal.png.

### art (U6 "진짜 콘텐츠" 그림)
썸네일 크기에서도 실제 콘텐츠처럼 읽히는 절차 생성 포스터다. 사람 얼굴은 쓰지 않는다.

| 키 | 기본값 | 설명 |
|---|---|---|
| `kind` | `"mesh"` | 아래 표 |
| `seed` | 0 | 같은 seed = 같은 그림 |
| `palette` | seed로 고름 | sunset candy ocean aurora ember mint noir lime brand peach ice grape forest |
| `w`, `h`, `r` | 640, 400 | |
| `title` | 없음 | 큰 글자 |
| `title_pos` | `"center"` | `"center"` / `"bottom"`(왼쪽 아래) |
| `title_size` | 0.16 | 높이 비율 |
| `title_font` | Inter Bold | |
| `sub` | 없음 | 부제 |
| `label` | 없음 | 왼쪽 위 칩 |
| `play` | false | 재생 버튼 |
| `grain` | 0.018 | |
| `material` | kind별 | `glossy` / `chrome` / `matte` / `glass` / `iridescent`(orbs·torus·blob) |
| `mood` | seed | landscape: `dusk` / `day` / `night` / `alpine` |
| `dim`, `blur`, `overlay`, `shadow`, `border` | | image와 같음 |

| kind | 그림 |
|---|---|
| `mesh` | 부드러운 메시 그라디언트 + 코너 빛 |
| `orbs` | 빛 받는 3D 구 2–3개 + 바닥 그림자 |
| `torus` | 크롬·무지개 토러스 + 작은 구 |
| `blob` | 메타볼 3D 덩어리(가우스 커널, 매끈한 법선) |
| `landscape` | 산 실루엣 겹 + 해·달 + 안개 |
| `waves` | 겹친 물결 띠 |
| `type` | 큰 글자 포스터(`title` 사용) |
| `device` | 브러시드 메탈 폰 뒷면 |
| `city` | 보케 + 도시 실루엣 |
| `geo` | 바우하우스 도형 |

```json
{"type":"art","kind":"orbs","seed":8,"palette":"brand","w":400,"h":280,"r":24,"title":"3D pack","title_pos":"bottom","sub":"120 shapes"}
```
썸네일:
- G/thumbs/art.png
- kind별: G/parts/art_KIND.png
- 보드: G/05_imagery.png 위 두 줄

### app_icon
| 키 | 기본값 | 설명 |
|---|---|---|
| `glyph` | `"chat"` | 아이콘 이름 전부 + 특수 글리프 `calendar`(요일·날짜), `photos`(꽃잎), `clock`, `notes`, `weather` |
| `size` | 120 | |
| `palette` | 글리프별 | green blue indigo orange red pink teal yellow purple dark white brand gray black |
| `style` | `"glossy"` | `"flat"` |
| `text` | 없음 | 글리프 대신 글자 |
| `shadow` | true | |

```json
{"type":"app_icon","glyph":"weather","size":120}
```
썸네일: G/thumbs/app_icon.png. 도크 12개: G/05_imagery.png 가운데, G/parts/app_dock.png.

### avatar_art
일러스트 아바타다(실제 얼굴 아님). 피부·머리·옷은 seed로 정해진다.

| 키 | 기본값 | 설명 |
|---|---|---|
| `d` | 96 | 지름 |
| `seed` | 1 | |
| `bg` | 파스텔 자동 | |
| `ring` | 없음 | `[페인트, 폭]`(스토리 링) |
| `shadow` | 없음 | |

```json
{"type":"avatar_art","d":120,"seed":4,"ring":[{"linear":["#F58529","#DD2A7B","#8134AF"],"angle":45},4]}
```
썸네일: G/thumbs/avatar_art.png. seed 1–10: G/parts/avatar_art_N.png, G/05_imagery.png 아래.

### sparkle (U9)
| 키 | 기본값 | 설명 |
|---|---|---|
| `size` | 48 | 4각 별 |
| `color` | `#ffffff` | |
| `glow` | `#B79CFF` | 후광 색(false로 끔) |
| `power` | 2.6 | 별 오목함 |
| `burst` | 없음 | `{n:7, r:140, seed:5}`. 별 하나 + 주위 n개(측정 6–8). `burst` 파일 + `particles` 목록 |
| `field` | 없음 | `{w,h,n:40,size:[6,26],colors,stars:0.45,seed}`. 화면 전체 반짝이 판 |

```json
{"type":"sparkle","size":64,"glow":"#FF9AD5","burst":{"n":7,"r":150}}
```
썸네일:
- G/thumbs/sparkle.png
- burst: G/parts/sparkle_burst.burst.png
- field: G/parts/sparkle_field.png
- 보드: G/06_light_fx.png 오른쪽, G/13_hero_ig_card.png

### bokeh (U9)
여러 흐림 단계의 원판이다. 단계별 파일 `b0…`을 서로 다른 z에 두면 시차가 생긴다.

| 키 | 기본값 |
|---|---|
| `w`, `h` | 1920, 1080 |
| `levels` | 3 |
| `blur` | `[1.5, 6, 16]`(σ) |
| `soft` | 0.14(원판마다 가장자리 σ ≥ soft × 반지름) |
| `n` | 36 |
| `size` | [16, 90] |
| `colors` | `#0099FF` `#A3DCFD` `#E6E7EA` `#FFFFFF` |
| `opacity` | [0.3, 0.75](원판 알파 범위. 부품 전체 불투명도가 아니다) |
| `ring` | 0.1(가장자리 밝은 테) |
| `inset` | true(원판이 캔버스 가장자리에 잘리지 않게) |
| `seed` | 1 |

```json
{"type":"bokeh","w":640,"h":360,"levels":3,"n":30}
```
- r10: 가장 선명한 단계(σ 1.5)의 큰 원판은 밝은 테가 칼같이 서서 스프라이트처럼 보였다([V] r9 끝 카드 오른쪽 아래, 겹친 두 원판이 "이중 고리"). 이제 원판마다 가장자리 σ가 `soft` × 반지름 이상이다. 더 필요한 흐림은 그 원판 타일에만 걸리므로 이미 그만큼 흐린 원판(대개 b1·b2)은 예전과 픽셀 단위로 같다. 렌더된 90→10 % 가장자리 폭 / 반지름: b0 0.07–0.12 → 0.32–0.38, b1 0.36–0.53, b2 0.82–1.11 [M]. `"soft": 0`이면 예전 그림과 byte 단위로 같다 [M].
- 흐림이 커진 원판은 `inset` 여백(r + 2.5σ)도 커져 위치가 최대 2.5 × (σ − 단계 σ)만큼(r 53 원판에서 약 15 px) 안쪽으로 옮겨진다. 원판 간격을 맞춰 둔 플랜은 `discs`로 다시 확인한다.
- r10 전에는 `size`나 `opacity`를 적은 bokeh spec이 `render()`에서 멈췄다(범위 목록을 숫자로 읽었다). 이제 된다.
썸네일: G/thumbs/bokeh.png, G/parts/bokeh.b0.png … b2.png

### noise (U9)
| 키 | 기본값 | 설명 |
|---|---|---|
| `w`, `h` | 1920, 1080 | |
| `amount` | 0.04 | |
| `mode` | `"alpha"` | 흑백 점에 알파를 준다. Normal 블렌드로 바로 얹는다 |
| | | `"overlay"`: 50 % 회색 + 노이즈. Overlay·SoftLight 블렌드용이다(썸네일이 회색인 것이 정상) |
| `size` | 1.0 | 알갱이 크기 |
| `mono` | true | |
| `frames` | 없음 | N개를 `n0…`로 내보낸다. 프레임마다 바꾸면 움직이는 그레인이 된다 |

```json
{"type":"noise","w":640,"h":360,"amount":0.05,"mode":"overlay"}
```
썸네일: G/thumbs/noise.png, G/parts/noise_plate.png

### lut (U10)
- 512×512 RGB다. 픽셀 `((b%8)*64 + r, (b//8)*64 + g)`에 `(r,g,b)/63`이 매핑된 색이 들어 있다.
- 룩: `neutral`(항등), `warm-contrast`, `cool-teal`, `punch`, `fade`, `mono`
- `strength`(0..1)로 항등과 섞는다.
- 개별 키로 덮어쓸 수 있다: `lift`, `gamma`, `gain`, `sat`, `contrast`, `temp`, `tint`, `sh`, `hi`([색, 양]).
```json
{"type":"lut","look":"warm-contrast"}
```
썸네일:
- G/thumbs/lut.png
- G/parts/lut_neutral.png, lut_warm-contrast.png, lut_cool-teal.png
- 같은 그림에 적용한 결과: G/06_light_fx.png 오른쪽 아래

AstraCut에 넣어 본 검증은 아직 없다(§9).

### collage
포스터·기기·풍경 타일을 쌓은 벽이다. "실제 콘텐츠" 배경이나 부채꼴 배치에 쓴다.

| 키 | 기본값 |
|---|---|
| `w`, `h` | 1920, 1080 |
| `cols`, `rows` | 6, 3 |
| `gap` | 18 |
| `r` | 22 |
| `aspect` | 1.25(타일 h/w) |
| `stagger` | 0(열마다 세로 어긋남) |
| `kinds` | art kind 10개 |
| `shadow` | `{y:10, blur:30, #00000059}` |
| `seed` | 1 |

```json
{"type":"collage","w":960,"h":540,"cols":5,"rows":2,"seed":3}
```
썸네일: G/thumbs/collage.png. `defocus` 2 + 스크림 + 유리 알약: G/16_hero_collage_wall.png.

### screen
전체 앱 화면 목업이다: 사이드바 + 탭 + KPI + 차트 + 표/칸반/달력.

| 키 | 기본값 |
|---|---|
| `preset` | `analytics` / `tasks` / `calendar` |
| `w`, `h` | 1440, 900 |
| `theme` | dark |
| `seed` | 1 |
| `title` | 없음 |

`screen_spec(...)`가 카드 spec을 돌려주므로 고쳐서 `card`로 다시 그릴 수 있다.
```json
{"type":"screen","preset":"analytics","w":1440,"h":900,"theme":"dark"}
```
썸네일: G/thumbs/screen.png. 히어로: G/10_hero_analytics.png(dark), G/11_hero_tasks_light.png(light).

### 카드 항목을 단독 부품으로
- 모든 카드 항목 타입(`kpi`, `donut`, `toast`, `input`, `checkbox`, `kanban_col`, `table` …)을 `type`에 쓰면 투명 PNG 한 장이 된다. 키는 §4와 같고, `theme`(기본 dark)와 `surface`로 바탕 테마를 정한다.
- 크기:
  - 고정 상자: donut, progress_ring(d), app_icon, icon, sparkle(size), toast, input, kpi, kanban_col(w/h 기본 460×96, 520×64, 320×180, 340×900)
  - checkbox: 라벨 길이에 맞춘다. on/off가 같은 상자라서 상태를 바꿔도 위치가 흔들리지 않는다.
  - 그 밖: `w`/`h`를 주거나 내용에 맞춰 자동으로 자른다.
- 여백: 기본 32. 큰 그림자, 포커스 후광, 도넛 끝 후광에 맞춰 늘어난다.
- 단독 항목도 분해된다(§10). 바탕 부품(토스트 plate, KPI tile, toggle·progress·donut track, tabs track, kanban col)은 plate로 가고, 나머지 부품의 그룹 이름은 타입이다(`toast.icon`, `toast.title.w0` …). 단독 토스트 v2 TOAST는 deep에서 6부품 [M].
```json
{"type":"kpi","theme":"light","w":360,"h":170,"label":"Sprint velocity","value":"42 pts","delta":"+18%","icon":"bolt","spark":[3,4,3.6,5,6,7.2],"shadow":"soft"}
```
썸네일: G/thumbs/kpi.png. 위젯 카드 전부: G/parts/wd_*.png(dark), wl_*.png(light).

## 3. 유리(glass) 출력과 edge_light (U2·U3)

### 파일 규약
`"glass": true`인 card/pill을 `name.png`로 그리면 같은 캔버스 크기의 파일 여섯 장이 나온다.

| 파일 | 내용 | 쓰임 |
|---|---|---|
| `name.png` | 전부 합성(그림자 → 채움 → 림 → 내용) | 유리 카드 레이어 자체 |
| `name.matte.png` | 불투명 흰 실루엣(카드 모양, 알파 1) | 배경 흐림 사본의 track matte 소스 |
| `name.shadow.png` | 그림자만. 카드 아래는 비워 둔다(knock) | 그림자를 따로 움직일 때 |
| `name.fill.png` | 반투명 채움 + sheen + noise + inner_shadow | |
| `name.rim.png` | 테두리 + edge_light | 림만 빛나게 하거나 깜빡일 때 |
| `name.content.png` | 항목(글자·아이콘·위젯) | 내용만 따로 등장시킬 때 |

기본값:
- 채움 `#FFFFFF1F`
- 림 `{"stops":["#FFFFFFB3","#FFFFFF26","#FFFFFF0D","#FFFFFF59"],"angle":45,"width":1.5}`
- sheen `["#FFFFFF33","#FFFFFF00"]`, h 0.55
- 테마 dark

### AstraCut 뒤 흐림 유리 레시피(헤드리스 렌더로 확인)
위에서 아래 트랙 순서:
1. 유리 `name.png`
2. `name.matte.png`(매트 소스)
3. 배경 사본: `"effect":{"kind":"Blur","strength":0.3–0.5}`, `"track_matte":{"source":<2번 클립 id>,"kind":"alpha"}`
4. 원래 배경

- 1·2번은 transform을 똑같이 준다.
- 결과: 매트 소스는 화면에 그려지지 않는다. 카드 안쪽만 흐린 배경이 비친다.
- 확인 렌더: strength 0.4, 콜라주 배경에서 카드 안쪽만 흐린 배경이 비쳤다(헤드리스 프레임, 작업 폴더).
- AstraCut `effect.strength`는 0..1이다. 1보다 크면 "Invalid clip"이 난다.
- plan.py는 레이어 `"glass"`(plan-format §3.6)로 이 트랙들을 알아서 만든다. 카메라 z·yaw·pitch가 움직이는 샷에서는 서리가 어긋나므로 check가 경고한다.
- 미리보기: `compose()`의 레이어 `"backdrop": σ`가 같은 일을 흉내 낸다(G/01, G/12, G/16).

### edge_light
둘레 일부를 따라 흐르는 액센트 빛이다. 레퍼런스의 "모서리를 스치는 빛" 단서에 쓴다.
```json
{"edge_light":{"color":"#D7FF3A","side":"top-left","width":2,"span":0.3,"blur":10,"glow":1.0,"core":"#FFFFFF"}}
```
- `side`: `top-left` / `top` / `top-right` / `right` / `bottom-right` / `bottom` / `bottom-left` / `left` 또는 각도(0 = 오른쪽, −90 = 위). 상자 비율에 맞춰 모서리를 가리킨다.
- `span`: 둘레 비율, `blur`: σ, `glow`: 후광 세기
- `frames: N`: 빛이 둘레를 한 바퀴 도는 N장(`name.edge0.png`…)을 따로 만든다.
  - 이때 메인 PNG에는 빛을 굽지 않는다(`bake` 기본 false). 둘 다 원하면 `"bake":true`.
  - 둘레 길이 기준으로 같은 간격이다. 순서대로 깔면 빛이 돈다.
- 썸네일: G/thumbs/card_glass.png, G/parts/glass_card.rim.png, G/12_hero_glass_prompt.png

## 4. 카드 항목(item) 목록

- 모든 항목: `"t"` + 위치 키. 썸네일은 280×168 카드 안에 예시를 그린 것이다.
  - 다크: G/items/item_NAME_dark.png, G/20_items_dark.png
  - 라이트: G/items/item_NAME_light.png, G/20_items_light.png
- 위젯 크기는 카드 기준 %로 적을 수 있다(U7).
- 공통 효과 키(rect, image 등): `shadow`, `glow`, `opacity`
- 분해 키(§10.2): `id`(= 그룹 이름), `role`(부품 kind 덮어쓰기), `explode`(`item`·`deep`·`rows`·`keep`), `split`(text·input·pill: `words`·`chars`·`lines`·`none`), `<slot>_split`(토스트 `title_split`·`sub_split`, checkbox `label_split`). 어느 항목이 deep에서 몇 조각으로 갈리는지는 §10.4.

### 예전 항목(키 그대로 동작)
| t | 키(기본값) | 새로 생긴 것 |
|---|---|---|
| `text` | `text`, `x`, `y`, `size` 16, `font` Inter Medium, `color` #fff, `anchor` "la" | `lines`/run, `cap`, `tracking`, `fill` 페인트, `wrap`/`max_w`, `key`, `preset`, `weight`, `opacity`, `align` |
| `rect` | `x`, `y`, `w`, `h`, `r` 0, `fill` #fff | `fill` 페인트, `border` dict, `sheen`, `shadow`/`glow` |
| `circle` | `x`, `y`, `d`, `fill` | `border` |
| `avatar` | `d`, `fill`, `text`(이니셜), `size`, `font` | `"art": seed`(일러스트 아바타) |
| `bars` | `values`(0..1), `highlight`, `fill`, `hfill`, `r` 4, `gap` 8 | 라이트 표면에서는 기본 막대 색이 `track` 토큰(예전 `#ffffff33`은 흰 위에서 안 보였다). 새 차트는 `bar_chart` |
| `line` | `points`(카드 px), `width` 3, `color` | `smooth`, `fill_below`(페인트), `base` |
| `toggle` | `w` 44, `h` 24, `on`, `on_fill` #34c759, `off_fill` #3a3d4a, `knob` | 라이트 표면에서는 off 기본 `#E3E3E8`, `knob_shadow` |
| `progress` | `w`, `h` 8, `value` 0.5, `fill`, `track` #ffffff1f | 라이트 표면에서는 track 기본이 `track` 토큰 |

```json
[{"t":"text","x":20,"y":22,"lines":[[{"text":"Ship "},{"text":"faster.","fill":"#0099FF"}],[{"text":"Stress less.","fill":"fg3"}]],"size":34,"font":"Inter Bold","tracking":-2}]
[{"t":"rect","x":20,"y":22,"w":240,"h":124,"r":18,"fill":{"linear":["#0A3394","#0B50E4"],"angle":45},"sheen":{"stops":["#FFFFFF59","#FFFFFF00"],"h":0.5},"border":{"stops":["#FFFFFFB3","#FFFFFF1A"],"angle":90,"width":1.5}}]
[{"t":"circle","x":24,"y":44,"d":80,"fill":{"radial":["#FFFFFF","#0099FF","#0A3394"],"center":[0.35,0.3],"r":0.8}},{"t":"circle","x":124,"y":44,"d":80,"fill":"accent2","border":["#FFFFFF80",3]}]
[{"t":"avatar","x":24,"y":44,"d":80,"art":7},{"t":"avatar","x":120,"y":44,"d":80,"text":"MP","fill":"#0068D6","size":28}]
[{"t":"bars","x":24,"y":24,"w":232,"h":120,"values":[0.35,0.6,0.45,0.8,0.55,0.95,0.7],"highlight":5}]
[{"t":"line","points":[[20,132],[70,104],[120,114],[170,64],[220,78],[260,30]],"width":3,"smooth":true,"color":"accent2","fill_below":{"linear":["#146EF555","#146EF500"],"angle":90},"base":150}]
[{"t":"toggle","x":24,"y":40,"w":72,"h":40,"on":true,"on_fill":"accent-grad"},{"t":"toggle","x":24,"y":96,"w":72,"h":40,"on":false}]
[{"t":"progress","x":24,"y":58,"w":232,"h":10,"value":0.64,"fill":"accent-grad"},{"t":"progress","x":24,"y":104,"w":232,"h":6,"value":0.3,"fill":"good"}]
```

### 새 항목(U6·U7)
| t | 키(기본값) |
|---|---|
| `image` | `x`, `y`, `w`, `h`, `r`, `src`/`gen`, `fit` cover, `focus`, `dim`, `blur`, `tint`, `overlay`, `lut`, `border` |
| `icon` | `name`, `size` 24, `color`/`fill` fg, `stroke` 2, `solid` false, `bg` 색 또는 `{fill, pad, r}` |
| `app_icon` | `glyph` chat, `size` 64, `palette`, `style` glossy, `text`, `shadow` |
| `bar_chart` | `values`, `labels`, `highlight`, `hlabel`(위 말풍선, 위쪽 공간 자동 확보), `track_bars`, `round_top`, `max`, `gap` w/n×0.34, `r`, `fill` track, `hfill` accent-grad-v, `glow`, `grid`, `label_size` h×0.055(10–15) |
| `area_chart` | `values`, `labels`, `y_labels`, `grid` 4, `grid_dash` [4,6], `smooth` true, `color` accent-grad, `width`, `fill` true, `fill_alpha` 0.42, `glow_line`, `dots` "last", `tooltip` `{i, text}`, `y_format` |
| `sparkline` | `values`, `color`, `width`, `fill` true, `dot_last` true, `glow_line` false |
| `donut` / `progress_ring` | `d` 160, `width` d×0.11, `value` 0.68, `fill`(기본 accent→accent2 conic. 시작 캡에 끝 색이 묻지 않게 캡만큼 앞에서 시작), `segments` `[{v, fill}]`, `gap` 6, `start` −90, `cap` round, `glow`(끝 색 후광), `label`, `sub`, `label_size`, `track` |
| `kpi` | `label`, `value`, `delta`(+/−로 good/bad 자동, `up`), `icon`, `spark`, `sub`, `menu`, `value_size` h×0.21, `fill` surface2, `border`, `sheen`. 넓으면 스파크가 델타 배지 오른쪽에서 시작한다 |
| `checkbox` | `size` 24, `state` "on"/"off"(또는 `checked`), `label`, `done` "strike"/"dim", `shape`, `fill` accent-grad, `glow`. 두 상태가 같은 상자를 쓴다 |
| `avatar_stack` | `d` 40, `n` 4, `seed`/`seeds`, `overlap` 0.32, `ring`, `ring_w`, `more`(+N 거품, 맨 위에 그림) |
| `table` / `rows` | `columns` `[{title, w 비율, align}]`, `rows`(셀: 문자열 또는 `{text, sub, avatar, app, icon, badge, color, dot, progress, spark, check, thumb}`), `row_h` 56, `header`, `caps`, `highlight`(행 번호), `zebra`, `divider` |
| `kanban_col` | `title`, `count`, `accent`, `fill`, `card_fill`, `cards` `[{title, tag, tag_color, progress, comments, due, avatars, image, done}]`, `ui_scale` 1. 넘치는 카드는 열 모양으로 잘린다 |
| `input` | `w`, `h`, `value`/`placeholder`, `caret` true, `caret_color`, `focus`(액센트 테두리 + 후광), `icon`, `button` "send", `pill` true, `size` h×0.32 |
| `toast` | `title`, `sub`, `time` "now", `icon` check, `icon_fill`, `fill`(다크 `#14141C` / 라이트 `#FFFFFF`), `border`, `shadow` true, `r` h×0.3 |
| `badge` | `text`, `h` 26, `color`(토큰), `fill`, `text_color`, `dot`, `icon`, `solid`, `anchor` |
| `tabs` | `items`, `active`, `style` "segment"/"underline", `size` h×0.36, `fill`, `active_fill`, `accent` |
| `panel` | 카드 안 카드: card 키 전부 + 자체 `items` |
| `divider` | `w` 100 %(가로) 또는 `h`(세로), `width` 1, `dash`, `color` line |
| `glow` | `x`, `y`, `w`, `h` 또는 `d`, `color` accent, `blur`, `opacity` |
| `sparkle` | `size` 24, `color` #fff, `glow`, `glow_color`, `power` |
| `dots` | `d` 12, `gap` 8, `colors`(창 신호등) |

```json
[{"t":"bar_chart","x":20,"y":14,"w":240,"h":142,"values":[14,22,18,27,24,34,29],"labels":["M","T","W","T","F","S","S"],"highlight":5,"hlabel":"34","track_bars":true}]
[{"t":"area_chart","x":14,"y":14,"w":252,"h":140,"values":[12,15,14,19,17,23,26,24,29,33],"tooltip":{"i":7,"text":"2.4k"},"grid":3}]
[{"t":"sparkline","x":24,"y":50,"w":232,"h":70,"values":[3,4,3.5,5,4.6,6,5.8,7.2],"color":"accent-grad"}]
[{"t":"donut","x":66,"y":10,"d":148,"value":0.72,"sub":"of target"}]
[{"t":"progress_ring","x":66,"y":10,"d":148,"width":14,"segments":[{"v":46},{"v":28},{"v":16},{"v":10}],"label":"24.8k","sub":"visits"}]
[{"t":"kpi","x":0,"y":0,"w":"100%","h":"100%","label":"Revenue","value":"$48.9k","delta":"+12%","icon":"dollar","spark":[3,4,3.6,5,4.6,6,5.8,7.2]}]
[{"t":"checkbox","x":24,"y":36,"size":24,"state":"on","label":"Ship onboarding"},{"t":"checkbox","x":24,"y":84,"size":24,"state":"off","label":"Sync with design"}]
[{"t":"avatar_stack","x":24,"y":62,"d":44,"n":4,"more":8,"seed":21}]
[{"t":"table","x":6,"y":8,"w":268,"row_h":48,"size":12.5,"header_h":30,"highlight":0,"columns":[{"title":"Name","w":0.6},{"title":"Status","w":0.4,"align":"right"}],"rows":[[{"avatar":3,"text":"Northwind","sub":"$12.4k"},{"badge":"Paid","color":"good"}],[{"app":"bolt","text":"Lumen","sub":"$2.1k"},{"badge":"Overdue","color":"bad"}]]}]
[{"t":"kanban_col","x":0,"y":0,"w":"100%","h":"100%","ui_scale":0.8,"title":"To do","accent":"#0099FF","cards":[{"title":"Draft onboarding emails","tag":"Marketing","comments":3,"due":"Oct 12","avatars":2},{"title":"Audit color tokens","tag":"Design","comments":5}]}]
[{"t":"input","x":14,"y":54,"w":252,"h":56,"value":"Plan next sprint","focus":true,"icon":"sparkles"}]
[{"t":"toast","x":10,"y":44,"w":260,"h":80,"title":"Goal hit","sub":"$48.9k of $45k","shadow":false}]
[{"t":"badge","x":20,"y":34,"text":"Live","dot":true,"color":"good"},{"t":"badge","x":20,"y":92,"text":"Pro","solid":true,"fill":"accent-grad"},{"t":"badge","x":86,"y":92,"text":"+12.4%","color":"good","icon":"arrow_up_right"}]
[{"t":"tabs","x":20,"y":30,"w":240,"h":40,"items":["Day","Week","Month"],"active":1,"size":13},{"t":"tabs","x":20,"y":104,"h":30,"items":["Overview","Activity","Files"],"active":0,"style":"underline","size":13}]
[{"t":"image","x":0,"y":0,"w":"100%","h":"100%","r":20,"gen":{"kind":"landscape","seed":2,"mood":"dusk"},"overlay":{"linear":["#00000000","#00000000","#000000B3"],"angle":90}}]
[{"t":"icon","x":24,"y":30,"name":"chart","size":24,"color":"accent","bg":{"pad":12,"fill":"chip","r":14}}]
[{"t":"app_icon","x":22,"y":50,"glyph":"calendar","size":64}]
[{"t":"panel","x":20,"y":20,"w":240,"h":128,"r":16,"fill":"surface2","border":["#FFFFFF1A",1],"items":[{"t":"text","x":16,"y":16,"text":"Nested panel","size":15,"font":"Inter SemiBold"}]}]
[{"t":"divider","x":20,"y":90,"w":240,"dash":[6,6],"color":"fg3"}]
[{"t":"glow","x":50,"y":24,"w":180,"h":120,"color":"accent","blur":30}]
[{"t":"sparkle","x":40,"y":40,"size":64}]
[{"t":"dots","x":20,"y":20}]
```
`ui.py example NAME`은 이 표의 전체 예시(여러 항목 조합)를 출력한다.

## 5. compose()와 보드

```python
ui.compose({"w":1920,"h":1080,"base":"#000","bg":{…bg spec…},
            "layers":[{"spec":{…}, "at":[cx,cy] | "xy":[x,y], "name":"stem", "file":"burst",
                       "backdrop":16, "opacity":1.0}]}, "out.png")
```
- `at`: 표시 중심. 커서는 끝점이다.
- `xy`: 여백을 뺀 보이는 부분의 왼쪽 위
- `file`: 메인 대신 놓을 분리 파일 키
- `backdrop`: 매트 안쪽 캔버스를 σ로 흐린다(유리 미리보기)
- 부품 PNG는 `workdir`(기본 `out 폴더/parts`)에 남는다.

정지 미리보기 전용이다. 실제 영상 배치는 plan.py가 한다.

| 보드 | 내용 |
|---|---|
| 01 / 02 | 재질 dark / light: 유리 + edge_light, 프리미엄 다크, 흰 히어로, 점선, 그라디언트 테두리, inner_shadow, 알약 4종 |
| 03 / 04 | 위젯 dark / light(KPI, 영역·막대 차트, 표, 도넛, 체크박스, 칸반, 입력, 토스트, 배지·탭, 팀, 지표, 앱) |
| 05 | 절차 그림 10종 + 앱 아이콘 도크 + 아바타 10 |
| 06 | 리본·보케·노이즈·반짝이·bg 프리셋·LUT 적용 비교 |
| 07 | 글자(대문자 크기, 키워드 그라디언트, 페어, 추적, 그라디언트 + 후광, 모노, 9굵기) |
| 10–16 | 히어로 합성(분석 대시보드, 라이트 칸반, 유리 프롬프트, IG 카드, 벤토, 리본 헤드라인, 콜라주 벽) |
| 20 | 카드 항목 전부 dark / light |
| 22 | 부품 타입 전부 |

## 6. 이름 목록

- 아이콘(76): arrow_down arrow_down_right arrow_left arrow_right arrow_up arrow_up_right bell bolt bolt_fill bookmark calendar camera chart chat check check_circle chevron_down chevron_left chevron_right chevron_up clock cloud code dollar download edit eye file filter flag folder globe grid heart heart_fill home image inbox info layers layout list lock loop mail menu mic minus more more_v music pause pie pin play plus refresh rocket search send settings shield sparkle sparkles star star_fill tag trash trend upload user users video wand x zap
- 그림자 프리셋:

| 프리셋 | 값 | 근거 |
|---|---|---|
| `soft` | `[{y:2,blur:6,#0000000F},{y:30,blur:80,#00000024}]` | 측정한 흰 히어로 카드 |
| `float` | `[{y:6,blur:16,#0000001F},{y:40,blur:110,#00000038}]` | 선택 |
| `lift` | `[{y:1,blur:3,#00000014},{y:8,blur:24,#0000001A}]` | 선택 |
| `dark` | `[{y:24,blur:60,#000000B3}]` | 선택 |
| `deep` | `[{y:10,blur:24,#00000080},{y:50,blur:140,#000000CC}]` | 선택 |
| `lift-dark` | `[{y:2,blur:6,#00000059},{y:12,blur:32,#00000066}]` | 선택 |

  라이트 단일 그림자 측정값(오른쪽 아래, 피크 −6~−21 %, 60–68 px): [style.md](style.md) §3.1(ref-08@258.6, ref-13@256.6).
- 팔레트(art): sunset candy ocean aurora ember mint noir lime brand peach ice grape forest
- 앱 팔레트: green blue indigo orange red pink teal yellow purple dark white brand gray black
- bg 프리셋: black dark light light-grad white candy brand sunset aurora ocean lime peach
- LUT 룩: neutral warm-contrast cool-teal punch fade mono

## 7. 측정과 선택 구분

| 값 | 구분 | 출처 |
|---|---|---|
| 글자 크기 | 측정 | [style.md](style.md) §6.2 |
| 다크 카드 `#1D1D2BCC` | 측정 | ref-09@35.9, ref-35@2021 |
| 림 `#FFFFFF73→#FFFFFF0D`, 후광 blur 60, sheen 위 1/3 `#FFFFFF12`, noise 3–5 % | 측정 | |
| 흰 히어로 카드 r40–48, 테두리 4–5 px, 2단 그림자(`soft`) | 측정 | |
| 라이트 판 `#F2F2F5`, `#F6F6F8→#E6E6EB` | 측정 | |
| 리본 160–260 px / blur 60–90 / 코어 30–40 px, blur 12–18 | 측정 | |
| 점선 28/18 @ 4 px, 반짝이 burst 6–8개 | 측정 | |
| 기본 유리 채움 `#FFFFFF1F`, 림 4정지, sheen 0.55 | 선택 | G/01 렌더 비교 |
| edge_light 폭 2, span 0.3, σ 10 | 선택 | G/01, G/12 |
| 그림자 프리셋 `float`, `lift`, `dark`, `deep`, `lift-dark` | 선택 | G/03, G/04 |
| 보케 3단 σ [1.5, 6, 16], 불투명 [0.3, 0.75] | 선택 | G/06 |
| LUT 룩 수치 | 선택 | G/06 비교 |
| AstraCut Blur strength 0.3–0.5 ≈ 1080p에서 σ 20–30 px 느낌 | 추론 | glass_t1.png 한 장을 눈으로 비교 |

## 8. 되풀이해도 같은 그림
같은 spec은 언제나 같은 PNG를 만든다(byte 단위). 시드를 쓰는 부품은 `seed`가 같으면 같다. 돌려주는 정보에는 `scale`(실제로 쓴 배율)이 들어 있다.

## 9. 알려진 한계
- 카드 `glow`는 `pad`를 저절로 늘린다. 그만큼 `display`가 커진다. plan.py는 돌려받은 값을 쓰므로 자리는 맞다.
- 카드 크기를 미리 알려면 `ui.display_size(spec)`를 쓴다(그림자, 후광, edge_light 여백 포함).
- LUT PNG를 AstraCut 필터에 넣어 본 검증은 아직 없다. 픽셀 배치는 요구 규격 `((b%8)*64+r, (b//8)*64+g)`를 따른다.
- Pillow에 raqm이 없어서 커닝이 적용되지 않는다.
- art `title`은 Pillow 기본 렌더라 tracking이 없다. 큰 제목은 `text` 부품을 겹친다.
- 렌더 시간(이 PC):
  - 일반 카드 0.1–0.5 s
  - `screen` 약 7 s
  - gallery 전체 약 80 s
  - 분해(explode)는 렌더의 약 2.7배다(대시보드 17–31 s). `cache`로 다시 부르면 공짜다.
- 분해의 한계는 §10.8에 모았다(등록 안 된 그리기 함수는 항목 깊이로 남는다, 덮는 keep 항목, stage 파일 크기 등).

## 10. 분해(explode): 카드를 움직일 부품으로

규칙: **히어로 카드는 한 장으로 굽지 않는다.** `explode`가 카드를 plate + 부품 PNG + `NAME.parts.json`으로 나누고, plan.py `assemble`이 부품마다 시작·곡선을 준다([decomposition.md](decomposition.md) §3.1). plate 위에 부품을 `order` 순서로 겹치면 한 장 렌더와 픽셀이 같다(verify, §10.6).

| 결과 [M] | 깊이 | 부품 | 그룹 | verify mean / p99 / max | residue 실패 | 시간 |
|---|---|---|---|---|---|---|
| 스탯 카드(900×520) | deep | 14 | 6 | 0.0017 / 0 / 3 | 0 / 14 | 6.9 s |
| 토스트(단독, mag 2, 그룹 바꿈) | deep | 6 | 5 | 0.0049 / 0.016 / 1 | 0 / 6 | |
| 대시보드(1560×900, 패널, 중첩 차트) | deep + stages | 46 | 31 | 0.0016 / 0 / 2.89 | 0 / 46 | 37.1 s |
| 템플릿 dashboard-card `dash`(screen 프리셋) | deep | 130 | 51 | 0.0007 / 0 / 3 | 0 / 130 | 30.8 s |
| 타입 31 × 다크·라이트 × deep·item | | | | 최악 0.0163 / 1.0 | 124개 중 0 | |

시트는 `ui.py explode … --depth deep --sheet`로 만든다. 스탯 카드 시트: icon, label, value, delta, note, chart.grid / area / line / guide / dot2 / dot5 / dot7 / dot9 / tooltip이 각각 한 부품이고 점 PNG에 선 잔상이 없다 [V].

### 10.1 명령

```
python -X utf8 scripts/ui.py explode CARD.json|'{inline json}' OUTDIR [--depth item|deep] [--crop-pad 2] [--name NAME]
                     [--stages [rows|groups|'[["title*"],["k*"]]']] [--scale K] [--sheet] [--cache]
```
- 출력: 요약 한 줄 → 문제마다 `WARN` / `ERROR` 줄 → parts.json 경로. 예: `card: 14 parts + plate, 0 stages, depth deep, scale 2; verify mean 0.0017 p99 0.0 max 3.0; residue checked 14, failed 0`.
- 종료 코드: 0 = ok, 2 = verify 또는 residue 실패.
- `--stages`를 값 없이 주면 그룹마다 한 stage(읽는 순서).

```python
ui.explode(spec, outdir, depth=None, name=None, stages=None, crop_pad=None, scale=None,
           sheet=False, cache=False, strict=False, snap=True) -> dict      # = NAME.parts.json (+ "cached": True)
ui.explode_sheet(res, out_png, width=1600) -> path
```
| 인자 | 값 |
|---|---|
| `depth` | `"item"`(기본) 또는 `"deep"`. 그 밖은 ValueError |
| `name` | 기본 `spec["explode"]["name"]` → `spec["id"]` → `"card"` |
| `stages` | `True`·`"groups"`, `"rows"`, 또는 그룹 glob 목록의 목록 |
| `crop_pad` | PNG px, 기본 2 |
| `strict` | True면 ok가 아닐 때 ValueError |
| `cache` | spec·옵션 `hash`가 같고 파일이 다 있으면 다시 쓰지 않는다 |
| `snap` | 정지 상태 정확 양자화(§10.6). False면 끈다 |

플랜에서는 직접 부르지 않아도 된다. 히어로 레이어에 `"ui"` + `"explode": "deep"`(또는 `"item"`) + `"assemble"`을 쓰면 plan.py가 부르고 spec 해시로 캐시한다. 이미 만든 분해를 쓰려면 `"parts": "NAME.parts.json"`.

| 파일 | 내용 |
|---|---|
| `NAME.png` | 한 장 렌더(= `render()`) |
| `NAME.plate.png` | 부모에 대해 절대 안 움직이는 것 전부(§10.5), 전체 캔버스 |
| `NAME.<part>.png` | 부품 하나, 알파 bbox + `crop_pad`로 자름 |
| `NAME.parts.json` | 목록(§10.3) |
| `NAME.stage{k}.png` | `--stages`일 때만. 누적 합성, 전체 캔버스. assemble은 쓰지 않는다(§10.7) |
| `NAME.check.png` | `--sheet`: 위는 한 장 렌더 + 부품 상자와 이름(kind 색), 아래는 부품마다 알파 강조(a^0.35) + residue 수치. 잔상(ghost)을 여기서 본다 |

### 10.2 spec 키

카드(또는 screen·pill·단독 항목) spec의 `"explode"` 키. 기본값은 `EXPLODE_DEFAULTS`:

| 키 | 기본 | 뜻 |
|---|---|---|
| `depth` | `"item"` | `item` = 최상위 항목 하나가 한 부품, `deep` = 훅이 있는 항목을 하위 부품으로(§10.4). CLI·인자 `depth`가 이긴다 |
| `keep` | `["divider"]` | plate에 굽는 타입·그룹 glob |
| `frames` | `"plate"` | 패널 몸체를 plate에(`plate`) 또는 kind frame 부품으로(`part`: 행 판이 따로 움직인다) |
| `frame_area` | 0.15 | id·role 없는 rect가 컨테이너 면적의 이 비율 이상이면 배경으로 보고 plate에 |
| `split_min` | 36 | deep에서 2단어 이상 제목을 단어로 자동 분할하는 최소 글자 크기 |
| `split` | `{}` | `{"<group[.slot]> glob": "words"\|"chars"\|"lines"\|"none"}` |
| `merge` | `[]` | `[["k1.label", "k1.value"]]`: 여러 부품을 한 부품으로 합친다(첫 부품 이름) |
| `group` | `{}` | `{"<name glob>": "<group>"}`: 부품의 `group`만 바꾼다. `name`은 그대로 |
| `min_area` | 0 | 표시 px² 면적이 이보다 작고 뒤에 겹치는 부품이 없으면 plate에 |
| `stages` | null | §10.7 |
| `crop_pad` | 2 | PNG px |
| `name` | | 파일 이름 앞부분 |

항목 키:
- `"id"`: 그룹 이름. 없으면 `<type><index>`(예: `text16`). 레인에서 부르려면 히어로 항목에는 `id`를 단다.
- `"role"`: 부품 kind를 덮어쓴다(예: `"role": "value"`).
- `"explode"`: `"item"`(이 항목은 한 부품) \| `"deep"` \| `"rows"`(표 행마다 한 부품) \| `"keep"`(plate에).
- `"split"`: text·input·pill에 `words` / `chars` / `lines` / `none`. 명시한 분할은 어느 깊이에서나 적용된다.
- `"<slot>_split"`: 토스트 `title_split`·`sub_split`, checkbox `label_split`.
- deep 자동 분할: 슬롯이 없거나 `title`인 글자 중 2단어 이상이고 크기 ≥ `split_min`(36)이면 단어로(`text16.w0`, `toast.title.w1`). 작은 라벨은 통째로 남는다 [V].
- spec의 `defocus`·`chroma`·`opacity`는 버리고 WARN을 낸다(카드 전체 효과는 레이어에서 준다).

`group` 바꾸기 규칙(assemble 매칭과 관계):
- assemble은 정확한 **부품 이름**을 그룹 이름보다 먼저 찾는다. 그래서 바꾼 그룹 이름이 부품 이름과 같으면 안 된다: `"nav0*": "row0"`(O), `"nav0*": "nav0"`(X, `nav0` 텍스트 부품 하나만 잡힌다).
- 예(대시보드, 측정한 smoke 렌더 r4의 값):
```json
"explode": {"group": {"logo*": "brand", "nav0*": "row0", "nav1*": "row1", "navpill": "row1", "nav2*": "row2", "nav3*": "row3", "nav4*": "row4"}}
```
- 예(단독 토스트: 부품이 전부 그룹 `toast`라 split proxy가 한 그룹으로 센다 → 그룹을 나눈다):
```json
"explode": {"group": {"toast.icon": "t_icon", "toast.check": "t_check", "toast.title*": "t_title", "toast.sub": "t_sub", "toast.time": "t_time"}}
```

### 10.3 parts.json

최상위:
- `version`, `name`, `type`, `depth`, `hash`
- `display` [W, H](NAME.png 표시 px), `canvas_pad`, `origin` [x, y](캔버스 왼쪽 위에서 컨테이너 왼쪽 위까지, 표시 px)
- `scale`(k), `px` [PNG w, h], `crop_pad`
- `one_piece`, `plate`, `plate_extra`(유리 plate의 matte·rim·fill·content·shadow 파일)
- `verify` {mean, p99, max, px, ok, raw{…}}, `residue` {checked, failed[], limits{bbox, out}}
- `ok`, `errors[]`, `warnings[]`, `kept[]`(plate로 간 것), `empty[]`(아무것도 안 그린 하위 부품)
- `parts[]`, `groups[]` {group, read, band, anchor, parts[]}(읽는 순서), `stages[]` {k, path, groups, parts, cum_groups}, `sheet`

부품 하나(assemble이 읽는 계약 필드):

| 필드 | 뜻 |
|---|---|
| `name` | `<group>` 또는 `<group>.<sub>`(파일 접두사 없음). 예: `chart.line`, `bars.bar2.cap`, `title.w0`, `task1.checkbox0.label`. parts[0]은 `plate` |
| `kind` | `EXPLODE_KINDS` 중 하나(아래) |
| `group` | 항목 `id`, 없으면 `<type><index>`. 패널 자식은 `<패널 그룹>.<type><index>`. 단독 루트 항목은 타입. pill 라벨 부품은 `icon`·`label`·`dot`. `explode.group`으로 바뀐다 |
| `item` | `spec.items` 안 최상위 항목 번호. plate·pill 라벨은 null |
| `order` | 그리기 순서. 0 = plate. 이 순서로 겹치면 NAME.png |
| `path` | 절대 경로 `OUTDIR/NAME.<name>.png`. plate는 전체 캔버스 |
| `w` | 부품 PNG의 표시 px 폭(= px ÷ scale) |
| `off` | 부품 PNG 중심 − NAME.png 중심, 표시 px |
| `box` | PNG 사각형(crop_pad 포함), 컨테이너 px |
| `anchor` | 원래 항목의 x,y(패널 오프셋 포함) |
| `x_frac` | 0..1 데이터 x(막대, 막대 라벨, 점, 툴팁, 도넛 조각, 아바타, 탭, 글자 토큰). 그 밖은 null |

- 그 밖의 필드: `uid`(`NAME.<name>`), `h`, `px`, `item_path`, `sub`, `parent`, `read`, `band`, `geom`, `residue`, `text`, `y_frac`(표·행 셀), `merged`.
- assemble은 name, kind, group, order, path, w, off, box, anchor, x_frac, item, text를 읽고 PNG 크기는 파일에서 읽는다.
- kind: plate, frame, icon, label, text, word, char, value, chip, badge, avatar, dot, row, bar, line, area, grid, tooltip, track, fill, knob, check, field, caret, image, glow.
- 통째 텍스트 항목의 kind: 숫자면 `value`, 크기 < 22 또는 색 fg2·fg3이면 `label`, 나머지 `text`.

### 10.4 `_only` 훅 레지스트리: deep에서 무엇이 어떻게 갈리나

구조: 훅이 있는 그리기 함수는 하위 부품을 그리기 전에 `_sub(it, name, box, kind, xf, base, text, yf)`를 부른다.
- 일반 렌더(`it["_only"]` 없음): True를 돌려주고 아무것도 기록하지 않는다. 그래서 일반 렌더는 그대로다(§8).
- 분해 중: 하위 부품의 geometry·kind·x_frac·text를 `it["_subs"]`에 그리기 순서대로 적고, `name in it["_only"]`일 때만 그린다. 부품마다 한 번씩 다시 그리므로 마스크로 오려 내지 않는다.
- **probe pass**(`_only = frozenset()`)는 아무것도 그리지 않아야 한다. 잉크가 나오면(어느 훅도 막지 않는 선이 있으면) 그 항목은 통째 한 부품이 되고 WARN `<group>: the <type> drawer draws strokes outside its sub-parts; kept whole`.

`DEEP_ITEMS`와 하위 부품(`EXPLODE_SUBS`; * = 바탕, 단독 루트 항목이면 plate로):

| 항목 | 하위 부품 → 이름 | kind |
|---|---|---|
| `text` | `w{j}` / `c{j}` / `l{j}`(분할할 때), `fx`(그림자·글로우) | word / char / text, glow |
| `bars`, `bar_chart` | grid, track, `bar{i}`(위 반지름 ≥ 6 px면 `bar{i}.body` + `bar{i}.cap`), `label{i}`, tooltip | grid, track, bar(body·cap 모두), label, tooltip |
| `area_chart`, `sparkline` | grid, labels, area, line(글로우 포함), guide, `dot{i}`(항목 `dots` 목록·"all"·"last"), tooltip | grid, label, area, line, grid, dot, tooltip |
| `toggle` | track*, knob | track, knob |
| `progress` | track*, fill | track, fill |
| `donut`, `progress_ring` | track*, `seg{i}` 또는 fill, label, sub | track, fill, value, label |
| `kpi` | tile*, icon, label, menu, value, delta, sub, spark | frame, icon, label, icon, value, badge, label, line |
| `checkbox` | box, check, label(또는 `label.w{j}`), strike | icon, check, text(word), line |
| `avatar_stack` | `av{i}`, more | avatar |
| `table`, `rows` | head, `row{r}.bg`, `row{r}.c{c}`(+ `.avatar`·`.app`·`.thumb`·`.icon`·`.dot`·`.check`), `row{r}.rule`. 항목 `"explode": "rows"`면 `row{r}` 하나씩. 셀은 `y_frac`을 가진다 | label, row, 셀 내용의 kind, grid / `rows`면 row |
| `kanban_col` | col*, head, `card{j}` | frame, label, row |
| `input` | field*, icon, button, text(또는 `text.w{j}`), caret | field, icon, icon, text(플레이스홀더는 label), caret |
| `toast` | plate*, icon, check 또는 glyph, title(또는 `title.w{j}`), sub(또는 `sub.w{j}`), time | frame, icon, check / icon, text(word), label, label |
| `tabs` | track*, ind, `tab{i}` | track(밑줄형은 grid), fill, label |
| `pill`(라벨) | icon, label(또는 `label.w{j}`), dot | icon, label, dot |

- 이름 = `<group>.<sub>`. 예: `chart.dot5`, `bars.bar6.cap`, `team.av2`, `tabs.ind`, `task2.checkbox0.strike`, `toast.title.w0`.
- **훅이 없는 그리기 함수는 항목 깊이로 남는다**(deep이어도 한 항목 = 한 부품): rect, circle, avatar, icon, app_icon, image, line, badge, divider, glow, sparkle, dots. 배지의 글자와 알약은 한 부품이고, KPI 안의 spark는 한 부품이다(단독 `sparkline` 항목은 갈린다).
- 통째 부품의 kind(`ITEM_KIND`): rect frame, circle dot, avatar avatar, image image, icon·app_icon·sparkle icon, badge badge, line line, divider grid, glow glow, dots dot, panel frame. 훅이 있는 항목이 통째로 남으면: bars·bar_chart bar, area_chart·sparkline line, toggle knob, progress fill, donut·progress_ring fill, kpi value, checkbox check, avatar_stack avatar, table·rows·kanban_col row, input field, toast frame, tabs chip.
- 패널(`panel`)은 어느 깊이에서나 재귀한다. 몸체는 기본 plate로(`frames: "plate"`), 자식은 `<패널>.<type><i>` 그룹의 부품이 된다. 텍스트 분할은 `split`·자동 규칙을 따르고, 정확 분할(`_draw_text_split`)이라 글자가 겹쳐도 이음새나 겹친 픽셀이 없다.

### 10.5 plate로 가는 것

plate = 부모에 대해 절대 안 움직이는 것. 아래만 plate로 가고 나머지는 모두 부품이다.

| plate로 | 조건 |
|---|---|
| `keep` glob | 기본 `["divider"]` |
| 항목 `"explode": "keep"` | |
| 큰 배경 rect | id·role 없음, 컨테이너 면적 ≥ `frame_area`(0.15) |
| 패널 몸체 | `frames: "plate"`(기본) |
| 단독 루트 항목의 바탕 부품 | 토스트 plate, KPI tile, toggle·progress·donut track, tabs track, kanban col |
| 작은 부품 | `min_area` > 0이고 그보다 작으며 뒤에 겹치는 부품 없음 |

- 카드 재질(림, sheen, 정적 그림자, 후광, 축선)은 plate다. 유리 plate는 `plate_extra`로 분리 파일이 따라온다.
- 행 판이 따로 올라와야 하는 리스트는 `frames: "part"`([decomposition.md](decomposition.md) §6).

### 10.6 검사: verify, residue, snap

| 검사 | 문턱 | 실패하면 |
|---|---|---|
| verify: plate + 부품을 `order`로 합성해 한 장 렌더와 비교(premultiplied RGBA, 어느 쪽이든 알파 > 8인 픽셀) | mean < `VERIFY_MEAN` 0.1, p99 ≤ `VERIFY_P99` 2.0(0–255) | ERROR `verify: plate + parts differ from the one-piece render (mean, p99; limits)`, ok false |
| verify max | ≤ 8 | WARN `verify max N at n px around canvas px (x, y)`: mean·p99가 놓치는 국소 그리기 순서 충돌 |
| residue(C9): 부품마다 알파 bbox와 자기 geometry 상자(2 + k PNG px 키움) | bbox ≤ `RESIDUE_BBOX` 1.5배, 상자 밖 알파 ≤ `RESIDUE_OUT` 0.005 | ERROR `residue <part>: alpha bbox Rx its geometry, P % of its alpha outside it`. 다른 부품의 선이 이 부품에 묻은 잔상이다 |

- 종료 코드 2, `strict=True`면 ValueError. `ok`·`errors`·`warnings`는 parts.json에도 있다.
- 그 밖의 WARN: `duplicate part name X -> X.2`, `<group>: the <type> drawer draws strokes outside its sub-parts; kept whole`, `geometry of <type>: ...`, `<defocus|chroma|opacity> dropped`, `stage [...] matches no new group`, `groups in no stage`.
- **snap**(`snap=True`, 기본): 부품 PNG는 8비트 straight 알파라, 여러 획으로 된 옅은 픽셀(트랙, 글로우, 포커스 링)이 두 번 반올림된다(bar_chart 항목에서 카드 픽셀의 약 25 % [M]). snap은 정지 상태에서 그 부품이 맨 위 잉크인 픽셀만 알파 ±1, premultiplied 색 ≤ 1 단계 안에서 고쳐 한 장 렌더와 같게 만든다. 잉크를 더하거나 다시 칠하지 않는다. 원래 수치는 `verify.raw`.
- 측정 [M]: residue 비율 최고 0.96, geometry 밖 알파 0.000 %(모든 사례). snap 없이 mean을 넘던 3개(bar_chart dark item 0.147, input dark deep 0.106, input dark item 0.107)가 snap 뒤 0.016 / 0.012 / 0.007.

### 10.7 stage 합성: explode stages와 assemble collapse

| | explode `--stages` / `stages` | assemble `"collapse": "stages"` |
|---|---|---|
| 만드는 곳 | `NAME.stage{k}.png` | `<shot>.<id>.stage{k}.png`(렌더 모드에서만, 검사 모드는 plate PNG를 가리킨다) |
| 묶음 | 그룹마다(`groups`), 행 띠마다(`rows`), 또는 glob 목록 | 스왑이 6 f 안인 레인끼리 |
| 내용 | 누적(앞 stage 포함), plate 포함, 전체 캔버스 | `xfade` > 0: plate 없음, 누적 아님, 바꾸는 부품만. 히어로 끝까지 산다 |
| 쓰임 | 손으로 쓰는 단계 리빌, 확인용 | 착지한 레인의 부품 레이어를 줄인다([decomposition.md](decomposition.md) §1.4) |

- explode stage 파일은 크다: DASH를 그룹마다 31 stage로 하면 266 MB, 부품 46개 전체는 2.3 MB [M]. 쓰려면 `stages="rows"`나 명시 목록으로.
- assemble은 explode stage를 요청하지 않고 자기 collapse를 만든다. 반투명 부품은 stage 밑에서 `FADE_FIT` 곡선으로 사라져 겹침 밝기 튐이 없다(smoke 컷 5곳 휘도 단차 +0.84–1.46 → −0.14–+0.31 [M]).

### 10.8 한계: 이럴 때는 항목 깊이로

| 상황 | 결과 | 할 일 |
|---|---|---|
| 훅 없는 그리기 함수(rect, circle, avatar, icon, app_icon, image, line, badge, divider, glow, sparkle, dots) | 항목 하나 = 부품 하나 | 따로 움직여야 하는 조각은 카드 항목 둘로 나눠 그린다(예: 배지 글자만 따로 → `text` 항목) |
| probe가 잉크를 그림 | 그 항목만 통째(WARN … `kept whole`) | 그 항목은 항목 깊이 부품으로 쓴다 |
| keep 항목(divider, 큰 rect)이 부품보다 뒤에 그려지고 겹침 | verify ok false(ERROR) | keep 항목을 `items` 앞으로 옮기거나 `"explode": "item"`으로 keep을 푼다 |
| 중첩 그룹 이름 `<panel>.<type><i>` | 패널 자식이 각자 그룹 | 한 단위로 부르려면 `explode.group {"task1*": "row1"}`(부품 이름과 다른 이름) |
| 카드 전체 `defocus`·`chroma`·`opacity`, edge_light 프레임 | 버림(WARN), plate용 `edge*` 없음 | 레이어 키로 준다 |
| 잘린(clip) 컨테이너 | 안티에일리어싱 가장자리에서 1 단계 미만 차이 [I] | 그대로(모든 clip 사례 통과) |
| 읽는 순서 | 띠(max(48 px, 높이 8 %)) 다음 x 순서의 추정 | 레인을 직접 적거나 `explode.group` |
| 속도 | 렌더의 약 2.7배 | `cache`(assemble도 spec 해시로 캐시) |
| snap | 다른 배경 위에서 부품 픽셀이 1 단계 다를 수 있다 [I: 안 보임] | `snap=False` |

### 10.9 assemble로 넘기기

- 레인 `groups`는 parts.json 이름으로 찾는다. 순서: 정확한 부품 이름 → 정확한 그룹 이름 → 그룹 glob(평범한 이름은 `name.*`까지 한 단위) → 부품 이름 glob. 남은 부품은 레인 `rest`(WARN `… in no lane`).
- 이름은 시트(`--sheet`)를 보고 고른다. 위 스탯 카드라면 `icon`, `label`, `value`, `delta`, `note`, `chart`(= chart.* 9부품이 한 단위, 차트 레인이 grid → line → area → dot → tooltip 순서로 나눈다).
- 차트·막대·카운터 레인, 살아 있는 루프, collapse는 [decomposition.md](decomposition.md) §3.1, §1.4. 등장 순서와 개수는 [decomposition.md](decomposition.md) §1.3, §6.
