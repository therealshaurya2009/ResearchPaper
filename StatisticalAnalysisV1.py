import sqlite3
import pandas as pd
import numpy as np
import mplcursors
import statsmodels.api as sm
from scipy.stats import pearsonr, spearmanr
import matplotlib.pyplot as plt
import seaborn as sns

# =============================================================
#                0.  CONFIGURATION / SAFETY
# =============================================================
DB_PATH = "C:/Shaurya/Tennis/TournamentPlayers/TournamentAnalysisV1.db"
MIN_ROWS_FOR_OLS = 3   # allow small-group analyses but require >=3 for basic stats

# =============================================================
#                1. LOAD FULL DATASET FROM DB
# =============================================================
conn = sqlite3.connect(DB_PATH)
query = """
SELECT 
    name,
    location,
    wtn,
    points,
    national_rank,
    salary,
    age,
    gender,
    level
FROM players
"""
df = pd.read_sql_query(query, conn)
conn.close()

# Convert to numeric where appropriate
for col in ["wtn", "points", "national_rank", "salary", "age", "level"]:
    df[col] = pd.to_numeric(df[col], errors="coerce")

# Drop rows with any NaNs in the core columns
df = df.dropna(subset=["wtn", "points", "national_rank", "salary", "age", "gender", "level"]).reset_index(drop=True)

print("\n============================================================")
print("        FULL TENNIS PLAYER ANALYSIS — ALL DATA LOADED")
print("============================================================\n")
print(f"Total Players Loaded: {len(df)}\n")

# =============================================================
#                2. UTILITY: SAFE REGRESSION & CORR
# =============================================================

def safe_ols(y, X):
    """Run OLS and return summary or a helpful message if insufficient rows."""
    try:
        model = sm.OLS(y, X).fit()
        return model
    except Exception as e:
        print(f"  [OLS ERROR] {e}")
        return None

# =============================================================
#                3. ENHANCED ANALYSIS FUNCTION
# =============================================================

