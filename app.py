"""Simple Calorie Tracker for Pakistani meals (Streamlit + Groq)."""
import json
import os
import uuid
from datetime import date, timedelta

import pandas as pd
import streamlit as st

# ----------------------------------------------------------------- settings
DATA_FILE = "data.json"
GROQ_MODEL = "llama-3.1-8b-instant"  # free Groq model; change here if Groq retires it
MEALS = ["Breakfast", "Lunch", "Dinner", "Snacks"]

ACTIVITY = {
    "Sedentary (desk job, little exercise)": 1.2,
    "Lightly active (exercise 1-3 days/week)": 1.375,
    "Moderately active (exercise 3-5 days/week)": 1.55,
    "Very active (exercise 6-7 days/week)": 1.725,
    "Extra active (physical job + training)": 1.9,
}
GOALS = {  # daily calorie adjustment
    "Maintain weight": 0,
    "Gradual loss (about 0.5 kg/week)": -500,
    "Gradual gain (about 0.25 kg/week)": 300,
}
SAFE_MIN = {"Male": 1500, "Female": 1200}  # never recommend below this

REFER_MSG = (
    "Calorie targets are not given for people under 18, or during pregnancy or "
    "breastfeeding, because needs are different and personal. Please speak with a "
    "registered dietitian or your doctor. You can still use the food log to keep "
    "a record of what you eat."
)

# name, portion, grams, kcal, protein g, carbs g, fat g  (approximate, per portion)
_FOOD_ROWS = [
    ("Roti / chapati", "1 medium", 40, 115, 3.5, 22, 1.5),
    ("Phulka (thin roti)", "1 piece", 30, 85, 2.7, 17, 0.8),
    ("Paratha (plain)", "1 medium", 80, 260, 5, 34, 11),
    ("Aloo paratha", "1 medium", 120, 300, 6, 42, 12),
    ("Naan", "1 piece", 90, 260, 8.5, 45, 5),
    ("Puri", "1 piece", 50, 150, 3, 18, 7),
    ("White bread", "1 slice", 30, 80, 2.7, 15, 1),
    ("Chawal (plain boiled rice)", "1 cup cooked", 160, 205, 4.3, 45, 0.4),
    ("Chicken biryani", "1 plate", 300, 520, 24, 62, 18),
    ("Pulao", "1 plate", 250, 380, 9, 55, 13),
    ("Khichdi", "1 plate", 250, 330, 11, 55, 7),
    ("Daal (masoor / moong)", "1 katori", 150, 160, 8, 21, 5),
    ("Daal chana", "1 katori", 150, 190, 9, 24, 6),
    ("Chana masala (chole)", "1 katori", 150, 230, 10, 30, 8),
    ("Rajma", "1 katori", 150, 190, 9, 27, 5),
    ("Chicken salan", "1 katori with piece", 150, 250, 20, 6, 16),
    ("Chicken karahi", "1 katori", 150, 260, 22, 5, 17),
    ("Beef / mutton salan", "1 katori", 150, 320, 22, 6, 23),
    ("Keema", "1 katori", 150, 300, 20, 6, 22),
    ("Nihari", "1 bowl", 250, 450, 28, 8, 34),
    ("Haleem", "1 bowl", 250, 330, 20, 30, 14),
    ("Fish fry", "1 piece", 100, 220, 18, 8, 13),
    ("Chicken tikka", "2 pieces", 100, 165, 24, 3, 6),
    ("Seekh kabab", "1 piece", 60, 140, 9, 2, 10),
    ("Shami kabab", "1 piece", 50, 115, 6, 7, 7),
    ("Chicken shawarma roll", "1 roll", 200, 450, 25, 40, 20),
    ("Aloo curry (aloo salan)", "1 katori", 150, 160, 3, 22, 7),
    ("Aloo gobi", "1 katori", 150, 150, 3, 17, 8),
    ("Bhindi", "1 katori", 150, 130, 3, 10, 9),
    ("Saag", "1 katori", 150, 170, 5, 8, 13),
    ("Palak paneer", "1 katori", 150, 250, 11, 8, 20),
    ("Boiled egg", "1 large", 50, 78, 6, 0.6, 5),
    ("Fried egg / omelette", "1 egg", 60, 110, 7, 1, 8),
    ("Dahi (yogurt)", "1 katori", 150, 95, 5, 7, 5),
    ("Raita", "1 katori", 150, 90, 4, 7, 5),
    ("Kachumber salad", "1 plate", 100, 20, 1, 4, 0),
    ("Chai (with milk and sugar)", "1 cup", 200, 90, 3, 12, 3),
    ("Chai (milk, no sugar)", "1 cup", 200, 60, 3, 5, 3),
    ("Milk (full cream)", "1 glass", 240, 150, 8, 12, 8),
    ("Lassi (sweet)", "1 glass", 250, 200, 6, 32, 5),
    ("Lassi (salted)", "1 glass", 250, 110, 6, 9, 5),
    ("Rooh Afza sharbat", "1 glass", 250, 100, 0, 25, 0),
    ("Samosa", "1 piece", 60, 170, 3, 17, 10),
    ("Pakora", "5 pieces", 75, 200, 5, 18, 12),
    ("Chana chaat", "1 plate", 150, 220, 9, 32, 5),
    ("Suji halwa", "1 serving", 100, 280, 3, 40, 12),
    ("Kheer", "1 katori", 150, 240, 6, 38, 7),
    ("Gulab jamun", "1 piece", 40, 150, 2, 22, 6),
    ("Jalebi", "2 pieces", 50, 200, 1.5, 38, 5),
    ("Banana", "1 medium", 118, 105, 1.3, 27, 0.4),
    ("Apple", "1 medium", 180, 95, 0.5, 25, 0.3),
    ("Mango", "1 cup pieces", 165, 100, 1.4, 25, 0.6),
    ("Khajoor (dates)", "3 pieces", 25, 70, 0.6, 19, 0.1),
    ("Almonds", "10 pieces", 12, 70, 2.5, 2.6, 6),
    ("Ghee / cooking oil", "1 teaspoon", 5, 40, 0, 0, 4.5),
    ("Sugar", "1 teaspoon", 4, 16, 0, 4, 0),
]
BASE_FOODS = {
    n: dict(portion=p, grams=g, kcal=k, protein=pr, carbs=c, fat=f)
    for n, p, g, k, pr, c, f in _FOOD_ROWS
}
NUTRIENTS = ("kcal", "protein", "carbs", "fat")


