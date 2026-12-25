# 레퍼런스 팔레트

모션 그래픽에 쓰는 색은 실제 레퍼런스에서 가져온다. 공식 스크린샷, 키아트, 공식 사이트, 프레스킷, 브랜드 가이드가 레퍼런스다. 취향으로 색을 짓거나 ui.py 기본 테마(무채색 + 파랑 `#0099FF`)와 생성기 팔레트(`candy`, `sunset` 등)를 그대로 쓰지 않는다.

이 문서는 색을 뽑아 테마 파일로 만들고 검사하는 절차다. 어떤 조합을 고르는지, 면적, 그라디언트, 샷마다 바꾸는 법, 금지 조합은 [color.md](color.md)에 있다.

- 도구: [`scripts/palette.py`](../scripts/palette.py) `extract` / `theme` / `presets` / `preset` / `board` / `check`, [`scripts/ailook.py`](../scripts/ailook.py) (numpy + Pillow. AstraCut과 렌더 없이 돈다)
- 테마 키와 카드 spec: [ui-parts.md](ui-parts.md) §2, [style.md](style.md)
- 플랜 검사: [plan-format.md](plan-format.md) §12

## 핵심 요약
1. 레퍼런스부터 모은다. ego-browser가 설치돼 있으면 그것을 쓰고(§1.1), 없으면 웹 검색으로 찾는다(§1.2). 출처는 모두 `palette.json`의 `source`에 적는다.
2. 이미지 5–12장을 `palette.py extract`에 넣는다(§2). 이미지 뷰어 바탕과 레터박스는 자동으로 잘린다. base(전체 픽셀)와 accents(채도 높은 픽셀)가 따로 나온다.
3. 사람이 `mood`(3–6개 단어·구)와 역할 이름을 채운다(§3). 색값은 바꾸지 않는다.
4. `palette.py theme`으로 ui.THEMES와 같은 키의 테마를 만든다(§4). 글자색은 바탕과 4.5:1이 될 때까지 명도만 옮긴다(nudge). 레퍼런스 강조색은 옮기지 않는다. 3:1이 안 되면 `fill_only`(면 전용)로 표시하고 글자용 값 `small_text`를 따로 준다.
5. 만든 테마를 비슷한 프리셋과 `palette.py board`로 나란히 본다. 레퍼런스의 채도 비율(`shares.saturated`)을 따라간다(§5).
6. check 단계에서 `palette.py check`를 `plan.py check`와 함께 돌린다(§6). 가장 가까운 견본과 ΔE2000 12를 넘는 hex는 지어낸 색으로 보고 WARN이 뜬다. AI 티가 나는 조합도 여기서 걸린다.
7. 레퍼런스 이미지는 색을 뽑는 데만 쓴다. 영상 안에 넣지 않는다(§7).

## 1. 레퍼런스 모으기
작업 처음에 레퍼런스를 찾았으면([scouting.md](scouting.md)) 그 보드의 그림을 그대로 쓴다. 색만 따로 더 모을 때 이 절을 따른다.

무엇을 모으나:
- 공식 출처만 쓴다. 스토어 페이지(Steam, App Store, Play), 공식 사이트의 미디어·프레스킷, 브랜드 가이드(PDF·웹), 공식 트레일러의 스틸.
- 제외: 팬아트, 리뷰 썸네일, 다른 사람의 재편집, AI 생성 이미지, 압축이 심한 SNS 재업로드.
- 장면을 섞는다. 실내·실외, 밝은 장면과 어두운 장면, UI·HUD가 보이는 장면을 고루 넣는다. 메뉴 화면 한 장이 반을 차지하면 팔레트가 메뉴 색이 된다.
- 5–12장. 3장보다 적으면 한 장면의 조명이 팔레트를 정해 버린다.
- 브랜드 가이드에 공식 hex가 있으면 그 값이 측정값보다 앞선다. 공식 hex는 §3에서 `base`·`accents`에 그대로 적고 출처를 단다.
- 영상에서 뽑을 때는 프레임을 PNG로 저장한다. JPEG 프레임은 채도 높은 색이 최대 19 단계 틀어진다([color.md](color.md) §10). `extract`에 JPEG를 넣으면 NOTE가 뜬다.