def run_all_models(data, label="", show_plots=True):
    """
    Runs regression & correlation analyses, prints summaries,
    and now shows each chart in its own independent window.
    The scatter plot window includes the regression summary below the chart.
    """
    n = len(data)
    print(f"\n============================================================")
    print(f"                 ANALYSIS FOR: {label}")
    print("============================================================\n")
    print(f"Rows in group: {n}\n")

    if n == 0:
        print("No data for this subgroup. Skipping.\n")
        return

    # -------------------- DESCRIPTIVE STATS --------------------
    print("-- Descriptive statistics (WTN, Points, Salary) --")

    # Ensure pandas does not hide columns in console output
    with pd.option_context(
        "display.max_columns", None,
        "display.width", None,
        "display.max_colwidth", None,
        "display.float_format", "{:.4f}".format
    ):
        print(data[["wtn", "points", "salary"]].describe().T)

    print('\nWTN value counts (rounded bins):')
    try:
        counts, bins = np.histogram(data['wtn'], bins='auto')
        for i in range(len(counts)):
            print(f"  {bins[i]:.2f} — {bins[i+1]:.2f} : {counts[i]}")
    except Exception as e:
        print(f"  Could not compute histogram: {e}")

    print('\nWTN distribution (value counts top 20):')
    print(data['wtn'].value_counts().head(20))


    # -------------------- REGRESSION MODELS --------------------
    models = {}

    if n >= MIN_ROWS_FOR_OLS:

        # -------- Model A: Salary → WTN --------
        print("\n-------------------- MODEL A — Salary → WTN --------------------")
        X = sm.add_constant(data["salary"])
        y = data["wtn"]
        models["A"] = safe_ols(y, X)
        if models["A"]:
            print(models["A"].summary())

        # -------- Model B: National Rank → WTN --------
        print("\n-------------------- MODEL B — National Rank → WTN --------------------")
        X = sm.add_constant(data["national_rank"])
        y = data["wtn"]
        models["B"] = safe_ols(y, X)
        if models["B"]:
            print(models["B"].summary())

        # -------- Model C: Ranking Points → WTN --------
        print("\n-------------------- MODEL C — Ranking Points → WTN --------------------")
        X = sm.add_constant(data["points"])
        y = data["wtn"]
        models["C"] = safe_ols(y, X)
        if models["C"]:
            print(models["C"].summary())

        # -------- Model D: Salary → Ranking Points --------
        print("\n-------------------- MODEL D — Salary → Ranking Points --------------------")
        X = sm.add_constant(data["salary"])
        y = data["points"]
        models["D"] = safe_ols(y, X)
        if models["D"]:
            print(models["D"].summary())

    else:
        print(f"Group too small for regressions (n={n}).")


    # -------------------- CORRELATIONS --------------------
    print("\n-------------------- CORRELATIONS (Pearson & Spearman) --------------------")
    for col in ["points", "national_rank", "salary"]:
        try:
            if data[["wtn", col]].dropna().shape[0] >= 2:
                r, p = pearsonr(data["wtn"], data[col])
                rho, p_s = spearmanr(data["wtn"], data[col])
                print(f"WTN vs {col.capitalize():15s}  "
                      f"Pearson r={r:.4f}, p={p:.4f}  |  "
                      f"Spearman ρ={rho:.4f}, p={p_s:.4f}")
            else:
                print(f"WTN vs {col.capitalize():15s} — Not enough data.")
        except Exception as e:
            print(f"  Could not compute correlation WTN vs {col}: {e}")

    # -------------------- PLOTS --------------------
    if show_plots:
        try:
            # ============================================================
            # WINDOW 1 — WTN DISTRIBUTION
            # ============================================================
            plt.figure(figsize=(7, 5))
            sns.histplot(data['wtn'], kde=True)
            plt.title(f'WTN Distribution — {label}')
            plt.xlabel('WTN')
            plt.tight_layout()
            plt.show()

            # ============================================================
            # WINDOW 2 — WTN BOXPLOT
            # ============================================================
            fig = plt.figure(figsize=(7, 3))
            ax = fig.add_subplot(111)
            box = sns.boxplot(x=data['wtn'], ax=ax)
            plt.title(f'WTN Boxplot — {label}')

            # Hover labels for outliers
            fliers_collections = [
                c for c in ax.collections
                if isinstance(c, mpl.collections.PathCollection)
            ]

            wtn_all = data['wtn'].to_numpy()
            names_all = data['name'].to_numpy()
            locs_all = data['location'].to_numpy()
            valid_mask = ~np.isnan(wtn_all)

            wtn_vals = wtn_all[valid_mask]
            names_vals = names_all[valid_mask]
            locs_vals = locs_all[valid_mask]

            def make_box_flier_handler(offsets, names_vals, locs_vals):
                def on_add(sel):
                    tx, ty = sel.target[0], sel.target[1]
                    dists = np.hypot(offsets[:, 0] - tx, offsets[:, 1] - ty)
                    idx = int(dists.argmin())
                    sel.annotation.set_text(f"{names_vals[idx]} ({locs_vals[idx]})")
                    sel.annotation.get_bbox_patch().set(fc="white", alpha=0.85)
                return on_add

            for fc in fliers_collections:
                offsets = fc.get_offsets()
                if offsets is not None and offsets.size > 0:
                    cursor = mplcursors.cursor(fc, hover=True)
                    cursor.connect("add", make_box_flier_handler(offsets, names_vals, locs_vals))

            plt.tight_layout()
            plt.show()

            # ============================================================
            # WINDOW 3 — SALARY DISTRIBUTION
            # ============================================================
            plt.figure(figsize=(7, 5))
            sns.histplot(data['salary'], kde=True)
            plt.title(f'Salary Distribution — {label}')
            plt.xlabel('Salary')
            plt.tight_layout()
            plt.show()

            # ============================================================
            # WINDOW 4 — SALARY BOXPLOT
            # ============================================================
            plt.figure(figsize=(7, 3))
            sns.boxplot(x=data['salary'])
            plt.title(f'Salary Boxplot — {label}')
            plt.tight_layout()
            plt.show()

            # ============================================================
            # WINDOW 5 — SCATTER (Salary vs WTN) + REGRESSION TEXT BELOW
            # ============================================================
            fig, ax = plt.subplots(figsize=(8, 7))

            x_all = data['salary'].to_numpy()
            y_all = data['wtn'].to_numpy()
            mask = ~np.isnan(x_all) & ~np.isnan(y_all)
            x = x_all[mask]
            y = y_all[mask]
            names = names_all[mask]
            locs = locs_all[mask]

            sc = ax.scatter(
                x, y, alpha=0.7,
                linewidths=0.5, edgecolors='black', s=40
            )
            ax.set_xlabel('Salary')
            ax.set_ylabel('WTN')
            ax.set_title(f'WTN vs Salary — {label}')

            # Regression line
            if x.size >= 2:
                z = np.polyfit(x, y, 1)
                p = np.poly1d(z)
                xs = np.linspace(x.min(), x.max(), 100)
                ax.plot(xs, p(xs), linestyle='--')

            # Hover labels
            cursor = mplcursors.cursor(sc, hover=True)

            @cursor.connect("add")
            def on_add_scatter(sel):
                i = int(sel.index)
                sel.annotation.set_text(f"{names[i]} ({locs[i]})")
                sel.annotation.get_bbox_patch().set(fc="white", alpha=0.85)

            # -------- Regression text under chart --------
            if model_reg:
                b0 = model_reg.params["const"]
                b1 = model_reg.params["salary"]
                R = np.sqrt(model_reg.rsquared)
                R2 = model_reg.rsquared
                pval = model_reg.pvalues["salary"]

                text = (
                    f"Regression Model:\n"
                    f"WTN = {b0:.6f} + {b1:.6f} × Salary\n\n"
                    f"R  = {R:.4f}\n"
                    f"R² = {R2:.4f}\n"
                    f"p-value (salary) = {pval:.6g}\n"
                    f"AIC: {model_reg.aic:.3f}   BIC: {model_reg.bic:.3f}"
                )
            else:
                text = "Not enough data for regression."

            # place text BELOW chart
            plt.figtext(
                0.5, -0.08, text,
                ha="center", va="top", fontsize=10, family="monospace"
            )

            plt.tight_layout()
            plt.show()

        except Exception as e:
            print(f"Plotting failed for {label}: {e}")

    print('\nCompleted analysis for: ' + label + '\n')




