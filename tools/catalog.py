"""Demo catalogue: fictional channels, films and series.

Every name here is invented. Video comes from Pixabay or Pexels (free licences,
commercial use allowed, no attribution required). Change titles or search terms freely;
build_demo.py reads everything from this file.
"""

# --------------------------------------------------------------------------
# Live channels
#   logo: (style, background, foreground, accent)
#   style picks one of the logo layouts in build_demo.py
# --------------------------------------------------------------------------
CHANNELS = [
    # id,            name,                group,            searches,                                             logo
    ("arena1",      "Arena Sport 1 HD",   "Sport",          ["soccer players match", "soccer game stadium crowd", "football match players"],    ("badge", "#0E7C3A", "#FFFFFF", "#B6F36B")),
    ("arena2",      "Arena Sport 2 HD",   "Sport",          ["basketball game", "tennis match"],                 ("badge", "#0E7C3A", "#FFFFFF", "#B6F36B")),
    ("velocity",    "Velocity",           "Sport",          ["motorsport race track", "cycling race"],           ("slant", "#E63B2E", "#FFFFFF", "#111111")),
    ("summit",      "Summit Outdoor",     "Sport",          ["surfing waves", "skiing mountain", "climbing"],    ("peak", "#1F4E79", "#FFFFFF", "#7FC8F8")),
    ("cinema1",     "Cinema One",         "Movies",         ["cinematic city night", "film noir street"],        ("serif", "#111111", "#F2C14E", "#F2C14E")),
    ("nightfall",   "Nightfall",          "Movies",         ["neon city rain", "car driving at night"],          ("moon", "#1B1035", "#E9E3FF", "#8E7CFF")),
    ("laughline",   "Laughline",          "Entertainment",  ["friends laughing", "party celebration"],           ("round", "#FFB000", "#1A1A1A", "#FF5C8A")),
    ("wildlands",   "Wildlands",          "Documentary",    ["wild animals savanna", "lion", "elephants"],       ("leaf", "#2F5D3A", "#F4EBD0", "#C9A227")),
    ("deepblue",    "Deep Blue",          "Documentary",    ["underwater ocean fish", "coral reef"],             ("wave", "#003B73", "#FFFFFF", "#00B4D8")),
    ("nordlicht",   "Nordlicht",          "Documentary",    ["northern lights", "iceland landscape"],            ("thin", "#0B132B", "#C6F7E2", "#5BC0BE")),
    ("skyline",     "Skyline",            "Documentary",    ["aerial city drone", "skyscrapers aerial"],         ("block", "#F4F4F4", "#111111", "#FF6B35")),
    ("newsdesk",    "Newsdesk 24",        "News",           ["city traffic timelapse", "busy street people"],    ("news", "#B3001B", "#FFFFFF", "#FFFFFF")),
    ("market",      "Market Today",       "News",           ["stock market screen", "office business meeting"],  ("block", "#0D1B2A", "#FFFFFF", "#3FA7D6")),
    ("kidszone",    "Kids Zone",          "Kids",           ["kids playing outside", "puppy playing"],           ("bubble", "#00A6ED", "#FFFFFF", "#FFD23F")),
    ("pulse",       "Pulse",              "Music",          ["concert crowd lights", "dj performing"],           ("pulse", "#111111", "#FF2E88", "#FF2E88")),
    ("taste",       "Taste",              "Lifestyle",      ["cooking chef kitchen", "food preparation"],        ("script", "#FFF4E6", "#C0392B", "#C0392B")),
    ("wanderlust",  "Wanderlust",         "Lifestyle",      ["travel beach drone", "mountain road trip"],        ("thin", "#FFFFFF", "#0F4C5C", "#E36414")),
    ("fitlife",     "FitLife",            "Lifestyle",      ["fitness workout gym", "yoga outdoor"],             ("slant", "#1A1A1A", "#C6FF00", "#C6FF00")),
]