# ------------------------------------------------------------------ storage
def load_all():
    if os.path.exists(DATA_FILE):
        try:
            with open(DATA_FILE, encoding="utf-8") as f:
                return json.load(f)
        except (json.JSONDecodeError, OSError):
            pass
    return {}


def save_all(data):
    tmp = DATA_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
    os.replace(tmp, DATA_FILE)


# -------------------------------------------------------------- calculations
def calc_target(p):
    """Mifflin-St Jeor + activity factor. Returns None, a blocked notice, or a target."""
    if not p:
        return None
    if p["age"] < 18 or p.get("pregnant"):
        return {"blocked": True}
    w, h, a, sex = p["weight"], p["height_cm"], p["age"], p["sex"]
    sex_term = 5 if sex == "Male" else -161
    bmr = 10 * w + 6.25 * h - 5 * a + sex_term
    factor = ACTIVITY[p["activity"]]
    maintenance = bmr * factor
    adj = GOALS[p["goal"]]
    raw = maintenance + adj
    floor = SAFE_MIN[sex]
    target = round(max(raw, floor))

    sign = "+ 5" if sex == "Male" else "- 161"
    steps = [
        f"**Step 1 - BMR** = 10 x weight + 6.25 x height - 5 x age {sign}  \n"
        f"= 10 x {w:g} + 6.25 x {h:g} - 5 x {a} {sign} = **{bmr:.0f} kcal**",
        f"**Step 2 - Maintenance** = BMR x activity factor  \n"
        f"= {bmr:.0f} x {factor} = **{maintenance:.0f} kcal**",
        f"**Step 3 - Goal** adjustment of {adj:+d} kcal  \n"
        f"= {maintenance:.0f} {adj:+d} = **{raw:.0f} kcal**",
    ]
    if raw < floor:
        steps.append(
            f"**Step 4 - Safety minimum:** {raw:.0f} is below the safe minimum of "
            f"{floor} kcal, so your target is set to **{floor} kcal**."
        )
    return {"blocked": False, "target": target, "steps": steps}


def totals(entries):
    t = {k: 0.0 for k in NUTRIENTS}
    for e in entries:
        for k in NUTRIENTS:
            t[k] += e[k] * e["servings"]
    return t


def all_foods(user):
    foods = dict(BASE_FOODS)
    for c in user["custom_foods"]:
        foods[c["name"]] = {k: c[k] for k in ("portion", "grams") + NUTRIENTS}
    return foods