### 1.1 ego-browser가 있을 때 (먼저)
확인: Git Bash `which ego-browser`, PowerShell `Get-Command ego-browser`. 있으면 이 경로를 쓴다.

1. **`ego-browser skill`을 먼저 실행해 출력된 안내를 읽고 따른다.** 버전마다 API가 다르고 Playwright가 아니다. 이 문서의 코드는 v2.3 기준 예시다. 안내와 다르면 안내를 따른다.
2. 새 폴더를 만든다: `C:/Users/<name>/ego/<주제>-palette-<YYYYMMDD>/`. 라운드마다 새 스크립트 파일(`round-01.mjs`, `round-02.mjs`…)을 쓴다. 경로는 모두 절대 경로다.
3. 라운드 1: 태스크 스페이스를 만들고(`createTaskSpace`) 공식 스토어·사이트·프레스 페이지로 간다(`goto`). `snapshot()`이나 `evaluate()`로 공식 스크린샷·키아트 이미지 URL을 모은다. 스크린샷 한 장으로 볼 수 있는 것을 굳이 찍지 않는다.
4. 라운드 2: 같은 이름으로 스페이스를 다시 연다(`useTaskSpace`). 이미지 URL마다 `goto`한 뒤 `page.screenshot({ path })`로 새 폴더에 `ss0.png`, `ss1.png`…를 저장한다. 이미지를 화면에 꽉 채우면 픽셀이 늘어난다. 뷰어의 회색 바탕은 그대로 둬도 된다. `extract --mask-bg auto`가 잘라낸다.
5. 라운드 3: `useTaskSpace(이름)` 후 `task.finish({ keep: [] })`. 목표가 끝나면 매번 한다.
6. 로그인·연령 확인처럼 사용자가 해야 하는 단계가 나오면 ego 안내의 handoff 규칙을 따른다. 대신 입력하지 않는다.

라운드 2 예시 (Git Bash, Steam 스크린샷 URL을 라운드 1에서 모았다고 가정):
```bash
ego-browser nodejs <<'EOF'
const task = await useTaskSpace("lethal company palette research");
const page = task.page("p1");
const urls = [/* 라운드 1에서 모은 공식 이미지 URL */];
const dir = "C:/Users/<name>/ego/lc-palette-20261220";
for (const [i, u] of urls.entries()) {
  await page.goto(u);
  await page.evaluate(() => { const im = document.querySelector("img"); document.body.style.margin = "0";
    if (im) { im.style.width = "100vw"; im.style.height = "100vh"; im.style.objectFit = "contain"; } });
  console.log(await page.screenshot({ path: `${dir}/ss${i}.png` }));
}
EOF
```
PowerShell에는 heredoc이 없다. 같은 내용을 UTF-8 `.mjs`로 저장하고 `ego-browser nodejs -e "await import('file:///C:/.../round-02.mjs')"`로 돌린다(ego 안내 "PowerShell" 절).

### 1.2 ego-browser가 없을 때
1. 웹 검색(WebSearch)으로 공식 출처를 찾는다. 검색어 예: `"<제목> official screenshots"`, `"<제목> press kit"`, `"<브랜드> brand guidelines colors"`, `"<브랜드> brand palette hex"`. 결과 중 공식 도메인만 고른다.
2. 브랜드 가이드나 공식 페이지에 hex가 적혀 있으면 그 값과 URL을 적는다. 이미지가 없어도 이 값으로 §3의 palette.json을 손으로 쓸 수 있다. 값마다 출처를 단다.
3. 이미지 파일이 필요하면 파일 이름, 출처, 크기를 사용자에게 말하고 허락을 받은 뒤 받는다. 받은 파일은 새 빈 폴더에 둔다. 그다음 §2로 간다.
4. 이미지도 공식 hex도 못 구했으면 색을 짓지 않는다. 사용자에게 레퍼런스를 달라고 하거나, 잰 조합 18개 중 하나를 고르고(`palette.py presets`, [color.md](color.md) §2) 그 사실을 보고한다.

