"""Semantic overlap discovery & personalized conversation starter engine."""

from __future__ import annotations

import json
import os
import random
import re
import urllib.error
import urllib.request
from difflib import SequenceMatcher
from typing import Any

# Domain taxonomy: domain -> {label, color, icon, subclusters: {subcluster_name: [terms]}}
TAXONOMY: dict[str, dict[str, Any]] = {
    "sports": {
        "label": "Sports & Athletics",
        "accent": "#0EA5E9",
        "bridge_note": "shared love for competition, momentum, and clutch moments",
        "subclusters": {
            "Team Ball Sports": [
                "cricket", "football", "soccer", "basketball", "volleyball",
                "baseball", "rugby", "hockey", "futsal", "handball", "ipl",
                "premier league", "nba", "champions league", "world cup",
            ],
            "Racket & Precision Sports": [
                "tennis", "badminton", "table tennis", "ping pong", "squash",
                "padel", "pickleball", "golf", "archery", "bowling",
            ],
            "Endurance & Combat": [
                "swimming", "cycling", "marathon", "sprinting", "boxing",
                "mma", "ufc", "f1", "formula 1", "motorsport", "karate",
            ],
        },
    },
    "food": {
        "label": "Food & Culinary",
        "accent": "#F97316",
        "bridge_note": "shared appreciation for flavor, ritual, and memorable meals",
        "subclusters": {
            "Cafe & Craft Drinks": [
                "coffee", "espresso", "matcha", "chai", "tea", "boba",
                "latte art", "specialty coffee", "cold brew", "mocktails", "wine",
            ],
            "World & Street Flavors": [
                "sushi", "ramen", "tacos", "pizza", "pasta", "biryani",
                "street food", "dim sum", "thai food", "korean bbq", "italian food",
                "japanese food", "indian food", "mexican food", "burgers", "momos",
            ],
            "Cooking & Baking": [
                "cooking", "baking", "pastry", "sourdough", "desserts",
                "chocolate", "ice cream", "food blogging", "fine dining", "brunch",
            ],
        },
    },
    "cinema": {
        "label": "Cinema & Storytelling",
        "accent": "#EC4899",
        "bridge_note": "drawn to unforgettable worlds, tension, and visual storytelling",
        "subclusters": {
            "Film & Directors": [
                "movies", "cinema", "film", "christopher nolan", "inception",
                "interstellar", "scifi movies", "thrillers", "romcoms", "horror",
                "documentaries", "bollywood", "indie films", "oscars", "a24",
            ],
            "Series & Animation": [
                "tv shows", "netflix", "anime", "studio ghibli", "kdrama",
                "sitcoms", "true crime", "mystery series", "web series", "marvel",
            ],
        },
    },
    "music": {
        "label": "Music & Sound",
        "accent": "#8B5CF6",
        "bridge_note": "connected through rhythm, mood, and the soundtracks of life",
        "subclusters": {
            "Genres & Listening": [
                "music", "indie", "indie rock", "lo-fi", "lofi", "jazz", "hip hop",
                "rap", "pop", "classical", "edm", "techno", "house music", "kpop",
                "bollywood music", "r&b", "soul", "rock", "vinyl", "playlists",
            ],
            "Instruments & Live": [
                "guitar", "piano", "drums", "singing", "songwriting", "concerts",
                "music festivals", "ukulele", "violin", "djing", "music production",
            ],
        },
    },
    "travel": {
        "label": "Travel & Outdoors",
        "accent": "#10B981",
        "bridge_note": "restless curiosity for new horizons, trails, and detours",
        "subclusters": {
            "Nature & Adventure": [
                "hiking", "trekking", "camping", "mountains", "beaches",
                "stargazing", "nature", "national parks", "surfing", "scuba diving",
                "rock climbing", "kayaking", "sunsets",
            ],
            "Exploration & Journeys": [
                "travel", "road trips", "solo travel", "backpacking", "city walks",
                "train journeys", "architecture", "museums", "cultural travel", "flights",
            ],
        },
    },
    "tech": {
        "label": "Tech & Building",
        "accent": "#6366F1",
        "bridge_note": "builders' mindset—curious about how systems and ideas come alive",
        "subclusters": {
            "Software & AI": [
                "coding", "programming", "python", "javascript", "web dev",
                "ai", "artificial intelligence", "machine learning", "data science",
                "cybersecurity", "open source", "hackathons", "startups", "product",
            ],
            "Hardware & Craft": [
                "robotics", "gadgets", "keyboards", "mechanical keyboards", "3d printing",
                "arduino", "vr", "ar", "tech", "apple", "linux",
            ],
        },
    },
    "gaming": {
        "label": "Games & Strategy",
        "accent": "#14B8A6",
        "bridge_note": "love for clever tactics, playful rivalry, and immersive worlds",
        "subclusters": {
            "Video Games": [
                "gaming", "valorant", "minecraft", "zelda", "elden ring",
                "fifa", "csgo", "counter strike", "league of legends", "nintendo",
                "playstation", "rpgs", "indie games", "esports",
            ],
            "Tabletop & Mind Games": [
                "chess", "board games", "catan", "puzzles", "sudoku",
                "escape rooms", "poker", "trivia", "crosswords", "dungeons and dragons",
            ],
        },
    },
    "books": {
        "label": "Books & Big Ideas",
        "accent": "#F59E0B",
        "bridge_note": "minds that love rabbit holes, perspective shifts, and late-night ideas",
        "subclusters": {
            "Reading & Writing": [
                "reading", "books", "fiction", "fantasy", "sci-fi", "mystery",
                "poetry", "writing", "journaling", "memoirs", "graphic novels",
                "manga", "bookstores", "libraries",
            ],
            "Ideas & Inquiry": [
                "philosophy", "psychology", "history", "podcasts", "behavioral economics",
                "stoicism", "mythology", "sociology", "geopolitics", "biographies",
            ],
        },
    },
    "art": {
        "label": "Art & Design",
        "accent": "#A855F7",
        "bridge_note": "sharp eye for aesthetics, composition, and making things tactile",
        "subclusters": {
            "Design & Visuals": [
                "design", "ui design", "ux", "graphic design", "typography",
                "illustration", "minimalism", "interior design", "fashion", "thrifting",
                "sneakers", "streetwear", "color theory",
            ],
            "Fine & Analog Art": [
                "painting", "sketching", "drawing", "pottery", "ceramics",
                "origami", "calligraphy", "sculpting", "art galleries", "crafts",
            ],
        },
    },
    "photo": {
        "label": "Photography & Visuals",
        "accent": "#06B6D4",
        "bridge_note": "habit of noticing quiet light, framing moments, and visual memory",
        "subclusters": {
            "Camera & Video": [
                "photography", "street photography", "film photography", "polaroid",
                "videography", "filmmaking", "editing", "drones", "portraits", "astrophotography",
            ],
        },
    },
    "wellness": {
        "label": "Fitness & Mindfulness",
        "accent": "#22C55E",
        "bridge_note": "grounded energy—caring about clarity, movement, and rituals",
        "subclusters": {
            "Movement & Wellness": [
                "gym", "fitness", "running", "yoga", "pilates", "meditation",
                "mindfulness", "calisthenics", "morning walks", "skincare", "sleep",
                "breathwork", "mental health",
            ],
        },
    },
    "science": {
        "label": "Science & Cosmos",
        "accent": "#3B82F6",
        "bridge_note": "wonder about how the universe works from atoms to galaxies",
        "subclusters": {
            "Discovery & Space": [
                "astronomy", "space", "astrophysics", "physics", "biology",
                "neuroscience", "climate", "sustainability", "math", "cosmos", "nasa",
            ],
        },
    },
    "pets": {
        "label": "Animals & Nature Care",
        "accent": "#84CC16",
        "bridge_note": "soft spot for living things, companionship, and everyday warmth",
        "subclusters": {
            "Pets & Plants": [
                "dogs", "cats", "pets", "puppies", "houseplants", "gardening",
                "wildlife", "birdwatching", "aquariums",
            ],
        },
    },
    "culture": {
        "label": "Comedy, Languages & Culture",
        "accent": "#EF4444",
        "bridge_note": "wit, curiosity about people, and finding humor across cultures",
        "subclusters": {
            "Wit & World": [
                "standup comedy", "comedy", "memes", "languages", "spanish",
                "japanese", "french", "volunteering", "dancing", "salsa",
                "theatre", "improv", "debate",
            ],
        },
    },
}

