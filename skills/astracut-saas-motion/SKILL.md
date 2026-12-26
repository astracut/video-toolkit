---
name: astracut-saas-motion
description: SaaS·앱 제품 모션그래픽(제품 소개, 기능 티저, UI 애니메이션, 대시보드·채팅·프롬프트·토스트·가격표, 로고 엔드카드)을 AstraCut에서 숙련된 모션 디자이너 수준으로 만드는 연출 가이드. 작업마다 레퍼런스를 먼저 찾아(ego-browser, 없으면 웹 검색) 재고, 처리안 셋과 템플릿 시험으로 흔한 영상을 거르고, 감독 패스로 메시지·모티프·이음·리듬을 정한 뒤 샷 계획 JSON을 plan.py로 검사하고 짓는다. 움직임 곡선과 길이, UI 분해와 조립, 카메라와 3D 깊이, 전환, 색 조합과 AI처럼 보이는 금지 조합, 룩 10종, 효과음, 바로 쓰는 AstraCut 모드 6팩과 새 모드 만드는 법, 이어진 영상용 film.py, 렌더 검사(motioncheck.py)와 독립 검토 채점표가 들어 있다. 영상·티저·프로모·모션그래픽·쇼츠를 만들거나, 만든 영상이 밋밋하거나 AI처럼 보여 고칠 때 쓴다.
---

# SaaS 모션 (AstraCut)

제품 영상을 짜고, 짓고, 검사하는 방법이다. 전문가 영상을 프레임 단위로 잰 값에서 나왔다. 이 문서에는 순서와 규칙만 있고 숫자의 근거는 참고 문서에 있다. 숫자는 **60 fps 프레임(f)**이고 괄호는 초다. `%W`·`%H`는 화면 폭·높이에 대한 비율이다.

- 편집기를 다루는 법(명령, 좌표, MCP, 오류): [../astracut-build/SKILL.md](../astracut-build/SKILL.md)
- 효과음 찾기, 내려받기, 역할표: [../astracut-sfx/SKILL.md](../astracut-sfx/SKILL.md)

**결함이 없는 것은 출발선이다.** 검사는 모두 통과했는데 흰 카드, 회색 상자, 서 있는 카메라, 설명하는 문장뿐인 영상은 이 스킬의 결과가 아니다. 주문이 조용한 영상이 아니면 기본은 `signature`다: 카메라가 가고, 물체가 다음 물체가 되고, 그룹이 컷을 넘어 산다.

## 1. 먼저 지킬 규칙
검사 코드 B·V·C·P는 [plan-format.md](references/plan-format.md) §12에 있다. FAIL은 렌더 전에 고친다.

