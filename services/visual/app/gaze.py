"""MediaPipe iris-position proxy; requires camera calibration for gaze accuracy."""
import os,cv2,numpy as np,mediapipe as mp,tempfile
from pathlib import Path
DEFAULT_MODEL = Path(__file__).resolve().parents[3] / "models" / "face" / "face_landmarker.task"
MODEL = os.getenv("FACE_LANDMARKER_PATH", str(DEFAULT_MODEL))

def gaze_analysis(data:bytes):
    if not Path(MODEL).exists():raise FileNotFoundError("Download face_landmarker.task first; see README")
    with tempfile.TemporaryDirectory() as tmp:
        video_path = Path(tmp) / "recording.mp4"
        video_path.write_bytes(data)
        cap = cv2.VideoCapture(str(video_path))
        try:
            if not cap.isOpened():
                raise ValueError("Video cannot be decoded")
            opts=mp.tasks.vision.FaceLandmarkerOptions(base_options=mp.tasks.BaseOptions(model_asset_path=MODEL),running_mode=mp.tasks.vision.RunningMode.VIDEO,num_faces=1)
            fps=cap.get(cv2.CAP_PROP_FPS) or 25
            i=0;valid=0;total=0;inside=0;displacements=[]
            with mp.tasks.vision.FaceLandmarker.create_from_options(opts) as landmarker:
                while True:
                    ok,frame=cap.read()
                    if not ok:break
                    total+=1
                    rgb=cv2.cvtColor(frame,cv2.COLOR_BGR2RGB)
                    timestamp=int(i/max(fps,1)*1000)
                    result=landmarker.detect_for_video(mp.Image(image_format=mp.ImageFormat.SRGB,data=rgb),timestamp)
                    if result.face_landmarks:
                        valid+=1
                        l=result.face_landmarks[0]
                        def ratio(iris,edge1,edge2):
                            # horizontal iris displacement relative to eye corners
                            x=l[iris].x; a=l[edge1].x;b=l[edge2].x
                            return (x-min(a,b))/max(abs(a-b),1e-6)
                        # Iris centers 468/473, inner/outer eye corners
                        left=ratio(468,33,133);right=ratio(473,362,263)
                        displacement=(abs(left-.5)+abs(right-.5))/2
                        displacements.append(displacement)
                        if displacement<.17:inside+=1
                    i+=1
        finally:
            cap.release()
    if not valid:return {"eye_contact_ratio":None,"gaze_stability":None,"frames_analyzed":total,"valid_face_frames":0,"method":"uncalibrated webcam iris proxy","warning":"No face landmarks detected"}
    std=float(np.std(displacements))
    return {"eye_contact_ratio":round(inside/valid,4),"gaze_stability":round(float(np.clip(1-std/.20,0,1)),4),"frames_analyzed":total,"valid_face_frames":valid,"method":"uncalibrated MediaPipe iris-position proxy","warning":"Not an eye tracker; camera/head pose and culture affect gaze. Do not equate gaze with confidence."}
