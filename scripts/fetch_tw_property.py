#!/usr/bin/env python3
"""
Taiwan Real Estate Geocoder & Surrounding Amenity Collector
===========================================================
1. Geocodes Taiwan addresses using the official MOI NLSC Map Cloud
   (內政部國土測繪中心測繪雲 maps.nlsc.gov.tw) for exact household-registration
   doorplate WGS84 coordinates + cadastral section (地段 / 村里).
2. Collects nearby real-estate amenities within:
   - Near-range (default 500m): parks, bus stops, convenience stores,
     supermarkets, schools, clinics.
   - Anchor-range (default 900m): MRT / railway stations & major parks.
   Combines NLSC Open APIs (MarkBufferAnlys) + OpenStreetMap Overpass API
   (zero API key required!) and optional Google Places API if available.
"""

import argparse
import asyncio
import json
import math
import os
import re
import shutil
import unicodedata
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from playwright.async_api import async_playwright


def normalize_tw_addr(s: str) -> str:
    s = unicodedata.normalize("NFKC", s or "")
    s = s.replace("臺", "台").replace(" ", "").replace("\t", "")
    zh_nums = {"一段": "1段", "二段": "2段", "三段": "3段", "四段": "4段",
               "五段": "5段", "六段": "6段", "七段": "7段", "八段": "8段", "九段": "9段"}
    for k, v in zh_nums.items():
        s = s.replace(k, v)
    return s


def haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def bearing_deg(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dl = math.radians(lon2 - lon1)
    x = math.sin(dl) * math.cos(p2)
    y = math.cos(p1) * math.sin(p2) - math.sin(p1) * math.cos(p2) * math.cos(dl)
    return (math.degrees(math.atan2(x, y)) + 360.0) % 360.0


def walk_minutes(dist_m: float) -> int:
    # Realistic urban walking estimate: 1.25x street detour factor @ 75 m/min
    return max(1, round((dist_m * 1.25) / 75.0))


def find_chrome() -> str | None:
    for cand in ("/usr/bin/google-chrome", "/usr/bin/chromium", "/usr/bin/chromium-browser"):
        if os.path.exists(cand):
            return cand
    return shutil.which("google-chrome") or shutil.which("chromium")


async def geocode_nlsc(address: str) -> dict:
    """Resolve exact Taiwan doorplate WGS84 coordinates via NLSC Map Cloud."""
    norm_target = normalize_tw_addr(address)
    launch_kwargs = dict(headless=True, args=["--no-sandbox"])
    chrome = find_chrome()
    if chrome:
        launch_kwargs["executable_path"] = chrome

    query_xmls: list[str] = []

    async with async_playwright() as p:
        browser = await p.chromium.launch(**launch_kwargs)
        page = await browser.new_page(viewport={"width": 1280, "height": 800})

        async def on_resp(r):
            if "api.nlsc.gov.tw/MapSearch/QuerySearch" in r.url and r.status == 200:
                try:
                    query_xmls.append(await r.text())
                except Exception:
                    pass

        page.on("response", on_resp)
        await page.goto("https://maps.nlsc.gov.tw/T09/mobilemap.action", wait_until="domcontentloaded", timeout=30000)
        await page.wait_for_selector("#qt-topMenu-lucene", timeout=15000)
        await page.wait_for_timeout(1000)
        await page.evaluate("document.querySelectorAll('.modal, .modal-backdrop').forEach(e => e.style.display = 'none')")

        inp = page.locator("#qt-topMenu-lucene")
        await inp.click()
        await inp.fill(address)
        try:
            await page.wait_for_selector(".ui-menu-item", state="visible", timeout=6000)
        except Exception:
            await page.wait_for_timeout(1500)

        items = page.locator(".ui-menu-item")
        cnt = await items.count()
        chosen_idx = 0
        if cnt > 0:
            best_score = -1
            for i in range(cnt):
                txt = (await items.nth(i).inner_text()).strip()
                nt = normalize_tw_addr(txt)
                score = 0
                if norm_target in nt:
                    score += 100
                m_num = re.search(r"(\d+號(?:之\d+)?)$", norm_target)
                if m_num and nt.endswith(m_num.group(1)):
                    score += 60
                if "巷" not in norm_target and "巷" in nt:
                    score -= 40
                if "弄" not in norm_target and "弄" in nt:
                    score -= 30
                if score > best_score:
                    best_score = score
                    chosen_idx = i
            await items.nth(chosen_idx).click()
        else:
            await inp.press("Enter")

        try:
            await page.wait_for_selector(".js-qt-search-row", timeout=8000)
        except Exception:
            await page.wait_for_timeout(2500)

        rows = await page.evaluate("""() => {
            return [...document.querySelectorAll('.js-qt-search-row')].map(el => ({
                name: el.getAttribute('data-name') || el.innerText.trim(),
                lon: parseFloat(el.getAttribute('data-lon') || 'NaN'),
                lat: parseFloat(el.getAttribute('data-lat') || 'NaN'),
                type: el.getAttribute('data-type') || '',
                citycode: el.getAttribute('data-citycode') || '',
                key: el.getAttribute('data-key') || '',
                remark: (el.getAttribute('data-remark') || '').trim(),
            }));
        }""")
        await browser.close()

    # Prefer parsed XML items if present
    candidates = []
    for xml_txt in query_xmls:
        try:
            root = ET.fromstring(xml_txt)
            for item in root.findall(".//ITEM"):
                loc = (item.findtext("LOCATION") or "").strip()
                if "," in loc:
                    lon_s, lat_s = loc.split(",", 1)
                    candidates.append({
                        "matched_address": (item.findtext("CONTENT") or "").strip(),
                        "lon": float(lon_s),
                        "lat": float(lat_s),
                        "key": (item.findtext("KEY") or "").strip(),
                        "remark": (item.findtext("REMARK") or "").strip(),
                        "source": "NLSC 內政部國土測繪圖資服務雲",
                    })
        except Exception:
            pass

    if not candidates:
        for r in rows:
            if not math.isnan(r["lat"]) and not math.isnan(r["lon"]):
                candidates.append({
                    "matched_address": r["name"],
                    "lon": r["lon"],
                    "lat": r["lat"],
                    "key": f"{r['citycode']},{r['type']},{r['key']}",
                    "remark": r["remark"],
                    "source": "NLSC 內政部國土測繪圖資服務雲",
                })

    if not candidates:
        raise RuntimeError(f"NLSC could not resolve address: {address}")

    # Pick closest normalized match
    def cand_score(c):
        nt = normalize_tw_addr(c["matched_address"])
        s = 0
        if "ADDRESS" in c["key"] or "門牌" in c["remark"]:
            s += 50
        m_num = re.search(r"(\d+號(?:之\d+)?)$", norm_target)
        if m_num and nt.endswith(m_num.group(1)):
            s += 60
        if "巷" not in norm_target and "巷" in nt:
            s -= 40
        return s

    candidates.sort(key=cand_score, reverse=True)
    best = candidates[0]
    best["input_address"] = address
    return best


def fetch_nlsc_admin(lat: float, lon: float) -> dict:
    url = f"https://api.nlsc.gov.tw/other/TownVillagePointQuery/{lon:.6f}/{lat:.6f}/4326"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=10) as r:
            root = ET.fromstring(r.read().decode("utf-8"))
        return {
            "county": (root.findtext("ctyName") or "").strip(),
            "town": (root.findtext("townName") or "").strip(),
            "village": (root.findtext("villageName") or "").strip(),
            "land_section": (root.findtext("sectName") or "").strip(),
            "land_section_code": (root.findtext("sectCode") or "").strip(),
        }
    except Exception:
        return {}


def fetch_nlsc_mark_buffer(category: str, lat: float, lon: float, radius_m: int) -> list[dict]:
    url = f"https://api.nlsc.gov.tw/other/MarkBufferAnlys/{category}/{lon:.6f}/{lat:.6f}/{radius_m}"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=10) as r:
            body = r.read().decode("utf-8", errors="replace")
        if body.strip().startswith("["):
            return json.loads(body)
    except Exception:
        pass
    return []