| # | 규칙 | 검사 |
|---|---|---|
| 1 | **한 번에 하나.** 샷마다 문장 하나(`message`), 등장하는 레이어마다 하는 일(`role`). 한꺼번에 움직이는 것은 카메라와 큰 물체 하나까지이고, 이름표와 값은 그것이 선 뒤에 온다. 지워도 문장이 살아 있으면 지우고, **남은 하나를 크게 한다**(크기, 색 면, 카메라) | B1, P-STAGE |
| 2 | **중요한 것이 쉰다.** 읽을 줄은 온전히 선 뒤 **낱말마다 12f(0.2 s), 적어도 30f** 서 있다. 숫자·결과 45f, 영상의 마지막 줄 84f(1.4 s). 함께 서 있는 줄은 더한다. 쉬는 시간을 먼저 잡고 남는 프레임으로 움직인다. 쉬는 동안 사는 것은 하나까지, 루프나 새 부품으로 채우지 않는다 | B2, B3, B21, V11 |
| 3 | **모든 이음은 무언가를 넘긴다.** 컷마다 `join.carry`: 모양, 그릇, 끌고 가는 것, 한 세계, 자리, 속도. 넷 중 셋은 물체를 넘기고, 15 s에 종류가 둘 이상이다. 넘긴 것 옆의 것은 한 프레임에 사라지지 않는다. `plain`에는 이유를 적는다 | B4, B5, B24 |
| 4 | **주장은 화면이 증명한다.** 증명하는 샷(`director.proof`)이 절정이고 시간을 가장 많이 받는다: 움직임 60–75f, 자기 카메라, 뒤에 조용한 10f, 그다음에 글이 온다. 결과는 45f 온전히 보이고 아무것도 가리지 않는다 | B22 |
| 5 | **길고 부드러운 꼬리.** 중심 움직임 36–64f, 카메라 45–80f, 작은 부품 18–30f, 클릭에 답하는 UI 0–12f. `dur`를 비우면 역할이 길이를 정한다. 모자라면 키를 더하지 말고 프레임을 더 준다. 떨어지는 것은 닿은 뒤 두 번 가라앉고, 물체마다 무게가 다르다([principles.md](references/principles.md) §3.8) | B6, B7 |
| 6 | **퇴장은 빨라지기만 하고 정말 나간다.** `leave` 또는 `[0.6, 0, 0.9, 0.7]`, 길은 화면 밖에서 끝난다. 줄어 사라지는 것은 2 %에서 끝낸다 | B9 |
| 7 | **UI는 물결 2–3개로 선다.** 한 장으로 통째 들이지 않고(`explode` + `assemble`), 낱개로 흩지도 않는다. 물결 안 간격 3–6f로 고르게, 물결 사이 18–42f 쉼, 읽는 순서로 | B10, `glued hero` |
| 8 | **눈을 넘긴다.** 다음 것은 앞 것이 멈춘 자리에서 15 %W 안에서, 앞 움직임이 50–70 %일 때 시작한다. 한 물체의 두 움직임은 모서리에서 서지 않는다 | B11, B12 |
| 9 | **읽히는 글.** 대비 4.5:1, 메시지 대문자 높이 3.5 %H 이상, 크기는 하는 일이 정한다(제목 8, 포스터 14, 숫자 20–28 %H). 단어 단위로, 읽는 순서로 열린다(끝 글자가 먼저 보이지 않는다). 글자 단위는 영상에 한 번. 읽는 동안 줄은 화면 안에 온전히 있고 아무것도 그 위를 지나가지 않는다 | B14, B21, V11 |
| 10 | **멈춘 화면은 포스터다.** 주인공 하나, 빛 한 방향, 재료나 선 하나, 크기 대비 ×3.5, 색은 점이 아니라 면. 기본값 UI(흰 카드, 회색 상자)는 [style.md](references/style.md) §10.7의 표로 바꾼다. 움직여야 좋아 보이는 그림은 다시 그린다 | B15, §7 |
| 11 | **세계 하나.** 테마 하나, 이끄는 색 하나, 포인트색은 화면의 0.5–2 %, 면으로 쓰면 40 % 이상. 바뀌면 화면 안 물체가 바꾼다. 색은 레퍼런스에서 뽑고, AI처럼 보이는 조합을 쓰지 않는다 | B16, `palette`, ailook |
| 12 | **모티프 하나가 여러 일을 한다.** 제품에 이미 있는 모양에 일 네 가지를 찾는다. 이음이나 등장 3곳은 검사가 보는 최소다 | B17 |
| 13 | **원인과 결과.** 누르면 2f 안에 답한다. 커서는 글자 없는 쪽에서 와서 클릭 전 5–14f 쉬고 결과를 가리지 않는다. 화면 속 시각, 합계, 이름이 서로 맞는다 | B13 |
| 14 | **카메라가 이야기를 데리고 간다. 가는 것은 진짜 카메라다.** 물체는 세계에 서 있고 카메라 하나가 그 사이를 지나간다. 물체나 null을 한꺼번에 밀거나 키워서 카메라인 척하지 않는다. 뒤에 서 있는 것(선이 있는 바탕, 벽, 다른 깊이의 물체)이 없으면 진짜 카메라도 물체가 움직이는 것으로 보인다([depth-camera.md](references/depth-camera.md) §0). 영상 전체를 한 문장으로 쓰고, 샷마다 시작 그림과 끝 그림을 정한다. 10 s에 150–400 %W, 그림 2–4개. 이동마다 갈 곳과 원인이 있고, 잇단 두 이동은 방향·길이·곡선 가운데 둘이 다르다. 떠다니기는 세지 않는다. 부품이 서는 동안 ≤ 15 %W/s, 클릭 앞뒤 20f에 정점 없음, 작은 글 ≤ 16 px/f, 끝은 짜인 화면. 거의 세우는 것은 `quiet`뿐이다 | B23, B25, V10, C-1–C-20, B13 |
| 15 | **튐과 예비 동작은 예산이다.** 기본 넘침 0, 작은 부품 4 %까지, 이름 붙인 부품 하나만 12 %(`playful`). 예비 동작·스프링 종류는 영상에 2까지, 곡선 이름은 4까지 | B8, B20 |
| 16 | **고르지 않은 리듬.** 생각이 끝나는 곳에서 자른다. 샷 길이가 서로 다르고, 가장 바쁜 샷은 가장 조용한 샷의 2배 이상 움직인다. 티저의 평균은 96–120f | B18, V3 |
| 17 | **조용한 끝.** 마크, 이름, 한 줄. 60f 안에 다 서고 60f, 읽을 줄이 있으면 84f 쉰다. 그 줄은 첫 문장을 되풀이하지 않고, 영상이 글을 쓰던 방법으로 온다. 칩, 버튼, 루프를 두지 않는다 | B19, V4 |
| 18 | **직선은** 불투명도, 루프, 카메라 바닥, 기계 회전에만. 등장은 느리게 출발하고, 첫 프레임에 이미 다 와 있지 않는다 | P-SLOW, P-TELE |
| 19 | **시각 단위 하나 = 리그 하나 = AstraCut 그룹 하나**(복합 클립, `label` = 이름, 꼭 적는다. 무엇인지 알 수 있는 말로). 주 움직임은 리그에, 자식은 `follow`. 보이는 레이어는 샷 최대 36, 평균 18까지 | P-STRUCT, `layers` |
| 20 | **모드는 있는지 확인하고 쓴다.** AstraCut은 없는 모드를 말없이 건너뛴다. 센 모드는 한 샷에 하나 | `mods --need` |
| 21 | **소리는 적게, 내려받은 것으로.** 코드로 소리를 만들지 않는다([astracut-sfx](../astracut-sfx/SKILL.md) 2절). 큰 소리는 샷마다 하나, 나머지는 6 dB 이상 낮게. 중심의 착지가 박자에 온다. 음악이 밑에 깔린다 | B20, [sound.md](references/sound.md) §0 |
| 22 | **만든 사람이 채점하지 않는다.** 검사 통과는 결함이 없다는 뜻이지 좋다는 뜻이 아니다 | §7 |

