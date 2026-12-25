# AstraCut 소개 영상: film.py로 만든 완성 예

1920×1080, 60 fps, 1808프레임(30.1 s), **한 번도 자르지 않는다**. 문장은 "Edit anything. Even the editor."이다. 얼굴 하나가 재생 막대, 잘린 클립, 곡선을 탄 카드, 타일, 입력창, 편집기 화면, 로고로 이어진다.

**먼저 볼 것은 카메라다.** 모든 것이 한 세계의 다른 깊이에 서 있고(클립 −2450, 편집기 창 −600, 모눈종이 0, 로고 596, 밤의 모눈종이 3000 px), 맨 위 타임라인의 카메라 하나가 키 35개로 그 사이를 난다. null도 줌도 없다. 350프레임에 잘린 클립의 틈을 지나고, 1570프레임쯤에 편집기 창을 지나 얼굴 앞까지 갔다가 물러나며 로고를 보인다. 레이어 40개 가운데 움직이는 것은 배우 여섯(커서, 재생 머리, 곡선을 탄 카드, 벽에서 떨어지는 입력창, 옆 패널, 로고)뿐이다. 규칙은 [depth-camera.md](../../references/depth-camera.md) §0, 도구는 [film-builder.md](../../references/film-builder.md) §3.1이다. 도구 설명은 [film-builder.md](../../references/film-builder.md)에 있다.

| 파일 | 내용 |
|---|---|
| `promo.py` | 영상. 샷 6개가 함수 하나씩이다: `wake` `cut` `move` `mod` `ask` `end`. 샷마다 자기 셈(`H1`, `OFF2`, `LATE`)을 가진다. 세계의 자리는 `places`, 카메라의 길은 `fly`, 소리는 `sounds` |
| `ui.html`, `ui.py` | 편집기 화면의 부품과, 그것을 투명 PNG와 자리 목록으로 뽑는 도구(Chrome 필요) |
| `draft.sh` | 절반 크기로 내보내고 접촉 시트를 만든다 |

## 돌리기
스킬 폴더에서 실행한다. `WORK`는 빈 작업 폴더다.

```bash
WORK=C:/work/promo
mkdir -p $WORK/bin && cp "$ASTRACUT_EXE" $WORK/bin/ && cp -r <Inter 글꼴 폴더> $WORK/bin/fonts     # Inter-*.ttf. AstraCut 저장소의 assets/fonts/Inter
python -X utf8 scripts/plan.py mods --install --dir $WORK/mods
python -X utf8 examples/astracut-promo/ui.py 00:00:30:08 --root $WORK
WORK=$WORK bash examples/astracut-promo/draft.sh d1 "all 0 1807 48 7 270"          # 초안과 시트 out/all.png
python -X utf8 examples/astracut-promo/promo.py promo x --root $WORK        # out/promo.starcut.json, out/promo.mp4
python -X utf8 scripts/timecheck.py $WORK/out/promo.starcut.json
```

- 글꼴은 편집기 실행 파일 옆 `fonts/`에 있어야 한다. 없으면 편집기가 Arial로 그린다. `ASTRACUT_EXE`가 정해져 있으면 그 실행 파일을 쓰므로 그 옆에 둔다.
- 소리 23개는 [astracut-sfx의 library.json](../../../astracut-sfx/library.json)에 적힌 Mixkit 파일이다. 재배포할 수 없어서 스킬에는 이름과 페이지만 있다. `python -X utf8 ../astracut-sfx/scripts/soundlib.py check`가 없는 파일의 페이지와 저장할 자리를 알려 준다. 폴더는 `astracut-sfx/sfxdir.path` 또는 `ASTRACUT_SFXDIR`로 정한다.
- 카메라만 고칠 때는 `fly`의 숫자만 바꾼다. 그룹 그림은 캐시에 있어서 절반 크기 초안이 1분쯤 걸린다.
- 영상 길이를 바꾸면 `promo.py`가 첫 줄에 찍는 시각을 `ui.py`에 다시 준다. 화면의 시계, 눈금자, 전체 길이가 그 값을 쓴다.