def fetch_osm_overpass(lat: float, lon: float, near_radius: int, anchor_radius: int) -> list[dict]:
    q = (
        f'[out:json][timeout:20];('
        f'node["railway"~"station|subway_entrance"](around:{anchor_radius},{lat},{lon});'
        f'node["highway"="bus_stop"](around:{near_radius},{lat},{lon});'
        f'way["leisure"="park"](around:{near_radius},{lat},{lon});'
        f'node["leisure"="park"](around:{near_radius},{lat},{lon});'
        f'node["shop"~"convenience|supermarket"](around:{near_radius},{lat},{lon});'
        f'way["shop"="supermarket"](around:{near_radius},{lat},{lon});'
        f'way["amenity"="school"](around:{near_radius},{lat},{lon});'
        f'way["amenity"="hospital"](around:{anchor_radius},{lat},{lon});'
        f');out center;'
    )

    endpoints = [
        "https://overpass.kumi.systems/api/interpreter",
        "https://overpass.kumi.systems/api/interpreter",
        "https://overpass-api.de/api/interpreter",
        "https://overpass.private.coffee/api/interpreter",
    ]
    data = None
    for ep in endpoints:
        try:
            req = urllib.request.Request(
                ep,
                data=urllib.parse.urlencode({"data": q}).encode("utf-8"),
                headers={"User-Agent": "realestate-3d-cinema/1.0"},
            )
            with urllib.request.urlopen(req, timeout=25) as r:
                txt = r.read().decode("utf-8", errors="replace")
            if txt.strip().startswith("{"):
                data = json.loads(txt)
                break
        except Exception:
            continue

    if not data:
        return []

    pois = []
    for el in data.get("elements", []):
        tags = el.get("tags", {})
        elat = el.get("lat") or (el.get("center") or {}).get("lat")
        elon = el.get("lon") or (el.get("center") or {}).get("lon")
        if elat is None or elon is None:
            continue

        raw_name = (tags.get("name:zh-Hant") or tags.get("name:zh") or tags.get("name") or tags.get("brand") or "").strip()
        if not raw_name:
            continue

        cat = None
        if tags.get("railway") == "station" or tags.get("station") == "subway":
            cat = "mrt"
            if "捷運" not in raw_name and "車站" not in raw_name:
                raw_name = f"捷運{raw_name}" if raw_name.endswith("站") else f"捷運{raw_name}站"
        elif tags.get("railway") == "subway_entrance":
            # Only keep if station name isn't separately available; tag for dedupe
            continue
        elif tags.get("highway") == "bus_stop" or tags.get("public_transport") == "platform":
            cat = "bus"
            if not raw_name.endswith("站"):
                raw_name = f"公車 {raw_name}站"
            elif not raw_name.startswith("公車"):
                raw_name = f"公車 {raw_name}"
        elif tags.get("leisure") == "park":
            cat = "park"
        elif tags.get("shop") == "convenience":
            cat = "convenience"
            brand = tags.get("brand", "")
            if any(k in (raw_name + brand) for k in ("7-Eleven", "7-ELEVEN", "統一超商")):
                raw_name = "7-ELEVEN 超商"
            elif "FamilyMart" in raw_name or "全家" in raw_name:
                raw_name = "全家便利商店"
            elif "Hi-Life" in raw_name or "萊爾富" in raw_name:
                raw_name = "萊爾富超商"
            elif "OK" in raw_name:
                raw_name = "OK 超商"
        elif tags.get("shop") == "supermarket" or tags.get("amenity") == "marketplace":
            cat = "supermarket"
        elif tags.get("amenity") == "school":
            cat = "school"
        elif tags.get("amenity") == "hospital":
            cat = "medical"

        if not cat:
            continue

        d = round(haversine_m(lat, lon, elat, elon))
        pois.append({
            "name": raw_name,
            "category": cat,
            "lat": round(elat, 6),
            "lon": round(elon, 6),
            "dist_m": d,
            "walk_min": walk_minutes(d),
            "bearing": round(bearing_deg(lat, lon, elat, elon), 1),
            "source": "OSM",
        })
    return pois