## 2. 일하는 순서
앞 단계가 정해지기 전에 다음으로 가지 않는다. 5단계 전까지는 영상 전체의 플랜 JSON을 쓰지 않는다(3단계의 한 장짜리 플랜은 된다).

**1. 레퍼런스 찾기.** [scouting.md](references/scouting.md)
- `ego-browser`가 있으면(Git Bash `which ego-browser`, PowerShell `Get-Command ego-browser`) 그 스킬을 읽고 `ego-browser skill`이 시키는 대로 쓴다. 없으면 웹 검색을 쓴다. 기억으로 레퍼런스를 지어내지 않는다.
- 비슷한 것 3–5편, 전혀 다른 것 3–5편, 제품의 공식 자료(색, 글꼴, 모양)를 모으고 `scripts/refscout.py`로 잰다. 내려받기는 먼저 묻는다.
- 결과: `refboard.json`. 레퍼런스마다 가져올 것 하나, 안 가져올 것 하나.

**2. 아이디어와 감독 패스.** [director.md](references/director.md) §1
- **처리안 셋**(§1.1): 같은 아이디어를 뚜렷이 다르게 셋. 하나마다 한 문장, 대표 그림, 세계(바탕, 빛, 재료), 가장 큰 이음. 다른 제품의 것일 수 없는 하나를 고른다. 셋 다 `director.treatments`에 남긴다.
- **템플릿 시험.** 하나라도 "예"면 다시 한다: 로고를 바꿔도 되나? 흰 카드에 회색 상자인가? 카메라가 떠다니기만 하나? 물체가 들어왔다 나가기만 하나? 그림이 할 일을 문장이 하나?
- **에너지**(§1.2): 기본은 `signature`. 10 s에 화면이 150–400 %W를 가고, 컷 둘을 넘어 사는 그룹 하나, 깊이의 순간 하나, 절정에 화면 전체의 사건 하나, 서로 다른 길이의 쉼. 주문이 조용함을 시키거나, 사람이 읽고 따라 해야 하는 화면이면 `"energy_profile": "quiet"`와 `reason`을 적는다.
- 본 사람이 할 말 한 문장, 형용사 셋, 기억할 그림 하나, 뺄 것 셋. 룩을 고르고([looks.md](references/looks.md)) 테마를 만든다([palette.md](references/palette.md), [color.md](references/color.md)).
- 모티프, 이음 목록, 리듬표, 증명 샷을 정한다.
- 15 s 아래이거나 영상의 첫 부분만 만들 때: 샷 2–3개, 스틸은 샷마다 한 장. 증명 샷은 그대로 가장 길다. 엔드카드가 없으면 마지막 샷의 문장이 84f 쉬는 것으로 끝낸다.

**3. 스틸. 키를 쓰기 전이다.** 샷마다 쉬는 순간 한 장(15–40 s에 4–10장). 플랜이면 샷 하나짜리 플랜을 내보내 한 프레임을 뽑고, film.py면 쉬는 화면만 담은 2f 그룹을 `stills()`로 찍는다(몇 초 걸린다). 188 px로 줄여 1초 안에 읽히는지 보고 **가장 약한 한 장을 다시 그린다.** 약한 그림은 움직여도 약하다. [director.md](references/director.md) §1의 다섯 질문이 모두 "예"일 때 넘어간다. 사용자가 볼 수 있으면 여기서 보여 준다.

**4. 도구 고르기.** 도형으로 그릴 수 있는 것(사각형, 카드, 알약, 원, 선, 바탕)은 네이티브 shape로 만들고 .png로 굽지 않는다([style.md](references/style.md) §11). 기본은 `plan.py`다. 한 물체가 끝까지 살아 샷마다 모습을 바꾸거나, 샷을 넘는 그룹이 많거나, 모드에 프레임마다 키를 주면 `film.py`를 쓴다([film-builder.md](references/film-builder.md) §1). film.py에는 플랜 검사가 없다. 읽을 줄을 `film.read()`로 적고 내보낸 뒤 `bar --reads`로 재며, 규칙 1–4, 8, 12, 13은 눈으로 짚는다.

