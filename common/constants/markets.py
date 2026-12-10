"""Market presets: what a company's market profile falls back to (apps/workspace/services/market.py).

This is the only place country or industry values are written. Countries match the frontend's country list
(src/lib/countries.ts); industries and currencies match its src/lib/markets.ts. Work days: 0 = Monday ... 6 = Sunday. Industry keywords match LinkedIn's industry names
(case-insensitive, partial), as the audience segments do.
"""

MON_FRI = [0, 1, 2, 3, 4]
SUN_THU = [6, 0, 1, 2, 3]

COUNTRIES: dict[str, dict] = {
    "AE": {
        "name": "United Arab Emirates",
        "time_zone": "Asia/Dubai",
        "currency": "AED",
        "work_days": MON_FRI,
        "cities": ["dubai", "abu dhabi", "sharjah", "ajman", "ras al khaimah", "fujairah", "umm al quwain", "al ain"],
    },
    "SA": {
        "name": "Saudi Arabia",
        "time_zone": "Asia/Riyadh",
        "currency": "SAR",
        "work_days": SUN_THU,
        "cities": ["riyadh", "jeddah", "dammam", "mecca", "medina", "khobar", "dhahran"],
    },
    "QA": {
        "name": "Qatar",
        "time_zone": "Asia/Qatar",
        "currency": "QAR",
        "work_days": SUN_THU,
        "cities": ["doha", "al rayyan", "lusail", "al wakrah"],
    },
    "KW": {
        "name": "Kuwait",
        "time_zone": "Asia/Kuwait",
        "currency": "KWD",
        "work_days": SUN_THU,
        "cities": ["kuwait city", "hawalli", "salmiya", "al ahmadi"],
    },
    "BH": {"name": "Bahrain", "time_zone": "Asia/Bahrain", "currency": "BHD", "work_days": SUN_THU, "cities": ["manama", "muharraq", "riffa"]},
    "OM": {"name": "Oman", "time_zone": "Asia/Muscat", "currency": "OMR", "work_days": SUN_THU, "cities": ["muscat", "salalah", "sohar", "nizwa"]},
    "IN": {
        "name": "India",
        "time_zone": "Asia/Kolkata",
        "currency": "INR",
        "work_days": MON_FRI,
        "cities": ["mumbai", "delhi", "bengaluru", "bangalore", "chennai", "hyderabad", "pune", "kolkata", "kochi"],
    },
    "PK": {
        "name": "Pakistan",
        "time_zone": "Asia/Karachi",
        "currency": "PKR",
        "work_days": MON_FRI,
        "cities": ["karachi", "lahore", "islamabad", "rawalpindi"],
    },
    "BD": {"name": "Bangladesh", "time_zone": "Asia/Dhaka", "currency": "BDT", "work_days": SUN_THU, "cities": ["dhaka", "chittagong", "chattogram"]},
    "LK": {"name": "Sri Lanka", "time_zone": "Asia/Colombo", "currency": "LKR", "work_days": MON_FRI, "cities": ["colombo", "kandy"]},
    "NP": {
        "name": "Nepal",
        "time_zone": "Asia/Kathmandu",
        "currency": "NPR",
        "work_days": [6, 0, 1, 2, 3, 4],
        "cities": ["kathmandu", "pokhara", "lalitpur"],
    },
    "PH": {
        "name": "Philippines",
        "time_zone": "Asia/Manila",
        "currency": "PHP",
        "work_days": MON_FRI,
        "cities": ["manila", "quezon city", "makati", "cebu", "davao"],
    },
    "EG": {"name": "Egypt", "time_zone": "Africa/Cairo", "currency": "EGP", "work_days": SUN_THU, "cities": ["cairo", "giza", "alexandria"]},
    "JO": {"name": "Jordan", "time_zone": "Asia/Amman", "currency": "JOD", "work_days": SUN_THU, "cities": ["amman", "irbid", "zarqa"]},
    "LB": {"name": "Lebanon", "time_zone": "Asia/Beirut", "currency": "LBP", "work_days": MON_FRI, "cities": ["beirut", "tripoli"]},
    "GB": {
        "name": "United Kingdom",
        "time_zone": "Europe/London",
        "currency": "GBP",
        "work_days": MON_FRI,
        "cities": ["london", "manchester", "birmingham", "edinburgh", "glasgow", "leeds", "bristol"],
    },
    "US": {
        "name": "United States",
        "time_zone": "America/New_York",
        "currency": "USD",
        "work_days": MON_FRI,
        "cities": ["new york", "san francisco", "los angeles", "chicago", "boston", "seattle", "austin"],
    },
    "CA": {
        "name": "Canada",
        "time_zone": "America/Toronto",
        "currency": "CAD",
        "work_days": MON_FRI,
        "cities": ["toronto", "vancouver", "montreal", "calgary", "ottawa"],
    },
    "DE": {
        "name": "Germany",
        "time_zone": "Europe/Berlin",
        "currency": "EUR",
        "work_days": MON_FRI,
        "cities": ["berlin", "munich", "hamburg", "frankfurt", "cologne"],
    },
    "FR": {
        "name": "France",
        "time_zone": "Europe/Paris",
        "currency": "EUR",
        "work_days": MON_FRI,
        "cities": ["paris", "lyon", "marseille", "toulouse"],
    },
    "AU": {
        "name": "Australia",
        "time_zone": "Australia/Sydney",
        "currency": "AUD",
        "work_days": MON_FRI,
        "cities": ["sydney", "melbourne", "brisbane", "perth", "adelaide"],
    },
    "SG": {"name": "Singapore", "time_zone": "Asia/Singapore", "currency": "SGD", "work_days": MON_FRI, "cities": ["singapore"]},
}

# A company whose own country has no preset (and no target countries set) uses these
FALLBACK = {"time_zone": "UTC", "currency": "USD", "work_days": MON_FRI}

# Posting hours (local time) that the posting-time slots cover, unless the company sets its own
POSTING_HOURS = {"start": 8, "end": 20}

# Currencies a company can pick: every preset country's currency plus the common ones for international deals
CURRENCIES = sorted({c["currency"] for c in COUNTRIES.values()} | {"USD", "EUR", "GBP"})

INDUSTRIES: dict[str, dict] = {
    "education": {"label": "Education", "keywords": ["education", "e-learning", "school"]},
    "healthcare": {"label": "Healthcare", "keywords": ["hospital", "health", "medical", "pharma"]},
    "technology": {"label": "Technology", "keywords": ["software", "information technology", "it services", "internet"]},
    "financial_services": {"label": "Financial services", "keywords": ["bank", "financial", "insurance", "investment"]},
    "real_estate": {"label": "Real estate", "keywords": ["real estate", "property", "construction"]},
    "retail": {"label": "Retail and e-commerce", "keywords": ["retail", "e-commerce", "consumer goods"]},
    "hospitality": {"label": "Hospitality and travel", "keywords": ["hospitality", "hotel", "travel", "restaurant"]},
    "government": {"label": "Government and public sector", "keywords": ["government", "public", "administration"]},
    "manufacturing": {"label": "Manufacturing", "keywords": ["manufacturing", "industrial", "machinery"]},
    "logistics": {"label": "Logistics and trading", "keywords": ["logistics", "transportation", "trading", "supply chain"]},
    "energy": {"label": "Energy", "keywords": ["oil", "gas", "energy", "utilities", "renewable"]},
}

MAX_TARGET_COUNTRIES = 10
MAX_TARGET_INDUSTRIES = 10
MAX_TARGET_CITIES = 50
MAX_TOPICS = 40
