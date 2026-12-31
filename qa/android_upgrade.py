"""Disposable CI emulator only. Exercise the shipped APK and a silent synthetic test clip."""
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
    for i in range(7 if scroll else 4):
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

def test():
    sh("input","keyevent","82")
    sh("wm","size","1080x2160")
    sh("wm","density","380")
    for key in ("window_animation_scale","transition_animation_scale","animator_duration_scale"):
        sh("settings","put","global",key,"0")
    print(adb("install","old/DotLab-v1.0-beta1.1-rc3.apk"))
    start()
    rows=ui()
    print("RC3 launch", describe(rows))
    assert any(n.get("package")==APP for n in rows)
    print(adb("install","-r","-g","current/DotLab-v1.1.0.apk"))
    print("Upgrade OK")
    adb("push","sample.mp4","/sdcard/Movies/sample.mp4")
    sh("am","broadcast","-a","android.intent.action.MEDIA_SCANNER_SCAN_FILE","-d","file:///sdcard/Movies/sample.mp4")
    start()
    button("AI 도우미",True)
    button("작업 도구")
    button("Motion Recast")
    button("참조 영상 선택")
    sample()
    time.sleep(2)
    button("관절 추적 영상 MP4 저장",True)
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

try:
    test()
except Exception as error:
    if isinstance(error,subprocess.CalledProcessError): print(error.output[-500:])
    log=adb("logcat","-d","-s","AndroidRuntime:E","DEBUG:E")
    print(log[-2200:])
    raise
finally:
    subprocess.run(["adb","emu","kill"],timeout=20)