**5. 플랜.** [plan-format.md](references/plan-format.md). film.py면 [film-builder.md](references/film-builder.md) §7의 차례를 따른다.
- 고른 처리안의 절정 샷부터 짠다. 짜는 방법의 본은 `examples/signature-chain.json`이다(14.1 s, 카메라 여정, 컷 둘을 넘는 그룹, 이음 세 종류, 절정, 조용한 끝: [shot-templates.md](references/shot-templates.md) §3.1). 템플릿 9종은 UI 한 조각이 필요한 샷에서만 꺼낸다. 조용한 예는 `examples/demo-chain.json`이다. film.py에서 **카메라의 본은 [examples/astracut-promo](examples/astracut-promo/README.md)**(한 세계, 카메라 하나, 자르지 않는다)이고, 물체와 모티프의 본은 [examples/cargo](examples/cargo/README.md)(두루마리 하나가 끝까지 일한다)와 [examples/lumen](examples/lumen/README.md)(점 하나가 쓰고, 자르고, 화면을 덮는다)이다.
- UI는 부품으로 나눈다([decomposition.md](references/decomposition.md), [ui-parts.md](references/ui-parts.md) §10). 길이와 곡선은 [timing-easing.md](references/timing-easing.md), 카메라와 깊이는 [depth-camera.md](references/depth-camera.md), 이음은 [transitions.md](references/transitions.md).
- `check --strict`가 FAIL 0이 될 때까지 고친다. WARN은 하나씩 읽고, 일부러 한 것이면 둔다. B23이 뜨면 이동을 늘리지 말고 **갈 곳과 넘길 것**을 정한다. 이유 없는 움직임은 더하지 않는다.

**6. 모드.** [mods.md](references/mods.md)
- 두 번 쓰거나, 값에 키가 필요하거나, 레이어 여러 장을 대신하면 모드다. 먼저 들어 있는 6팩에서 찾고, 없으면 만든다. 화면의 품질이 오르고 편집기에서 고칠 수 있을 때만 만든다.

**7. 짓기.** 초안 → 접촉 시트 → 이음마다 앞뒤 6f를 한 프레임씩 → 고쳐서 다시. 첫 프레임(0f)도 본다. 명령은 §5.

**8. 검토.** 결함 검사(`bar`, `ailook.py frames`) → 접촉 시트에 템플릿 시험을 다시 → 영상만 본 새 검토자의 채점(§7). 통과할 때까지 §8 순서로 고친다.

**9. 편집기 미리보기에서 본다.** 빌드가 끝나면 늘 한다(§6).

## 3. 문서 지도

| 질문 | 문서 |
|---|---|
| 레퍼런스를 어디서 찾고 어떻게 재나 | [scouting.md](references/scouting.md) |
| 처리안 셋과 템플릿 시험, 기본 에너지, 절정, 이음의 종류, 채점표, 고치는 순서 | [director.md](references/director.md) |
| 어떤 룩으로 만드나(10종, 샷 단위 레시피) | [looks.md](references/looks.md) |
| 레퍼런스에서 색 뽑기, 테마 파일 | [palette.md](references/palette.md) |
| 색 조합 18개, 쓰는 면적, 금지 조합, `ailook.py` | [color.md](references/color.md) |
| 플랜 필드 전부, 실행, 검사 메시지, 모드 문법(§14) | [plan-format.md](references/plan-format.md) |
| 기본 에너지의 예(`signature-chain`), 바로 쓰는 샷 9종 | [shot-templates.md](references/shot-templates.md) |
| 이 화면을 몇 물결로 쪼개나, 커서와 결과 | [decomposition.md](references/decomposition.md) |
| 이 움직임은 몇 프레임, 어떤 곡선인가 | [timing-easing.md](references/timing-easing.md) |
| 스프링, 예비 동작, 스쿼시 매크로와 P-* 검사 | [principles.md](references/principles.md) |
| 카메라, z와 시차, 기울기, 초점 | [depth-camera.md](references/depth-camera.md) |
| A에서 B로 넘어가는 레시피 | [transitions.md](references/transitions.md) |
| 평범한 화면을 포스터로(§10.7), 구도, 글자, 재질, 커서 | [style.md](references/style.md) |
| `ui.py` 부품 이름과 값 | [ui-parts.md](references/ui-parts.md) |
| 모드: 만들지 말지, 6팩 카탈로그, 만드는 법, 함정 | [mods.md](references/mods.md) |
| 이어진 영상 한 편을 그룹으로 직접 짓기 | [film-builder.md](references/film-builder.md) |
| 어떤 소리를 언제, 얼마나 크게 | [sound.md](references/sound.md) |

