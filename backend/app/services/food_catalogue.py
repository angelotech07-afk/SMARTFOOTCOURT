from decimal import Decimal
import html
from pathlib import Path
import re
from typing import Dict, List, Tuple

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.enums import FoodType
from app.models.menu import FoodCategory, FoodItem, Inventory

# 12 Main Categories with icon keys and display order
CATEGORIES_DEF: List[Tuple[str, str, str, int]] = [
    ("Breakfast", "Fresh South Indian, Kerala, and morning egg specials", "sunrise", 1),
    ("Lunch & Meals", "Wholesome thalis, biryanis, fried rice, and noodles", "utensils", 2),
    ("Snacks & Street Food", "Crispy fried bites, sandwiches, rolls, and chaat", "flame", 3),
    ("Puffs & Bakery", "Flaky oven-baked puffs, soft buns, cakes, and brownies", "croissant", 4),
    ("Mixtures & Savouries", "Crunchy South Indian mixtures, murukku, and chips", "sparkles", 5),
    ("Biscuits & Cookies", "Tea-time biscuits, cream sandwiches, and butter cookies", "cookie", 6),
    ("Fresh Juices", "Cold-pressed seasonal fruit and citrus juices", "citrus", 7),
    ("Milkshakes & Cold Coffee", "Thick ice-cream shakes and chilled coffee frappes", "milk", 8),
    ("Hot Beverages", "Steaming filter coffee, masala chai, and health drinks", "coffee", 9),
    ("Cold Drinks", "Chilled sodas, bottled water, buttermilk, and refreshers", "cup-soda", 10),
    ("Ice Creams & Desserts", "Scoops, sundaes, falooda, gulab jamun, and payasam", "ice-cream-cone", 11),
    ("Evening Specials", "Live evening chaat, momos, shawarma, and kothu parotta", "moon-star", 12),
]

# Artwork motifs for food-specific SVG generation
MOTIF_PALETTES = {
    "dosa": ("#c2410c", "#f59e0b", "#fef3c7"),
    "idli": ("#0f766e", "#14b8a6", "#ccfbf1"),
    "pongal": ("#b45309", "#fbbf24", "#fef3c7"),
    "kerala": ("#15803d", "#22c55e", "#dcfce7"),
    "omelette": ("#b45309", "#f97316", "#ffedd5"),
    "meals": ("#047857", "#10b981", "#d1fae5"),
    "biryani": ("#991b1b", "#ea580c", "#ffedd5"),
    "rice": ("#0369a1", "#0ea5e9", "#e0f2fe"),
    "noodles": ("#be123c", "#f43f5e", "#ffe4e6"),
    "snack": ("#a16207", "#eab308", "#fef9c3"),
    "sandwich": ("#166534", "#4ade80", "#dcfce7"),
    "roll": ("#7e22ce", "#a855f7", "#f3e8ff"),
    "puff": ("#9a3412", "#fb923c", "#ffedd5"),
    "cake": ("#581c87", "#9333ea", "#f3e8ff"),
    "mixture": ("#b45309", "#d97706", "#fef3c7"),
    "biscuit": ("#78350f", "#d97706", "#fef3c7"),
    "juice": ("#ea580c", "#fb923c", "#ffedd5"),
    "shake": ("#be185d", "#ec4899", "#fce7f3"),
    "hot_drink": ("#451a03", "#92400e", "#fef3c7"),
    "cold_drink": ("#0284c7", "#38bdf8", "#e0f2fe"),
    "ice_cream": ("#db2777", "#f472b6", "#fce7f3"),
    "chaat": ("#c026d3", "#e879f9", "#fae8ff"),
}


def _motif_artwork_svg(motif: str, accent: str) -> str:
    if motif in ("dosa", "pongal"):
        return f"""
        <ellipse cx="200" cy="145" rx="76" ry="26" fill="#ffffff" opacity="0.95"/>
        <path d="M135 142 Q200 84 265 142 Z" fill="{accent}" opacity="0.9"/>
        <circle cx="165" cy="146" r="10" fill="#ef4444"/><circle cx="232" cy="146" r="10" fill="#22c55e"/>
        """
    if motif in ("idli", "kerala", "meals"):
        return f"""
        <ellipse cx="200" cy="148" rx="74" ry="28" fill="#ffffff" opacity="0.95"/>
        <ellipse cx="176" cy="136" rx="22" ry="13" fill="#f8fafc" stroke="{accent}" stroke-width="3"/>
        <ellipse cx="222" cy="136" rx="22" ry="13" fill="#f8fafc" stroke="{accent}" stroke-width="3"/>
        <ellipse cx="200" cy="122" rx="22" ry="13" fill="#ffffff" stroke="{accent}" stroke-width="3"/>
        """
    if motif in ("biryani", "rice", "noodles"):
        return f"""
        <path d="M136 128 H264 Q256 174 200 174 Q144 174 136 128 Z" fill="#ffffff" opacity="0.95"/>
        <path d="M142 128 Q200 94 258 128 Z" fill="{accent}" opacity="0.9"/>
        <path d="M175 96 Q170 80 178 68 M200 92 Q195 76 203 64 M225 96 Q220 80 228 68" stroke="#ffffff" stroke-width="3" fill="none" stroke-linecap="round" opacity="0.8"/>
        """
    if motif in ("juice", "shake", "cold_drink"):
        return f"""
        <path d="M168 92 H232 L222 174 H178 Z" fill="#ffffff" opacity="0.92"/>
        <path d="M172 114 H228 L220 170 H180 Z" fill="{accent}" opacity="0.88"/>
        <line x1="212" y1="70" x2="196" y2="128" stroke="#ffffff" stroke-width="5" stroke-linecap="round"/>
        <circle cx="232" cy="94" r="13" fill="#fde047" opacity="0.95"/>
        """
    if motif == "hot_drink":
        return f"""
        <path d="M158 116 H238 V146 Q238 172 198 172 Q158 172 158 146 Z" fill="#ffffff" opacity="0.96"/>
        <path d="M238 124 Q258 124 258 140 Q258 156 238 156" fill="none" stroke="#ffffff" stroke-width="6"/>
        <ellipse cx="198" cy="176" rx="58" ry="8" fill="#ffffff" opacity="0.85"/>
        <path d="M180 100 Q176 84 184 72 M202 96 Q198 80 206 68 M220 100 Q216 84 224 72" stroke="#ffffff" stroke-width="3" fill="none" stroke-linecap="round" opacity="0.8"/>
        """
    if motif == "ice_cream":
        return f"""
        <polygon points="175,128 225,128 200,184" fill="#fde68a"/>
        <circle cx="185" cy="116" r="20" fill="#ffffff"/>
        <circle cx="215" cy="116" r="20" fill="{accent}"/>
        <circle cx="200" cy="96" r="22" fill="#f9a8d4"/>
        <circle cx="200" cy="72" r="6" fill="#ef4444"/>
        """
    if motif in ("puff", "cake", "biscuit"):
        return f"""
        <rect x="148" y="114" width="104" height="52" rx="14" fill="#ffffff" opacity="0.95"/>
        <rect x="156" y="122" width="88" height="14" rx="6" fill="{accent}" opacity="0.85"/>
        <rect x="156" y="142" width="88" height="14" rx="6" fill="{accent}" opacity="0.55"/>
        """
    if motif in ("sandwich", "roll", "omelette"):
        return f"""
        <polygon points="145,158 200,98 255,158" fill="#ffffff" opacity="0.96"/>
        <polygon points="160,152 200,110 240,152" fill="{accent}" opacity="0.85"/>
        """
    # snack, mixture, chaat
    return f"""
    <ellipse cx="200" cy="152" rx="68" ry="20" fill="#ffffff" opacity="0.95"/>
    <polygon points="160,145 185,96 210,145" fill="{accent}" opacity="0.95"/>
    <polygon points="195,145 220,102 245,145" fill="{accent}" opacity="0.75"/>
    """


