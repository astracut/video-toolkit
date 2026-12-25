# AstraCut Video Toolkit

SaaS·앱 UI 모션그래픽, 게임 플레이, 세로 쇼츠를 AstraCut으로 제작할 때 쓸 Codex 스킬과 효과 모드, 편집 사례를 모았다. 진행 중인 프로젝트에서 컷·자막·효과를 수정하고, 새로 촬영할 앵글을 고르고, 대사와 음악을 출력본에서 확인할 수 있다.

## 제작 도구

| 하려는 작업 | 도구 |
| --- | --- |
| SaaS·앱 UI 모션그래픽 연출: 컷 분해, 등장 순서, 프레임 타이밍과 곡선, 컷 사이 전환, 3D 깊이와 카메라, 효과음, 바로 쓰는 샷 템플릿 8종 | [astracut-saas-motion](skills/astracut-saas-motion/SKILL.md) · [샷 템플릿](skills/astracut-saas-motion/references/shot-templates.md) |
| AstraCut을 MCP·CLI로 실제로 만들기: 키프레임, 곡선, z·카메라·null, 도형 카드, 텍스트, 효과, 내보내기 | [astracut-build](skills/astracut-build/SKILL.md) |
| 클릭·전환·글리치·충격음 가져오기와 배치 | [astracut-sfx](skills/astracut-sfx/SKILL.md) · [sfxdir 효과음](sfx/README.md) |
| 분위기로 참고할 장면 선택 | [다섯 가지 편집법](analysis/README.md) |
| 목소리와 배경음악의 크기 비교 | [다섯 채널 음량 평균](analysis/levels/README.md) |
| 롱폼·쇼츠 형식과 장면 태그로 배경음악 찾기 | [음악 목록과 청취 링크](analysis/music-library.md) |
| 회전·댓글·표 강조·시야·회상·글리치 등 장면 효과 13종 적용 | [AstraCut 모드 설치와 사용법](mods/README.md) |

`astracut-saas-motion`은 공개된 SaaS·앱 UI 모션 영상 19편을 프레임 단위로 재고, 튜토리얼 4편의 설명을 더해 만들었다. 샷 계획(JSON)을 `plan.py`로 AstraCut 명령으로 바꿔 열린 에디터(MCP)에 넣는다. 렌더 전에는 `plan.py check`가 카메라가 얼마나 움직일지(움직임 예산)와 빈 프레임·여백·겹침 순서·줄바꿈을 미리 보고, 렌더 뒤에는 `motioncheck.py`가 레퍼런스를 잰 방식 그대로 카메라 움직임과 밝기·흐림·채도를 재서 통과 여부를 알려 준다.

## 스킬 사용

Windows PowerShell에서는 아래와 같이 스킬을 Codex의 사용자 스킬 폴더에 복사할 수 있다.

```powershell
git clone https://github.com/astracut/video-toolkit.git
Set-Location video-toolkit
$skillFolder = Join-Path $env:USERPROFILE '.codex/skills'
New-Item -ItemType Directory -Path $skillFolder -Force | Out-Null
Copy-Item -Recurse -Force -Path 'skills/astracut-saas-motion', 'skills/astracut-build', 'skills/astracut-sfx' -Destination $skillFolder
(Resolve-Path './sfxdir').Path | Set-Content -Encoding utf8 (Join-Path $skillFolder 'astracut-sfx/sfxdir.path')
```

새 대화에서 `$astracut-saas-motion 우리 앱 대시보드를 소개하는 12초 티저를 만들어 줘`처럼 요청한다. AstraCut에서 **파일 → MCP 연결 열기**로 연결하거나, 스킬이 `--mcp-editor`로 에디터를 띄운다. Python 3.9 이상, Pillow, numpy, FFmpeg가 필요하다.

## 편집 예제

- **〈발밑에 지뢰가 계속 생깁니다〉** Lethal Company에서 지뢰가 세 번 터지는 실제 테이크를 LC Replay로 촬영했다. 발밑 근접, 탈출 경로 와이드, 함선 안쪽 시점을 잇는 30초 쇼츠다. [구간별 대본, 효과와 베지어 곡선](demo/mine-escape/README.md)
- **〈안전 발판의 정체〉** Minecraft에서 새로 만든 발판 함정을 Flashback으로 기록했다. 플레이어 눈높이에서 놓친 바닥의 움직임을 같은 테이크의 관전 카메라에서 보여 준다. AstraCut으로 12.70초 세로 쇼츠를 편집했다. [촬영·편집과 재현 자료](demo/pressure-plate/README.md)
- **〈창밖엔 한 마리?〉** 실제 Lethal Company 플레이와 LC Replay 외부 시점을 같은 사건에 맞춘 15초 단편이다. 운전석에서 이빨이 스친 뒤 외부 컷에서 두 개체의 위치를 보여 준다. [샷리스트와 재현 자료](demo/README.md)

## 장면에 맞는 편집법

[잔잔한 탐방과 대화](analysis/moods/calm.md) · [일반 플레이와 장난](analysis/moods/general.md) · [목표 달성 챌린지](analysis/moods/challenge.md) · [실험과 반전](analysis/moods/experiment.md) · [긴장감 있는 생존기](analysis/moods/survival.md)

공개 영상 188편을 제작자별로 나누고 분위기를 제목으로 붙였다. 각 문서에서 같은 순간의 카메라·자막·효과음·음악을 비교할 수 있다. 실제 사용 근거와 새 편집에서 쓸 대체 소리를 구분했다. [음악 30개와 청취 링크](analysis/music-library.md) · [효과음 시각 66건](analysis/evidence/sfx.csv) · [측정 범위](analysis/method.md)