# Cross-domain bridges so non-identical domains still spark insightful connections
CROSS_DOMAIN_BRIDGES: dict[tuple[str, str], dict[str, str]] = {
    ("photo", "travel"): {
        "label": "Visual Storytelling & Exploration",
        "reason": "capturing places, light, and fleeting moments on the move",
    },
    ("food", "travel"): {
        "label": "Cultural & Culinary Discovery",
        "reason": "exploring places through local kitchens, markets, and street flavors",
    },
    ("art", "tech"): {
        "label": "Creative Technology & Craft",
        "reason": "blending aesthetic taste with interactive building",
    },
    ("books", "cinema"): {
        "label": "Deep Narrative & Worldbuilding",
        "reason": "falling in love with rich stories, pacing, and character arcs",
    },
    ("music", "cinema"): {
        "label": "Atmosphere & Soundtracks",
        "reason": "experiencing emotion through rhythm, scores, and mood",
    },
    ("gaming", "tech"): {
        "label": "Systems, Strategy & Play",
        "reason": "curiosity about rules, mechanics, and clever problem solving",
    },
    ("sports", "wellness"): {
        "label": "Discipline, Energy & Flow",
        "reason": "pushing limits, building habits, and chasing the flow state",
    },
    ("books", "science"): {
        "label": "Curiosity & Big Questions",
        "reason": "untangling how minds, societies, and the cosmos work",
    },
    ("art", "photo"): {
        "label": "Composition & Visual Eye",
        "reason": "noticing beauty in color, framing, and subtle textures",
    },
    ("music", "culture"): {
        "label": "Live Energy & Expression",
        "reason": "connecting with crowds, rhythm, and expressive storytelling",
    },
}