# =============================================================
#                4. OVERALL ANALYSIS (ALL PLAYERS)
# =============================================================
run_all_models(df, "OVERALL — All Players (All Levels, Ages, Genders)")

# =============================================================
#      5. ALL PLAYERS BY GENDER (Across All Levels & Ages)
# =============================================================
for gender in df['gender'].unique():
    run_all_models(df[df['gender'] == gender], f"GENDER ONLY — {gender} (All Levels, All Ages)")

# =============================================================
#       6. ALL PLAYERS BY AGE (Across All Levels & Genders)
# =============================================================
for age in sorted(df['age'].unique()):
    run_all_models(df[df['age'] == age], f"AGE ONLY — {age} (All Levels, All Genders)")

# =============================================================
#                 7. ANALYSIS BY LEVEL
# =============================================================
levels = sorted(df['level'].unique())
for lvl in levels:
    run_all_models(df[df['level'] == lvl], f"LEVEL {lvl}")

# =============================================================
#               8. LEVEL × GENDER SUBGROUPS
# =============================================================
for lvl in levels:
    df_lvl = df[df['level'] == lvl]
    for gender in df_lvl['gender'].unique():
        run_all_models(df_lvl[df_lvl['gender'] == gender], f"LEVEL {lvl} — GENDER {gender}")

# =============================================================
#               9. LEVEL × AGE SUBGROUPS
# =============================================================
for lvl in levels:
    df_lvl = df[df['level'] == lvl]
    for age in sorted(df_lvl['age'].unique()):
        run_all_models(df_lvl[df_lvl['age'] == age], f"LEVEL {lvl} — AGE {age}")

# =============================================================
#           10. LEVEL × AGE × GENDER (ALL COMBINATIONS)
# =============================================================
for lvl in levels:
    df_lvl = df[df['level'] == lvl]
    ages = sorted(df_lvl['age'].unique())
    genders = df_lvl['gender'].unique()
    for age in ages:
        for gender in genders:
            df_sub = df_lvl[(df_lvl['age'] == age) & (df_lvl['gender'] == gender)]
            run_all_models(df_sub, f"LEVEL {lvl} — AGE {age} — GENDER {gender}")

print("\nAll analyses and charts completed successfully.\n")
