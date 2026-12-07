"""Three-view cutting drawings from actual slotted extrusion solids; mm / first angle."""
from pathlib import Path
import json, math, html
import cadquery as cq
import ezdxf
from OCP.gp import gp_Ax2, gp_Pnt, gp_Dir
from OCP.HLRBRep import HLRBRep_Algo, HLRBRep_HLRToShape
from OCP.HLRAlgo import HLRAlgo_Projector
from OCP.BRepLib import BRepLib
from cadquery.occ_impl.exporters.svg import makeSVGedge

BASE=Path(__file__).resolve().parent
OUT=BASE.parent/'drawings'
OUT.mkdir(exist_ok=True)
parts=json.loads((BASE/'加工参数.json').read_text())['parts']

def circle_through(a,b,c):
    ax,ay=a;bx,by=b;cx,cy=c
    d=2*(ax*(by-cy)+bx*(cy-ay)+cx*(ay-by))
    if abs(d)<1e-10:return None
    aa=ax*ax+ay*ay;bb=bx*bx+by*by;cc=cx*cx+cy*cy
    ux=(aa*(by-cy)+bb*(cy-ay)+cc*(ay-by))/d
    uy=(aa*(cx-bx)+bb*(ax-cx)+cc*(bx-ax))/d
    return (ux,uy),math.dist(a,(ux,uy))

