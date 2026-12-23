"""Automatic location. Coordinates stay local and are reduced to a city."""
import asyncio,json,math,urllib.request,zipfile
from pathlib import Path
from zoneinfo import ZoneInfo
import tzlocal

def pc_zone():
    try:
        return tzlocal.reload_localzone().key
    except (ValueError,KeyError,OSError,AttributeError):
        return None

async def _fix():
    # Only Windows offers this service. Elsewhere the import fails and the caller asks first.
    from winrt.windows.devices.geolocation import Geolocator
    device=Geolocator()
    fix=await asyncio.wait_for(device.get_geoposition_async(),12)
    if fix.coordinate.accuracy>75000:
        raise ValueError("Location too imprecise")
    point=fix.coordinate.point.position
    return point.latitude,point.longitude

def windows_fix():
    from winrt.runtime import init_apartment,uninit_apartment,ApartmentType
    init_apartment(ApartmentType.MULTI_THREADED)
    try:
        return asyncio.run(_fix())
    finally:
        uninit_apartment()

def network_fix():
    url='https://ipwho.is/?fields=success,country_code,city,latitude,longitude,timezone.id'
    with urllib.request.urlopen(url,timeout=7) as response:
        data=json.loads(response.read(8192))
    if not data.get('success') or not data.get('country_code'):
        raise ValueError("No IP location")
    return data['latitude'],data['longitude'],data['country_code'],data.get('city')

def nearest(lat,lon,code=None,name=None):
    if not (-90<=lat<=90 and -180<=lon<=180) or (lat==0 and lon==0):
        raise ValueError("Invalid fix")
    best=None
    with zipfile.ZipFile(Path(__file__).with_name('places.zip')) as z:
        for cc,_,country in json.loads(z.read('index')):
            if code and code!=cc:continue
            for city,(_,point) in json.loads(z.read(cc)).items():
                if not point:continue
                y,x,zone=point
                if abs(y-lat)>1.0:continue
                d=math.sin(math.radians(y-lat)/2)**2+math.cos(math.radians(y))*math.cos(math.radians(lat))*math.sin(math.radians(x-lon)/2)**2
                if name and city.casefold()==name.casefold() and d<0.000009:d=0
                if best is None or d<best[0]:best=(d,cc,country,city,zone)
    if not best or best[0]>0.00006:raise ValueError("No nearby city")
    _,cc,country,city,zone=best
    ZoneInfo(zone)
    return dict(country=country,city=city,pc_zone=pc_zone() or zone)

def detect(allow_ip=False,ip_only=False):
    if not ip_only:
        try:
            return dict(nearest(*windows_fix()),location_source="windows")
        except Exception:
            if not allow_ip:raise
    if allow_ip:
        return dict(nearest(*network_fix()),location_source="ip")
    raise PermissionError()