ALIASES: dict[str, str] = {
    "soccer": "football",
    "bball": "basketball",
    "pingpong": "ping pong",
    "ml": "machine learning",
    "ai/ml": "ai",
    "sci fi": "sci-fi",
    "scifi": "sci-fi",
    "k drama": "kdrama",
    "k-drama": "kdrama",
    "k-pop": "kpop",
    "k pop": "kpop",
    "lofi": "lo-fi",
    "lo fi": "lo-fi",
    "ui/ux": "ui design",
    "ux design": "ux",
    "stand up": "standup comedy",
    "stand-up": "standup comedy",
    "standup": "standup comedy",
    "coding/dev": "coding",
    "software engineering": "coding",
    "formula1": "formula 1",
    "f1 racing": "f1",
    "trek": "trekking",
    "hike": "hiking",
    "photog": "photography",
    "streetfood": "street food",
    "boardgame": "board games",
    "videogames": "gaming",
    "video games": "gaming",
    "dogs & cats": "pets",
    "dog": "dogs",
    "cat": "cats",
    "books & reading": "reading",
    "film": "movies",
    "films": "movies",
    "tea & coffee": "coffee",
    "specialty coffee": "coffee",
}

DEMO_PERSONAS: list[dict[str, Any]] = [
    {
        "id": "campus-strangers",
        "title": "Campus Coffee Queue",
        "subtitle": "Cricket meets Football, Nolan meets Ghibli",
        "person_a_name": "Aarav",
        "person_b_name": "Meera",
        "person_a_interests": [
            "Cricket", "Coffee", "Inception", "Indie Rock", "Python", "Hiking", "Chess", "Street Food"
        ],
        "person_b_interests": [
            "Football", "Matcha", "Interstellar", "Lo-fi", "UI Design", "Camping", "Photography", "Ramen"
        ],
    },
    {
        "id": "hackathon-duo",
        "title": "Late-Night Hackathon Table",
        "subtitle": "Builders, playlists & midnight snacks",
        "person_a_name": "Kabir",
        "person_b_name": "Sana",
        "person_a_interests": [
            "AI", "Coffee", "Valorant", "Mechanical Keyboards", "Jazz", "Standup Comedy", "F1"
        ],
        "person_b_interests": [
            "Design", "Coffee", "Board Games", "Podcasts", "Vinyl", "Biryani", "Badminton"
        ],
    },
    {
        "id": "creative-souls",
        "title": "Train Compartment 4B",
        "subtitle": "Analog cameras, essays & mountain trails",
        "person_a_name": "Rohan",
        "person_b_name": "Ananya",
        "person_a_interests": [
            "Film Photography", "Studio Ghibli", "Guitar", "Philosophy", "Mountains", "Espresso", "Sketching"
        ],
        "person_b_interests": [
            "Road Trips", "Documentaries", "Piano", "Journaling", "Stargazing", "Chai", "Pottery"
        ],
    },
]

# Build reverse lookup index once at module load
_TERM_INDEX: dict[str, list[tuple[str, str]]] = {}
_ALL_SUGGESTIONS: list[dict[str, str]] = []

for _dom_id, _dom in TAXONOMY.items():
    for _sub_name, _terms in _dom["subclusters"].items():
        for _term in _terms:
            _norm = _term.lower().strip()
            _TERM_INDEX.setdefault(_norm, []).append((_dom_id, _sub_name))
            _ALL_SUGGESTIONS.append(
                {
                    "name": _term.title() if _term.islower() and len(_term) > 3 else _term.upper() if _term in ("ai", "f1", "vr", "ar", "ux", "nba", "ipl", "ufc", "mma") else _term.title(),
                    "domain": _dom_id,
                    "domain_label": _dom["label"],
                    "subcluster": _sub_name,
                    "accent": _dom["accent"],
                }
            )


def _normalize(raw: str) -> str:
    cleaned = re.sub(r"\s+", " ", raw.strip().lower())
    cleaned = cleaned.replace("&", "and")
    return ALIASES.get(cleaned, cleaned)


def _canonical_display(raw: str) -> str:
    return re.sub(r"\s+", " ", raw.strip())


def _classify_interest(raw: str) -> dict[str, Any]:
    norm = _normalize(raw)
    if norm in _TERM_INDEX:
        dom_id, sub_name = _TERM_INDEX[norm][0]
        dom = TAXONOMY[dom_id]
        return {
            "raw": _canonical_display(raw),
            "norm": norm,
            "domain": dom_id,
            "domain_label": dom["label"],
            "subcluster": sub_name,
            "accent": dom["accent"],
            "matched_term": norm,
        }

    # Substring or token containment match
    tokens = set(re.findall(r"[a-z0-9]+", norm))
    best_match: tuple[float, str, str, str] | None = None
    for term, entries in _TERM_INDEX.items():
        term_tokens = set(re.findall(r"[a-z0-9]+", term))
        if term in norm or norm in term:
            score = 0.88
        elif tokens and term_tokens:
            overlap = len(tokens & term_tokens) / max(len(tokens), len(term_tokens))
            seq = SequenceMatcher(None, norm, term).ratio()
            score = max(overlap * 0.92, seq)
        else:
            score = SequenceMatcher(None, norm, term).ratio()
        if score >= 0.72 and (best_match is None or score > best_match[0]):
            dom_id, sub_name = entries[0]
            best_match = (score, dom_id, sub_name, term)

    if best_match:
        _, dom_id, sub_name, term = best_match
        dom = TAXONOMY[dom_id]
        return {
            "raw": _canonical_display(raw),
            "norm": norm,
            "domain": dom_id,
            "domain_label": dom["label"],
            "subcluster": sub_name,
            "accent": dom["accent"],
            "matched_term": term,
        }

    return {
        "raw": _canonical_display(raw),
        "norm": norm,
        "domain": "unique",
        "domain_label": "Signature Interests",
        "subcluster": "Personal Spark",
        "accent": "#64748B",
        "matched_term": norm,
    }


