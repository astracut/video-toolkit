# 채널과 상황별 효과음

게임 채널과 일상 채널이 어느 순간에 무슨 소리를 쓰는지, 어디에 맞추고 언제 빼는지 적은 표다. 2026-12-24에 편집자 강의, 효과음 회사의 채널 분석, 유튜브 제작 글을 읽고 정리했다. 프레임 수와 빈도는 출처가 갈리는 어림값이니 시작점으로만 쓴다.

**역할**은 [library.json](../library.json)의 이름이다. `soundlib.py check`로 있는지 본다. 없는 역할은 3절에서 하나 받아 등록한다. 표의 `f`는 프레임이다.

## 0. 두 채널의 차이

| | 게임 | 일상·브이로그 |
| --- | --- | --- |
| 기본 상태 | 게임 소리가 이미 차 있다. 효과음은 **편집자의 농담과 강조**에만 쓴다 | **아무것도 넣지 않는다.** 카메라에 녹음된 현장음이 효과음이다 |
| 밀도 | 재미있는 구간에 몰리고, 그 사이는 비운다. 쇼츠의 밈 소리는 12–15초에 하나 안쪽 | 1분에 두세 번이면 많다. 현장음이 주인공인 컷(요리, 언박싱)에는 0개 |
| 크기 | 목소리보다 6 dB 이상 작게. 펀치라인의 한 방만 목소리 가까이 | 목소리보다 10 dB 이상 작게. 놀라게 하지 않는다 |
| 빼는 기준 | 게임이 스스로 소리를 낼 때, 말하는 사람이 웃거나 소리칠 때 | 손이나 물건의 진짜 소리가 있을 때 |
| 가장 센 도구 | **음악과 게임 소리를 뚝 끊는 정적** | **음악이 빠지고 현장음만 남는 1초** |

크기는 한 번에 맞춘다: `mix gaming 6=sfx` 또는 `mix daily 6=sfx`가 효과음마다 가장 큰 순간을 똑같이 맞춘다(게임 −20, 일상 −24 LUFS). 딸깍처럼 짧고 뾰족한 소리는 목소리를 넘지 않게 더 작게 남는다. 그다음 펀치라인 한둘만 `set ID volume=`으로 올리거나 내린다.

## 1. 게임