## 4. 플랜의 뼈대
```json
{"project": "build/film.starcut.json", "assets": "build/assets", "export": "build/film.mp4", "canvas": [1920, 1080, 60],
 "lens": {"layer_camera": true, "focal_mm": 50, "shutter": 180},
 "palette": "theme.json", "world": "one", "motif": {"shape": "dot", "source": "the switch", "jobs": ["cursor", "switch", "mark"], "becomes_logo": true},
 "director": {"idea": "Payouts close themselves.", "treatments": ["CHOSEN …", "…", "…"], "energy_profile": "signature", "proof": "close", "rhythm": [{"shot": "close", "dur_f": 210, "energy": 5, "rest_f": 60}]},
 "camera": [{"t": 0, "x": -0.55, "y": 0.1, "z": 0.45, "cut": true}, {"t": "50f", "x": -0.55, "y": 0.1, "z": 0.45, "ease": [0.5, 0, 0.15, 1]}, {"t": "116f", "x": 0, "y": 0, "z": 0}],
 "shots": [
  {"id": "say", "start": 0, "dur": "190f", "label": "Say", "message": "Payouts close themselves.",
   "layers": [
    {"id": "ground", "z": -1.5, "role": "ambient", "ui": {"type": "bg", "base": "#1F3B2D", "grid": {"shape": "lines", "step": 120, "line": 2, "color": "#274837", "fade": false}}},
    {"id": "line", "kind": "text", "text": "Payouts close themselves.", "font": "Inter SemiBold", "size": 150, "color": "#F4EFE2", "role": "message", "split": "words", "in": {"t": "6f"}}]},
  {"id": "close", "start": "190f", "dur": "210f", "message": "…", "join": {"carry": "speed", "dir": "left"}, "layers": ["…"]}]}
```
- 바탕은 세계에 서 있다(`screen` 없음). 옅은 선이 카메라가 간 길을 보여 준다. 선 대신 그 제품의 것(모눈종이, 벽, 책상)이면 더 좋다.
- 최상위 `camera`는 영상 전체의 여정이고(절대 시간), 편집기 타임라인의 Camera 줄에 그대로 키로 놓인다. `x`·`y`는 화면 절반 단위로 보는 곳의 가운데, `z` = 1 − 1/배율이다. 위 예는 첫 단어 옆 ×1.8에서 시작해 문장 전체로 물러난다([depth-camera.md](references/depth-camera.md) §5.1).
- 레이어는 아래에서 위 순서다. `pos`는 화면 가운데에서 잰 px(+y 아래), `w`는 화면에 보일 폭이다. z를 바꿔도 쉬는 크기는 그대로다.
- `in`의 `dur`·`ease`를 비우면 역할과 이동 거리가 정한다. 직접 적는 것은 이유가 있을 때뿐이다.
- 버전 4로 만든 옛 플랜은 `"motion_version": 4`와 `"curve_slots": "frame"`을 적으면 옛 모습 그대로 나온다.
- `lens.shutter`의 기본은 0(모션 블러 없음)이다. 180을 적는다. 블러는 카메라와 리그에만 걸린다.
- 글꼴: `starcut.exe` 옆에 `fonts/Inter-*.ttf`가 없고 Inter가 설치되지 않았으면 말없이 Arial로 그려진다. `check`나 `run`이 `WARN fonts`를 찍으면 멈춘다. 설치된 편집기 폴더에는 아무것도 넣지 않는다. 작업 폴더에 사본을 만들고 그것을 가리킨다: `WORK/bin/starcut.exe`, `WORK/bin/fonts/Inter-*.ttf`, `ASTRACUT_EXE=WORK/bin/starcut.exe`. 글꼴 파일은 이 스킬에 없다. AstraCut 저장소의 `assets/fonts/Inter`에서 가져오고, 없으면 내려받아도 되는지 묻는다. `ui.py`도 같은 폴더를 먼저 읽는다.

## 5. 명령
스킬 폴더에서 실행한다. `WORK`는 스킬 밖의 작업 폴더다. 편집기 실행 파일은 `ASTRACUT_EXE`, 없으면 설치된 `live-*` 가운데 가장 새것이다.

