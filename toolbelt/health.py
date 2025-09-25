import requests

def check_url(url):
    try:
        response = requests.get(url, timeout=5)
        return {
            "url": url,
            "status": response.status_code,
            "ok": response.ok,
            "elapsed_ms": int(response.elapsed.total_seconds() * 1000)
        }
    except requests.RequestException as e:
        return {
            "url": url,
            "status": None,
            "ok": False,
            "error": str(e),
            "elapsed_ms": None
        }