## 2. 추출: `palette.py extract`
```bash
python -X utf8 scripts/palette.py extract C:/Users/<name>/ego/lc-palette-20261220/ss*.png \
       --out <플랜 폴더>/palette/lethal.palette.json [--k-base 8] [--k-accent 7] [--mask-bg auto]
```
하는 일:
- **바탕 자르기** (`--mask-bg auto`): 가장자리 2 px가 평평한(90 % 이상이 ±6 이내) 변이 두 개 이상이고 그 색이 같으면 이미지 뷰어 페이지로 보고, 그 색이 90 % 이상인 행·열을 바깥에서부터 잘라낸다. 안쪽에 위아래(또는 좌우) 대칭인 검은 띠가 있으면 레터박스로 보고 한 번 더 자른다. 회색·검정·흰색 바탕만 자른다. 색이 있는 평평한 바탕은 포스터의 바탕색이므로 남긴다. 한 변만 평평하면(검은 하늘 등) 자르지 않는다. 뷰어 바탕색을 직접 줄 때는 `--mask-bg "#D9D9D9"`, 끄려면 `none`.
- **축소**: 잘린 그림을 480×270 안으로 BOX 축소한다(`--max-side`). 픽셀은 최대 20만 개를 등간격으로 뽑는다.
- **base**: 모든 픽셀을 CIELAB에서 k-means(`--k-base`, 기본 8)로 나눈다. ΔE2000 5 미만인 중심은 합치고 0.3 % 미만인 덩어리는 버린다. 중심 자체가 채도 높은 덩어리는 accents 쪽이 이름을 붙이므로 base에서 뺀다(`params.base_saturated_dropped`).
- **accents**: HSV `s > 0.5`이고 `v > 0.5`인 픽셀만 따로 k-means(`--k-accent`, 기본 7)를 돌린다. 채도 높은 픽셀의 1 % 미만인 덩어리는 버린다.
- **역할 이름**: base는 L* 구간으로 붙인다. `black` < 6 ≤ `shadow` < 15 ≤ `deep` < 28 ≤ `mid` < 45 ≤ `fog` < 65 ≤ `light`. accents는 색상각으로 `red` `orange` `yellow` `green` `teal` `blue` `violet`을 붙인다. 겹치면 `_2`, `_3`이 붙는다. base는 어두운 것부터, accents는 면적이 큰 것부터 적힌다.
- **결정적**: 같은 파일과 같은 옵션이면 같은 JSON이 나온다(k-means++ 시드 `--seed` 0).

출력:
| 파일·필드 | 뜻 |
|---|---|
| `palette.json` `source`, `mood` | `FILL: …` 자리표시. §3에서 채운다(`--source`, `--mood`로 바로 줘도 된다) |
| `images[]` | 원본 경로, 크기, 잘라낸 그림 상자 `content_box`, 잘린 바탕색 `masked_bg` |
| `base`, `accents` | `{역할: "#RRGGBB"}` |
| `shares` | `dominant`(주조 명도 쪽 무채 픽셀), `neutral_rest`(나머지 무채), `saturated`(s>0.5, v>0.5), `mean_L`, `summary` |
| `swatches[]` | 견본마다 hex, 면적 `share`, L* C* h, 색상 이름 |
| `<out>.swatch.png` | 견본 띠: base 어두운 것→밝은 것, 그다음 accents. 이름, hex, 면적 %가 적힌다 |
| `<out>.contact.png` | 잘라낸 입력 이미지 썸네일 + 견본 띠. 바탕이 제대로 잘렸는지 여기서 본다 |

