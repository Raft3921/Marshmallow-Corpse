"""Synthetic projection of the neutral reference, using known camera intrinsics."""
from tracking import *
f=864/(2*math.tan(math.radians(65/2)))
K=np.array([[f,0,432],[0,f,243],[0,0,1.]])
def project(rv,p):
    rv=np.array(rv,float)
    R=cv2.Rodrigues(rv)[0]
    t=np.array(p,float)-R@np.array([0,.5,2.])
    uv=cv2.projectPoints(MODEL,rv,t,K,None)[0][:,0]
    return np.vstack((uv,[(uv[33]+uv[133])/2]*5+[(uv[362]+uv[263])/2]*5))
for rv,p in [([0,.51,0],[0,0,60]),([.20,-.34,.17],[5,-4,54]),([0,0,0],[0,0,72])]:
    solver=Solver(n=1)
    solver.step(project([0,0,0],[0,0,60]),864,486,{},None,0.)
    for i in range(1,40):
        values,err=solver.step(project(rv,p),864,486,{},None,i/30)
    got=np.array([values[k] for k in ('pitch','yaw','roll','x','y','z')])
    target=np.r_[rv,(np.array(p)-[0,0,60])/60]
    np.testing.assert_allclose(got,target,atol=.001)
    print('relative pose',got.round(3))
for jaw in np.linspace(0,1,6):
    for rnd in np.linspace(0,1,6):
        v=facial({'jawOpen':jaw,'mouthPucker':rnd,'eyeBlinkLeft':.94,'mouthSmileRight':.8},{},[0,0])
        assert sum(v[k] for k in 'AIUEOM')<=1.00001
        assert v['Blink L']==1 and v['Blink R']==0
print('PASS pose, vowel constraints and independent blink')
