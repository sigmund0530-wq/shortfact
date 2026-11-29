#!/usr/bin/env python3
"""Rebuild the Malkovich internal-review edit from recovered publisher excerpts.

This makes an iOS-compatible H.264/AAC MP4, bilingual burned-in captions,
the exact clean cut package, and a source-clocked edit decision list.
"""
from __future__ import annotations

import csv
import json
import re
import shutil
import subprocess
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "mobile_final"
CUTS = OUT / "used_clips"
TRANS = ROOT / "asr"
GQ = "https://www.gq.com/video/watch/iconic-characters-john-malkovich-breaks-down-his-most-iconic-characters"
CBS = "https://www.cbsnews.com/video/john-malkovich-60-minutes-video-2026-11-15/"
PBS = "https://www.pbs.org/video/chicago-tonight-january-31-2013-web-extra-john-malkovich-john-callaway/"
FR = "https://commons.wikimedia.org/wiki/File:John_Malkovich_-_Les_Liaisons_dangereuses.webm"
MEDIA = {
  "GQ_Being_John_Malkovich": ("gq_six/GQ_Being_John_Malkovich_review.mp4",19,GQ,"GQ / copyrighted, permission unverified"),
  "GQ_Dangerous_Liaisons": ("gq_six/GQ_Dangerous_Liaisons_review.mp4",1175,GQ,"GQ / copyrighted, permission unverified"),
  "GQ_Con_Air": ("gq_six/GQ_Con_Air_review.mp4",472,GQ,"GQ / copyrighted, permission unverified"),
  "GQ_Shadow_of_Vampire": ("gq_six/GQ_Shadow_of_Vampire_review.mp4",1741,GQ,"GQ / copyrighted, permission unverified"),
  "GQ_Burn_After_Reading": ("gq_six/GQ_Burn_After_Reading_review.mp4",1526,GQ,"GQ / copyrighted, permission unverified"),
  "GQ_The_New_Look": ("gq_six/GQ_The_New_Look_review.mp4",2010,GQ,"GQ / copyrighted, permission unverified"),
  "CBS_2026": ("cbs/CBS_2026_review.mp4",640,CBS,"CBS / copyrighted, permission unverified"),
  "PBS_1987": ("pbs/PBS_1987_review.mp4",0,PBS,"PBS / copyrighted, permission unverified"),
  "FR_2012": ("french/originals/Malkovich_2012_Les_Liaisons_dangereuses.webm",0,FR,"Gary Sfez / CC BY-SA 3.0 attribution and share-alike"),
}

# Exact clip choices have been snapped to natural pauses/sentence boundaries.
PLAN = [
  ("GQ_Being_John_Malkovich", 0,82.14,"BEING JOHN MALKOVICH / 1999"),
  ("PBS_1987",97.57,109.9,"EARLY YEARS / 1987 ARCHIVE"),
  ("GQ_Dangerous_Liaisons",0,104.32,"DANGEROUS LIAISONS / 1988"),
  ("FR_2012",40,79,"BACK TO THE STAGE / 2012"),
  ("GQ_Con_Air",0,149.52,"CON AIR / 1997"),
  ("GQ_Shadow_of_Vampire",0,101.55,"SHADOW OF THE VAMPIRE / 2000"),
  ("GQ_Burn_After_Reading",0,108.76,"BURN AFTER READING / 2008"),
  ("GQ_The_New_Look",0,98.76,"THE NEW LOOK / 2024"),
  ("CBS_2026",21.2,44.56,"COMPLEX CHARACTERS / 2026"),
  ("CBS_2026",59.52,83.48,"GOOD WRITING / 2026"),
  ("GQ_Being_John_Malkovich",82.14,143.14,"WHO IS JOHN MALKOVICH?"),
  ("CBS_2026",127.76,153.8,"THERE IS NO METHOD"),
]