def deduplicate_and_curate(all_pois: list[dict], near_radius: int, max_highlights: int = 8) -> tuple[list[dict], list[dict]]:
    # Deduplicate by normalized (category, base_name) keeping the nearest instance
    def base_key(p):
        n = p["name"]
        if p["category"] == "mrt":
            m = re.match(r"^(捷運[^0-9A-Za-z\s出]+站)", n)
            if m:
                return ("mrt", m.group(1))
        if p["category"] == "convenience":
            for b in ("7-ELEVEN", "全家", "萊爾富", "OK"):
                if b in n:
                    return ("convenience", b)
        if p["category"] == "bus":
            clean = re.sub(r"^(公車\s*)|(\(往.*\))|(公車站)$", "", n).strip()
            return ("bus", clean)
        if p["category"] == "school":
            clean = re.sub(r"^(新北市立|臺北市立|台北市立|私立)|國民", "", n).strip()
            return ("school", clean)
        return (p["category"], re.sub(r"\s+", "", n))

    best_by_key: dict[tuple, dict] = {}
    for p in sorted(all_pois, key=lambda x: x["dist_m"]):
        k = base_key(p)
        if k not in best_by_key:
            best_by_key[k] = p

    deduped = sorted(best_by_key.values(), key=lambda x: x["dist_m"])
    for p in deduped:
        p["tier"] = f"near_{near_radius}m" if p["dist_m"] <= near_radius else "anchor_far"

    # Realtor highlight priority quotas: guarantee MRT + School (學區) + Park + Convenience + Bus + Supermarket
    quotas = [
        ("mrt", 2),
        ("school", 2),
        ("park", 2),
        ("convenience", 1),
        ("bus", 1),
        ("supermarket", 1),
        ("medical", 1),
    ]
    highlights = []
    used = set()

    for cat, limit in quotas:
        cands = [p for p in deduped if p["category"] == cat]
        if cat == "school":
            # Strictly prioritize 國小 / 國中 / 高中 over 幼兒園, and skip 附幼 if parent school exists
            cands = [c for c in cands if "幼兒園" not in c["name"] and "附幼" not in c["name"]] or cands
            cands.sort(key=lambda x: (0 if any(k in x["name"] for k in ("國小", "國民小學", "國中", "國民中學", "高中")) else 1, x["dist_m"]))
        if cat == "supermarket":
            cands.sort(key=lambda x: (0 if any(k in x["name"] for k in ("全聯", "家樂福", "大潤發")) else 1, x["dist_m"]))
        if cat == "park":
            cands.sort(key=lambda x: (0 if "公園" in x["name"] else 1, x["dist_m"]))
        count = 0
        for c in cands:
            uid = (c["category"], c["name"])
            if uid in used:
                continue
            highlights.append(c)
            used.add(uid)
            count += 1
            if count >= limit or len(highlights) >= max_highlights:
                break
        if len(highlights) >= max_highlights:
            break

    # Assign display timing windows across 30s timeline:
    # - Act 2 (near_300m): staggered fade-in during 8.5s..20s
    # - Act 3 (anchor_far): fade-in during 18.5s..27.2s
    near_tier = f"near_{near_radius}m"
    near_list = sorted([h for h in highlights if h["tier"] == near_tier], key=lambda x: x["dist_m"])
    far_list = sorted([h for h in highlights if h["tier"] != near_tier], key=lambda x: x["dist_m"])

    for idx, h in enumerate(near_list):
        h["show_start_s"] = round(8.5 + idx * 1.5, 1)
        h["show_end_s"] = 27.2
    for idx, h in enumerate(far_list):
        h["show_start_s"] = round(18.5 + idx * 1.5, 1)
        h["show_end_s"] = 27.2

    return highlights, deduped