| 상황 | 역할 | 맞출 곳 | 빼거나 줄일 때 |
| --- | --- | --- | --- |
| 킬, 헤드샷 한 방 | `punch` + `bass` | 킬 표시가 뜨는 프레임 ±1f. 게임의 타격음 **밑에** 깔아 두껍게 | 연속 킬이면 마지막 하나만 크게. 게임 킬 소리가 또렷하면 뺀다 |
| 승리, 클러치 | `levelup` `win` 또는 `cheer` | 승리 배너 프레임, 또는 소리 지른 직후 | 한 판에 한 번. 둘을 함께 크게 쓰지 않는다. 주인공은 사람의 반응 |
| 죽음, 게임 오버 | `impact`(진지) / `fail`(농담) | 진지: 맞는 프레임. 농담: 모든 소리를 끊고 0.5초 뒤 | 첫 번째와 가장 어이없는 죽음에만 |
| 작은 실수, 헛스윙, 미끄러짐 | `boing` `slide_down` | 부딪힌 프레임이나 2–5f 뒤(눈이 먼저 본다) | 한 농담에 하나. 이미 웃고 있으면 뺀다 |
| 썰렁한 정적 | 정적 → `crickets`(3절) | 마지막 말끝에서 음악을 끊고 1–2초 뒤 아주 작게 | 정적만으로 충분할 때가 많다. 아래에 게임 환경음은 남긴다 |
| 흐름이 뚝 끊김, 말도 안 되는 발언 | 음악 끊기, `scratch` | 멈춘 화면이나 컷과 같은 프레임 | `scratch`는 한 영상에 한 번. 평소에는 음악만 끊는다 |
| 어이없는 반전, 표정 클로즈업 | `boom` `bass` | 말이 끝난 뒤, 얼굴로 바뀌는 첫 프레임 | 한 농담에 한 번. 꼬리가 다음 말 전에 끝나게. 방송에서 딴 밈 파일은 쓰지 않는다 |
| 확 줌인 | `swipe` → `dull` | 움직이는 줌: 가장 빠른 프레임에 우시, 멈추는 프레임에 타격. 한 번에 커지는 컷: 타격만 | 구도만 고치는 작은 줌은 소리 없이 |
| 아이템, 레어 드롭 | `coin` `cash` / `sparkle` | 아이템이나 자막이 읽히는 첫 프레임. 레어는 앞을 살짝 비운다 | 흔한 아이템은 게임 소리만 |
| 강조 자막이 튀어나옴 | `pop` `popup` `mouthpop` 번갈아 | 자막이 보이는 첫 프레임, 말과 말 사이 | 말자막에는 절대 넣지 않는다 |
| 순위, 규칙이 한 줄씩 | `tick_up` → 마지막 `confirm` | 줄마다 하나 | 6f보다 빨리 나오면 묶음에 하나 |
| 다른 판, 장면 전환 | `whoosh_v` `swipe` | 정점을 컷에. 화면이 실제로 움직일 때만 | 점프 컷과 디졸브는 소리 없이. 전환음은 두 종류까지 |
| 리플레이 들어가기, 나오기 | `rewind` 0.5초 / `airy` | 들어갈 때 올라가고 나올 때 내려간다 | 들어야 할 외침을 덮지 않는다 |
| 슬로모션 | `drop` 또는 `bass`, 느려진 게임 소리, `heartbeat`(3절) | 속도가 바뀌는 프레임. 정상 속도로 돌아올 때 타격 | 한 영상에 한두 번. 심장, 드론, 드롭을 겹치지 않는다 |
| 카운트다운 | `countdown`, 또는 `tap` 반복 → `confirm` | 숫자가 바뀔 때마다. 마지막 음을 공개 프레임에 먼저 맞춘다 | 마지막 3–5개만 |
| 결과 공개 직전 | `riser` 또는 `drumroll` → `impact` | 상승음의 끝이 공개 직전, 2–6f 비우고 타격 | 정말 기대되는 것만. 음악을 잠깐 내린다 |
| 말장난, 아재 개그 | `badum` | 말이 끝나고 3–6f 뒤 | 한 영상에 한 번 |
| 퀴즈, 정답과 오답 | `ding` / `wrong` | 답이 뜨는 프레임 | 같은 문제에 둘 다 쓰지 않는다 |
| 공포 게임의 갑툭튀 | `scare` | 1초쯤 거의 무음, 나타나는 프레임이나 1f 앞 | 게임이 소리를 내면 낮은 층만 더하거나 뺀다. 정적의 길이를 매번 바꾼다 |
| 가짜 갑툭튀 | 긴장음을 뚝 → `bubble` | 별것 아닌 것이 보이고 반 박자 뒤 | 훨씬 작게. 대비가 농담이다 |
| 쇼츠 첫 1초와 펀치라인 | 행동의 소리, `boom` | 첫 프레임부터 소리가 있는 장면. 큰 소리는 마지막 말 바로 뒤 | 계속 시끄러우면 펀치라인이 죽는다 |
| 인트로 로고, 엔드 화면 | `airy` + `confirm` | 재미있는 장면 다음, 로고가 멈추는 프레임 | 1–2초. 매번 같은 소리. 쇼츠에는 인트로 없음 |

## 2. 일상, 브이로그, 요리, 리뷰