읽는 법:
- contact 시트에서 회색 뷰어 바탕이나 흰 여백이 보이면 자르기가 실패한 것이다. `--mask-bg "#색"`으로 다시 돌린다. 거꾸로 그림의 바탕(검은 무대, 흰 종이)까지 잘렸으면 `--mask-bg none`으로 돌린다. 출력의 `masked flat bg`가 잘린 색이다.
- base 띠가 레퍼런스의 첫인상과 다르면(예: 남색이 보이는데 원작은 갈색 그림자) 이미지 구성이 치우친 것이다. 장면을 바꾸거나 더한다.
- 면적 0.1–0.5 %짜리 accent도 HUD·경고등처럼 원작의 인상을 만드는 색일 수 있다. 면적이 작다고 지우지 않는다.

## 3. 무드와 역할 적기 (사람이 한다)
`palette.json`을 열어 채운다.
- `mood`: 레퍼런스를 보고 3–6개 단어·구를 쓴다. 색만이 아니라 질감과 빛도 쓴다. 예: "따뜻하고 더러운, 안개 낀 산업 공포. 그림자는 남색이 아닌 갈흑색, 먼지 낀 엄버와 안개 회색, 채도 낮음(채도 픽셀 ~4 %). 강조는 HUD 주황, 위험 빨강, 경고 노랑, 흐린 터미널 청록. 필름 그레인, 볼류메트릭 안개, 손전등 블룸".
- `source`: URL, 캡처 도구(ego-browser / 검색), 날짜, 장수. 공식 hex를 썼으면 그 문서 URL.
- 역할 이름은 바꿔도 된다(`fog_3` → `bone`, `red` → `danger_red`). **hex는 바꾸지 않는다.**
- 값 뒤에 메모를 달아도 된다: `"hud_orange": "#D48862 (measured; 화면에서는 블룸 때문에 ~#E8762A로 읽힌다)"`. theme과 check는 문자열의 첫 `#RRGGBB`만 읽는다. 화면 인상이 측정값과 다르면 메모에 근거를 적고, 쓸 값을 첫 hex로 둔다.
- 고객의 공식 브랜드 hex는 `"brand": ["#RRGGBB"]`에도 적는다. ailook이 그 색을 라이브러리 기본색으로 보지 않는다.
- 어떤 색을 면으로만 써야 하면 `"fill_only": ["역할"]`을 적는다. theme이 그대로 옮긴다.
- 군집에 안 잡힌 작은 색(터미널 글자 등)을 더할 때는 그 색을 본 이미지와 위치를 메모에 적는다. 본 적 없는 색은 넣지 않는다.
- 노이즈 군집(UI 글자 테두리의 섞인 색 등)은 지워도 된다. 지운 것은 메모로 남긴다.

## 4. 테마: `palette.py theme`
```bash
python -X utf8 scripts/palette.py theme palette.json --name lethal [--bg ROLE|HEX] [--surface ROLE|HEX] [--fg ROLE|HEX] \
       [--accent hud_orange] [--accent2 hazard_yellow] [--good ..] [--bad ..] [--warn ..] [--fill-only ROLE,ROLE] \
       [--base dark|light] --out lethal.theme.json
```
- 바탕을 이미 알면 `--bg`로 정한다. 주지 않으면 무채 견본 중 가장 어두운(밝은) 것을 고르므로, 초록 밭이나 노란 판 같은 채도 바탕은 강조색으로 읽힌다. `--bg`를 주면 `--base`는 글자가 더 잘 읽히는 쪽으로 저절로 정해진다.
- 값은 견본 역할이나 hex다. 견본과 ΔE2000 2 안의 hex는 그 견본으로 본다. 견본에 없는 hex는 `derived`에 남고 check가 레퍼런스 색으로 치지 않는다. 계속 쓸 색이면 palette.json에 출처와 함께 적는다.

