"""Rectilinear camera. Coordinates of landmarks use a 1080 x 1440 working grid."""
import numpy as np
from math import sin,cos,radians
def set_view(focal=1173.15, yaw=28.123, pitch=-.67032, roll=-.51749, height=1.39, cx=540,cy=652.51):
 global F,eye,R,center
 a,b,c=map(radians,(yaw,pitch,roll))
 z=np.array([[cos(a),-sin(a),0],[sin(a),cos(a),0],[0,0,1]])
 x=np.array([[1,0,0],[0,cos(b),-sin(b)],[0,sin(b),cos(b)]])
 y=np.array([[cos(c),0,sin(c)],[0,1,0],[-sin(c),0,cos(c)]])
 R=z@x@y
 F=focal;eye=np.array([0.,0.,height]);center=(cx,cy)
set_view()
def hit(u,v,axis=1,value=3.10):
 d=R@np.array([(u-center[0])/F,1,(center[1]-v)/F])
 return eye+d*((value-eye[axis])/d[axis])
def project(p):
 x,y,z=R.T@(p-eye)
 return center[0]+x*F/y,center[1]-z*F/y
