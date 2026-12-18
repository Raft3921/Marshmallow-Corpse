"""One-camera relative pose solver. Camera axes are right, down, away."""
from pathlib import Path
import math, time
import numpy as np
import cv2

HERE=Path(__file__).resolve().parent
# Rigid landmarks only. Avoid eyelids, jaw and mouth to decouple speech from nodding.
IDS=[10,54,284,109,338,127,356,33,263,133,362,168,6,197,195,4,1,98,327,116,345,123,352,234,454]
MODEL=np.array([line.split()[1:] for line in (HERE/'models/canonical_face_model.obj').read_text().splitlines() if line.startswith('v ')],float)*[1,-1,-1]
def clamp(v,lo=0,hi=1): return float(min(hi,max(lo,v)))
def pose_fit(uv,w,h,fov):
    f=w/(2*math.tan(math.radians(fov/2)))
    K=np.array([[f,0,w/2],[0,f,h/2],[0,0,1.]],float)
    observed=np.ascontiguousarray(uv[IDS],dtype=float)
    model=MODEL[IDS]
    ok,r,t=cv2.solvePnP(model,observed,K,None,flags=cv2.SOLVEPNP_SQPNP)
    if not ok or t[2,0]<=0:return
    # Trim partially occluded temples before refining the six rigid pose variables.
    def errors():
        return np.linalg.norm(cv2.projectPoints(model,r,t,K,None)[0][:,0]-observed,axis=1)
    err=errors()
    keep=err<max(3,2.4*np.median(err))
    if keep.sum()<15:return
    r,t=cv2.solvePnPRefineLM(model[keep],observed[keep],K,None,r,t)
    R=cv2.Rodrigues(r)[0]
    size=np.linalg.norm(uv[33]-uv[263])
    residual=np.median(errors())/max(size,1)
    if size<26 or residual>.085 or R[2,2]<.24 or not np.isfinite(t).all():return
    # Reference a point near the ear axis, so rotating the nose doesn't translate the torso.
    pivot=t[:,0]+R@np.array([0,0.5,2.0])
    return R,pivot,float(residual),K

def gaze(uv):
    values=[]
    for a,b,c,d,i in ((33,133,159,145,468),(362,263,386,374,473)):
        right=uv[b]-uv[a]
        width=np.linalg.norm(right)
        right=right/max(width,.01)
        down=np.array([-right[1],right[0]])
        if (uv[d]-uv[c])@down<.12*width:continue
        values.append([((uv[i]-(uv[b]+uv[a])/2)@right)/width,((uv[i]-(uv[c]+uv[d])/2)@down)/width])
    return np.mean(values,axis=0) if values else None

def torso_pose(result,w,h):
    if not result.pose_landmarks:return
    a,b=[result.pose_landmarks[0][i] for i in (12,11)]
    if min(a.visibility,b.visibility)<.60:return
    landmarks=result.pose_world_landmarks[0]
    l,r=landmarks[12],landmarks[11]
    dx=(b.x-a.x)*w
    dy=(b.y-a.y)*h
    if dx<.12*w:return
    yaw=math.atan2(l.z-r.z,max(.08,r.x-l.x))
    roll=math.atan2(dy,dx)
    return np.array([(a.x+b.x)*w/2,(a.y+b.y)*h/2,math.hypot(dx,dy)/max(.69,math.cos(yaw)),yaw,roll])