출력 JSON:
| 필드 | 뜻 |
|---|---|
| `theme` | ui.THEMES["dark"]와 같은 17개 키: `surface surface2 raised line track fg fg2 fg3 accent accent2 good bad warn invert invert_fg border chip` |
| `bg` | 화면 바탕색. bg 레이어 `{"type": "bg", "base": bg}`에 쓴다 |
| `base` | `dark` / `light`. 카드 spec의 `"theme"` 값 |
| `overrides` | 카드·파트 spec에 펼쳐 넣는 키(`accent accent2 good bad fg fg2 fg3`). ui._theme가 spec에서 이 키들만 읽는다 |
| `roles` | 각 키가 어느 견본에서 왔는지(`blend shadow->deep 0.59` = 두 견본 사이 Lab 보간) |
| `cta` | 주 버튼 `{bg, fg}`. 기본은 무채색(`invert`)이다. 색 버튼은 그 색이 주인공인 샷에만 쓴다 |
| `fill_only` | 바탕이나 판과 3:1이 안 되는 강조색 키. 도형만 채운다. 글자와 가는 선에 쓰지 않는다 |
| `small_text` | `{키: hex}`. 4.5:1이 안 되는 강조색의 글자용 값. 색상은 같고 명도만 다르다 |
| `contrast` | WCAG 대비비. `fg/bg`, `fg/surface`, `fg/raised`, `fg2/surface`, `fg3/surface`(참고만), 강조색 5개의 `/bg`, `/surface` |
| `nudged` | 대비 때문에 명도를 옮긴 글자색: 원래 값, 새 값, ΔE2000, 이유 |
| `derived` | 견본이 아닌 키. 보간한 surface류, 손으로 준 hex, 레퍼런스에 없어 기본값을 쓴 상태색 |
| `spare_accents` | 테마에 안 쓴 accent. 일러스트·글로우에 쓴다 |
| `palette` | base·accents 사본. check가 이 파일 하나로 돈다 |

배정 규칙:
| 키 | dark 기준 | light 기준 |
|---|---|---|
| `bg` | `--bg`. 없으면 가장 어두운 견본. 순수 검정(L* < 3) 위에 L* < 15인 견본이 있으면 그것(순수 검정은 안개·그림자 층을 납작하게 만든다) | 가장 밝은 견본. 순수 흰색(L* > 98) 아래 L* > 88인 견본이 있으면 그것 |
| `surface` `surface2` `raised` | `--surface`. 없으면 bg L* +7 / +12 / +17. 4 안의 견본이 있으면 그것, 없으면 위아래 견본의 Lab 보간. `--bg`가 채도 바탕이면 같은 색상의 더 밝은 값 | bg L* +3 / −4 / +3. `--bg`가 채도 바탕이면 가장 밝은 무채 견본 |
| `fg` | `--fg`. 없으면 가장 밝은 견본 | `--fg`. 없으면 가장 어두운 견본 |
| `fg2` `fg3` `line` `track` `border` `chip` | fg + 알파(ui.THEMES와 같은 알파 A6 5C 14 1A 1F 0F) | fg + 알파 |
| `accent` | `--accent` 또는 면적이 가장 큰 accent | 같음 |
| `accent2` | `--accent2` 또는 accent와 색상 이름이 다르고 ΔE2000 > 20인 첫 accent | 같음 |
| `good` / `bad` / `warn` | green→teal / red / yellow→orange 순으로 첫 accent. 없으면 기본값(`derived`에 적히고 3:1까지 명도를 옮긴다. check는 이 값을 견본으로 치지 않는다) | 같음 |
| `invert` / `invert_fg` | fg / bg | 같음 |

