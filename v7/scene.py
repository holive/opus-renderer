"""Extend the V1 generator in memory, keeping its complete camera track."""
from pathlib import Path
src = (Path(__file__).resolve().parents[1]/'photo/story_v1.py').read_text()
src=src.replace('-.011,0,.86,1.68,grout','-.0205,0,.86,1.68,grout').replace('.0686,.013,.2587', '.0688,.013,.25855')
src=src.replace('1.9799,.18799,.026','1.98,.188,.026').replace('12),.00034','12),0')
src=src.replace('segments=3','segments=5').replace('lo,hi,cream,.002)','lo,hi,cream,.00135)').replace('cream,.002)','cream,.00165)').replace('onyx,.0006','onyx,.00155')
# Full-height shadow returns and recessed aluminium pulls.
src=src.replace('for x in [a+.01,c-.01]', 'for x in [a+.0104,c-.0104]')
src=src.replace('for lo,hi in spans:B(a,c,-.581,-.564,hi-.014,hi+.035,groove)','''for lo,hi in spans:
  B(a,c,-.567,-.557,hi-.014,hi+.035,groove)
  B(a,c,-.583,-.564,hi-.003,hi+.001,groove,.0005)
  B(a,c,-.582,-.566,hi+.028,hi+.031,groove,.0005)''')
# Recess LEDs below the shelf face. Avoid coplanar top trim.
src=src.replace('-.104,-.093,z-.027,z-.016','-.147,-.134,z-.025,z-.017')
src=src.replace('1.144,inside)','1.144,hole)')
src=src.replace("def ease(a):", """
motion('V7 / metal reveals and hardware')
for x in [-1.66,-.49,.31,1.36,2.16,2.89]:
 B(x-.0015,x+.0015,-.342,-.333,1.688,2.645,hole,.00025)
for a,c,z in [(-1.655,.303,1.501),(.31,1.36,1.616),(1.36,2.89,1.50)]:
 for y in [-.182,-.156]:box((a+c)*.5,y,z+.0007,c-a,.003,.006,chrome,.0006)
for z in [.653,.688]:
 box(.81,-.676,z,.598,.024,.002,chrome,.0005)
for x in [.571,1.049]:
 for n in range(11):
  t=.35+n*.245
  box(x+.045*cos(t),-.622,.756+.045*sin(t),.0016,.001,.003,cream,.00025)
for x in [-1.28,-.89]:
 box(x,-.364,.895,.006,.316,.02,steel,.002)
for j in range(11):
 box(-1.27+j*.036,-.352,.859,.012,.322,.005,steel,.001)
x=-1.102;y=-.128
pipe([(x,y,1.061),(x+.102,y,1.061),(x+.116,y,1.058),(x+.12,y,1.047),(x+.12,y,1.019)],.009,chrome,20)
cyl(x+.12,y,1.013,.012,.018,steel)
cyl(x+.125,y,.914,.017,.041,steel);cyl(x+.125,y,.954,.009,.044,chrome)
for h in [.926,.944,1.081,1.101]:
 cyl(x,y,h,.020,.002,chrome)
for h in [1.141,1.15,1.18]:
 cyl(x,y-.232,h,.0155,.001,chrome)
# A few real joints in stone, appliances and cabinet edges.
for x in [-1.658,-.488]:
 box(x,-.365,2.078,.0035,.025,1.164,black,.00045)
for z in [.975,1.219]:
 box(-2.108,-.613,z,.419,.0015,.0015,steel)
for i in range(7):
 box(-2.119+i*.008,-.614,.941,.005,.001,.004+i%3*.001,steel)
for i in range(5):
 box(-1.83+i*.014,-.619,1.207,.007,.002,.004,steel)
# The far wall, return window and built-in units supply off-camera reflections.
motion('V7 / room returns')
B(-3.39,.32,-6.12,-6.05,0,2.72,wall)
B(.32,3,-6.12,-6.05,2.38,2.72,wall)
B(.32,3,-6.12,-6.05,0,.14,wall)
for x in [.33,1.21,2.09,2.96]:
 box(x,-6.034,1.25,.049,.061,2.32,cream,.004)
B(-3.295,-1.51,-5.999,-5.654,.04,2.62,oak)
for j in range(4):
 x=-3.29+j*.44
 B(x,x+.433,-5.655,-5.631,.12,2.57,cream,.002)
for y in [-3.32,-2.70,-2.08,-1.46]:
 box(-3.234,y,1.13,.126,.56,1.8,oakh)
motion('V7 / foreground island',4.6,.8,scale=(1,1,.01))
B(.12,2.06,-3.55,-2.695,0,.87,oak,.004)
B(.07,2.11,-3.59,-2.65,.87,.915,cream,.006)
for j in range(4):
 x=.128+j*.48
 B(x,x+.475,-2.697,-2.669,.09,.845,cream,.002)
def ease(a):""")
# Details on the assembled case must stay hidden on the empty opening.
src=src.replace("motion('V7 / metal reveals and hardware')","motion('V7 / metal reveals and hardware',7.7,.2)")
src=src.replace('Opus-Kitchen.blend','Opus-V7.blend')
exec(compile(src,'story_v1.py','exec'))
