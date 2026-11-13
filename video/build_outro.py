"""Blender 4.1: build an editable, six-second Microcraft outro."""
import bpy
import math
import random
import json
import sys
from pathlib import Path
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'video' / 'output' / 'dark'
OUT.mkdir(parents=True, exist_ok=True)
random.seed(27)
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)
scene = bpy.context.scene
scene.render.engine = 'BLENDER_EEVEE'
scene.eevee.taa_render_samples = 48
scene.eevee.use_gtao = True
scene.eevee.gtao_distance = 3
scene.eevee.gtao_factor = 1.3
scene.eevee.use_soft_shadows = True
scene.render.resolution_x = 1920
scene.render.resolution_y = 1080
scene.render.resolution_percentage = 100
scene.render.fps = 24
scene.frame_start = 1
scene.frame_end = 144
scene.world.use_nodes = True
scene.world.node_tree.nodes['Background'].inputs['Color'].default_value = (.006,.009,.018,1)
scene.world.node_tree.nodes['Background'].inputs['Strength'].default_value = .18
scene.view_settings.view_transform = 'AgX'
scene.view_settings.look = 'AgX - Medium High Contrast'
scene.render.film_transparent = False

def material(name, color, metallic=0, roughness=.45, emission=0):
    m = bpy.data.materials.new(name)
    m.diffuse_color = (*color, 1)
    m.use_nodes = True
    p = m.node_tree.nodes.get('Principled BSDF')
    p.inputs['Base Color'].default_value = (*color, 1)
    p.inputs['Metallic'].default_value = metallic
    p.inputs['Roughness'].default_value = roughness
    p.inputs['Emission Color'].default_value = (*color, 1)
    p.inputs['Emission Strength'].default_value = emission
    return m

black = material('PCB / matte black solder mask', (.008, .010, .013), .12, .65)
edge = material('Brushed metal', (.22, .29, .31), .8, .3)
gold = material('Gold edge contacts', (.92, .58, .11), .7, .3)
green = material('Signal / muted cold green', (.12, .36, .27), .15, .4, .65)
white = material('Quiet silver typography', (.66, .72, .79), .05, .55, .12)
red = material('LED / deep red S', (1, .006, .012), .1, .3, 6)
off = material('Unlit LED', (.065, .013, .02))
dirt = material('Island earth', (.13, .071, .035))
grass = material('Island grass', (.20, .40, .055))
floor = material('Midnight stage', (.008, .016, .027), .22, .55)
wood = material('Oak planks', (.44, .26, .095))
log = material('Oak bark', (.18, .093, .032))
spruce = material('Spruce planks', (.22, .11, .045))
glass = material('Stylized window glass', (.16, .51, .64), .6, .15)
stones = [material('Stone tone %d' % i, (.26+i*.018, .30+i*.018, .32+i*.018)) for i in range(5)]

def cube(name, loc, scale, mat, bevel=0, parent=None):
    bpy.ops.mesh.primitive_cube_add(size=1)
    o = bpy.context.object
    o.name = name
    o.location = loc
    o.dimensions = scale
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    o.data.materials.append(mat)
    if bevel:
        m = o.modifiers.new('Soft machined edges', 'BEVEL'); m.width = bevel; m.segments = 2
        o.modifiers.new('Weighted corner normals', 'WEIGHTED_NORMAL')
    if parent: o.parent = parent
    return o

def empty(name, loc=(0,0,0)):
    o = bpy.data.objects.new(name, None); scene.collection.objects.link(o); o.location = loc; return o

def key(o, prop, value, frame):
    setattr(o, prop, value); o.keyframe_insert(data_path=prop, frame=frame)

def enter(o, delay=0, lift=5):
    dest = o.location.copy()
    key(o, 'location', dest + Vector((0,0,lift)), 1)
    key(o, 'location', dest + Vector((0,0,lift)), 1 + delay)
    key(o, 'location', dest, 32 + delay)
    if delay:
        key(o,'hide_render',True,1)
        key(o,'hide_render',False,1+delay)

