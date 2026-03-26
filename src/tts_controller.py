import wave, threading, queue, subprocess, time
from piper import PiperVoice

pathModell = "/home/Temo/Documents/BlindeProsjekt/src/no_NO-talesyntese-medium.onnx"

COOLDOWN_SEC = 5

sist_sagt = None
sist_sagt_tid = None
voice = None
maxQueue = queue.Queue(maxsize=1)

def init_piper() -> None:
    global voice 
    voice = PiperVoice.load(pathModell)


