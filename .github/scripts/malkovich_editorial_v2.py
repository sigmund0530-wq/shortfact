#!/usr/bin/env python3
"""Source-clocked, Korean-first John Malkovich documentary re-edit.

Uses only exact previously recovered publisher excerpts, with natural-speed
audio, restrained movie cutaways, redesigned bilingual captions and an
editable map back to original publisher timestamps. Internal review only:
GQ/CBS/PBS reuse permissions have not been established.
"""
from __future__ import annotations

import csv
import json
import math
import shutil
import subprocess
import unicodedata
import zipfile
from pathlib import Path


ROOT = Path(__file__).resolve().parent
OUT = ROOT / "malkovich_v2_final"
SLICES_DIR = OUT / "exact_used_cuts"
ORIGINAL = json.loads((ROOT / "CAPTION_EVENTS.json").read_text(encoding="utf-8"))
OLD_EDL = json.loads((ROOT / "EDIT_TIMELINE.json").read_text(encoding="utf-8"))


def seconds(value: str) -> float:
    h, m, rest = value.split(":")
    return int(h) * 3600 + int(m) * 60 + float(rest)


OLD_CUTS = [
    {
        "start": seconds(row["final_in"]),
        "end": seconds(row["final_out"]),
        "file": ROOT / row["clean_clip"],
        "original_in": seconds(row["original_in"]),
        "publisher_url": row["publisher_url"],
        "publisher_source": row["publisher_source"],
        "rights": row["rights"],
    }
    for row in OLD_EDL
]


def original_at(t: float):
    matches = [row for row in OLD_CUTS if row["start"] - .05 <= t < row["end"] + .05]
    if not matches:
        raise ValueError(f"no source video for old timeline {t:.3f}s")
    return min(matches, key=lambda x: abs(t - max(x["start"], min(t, x["end"]))))


# Inclusive indexes into original CAPTION_EVENTS.json. Each block begins and
# ends at a spoken phrase boundary. The opening three cuts carry one continuous
# CBS exchange over recognizable film imagery, before the film-title story.
SEQUENCE = [
    ("H01", 180, 180, "", "", 248.0),
    ("H02", 181, 181, "", "", None),
    ("H03", 182, 184, "", "", 502.0),
    ("A01", 1, 1, "01  영화 제목이 된 남자", "〈존 말코비치 되기〉 · 1999", None),
    ("A02", 7, 10, "", "", 4.0),
    ("A02b", 11, 13, "", "", None),
    ("A03", 161, 170, "", "", None),
    ("A04", 171, 179, "", "", None),
    ("B01", 40, 43, "02  대본을 던지고도 출연했다", "〈콘 에어〉 · 1997", None),
    ("B02", 45, 47, "", "", 245.0),
    ("B02b", 48, 50, "", "", None),
    ("B03", 55, 63, "", "", None),
    ("C01", 151, 155, "03  악역이 매력적인 이유", "60 MINUTES · 2026", None),
    ("C02", 21, 25, "", "〈위험한 관계〉 · 1988", None),
    ("C03", 28, 31, "", "", None),
    ("D01", 14, 17, "04  영화 이전, 무대의 시간", "스테픈울프 극단 활동 · 기록 영상", None),
    ("D02", 32, 35, "", "2012 · 연극 연출 인터뷰", None),
    ("E01", 85, 90, "05  캐릭터를 만드는 사람들", "〈뱀파이어의 그림자〉 · 2000", None),
    ("E02", 91, 93, "", "", 400.0),
    ("E03", 98, 105, "", "〈번 애프터 리딩〉 · 2008", None),
    ("E04", 106, 113, "", "", None),
    ("E05", 115, 117, "", "", None),
    ("F01", 124, 128, "06  그가 가장 먼저 읽는 것", "〈더 뉴 룩〉 · 2024", None),
    ("F02", 133, 137, "", "", None),
    ("F02b", 138, 142, "", "", 602.2),
    ("F02c", 143, 150, "", "", None),
    ("G01", 156, 160, "07  슬픔과 웃음 사이", "60 MINUTES · 2026", None),
    ("G02", 185, 190, "", "", None),
]