cube('Infinite midnight stage', (0,0,-.45), (200,200,.5), floor)
board = empty('MICROBIT / floating assembly', (-4.1, .2, 2.3))
board.rotation_euler[2] = -.10
pcb=cube('micro:bit V2 / 50 by 40 mm board', (0,0,0), (3.5,.11,2.8), black, .09, board)
# Actual open ring connectors, with a thin PCB and plated annuli rather than discs.
def ring(name,x,z,outer,inner,mat):
    vertices=[]; faces=[]; segments=64
    for radius,y in [(outer,-.065),(inner,-.065),(outer,.065),(inner,.065)]:
        vertices.extend((x+radius*math.cos(i*math.tau/segments),y,z+radius*math.sin(i*math.tau/segments)) for i in range(segments))
    for i in range(segments):
        j=(i+1)%segments
        faces.extend([(i,j,segments+j,segments+i),(2*segments+i,3*segments+i,3*segments+j,2*segments+j),
                      (i,2*segments+i,2*segments+j,j),(segments+i,segments+j,3*segments+j,3*segments+i)])
    mesh=bpy.data.meshes.new(name); mesh.from_pydata(vertices,[],faces); mesh.update()
    ob=bpy.data.objects.new(name,mesh); scene.collection.objects.link(ob); ob.parent=board; mesh.materials.append(mat)
    return ob

def face_text(body,loc,size,mat):
    d=bpy.data.curves.new('PCB legend '+body,'FONT'); d.body=body; d.size=size; d.align_x='CENTER'; d.align_y='CENTER'
    ob=bpy.data.objects.new('PCB legend '+body,d); scene.collection.objects.link(ob)
    ob.parent=board; ob.location=loc; ob.rotation_euler=(math.pi/2,0,0); d.materials.append(mat)
    return ob

for x,label in zip([-1.39,-.70,0,.70,1.39],['0','1','2','3V','GND']):
    bpy.ops.mesh.primitive_cylinder_add(vertices=48,radius=.14,depth=.8,location=(x,0,-1.12),rotation=(math.pi/2,0,0))
    cutter=bpy.context.object
    # Apply before parenting motion; the cutter and mesh share local coordinates.
    modifier=pcb.modifiers.new('Connector hole '+label,'BOOLEAN'); modifier.operation='DIFFERENCE'; modifier.object=cutter
    # Temporarily remove parent translation from the PCB during the boolean.
    pcb.parent=None
    bpy.context.view_layer.objects.active=pcb; bpy.ops.object.modifier_apply(modifier=modifier.name)
    pcb.parent=board; bpy.data.objects.remove(cutter,do_unlink=True)
    ring('Plated connector ring '+label,x,-1.12,.27,.14,gold)
    face_text(label,(x,-.075,-.77),.12,white)
for x in [(-1.10+i*.09) for i in range(26)]:
    if all(abs(x-contact)>.29 for contact in [-1.39,-.70,0,.70,1.39]):
        cube('Fine gold edge finger',(x,-.059,-1.27),(.055,.009,.23),gold,.008,board)
for x in [-1.055,-.35,.35,1.055]:
    cube('V2 crocodile-clip notch',(x,0,-1.405),(.07,.14,.10),floor,0,board)

# The same S glyph used by the running firmware: 15,16,14,1,30.
pattern = ['01111','10000','01110','00001','11110']
for row in range(5):
    for col in range(5):
        x,z=(col-2)*.285,.73-row*.285
        cube('LED package %d,%d'%(row,col),(x,-.073,z),(.13,.034,.09),off,.008,board)
        cube('LED emitter %d,%d / S'%(row,col),(x,-.097,z),(.093,.012,.045),
             red if pattern[row][col]=='1' else off,.006,board)
        for dx in [-.093,.093]: cube('LED solder pad',(x+dx,-.067,z),(.033,.008,.045),edge,0,board)
for x,label in [(-1.33,'A'),(1.33,'B')]:
    cube('Tact switch metal '+label,(x,-.12,.15),(.44,.14,.44),edge,.025,board)
    bpy.ops.mesh.primitive_cylinder_add(vertices=32,radius=.14,depth=.10)
    cap=bpy.context.object; cap.name='Round tactile button '+label; cap.parent=board
    cap.location=(x,-.23,.15); cap.rotation_euler[0]=math.pi/2; cap.data.materials.append(black)
    face_text(label,(x,-.07,.60),.20,white)
    for dx in [-.25,.25]:
        for dz in [-.15,.15]: cube('Switch solder lug',(x+dx,-.071,.15+dz),(.065,.025,.07),edge,.005,board)
# Gold capacitive logo at the top, with the familiar two-dot face.
logo=cube('Gold touch logo',(0,-.071,1.09),(.45,.023,.21),gold,.09,board)
for x in [-.10,.10]:
    cube('Logo eye',(x,-.087,1.11),(.045,.008,.045),black,.015,board)
face_text('micro:bit',(-1.12,-.065,1.08),.11,white)
face_text('V2',(1.42,-.065,-.52),.10,white)
for x,z in [(.98,.83),(1.28,.92),(.96,-.37),(-.97,-.44)]:
    cube('Tiny surface-mount component',(x,-.085,z),(.12,.048,.055),black,.006,board)
    for dx in [-.065,.065]: cube('Component solder end',(x+dx,-.084,z),(.025,.046,.055),edge,0,board)