def get_suggestions(query: str = "", limit: int = 36) -> dict[str, Any]:
    q = query.strip().lower()
    seen: set[str] = set()
    items: list[dict[str, str]] = []
    for item in _ALL_SUGGESTIONS:
        key = item["name"].lower()
        if key in seen:
            continue
        if q and q not in key and q not in item["domain_label"].lower() and q not in item["subcluster"].lower():
            continue
        seen.add(key)
        items.append(item)
        if len(items) >= limit:
            break
    return {
        "suggestions": items,
        "personas": DEMO_PERSONAS,
        "categories": [
            {"id": k, "label": v["label"], "accent": v["accent"]}
            for k, v in TAXONOMY.items()
        ],
    }


def analyze_overlap(
    person_a_name: str,
    person_b_name: str,
    person_a_interests: list[str],
    person_b_interests: list[str],
) -> dict[str, Any]:
    """Compute exact, related, and cross-domain overlaps + graph visualization payload."""
    a_clean = []
    seen_a: set[str] = set()
    for item in person_a_interests:
        disp = _canonical_display(item)
        if disp and _normalize(disp) not in seen_a:
            seen_a.add(_normalize(disp))
            a_clean.append(_classify_interest(disp))

    b_clean = []
    seen_b: set[str] = set()
    for item in person_b_interests:
        disp = _canonical_display(item)
        if disp and _normalize(disp) not in seen_b:
            seen_b.add(_normalize(disp))
            b_clean.append(_classify_interest(disp))

    exact_matches: list[dict[str, Any]] = []
    related_matches: list[dict[str, Any]] = []
    cross_matches: list[dict[str, Any]] = []

    matched_a_norms: set[str] = set()
    matched_b_norms: set[str] = set()

    # 1. Exact matches (after alias normalization or high string similarity)
    for item_a in a_clean:
        for item_b in b_clean:
            if item_b["norm"] in matched_b_norms:
                continue
            sim = SequenceMatcher(None, item_a["norm"], item_b["norm"]).ratio()
            if item_a["norm"] == item_b["norm"] or sim >= 0.90:
                matched_a_norms.add(item_a["norm"])
                matched_b_norms.add(item_b["norm"])
                exact_matches.append(
                    {
                        "type": "exact",
                        "a": item_a["raw"],
                        "b": item_b["raw"],
                        "category": item_a["domain_label"],
                        "domain": item_a["domain"],
                        "subcluster": item_a["subcluster"],
                        "accent": item_a["accent"],
                        "strength": 100,
                        "reason": f"Exact match! Both of you enjoy {item_a['raw']}.",
                    }
                )
                break

    # 2. Same-subcluster & same-domain related matches (e.g. cricket + football = Sports)
    for item_a in a_clean:
        if item_a["norm"] in matched_a_norms:
            continue
        best_candidate: tuple[int, dict[str, Any]] | None = None
        for item_b in b_clean:
            if item_b["norm"] in matched_b_norms:
                continue
            if item_a["domain"] != "unique" and item_a["domain"] == item_b["domain"]:
                weight = 88 if item_a["subcluster"] == item_b["subcluster"] else 74
                if best_candidate is None or weight > best_candidate[0]:
                    best_candidate = (weight, item_b)
        if best_candidate:
            weight, item_b = best_candidate
            matched_a_norms.add(item_a["norm"])
            matched_b_norms.add(item_b["norm"])
            dom = TAXONOMY[item_a["domain"]]
            same_sub = item_a["subcluster"] == item_b["subcluster"]
            bridge_label = (
                f"{dom['label']} · {item_a['subcluster']}"
                if same_sub
                else dom["label"]
            )
            reason = (
                f"{item_a['raw']} and {item_b['raw']} both live under {item_a['subcluster']} ({dom['label']}) — {dom['bridge_note']}."
                if same_sub
                else f"{item_a['raw']} and {item_b['raw']} connect through {dom['label']} — {dom['bridge_note']}."
            )
            related_matches.append(
                {
                    "type": "related",
                    "a": item_a["raw"],
                    "b": item_b["raw"],
                    "category": dom["label"],
                    "bridge_label": bridge_label,
                    "domain": item_a["domain"],
                    "subcluster": item_a["subcluster"],
                    "accent": dom["accent"],
                    "strength": weight,
                    "reason": reason,
                }
            )

    # 3. Cross-domain bridges (subtle common ground when domains complement each other)
    for item_a in a_clean:
        if item_a["norm"] in matched_a_norms:
            continue
        for item_b in b_clean:
            if item_b["norm"] in matched_b_norms:
                continue
            pair_key = tuple(sorted((item_a["domain"], item_b["domain"])))
            if pair_key in CROSS_DOMAIN_BRIDGES:
                bridge = CROSS_DOMAIN_BRIDGES[pair_key]  # type: ignore[index]
                matched_a_norms.add(item_a["norm"])
                matched_b_norms.add(item_b["norm"])
                cross_matches.append(
                    {
                        "type": "cross",
                        "a": item_a["raw"],
                        "b": item_b["raw"],
                        "category": bridge["label"],
                        "bridge_label": bridge["label"],
                        "domain": item_a["domain"],
                        "accent": "#7C3AED",
                        "strength": 62,
                        "reason": f"{item_a['raw']} + {item_b['raw']} form a {bridge['label']} bridge — {bridge['reason']}.",
                    }
                )
                break

    all_bridges = exact_matches + related_matches + cross_matches

    # Compute compatibility / overlap score (0-100)
    total_unique = max(len(a_clean) + len(b_clean) - len(exact_matches), 1)
    weighted_points = (
        len(exact_matches) * 2.2
        + len(related_matches) * 1.55
        + len(cross_matches) * 1.05
    )
    raw_ratio = weighted_points / max(min(len(a_clean), len(b_clean)) * 1.9, 1)
    overlap_score = int(min(98, max(18 if all_bridges else 12, round(raw_ratio * 88 + len(exact_matches) * 4))))
    if not a_clean or not b_clean:
        overlap_score = 0

    # Shared domains breakdown for radar/bars
    domain_scores: dict[str, dict[str, Any]] = {}
    for item in a_clean:
        d = item["domain"]
        if d == "unique":
            continue
        entry = domain_scores.setdefault(
            d,
            {"domain": d, "label": item["domain_label"], "accent": item["accent"], "a": 0, "b": 0},
        )
        entry["a"] += 1
    for item in b_clean:
        d = item["domain"]
        if d == "unique":
            continue
        entry = domain_scores.setdefault(
            d,
            {"domain": d, "label": item["domain_label"], "accent": item["accent"], "a": 0, "b": 0},
        )
        entry["b"] += 1

    shared_categories = []
    for d, info in domain_scores.items():
        both = min(info["a"], info["b"])
        total = info["a"] + info["b"]
        shared_categories.append(
            {
                "domain": d,
                "label": info["label"],
                "accent": info["accent"],
                "a_count": info["a"],
                "b_count": info["b"],
                "shared_strength": min(100, int((both * 2 / max(total, 1)) * 100)) if both else 0,
            }
        )
    shared_categories.sort(key=lambda x: (x["shared_strength"], x["a_count"] + x["b_count"]), reverse=True)

    # Archetype badge
    archetype = _pick_archetype(all_bridges, shared_categories, overlap_score)

    return {
        "person_a": {"name": person_a_name, "items": a_clean},
        "person_b": {"name": person_b_name, "items": b_clean},
        "exact_matches": exact_matches,
        "related_matches": related_matches,
        "cross_matches": cross_matches,
        "all_bridges": all_bridges,
        "unique_a": [x for x in a_clean if x["norm"] not in matched_a_norms],
        "unique_b": [x for x in b_clean if x["norm"] not in matched_b_norms],
        "shared_categories": shared_categories[:6],
        "overlap_score": overlap_score,
        "archetype": archetype,
        "stats": {
            "exact_count": len(exact_matches),
            "related_count": len(related_matches) + len(cross_matches),
            "total_a": len(a_clean),
            "total_b": len(b_clean),
            "total_connections": len(all_bridges),
        },
    }


