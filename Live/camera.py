"""Private capture worker. Only derived motion values go over the stdout pipe."""
import argparse,json,os,sys,time,select
from contextlib import ExitStack
from tracking import Solver,torso_pose,HERE
import numpy as np
import cv2
import mediapipe as mp
V=mp.tasks.vision
FRAME_WIDTH=640
FACE_INTERVAL=1/24
SHOULDER_INTERVAL=1/6

def say(**message):
    print(json.dumps(message,allow_nan=False),flush=True)

def run(args):
    cv2.setNumThreads(1)
    with ExitStack() as stack:
        def model(name):
            return mp.tasks.BaseOptions(model_asset_path=str(HERE/'models'/(name+'.task')),delegate=mp.tasks.BaseOptions.Delegate.CPU)
        face=stack.enter_context(V.FaceLandmarker.create_from_options(V.FaceLandmarkerOptions(
            base_options=model('face_landmarker'),running_mode=V.RunningMode.VIDEO,
            num_faces=1,output_face_blendshapes=True)))
        pose=stack.enter_context(V.PoseLandmarker.create_from_options(V.PoseLandmarkerOptions(
            base_options=model('pose_landmarker_lite'),running_mode=V.RunningMode.VIDEO,num_poses=1)))
        solver=Solver(fov=args.fov,n=4 if args.test else 18)
        if args.test:
            from matplotlib import get_data_path
            frame=cv2.imread(str(get_data_path())+'/sample_data/grace_hopper.jpg')
            assert frame is not None
        else:
            cap=cv2.VideoCapture(args.device,cv2.CAP_AVFOUNDATION)
            stack.callback(cap.release)
            if not cap.isOpened():
                say(state='camera_error')
                return
            cap.set(cv2.CAP_PROP_FRAME_WIDTH,FRAME_WIDTH)
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT,360)
        last=-1
        next_face=0.
        next_shoulders=0.
        shoulders=None
        count=0
        success=False
        while True:
            if args.test:
                if count>=14:
                    assert success,'face landmark detection failed'
                    break
                time.sleep(.035)
            else:
                if select.select([sys.stdin],[],[],0)[0]:
                    cmd=sys.stdin.readline().strip()
                    if cmd=='reset':solver.reset()
                    else:break
                ok,frame=cap.read()
                if not ok:
                    say(state='camera_error')
                    break
            now=time.monotonic()
            if not args.test and now+0.002 < next_face:
                continue
            next_face=max(now,next_face+FACE_INTERVAL)
            ts=max(int(now*1000),last+1)
            last=ts
            img=frame
            if frame.shape[1]>FRAME_WIDTH:
                img=cv2.resize(frame,(FRAME_WIDTH,round(FRAME_WIDTH*frame.shape[0]/frame.shape[1])),interpolation=cv2.INTER_AREA)
            h,w=img.shape[:2]
            image=mp.Image(image_format=mp.ImageFormat.SRGB,data=cv2.cvtColor(img,cv2.COLOR_BGR2RGB))
            if now>=next_shoulders:
                shoulders=torso_pose(pose.detect_for_video(image,ts),w,h)
                next_shoulders=now+SHOULDER_INTERVAL
            count+=1
            result=face.detect_for_video(image,ts)
            if not result.face_landmarks:
                say(state='lost')
                continue
            scores={b.category_name:b.score for b in result.face_blendshapes[0]}
            landmarks=np.array([[p.x*w,p.y*h] for p in result.face_landmarks[0]])
            res=solver.step(landmarks,w,h,scores,shoulders,now)
            if res is None:
                say(state='calibrate' if solver.ref is None else 'lost',n=len(solver.samples))
            else:
                data,err=res
                success=True
                say(state='live',body=shoulders is not None,data=data,error=round(err,4))
if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--test',action='store_true')
    ap.add_argument('--device',type=int,default=0)
    ap.add_argument('--fov',type=float,default=65.)
    try:run(ap.parse_args())
    except BrokenPipeError:os._exit(0)