cube('micro USB metal shell',(0,.035,1.39),(.57,.32,.21),edge,.025,board)
cube('micro USB dark opening',(0,-.14,1.40),(.39,.025,.095),black,.016,board)
cube('USB plug / strain relief',(0,.07,1.61),(.45,.26,.26),black,.055,board)
enter(board, 3, -6)
key(board, 'rotation_euler', (0,0,-.15), 1)
key(board, 'rotation_euler', (0,0,-.10), 50)
key(board, 'rotation_euler', (0,0,-.06), 144)

# Recreate the user's saved above-ground house, using its actual block positions.
house = json.loads((ROOT/'video/original_house.json').read_text())
blocks = [(b['x'],b['y'],b['z'],b['block']) for b in house['blocks']]
minx,maxx = min(p[0] for p in blocks),max(p[0] for p in blocks)
minz,maxz = min(p[2] for p in blocks),max(p[2] for p in blocks)
cx,cz = (minx+maxx)/2,(minz+maxz)/2
unit = min(.46, 3.7/max(maxx-minx+1,maxz-minz+1))
island = empty('WORLD / saved Microcraft house', (3.4, .5, .35))
for ix in range(minx-1,maxx+2):
    for iz in range(minz-1,maxz+2):
        h = random.choice([.48,.62,.76])
        o=cube('Floating earth voxel', ((ix-cx)*unit,(iz-cz)*unit,-h/2), (unit*.99,unit*.99,h), dirt, .025, island)
        enter(o, random.randrange(4,20), -4)
        o=cube('Grass tile', ((ix-cx)*unit,(iz-cz)*unit,.035), (unit*.99,unit*.99,.15), grass, .012, island)
        enter(o, random.randrange(4,20), -4)
for x,y,z,name in blocks:
    mat=glass if 'glass' in name else log if 'log' in name else spruce if 'spruce' in name else wood if 'planks' in name else random.choice(stones)
    o=cube('Saved block / '+name, ((x-cx)*unit,(z-cz)*unit,(y-8+.5)*unit+.11), (unit*.975,)*3, mat, .014, island)
    enter(o, random.randrange(4,24), 12)
key(island,'rotation_euler',(0,0,.10),1)
key(island,'rotation_euler',(0,0,-.07),144)

def curve(name, points, mat, depth):
    data=bpy.data.curves.new(name,'CURVE'); data.dimensions='3D'; data.bevel_depth=depth; data.bevel_resolution=4
    spline=data.splines.new('BEZIER'); spline.bezier_points.add(1)
    a,b=spline.bezier_points
    a.co=points[0]; b.co=points[3]
    for p in (a,b): p.handle_left_type='FREE'; p.handle_right_type='FREE'
    a.handle_left=points[0]; a.handle_right=points[1]
    b.handle_left=points[2]; b.handle_right=points[3]
    ob=bpy.data.objects.new(name,data); scene.collection.objects.link(ob); ob.data.materials.append(mat)
    data.bevel_depth=0; data.keyframe_insert(data_path='bevel_depth',frame=1)
    data.keyframe_insert(data_path='bevel_depth',frame=36)
    data.bevel_depth=depth; data.keyframe_insert(data_path='bevel_depth',frame=40)
    return ob
path=[(-4.11,.27,3.91),(-3.0,1.7,4.0),(-.55,1.5,.6),(1.4,-.7,.4)]
curve('USB tether / outer jacket',path,black,.095)
curve('USB tether / luminous signal',[(x,y-.07,z+.035) for x,y,z in path],green,.021)
def bezier(t):
    a,b,c,d=map(Vector,path)
    return (1-t)**3*a+3*(1-t)**2*t*b+3*(1-t)*t*t*c+t**3*d
for i in range(3):
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2,radius=.065)
    dot=bpy.context.object; dot.name='Data pulse %d'%i; dot.data.materials.append(green)
    for f in range(1,145,2):
        t=((f-32-i*14)%48)/48
        dot.location=bezier(t)+Vector((0,-.08,.04)); dot.keyframe_insert(data_path='location',frame=f)
        dot.scale=(1,1,1) if f>=43 else (0,0,0); dot.keyframe_insert(data_path='scale',frame=f)

