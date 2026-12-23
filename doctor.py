import engine as e,sys,shutil
import fastapi,pydantic,uvicorn
def verify():
    for exe in ['ffmpeg','ffprobe']:
        if not shutil.which(exe):raise RuntimeError('Install FFmpeg 8+ full and add its bin folder to PATH')
        print(e.run([exe,'-version']).splitlines()[0])
    if ' ass ' not in e.run(['ffmpeg','-hide_banner','-filters']) or 'libx264' not in e.run(['ffmpeg','-hide_banner','-encoders']):raise RuntimeError('FFmpeg needs libass and libx264')
    if not (e.ROOT/'dist/index.html').exists():raise RuntimeError('Build dashboard with npm run build')
    print(e.run([e.WORKER,'-c',"import cv2,faster_whisper,onnxruntime;print('OpenCV',cv2.__version__,'Face classifier',hasattr(cv2,'CascadeClassifier'),'Whisper',faster_whisper.__version__)"]))
    print(e.hardware())
    if not e.model_path():raise RuntimeError('Run download-model.bat for local transcription')
    if not (e.ROOT/'models/face_detection_yunet_2023mar.onnx').is_file():print('WARNING: face model missing, presenter framing will be less accurate. Run download-model.bat')
    print('Studio ready')
if __name__=='__main__':verify()
