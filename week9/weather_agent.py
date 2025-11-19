#!/usr/bin/env python
# coding: utf-8

# # 날씨 조회 Agent 구현

# ---

# ## 1. 환경 설정 및 라이브러리 임포트

# In[1]:


import openai
import os
import json
import requests
from dotenv import load_dotenv

# 환경 변수 로드
load_dotenv()

# OpenAI 클라이언트 초기화
client = openai.OpenAI()
MODEL = "gpt-4o-mini"

# AccuWeather API Key
ACCUWEATHER_API_KEY = os.getenv("ACCUWEATHER_API_KEY")

if not ACCUWEATHER_API_KEY:
    print("ACCUWEATHER_API_KEY가 설정되지 않았습니다.")
    print(".env 파일에 API Key를 추가해주세요.")
else:
    print("환경 설정 완료")


# ---

# ## 2. 날씨 조회 Tool 정의

# In[2]:


def get_location_key(city: str) -> dict:
    url = "http://dataservice.accuweather.com/locations/v1/cities/search"
    
    params = {
        "apikey": ACCUWEATHER_API_KEY,
        "q": city
    }
    
    try:
        response = requests.get(url, params=params)
        response.raise_for_status()
        data = response.json()
        
        if not data or len(data) == 0:
            return {"error": f"'{city}' 도시를 찾을 수 없습니다."}
        
        # 첫 번째 검색 결과 사용
        location = data[0]
        return {
            "key": location.get("Key"),
            "name": location.get("LocalizedName"),
            "country": location.get("Country", {}).get("LocalizedName")
        }
    
    except requests.exceptions.HTTPError as e:
        if response.status_code == 401:
            return {"error": "API Key가 유효하지 않습니다."}
        elif response.status_code == 503:
            return {"error": "API 요청 한도를 초과했습니다. (하루 50 요청 제한)"}
        else:
            return {"error": f"API 요청 실패: {e}"}
    
    except Exception as e:
        return {"error": f"예상치 못한 에러 발생: {e}"}


def get_today_weather(city: str) -> str:
    if not isinstance(city, str) or len(city.strip()) == 0:
        return json.dumps({"error": "유효하지 않은 도시 이름입니다."}, ensure_ascii=False)
    
    # 1단계: Location Key 조회
    location_info = get_location_key(city)
    
    if "error" in location_info:
        return json.dumps(location_info, ensure_ascii=False)
    
    location_key = location_info.get("key")
    city_name = location_info.get("name")
    country = location_info.get("country")
    
    # 2단계: 현재 날씨 조회
    url = f"http://dataservice.accuweather.com/currentconditions/v1/{location_key}"
    
    params = {
        "apikey": ACCUWEATHER_API_KEY,
        "language": "ko-kr",  # 한국어
        "details": "true"  # 상세 정보 포함
    }
    
    try:
        response = requests.get(url, params=params)
        response.raise_for_status()
        data = response.json()
        
        if not data or len(data) == 0:
            return json.dumps({"error": "날씨 정보를 가져올 수 없습니다."}, ensure_ascii=False)
        
        # 첫 번째 결과 (현재 날씨)
        current = data[0]
        
        # 필요한 정보 추출
        weather_info = {
            "city": city_name,
            "country": country,
            "weather": current.get("WeatherText"),
            "temp_celsius": current.get("Temperature", {}).get("Metric", {}).get("Value"),
            "temp_fahrenheit": current.get("Temperature", {}).get("Imperial", {}).get("Value"),
            "humidity": current.get("RelativeHumidity"),
            "wind_speed_kmh": current.get("Wind", {}).get("Speed", {}).get("Metric", {}).get("Value"),
            "uv_index": current.get("UVIndex"),
            "uv_text": current.get("UVIndexText")
        }
        
        return json.dumps(weather_info, ensure_ascii=False)
    
    except requests.exceptions.HTTPError as e:
        if response.status_code == 401:
            return json.dumps({"error": "API Key가 유효하지 않습니다."}, ensure_ascii=False)
        elif response.status_code == 503:
            return json.dumps({"error": "API 요청 한도를 초과했습니다. (하루 50 요청 제한)"}, ensure_ascii=False)
        else:
            return json.dumps({"error": f"API 요청 실패: {e}"}, ensure_ascii=False)
    
    except Exception as e:
        return json.dumps({"error": f"예상치 못한 에러 발생: {e}"}, ensure_ascii=False)

print("get_today_weather 함수 정의 완료")


# ### Tool JSON 스키마 정의

# In[3]:


weather_tool_schema = {
    "type": "function",
    "function": {
        "name": "get_today_weather",
        "description": "특정 도시의 현재 날씨, 온도, 습도, 풍속, UV 지수 등의 정보를 조회합니다.",
        "parameters": {
            "type": "object",
            "properties": {
                "city": {
                    "type": "string",
                    "description": "날씨를 조회할 도시 이름 (예: Seoul, Tokyo, New York)"
                }
            },
            "required": ["city"]
        }
    }
}

# 사용 가능한 함수 매핑
available_functions = {
    "get_today_weather": get_today_weather
}

print("Tool 스키마 정의 완료")


# ### Tool 함수 테스트

# In[4]:


# 함수 직접 테스트
print("===== Tool 함수 직접 호출 테스트 =====")
test_result = get_today_weather("Seoul")
print(test_result)


# ---

# ## 3. Agent Full-Loop 구현
# 
# ### 기본 날씨 조회

# In[5]:


# 사용자 질문 설정
messages = [{"role": "user", "content": "오늘 서울 날씨 어때?"}]
tools = [weather_tool_schema]

