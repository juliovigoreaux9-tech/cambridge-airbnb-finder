"""
Name: Julio Vigoreaux
Section: CS230-5
Data: Airbnb listings for Cambridge, MA (airbnb_camb_listings.csv), from
      Inside Airbnb (insideairbnb.com), September 2026, CC BY 4.0
URL: https://cambridge-airbnb-finder.streamlit.app

Description:
This Streamlit app helps a college student coming to Cambridge for a
summer internship find an affordable place to stay. It answers three
questions, one per page: which neighbourhoods are cheapest for the room
type they want (Q1), which listings allow a stay as long as theirs and
fit their nightly budget, shown on a map (Q2), and which of those have
enough reviews to trust, shown on a scatter chart (Q3).

LLM used: Claude (Anthropic)
"""
# Run with: streamlit run app.py

#[DEPLOY]
# Link: https://cambridge-airbnb-finder.streamlit.app
#
# requirements.txt lists streamlit, pandas, pydeck and matplotlib
# (matplotlib doesn't come with the others; os is built into Python).
# I uploaded app.py, requirements.txt and the data folder, so the path
# data/airbnb_camb_listings.csv works the same online. My checks matched
# my computer (Agassiz, 60 nights: $99 gave 28, $100 gave 31).

import os
import matplotlib.pyplot as plt
import pandas as pd
import pydeck as pdk
import streamlit as st

#[DICT_DRIVEN] AUGMENT
# ROOM_TYPES controls everything about room types in the app: the Q1 radio
# choices, the description under them and the bar color, plus the Q2 map dot
# colors and the legend under the map.
# I added the Q3 scatter chart to it: each dot now gets its room type's color
# from this dictionary, and the same legend shows under the chart.
# This helps the user see which dots are which room type, and if a color ever
# needs changing, I only edit this dictionary ("color" and "map_color" sit
# next to each other) instead of hunting through the code.
ROOM_TYPES = {
    "Entire home/apt": {
        "description": "The whole place to yourself. Most private, "
                       "usually the most expensive.",
        "color": "#1f77b4",
        "map_color": [31, 119, 180],
        "color_name": "Blue",
    },
    "Private room": {
        "description": "Your own bedroom in a shared home. Usually the "
                       "cheapest choice for a student.",
        "color": "#2ca02c",
        "map_color": [44, 160, 44],
        "color_name": "Green",
    },
    "Hotel room": {
        "description": "A room in a hotel style building. Only 5 of "
                       "these exist in the data.",
        "color": "#ff7f0e",
        "map_color": [255, 127, 14],
        "color_name": "Orange",
    },
}


#[AI_REWRITE] REVISE / REWRITE
# The AI version builds one combined true/false mask with & for neighbourhood,
# minimum nights and budget, then uses .loc, sorts and resets the index all in
# one chained line.
# My version keeps the same three filters, the sort and the index reset, but
# does them one step at a time and saves the table after each step, so it
# returns the exact same listings.
# Mine is easier to read and check: each step has its own comment, I can print
# matches after any step to see what got dropped, and I avoid the & and
# parentheses rules that are easy to get wrong.
#
# def filter_listings(df, neighbourhood, nights, budget):
#     """Return listings in a neighbourhood that allow the stay and fit
#     the budget, cheapest first."""
#     mask = (
#         (df["neighbourhood"] == neighbourhood)
#         & (df["minimum_nights"] <= nights)
#         & (df["price"] <= budget)
#     )
#     return df.loc[mask].sort_values("price").reset_index(drop=True)


# Takes a table plus a neighbourhood, a number of nights and a nightly
# budget. Returns the listings in that neighbourhood that allow a stay
# that long and cost at most the budget, cheapest first. Q2 uses it, and
# Q3 uses it as its first stage.
def find_matches(df, neighbourhood, nights, budget):
    # Step 1: keep only listings in the chosen neighbourhood.
    matches = df[df["neighbourhood"] == neighbourhood]

    # Step 2: keep only listings that allow a stay as long as mine.
    matches = matches[matches["minimum_nights"] <= nights]

    # Step 3: keep only listings that fit my nightly budget.
    matches = matches[matches["price"] <= budget]

    # Step 4: cheapest first. sort_values gives back a new table, so save it.
    matches = matches.sort_values("price")

    # Number the rows 0, 1, 2... again, like I did with priced.
    matches = matches.reset_index(drop=True)

    # Step 5: send the result back.
    return matches


st.title("Cambridge Airbnb Finder for Summer Interns")
st.write("This app helps a student find an affordable place to stay "
         "in Cambridge, MA for a summer internship.")

