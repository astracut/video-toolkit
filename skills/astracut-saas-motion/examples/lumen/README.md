# Lumen: 붉은 점 하나가 끝까지 일하는 영상 (16.5 s, film.py + 자기 모드)

> 이 예의 카메라는 옛 방식이다(모드 파라미터나 그룹 안의 카메라). 물체, 모티프, 박자를 배우고, 카메라는 [astracut-promo](../astracut-promo/README.md)에서 배운다.

가상의 제품이다. 웅얼거린 음성 메모에서 군말을 잘라 내고, 들을 사람이 있는 방송으로 만든다.

## 왜 되는가
1. **점 하나가 다섯 가지 일을 한다.** 녹음 머리, 녹음 단추, 재생 머리, 문장의 마침표, 그리고 화면을 덮는 붉은색. 보는 사람은 늘 점을 따라가므로 다음 장면을 놓치지 않는다.
2. **제품이 하는 일이 곧 움직임이다.** 재생 머리가 닿으면 "um", "uh", "like", "you know"가 떨어지고 틈이 닫힌다. 흐리던 글은 지나간 자리부터 또렷해진다. 설명하는 글이 없다.
3. **막대 하나의 모양이 네 번 바뀐다.** 목소리, 밤거리, 듣는 사람들, 앱 아이콘의 다섯 줄. 이음마다 까닭이 있고 색은 처음부터 끝까지 셋이다.

## 파일과 실행
| 파일 | 하는 일 |
|---|---|
| `voice_mod.py`, `lumen.film.voice/` | 모드 `lumen.film.voice`: 목소리 막대와 사람들(`voice`), 점이 지나야 또렷해지는 글(`say`), 화면이 던지는 빛(`spill`) |
| `lumen.py` | 시계(`WHOLE`, `JUMP`, `FLOOD` …), 메모, 방송, 이름, 소리, 읽을 줄 `lines()` |

```bash
python -X utf8 scripts/plan.py mods --install --dir WORK/mods                 # studio.astracut.motif 도 쓴다
python -X utf8 examples/lumen/voice_mod.py WORK/mods
python -X utf8 examples/lumen/lumen.py lumen x --root WORK                    # 초안: DRAFT=0.5 를 앞에
python -X utf8 scripts/motioncheck.py bar WORK/out/lumen.mp4 --reads WORK/out/lumen.reads.json
```

## 가져갈 것
| 무엇 | 어디 | 값 |
|---|---|---|
| 앞으로만 가며 읽히는 줄 | `playing()`, `WHOLE` | 다 읽힌 뒤 한 번 물러나 문장 전체를 105f 보인다. 이때 카메라와 막대가 모두 선다 |
| 저마다 다르게 떨어지는 낱말 | `FALLS`, `GAPS` | 길이 25–31f, 각도 −46°–21°, 옆으로 −210–160. 마지막 틈은 떨어진 낱말이 비킨 뒤에 닫힌다 |
| 화면 끝에 비치지 않는 틀 | `inside()` | 휴대 전화의 옆선이 늘 화면 밖 60 px에 있게 카메라를 막는다 |
| 시계에 묶인 소리 | `film()` | 모든 소리가 `JUMP`, `HALL`에서 센 프레임이라 앞을 늘여도 맞는다 |

재어 본 값: 10 s에 619 %W, 그림 5장, 쉼 .37, 읽을 줄 셋이 모두 V11을 지난다.

## 남은 흠
- 619 %W는 `signature`의 눈금(150–400)보다 많다. 4.0–7.4 s에 카메라가 낱말마다 다시 겨눈다. 새 영상에서는 이동을 하나 뺀다.
- 첫 1.7 s는 흐리고 어두워 스틸로 약하다. 휴대 전화는 가는 윤곽뿐이다.
- 듣는 사람들은 가까이서 보면 단순하다.
- 고치기 전의 영상을 심사 둘이 40점 만점에 35점으로 보았다. 이 판은 다시 심사하지 않았다.
