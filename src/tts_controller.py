import wave, piper, threading, queue, subprocess, time

pathModell = "/home/Temo/Documents/BlindeProsjekt/src/no_NO-talesyntese-medium.onnx"

COOLDOWN_SEC = 5

sist_sagt = None
sist_sagt_tid = None

maxQueue = queue.Queue(maxsize=1)

