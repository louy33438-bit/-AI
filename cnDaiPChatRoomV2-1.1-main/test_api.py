import requests
import json

# 测试天气API
def test_weather_api():
    print("Testing weather API...")
    api_url = "https://v2.xxapi.cn/api/weatherDetails"
    params = {
        "city": "成都",
        "key": "f1361d053c12a7a9"
    }
    headers = {
        'User-Agent': 'xiaoxiaoapi/1.0.0'
    }
    
    try:
        response = requests.get(api_url, params=params, headers=headers)
        print(f"Weather API Status Code: {response.status_code}")
        data = response.json()
        print(f"Weather API Response (first part): {json.dumps(data, ensure_ascii=False, indent=2)[:1000]}...")
        print(f"Weather API Response Keys: {list(data.keys())}")
        if 'data' in data:
            print(f"Weather API 'data' field keys: {list(data['data'].keys())}")
    except Exception as e:
        print(f"Error in weather API test: {e}")

# 测试新闻API
def test_news_api():
    print("\nTesting news API...")
    url = "https://v2.xxapi.cn/api/baiduhot"
    
    try:
        response = requests.get(url)
        print(f"News API Status Code: {response.status_code}")
        print(f"News API Response: {json.dumps(response.json(), ensure_ascii=False, indent=2)}")
    except Exception as e:
        print(f"Error in news API test: {e}")

if __name__ == "__main__":
    test_weather_api()
    test_news_api()