# ----------------------------------------------------------------- Groq tip
def get_groq_key():
    try:
        return st.secrets["GROQ_API_KEY"]
    except Exception:
        return os.getenv("GROQ_API_KEY")


def groq_tip(summary):
    key = get_groq_key()
    if not key:
        return "Add your GROQ_API_KEY in the app secrets to get tips."
    try:
        from groq import Groq

        reply = Groq(api_key=key).chat.completions.create(
            model=GROQ_MODEL,
            temperature=0.5,
            max_tokens=350,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "You are a kind, practical food-awareness helper for adults in "
                        "Pakistan. Use warm, neutral language. Never shame or use words "
                        "like 'bad', 'cheat' or 'guilty'. Give 2-3 simple ideas for the "
                        "rest of the day using common Pakistani foods in household "
                        "portions (roti, katori, cup). Never suggest eating below the "
                        "user's target, skipping meals or extreme diets. No medical "
                        "advice; if health issues come up, suggest a dietitian. "
                        "Maximum 120 words."
                    ),
                },
                {"role": "user", "content": summary},
            ],
        )
        return reply.choices[0].message.content.strip()
    except Exception as err:
        return f"Could not get a tip right now ({type(err).__name__}). Please try again."


# --------------------------------------------------------------------- tabs
def tab_today(user):
    today = date.today().isoformat()
    entries = user["log"].get(today, [])
    t = totals(entries)
    result = calc_target(user["profile"])

    st.subheader("Today")
    if result is None:
        st.info("Set up your profile in the Profile tab to get your daily target.")
    elif result["blocked"]:
        st.info(REFER_MSG)

    target = result["target"] if result and not result["blocked"] else None
    with st.container(border=True):
        if target:
            left = target - t["kcal"]
            c1, c2, c3 = st.columns(3)
            c1.metric("Eaten", f"{t['kcal']:.0f} kcal")
            c2.metric("Target", f"{target} kcal")
            if left >= 0:
                c3.metric("Remaining", f"{left:.0f} kcal")
            else:
                c3.metric("Above target by", f"{-left:.0f} kcal")
            st.progress(min(t["kcal"] / target, 1.0))
            if left < 0:
                st.caption("One day does not define your progress. Tomorrow is a fresh start.")
        else:
            st.metric("Eaten today", f"{t['kcal']:.0f} kcal")

    st.markdown("#### Macros today")
    with st.container(border=True):
        c1, c2, c3 = st.columns(3)
        c1.metric("Protein", f"{t['protein']:.0f} g")
        c2.metric("Carbs", f"{t['carbs']:.0f} g")
        c3.metric("Fat", f"{t['fat']:.0f} g")
        macro_kcal = t["protein"] * 4 + t["carbs"] * 4 + t["fat"] * 9
        if macro_kcal > 0:
            st.caption(
                f"Share of calories: protein {t['protein'] * 4 / macro_kcal:.0%} - "
                f"carbs {t['carbs'] * 4 / macro_kcal:.0%} - "
                f"fat {t['fat'] * 9 / macro_kcal:.0%}"
            )

    st.markdown("#### Last 7 days")
    days = [date.today() - timedelta(days=i) for i in range(6, -1, -1)]
    daily = [totals(user["log"].get(d.isoformat(), []))["kcal"] for d in days]
    df = pd.DataFrame({"Calories eaten": daily}, index=pd.to_datetime(days))
    with st.container(border=True):
        st.bar_chart(df)
        logged = [v for v in daily if v > 0]
        if logged:
            st.caption(f"Average on days you logged: {sum(logged) / len(logged):.0f} kcal")
        if target:
            st.caption(f"Your daily target: {target} kcal")

    if target:
        st.markdown("#### Friendly tip")
        if st.button("Get a tip for the rest of my day", use_container_width=True):
            foods = ", ".join(f"{e['food']} x{e['servings']:g}" for e in entries) or "nothing yet"
            summary = (
                f"Target {target} kcal. Eaten so far: {t['kcal']:.0f} kcal "
                f"(protein {t['protein']:.0f} g, carbs {t['carbs']:.0f} g, fat {t['fat']:.0f} g). "
                f"Foods today: {foods}."
            )
            with st.spinner("Thinking..."):
                st.session_state["tip"] = groq_tip(summary)
        if st.session_state.get("tip"):
            st.info(st.session_state["tip"])