# English recognition and automated Korean translation were source-based.
# Repair several high-impact names, obvious errors and the closing exchange.
FIX = {
 ("GQ_Being_John_Malkovich",13.72):("I played John Horatio Malkovich, which is not my name. Horatio isn't. Gavin is my name.","존 호레이쇼 말코비치를 연기했죠. 호레이쇼는 제 이름이 아니에요. 개빈이 제 이름이죠."),
 ("GQ_Being_John_Malkovich",22.62):("What I remember about Being John Malkovich: I was out in L.A. shooting a movie, and I called","《존 말코비치 되기》를 떠올리면, LA에서 영화를 찍다가 전화를 걸었던 게 기억나요."),
 ("GQ_Being_John_Malkovich",31.02):("my producing partner and old friend, Russ Smith, because I was flying back to Europe","당시 제작 파트너이자 오랜 친구인 러스 스미스에게요. 유럽으로 돌아갈 예정이었거든요."),
 ("GQ_Being_John_Malkovich",37.30):("that night when the shoot was finished in the afternoon.","오후에 촬영이 끝나면 그날 밤 비행기를 타야 했죠."),
 ("GQ_Dangerous_Liaisons",8.75):("Cécile de Volanges was played by Uma Thurman. Swoosie Kurtz played her mother.","우마 서먼이 세실 드 볼랑주를, 스우지 커츠가 그녀의 어머니를 연기했죠."),
 ("GQ_Dangerous_Liaisons",39.75):("This is a play based on the French novel by Choderlos de Laclos,","쇼데를로 드 라클로의 프랑스 소설을 바탕으로 만든 작품이에요."),
 ("GQ_Dangerous_Liaisons",54.25):("Laclos was a French artillery officer who wanted to write a novel that would shock the world and outlive him. He did.","라클로는 자신보다 오래 남을, 세상을 놀라게 할 소설을 쓰려 했던 프랑스군 포병 장교였고 결국 해냈죠."),
 ("GQ_Con_Air",4.38):("His name is Cyrus Grissom, a.k.a. Cyrus the Virus. Thirty-nine years old.","그의 이름은 사이러스 그리섬. 별명은 '사이러스 더 바이러스'. 서른아홉 살."),
 ("GQ_Con_Air",10.24):("Twenty-five of them spent in our institutions.","그중 25년을 교도소에서 보냈죠."),
 ("GQ_Con_Air",12.66):("But he bettered himself inside. Earned two degrees, including his juris doctor.","수감 중 학위를 두 개 땄어요. 법학 학위까지요."),
 ("GQ_Con_Air",16.6):("He also killed eleven fellow inmates, incited three riots, and escaped twice.","동료 수감자 11명을 죽이고 폭동 세 번을 일으켰으며 두 번 탈옥했죠."),
 ("GQ_Con_Air",51.56):("I took the script and flung it about fifteen meters across the kitchen.","대본을 집어 들어 부엌 저편으로 15미터쯤 던져버렸어요."),
 ("GQ_Con_Air",136.52):("I knew John Cusack.","존 쿠삭은 알고 있었죠."),
 ("GQ_Burn_After_Reading",1.2):("Burn After Reading. Osborne Cox.","《번 애프터 리딩》, 오스본 콕스."),
 ("GQ_Burn_After_Reading",28.2):("Of course, I've always liked the Coen brothers.","저는 늘 코언 형제를 좋아했어요."),
 ("GQ_The_New_Look",1.07):("The New Look. Lucien Lelong.","《더 뉴 룩》, 루시앙 를롱."),
 ("CBS_2026",127.76):("Do you even know what you do?","본인은 어떻게 연기하는지 알고 있나요?"),
 ("CBS_2026",132.88):("I have an awareness, but I can't tell you","어렴풋이 느끼기는 하지만 설명할 수는 없어요."),
 ("CBS_2026",136.28):("where it comes from.","그게 어디에서 오는지 말이죠."),
 ("CBS_2026",138.20):("because I never think about it.","그런 걸 생각해 본 적이 없거든요."),
 ("CBS_2026",140.8):("Like, you wouldn't be able to teach","그러니까 남에게 가르칠 순 없겠네요."),
 ("CBS_2026",142.36):("the John Malkovich method.","이른바 '존 말코비치 연기법'을요."),
 ("CBS_2026",144.0):("No, there's no such thing.","아뇨. 그런 건 없어요."),
 ("CBS_2026",145.92):("I certainly wouldn't recommend studying it.","그걸 연구하는 것도 추천하지 않아요."),
 ("CBS_2026",150.88):("You're just being John Malkovich.","그냥 존 말코비치로 존재하는 거군요."),
 ("CBS_2026",152.96):("Yeah.","그렇죠."),
}

FR_2012 = [
 (40.18,42.34,"I'd always thought of staging it.","그리고 늘 이 작품을 연출하고 싶다고 생각했어요."),
 (44.29,49.97,"Maybe not exactly the way we're doing it now.","지금과 정확히 같은 방식은 아니었겠지만요."),
 (50.75,56.77,"At first, we had some other ideas for the staging.","처음에는 무대 연출에 관해 다른 생각들도 있었거든요."),
 (58.47,61.99,"But I'm glad we didn't do that.","하지만 결국 그렇게 하지 않아서 정말 다행이에요."),
 (61.99,72.34,"At first, it was completely different.","원래 구상은 지금의 공연과 완전히 달랐거든요."),
 (72.58,73.06,"Completely.","완전히요."),
 (77.01,77.71,"Much heavier.","훨씬 무거웠죠."),
]

def run(cmd):
  print("+",cmd[0]," ".join(cmd[1:7]),"...",flush=True)
  subprocess.run(cmd,check=True)

