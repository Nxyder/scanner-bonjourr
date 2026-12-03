import asyncio
import aiohttp
import json
import os
import sys

BASE_URL = "https://medias.bonjourr.fr/videos/pixabay/{}/1440x900.webm"
START_ID = 1
END_ID = 250000
CONCURRENCY_LIMIT = 40
CHUNK_SIZE = 5000

# Plak hier jouw Google Apps Script Web-app URL (eindigend op /exec)
GOOGLE_SCRIPT_URL = "https://script.google.com/macros/s/AKfycbwE5akL7aU123kH889vGo_Njqf1f7bpL5h3LdlgQK1VDUWP2ID5aYQo3-nZifU5ZK-Obw/exec"
LOCAL_FILE = "werkende_ids.json"

async def update_cloud_storage(session, working_ids):
    working_ids.sort()
    payload = {
        "base_url": BASE_URL,
        "total": len(working_ids),
        "ids": working_ids
    }
    try:
        async with session.post(GOOGLE_SCRIPT_URL, json=payload, timeout=25) as response:
            if response.status == 200:
                res_json = await response.json()
                print(f"[GOOGLE DRIVE] Opgeslagen! Status: {res_json.get('status')} | Totaal ID's: {len(working_ids)}")
            else:
                print(f"[GOOGLE DRIVE] Fout bij updaten (Status {response.status})")
    except Exception as e:
        print(f"[GOOGLE DRIVE] Verbindingsfout: {e}")

async def check_url(session, video_id, semaphore, working_ids_set):
    url = BASE_URL.format(video_id)
    async with semaphore:
        try:
            async with session.head(url, timeout=5) as response:
                if response.status == 200:
                    print(f"[WERKT] ID {video_id}")
                    working_ids_set.add(video_id)
        except Exception:
            pass

async def main():
    semaphore = asyncio.Semaphore(CONCURRENCY_LIMIT)
    connector = aiohttp.TCPConnector(limit_per_host=CONCURRENCY_LIMIT)
    
    working_ids_set = set()
    
    if os.path.exists(LOCAL_FILE):
        try:
            with open(LOCAL_FILE, "r") as f:
                data = json.load(f)
                working_ids_set = set(data.get("ids", []))
            print(f"Lokaal bestand geladen. Huidig aantal ID's: {len(working_ids_set)}")
        except Exception as e:
            print(f"Kon lokaal bestand niet lezen: {e}")

    print(f"Start scan van {START_ID} t/m {END_ID}...")
    
    async with aiohttp.ClientSession(connector=connector) as session:
        # Maak het bestand direct aan op Drive als het nog niet bestaat
        await update_cloud_storage(session, list(working_ids_set))

        for start in range(START_ID, END_ID + 1, CHUNK_SIZE):
            end = min(start + CHUNK_SIZE - 1, END_ID)
            print(f"\n--- Scannen van ID {start} t/m {end} ---")
            
            tasks = [
                check_url(session, i, semaphore, working_ids_set) 
                for i in range(start, end + 1) 
                if i not in working_ids_set
            ]
            
            await asyncio.gather(*tasks)
            
            sorted_ids = sorted(list(working_ids_set))
            with open(LOCAL_FILE, "w") as f:
                json.dump({"base_url": BASE_URL, "total": len(sorted_ids), "ids": sorted_ids}, f, separators=(',', ':'))
            
            await update_cloud_storage(session, sorted_ids)

    print("\n--- HELEMAAL KLAAR ---")
    print(f"Totaal aantal werkende video's gevonden: {len(working_ids_set)}")

if __name__ == "__main__":
    if sys.platform == 'win32':
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    asyncio.run(main())
