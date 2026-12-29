"""Project HLR curve conversion used in the original drawings."""
import json
import math
from OCP.BRepAdaptor import BRepAdaptor_Curve
from OCP.BRepLib import BRepLib
from OCP.GeomAbs import GeomAbs_Line, GeomAbs_Circle
from OCP.TopAbs import TopAbs_EDGE
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS

def shapes(s,k):
 e=TopExp_Explorer(s,k);res=[]
 while e.More():res.append(e.Current());e.Next()
 return res

def xy(p):return [p.X(),p.Y()]

def flat_error(p,a,b):
 dx=b[0]-a[0];dy=b[1]-a[1];den=dx*dx+dy*dy
 if den<1e-24:return math.dist(p,a)
 t=max(0,min(1,((p[0]-a[0])*dx+(p[1]-a[1])*dy)/den))
 return math.hypot(p[0]-a[0]-t*dx,p[1]-a[1]-t*dy)

def edge_item(e):
 c=BRepAdaptor_Curve(TopoDS.Edge(e));u0=c.FirstParameter();u1=c.LastParameter()
 a=xy(c.Value(u0));b=xy(c.Value(u1));kind=c.GetType()
 if kind==GeomAbs_Line:
  if math.dist(a,b)<1e-7:return None
  return {'type':'line','points':[a,b]}
 if kind==GeomAbs_Circle:
  circ=c.Circle();center=xy(circ.Location());radius=circ.Radius()
  if abs(abs(u1-u0)-2*math.pi)<1e-6:return {'type':'circle','center':center,'radius':radius}
  start=math.degrees(math.atan2(a[1]-center[1],a[0]-center[0]))%360
  end=math.degrees(math.atan2(b[1]-center[1],b[0]-center[0]))%360
  ccw=circ.Axis().Direction().Z()>0
  return {'type':'arc','center':center,'radius':radius,'start_angle':start if ccw else end,'end_angle':end if ccw else start}
 pts=[a]
 def split(ua,ub,pa,pb,depth=0):
  um=(ua+ub)/2;pm=xy(c.Value(um));q1=xy(c.Value((3*ua+ub)/4));q3=xy(c.Value((ua+3*ub)/4))
  if depth<18 and max(flat_error(pm,pa,pb),flat_error(q1,pa,pb),flat_error(q3,pa,pb))>0.0015:
   split(ua,um,pa,pm,depth+1);split(um,ub,pm,pb,depth+1)
  else:pts.append(pb)
 for j in range(8):
  ua=u0+(u1-u0)*j/8;ub=u0+(u1-u0)*(j+1)/8
  split(ua,ub,xy(c.Value(ua)),xy(c.Value(ub)))
 return {'type':'polyline','points':pts}

def collect(comps):
 arr=[];seen=set()
 for comp in comps:
  if comp.IsNull():continue
  BRepLib.BuildCurves3d_s(comp)
  for e in shapes(comp,TopAbs_EDGE):
   it=edge_item(e)
   if it is None:continue
   key=json.dumps(it,sort_keys=True,default=float)
   if key in seen:continue
   seen.add(key);arr.append(it)
 return arr
