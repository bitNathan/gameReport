
# TODO not sure if storing these as lists is the best way I could structure
# this, but we will be looping over  them

# Popular lists by genre or tag, each fetched three pages deep below
POPULAR_GENRES = [
    "https://itch.io/games/genre-action.xml",
    "https://itch.io/games/genre-adventure.xml",
    "https://itch.io/games/genre-platformer.xml",
    "https://itch.io/games/genre-puzzle.xml",
    "https://itch.io/games/genre-shooter.xml",
    "https://itch.io/games/genre-simulation.xml",
    "https://itch.io/games/genre-sports.xml",
    "https://itch.io/games/genre-strategy.xml",
    "https://itch.io/games/genre-visual-novel.xml",
    "https://itch.io/games/genre-rpg.xml",
    "https://itch.io/games/tag-card-game.xml",
    "https://itch.io/games/tag-educational.xml",
    "https://itch.io/games/tag-fighting.xml",
    "https://itch.io/games/tag-interactive-fiction.xml",
    "https://itch.io/games/tag-racing.xml",
    "https://itch.io/games/tag-rhythm.xml",
    "https://itch.io/games/tag-survival.xml",
]

# ── DAILY: Popular (rank signal) ──
POPULAR = [
    "https://itch.io/games.xml",
    "https://itch.io/games.xml?page=2",
    "https://itch.io/games.xml?page=3",
    "https://itch.io/games/platform-android.xml",
    "https://itch.io/games/platform-android.xml?page=2",
    "https://itch.io/games/platform-android.xml?page=3",
    "https://itch.io/games/platform-ios.xml",
    "https://itch.io/games/platform-ios.xml?page=2",
    "https://itch.io/games/platform-ios.xml?page=3",
    *(f"{url}{page}" for url in POPULAR_GENRES
      for page in ("", "?page=2", "?page=3")),
]

# ── DAILY: New & Popular (momentum signal) ──
NEW_AND_POPULAR = [
    "https://itch.io/games/new-and-popular.xml",
    "https://itch.io/games/new-and-popular.xml?page=2",
    "https://itch.io/games/new-and-popular.xml?page=3",
    "https://itch.io/games/new-and-popular/platform-android.xml",
    "https://itch.io/games/new-and-popular/platform-android.xml?page=2",
    "https://itch.io/games/new-and-popular/platform-android.xml?page=3",
    "https://itch.io/games/new-and-popular/platform-ios.xml",
    "https://itch.io/games/new-and-popular/platform-ios.xml?page=2",
    "https://itch.io/games/new-and-popular/platform-ios.xml?page=3",
    "https://itch.io/games/new-and-popular/genre-action.xml",
    "https://itch.io/games/new-and-popular/genre-adventure.xml",
    "https://itch.io/games/new-and-popular/genre-platformer.xml",
    "https://itch.io/games/new-and-popular/genre-puzzle.xml",
    "https://itch.io/games/new-and-popular/genre-shooter.xml",
    "https://itch.io/games/new-and-popular/genre-simulation.xml",
    "https://itch.io/games/new-and-popular/genre-sports.xml",
    "https://itch.io/games/new-and-popular/genre-strategy.xml",
    "https://itch.io/games/new-and-popular/genre-visual-novel.xml",
    "https://itch.io/games/new-and-popular/genre-rpg.xml",
    "https://itch.io/games/new-and-popular/tag-card-game.xml",
    "https://itch.io/games/new-and-popular/tag-educational.xml",
    "https://itch.io/games/new-and-popular/tag-fighting.xml",
    "https://itch.io/games/new-and-popular/tag-interactive-fiction.xml",
    "https://itch.io/games/new-and-popular/tag-racing.xml",
    "https://itch.io/games/new-and-popular/tag-rhythm.xml",
    "https://itch.io/games/new-and-popular/tag-survival.xml",
]

# ── DAILY: sales, ratings, editorial, updates ──
# TODO JSON page requests need to be parsed seperately
SALES_RATINGS_UPDATES = [
    "https://itch.io/games/top-sellers.xml",
    "https://itch.io/games/top-sellers/platform-android.xml",
    # "https://itch.io/games/top-rated?format=json",
    # "https://itch.io/games/top-rated?format=json&page=2",
    "https://itch.io/feed/featured.xml",
    # "https://itch.io/devlogs.xml",
]

# ── DAILY: result counts (HTML; grep "[0-9,]+ results") ──
RESULT_COUNT_PAGES = [
    "https://itch.io/games",
    "https://itch.io/games/platform-android",
    "https://itch.io/games/platform-ios",
    "https://itch.io/games/genre-action",
    "https://itch.io/games/genre-adventure",
    "https://itch.io/games/genre-platformer",
    "https://itch.io/games/genre-puzzle",
    "https://itch.io/games/genre-shooter",
    "https://itch.io/games/genre-simulation",
    "https://itch.io/games/genre-sports",
    "https://itch.io/games/genre-strategy",
    "https://itch.io/games/genre-visual-novel",
    "https://itch.io/games/genre-rpg",
    "https://itch.io/games/tag-card-game",
    "https://itch.io/games/tag-educational",
    "https://itch.io/games/tag-fighting",
    "https://itch.io/games/tag-interactive-fiction",
    "https://itch.io/games/tag-racing",
    "https://itch.io/games/tag-rhythm",
    "https://itch.io/games/tag-survival",
]

# ── HOURLY: new uploads (supply) ──
NEW_UPLOADS = [
    "https://itch.io/feed/new.xml",
]

# ── WEEKLY (optional): engines + asset trends ──
ENGINES_AND_ASSETS = [
    "https://itch.io/games/top-sellers/made-with-godot.xml",
    "https://itch.io/games/top-sellers/made-with-unity.xml",
    "https://itch.io/games/top-sellers/made-with-gamemaker.xml",
    "https://itch.io/games/top-sellers/made-with-pico-8.xml",
    "https://itch.io/game-assets/top-sellers.xml",
    "https://itch.io/game-assets/new-and-popular.xml",
]

# Every active endpoint, in the order above
# RESULT_COUNT_PAGES not included due to html, TODO parse seperately
ENDPOINTS = [
    *POPULAR,
    *NEW_AND_POPULAR,
    *SALES_RATINGS_UPDATES,
    # *RESULT_COUNT_PAGES,
    *NEW_UPLOADS,
    *ENGINES_AND_ASSETS,
]
