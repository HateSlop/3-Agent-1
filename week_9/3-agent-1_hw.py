#!/usr/bin/env python
# coding: utf-8

# In[6]:


import os
import json
import requests
from dotenv import load_dotenv
import openai

# 환경 변수 로드
load_dotenv()

# OpenAI 클라이언트 설정
client = openai.OpenAI()
MODEL = "gpt-4o-mini"

# OpenWeather API 키
OPENWEATHER_API_KEY = os.getenv("OPENWEATHER_API_KEY")
if not OPENWEATHER_API_KEY:
    raise ValueError("OPENWEATHER_API_KEY가 .env에 설정되어 있지 않습니다.")


# In[7]:


def get_today_weather(city: str) -> str:
    """
    지정한 도시의 현재 날씨를 OpenWeatherMap API로 조회합니다.
    
    입력: city (예: "Seoul")
    출력: JSON 문자열 (예: '{"weather": "Clear", "temp": 25.5, "humidity": 60}')
    """
    if not isinstance(city, str) or not city.strip():
        return json.dumps({"error": "도시 이름이 유효하지 않습니다."}, ensure_ascii=False)

    if not OPENWEATHER_API_KEY:
        return json.dumps({"error": "OPENWEATHER_API_KEY가 설정되어 있지 않습니다."}, ensure_ascii=False)

    base_url = "https://api.openweathermap.org/data/2.5/weather"
    params = {
        "q": city,
        "appid": OPENWEATHER_API_KEY,
        "units": "metric",   # 섭씨
        "lang": "kr"         # 한글 설명
    }

    try:
        response = requests.get(base_url, params=params, timeout=5)
        response.raise_for_status()
        data = response.json()

        weather_main = data["weather"][0]["main"]          # 예: Clear, Clouds
        weather_desc = data["weather"][0]["description"]   # 예: 맑음, 약한 비
        temp = data["main"]["temp"]                        # 현재 기온(℃)
        humidity = data["main"]["humidity"]                # 습도(%)

        result = {
            "city": city,
            "weather": weather_main,
            "description": weather_desc,
            "temp": temp,
            "humidity": humidity,
        }
        return json.dumps(result, ensure_ascii=False)

    except requests.exceptions.HTTPError as e:
        # 도시 이름이 이상하거나 404 등
        return json.dumps({"error": f"API HTTP 에러: {e}"}, ensure_ascii=False)
    except Exception as e:
        return json.dumps({"error": f"API 요청 중 예외 발생: {e}"}, ensure_ascii=False)


# In[8]:


weather_tool_schema = {
    "type": "function",
    "function": {
        "name": "get_today_weather",
        "description": "주어진 도시의 현재 날씨, 기온, 습도 등을 OpenWeatherMap에서 조회합니다.",
        "parameters": {
            "type": "object",
            "properties": {
                "city": {
                    "type": "string",
                    "description": "날씨를 조회할 도시 이름. 예: 'Seoul', 'Tokyo', 'New York'"
                }
            },
            "required": ["city"]
        }
    }
}


# In[9]:


available_functions = {
    "get_today_weather": get_today_weather
}


# In[ ]:


# 1) 사용자 질문
messages = [
    {"role": "user", "content": "오늘 서울 날씨 어때?"}
]

# 도시 바꿨을 때 동작 확인완료.

tools = [weather_tool_schema]

print("💬 1단계: LLM에 Tool 호출 요청")
response = client.chat.completions.create(
    model=MODEL,
    messages=messages,
    tools=tools,
    tool_choice="auto",   # 필요하면 알아서 get_today_weather를 호출하도록
)

response_message = response.choices[0].message
messages.append(response_message)

tool_calls = response_message.tool_calls

if tool_calls:
    print("🔧 LLM이 Tool 사용을 결정했습니다.")
    print("\n🛠️ 2단계: 결정된 Tool 실제 실행")

    for tool_call in tool_calls:
        function_name = tool_call.function.name
        function_to_call = available_functions[function_name]

        # LLM이 제안한 arguments 파싱
        function_args = json.loads(tool_call.function.arguments)

        print(f"- 실행 함수: {function_name}({function_args})")

        # Tool 함수 실행
        function_response = function_to_call(**function_args)
        print(f"- 실행 결과(JSON): {function_response}")

        # Tool 응답을 messages에 추가 (role='tool')
        messages.append({
            "tool_call_id": tool_call.id,
            "role": "tool",
            "name": function_name,
            "content": function_response,
        })

    print("\n🧠 3단계: Tool 실행 결과를 바탕으로 최종 답변 생성")
    final_response = client.chat.completions.create(
        model=MODEL,
        messages=messages
    )

    agent_answer = final_response.choices[0].message.content
    print("\n===== Agent의 최종 답변 =====")
    print(agent_answer)

else:
    print("LLM이 Tool 사용 없이 바로 답변을 생성했습니다.")
    final_response = client.chat.completions.create(
        model=MODEL,
        messages=messages
    )
    agent_answer = final_response.choices[0].message.content
    print("\n===== Agent의 최종 답변 =====")
    print(agent_answer)