def tab_log(user, data):
    foods = all_foods(user)
    day = st.date_input("Date", date.today(), max_value=date.today())
    key = day.isoformat()
    entries = user["log"].get(key, [])

    with st.container(border=True):
        st.subheader("Add food")
        c1, c2, c3 = st.columns([2, 3, 2])
        meal = c1.selectbox("Meal", MEALS)
        name = c2.selectbox("Food (type to search)", list(foods))
        servings = c3.number_input("Servings", 0.25, 20.0, 1.0, 0.25)
        f = foods[name]
        st.caption(
            f"1 serving = {f['portion']} ({f['grams']:g} g): {f['kcal']:g} kcal, "
            f"protein {f['protein']:g} g, carbs {f['carbs']:g} g, fat {f['fat']:g} g"
        )
        if st.button("Add to log", type="primary", use_container_width=True):
            entry = {"id": uuid.uuid4().hex[:8], "meal": meal, "food": name,
                     "servings": servings, **f}
            user["log"].setdefault(key, []).append(entry)
            save_all(data)
            st.rerun()

    for m in MEALS:
        items = [e for e in entries if e["meal"] == m]
        kcal = sum(e["kcal"] * e["servings"] for e in items)
        st.markdown(f"### {m} - {kcal:.0f} kcal")
        if not items:
            st.caption("Nothing logged yet.")
        for e in items:
            label = f"{e['food']} x {e['servings']:g} - {e['kcal'] * e['servings']:.0f} kcal"
            with st.expander(label):
                new_s = st.number_input("Servings", 0.25, 20.0, float(e["servings"]),
                                        0.25, key=f"s_{e['id']}")
                new_m = st.selectbox("Meal", MEALS, index=MEALS.index(e["meal"]),
                                     key=f"m_{e['id']}")
                c1, c2 = st.columns(2)
                if c1.button("Save changes", key=f"save_{e['id']}", use_container_width=True):
                    e["servings"], e["meal"] = new_s, new_m
                    save_all(data)
                    st.rerun()
                if c2.button("Delete", key=f"del_{e['id']}", use_container_width=True):
                    user["log"][key] = [x for x in entries if x["id"] != e["id"]]
                    save_all(data)
                    st.rerun()


def tab_foods(user, data):
    st.subheader("Food database")
    rows = [{"Food": n, "Portion": f["portion"], "Grams": f["grams"], "kcal": f["kcal"],
             "Protein (g)": f["protein"], "Carbs (g)": f["carbs"], "Fat (g)": f["fat"]}
            for n, f in all_foods(user).items()]
    st.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True)
    st.caption("Values are approximate and vary by recipe and oil used. Add your own below for accuracy.")

    with st.container(border=True):
        st.subheader("Add your own food")
        with st.form("custom_food", clear_on_submit=True):
            name = st.text_input("Food name")
            portion = st.text_input("Portion (e.g. 1 plate)")
            c1, c2 = st.columns(2)
            grams = c1.number_input("Grams per portion", 0.0, 3000.0, 100.0)
            kcal = c2.number_input("Calories (kcal)", 0.0, 5000.0, 0.0)
            c1, c2, c3 = st.columns(3)
            protein = c1.number_input("Protein (g)", 0.0, 500.0, 0.0)
            carbs = c2.number_input("Carbs (g)", 0.0, 500.0, 0.0)
            fat = c3.number_input("Fat (g)", 0.0, 500.0, 0.0)
            submitted = st.form_submit_button("Save food", use_container_width=True)
        if submitted:
            name = name.strip()
            estimate = protein * 4 + carbs * 4 + fat * 9
            if not name or not portion.strip() or grams <= 0:
                st.error("Please enter a name, a portion and grams above 0.")
            elif name in all_foods(user):
                st.error("A food with this name already exists. Please use another name.")
            elif kcal > 20 and abs(estimate - kcal) / kcal > 0.25:
                st.error(f"Your macros add up to about {estimate:.0f} kcal "
                         f"(4 x protein + 4 x carbs + 9 x fat), but you entered {kcal:.0f}. "
                         "Please double-check the numbers.")
            else:
                user["custom_foods"].append(dict(name=name, portion=portion.strip(), grams=grams,
                                                 kcal=kcal, protein=protein, carbs=carbs, fat=fat))
                save_all(data)
                st.rerun()

    if user["custom_foods"]:
        st.markdown("#### Your custom foods")
        for c in list(user["custom_foods"]):
            c1, c2 = st.columns([4, 1])
            c1.write(f"**{c['name']}** - {c['portion']}, {c['kcal']:g} kcal")
            if c2.button("Delete", key=f"cf_{c['name']}"):
                user["custom_foods"].remove(c)
                save_all(data)
                st.rerun()