```bash
# 사용자의 편집기와 떨어져서 일할 때(시험, 새 모드, 헤드리스 빌드). 셸마다 먼저 적는다
export ASTRACUT_EXE=WORK/bin/starcut.exe STARCUT_MODS_DIR=WORK/mods STARCUT_CONFIG_DIR=WORK/cfg STARCUT_CACHE_DIR=WORK/cache TEMP=WORK/tmp TMP=WORK/tmp
mkdir -p WORK/mods WORK/cfg WORK/cache WORK/tmp                          # 그룹 캐시와 잠금 파일은 TEMP에 생긴다
python -X utf8 scripts/plan.py mods   --install --dir WORK/mods         # 팩을 작업 폴더에만 놓는다. 사용자 폴더는 그대로다
# 색과 레퍼런스
python -X utf8 scripts/refscout.py env                                  # 어떤 브라우저 도구가 있나
python -X utf8 scripts/palette.py presets --base dark                   # 색 조합 18개 가운데 어두운 것
python -X utf8 scripts/palette.py board theme.json carbon-mono --out board.png
# 플랜
python -X utf8 scripts/plan.py check  PLAN.json --strict --out WORK     # 렌더 없이 모든 검사. FAIL이면 종료 코드 1
python -X utf8 scripts/ailook.py plan PLAN.json                         # 색·움직임·문구가 AI처럼 보이나(check에도 들어 있다)
python -X utf8 scripts/plan.py mods   --need PLAN.json                  # 쓰는 모드가 다 있나
python -X utf8 scripts/plan.py mods   --install --dry                   # 들어 있는 팩을 설치하면 무엇이 바뀌나. 보여 주고 묻는다
# 짓기
python -X utf8 scripts/plan.py run    PLAN.json --headless --fresh --out WORK --export OUT.mp4
python -X utf8 scripts/plan.py run    PLAN.json --mcp                   # 이미 MCP로 열린 편집기에 넣는다
python -X utf8 scripts/plan.py run    PLAN.json --mcp --launch-gui      # 편집기를 띄우고 넣는다. PID는 PROJECT.gui_pid
python -X utf8 scripts/plan.py export PLAN.json OUT.mp4 --out WORK      # 저장된 프로젝트를 다시 내보낸다
# 보기와 검사
python -X utf8 scripts/view.py OUT.mp4 sheet.png 0 900 9 8              # 9f마다 한 장, 8열
python -X utf8 scripts/handover.py OUT.mp4 82 98                          # 이음 앞뒤의 변화와 선명도: 멈춘 물체를 넘긴 자리가 튀는지
python -X utf8 scripts/timecheck.py WORK/build/film.starcut.json        # 빈 프레임, 겹친 클립, 클립 밖의 키
python -X utf8 scripts/motioncheck.py bar OUT.mp4 --plan PLAN.json     # 결함과 버릇 V2–V11. 영상 1 s에 3 s쯤. --fast는 카메라(V8, V10)를 뺀다
python -X utf8 scripts/motioncheck.py bar OUT.mp4 --reads OUT.reads.json      # film.py 영상: 적어 둔 줄이 쉬는지까지
python -X utf8 scripts/ailook.py frames OUT.mp4                         # 실제 픽셀의 색
python -X utf8 scripts/motioncheck.py review OUT.mp4 REVIEW --plan PLAN.json  # 검토자에게 줄 묶음
```
- 헤드리스로 만든 프로젝트도 보통 `.starcut.json`이다. 편집기에서 열어 이어서 고친다.
- 편집기가 이미 연 프로젝트에 `--fresh`를 쓰지 않는다. 편집기는 내가 띄운 PID만 닫는다.
- 손으로 고칠 때는 MCP `look` → `edit`(여러 줄을 한 번에) → `see`를 쓴다. `revision`이 필요 없다([astracut-build의 edit.md](../astracut-build/references/edit.md)). 도구에 `look`이 없는 옛 빌드에서는 [mcp.md](../astracut-build/references/mcp.md)대로 `revision`을 넣어 보낸다.
- 내보내기는 한 번에 하나만 돌린다. `plan.py`에는 절반 크기 초안이 없다(`film.py`의 `DRAFT=0.5`만). 1분쯤에 끝나면 그대로 뽑고, 길면 `shots`에 볼 샷만 남긴 플랜으로 본다.

## 6. 편집기 미리보기에서 확인
내보낸 파일이 좋아도 사용자는 편집기에서 본다. 빌드가 끝나면 늘 두 가지를 한다.

1. **멈춘 화면을 내보내기와 견준다.** 쉼 두 곳, 이음 하나, 모드가 도는 곳 하나를 고른다. 편집기에서 그 프레임에 재생 머리를 두고 1초쯤 기다린 뒤, 같은 프레임을 뽑아 나란히 본다.
   `python -X utf8 scripts/view.py OUT.mp4 f240.png 240 240 1 1 1280`
   모드, 글꼴, 레이어, 자르기가 같아야 한다. 다르면 거의 언제나 편집기 쪽에 모드나 글꼴이 없는 것이다(편집기는 자기 모드 폴더만 읽는다).
2. **처음부터 끝까지 재생한다.** 재생 머리를 2–3초 세워 둔 뒤 누른다(미리 그려 둘 시간이다). 소리와 그림이 맞는지, 어디서 끊기는지 적는다.

**미리보기가 그리는 길은 편집기 빌드에 달렸다.**
- **2026-12-23 이후 소스로 빌드한 편집기**: 카메라, null, 부모, 그룹 안의 그룹도 재생할 때 GPU 캔버스에서 그린다. 이 스킬의 소개 영상(그룹 100개 이상, 3D 카메라)이 폭 972 px 플레이어에서 움직이는 동안 54–56 fps였고(세 번 재생, 가장 느린 1초 39–43), 작은 글자까지 내보내기와 눈으로 구별되지 않았다 [M]. 트랙 매트, 글자 `vfx`, 합성 단계가 있는 글자 모드가 있는 구간만 CPU로 그린다.
- **그 전 빌드**: 위의 것이 하나라도 있으면 프로젝트 전체가 CPU로 그려진다. 재생 중 그림은 폭 512–640 px이고 모션 블러는 한 장이며, 같은 영상이 12 fps였다 [M].
- 어느 쪽인지 모르면 작은 글자가 있는 카메라 이동을 재생해 본다. 움직이는 동안 글자가 뭉개지면 옛 빌드다. 그때는 **작은 글자, 가는 선, 점 무늬, 모션 블러를 재생하면서 판단하지 않고** 멈춘 프레임이나 내보내기로 본다.