def _pick_archetype(
    bridges: list[dict[str, Any]],
    categories: list[dict[str, Any]],
    score: int,
) -> dict[str, str]:
    top_domains = [c["domain"] for c in categories if c["shared_strength"] > 0]
    if score >= 82:
        return {
            "title": "Kindred Frequency",
            "tagline": "Surprisingly aligned wavelengths — you already finish half of each other's references.",
        }
    if "cinema" in top_domains or "books" in top_domains:
        return {
            "title": "The Late-Night Storytellers",
            "tagline": "Bound by worlds, plot twists, and ideas worth unpacking past midnight.",
        }
    if "food" in top_domains and ("travel" in top_domains or "photo" in top_domains):
        return {
            "title": "The Curious Wanderers",
            "tagline": "Always one good cup or scenic detour away from a great conversation.",
        }
    if "tech" in top_domains or "gaming" in top_domains:
        return {
            "title": "The Clever Strategists",
            "tagline": "Sharp minds who bond over systems, side quests, and playful debates.",
        }
    if "sports" in top_domains:
        return {
            "title": "The Clutch Rivals",
            "tagline": "Shared competitive spark, unforgettable comebacks, and instant camaraderie.",
        }
    if bridges:
        return {
            "title": "Unexpected Common Ground",
            "tagline": "Different paths on the surface, intriguing overlaps right underneath.",
        }
    return {
        "title": "Two Worlds Meeting",
        "tagline": "Fresh perspectives — the best conversations start from genuine curiosity.",
    }