def tab_profile(user, data):
    p = user["profile"]
    st.subheader("Your profile")
    if st.session_state.pop("saved", False):
        st.success("Profile saved.")

    c1, c2 = st.columns(2)
    age = c1.number_input("Age (years)", 5, 100, int(p.get("age", 30)))
    sexes = ["Male", "Female"]
    sex = c2.selectbox("Sex (used in the formula)", sexes, index=sexes.index(p.get("sex", "Male")))

    unit = st.radio("Height unit", ["cm", "ft / in"], horizontal=True)
    if unit == "cm":
        height = st.number_input("Height (cm)", 100.0, 220.0, float(p.get("height_cm", 170)), 1.0)
    else:
        total_in = p.get("height_cm", 170) / 2.54
        ft0, in0 = int(total_in // 12), int(round(total_in % 12))
        if in0 == 12:
            ft0, in0 = ft0 + 1, 0
        c1, c2 = st.columns(2)
        ft = c1.number_input("Feet", 3, 7, min(max(ft0, 3), 7))
        inch = c2.number_input("Inches", 0, 11, in0)
        height = round((ft * 12 + inch) * 2.54, 1)
        st.caption(f"= {height:g} cm")

    weight = st.number_input("Weight (kg)", 20.0, 300.0, float(p.get("weight", 70)), 0.5)
    pregnant = False
    if sex == "Female":
        pregnant = st.checkbox("I am pregnant or breastfeeding", value=p.get("pregnant", False))

    acts, goals = list(ACTIVITY), list(GOALS)
    activity = st.selectbox("Activity level", acts, index=acts.index(p.get("activity", acts[0])))
    goal = st.selectbox("Goal", goals, index=goals.index(p.get("goal", goals[0])))

    if st.button("Save profile", type="primary", use_container_width=True):
        user["profile"] = dict(age=age, sex=sex, height_cm=height, weight=weight,
                               pregnant=pregnant, activity=activity, goal=goal)
        save_all(data)
        st.session_state["saved"] = True
        st.rerun()

    result = calc_target(user["profile"])
    if result is None:
        return
    st.markdown("#### How your daily target is calculated")
    with st.container(border=True):
        if result["blocked"]:
            st.warning(REFER_MSG)
        else:
            st.caption("Mifflin-St Jeor equation x activity factor")
            for s in result["steps"]:
                st.markdown(s)
            st.success(f"Your daily target: {result['target']} kcal")
            st.caption("This is an estimate to start from, not medical advice.")


# --------------------------------------------------------------------- main
def main():
    st.set_page_config(page_title="Calorie Tracker", page_icon="🥘")
    st.markdown(
        """<style>
        .block-container {max-width: 860px; padding-top: 2rem;}
        .stButton > button, .stFormSubmitButton > button, .stDownloadButton > button {
            min-height: 3rem; font-size: 1.05rem; font-weight: 600; border-radius: 12px;}
        [data-testid="stMetricValue"] {font-size: 1.9rem;}
        button[data-baseweb="tab"] {font-size: 1.05rem; padding: 0.8rem 0.9rem;}
        </style>""",
        unsafe_allow_html=True,
    )
    st.title("🥘 Calorie Tracker")

    data = load_all()
    with st.sidebar:
        st.header("Account")
        name = st.text_input("Your name", value="me").strip().lower()
        st.caption("Each name keeps its own separate data.")
    if not name:
        st.info("Enter your name in the sidebar to begin.")
        st.stop()

    user = data.setdefault(name, {"profile": {}, "custom_foods": [], "log": {}})

    with st.sidebar:
        st.header("Backup")
        st.download_button("Download my data", json.dumps(user, indent=2),
                           file_name=f"calorie-data-{name}.json", use_container_width=True)
        upload = st.file_uploader("Restore from backup", type="json")
        if upload and st.button("Restore now", use_container_width=True):
            try:
                restored = json.load(upload)
                assert {"profile", "custom_foods", "log"} <= set(restored)
                data[name] = restored
                save_all(data)
                st.rerun()
            except Exception:
                st.error("That file is not a valid backup.")
        st.caption("Light and dark mode: menu (top right) > Settings > Theme.")

    t1, t2, t3, t4 = st.tabs(["🏠 Today", "🍽️ Food log", "📚 Foods", "👤 Profile"])
    with t1:
        tab_today(user)
    with t2:
        tab_log(user, data)
    with t3:
        tab_foods(user, data)
    with t4:
        tab_profile(user, data)
    st.caption("Estimates only. This app does not replace advice from a doctor or dietitian.")


main()