대비 보장(글자색은 못 맞추면 명도만 옮긴다. 색상각과 채도는 유지하고 sRGB 밖이면 채도만 줄인다):
- `fg`는 bg, surface, raised 모두와 4.5:1 이상.
- `fg2`(알파 합성)는 surface 위에서 4.5:1 이상. 모자라면 알파를 올린다.
- 레퍼런스 강조색 5개는 잰 값 그대로 둔다. 3:1이 안 되면 `fill_only`에, 4.5:1이 안 되면 `small_text`에 글자용 값이 생긴다. 회색에 가까운 강조색(C* < 8)은 글자용 값을 만들지 않는다. 그때는 `fg`를 쓴다.
- stderr의 `NUDGE …`, `DERIVED …`, `FILL ONLY …` 줄을 사용자 보고에 옮긴다. ΔE2000 10을 넘는 글자색 nudge는 원작 인상이 바뀐 것이다. 다른 견본을 `--fg`로 고르는 것이 낫다.

플랜에 적용:
- 카드·파트: `{"type": "card", "theme": "<base>", "fill": theme.surface, …overrides}`. 그 밖의 hex(테두리 빛, 테두리, 그림자 색)도 theme·palette 값에서 고른다. 강조색 후광을 카드에 두르지 않는다. 빛은 `edge_light`로 준다([color.md](color.md) §4.2).
- 버튼: `{"type": "pill", "fill": cta.bg, "color": cta.fg}`. 강조색으로 쓰는 낱말은 `small_text`에 값이 있으면 그 값을 쓴다.
- 배경: `{"ui": {"type": "bg", "base": bg, …}}`. 그라디언트와 메시 색도 견본에서 고른다. 이름 붙은 색 배경(`"preset": "candy"` 등)은 check가 WARN을 낸다.
- Python 생성기(build.py 등)가 ui를 같은 프로세스에서 import하면 `ui.THEMES["lethal"] = theme`로 등록하고 `"theme": "lethal"`을 써도 된다. 그때만 `surface2` `raised` `line` `track` `border` `chip`까지 바뀐다. plan.py를 따로 실행하면 등록이 사라지므로 spec 경로(위)를 쓴다.
- 이름 붙은 생성기 팔레트(`"palette": "candy"`)는 쓰지 않는다. 쓰면 check가 WARN을 낸다.

## 5. 레퍼런스의 비율 따라가기
샷마다 쓰는 면적은 [color.md](color.md) §3에 있다. 레퍼런스가 있으면 아래가 앞선다.
- `shares.saturated`가 4 %면 영상의 채도 높은 면적도 4 % 안팎(넓어도 그 2배)에 둔다. 저채도 원작을 네온으로 칠하지 않는다.
- 레퍼런스 명도 구조를 지킨다. 어두운 원작(`mean_L` < 50)이면 `base: dark`, 밝은 원작이면 `light`다. `--base`로 뒤집으면 보고에 이유를 적는다.
- 순수 흑백은 그림자·하이라이트 오버레이(`#00000066`, `#FFFFFF14`)에만 쓴다. 원작에 없으면 surface나 글자에 쓰지 않는다.
- 측정값을 "더 예쁘게" 채도나 명도를 올리지 않는다. 바꿀 수 있는 것은 §4의 글자색 nudge와 §3의 근거 있는 메모뿐이다.