# ---------- Load the data ----------
path = os.path.join("data", "airbnb_camb_listings.csv")
loaded = True
#[INPUT_CHECK] AUGMENT
# The app already checks for a missing data file, warns when Q1, Q2 or Q3 has
# no results, flags Q1 averages based on fewer than 5 listings, and keeps the
# inputs in sensible ranges (1 to 365 nights, $30 to $1000, 0 to 200 reviews).
# I added a KeyError check: if the file is there but missing a column the app
# needs, it shows a warning and skips the rest, like it does for a missing
# file. This helps because the user gets a message saying what is wrong and
# what to do, instead of the app crashing with a red error box.
try:
    listings = pd.read_csv(path)

    # Keep only the 8 columns the app uses. If the file is missing any of
    # them, this line raises the KeyError that the except below catches.
    listings = listings[["name", "neighbourhood", "latitude", "longitude",
                         "room_type", "price", "minimum_nights",
                         "number_of_reviews"]]
except FileNotFoundError:
    st.warning(f"Could not find {path}. Make sure the data folder is "
               "in the same folder as app.py.")
    loaded = False
except KeyError:
    st.warning(f"{path} is missing a column the app needs. Make sure it is "
               "the class file airbnb_camb_listings.csv.")
    loaded = False

if loaded:
    # ---------- Clean the data ----------
    # Count blank cells in each column, for the Overview page's
    # "Missing values per column" table.
    missing = listings.isna().sum()

    # Drop listings with no price, since price questions need a price,
    # then renumber the rows. removed is how many got dropped, and the
    # Overview page reports it.
    priced = listings.dropna(subset=["price"])
    priced = priced.reset_index(drop=True)
    removed = len(listings) - len(priced)

    # ---------- Navigation ----------
    # The sidebar radio saves the page the user clicks in page. The
    # if / elif chain below checks page and runs only that page's code.
    PAGES = ["Overview", "Q1: Where to look", "Q2: What fits",
             "Q3: Who to trust"]
    with st.sidebar:
        st.header("Pages")
        page = st.radio("Go to", PAGES)

        # ---------- Q2 inputs (also used by Q3) ----------
        # Drawn in the sidebar on Q2 and Q3 only, so the values carry over
        # from Q2 to Q3. Streamlit forgets inputs that aren't drawn, so
        # going to Overview or Q1 resets them to their starting values.
        if page == "Q2: What fits" or page == "Q3: Who to trust":
            st.header("Your stay")

            # Dropdown options: every neighbourhood name in the priced
            # data, once each, in A to Z order.
            neighbourhoods = sorted(list(priced["neighbourhood"].unique()))
            neighbourhood = st.selectbox("Neighbourhood", neighbourhoods)

            # 1 to 365 nights (one night up to a full year), starting at 60
            # since a summer internship is about two months. Whole numbers,
            # so nights comes back as an int.
            nights = st.number_input("Number of nights", min_value=1,
                                     max_value=365, value=60)

            # $30 sits below the cheapest listing, $1000 cuts out the rare
            # luxury ones, and $200 is a fair student starting budget.
            # Step 1 so the arrow keys can pick an exact price like $99.
            budget = st.slider("Max price per night (USD)", 30, 1000, 200,
                               step=1)

        # ---------- Q3 input ----------
        # Only on the Q3 page, under the Q2 inputs. Half of the priced
        # listings have 23 reviews or fewer, so 0 to 200 covers the useful
        # range and 10 is a fair starting point.
        if page == "Q3: Who to trust":
            min_reviews = st.slider("Minimum number of reviews", 0, 200, 10)

    if page == "Overview":
        st.header("Overview")
        st.write("Coming to Cambridge for a summer internship? This app "
                 "answers three questions, one per page:")
        st.write("Q1: Where to look. Which neighbourhoods are cheapest "
                 "for the room type you want?")
        st.write("Q2: What fits. Which listings allow a stay as long as "
                 "yours and fit your nightly budget?")
        st.write("Q3: Who to trust. Of those, which have enough reviews, "
                 "and how do their prices compare?")
        st.write("Data: Inside Airbnb, Cambridge MA listings, September "
                 "2026 (CC BY 4.0).")

        st.header("About the data")
        st.write(f"The file has {len(listings)} listings. {removed} have no "
                 f"price, so they are left out of the price questions. That "
                 f"leaves {len(priced)} priced listings.")
        st.write("Missing values per column:")
        st.dataframe(missing)

    elif page == "Q1: Where to look":
        st.header("Question 1: Where should I look?")
        st.write("For the room type you pick, which neighbourhoods have the "
                 "lowest average nightly price?")

        room_type = st.radio("Room type", ROOM_TYPES.keys())
        st.write(ROOM_TYPES[room_type]["description"])

        chosen = priced[priced["room_type"] == room_type]

        if len(chosen) == 0:
            st.warning(f"No priced listings for {room_type}. Try another "
                       "room type.")
        else:
            # Average price per neighbourhood.
            averages = chosen.pivot_table(index="neighbourhood",
                                          values="price", aggfunc="mean")

            # How many listings each average is based on. Both tables use the
            # neighbourhood names as row labels, so each count lines up with
            # its average. Then round the averages to cents.
            averages["listings"] = chosen["neighbourhood"].value_counts()
            averages["price"] = averages["price"].round(2)

            # Cheapest first.
            averages = averages.sort_values("price")

            # st.bar_chart puts the bars in A to Z order and ignores the sort.
            # So move the names out of the row labels, make them ordered
            # categories in cheapest first order, and put them back as row
            # labels.
            averages = averages.reset_index()
            order = pd.CategoricalDtype(list(averages["neighbourhood"]),
                                        ordered=True)
            averages["neighbourhood"] = averages["neighbourhood"].astype(order)
            averages = averages.set_index("neighbourhood")

            st.header(f"Average nightly price by neighbourhood: {room_type}")
            st.bar_chart(averages["price"],
                         x_label="Neighbourhood",
                         y_label="Average price per night (USD)",
                         color=ROOM_TYPES[room_type]["color"])

            st.dataframe(averages)

            # Warn about averages based on very few listings.
            small = averages[averages["listings"] < 5]
            if len(small) > 0:
                #[LIST_COMP] IDENTIFY & EXPLAIN
                # The AI suggested this line. labels pairs each small
                # neighbourhood with its listing count, so the warning
                # shows how few listings each average is based on, not
                # just the names. Trace for Hotel room: small has
                # Cambridge Highlands (4) and East Cambridge (1), so labels
                # is ["Cambridge Highlands (4)", "East Cambridge (1)"] and
                # the warning says "Fewer than 5 listings: Cambridge
                # Highlands (4), East Cambridge (1)."
                labels = [f"{name} ({small.loc[name, 'listings']})"
                          for name in small.index]
                names = ", ".join(labels)
                st.warning(f"Fewer than 5 listings: {names}. Treat these "
                           "averages with care.")

            st.write("Cautions: a few very expensive listings (up to $6,175 "
                     "a night) pull averages up. Prices are a September 2026 "
                     "snapshot and change by season.")

    elif page == "Q2: What fits":
        st.header("Question 2: What fits my stay and budget?")
        st.write("Which listings in your neighbourhood allow a stay as "
                 "long as yours and cost at most your budget per night? "
                 "Set your stay in the sidebar.")

        matches = find_matches(priced, neighbourhood, nights, budget)

        if len(matches) == 0:
            # Nothing fits. Look again with no budget limit (the most
            # expensive price in the data) to suggest a budget that works.
            allowed = find_matches(priced, neighbourhood, nights,
                                   priced["price"].max())
            if len(allowed) > 0:
                cheapest = allowed["price"].min()
                st.warning(f"No listings in {neighbourhood} allow a "
                           f"{nights} night stay for ${budget} or less. The "
                           f"cheapest one that allows your stay costs "
                           f"${cheapest:.0f} a night. Try raising your "
                           "budget or picking another neighbourhood.")
            else:
                st.warning(f"No listings in {neighbourhood} allow a "
                           f"{nights} night stay. Try another "
                           "neighbourhood.")
        else:
            st.write(f"{len(matches)} listings in {neighbourhood} allow a "
                     f"{nights} night stay for ${budget} a night or less.")

            # Prices and minimum nights are whole numbers stored as
            # decimals, so show them as whole numbers (120, not 120.0).
            # No blanks are left here, so astype(int) won't crash.
            matches["price"] = matches["price"].astype(int)
            matches["minimum_nights"] = matches["minimum_nights"].astype(int)

            # Give each listing a dot color from its room type.
            colors = []
            for room in matches["room_type"]:
                colors.append(ROOM_TYPES[room]["map_color"])
            matches["color"] = colors

            # ---------- PyDeck map ----------
            st.header(f"Map of matching listings in {neighbourhood}")
            layer = pdk.Layer("ScatterplotLayer", data=matches,
                              get_position=["longitude", "latitude"],
                              get_fill_color="color", get_radius=40,
                              pickable=True)
            # Start the map centered on the matching listings.
            view = pdk.ViewState(latitude=matches["latitude"].mean(),
                                 longitude=matches["longitude"].mean(),
                                 zoom=14)
            # Hovering over a dot shows that listing's name, room type, price
            # and minimum stay. Each name in curly brackets is filled in from
            # that column of matches, so the whole numbers line above makes
            # the price show as $120, not $120.0.
            tooltip = {"text": "{name}\n{room_type}\n${price} a night\n"
                               "Minimum stay: {minimum_nights} nights"}
            st.pydeck_chart(pdk.Deck(layers=[layer], initial_view_state=view,
                                     tooltip=tooltip, map_style="light"))

            # Legend built from the same dictionary as the dot colors.
            for room in ROOM_TYPES:
                st.write(f"{ROOM_TYPES[room]['color_name']}: {room}")

            # ---------- Table ----------
            st.header("Matching listings, cheapest first")
            st.dataframe(matches[["name", "room_type", "price",
                                  "minimum_nights", "number_of_reviews"]])

        st.write("Cautions: minimum nights is the shortest stay a host "
                 "allows. The data has no maximum stay and no calendar, so "
                 "check with the host that your dates are free. 31 priced "
                 "listings have no minimum nights listed, so they never "
                 "show up here. Prices are a September 2026 snapshot.")

    elif page == "Q3: Who to trust":
        st.header("Question 3: Which ones can I trust?")
        st.write("Of the listings that fit your stay and budget, which have "
                 "at least your minimum number of reviews, and how do their "
                 "prices compare? Set your stay and minimum reviews in the "
                 "sidebar.")

        # Stage 1: the same filter as Q2, with the same sidebar values.
        matches = find_matches(priced, neighbourhood, nights, budget)

        # Stage 2: keep only listings with at least min_reviews reviews.
        trusted = matches[matches["number_of_reviews"] >= min_reviews]

        if len(matches) == 0:
            # Nothing passed the Q2 filters, so there is nothing to check.
            # The warning points to Q2 instead of repeating its cheapest
            # price search here.
            st.warning(f"No listings in {neighbourhood} allow a {nights} "
                       f"night stay for ${budget} or less, so there is "
                       "nothing to check for reviews. Open Q2: What fits "
                       "to see the cheapest price that works, or pick "
                       "another neighbourhood.")
        elif len(trusted) == 0:
            # Some listings fit, but none has enough reviews. Tell the
            # user the highest review count so they know what to aim for.
            most = matches["number_of_reviews"].max()
            st.warning(f"{len(matches)} listings fit your stay, but none "
                       f"has {min_reviews} or more reviews. The most "
                       f"reviewed one has {most}. Try a minimum of {most} "
                       "or lower.")
        else:
            st.write(f"{len(trusted)} of the {len(matches)} listings that "
                     f"fit your stay have at least {min_reviews} reviews.")

            # Most reviewed first, then number the rows 0, 1, 2... again.
            # sort_values gives back a new table, so save it.
            trusted = trusted.sort_values("number_of_reviews",
                                          ascending=False)
            trusted = trusted.reset_index(drop=True)

            # Whole numbers for display (120, not 120.0), like in Q2.
            trusted["price"] = trusted["price"].astype(int)
            trusted["minimum_nights"] = trusted["minimum_nights"].astype(int)

            # How do their prices compare? Average of the trusted listings
            # next to the average of everything that fits the stay.
            trusted_avg = trusted["price"].mean()
            all_avg = matches["price"].mean()
            st.write("Average price of the listings with enough reviews: "
                     f"${trusted_avg:.0f} a night. Average of all "
                     f"{len(matches)} that fit your stay: ${all_avg:.0f} "
                     "a night.")

            # One dot color per listing, from its room type, like the Q2 map.
            # "color" codes, since matplotlib can't read "map_color".
            dot_colors = []
            for room in trusted["room_type"]:
                dot_colors.append(ROOM_TYPES[room]["color"])

            # ---------- Scatter chart ----------
            # One dot per listing: reviews along the bottom, price up the
            # side. The best picks sit low and to the right: many reviews,
            # low price.
            fig, ax = plt.subplots(figsize=(8, 4))
            trusted.plot(kind="scatter", x="number_of_reviews", y="price",
                         ax=ax, color=dot_colors,
                         title=f"Price vs number of reviews in "
                               f"{neighbourhood}",
                         xlabel="Number of reviews",
                         ylabel="Price per night (USD)")
            st.pyplot(fig)

            # Legend built from the same dictionary as the dot colors.
            for room in ROOM_TYPES:
                st.write(f"{ROOM_TYPES[room]['color_name']}: {room}")

            # ---------- Table ----------
            st.header("Listings with enough reviews, most reviewed first")
            st.dataframe(trusted[["name", "room_type", "price",
                                  "minimum_nights", "number_of_reviews"]])

        st.write("Cautions: number of reviews counts every review since the "
                 "listing started, so older listings have more. A new "
                 "listing with few reviews is not necessarily a bad one. "
                 "The data has review counts but no star ratings, so many "
                 "reviews means many guests stayed, not that they liked it. "
                 "Prices are a September 2026 snapshot.")