| 끊길 때 | 하는 일 |
|---|---|
| 그룹이 많다 | 그룹의 캔버스를 내용 크기로 줄인다. 옛 빌드에서 가장 큰 원인이다: 그룹 37개를 1920에서 640 폭으로 줄이니 10 → 34 fps [M]. 화면에서 가장 크게 보일 때의 크기면 된다 |
| 큰 UI 그림 | 화면에 보이는 크기의 1.5배를 넘는 PNG를 줄인다 |
| 한 샷만 끊긴다 | 그 샷의 `vfx` 모드를 샷 `mods`로 옮기고, `ink-wave` 같은 합성 글자 모드의 구간을 줄인다 |
| 카메라가 없어도 되는 샷(옛 빌드) | null과 카메라를 지운다. 단, 하나라도 남으면 경로는 그대로다 |
| 그래도 끊긴다 | 편집기의 미리보기 화질을 낮추고, 움직임은 절반 크기 내보내기로 확인한다. 사용자에게 "미리보기가 느릴 뿐 내보내기는 같다"고 알린다 |

**디스크를 본다.** 그룹마다 구운 영상이 `%TEMP%\astracut-compounds`에 쌓이고 편집기는 지우지 않는다. 그룹이 많은 28초 영상을 원본 크기로 한 번 뽑으면 5–18 GB다 [M]. 뽑기 전에 여유가 20 GB 넘는지 본다. 초안을 여러 번 뽑을 때는 `TEMP`와 `TMP`를 작업 폴더로 돌려 두고 일이 끝나면 그 폴더만 지운다. 사용자의 `%TEMP%\astracut-compounds`는 편집기도 쓰므로 묻지 않고 지우지 않는다.

끊김을 없애려고 연출을 줄이지 않는다. 구조를 줄인다.

## 7. 검토와 채점
1. `motioncheck.py bar`의 FAIL(빈 화면, 되풀이된 프레임, 번쩍임)은 모두 고친다. WARN은 이유를 적고 둘 수 있다.
2. `motioncheck.py review`가 만든 묶음과 영상 파일만 **새 검토자**(하위 에이전트나 사람)에게 준다. 플랜과 이전 이야기를 주지 않는다. 같은 종류의 전문가 영상 하나와 약한 영상 하나를 이름을 가려 함께 준다. 가능하면 두 명에게 맡긴다.
3. 기준 10개, 0–4점([director.md](references/director.md) §5). **통과 = 40점 중 32점 이상, 기준 3(무게)·6(짓기)·7(구도)·9(글)가 각각 3점 이상, 2점 미만 없음, "점수와 상관없이 탈락" 목록에 걸리는 것 없음.**
4. 보고에는 합계, 네 기준의 점수, 남은 결함을 적는다. 채점을 못 했으면 못 했다고 적는다.

레퍼런스 영상을 잴 때는 `bar --ref`를 쓴다. `camera`·`look`·`split`은 한 숫자를 자세히 볼 때만 쓰는 보고다. 그 숫자를 목표로 삼지 않는다.

## 8. 고치는 순서
앞 단계가 틀렸으면 뒤 단계를 고치지 않는다.
1. 처리안(템플릿 시험) 2. 메시지와 지우기 3. 스틸 4. 이음 5. 물결과 눈길 6. 길이와 꼬리(키가 아니라 프레임을 더한다) 7. 카메라 8. 마감(빛, 결, 소리)

## 9. 자주 하는 실수