def section_wire(raw):
    # Restore the analytic circular arcs sampled by the JLC section export.
    # This prevents hundreds of artificial longitudinal facet edges in HLR.
    points=[]
    for p in raw:
        q=(p['x'],p['y'])
        if not points or math.dist(points[-1],q)>1e-8:points.append(q)
    if math.dist(points[0],points[-1])<1e-8:points.pop()
    def v(p):return cq.Vector(0,p[1],p[0])
    test=circle_through(points[0],points[len(points)//3],points[2*len(points)//3])
    if test and all(abs(math.dist(p,test[0])-test[1])<1e-6 for p in points):
        return cq.Wire.assembleEdges([cq.Edge.makeCircle(test[1],v(test[0]),(1,0,0))])
    points.append(points[0]);edges=[];i=0
    while i<len(points)-1:
        fit=circle_through(*points[i:i+3]) if i+2<len(points) else None
        j=i+2
        if fit:
            while j+1<len(points) and abs(math.dist(points[j+1],fit[0])-fit[1])<1e-6:j+=1
        if fit and j-i>=3 and math.dist(points[i],points[j])>1e-5:
            edges.append(cq.Edge.makeThreePointArc(v(points[i]),v(points[(i+j)//2]),v(points[j])));i=j
        else:
            edges.append(cq.Edge.makeLine(v(points[i]),v(points[i+1])));i+=1
    return cq.Wire.assembleEdges(edges)

def solid(p,length):
    w=p['section']
    src=BASE/('JLC_2020_section_rings.json' if w==20 else 'JLC_3030_section_rings.json')
    j=json.loads(src.read_text())
    # World X = rod length, Y = front-view height, Z = section width.
    wires=[section_wire(r) for r in [j['shape'],*j['holes']]]
    shape=cq.Solid.extrudeLinear(wires[0],wires[1:],cq.Vector(length,0,0))
    if p['cuts']:
        # x >= y / sqrt(3); long edge at y=0.
        keep=cq.Workplane(cq.Plane(origin=(0,0,0),normal=(math.sqrt(3)/2,-.5,0),xDir=(0,0,1))).rect(4000,4000).extrude(4000).val()
        shape=shape.intersect(keep)
    if p['cuts']==2:
        # x <= length - y / sqrt(3); opposite slopes, not parallel cuts.
        keep=cq.Workplane(cq.Plane(origin=(length,0,0),normal=(-math.sqrt(3)/2,-.5,0),xDir=(0,0,1))).rect(4000,4000).extrude(4000).val()
        shape=shape.intersect(keep)
    assert shape.isValid()
    return shape

def project(shape,direction,xaxis):
    algo=HLRBRep_Algo();algo.Add(shape.wrapped)
    algo.Projector(HLRAlgo_Projector(gp_Ax2(gp_Pnt(),gp_Dir(*direction),gp_Dir(*xaxis))))
    algo.Update();algo.Hide();h=HLRBRep_HLRToShape(algo)
    result={}
    for name,types in [('visible',['VCompound','Rg1LineVCompound','OutLineVCompound']),('hidden',['HCompound','OutLineHCompound'])]:
        paths=[]
        for kind in types:
            v=getattr(h,kind)()
            if not v.IsNull():
                BRepLib.BuildCurves3d_s(v,1e-6)
                for e in cq.Shape(v).Edges():
                    path=makeSVGedge(e)
                    if path:paths.append(path)
        result[name]=paths
    return result

class Sheet:
    def __init__(self):
        self.elements=[]
        self.doc=ezdxf.new('R2010');self.doc.units=4;self.ms=self.doc.modelspace()
        self.doc.styles.new('CJK',dxfattribs={'font':'NotoSansCJKsc-Regular.otf'})
        self.doc.linetypes.new('DASH',dxfattribs={'pattern':[3,2,-1]})
        for name,weight in [('VISIBLE',35),('HIDDEN',18),('DIM',18),('BORDER',50),('TEXT',18)]:
            self.doc.layers.new(name,dxfattribs={'lineweight':weight,'linetype':'DASH' if name=='HIDDEN' else 'Continuous'})
    def line(self,x1,y1,x2,y2,weight=.18,layer='DIM',dash=None):
        self.elements.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="black" stroke-width="{weight}"'+(f' stroke-dasharray="{dash}"' if dash else '')+'/>')
        self.ms.add_line((x1,297-y1),(x2,297-y2),dxfattribs={'layer':layer})
    def text(self,x,y,t,size=3.5,anchor='middle',rotate=None):
        tr=f' transform="rotate({rotate} {x} {y})"' if rotate else ''
        self.elements.append(f'<text x="{x}" y="{y}" font-size="{size}" text-anchor="{anchor}"{tr}>{html.escape(str(t))}</text>')
        from ezdxf.enums import TextEntityAlignment
        e=self.ms.add_text(str(t),dxfattribs={'height':size*.8,'style':'CJK','layer':'TEXT','rotation':-rotate if rotate else 0})
        e.set_placement((x,297-y),align={'middle':TextEntityAlignment.BOTTOM_CENTER,'start':TextEntityAlignment.BOTTOM_LEFT,'end':TextEntityAlignment.BOTTOM_RIGHT}[anchor])
    def triangle(self,pts):
        self.elements.append('<polygon points="'+' '.join(f'{x},{y}' for x,y in pts)+'" fill="black"/>')
        self.ms.add_solid([(x,297-y) for x,y in pts],dxfattribs={'layer':'DIM'})
    def hdim(self,x1,x2,y,y1,y2,label):
        self.line(x1,y1,x1,y+(-2 if y<y1 else 2));self.line(x2,y2,x2,y+(-2 if y<y2 else 2));self.line(x1,y,x2,y)
        self.triangle([(x1,y),(x1+3,y-.6),(x1+3,y+.6)])
        self.triangle([(x2,y),(x2-3,y-.6),(x2-3,y+.6)])
        self.text((x1+x2)/2,y-2,label)
    def vdim(self,x,y1,y2,x1,x2,label):
        self.line(x1,y1,x-2,y1);self.line(x2,y2,x-2,y2);self.line(x,y1,x,y2)
        self.triangle([(x,y1),(x-.6,y1+3),(x+.6,y1+3)])
        self.triangle([(x,y2),(x-.6,y2-3),(x+.6,y2-3)])
        self.text(x-2,(y1+y2)/2,label,rotate=-90)
    def angle(self,x,y,right=False):
        # Arc shows the acute material angle at the long-edge corner.
        r=9;sign=-1 if right else 1
        pts=[(x+sign*r*math.cos(a*math.pi/180),y-r*math.sin(a*math.pi/180)) for a in range(0,61,3)]
        for a,b in zip(pts,pts[1:]):self.line(*a,*b)
        self.text(x+sign*16,y+11,'60° ±0.30°',3.2,'end' if right else 'start')
    def view(self,projection,x,y,scale,broken=False,length=0,width=0):
        # The representative shortened solid has identical end cuts. Remove its
        # middle in both projections, retaining true local scale at each end.
        lo,hi=length/2-4,length/2+4
        for typ in ['hidden','visible']:
            stroke=.18 if typ=='hidden' else .35
            for path in projection[typ]:
                pts=[]
                import re
                for a,b in re.findall(r'[ML]([-+\d.eE]+),([-+\d.eE]+)',path):pts.append((float(a),float(b)))
                chunks=[];chunk=[]
                for a,b in zip(pts,pts[1:]):
                    cuts=[0.,1.]
                    if broken and abs(b[0]-a[0])>1e-9:
                        cuts.extend(t for edge in (lo,hi) if 0<(t:=(edge-a[0])/(b[0]-a[0]))<1)
                    cuts=sorted(cuts)
                    for ta,tb in zip(cuts,cuts[1:]):
                        mid=a[0]+(b[0]-a[0])*(ta+tb)/2
                        if broken and lo<mid<hi:continue
                        aa=(a[0]+(b[0]-a[0])*ta,a[1]+(b[1]-a[1])*ta)
                        bb=(a[0]+(b[0]-a[0])*tb,a[1]+(b[1]-a[1])*tb)
                        pp=[(x+scale*aa[0],y-scale*aa[1]),(x+scale*bb[0],y-scale*bb[1])]
                        self.line(*pp[0],*pp[1],weight=stroke,layer='HIDDEN' if typ=='hidden' else 'VISIBLE',dash='2 1' if typ=='hidden' else None)
        if broken:
            # Same gap positions in main and top views.
            for u in (lo,hi):
                ylow,yhigh=(y-width*scale-2,y+2) if width>0 else (y-2,y-width*scale+2)
                ym=(ylow+yhigh)/2
                ps=[(x+u*scale,ylow),(x+(u-1.5)*scale,ym-3),(x+(u+1.5)*scale,ym+3),(x+u*scale,yhigh)]
                for a,b in zip(ps,ps[1:]):self.line(*a,*b,weight=.35,layer='VISIBLE')
    def svg(self):
        return '<svg xmlns="http://www.w3.org/2000/svg" width="420mm" height="297mm" viewBox="0 0 420 297"><rect width="420" height="297" fill="white"/><g font-family="Noto Sans CJK SC,sans-serif" fill="black">'+''.join(self.elements)+'</g></svg>'

pages=[];audit=[]
for p in parts:
    print('Building',p['code'],flush=True)
    w,L,cuts=p['section'],p['length'],p['cuts']
    scale=1 if cuts else 2
    display_length=180 if cuts else L
    actual=solid(p,L);short=solid(p,display_length)
    bb=actual.BoundingBox()
    assert abs(bb.xlen-L)<.001 and abs(bb.ylen-w)<.001 and abs(bb.zlen-w)<.001
    cq.exporters.export(actual,str(OUT/f'{p["code"]}_加工几何参考.step'))
    proj={name:project(short,*axes) for name,axes in {
        'front':((0,0,1),(1,0,0)),
        'top':((0,1,0),(1,0,0)),
        'left':((-1,0,0),(0,0,1)),
    }.items()}
    s=Sheet()
    for a,b in [((10,10),(410,10)),((410,10),(410,287)),((410,287),(10,287)),((10,287),(10,10))]:s.line(*a,*b,.5,'BORDER')
    x0,ybase,ytop,xleft=45,120,178,310
    x1=x0+scale*display_length
    s.view(proj['front'],x0,ybase,scale,bool(cuts),display_length,w)
    s.view(proj['top'],x0,ytop,scale,bool(cuts),display_length,-w)
    s.view(proj['left'],xleft,ybase,scale)
    s.hdim(x0,x1,145,ybase+1,ybase+1,f'{L:.2f} ±0.50')
    s.vdim(29,ybase-w*scale,ybase,x0+scale*(20/math.sqrt(3) if cuts else 0)-1,x0-1,str(w))
    if cuts:
        delta=20/math.sqrt(3)
        s.hdim(x0+delta,x1-(delta if cuts==2 else 0),84,ybase-w-1,ybase-w-1,f'({p["short_edge_reference"]:.2f})')
        s.angle(x0,ybase)
        if cuts==2:s.angle(x1,ybase,True)
    s.hdim(xleft,xleft+w*scale,136,ybase+1,ybase+1,str(w))
    s.vdim(xleft+w*scale+14,ybase-w*scale,ybase,xleft+w*scale+1,xleft+w*scale+1,str(w))
    s.text((x0+x1)/2,156,'主视图',4)
    s.text((x0+x1)/2,ytop+w*scale+12,'俯视图',4)
    s.text(xleft+w*scale/2,149,'左视图',4)
    s.text(20,25,'技术要求',4,'start')
    notes=['1. 单位 mm；括号尺寸为参考尺寸。',
           '2. 型材截面按图示；替代截面须确认。',
           '3. 不钻孔、不攻牙；去毛刺、清除槽内铝屑。',
           '4. 直切端面与杆轴线成 90° ±0.30°。']
    if cuts:notes+=['5. 斜切面沿宽度方向贯通，无复合斜切。']
    else:notes+=['5. 四件实测长度最大差 ≤0.20。']
    for i,n in enumerate(notes):s.text(20,32+6*i,n,3.2,'start')
    # Compact conventional title block.
    for yy in [248,262,274,287]:s.line(245,yy,410,yy,.35,'BORDER')
    s.line(245,248,245,287,.35,'BORDER')
    s.text(327.5,257,p['name'],5)
    s.line(315,262,315,274);s.line(365,262,365,274)
    s.text(280,270,'图号  IIDX-'+p['code']+'-R2',3.4)
    s.text(340,270,f'数量  {p["qty"]}',3.4)
    s.text(387,270,'单位  mm',3.4)
    s.line(305,274,305,287);s.line(362,274,362,287)
    s.text(275,280,'6063-T5 / T6',3.1);s.text(275,285,'银白阳极氧化',3.1)
    s.text(333.5,280,f'{w}{w} / 槽{6 if w==20 else 8}',3.1);s.text(333.5,285,'第一角投影',3.1)
    s.text(386,280,('1:1（断开）' if cuts else '2:1'),3.1);s.text(386,285,'2026-11-24',3.1)
    svg=s.svg();stem=f'{p["code"]}_{p["name"]}_三视图'
    (OUT/f'{stem}.svg').write_text(svg)
    s.doc.saveas(OUT/f'{stem}.dxf')
    css='@page{size:A3 landscape;margin:0}body{margin:0}svg{display:block;width:420mm;height:297mm}article{break-after:page}article:last-child{break-after:auto}'
    page='<html lang="zh-CN"><meta charset="utf-8"><style>'+css+'</style><article>'+svg+'</article></html>'
    (OUT/f'{stem}.html').write_text(page)
    pages.append('<article>'+svg+'</article>')
    audit.append({'part':p['code'],'solid_valid':actual.isValid(),'bbox_mm':[bb.xlen,bb.ylen,bb.zlen],
                  'volume_mm3':actual.Volume(),'projection_method':'first_angle','views':{k:{t:len(v[t]) for t in v} for k,v in proj.items()}})
(OUT/'铝型材纯加工图_三视图_R2.html').write_text('<html lang="zh-CN"><meta charset="utf-8"><title>铝型材纯加工图 三视图 R2</title><style>'+css+'</style>'+''.join(pages)+'</html>')
(OUT/'几何核对.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2))
print(OUT,flush=True)
