"""Disposable CI emulator only. Exercise signed APK, synthetic reference and the opt-in model download queue."""
from pathlib import Path
import subprocess, time, re, xml.etree.ElementTree as ET
APP = "com.dotlab.studio.alpha106"

def run(*args):
    return subprocess.check_output(args, text=True, stderr=subprocess.STDOUT, timeout=65).strip()

def adb(*args):
    return run("adb", *args)

def sh(*args):
    return adb("shell", *args)

def ui():
    for _ in range(4):
        try:
            sh("uiautomator","dump","/sdcard/view.xml")
            return list(ET.fromstring(sh("cat","/sdcard/view.xml")).iter("node"))
        except (subprocess.CalledProcessError, ET.ParseError):
            time.sleep(1)
    raise RuntimeError("view hierarchy unavailable")

def describe(rows):
    return [(x.get("text") or x.get("content-desc") or x.get("resource-id"))[:64] for x in rows if x.get("text") or x.get("content-desc") or x.get("resource-id")][-28:]

def click(node):
    a,b,c,d=map(int,re.findall(r"\d+",node.get("bounds")))
    sh("input","tap",str((a+c)//2),str((b+d)//2))
    time.sleep(.9)

def button(name, scroll=False):
    for i in range(13 if scroll else 4):
        rows=ui()
        for node in rows:
            if name in [node.get("text"),node.get("content-desc")] and node.get("enabled")=="true":
                click(node)
                print("Pressed",name)
                return
        if scroll:
            sh("input","swipe","480","1620","480","670","390")
        time.sleep(.7)
    raise RuntimeError((name,describe(rows)))

def sample():
    for _ in range(5):
        rows=ui()
        for node in rows:
            if node.get("resource-id","").split("/")[-1] in ("icon_thumbnail","thumbnail","photopicker_item_thumbnail","picker_item","photo_grid_item") or re.fullmatch(r"0:0[56]",node.get("text","")):
                click(node)
                return
        for node in rows:
            if node.get("class","").endswith("ImageView") and node.get("content-desc") and "video" in node.get("content-desc").lower():
                click(node)
                return
        time.sleep(.7)
    raise RuntimeError(("video picker",describe(rows)))

def start():
    print(sh("am","start","-W","-n",APP+"/com.dotlab.studio.MainActivity"))
    time.sleep(1.7)

def capture(label):
    folder=Path("shots")
    folder.mkdir(exist_ok=True)
    (folder/(label+".png")).write_bytes(subprocess.check_output(["adb","exec-out","screencap","-p"],timeout=20))

def test():
    sh("input","keyevent","82")
    sh("wm","size","1080x2160")
    sh("wm","density","380")
    for key in ("window_animation_scale","transition_animation_scale","animator_duration_scale"):
        sh("settings","put","global",key,"0")
    print(adb("install","old/DotLab-v1.1.1.apk"))
    start()
    rows=ui()
    print("1.1.1 launch", describe(rows))
    assert any(n.get("package")==APP for n in rows)
    print(adb("install","-r","-g","current/DotLab-v1.1.2.apk"))
    print("Upgrade OK")
    adb("push","sample.mp4","/sdcard/Movies/sample.mp4")
    sh("am","broadcast","-a","android.intent.action.MEDIA_SCANNER_SCAN_FILE","-d","file:///sdcard/Movies/sample.mp4")
    start()
    capture("01-create")
    button("AI 도우미",True)
    capture("02-chat")
    button("작업 도구")
    button("Motion Recast")
    capture("03-motion")
    button("참조 영상 선택")
    sample()
    time.sleep(2)
    button("관절 추적 영상 MP4 저장",True)
    capture("04-tracking")
    sh("input","keyevent","KEYCODE_HOME")
    time.sleep(1)
    print("Returned home. Foreground service present:", "ClipService" in sh("dumpsys","activity","services",APP))
    for _ in range(100):
        try:
            files=sh("ls","/sdcard/Movies/DotLab/").splitlines()
        except subprocess.CalledProcessError:
            files=[]
        saved=[f for f in files if re.fullmatch(r"DotLab-Pose-\d+\.mp4",f)]
        if saved: break
        time.sleep(2)
    if not saved:
        print(sh("dumpsys","activity","services",APP)[-1000:])
        print(adb("logcat","-d","-s","DotLabJobs:I","MediaCodec:E","MediaMuxer:E")[-1600:])
    assert len(saved)==1,files
    adb("pull","/sdcard/Movies/DotLab/"+saved[0],"result.mp4")
    meta=run("ffprobe","-v","error","-select_streams","v:0","-show_entries","stream=codec_name,width,height,nb_frames,duration","-of","default=nw=1","result.mp4")
    print(meta)
    assert "codec_name=h264" in meta and "width=512" in meta
    assert abs(float(re.search("duration=([0-9.]+)",meta)[1])-6)<.25
    run("ffmpeg","-v","error","-xerror","-i","result.mp4","-f","null","-")
    print("PASS background MP4 playback")
    sh("am","force-stop",APP)
    start()
    exercise_downloads(False)
    sh("am","force-stop",APP)
    start()
    button("모델")
    capture("07-image-models")
    button("대화")
    rows=ui()
    assert any("대화 모델 파일 선택"==n.get("text") for n in rows),describe(rows)
    capture("08-chat-models")
    button("설정")
    capture("09-settings")
    button("저장공간")
    rows=ui()
    assert any("사진 분석" in (n.get("text") or "") and "636.3 MB" in (n.get("text") or "") for n in rows),describe(rows)
    print("PASS storage shows 636.3 MB after photo downloads")
    capture("10-disk")
    button("알림")
    rows=ui()
    assert any("백그라운드 작업과 알림"==n.get("text") for n in rows),describe(rows)
    capture("11-alerts")
    button("설정 닫기")
    button("그리기")
    button("모션")
    button("AI 영상")
    capture("12-video")
    print("PASS model tabs, settings tabs and motion shortcut")
    sh("am","force-stop",APP)
    sh("cmd","uimode","night","yes")
    sh("wm","density","450")
    start()
    capture("13-night")
    button("사진 분석")
    rows=ui()
    assert any(n.get("text")=="분석 모델" for n in rows),describe(rows)
    capture("14-vision")
    sh("am","force-stop",APP)
    start()
    button("보관함")
    capture("15-library")
    sh("am","force-stop",APP)
    start()
    button("AI 도우미")
    button("작업 도구")
    button("이미지 생성 설정")
    capture("16-prompts")
    sh("am","force-stop",APP)
    start()
    button("모델")
    button("스타일")
    button("사진 학습 · LoRA 관리")
    capture("17-styles")
    sh("am","force-stop",APP)
    start()
    button("모션")
    button("AI 영상")
    capture("18-night-video")
    print("PASS smaller screen, dark UI navigation")

def read_notifications():
    snapshot=sh("dumpsys","notification","--noredact")
    records=snapshot.split("NotificationRecord(")[1:]
    current=[s.split("  Ranking Config")[0][:5200] for s in records if APP in s[:160] and "dotlab.downloads" in s[:550]]
    return "\n".join(current)

def exercise_downloads(wan):
    expected={"561","562","563"} if wan else {"556","557"}
    button("모델",True)
    button("다운로드 관리",True)
    if not wan:
        button("사진 분석")
        capture("05-downloads")
    button("Wan 모델 3개 받기" if wan else "사진 분석 파일 2개 받기",True)
    rows=ui()
    assert any("모델 받기" in (n.get("text") or "") for n in rows),describe(rows)
    for r in rows:
        if r.get("resource-id")=="android:id/button1":
            click(r)
            break
    else:
        raise AssertionError(describe(rows))
    sh("input","keyevent","KEYCODE_HOME")
    history=set()
    live=progress=False
    for step in range(600 if wan else 220):
        info=sh("dumpsys","activity","services",APP)
        live |= "DownloadService" in info and "isForeground=true" in info
        notices=read_notifications()
        progress |= "dotlab.downloads.v1" in notices and ("android.progress" in notices or "다운로드" in notices)
        history.update(expected.intersection(re.findall(r"id=(5[56]\d)\b",notices)))
        if step%10==0 or history==expected:
            print("Background:",live,"progress:",progress,"result IDs:",sorted(history))
            for line in notices.splitlines():
                if "android.text=" in line: print(line.strip()[:120])
        if history==expected:break
        if not live and step>6:break
        time.sleep(1.5)
    if not (progress and live and history==expected):
        print("Service", info[:450])
        print("Notice summary", [row[:270] for row in sh("dumpsys","notification","--noredact").splitlines() if "dotlab.downloads" in row][:5])
    sh("am","force-stop",APP)
    start()
    button("모델",True)
    button("다운로드 관리",True)
    if not wan:
        button("사진 분석")
        capture("06-registration")
    required={"Wan 2.1 VACE 1.3B · Q4_0 등록 완료","UMT5-XXL · Q3_K_S 등록 완료","Wan 2.1 VAE 등록 완료"} if wan else {"SmolVLM 500M · Q8_0 등록 완료","SmolVLM · mmproj F16 등록 완료"}
    for i in range(15):
        rows=ui()
        required-=set(n.get("content-desc") for n in rows)
        if not required:break
        print("Download rows",describe(rows)[-14:])
        sh("input","swipe","480","1620","480","680","405")
        time.sleep(.6)
    assert not required,required
    assert progress and live and history==expected
    print("PASS", "Wan" if wan else "SmolVLM", len(expected), "background downloads, notifications and registration after relaunch")


try:
    test()
except Exception as error:
    if isinstance(error,subprocess.CalledProcessError): print(error.output[-500:])
    capture("failed")
    log=adb("logcat","-d","-s","AndroidRuntime:E","DEBUG:E")
    print(log[-2200:])
    raise
finally:
    subprocess.run(["adb","emu","kill"],timeout=20)