| 보이는 것 | 고치는 법 |
|---|---|
| 검사는 다 통과했는데 평범하다 | 마감이 아니라 처리안이 약하다. 템플릿 시험으로 돌아간다([director.md](references/director.md) §1.1) |
| 카메라가 가는 것이 아니라 물체가 움직이는 것 같다(C-19, C-20) | 바탕을 세계에 세우고 선이나 무늬를 준다. 줌 대신 카메라 `z`로 다가간다. 물체에 준 키를 지우고 같은 길을 `camera`에 준다([depth-camera.md](references/depth-camera.md) §0) |
| 카메라가 거의 안 간다(B23) | 세부에서 시작해 전체로 나오거나, 눌릴 곳으로 들어간다. 앞 샷의 물체를 다음 바탕으로 키운다 |
| 바쁘기만 하고 남는 그림이 없다 | V10이 400 %W를 넘으면 이동을 하나 뺀다. 이동마다 갈 곳을 하나로. 도착한 화면이 36f 넘게 쉰다 |
| 쉬는 동안에도 무언가 똑딱거린다 | 루프와 부품을 지운다. 쉼은 결함이 아니다 |
| 나가고, 비고, 새것이 온다 | 이음을 정한다. 앞 것을 1–14f 겹쳐 둔다. 옆에 있던 것은 컷 뒤 10–14f 동안 흐려진다([transitions.md](references/transitions.md) §2.2의 `line-out`). B24가 찾아 준다. 그래도 컷 앞뒤 프레임을 본다 |
| 히어로 카드가 통째로 튀어나온다 / 44조각이 흩날린다 | `explode` + `assemble` 물결 2–3개 |
| 모든 움직임이 20–30f, 같은 느낌 | `dur`를 비우고 역할을 적는다. 물체마다 무게가 다르다 |
| 이음 한 프레임이 비거나 뛴다 | `timecheck.py`. 시각을 반올림하지 않는다. `[0.8, 0, 1, 0.4]` 퇴장은 마지막 1f에 뛴다 |
| 같은 물체가 컷에서 크기나 색이 바뀐다 | 두 샷의 상자를 프레임으로 견준다. 두 샷이 쓰는 것은 그룹 하나로 만든다 |
| 증명보다 앞의 목록이 길고 시끄럽다 | 앞을 줄인다. 증명은 줄이지 않는다 |
| 벽(타일, 앱)이 붐빈다 | 3분의 1 밝기로 세우고 물결 하나가 타일을 한 번씩 켠다. 같은 타일을 두 번 두지 않는다 |
| 화면 속 숫자와 시계가 서로 다르다 | 값을 파일 하나에서 읽는다 |
| 보라–시안 그라디언트, 카드마다 후광, 크림 바탕에 세리프 | [color.md](references/color.md) §7의 대신 쓸 조합 |
| 화면이 물결로 찢어진다 | 모드를 1.2.0으로 올리거나 `push × 6.28 × crests ÷ wide`를 0.6 아래로([mods.md](references/mods.md) §3.2) |
| 모드에 준 `strength` 키가 듣지 않는다 | 모드의 `amount` 같은 파라미터에 준다 |
| 효과가 통째로 없다 | `plan.py mods --need`. 미리보기와 내보내기가 다른 폴더를 읽을 수도 있다 |
| 카드가 3D로 돌 때 가장자리가 계단이다 | 그룹 안에 투명 여백 12 px 이상 |
| 글자가 Arial이다 | 실행 파일 옆 `fonts/`(§4) |
| 커서가 안 보인다 | 화면 높이의 8–11 %. 클릭 뒤 5–8f에 결과에서 물러난다 |
| 화면 끝에 조각이 잠깐 비친다(V9) | 카메라가 가장 멀리 가는 프레임에서 바탕과 틀의 끝을 잰다. 끝이 화면 밖 60 px에 있게 카메라를 막거나 바탕을 키운다. 쉬는 동안의 느린 바닥도 끝을 끌어온다 |
| 문장이 부품처럼 흩어져 보인다 | 낱말을 따로 움직여도 도착한 자리는 한 줄의 글이다. 사이를 글꼴에서 잰다(film.py `row()`) |
| 휩에서 글자가 여러 겹이다 | 셔터 5장의 복사본이다(작은 글은 16 px/f까지, B25). `look.whip_blur` 또는 속도를 낮춘다 |
| 글이 말하는 일이 화면에서 일어나지 않는다("직접 고칠 수 있다"는데 아무도 고치지 않는다, "함께 일한다"는데 멈춰 있다) | 글이 서 있는 동안 그 일이 크게 일어난다: 다가가고, 커서가 잡고, 숫자와 그림이 함께 바뀐다. 못 보여 줄 말은 뺀다 |
| 제품 창 전체가 작은 글자로 가득한 채 서 있다(시험 여섯 편 중 네 편에서 가장 나쁜 순간) | 어디인지 알리는 데 1초까지만, 문구와 함께. 곧바로 일이 일어나는 곳으로 다가가 그것이 화면을 채운다. 가장자리에 있는 패널은 창에서 떼어 혼자 크게 세운다(옆에 잘린 패널과 빈 띠가 남는다). 패널을 다시 그리지 말고 실제 화면을 잘라 바탕으로 쓰고, 움직이는 것만 그 위에 만든다 |
| 장면마다 같은 판(위 제목, 아래 화면)이고 같은 이음(그림이 화면을 채우고 컷, 다시 줄어든다)이 서너 번 나온다. 목록처럼 보인다 | 플랜에 장면마다 판과 이음을 적는다. 같은 판을 잇달아 쓰지 않고, 같은 이음은 한 영상에 두 번까지 |
| 화면 속 글이 작고 둘레가 비어 있다 | 읽힐 글은 1080p에서 24px 이상, 이야기를 끄는 줄은 28px 이상. 일하는 패널이 폭의 80 %를 채우게 다가간다. 빈 곳은 3분의 1까지 |
| 이름표나 커서가 이름, 자막, 다른 이름표를 덮는다 | 빈 줄에 놓고, 화면 오른쪽 끝에서는 왼쪽으로 편다. 일이 끝나면 접는다 |
| 제목이 다음 그림과 부딪히거나 다가가는 카메라에 잘린다 | 제목은 폭의 80 % 안. 다음 물체나 카메라가 움직이기 전에 나가고, 새 제목은 지나가는 것이 자리 잡은 뒤에 온다 |
| 글 뒤의 검은 상자, 이유 없는 격자와 세로줄 | 그림의 빈자리에 글만 놓는다. 바탕은 제품의 색 하나 |
| 입력 막대가 글자를 지나치거나 앞서간다 | 막대를 마지막 글자의 오른쪽 끝에 프레임마다 붙인다 |
| 로고의 모양이 다르다 | 파일을 그대로 쓴다. 눈대중으로 다시 그리지 않는다 |
| 점수를 올리려고 숫자를 맞춘다 | 숫자는 결함만 찾는다. 영상을 다시 본다 |
