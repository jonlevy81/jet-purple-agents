"""JetPurple seat-inventory model — calibrated to the Feb-2026 deck (2027 plan),
stress-tested against the Jan-2024 financial model. Same math as the console v2."""

PLAN = dict(
    revenue=361_062_000, ebitda=170_485_226, ni=111_431_984, da=29_516_667,
    belf_deck=(0.63, 0.59), belf_2024=(0.48, 0.44),
    bh=(5.4, 7.35), per_bh=7107, fnb=126, fixed=17_730_000,
    m24_fixed=(60_100, 82_900), m24_per_leg_pax=573,
)
BASE = {"NYLAX": 48064, "NYLON": 27040, "LALON": 8000}
REF = {"NYLAX": 3600, "NYLON": 5250, "LALON": 6200}
ELASTICITY = -0.85


class RevenueModel:
    def __init__(self):
        self.f_t, self.f_a = 3, 2                      # daily each-way frequencies
        self.f_suites, self.j_seats = 20, 20           # Jan-2024 cabin config
        self.fares = dict(FT=4800, JT=2400, FA=6500, JA=4000, THRU=6200)
        self.through_cap = None                        # None = uncapped (annual pax)
        self.cost_basis = "deck2026"                   # or "model2024"
        self.tax = 0.28
        self.demand_mult = {"NYLAX": 1.0, "NYLON": 1.0, "LALON": 1.0}

    def state(self):
        seats = self.f_suites + self.j_seats
        fs = self.f_suites / seats
        blend = {
            "NYLAX": fs * self.fares["FT"] + (1 - fs) * self.fares["JT"],
            "NYLON": fs * self.fares["FA"] + (1 - fs) * self.fares["JA"],
            "LALON": self.fares["THRU"],
        }
        cap_t = self.f_t * 2 * seats * 365
        cap_a = self.f_a * 2 * seats * 365
        demand = {k: BASE[k] * self.demand_mult[k] * (blend[k] / REF[k]) ** ELASTICITY
                  for k in BASE}
        if self.through_cap is not None:
            demand["LALON"] = min(demand["LALON"], self.through_cap)
        d_t = demand["NYLAX"] + demand["LALON"]
        d_a = demand["NYLON"] + demand["LALON"]
        fr_t, fr_a = min(1, cap_t / d_t), min(1, cap_a / d_a)
        pax = {"NYLAX": demand["NYLAX"] * fr_t, "NYLON": demand["NYLON"] * fr_a,
               "LALON": demand["LALON"] * min(fr_t, fr_a)}
        leg_t, leg_a = pax["NYLAX"] + pax["LALON"], pax["NYLON"] + pax["LALON"]
        revenue = sum(pax[k] * blend[k] for k in pax)
        total_pax = sum(pax.values())
        bh = (self.f_t * 2 * PLAN["bh"][0] + self.f_a * 2 * PLAN["bh"][1]) * 365
        if self.cost_basis == "deck2026":
            cost = bh * PLAN["per_bh"] + total_pax * PLAN["fnb"] + PLAN["fixed"]
        else:
            cost = (self.f_t * 2 * 365 * PLAN["m24_fixed"][0]
                    + self.f_a * 2 * 365 * PLAN["m24_fixed"][1]
                    + (leg_t + leg_a) * PLAN["m24_per_leg_pax"])
        ebitda = revenue - cost
        ni = (ebitda - PLAN["da"]) * (1 - self.tax)
        return {
            "cabin": {"first": self.f_suites, "business": self.j_seats},
            "frequencies_daily_each_way": {"BUR_EWR": self.f_t, "EWR_BQH": self.f_a},
            "class_fares_usd": dict(self.fares),
            "blended_fares_usd": {k: round(v) for k, v in blend.items()},
            "through_cap_annual_pax": self.through_cap,
            "capacity_seats_yr": {"transcon": cap_t, "tatl": cap_a},
            "pax_served": {k: round(v) for k, v in pax.items()},
            "load_factors": {"transcon": round(leg_t / cap_t, 3), "tatl": round(leg_a / cap_a, 3),
                             "deck_belf": PLAN["belf_deck"], "model2024_implied_belf": PLAN["belf_2024"]},
            "spill": {"transcon": round(max(0, d_t - cap_t)), "tatl": round(max(0, d_a - cap_a))},
            "cost_basis": self.cost_basis, "tax_rate": self.tax,
            "revenue_usd": round(revenue), "revenue_plan_usd": PLAN["revenue"],
            "ebitda_usd": round(ebitda), "ebitda_plan_usd": PLAN["ebitda"],
            "net_income_usd": round(ni), "net_income_plan_usd": PLAN["ni"],
            "displacement": {"through_fare": self.fares["THRU"],
                             "local_sum": round(blend["NYLAX"] + blend["NYLON"]),
                             "both_legs_constrained": fr_t < 1 and fr_a < 1},
        }