def generate_starters(
    analysis: dict[str, Any],
    depth_mode: str = "light",
    remix_seed: int | None = None,
) -> list[dict[str, Any]]:
    """Generate exactly 10 tailored conversation starters grounded in exact & related overlaps."""
    rng = random.Random(remix_seed if remix_seed is not None else random.randint(1, 99999))
    a_name = analysis["person_a"]["name"]
    b_name = analysis["person_b"]["name"]
    exact = analysis["exact_matches"]
    related = analysis["related_matches"]
    cross = analysis["cross_matches"]
    unique_a = analysis["unique_a"]
    unique_b = analysis["unique_b"]

    starters: list[dict[str, Any]] = []
    used_prompts: set[str] = set()

    def add_starter(
        prompt: str,
        vibe: str,
        anchor: str,
        connection_type: str,
        follow_up: str,
    ) -> None:
        if prompt in used_prompts or len(starters) >= 10:
            return
        used_prompts.add(prompt)
        starters.append(
            {
                "id": len(starters) + 1,
                "prompt": prompt,
                "vibe": vibe,
                "anchor": anchor,
                "connection_type": connection_type,
                "follow_up": follow_up,
                "mode": depth_mode,
            }
        )

    # Templates by connection type and depth mode
    if depth_mode == "light":
        for m in exact:
            t = m["a"]
            options = [
                (
                    f"Since you both picked {t}, what is your most controversial or wildly unpopular opinion about {t}?",
                    "Friendly Debate",
                    f"Follow-up: Who wins the defense in 30 seconds?",
                ),
                (
                    f"Both {a_name} and {b_name} love {t} — what was the moment or memory that first hooked you on it?",
                    "Origin Story",
                    f"Follow-up: Rate your current obsession level from 1 to 10.",
                ),
                (
                    f"If {a_name} and {b_name} had to plan a spontaneous Saturday built entirely around {t}, what's the itinerary?",
                    "Playful Scenario",
                    f"Follow-up: Who's bringing the snacks?",
                ),
            ]
            chosen, vibe, fu = rng.choice(options)
            add_starter(chosen, vibe, f"Exact · {t}", "exact", fu)

        for m in related:
            a_item, b_item, cat = m["a"], m["b"], m["category"]
            options = [
                (
                    f"{a_name} brought {a_item} and {b_name} brought {b_item} ({cat}): pitch your favorite in 20 seconds to convince the other to try it!",
                    "Friendly Pitch",
                    f"Follow-up: What's the #1 beginner mistake people make with {a_item} or {b_item}?",
                ),
                (
                    f"You meet in {cat} with {a_item} and {b_item} — which crossover event or mashup between the two would actually be legendary?",
                    "Wildcard Mashup",
                    f"Follow-up: Give that mashup a ridiculous title.",
                ),
                (
                    f"From {a_item} to {b_item}, what's the greatest comeback, plot twist, or iconic moment you've witnessed in {cat}?",
                    "Highlight Reel",
                    f"Follow-up: Where were you when it happened?",
                ),
            ]
            chosen, vibe, fu = rng.choice(options)
            add_starter(chosen, vibe, f"{cat} · {a_item} ↔ {b_item}", "related", fu)

        for m in cross:
            a_item, b_item, cat = m["a"], m["b"], m["category"]
            add_starter(
                f"{a_name}'s {a_item} + {b_name}'s {b_item} create a '{cat}' vibe — if you teamed up on a weekend mini-project combining both, what would you make?",
                "Creative Spark",
                f"Bridge · {a_item} + {b_item}",
                "cross",
                "Follow-up: Who handles the chaos and who handles the plan?",
            )

        # Cross-pollination from unique interests
        for i in range(min(len(unique_a), len(unique_b))):
            ua = unique_a[i]["raw"]
            ub = unique_b[i]["raw"]
            add_starter(
                f"Curiosity swap: {a_name}, what's one thing people totally misunderstand about {ua}? And {b_name}, same question for {ub}!",
                "Icebreaker",
                f"Swap · {ua} & {ub}",
                "bridge",
                "Follow-up: Which one are you secretly more curious to try?",
            )
    else:
        # DEEP MODE
        for m in exact:
            t = m["a"]
            options = [
                (
                    f"You both share {t}. Beyond just being fun, what feeling or need in your life does {t} quietly fulfill for you?",
                    "Inner Why",
                    "Follow-up: Has what you love about it changed over the last 3 years?",
                ),
                (
                    f"Think of a specific day when {t} rescued your mood or made you feel completely present — what was happening around you?",
                    "Memory Anchor",
                    "Follow-up: Who was with you, or were you alone?",
                ),
                (
                    f"What has {t} taught each of you about patience, failure, or the kind of person you're becoming?",
                    "Life Lesson",
                    "Follow-up: Is there a quote or moment from it you still carry?",
                ),
            ]
            chosen, vibe, fu = rng.choice(options)
            add_starter(chosen, vibe, f"Exact · {t}", "exact", fu)

        for m in related:
            a_item, b_item, cat = m["a"], m["b"], m["category"]
            options = [
                (
                    f"{a_name} resonates with {a_item} while {b_name} gravitates toward {b_item} — what do your choices in {cat} say about your personality when no one is watching?",
                    "Mirror Prompt",
                    "Follow-up: Were you drawn to it early in life or later?",
                ),
                (
                    f"In {cat}, both {a_item} and {b_item} create a distinct kind of escape. When life gets noisy, what kind of atmosphere helps you feel most like yourself?",
                    "Sanctuary",
                    "Follow-up: What pulls you back to center fastest?",
                ),
                (
                    f"If someone wanted to truly understand {a_name} through {a_item} or {b_name} through {b_item}, what one moment or piece would you share with them first?",
                    "Story Essence",
                    "Follow-up: Why that one over everything else?",
                ),
            ]
            chosen, vibe, fu = rng.choice(options)
            add_starter(chosen, vibe, f"{cat} · {a_item} ↔ {b_item}", "related", fu)

        for m in cross:
            a_item, b_item, cat = m["a"], m["b"], m["category"]
            add_starter(
                f"Both {a_item} and {b_item} live at the intersection of {cat}. What small detail do most people rush past that you always pause to notice?",
                "Perspective",
                f"Bridge · {a_item} + {b_item}",
                "cross",
                "Follow-up: When did you first start noticing details like that?",
            )

        for i in range(min(len(unique_a), len(unique_b))):
            ua = unique_a[i]["raw"]
            ub = unique_b[i]["raw"]
            add_starter(
                f"{a_name} loves {ua} and {b_name} loves {ub} — if you could spend an unhurried afternoon teaching each other why your world matters to you, where would you begin?",
                "Deep Curiosity",
                f"Exchange · {ua} & {ub}",
                "bridge",
                "Follow-up: What's the best thing a stranger has ever introduced you to?",
            )

    # Guarantee EXACTLY 10 personalized starters using rich fallback pool grounded in their actual items
    a_items = [x["raw"] for x in analysis["person_a"]["items"]] or ["something new"]
    b_items = [x["raw"] for x in analysis["person_b"]["items"]] or ["a fresh passion"]
    all_items = a_items + b_items
    rng.shuffle(all_items)

    light_pool = [
        (
            f"Rapid-fire round for {a_name} & {b_name}: if you had to give a 10-minute TED talk tonight with zero prep on {rng.choice(all_items)}, what's your opening line?",
            "Wildcard",
            "Quick Spark",
            "Follow-up: Who gets the standing ovation?",
        ),
        (
            f"Look at your combined list ({', '.join(all_items[:4])}): which two things secretly go together way better than people expect?",
            "Combo Theory",
            "Shared Mix",
            "Follow-up: Would you bet a coffee on it?",
        ),
        (
            f"If a movie about how {a_name} and {b_name} met had a soundtrack featuring your tastes, what scene plays first?",
            "Soundtrack",
            "Vibe Check",
            "Follow-up: Comedy, heist, or indie drama?",
        ),
        (
            f"What's a tiny, oddly specific joy in {rng.choice(a_items)} or {rng.choice(b_items)} that instantly makes your whole week better?",
            "Micro-Joy",
            "Feel Good",
            "Follow-up: Rate how niche it is out of 10.",
        ),
        (
            f"If you could teleport right now to anywhere connected to {rng.choice(b_items)} or {rng.choice(a_items)}, where are we landing?",
            "Teleport",
            "Adventure",
            "Follow-up: First stop after landing?",
        ),
        (
            f"Between {a_name}'s {rng.choice(a_items)} and {b_name}'s {rng.choice(b_items)}, which one requires more patience to actually get good at?",
            "Friendly Debate",
            "Skill Check",
            "Follow-up: What's your biggest rookie fail story?",
        ),
        (
            f"What's the funniest rabbit hole you've fallen down at 2 AM lately related to {rng.choice(all_items)}?",
            "2 AM Rabbit Hole",
            "Story Time",
            "Follow-up: Did you tell anyone about it the next day?",
        ),
        (
            f"If you had to introduce a complete beginner to {rng.choice(a_items)} or {rng.choice(b_items)} in one afternoon, what's step one?",
            "Starter Pack",
            "Guide",
            "Follow-up: What's the one thing they must avoid?",
        ),
        (
            f"Which interest on the other person's side surprised you the most — and made you think 'Wait, tell me more about that'?",
            "First Impression",
            "Common Ground",
            "Follow-up: What's your first question about it?",
        ),
        (
            f"Before today ends: pick one thing from each other's list to try this week and report back on!",
            "The Pact",
            "Takeaway",
            "Follow-up: Deal or no deal?",
        ),
    ]

    deep_pool = [
        (
            f"Looking at {a_name}'s world ({', '.join(a_items[:3])}) and {b_name}'s ({', '.join(b_items[:3])}), what kind of curiosity do you think drives both of you underneath the surface?",
            "Core Driver",
            "Shared Thread",
            "Follow-up: Does that show up in your career or friendships too?",
        ),
        (
            f"What's one chapter of your life that completely shaped why you care about {rng.choice(all_items)} today?",
            "Turning Point",
            "Life Chapter",
            "Follow-up: What would your younger self think of you now?",
        ),
        (
            f"When you're burnt out or questioning your direction, what quietly reminds you of who you are?",
            "Anchor",
            "Reflection",
            "Follow-up: How long did it take you to figure that out?",
        ),
        (
            f"Who is a person — a mentor, friend, or stranger — who permanently changed how you experience {rng.choice(all_items)}?",
            "Gratitude",
            "Influence",
            "Follow-up: Have you ever told them?",
        ),
        (
            f"What's a belief or assumption you held 5 years ago that you've completely outgrown?",
            "Growth",
            "Perspective",
            "Follow-up: What changed your mind?",
        ),
        (
            f"If you could guarantee one shared memory or creative adventure next year inspired by your overlap, what would make it meaningful?",
            "Future Vision",
            "Horizon",
            "Follow-up: What's holding most people back from doing that?",
        ),
        (
            f"What feels effortless to you when you're in flow with {rng.choice(a_items)} or {rng.choice(b_items)} that others find difficult?",
            "Flow State",
            "Craft",
            "Follow-up: When did you last lose track of time doing it?",
        ),
        (
            f"What kind of conversations make you feel genuinely energized rather than drained after meeting someone new?",
            "Connection",
            "Meta Prompt",
            "Follow-up: What makes someone easy to open up to?",
        ),
        (
            f"Looking at the other person's interests, what quality or value do you admire in the things they're drawn to?",
            "Appreciation",
            "Human Lens",
            "Follow-up: Did you expect to notice that?",
        ),
        (
            f"If today's conversation became a small turning point or friendship, what's one honest thought you'd want to leave on the table?",
            "Closing Spark",
            "Honesty",
            "Follow-up: What's one thing you're looking forward to next?",
        ),
    ]

    pool = light_pool if depth_mode == "light" else deep_pool
    for prompt, vibe, anchor, fu in pool:
        if len(starters) >= 10:
            break
        add_starter(prompt, vibe, anchor, "personalized", fu)

    return starters[:10]