# These are editorially checked Korean lines, not the source archive's raw
# machine translations. Some source speech/ASR remains uncertain; avoid adding
# narrative facts that the recorded speech does not contain.
KOREAN = {
  1: "극중에서 '존 호레이쇼 말코비치'였죠. 실제 제 이름은 개빈이고, 호레이쇼는 아니에요.",
  7: "러스에게 물었죠. '사무실에 제가 읽을 만한 게 있나요?'",
  8: "러스가 잠시 뜸을 들이더니, 묘하게 위협적인 목소리로 그러더군요.",
  9: "'읽어볼 만한 게 하나 있지.'",
  10: "그래서 보내 달라고 했죠.",
  11: "첫 장에 《존 말코비치 되기》라고 적혀 있더군요. '이거 참 웃기네' 싶었죠.",
  12: "30쪽쯤 읽었는데 아주 놀라웠어요. 그런데 제가 맡을 인물은",
  13: "아직 등장조차 하지 않았어요.",
  14: "출연진에는 존 말코비치와 조앤 앨런이 있었습니다.",
  15: "동창회를 앞두고 모인 친구들이",
  16: "고등학교 졸업 이후의 실망을 마주하는 이야기죠.",
  17: "바로 그게 제 인생의 핵심입니다.",
  21: "그를 기억하진 못하실 겁니다. 다만 눈에 띄게 매력적이라는 점만 빼면요.",
  22: "입을 열기 전에 누군가에게 어떤 상처를 줄지부터 계산하는 사람이죠.",
  23: "그런데 왜 그를 받아들이죠?",
  24: "모두가 그를 받아들이니까요.",
  25: "프랑스 소설가 쇼데를로 드 라클로의 원작을 바탕으로 한 연극입니다.",
  28: "저도 책을 읽었고 연극이 좋았어요. 시카고의 한 극단에서 오랫동안 일했죠.",
  29: "대학을 막 졸업했을 때 함께 만든 스테픈울프 극단입니다.",
  30: "책을 읽고는 너무 괴롭고 우울해졌어요.",
  31: "그 작품을 꼭 연출하고 싶다는 생각이 머릿속에 남았죠.",
  32: "전부터 이 작품을 무대에 올리고 싶었어요.",
  33: "지금과 꼭 같은 방식은 아니었겠지만요.",
  34: "처음에는 전혀 다른 무대 구상도 있었죠.",
  35: "하지만 결국 그 방식으로 가지 않아서 다행이에요.",
  40: "이름은 사이러스 그리섬. 별명은 '사이러스 더 바이러스'. 서른아홉 살.",
  41: "그중 25년을 교도소에서 보냈습니다.",
  42: "수감 중에도 공부해 학위를 두 개 땄죠. 법학 학위까지요.",
  43: "동료 재소자 11명을 살해하고, 폭동 세 번에 탈옥 두 번까지 했습니다.",
  45: "저는 '사이러스 더 바이러스'라는 인물을 연기했어요.",
  46: "유럽에 있을 때 《콘 에어》라는 대본을 받았어요.",
  47: "그때는 영국 소설가와 다른 영화의 각본을 쓰고 있었죠.",
  48: "그 와중에 《콘 에어》 대본이 도착했어요.",
  49: "등장인물 이름들이 전부 낭만주의 시인에게서 따왔더군요.",
  50: "대본을 집어 부엌 반대편으로 15미터쯤 던져버렸죠.",
  55: "그는 길게 말했어요. '이렇게 신념 있는 분과 일하게 돼서 정말 기쁩니다.'",
  56: "'당신은 이런 영화엔 절대 출연하지 않을 테니까요.'",
  57: "그래서 제가 말했죠. '아, 거의 맞혔네요.'",
  58: "'전 그 영화에 출연할 거예요.'",
  59: "그러자 '대본도 안 읽었잖아요' 하더군요.",
  60: "'읽을 필요도 없었어요.'",
  61: "'무슨 영화인지 이미 정확히 알겠거든요.'",
  62: "'당연히 출연해야죠.'",
  63: "'자, 사이러스. 이거 마음에 들 겁니다.'",
  85: "제가 좀 모범생처럼 들릴지 몰라도, 촬영장에서 힘든 일은 거의 없었어요.",
  86: "재능 있고 대개는 다정한 사람들과 일할 기회가 많았죠.",
  87: "다정하지 않더라도 재능만 있다면 좋습니다.",
  88: "젊은 감독이었어요. 이름은 E. 엘리아스 메르히게였죠.",
  89: "수전 손태그도 좋아했던 《비거튼》이라는 영화를 만들었어요.",
  90: "한 시간가량 되는, 영상이 아주 흥미로운 작품이었죠.",
  91: "그 역할을 위해 공부를 많이 했어요. 뱀파이어 책도 수없이 읽었죠.",
  92: "허황된 이야기가 아니라, 뱀파이어 개념의 역사 같은 것들이요.",
  93: "유럽에서의 뱀파이어 이야기까지요.",
  98: "그 여자가 어떻게 그걸 볼 수 있었지?",
  99: "그럼 우리 저축 계좌는?",
 100: "내 저축 계좌는 어떻게 된 거야?",
 101: "아니.",
 102: "미안한데, 난 내 저축 계좌 번호를 몰라.",
 103: "믿기 어렵겠지만, 난 하루 종일",
 104: "빌어먹을 숫자들을 외우며 앉아 있지 않거든.",
 105: "내 빌어먹을 은행 계좌 번호를 말이야!",
 106: "전부터 코언 형제를 좋아했어요.",
 107: "대본을 받았고요.",
 108: "대본이 아주 마음에 들었죠.",
 109: "그들에게 전화해서 출연하겠다고 했습니다.",
 110: "함께 일하는 것도 정말 좋았어요.",
 111: "아주 구체적으로 지시하지만, 배우를 통제하려 들진 않아요.",
 112: "좀 모순처럼 들릴 수도 있겠지만요.",
 113: "어떤 감독들은 배우가 촬영 중 조금만 다르게 움직여도",
 115: "스토리보드와 조금이라도 다르면, 아주 화를 내죠.",
 116: "반면 코언 형제는 제가 겪어 본 바로는 정말 구체적이에요.",
 117: "그게 좋아요. 의도가 명확하거든요. 둘이니까 놓치는 것도 없고요.",
 124: "이것도 받아요, 크리스티앙.",
 125: "당신에게도 가치가 있을 겁니다.",
 126: "여동생을 찾아요.",
 127: "그런 다음 다시 돌아와",
 128: "르롱의 패션 하우스를 다시 일으켜 줘요.",
 133: "가끔 제게 배역을 어떻게 준비하는지 묻습니다.",
 134: "준비라는 말엔 여러 의미가 있겠죠.",
 135: "제가 가장 철저히 준비하는 건 대본이에요.",
 136: "'이 작품은 뭘 말하려는 거지?'",
 137: "'내가 여기서 해야 하는 일은 뭘까?'",
 138: "'내 대사는 무엇이지?'",
 139: "'그 의미를 제대로 이해했나?'",
 140: "'이 말이 이 장면에 맞나?'",
 141: "'이야기에 힘이 있나?'",
 142: "'이 인물이 하는 일이 흥미로운가?'",
 143: "'이야기에서 이 인물의 역할은 뭘까?'",
 144: "'이 인물은 어떤 행동을 하나?'",
 145: "'그 행동을 이해하고 있나?'",
 146: "'그 행동이 말이 되는가?'",
 147: "'단순한 심리학 지식으로 납득할 문제가 아니라,'",
 148: "'이야기 전체의 행동과 흐름 안에서 말이 되는가?'",
 149: "'인물의 이야기 전체를 놓고 봐도?'",
 150: "'배우가 실제로 연기할 수 있게 쓰였는가?'",
 151: "그렇게 나쁜 짓을 많이 한 인물을 어떻게",
 152: "그토록 매력적으로 만들었나요?",
 153: "우선, 요즘에는 사람들이 진심으로 관심을 갖는 인물을",
 154: "만드는 일이 좀 줄어든 것 같아요. 그가 구제받을 수 있든 없든요.",
 155: "끔찍한 일을 저지른 사람이든, 그저 끔찍한 사람이든요.",
 156: "마틴 맥도나의 영화는 무척 어두운 소재를 다루죠. 그런데 대사는 너무 웃겨서",
 157: "황당할 정도예요.",
 158: "'당신은 이름도 못 쓸 나라들에서 사람을 죽였어.'",
 159: "글이 좋으면 아주 슬픈 장면 한가운데서도",
 160: "곧바로 웃기는 일을 벌여 그 슬픔을 잊게 만들 수 있어요.",
 161: "그래서 러스에게 전화했죠. '이 대본 읽어 봤어요?'",
 162: "그가 '물론이죠'라고 했어요.",
 163: "'정말 대단한 글이에요.'",
 164: "'어떤 면에선 미래를 내다본 듯한 글이에요.'",
 165: "러스가 말했죠. '끝까지 읽어 봐요.'",
 166: "비행기에서 다 읽고 러스에게 다시 전화했어요.",
 167: "프랑스에 돌아와서 이렇게 말했죠.",
 168: "'그 작가에게 연락해서 전해 주세요.'",
 169: "'우리가 제작하고, 제가 연출하고 싶다고요.'",
 170: "'다른 사람 이야기로 바꿔 준다면요.'",
 171: "아마 톰 크루즈나 윌리엄 허트도 언급했을 거예요.",
 172: "아니면 우리가 모르는 누군가요.",
 173: "대체 배우 이름을 스무 명쯤 댔던 것 같아요.",
 174: "주인공이 나 자신이라는 게, 적어도 저한테는",
 175: "왜 사람들 관심을 끌지 모르겠더군요.",
 176: "러스가 찰리 카우프먼과 만남을 주선했죠.",
 177: "그런데 찰리는 고치지 않겠다고 했어요.",
 178: "대본을 좋게 봐준 건 고맙지만요.",
 179: "바꿀 생각은 없다고 했고, 우리도 받아들였죠.",
 180: "본인은 어떻게 연기하는지 알고 있나요?",
 181: "아뇨.",
 182: "감은 있어요. 하지만 설명할 수는 없어요.",
 183: "그게 어디서 나오는지는요.",
 184: "그런 생각 자체를 안 하거든요.",
 185: "그렇다면 남에게 가르쳐 줄 수도 없겠네요.",
 186: "이른바 '존 말코비치 연기법'을요.",
 187: "없어요. 그런 건 존재하지 않아요.",
 188: "그걸 굳이 연구하라고 권하고 싶지도 않아요.",
 189: "그냥 존 말코비치로 있는 거군요.",
 190: "그렇죠.",
}