## 6. 검사: `palette.py check`
check 단계에서 `plan.py check`와 함께 돌린다. 플랜 최상위에 `"palette": "lethal.theme.json"`(플랜 파일 기준 경로, 기준은 `"palette_de"`, 기본 12)을 적어 두면 `plan.py check`가 같은 검사를 스스로 부른다(plan-format §12.6). 따로 돌릴 때는:
```bash
python -X utf8 scripts/plan.py check plan.json            # "palette" 키가 있으면 아래 검사가 포함된다
python -X utf8 scripts/palette.py check lethal.theme.json plan.json [--de 12] [--strict] [--no-ailook]
```
- 플랜 JSON 안의 hex 문자열(`#rgb`, `#rgba`, `#rrggbb`, `#rrggbbaa`)을 모두 모아, 알파를 뺀 색과 가장 가까운 견본의 ΔE2000을 잰다. 견본은 palette의 base·accents이고, theme 파일을 주면 theme 값(nudge된 색, 보간한 surface)과 `bg`도 들어간다. `small_text` 값도 들어간다. 레퍼런스에 없어 기본값을 쓴 상태색과 손으로 준 hex는 견본이 아니다.
- `WARN palette: #FFB21A x58 (e.g. shots[0].layers[5].color) is dE2000 18.5 from … hazard_yellow #D3CB24` = 레퍼런스에 없는 색이다. 가장 가까운 견본으로 바꾸거나, 그 색이 보이는 레퍼런스를 더 모아 palette에 넣는다.
- 면제: 순수 `#000000`/`#FFFFFF`(알파 무관), 알파 0인 색.
- 그 밖의 WARN: `"palette": "<이름>"` 생성기 팔레트, 이름 붙은 색 배경, `source`나 `mood`가 비었거나 `FILL`로 시작할 때.
- 이어서 `ailook.py`의 규칙(색, 샷 리듬, 문구)을 테마와 플랜에 돌린다. 규칙과 대신 쓸 조합은 [color.md](color.md) §7–9에 있다. `FAIL ailook …`이 있으면 언제나 exit 1이다.
- `--strict`: WARN이 하나라도 있으면 exit 1. `--de`로 기준을 바꾼다(기본 12. 5 이하는 같은 색으로 읽히고, 12를 넘으면 다른 색으로 읽힌다).
- 한계: 플랜 JSON의 hex만 본다. `[r,g,b,a]` 목록 색, 생성기 코드 상수, 미리 그린 PNG 아트의 색은 보지 않는다. 생성기 상수는 theme 파일에서 읽어 쓰게 만들어 두면 이 검사로 함께 잡힌다.

## 7. 금지
- 레퍼런스 이미지(스크린샷, 키아트, contact 시트)를 영상 레이어로 넣지 않는다. 색을 뽑는 데만 쓴다.
- 출처 없는 색을 넣지 않는다. 기본 테마의 파랑, 생성기 팔레트, "어울릴 것 같은" 색 모두 해당한다.
- 레퍼런스 사이트에 로그인, 동의, 결제를 대신 하지 않는다. 필요하면 사용자에게 넘긴다.

## 8. 예: Lethal Company (2026-12-20)
- 수집: ego-browser, Steam 스토어(app 1966720) 공식 스크린샷 9장, `C:/Users/<name>/ego/lc-palette-20261220/ss0..ss8.png`(Chrome 이미지 뷰어 회색 바탕 포함).
- extract: 뷰어 바탕(#C6C6C6–#D9D9D9)이 9장 모두 잘렸다. `shares`는 어두운 base ~66 %, 나머지 중립 ~30 %, 채도 ~4 %다. 손으로 쓴 이전 기록(~65 / ~31 / ~4 %)과 맞는다.
- palette.json 역할: base `black #050504`, `shadow #1C1915`, `deep #37312C`, `umber #564A41`, `fog #6D6965`, `dust #92897C`, `bone #CAAC94`. accents `danger_red #E54B4E`, `rust_red #C64334`, `hud_orange #D48862`, `copper #A8694F`, `hazard_yellow #D3CB24`, `terminal_teal ~#5FD3A8`.
- theme(`--accent hud_orange --accent2 hazard_yellow`): bg `#1C1915`(shadow), surface `#2C2722`(shadow→deep 보간), fg `#CAAC94`(bone, bg 대비 8.2:1), accent `#D48862`(6.3:1), bad `#E54B4E`(4.5:1), good `#5FD3A8`, warn `#D3CB24`. nudge는 fg2 알파 A6→BE 하나다.
- check를 v1 플랜에 돌리면 앰버 `#FFB21A`(58회), 웜화이트 `#EDE6D6`, 청회색 `#8A93A3`이 WARN으로 나온다. v1이 색을 지어냈다는 뜻이다.