def dur(path):
  return float(subprocess.check_output(["ffprobe","-v","error","-show_entries","format=duration","-of","csv=p=0",str(path)],text=True).strip())

def ts(seconds,ass=False):
  if ass:
    cent=int(round(seconds*100));h,r=divmod(cent,360000);m,r=divmod(r,6000);s,c=divmod(r,100)
    return f"{h}:{m:02d}:{s:02d}.{c:02d}"
  ms=int(round(seconds*1000));h,r=divmod(ms,3600000);m,r=divmod(r,60000);s,k=divmod(r,1000)
  return f"{h:02d}:{m:02d}:{s:02d},{k:03d}"

def wrap(value,width):
  lines=[];current=""
  for w in value.split():
    if current and len(current)+len(w)+1>width:
      lines.append(current);current=""
    current=(current+" "+w).strip()
  if current:lines.append(current)
  return "\\N".join(lines).replace("{","\\{").replace("}","\\}")

def write_subtitles(events,chapters):
  header="""[Script Info]
Title: John Malkovich — NO METHOD / bilingual editorial draft
ScriptType: v4.00+
PlayResX: 960
PlayResY: 540
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: KO,Noto Sans CJK KR,27,&H00FFFFFF,&H00FFFFFF,&H00101015,&H70000000,-1,0,0,0,100,100,0,0,1,2.2,0.5,2,45,45,72,1
Style: EN,DejaVu Sans,17,&H00E0E0E4,&H00E0E0E4,&H00101015,&H70000000,0,0,0,0,100,100,0,0,1,1.4,0.3,2,60,60,20,1
Style: CHAPTER,Noto Sans CJK KR,22,&H00F9DE99,&H00F9DE99,&H00121619,&H70000000,-1,0,0,0,100,100,0,0,1,2,0.4,7,42,42,42,1
Style: HOOK,Noto Sans CJK KR,36,&H00FFFFFF,&H00FFFFFF,&H00121619,&H70000000,-1,0,0,0,100,100,0,0,1,2.5,0.6,7,42,42,75,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
  lines=[header]
  for n,(s,e,label) in enumerate(chapters):
    if n==0: label="JOHN MALKOVICH\\NNO METHOD"
    style="HOOK" if n==0 else "CHAPTER"
    lines.append(f"Dialogue: 1,{ts(s,1)},{ts(min(e,s+(5.4 if n==0 else 3.8)),1)},{style},,0,0,0,,{{\\fad(170,350)}}{label}\n")
  for c in events:
    st,en=ts(c['start'],1),ts(c['end'],1)
    ko,en_text=wrap(c['ko'],25),wrap(c['en'],53)
    n_en=en_text.count('\\N')+1
    n_ko=ko.count('\\N')+1
    high=c['source']=="GQ_Dangerous_Liaisons" and 39<=c['source_start']<54.25
    prefix_ko="{\\an8\\pos(480,58)}" if high else ""
    prefix_en="{\\an8\\pos(480,137)}" if high else ""
    size_ko="{\\fs22}" if n_ko>=3 else ""
    size_en="{\\fs15}" if n_en>=4 else ""
    margin=max(72,20+n_en*(18 if n_en>=4 else 23)+13)
    lines.append(f"Dialogue: 0,{st},{en},KO,,0,0,{margin},,{prefix_ko}{size_ko}{ko}\n")
    lines.append(f"Dialogue: 0,{st},{en},EN,,0,0,0,,{prefix_en}{size_en}{en_text}\n")
  (OUT/'MALKOVICH_bilingual.ass').write_text(''.join(lines),encoding='utf-8')
  for lang in ('en','ko'):
    body=[]
    for i,c in enumerate(events,1):
      body.append(f"{i}\n{ts(c['start'])} --> {ts(c['end'])}\n{c[lang]}\n")
    (OUT/f'MALKOVICH_{lang.upper()}_draft.srt').write_text('\n'.join(body),encoding='utf-8')

def main():
  OUT.mkdir(exist_ok=True); CUTS.mkdir(exist_ok=True)
  events=[];chapters=[];edl=[];paths=[];cursor=0.0
  for n,(key,first,last,label) in enumerate(PLAN,1):
    relative,offset,url,rights=MEDIA[key]
    src=ROOT/relative
    if not src.is_file():raise FileNotFoundError(src)
    target=CUTS/f'{n:02d}_{key}.mp4'
    if not target.exists():
      # All source speech remains at 1.0x; Apple-friendly H.264 Main + AAC LC.
      run(['ffmpeg','-nostdin','-hide_banner','-loglevel','error','-y','-ss',str(first),'-i',str(src),'-t',str(last-first),'-vf','scale=960:540:flags=lanczos,setsar=1,fps=24,format=yuv420p','-af','aresample=async=1:first_pts=0,loudnorm=I=-18:TP=-2:LRA=11','-c:v','libx264','-profile:v','main','-level','3.1','-preset','veryfast','-crf','24','-c:a','aac','-b:a','96k','-ar','44100','-ac','2','-movflags','+faststart',str(target)])
    length=dur(target)
    chapters.append((cursor,cursor+length,label))
    paths.append(target)
    edl.append({'order':n,'subject':label,'publisher_source':key,'publisher_url':url,'original_in':ts(offset+first).replace(',','.'),'original_out':ts(offset+last).replace(',','.'),'final_in':ts(cursor).replace(',','.'),'final_out':ts(cursor+length).replace(',','.'),'clean_clip':target.relative_to(OUT).as_posix(),'rights':rights})
    if key=='FR_2012':
      subs=[{'start':a,'end':b,'text':en,'ko_auto':ko} for a,b,en,ko in FR_2012]
    else:
      subs=json.loads((TRANS/f'{key}_review.bilingual.json').read_text(encoding='utf-8'))
    for s in subs:
      a,b=float(s['start']),float(s['end'])
      if b<=first or a>=last:continue
      start,end=cursor+max(0,a-first),cursor+min(length,b-first)
      if end-start<0.15:continue
      en,ko=s['text'].strip(),(s.get('ko_auto') or '').strip()
      if not ko:raise RuntimeError(f'Missing Korean draft at {key} {a}')
      if (key,round(a,2)) in FIX:en,ko=FIX[(key,round(a,2))]
      events.append({'start':start,'end':end,'en':en,'ko':ko,'source':key,'source_start':a})
    cursor+=length
  with (OUT/'USED_SOURCE_CUTS.csv').open('w',encoding='utf-8-sig',newline='') as fh:
    w=csv.DictWriter(fh,fieldnames=edl[0].keys());w.writeheader();w.writerows(edl)
  (OUT/'EDIT_TIMELINE.json').write_text(json.dumps(edl,ensure_ascii=False,indent=2),encoding='utf-8')
  (OUT/'CAPTION_EVENTS.json').write_text(json.dumps(events,ensure_ascii=False,indent=2),encoding='utf-8')
  write_subtitles(events,chapters)
  # Relative paths keep this EDL portable after extraction.
  (OUT/'concat.txt').write_text(''.join(f"file '{p.relative_to(OUT).as_posix()}'\n" for p in paths),encoding='utf-8')
  rough=OUT/'MALKOVICH_clean_rough.mp4'
  run(['ffmpeg','-nostdin','-hide_banner','-loglevel','error','-y','-f','concat','-safe','0','-i',str(OUT/'concat.txt'),'-c','copy','-movflags','+faststart',str(rough)])
  final=OUT/'MALKOVICH_iPhone_KR_EN_13m51.mp4'
  run(['ffmpeg','-nostdin','-hide_banner','-loglevel','error','-y','-i',str(rough),'-vf',f'ass={OUT/"MALKOVICH_bilingual.ass"}','-c:v','libx264','-profile:v','baseline','-level','3.1','-preset','veryfast','-b:v','650k','-maxrate','800k','-bufsize','1600k','-pix_fmt','yuv420p','-c:a','aac','-b:a','96k','-ar','44100','-ac','2','-movflags','+faststart',str(final)])
  notes=("JOHN MALKOVICH — NO METHOD / INTERNAL REVIEW\n\n"
  "Reassemble clean used segments: ffmpeg -f concat -safe 0 -i concat.txt -c copy rough.mp4\n"
  "Burn captions: ffmpeg -i rough.mp4 -vf ass=MALKOVICH_bilingual.ass -c:v libx264 -c:a copy review.mp4\n\n"
  "GQ, CBS and PBS copyrights are not cleared for public redistribution.\n"
  "2012 footage: Gary Sfez / Wikimedia Commons, CC BY-SA 3.0.\n"
  "Korean captions are machine-assisted drafts; full listening/translation QC not completed.\n"
  "Original video URLs, exact source time and final time are in USED_SOURCE_CUTS.csv.\n")
  (OUT/'README_RIGHTS.txt').write_text(notes,encoding='utf-8')
  shutil.copy2(Path(__file__),OUT/'rebuild_mobile.py')
  bundle=OUT/'MALKOVICH_EXACT_USED_SOURCE_CUTS.zip'
  with zipfile.ZipFile(bundle,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=1) as z:
    for f in OUT.rglob('*'):
      if f.is_file() and f not in (final,rough,bundle):z.write(f,f.relative_to(OUT))
  print(f'FINAL {final} {dur(final):.2f}s {final.stat().st_size} bytes',flush=True)
  print(f'CUTS {bundle} {bundle.stat().st_size} bytes; {len(events)} bilingual subtitle cues',flush=True)

if __name__=='__main__':main()
