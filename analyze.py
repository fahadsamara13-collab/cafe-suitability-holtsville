import requests, json, math
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap

CENTER=(40.81538,-73.04511)  # Holtsville, NY (user-supplied coordinates)
R=5000
q=f"""
[out:json][timeout:60];
(
  node["amenity"~"cafe|restaurant|fast_food|school|pharmacy|bank|library"](around:{R},{CENTER[0]},{CENTER[1]});
  way["amenity"~"cafe|restaurant|fast_food|school|pharmacy|bank|library"](around:{R},{CENTER[0]},{CENTER[1]});
  node["shop"~"supermarket|convenience"](around:{R},{CENTER[0]},{CENTER[1]});
  way["shop"~"supermarket|convenience"](around:{R},{CENTER[0]},{CENTER[1]});
  node["highway"="bus_stop"](around:{R},{CENTER[0]},{CENTER[1]});
  way["highway"~"primary|secondary|tertiary"](around:{R},{CENTER[0]},{CENTER[1]});
);
out center tags;
"""
r=requests.post('https://overpass-api.de/api/interpreter',data={'data':q},timeout=90,
 headers={'User-Agent':'GIS-portfolio-project/1.0'})
r.raise_for_status()
els=r.json()['elements']
json.dump(els,open('osm_raw.json','w'))

def xy(lat,lon):
    return ((lon-CENTER[1])*111320*math.cos(math.radians(CENTER[0])),
            (lat-CENTER[0])*110540)

cafes=[]; anchors=[]; roads=[]; road_pts=[]
for e in els:
    t=e.get('tags',{})
    if 'highway' in t and e['type']=='way':
        roads.append(e)
        continue
    lat=e.get('lat',e.get('center',{}).get('lat')); lon=e.get('lon',e.get('center',{}).get('lon'))
    if lat is None: continue
    p=xy(lat,lon); name=t.get('name','')
    if t.get('amenity')=='cafe': cafes.append((p,name,lat,lon))
    else: anchors.append((p,name,t.get('amenity') or t.get('shop') or t.get('highway'),lat,lon))

# road geometry needs node coords: second query for way geometry
q2=f'[out:json][timeout:60];way["highway"~"primary|secondary|tertiary"](around:{R},{CENTER[0]},{CENTER[1]});out geom;'
import time; time.sleep(3)
r2=None
for url in ['https://overpass.kumi.systems/api/interpreter','https://overpass-api.de/api/interpreter']:
    try:
        r2=requests.post(url,data={'data':q2},timeout=90,
         headers={'User-Agent':'GIS-portfolio-project/1.0'})
        if r2.status_code==200 and r2.text.strip().startswith('{'): break
        print('overpass retry',url,r2.status_code,r2.text[:120])
    except Exception as ex:
        print('overpass error',url,ex)
road_lines=[]
for e in r2.json()['elements']:
    pts=[xy(g['lat'],g['lon']) for g in e.get('geometry',[])]
    if len(pts)>1:
        road_lines.append((pts,e.get('tags',{}).get('name','')))
        road_pts.extend(pts[::2])
road_pts=np.array(road_pts) if road_pts else np.zeros((0,2))

# scoring grid
xs=np.arange(-4500,4501,150); ys=np.arange(-4500,4501,150)
GX,GY=np.meshgrid(xs,ys)
pts=np.column_stack([GX.ravel(),GY.ravel()]).astype(float)
def kde(sources,sigma):
    if not len(sources): return np.zeros(len(pts))
    s=np.array([a[0] for a in sources],float)
    d2=((pts[:,None,:]-s[None,:,:])**2).sum(-1)
    return np.exp(-d2/(2*sigma**2)).sum(1)
def mindist(sources):
    s=np.array(sources,float)
    return np.sqrt(((pts[:,None,:]-s[None,:,:])**2).sum(-1)).min(1)

demand=kde(anchors,700)
demand/=demand.max() if demand.max() else 1
comp=kde(cafes,600); comp/=comp.max() if comp.max() else 1
droad=mindist(road_pts) if len(road_pts) else np.full(len(pts),9999)
road_score=np.exp(-droad/400)
dist_center=np.sqrt((pts**2).sum(1))
score=0.55*demand+0.30*road_score-0.35*comp
score[dist_center>4500]=np.nan
S=score.reshape(GX.shape)

