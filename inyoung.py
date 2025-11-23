import requests
import json

# ===========================
# 1. OpenWeatherMap API KEY
# ===========================
# TODO: 본인의 OpenWeatherMap API 키를 여기에 입력하세요.
OPENWEATHER_API_KEY = "YOUR_OPENWEATHER_API_KEY"


# ===========================
# 2. Weather Tool Function
# ===========================
def get_today_weather(city: str) -> str:
    """
    주어진 도시의 현재 날씨를 OpenWeatherMap API로 가져와
    JSON 문자열로 반환하는 함수.

    반환 형식:
    {
        "city": "Seoul",
        "weather": "맑음",
        "temp": 25.5,
        "humidity": 40
    }
    """
    base_url = "https://api.openweathermap.org/data/2.5/weather"

    params = {
        "q": city,
        "appid": OPENWEATHER_API_KEY,
        "units": "metric",
        "lang": "kr"
    }

    response = requests.get(base_url, params=params)

    if response.status_code != 200:
        error_data = {
            "error": True,
            "status_code": response.status_code,
            "message": "날씨 정보를 가져오지 못했습니다."
        }
        return json.dumps(error_data, ensure_ascii=False)

    data = response.json()
    weather_desc = data["weather"][0]["description"]
    temp = data["main"]["temp"]
    humidity = data["main"]["humidity"]

    result = {
        "city": city,
        "weather": weather_desc,
        "temp": temp,
        "humidity": humidity
    }

    return json.dumps(result, ensure_ascii=False)


# ===========================
# 3. Tool JSON Schema
# ===========================
tool_schema = {
    "name": "get_today_weather",
    "description": "주어진 도시의 현재 날씨 정보를 반환하는 함수",
    "parameters": {
        "type": "object",
        "properties": {
            "city": {
                "type": "string",
                "description": "날씨를 조회할 도시 이름 ('Seoul', 'Busan' 등)"
            }
        },
        "required": ["city"]
    }
}


# ===========================
# 4. 한국어 도시명 → 영어 도시명 변환 테이블
# ===========================
KOR_TO_ENG_CITY = {
    "서울": "Seoul",
    "부산": "Busan",
    "인천": "Incheon",
    "대구": "Daegu",
    "대전": "Daejeon",
    "광주": "Gwangju",
}


def extract_city_from_kr_sentence(sentence: str):
    """
    한국어 문장에서 도시 이름을 추출합니다.
    찾으면 (한글 도시명, 영어 도시명) 반환.
    못 찾으면 (None, None) 반환.
    """
    for kor, eng in KOR_TO_ENG_CITY.items():
        if kor in sentence:
            return kor, eng
    return None, None


# ===========================
# 5. Agent 메인 함수
# ===========================
def weather_agent(user_message: str) -> str:
    """
    사용자 질문을 받아 도시명을 추출하고,
    get_today_weather Tool을 호출하여 자연스러운 한국어 답변을 생성.
    """
    city_kor, city_eng = extract_city_from_kr_sentence(user_message)

    if city_eng is None:
        return "어느 도시의 날씨가 궁금한가요? 예: 오늘 서울 날씨 어때?"

    weather_json = get_today_weather(city_eng)
    weather_data = json.loads(weather_json)

    if weather_data.get("error"):
        return f"{city_kor}의 날씨 정보를 가져오는 데 실패했습니다."

    weather = weather_data["weather"]
    temp = weather_data["temp"]
    humidity = weather_data["humidity"]

    return (
        f"현재 {city_kor}의 날씨는 '{weather}'이며, "
        f"기온은 약 {temp:.1f}도, 습도는 {humidity}%입니다."
    )


# ===========================
# 6. 직접 실행 시 동작
# ===========================
if __name__ == "__main__":
    print("==== Weather Agent ====")
    question = input("질문을 입력하세요: ")
    answer = weather_agent(question)
    print(answer)