def ai_enhance_starters(
    analysis: dict[str, Any],
    depth_mode: str,
    api_key: str | None = None,
    provider: str = "auto",
) -> tuple[list[dict[str, Any]], bool, str]:
    """Optionally call Gemini or OpenAI API to generate 10 bespoke AI starters.

    Falls back cleanly to the deterministic engine if no key is provided or network fails.
    """
    gemini_key = (api_key if provider in ("auto", "gemini") else None) or os.environ.get("GEMINI_API_KEY", "").strip()
    openai_key = (api_key if provider in ("auto", "openai") else None) or os.environ.get("OPENAI_API_KEY", "").strip()

    if provider == "auto" and api_key:
        if api_key.startswith("sk-"):
            openai_key = api_key
            gemini_key = ""
        else:
            gemini_key = api_key
            openai_key = ""

    a_name = analysis["person_a"]["name"]
    b_name = analysis["person_b"]["name"]
    a_list = [x["raw"] for x in analysis["person_a"]["items"]]
    b_list = [x["raw"] for x in analysis["person_b"]["items"]]
    bridges = [
        f"{m['type'].upper()}: {m['a']} <-> {m['b']} ({m.get('category', 'Overlap')})"
        for m in analysis["all_bridges"]
    ]

    tone_desc = (
        "LIGHT MODE: witty, warm, playful, fun icebreakers, friendly debates, vivid scenarios."
        if depth_mode == "light"
        else "DEEP MODE: thoughtful, reflective, emotionally resonant, values-driven, meaningful story prompts."
    )

    system_prompt = (
        "You are an expert social connection designer for 'The Overlap: Talk About This'. "
        "Generate EXACTLY 10 personalized conversation starters as a strict JSON array of 10 objects. "
        "Each object must have keys: 'prompt' (1-2 engaging sentences naming both people and specific overlaps), "
        "'vibe' (2-word label), 'anchor' (short overlap tag like 'Sports · Cricket ↔ Football'), "
        "'connection_type' ('exact'|'related'|'cross'|'bridge'), 'follow_up' (short follow-up question). "
        "Return ONLY valid JSON array, no markdown fences."
    )
    user_prompt = (
        f"Person A: {a_name}, interests: {a_list}\n"
        f"Person B: {b_name}, interests: {b_list}\n"
        f"Discovered overlaps: {bridges or ['None yet — bridge their curiosity']}\n"
        f"Mode: {tone_desc}\n"
        "Output JSON array of 10 items."
    )

    if gemini_key:
        try:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={gemini_key}"
            payload = {
                "contents": [{"parts": [{"text": f"{system_prompt}\n\n{user_prompt}"}]}],
                "generationConfig": {"temperature": 0.9, "responseMimeType": "application/json"},
            }
            req = urllib.request.Request(
                url,
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=15) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                raw_text = data["candidates"][0]["content"]["parts"][0]["text"]
                parsed = _parse_ai_json(raw_text, depth_mode)
                if len(parsed) == 10:
                    return parsed, True, "gemini"
        except Exception:
            pass

    if openai_key:
        try:
            url = "https://api.openai.com/v1/chat/completions"
            payload = {
                "model": "gpt-4o-mini",
                "temperature": 0.9,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
            }
            req = urllib.request.Request(
                url,
                data=json.dumps(payload).encode("utf-8"),
                headers={
                    "Content-Type": "application/json",
                    "Authorization": f"Bearer {openai_key}",
                },
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=15) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                raw_text = data["choices"][0]["message"]["content"]
                parsed = _parse_ai_json(raw_text, depth_mode)
                if len(parsed) == 10:
                    return parsed, True, "openai"
        except Exception:
            pass

    return generate_starters(analysis, depth_mode=depth_mode), False, "semantic-engine"


def _parse_ai_json(raw_text: str, depth_mode: str) -> list[dict[str, Any]]:
    cleaned = raw_text.strip()
    cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
    cleaned = re.sub(r"\s*```$", "", cleaned)
    arr = json.loads(cleaned)
    if not isinstance(arr, list):
        return []
    out: list[dict[str, Any]] = []
    for idx, item in enumerate(arr[:10]):
        if not isinstance(item, dict) or not item.get("prompt"):
            continue
        out.append(
            {
                "id": idx + 1,
                "prompt": str(item["prompt"]).strip(),
                "vibe": str(item.get("vibe", "AI Spark")).strip(),
                "anchor": str(item.get("anchor", "AI Overlap")).strip(),
                "connection_type": str(item.get("connection_type", "related")).strip(),
                "follow_up": str(item.get("follow_up", "Follow-up: Tell the story behind that.")).strip(),
                "mode": depth_mode,
            }
        )
    return out