def generate_food_svg(upload_dir: Path, slug: str, name: str, subcategory: str, motif: str, food_type: FoodType) -> str:
    upload_dir.mkdir(parents=True, exist_ok=True)
    filename = f"menu_{slug}.svg"
    bg_from, bg_to, pill_bg = MOTIF_PALETTES.get(motif, ("#0f766e", "#14b8a6", "#ccfbf1"))
    badge_color = "#16a34a" if food_type == FoodType.VEG else "#d97706" if food_type == FoodType.EGG else "#dc2626"
    badge_label = "VEG" if food_type == FoodType.VEG else "EGG" if food_type == FoodType.EGG else "NON-VEG"

    safe_name = html.escape(name)
    safe_sub = html.escape(subcategory)
    artwork = _motif_artwork_svg(motif, bg_to)

    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 260" width="400" height="260">
  <defs>
    <linearGradient id="grad_{slug}" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="{bg_from}"/>
      <stop offset="100%" stop-color="{bg_to}"/>
    </linearGradient>
  </defs>
  <rect width="400" height="260" rx="18" fill="url(#grad_{slug})"/>
  <circle cx="200" cy="126" r="82" fill="rgba(255,255,255,0.14)"/>
  {artwork}
  <rect x="18" y="16" width="80" height="24" rx="12" fill="{pill_bg}"/>
  <circle cx="32" cy="28" r="5" fill="{badge_color}"/>
  <text x="43" y="32" font-family="Segoe UI, Arial, sans-serif" font-size="11" font-weight="700" fill="#0f172a">{badge_label}</text>
  <rect x="0" y="198" width="400" height="62" fill="rgba(15,23,42,0.52)"/>
  <text x="200" y="224" text-anchor="middle" font-family="Segoe UI, Arial, sans-serif" font-size="18" font-weight="700" fill="#ffffff">{safe_name}</text>
  <text x="200" y="245" text-anchor="middle" font-family="Segoe UI, Arial, sans-serif" font-size="11" font-weight="600" fill="#e2e8f0">{safe_sub}</text>
