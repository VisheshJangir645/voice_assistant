import requests
from config import Config

def get_weather(city=None):
    city = city or Config.CITY_DEFAULT
    api_key = Config.OPENWEATHER_API_KEY
    
    if not api_key:
        return "API key missing."

    url = f"http://api.openweathermap.org/data/2.5/weather?q={city}&appid={api_key}&units=metric"
    
    try:
        response = requests.get(url)
        data = response.json()
        if data["cod"] == 200:
            temp = data["main"]["temp"]
            desc = data["weather"][0]["description"]
            return f"The weather in {city} is {desc} with a temperature of {temp} degrees Celsius."
        else:
            return "City not found."
    except Exception as e:
        return "Could not fetch weather data."