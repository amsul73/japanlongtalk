# 쇼츠 대본 형식 (script.txt)

`tools/make_short.py`와 `tools/tts_compare.py`가 읽는 형식입니다.

```
제목: お弁当、温めますか？ | 도시락, 데워 드릴까요?    ← 일본어 제목 안의 띄어쓰기 = 화면에서 줄바꿈 (예: 店内で お召し上がりですか？)
라벨: 편의점 #1                      ← 선택. 넣으면 제목 위에 작은 라벨이 나옴

## 장면 1 | 夜の道 | 밤길
[컷: cut01_walk]                    ← images/cut01_walk.png 로 그림 전환
[BGM: B_lofi]                       ← bgm/B_lofi.mp3 를 대사 아래에 깔기 (첫 줄만 사용, 없으면 음악 없이)
[효과음: 입장 차임]                  ← 문 차임 1초
준(기본): すみません、お弁当はどこですか？
= 저기요, 도시락은 어디 있어요?       ← 바로 아랫줄 '=' 는 한국어 자막
[쉼: 1초]                            ← 쉼 길이(초)
```

## 쉬는 시간 규칙 (2026-12-13 확정)

- 대사와 대사 사이 기본 간격은 **0.5초**. 도구가 자동으로 넣으므로 따로 쓰지 않음.
- 캐릭터가 **이동해야 하는 상황**이면 그 사이에 `[쉼: 1초]`를 넣음.
  예: 점원이 「あちらです。」라고 가리킨 뒤 매대로 걸어가는 사이, 「あ、あった！」 뒤 계산대로 가는 사이.
- 당황하거나 생각하는 반응 뒤(예: 「えっ？」)에도 `[쉼: 1초]`.
- 질문과 바로 이어지는 대답 사이(예: 「どこですか？」→「あちらです。」)에는 쉼을 넣지 않음.

## 자막

- 한국어 자막에는 핵심 단어의 뜻이 드러나게 씀. 예: 「お会計、598円です。」 → 「계산은 598엔입니다.」

## BGM

- 대본의 `[BGM: 곡이름]` 줄로 `bgm/곡이름.mp3`를 고름. 영상보다 짧으면 반복, 앞 0.5초 페이드인, 끝 2초 페이드아웃.
- 음량: 곡 파일(-16 LUFS)을 22dB 낮춰서 깜 → 대사보다 약 24 LU 작게 (2026-12-15 확정, 처음 시안보다 5dB 낮춤).
- 렌더할 때 곡을 바꿔 보려면: `python3 tools/make_short.py episodes/test01_bento azure_split C_bright_cafe` (`none` = 음악 없음)
- TikTok용 영상은 YouTube 오디오 보관함 곡 대신 채널 자체 제작 곡(`bgm/B_lofi`, `bgm/C_bright_cafe`)으로 따로 렌더:
  `python3 tools/make_short.py episodes/<편> azure_split B_lofi short_tiktok.mp4`
  (보관함 곡의 TikTok 사용 허용이 확인되지 않았기 때문. 2026-12-17)

## 업로드 시트 (YouTube + TikTok, 2026-12-17부터)

새 편을 만들면 업로드 정보도 미리 정해서 txt로 남깁니다. PC Claude는 이 파일만 보고 묻지 않고 올립니다.

1. `episodes/<편>/publish.json` 작성: 번호, 업로드 순서, 제목, 설명 첫 두 줄, 오늘의 표현, 태그, BGM, TikTok 캡션 첫 줄, 썸네일용 반응 대사
2. `python3 tools/make_upload_txt.py episodes/<편>` → `episodes/<편>/upload.txt` 생성 (전체 대사는 script.txt에서 자동으로 채움)
3. TikTok 커버(3:4): `ffmpeg -i output/thumbnail.png -vf crop=1080:1440:0:200 output/cover_tiktok.png`
4. `episodes/UPLOAD_ORDER.txt`의 순서 표에 한 줄 추가

- 공개 방식은 항상 "예약 공개 → 공개". 날짜·시각은 PC Claude에 저장된 업로드 요일 규칙을 따르고, YouTube와 TikTok은 같은 시각.
- 설명에 음성(TTS) 출처는 넣지 않음.
