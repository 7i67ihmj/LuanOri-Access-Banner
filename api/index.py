from flask import Flask, request, jsonify
from flask_cors import CORS
import requests
import urllib.parse

app = Flask(__name__)
CORS(app)

# === Header cho inspect_token (lấy UID từ token) ===
INSPECT_HEADERS = {
    "Host": "prod-api.reward.ff.garena.com",
    "sec-ch-ua-platform": "Linux",
    "lang": "en",
    "user-agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36",
    "accept": "application/json, text/plain, */*",
    "origin": "https://reward.ff.garena.com",
    "referer": "https://reward.ff.garena.com/",
}

# === Header check ban ===
BAN_HEADERS = {
    "Host": "ff.garena.com",
    "x-requested-with": "B6FksShzIgjfrYImLpTsadjS86sddhFH",
    "user-agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36",
    "referer": "https://ff.garena.com/en/support/",
}

def inspect_token(access_token):
    url = "https://prod-api.reward.ff.garena.com/redemption/api/auth/inspect_token/"
    headers = INSPECT_HEADERS.copy()
    headers["access-token"] = access_token
    resp = requests.get(url, headers=headers, timeout=10)
    resp.raise_for_status()
    return resp.json()

def check_ban(uid):
    url = f"https://ff.garena.com/api/antihack/check_banned?lang=en&uid={uid}"
    resp = requests.get(url, headers=BAN_HEADERS, timeout=10)
    resp.raise_for_status()
    return resp.json()

def get_player_info(uid):
    url = f"https://sulav-info-tools.vercel.app/info?uid={uid}"
    resp = requests.get(url, timeout=10)
    resp.raise_for_status()
    data = resp.json()
    if not data.get("success"):
        raise Exception("Info tool returned success=false")
    return data

def build_banner_url(player_data, is_banned=False):
    basic = player_data.get("basicinfo", {})
    clan = player_data.get("clanbasicinfo", {})
    
    original_name = basic.get("nickname", "Unknown")
    
    if is_banned:
        name = f"{original_name} [BANNED]"
    else:
        name = original_name
    
    level = basic.get("level", 0)
    pin_id = basic.get("pinid", 900000012)
    prime_level = basic.get("primeLevel", 8)
    head_pic = basic.get("headpic", "")
    banner_id = basic.get("bannerid", "")
    guild_name = clan.get("name", "") if clan else ""
    
    encoded_name = urllib.parse.quote(name)
    encoded_guild = urllib.parse.quote(guild_name)
    
    # Dùng proxy PHP trên server chính (hoặc dùng trực tiếp)
    # Nếu không có proxy, comment dòng này và uncomment dòng sau
    banner_url = (
        f"https://access.luanori.space/api/banner_proxy.php"
        f"?headPic={head_pic}"
        f"&bannerId={banner_id}"
        f"&name={encoded_name}"
        f"&level={level}"
        f"&guild={encoded_guild}"
        f"&pinId={pin_id}"
        f"&celebrity=32768"
        f"&primeLevel={prime_level}"
        f"&frame=true"
    )
    return banner_url

@app.route('/api/get_banner', methods=['POST'])
def get_banner():
    try:
        data = request.get_json()
        token = data.get('token', '').strip()
        
        if not token:
            return jsonify({"success": False, "error": "Vui lòng nhập Access Token"})
        
        user_info = inspect_token(token)
        uid = user_info.get("uid")
        name_from_token = user_info.get("name")
        
        if not uid:
            return jsonify({"success": False, "error": "Token không hợp lệ hoặc đã hết hạn"})
        
        ban_data = check_ban(uid)
        is_banned = False
        if ban_data.get("status") == "success":
            is_banned = ban_data["data"].get("is_banned", 0) != 0
        
        try:
            full_data = get_player_info(uid)
            banner_url = build_banner_url(full_data.get("data", {}), is_banned=is_banned)
        except Exception as e:
            encoded_name = urllib.parse.quote(name_from_token or "Player")
            if is_banned:
                encoded_name = urllib.parse.quote(f"{name_from_token or 'Player'} [BANNED]")
            banner_url = f"https://access.luanori.space/api/banner_proxy.php?headPic=&bannerId=&name={encoded_name}&level=0&guild=&pinId=900000012&celebrity=0&primeLevel=8&frame=false"
        
        return jsonify({
            "success": True,
            "banner_url": banner_url,
            "uid": uid,
            "name": name_from_token,
            "is_banned": is_banned
        })
        
    except requests.exceptions.RequestException as e:
        return jsonify({"success": False, "error": f"Lỗi kết nối API: {str(e)}"})
    except Exception as e:
        return jsonify({"success": False, "error": f"Lỗi: {str(e)}"})

@app.route('/', methods=['GET'])
def index():
    return jsonify({"message": "FF Banner API is running", "endpoint": "/api/get_banner"})

# Vercel yêu cầu export app
app = app

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=False)