# top sites, min separation 900m
order=np.argsort(-np.nan_to_num(score,nan=-9))
sites=[]
for i in order:
    p=pts[i]
    if all(np.hypot(*(p-s[0]))>900 for s in sites):
        lat=CENTER[0]+p[1]/110540
        lon=CENTER[1]+p[0]/(111320*math.cos(math.radians(CENTER[0])))
        # nearest named road point
        sites.append((p,float(score[i]),lat,lon))
    if len(sites)==3: break

stats={'center':CENTER,'radius_m':R,'cafes':len(cafes),'demand_anchors':len(anchors),
 'road_segments':len(road_lines),
 'cafe_names':[c[1] for c in cafes if c[1]][:30],
 'top_sites':[{'rank':i+1,'score':round(s[1],3),'lat':round(s[2],5),'lon':round(s[3],5)} for i,s in enumerate(sites)],
 'weights':{'demand_anchors':0.55,'main_road_proximity':0.30,'existing_cafe_competition':-0.35}}
json.dump(stats,open('results.json','w'),indent=2,ensure_ascii=False)
print(json.dumps(stats,indent=2,ensure_ascii=False))

# map
fig,ax=plt.subplots(figsize=(12,10),dpi=200)
fig.patch.set_facecolor('#0b1d2e'); ax.set_facecolor('#0b1d2e')
cmap=LinearSegmentedColormap.from_list('suit',['#0b1d2e','#14586b','#17a398','#f4d35e','#ee6c4d'])
cf=ax.contourf(GX,GY,S,levels=40,cmap=cmap,alpha=0.92)
for pts_line,name in road_lines:
    a=np.array(pts_line); ax.plot(a[:,0],a[:,1],color='white',lw=0.7,alpha=0.35)
if anchors:
    a=np.array([x[0] for x in anchors]); ax.scatter(a[:,0],a[:,1],s=14,color='#9be7ff',alpha=0.75,label=f'Demand anchors ({len(anchors)})')
if cafes:
    a=np.array([x[0] for x in cafes]); ax.scatter(a[:,0],a[:,1],s=90,marker='x',color='#ff5d5d',lw=2,label=f'Existing cafés ({len(cafes)})')
for i,s in enumerate(sites):
    ax.scatter(*s[0],s=420,marker='*',color='#ffd166',edgecolor='black',zorder=6)
    ax.annotate(f'Site {i+1}',s[0],xytext=(10,10),textcoords='offset points',
                color='white',fontsize=13,weight='bold',
                bbox=dict(boxstyle='round,pad=0.3',fc='black',alpha=0.55,ec='none'))
ax.scatter(0,0,s=70,color='white',marker='o',edgecolor='black',zorder=6)
ax.annotate('Holtsville', (0,0), xytext=(8,-18),textcoords='offset points',color='white',fontsize=11)
ax.set_xlim(-4600,4600); ax.set_ylim(-4600,4600); ax.set_aspect('equal')
ax.set_xticks([]); ax.set_yticks([])
for sp in ax.spines.values(): sp.set_visible(False)
ax.set_title('Where should a new café open in Holtsville, NY?\nGIS suitability analysis — demand, road access & competition',
             color='white',fontsize=17,weight='bold',pad=18,loc='left')
cb=fig.colorbar(cf,ax=ax,shrink=0.75,pad=0.02); cb.set_label('Suitability score',color='white')
cb.ax.tick_params(colors='white'); cb.outline.set_edgecolor('white')
leg=ax.legend(loc='lower left',facecolor='#102a3f',edgecolor='none',labelcolor='white',fontsize=10)
fig.text(0.01,0.01,'Data: OpenStreetMap contributors  •  Method: weighted overlay (demand 55% + roads 30% − café competition 35%)',
         color='#bcd6e8',fontsize=9)
plt.tight_layout(rect=[0,0.03,1,1])
plt.savefig('cafe_suitability_holtsville.png',facecolor=fig.get_facecolor())
print('saved cafe_suitability_holtsville.png')
