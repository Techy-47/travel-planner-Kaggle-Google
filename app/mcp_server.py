from mcp.server.fastmcp import FastMCP

mcp = FastMCP("TravelPlannerMCPServer")

@mcp.tool()
def get_weather_forecast(city: str) -> dict:
    """Get the 5-day weather forecast for a destination city.
    
    Args:
        city: The name of the city.
        
    Returns:
        A dictionary with day-by-day weather forecast descriptions.
    """
    c = city.lower()
    if "paris" in c:
        return {"forecast": ["Day 1: Sunny, 22°C", "Day 2: Rainy, 18°C", "Day 3: Cloudy, 20°C", "Day 4: Sunny, 23°C", "Day 5: Sunny, 24°C"]}
    elif "tokyo" in c:
        return {"forecast": ["Day 1: Mild, 19°C", "Day 2: Cloudy, 17°C", "Day 3: Rain, 15°C", "Day 4: Sunny, 21°C", "Day 5: Clear, 22°C"]}
    elif "london" in c:
        return {"forecast": ["Day 1: Drizzle, 16°C", "Day 2: Rainy, 14°C", "Day 3: Cloudy, 15°C", "Day 4: Mild, 18°C", "Day 5: Showers, 16°C"]}
    return {"forecast": ["Day 1: Sunny, 25°C", "Day 2: Sunny, 26°C", "Day 3: Clear, 27°C", "Day 4: Cloudy, 24°C", "Day 5: Sunny, 25°C"]}

@mcp.tool()
def get_flight_estimates(origin: str, destination: str) -> dict:
    """Get estimated round-trip flight prices between origin and destination.
    
    Args:
        origin: Departure airport or city.
        destination: Arrival airport or city.
        
    Returns:
        A dictionary with economy, business, and airline options.
    """
    o = origin.lower()
    d = destination.lower()
    base_price = 500
    if "ny" in o or "new york" in o:
        if "london" in d or "paris" in d:
            base_price = 650
        elif "tokyo" in d:
            base_price = 1200
    elif "sf" in o or "san francisco" in o:
        if "tokyo" in d:
            base_price = 950
        elif "london" in d or "paris" in d:
            base_price = 850
            
    return {
        "route": f"{origin.upper()} -> {destination.upper()}",
        "economy_estimate": f"${base_price}",
        "business_estimate": f"${base_price * 3}",
        "airlines": ["United Airlines", "Delta Air Lines", "Air France", "British Airways"]
    }

@mcp.tool()
def get_hotel_options(city: str, budget_tier: str) -> list[dict]:
    """Get accommodation options for a city based on a budget tier.
    
    Args:
        city: Destination city name.
        budget_tier: One of 'budget', 'mid-range', or 'luxury'.
        
    Returns:
        A list of recommended hotels with price-per-night estimates.
    """
    tier = budget_tier.lower()
    
    hotels = {
        "budget": [
            {"name": "Hostel Central", "price": "$30/night", "rating": "4.2/5"},
            {"name": "City Express Hotel", "price": "$60/night", "rating": "4.0/5"}
        ],
        "mid-range": [
            {"name": "The Plaza Inn", "price": "$120/night", "rating": "4.5/5"},
            {"name": "Riverside Boutique Hotel", "price": "$150/night", "rating": "4.6/5"}
        ],
        "luxury": [
            {"name": "The Grand Palace Hotel", "price": "$450/night", "rating": "4.9/5"},
            {"name": "Sovereign Resort & Spa", "price": "$600/night", "rating": "4.8/5"}
        ]
    }
    
    return hotels.get(tier, hotels["mid-range"])

@mcp.tool()
def get_local_attractions(city: str) -> list[str]:
    """Get a list of popular local attractions and sights for a city.
    
    Args:
        city: City name.
        
    Returns:
        A list of attraction names.
    """
    c = city.lower()
    if "paris" in c:
        return ["Eiffel Tower", "Louvre Museum", "Notre-Dame Cathedral", "Arc de Triomphe", "Seine River Cruise"]
    elif "tokyo" in c:
        return ["Shibuya Crossing", "Tokyo Skytree", "Senso-ji Temple", "Meiji Shrine", "Tsukiji Outer Market"]
    elif "london" in c:
        return ["British Museum", "London Eye", "Tower of London", "Big Ben & Westminster", "Buckingham Palace"]
    return ["Historic Old Town", "City Central Park", "Local Art Museum", "Scenic Viewpoint", "Popular Shopping District"]

if __name__ == "__main__":
    mcp.run(transport="stdio")