def main():
    parser = argparse.ArgumentParser(description="Geocode Taiwan address via NLSC (or accept direct GPS coords) & fetch 300m/900m amenities")
    parser.add_argument("--address", default="", help="Taiwan full address (e.g. 新北市三重區三和路四段276號)")
    parser.add_argument("--coords", default="", help="Direct WGS84 coordinates 'lat,lon' (e.g. 25.077253,121.485319)")
    parser.add_argument("--lat", type=float, default=None, help="Direct WGS84 latitude")
    parser.add_argument("--lon", type=float, default=None, help="Direct WGS84 longitude")
    parser.add_argument("--title", default="", help="Optional property/community marketing title")
    parser.add_argument("--near-radius", type=int, default=300, help="Near-range amenity radius in meters (default: 300)")
    parser.add_argument("--anchor-radius", type=int, default=900, help="Far anchor radius for MRT/hospitals/schools in meters (default: 900)")
    parser.add_argument("--max-highlights", type=int, default=7, help="Number of curated highlights to label in video")
    parser.add_argument("--out", required=True, help="Output JSON path (e.g. ./work/property_pois.json)")
    args = parser.parse_args()

    if args.coords:
        parts = [p.strip() for p in args.coords.replace("，", ",").split(",")]
        if len(parts) != 2:
            raise SystemExit("ERROR: --coords must be 'lat,lon' (e.g. 25.077253,121.485319)")
        args.lat, args.lon = float(parts[0]), float(parts[1])

    if args.lat is not None and args.lon is not None:
        lat, lon = args.lat, args.lon
        print(f"[1/3] Using direct WGS84 coordinates: lat={lat:.6f}, lon={lon:.6f}", flush=True)
        admin = fetch_nlsc_admin(lat, lon)
        matched_addr = args.address or f"{admin.get('county','')}{admin.get('town','')}{admin.get('village','')} ({lat:.6f}, {lon:.6f})".strip()
        geo = {
            "input_address": args.address or f"{lat:.6f}, {lon:.6f}",
            "matched_address": matched_addr,
            "lat": lat,
            "lon": lon,
            "source": "直接坐標輸入 + NLSC 行政段籍反查",
        }
    elif args.address:
        print(f"[1/3] Querying 內政部國土測繪圖資服務雲 (NLSC) for: {args.address}", flush=True)
        geo = asyncio.run(geocode_nlsc(args.address))
        lat, lon = geo["lat"], geo["lon"]
        admin = fetch_nlsc_admin(lat, lon)
    else:
        raise SystemExit("ERROR: Provide either --address or --coords / --lat & --lon.")

    print(f"  -> Matched: {geo['matched_address']}", flush=True)
    print(f"  -> WGS84:   lat={lat:.6f}, lon={lon:.6f}", flush=True)
    if admin:
        print(f"  -> Admin:   {admin.get('county')}{admin.get('town')} {admin.get('village')} ({admin.get('land_section')})", flush=True)

    print(f"[2/3] Collecting amenities (near={args.near_radius}m, anchor={args.anchor_radius}m)...", flush=True)
    all_pois: list[dict] = []

    # Source A: NLSC Official MarkBufferAnlys (edu up to max(near, 500m) to guarantee school district coverage)
    edu_radius = max(args.near_radius, 500)
    for edu in fetch_nlsc_mark_buffer("edu", lat, lon, edu_radius):
        elat, elon = float(edu["lat"]), float(edu["lon"])
        d = round(haversine_m(lat, lon, elat, elon))
        name = (edu.get("sname") or edu.get("name") or "").strip()
        if name:
            all_pois.append({
                "name": name,
                "category": "school",
                "lat": round(elat, 6),
                "lon": round(elon, 6),
                "dist_m": d,
                "walk_min": walk_minutes(d),
                "bearing": round(bearing_deg(lat, lon, elat, elon), 1),
                "source": "NLSC文教",
            })

    for med in fetch_nlsc_mark_buffer("med", lat, lon, args.near_radius):
        elat, elon = float(med["lat"]), float(med["lon"])
        name = (med.get("sname") or med.get("name") or "").strip()
        if name and any(k in name for k in ("醫院", "診所", "衛生所", "醫療")):
            d = round(haversine_m(lat, lon, elat, elon))
            all_pois.append({
                "name": name,
                "category": "medical",
                "lat": round(elat, 6),
                "lon": round(elon, 6),
                "dist_m": d,
                "walk_min": walk_minutes(d),
                "bearing": round(bearing_deg(lat, lon, elat, elon), 1),
                "source": "NLSC醫療",
            })

    # Source B: OpenStreetMap Overpass API
    osm_pois = fetch_osm_overpass(lat, lon, args.near_radius, args.anchor_radius)
    all_pois.extend(osm_pois)

    highlights, deduped = deduplicate_and_curate(all_pois, args.near_radius, args.max_highlights)

    print(f"[3/3] Found {len(deduped)} unique POIs -> curated {len(highlights)} highlights:", flush=True)
    for h in highlights:
        print(f"  - [{h['category']:11s}] {h['name']} ({h['dist_m']}m / 步行約{h['walk_min']}分, {h['tier']}, show {h['show_start_s']}s-{h['show_end_s']}s)", flush=True)

    result = {
        "property": {
            "title": args.title or args.address,
            "input_address": args.address,
            "matched_address": geo["matched_address"],
            "lat": lat,
            "lon": lon,
            "ground_h": 22.0,  # Taiwan urban basin default WGS84 ellipsoid height (~5m MSL + 17m geoid)
            "source": geo["source"],
            "admin": admin,
        },
        "radii": {
            "near_m": args.near_radius,
            "anchor_m": args.anchor_radius,
        },
        "highlights": highlights,
        "all_pois": deduped,
    }

    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    print(f"[DONE] Saved {args.out}")


if __name__ == "__main__":
    main()