| 상황 | 역할 | 맞출 곳 | 빼거나 줄일 때 |
| --- | --- | --- | --- |
| 말하고 걷고 물건을 만지는 컷 | **현장음 그대로** | 컷마다 배경 소리가 튀지 않게 0.2–0.5초 겹쳐 넘긴다 | 효과음을 넣지 않는 것이 기본 |
| 오프닝 제목 | 문, 주전자, 파도 같은 현장음 하나 → `airy` 또는 `dull` | 현장음을 화면보다 몇 f 먼저. 제목이 읽히는 첫 프레임에 정점 | 오프닝 전체에 하나. 쿵 소리는 쓰지 않는다 |
| 장소 이름 자막 | 그 장소의 현장음 + `camera` 또는 `dull` | 현장음을 컷 5–15f 앞에서 시작 | 장소마다 한 번. 현장음만으로도 된다 |
| "3시간 후", 타임랩스 | `airy` 또는 `rewind`, `clock`(3절) | 빨라진 구간의 길이만큼, 마지막 프레임에서 멈춘다 | 한 영상에 한 가지. 빨리 감긴 목소리는 끈다 |
| 걷기, 버스, 기차 | 현장음 1–2초를 크게, 필요하면 `airy` | 팬이나 매치 컷의 가장 빠른 프레임 | 장소가 바뀔 때만 |
| 썰기, 굽기, 붓기 | **현장음**(없으면 진짜 녹음을 아래에) | 컷을 소리의 정점에 맞춘다: 기름에 닿는 순간, 첫 칼질 | 팝, 우시, 띵을 얹지 않는다. 음악을 내린다 |
| 재료, 계량 자막 | `dull` 아주 작게, 다 되면 `microwave` | 칼질 사이 빈 곳, 읽히는 첫 프레임 | 한꺼번에 나오면 하나. 요리 소리보다 작게 |
| 완성 접시, 첫 입 | 접시 놓는 현장음, 필요하면 `sparkle` | 접시가 다 보이는 프레임. 첫 입 10–20f 전에 음악을 뺀다 | 씹는 소리에는 아무것도 얹지 않는다 |
| 언박싱 | **현장음**(테이프, 뚜껑, 비닐) | 닿는 프레임. 뚜껑을 열기 전에 숨 한 번 비운다 | 손이 움직인다고 우시를 넣지 않는다 |
| 제품 B롤 | `wind` + `click` + `bass` 한 번 | 가장 빠른 프레임, 닿는 프레임, 제품이 처음 다 보일 때 | 샷마다 주인공 소리 하나 |
| 화면 녹화 설명 | `click` `key` `typing` `gui` | 단추 상태가 바뀌는 프레임. 타이핑은 단어마다 하나 | 따라 해야 하는 조작에만 |
| 포인트 자막이 뿅 | `mouthpop` `dull` `bubble` | 파일 시작이 아니라 들리는 순간을 자막 첫 프레임이나 1–2f 뒤에 | 말자막에는 넣지 않는다. 차분한 영상은 1분에 두세 번 |
| 속마음, 물음표 | `bubble` | 나타날 때 한 번, 자리 잡을 때 한 번 | 말이 없을 때만. 한 영상에서 같은 소리 하나로 |
| 반려동물, 아기, 하트 | 진짜 소리 먼저, 그 뒤 `wink` 또는 `sparkle` | 표정의 정점이나 그래픽 첫 프레임 | 울음소리와 웃음소리를 덮지 않는다. 한 영상에 한두 번 |
| 민망한 순간 | 음악 끊기 → `crickets` 또는 `tap` | 어색한 프레임에서 끊고 0.5–1초 뒤 하나 | 목소리보다 작게. 속상해하는 사람에게는 쓰지 않는다 |
| 목록 1, 2, 3 | `tick_up` 같은 계열 | 숫자가 뜨는 프레임, 말하기 직전의 숨 | 몇 초 안에 다 나오면 처음 것만 |
| 핵심 숫자, 그래프 | `airy` → `dull` | 선이 가장 빠를 때, 숫자가 멈출 때 | 샷에서 가장 중요한 움직임 하나만 |
| 전후 비교 | `swipe` 또는 `riser` → `sparkle` | 뒤 장면으로 바뀌는 컷에서 끝나고 0–2f 뒤 | '전'은 비워 둔다. 마지막 결과에만 |
| 사진 찍는 순간 | `camera` | 멈춘 첫 프레임, 흰 번쩍임과 함께 | 진짜 셔터 소리가 있으면 그것만. 여러 장이면 처음만 |
| 메시지, 전화 | `phone` 또는 `notify` → `bubble` | 말풍선이 뜰 때. 화면 밖이면 쳐다보기 5–10f 전 | 대화 하나에 알림음 하나. 유명 메신저의 소리는 쓰지 않는다 |
| 엔딩 | 불 끄기나 문 닫는 현장음, 밤 소리 | 마지막 현장음이 끝난 뒤 음악과 함께 1–2초 페이드 | 쿵, 라이저, 큰 띵 없음 |

