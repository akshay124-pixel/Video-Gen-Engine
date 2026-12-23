"""Download the local models: YuNet face detector and the Faster Whisper small speech model.

--if-missing keeps an already installed Whisper model instead of downloading the small one.
"""
import hashlib,os,sys,urllib.request
from pathlib import Path
os.environ['HF_HUB_DISABLE_TELEMETRY']='1'
MODELS=Path(__file__).resolve().parent/'models'
FACE=MODELS/'face_detection_yunet_2023mar.onnx'
FACE_URL='https://github.com/opencv/opencv_zoo/raw/main/models/face_detection_yunet/face_detection_yunet_2023mar.onnx'
FACE_SHA='8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4'

def face():
    if FACE.is_file() and hashlib.sha256(FACE.read_bytes()).hexdigest()==FACE_SHA:return print('Face model ready')
    MODELS.mkdir(exist_ok=True)
    with urllib.request.urlopen(FACE_URL,timeout=60) as r:data=r.read()
    if hashlib.sha256(data).hexdigest()!=FACE_SHA:raise SystemExit('Face model checksum mismatch, nothing was saved')
    FACE.write_bytes(data)
    print('Downloaded',FACE)

def speech():
    if '--if-missing' in sys.argv:
        import engine
        if engine.model_path():return print('Speech model ready:',engine.model_path())
    from huggingface_hub import snapshot_download
    target=MODELS/'small'
    print('Downloading the speech model (about 480 MB)...',flush=True)
    snapshot_download('Systran/faster-whisper-small',local_dir=str(target),allow_patterns=['config.json','model.bin','tokenizer.json','vocabulary.*','preprocessor_config.json','README.md'])
    print('Downloaded to',target)

if __name__=='__main__':
    face()
    speech()