</svg>"""
    (upload_dir / filename).write_text(svg, encoding="utf-8")
    return f"/static/uploads/{filename}"


def _slugify(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")


def _kebab_slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


FOOD_IMAGES_DIR = Path(__file__).resolve().parents[3] / "frontend" / "public" / "images" / "foods"


# Complete 148-item catalogue:
# (category_name, subcategory, name, description, price, prep_min, food_type, is_featured, sample_sales, tags, motif, aliases)
CATALOGUE: List[Tuple[str, str, str, str, str, int, FoodType, bool, int, str, str, List[str]]] = [
    # CATEGORY 1: BREAKFAST (18 items)
    ("Breakfast", "South Indian Breakfast", "Idli", "Soft steamed rice-lentil cakes served with coconut chutney and sambar.", "30.00", 4, FoodType.VEG, False, 145, "breakfast,light,steamed", "idli", []),
    ("Breakfast", "South Indian Breakfast", "Mini Idli", "Bite-sized steamed idlis tossed with ghee and hot sambar.", "40.00", 5, FoodType.VEG, False, 118, "breakfast,kids-fav", "idli", []),
    ("Breakfast", "South Indian Breakfast", "Idli Sambar", "Steamed fluffy rice cakes immersed in aromatic drumstick sambar.", "40.00", 5, FoodType.VEG, True, 195, "breakfast,bestseller,south-indian", "idli", ["Idli Sambar (3 pcs)"]),
    ("Breakfast", "South Indian Breakfast", "Ghee Pongal", "Creamy pepper-cumin rice and moong dal pongal drizzled with pure ghee.", "50.00", 6, FoodType.VEG, True, 130, "breakfast,morning,classic", "pongal", []),
    ("Breakfast", "South Indian Breakfast", "Ven Pongal", "Traditional comforting savoury pongal served with sambar and coconut chutney.", "45.00", 6, FoodType.VEG, False, 96, "breakfast,comfort", "pongal", []),
    ("Breakfast", "South Indian Breakfast", "Plain Dosa", "Crisp golden fermented rice crepe served with chutney and sambar.", "40.00", 6, FoodType.VEG, False, 160, "breakfast,crispy", "dosa", []),
    ("Breakfast", "South Indian Breakfast", "Masala Dosa", "Golden crispy dosa stuffed with spiced potato masala and chutneys.", "55.00", 8, FoodType.VEG, True, 240, "breakfast,bestseller,popular", "dosa", []),
    ("Breakfast", "South Indian Breakfast", "Ghee Roast", "Paper-thin dosa roasted in aromatic cow ghee until golden crisp.", "65.00", 8, FoodType.VEG, True, 175, "breakfast,ghee,crispy", "dosa", []),
    ("Breakfast", "South Indian Breakfast", "Onion Dosa", "Crisp dosa topped with finely chopped onions, green chillies, and coriander.", "55.00", 8, FoodType.VEG, False, 122, "breakfast,savoury", "dosa", []),
    ("Breakfast", "South Indian Breakfast", "Rava Dosa", "Lacy semolina crepe tempered with cumin, pepper, and cashews.", "60.00", 9, FoodType.VEG, False, 108, "breakfast,crispy", "dosa", []),
    ("Breakfast", "South Indian Breakfast", "Podi Dosa", "Crispy dosa coated with spicy roasted lentil gunpowder podi and gingelly oil.", "60.00", 8, FoodType.VEG, False, 134, "breakfast,spicy", "dosa", []),
    ("Breakfast", "South Indian Breakfast", "Poori Masala", "Three fluffy golden wheat pooris paired with spiced potato bhaji.", "55.00", 8, FoodType.VEG, False, 140, "breakfast,filling", "dosa", []),
    ("Breakfast", "South Indian Breakfast", "Upma", "Warm roasted semolina upma tempered with mustard seeds, curry leaves, and cashews.", "35.00", 5, FoodType.VEG, False, 82, "breakfast,light", "pongal", []),
    ("Breakfast", "Kerala Breakfast", "Puttu and Kadala Curry", "Steamed cylindrical rice-coconut puttu served with spiced black chickpea curry.", "65.00", 9, FoodType.VEG, True, 128, "breakfast,kerala,protein", "kerala", []),
    ("Breakfast", "Kerala Breakfast", "Appam and Vegetable Stew", "Lacy soft-centered rice hoppers paired with creamy coconut vegetable stew.", "70.00", 10, FoodType.VEG, False, 112, "breakfast,kerala", "kerala", []),
    ("Breakfast", "Kerala Breakfast", "Idiyappam", "Delicate steamed rice string hoppers served with mild coconut kurma.", "50.00", 7, FoodType.VEG, False, 90, "breakfast,kerala,light", "kerala", []),
    ("Breakfast", "Bread & Eggs", "Bread Omelette", "Toasted bread layered with fluffy masala egg omelette and pepper.", "45.00", 6, FoodType.EGG, True, 168, "breakfast,egg,protein,quick", "omelette", []),
    ("Breakfast", "South Indian Breakfast", "Chapati and Kurma", "Two soft whole-wheat chapatis served with rich mixed vegetable kurma.", "50.00", 8, FoodType.VEG, False, 104, "breakfast,healthy", "kerala", []),

    # CATEGORY 2: LUNCH & MEALS (27 items)
    ("Lunch & Meals", "Veg Meals", "Full Meals", "Complete campus thali with steamed rice, sambar, rasam, poriyal, kootu, curd, and appalam.", "90.00", 8, FoodType.VEG, True, 210, "lunch,thali,bestseller", "meals", []),
    ("Lunch & Meals", "Veg Meals", "Mini Meals", "Compact midday meal with sambar rice, curd rice, poriyal, and pickle.", "65.00", 6, FoodType.VEG, False, 178, "lunch,budget", "meals", []),
    ("Lunch & Meals", "Veg Meals", "Veg Meals", "Wholesome South Indian vegetarian lunch platter with seasonal sides.", "80.00", 8, FoodType.VEG, False, 164, "lunch,veg", "meals", []),
    ("Lunch & Meals", "Veg Meals", "Kerala Meals", "Traditional matta rice meals served with avial, thoran, sambar, and moru.", "95.00", 10, FoodType.VEG, True, 148, "lunch,kerala", "kerala", []),
    ("Lunch & Meals", "Rice Varieties", "Sambar Rice", "Slow-simmered lentil and vegetable rice tempered with ghee and asafoetida.", "55.00", 5, FoodType.VEG, False, 152, "lunch,comfort", "rice", []),
    ("Lunch & Meals", "Rice Varieties", "Curd Rice", "Cooling tempered yogurt rice garnished with pomegranate and curry leaves.", "45.00", 4, FoodType.VEG, False, 165, "lunch,light,quick", "rice", []),
    ("Lunch & Meals", "Rice Varieties", "Lemon Rice", "Zesty turmeric-lemon rice tossed with crunchy peanuts and mustard.", "45.00", 5, FoodType.VEG, False, 126, "lunch,tangy", "rice", []),
    ("Lunch & Meals", "Rice Varieties", "Tomato Rice", "Spiced tangy tomato-masala rice finished with fresh coriander.", "50.00", 6, FoodType.VEG, False, 115, "lunch,spiced", "rice", []),
    ("Lunch & Meals", "Rice Varieties", "Tamarind Rice", "Classic puliyodarai rice infused with roasted sesame and tamarind paste.", "50.00", 5, FoodType.VEG, False, 109, "lunch,traditional", "rice", []),
    ("Lunch & Meals", "Rice Varieties", "Ghee Rice", "Fragrant jeerakasala rice cooked with whole spices, ghee, and fried onions.", "70.00", 8, FoodType.VEG, False, 98, "lunch,aromatic", "rice", []),
    ("Lunch & Meals", "Rice Varieties", "Jeera Rice", "Fluffy basmati rice tempered with roasted cumin seeds and ghee.", "65.00", 7, FoodType.VEG, False, 88, "lunch,mild", "rice", []),
    ("Lunch & Meals", "Rice Varieties", "Veg Pulao", "Aromatic spiced basmati rice cooked with garden vegetables and paneer.", "75.00", 9, FoodType.VEG, False, 114, "lunch,veg", "rice", []),
    ("Lunch & Meals", "Biryani", "Chicken Biryani", "Dum-cooked basmati rice layered with marinated chicken, saffron, and raita.", "130.00", 14, FoodType.NON_VEG, True, 265, "lunch,biryani,bestseller", "biryani", []),
    ("Lunch & Meals", "Biryani", "Egg Biryani", "Fragrant spiced biryani rice topped with two masala-roasted boiled eggs.", "105.00", 11, FoodType.EGG, True, 172, "lunch,biryani,egg", "biryani", []),
    ("Lunch & Meals", "Biryani", "Veg Biryani", "Aromatic basmati rice layered with spiced vegetables, mint, and raita.", "95.00", 12, FoodType.VEG, True, 198, "lunch,biryani,bestseller", "biryani", ["Veg Dum Biryani"]),
    ("Lunch & Meals", "Biryani", "Mushroom Biryani", "Juicy button mushrooms slow-cooked in fragrant Chettinad biryani masala.", "105.00", 12, FoodType.VEG, False, 120, "lunch,biryani", "biryani", []),
    ("Lunch & Meals", "Biryani", "Paneer Biryani", "Soft grilled paneer cubes layered with saffron basmati rice and raita.", "115.00", 12, FoodType.VEG, True, 154, "lunch,biryani,protein", "biryani", []),
    ("Lunch & Meals", "Non-Veg Meals", "Chicken Fried Rice", "Wok-tossed basmati rice with tender chicken strips and spring onions.", "115.00", 12, FoodType.NON_VEG, True, 185, "lunch,chinese,protein", "rice", []),
    ("Lunch & Meals", "Rice Varieties", "Egg Fried Rice", "High-flame wok-tossed rice with scrambled egg, garlic, and soy.", "95.00", 10, FoodType.EGG, False, 146, "lunch,chinese,egg", "rice", []),
    ("Lunch & Meals", "Rice Varieties", "Veg Fried Rice", "Crisp seasonal vegetables wok-tossed with aromatic jasmine-style rice.", "85.00", 9, FoodType.VEG, False, 142, "lunch,chinese,veg", "rice", []),
    ("Lunch & Meals", "Rice Varieties", "Schezwan Fried Rice", "Fiery Schezwan chilli-garlic tossed rice with crunchy veggies.", "95.00", 10, FoodType.VEG, False, 136, "lunch,spicy,chinese", "rice", []),
    ("Lunch & Meals", "Noodles", "Chicken Noodles", "Stir-fried hakka noodles loaded with shredded chicken and veggies.", "115.00", 12, FoodType.NON_VEG, True, 162, "lunch,noodles", "noodles", []),
    ("Lunch & Meals", "Noodles", "Egg Noodles", "Savory street-style egg hakka noodles tossed with cabbage and capsicum.", "95.00", 10, FoodType.EGG, False, 134, "lunch,noodles,egg", "noodles", []),
    ("Lunch & Meals", "Noodles", "Veg Noodles", "Classic vegetable hakka noodles tossed with soy and white pepper.", "85.00", 9, FoodType.VEG, False, 138, "lunch,noodles,veg", "noodles", []),
    ("Lunch & Meals", "Veg Meals", "Chapati and Curry", "Three soft whole-wheat chapatis served with homestyle vegetable curry.", "60.00", 8, FoodType.VEG, False, 119, "lunch,healthy", "meals", []),
    ("Lunch & Meals", "Veg Meals", "Parotta and Salna", "Two flaky layered Malabar parottas paired with rich spicy salna.", "65.00", 9, FoodType.VEG, True, 188, "lunch,bestseller", "kerala", []),
    ("Lunch & Meals", "Veg Meals", "Paneer Butter Masala Bowl", "Creamy tomato makhani gravy with paneer cubes over fragrant jeera rice.", "110.00", 10, FoodType.VEG, False, 144, "lunch,rich,bowl", "meals", []),

    # CATEGORY 3: SNACKS & STREET FOOD (16 primary items; evening items cross-tagged from Cat 12)
    ("Snacks & Street Food", "Fried Snacks", "Samosa", "Crisp triangular pastry stuffed with spiced potatoes and green peas (2 pcs).", "25.00", 4, FoodType.VEG, True, 280, "snacks,bestseller,quick", "snack", []),
    ("Snacks & Street Food", "Rolls", "Veg Roll", "Crisp vegetable stir-fry wrapped in a soft flatbread with mint sauce.", "50.00", 7, FoodType.VEG, False, 128, "snacks,roll", "roll", []),
    ("Snacks & Street Food", "Fried Snacks", "Spring Roll", "Golden crunchy Chinese-style rolls stuffed with julienned veggies.", "55.00", 7, FoodType.VEG, False, 118, "snacks,crispy", "roll", []),
    ("Snacks & Street Food", "Fried Snacks", "Cutlet", "Spiced vegetable and beetroot patties crumbed and fried crisp (2 pcs).", "35.00", 5, FoodType.VEG, False, 136, "snacks,quick", "snack", []),
    ("Snacks & Street Food", "Fried Snacks", "Bajji", "Hot gram-flour battered chilli and banana fritters with coconut chutney.", "30.00", 5, FoodType.VEG, False, 165, "snacks,evening", "snack", []),
    ("Snacks & Street Food", "Fried Snacks", "Bonda", "Fluffy golden mysore bonda & aloo bonda dumplings served hot.", "30.00", 5, FoodType.VEG, False, 152, "snacks,tea-time", "snack", []),
    ("Snacks & Street Food", "Fast Food", "French Fries", "Crispy salted golden potato fries served with tomato ketchup.", "55.00", 6, FoodType.VEG, True, 210, "snacks,fast-food,crispy", "snack", []),
    ("Snacks & Street Food", "Fast Food", "Potato Wedges", "Herb-seasoned thick-cut baked & crisped potato wedges.", "65.00", 8, FoodType.VEG, False, 112, "snacks,fast-food", "snack", []),
    ("Snacks & Street Food", "Sandwiches", "Sandwich", "Classic toasted bread sandwich with cucumber, tomato, and mint butter.", "40.00", 5, FoodType.VEG, False, 125, "snacks,sandwich,quick", "sandwich", []),
    ("Snacks & Street Food", "Sandwiches", "Veg Sandwich", "Grilled multi-veg club sandwich with green chutney and pepper mayo.", "50.00", 6, FoodType.VEG, True, 178, "snacks,sandwich,evening-special", "sandwich", []),
    ("Snacks & Street Food", "Sandwiches", "Cheese Sandwich", "Melted cheddar-mozzarella grilled sandwich toasted golden crisp.", "65.00", 6, FoodType.VEG, True, 195, "snacks,sandwich,cheese,evening-special", "sandwich", []),
    ("Snacks & Street Food", "Rolls", "Chicken Roll", "Spiced shredded chicken tikka wrapped in flaky paratha with garlic mayo.", "85.00", 9, FoodType.NON_VEG, True, 205, "snacks,roll,non-veg,evening-special", "roll", []),
    ("Snacks & Street Food", "Rolls", "Paneer Roll", "Soft spiced paneer cubes rolled in warm flatbread with crunchy onions.", "70.00", 8, FoodType.VEG, False, 156, "snacks,roll", "roll", []),
    ("Snacks & Street Food", "Rolls", "Paneer Tikka Roll", "Char-grilled smoky paneer tikka wrapped with mint-coriander dressing.", "75.00", 8, FoodType.VEG, True, 184, "snacks,roll,bestseller", "roll", []),
    ("Snacks & Street Food", "Indian Street Food", "Samosa Chaat", "Crushed Punjabi samosas topped with chana masala, curd, and chutneys.", "45.00", 5, FoodType.VEG, True, 215, "snacks,chaat,bestseller", "chaat", []),
    ("Snacks & Street Food", "Fast Food", "Crispy Veg Burger", "Herb vegetable patty with cheddar slice, lettuce, and house burger sauce.", "65.00", 7, FoodType.VEG, False, 148, "snacks,burger,fast-food", "sandwich", []),

    # CATEGORY 4: PUFFS & BAKERY (12 items)
    ("Puffs & Bakery", "Puffs", "Veg Puff", "Flaky golden puff pastry filled with spiced onion-potato-carrot masala.", "25.00", 3, FoodType.VEG, True, 260, "bakery,puff,quick,bestseller", "puff", []),
    ("Puffs & Bakery", "Puffs", "Egg Puff", "Crispy layered bakery puff enclosing a spiced half-boiled egg.", "30.00", 3, FoodType.EGG, True, 240, "bakery,puff,egg,quick", "puff", []),
    ("Puffs & Bakery", "Puffs", "Chicken Puff", "Flaky puff pastry stuffed with peppery minced chicken filling.", "40.00", 4, FoodType.NON_VEG, True, 195, "bakery,puff,non-veg", "puff", []),
    ("Puffs & Bakery", "Puffs", "Paneer Puff", "Oven-baked puff filled with creamy spiced paneer bhurji.", "35.00", 4, FoodType.VEG, False, 138, "bakery,puff", "puff", []),
    ("Puffs & Bakery", "Puffs", "Mushroom Puff", "Crisp puff pastry loaded with garlic-pepper sauted mushrooms.", "35.00", 4, FoodType.VEG, False, 114, "bakery,puff", "puff", []),
    ("Puffs & Bakery", "Buns", "Veg Bun", "Soft oven-fresh bakery bun stuffed with mildly spiced vegetable filling.", "25.00", 3, FoodType.VEG, False, 120, "bakery,bun,quick", "puff", []),
    ("Puffs & Bakery", "Buns", "Cream Bun", "Sweet pillowy milk bun generously filled with whipped vanilla cream.", "25.00", 2, FoodType.VEG, True, 185, "bakery,sweet,quick", "cake", []),
    ("Puffs & Bakery", "Cakes and Bakery Specials", "Dil Pasand", "Traditional South Indian flaky pastry filled with sweet coconut and tutti-frutti.", "35.00", 3, FoodType.VEG, False, 132, "bakery,sweet,classic", "puff", []),
    ("Puffs & Bakery", "Cakes and Bakery Specials", "Banana Cake", "Moist home-style ripe banana loaf slice baked fresh daily.", "35.00", 2, FoodType.VEG, False, 118, "bakery,cake,quick", "cake", []),
    ("Puffs & Bakery", "Cakes and Bakery Specials", "Plum Cake", "Rich spiced fruit-and-nut bakery plum cake slice.", "45.00", 2, FoodType.VEG, False, 92, "bakery,cake", "cake", []),
    ("Puffs & Bakery", "Cakes and Bakery Specials", "Chocolate Brownie", "Dense, fudgy dark chocolate brownie square with crackly top.", "50.00", 3, FoodType.VEG, True, 174, "bakery,chocolate,dessert", "cake", []),
    ("Puffs & Bakery", "Cakes and Bakery Specials", "Chocolate Walnut Brownie", "Warm fudgy dark chocolate brownie topped with roasted walnuts.", "55.00", 3, FoodType.VEG, True, 168, "bakery,dessert,bestseller", "cake", []),

    # CATEGORY 5: MIXTURES & SAVOURIES (10 items)
    ("Mixtures & Savouries", "Traditional Mixtures", "Kerala Mixture", "Crunchy spiced chickpea-noodle and curry-leaf Kerala tea-time mix.", "25.00", 2, FoodType.VEG, False, 140, "savouries,crunchy,quick", "mixture", []),
    ("Mixtures & Savouries", "Traditional Mixtures", "Madras Mixture", "Classic Chennai-style mixture with boondi, sev, peanuts, and garlic.", "25.00", 2, FoodType.VEG, True, 165, "savouries,crunchy", "mixture", []),
    ("Mixtures & Savouries", "Traditional Mixtures", "Spicy Mixture", "Extra-chilli roasted sev, dal, and peanut crunchy pack.", "25.00", 2, FoodType.VEG, False, 148, "savouries,spicy", "mixture", []),
    ("Mixtures & Savouries", "Crispy Savouries", "Ribbon Pakoda", "Crisp ribbon-shaped rice-besan savoury strips lightly spiced.", "25.00", 2, FoodType.VEG, False, 108, "savouries,crispy", "mixture", []),
    ("Mixtures & Savouries", "Crispy Savouries", "Murukku", "Traditional spiralled crunchy rice flour and sesame murukku.", "25.00", 2, FoodType.VEG, True, 155, "savouries,traditional,quick", "mixture", []),
    ("Mixtures & Savouries", "Crispy Savouries", "Thattai", "Thin crisp fried rice crackers studded with chana dal and curry leaves.", "20.00", 2, FoodType.VEG, False, 96, "savouries,budget", "mixture", []),
    ("Mixtures & Savouries", "Crispy Savouries", "Kara Boondi", "Crunchy fried gram-flour pearls tossed with red chilli and peanuts.", "25.00", 2, FoodType.VEG, False, 122, "savouries,spicy", "mixture", []),
    ("Mixtures & Savouries", "Chips & Nuts", "Masala Peanuts", "Crisp spiced besan-coated roasted peanuts, great with tea.", "20.00", 2, FoodType.VEG, True, 175, "savouries,protein,budget", "mixture", []),
    ("Mixtures & Savouries", "Chips & Nuts", "Banana Chips", "Golden thin-sliced Nendran banana chips fried in coconut oil.", "30.00", 2, FoodType.VEG, True, 190, "savouries,kerala,bestseller", "mixture", []),
    ("Mixtures & Savouries", "Chips & Nuts", "Potato Chips", "Lightly salted wafer-thin crispy potato chips pack.", "20.00", 2, FoodType.VEG, False, 164, "savouries,quick", "mixture", []),

    # CATEGORY 6: BISCUITS & COOKIES (9 items)
    ("Biscuits & Cookies", "Classic Biscuits", "Marie Biscuit", "Light crisp tea-time Marie biscuit snack pack.", "15.00", 1, FoodType.VEG, False, 130, "biscuits,light,budget", "biscuit", []),
    ("Biscuits & Cookies", "Classic Biscuits", "Good Day", "Crunchy butter-cashew cookie pack ideal with hot coffee or tea.", "20.00", 1, FoodType.VEG, True, 185, "biscuits,popular,quick", "biscuit", []),
    ("Biscuits & Cookies", "Cream Biscuits", "Bourbon", "Classic dark chocolate cream-filled sugar-dusted sandwich biscuits.", "25.00", 1, FoodType.VEG, False, 162, "biscuits,chocolate", "biscuit", []),
    ("Biscuits & Cookies", "Cream Biscuits", "Oreo", "Crunchy cocoa wafers with rich vanilla creme filling.", "25.00", 1, FoodType.VEG, True, 210, "biscuits,bestseller", "biscuit", []),
    ("Biscuits & Cookies", "Cream Biscuits", "Cream Biscuit", "Assorted fruit and vanilla cream sandwich biscuit pack.", "20.00", 1, FoodType.VEG, False, 110, "biscuits,sweet", "biscuit", []),
    ("Biscuits & Cookies", "Classic Biscuits", "Milk Biscuit", "Wholesome sweet milk-enriched crunchy biscuit pack.", "15.00", 1, FoodType.VEG, False, 124, "biscuits,budget", "biscuit", []),
    ("Biscuits & Cookies", "Classic Biscuits", "Salt Biscuit", "Flaky lightly salted savoury cracker biscuits.", "15.00", 1, FoodType.VEG, False, 102, "biscuits,savoury", "biscuit", []),
    ("Biscuits & Cookies", "Bakery Cookies", "Butter Cookies", "Melt-in-mouth freshly baked campus bakery butter cookies (4 pcs).", "35.00", 2, FoodType.VEG, True, 148, "cookies,bakery", "biscuit", []),
    ("Biscuits & Cookies", "Bakery Cookies", "Chocolate Cookies", "Chunky double-chocolate chip soft-baked cookies (3 pcs).", "40.00", 2, FoodType.VEG, False, 156, "cookies,chocolate", "biscuit", []),

    # CATEGORY 7: FRESH JUICES (9 items)
    ("Fresh Juices", "Citrus Juices", "Orange Juice", "Freshly squeezed Valencia orange juice served chilled with no added syrup.", "50.00", 4, FoodType.VEG, True, 165, "juice,vitamin-c,fresh", "juice", []),
    ("Fresh Juices", "Tropical & Berry Juices", "Apple Juice", "Crisp cold-pressed red apple juice with a hint of lemon.", "55.00", 4, FoodType.VEG, False, 118, "juice,fresh", "juice", []),
    ("Fresh Juices", "Tropical & Berry Juices", "Watermelon Juice", "Hydrating chilled watermelon cooler blended fresh to order.", "40.00", 3, FoodType.VEG, True, 220, "juice,summer,bestseller", "juice", []),
    ("Fresh Juices", "Tropical & Berry Juices", "Pineapple Juice", "Sweet-tart golden pineapple juice freshly pressed and strained.", "45.00", 4, FoodType.VEG, False, 134, "juice,refreshing", "juice", []),
    ("Fresh Juices", "Tropical & Berry Juices", "Mango Juice", "Rich pulpy Alphonso-style mango juice served chilled.", "55.00", 4, FoodType.VEG, True, 178, "juice,sweet", "juice", []),
    ("Fresh Juices", "Tropical & Berry Juices", "Grape Juice", "Chilled black grape juice rich in antioxidants.", "50.00", 4, FoodType.VEG, False, 112, "juice,fresh", "juice", []),
    ("Fresh Juices", "Tropical & Berry Juices", "Pomegranate Juice", "Pure ruby pomegranate juice pressed fresh for instant energy.", "65.00", 5, FoodType.VEG, True, 142, "juice,healthy", "juice", []),
    ("Fresh Juices", "Citrus Juices", "Lemon Juice", "Refreshing fresh nimbu pani balanced with sugar and rock salt.", "25.00", 3, FoodType.VEG, True, 235, "juice,budget,quick", "juice", []),
    ("Fresh Juices", "Citrus Juices", "Mosambi Juice", "Sweet lime juice freshly juiced with a pinch of chaat masala.", "45.00", 4, FoodType.VEG, False, 158, "juice,citrus", "juice", []),

    # CATEGORY 8: MILKSHAKES & COLD COFFEE (9 items)
    ("Milkshakes & Cold Coffee", "Classic Milkshakes", "Chocolate Shake", "Thick Belgian-cocoa ice cream milkshake topped with chocolate drizzle.", "70.00", 5, FoodType.VEG, True, 184, "shake,chocolate", "shake", []),
    ("Milkshakes & Cold Coffee", "Classic Milkshakes", "Vanilla Shake", "Creamy classic Madagascar vanilla bean ice cream shake.", "60.00", 4, FoodType.VEG, False, 118, "shake,classic", "shake", []),
    ("Milkshakes & Cold Coffee", "Classic Milkshakes", "Strawberry Shake", "Sweet pink strawberry crush blended thick with chilled milk and ice cream.", "65.00", 5, FoodType.VEG, False, 132, "shake,berry", "shake", []),
    ("Milkshakes & Cold Coffee", "Signature Shakes", "Oreo Shake", "Crunchy Oreo cookies blended with vanilla ice cream and cocoa swirl.", "80.00", 5, FoodType.VEG, True, 215, "shake,bestseller,oreo", "shake", []),
    ("Milkshakes & Cold Coffee", "Classic Milkshakes", "Mango Shake", "Velvety mango pulp blended with creamy vanilla ice cream.", "70.00", 5, FoodType.VEG, False, 146, "shake,mango", "shake", []),
    ("Milkshakes & Cold Coffee", "Classic Milkshakes", "Banana Shake", "Wholesome ripe banana, honey, and chilled milk energy shake.", "55.00", 4, FoodType.VEG, False, 128, "shake,energy", "shake", []),
    ("Milkshakes & Cold Coffee", "Signature Shakes", "KitKat Shake", "Crispy KitKat wafer chocolate blended into a rich creamy shake.", "85.00", 5, FoodType.VEG, True, 192, "shake,chocolate,signature", "shake", []),
    ("Milkshakes & Cold Coffee", "Cold Coffee", "Cold Coffee", "Chilled strong espresso shaken with cold milk and sugar.", "50.00", 4, FoodType.VEG, True, 210, "coffee,chilled", "shake", []),
    ("Milkshakes & Cold Coffee", "Cold Coffee", "Cold Coffee Frappe", "Chilled espresso blended thick with vanilla ice cream and cocoa.", "60.00", 4, FoodType.VEG, True, 238, "coffee,bestseller,chilled", "shake", []),

    # CATEGORY 9: HOT BEVERAGES (9 items)
    ("Hot Beverages", "Teas", "Tea", "Freshly brewed strong campus masala chai with ginger and cardamom.", "15.00", 3, FoodType.VEG, True, 340, "tea,hot,bestseller,budget", "hot_drink", []),
    ("Hot Beverages", "Teas", "Black Tea", "Brisk aromatic Assam black tea served piping hot with optional lemon.", "12.00", 2, FoodType.VEG, False, 128, "tea,hot,light", "hot_drink", []),
    ("Hot Beverages", "Teas", "Green Tea", "Soothing antioxidant-rich steeped green tea bag in hot water.", "20.00", 3, FoodType.VEG, False, 114, "tea,healthy,hot", "hot_drink", []),
    ("Hot Beverages", "Coffees", "Coffee", "Hot creamy instant brewed milk coffee.", "20.00", 3, FoodType.VEG, False, 195, "coffee,hot,budget", "hot_drink", []),
    ("Hot Beverages", "Coffees", "Filter Coffee", "Authentic South Indian decoction coffee with frothy hot milk.", "25.00", 3, FoodType.VEG, True, 290, "coffee,hot,bestseller", "hot_drink", []),
    ("Hot Beverages", "Coffees", "Black Coffee", "Pure freshly brewed black coffee without milk for late study sessions.", "20.00", 3, FoodType.VEG, False, 142, "coffee,strong", "hot_drink", []),
    ("Hot Beverages", "Health & Milk Drinks", "Boost", "Hot malted chocolate energy milk served steaming warm.", "28.00", 3, FoodType.VEG, False, 134, "hot,milk,energy", "hot_drink", []),
    ("Hot Beverages", "Health & Milk Drinks", "Horlicks", "Warm comforting malted wheat and milk beverage.", "28.00", 3, FoodType.VEG, False, 118, "hot,milk", "hot_drink", []),
    ("Hot Beverages", "Health & Milk Drinks", "Hot Milk", "Freshly boiled plain sweet milk served warm.", "22.00", 3, FoodType.VEG, False, 86, "hot,milk", "hot_drink", []),

    # CATEGORY 10: COLD DRINKS (8 items)
    ("Cold Drinks", "Packaged & Refreshers", "Bottled Water", "Chilled 1-litre sealed mineral drinking water bottle.", "20.00", 1, FoodType.VEG, False, 295, "drink,water,quick", "cold_drink", []),
    ("Cold Drinks", "Sparkling & Sodas", "Soda", "Chilled sparkling club soda bottle.", "20.00", 1, FoodType.VEG, False, 92, "drink,soda", "cold_drink", []),
    ("Cold Drinks", "Sparkling & Sodas", "Lemon Soda", "Fizzy chilled fresh lime soda (sweet, salted, or mixed).", "30.00", 3, FoodType.VEG, True, 215, "drink,refreshing,bestseller", "cold_drink", []),
    ("Cold Drinks", "Sparkling & Sodas", "Cola", "Chilled carbonated cola soft drink (250ml/can).", "35.00", 1, FoodType.VEG, False, 180, "drink,chilled", "cold_drink", []),
    ("Cold Drinks", "Sparkling & Sodas", "Sprite", "Crisp lemon-lime sparkling chilled soft drink.", "35.00", 1, FoodType.VEG, False, 168, "drink,chilled", "cold_drink", []),
    ("Cold Drinks", "Sparkling & Sodas", "Fanta", "Tangy orange-flavoured chilled fizzy drink.", "35.00", 1, FoodType.VEG, False, 134, "drink,chilled", "cold_drink", []),
    ("Cold Drinks", "Packaged & Refreshers", "Packaged Fruit Juice", "Chilled tetra-pack mango/mixed-fruit juice.", "25.00", 1, FoodType.VEG, False, 142, "drink,quick", "cold_drink", []),
    ("Cold Drinks", "Packaged & Refreshers", "Buttermilk", "Traditional spiced chaas tempered with curry leaves, ginger, and jeera.", "25.00", 2, FoodType.VEG, True, 205, "drink,cooling,healthy", "cold_drink", []),

    # CATEGORY 11: ICE CREAMS & DESSERTS (12 items)
    ("Ice Creams & Desserts", "Ice Cream Scoops", "Vanilla Ice Cream", "Creamy classic vanilla bean ice cream scoop.", "35.00", 2, FoodType.VEG, False, 132, "dessert,ice-cream", "ice_cream", []),
    ("Ice Creams & Desserts", "Ice Cream Scoops", "Chocolate Ice Cream", "Rich dark Belgian chocolate ice cream scoop.", "45.00", 2, FoodType.VEG, True, 178, "dessert,ice-cream", "ice_cream", []),
    ("Ice Creams & Desserts", "Ice Cream Scoops", "Strawberry Ice Cream", "Fruity pink strawberry ice cream scoop.", "40.00", 2, FoodType.VEG, False, 114, "dessert,ice-cream", "ice_cream", []),
    ("Ice Creams & Desserts", "Ice Cream Scoops", "Butterscotch Ice Cream", "Caramelized praline crunch butterscotch ice cream scoop.", "45.00", 2, FoodType.VEG, True, 162, "dessert,ice-cream", "ice_cream", []),
    ("Ice Creams & Desserts", "Ice Cream Scoops", "Mango Ice Cream", "Creamy tropical Alphonso mango ice cream scoop.", "45.00", 2, FoodType.VEG, False, 126, "dessert,ice-cream", "ice_cream", []),
    ("Ice Creams & Desserts", "Ice Cream Scoops", "Black Currant Ice Cream", "Velvety black currant ice cream studded with tangy raisins.", "50.00", 2, FoodType.VEG, False, 138, "dessert,ice-cream", "ice_cream", []),
    ("Ice Creams & Desserts", "Sundaes & Specials", "Chocolate Sundae", "Double scoop vanilla & chocolate topped with hot fudge and nuts.", "80.00", 4, FoodType.VEG, True, 158, "dessert,sundae", "ice_cream", []),
    ("Ice Creams & Desserts", "Sundaes & Specials", "Brownie with Ice Cream", "Warm chocolate brownie crowned with cold vanilla ice cream and fudge.", "90.00", 5, FoodType.VEG, True, 198, "dessert,bestseller,sizzler", "ice_cream", []),
    ("Ice Creams & Desserts", "Sundaes & Specials", "Falooda", "Royal rose milk layered with vermicelli, sabja seeds, jelly, and ice cream.", "95.00", 6, FoodType.VEG, True, 186, "dessert,signature", "ice_cream", []),
    ("Ice Creams & Desserts", "Traditional Indian Desserts", "Gulab Jamun", "Two warm melt-in-mouth khoya dumplings soaked in cardamom rose syrup.", "40.00", 3, FoodType.VEG, True, 205, "dessert,indian,sweet", "ice_cream", []),
    ("Ice Creams & Desserts", "Sundaes & Specials", "Fruit Salad", "Chilled seasonal diced fresh fruits lightly tossed with honey-cream.", "55.00", 4, FoodType.VEG, False, 124, "dessert,healthy", "ice_cream", []),
    ("Ice Creams & Desserts", "Traditional Indian Desserts", "Payasam", "Traditional warm vermicelli and cashew kheer flavoured with cardamom.", "45.00", 4, FoodType.VEG, False, 118, "dessert,indian,traditional", "ice_cream", []),

    # CATEGORY 12: EVENING SPECIALS (9 primary items cross-tagged with snacks-street-food)
    ("Evening Specials", "Chaat Corner", "Pani Puri", "Crispy hollow puris served with tangy mint-tamarind water and spiced potato (6 pcs).", "40.00", 4, FoodType.VEG, True, 290, "evening-special,snacks-street-food,chaat,bestseller", "chaat", []),
    ("Evening Specials", "Chaat Corner", "Bhel Puri", "Crunchy puffed rice tossed with sev, raw mango, onions, and tangy chutneys.", "45.00", 4, FoodType.VEG, False, 185, "evening-special,snacks-street-food,chaat", "chaat", []),
    ("Evening Specials", "Chaat Corner", "Masala Puri", "Crushed puris smothered in hot spiced green peas gravy and crunchy sev.", "50.00", 5, FoodType.VEG, True, 210, "evening-special,snacks-street-food,chaat", "chaat", []),
    ("Evening Specials", "Street Tawa Specials", "Pav Bhaji", "Spiced mashed vegetable bhaji served with two butter-toasted pav buns.", "75.00", 8, FoodType.VEG, True, 225, "evening-special,snacks-street-food,bestseller", "chaat", []),
    ("Evening Specials", "Momos & Wraps", "Veg Momos", "Steamed juicy vegetable dumplings served with fiery red chilli garlic dip (6 pcs).", "65.00", 8, FoodType.VEG, True, 205, "evening-special,snacks-street-food,momos", "kerala", []),
    ("Evening Specials", "Momos & Wraps", "Chicken Momos", "Steamed succulent minced chicken momos with spicy Schezwan dip (6 pcs).", "85.00", 9, FoodType.NON_VEG, True, 220, "evening-special,snacks-street-food,momos,non-veg", "kerala", []),
    ("Evening Specials", "Momos & Wraps", "Shawarma", "Juicy spit-roasted chicken wrapped in warm kuboos with garlic toum and pickles.", "95.00", 8, FoodType.NON_VEG, True, 260, "evening-special,snacks-street-food,non-veg,bestseller", "roll", []),
    ("Evening Specials", "Street Tawa Specials", "Egg Kothu Parotta", "Flaky parotta minced on hot iron tawa with egg, salna, and caramelized onions.", "90.00", 10, FoodType.EGG, True, 188, "evening-special,snacks-street-food,egg", "biryani", []),
    ("Evening Specials", "Street Tawa Specials", "Chicken Kothu Parotta", "Sizzling tawa-chopped parotta tossed with spiced shredded chicken, egg, and salna.", "120.00", 12, FoodType.NON_VEG, True, 232, "evening-special,snacks-street-food,non-veg,bestseller", "biryani", []),
]


def sync_menu_catalogue(db: Session) -> Dict[str, FoodItem]:
    """Idempotently upsert all 12 categories and 148 distinct menu items without creating duplicates."""
    settings = get_settings()
    upload_dir = settings.resolved_upload_dir

    # 1. Upsert the 12 main categories
    cat_map: Dict[str, FoodCategory] = {}
    for name, desc, icon_name, order in CATEGORIES_DEF:
        cat = db.query(FoodCategory).filter(FoodCategory.name == name).first()
        if not cat:
            cat = FoodCategory(
                name=name,
                description=desc,
                icon_name=icon_name,
                display_order=order,
                is_active=True,
            )
            db.add(cat)
            db.flush()
        else:
            cat.description = desc
            cat.icon_name = icon_name
            cat.display_order = order
            cat.is_active = True
        cat_map[name] = cat

    # 2. Upsert all 148 food items cleanly (updating alias matches if present)
    food_map: Dict[str, FoodItem] = {}
    for cat_name, subcat, name, desc, price_str, prep_min, food_type, is_featured, sample_sales, tags, motif, aliases in CATALOGUE:
        target_cat = cat_map[cat_name]
        slug = _slugify(name)
        photo_filename = f"{_kebab_slug(name)}.jpg"
        if (FOOD_IMAGES_DIR / photo_filename).is_file():
            img_url = f"/images/foods/{photo_filename}"
        else:
            img_url = generate_food_svg(upload_dir, slug, name, subcat, motif, food_type)

        existing = db.query(FoodItem).filter(FoodItem.name.ilike(name)).first()
        if not existing and aliases:
            for alias in aliases:
                existing = db.query(FoodItem).filter(FoodItem.name.ilike(alias)).first()
                if existing:
                    break

        is_veg_flag = food_type == FoodType.VEG
        price_dec = Decimal(price_str)

        if existing:
            existing.category_id = target_cat.id
            existing.subcategory = subcat
            existing.name = name
            existing.description = desc
            existing.price = price_dec
            existing.prep_time_minutes = prep_min
            existing.food_type = food_type
            existing.is_veg = is_veg_flag
            existing.is_featured = is_featured
            existing.sample_sales_count = max(int(existing.sample_sales_count or 0), sample_sales)
            existing.tags = tags
            # Preserve custom admin uploads if already non-seed, otherwise set real food photo
            if (
                not existing.image_url
                or "/seed_" in existing.image_url
                or "/menu_" in existing.image_url
                or existing.image_url.startswith("/images/foods/")
            ):
                existing.image_url = img_url
            if existing.inventory is None:
                db.add(
                    Inventory(
                        food_item_id=existing.id,
                        current_stock=60,
                        daily_prepared_qty=55,
                        low_stock_threshold=10,
                        unit="plates",
                    )
                )
            fi = existing
        else:
            fi = FoodItem(
                category_id=target_cat.id,
                subcategory=subcat,
                name=name,
                description=desc,
                price=price_dec,
                image_url=img_url,
                prep_time_minutes=prep_min,
                is_available=True,
                is_veg=is_veg_flag,
                food_type=food_type,
                is_featured=is_featured,
                sample_sales_count=sample_sales,
                tags=tags,
            )
            db.add(fi)
            db.flush()
            db.add(
                Inventory(
                    food_item_id=fi.id,
                    current_stock=60,
                    daily_prepared_qty=55,
                    low_stock_threshold=10,
                    unit="plates",
                )
            )
        food_map[name] = fi

    db.flush()

    # 3. Clean up obsolete legacy categories if all their items have been reassigned
    active_cat_names = {c[0] for c in CATEGORIES_DEF}
    all_cats = db.query(FoodCategory).all()
    for c in all_cats:
        if c.name not in active_cat_names:
            remaining = db.query(FoodItem).filter(FoodItem.category_id == c.id).count()
            if remaining == 0:
                db.delete(c)

    db.flush()
    return food_map