# Orthographic camera and camera-aligned graphic typography.
bpy.ops.object.camera_add(location=(8,-22,13))
camera=bpy.context.object; camera.name='OUTRO / camera'; camera.rotation_euler=(Vector((0,0,1.9))-camera.location).to_track_quat('-Z','Y').to_euler()
camera.data.type='ORTHO'; camera.data.ortho_scale=19.2; scene.camera=camera
fontpath=Path('C:/Windows/Fonts/arialbd.ttf')
font=bpy.data.fonts.load(str(fontpath)) if fontpath.exists() else None
def text(name, body, loc, size, mat, spacing=1.05):
    d=bpy.data.curves.new(name,'FONT'); d.body=body; d.size=size; d.align_x='CENTER'; d.align_y='CENTER'; d.space_character=spacing
    if font: d.font=font
    o=bpy.data.objects.new(name,d); scene.collection.objects.link(o); o.parent=camera; o.location=loc; d.materials.append(mat)
    return o
glyphs={
'M':['10001','11011','10101','10101','10001','10001','10001'],
'I':['11111','00100','00100','00100','00100','00100','11111'],
'C':['01111','10000','10000','10000','10000','10000','01111'],
'R':['11110','10001','10001','11110','10100','10010','10001'],
'O':['01110','10001','10001','10001','10001','10001','01110'],
'A':['01110','10001','10001','11111','10001','10001','10001'],
'F':['11111','10000','10000','11110','10000','10000','10000'],
'T':['11111','00100','00100','00100','00100','00100','00100']}
pixel=.205
for i,char in enumerate('MICROCRAFT'):
    letter=empty('TITLE / '+str(i)+' '+char); letter.parent=camera; letter.location=((i*6-29.5)*pixel,3.00,-16)
    for row,line in enumerate(glyphs[char]):
        for col,on in enumerate(line):
            if on=='1': cube('Title voxel', (col*pixel,(6-row)*pixel,0), (pixel*.90,pixel*.90,.14), white if i<5 else green, .015, letter)
    dest=letter.location.copy()
    key(letter,'location',dest+Vector((0,4.5,0)),1+i*2)
    key(letter,'location',dest,28+i*2)
caption=text('Tagline','TINY BOARD. REAL BLOCKS.',(0,-3.20,-10),.54,white,1.14)
footer=text('Hybrid architecture credit','micro:bit logic   /   PC storage',(0,-4.06,-10),.26,white,1.15)
badge=text('Film label','THE EXPERIMENT CONTINUES',(0,-4.58,-10),.21,green,1.3)
for ob,f in [(caption,40),(footer,49),(badge,59)]:
    key(ob,'scale',(0,0,0),f)
    key(ob,'scale',(1,1,1),f+16)

def area(name,location,power,color,size):
    bpy.ops.object.light_add(type='AREA',location=location)
    o=bpy.context.object; o.name=name; o.data.energy=power; o.data.color=color; o.data.shape='DISK'; o.data.size=size
    o.rotation_euler=(Vector((0,0,1))-o.location).to_track_quat('-Z','Y').to_euler()
area('Key / cold moonlight',(-6,-8,12),850,(.46,.60,1),7)
area('Rim / distant blue',(3,5,9),1100,(.18,.31,.62),6)
area('Fill / dim neutral',(8,-3,7),500,(.68,.73,.85),5)
scene.use_nodes=True
nodes=scene.node_tree.nodes; nodes.clear()
rl=nodes.new('CompositorNodeRLayers'); glow=nodes.new('CompositorNodeGlare'); glow.glare_type='FOG_GLOW'; glow.quality='MEDIUM'; glow.threshold=1.4
out=nodes.new('CompositorNodeComposite'); scene.node_tree.links.new(rl.outputs['Image'],glow.inputs['Image']); scene.node_tree.links.new(glow.outputs['Image'],out.inputs['Image'])
for ob in scene.objects:
    if ob.animation_data and ob.animation_data.action:
        for fc in ob.animation_data.action.fcurves:
            for kp in fc.keyframe_points:
                kp.interpolation='BEZIER'; kp.handle_left_type='AUTO_CLAMPED'; kp.handle_right_type='AUTO_CLAMPED'
scene.frame_set(112)
scene.render.image_settings.file_format='PNG'
scene.render.filepath=str(OUT/'preview.png')
bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'Microcraft_Outro.blend'))
bpy.ops.render.render(write_still=True)
if '--render-video' in sys.argv:
    scene.render.image_settings.file_format='FFMPEG'
    scene.render.ffmpeg.format='MPEG4'; scene.render.ffmpeg.codec='H264'
    scene.render.ffmpeg.constant_rate_factor='MEDIUM'; scene.render.ffmpeg.ffmpeg_preset='GOOD'
    scene.render.filepath=str(OUT/'Microcraft_Outro_1080p.mp4')
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'Microcraft_Outro.blend'))
    bpy.ops.render.render(animation=True)