print("1단계: LLM에 Tool 호출 요청")
response = client.chat.completions.create(
    model=MODEL,
    messages=messages,
    tools=tools,
    tool_choice="auto"
)

response_message = response.choices[0].message
messages.append(response_message)

tool_calls = response_message.tool_calls

if tool_calls:
    print("✅ LLM이 Tool 사용을 결정했습니다.")
    
    print("\n2단계: 결정된 Tool을 실제로 실행")
    for tool_call in tool_calls:
        function_name = tool_call.function.name
        function_to_call = available_functions[function_name]
        function_args = json.loads(tool_call.function.arguments)
        
        print(f"- 실행 함수: {function_name}({', '.join([f'{k}={v}' for k, v in function_args.items()])})")
        
        # 함수 실행
        function_response = function_to_call(**function_args)
        print(f"- 실행 결과: {function_response}")
        
        # 함수 실행 결과를 대화 기록에 추가
        messages.append({
            "tool_call_id": tool_call.id,
            "role": "tool",
            "name": function_name,
            "content": function_response
        })
    
    print("\n3단계: Tool 실행 결과를 바탕으로 최종 답변 생성")
    final_response = client.chat.completions.create(
        model=MODEL,
        messages=messages
    )
    
    print("\n===== Agent의 최종 답변 =====")
    print(final_response.choices[0].message.content)

else:
    print("❌ LLM이 Tool 사용을 결정하지 않았습니다.")
    print(response_message.content)


# ### 다른 도시 날씨 조회

# In[6]:


# 다양한 도시 테스트
test_cities = ["Tokyo", "New York", "Paris"]

for city in test_cities:
    print(f"\n{'='*50}")
    print(f"📍 {city} 날씨 조회")
    print(f"{'='*50}")
    
    messages = [{"role": "user", "content": f"{city} 날씨 알려줘"}]
    
    # 1단계: Tool 호출 요청
    response = client.chat.completions.create(
        model=MODEL,
        messages=messages,
        tools=tools,
        tool_choice="auto"
    )
    
    response_message = response.choices[0].message
    messages.append(response_message)
    
    # 2단계: Tool 실행
    if response_message.tool_calls:
        for tool_call in response_message.tool_calls:
            function_name = tool_call.function.name
            function_args = json.loads(tool_call.function.arguments)
            function_response = available_functions[function_name](**function_args)
            
            messages.append({
                "tool_call_id": tool_call.id,
                "role": "tool",
                "name": function_name,
                "content": function_response
            })
    
    # 3단계: 최종 답변
    final_response = client.chat.completions.create(
        model=MODEL,
        messages=messages
    )
    
    print(final_response.choices[0].message.content)


# ---

# ## 4. 에러 핸들링 테스트

# In[7]:


print("===== 존재하지 않는 도시 조회 테스트 =====")

messages = [{"role": "user", "content": "가짜도시123의 날씨 알려줘"}]
tools = [weather_tool_schema]

# 1단계: Tool 호출 요청
response = client.chat.completions.create(
    model=MODEL,
    messages=messages,
    tools=tools,
    tool_choice="auto"
)

response_message = response.choices[0].message
messages.append(response_message)

# 2단계: Tool 실행 (에러 발생 예상)
if response_message.tool_calls:
    print("✅ LLM이 Tool 사용을 결정했습니다.")
    
    tool_call = response_message.tool_calls[0]
    function_args = json.loads(tool_call.function.arguments)
    function_response = get_today_weather(**function_args)
    
    print(f"\n⚠️ Tool 실행 결과 (에러): {function_response}")
    
    messages.append({
        "tool_call_id": tool_call.id,
        "role": "tool",
        "name": "get_today_weather",
        "content": function_response
    })
    
    # 3단계: 에러 상황을 전달하고 최종 답변 받기
    final_response = client.chat.completions.create(
        model=MODEL,
        messages=messages
    )
    
    print("\n===== 에러 상황을 보고받은 Agent의 최종 답변 =====")
    print(final_response.choices[0].message.content)


# ---

# ## 5. 최종 테스트

# In[8]:


print("===== 종합 테스트: '오늘 서울 날씨 어때?' 질문에 답변하기 =====")

# 대화 기록 초기화
messages = [{"role": "user", "content": "오늘 서울 날씨 어때?"}]
tools = [weather_tool_schema]

print("\n1단계: LLM에 Tool 호출 요청")
response = client.chat.completions.create(
    model=MODEL,
    messages=messages,
    tools=tools,
    tool_choice="auto"
)

response_message = response.choices[0].message
messages.append(response_message)

print("LLM의 Tool 호출 결정:")
if response_message.tool_calls:
    for tc in response_message.tool_calls:
        print(f"  - 함수: {tc.function.name}")
        print(f"  - 인자: {tc.function.arguments}")

print("\n2단계: 결정된 Tool을 실제로 실행")
if response_message.tool_calls:
    for tool_call in response_message.tool_calls:
        function_name = tool_call.function.name
        function_to_call = available_functions[function_name]
        function_args = json.loads(tool_call.function.arguments)
        
        print(f"\n실행: {function_name}({function_args})")
        function_response = function_to_call(**function_args)
        print(f"결과: {function_response}")
        
        messages.append({
            "tool_call_id": tool_call.id,
            "role": "tool",
            "name": function_name,
            "content": function_response
        })

print("\n3단계: Tool 실행 결과를 바탕으로 최종 답변 생성")
final_response = client.chat.completions.create(
    model=MODEL,
    messages=messages
)

print("\n" + "="*70)
print("===== Agent의 최종 답변 =====")
print("="*70)
print(final_response.choices[0].message.content)
print("="*70)


# ---