## 3. 받을 소리

2026-12-24에 GitHub의 CC0 묶음에서 후보 98개를 재고 43개를 골라 등록했다. 녹음했거나 사람이 만든 소리만 골랐다. 코드로 합성한 묶음(`wyzowl/sfx-kit`, `plinkfx`, `alvana-audio`의 일부)과 AI로 만든 소리는 뺐다. 없는 컴퓨터에서는 `soundlib.py fetch` 한 번이면 해시까지 확인하고 받는다. 골라낸 근거는 측정값과 스펙트로그램이고 **귀로 들어 고른 것이 아니다.** 새 채널에 처음 쓸 때는 사용자에게 한번 들려준다.

| 역할 | 소리 | 정점 / 끝 | 음색 중심 · 음 | 쓰는 곳 |
| --- | --- | ---: | --- | --- |
| `punch` | Impact punch heavy (Kenney) | 0.03 / 0.19 s | 132 Hz | 킬, 부딪힘, 슬랩스틱. `bass`를 밑에 |
| `boom` | Distant bass boom | 0.07 / 1.25 s | 67 Hz | 반전, 표정 클로즈업, 펀치라인 뒤 |
| `drop` | Muffled sub drop | 0.11 / 2.54 s | 70 Hz · B1-42c | 큰 공개 바로 뒤의 낮은 꺼짐. 휴대폰에서는 거의 안 들린다 |
| `braam` | Aggressive braam | 0.27 / 1.13 s | 152 Hz | 예고편풍 등장. 한 영상에 한 번 |
| `fail` | Fail party horn wah wah | 0.06 / 2.74 s | 1336 Hz | 허무한 실패 (빰 빰 빠암) |
| `fail_low` | Horn fail wah wah low | 1.27 / 3.34 s | 662 Hz · D#5+15c | 더 길고 낮은 실패 |
| `slide_down` | Slide whistle fast drop (Ben Burnes) | 0.42 / 0.56 s | 1569 Hz | 떨어짐, 미끄러짐 |
| `slide_up` | Slide whistle quick rise (Ben Burnes) | 0.21 / 0.61 s | 1035 Hz | 쑥 올라감, 놀람 |
| `boing` | Spring 01 | 0.06 / 0.70 s | 1152 Hz | 작은 충돌, 튕김, 헛스윙 |
| `scratch` | Vinyl scratch | 0.15 / 0.79 s | 701 Hz | 흐름이 뚝 끊길 때 |
| `drumroll` | Snare drumroll | 0.02 / 5.93 s | 577 Hz · A3+38c | 결과 공개 전. 뒤를 잘라 길이를 맞춘다 |
| `badum` | Bah dum tss sting | 0.23 / 0.34 s | 685 Hz | 말장난 뒤 |
| `cash` | Cash register closing | 0.99 / 1.21 s | 3056 Hz | 돈, 결제, 가격 |
| `coin` | Item coins 02 | 0.01 / 0.46 s | 2955 Hz | 동전, 아이템, 재화 |
| `camera` | Camera shutter snap | 0.16 / 0.22 s | 3717 Hz | 사진, 멈춘 화면 |
| `cheer` | Stadium crowd applause | 0.47 / 5.81 s | 1582 Hz | 큰 승리, 관중 |
| `applause` | Crowd clapping | 0.77 / 4.56 s | 2341 Hz | 작은 축하, 완성 |
| `levelup` | Level up success fanfare | 0.79 / 3.08 s | 2700 Hz · C#6+35c F#7+18c | 클리어, 승급 |
| `win` | Victory fanfare sting | 1.62 / 3.80 s | 518 Hz · A3+9c A4+9c E6+10c | 최종 승리 |
| `sparkle` | Achievement sparkle | 0.22 / 0.89 s | 1509 Hz · C6-4c E6-5c G6-3c | 레어, 반짝임, 완성, 변신 뒤 |
| `wink` | Cartoon wink sparkle | 0.00 / 0.33 s | 8282 Hz · G7+2c G6+2c | 윙크, 귀여운 강조 |
| `shimmer` | Glassy shimmer | 0.24 / 0.75 s | 4477 Hz | 빛이 훑고 지나감 |
| `wrong` | Game show buzzer | 0.52 / 1.17 s | 1177 Hz · A#4+43c D#5+40c D#4+41c A6-9c | 오답, 안 됨 |
| `riser` | Reverse cymbal crash | 3.04 / 3.05 s | 1263 Hz · B3-23c | 공개 앞의 상승. 정점이 거의 끝에 있다 |
| `riser_dark` | Cinematic dramatic film riser | 2.02 / 2.08 s | 165 Hz | 어두운 상승 |
| `scare` | Dramatic hit (Freesound 222517) | 0.32 / 2.13 s | 150 Hz · C#2+11c F#2-28c D#2+16c | 갑툭튀, 충격 |
| `glitch` | Stuttering digital glitch | 0.19 / 0.65 s | 1161 Hz | 깨짐, 오류 |
| `vhs` | VHS glitch | 0.06 / 1.19 s | 845 Hz | 옛 화면, 화면 전환 (앞뒤로 두 번) |
| `ding` | Glockenspiel success chime | 0.15 / 0.71 s | 5043 Hz · A6+9c D7+9c | 정답, 완료, 포인트 |
| `microwave` | Microwave ding | 1.50 / 1.78 s | 5004 Hz · F#3+5c | 음식이 다 됨. 종은 1.5초에 있다 |
| `phone` | Phone notification chime | 0.20 / 0.46 s | 660 Hz · A5-6c | 전화, 메신저 |
| `popup` | Cartoon pop up appearance | 0.21 / 0.36 s | 764 Hz | 만화풍 자막이 뿅 |
| `mouthpop` | Clean mouth pop | 0.10 / 0.12 s | 841 Hz | 작은 자막, 스티커 |
| `popper` | Party popper pop with air rush | 0.11 / 0.42 s | 999 Hz | 축하, 폭죽 |
| `snap` | Finger snap | 0.09 / 0.09 s | 3035 Hz | 손가락 딱, 순간 변화 |
| `page` | Book page flip | 0.60 / 0.99 s | 5227 Hz | 책, 메모, 다음 장 |
| `scribble` | Thicc tip scribbles 1 (Ben Burnes) | 1.16 / 1.54 s | 8149 Hz | 손그림, 밑줄, 메모 |
| `gear` | Ratchet muted 3 (Ben Burnes) | 0.16 / 0.87 s | 5889 Hz | 톱니, 설정, 조립 |
| `typing` | Keyboard typing (Freesound 447909) | 3.02 / 3.69 s | 2933 Hz | 타이핑 배경 (자막이 써질 때) |
| `countdown` | Countdown beeper | 0.07 / 4.43 s | 2106 Hz · B6+0c B7-1c E7-3c | 5초 세기. 마지막이 높다 |
| `rain` | Loop rain | 5.27 / 6.81 s | 2802 Hz | 비 배경 (반복) |
| `traffic` | Loop highway | 2.99 / 16.62 s | 1814 Hz | 차도 배경 (반복) |
| `roomtone` | Roomtone bedroom (Freesound 329569) | 4.20 / 19.76 s | 1463 Hz · E5+21c | 방 안의 정적 (컷 사이를 메운다) |