ENGLISH = {
    88: "It was a young director called E. Elias Merhige.",
    161: "And I called Russ and said, did you read this thing?",
    166: "And I read it on the plane and called Russ",
    176: "Russ set up a meeting with Charlie.",
}


def run(command):
    subprocess.run(command, check=True)


def ass_time(t: float) -> str:
    c = int(round(100 * t))
    h, rest = divmod(c, 360000)
    m, rest = divmod(rest, 6000)
    s, cent = divmod(rest, 100)
    return f"{h}:{m:02d}:{s:02d}.{cent:02d}"


def srt_time(t: float) -> str:
    ms = int(round(1000 * t))
    h, rest = divmod(ms, 3600000)
    m, rest = divmod(rest, 60000)
    s, millis = divmod(rest, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{millis:03d}"


def printable_wrap(text: str, max_units: int) -> str:
    # Count CJK glyphs as two ASCII units; favor spaces but safely break Korean.
    tokens = text.split(" ")
    lines, current = [], ""
    def width(s):
        return sum(2 if unicodedata.east_asian_width(c) in "WF" else 1 for c in s)
    for word in tokens:
        trial = (current + " " + word).strip()
        if width(trial) <= max_units:
            current = trial
        elif current:
            lines.append(current)
            current = word
        else:
            current = word
        while width(current) > max_units:
            split = 1
            while split < len(current) and width(current[:split+1]) <= max_units:
                split += 1
            lines.append(current[:split])
            current = current[split:]
    if current:
        lines.append(current)
    return r"\N".join(lines).replace("{", "(").replace("}", ")")


def ass_document(cues, chapters, title_cards):
    top = """[Script Info]
Title: JOHN MALKOVICH / Korean-first editorial review v2
ScriptType: v4.00+
PlayResX: 960
PlayResY: 540
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: KO,Noto Sans CJK KR,43,&H00FFFFFF,&H00FFFFFF,&H000D1014,&H78000000,-1,0,0,0,100,100,0,0,1,3.2,0.8,2,40,40,110,1
Style: EN,DejaVu Sans,21,&H00E9E9EB,&H00E9E9EB,&H00101012,&H78000000,0,0,0,0,100,100,0,0,1,1.7,0.4,2,48,48,22,1
Style: CHAPTER,Noto Sans CJK KR,31,&H00EBD49B,&H00EBD49B,&H0010151A,&H80000000,-1,0,0,0,100,100,0,0,1,2,0.5,7,34,34,36,1
Style: SOURCE,Noto Sans CJK KR,18,&H00FFFFFF,&H00FFFFFF,&H00101820,&H80000000,0,0,0,0,100,100,0,0,1,1.2,0.5,7,35,35,80,1
Style: HOOK,Noto Sans CJK KR,34,&H00FFFFFF,&H00FFFFFF,&H0010151A,&H80000000,-1,0,0,0,100,100,0,0,1,2.5,0.4,9,34,50,44,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    lines = [top]
    def entry(layer,start,end,style,text,extra=""):
        if end <= start: return
        lines.append(f"Dialogue: {layer},{ass_time(start)},{ass_time(end)},{style},,0,0,0,,{extra}{text}\n")
    # The story starts with a real interview exchange, not a generic orange card.
    entry(1, .10, 3.90, "HOOK", "이름은 낯설어도\\N얼굴은 익숙할 수 있습니다", r"{\fad(130,250)}")
    entry(1, 4.20, 8.80, "HOOK", "아카데미 남우조연상 후보 2회", r"{\fad(120,270)}")
    entry(1, 9.00, 12.80, "HOOK", "존 말코비치", r"{\fad(120,270)}")
    for s, heading in chapters:
        entry(1, s, s+3.8, "CHAPTER", heading, r"{\fad(130,340)}")
    for s, text in title_cards:
        entry(1, s, s+3.9, "SOURCE", text, r"{\fad(100,280)}")
    for c in cues:
        ko = printable_wrap(c["ko"], 39)
        en = printable_wrap(c["en"], 92)
        ko_lines = ko.count(r"\N")+1
        en_lines = en.count(r"\N")+1
        # Keep Korean above the smaller English track. The Korean size never
        # drops merely because an ASR phrase is long.
        margin = 28 + en_lines*27 + 18
        if ko_lines >= 4:
            raise ValueError(f"Cue {c['source_cue']} too long for mobile: {c['ko']}")
        entry(0,c["start"],c["end"],"KO",ko,rf"{{\an2\pos(480,{540-margin})}}")
        entry(0,c["start"],c["end"],"EN",en)
    (OUT / "MALKOVICH_V2_KO_EN.ass").write_text("".join(lines),encoding="utf-8")


def main():
    OUT.mkdir(exist_ok=True)
    SLICES_DIR.mkdir(exist_ok=True)
    for row in OLD_CUTS:
        if not row["file"].is_file():
            raise FileNotFoundError(row["file"])
    pieces, cues, edl = [], [], []
    chapters, title_cards = [], []
    cursor = 0.0
    for order,(ident,first_idx,last_idx,heading,card,picture_global) in enumerate(SEQUENCE,1):
        group = ORIGINAL[first_idx:last_idx+1]
        begin,end = float(group[0]["start"]),float(group[-1]["end"])
        audio = original_at(begin+.02)
        assert end <= audio["end"]+.15, (ident,begin,end,audio)
        picture = original_at((picture_global if picture_global is not None else begin)+.02)
        picture_clock = picture_global if picture_global is not None else begin
        duration = end-begin
        assert picture_clock+duration <= picture["end"]+.15, (ident, picture_clock, duration)
        for idx in range(first_idx,last_idx+1):
            if idx not in KOREAN:
                raise ValueError(f"Machine Korean not reviewed for selected cue {idx}")
        target=SLICES_DIR/f"{order:02d}_{ident}.mp4"
        if heading: chapters.append((cursor,heading))
        if card: title_cards.append((cursor + (4.0 if heading else 0.0),card))
        # Decode original picture and natural-speed original speech separately,
        # enabling precisely timed film cutaways without altering voice speed.
        run(["ffmpeg","-nostdin","-hide_banner","-loglevel","error","-y",
             "-ss",f"{picture_clock-picture['start']:.6f}","-t",f"{duration:.6f}","-i",str(picture['file']),
             "-ss",f"{begin-audio['start']:.6f}","-t",f"{duration:.6f}","-i",str(audio['file']),
             "-filter_complex","[0:v]fps=24,scale=960:540:flags=lanczos,setsar=1,format=yuv420p[v];[1:a]aresample=async=1:first_pts=0[a]",
             "-map","[v]","-map","[a]","-c:v","libx264","-preset","veryfast","-crf","24",
             "-pix_fmt","yuv420p","-c:a","aac","-b:a","96k","-ar","44100","-ac","2",
             "-movflags","+faststart",str(target)])
        real_duration=float(subprocess.check_output(["ffprobe","-v","error","-show_entries","format=duration","-of","csv=p=0",str(target)],text=True).strip())
        assert abs(real_duration-duration) < .16,(ident,real_duration,duration)
        for idx in range(first_idx,last_idx+1):
            old = ORIGINAL[idx]
            st=max(0.0,float(old["start"])-begin)+cursor
            et=min(real_duration,float(old["end"])-begin)+cursor
            if et <= st+.1:continue
            cues.append({"start":st,"end":et,"source_cue":idx,"en":ENGLISH.get(idx,old["en"]),"ko":KOREAN[idx]})
        edl.append({"id":ident,"order":order,"topic":heading or card,"audio_source":audio["publisher_source"],
                    "publisher_url":audio["publisher_url"],"publisher_original_in_seconds":round(audio["original_in"]+(begin-audio["start"]),3),
                    "publisher_original_out_seconds":round(audio["original_in"]+(end-audio["start"]),3),
                    "picture_source":picture["publisher_source"],"picture_original_in_seconds":round(picture["original_in"]+(picture_clock-picture["start"]),3),
                    "picture_original_out_seconds":round(picture["original_in"]+(picture_clock-picture["start"])+duration,3),
                    "final_in_seconds":round(cursor,3),"final_out_seconds":round(cursor+real_duration,3),
                    "exact_cut":target.relative_to(OUT).as_posix(),"rights":audio["rights"]})
        pieces.append(target)
        cursor+=real_duration
        print(f"CUT {order:02d} {ident} {real_duration:.2f}s -> {cursor:.2f}s",flush=True)
    assert len({c["source_cue"] for c in cues}) == len(cues)
    ass_document(cues,chapters,title_cards)
    (OUT / "CAPTION_EVENTS_V2.json").write_text(json.dumps(cues,ensure_ascii=False,indent=2),encoding="utf-8")
    (OUT / "EDIT_DECISIONS_V2.json").write_text(json.dumps(edl,ensure_ascii=False,indent=2),encoding="utf-8")
    for lang in ("ko","en"):
        subs=[f"{i}\n{srt_time(c['start'])} --> {srt_time(c['end'])}\n{c[lang]}\n" for i,c in enumerate(cues,1)]
        (OUT / f"MALKOVICH_V2_{lang.upper()}.srt").write_text("\n".join(subs),encoding="utf-8")
    with (OUT / "EDIT_DECISIONS_V2.csv").open("w",encoding="utf-8-sig",newline="") as fh:
        writer=csv.DictWriter(fh,fieldnames=list(edl[0].keys()))
        writer.writeheader();writer.writerows(edl)
    (OUT / "concat_v2.txt").write_text("".join(f"file '{f.relative_to(OUT).as_posix()}'\n" for f in pieces),encoding="utf-8")
    rough=OUT / "MALKOVICH_V2_clean_rough.mp4"
    run(["ffmpeg","-nostdin","-hide_banner","-loglevel","error","-y","-f","concat","-safe","0",
         "-i",str(OUT/"concat_v2.txt"),"-c","copy","-movflags","+faststart",str(rough)])
    final=OUT / "MALKOVICH_V2_KO_EN.mp4"
    run(["ffmpeg","-nostdin","-hide_banner","-loglevel","error","-y","-i",str(rough),
         "-vf",f"ass={OUT/'MALKOVICH_V2_KO_EN.ass'}",
         "-c:v","libx264","-profile:v","baseline","-level","3.1","-preset","veryfast",
         "-b:v","880k","-maxrate","1250k","-bufsize","2500k","-pix_fmt","yuv420p",
         "-c:a","aac","-b:a","96k","-ar","44100","-ac","2","-movflags","+faststart",str(final)])
    (OUT / "README.txt").write_text(
        "JOHN MALKOVICH / KOREAN-FIRST V2 EDIT, INTERNAL REVIEW\n\n"
        "Purpose: give Korean viewers context before the career/acting interview.\n"
        "Beginning: genuine CBS exchange over real film excerpts; six topical chapters.\n"
        "Korean primary captions enlarged to 43 px, English secondary 21 px at 960x540.\n"
        "Speech remains at native playback speed. The picture-only cutaways are declared in EDL.\n"
        "Korean captions have been editorially retranslated, but not independently proof-listened.\n"
        "The movie/dialogue clips are original copyrighted publisher footage.\n"
        "GQ, CBS and PBS permission for public distribution is NOT verified.\n"
        "2012 stage footage: Gary Sfez/Wikimedia Commons, CC BY-SA 3.0.\n"
        "Oscar acting nominations: Academy, 1985 Places in the Heart; 1994 In the Line of Fire.\n"
        "Steppenwolf ensemble: official theatre profile, 1975-2020.\n",
        encoding="utf-8")
    shutil.copy2(Path(__file__),OUT/"malkovich_editorial_v2.py")
    bundle=OUT/"MALKOVICH_V2_EXACT_USED_SOURCE_CUTS.zip"
    with zipfile.ZipFile(bundle,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=1) as z:
        for item in OUT.rglob("*"):
            if item.is_file() and item not in (final,rough,bundle):
                z.write(item,item.relative_to(OUT))
    print(f"FINAL {final} {cursor:.2f}s {final.stat().st_size} bytes; {len(cues)} cues",flush=True)
    print(f"SOURCE BUNDLE {bundle} {bundle.stat().st_size} bytes",flush=True)


if __name__=="__main__":
    main()
