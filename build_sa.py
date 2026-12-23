import json,re,zipfile,unicodedata as ud,collections,csv
from pathlib import Path
base=Path('sa_data')
def norm(s):
    return ''.join(c for c in ud.normalize('NFKD',s.lower()) if c.isalnum()).translate(str.maketrans('ىة','يه'))
regions='الرياض|مكة المكرمة|المدينة المنورة|القصيم|الشرقية|عسير|تبوك|حائل|الحدود الشمالية|جازان|نجران|الباحة|الجوف'.split('|')
en='Riyadh|Makkah|Madinah|Qassim|Eastern|Asir|Tabuk|Hail|Northern Borders|Jazan|Najran|Baha|Jouf'.split('|')
pages=[7,25,31,36,43,49,55,59,64,67,71,75,78]
old=json.loads(zipfile.ZipFile('places.zip').read('SA'))
raw=json.loads((base/'cities.json').read_text('utf8'))
raw.extend([dict(city_id=-1,region_id=3,name_ar='وادي الفرع',name_en='Wadi Al Fara',center=[23.4829,39.8422]),dict(city_id=-2,region_id=5,name_ar='البيضاء',name_en='Al Bayda',center=[26.47116,49.79789])])
byid={x['city_id']:x for x in raw}
pick={'الدرعية':828,'الحريق':3158,'ضرماء':839,'المويه':2044,'بحرة':1882,'المهد':360,'بيشة':1514,'النماص':2519,'الحرجة':3383,'الفرشة':3330,'ضباء':1947,'العويقيلة':2215,'الحرث':3633,'جزر فرسان':3571,'فيفا':3446,'خباش':3389,'القرى':1465}
gov={}
for i,line in enumerate((base/'governorates.txt').read_text('utf8').splitlines(),1):
    for j,a in enumerate(line.split('|')):
        x,=[x for x in raw if x['region_id']==i and (x['city_id']==pick[a] if a in pick else norm(x['name_ar'])==norm(a))]
        gov[x['city_id']]=(a,j)
assert len(gov)==154
aliases={'صبيا':'صبياء','الأحساء':'الإحساء','الغاط':'Al Ghaat|Ghat|Al Ghāţ','محايل':'محايل عسير','الأسياح':'الاسياح','المدينة المنورة':'المدينة','مكة المكرمة':'مكة','أحد المسارحة':'احد المسارحه','بلجرشي':'بالجرشي','جازان':'جيزان','وادي الدواسر':'وادي الدواسر','ضرماء':'ضرما','المهد':'مهد الذهب','الوجه':'الوجه','عنيزة':'Unaizah','الطائف':'Taif','بريدة':'Buraydah'}
rows={};alt={};used=set();report=[]
counts=collections.Counter(norm(x['name_ar']) for x in raw)
remaining=dict(old)
def dist(p,q):return ((p[0]-q[0])**2+(p[1]-q[1])**2)**.5
for k in list(gov)+[k for k in byid if k not in gov]:
    x=byid[k];i=x['region_id']-1
    ar,j=gov.get(k,(x['name_ar'].strip(),None))
    eng=x['name_en'].strip()
    point=x['center']+['Asia/Riyadh']
    candidates=[(dist(p,point),key) for key,(name,p) in remaining.items() if dist(p,point)<.20 and (norm(name)==norm(ar) or norm(eng)==norm(key) or norm(name) in [norm(a) for a in [x["name_ar"],*aliases.get(ar,"").split("|")]] or (dist(p,point)<.027 and not any('ء'<=c<='ي' for c in name) and j is not None))]
    extra=[x['name_ar'],eng]
    if j is not None: extra.extend(aliases.get(ar,'').split('|'))
    if candidates:
        distance,eng=min(candidates)
        name,p=remaining.pop(eng)
        extra.extend([name,eng])
        if distance>.035:print('review',ar,name,eng,distance)
    if j is None and (counts[norm(ar)]>1 or ar in used):
        ar+=f' ({regions[i]})'
    if ar in used:ar+=f' #{k}'
    if eng in rows or eng in remaining or not eng:eng+=f' ({en[i]} #{k})'
    assert ar not in used and eng not in rows
    used.add(ar)
    rows[eng]=[ar,point]
    alt[eng]=list(dict.fromkeys(e for e in extra if e and e not in (ar,eng)))
    if j is not None:
        report.append([regions[i],'محافظة' if j else 'مقر الإمارة',ar,eng,pages[i],*point[:2], 'نقطة تقريبية عند مطار الملك فهد' if k==-2 else ''])
print('unmapped',len(remaining),[v[0] for v in remaining.values()])
for eng,(ar,point) in remaining.items():
    ar={'Sulţānah':'سلطانة','Ad Dawādimī':'الدوادمي','Ţurayf':'طريف','King Faisal Military City':'مدينة الملك فيصل العسكرية','Al Badā’i‘ al Wusţá':'البدائع الوسطى','Ḥawṭah Banī Tamīm':'حوطة بني تميم','Şāmitah':'صامطة','Al ‘Aqīq':'العقيق','Al Baţţālīyah':'البطالية','Al Majāridah':'المجاردة','Tanūmah':'تنومة','Al Ju‘aymah':'الجعيمة','Tabālah':'تبالة','Al Ḩulwah':'الحلوة','Shaybah':'شيبة','Al Munayzilah':'المنيزلة','King Abdullah City':'مدينة الملك عبدالله الاقتصادية','Al Jubayl (06)':'الجبيل (الأحساء)','Al Jarādīyah':'الجرادية','Julayjilah':'جليجلة','Alrmtheiah':'الرمثية'}.get(ar,ar)
    if ar in used:ar+=' ('+eng+')'
    rows[eng]=[ar,point];used.add(ar)
assert len(used)==len(rows) and set(old)<=rows.keys()
rows={k:rows[k] for k in dict.fromkeys([*old,*rows])}
(base/'directory.json').write_text(json.dumps([rows,alt],ensure_ascii=False,separators=(',',':')),'utf8')
with open(base/'check.csv','w',encoding='utf-8-sig',newline='') as f:
    writer=csv.writer(f);writer.writerow(['المنطقة','التصنيف','الاسم','مفتاح التطبيق','صفحة PDF','خط العرض','خط الطول','ملاحظة']);writer.writerows(report)