음이 있는 소리(`ding` `levelup` `win` `wrong` `phone` `fail_low`)는 조가 제각각이다. 음악과 겹치면 음악을 잠깐 내리고 하나만 쓴다. `sparkle`은 C·E·G라 [SKILL.md](../SKILL.md) 3절의 소리와 어울린다.

### 아직 없는 셋

`crickets` `heartbeat` `clock`은 CC0 녹음이 [BigSoundBank](https://bigsoundbank.com/)에만 있었다. 봇이 음원 폴더에 들어오는 것을 막고 있으므로 **사용자가 페이지의 Download를 직접 누른 뒤** 등록한다.

| 역할 | 페이지 |
| --- | --- |
| `crickets` | [Field cricket](https://bigsoundbank.com/field-cricket-s1020.html) |
| `heartbeat` | [Heartbeat #1](https://bigsoundbank.com/heartbeat-1-s0243.html) |
| `clock` | [Clock](https://bigsoundbank.com/clock-s0007.html) |

```bash
python -X utf8 scripts/soundlib.py add 받은파일.wav crickets --title "Field cricket" --page "https://bigsoundbank.com/field-cricket-s1020.html" --license "CC0 1.0"
```

### 현장음을 대신할 녹음

직접 녹음한 현장음을 못 쓰게 됐을 때는 같은 종류의 장소를 녹음한 소리로 바꾼다. 같은 BigSoundBank의 CC0 녹음이 알맞고, 역시 사용자가 직접 받는다.

| 소리 | 페이지 |
| --- | --- |
| 카페 | [Coffee Shop at the Capucins](https://bigsoundbank.com/coffee-shop-at-the-capucins-s2561.html) |
| 거리 | [Street and Roads](https://bigsoundbank.com/street-and-roads-s0608.html) |
| 집 안의 정적 | [Sound Atmosphere in a House](https://bigsoundbank.com/sound-atmosphere-in-a-house-s2458.html) |
| 비 | [Summer Rain on Terrace](https://bigsoundbank.com/summer-rain-on-terrace-s1019.html) |
| 아침 새 | [Birds Waking #1](https://bigsoundbank.com/awakening-birds-s0222.html) |
| 기차 안 | [Train car](https://bigsoundbank.com/train-car-s2727.html) |
| 굽기 | [Frying pan #2](https://bigsoundbank.com/frying-pan-2-s0144.html) |
| 칼질 | [Cutting board, zucchini #2](https://bigsoundbank.com/cutting-board-zucchini-2-s2069.html) |
| 따르기 | [Glass of Soda](https://bigsoundbank.com/glass-of-soda-s0117.html) |
| 셔터 | [Triggering camera](https://bigsoundbank.com/triggering-camera-s0307.html) |
| 책장 | [Turned Page](https://bigsoundbank.com/turned-page-s0164.html) |

[OpenGameArt](https://opengameart.org/)의 CC0 묶음(Kenney 인터페이스 소리, 팝, 동전)도 좋지만 이 사이트는 Claude 같은 AI 도구의 접근을 막는다. 필요하면 사용자가 받은 파일을 `soundlib.py add`로 등록한다.

## 4. 근거

- 편집자와 채널 분석: Uppbeat [What Sound Effects Do YouTubers Use](https://uppbeat.io/blog/sound-effects/sound-effects-youtubers-use), [Meme sound effects](https://uppbeat.io/blog/meme-sound-effects). AIR Media-Tech [Editing tricks for funny videos](https://air.io/en/youtube-hacks/editing-tricks-for-fast-paced-funny-videos). Epidemic Sound [Fail sound effects](https://www.epidemicsound.com/youtube/fail-sound-effects/).
- 2–5f 뒤라는 값은 효과음 회사 블로그([SFX Engine](https://sfxengine.com/blog/sound-effects-timing-in-comedy-videos))의 것이고 그 글의 통계는 확인하지 못했다.
- 표에서 "한 영상에 한 번" 같은 빈도는 대부분 관행에서 온 어림값이다.
