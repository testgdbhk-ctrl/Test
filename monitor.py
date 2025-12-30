import requests
import json
import os
import concurrent.futures
from datetime import datetime

# Configuration
# We use the GitHub API to find source files without cloning the massive repo
# Structure Reference: src/rust/<source_id>/res/source.json 
TREES_URL = "https://api.github.com/repos/Aidoku-Community/sources/git/trees/main?recursive=1"
RAW_BASE = "https://raw.githubusercontent.com/Aidoku-Community/sources/main/"

# Spoof iOS User-Agent to avoid immediate blocking by simple filters
HEADERS = {
    "User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 17_4 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.4 Mobile/15E148 Safari/604.1"
}

def get_sources():
    print("Fetching source list from Aidoku-Community...")
    try:
        r = requests.get(TREES_URL)
        r.raise_for_status()
        tree = r.json().get("tree",)
    except Exception as e:
        print(f"Failed to fetch repo tree: {e}")
        return

    sources =
    # Find all source.json files
    for item in tree:
        if item["path"].endswith("res/source.json"):
            try:
                # Fetch the raw JSON content for this source
                source_url = RAW_BASE + item["path"]
                meta_req = requests.get(source_url)
                meta = meta_req.json().get("info", {})
                
                if "url" in meta:
                    sources.append({
                        "name": meta.get("name", "Unknown"),
                        "id": meta.get("id", "Unknown"),
                        "url": meta.get("url"),
                        "lang": meta.get("lang", "en")
                    })
            except Exception as e:
                print(f"Skipping {item['path']}: {e}")
                continue
    return sources

def check_status(source):
    # Check if the site is reachable
    try:
        # Timeout: 5s connect, 5s read
        r = requests.head(source["url"], headers=HEADERS, timeout=(5, 5), allow_redirects=True)
        
        # If HEAD fails (some sites block it), try GET
        if r.status_code >= 400:
             r = requests.get(source["url"], headers=HEADERS, timeout=(5, 10), stream=True)
             r.close() # Close immediately, we just need the headers
             
        status_code = r.status_code
        # 403 often means Cloudflare protection (Site is UP but protected)
        # 200 means OK
        # >500 means Server Error
        is_up = status_code < 500
        
    except requests.RequestException:
        status_code = "ERR"
        is_up = False

    return {
        "name": source["name"],
        "url": source["url"],
        "status": status_code,
        "is_up": is_up
    }

def generate_html(results):
    html = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <title>Aidoku Source Status</title>
        <meta name="viewport" content="width=device-width, initial-scale=1">
        <style>
            body {{ font-family: -apple-system, sans-serif; background: #1a1a1a; color: #eee; padding: 20px; }}
            h1 {{ text-align: center; }}
           .card {{ background: #2c2c2c; padding: 15px; margin-bottom: 10px; border-radius: 8px; display: flex; justify-content: space-between; align-items: center; }}
           .up {{ border-left: 5px solid #4cd964; }}
           .down {{ border-left: 5px solid #ff3b30; }}
           .warn {{ border-left: 5px solid #ffcc00; }}
           .status {{ font-weight: bold; }}
            a {{ color: #0a84ff; text-decoration: none; }}
           .timestamp {{ text-align: center; color: #888; margin-bottom: 20px; }}
        </style>
    </head>
    <body>
        <h1>Source Monitor</h1>
        <div class="timestamp">Last Updated: {datetime.now().strftime('%Y-%m-%d %H:%M UTC')}</div>
        {build_list(results)}
    </body>
    </html>
    """
    with open("index.html", "w", encoding="utf-8") as f:
        f.write(html)

def build_list(results):
    items = ""
    # Sort: Down first, then by name
    results.sort(key=lambda x: (x['is_up'], x['name']))
    
    for res in results:
        css_class = "up"
        status_text = "ONLINE"
        
        if not res['is_up']:
            css_class = "down"
            status_text = "DOWN"
        elif res['status'] == 403:
            css_class = "warn"
            status_text = "PROTECTED (Likely UP)"
            
        items += f"""
        <div class="card {css_class}">
            <div>
                <strong>{res['name']}</strong><br>
                <small><a href="{res['url']}">{res['url']}</a></small>
            </div>
            <div class="status">{status_text}<br><small>{res['status']}</small></div>
        </div>
        """
    return items

if __name__ == "__main__":
    sources = get_sources()
    print(f"Checking {len(sources)} sources...")
    
    results =
    # Check 10 sources at a time to speed it up
    with concurrent.futures.ThreadPoolExecutor(max_workers=10) as executor:
        future_to_source = {executor.submit(check_status, s): s for s in sources}
        for future in concurrent.futures.as_completed(future_to_source):
            results.append(future.result())
            
    generate_html(results)
    print("Done. index.html generated.")