## 볼 곳
| 배울 것 | 자리 |
|---|---|
| 한 물체가 하는 일을 바꾼다 | `wake`(입이 막대가 됨), `move`(카드가 화면이 됨), `ask`(보내기 버튼에서 얼굴로) |
| **세계를 놓는다** | `places`: 자리마다 가운데와 크기. 앞 샷의 마지막 그림과 뒤 샷의 첫 그림이 화면에서 겹치도록 뒤 자리를 앞 자리에서 셈한다(`P4`, `M5`, `S["logo"]`) |
| **카메라의 길** | `fly`: 그림 하나에 키 하나. 같은 이동에서 거리, 옆 이동, 회전이 함께 간다 |
| **틈을 지나간다** | `cam.pass_(350, …)`: 눈이 자른 틈 안에 있다. 앞뒤 곡선의 기울기를 맞춰서 멈칫하지 않는다. 재생 머리가 먼저 날아가 종이에 눕고, 거기서 곡선이 된다(`PUSH`, `LAND3`). `reach`가 화면에서 줄지 않게 길이를 준다 |
| **창을 지나간다** | `window`의 끝과 `end`: 패널은 가만히 있는데 카메라가 지나가서 화면 밖으로 비켜난다. 플레이어의 그림만 눈보다 조금 앞서 날아가 로고가 된다(`at`: 화면에서 줄지 않게 카메라에서 거리를 셈한다) |
| 뒤에 서 있는 것 | `lines` `film`: 모눈종이 두 장. 카메라가 보는 가장 먼 끝보다 넓다. 빛도 세계에 서 있다(`sun`) |
| 카메라 블러 | `camblur`: 카메라 자신의 키에서 읽은 빠르기(`cam.flow`)를 모드에 준다 |
| 뜬 부품을 자리 그대로 | `Stage(…, rest=(0, YW, ZW))`와 `lift`: 창 전체가 보이는 구도에서 층들이 겹쳐 맞고, 카메라가 돌면 서로 미끄러진다 |
| 슬라이더와 이름표가 낱말과 같은 판에 있다 | `mod`의 `sl` `lab` `pointer`: 카메라가 돌면 같이 기운다 |
| 카드와 그림자가 따로 있다 | `move`의 `sh_`는 종이에, `ca`는 70 px 위에(`CARD_H`). 카메라가 그 사이를 본다 |
| 같은 벽을 두 샷이 그린다 | `wall5` `DIMW` `thin`: 카메라가 들어가는 동안 앞 샷의 벽이 뒤 샷의 벽과 같은 그림이 된다 |
| 입력창이 벽에서 떨어져 나온다 | `ask`의 `g = s.group(pr, …)`: `lift` 키 둘. 카메라가 같이 물러난다 |
| 창이 드러난다 | `window`: 판은 제자리에서 나타나고, 카메라가 물러나며(1138–1196) 화면에 들인다. 날려서 넣는 조각이 없다 |
| 증명 샷 | `ask`의 `RIP`: 누르고, 편집기 전체가 물결치고, 카메라가 물러난다. 물결의 가운데는 `cam.see`가 준다 |
| 손 하나가 재생, 되감기, 누름을 이어서 한다 | `ask`의 `in5 go5 out5` `tip` |
| 영상 속 재생의 박자 | `smooth_run`과 `RUN`: 줄마다 길이가 다르고 요점이 가장 길다. `picture`는 앞 장면의 색과 모양 그대로다 |
| 되감기를 깜빡임 없이 | `rewind`: 그림 다섯 장이 한 띠가 되어 재생 머리와 같은 셈으로 흐른다 |
| 마지막 줄을 영상의 물건이 쓴다 | `end`의 `pen`: 재생 머리가 이름을 자르고 내려와 태그라인을 쓴다 |
| 잘린 조각마다 자기 그림자 | `cut`의 `sd`: 몸은 `slice`로 자르고 그림자는 조각마다 카드 하나 |
| 소리의 가장 큰 순간을 프레임에, 들리는 크기를 dB로 맞추기 | `sounds`: 큰 이동과 히트를 먼저, 작은 소리는 5 dB 이상 낮게. 물결을 내는 누름이 가장 크고 그 앞 1/3초는 비어 있다 |
