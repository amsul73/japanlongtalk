"""Write <episode>/upload.txt (YouTube + TikTok upload sheet for the PC Claude) from
<episode>/publish.json and the dialogue in <episode>/script.txt.

Usage: python3 tools/make_upload_txt.py episodes/<ep> [episodes/<ep2> ...]
       python3 tools/make_upload_txt.py --all      (every episode folder that has publish.json)

Everything the uploader needs is decided here: visibility, title, description, tags,
settings, TikTok caption and cover. The uploader does not ask the user about these.
"""
import json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
JP_NAME = {'준': 'ジュン', '미사키': 'ミサキ', '점원': '店員', '겐상': 'ゲンさん'}
RULE = '━━━━━━━━━━━━━━'


def dialogue(ep):
    lines, cur = [], None
    for raw in (ep / 'script.txt').read_text(encoding='utf-8').splitlines():
        m = re.match(r'^(\S+?)(?:\(.*?\))?:\s*(.+)$', raw)
        if m and m.group(1) in JP_NAME:
            cur = [JP_NAME[m.group(1)], m.group(2).strip(), '']
            lines.append(cur)
        elif raw.startswith('= ') and cur is not None:
            cur[2] = raw[2:].strip()
            cur = None
    return lines


def youtube_description(p, ep):
    y = p['youtube']
    out = list(y['hook']) + ['', RULE, '📌 오늘의 표현', RULE]
    out += [f'・{e}' for e in p['expressions']]
    out += ['', RULE, '🎬 전체 대사', RULE]
    out += [f'{who}：{jp}({kr})' for who, jp, kr in dialogue(ep)]
    out += ['', ' '.join(y['hashtags'])]
    return '\n'.join(out)


def tiktok_caption(p):
    t = p['tiktok']
    out = [t['hook'], '']
    out += [f'・{e}' for e in p['expressions'][1:1 + t.get('expressions', 3)]]  # [0] is already in the hook
    out += ['', f"편의점 일본어 #{p['number']}", '', ' '.join(t['hashtags'])]
    return '\n'.join(out)