def facial(scores,base,g):
    def v(k,gain=1):
        return clamp((scores.get(k,0)-base.get(k,0))*gain)
    out={}
    for side,short in [('Left','L'),('Right','R')]:
        shut=clamp((v('eyeBlink'+side)-.045)*1.55)
        smile=v('mouthSmile'+side,1.35)
        frown=v('mouthFrown'+side,2.15)
        tense=v('browDown'+side,1.65)
        sad=v('browInnerUp',1.45)*(1-v('browOuterUp'+side))
        out['Blink '+short]=shut
        out['Smile '+short]=max(0,smile-frown)
        out['Frown '+short]=max(0,frown-smile)
        out['Squint '+short]=max(v('eyeSquint'+side,1.1),.4*smile)*(1-shut)
        out['Wide '+short]=v('eyeWide'+side,1.65)*(1-shut)*(1-out['Squint '+short])
        out['Brow In '+short]=tense
        out['Brow Sad '+short]=sad*(1-tense)
        out['Brow Up '+short]=v('browOuterUp'+side,1.45)*(1-tense)*(1-sad)
    out['Blush']=.58*(out['Smile L']+out['Smile R'])*.75
    out['Gaze X']=clamp(g[0]*7.8,-1,1)
    out['Gaze Y']=clamp(-g[1]*9,-1,1)
    jaw=clamp((v('jawOpen')-.013)*2.2)
    rounded=max(v('mouthPucker',1.32),v('mouthFunnel',1.36))
    wide=max(v('mouthStretchLeft',1.5),v('mouthStretchRight',1.5),.7*out['Smile L'])
    # Convex blend: never add two complete jaw poses on top of each other.
    talk=clamp(jaw*6+rounded+wide*.45)
    o=clamp(jaw*1.7)
    a=clamp((jaw-.26)*1.6)
    e=clamp(jaw*2.4)
    out.update({'O':rounded*o,'U':rounded*(1-o),'A':(1-rounded)*a,
                'E':(1-rounded)*(1-a)*e,'I':(1-rounded)*(1-a)*(1-e)*wide,
                'M':(1-talk)*(1-.8*max(out['Smile L'],out['Smile R']))})
    return out

class Solver:
    def __init__(self,fov=65,n=18):
        self.fov=fov
        self.n=n
        self.reset()
    def reset(self):
        self.ref=None
        self.rest=None
        self.samples=[]
        self.body=None
        self.g=np.zeros(2)
        self.prev={}
        self.last=None
    def step(self,uv,w,h,scores,body,now):
        fit=pose_fit(uv,w,h,self.fov)
        if fit is None:return
        R,p,res,K=fit
        g=gaze(uv)
        if self.ref is None:
            if g is None:return
            self.samples.append((R,p,scores,g,body))
            if len(self.samples)<self.n:return
            rows=list(zip(*self.samples))
            median=lambda x:np.median(x,axis=0)
            U,_,V=np.linalg.svd(median(rows[0]))
            self.ref=(U@V,median(rows[1]),{k:median([s[k] for s in rows[2]]) for k in scores},median(rows[3]))
            shoulders=[b for b in rows[4] if b is not None]
            if shoulders:self.rest=median(shoulders)
            self.samples.clear()
        r0,p0,s0,g0=self.ref
        angles=cv2.Rodrigues(R@r0.T)[0].ravel()
        trans=(p-p0)/max(1,p0[2])
        chest=np.zeros(3)
        shift=trans.copy()
        if body is not None:
            if self.rest is None:self.rest=body.copy()
            b0=self.rest
            yaw,roll=body[3:]-b0[3:]
            # Reproject shoulder centre with a foreshortening-corrected span.
            # Change in face scale minus change in shoulder scale measures leaning.
            depth=clamp(b0[2]/max(1,body[2]),.65,1.55)
            shoulders=(body[:2]-K[:2,2])*depth-(b0[:2]-K[:2,2])
            delta=np.array([*list(shoulders/K[0,0]),depth-1])
            trust=clamp(1-abs(trans[2]-delta[2])*3,.2,1)
            shift+=trust*np.array([.45,.26,.30])*(delta-trans)
            chest[:]=[clamp((trans[2]-delta[2])*1.5,-.21,.21),clamp(yaw,-.57,.57),clamp(roll,-.32,.32)]
        if g is not None:self.g=g-g0
        face=facial(scores,s0,self.g)
        raw={**face,**dict(zip(('pitch','yaw','roll'),angles)),**dict(zip(('lean','twist','tilt'),chest)),**dict(zip(('x','y','z'),shift))}
        dt=clamp((now-self.last) if self.last else .05,.004,.14)
        self.last=now
        for k,v in raw.items():
            old=self.prev.get(k,0.)
            hz=17 if k.startswith('Blink') else (2.2 if k in ['x','y','z','lean','twist','tilt'] else 5)
            hz+=min(9,abs(v-old)/dt*.65)
            self.prev[k]=float(old+(v-old)*(1-math.exp(-math.tau*dt*hz)))
        return dict(self.prev),res
