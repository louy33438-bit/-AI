import requests

def test_music_api():
    # Test the music API
    api_url = "https://v2.xxapi.cn/api/randomkuwo"
    params = {
        "key": "f1361d053c12a7a9"
    }
    
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
    }
    
    print("Testing music API...")
    try:
        response = requests.get(api_url, params=params, headers=headers)
        print(f"Status code: {response.status_code}")
        print(f"Response headers: {response.headers}")
        
        data = response.json()
        print(f"Response data: {data}")
        
        if data.get("code") == 200 and data.get("data"):
            music_data = data["data"]
            print(f"Music URL: {music_data.get('url')}")
            print(f"Music image: {music_data.get('image')}")
            print(f"Music name: {music_data.get('name')}")
            print(f"Music singer: {music_data.get('singer')}")
            
            # Test if the music URL is accessible
            music_url = music_data.get('url', '')
            if music_url:
                print(f"\nTesting music URL accessibility...")
                try:
                    music_response = requests.head(music_url, headers=headers, timeout=10)
                    print(f"Music URL status code: {music_response.status_code}")
                    print(f"Music URL content type: {music_response.headers.get('Content-Type')}")
                except Exception as e:
                    print(f"Error testing music URL: {e}")
    except Exception as e:
        print(f"Error testing music API: {e}")

if __name__ == "__main__":
    test_music_api()