def build(ep):
    p = json.loads((ep / 'publish.json').read_text(encoding='utf-8'))
    y, t = p['youtube'], p['tiktok']
    rel = ep.relative_to(ROOT).as_posix()
    n = p['number']
    desc, cap = youtube_description(p, ep), tiktok_caption(p)
    if len(cap) > 2000:
        raise SystemExit(f'{rel}: TikTok caption too long ({len(cap)})')
    txt = f"""\
==============================================================
 업로드 시트: 편의점 일본어 #{n} {p['jp_title']}
 폴더: {rel}
 대상: YouTube Shorts + TikTok (같은 날 같은 시각 공개)
==============================================================

이 파일은 PC에서 업로드를 맡은 Claude가 읽는 문서입니다.
공개 방식, 제목, 설명, 태그, 설정값은 모두 아래에 정해져 있습니다.
사용자에게 다시 묻지 말고 그대로 진행합니다. (예외는 [7] 멈춤 조건만)
공통 규칙과 업로드 순서는 episodes/UPLOAD_ORDER.txt 를 먼저 읽습니다.

--------------------------------------------------------------
[0] 파일
--------------------------------------------------------------
YouTube 영상   : {rel}/output/short.mp4
                 (BGM: {y['bgm']})
YouTube 썸네일 : {rel}/output/thumbnail.png  (1080x1920)
TikTok 영상    : {rel}/output/short_tiktok.mp4
                 (BGM: {t['bgm']})
TikTok 커버    : {rel}/output/cover_tiktok.png  (1080x1440, 3:4)

주의: YouTube에는 short.mp4, TikTok에는 short_tiktok.mp4 를 올립니다. 서로 바꾸지 않습니다.
      (YouTube 오디오 보관함 곡은 TikTok 사용이 확인되지 않아, TikTok용은 채널 자체 제작 BGM으로 만들었습니다.)
영상·썸네일·커버는 확정본입니다. 다시 만들거나 편집하지 않습니다.
올리는 영상은 위에 적힌 .mp4 파일 하나뿐입니다. mp3·wav(음성 파일)는 절대 올리지 않습니다.
영상 파일은 모두 10MB 미만입니다. 올리기 전에 파일 이름(.mp4)과 크기를 확인하고,
.mp4가 없거나 10MB를 넘으면 다른 파일로 대신하지 말고 멈춰서 보고합니다.

--------------------------------------------------------------
[1] 공개 방식 (YouTube·TikTok 공통, 정해진 값)
--------------------------------------------------------------
- 방식: 예약 공개 → 예약 시각에 "공개(모든 사람)"
- 날짜·시각: PC Claude에 저장된 업로드 요일·시간 규칙을 따릅니다.
  업로드 순서상 {p['order']}번째 편이므로, 앞 편들이 차지한 다음 빈 슬롯에 넣습니다.
- YouTube와 TikTok은 같은 날짜·같은 시각으로 예약합니다.
- 지금 바로 공개(즉시 게시)는 하지 않습니다.

--------------------------------------------------------------
[2] YouTube 제목 (그대로 복사)
--------------------------------------------------------------
{y['title']}

--------------------------------------------------------------
[3] YouTube 설명 (아래 BEGIN~END 사이를 그대로 복사, BEGIN/END 줄은 빼고)
--------------------------------------------------------------
-----BEGIN-----
{desc}
-----END-----

- 음성(TTS) 출처 문구는 넣지 않습니다 (채널 방침).
- BGM 저작자 표시: YouTube 스튜디오 → 오디오 보관함에서 "{y['bgm_search']}" 를 찾아
  "저작자 표시" 열을 확인합니다.
  · "필요 없음"이면 아무것도 추가하지 않습니다.
  · 필요하면 보관함이 보여주는 문구를 그대로 복사해, 설명 맨 아래 해시태그 줄 바로 위에 넣습니다.
    문구를 직접 지어내지 않습니다.

--------------------------------------------------------------
[4] YouTube 설정값
--------------------------------------------------------------
업로드 위치          : YouTube 스튜디오 → 만들기 → 동영상 업로드
                       (세로·3분 이하라 자동으로 Shorts로 분류됨)
썸네일               : output/thumbnail.png. 맞춤 썸네일 칸이 없으면 건너뛰고,
                       보고할 때 "모바일 앱에서 「{p['reaction']}」 장면을 썸네일로 고르면 됨"이라고 적기
재생목록             : 편의점 일본어 (없으면 새로 만들기, 묻지 않음). 목록 안 순서는 #1 → #2 → #3
시청자층             : 아니요, 아동용이 아닙니다
변경되거나 합성된 콘텐츠 : 예 (AI 음성, AI 생성 그림)
유료 PPL             : 없음
태그                 : {', '.join(y['tags'])}
동영상 언어          : 일본어
제목·설명 언어       : 한국어
카테고리             : 교육
댓글                 : 허용
공개 상태            : [1]대로 예약 공개

--------------------------------------------------------------
[5] TikTok 캡션 (아래 BEGIN~END 사이를 그대로 복사, BEGIN/END 줄은 빼고)
--------------------------------------------------------------
-----BEGIN-----
{cap}
-----END-----

--------------------------------------------------------------
[6] TikTok 설정값
--------------------------------------------------------------
업로드 위치          : PC 브라우저에서 TikTok Studio → 업로드 (tiktok.com/tiktokstudio/upload)
영상                 : output/short_tiktok.mp4
커버                 : "커버 편집" → "커버 업로드"로 output/cover_tiktok.png 를 올림.
                       업로드 기능이 없으면 영상 속 「{p['reaction']}」 장면 프레임을 커버로 고름
음원 추가            : 하지 않음 (영상에 BGM이 이미 들어 있음)
공개 대상            : 모든 사람
예약                 : [1]의 날짜·시각 (YouTube와 같게)
댓글                 : 허용
듀엣 / 스티치        : 허용
AI 생성 콘텐츠 표시  : 켬 (AI 음성, AI 생성 그림)
콘텐츠 공개(브랜드·광고) : 끔
위치                 : 추가하지 않음

--------------------------------------------------------------
[7] 멈추고 사용자에게 알릴 때 (이때만 묻습니다)
--------------------------------------------------------------
- [0]의 파일 중 하나라도 없을 때
- 저장된 업로드 요일 규칙을 찾을 수 없거나 해석이 안 될 때
- TikTok에서 예약 버튼이 안 보이거나, 예약 날짜가 TikTok이 허용하는 범위(보통 최대 10일 뒤) 밖일 때:
  YouTube 예약은 그대로 하고, TikTok은 올리지 말고 "TikTok #{n} 예약 대기 (날짜)"로 보고.
  즉시 게시로 대신하지 않습니다.
- 로그인이 풀려 있거나, 2단계 인증 같은 사용자 확인이 필요할 때

--------------------------------------------------------------
[8] 업로드 후 확인하고 보고할 것
--------------------------------------------------------------
- YouTube: Shorts로 분류됐는지, 제목·설명 글자 깨짐이 없는지 (「」, 이모지)
- YouTube: 저작권 표시(Content ID) 경고가 있으면 내용 그대로 보고, 임의로 조치하지 않음
- TikTok: 예약 목록에 들어갔는지, 커버·캡션이 맞는지
  (TikTok 예약 게시물은 나중에 수정이 안 되므로, 예약 버튼 누르기 전에 한 번 더 확인)
- 보고: YouTube 링크(또는 스튜디오 동영상 ID), TikTok 예약 여부, 두 곳의 예약 날짜·시각
"""
    (ep / 'upload.txt').write_text(txt, encoding='utf-8', newline='\n')
    print(f'-> {rel}/upload.txt ({len(dialogue(ep))} lines of dialogue, caption {len(cap)} chars)')


def main():
    args = sys.argv[1:] or ['--all']
    eps = sorted(p.parent for p in (ROOT / 'episodes').glob('*/publish.json')) if args == ['--all'] \
        else [ROOT / a for a in args]
    for ep in eps:
        build(ep)


if __name__ == '__main__':
    main()