# --------------------------------------------------------------------------
# Films: title, year, genre (EPG/poster grade), group, searches, tagline
# --------------------------------------------------------------------------
MOVIES = [
    ("Northbound",       2025, "drama",    "Movies | New",      ["snow road car winter"],        "Some roads only go one way."),
    ("The Quiet Coast",  2024, "drama",    "Movies | Drama",    ["lonely beach cliffs"],         "Everything comes back with the tide."),
    ("Neon Hours",       2026, "thriller", "Movies | New",      ["neon street night"],           "The city never sleeps. Neither does she."),
    ("Below Zero",       2025, "thriller", "Movies | Thriller", ["frozen lake ice"],             "Cold is only the beginning."),
    ("Last Light",       2024, "drama",    "Movies | Drama",    ["sunset field silhouette"],     "One summer. One chance."),
    ("Paper Cities",     2025, "scifi",    "Movies | Sci-Fi",   ["futuristic city aerial"],      "Built overnight. Gone by morning."),
    ("The Long Drive",   2026, "comedy",   "Movies | New",      ["road trip friends car"],       "Two brothers. One car. No plan."),
    ("Saltwater",        2024, "adventure","Movies | Adventure",["sailing boat ocean"],          "Home is where the wind takes you."),
    ("Ember",            2025, "thriller", "Movies | Thriller", ["campfire night forest"],       "Don't let it go out."),
    ("Glasshouse",       2026, "scifi",    "Movies | Sci-Fi",   ["modern glass architecture"],   "Nothing stays hidden forever."),
    ("Altitude",         2025, "adventure","Movies | Adventure",["mountain climbers summit"],    "The higher you go, the less you need."),
    ("Small Hours",      2024, "comedy",   "Movies | Comedy",   ["late night diner"],            "Nothing good happens after 2 am. Almost."),
]

# --------------------------------------------------------------------------
# Series: title, year, genre, group, episodes: list of (season, episode, searches)
# --------------------------------------------------------------------------
SERIES = [
    ("Harbour Lane", 2025, "drama", "Series | Drama",
     [(1, e, ["harbor town boats", "seaside village", "fishing port"]) for e in range(1, 7)]),
    ("Wild Frontiers", 2026, "adventure", "Series | Documentary",
     [(1, e, ["wildlife documentary", "desert landscape", "rainforest"]) for e in range(1, 5)]),
]

# Clips that were checked and rejected (brand logos, wrong subject).
# fetch drops them from the manifest and never picks them again.
EXCLUDE = {
    "pixabay-115663",   # arena2: arcade basketball machine with printed brand
    "pixabay-29887",    # taste: tablet showing a real recipe website
    # arena1: no actual match play, replaced by new searches
    "pixabay-122965", "pixabay-239964", "pixabay-122966",
    "pixabay-34604", "pixabay-208387", "pixabay-202749",
}

# EPG programme titles per channel group
EPG_TITLES = {
    "Sport": ["Matchday Live", "Highlights of the Week", "Arena Talk", "Classic Matches",
              "The Big Preview", "Training Ground", "Final Whistle", "Road to the Cup"],
    "Movies": ["Late Night Premiere", "Movie of the Week", "Director's Cut", "Night Shift",
               "Saturday Feature", "Cult Classics", "First Look", "Double Bill"],
    "Entertainment": ["The Friday Show", "Laugh Out Loud", "Weekend Live", "Stand-Up Stage",
                      "Game Night", "Best of the Year", "Morning Mix"],
    "Documentary": ["Planet Unseen", "Life in the Wild", "Ocean Stories", "Above the Clouds",
                    "Hidden Places", "The Great Migration", "Earth at Night", "Wild Seasons"],
    "News": ["News at Six", "Morning Briefing", "World Today", "Business Report",
             "Weather & Traffic", "The Debate", "Evening Update", "Markets Live"],
    "Kids": ["Adventure Club", "Little Explorers", "Story Time", "Animal Friends",
             "Build It!", "Playground", "Sunny Days"],
    "Music": ["Live on Stage", "Top 20", "Club Night", "Acoustic Sessions",
              "Festival Summer", "New Releases", "Throwback Hits"],
    "Lifestyle": ["Kitchen Stories", "Weekend Getaway", "Home & Garden", "Fit in 30",
                  "Street Food Tour", "Coast to Coast", "Fresh Start"],
}

EPG_DESC = {
    "Sport": "Live coverage, analysis and the best moments from today's games.",
    "Movies": "A feature presentation, uncut and in full HD.",
    "Entertainment": "Comedy, games and guests from around the country.",
    "Documentary": "Remarkable stories from the natural world, filmed in stunning detail.",
    "News": "The latest headlines, interviews and background reports.",
    "Kids": "Fun and adventure for young viewers.",
    "Music": "Concerts, charts and the sound of the moment.",
    "Lifestyle": "Food, travel and ideas for everyday life.",
}
